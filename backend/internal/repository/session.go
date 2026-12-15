package repository

import (
	"context"
	"database/sql"
	"errors"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

func (d Database) Owner(ctx context.Context, loginID string) (uint32, string, error) {
	var id uint32
	var encoded string
	err := d.QueryRowContext(ctx, "SELECT id, password_hash FROM users WHERE login_id = ?", loginID).Scan(&id, &encoded)
	if errors.Is(err, sql.ErrNoRows) {
		return 0, "", nil
	}
	return id, encoded, err
}

func (d Database) FindSession(ctx context.Context, hash [32]byte) (model.Session, error) {
	s := model.Session{Hash: hash}
	err := d.QueryRowContext(ctx, "SELECT user_id, created_at, expires_at FROM sessions WHERE id_hash = ?", hash[:]).
		Scan(&s.UserID, &s.CreatedAt, &s.ExpiresAt)
	if errors.Is(err, sql.ErrNoRows) {
		return model.Session{}, nil
	}
	return s, err
}

func (d Database) ReplaceSession(ctx context.Context, s model.Session, previous *[32]byte) error {
	return d.transaction(ctx, func(tx *sql.Tx) error {
		if previous != nil {
			_, err := tx.ExecContext(ctx, "DELETE FROM sessions WHERE id_hash = ? AND user_id = ? AND expires_at > ?",
				previous[:], s.UserID, s.CreatedAt)
			if err != nil {
				return err
			}
		}
		_, err := tx.ExecContext(ctx, "INSERT INTO sessions (id_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
			s.Hash[:], s.UserID, s.CreatedAt, s.ExpiresAt)
		return err
	})
}

func (d Database) EndSession(ctx context.Context, hash [32]byte, now time.Time) (bool, error) {
	var count int64
	err := d.transaction(ctx, func(tx *sql.Tx) error {
		res, err := tx.ExecContext(ctx, "DELETE FROM sessions WHERE id_hash = ? AND expires_at > ?", hash[:], now)
		if err != nil {
			return err
		}
		count, err = res.RowsAffected()
		return err
	})
	return count == 1, err
}

func (d Database) transaction(ctx context.Context, write func(*sql.Tx) error) error {
	tx, err := d.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err := write(tx); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return model.ErrOutcomeUnknown
	}
	return nil
}
