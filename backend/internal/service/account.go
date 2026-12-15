package service

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/base64"
	"errors"
	"fmt"
	"strings"
	"unicode/utf8"

	"golang.org/x/crypto/argon2"
)

const (
	memoryKiB  = 19 * 1024
	iterations = 2
	threads    = 1
	keySize    = 32
	saltSize   = 16
)

// Accept only the profile we issue. Never allocate memory based on a database value.
var hashPrefix = fmt.Sprintf("$argon2id$v=%d$m=%d,t=%d,p=%d$", argon2.Version, memoryKiB, iterations, threads)

type Credentials struct {
	LoginID  string
	Password string
}

func (c Credentials) InvalidFields() []string {
	var fields []string
	if !utf8.ValidString(c.LoginID) || c.LoginID == "" || utf8.RuneCountInString(c.LoginID) > 64 {
		fields = append(fields, "loginId")
	}
	if !utf8.ValidString(c.Password) || c.Password == "" {
		fields = append(fields, "password")
	}
	return fields
}

func derive(password string, salt []byte) []byte {
	return argon2.IDKey([]byte(password), salt, iterations, memoryKiB, threads, keySize)
}

func encodePassword(password string) string {
	salt := make([]byte, saltSize)
	rand.Read(salt)
	encode := base64.RawStdEncoding.EncodeToString
	return hashPrefix + encode(salt) + "$" + encode(derive(password, salt))
}

func matches(password, encoded string) bool {
	body, ok := strings.CutPrefix(encoded, hashPrefix)
	left, right, split := strings.Cut(body, "$")
	decode := base64.RawStdEncoding.Strict().DecodeString
	salt, saltErr := decode(left)
	key, keyErr := decode(right)
	valid := ok && split && saltErr == nil && keyErr == nil && len(salt) == saltSize && len(key) == keySize
	if !valid {
		// Unknown IDs and unusable records still incur the full comparison cost.
		salt, key = make([]byte, saltSize), make([]byte, keySize)
	}
	return subtle.ConstantTimeCompare(derive(password, salt), key) == 1 && valid
}

// The public API does not receive the account management interface.
type AccountStore interface {
	CreateOwner(ctx context.Context, loginID, encoded string) error
	RevokeAll(ctx context.Context, loginID string) (int64, error)
}

func CreateOwner(ctx context.Context, db AccountStore, input Credentials) error {
	if len(input.InvalidFields()) != 0 {
		return errors.New("本人用アカウントの入力が不正です")
	}
	return db.CreateOwner(ctx, input.LoginID, encodePassword(input.Password))
}
