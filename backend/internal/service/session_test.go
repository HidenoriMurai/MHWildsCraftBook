package service

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"errors"
	"net/netip"
	"strings"
	"testing"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

var policy = model.LoginPolicy{Limit: 5, Window: 10 * time.Minute, Cooldown: 5 * time.Minute}

type memoryStore struct {
	sessions map[[32]byte]model.Session
	encoded  string
	failSave bool
}

func (s *memoryStore) Owner(_ context.Context, name string) (uint32, string, error) {
	if name == "本人" {
		return 1, s.encoded, nil
	}
	return 0, "", nil
}

func (s *memoryStore) ReplaceSession(_ context.Context, next model.Session, old *[32]byte) error {
	if s.failSave {
		return model.ErrOutcomeUnknown
	}
	if old != nil {
		delete(s.sessions, *old)
	}
	s.sessions[next.Hash] = next
	return nil
}

func (s *memoryStore) FindSession(_ context.Context, key [32]byte) (model.Session, error) {
	return s.sessions[key], nil
}

func (s *memoryStore) EndSession(_ context.Context, key [32]byte, now time.Time) (bool, error) {
	if !now.Before(s.sessions[key].ExpiresAt) {
		return false, nil
	}
	delete(s.sessions, key)
	return true, nil
}

func TestFixedLifetimeAndIsolation(t *testing.T) {
	ctx := t.Context()
	input := Credentials{"本人", " 仮の入力 "}
	db := &memoryStore{sessions: make(map[[32]byte]model.Session), encoded: encodePassword(input.Password)}
	a := NewAuth(db, policy)
	now := time.Now().UTC().Truncate(time.Microsecond)
	a.now = func() time.Time { return now }
	ip := netip.IPv4Unspecified()
	issue := func(old string) Issued {
		t.Helper()
		out, err := a.Login(ctx, ip, input, old)
		raw, decodeErr := base64.RawURLEncoding.DecodeString(out.Cookie)
		if err != nil || decodeErr != nil || len(raw) != 32 || db.sessions[sha256.Sum256(raw)].UserID != 1 ||
			!out.ExpiresAt.Equal(now.Add(720*time.Hour)) {
			t.Fatal("invalid issued session")
		}
		return out
	}
	first, other := issue(""), issue("")
	now = now.Add(time.Hour)
	renewed := issue(first.Cookie)
	if _, err := a.Current(ctx, first.Cookie); !errors.Is(err, ErrSession) || len(db.sessions) != 2 {
		t.Fatal("old session not replaced")
	}
	db.failSave = true
	if out, err := a.Login(ctx, ip, input, renewed.Cookie); !errors.Is(err, model.ErrOutcomeUnknown) || out.Cookie != "" {
		t.Fatal("published cookie without confirmation")
	}
	current, err := a.Current(ctx, renewed.Cookie)
	if err != nil || a.Logout(ctx, current) != nil || !errors.Is(a.Logout(ctx, current), ErrSession) {
		t.Fatal("individual logout")
	}
	for _, delta := range []time.Duration{-time.Microsecond, 0, time.Microsecond} {
		now = other.ExpiresAt.Add(delta)
		s, err := a.Current(ctx, other.Cookie)
		if delta < 0 {
			if err != nil || !s.ExpiresAt.Equal(other.ExpiresAt) {
				t.Fatal("expiry changed or other browser logged out")
			}
		} else if !errors.Is(err, ErrSession) {
			t.Fatal("expired session accepted")
		}
	}
}

func TestCredentials(t *testing.T) {
	for _, n := range []int{0, 1, 64, 65} {
		fields := (Credentials{strings.Repeat("界", n), " "}).InvalidFields()
		if (len(fields) == 0) != (n == 1 || n == 64) {
			t.Errorf("login ID length %d", n)
		}
	}
	if len((Credentials{}).InvalidFields()) != 2 {
		t.Fatal("missing required fields")
	}
	value := " 仮の入力 "
	hash := encodePassword(value)
	if !strings.HasPrefix(hash, "$argon2id$v=19$m=19456,t=2,p=1$") || hash == encodePassword(value) ||
		!matches(value, hash) || matches(strings.TrimSpace(value), hash) || matches(value, "") ||
		matches(value, strings.Replace(hash, "19456", "0", 1)) {
		t.Fatal("password profile or exact comparison")
	}
}

func TestLoginWindow(t *testing.T) {
	attempts := loginAttempts{policy: policy}
	now := time.Now()
	ip, other := netip.IPv4Unspecified(), netip.IPv6Unspecified()
	attempts.fail(ip, now.Add(-10*time.Minute))
	for range 4 {
		attempts.fail(ip, now)
	}
	if attempts.remaining(ip, now) != 0 {
		t.Fatal("window should exclude failures ten minutes old")
	}
	attempts.fail(ip, now)
	attempts.fail(ip, now.Add(time.Minute))
	if attempts.remaining(other, now) != 0 || attempts.remaining(ip, now) != 5*time.Minute ||
		attempts.remaining(ip, now.Add(5*time.Minute-time.Nanosecond)) != time.Nanosecond ||
		attempts.remaining(ip, now.Add(5*time.Minute)) != 0 || len(attempts.failures) != 0 {
		t.Fatal("cooldown boundary or isolation")
	}
}

func TestConcurrentLoginLimit(t *testing.T) {
	db := &memoryStore{}
	a := NewAuth(db, model.LoginPolicy{Limit: 1, Window: time.Minute, Cooldown: time.Minute})
	results := make(chan error, 2)
	for range 2 {
		go func() {
			_, err := a.Login(t.Context(), netip.IPv4Unspecified(), Credentials{"試験", "仮入力"}, "")
			results <- err
		}()
	}
	var denied, limited int
	for range 2 {
		var blocked Limited
		err := <-results
		if errors.Is(err, ErrCredentials) {
			denied++
		} else if errors.As(err, &blocked) {
			limited++
		}
	}
	if denied != 1 || limited != 1 {
		t.Fatal("concurrent admission count")
	}
}
