package model

import "errors"

var ErrMaterialInUse = errors.New("使用中の素材は削除できません")

type RecipeFilter struct {
	Query         string
	MaterialID    *uint32
	CategoryID    *uint32
	FavoritesOnly bool
	Sort          string
}

type Favorite struct {
	ID       uint32 `json:"recipeId"`
	Version  uint32 `json:"recipeVersion"`
	Favorite bool   `json:"favorite"`
}

type MaterialRef struct {
	ID      uint32 `json:"itemId"`
	Version uint32 `json:"itemVersion"`
	Name    string `json:"name"`
}

type MaterialRow struct {
	MaterialRef
	HasRecipes  bool    `json:"hasRecipes"`
	SourceCount int     `json:"sourceCount"`
	FirstSource *Source `json:"firstSource"`
}

type MaterialList struct {
	Total int           `json:"totalCount"`
	Items []MaterialRow `json:"items"`
}

type Part struct {
	ID       uint32 `json:"itemId"`
	Name     string `json:"name"`
	Quantity uint32 `json:"quantity"`
}

type Method struct {
	ID          uint32 `json:"recipeId"`
	Ingredients []Part `json:"ingredients"`
}

type Material struct {
	MaterialRef
	UsedByCount int      `json:"usedByCount"`
	Sources     []Source `json:"sources"`
	Recipes     []Method `json:"recipes"`
}

type SavedSource struct {
	ID      uint32 `json:"itemId"`
	Version uint32 `json:"itemVersion"`
	Source  Source `json:"source"`
}
