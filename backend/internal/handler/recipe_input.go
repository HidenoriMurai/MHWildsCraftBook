package handler

import (
	"bytes"
	"encoding/json"
	"io"
	"mime"
	"net/http"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/HidenoriMurai/MHWildsCraftBook/backend/internal/service"
)

// Decode each object separately. Struct decoding alone accepts duplicates
// and case variants, and would lose the distinction between null and absent.
type object struct {
	values map[string]json.RawMessage
	bad    bool
}

func fields(data []byte) *object {
	o := &object{values: map[string]json.RawMessage{}, bad: true}
	dec := json.NewDecoder(bytes.NewReader(data))
	if v, err := dec.Token(); err != nil || v != json.Delim('{') {
		return o
	}
	for dec.More() {
		k, err := dec.Token()
		key, ok := k.(string)
		if err != nil || !ok || o.values[key] != nil {
			return o
		}
		var raw json.RawMessage
		if dec.Decode(&raw) != nil {
			return o
		}
		o.values[key] = raw
	}
	if v, err := dec.Token(); err != nil || v != json.Delim('}') {
		return o
	}
	_, err := dec.Token()
	o.bad = err != io.EOF
	return o
}

func (o *object) valid() bool { return !o.bad && len(o.values) == 0 }

func (o *object) take(key string) json.RawMessage {
	raw := o.values[key]
	delete(o.values, key)
	return raw
}

func (o *object) text(key string, nullable bool) *string {
	raw := o.take(key)
	if raw == nil {
		return nil
	}
	var text string
	if (!nullable && string(raw) == "null") || json.Unmarshal(raw, &text) != nil {
		o.bad = true
	}
	return &text
}

func (o *object) number(key string) *uint32 {
	return o.integer(key, false, 0)
}

// areaNo is nullable and accepts zero, so it needs a different range sentinel.
func (o *object) integer(key string, nullable bool, outOfRange uint32) *uint32 {
	raw := o.take(key)
	if raw == nil || (nullable && string(raw) == "null") {
		return nil
	}
	if raw[0] != '-' && (raw[0] < '0' || raw[0] > '9') || bytes.ContainsAny(raw, ".eE") {
		o.bad = true
		return nil
	}
	// Keep range errors (422) distinct from malformed JSON numbers (400).
	n, err := strconv.ParseUint(string(raw), 10, 32)
	if err != nil {
		return &outOfRange
	}
	v := uint32(n)
	return &v
}

func (o *object) requiredNumber(key string) uint32 {
	if n := o.number(key); n != nil {
		return *n
	}
	return 0
}

func (o *object) choice() service.Choice {
	return service.Choice{ID: o.number("itemId"), Version: o.number("itemVersion"), Name: o.text("name", false)}
}

func (o *object) product(key string) *service.ProductInput {
	raw := o.take(key)
	if raw == nil {
		return nil
	}
	p := fields(raw)
	v := &service.ProductInput{Category: p.number("categoryId"), Description: p.text("description", true)}
	if key == "productChanges" {
		v.Name = p.text("name", false)
	} else {
		v.Choice = p.choice()
	}
	if !p.valid() {
		o.bad = true
	}
	return v
}

func readObject(r *http.Request) *object {
	content, params, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || content != "application/json" || len(r.Header.Values("Content-Type")) != 1 ||
		(params["charset"] != "" && !strings.EqualFold(params["charset"], "utf-8")) || r.URL.RawQuery != "" {
		return &object{bad: true}
	}
	const maxBody = 1 << 20
	data, err := io.ReadAll(io.LimitReader(r.Body, maxBody+1))
	if err != nil || len(data) > maxBody || !utf8.Valid(data) {
		return &object{bad: true}
	}
	return fields(data)
}

func parseEdit(r *http.Request, create bool) (service.Edit, bool) {
	var e service.Edit
	o := readObject(r)
	if create {
		e.Product = o.product("product")
	} else {
		e.RecipeVersion = o.requiredNumber("recipeVersion")
		e.ProductVersion = o.number("productVersion")
		e.Product = o.product("replaceProduct")
		e.Changes = o.product("productChanges")
	}
	e.Output = o.number("outputQuantity")
	e.Memo = o.text("memo", true)
	if raw := o.take("ingredients"); raw != nil {
		var rows []json.RawMessage
		if json.Unmarshal(raw, &rows) != nil || rows == nil {
			return e, false
		}
		e.Lines = make([]service.Line, len(rows))
		for j, row := range rows {
			f := fields(row)
			e.Lines[j] = service.Line{Choice: f.choice(), Quantity: f.requiredNumber("quantity")}
			if !f.valid() {
				return e, false
			}
		}
	}
	return e, o.valid()
}
