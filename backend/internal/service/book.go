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
	Recipes(context.Context, string) (model.RecipeList, error)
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

func (b *Book) Recipes(ctx context.Context, q string) (model.RecipeList, error) {
	return b.db.Recipes(ctx, strings.TrimSpace(q))
}

func (b *Book) Recipe(ctx context.Context, id uint32) (model.Recipe, error) {
	return b.db.Recipe(ctx, id)
}
