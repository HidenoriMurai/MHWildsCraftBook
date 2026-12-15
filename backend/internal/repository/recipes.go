package repository

import (
	"context"
	"database/sql"
	"errors"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
)

func collect[T any](rows *sql.Rows, scan func(*T) error) ([]T, error) {
	defer rows.Close()
	out := []T{}
	for rows.Next() {
		var value T
		if err := scan(&value); err != nil {
			return nil, err
		}
		out = append(out, value)
	}
	return out, rows.Err()
}

func (d Database) Categories(ctx context.Context) ([]model.Category, error) {
	rows, err := d.QueryContext(ctx, "SELECT id,name FROM categories ORDER BY id")
	if err != nil {
		return nil, err
	}
	return collect(rows, func(v *model.Category) error { return rows.Scan(&v.ID, &v.Name) })
}

const itemFields = `i.id,i.version,i.name,m.item_id IS NOT NULL,
	(SELECT COUNT(*) FROM recipes siblings WHERE siblings.product_id=i.id),p.category_id,p.description`

func itemArgs(i *model.Item) []any {
	return []any{&i.ID, &i.Version, &i.Name, &i.IsMaterial, &i.RecipeCount, &i.CategoryID, &i.Description}
}

func (d Database) Items(ctx context.Context, q string) ([]model.Item, error) {
	rows, err := d.QueryContext(ctx, `SELECT `+itemFields+` FROM items i
		LEFT JOIN products p ON p.item_id=i.id LEFT JOIN materials m ON m.item_id=i.id
		WHERE INSTR(i.name,?) > 0 ORDER BY i.id`, q)
	if err != nil {
		return nil, err
	}
	return collect(rows, func(v *model.Item) error { return rows.Scan(itemArgs(v)...) })
}

// A consistent snapshot keeps counts, versions and material sources together.
func (d Database) snapshot(ctx context.Context) (*sql.Tx, error) {
	return d.BeginTx(ctx, &sql.TxOptions{ReadOnly: true, Isolation: sql.LevelRepeatableRead})
}

func (d Database) Recipes(ctx context.Context, f model.RecipeFilter) (model.RecipeList, error) {
	var out model.RecipeList
	tx, err := d.snapshot(ctx)
	if err != nil {
		return out, err
	}
	defer tx.Rollback()
	if err := tx.QueryRowContext(ctx, "SELECT COUNT(*), COALESCE(SUM(is_favorite),0) FROM recipes").
		Scan(&out.Total, &out.Favorites); err != nil {
		return out, err
	}
	statement := `SELECT r.id,r.version,i.name,p.category_id,r.is_favorite
		FROM recipes r JOIN products p ON p.item_id=r.product_id JOIN items i ON i.id=p.item_id
		WHERE INSTR(i.name,?) > 0`
	args := []any{f.Query}
	if f.MaterialID != nil {
		statement += " AND EXISTS (SELECT 1 FROM recipe_ingredients d WHERE d.recipe_id=r.id AND d.material_id=?)"
		args = append(args, *f.MaterialID)
	}
	if f.CategoryID != nil {
		statement += " AND p.category_id=?"
		args = append(args, *f.CategoryID)
	}
	if f.FavoritesOnly {
		statement += " AND r.is_favorite=1"
	}
	if f.Sort == "newest" {
		statement += " ORDER BY r.created_at DESC,r.id DESC"
	} else {
		statement += " ORDER BY r.id"
	}
	rows, err := tx.QueryContext(ctx, statement, args...)
	if err != nil {
		return out, err
	}
	out.Items, err = collect(rows, func(v *model.RecipeRow) error {
		return rows.Scan(&v.ID, &v.Version, &v.Name, &v.CategoryID, &v.Favorite)
	})
	return out, err
}

func missing(err error) error {
	if errors.Is(err, sql.ErrNoRows) {
		return model.ErrNotFound
	}
	return err
}

func (d Database) Recipe(ctx context.Context, id uint32) (model.Recipe, error) {
	out := model.Recipe{ID: id}
	tx, err := d.snapshot(ctx)
	if err != nil {
		return out, err
	}
	defer tx.Rollback()
	args := append(itemArgs(&out.Product), &out.Version, &out.Output, &out.Memo, &out.Favorite)
	err = tx.QueryRowContext(ctx, `SELECT `+itemFields+`,r.version,r.output_quantity,r.memo,r.is_favorite
		FROM recipes r JOIN products p ON p.item_id=r.product_id JOIN items i ON i.id=p.item_id
		LEFT JOIN materials m ON m.item_id=i.id WHERE r.id=?`, id).Scan(args...)
	if err != nil {
		return out, missing(err)
	}

	rows, err := tx.QueryContext(ctx, `SELECT i.id,i.version,i.name,d.quantity,p.item_id IS NOT NULL
		FROM recipe_ingredients d JOIN items i ON i.id=d.material_id
		LEFT JOIN products p ON p.item_id=i.id WHERE d.recipe_id=? ORDER BY i.id`, id)
	if err != nil {
		return out, err
	}
	out.Ingredients, err = collect(rows, func(v *model.Ingredient) error {
		v.Sources = []model.Source{}
		return rows.Scan(&v.ID, &v.Version, &v.Name, &v.Quantity, &v.HasRecipes)
	})
	if err != nil {
		return out, err
	}
	byID := make(map[uint32]*model.Ingredient, len(out.Ingredients))
	for j := range out.Ingredients {
		v := &out.Ingredients[j]
		byID[v.ID] = v
	}
	rows, err = tx.QueryContext(ctx, `SELECT s.material_id,s.id,s.field_name,s.area_no,s.note
		FROM material_sources s JOIN recipe_ingredients d ON d.material_id=s.material_id
		WHERE d.recipe_id=? ORDER BY s.material_id,s.id`, id)
	if err != nil {
		return out, err
	}
	defer rows.Close()
	for rows.Next() {
		var material uint32
		var s model.Source
		if err := rows.Scan(&material, &s.ID, &s.Field, &s.Area, &s.Note); err != nil {
			return out, err
		}
		v := byID[material]
		v.Sources = append(v.Sources, s)
	}
	return out, rows.Err()
}
