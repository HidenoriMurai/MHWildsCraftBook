package service

import (
	"context"
	"strings"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

type BookStore interface {
	Change(context.Context, func(RecipeTx) error) error
	Categories(context.Context) ([]model.Category, error)
	Items(context.Context, string) ([]model.Item, error)
	Recipes(context.Context, model.RecipeFilter) (model.RecipeList, error)
	Materials(context.Context, string) (model.MaterialList, error)
	Material(context.Context, uint32) (model.Material, error)
	Recipe(context.Context, uint32) (model.Recipe, error)
}

type Book struct{ db BookStore }

func NewBook(db BookStore) *Book { return &Book{db} }

func (b *Book) Categories(ctx context.Context) ([]model.Category, error) {
	return b.db.Categories(ctx)
}

func (b *Book) Items(ctx context.Context, q string) ([]model.Item, error) {
	return b.db.Items(ctx, strings.TrimSpace(q))
}

func (b *Book) Recipes(ctx context.Context, f model.RecipeFilter) (model.RecipeList, error) {
	if f.Sort == "" {
		f.Sort = "number"
	}
	if f.Sort != "number" && f.Sort != "newest" {
		return model.RecipeList{}, invalid("sort")
	}
	if f.CategoryID != nil && (*f.CategoryID == 0 || *f.CategoryID > 5) {
		return model.RecipeList{}, invalid("categoryId")
	}
	if f.MaterialID != nil && *f.MaterialID == 0 {
		return model.RecipeList{}, invalid("materialId")
	}
	f.Query = strings.TrimSpace(f.Query)
	return b.db.Recipes(ctx, f)
}

func (b *Book) Recipe(ctx context.Context, id uint32) (model.Recipe, error) {
	return b.db.Recipe(ctx, id)
}
