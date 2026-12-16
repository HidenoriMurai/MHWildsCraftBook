package config

import (
	"crypto/tls"
	"encoding/pem"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestProduction(t *testing.T) {
	s := httptest.NewTLSServer(nil)
	defer s.Close()
	ca := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: s.Certificate().Raw})
	env := map[string]string{
		"APP_ENV": "production", "PUBLIC_IPV4": "192.0.2.15", "APP_ORIGIN": "https:" + "//192.0.2.15",
		"LOGIN_FAILURE_LIMIT": "5", "LOGIN_WINDOW_MINUTES": "10", "LOGIN_BLOCK_MINUTES": "5",
		"DB_HOST": "mhw-abc123.example.ap-northeast-1.rds.amazonaws.com", "DB_INSTANCE_ID": "mhw-abc123",
		"DB_PORT": "3306", "DB_NAME": "mhw_demo", "DB_CA_FILE": "/etc/mhw/rds-ca.pem",
	}
	get := func(k string) string { return env[k] }
	read := func(path string) ([]byte, error) {
		if path == env["DB_CA_FILE"] {
			return ca, nil
		}
		if path != env["DB_PASSWORD_FILE"] {
			t.Fatal("unexpected path")
		}
		return []byte(strings.Repeat("a", 64)), nil
	}
	for _, role := range []string{"migrate", "account", "api"} {
		env["DB_USER"], env["DB_PASSWORD_FILE"] = "mhw_demo_"+role, "/run/mhw-"+role+"/"+role+"_password"
		c, err := load(role, get, read)
		if err != nil || c.TLS == nil || c.TLS.RootCAs == nil || c.TLS.MinVersion != tls.VersionTLS12 ||
			c.TLS.InsecureSkipVerify || c.TLS.ServerName != c.DBHost || c.Listen != "127.0.0.1:8080" {
			t.Fatalf("production %s: %v", role, err)
		}
	}
	for key, original := range env {
		env[key] = ""
		if _, err := load("api", get, read); err == nil {
			t.Errorf("missing %s", key)
		}
		env[key] = original
	}
	for key, bad := range map[string]string{
		"DB_NAME": "mhw_test", "DB_HOST": "mhw-abc123.test.ap-northeast-1.rds.amazonaws.com.invalid",
		"DB_USER": "mhw_demo_migrate", "DB_INSTANCE_ID": "mhw-xyz123", "PUBLIC_IPV4": "127.0.0.1",
		"DB_PASSWORD_FILE": "/run/secrets/account_password", "APP_ORIGIN": "http:" + "//192.0.2.15",
	} {
		original := env[key]
		env[key] = bad
		if _, err := load("api", get, read); err == nil || strings.Contains(err.Error(), bad) {
			t.Errorf("%s was accepted or disclosed", key)
		}
		env[key] = original
	}
	ca = nil
	if _, err := load("api", get, read); err == nil {
		t.Fatal("missing CA")
	}
}
