package service

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"errors"
	"net/netip"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

const Lifetime = 30 * 24 * time.Hour

var (
	ErrCredentials = errors.New("本人確認に失敗しました")
	ErrSession     = errors.New("ログインが必要です")
)

type SessionStore interface {
	Owner(ctx context.Context, loginID string) (uint32, string, error)
	ReplaceSession(ctx context.Context, session model.Session, previous *[32]byte) error
	FindSession(ctx context.Context, hash [32]byte) (model.Session, error)
	EndSession(ctx context.Context, hash [32]byte, now time.Time) (bool, error)
}

type Auth struct {
	db       SessionStore
	now      func() time.Time
	attempts loginAttempts
	compare  chan struct{}
}

func NewAuth(db SessionStore, policy model.LoginPolicy) *Auth {
	return &Auth{db: db, now: time.Now, attempts: loginAttempts{policy: policy}, compare: make(chan struct{}, 1)}
}

func sessionHash(value string) *[32]byte {
	encoding := base64.RawURLEncoding.Strict()
	if len(value) != encoding.EncodedLen(32) {
		return nil
	}
	raw, err := encoding.DecodeString(value)
	if err != nil || len(raw) != 32 {
		return nil
	}
	hash := sha256.Sum256(raw)
	return &hash
}

type Issued struct {
	Cookie    string
	ExpiresAt time.Time
}

func (a *Auth) RetryAfter(source netip.Addr) time.Duration {
	return a.attempts.remaining(source, a.now())
}

func (a *Auth) Login(ctx context.Context, source netip.Addr, input Credentials, previous string) (Issued, error) {
	// Bound Argon2 memory for this single-owner app. Recheck after waiting so
	// concurrent submissions cannot exceed the failure limit. Reads never wait.
	select {
	case a.compare <- struct{}{}:
		defer func() { <-a.compare }()
	case <-ctx.Done():
		return Issued{}, ctx.Err()
	}
	if wait := a.RetryAfter(source); wait > 0 {
		return Issued{}, Limited{wait}
	}
	if invalid := input.InvalidFields(); len(invalid) != 0 {
		return Issued{}, InvalidInput{invalid}
	}
	id, encoded, err := a.db.Owner(ctx, input.LoginID)
	if err != nil {
		return Issued{}, err
	}
	if !matches(input.Password, encoded) || id == 0 {
		a.attempts.fail(source, a.now())
		return Issued{}, ErrCredentials
	}
	a.attempts.clear(source)
	var raw [32]byte
	rand.Read(raw[:])
	now := a.now().UTC().Truncate(time.Microsecond)
	session := model.Session{Hash: sha256.Sum256(raw[:]), UserID: id, CreatedAt: now, ExpiresAt: now.Add(Lifetime)}
	if err := a.db.ReplaceSession(ctx, session, sessionHash(previous)); err != nil {
		return Issued{}, err
	}
	return Issued{Cookie: base64.RawURLEncoding.EncodeToString(raw[:]), ExpiresAt: session.ExpiresAt}, nil
}

type InvalidInput struct{ Fields []string }

func (InvalidInput) Error() string { return "入力内容を確認してください" }

func (a *Auth) Current(ctx context.Context, cookie string) (model.Session, error) {
	hash := sessionHash(cookie)
	if hash == nil {
		return model.Session{}, ErrSession
	}
	s, err := a.db.FindSession(ctx, *hash)
	if err != nil {
		return model.Session{}, err
	}
	if s.UserID == 0 || !a.now().Before(s.ExpiresAt) {
		return model.Session{}, ErrSession
	}
	return s, nil
}

func (a *Auth) Logout(ctx context.Context, current model.Session) error {
	ok, err := a.db.EndSession(ctx, current.Hash, a.now().UTC())
	if err != nil {
		return err
	}
	if !ok {
		return ErrSession
	}
	return nil
}
