package handler

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/json"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
)

type testStore struct {
	service.SessionStore
	s  model.Session
	pw string
}

func (d *testStore) CreateOwner(_ context.Context, _, hash string) error {
	d.pw = hash
	return nil
}

func (d *testStore) RevokeAll(context.Context, string) (int64, error) { panic("unexpected") }

func (d *testStore) Owner(_ context.Context, name string) (uint32, string, error) {
	if name == "テスト" {
		return 1, d.pw, nil
	}
	return 0, "", nil
}

func (d *testStore) ReplaceSession(_ context.Context, next model.Session, _ *[32]byte) error {
	d.s = next
	return nil
}

func (d *testStore) FindSession(_ context.Context, key [32]byte) (model.Session, error) {
	if d.s.Hash != key {
		return model.Session{}, nil
	}
	return d.s, nil
}

func (d *testStore) EndSession(_ context.Context, _ [32]byte, _ time.Time) (bool, error) {
	d.s = model.Session{}
	return true, nil
}

func TestSessionHTTP(t *testing.T) {
	secret := rand.Text()
	var logs bytes.Buffer
	db := &testStore{}
	if err := service.CreateOwner(t.Context(), db, service.Credentials{LoginID: "テスト", Password: secret}); err != nil {
		t.Fatal("fixture failed")
	}
	const origin = "https:" + "//nginx"
	policy := model.LoginPolicy{Limit: 5, Window: 10 * time.Minute, Cooldown: 5 * time.Minute}
	r := New(slog.New(slog.NewJSONHandler(&logs, nil)), origin, service.NewAuth(db, policy), nil)
	var cookie *http.Cookie
	call := func(method, body string, status int, code string, change ...func(*http.Request)) *httptest.ResponseRecorder {
		t.Helper()
		req := httptest.NewRequest(method, "/api/v1/session", strings.NewReader(body))
		req.Header.Set("Origin", origin)
		req.Header.Set("X-Requested-With", "MHWildsCraftBook")
		req.Header.Set("X-Real-IP", "127.0.0.1")
		req.Header.Set("Content-Type", "application/json")
		if cookie != nil {
			req.AddCookie(cookie)
		}
		for _, edit := range change {
			edit(req)
		}
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		var problem failure
		if w.Code != status || w.Header().Get("Cache-Control") != "no-store" || w.Header().Get("X-Request-ID") == "" ||
			(code != "" && (json.Unmarshal(w.Body.Bytes(), &problem) != nil || problem.Code != code)) {
			t.Fatalf("%s expected %d %s, got %d", method, status, code, w.Code)
		}
		if status != 201 && status != 204 && w.Header().Get("Set-Cookie") != "" {
			t.Fatal("unexpected cookie")
		}
		for _, private := range []string{secret, db.pw, "テスト", "127.0.0.1"} {
			if strings.Contains(w.Body.String()+logs.String(), private) {
				t.Fatal("logged or returned private data")
			}
		}
		return w
	}
	call("GET", "", 401, "SESSION_REQUIRED")
	call("DELETE", "", 401, "SESSION_REQUIRED")
	for _, method := range []string{"POST", "DELETE"} {
		call(method, "", 403, "REQUEST_FORBIDDEN", func(r *http.Request) { r.Header.Del("X-Requested-With") })
		call(method, "", 403, "REQUEST_FORBIDDEN", func(r *http.Request) { r.Header.Set("Origin", "null") })
	}
	for _, body := range []string{"", "null", "[]", "{", "{} {}", `{"loginId":null}`, `{"password":1}`,
		`{"loginId":"","loginId":""}`, `{"LoginId":"x"}`, `{"extra":"value"}`} {
		call("POST", body, 400, "INVALID_REQUEST")
	}
	call("POST", "{}", 400, "INVALID_REQUEST", func(r *http.Request) { r.Header.Set("Content-Type", "text/plain") })
	call("POST", "{}", 400, "INVALID_REQUEST", func(r *http.Request) { r.URL.RawQuery = "x=1" })
	call("POST", "{}", 422, "VALIDATION_ERROR")
	bad := `{"loginId":"テスト","password":"仮"}`
	unknown := `{"loginId":"別","password":"仮"}`
	rejected := call("POST", bad, 401, "INVALID_CREDENTIALS")
	if call("POST", unknown, 401, "INVALID_CREDENTIALS").Body.String() != rejected.Body.String() {
		t.Fatal("different credential error")
	}
	good := `{"loginId":"テスト","password":"` + secret + `"}`
	created := call("POST", good, 201, "")
	cookie = created.Result().Cookies()[0]
	if cookie.Name != "__Host-session" || !cookie.Secure || !cookie.HttpOnly || cookie.SameSite != http.SameSiteStrictMode ||
		cookie.Path != "/" || cookie.Domain != "" || cookie.MaxAge != 2592000 {
		t.Fatal("cookie attributes")
	}
	read := call("GET", "", 200, "")
	if read.Body.String() != created.Body.String() || strings.Contains(read.Body.String()+logs.String(), cookie.Value) {
		t.Fatal("invalid session presentation")
	}
	call("GET", "{}", 400, "INVALID_REQUEST")
	call("DELETE", "{}", 400, "INVALID_REQUEST")
	out := call("DELETE", "", 204, "")
	if out.Body.Len() != 0 || out.Result().Cookies()[0].MaxAge >= 0 {
		t.Fatal("logout response")
	}
	call("GET", "", 401, "SESSION_REQUIRED")
	cookie = call("POST", good, 201, "").Result().Cookies()[0]
	db.s.ExpiresAt = time.Now().Add(-time.Second)
	call("DELETE", "", 401, "SESSION_REQUIRED")
	if db.s.UserID == 0 {
		t.Fatal("expired session reached the logout write")
	}
	for range 5 {
		call("POST", bad, 401, "INVALID_CREDENTIALS")
	}
	if call("POST", good, 429, "LOGIN_RATE_LIMITED").Header().Get("Retry-After") == "" {
		t.Fatal("missing retry delay")
	}
}
