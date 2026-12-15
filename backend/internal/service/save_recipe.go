package service

import (
	"context"
	"maps"
	"slices"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

type Formula map[uint32]uint32

// The repository binds these operations to one context and one transaction.
type RecipeTx interface {
	MaterialTx
	WriteFavorite(uint32, uint32, bool) error
	ProductID(uint32) (uint32, error)
	LockItem(uint32) (model.Item, error)
	LockRecipe(uint32) (model.Recipe, error)
	Formulas(uint32) (map[uint32]Formula, error)
	AddItem(string) (uint32, error)
	MarkMaterial(uint32) error
	WriteProduct(model.Item, bool) error
	Touch(model.Item) error
	DropProduct(uint32) error
	DropItem(model.Item) error
	WriteRecipe(model.Recipe) (uint32, error)
	ReplaceLines(uint32, Formula) error
	DeleteRecipe(uint32, uint32) error
}

type selection struct {
	tx      RecipeTx
	items   map[uint32]*model.Item
	created map[string]*model.Item
	touched map[uint32]bool
	current model.Recipe
}

// Discover the original product without locking the recipe out of order.
// Recheck the relationship once the items and then the recipe are locked.
func lock(tx RecipeTx, id uint32, e Edit) (*selection, error) {
	s := &selection{tx: tx, items: map[uint32]*model.Item{}, created: map[string]*model.Item{}, touched: map[uint32]bool{}}
	var original uint32
	var refs []Choice
	if id != 0 {
		var err error
		original, err = tx.ProductID(id)
		if err != nil {
			return nil, err
		}
		s.items[original] = nil
	}
	if e.Product != nil && e.Product.ID != nil {
		refs = append(refs, e.Product.Choice)
	}
	for _, line := range e.Lines {
		if line.ID != nil {
			refs = append(refs, line.Choice)
		}
	}
	for _, ch := range refs {
		s.items[*ch.ID] = nil
	}
	for _, key := range slices.Sorted(maps.Keys(s.items)) {
		item, err := tx.LockItem(key)
		if err != nil {
			return nil, err
		}
		s.items[key] = &item
	}
	if id != 0 {
		row, err := tx.LockRecipe(id)
		if err != nil {
			return nil, err
		}
		if row.Product.ID != original || row.Version != e.RecipeVersion ||
			(e.ProductVersion != nil && s.items[original].Version != *e.ProductVersion) {
			return nil, model.ErrVersion
		}
		row.Product = *s.items[original]
		s.current = row
	}
	for _, ch := range refs {
		if s.items[*ch.ID].Version != *ch.Version {
			return nil, model.ErrVersion
		}
	}
	return s, nil
}

func (s *selection) resolve(ch Choice) (*model.Item, error) {
	if ch.ID != nil {
		return s.items[*ch.ID], nil
	}
	if item := s.created[*ch.Name]; item != nil {
		return item, nil
	}
	id, err := s.tx.AddItem(*ch.Name)
	if err != nil {
		return nil, err
	}
	item := &model.Item{ID: id, Version: 1, Name: *ch.Name}
	s.created[item.Name] = item
	return item, nil
}

func optional(text *string) *string {
	if text != nil && *text == "" {
		return nil
	}
	return text
}

func equal[T comparable](a, b *T) bool {
	return a == b || (a != nil && b != nil && *a == *b)
}

func (s *selection) target(e Edit) (*model.Item, error) {
	if input := e.Product; input != nil {
		item, err := s.resolve(input.Choice)
		if err != nil {
			return nil, err
		}
		key := "product"
		if s.current.ID != 0 {
			key = "replaceProduct"
		}
		if item.ID == s.current.Product.ID {
			return nil, invalid(key)
		}
		if item.CategoryID == nil {
			if input.Category == nil {
				return nil, invalid(key + ".categoryId")
			}
			item.CategoryID, item.Description = input.Category, optional(input.Description)
			if err := s.tx.WriteProduct(*item, true); err != nil {
				return nil, err
			}
		} else if input.Category != nil || input.Description != nil {
			return nil, invalid(key)
		}
		s.touched[item.ID] = true
		return item, nil
	}
	old := s.current.Product
	item := s.items[old.ID]
	if c := e.Changes; c != nil {
		if c.Name != nil && *c.Name != item.Name {
			item.Name = *c.Name
			s.touched[item.ID] = true
		}
		if c.Category != nil {
			item.CategoryID = c.Category
		}
		if c.Description != nil {
			item.Description = optional(c.Description)
		}
		if !equal(old.CategoryID, item.CategoryID) || !equal(old.Description, item.Description) {
			if err := s.tx.WriteProduct(*item, false); err != nil {
				return nil, err
			}
			s.touched[item.ID] = true
		}
	}
	return item, nil
}

func (s *selection) formula(lines []Line) (Formula, error) {
	f := Formula{}
	for _, line := range lines {
		item, err := s.resolve(line.Choice)
		if err != nil {
			return nil, err
		}
		if f[item.ID] != 0 {
			return nil, invalid("ingredients")
		}
		if !item.IsMaterial {
			if err := s.tx.MarkMaterial(item.ID); err != nil {
				return nil, err
			}
			item.IsMaterial = true
			s.touched[item.ID] = true
		}
		f[item.ID] = line.Quantity
	}
	return f, nil
}

func checkDuplicate(id uint32, desired Formula, others map[uint32]Formula) error {
	for other, mix := range others {
		if id != other && maps.Equal(desired, mix) {
			return Duplicate(other)
		}
	}
	return nil
}

// A product with no recipes may still be a material (including a role
// introduced by this very edit). Never drop materials or their sources here.
func (s *selection) detach() error {
	item := s.items[s.current.Product.ID]
	if item.RecipeCount == 1 {
		if err := s.tx.DropProduct(item.ID); err != nil {
			return err
		}
		if !item.IsMaterial {
			delete(s.touched, item.ID)
			return s.tx.DropItem(*item)
		}
	}
	s.touched[item.ID] = true
	return nil
}

func (s *selection) finish() error {
	for _, id := range slices.Sorted(maps.Keys(s.touched)) {
		// Rows created in this transaction start at version 1.
		if item := s.items[id]; item != nil {
			if err := s.tx.Touch(*item); err != nil {
				return err
			}
			item.Version++
		}
	}
	return nil
}

func (s *selection) save(e Edit) (model.Saved, error) {
	var result model.Saved
	target, err := s.target(e)
	if err != nil {
		return result, err
	}
	row := s.current
	move := row.ID != 0 && row.Product.ID != target.ID
	var before, after Formula
	var mixes map[uint32]Formula
	if row.ID != 0 && (e.Lines != nil || move) {
		mixes, err = s.tx.Formulas(row.Product.ID)
		if err != nil {
			return result, err
		}
		before = mixes[row.ID]
		if len(before) == 0 {
			return result, model.ErrNotFound
		}
		after = before
	}
	if e.Lines != nil {
		after, err = s.formula(e.Lines)
		if err != nil {
			return result, err
		}
	}
	changed := !maps.Equal(before, after)
	if changed || move {
		if move || row.ID == 0 {
			mixes, err = s.tx.Formulas(target.ID)
			if err != nil {
				return result, err
			}
		}
		if err := checkDuplicate(row.ID, after, mixes); err != nil {
			return result, err
		}
		s.touched[target.ID] = true
	}
	row.Product = *target
	if e.Output != nil {
		row.Output = *e.Output
	}
	if e.Memo != nil {
		row.Memo = optional(e.Memo)
	}
	if changed || move || row.Output != s.current.Output || !equal(row.Memo, s.current.Memo) {
		row.ID, err = s.tx.WriteRecipe(row)
		if err != nil {
			return result, err
		}
		row.Version++
	}
	if changed {
		if err := s.tx.ReplaceLines(row.ID, after); err != nil {
			return result, err
		}
	}
	if move {
		if err := s.detach(); err != nil {
			return result, err
		}
	}
	if err := s.finish(); err != nil {
		return result, err
	}
	return model.Saved{ID: row.ID, Version: row.Version, ProductID: target.ID, ProductVersion: target.Version}, nil
}

func (b *Book) Save(ctx context.Context, id uint32, e Edit) (model.Saved, error) {
	var saved model.Saved
	if err := e.validate(id == 0); err != nil {
		return saved, err
	}
	err := b.db.Change(ctx, func(tx RecipeTx) error {
		s, err := lock(tx, id, e)
		if err != nil {
			return err
		}
		saved, err = s.save(e)
		return err
	})
	if err != nil {
		return model.Saved{}, err
	}
	return saved, nil
}

func (b *Book) Delete(ctx context.Context, id, version, productVersion uint32) error {
	if id == 0 || version == 0 || productVersion == 0 {
		return invalid("version")
	}
	return b.db.Change(ctx, func(tx RecipeTx) error {
		s, err := lock(tx, id, Edit{RecipeVersion: version, ProductVersion: &productVersion})
		if err != nil {
			return err
		}
		if err := tx.DeleteRecipe(id, version); err != nil {
			return err
		}
		if err := s.detach(); err != nil {
			return err
		}
		return s.finish()
	})
}
