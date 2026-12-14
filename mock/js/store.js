"use strict";

function createBook(seed) {
  const { categories } = seed;
  const icons = new Map([...seed.materials, ...seed.recipes].map(entry => [entry.name, entry.icon]));
  const items = [];
  const recipes = [];
  let nextItem = 1;
  let nextRecipe = 1;
  const item = id => items.find(entry => entry.id === id);
  const named = name => items.find(entry => entry.name === name.trim());
  const recipe = id => recipes.find(entry => entry.id === id);
  const byNumber = (a, b) => (a.number ?? Infinity) - (b.number ?? Infinity) || a.id - b.id;
  const methods = id => recipes.filter(r => r.productId === id).sort(byNumber);
  const inUse = id => recipes.some(r => r.ingredients.some(i => i.itemId === id));

  // 名前は完成品と素材で共通。sources が空配列なら、入手先未登録の素材。
  function ensureItem(name) {
    let value = named(name);
    if (!value) {
      value = { id: nextItem++, name: name.trim(), icon: icons.get(name.trim()) };
      items.push(value);
    }
    return value;
  }

  for (const material of seed.materials) {
    ensureItem(material.name).sources = material.sources.map(s => ({
      field: "", area: "", note: "", ...s,
    }));
  }
  for (const r of seed.recipes) {
    const target = ensureItem(r.name);
    target.product = { category: r.category, description: r.description };
    recipes.push({
      id: nextRecipe++, productId: target.id, number: r.number, quantity: 1,
      memo: r.memo || "", favorite: false,
      ingredients: r.ingredients.map(name => ({ itemId: named(name).id, quantity: 1 })),
    });
  }

  function materials(query = "") {
    return items.filter(i => i.sources && i.name.includes(query.trim()));
  }

  function search({ query = "", materialId, category, favorites, sort } = {}) {
    return recipes.filter(r => {
      const product = item(r.productId);
      return product.name.includes(query.trim())
        && (!materialId || r.ingredients.some(i => i.itemId === materialId))
        && (!category || product.product.category === category)
        && (!favorites || r.favorite);
    }).sort(sort === "new" ? (a, b) => b.id - a.id : byNumber);
  }

  function draft(id) {
    const r = recipe(id);
    const product = r && item(r.productId);
    return {
      id, mode: r ? "edit" : "create",
      name: product?.name || "", category: product?.product.category || "",
      description: product?.product.description || "",
      number: r?.number ?? "", quantity: r?.quantity ?? 1, memo: r?.memo || "",
      ingredients: r ? r.ingredients.map(i => ({
        name: item(i.itemId).name, quantity: i.quantity,
      })) : [{ name: "", quantity: 1 }],
    };
  }

  function nameError(value, renameId) {
    const name = value.trim();
    if (!name) return "名前を入力してください。";
    if (Array.from(name).length > 100) return "名前は100文字以内で入力してください。";
    const match = named(name);
    if (renameId && match && match.id !== renameId) return "この名前は登録済みです。別の名前を入力してください。";
  }

  function integer(value, min = 1, max = 4294967295) {
    return /^\d+$/.test(String(value).trim()) && Number(value) >= min && Number(value) <= max;
  }

  function validateRecipe(d, current, target) {
    const errors = {};
    const name = nameError(d.name, d.mode === "rename" && current.productId);
    if (name) errors.name = name;
    if (!categories.includes(d.category)) errors.category = "カテゴリを選んでください。";
    if (String(d.number).trim() !== "") {
      if (!integer(d.number, 0)) errors.number = "番号は0以上の整数で入力してください。";
      else if (recipes.some(r => r.id !== d.id && r.number === Number(d.number))) {
        errors.number = "この番号は登録済みです。";
      }
    }
    const invalidQuantity = "1以上の整数を入力してください。";
    if (!integer(d.quantity)) errors.quantity = invalidQuantity;
    if (!d.ingredients.length) errors.add = "必要素材を1種類以上追加してください。";
    const seen = new Set();
    d.ingredients.forEach((row, index) => {
      const key = `ingredient-${index}`;
      const value = row.name.trim();
      const problem = nameError(value);
      const existing = named(value);
      const identity = existing?.id ?? (value === d.name.trim() && target ? target.id : value);
      if (problem) errors[key] = problem;
      else if (seen.has(identity)) errors[key] = "同じ素材があります。先の行の個数を変更してください。";
      else if (!existing && !row.added) errors[key] = "候補から「この名前で追加」を選んでください。";
      seen.add(identity);
      if (!integer(row.quantity)) errors[`amount-${index}`] = invalidQuantity;
    });
    return errors;
  }

  function dropUnusedRole(productId) {
    if (methods(productId).length) return;
    const value = item(productId);
    delete value.product;
    if (!value.sources) items.splice(items.indexOf(value), 1);
  }

  function saveRecipe(d) {
    const current = recipe(d.id);
    const editing = d.mode === "edit" || d.mode === "rename";
    const target = editing ? item(current.productId) : named(d.name);
    const errors = validateRecipe(d, current, target);
    if (Object.keys(errors).length) return { errors };

    // 検証成功後にだけ、完成品と素材の役割をまとめて確定する。
    const previousId = current?.productId;
    const product = target || ensureItem(d.name);
    if (editing || !product.product) {
      product.product = { category: d.category, description: d.description.trim() };
    }
    const ingredients = d.ingredients.map(row => {
      const material = row.name.trim() === d.name.trim() ? product : ensureItem(row.name);
      material.sources ??= [];
      return { itemId: material.id, quantity: Number(row.quantity) };
    });
    if (d.mode === "rename") product.name = d.name.trim();
    const saved = current || { id: nextRecipe++, favorite: false };
    Object.assign(saved, {
      productId: product.id, number: String(d.number).trim() === "" ? null : Number(d.number),
      quantity: Number(d.quantity), ingredients, memo: d.memo.trim(),
    });
    if (!current) recipes.push(saved);
    if (previousId && previousId !== product.id) dropUnusedRole(previousId);
    return { id: saved.id };
  }

  function removeRecipe(id) {
    const r = recipe(id);
    if (!r) return;
    recipes.splice(recipes.indexOf(r), 1);
    dropUnusedRole(r.productId);
  }

  function toggleFavorite(id) {
    const r = recipe(id);
    r.favorite = !r.favorite;
    return r.favorite;
  }

  function renameMaterial(id, value) {
    const error = nameError(value, id);
    if (error) return { name: error };
    item(id).name = value.trim();
  }

  function saveSource(id, index, values) {
    const field = values.field.trim();
    const area = values.area.trim();
    const note = values.note.trim();
    const errors = {};
    if (!field && !area && !note) errors.field = "入手先を1項目以上入力してください。";
    if (Array.from(field).length > 100) errors.field = "100文字以内で入力してください。";
    if (area && !integer(area, 0, 65535)) errors.area = "エリア番号は0〜65535の整数で入力してください。";
    if (Object.keys(errors).length) return errors;
    const sources = item(id).sources;
    sources[index ?? sources.length] = { field, area, note };
  }

  function removeSource(id, index) {
    item(id).sources.splice(index, 1);
  }

  function removeMaterial(id) {
    const value = item(id);
    if (!value?.sources || inUse(id)) return false;
    delete value.sources;
    if (!value.product) items.splice(items.indexOf(value), 1);
    return true;
  }

  return {
    categories, items, item, named, recipe, methods, inUse, materials, search, draft,
    saveRecipe, removeRecipe, toggleFavorite, renameMaterial, saveSource, removeSource, removeMaterial,
  };
}

if (typeof module !== "undefined") module.exports = createBook;
