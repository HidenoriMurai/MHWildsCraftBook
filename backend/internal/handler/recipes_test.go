package handler

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/json"
	"io"
	"log/slog"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
)

type httpBook struct{ service.BookStore }

func (httpBook) Categories(context.Context) ([]model.Category, error) {
	return []model.Category{{ID: 1, Name: "回復"}}, nil
}
func (httpBook) Items(_ context.Context, q string) ([]model.Item, error) {
	return []model.Item{{ID: 7, Version: 1, Name: q, IsMaterial: true}}, nil
}
func (httpBook) Change(_ context.Context, apply func(service.RecipeTx) error) error {
	return apply(httpTx{})
}
func (httpBook) Recipe(_ context.Context, id uint32) (model.Recipe, error) {
	if id != 1 {
		return model.Recipe{}, model.ErrNotFound
	}
	product, _ := (httpTx{}).LockItem(2)
	memo := "元のメモ"
	return model.Recipe{ID: 1, Version: 1, Product: product, Output: 1, Memo: &memo,
		Ingredients: []model.Ingredient{{ID: 7, Version: 1, Quantity: 1, Name: "薬草", Sources: []model.Source{}}}}, nil
}

// Each request starts with the same fixture. Exercise the real service and
// response mapping, without requiring a running database for HTTP tests.
type httpTx struct{ service.RecipeTx }

func (httpTx) ProductID(uint32) (uint32, error) { return 2, nil }
func (httpTx) LockItem(id uint32) (model.Item, error) {
	category := uint32(1)
	switch id {
	case 2:
		return model.Item{ID: 2, Version: 2, Name: "回復薬", CategoryID: &category, RecipeCount: 2}, nil
	case 7:
		return model.Item{ID: 7, Version: 1, Name: "薬草", IsMaterial: true}, nil
	}
	return model.Item{}, model.ErrNotFound
}
func (httpTx) LockRecipe(id uint32) (model.Recipe, error) {
	return (httpBook{}).Recipe(context.Background(), id)
}
func (httpTx) Formulas(uint32) (map[uint32]service.Formula, error) {
	return map[uint32]service.Formula{1: {7: 1}}, nil
}
func (httpTx) Touch(model.Item) error { return nil }
func (httpTx) WriteRecipe(row model.Recipe) (uint32, error) {
	if row.ID == 0 {
		return 13, nil
	}
	return row.ID, nil
}
func (httpTx) ReplaceLines(uint32, service.Formula) error { return nil }
func (httpTx) DeleteRecipe(uint32, uint32) error          { return nil }

func (httpBook) Recipes(_ context.Context, q string) (model.RecipeList, error) {
	return model.RecipeList{Items: []model.RecipeRow{{Name: q}}}, nil
}

func TestRecipeHTTP(t *testing.T) {
	store := &testStore{}
	auth := service.NewAuth(store, model.LoginPolicy{Limit: 5, Window: time.Minute, Cooldown: time.Minute})
	cred := service.Credentials{LoginID: "テスト", Password: rand.Text()}
	if err := service.CreateOwner(t.Context(), store, cred); err != nil {
		t.Fatal(err)
	}
	const origin = "test-origin"
	router := New(slog.New(slog.NewTextHandler(io.Discard, nil)), origin, auth, service.NewBook(httpBook{}))
	data, _ := json.Marshal(map[string]string{"loginId": cred.LoginID, "password": cred.Password})
	req := httptest.NewRequest("POST", "/api/v1/session", bytes.NewReader(data))
	req.Header.Set("X-Real-IP", "127.0.0.1")
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Origin", origin)
	req.Header.Set("X-Requested-With", "MHWildsCraftBook")
	w := httptest.NewRecorder()
	router.ServeHTTP(w, req)
	if w.Code != 201 {
		t.Fatal("fixture login")
	}
	call := func(method, path, body string, auth bool, status int, want string) {
		t.Helper()
		r := httptest.NewRequest(method, "/api/v1"+path, strings.NewReader(body))
		r.Header = req.Header.Clone()
		if auth {
			r.AddCookie(w.Result().Cookies()[0])
		}
		out := httptest.NewRecorder()
		router.ServeHTTP(out, r)
		if out.Code != status || (status == 204 && out.Body.Len() != 0) || !strings.Contains(out.Body.String(), want) {
			t.Fatalf("%s %s: %d %s", method, path, out.Code, out.Body.String())
		}
	}
	for _, r := range []string{"GET /categories", "GET /items", "GET /recipes", "GET /recipes/1", "POST /recipes", "PATCH /recipes/1", "DELETE /recipes/1"} {
		method, path, _ := strings.Cut(r, " ")
		call(method, path, "", false, 401, "SESSION_REQUIRED")
	}
	call("GET", "/categories", "", true, 200, "categoryId")
	call("GET", "/items?q=%20leaf%20", "", true, 200, "leaf")
	call("GET", "/items?unexpected=1", "", true, 400, "INVALID_REQUEST")
	call("GET", "/recipes/0", "", true, 422, "id")
	call("PATCH", "/recipes/1", `{"recipeVersion":1,"productVersion":0,"memo":"a"}`, true, 422, "productVersion")
	call("GET", "/recipes/1", "", true, 200, `"sources":[]`)
	call("PATCH", "/recipes/1", `{"recipeVersion":1,"memo":null}`, true, 200, `"recipeVersion":2`)
	call("PATCH", "/recipes/1", `{"recipeVersion":2,"memo":"競合"}`, true, 409, "VERSION_CONFLICT")
	call("DELETE", "/recipes/1?recipeVersion=1&productVersion=1", "", true, 409, "VERSION_CONFLICT")
	call("DELETE", "/recipes/1?recipeVersion=1&productVersion=2", "", true, 204, "")
	call("GET", "/recipes?q=%20a%25_%20", "", true, 200, `"name":"a%_"`)
	call("GET", "/recipes?q=a&q=b", "", true, 400, "INVALID_REQUEST")
	call("GET", "/recipes/999", "", true, 404, "NOT_FOUND")
	call("DELETE", "/recipes/1?recipeVersion=1", "", true, 422, "productVersion")
	call("DELETE", "/recipes/1?recipeVersion=1&productVersion=2", "{}", true, 400, "INVALID_REQUEST")
	for _, body := range []string{`{"x":1}`, `{"product":{"Name":"a"}}`, `{"memo":null,"memo":"x"}`, `{"ingredients":[{"quantity":1,"quantity":2}]}`, `{"outputQuantity":"1"}`, `{}{}`} {
		call("POST", "/recipes", body, true, 400, "INVALID_REQUEST")
	}
	for _, n := range []string{"-1", "0", "4294967296"} {
		call("PATCH", "/recipes/1", `{"recipeVersion":1,"outputQuantity":`+n+"}", true, 422, "outputQuantity")
	}
	call("PATCH", "/recipes/1", `{"recipeVersion":1,"ingredients":[]}`, true, 422, "productVersion")
	call("POST", "/recipes", `{"product":{"itemId":2,"itemVersion":2},"ingredients":[{"itemId":7,"itemVersion":1,"quantity":1}],"outputQuantity":4294967295}`, true, 409, `"duplicateRecipeId":1`)
	call("POST", "/recipes", `{"product":{"itemId":2,"itemVersion":2},"ingredients":[{"itemId":7,"itemVersion":1,"quantity":2}],"outputQuantity":1}`, true, 201, `"recipeId":13`)
}
