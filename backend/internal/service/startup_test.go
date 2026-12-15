package service

import (
	"context"
	"errors"
	"testing"
)

type identity struct {
	name, collation, zone string
	err                   error
}

func (i identity) Identity(context.Context) (string, string, string, error) {
	return i.name, i.collation, i.zone, i.err
}

func TestCheckDatabase(t *testing.T) {
	good := identity{"mhw_test", "utf8mb4_0900_bin", "+00:00", nil}
	if err := CheckDatabase(t.Context(), good, good.name); err != nil {
		t.Fatal(err)
	}
	for _, db := range []identity{
		{"mhw_dev", good.collation, good.zone, nil},
		{good.name, "wrong", good.zone, nil},
		{good.name, good.collation, "+09:00", nil},
		{err: errors.New("connection failed")},
	} {
		if err := CheckDatabase(t.Context(), db, good.name); err == nil {
			t.Fatal("database mismatch accepted")
		}
	}
}
