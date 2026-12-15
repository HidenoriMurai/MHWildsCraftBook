package service

import (
	"context"
	"errors"
	"maps"
	"strings"
	"testing"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

func ptr[T any](x T) *T { return &x }

type sampleBook struct {
	BookStore
	RecipeTx
	items            map[uint32]model.Item
	row              model.Recipe
	mixes            map[uint32]Formula
	dropped, deleted bool
	touches          map[uint32]int
	added            []string
	materials        []uint32
	products         []model.Item
	removed          []uint32
}

func sample() *sampleBook {
	item := model.Item{ID: 2, Name: "回復薬", Version: 3, CategoryID: ptr(uint32(1)), RecipeCount: 1, IsMaterial: true}
	return &sampleBook{
		items: map[uint32]model.Item{2: item, 7: {ID: 7, Name: "薬草", Version: 1, IsMaterial: true}},
		row:   model.Recipe{ID: 1, Version: 1, Product: item, Output: 1, Favorite: true},
		mixes: map[uint32]Formula{1: {7: 1}}, touches: map[uint32]int{},
	}
}
func (s *sampleBook) Change(_ context.Context, f func(RecipeTx) error) error { return f(s) }
func (s *sampleBook) ProductID(uint32) (uint32, error)                       { return s.row.Product.ID, nil }
func (s *sampleBook) LockItem(id uint32) (model.Item, error) {
	v, ok := s.items[id]
	if !ok {
		return v, model.ErrNotFound
	}
	return v, nil
}
func (s *sampleBook) LockRecipe(uint32) (model.Recipe, error)     { return s.row, nil }
func (s *sampleBook) Formulas(uint32) (map[uint32]Formula, error) { return s.mixes, nil }
func (s *sampleBook) Touch(i model.Item) error                    { s.touches[i.ID]++; return nil }
func (s *sampleBook) WriteRecipe(r model.Recipe) (uint32, error) {
	s.row = r
	if r.ID == 0 {
		return 13, nil
	}
	return r.ID, nil
}
func (s *sampleBook) ReplaceLines(id uint32, f Formula) error { s.mixes[id] = f; return nil }
func (s *sampleBook) DeleteRecipe(uint32, uint32) error       { s.deleted = true; return nil }
func (s *sampleBook) DropProduct(uint32) error                { s.dropped = true; return nil }
func (s *sampleBook) DropItem(item model.Item) error {
	if item.IsMaterial {
		return errors.New("must retain material")
	}
	s.removed = append(s.removed, item.ID)
	return nil
}
func (s *sampleBook) WriteProduct(i model.Item, _ bool) error {
	s.products = append(s.products, i)
	return nil
}
func (s *sampleBook) AddItem(name string) (uint32, error) {
	for _, item := range s.items {
		if item.Name == name {
			return 0, model.ErrName
		}
	}
	s.added = append(s.added, name)
	return 20 + uint32(len(s.added)), nil
}
func (s *sampleBook) MarkMaterial(id uint32) error {
	s.materials = append(s.materials, id)
	return nil
}

func ref(id, version uint32) Choice { return Choice{ID: &id, Version: &version} }
func TestAlternateAndDuplicates(t *testing.T) {
	db := sample()
	book := NewBook(db)
	e := Edit{Product: &ProductInput{Choice: ref(2, 3)}, Output: ptr(uint32(3)), Memo: ptr("別メモ"), Lines: []Line{{ref(7, 1), 1}}}
	if _, err := book.Save(t.Context(), 0, e); err != Duplicate(1) {
		t.Fatalf("duplicate %v", err)
	}
	e.Lines[0].Quantity = 2
	got, err := book.Save(t.Context(), 0, e)
	if err != nil || got.ID != 13 || got.Version != 1 || got.ProductVersion != 4 || db.touches[7] != 0 ||
		!maps.Equal(db.mixes[13], Formula{7: 2}) {
		t.Fatalf("alternate %#v %v", got, err)
	}
	if checkDuplicate(1, Formula{7: 1}, db.mixes) != nil || checkDuplicate(13, Formula{7: 1}, db.mixes) != Duplicate(1) {
		t.Fatal("exclude only current recipe")
	}
}
func TestVersionsAndDelete(t *testing.T) {
	for _, tc := range []struct {
		edit   Edit
		rv, pv uint32
	}{
		{Edit{RecipeVersion: 1, Memo: ptr("メモ")}, 2, 3},
		{Edit{RecipeVersion: 1, Output: ptr(uint32(1))}, 1, 3},
		{Edit{RecipeVersion: 1, ProductVersion: ptr(uint32(3)), Changes: &ProductInput{Name: ptr("改名")}}, 1, 4},
		{Edit{RecipeVersion: 1, ProductVersion: ptr(uint32(3)), Changes: &ProductInput{Name: ptr("改名")}, Lines: []Line{{ref(7, 1), 2}}}, 2, 4},
	} {
		db := sample()
		got, err := NewBook(db).Save(t.Context(), 1, tc.edit)
		if err != nil || got.Version != tc.rv || got.ProductVersion != tc.pv || db.touches[2] > 1 || db.touches[7] != 0 {
			t.Fatalf("versions %#v %v", got, err)
		}
	}
	db := sample()
	book := NewBook(db)
	if err := book.Delete(t.Context(), 1, 1, 2); err != model.ErrVersion || db.deleted {
		t.Fatal("stale deletion")
	}
	if err := book.Delete(t.Context(), 1, 1, 3); err != nil || !db.deleted || !db.dropped || db.touches[2] != 1 {
		t.Fatal("must preserve the material")
	}
}
func TestValidationAndStaleReference(t *testing.T) {
	e := Edit{RecipeVersion: 1, ProductVersion: ptr(uint32(3)), Lines: []Line{{ref(7, 2), 1}}}
	if _, err := NewBook(sample()).Save(t.Context(), 1, e); err != model.ErrVersion {
		t.Fatal("stale material")
	}
	for _, n := range []int{0, 1, 99, 100, 101} {
		name := " " + strings.Repeat("名", n) + " "
		if (cleanName(&name, "name") == nil) != (n >= 1 && n <= 100) {
			t.Fatal(n)
		}
	}
	for _, n := range []int{65534, 65535, 65536} {
		text := "薬" + strings.Repeat("a", n-3)
		if (cleanText(&text, "memo") == nil) != (n <= 65535) {
			t.Fatal(n)
		}
	}
	for _, lines := range [][]Line{{}, {{ref(7, 1), 0}}, {{ref(7, 1), 1}, {ref(7, 1), 2}},
		{{Choice{Name: ptr("素材")}, 1}, {Choice{Name: ptr(" 素材 ")}, 1}}} {
		e.Lines = lines
		if e.validate(false) == nil {
			t.Fatal("bad lines accepted")
		}
	}
}

func TestSharedNewItemAndMaterial(t *testing.T) {
	db := sample()
	e := Edit{Product: &ProductInput{Choice: Choice{Name: ptr(" 新規 ")}, Category: ptr(uint32(5))},
		Output: ptr(uint32(1)), Lines: []Line{{Choice{Name: ptr("新規")}, 2}, {Choice{Name: ptr("別素材")}, 1}}}
	got, err := NewBook(db).Save(t.Context(), 0, e)
	if err != nil || got.ProductVersion != 1 || got.Version != 1 || got.ProductID != 21 || len(db.added) != 2 ||
		len(db.products) != 1 || len(db.materials) != 2 || len(db.touches) != 0 ||
		!maps.Equal(db.mixes[13], Formula{21: 2, 22: 1}) {
		t.Fatalf("shared item %#v %v", got, err)
	}
}

func TestNewMaterialConflictStopsSave(t *testing.T) {
	db := sample()
	e := Edit{Product: &ProductInput{Choice: ref(2, 3)}, Output: ptr(uint32(1)),
		Lines: []Line{{Choice{Name: ptr("一時素材")}, 1}, {Choice{Name: ptr("薬草")}, 1}}}
	got, err := NewBook(db).Save(t.Context(), 0, e)
	if !errors.Is(err, model.ErrName) || got.ID != 0 || len(db.added) != 1 || len(db.mixes) != 1 || len(db.touches) != 0 {
		t.Fatal("name conflict must abort the transaction")
	}
}

func TestReplaceAndRetainOriginal(t *testing.T) {
	for _, tc := range []struct {
		count                           int
		material, dropProduct, dropName bool
	}{
		{2, false, false, false}, {1, true, true, false}, {1, false, true, true},
	} {
		db := sample()
		item := db.items[2]
		item.RecipeCount, item.IsMaterial = tc.count, tc.material
		db.items[2] = item
		db.items[8] = model.Item{ID: 8, Version: 4, CategoryID: ptr(uint32(1)), RecipeCount: 1}
		e := Edit{RecipeVersion: 1, ProductVersion: ptr(uint32(3)), Product: &ProductInput{Choice: ref(8, 4)}}
		got, err := NewBook(db).Save(t.Context(), 1, e)
		if err != nil || got.ID != 1 || got.ProductID != 8 || got.ProductVersion != 5 || got.Version != 2 ||
			!db.row.Favorite || db.dropped != tc.dropProduct || (len(db.removed) > 0) != tc.dropName ||
			(db.touches[2] == 1) == tc.dropName || db.touches[8] != 1 {
			t.Fatalf("replacement %#v: %#v %v", tc, got, err)
		}
	}
}

func TestPromotionAndUnorderedFormula(t *testing.T) {
	db := sample()
	db.items[9] = model.Item{ID: 9, Version: 1, CategoryID: ptr(uint32(1)), RecipeCount: 1}
	e := Edit{Product: &ProductInput{Choice: ref(7, 1), Category: ptr(uint32(2))}, Output: ptr(uint32(1)),
		Lines: []Line{{ref(9, 1), 1}}}
	result, err := NewBook(db).Save(t.Context(), 0, e)
	if err != nil || result.ProductID != 7 || len(db.materials) != 1 || db.materials[0] != 9 || len(db.products) != 1 ||
		db.products[0].ID != 7 || !maps.Equal(db.touches, map[uint32]int{7: 1, 9: 1}) {
		t.Fatalf("role promotion %#v %v", result, err)
	}
	if checkDuplicate(0, Formula{6: 1, 2: 1}, map[uint32]Formula{2: {2: 1, 6: 1}}) != Duplicate(2) {
		t.Fatal("order must not change the formula")
	}
	for _, e := range []Edit{
		{RecipeVersion: 2, Memo: ptr("古い版")},
		{RecipeVersion: 1, ProductVersion: ptr(uint32(1)), Changes: &ProductInput{Name: ptr("古い版")}},
	} {
		if _, err := NewBook(sample()).Save(t.Context(), 1, e); !errors.Is(err, model.ErrVersion) {
			t.Fatal("stale version")
		}
	}
}
