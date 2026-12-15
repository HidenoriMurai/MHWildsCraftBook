// Package migrations applies the embedded, forward-only versions.
package migrations

import (
	"context"
	"database/sql"
	"embed"
	"errors"
	"time"

	"github.com/golang-migrate/migrate/v4"
	"github.com/golang-migrate/migrate/v4/database/mysql"
	"github.com/golang-migrate/migrate/v4/source/iofs"
)

//go:embed *.up.sql
var files embed.FS

func Apply(db *sql.DB, schemaOnly bool) error {
	src, err := iofs.New(files, ".")
	if err != nil {
		return err
	}
	defer src.Close()
	// A failed multi-statement seed can have an open transaction. Roll back
	// on the same connection and never return it to a pool for other work.
	db.SetMaxIdleConns(0)
	ctx := context.Background()
	conn, err := db.Conn(ctx)
	if err != nil {
		return err
	}
	defer conn.Close()
	driver, err := mysql.WithConnection(ctx, conn, &mysql.Config{StatementTimeout: 25 * time.Second})
	if err != nil {
		return err
	}
	runner, err := migrate.NewWithInstance("iofs", src, "mysql", driver)
	if err != nil {
		return err
	}
	if schemaOnly {
		err = runner.Steps(1)
	} else {
		err = runner.Up()
	}
	if errors.Is(err, migrate.ErrNoChange) {
		return nil
	}
	if err != nil {
		_, _ = conn.ExecContext(ctx, "ROLLBACK")
	}
	return err
}
