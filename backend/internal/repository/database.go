package repository

import (
	"context"
	"crypto/tls"
	"database/sql"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/config"
	"github.com/go-sql-driver/mysql"
)

type Database struct{ *sql.DB }

func Open(cfg config.Config, migration bool) (Database, error) {
	conn := mysql.NewConfig()
	conn.Net, conn.Addr = "tcp", net.JoinHostPort(cfg.DBHost, "3306")
	if cfg.Environment == "production" {
		if cfg.TLS == nil || cfg.TLS.InsecureSkipVerify || cfg.TLS.RootCAs == nil || cfg.DBHost == "" || cfg.TLS.ServerName != cfg.DBHost {
			return Database{}, errors.New("DB TLS 設定を確認してください")
		}
		conn.TLS = cfg.TLS.Clone()
		conn.Params = map[string]string{"time_zone": "'+00:00'"}
	}
	conn.DBName, conn.User, conn.Passwd = cfg.Database, cfg.User, cfg.Password
	// This collation ID does not fit in the handshake's single byte.
	if err := conn.Apply(mysql.Charset("utf8mb4", "utf8mb4_0900_bin")); err != nil {
		return Database{}, err
	}
	conn.ParseTime = true
	conn.MultiStatements = migration
	conn.Timeout, conn.ReadTimeout, conn.WriteTimeout = 5*time.Second, 30*time.Second, 10*time.Second
	conn.Logger = log.New(io.Discard, "", 0)
	driver, err := mysql.NewConnector(conn)
	if err != nil {
		return Database{}, err
	}
	db := sql.OpenDB(driver)
	db.SetMaxOpenConns(5)
	db.SetConnMaxLifetime(3 * time.Minute)
	return Database{db}, nil
}

func (d Database) Identity(ctx context.Context) (name, collation, timezone string, err error) {
	err = d.QueryRowContext(ctx, "SELECT DATABASE(), IF(@@collation_connection = @@collation_database, @@collation_database, ''), @@time_zone").
		Scan(&name, &collation, &timezone)
	if err != nil {
		err = ConnectionError(err)
	}
	return
}

// ConnectionError retains only the diagnostic class. Driver messages can contain credentials.
func ConnectionError(err error) error {
	var server *mysql.MySQLError
	var network net.Error
	var certificate *tls.CertificateVerificationError
	switch {
	case errors.As(err, &certificate):
		return errors.New("DB接続エラー（証明書検証）")
	case errors.As(err, &server):
		return fmt.Errorf("DB接続エラー（MySQL %d）", server.Number)
	case errors.As(err, &network):
		return errors.New("DB接続エラー（ネットワーク）")
	default:
		return errors.New("DB接続エラー（ドライバー）")
	}
}
