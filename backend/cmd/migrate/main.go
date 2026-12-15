package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/config"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/repository"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/migrations"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(args []string) error {
	cfg, err := config.Load("migrate")
	if err != nil {
		return err
	}
	if len(args) != 1 || (args[0] != "up" && !(cfg.Environment == "test" && args[0] == "test-schema")) {
		return errors.New("migrate up を指定してください")
	}
	db, err := repository.Open(cfg, true)
	if err != nil {
		return errors.New("DBの初期化に失敗しました")
	}
	defer db.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := service.CheckDatabase(ctx, db, cfg.Database); err != nil {
		return err
	}
	if err := migrations.Apply(db.DB, args[0] == "test-schema"); err != nil {
		return fmt.Errorf("移行を中断しました。適用版とデータの状態を確認してください（%w）", repository.ConnectionError(err))
	}
	return nil
}
