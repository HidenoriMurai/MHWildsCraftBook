package model

import (
	"errors"
	"time"
)

type LoginPolicy struct {
	Limit    int
	Window   time.Duration
	Cooldown time.Duration
}

// Session contains only the database representation, never the browser cookie.
type Session struct {
	Hash      [32]byte
	UserID    uint32
	CreatedAt time.Time
	ExpiresAt time.Time
}

var ErrOutcomeUnknown = errors.New("保存の確定結果を確認できません")
