package main

import (
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/config"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/handler"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/repository"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

func main() {
	if len(os.Args) == 2 && os.Args[1] == "check" {
		if !probe() {
			os.Exit(1)
		}
		return
	}
	gin.SetMode(gin.ReleaseMode)
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	if err := serve(logger); err != nil {
		logger.Error(err.Error())
		os.Exit(1)
	}
}

func serve(logger *slog.Logger) error {
	cfg, err := config.Load("api")
	if err != nil {
		return err
	}
	db, err := repository.Open(cfg, false)
	if err != nil {
		return errors.New("DBの初期化に失敗しました")
	}
	defer db.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := service.CheckDatabase(ctx, db, cfg.Database); err != nil {
		return err
	}
	server := http.Server{
		Addr: cfg.Listen, Handler: handler.New(logger, cfg.Origin, service.NewAuth(db, cfg.Login), service.NewBook(db)),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second,
		WriteTimeout: 30 * time.Second, IdleTimeout: time.Minute,
	}
	if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		return errors.New("APIの起動に失敗しました")
	}
	return nil
}

// Probe the real protected route without credentials.
func probe() bool {
	endpoint := url.URL{Scheme: "http", Host: "127.0.0.1:8080", Path: "/api/v1/session"}
	client := http.Client{Timeout: 3 * time.Second}
	res, err := client.Get(endpoint.String())
	if err != nil {
		return false
	}
	defer res.Body.Close()
	var body struct{ Code string }
	return res.StatusCode == http.StatusUnauthorized && res.Header.Get("X-Request-ID") != "" &&
		res.Header.Get("Cache-Control") == "no-store" &&
		json.NewDecoder(res.Body).Decode(&body) == nil && body.Code == "SESSION_REQUIRED"
}
