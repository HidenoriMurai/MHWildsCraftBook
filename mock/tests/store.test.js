"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const createBook = require("../js/store.js");
const seed = require("../js/data.js");
const fresh = () => createBook(seed);
const draft = (book, changes = {}) => ({
  ...book.draft(), name: "新しい完成品", category: "回復",
  ingredients: [{ name: "新しい素材", quantity: 2, added: true }], ...changes,
});

test("初期12件、カテゴリ、直接使う素材だけの絞り込み", () => {
  const book = fresh();
  assert.deepEqual(book.search().map(r => r.id), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
  assert.deepEqual(book.search().map(r => book.item(r.productId).name), [
    "回復薬", "回復薬グレート", "解毒薬", "漢方薬", "増強剤", "鬼人薬",
    "硬化薬", "モドリ玉", "けむり玉", "ネット", "落とし穴", "シビレ罠",
  ]);
  assert.deepEqual(book.categories.map(category => book.search({ category }).length), [4, 2, 2, 2, 2]);
  assert.equal(book.search({ favorites: true }).length, 0);
  const query = "回復薬";
  assert.equal(book.search({ query }).length, 2);
  const materialId = book.named("薬草").id;
  assert.deepEqual(book.search({ query, materialId }).map(r => r.id), [1]);
  assert.equal(book.search({ query, materialId, category: "補助" }).length, 0);
  assert.equal(book.materials("回復薬").length, 1);
  assert.equal(book.named("ハチミツ").sources.length, 2);
});

test("番号は登録時にだけ自動で割り当て、編集や削除で振り直さない", () => {
  const book = fresh();
  assert.ok(!("number" in book.draft()));
  assert.ok(book.saveRecipe(draft(book, { quantity: 0 })).errors.quantity);
  const first = book.saveRecipe(draft(book)).id;
  assert.equal(first, 13);
  assert.equal(book.saveRecipe({ ...book.draft(first), memo: "変更" }).id, first);
  book.removeRecipe(3);
  book.removeRecipe(first);
  assert.equal(book.saveRecipe(draft(book)).id, 14);
  assert.equal(book.item(book.recipe(4).productId).name, "漢方薬");
  const reloaded = fresh();
  assert.equal(reloaded.saveRecipe(draft(reloaded)).id, 13);
});

test("番号順と新着順、星の絞り込みと解除、再初期化", () => {
  const book = fresh();
  const first = book.saveRecipe(draft(book)).id;
  const second = book.saveRecipe(draft(book, { name: "別の完成品" })).id;
  assert.deepEqual(book.search().slice(-2).map(r => r.id), [first, second]);
  assert.equal(book.search({ sort: "new" })[0].id, second);
  assert.equal(book.toggleFavorite(first), true);
  const filters = { query: "完成品", favorites: true, category: "回復", sort: "new" };
  assert.deepEqual(book.search(filters).map(r => r.id), [first]);
  book.saveRecipe({ ...book.draft(first), memo: "変更" });
  assert.equal(book.recipe(first).favorite, true);
  assert.equal(book.search({ sort: "new" })[0].id, second);
  assert.equal(book.toggleFavorite(first), false);
  assert.equal(book.search(filters).length, 0);
  assert.equal(fresh().named("新しい素材"), undefined);
});

test("空白、長さの境界、素材の選択漏れと重複では登録を確定しない", () => {
  const book = fresh();
  const row = { name: "薬草", quantity: 1 };
  for (const [values, key] of [
    [{ name: "　 " }, "name"], [{ name: "薬".repeat(101) }, "name"],
    [{ category: "" }, "category"], [{ ingredients: [] }, "add"],
    [{ ingredients: [{ ...row, name: "  " }] }, "ingredient-0"],
    [{ ingredients: [{ ...row, name: "未選択の新規素材" }] }, "ingredient-0"],
    [{ ingredients: [row, { ...row, name: "　薬草 " }] }, "ingredient-1"],
  ]) {
    assert.ok(book.saveRecipe(draft(book, values)).errors[key]);
  }
  for (const quantity of ["", "0", "-1", "1.5", "1e3"]) {
    const result = book.saveRecipe(draft(book, { quantity, ingredients: [{ ...row, quantity }] }));
    assert.ok(result.errors.quantity);
    assert.ok(result.errors["amount-0"]);
  }
  assert.equal(book.search().length, 12);
  assert.equal(book.named("新しい完成品"), undefined);
  assert.equal(book.named("新しい素材"), undefined);
  const created = book.saveRecipe(draft(book, { name: "薬".repeat(100) }));
  assert.ok(created.id);
  assert.deepEqual(book.named("新しい素材").sources, []);
});

test("編集途中の取り消しと入力不備は保存済みの内容に影響しない", () => {
  const book = fresh();
  const edit = book.draft(2);
  edit.ingredients.pop();
  edit.description = "別の説明";
  assert.equal(book.draft(2).ingredients.length, 2);
  assert.ok(book.saveRecipe({ ...edit, quantity: 0 }).errors.quantity);
  assert.notEqual(book.draft(2).description, edit.description);
  assert.equal(book.draft(2).ingredients.length, 2);
});

test("同じ完成品と配合なら、入力順やメモ、完成個数が違っても登録できない", () => {
  const book = fresh();
  const same = draft(book, {
    name: " 回復薬グレート　", quantity: 2, memo: "メモを変更",
    ingredients: [{ name: "ハチミツ", quantity: "01" }, { name: " 回復薬", quantity: 1 }],
  });
  assert.match(book.saveRecipe(same).errors["ingredient-0"], /002/);
  assert.equal(book.search().length, 12);
  assert.equal(book.saveRecipe({ ...same, name: "別の完成品" }).id, 13);
  const different = { ...same, ingredients: [{ name: "回復薬", quantity: 1 }] };
  assert.equal(book.saveRecipe(different).id, 14);
  assert.equal(book.methods(book.named(same.name).id).length, 2);
});

test("編集や付け替えでも既存の配合を重複させず、対象自身の更新は許可する", () => {
  const book = fresh();
  const original = book.draft(1);
  const id = book.saveRecipe(draft(book, {
    name: original.name, ingredients: [{ name: "薬草", quantity: 2 }],
  })).id;
  assert.equal(book.saveRecipe({ ...book.draft(id), memo: "変更" }).id, id);
  const change = { ...book.draft(id), description: "変更しない", ingredients: original.ingredients };
  assert.match(book.saveRecipe(change).errors["ingredient-0"], /001/);
  assert.equal(book.draft(id).ingredients[0].quantity, 2);
  assert.equal(book.draft(1).description, original.description);
  const replace = { ...book.draft(3), mode: "replace", name: original.name, ingredients: original.ingredients };
  assert.match(book.saveRecipe(replace).errors["ingredient-0"], /001/);
  assert.equal(book.draft(3).name, "解毒薬");
});

test("作り方の追加・改名・共有範囲・完成品の付け替え", () => {
  const book = fresh();
  const potion = book.named("回復薬");
  const another = book.saveRecipe(draft(book, {
    name: potion.name, category: "罠", ingredients: [{ name: "薬草", quantity: 2 }],
  })).id;
  assert.deepEqual(book.methods(potion.id).map(r => r.id), [1, another]);
  assert.equal(potion.product.category, "回復");
  const change = { ...book.draft(another), mode: "rename", name: "回復薬・改",
    quantity: 3, memo: "追加分", category: "補助", description: "共有する説明" };
  assert.equal(book.saveRecipe(change).id, another);
  assert.equal(book.draft(1).category, "補助");
  assert.equal(book.draft(1).description, "共有する説明");
  assert.equal(book.draft(1).quantity, 1);
  assert.equal(book.draft(1).memo, "");
  assert.equal(book.draft(2).ingredients[0].name, "回復薬・改");
  assert.ok(book.saveRecipe({ ...change, name: "ハチミツ" }).errors.name);
  book.saveRecipe({ ...book.draft(another), mode: "replace", name: "解毒薬" });
  assert.equal(book.methods(potion.id).length, 1);
  assert.equal(book.draft(another).category, "回復");
  assert.equal(book.draft(another).quantity, 3);
  book.saveRecipe({ ...book.draft(1), mode: "replace", name: "別の完成品" });
  assert.equal(potion.product, undefined);
  assert.ok(potion.sources.length);
});

test("兼用する素材の改名、使用中の保護、最後の使用先と素材登録を順に削除", () => {
  const book = fresh();
  const id = book.named("回復薬").id;
  assert.ok(book.renameMaterial(id, " ハチミツ ").name);
  book.renameMaterial(id, " 新回復薬 ");
  assert.equal(book.draft(1).name, "新回復薬");
  assert.equal(book.draft(2).ingredients[0].name, "新回復薬");
  assert.equal(book.removeMaterial(id), false);
  book.removeRecipe(2);
  assert.equal(book.named("回復薬グレート"), undefined);
  assert.equal(book.materials("新回復薬").length, 1);
  assert.equal(book.removeMaterial(id), true);
  assert.equal(book.materials("新回復薬").length, 0);
  assert.equal(book.methods(id).length, 1);
  assert.equal(book.draft(1).name, "新回復薬");
});

test("複数の入手先を個別に管理し全使用先に反映する", () => {
  const book = fresh();
  const honey = book.named("ハチミツ");
  const values = { field: "", area: "", note: "  " };
  assert.ok(book.saveSource(honey.id, null, values).field);
  assert.ok(book.saveSource(honey.id, null, { ...values, area: "-2" }).area);
  book.saveSource(honey.id, null, { ...values, note: "購入" });
  book.saveSource(honey.id, 0, { ...values, area: "10", field: "緋の森" });
  book.removeSource(honey.id, 1);
  assert.deepEqual(honey.sources.map(s => s.note), ["", "購入"]);
  assert.equal(fresh().named("ハチミツ").sources[0].area, "8");
  assert.equal(book.search({ materialId: honey.id }).length, 2);
  for (const r of book.search({ materialId: honey.id })) {
    const row = r.ingredients.find(i => i.itemId === honey.id);
    assert.equal(book.item(row.itemId).sources[0].area, "10");
  }
});

test("完成品に素材の役割を追加しても作り方は維持し、最後の作り方を消しても素材は残る", () => {
  const book = fresh();
  const product = book.named("回復薬グレート");
  const creation = draft(book, { ingredients: [{ name: product.name, quantity: 1 }] });
  assert.equal(product.sources, undefined);
  const result = book.saveRecipe(creation);
  assert.ok(result.id);
  assert.deepEqual(product.sources, []);
  assert.equal(book.methods(product.id).length, 1);
  book.removeRecipe(2);
  assert.equal(book.methods(product.id).length, 0);
  assert.equal(product.product, undefined);
  assert.equal(book.inUse(product.id), true);
  book.removeRecipe(result.id);
  assert.equal(book.removeMaterial(product.id), true);
  assert.equal(book.item(product.id), undefined);
});
