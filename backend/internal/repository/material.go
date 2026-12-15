package repository

import (
	"context"
	"errors"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/go-sql-driver/mysql"
)

func (d Database) Materials(ctx context.Context, q string) (model.MaterialList, error) {
	var list model.MaterialList
	tx, err := d.snapshot(ctx)
	if err != nil {
		return list, err
	}
	defer tx.Rollback()
	if err := tx.QueryRowContext(ctx, "SELECT COUNT(*) FROM materials").Scan(&list.Total); err != nil {
		return list, err
	}
	rows, err := tx.QueryContext(ctx, `SELECT i.id,i.version,i.name,
		EXISTS (SELECT 1 FROM recipes r WHERE r.product_id=i.id),
		COALESCE(summary.n,0),s.id,s.field_name,s.area_no,s.note
		FROM materials m JOIN items i ON i.id=m.item_id
		LEFT JOIN (SELECT material_id,MIN(id) AS first_id,COUNT(*) AS n
			FROM material_sources GROUP BY material_id) summary ON summary.material_id=i.id
		LEFT JOIN material_sources s ON s.id=summary.first_id
		WHERE INSTR(i.name,?)>0 ORDER BY i.id`, q)
	if err != nil {
		return list, err
	}
	list.Items, err = collect(rows, func(row *model.MaterialRow) error {
		var sourceID *uint32
		var src model.Source
		if err := rows.Scan(&row.ID, &row.Version, &row.Name, &row.HasRecipes, &row.SourceCount,
			&sourceID, &src.Field, &src.Area, &src.Note); err != nil {
			return err
		}
		if sourceID != nil {
			src.ID = *sourceID
			row.FirstSource = &src
		}
		return nil
	})
	return list, err
}

func (d Database) Material(ctx context.Context, id uint32) (model.Material, error) {
	out := model.Material{Recipes: []model.Method{}}
	tx, err := d.snapshot(ctx)
	if err != nil {
		return out, err
	}
	defer tx.Rollback()
	err = tx.QueryRowContext(ctx, `SELECT i.id,i.version,i.name,
		(SELECT COUNT(*) FROM recipe_ingredients d WHERE d.material_id=i.id)
		FROM materials m JOIN items i ON i.id=m.item_id WHERE m.item_id=?`, id).
		Scan(&out.ID, &out.Version, &out.Name, &out.UsedByCount)
	if err != nil {
		return out, missing(err)
	}
	rows, err := tx.QueryContext(ctx, `SELECT id,field_name,area_no,note FROM material_sources
		WHERE material_id=? ORDER BY id`, id)
	if err != nil {
		return out, err
	}
	out.Sources, err = collect(rows, func(s *model.Source) error {
		return rows.Scan(&s.ID, &s.Field, &s.Area, &s.Note)
	})
	if err != nil {
		return out, err
	}
	// Candidates are ways to make this item, not the recipes that consume it.
	rows, err = tx.QueryContext(ctx, `SELECT r.id,i.id,i.name,d.quantity FROM recipes r
		JOIN recipe_ingredients d ON d.recipe_id=r.id JOIN items i ON i.id=d.material_id
		WHERE r.product_id=? ORDER BY r.id,i.id`, id)
	if err != nil {
		return out, err
	}
	defer rows.Close()
	for rows.Next() {
		var key uint32
		var part model.Part
		if err := rows.Scan(&key, &part.ID, &part.Name, &part.Quantity); err != nil {
			return out, err
		}
		if len(out.Recipes) == 0 || out.Recipes[len(out.Recipes)-1].ID != key {
			out.Recipes = append(out.Recipes, model.Method{ID: key})
		}
		method := &out.Recipes[len(out.Recipes)-1]
		method.Ingredients = append(method.Ingredients, part)
	}
	return out, rows.Err()
}

func (t recipeTx) WriteFavorite(id, version uint32, favorite bool) error {
	return one(t.tx.ExecContext(t.ctx, `UPDATE recipes SET is_favorite=?,version=version+1
		WHERE id=? AND version=?`, favorite, id, version))
}

func (t recipeTx) MaterialUsed(id uint32) (bool, error) {
	var used bool
	err := t.tx.QueryRowContext(t.ctx, "SELECT EXISTS(SELECT 1 FROM recipe_ingredients WHERE material_id=?)", id).Scan(&used)
	return used, err
}

func (t recipeTx) DropMaterial(id uint32) error {
	err := one(t.tx.ExecContext(t.ctx, "DELETE FROM materials WHERE item_id=?", id))
	var server *mysql.MySQLError
	if errors.As(err, &server) && server.Number == 1451 {
		return model.ErrMaterialInUse
	}
	return err
}

func (t recipeTx) Source(id, sourceID uint32) (model.Source, error) {
	var src model.Source
	err := t.tx.QueryRowContext(t.ctx, `SELECT id,field_name,area_no,note FROM material_sources
		WHERE material_id=? AND id=? FOR UPDATE`, id, sourceID).Scan(&src.ID, &src.Field, &src.Area, &src.Note)
	return src, missing(err)
}

func (t recipeTx) WriteSource(id uint32, src model.Source) (uint32, error) {
	if src.ID == 0 {
		return inserted(t.tx.ExecContext(t.ctx, `INSERT INTO material_sources(material_id,field_name,area_no,note)
			VALUES (?,?,?,?)`, id, src.Field, src.Area, src.Note))
	}
	return src.ID, one(t.tx.ExecContext(t.ctx, `UPDATE material_sources SET field_name=?,area_no=?,note=?
		WHERE material_id=? AND id=?`, src.Field, src.Area, src.Note, id, src.ID))
}

func (t recipeTx) DeleteSource(id, sourceID uint32) error {
	return one(t.tx.ExecContext(t.ctx, "DELETE FROM material_sources WHERE material_id=? AND id=?", id, sourceID))
}
