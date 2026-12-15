package service

import (
	"context"
	"errors"
)

type Database interface {
	Identity(context.Context) (name, collation, timezone string, err error)
}

func CheckDatabase(ctx context.Context, db Database, expected string) error {
	name, collation, timezone, err := db.Identity(ctx)
	if err != nil {
		return err
	}
	if name != expected || collation != "utf8mb4_0900_bin" || timezone != "+00:00" {
		return errors.New("DB名、照合順序、タイムゾーンを確認してください")
	}
	return nil
}
