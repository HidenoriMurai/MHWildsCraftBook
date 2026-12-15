package repository

import (
	"context"
	"database/sql"
	"errors"
)

func (d Database) CreateOwner(ctx context.Context, loginID, encoded string) error {
	return d.transaction(ctx, func(tx *sql.Tx) error {
		var count int
		if err := tx.QueryRowContext(ctx, "SELECT COUNT(*) FROM users").Scan(&count); err != nil {
			return err
		}
		if count != 0 {
			return errors.New("本人用アカウントは作成済みです")
		}
		// Both concurrent initializations would have to claim the same primary key.
		_, err := tx.ExecContext(ctx, "INSERT INTO users (id, login_id, password_hash) VALUES (1, ?, ?)", loginID, encoded)
		return err
	})
}

func (d Database) RevokeAll(ctx context.Context, loginID string) (int64, error) {
	var count int64
	err := d.transaction(ctx, func(tx *sql.Tx) error {
		var id uint32
		if err := tx.QueryRowContext(ctx, "SELECT id FROM users WHERE login_id = ? FOR UPDATE", loginID).Scan(&id); err != nil {
			return err
		}
		result, err := tx.ExecContext(ctx, "DELETE FROM sessions WHERE user_id = ?", id)
		if err != nil {
			return err
		}
		count, err = result.RowsAffected()
		return err
	})
	return count, err
}
