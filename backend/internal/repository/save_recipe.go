package repository

import (
	"context"
	"database/sql"
	"errors"
	"maps"
	"slices"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/go-sql-driver/mysql"
)

type recipeTx struct {
	ctx context.Context
	tx  *sql.Tx
}

func (d Database) Change(ctx context.Context, fn func(service.RecipeTx) error) error {
	// The initial unlocked product lookup must not freeze the snapshot used
	// after waiting on a competing writer's item lock.
	tx, err := d.BeginTx(ctx, &sql.TxOptions{Isolation: sql.LevelReadCommitted})
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err := fn(recipeTx{ctx, tx}); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return model.ErrOutcomeUnknown
	}
	return nil
}

func (t recipeTx) ProductID(id uint32) (uint32, error) {
	var item uint32
	err := t.tx.QueryRowContext(t.ctx, "SELECT product_id FROM recipes WHERE id=?", id).Scan(&item)
	return item, missing(err)
}

func (t recipeTx) LockItem(id uint32) (model.Item, error) {
	var item model.Item
	err := t.tx.QueryRowContext(t.ctx, "SELECT id FROM items WHERE id=? FOR UPDATE", id).Scan(&item.ID)
	if err != nil {
		return item, missing(err)
	}
	err = t.tx.QueryRowContext(t.ctx, `SELECT `+itemFields+` FROM items i
		LEFT JOIN products p ON p.item_id=i.id LEFT JOIN materials m ON m.item_id=i.id
		WHERE i.id=?`, id).Scan(itemArgs(&item)...)
	return item, missing(err)
}

func (t recipeTx) LockRecipe(id uint32) (model.Recipe, error) {
	row := model.Recipe{ID: id}
	err := t.tx.QueryRowContext(t.ctx, `SELECT product_id,version,output_quantity,memo,is_favorite
		FROM recipes WHERE id=? FOR UPDATE`, id).Scan(&row.Product.ID, &row.Version, &row.Output, &row.Memo, &row.Favorite)
	return row, missing(err)
}

func (t recipeTx) Formulas(product uint32) (map[uint32]service.Formula, error) {
	rows, err := t.tx.QueryContext(t.ctx, `SELECT r.id,d.material_id,d.quantity
		FROM recipes r JOIN recipe_ingredients d ON d.recipe_id=r.id WHERE r.product_id=?`, product)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	all := map[uint32]service.Formula{}
	for rows.Next() {
		var id, material, count uint32
		if err := rows.Scan(&id, &material, &count); err != nil {
			return nil, err
		}
		if all[id] == nil {
			all[id] = service.Formula{}
		}
		all[id][material] = count
	}
	return all, rows.Err()
}

func nameError(err error) error {
	var server *mysql.MySQLError
	if errors.As(err, &server) && server.Number == 1062 {
		return model.ErrName
	}
	return err
}

func inserted(res sql.Result, err error) (uint32, error) {
	if err != nil {
		return 0, err
	}
	id, err := res.LastInsertId()
	return uint32(id), err
}

func one(res sql.Result, err error) error {
	if err != nil {
		return err
	}
	count, err := res.RowsAffected()
	if err != nil {
		return err
	}
	if count != 1 {
		return model.ErrVersion
	}
	return nil
}

func (t recipeTx) AddItem(name string) (uint32, error) {
	id, err := inserted(t.tx.ExecContext(t.ctx, "INSERT INTO items(name) VALUES (?)", name))
	return id, nameError(err)
}

func (t recipeTx) MarkMaterial(id uint32) error {
	_, err := t.tx.ExecContext(t.ctx, "INSERT INTO materials(item_id) VALUES (?)", id)
	return err
}

func (t recipeTx) WriteProduct(item model.Item, create bool) error {
	if create {
		_, err := t.tx.ExecContext(t.ctx, `INSERT INTO products(item_id,category_id,description) VALUES (?,?,?)`,
			item.ID, item.CategoryID, item.Description)
		return err
	}
	return one(t.tx.ExecContext(t.ctx, `UPDATE products SET category_id=?,description=? WHERE item_id=?`,
		item.CategoryID, item.Description, item.ID))
}

func (t recipeTx) Touch(i model.Item) error {
	return nameError(one(t.tx.ExecContext(t.ctx, "UPDATE items SET name=?,version=version+1 WHERE id=? AND version=?", i.Name, i.ID, i.Version)))
}

func (t recipeTx) DropProduct(id uint32) error {
	return one(t.tx.ExecContext(t.ctx, "DELETE FROM products WHERE item_id=?", id))
}

func (t recipeTx) DropItem(i model.Item) error {
	return one(t.tx.ExecContext(t.ctx, "DELETE FROM items WHERE id=? AND version=?", i.ID, i.Version))
}

func (t recipeTx) WriteRecipe(r model.Recipe) (uint32, error) {
	if r.ID == 0 {
		return inserted(t.tx.ExecContext(t.ctx, `INSERT INTO recipes(product_id,output_quantity,memo,created_at)
			VALUES (?,?,?,UTC_TIMESTAMP(6))`, r.Product.ID, r.Output, r.Memo))
	}
	return r.ID, one(t.tx.ExecContext(t.ctx, `UPDATE recipes SET product_id=?,output_quantity=?,memo=?,version=version+1
		WHERE id=? AND version=?`, r.Product.ID, r.Output, r.Memo, r.ID, r.Version))
}

func (t recipeTx) ReplaceLines(id uint32, lines service.Formula) error {
	if _, err := t.tx.ExecContext(t.ctx, "DELETE FROM recipe_ingredients WHERE recipe_id=?", id); err != nil {
		return err
	}
	for _, material := range slices.Sorted(maps.Keys(lines)) {
		if _, err := t.tx.ExecContext(t.ctx, `INSERT INTO recipe_ingredients(recipe_id,material_id,quantity)
			VALUES (?,?,?)`, id, material, lines[material]); err != nil {
			return err
		}
	}
	return nil
}

func (t recipeTx) DeleteRecipe(id, version uint32) error {
	return one(t.tx.ExecContext(t.ctx, "DELETE FROM recipes WHERE id=? AND version=?", id, version))
}
