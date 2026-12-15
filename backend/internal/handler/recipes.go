package handler

import (
	"errors"
	"net/url"
	"strconv"
	"unicode/utf8"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

func query(c *gin.Context, keys ...string) (url.Values, bool) {
	r := c.Request
	values, err := url.ParseQuery(r.URL.RawQuery)
	valid := err == nil && r.ContentLength == 0
	for k, v := range values {
		known := false
		for _, name := range keys {
			if name == k {
				known = true
			}
		}
		valid = valid && known && len(v) == 1 && utf8.ValidString(v[0])
	}
	if !valid {
		malformed(c)
	}
	return values, valid
}

func malformed(c *gin.Context) {
	reject(c, 400, "INVALID_REQUEST", "入力形式を確認してください。")
}

func positive(c *gin.Context, field, text string) (uint32, bool) {
	number, err := strconv.ParseUint(text, 10, 32)
	if errors.Is(err, strconv.ErrSyntax) && text != "" {
		malformed(c)
		return 0, false
	}
	if err != nil || number == 0 {
		reject(c, 422, "VALIDATION_ERROR", "入力内容を確認してください。", fieldError{field, "1以上の整数を指定してください。"})
		return 0, false
	}
	return uint32(number), true
}

func recipeError(c *gin.Context, err error) {
	var invalid service.InvalidField
	var duplicate service.Duplicate
	switch {
	case errors.As(err, &invalid):
		reject(c, 422, "VALIDATION_ERROR", "入力内容を確認してください。", fieldError{invalid.Field, invalid.Message})
	case errors.As(err, &duplicate):
		c.Set("errorCode", "DUPLICATE_RECIPE")
		c.AbortWithStatusJSON(409, gin.H{"code": "DUPLICATE_RECIPE", "message": duplicate.Error(), "duplicateRecipeId": uint32(duplicate),
			"fields": []fieldError{{"ingredients", "素材か個数を変更してください。"}}})
	case errors.Is(err, model.ErrNotFound):
		reject(c, 404, "NOT_FOUND", "指定した対象が見つかりません。")
	case errors.Is(err, model.ErrVersion):
		reject(c, 409, "VERSION_CONFLICT", "別の端末で変更されました。最新の内容を確認してください。")
	case errors.Is(err, model.ErrMaterialInUse):
		reject(c, 409, "MATERIAL_IN_USE", model.ErrMaterialInUse.Error())
	case errors.Is(err, model.ErrName):
		reject(c, 409, "NAME_CONFLICT", "この名前は登録済みです。候補を選び直すか、別の名前を入力してください。")
	case errors.Is(err, model.ErrOutcomeUnknown):
		reject(c, 503, "SAVE_OUTCOME_UNKNOWN", "保存結果を確認できません。")
	default:
		reject(c, 503, "SERVICE_UNAVAILABLE", "現在利用できません。時間を置いてお試しください。")
	}
}

func registerRecipes(api *gin.RouterGroup, book *service.Book) {
	registerMaterials(api, book)
	api.PUT("/recipes/:id/favorite", setFavorite(book))
	api.POST("/recipes", saveRecipe(book))
	api.PATCH("/recipes/:id", saveRecipe(book))
	api.DELETE("/recipes/:id", deleteRecipe(book))
	api.GET("/categories", func(c *gin.Context) {
		if !noInput(c) {
			return
		}
		items, err := book.Categories(c.Request.Context())
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, gin.H{"items": items})
	})
	api.GET("/items", func(c *gin.Context) {
		q, ok := query(c, "q")
		if !ok {
			return
		}
		items, err := book.Items(c.Request.Context(), q.Get("q"))
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, gin.H{"items": items})
	})
	api.GET("/recipes", func(c *gin.Context) {
		filter, ok := recipeFilter(c)
		if !ok {
			return
		}
		list, err := book.Recipes(c.Request.Context(), filter)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, list)
	})
	api.GET("/recipes/:id", func(c *gin.Context) {
		if !noInput(c) {
			return
		}
		id, ok := positive(c, "id", c.Param("id"))
		if !ok {
			return
		}
		detail, err := book.Recipe(c.Request.Context(), id)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, detail)
	})
}
