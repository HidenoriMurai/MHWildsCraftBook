package model

import "errors"

var (
	ErrNotFound = errors.New("対象が見つかりません")
	ErrVersion  = errors.New("保存済みの内容が変更されています")
	ErrName     = errors.New("この名前は登録済みです")
)

type Category struct {
	ID   uint32 `json:"categoryId"`
	Name string `json:"name"`
}

type Item struct {
	ID          uint32  `json:"itemId"`
	Version     uint32  `json:"itemVersion"`
	Name        string  `json:"name"`
	IsMaterial  bool    `json:"isMaterial"`
	RecipeCount int     `json:"recipeCount"`
	CategoryID  *uint32 `json:"categoryId"`
	Description *string `json:"description"`
}

type RecipeRow struct {
	ID         uint32 `json:"recipeId"`
	Version    uint32 `json:"recipeVersion"`
	Name       string `json:"name"`
	CategoryID uint32 `json:"categoryId"`
	Favorite   bool   `json:"favorite"`
}

type RecipeList struct {
	Total     int         `json:"totalCount"`
	Favorites int         `json:"favoriteCount"`
	Items     []RecipeRow `json:"items"`
}

type Source struct {
	ID    uint32  `json:"sourceId"`
	Field *string `json:"fieldName"`
	Area  *uint16 `json:"areaNo"`
	Note  *string `json:"note"`
}

type Ingredient struct {
	ID         uint32   `json:"itemId"`
	Version    uint32   `json:"itemVersion"`
	Name       string   `json:"name"`
	Quantity   uint32   `json:"quantity"`
	HasRecipes bool     `json:"hasRecipes"`
	Sources    []Source `json:"sources"`
}

type Recipe struct {
	ID          uint32       `json:"recipeId"`
	Version     uint32       `json:"recipeVersion"`
	Product     Item         `json:"product"`
	Output      uint32       `json:"outputQuantity"`
	Memo        *string      `json:"memo"`
	Favorite    bool         `json:"favorite"`
	Ingredients []Ingredient `json:"ingredients"`
}

type Saved struct {
	ID             uint32 `json:"recipeId"`
	Version        uint32 `json:"recipeVersion"`
	ProductID      uint32 `json:"productId"`
	ProductVersion uint32 `json:"productVersion"`
}
