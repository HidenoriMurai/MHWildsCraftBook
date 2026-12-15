package handler

import (
	"crypto/rand"
	"log/slog"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
)

type failure struct {
	Code    string `json:"code"`
	Message string `json:"message"`
}

func New(logger *slog.Logger) *gin.Engine {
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
					c.JSON(http.StatusInternalServerError, failure{"INTERNAL_ERROR", "処理に失敗しました。"})
				}
			}
			// FullPath is a registered route template. Never log raw URLs or input.
			logger.Info("request", "id", id, "method", c.Request.Method, "route", c.FullPath(),
				"status", c.Writer.Status(), "duration_ms", time.Since(start).Milliseconds())
		}()
		c.Next()
	})
	router.NoRoute(func(c *gin.Context) {
		c.JSON(http.StatusNotFound, failure{"NOT_FOUND", "指定した対象が見つかりません。"})
	})
	return router
}
