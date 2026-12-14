"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const createBook = require("../js/store.js");
const createViews = require("../js/views.js");
const seed = require("../js/data.js");

test("レシピ一覧とマイリストは完成品を表示し、素材と個数は詳細で確認する", () => {
  const book = createBook(seed);
  const view = createViews(book);
  book.toggleFavorite(2);
  for (const favorites of [false, true]) {
    const filter = { favorites, materialId: book.named("ハチミツ").id };
    const list = view.results("recipes", book.search(filter), 2, filter);
    assert.match(list, /002/);
    assert.match(list, /回復薬グレート/);
    assert.doesNotMatch(list, /ハチミツ|×1/);
  }
  const detail = view.recipeDetail(book.recipe(2));
  assert.match(detail, /ハチミツ/);
  assert.match(detail, /×1/);
  assert.match(detail, /隔ての砂原/);
  assert.match(view.results("materials", book.materials("ハチミツ")), /隔ての砂原/);
});

test("番号欄は表示専用で、既存の完成品だけに別の作り方を追加できる", () => {
  const book = createBook(seed);
  const view = createViews(book);
  const draft = book.draft();
  assert.match(view.recipeForm(draft), /登録時に自動採番/);
  for (const name of ["新しい完成品", "薬草"]) {
    assert.equal(view.recipeSubmitLabel({ ...draft, name }), "登録する");
  }
  const variant = { ...draft, name: " 回復薬 ", category: "回復",
    ingredients: [{ name: "薬草", quantity: 2 }] };
  assert.equal(view.recipeSubmitLabel(variant), "別の作り方を追加");
  const { id } = book.saveRecipe(variant);
  const edit = book.draft(id);
  assert.equal(view.recipeSubmitLabel(edit), "変更を保存");
  for (const form of [draft, variant, edit]) {
    assert.doesNotMatch(view.recipeForm(form), /name="number"|調合リスト番号/);
  }
  assert.match(view.recipeForm(edit), /No\. 013/);
  assert.match(view.materialDetail(book.named("回復薬")), /013/);
  assert.match(view.confirmation("recipe", id), /No\. 013/);
});
