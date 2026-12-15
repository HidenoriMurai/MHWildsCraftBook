package service

import (
	"context"
	"errors"
	"strings"
	"testing"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

type materialBook struct {
	*sampleBook
	used, droppedMaterial, wroteStar bool
	sources                          map[uint32]model.Source
	filter                           model.RecipeFilter
}

func (m *materialBook) Change(_ context.Context, f func(RecipeTx) error) error { return f(m) }
func (m *materialBook) MaterialUsed(uint32) (bool, error)                      { return m.used, nil }
func (m *materialBook) DropMaterial(uint32) error                              { m.droppedMaterial = true; return nil }
func (m *materialBook) WriteFavorite(_ uint32, _ uint32, favorite bool) error {
	m.wroteStar, m.row.Favorite = true, favorite
	return nil
}
func (m *materialBook) Source(_ uint32, key uint32) (model.Source, error) {
	if src, ok := m.sources[key]; ok {
		return src, nil
	}
	return model.Source{}, model.ErrNotFound
}
func (m *materialBook) WriteSource(_ uint32, src model.Source) (uint32, error) {
	if src.ID == 0 {
		src.ID = 19
	}
	m.sources[src.ID] = src
	return src.ID, nil
}
func (m *materialBook) DeleteSource(_ uint32, key uint32) error {
	delete(m.sources, key)
	return nil
}
func (m *materialBook) Recipes(_ context.Context, f model.RecipeFilter) (model.RecipeList, error) {
	m.filter = f
	return model.RecipeList{}, nil
}

func TestSearchAndFavorite(t *testing.T) {
	m := &materialBook{sampleBook: sample()}
	b, ctx := NewBook(m), t.Context()
	if _, err := b.Recipes(ctx, model.RecipeFilter{Query: "　回復薬 "}); err != nil || m.filter.Query != "回復薬" || m.filter.Sort != "number" {
		t.Fatal("default filter", err)
	}
	if _, err := b.SetFavorite(ctx, 1, 1, ptr(true)); err != nil || m.wroteStar {
		t.Fatal("same value", err)
	}
	if _, err := b.SetFavorite(ctx, 1, 2, ptr(true)); !errors.Is(err, model.ErrVersion) || m.wroteStar {
		t.Fatal("stale value", err)
	}
	result, err := b.SetFavorite(ctx, 1, 1, ptr(false))
	if err != nil || !m.wroteStar || result.Version != 2 || result.Favorite || len(m.touches) != 0 {
		t.Fatal("unfavorite", err)
	}
}

func TestDropOnlyUnusedMaterial(t *testing.T) {
	for _, id := range []uint32{2, 7} {
		m := &materialBook{sampleBook: sample(), used: true}
		b, version := NewBook(m), m.items[id].Version
		if err := b.DeleteMaterial(t.Context(), id, version); !errors.Is(err, model.ErrMaterialInUse) || m.droppedMaterial {
			t.Fatal("in use", err)
		}
		m.used = false
		if err := b.DeleteMaterial(t.Context(), id, version); err != nil || !m.droppedMaterial {
			t.Fatal("unused", err)
		}
		if id == 2 && (len(m.removed) != 0 || m.touches[2] != 1) || id == 7 && (len(m.removed) != 1 || len(m.touches) != 0) {
			t.Fatal("wrong remaining roles")
		}
	}
}

func TestSourceFields(t *testing.T) {
	for _, n := range []int{0, 1, 100, 101} {
		field := strings.Repeat("名", n)
		_, err := (SourceInput{Field: &field}).normalized(0)
		if (err == nil) != (n >= 1 && n <= 100) {
			t.Fatal("field length", n)
		}
	}
	for _, n := range []int{65534, 65535, 65536} {
		note := "薬" + strings.Repeat("a", n-3)
		_, err := (SourceInput{Note: &note}).normalized(0)
		if (err == nil) != (n <= 65535) {
			t.Fatal("note bytes", n)
		}
	}
	if _, err := (SourceInput{Note: ptr("　 "), Field: ptr(" ")}).normalized(0); err == nil {
		t.Fatal("empty source")
	}
}

func TestSourceOnlyChangesParent(t *testing.T) {
	m := &materialBook{sampleBook: sample(), sources: map[uint32]model.Source{5: {ID: 5, Note: ptr("元のメモ")}}}
	b, ctx := NewBook(m), t.Context()
	if _, err := b.SaveSource(ctx, 2, 5, SourceInput{Version: 2, Note: ptr("別")}); !errors.Is(err, model.ErrVersion) || len(m.touches) > 0 {
		t.Fatal("stale write", err)
	}
	v, err := b.SaveSource(ctx, 2, 5, SourceInput{Version: 3, Note: ptr(" 元のメモ ")})
	if err != nil || v.Version != 3 || len(m.touches) > 0 {
		t.Fatal("no-op", err)
	}
	v, err = b.SaveSource(ctx, 2, 0, SourceInput{Version: 3, Area: ptr(uint32(0))})
	if err != nil || v.Version != 4 || m.touches[2] != 1 || v.Source.ID != 19 || *v.Source.Area != 0 || len(m.sources) != 2 {
		t.Fatal("add", err)
	}
	if err := b.DeleteSource(ctx, 2, 3, 99); !errors.Is(err, model.ErrNotFound) || m.touches[2] != 1 {
		t.Fatal("unrelated source", err)
	}
	if err := b.DeleteSource(ctx, 2, 3, 19); err != nil || m.touches[2] != 2 || len(m.sources) != 1 || *m.sources[5].Note != "元のメモ" {
		t.Fatal("delete", err)
	}
}
