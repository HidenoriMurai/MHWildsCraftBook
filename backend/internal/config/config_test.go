package config

import (
	"errors"
	"strings"
	"testing"
)

func TestSettings(t *testing.T) {
	env := map[string]string{
		"APP_ENV": "test", "APP_ORIGIN": "https:" + "//nginx",
		"LOGIN_FAILURE_LIMIT": "5", "LOGIN_WINDOW_MINUTES": "10", "LOGIN_BLOCK_MINUTES": "5",
		"DB_HOST": "db", "DB_PORT": "3306", "DB_NAME": "mhw_test",
		"DB_USER": "mhw_test_api", "DB_PASSWORD_FILE": "/run/secrets/api_password",
	}
	get := func(key string) string { return env[key] }
	read := func(path string) ([]byte, error) {
		if path != env["DB_PASSWORD_FILE"] {
			t.Fatal("unexpected secret")
		}
		return []byte(strings.Repeat("a", 64)), nil
	}
	if cfg, err := load("api", get, read); err != nil || cfg.Database != "mhw_test" {
		t.Fatal("valid API settings rejected")
	}
	for key, original := range env {
		for _, value := range []string{"", "0", "-1", "65536", "unexpected-value"} {
			env[key] = value
			_, err := load("api", get, func(string) ([]byte, error) {
				t.Fatal("invalid configuration reached file read")
				return nil, nil
			})
			if err == nil || !strings.Contains(err.Error(), key) || strings.Contains(err.Error(), "unexpected-value") {
				t.Errorf("invalid %s accepted or exposed", key)
			}
		}
		env[key] = original
	}
	if _, err := load("migrate", get, read); err == nil {
		t.Fatal("API settings accepted for migration")
	}
	env["DB_USER"], env["DB_PASSWORD_FILE"] = "mhw_test_migrate", "/run/secrets/migrate_password"
	if _, err := load("migrate", get, read); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []func(string) ([]byte, error){
		func(string) ([]byte, error) { return nil, errors.New("private-path") },
		func(string) ([]byte, error) { return []byte("invalid"), nil },
	} {
		if _, err := load("migrate", get, bad); err == nil || strings.Contains(err.Error(), "private-path") {
			t.Fatal("invalid credential accepted or exposed")
		}
	}
}
