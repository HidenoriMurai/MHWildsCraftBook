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

func (httpTx) WriteFavorite(uint32, uint32, bool) error { return nil }
func (httpTx) MaterialUsed(uint32) (bool, error)        { return true, nil }
func (httpTx) DeleteSource(uint32, uint32) error        { return nil }
func (httpTx) Source(id, key uint32) (model.Source, error) {
	if id != 7 || key != 9 {
		return model.Source{}, model.ErrNotFound
	}
	note := "購入"
	return model.Source{ID: key, Note: &note}, nil
}
func (httpTx) WriteSource(_ uint32, s model.Source) (uint32, error) {
	if s.ID == 0 {
		return 10, nil
	}
	return s.ID, nil
}
func (httpBook) Materials(_ context.Context, q string) (model.MaterialList, error) {
	return model.MaterialList{Total: 17, Items: []model.MaterialRow{{MaterialRef: model.MaterialRef{Name: q}}}}, nil
}
func (httpBook) Material(_ context.Context, id uint32) (model.Material, error) {
	if id != 7 {
		return model.Material{}, model.ErrNotFound
	}
	return model.Material{UsedByCount: 1, Recipes: []model.Method{}}, nil
}

func (httpBook) Recipes(_ context.Context, f model.RecipeFilter) (model.RecipeList, error) {
	return model.RecipeList{Items: []model.RecipeRow{{Name: f.Query, Favorite: f.FavoritesOnly}}}, nil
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
	for _, r := range []string{"GET /materials", "GET /materials/7", "PATCH /materials/7", "DELETE /materials/7",
		"POST /materials/7/sources", "PUT /materials/7/sources/9", "DELETE /materials/7/sources/9", "PUT /recipes/1/favorite"} {
		method, path, _ := strings.Cut(r, " ")
		call(method, path, "", false, 401, "SESSION_REQUIRED")
	}
	call("GET", "/recipes?materialId=7&categoryId=5&favoritesOnly=true&sort=newest", "", true, 200, `"favorite":true`)
	for _, q := range []string{"sort=old", "sort=", "categoryId=0", "categoryId=6", "materialId=4294967296"} {
		call("GET", "/recipes?"+q, "", true, 422, "VALIDATION_ERROR")
	}
	for _, q := range []string{"categoryId=x", "sort=number&sort=newest", "favoritesOnly=1", "materialId=1.5"} {
		call("GET", "/recipes?"+q, "", true, 400, "INVALID_REQUEST")
	}
	call("PUT", "/recipes/1/favorite", `{"recipeVersion":1,"favorite":true}`, true, 200, `"recipeVersion":2`)
	call("PUT", "/recipes/1/favorite", `{"recipeVersion":1,"favorite":false}`, true, 200, `"recipeVersion":1`)
	call("PUT", "/recipes/1/favorite", `{"recipeVersion":2,"favorite":false}`, true, 409, "VERSION_CONFLICT")
	call("PUT", "/recipes/1/favorite", `{"recipeVersion":1}`, true, 422, "favorite")
	call("PUT", "/recipes/1/favorite", `{"recipeVersion":1,"favorite":null}`, true, 400, "INVALID_REQUEST")
	call("GET", "/materials?q=%20leaf%20", "", true, 200, `"name":"leaf"`)
	call("GET", "/materials/7", "", true, 200, `"recipes":[]`)
	call("GET", "/materials/8", "", true, 404, "NOT_FOUND")
	call("PATCH", "/materials/7", `{"itemVersion":1,"name":"  薬草  "}`, true, 200, `"itemVersion":1`)
	call("PATCH", "/materials/7", `{"itemVersion":1,"name":"薬草・改"}`, true, 200, `"itemVersion":2`)
	call("PATCH", "/materials/7", `{"itemVersion":1,"name":"　"}`, true, 422, "name")
	call("PATCH", "/materials/2", `{"itemVersion":2,"name":"回復"}`, true, 404, "NOT_FOUND")
	call("DELETE", "/materials/7?itemVersion=1", "", true, 409, "MATERIAL_IN_USE")
	call("DELETE", "/materials/7", "", true, 422, "itemVersion")
	const src = "/materials/7/sources"
	call("POST", src, `{"itemVersion":1,"note":"購入","areaNo":null}`, true, 201, `"sourceId":10`)
	call("POST", src, `{"itemVersion":1,"areaNo":0,"fieldName":null}`, true, 201, `"areaNo":0`)
	call("POST", src, `{"itemVersion":1,"areaNo":65535}`, true, 201, `"areaNo":65535`)
	for _, area := range []string{"-1", "65536", "4294967296"} {
		call("POST", src, `{"itemVersion":1,"areaNo":`+area+`}`, true, 422, "areaNo")
	}
	for _, bad := range []string{`{"areaNo":0.1}`, `{"note":"a","note":"b"}`, `{"name":"other"}`} {
		call("POST", src, bad, true, 400, "INVALID_REQUEST")
	}
	call("PUT", src+"/9", `{"itemVersion":1,"note":"購入"}`, true, 200, `"itemVersion":1`)
	call("PUT", src+"/9", `{"itemVersion":1,"areaNo":0}`, true, 200, `"note":null`)
	call("PUT", src+"/8", `{"itemVersion":2,"note":"購入"}`, true, 404, "NOT_FOUND")
	call("DELETE", src+"/9?itemVersion=1", "", true, 204, "")
	call("DELETE", src+"/8?itemVersion=1", "", true, 404, "NOT_FOUND")
	call("DELETE", src+"/9?itemVersion=2", "", true, 409, "VERSION_CONFLICT")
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
