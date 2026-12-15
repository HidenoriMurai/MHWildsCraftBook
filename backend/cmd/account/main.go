// Command account is a management-only task. Input comes from a pipe, not flags.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/config"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/repository"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		// Never print errors containing driver data or account input.
		fmt.Fprintln(os.Stderr, "アカウント管理を完了できませんでした。対象環境と登録状態を確認してください。")
		os.Exit(1)
	}
}

func run(args []string) error {
	info, err := os.Stdin.Stat()
	if err != nil || info.Mode()&os.ModeCharDevice != 0 || len(args) != 1 || (args[0] != "create" && args[0] != "revoke-all") {
		return errors.New("管理用スクリプトから実行してください")
	}
	var input service.Credentials
	decoder := json.NewDecoder(os.Stdin)
	decoder.DisallowUnknownFields()
	if decoder.Decode(&input) != nil || decoder.Decode(new(any)) != io.EOF || input.LoginID == "" {
		return errors.New("入力が不正です")
	}
	cfg, err := config.Load("migrate")
	if err != nil {
		return err
	}
	db, err := repository.Open(cfg, false)
	if err != nil {
		return err
	}
	defer db.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := service.CheckDatabase(ctx, db, cfg.Database); err != nil {
		return err
	}
	if args[0] == "create" {
		return service.CreateOwner(ctx, db, input)
	}
	count, err := db.RevokeAll(ctx, input.LoginID)
	if err != nil {
		return err
	}
	fmt.Println(count)
	return nil
}
