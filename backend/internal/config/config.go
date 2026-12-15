// Package config validates the local Compose settings before opening a connection.
package config

import (
	"errors"
	"net/url"
	"os"
	"regexp"
)

type Config struct {
	Environment string
	Origin      string
	Database    string
	User        string
	Password    string
}

func Load(role string) (Config, error) {
	return load(role, os.Getenv, os.ReadFile)
}

func load(role string, get func(string) string, read func(string) ([]byte, error)) (Config, error) {
	var cfg Config
	cfg.Environment = get("APP_ENV")
	var host string
	switch cfg.Environment {
	case "development":
		cfg.Database, host = "mhw_dev", "localhost:8443"
	case "test":
		cfg.Database, host = "mhw_test", "nginx"
	default:
		return Config{}, errors.New("APP_ENV が不正です")
	}
	if role != "api" && role != "migrate" {
		return Config{}, errors.New("DBの用途が不正です")
	}
	if role == "api" {
		cfg.Origin = get("APP_ORIGIN")
		origin := url.URL{Scheme: "https", Host: host}
		if cfg.Origin != origin.String() {
			return Config{}, errors.New("APP_ORIGIN が環境と一致しません")
		}
	}
	cfg.User = cfg.Database + "_" + role
	path := "/run/secrets/" + role + "_password"
	for key, expected := range map[string]string{
		"DB_HOST": "db", "DB_PORT": "3306", "DB_NAME": cfg.Database,
		"DB_USER": cfg.User, "DB_PASSWORD_FILE": path,
	} {
		if get(key) != expected {
			return Config{}, errors.New(key + " が環境または用途と一致しません")
		}
	}
	password, err := read(path)
	if err != nil || !regexp.MustCompile("^[0-9a-f]{64}$").Match(password) {
		return Config{}, errors.New("DB_PASSWORD_FILE を確認してください")
	}
	cfg.Password = string(password)
	return cfg, nil
}
