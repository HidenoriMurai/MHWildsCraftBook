package repository

import (
	"errors"
	"strings"
	"testing"

	"github.com/go-sql-driver/mysql"
)

func TestConnectionError(t *testing.T) {
	if strings.Contains(ConnectionError(errors.New("private")).Error(), "private") {
		t.Fatal("raw error exposed")
	}
	err := ConnectionError(&mysql.MySQLError{Number: 1044, Message: "private"})
	if !strings.Contains(err.Error(), "1044") || strings.Contains(err.Error(), "private") {
		t.Fatal("missing diagnostic or raw error exposed")
	}
}
