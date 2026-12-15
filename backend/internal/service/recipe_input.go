package service

import (
	"fmt"
	"strings"
	"unicode/utf8"
)

// nil means omitted. A JSON null on an optional text field is decoded as
// an explicit empty string so PATCH can distinguish clearing from keeping it.
type Choice struct {
	ID, Version *uint32
	Name        *string
}

type ProductInput struct {
	Choice
	Category    *uint32
	Description *string
}

type Line struct {
	Choice
	Quantity uint32
}

type Edit struct {
	RecipeVersion    uint32
	ProductVersion   *uint32
	Product, Changes *ProductInput
	Output           *uint32
	Memo             *string
	Lines            []Line
}

type InvalidField struct{ Field, Message string }

func (e InvalidField) Error() string { return e.Message }

type Duplicate uint32

func (Duplicate) Error() string { return "同じ配合のレシピが登録されています。" }

func invalid(field string) error {
	return InvalidField{field, "入力内容を確認してください。"}
}

func cleanName(name *string, field string) error {
	*name = strings.TrimSpace(*name)
	if *name == "" || utf8.RuneCountInString(*name) > 100 {
		return InvalidField{field, "名前は1〜100文字で入力してください。"}
	}
	return nil
}

func cleanText(v *string, field string) error {
	if v != nil {
		*v = strings.TrimSpace(*v)
		if len(*v) > 65535 {
			return InvalidField{field, "65,535バイト以内で入力してください。"}
		}
	}
	return nil
}

func (ch Choice) validate(field string) error {
	if ch.ID != nil && ch.Version != nil && ch.Name == nil && *ch.ID > 0 && *ch.Version > 0 {
		return nil
	}
	if ch.ID == nil && ch.Version == nil && ch.Name != nil {
		return cleanName(ch.Name, field+".name")
	}
	return invalid(field)
}

func (p ProductInput) validate(key string, changes bool) error {
	if changes {
		if p.Name == nil && p.Description == nil && p.Category == nil {
			return invalid(key)
		}
		if p.Name != nil {
			if err := cleanName(p.Name, key+".name"); err != nil {
				return err
			}
		}
	} else {
		if err := p.Choice.validate(key); err != nil {
			return err
		}
		if p.ID == nil && p.Category == nil {
			return invalid(key + ".categoryId")
		}
	}
	if p.Category != nil && (*p.Category == 0 || *p.Category > 5) {
		return invalid(key + ".categoryId")
	}
	return cleanText(p.Description, key+".description")
}

func (e Edit) validate(create bool) error {
	key := "product"
	if create {
		if e.Product == nil {
			return invalid(key)
		}
		if e.Output == nil {
			return invalid("outputQuantity")
		}
		if e.Lines == nil {
			return invalid("ingredients")
		}
	} else {
		key = "replaceProduct"
		if e.ProductVersion != nil && *e.ProductVersion == 0 {
			return invalid("productVersion")
		}
		if e.RecipeVersion == 0 {
			return invalid("recipeVersion")
		}
		if e.Product != nil && e.Changes != nil {
			return invalid(key)
		}
		if e.Product != nil || e.Changes != nil || e.Lines != nil {
			if e.ProductVersion == nil {
				return invalid("productVersion")
			}
		} else if e.Output == nil && e.Memo == nil {
			return invalid("recipe")
		}
	}
	if e.Product != nil {
		if err := e.Product.validate(key, false); err != nil {
			return err
		}
	}
	if e.Changes != nil {
		if err := e.Changes.validate("productChanges", true); err != nil {
			return err
		}
	}
	if e.Output != nil && *e.Output == 0 {
		return invalid("outputQuantity")
	}
	if err := cleanText(e.Memo, "memo"); err != nil {
		return err
	}
	if e.Lines != nil && len(e.Lines) == 0 {
		return InvalidField{"ingredients", "必要素材を1種類以上追加してください。"}
	}
	ids, names := map[uint32]bool{}, map[string]bool{}
	for j, line := range e.Lines {
		field := fmt.Sprintf("ingredients[%d]", j)
		if line.Quantity == 0 {
			return InvalidField{field + ".quantity", "1以上の整数を入力してください。"}
		}
		if err := line.Choice.validate(field); err != nil {
			return err
		}
		if (line.ID != nil && ids[*line.ID]) || (line.Name != nil && names[*line.Name]) {
			return InvalidField{field, "同じ素材があります。先の行の個数を変更してください。"}
		}
		if line.ID != nil {
			ids[*line.ID] = true
		} else {
			names[*line.Name] = true
		}
	}
	return nil
}
