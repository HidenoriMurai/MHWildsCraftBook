package handler

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"mime"
	"net/http"
	"net/netip"
	"strconv"
	"time"
	"unicode/utf8"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

const cookieName = "__Host-session"

func sameOrigin(origin string) gin.HandlerFunc {
	return func(c *gin.Context) {
		if c.Request.Method == http.MethodGet {
			return
		}
		origins := c.Request.Header.Values("Origin")
		markers := c.Request.Header.Values("X-Requested-With")
		if len(origins) != 1 || origins[0] != origin || len(markers) != 1 || markers[0] != "MHWildsCraftBook" {
			reject(c, 403, "REQUEST_FORBIDDEN", "図鑑の画面から操作してください。")
		}
	}
}

func readCookie(r *http.Request) string {
	if cookies := r.CookiesNamed(cookieName); len(cookies) == 1 {
		return cookies[0].Value
	}
	return ""
}

func setCookie(c *gin.Context, value string, age int) {
	http.SetCookie(c.Writer, &http.Cookie{
		Name: cookieName, Value: value, Path: "/", MaxAge: age,
		Secure: true, HttpOnly: true, SameSite: http.SameSiteStrictMode,
	})
}

func requireSession(auth *service.Auth) gin.HandlerFunc {
	return func(c *gin.Context) {
		session, err := auth.Current(c.Request.Context(), readCookie(c.Request))
		if err != nil {
			authError(c, err)
			return
		}
		c.Set("session", session)
	}
}

func authError(c *gin.Context, err error) {
	var limited service.Limited
	var invalid service.InvalidInput
	switch {
	case errors.As(err, &limited):
		seconds := (limited.Wait + time.Second - 1) / time.Second
		c.Header("Retry-After", strconv.Itoa(int(seconds)))
		reject(c, 429, "LOGIN_RATE_LIMITED", "時間を置いて再度ログインしてください。")
	case errors.As(err, &invalid):
		var fields []fieldError
		for _, field := range invalid.Fields {
			message := "パスワードを入力してください。"
			if field == "loginId" {
				message = "ログインIDを1〜64文字で入力してください。"
			}
			fields = append(fields, fieldError{field, message})
		}
		reject(c, 422, "VALIDATION_ERROR", "入力内容を確認してください。", fields...)
	case errors.Is(err, service.ErrSession):
		reject(c, 401, "SESSION_REQUIRED", "ログインしてください。")
	case errors.Is(err, service.ErrCredentials):
		reject(c, 401, "INVALID_CREDENTIALS", "ログインIDまたはパスワードが違います。")
	case errors.Is(err, model.ErrOutcomeUnknown):
		reject(c, 503, "SAVE_OUTCOME_UNKNOWN", "ログイン状態を確認してください。")
	default:
		reject(c, 503, "SERVICE_UNAVAILABLE", "現在利用できません。時間を置いてお試しください。")
	}
}

func login(auth *service.Auth) gin.HandlerFunc {
	return func(c *gin.Context) {
		// Only Nginx is published. It replaces X-Real-IP with the connection source.
		source, err := netip.ParseAddr(c.GetHeader("X-Real-IP"))
		if err != nil || len(c.Request.Header.Values("X-Real-IP")) != 1 {
			reject(c, 403, "REQUEST_FORBIDDEN", "接続元を確認できません。")
			return
		}
		source = source.Unmap()
		if wait := auth.RetryAfter(source); wait > 0 {
			authError(c, service.Limited{Wait: wait})
			return
		}
		input, ok := readCredentials(c)
		if !ok {
			reject(c, 400, "INVALID_REQUEST", "入力形式を確認してください。")
			return
		}
		issued, err := auth.Login(c.Request.Context(), source, input, readCookie(c.Request))
		if err != nil {
			authError(c, err)
			return
		}
		setCookie(c, issued.Cookie, int(service.Lifetime/time.Second))
		c.JSON(201, gin.H{"expiresAt": issued.ExpiresAt})
	}
}

func readCredentials(c *gin.Context) (service.Credentials, bool) {
	var input service.Credentials
	r := c.Request
	kind, params, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || kind != "application/json" || len(r.Header.Values("Content-Type")) != 1 ||
		(params["charset"] != "" && params["charset"] != "utf-8" && params["charset"] != "UTF-8") || r.URL.RawQuery != "" {
		return input, false
	}
	// Match the proxy body limit. Decode tokens so duplicate keys, nulls and
	// case variants cannot be silently accepted as valid credentials.
	data, err := io.ReadAll(http.MaxBytesReader(c.Writer, r.Body, 1<<20))
	if err != nil || !utf8.Valid(data) {
		return input, false
	}
	dec := json.NewDecoder(bytes.NewReader(data))
	if start, err := dec.Token(); err != nil || start != json.Delim('{') {
		return input, false
	}
	allowed := map[string]*string{"loginId": &input.LoginID, "password": &input.Password}
	for dec.More() {
		key, err := dec.Token()
		name, ok := key.(string)
		if err != nil || !ok || allowed[name] == nil {
			return input, false
		}
		value, err := dec.Token()
		text, ok := value.(string)
		if err != nil || !ok {
			return input, false
		}
		*allowed[name] = text
		delete(allowed, name)
	}
	if end, err := dec.Token(); err != nil || end != json.Delim('}') {
		return input, false
	}
	_, err = dec.Token()
	return input, err == io.EOF
}

func noInput(c *gin.Context) bool {
	if c.Request.URL.RawQuery != "" || c.Request.ContentLength != 0 {
		reject(c, 400, "INVALID_REQUEST", "入力形式を確認してください。")
		return false
	}
	return true
}

func current(c *gin.Context) {
	if noInput(c) {
		c.JSON(200, gin.H{"expiresAt": c.MustGet("session").(model.Session).ExpiresAt})
	}
}

func logout(auth *service.Auth) gin.HandlerFunc {
	return func(c *gin.Context) {
		if !noInput(c) {
			return
		}
		if err := auth.Logout(c.Request.Context(), c.MustGet("session").(model.Session)); err != nil {
			authError(c, err)
			return
		}
		setCookie(c, "", -1)
		c.Status(204)
	}
}
