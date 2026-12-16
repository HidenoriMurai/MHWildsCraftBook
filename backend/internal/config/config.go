// Package config validates the runtime settings before opening a connection.
package config

import (
	"crypto/tls"
	"crypto/x509"
	"errors"
	"net/netip"
	"net/url"
	"os"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

var (
	instanceName = regexp.MustCompile("^mhw-[a-z0-9]{6,20}$")
	rdsEndpoint  = regexp.MustCompile("^mhw-[a-z0-9]{6,20}[.][a-z0-9]+[.]ap-northeast-1[.]rds[.]amazonaws[.]com$")
)

type Config struct {
	Environment string
	Origin      string
	Database    string
	DBHost      string
	Listen      string
	TLS         *tls.Config
	User        string
	Password    string
	Login       model.LoginPolicy
}

func Load(role string) (Config, error) {
	return load(role, os.Getenv, os.ReadFile)
}

func load(role string, get func(string) string, read func(string) ([]byte, error)) (Config, error) {
	cfg := Config{DBHost: "db", Listen: ":8080"}
	cfg.Environment = get("APP_ENV")
	var host string
	switch cfg.Environment {
	case "development":
		cfg.Database, host = "mhw_dev", "localhost:8443"
	case "test":
		cfg.Database, host = "mhw_test", "nginx"
	case "production":
		cfg.Database, cfg.Listen = "mhw_demo", "127.0.0.1:8080"
		cfg.DBHost = get("DB_HOST")
		instance := get("DB_INSTANCE_ID")
		if !instanceName.MatchString(instance) || !strings.HasPrefix(cfg.DBHost, instance+".") || !rdsEndpoint.MatchString(cfg.DBHost) {
			return Config{}, errors.New("DB_HOST と DB_INSTANCE_ID を確認してください")
		}
		if role == "api" {
			host = get("PUBLIC_IPV4")
			ip, err := netip.ParseAddr(host)
			if err != nil || !ip.Is4() || !ip.IsGlobalUnicast() || ip.IsPrivate() {
				return Config{}, errors.New("PUBLIC_IPV4 が不正です")
			}
		}
	default:
		return Config{}, errors.New("APP_ENV が不正です")
	}
	if role == "account" && cfg.Environment != "production" {
		role = "migrate"
	}
	if role != "api" && role != "migrate" && role != "account" {
		return Config{}, errors.New("DBの用途が不正です")
	}
	if role == "api" {
		cfg.Origin = get("APP_ORIGIN")
		origin := url.URL{Scheme: "https", Host: host}
		if cfg.Origin != origin.String() {
			return Config{}, errors.New("APP_ORIGIN が環境と一致しません")
		}
		var limits [3]uint64
		for i, key := range []string{"LOGIN_FAILURE_LIMIT", "LOGIN_WINDOW_MINUTES", "LOGIN_BLOCK_MINUTES"} {
			value, err := strconv.ParseUint(get(key), 10, 16)
			if err != nil || value == 0 {
				return Config{}, errors.New(key + " に正の整数を指定してください")
			}
			limits[i] = value
		}
		cfg.Login = model.LoginPolicy{
			Limit:    int(limits[0]),
			Window:   time.Duration(limits[1]) * time.Minute,
			Cooldown: time.Duration(limits[2]) * time.Minute,
		}
	}
	cfg.User = cfg.Database + "_" + role
	path := "/run/secrets/" + role + "_password"
	if cfg.Environment == "production" {
		path = "/run/mhw-" + role + "/" + role + "_password"
	}
	for key, expected := range map[string]string{
		"DB_HOST": cfg.DBHost, "DB_PORT": "3306", "DB_NAME": cfg.Database,
		"DB_USER": cfg.User, "DB_PASSWORD_FILE": path,
	} {
		if get(key) != expected {
			return Config{}, errors.New(key + " が環境または用途と一致しません")
		}
	}
	if cfg.Environment == "production" {
		ca := get("DB_CA_FILE")
		if ca != "/etc/mhw/rds-ca.pem" {
			return Config{}, errors.New("DB_CA_FILE を確認してください")
		}
		data, err := read(ca)
		roots := x509.NewCertPool()
		if err != nil || !roots.AppendCertsFromPEM(data) {
			return Config{}, errors.New("DB_CA_FILE を読み込めません")
		}
		cfg.TLS = &tls.Config{ServerName: cfg.DBHost, RootCAs: roots, MinVersion: tls.VersionTLS12}
	}
	password, err := read(path)
	if err != nil || !regexp.MustCompile("^[0-9a-f]{64}$").Match(password) {
		return Config{}, errors.New("DB_PASSWORD_FILE を確認してください")
	}
	cfg.Password = string(password)
	return cfg, nil
}
