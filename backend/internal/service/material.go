package service

import (
	"context"
	"strings"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

type MaterialTx interface {
	MaterialUsed(uint32) (bool, error)
	DropMaterial(uint32) error
	Source(uint32, uint32) (model.Source, error)
	WriteSource(uint32, model.Source) (uint32, error)
	DeleteSource(uint32, uint32) error
}

func (b *Book) Materials(ctx context.Context, q string) (model.MaterialList, error) {
	return b.db.Materials(ctx, strings.TrimSpace(q))
}

func (b *Book) Material(ctx context.Context, id uint32) (model.Material, error) {
	return b.db.Material(ctx, id)
}

func (b *Book) SetFavorite(ctx context.Context, id, version uint32, desired *bool) (model.Favorite, error) {
	var result model.Favorite
	if version == 0 {
		return result, invalid("recipeVersion")
	}
	if desired == nil {
		return result, invalid("favorite")
	}
	err := b.db.Change(ctx, func(tx RecipeTx) error {
		row, err := tx.LockRecipe(id)
		if err != nil {
			return err
		}
		if row.Version != version {
			return model.ErrVersion
		}
		if row.Favorite != *desired {
			if err := tx.WriteFavorite(id, version, *desired); err != nil {
				return err
			}
			version++
		}
		result = model.Favorite{ID: id, Version: version, Favorite: *desired}
		return nil
	})
	return result, err
}

// All material and source changes serialize on the same item as recipe saves.
// Check the source belongs to this material before reporting a version conflict.
func (b *Book) changeMaterial(ctx context.Context, id, version, sourceID uint32,
	apply func(RecipeTx, model.Item, model.Source) error) error {
	if version == 0 {
		return invalid("itemVersion")
	}
	return b.db.Change(ctx, func(tx RecipeTx) error {
		item, err := tx.LockItem(id)
		if err != nil {
			return err
		}
		if !item.IsMaterial {
			return model.ErrNotFound
		}
		var source model.Source
		if sourceID != 0 {
			source, err = tx.Source(id, sourceID)
			if err != nil {
				return err
			}
		}
		if version != item.Version {
			return model.ErrVersion
		}
		return apply(tx, item, source)
	})
}

func (b *Book) RenameMaterial(ctx context.Context, id, version uint32, name string) (model.MaterialRef, error) {
	var result model.MaterialRef
	if err := cleanName(&name, "name"); err != nil {
		return result, err
	}
	err := b.changeMaterial(ctx, id, version, 0, func(tx RecipeTx, item model.Item, _ model.Source) error {
		if item.Name != name {
			item.Name = name
			if err := tx.Touch(item); err != nil {
				return err
			}
			item.Version++
		}
		result = model.MaterialRef{ID: id, Version: item.Version, Name: name}
		return nil
	})
	return result, err
}

func (b *Book) DeleteMaterial(ctx context.Context, id, version uint32) error {
	return b.changeMaterial(ctx, id, version, 0, func(tx RecipeTx, item model.Item, _ model.Source) error {
		used, err := tx.MaterialUsed(id)
		if err != nil {
			return err
		}
		if used {
			return model.ErrMaterialInUse
		}
		if err := tx.DropMaterial(id); err != nil {
			return err
		}
		item.IsMaterial = false
		if item.CategoryID != nil {
			return tx.Touch(item)
		}
		return tx.DropItem(item)
	})
}

type SourceInput struct {
	Version uint32
	Field   *string
	Area    *uint32
	Note    *string
}

func (input SourceInput) normalized(id uint32) (model.Source, error) {
	src := model.Source{ID: id}
	if input.Field != nil {
		field := strings.TrimSpace(*input.Field)
		if field != "" {
			if err := cleanName(&field, "fieldName"); err != nil {
				return src, err
			}
			src.Field = &field
		}
	}
	if input.Area != nil {
		if *input.Area > 65535 {
			return src, InvalidField{"areaNo", "0〜65535の整数を入力してください。"}
		}
		area := uint16(*input.Area)
		src.Area = &area
	}
	if err := cleanText(input.Note, "note"); err != nil {
		return src, err
	}
	src.Note = optional(input.Note)
	if src.Note == nil && src.Field == nil && src.Area == nil {
		return src, InvalidField{"fieldName", "フィールド名、エリア番号、メモのいずれかを入力してください。"}
	}
	return src, nil
}

// A zero source ID denotes creation. A PUT replaces all optional fields.
func (b *Book) SaveSource(ctx context.Context, id, sourceID uint32, input SourceInput) (model.SavedSource, error) {
	var result model.SavedSource
	src, err := input.normalized(sourceID)
	if err != nil {
		return result, err
	}
	err = b.changeMaterial(ctx, id, input.Version, sourceID, func(tx RecipeTx, item model.Item, old model.Source) error {
		if sourceID == 0 || !equal(src.Field, old.Field) || !equal(src.Area, old.Area) || !equal(src.Note, old.Note) {
			key, err := tx.WriteSource(id, src)
			if err != nil {
				return err
			}
			src.ID = key
			if err := tx.Touch(item); err != nil {
				return err
			}
			item.Version++
		}
		result = model.SavedSource{ID: id, Version: item.Version, Source: src}
		return nil
	})
	return result, err
}

func (b *Book) DeleteSource(ctx context.Context, id, version, sourceID uint32) error {
	return b.changeMaterial(ctx, id, version, sourceID, func(tx RecipeTx, item model.Item, _ model.Source) error {
		if err := tx.DeleteSource(id, sourceID); err != nil {
			return err
		}
		return tx.Touch(item)
	})
}
