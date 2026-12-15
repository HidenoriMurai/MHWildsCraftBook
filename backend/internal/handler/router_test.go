package handler

import (
	"bytes"
	"encoding/json"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/gin-gonic/gin"
)

func TestResponses(t *testing.T) {
	var logs bytes.Buffer
	r := New(slog.New(slog.NewJSONHandler(&logs, nil)), "test-origin", nil, nil)
	r.GET("/fail", func(*gin.Context) { panic("private-value") })
	r.GET("/started", func(c *gin.Context) {
		c.String(200, "done")
		panic("private-value")
	})
	ids := map[string]bool{}
	for _, tc := range []struct {
		path   string
		status int
		code   string
	}{
		{"/api/v1", 404, "NOT_FOUND"},
		{"/api/v1/private-value", 404, "NOT_FOUND"},
		{"/fail", 500, "INTERNAL_ERROR"},
		{"/started", 200, ""},
	} {
		w := httptest.NewRecorder()
		req := httptest.NewRequest(http.MethodGet, tc.path+"?q=private-value", nil)
		req.Header.Set("X-Request-ID", "private-value")
		r.ServeHTTP(w, req)
		id := w.Header().Get("X-Request-ID")
		if w.Code != tc.status || w.Header().Get("Cache-Control") != "no-store" ||
			id == "" || ids[id] || !strings.Contains(logs.String(), id) {
			t.Fatal("status, headers or request log mismatch")
		}
		ids[id] = true
		if strings.Contains(w.Body.String()+logs.String(), "private-value") {
			t.Fatal("private data exposed")
		}
		if tc.code == "" {
			if w.Body.String() != "done" {
				t.Fatal("second response appended")
			}
			continue
		}
		var body failure
		if json.Unmarshal(w.Body.Bytes(), &body) != nil || body.Code != tc.code || body.Message == "" {
			t.Fatal("invalid error response")
		}
	}
}
