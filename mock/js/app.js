"use strict";

(() => {
  const book = createBook(sampleBook);
  const view = createViews(book);
  const app = document.getElementById("app");
  const dialog = document.getElementById("confirm");
  const status = document.getElementById("status");
  const wide = matchMedia("(min-width: 1024px)");
  const get = id => document.getElementById(id);
  let filters, pages, cursor, page, session;
  let draft, editor, deletion, combo;
  let noticeTimer;
  history.scrollRestoration = "manual";

  function notify(message) {
    clearTimeout(noticeTimer);
    status.textContent = message;
    if (message) noticeTimer = setTimeout(() => { status.textContent = ""; }, 2200);
  }

  function logout() {
    session = null;
    pages = [];
    page = draft = filters = editor = deletion = combo = null;
    notify("");
    app.innerHTML = view.login();
    window.scrollTo(0, 0);
  }

  function login(form) {
    const missing = [get("login-id"), get("login-password")].find(input => !input.value.trim());
    if (missing) {
      form.querySelector(".hint").hidden = true;
      form.querySelector(".login-error").hidden = false;
      missing.focus();
      return;
    }
    form.reset();
    session = Date.now();
    filters = {
      recipes: { query: "", category: "", materialId: null, sort: "number", favorites: false },
      materials: { query: "" },
    };
    cursor = 0;
    visit({ tab: "recipes" }, false);
  }

  const rows = tab => tab === "recipes" ? book.search(filters.recipes) : book.materials(filters.materials.query);
  const exists = p => p.tab === "recipes" ? !!book.recipe(p.id) : !!book.item(p.id)?.sources;
  const target = p => p.tab === "recipes" ? book.item(book.recipe(p.id)?.productId) : book.item(p.id);
  const moveFocus = element => element?.focus({ preventScroll: true });

  function rememberPosition() {
    if (!page || draft) return;
    if (wide.matches) {
      page.listTop = get("list").scrollTop;
      page.detailTop = get("detail").scrollTop;
    } else if (page.open) {
      page.detailTop = window.scrollY;
    } else {
      page.listTop = window.scrollY;
    }
    page.focus = document.activeElement.id;
    filters[page.tab].top = page.listTop;
  }

  function restorePosition() {
    if (wide.matches) {
      get("list").scrollTop = page.listTop || 0;
      get("detail").scrollTop = page.detailTop || 0;
    } else {
      window.scrollTo(0, (page.open ? page.detailTop : page.listTop) || 0);
    }
  }

  // 履歴には位置だけを置く。レシピ、検索条件、編集中の値はメモリ内で管理する。
  function visit(next, push = true) {
    notify("");
    if (push) {
      rememberPosition();
      pages.length = ++cursor;
    }
    page = pages[cursor] = next;
    history[push ? "pushState" : "replaceState"]({ session, cursor }, "");
    editor = combo = null;
    if (!next.form) draft = null;
    render();
  }

  function showList(tab, focusSearch = false) {
    const f = filters[tab];
    visit({ tab, id: f.selected, listTop: focusSearch ? 0 : f.top });
    if (focusSearch) {
      get("query").focus();
      get("query").select();
    }
  }

  function back() {
    if (page.parent != null || page.form || page.fromList) {
      history.back();
    } else {
      visit({ tab: page.tab, id: page.id, listTop: page.listTop, focus: `row-${page.id}` }, false);
    }
  }

  window.addEventListener("popstate", event => {
    if (!session || event.state?.session !== session || !pages[event.state.cursor]) {
      logout();
      return;
    }
    rememberPosition();
    if (dialog.open) dialog.close();
    editor = combo = draft = null;
    cursor = event.state.cursor;
    page = pages[cursor];
    // 取り消したフォームは履歴から開き直しても未確定の入力を復活させない。
    page.form = false;
    render();
  });

  function select(id) {
    if (!wide.matches) {
      visit({ tab: page.tab, id, open: true, fromList: true, listTop: window.scrollY });
      pages[cursor - 1].focus = `row-${id}`;
      pages[cursor - 1].id = id;
      return;
    }
    rememberPosition();
    editor = null;
    Object.assign(page, { id, open: true, detailTop: 0, parent: null, focus: `row-${id}` });
    renderResults();
    get("detail").scrollTop = 0;
    moveFocus(get(page.focus));
  }

  function follow(tab, id, origin) {
    visit({ tab, id, open: true, parent: cursor, listTop: filters[tab].top });
    pages[page.parent].focus = origin;
    get(`row-${id}`)?.scrollIntoView({ block: "nearest" });
  }

  function renderResults() {
    const { tab } = page;
    const f = filters[tab];
    if (f.materialId && !book.item(f.materialId)?.sources) f.materialId = null;
    const list = rows(tab);
    if (page.open && !exists(page)) {
      page.open = false;
      page.parent = null;
    }
    if (!page.open && !list.some(row => row.id === page.id)) {
      page.id = list[0]?.id;
    }
    if (page.parent != null && !exists(pages[page.parent])) page.parent = null;
    f.selected = page.id;
    app.classList.toggle("display-detail", !!page.open);
    if (get("count")) get("count").textContent = `${list.length} 件`;
    get("results").innerHTML = view.results(tab, list, page.id, f);
    renderDetail();
  }

  function renderDetail() {
    const caller = page.parent == null ? "" : target(pages[page.parent])?.name;
    get("detail").innerHTML = !page.id ? "" : page.tab === "recipes"
      ? view.recipeDetail(book.recipe(page.id), caller)
      : view.materialDetail(book.item(page.id), caller, editor);
  }

  function render() {
    combo = null;
    if (draft) {
      app.innerHTML = view.recipeForm(draft);
      app.scrollTop = 0;
      window.scrollTo(0, 0);
      moveFocus(app.querySelector("h1"));
      return;
    }
    app.innerHTML = view.catalogue(page.tab, filters[page.tab]);
    renderResults();
    restorePosition();
    const focus = get(page.focus) || app.querySelector(page.open ? "#detail h2" : "h1");
    moveFocus(focus);
  }

  function filterBy(values, focus, replaceControls = false) {
    Object.assign(filters[page.tab], values);
    Object.assign(page, { open: false, parent: null, fromList: false, detailTop: 0, listTop: 0, focus });
    editor = null;
    if (replaceControls) render();
    else {
      renderResults();
      get("detail").scrollTop = 0;
    }
  }

  wide.addEventListener("change", event => {
    if (!page || draft) return;
    if (!event.matches && page.id) {
      page.open = true;
      app.classList.add("display-detail");
    }
    restorePosition();
  });

  function toggleFavorite(id, origin) {
    rememberPosition();
    const list = rows(page.tab);
    const index = list.findIndex(r => r.id === id);
    const saved = book.toggleFavorite(id);
    if (!saved && filters.recipes.favorites && page.id === id && index >= 0) {
      page.id = list[index + 1]?.id ?? list[index - 1]?.id;
      page.open = false;
      page.parent = null;
    }
    renderResults();
    restorePosition();
    moveFocus(get(origin) || get(`row-${page.id}`) || app.querySelector(".empty"));
    notify(saved ? "マイリストに追加しました" : "マイリストから外しました");
  }

  function edit(id) {
    rememberPosition();
    draft = book.draft(id);
    visit({ ...page, form: true });
  }

  function productMode(mode) {
    const original = book.draft(draft.id);
    draft.mode = mode;
    draft.name = mode === "replace" ? "" : original.name;
    if (mode !== "rename") {
      draft.category = mode === "replace" ? "" : original.category;
      draft.description = mode === "replace" ? "" : original.description;
    }
    get("product-fields").innerHTML = view.productFields(draft);
    (get("name") || get("category")).focus();
  }

  function updateRows(index) {
    get("ingredient-rows").innerHTML = view.ingredientRows(draft);
    (get(`ingredient-${index}`) || get("add")).focus();
  }

  function startEditor(type, index) {
    editor = { type, index };
    renderDetail();
    get(type === "name" ? "name" : "field").focus();
  }

  function clearErrors(form) {
    form.querySelectorAll(".error").forEach(node => node.remove());
    form.querySelectorAll("[aria-invalid]").forEach(node => {
      node.removeAttribute("aria-invalid");
      node.removeAttribute("aria-describedby");
    });
  }

  function showErrors(form, errors) {
    for (const [id, message] of Object.entries(errors)) {
      const input = get(id);
      const error = document.createElement("p");
      error.className = "error";
      error.id = id + "-error";
      error.textContent = message;
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", error.id);
      (input.closest(".combo") || input.closest(".control") || input).after(error);
    }
    const first = form.querySelector("[aria-invalid]");
    first.focus();
    closeChoices();
    first.scrollIntoView({ block: "center" });
  }

  function save(form) {
    clearErrors(form);
    if (form.id === "login") return login(form);
    if (form.id === "recipe") {
      const result = book.saveRecipe(draft);
      if (result.errors) return showErrors(form, result.errors);
      if (draft.id) {
        // 編集フォームの履歴を詳細に置き換えると同じ詳細が2回続く。元の詳細へ戻して再描画する。
        Object.assign(pages[cursor - 1], { open: true, detailTop: 0, focus: null });
        form.inert = true;
        history.back();
        notify("変更を保存しました");
      } else {
        visit({ tab: "recipes", id: result.id, open: true, fromList: true, listTop: page.listTop }, false);
        notify("レシピを登録しました");
      }
      return;
    }
    const values = Object.fromEntries(new FormData(form));
    const errors = form.id === "rename" ? book.renameMaterial(page.id, values.name)
      : book.saveSource(page.id, editor.index, values);
    if (errors) return showErrors(form, errors);
    rememberPosition();
    editor = null;
    render();
    notify(form.id === "rename" ? "素材名を保存しました" : "入手先を保存しました");
  }

  function askDelete(type, index, origin) {
    deletion = { type, index, id: page.id, origin };
    dialog.innerHTML = view.confirmation(type, page.id, index);
    dialog.showModal();
    dialog.querySelector("[autofocus]").focus();
  }

  function confirmDelete() {
    const { type, index, id } = deletion;
    dialog.close();
    if (type === "source") {
      book.removeSource(id, index);
      renderResults();
      notify("入手先を削除しました");
      return;
    }
    const list = rows(page.tab);
    const at = list.findIndex(entry => entry.id === id);
    if (type === "recipe") book.removeRecipe(id);
    else {
      if (!book.removeMaterial(id)) return notify("レシピで使用中のため削除できません");
      if (filters.recipes.materialId === id) filters.recipes.materialId = null;
    }
    const selected = list[at + 1]?.id ?? list[at - 1]?.id;
    visit({ tab: page.tab, id: selected, listTop: page.listTop }, false);
    const focus = get(`row-${page.id}`) || app.querySelector(".empty");
    focus?.focus();
    notify(type === "recipe" ? "レシピを削除しました" : "素材を削除しました");
  }

  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    if (deletion?.origin.isConnected) deletion.origin.focus();
    deletion = null;
    dialog.replaceChildren();
  });

  function closeChoices() {
    if (!combo) return;
    combo.input.setAttribute("aria-expanded", "false");
    combo.input.removeAttribute("aria-activedescendant");
    combo.list.hidden = true;
    combo = null;
  }

  function openChoices(input) {
    if (input.readOnly) return;
    closeChoices();
    const list = get(input.id + "-options");
    list.innerHTML = view.suggestions(input.dataset.combo, input.value);
    const options = Array.from(list.querySelectorAll('[role="option"]'));
    options.forEach((option, index) => { option.id = input.id + "-option-" + index; });
    list.hidden = false;
    list.classList.remove("above");
    const rect = input.getBoundingClientRect();
    const space = window.innerHeight - rect.bottom - (wide.matches ? 16 : 92);
    list.classList.toggle("above", space < Math.min(200, list.offsetHeight) && rect.top > space);
    combo = { input, list, options, index: -1 };
    input.setAttribute("aria-expanded", "true");
  }

  function syncProduct(name) {
    const previous = book.named(draft.name)?.product;
    const existing = book.named(name)?.product;
    draft.name = name;
    if (previous || existing) {
      draft.category = existing?.category ?? "";
      draft.description = existing?.description ?? "";
      get("category").value = draft.category;
      get("category").disabled = !!existing;
      get("description").value = draft.description;
      get("description").readOnly = !!existing;
      get("shared-hint").hidden = !existing;
      get("save-recipe").textContent = view.recipeSubmitLabel(draft);
    }
  }

  function choose(option) {
    const { input } = combo;
    const type = input.dataset.combo;
    const choice = book.item(Number(option.dataset.id));
    const name = choice?.name ?? input.value.trim();
    closeChoices();
    if (type === "filter") {
      filterBy({ materialId: choice.id }, "material", true);
    } else if (type === "product") {
      syncProduct(name);
      get("product-fields").innerHTML = view.productFields(draft);
      (get("category").disabled ? get("quantity") : get("category")).focus();
    } else {
      const index = Number(input.id.split("-")[1]);
      Object.assign(draft.ingredients[index], { name, added: !choice });
      get("ingredient-rows").innerHTML = view.ingredientRows(draft);
      get(`amount-${index}`).focus();
    }
  }

  function handleInput(input) {
    const { id, value } = input;
    if (id === "query") {
      filterBy({ query: value }, id);
    } else if (draft) {
      if (id.startsWith("ingredient-")) {
        const row = draft.ingredients[Number(id.split("-")[1])];
        row.name = value;
        row.added = false;
        input.closest(".combo").parentElement.querySelector(".new-tag")?.remove();
        if (!draft.ingredients.some(i => i.added)) get("ingredient-rows").querySelector(".hint")?.remove();
      } else if (id.startsWith("amount-")) {
        draft.ingredients[Number(id.split("-")[1])].quantity = value;
      } else if (input.dataset.combo === "product") {
        syncProduct(value);
      } else if (input.name) {
        draft[input.name] = value;
      }
    } else if (id === "category" || id === "sort") {
      filterBy({ [id]: value }, id);
    }
    if (input.dataset.combo) openChoices(input);
  }

  app.addEventListener("compositionend", event => handleInput(event.target));
  app.addEventListener("input", event => {
    if (!event.isComposing) handleInput(event.target);
  });
  app.addEventListener("focusin", event => {
    if (event.target.dataset.combo) openChoices(event.target);
    else closeChoices();
  });
  app.addEventListener("focusout", event => {
    if (event.target.dataset.combo === "filter" && !event.target.readOnly) event.target.value = "";
    if (combo?.input === event.target) closeChoices();
  });
  app.addEventListener("pointerdown", event => {
    if (event.target.closest('[role="option"]')) event.preventDefault();
  });
  app.addEventListener("keydown", event => {
    if (event.isComposing || !event.target.dataset.combo) return;
    if (event.key === "Escape") return closeChoices();
    if (event.key === "Enter" && combo) {
      event.preventDefault();
      const option = combo.options[Math.max(0, combo.index)];
      if (option) choose(option);
      return;
    }
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    if (!combo) openChoices(event.target);
    if (!combo?.options.length) return;
    const { options, input, index } = combo;
    const delta = event.key === "ArrowDown" ? 1 : -1;
    combo.index = index === -1 && delta < 0 ? options.length - 1 : (index + delta + options.length) % options.length;
    options.forEach((option, i) => option.setAttribute("aria-selected", String(i === combo.index)));
    const current = options[combo.index];
    current.scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", current.id);
  });

  app.addEventListener("submit", event => {
    event.preventDefault();
    closeChoices();
    save(event.target);
  });

  function togglePassword(button) {
    const input = get("login-password");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-label", show ? "パスワードを隠す" : "パスワードを表示");
    button.setAttribute("aria-pressed", String(show));
  }

  document.addEventListener("click", event => {
    const option = event.target.closest('[role="option"]');
    if (option && combo) return choose(option);
    if (event.target.dataset.combo) {
      if (!combo) openChoices(event.target);
      return;
    }
    closeChoices();
    const button = event.target.closest("[data-action]");
    if (!button || button.disabled) return;
    const id = Number(button.dataset.id);
    switch (button.dataset.action) {
      case "eye": return togglePassword(button);
      case "logout": return logout();
      case "recipes": return showList("recipes");
      case "materials": return showList("materials");
      case "focus-search": return showList(page.tab, true);
      case "all": return filterBy({ favorites: false }, "all", true);
      case "favorites": return filterBy({ favorites: true }, "favorites", true);
      case "clear-material":
        filterBy({ materialId: null }, "material", true);
        return closeChoices();
      case "reset": return filterBy({ query: "", materialId: null, category: "" }, "query", true);
      case "select": return select(id);
      case "star": return toggleFavorite(id, button.id);
      case "ingredient": return follow("materials", id, button.id);
      case "method": return follow("recipes", id, button.id);
      case "back":
      case "cancel-form": return back();
      case "create": return edit();
      case "edit": return edit(page.id);
      case "rename-product": return productMode("rename");
      case "replace": return productMode("replace");
      case "keep-product": return productMode("edit");
      case "add-row":
        draft.ingredients.push({ name: "", quantity: 1 });
        return updateRows(draft.ingredients.length - 1);
      case "remove-row":
        draft.ingredients.splice(id, 1);
        return updateRows(id);
      case "rename": return startEditor("name");
      case "add-source": return startEditor("source");
      case "edit-source": return startEditor("source", id);
      case "cancel-editor":
        editor = null;
        return renderDetail();
      case "delete-recipe": return askDelete("recipe", null, button);
      case "delete-material": return askDelete("material", null, button);
      case "delete-source": return askDelete("source", id, button);
      case "cancel-delete": return dialog.close();
      case "confirm-delete": return confirmDelete();
    }
  });

  logout();
})();
