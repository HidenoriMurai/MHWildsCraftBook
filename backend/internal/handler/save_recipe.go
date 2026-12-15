package handler

import (
	"net/http"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
	"github.com/gin-gonic/gin"
)

func saveRecipe(book *service.Book) gin.HandlerFunc {
	return func(c *gin.Context) {
		create := c.Request.Method == http.MethodPost
		var id uint32
		status := 201
		if !create {
			var ok bool
			id, ok = positive(c, "id", c.Param("id"))
			if !ok {
				return
			}
			status = 200
		}
		e, ok := parseEdit(c.Request, create)
		if !ok {
			malformed(c)
			return
		}
		saved, err := book.Save(c.Request.Context(), id, e)
		if err != nil {
			recipeError(c, err)
			return
		}
		c.JSON(status, saved)
	}
}

func deleteRecipe(book *service.Book) gin.HandlerFunc {
	return func(c *gin.Context) {
		q, ok := query(c, "recipeVersion", "productVersion")
		if !ok {
			return
		}
		id, ok := positive(c, "id", c.Param("id"))
		if !ok {
			return
		}
		rv, ok := positive(c, "recipeVersion", q.Get("recipeVersion"))
		if !ok {
			return
		}
		pv, ok := positive(c, "productVersion", q.Get("productVersion"))
		if !ok {
			return
		}
		if err := book.Delete(c.Request.Context(), id, rv, pv); err != nil {
			recipeError(c, err)
			return
		}
		c.Status(http.StatusNoContent)
	}
}
