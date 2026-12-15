package handler

import (
	"net/http"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/model"
	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

func recipeFilter(c *gin.Context) (model.RecipeFilter, bool) {
	var f model.RecipeFilter
	q, ok := query(c, "q", "materialId", "categoryId", "favoritesOnly", "sort")
	if !ok {
		return f, false
	}
	f.Query, f.Sort = q.Get("q"), q.Get("sort")
	if q.Has("sort") && f.Sort == "" {
		recipeError(c, service.InvalidField{Field: "sort", Message: "並び順を指定してください。"})
		return f, false
	}
	if q.Has("favoritesOnly") {
		switch q.Get("favoritesOnly") {
		case "true":
			f.FavoritesOnly = true
		case "false":
		default:
			malformed(c)
			return f, false
		}
	}
	if q.Has("materialId") {
		id, valid := positive(c, "materialId", q.Get("materialId"))
		if !valid {
			return f, false
		}
		f.MaterialID = &id
	}
	if q.Has("categoryId") {
		id, valid := positive(c, "categoryId", q.Get("categoryId"))
		if !valid {
			return f, false
		}
		f.CategoryID = &id
	}
	return f, true
}

func setFavorite(book *service.Book) gin.HandlerFunc {
	return func(c *gin.Context) {
		id, ok := positive(c, "id", c.Param("id"))
		if !ok {
			return
		}
		o := readObject(c.Request)
		version := o.requiredNumber("recipeVersion")
		var desired *bool
		if raw := o.take("favorite"); raw != nil {
			if string(raw) != "true" && string(raw) != "false" {
				malformed(c)
				return
			}
			v := string(raw) == "true"
			desired = &v
		}
		if !o.valid() {
			malformed(c)
			return
		}
		saved, err := book.SetFavorite(c.Request.Context(), id, version, desired)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, saved)
	}
}

func registerMaterials(api *gin.RouterGroup, book *service.Book) {
	api.GET("/materials", func(c *gin.Context) {
		q, ok := query(c, "q")
		if !ok {
			return
		}
		list, err := book.Materials(c.Request.Context(), q.Get("q"))
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, list)
	})
	api.GET("/materials/:id", func(c *gin.Context) {
		if !noInput(c) {
			return
		}
		id, ok := positive(c, "id", c.Param("id"))
		if !ok {
			return
		}
		detail, err := book.Material(c.Request.Context(), id)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, detail)
	})
	api.PATCH("/materials/:id", func(c *gin.Context) {
		id, ok := positive(c, "id", c.Param("id"))
		if !ok {
			return
		}
		o := readObject(c.Request)
		version, name := o.requiredNumber("itemVersion"), o.text("name", false)
		if !o.valid() {
			malformed(c)
			return
		}
		if name == nil {
			recipeError(c, service.InvalidField{Field: "name", Message: "素材名を入力してください。"})
			return
		}
		saved, err := book.RenameMaterial(c.Request.Context(), id, version, *name)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(200, saved)
	})
	api.DELETE("/materials/:id", removeMaterial(book))
	api.POST("/materials/:id/sources", saveSource(book))
	api.PUT("/materials/:id/sources/:sourceId", saveSource(book))
	api.DELETE("/materials/:id/sources/:sourceId", removeMaterial(book))
}

func materialIDs(c *gin.Context) (uint32, uint32, bool) {
	id, ok := positive(c, "id", c.Param("id"))
	if !ok {
		return 0, 0, false
	}
	if key, exists := c.Params.Get("sourceId"); exists {
		sourceID, valid := positive(c, "sourceId", key)
		return id, sourceID, valid
	}
	return id, 0, true
}

func saveSource(book *service.Book) gin.HandlerFunc {
	return func(c *gin.Context) {
		id, sourceID, ok := materialIDs(c)
		if !ok {
			return
		}
		o := readObject(c.Request)
		input := service.SourceInput{
			Version: o.requiredNumber("itemVersion"),
			Field:   o.text("fieldName", true),
			Area:    o.integer("areaNo", true, 65536),
			Note:    o.text("note", true),
		}
		if !o.valid() {
			malformed(c)
			return
		}
		result, err := book.SaveSource(c.Request.Context(), id, sourceID, input)
		if err != nil {
			recipeError(c, err)
			return
		}
		if c.Request.Method == http.MethodPost {
			c.JSON(201, result)
		} else {
			c.JSON(200, result)
		}
	}
}

func removeMaterial(book *service.Book) gin.HandlerFunc {
	return func(c *gin.Context) {
		id, sourceID, ok := materialIDs(c)
		if !ok {
			return
		}
		q, ok := query(c, "itemVersion")
		if !ok {
			return
		}
		version, ok := positive(c, "itemVersion", q.Get("itemVersion"))
		if !ok {
			return
		}
		var err error
		if sourceID == 0 {
			err = book.DeleteMaterial(c.Request.Context(), id, version)
		} else {
			err = book.DeleteSource(c.Request.Context(), id, version, sourceID)
		}
		if err != nil {
			recipeError(c, err)
			return
		}
		c.Status(http.StatusNoContent)
	}
}
