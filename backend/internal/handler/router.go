package handler

import (
	"crypto/rand"
	"log/slog"
	"net/http"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

type failure struct {
	Code    string       `json:"code"`
	Message string       `json:"message"`
	Fields  []fieldError `json:"fields,omitempty"`
}

type fieldError struct {
	Field   string `json:"field"`
	Message string `json:"message"`
}

func reject(c *gin.Context, status int, code, message string, fields ...fieldError) {
	c.Set("errorCode", code)
	c.AbortWithStatusJSON(status, failure{code, message, fields})
}

func New(logger *slog.Logger, origin string, auth *service.Auth, book *service.Book) *gin.Engine {
	router := gin.New()
	router.RedirectTrailingSlash = false
	router.Use(func(c *gin.Context) {
		id := rand.Text()
		start := time.Now()
		c.Header("X-Request-ID", id)
		c.Header("Cache-Control", "no-store")
		defer func() {
			if recover() != nil {
				c.Abort()
				if !c.Writer.Written() {
					reject(c, http.StatusInternalServerError, "INTERNAL_ERROR", "処理に失敗しました。")
				}
			}
			// FullPath is a registered route template. Never log raw URLs or input.
			logger.Info("request", "id", id, "method", c.Request.Method, "route", c.FullPath(), "code", c.GetString("errorCode"),
				"status", c.Writer.Status(), "duration_ms", time.Since(start).Milliseconds())
		}()
		c.Next()
	})
	router.NoRoute(func(c *gin.Context) {
		reject(c, http.StatusNotFound, "NOT_FOUND", "指定した対象が見つかりません。")
	})
	api := router.Group("/api/v1", sameOrigin(origin))
	api.POST("/session", login(auth))
	protected := api.Group("", requireSession(auth))
	protected.GET("/session", current)
	protected.DELETE("/session", logout(auth))
	registerRecipes(protected, book)
	return router
}
