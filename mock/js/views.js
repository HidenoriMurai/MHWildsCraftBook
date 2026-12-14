"use strict";

function createViews(book) {
  // テンプレートに挿入する入力値は、テキスト・属性値ともにエスケープする。
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => entities[char]);
  const paths = {
    book: "M12 6C9 4 6 3 2 4v15c4-1 7 0 10 2 3-2 6-3 10-2V4c-4-1-7 0-10 2Z M12 6v15",
    leaf: "M20 3C14 7 8 3 4 11c-3 9 7 12 13 7 4-3 4-9 3-15ZM3 22 15 10M9 16h5",
    pin: "M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 0 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    star: "M12 2 15 8.4 22 9.2 16.8 14 18.2 21 12 17.4 5.8 21 7.2 14 2 9.2 9 8.4Z",
    search: "M16.5 16.5 22 22M18.5 10.5a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
    plus: "M12 4v16M4 12h16",
    down: "M5 9l7 7 7-7",
    right: "M9 5l7 7-7 7",
    back: "M20 12H4m7-7-7 7 7 7",
    close: "M6 6l12 12M18 6 6 18",
    sort: "M6 20V4L2 8M6 4l4 4M18 4v16l-4-4M18 20l4-4",
    filter: "M3 7h4m4 0h10M7 4v6M3 17h11m4 0h3M18 4v6",
    edit: "M4 16 16 4a2.8 2.8 0 0 1 4 4L8 20l-5 1ZM14 6l4 4M13 20h8",
    trash: "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    note: "M5 3h14v13l-5 5H5ZM14 21v-5h5M9 8h6m-6 4h6",
    info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 7v.5m0 4v5",
    eye: "M2 12Q12-3 22 12 12 27 2 12ZM15.2 12a3.2 3.2 0 1 1-6.4 0 3.2 3.2 0 1 1 6.4 0",
    user: "M4 21v-2a8 6 0 0 1 16 0v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    lock: "M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
    logout: "M10 4H4v16h6M10 12h12m-5-5 5 5-5 5",
  };
  const icon = name => `<svg class="icon icon-${name}" aria-hidden="true" viewBox="0 0 24 24">
    <path d="${paths[name]}"/></svg>`;
  const image = value => {
    const defaults = ["potion", "boost", "trap", "catalyst", "orb"];
    const asset = value.icon || defaults[book.categories.indexOf(value.product?.category)] || "herb";
    return `<img class="item-icon" src="assets/${asset}.svg" alt="">`;
  };
  const number = (r, full = false) => (full ? "No. " : "") + book.recipeNumber(r);
  const ingredients = r => r.ingredients.map(i => `${esc(book.item(i.itemId).name)} ×${i.quantity}`).join(" ＋ ");
  const badge = category => `<span class="tag cat-${book.categories.indexOf(category)}">${category}</span>`;
  const star = (r, location) => `<button class="star" data-action="star" data-id="${r.id}" id="${location}-star-${r.id}"
    aria-pressed="${r.favorite}" aria-label="${number(r, true)} ${esc(book.item(r.productId).name)}をお気に入り${r.favorite ? "から外す" : "に追加"}">
    ${icon("star")}</button>`;
  const tag = '<span class="tag">作り方あり</span>';
  const button = (action, label, symbol, css = "outline", attrs = "") =>
    `<button type="button" class="btn ${css}" data-action="${action}" ${attrs}>${symbol ? icon(symbol) : ""}${label}</button>`;

  function login() {
    return `<main class="login">
      <div class="cover">
        <img src="assets/crest.svg" alt="">
        <h1>MHWildsCraftBook</h1><p>調合図鑑</p>
      </div>
      <div class="login-side">
        <form class="login-card panel" id="login" autocomplete="off" novalidate>
          <h2>ログイン</h2>
          <label for="login-id">ログインID</label>
          <div class="control">${icon("user")}<input id="login-id" required autocomplete="off"></div>
          <label for="login-password">パスワード</label>
          <div class="control">${icon("lock")}
            <input id="login-password" type="password" required autocomplete="off">
            <button type="button" class="eye" data-action="eye" aria-label="パスワードを表示" aria-pressed="false">${icon("eye")}</button>
          </div>
          <div class="login-message">
            <p class="hint">モック用に、両方の欄に任意の仮の文字を入力してください。</p>
            <div class="login-error" role="alert" hidden>${icon("info")}<span>ログインできませんでした。<br>IDとパスワードをご確認ください。</span></div>
          </div>
          <button class="btn primary" type="submit">ログイン</button>
        </form>
      </div>
    </main>`;
  }

  function navigation(tab, mobile) {
    return `<nav class="${mobile ? "bottom" : "top"}" aria-label="メイン">
      ${["recipes", "materials"].map((key, index) => `<button data-action="${key}" ${tab === key ? 'aria-current="page"' : ""}>
        ${icon(index ? "leaf" : "book")}${index ? "素材" : "レシピ"}</button>`).join("")}
      ${mobile ? button("focus-search", "検索", "search", "find") : ""}
    </nav>`;
  }

  function shell(tab, content, form = false) {
    return `<header><div class="wrap bar">
      <div class="brand"><img src="assets/logo.svg" alt="">MHWildsCraftBook</div>
      ${navigation(tab, false)}
      ${button("logout", "ログアウト", "logout", "logout")}
    </div></header>
    <main class="wrap">${content}</main>${form ? "" : navigation(tab, true)}`;
  }

  function combo(id, type, value, placeholder = "", accessibleName = "") {
    const isFilter = type === "filter";
    const selected = isFilter && value;
    return `<div class="combo">
      <div class="control ${isFilter ? "with-icon" : ""}">
        ${isFilter ? icon("leaf") : ""}
        <input name="${id}" id="${id}" data-combo="${type}" value="${esc(value)}" placeholder="${placeholder}" autocomplete="off"
          role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="${id}-options"
          ${isFilter ? 'aria-label="素材を指定"' : "required"} ${selected ? "readonly" : ""}
          ${accessibleName ? `aria-label="${accessibleName}"` : ""}>
        ${selected ? button("clear-material", "", "close", "clear", 'aria-label="素材の条件を外す"') : icon("down")}
      </div>
      <div class="options" id="${id}-options" role="listbox" hidden></div>
    </div>`;
  }

  function suggestions(type, query) {
    const name = query.trim();
    const choices = type === "filter" ? book.materials(name) : book.items.filter(i => i.name.includes(name));
    const html = choices.map(i => `<div role="option" data-id="${i.id}">${esc(i.name)}</div>`);
    if (name && type !== "filter" && !book.named(name)) {
      html.unshift(`<div role="option" data-id="new">${icon("plus")}この名前で追加</div>`);
    }
    return html.join("") || '<div class="no-choice">該当する素材がありません</div>';
  }

  function categorySelect(value, filter = false, locked = false) {
    return `<div class="control select ${filter ? "with-icon" : ""}">
      ${filter ? icon("filter") : ""}
      <select name="category" id="category" aria-label="カテゴリ" ${filter ? "" : "required"} ${locked ? "disabled" : ""}>
        <option value="">${filter ? "全カテゴリ" : "選んでください"}</option>
        ${book.categories.map(c => `<option ${value === c ? "selected" : ""}>${c}</option>`).join("")}
      </select>${icon("down")}
    </div>`;
  }

  function filters(tab, f) {
    const recipeTab = tab === "recipes";
    const label = recipeTab ? "完成品名で検索" : "素材名で検索";
    return `${recipeTab ? `<div class="tabs">
      <button id="all" data-action="all" aria-pressed="${!f.favorites}">すべて</button>
      <button id="favorites" data-action="favorites" aria-pressed="${f.favorites}">${icon("star")}マイリスト</button>
    </div>` : ""}
    <div class="control with-icon search">${icon("search")}
      <input type="search" id="query" aria-label="${label}" placeholder="${label}" value="${esc(f.query)}" autocomplete="off">
    </div>
    ${recipeTab ? `<div class="filters">
      ${combo("material", "filter", book.item(f.materialId)?.name, "素材を指定")}
      ${categorySelect(f.category, true)}
    </div>
    <div class="count-row"><span id="count" role="status"></span>
      <div class="control sort">${icon("sort")}
        <select id="sort" aria-label="並べ替え">
          <option value="number">番号順</option><option value="new" ${f.sort === "new" ? "selected" : ""}>新着順</option>
        </select>${icon("down")}
      </div>
    </div>` : '<p class="material-count">登録済みの素材</p>'}`;
  }

  function catalogue(tab, f) {
    const recipes = tab === "recipes";
    return shell(tab, `<div class="page-title">
      <h1 tabindex="-1">${recipes ? "レシピ" : "素材"}一覧</h1>
      ${recipes ? button("create", '<span><span class="desktop">レシピを</span>登録</span>', "plus", "primary") : ""}
    </div>
    <div class="columns">
      <section id="list" aria-label="${recipes ? "レシピ" : "素材"}の検索と一覧">
        ${filters(tab, f)}<div id="results"></div>
      </section>
      <section id="detail" aria-label="詳細"></section>
    </div>`);
  }

  function sourceTitle(source) {
    if (!source) return "入手先未登録";
    return [esc(source.field), source.area && `エリア ${esc(source.area)}`].filter(Boolean).join("　") || esc(source.note);
  }

  function sourceText(source, compact = false) {
    const note = source?.note;
    const showNote = note && (source.field || source.area) && !(compact && note === "採取");
    return `<span class="source-text">${sourceTitle(source)}${showNote ? `<small>${esc(note)}</small>` : ""}</span>`;
  }

  function results(tab, list, selected, f) {
    const recipeTab = tab === "recipes";
    if (!list.length) {
      let message = `条件に合う${recipeTab ? "レシピ" : "素材"}がありません`;
      let action = button("reset", "条件をクリア", "close");
      if (!recipeTab && !book.materials().length) {
        message = "登録済みの素材がありません";
        action = "レシピの入力時に追加できます。";
      } else if (recipeTab && !book.search().length) {
        message = "レシピがありません";
        action = button("create", "レシピを登録", "plus");
      } else if (f.favorites && !book.search({ favorites: true }).length) {
        message = "まだお気に入りがありません";
        action = `<p>「すべて」から星を付けてください。</p>${button("all", "すべてを表示")}`;
      }
      return `<div class="panel empty" tabindex="-1"><strong>${message}</strong>${action}</div>`;
    }
    const rows = list.map(row => {
      const active = row.id === selected ? 'aria-current="true"' : "";
      const attrs = `data-action="select" id="row-${row.id}" data-id="${row.id}" ${active}`;
      if (recipeTab) {
        const value = book.item(row.productId);
        return `<div class="recipe-row panel">
          <button class="row" ${attrs}>${image(value)}
            <span class="row-text row-title"><small>${number(row)}</small><strong>${esc(value.name)}</strong>${badge(value.product.category)}</span>
          </button>${star(row, "list")}
        </div>`;
      }
      return `<button class="row" ${attrs}>${image(row)}
        <span class="row-text">
          <span class="row-title"><strong>${esc(row.name)}</strong>${book.methods(row.id).length ? tag : ""}</span>
          <span class="summary">${sourceTitle(row.sources[0])}${row.sources.length > 1 ? " ほか" : ""}</span>
        </span>${icon("right")}
      </button>`;
    });
    return `<div class="${recipeTab ? "recipe-rows" : "material-rows panel"}">${rows.join("")}</div>`;
  }

  function backRow(caller, recipes, busy = "") {
    const label = caller ? `${esc(caller)}へ戻る` : recipes ? "レシピ一覧へ" : "素材一覧へ";
    return `<div class="back-row ${caller ? "" : "mobile"}">
      ${button("back", label, "back", "plain")}
      ${button(recipes ? "edit" : "rename", recipes ? "編集" : "名前を編集", "edit", "outline mobile", busy)}
    </div>`;
  }

  function heading(symbol, title, extra) {
    return `<div class="section-title"><h3>${icon(symbol)}${title}</h3>${extra}</div>`;
  }

  function recipeDetail(r, caller) {
    const value = book.item(r.productId);
    return `${backRow(caller, true)}
      <div class="hero panel">
        <div class="hero-top">${image(value)}
          <div><div class="meta">${number(r, true)} ${badge(value.product.category)}</div>
            <h2 tabindex="-1">${esc(value.name)}</h2>
          </div>${star(r, "detail")}
        </div>
        <div class="effect"><strong>完成&nbsp; ${r.quantity} 個</strong><span>${esc(value.product.description)}</span></div>
      </div>
      ${heading("leaf", "必要素材と入手先", `<small>${r.ingredients.length} 種類</small>`)}
      <div class="cards">
        ${r.ingredients.map(i => {
          const m = book.item(i.itemId);
          const craftable = book.methods(m.id).length > 0;
          return `<button class="ingredient panel" data-action="ingredient" id="to-material-${m.id}" data-id="${m.id}">
            <span class="ingredient-top">${image(m)}
              <span class="ingredient-name"><strong>${esc(m.name)}</strong><b>×${i.quantity}</b>
                ${craftable ? `<span class="desktop">${tag}</span>` : ""}
              </span>
              <span class="more"><span class="desktop">素材詳細</span>${icon("right")}</span>
            </span>
            <span class="ingredient-bottom">${icon("pin")}
              <span>${m.sources.length ? m.sources.map(s => sourceText(s, true)).join("") : "入手先未登録"}</span>
              ${craftable ? `<span class="mobile">${tag}</span>` : ""}
            </span>
          </button>`;
        }).join("")}
        <div class="memo panel"><h3>${icon("note")}自分用メモ</h3>
          <p>${esc(r.memo) || '<span class="hint">メモはまだありません</span>'}</p>
        </div>
      </div>
      <div class="detail-actions">
        ${button("delete-recipe", "レシピを削除", "trash", "danger")}
        ${button("edit", "編集する", "edit", "primary desktop")}
      </div>`;
  }

  function methodLinks(m) {
    const methods = book.methods(m.id);
    if (!methods.length) return "";
    const title = heading("book", `${esc(m.name)}の作り方`, `<small>${methods.length} 件</small>`);
    if (methods.length === 1) {
      const r = methods[0];
      return `${title}<div class="method panel">
        <div>${image(m)}<div><small>${number(r, true)}</small><p>${ingredients(r)}</p></div></div>
        ${button("method", "作り方を開く", "book", "primary", `data-id="${r.id}" id="to-recipe-${r.id}"`)}
      </div>`;
    }
    return `${title}<p class="hint">開く作り方を選んでください。</p><div class="methods panel">
      ${methods.map(r => `<button data-action="method" id="to-recipe-${r.id}" data-id="${r.id}">
        <small>${number(r)}</small><span>${ingredients(r)}</span>${icon("right")}</button>`).join("")}
    </div>`;
  }

  const label = (id, title, required = false) =>
    `<label for="${id}">${title}${required ? '<span class="required">必須</span>' : ""}</label>`;
  const input = (id, value, attrs = "") =>
    `<input id="${id}" name="${id}" value="${esc(value)}" ${attrs}>`;
  const warning = text => `<div class="warning">${icon("info")}<span>${text}</span></div>`;
  const editorActions = title => `<div class="editor-actions">
    ${button("cancel-editor", "キャンセル")}
    <button class="btn primary" type="submit">${title}</button>
  </div>`;

  function sourceEditor(m, index) {
    const source = m.sources[index] || {};
    return `<form id="source" class="panel editor" autocomplete="off" novalidate>
      <div class="editor-title"><h3>入手先を${index == null ? "追加" : "編集"}</h3>
        <small>${esc(m.name)}を使うすべてのレシピに反映されます。</small>
      </div>
      <div class="source-fields">
        <div>${label("field", "フィールド名")}${input("field", source.field)}</div>
        <div>${label("area", "エリア番号")}${input("area", source.area, 'inputmode="numeric"')}</div>
      </div>
      <div>${label("note", "入手方法・メモ")}${input("note", source.note)}</div>
      ${editorActions("入手先を保存")}
    </form>`;
  }

  function materialDetail(m, caller, editor) {
    const used = book.inUse(m.id);
    const busy = editor ? "disabled" : "";
    return `${backRow(caller, false, busy)}
      <div class="material-hero panel">${image(m)}
        <div><small>素材</small><h2 tabindex="-1">${esc(m.name)}</h2></div>
        ${button("rename", "名前を編集", "edit", "outline desktop", busy)}
      </div>
      ${editor?.type === "name" ? `<form class="editor panel" id="rename" autocomplete="off" novalidate>
        <div>${label("name", "素材名", true)}${input("name", m.name, "required")}</div>
        ${warning(`この素材を使う全レシピ${m.product ? "と、兼用する完成品" : ""}の名前に反映されます。`)}
        ${editorActions("名前を保存")}
      </form>` : ""}
      ${heading("pin", "入手先", button("add-source", '<span><span class="desktop">入手先を</span>追加</span>', "plus", "outline", busy))}
      <div class="cards">
        ${editor?.type === "source" && editor.index == null ? sourceEditor(m) : ""}
        ${!m.sources.length && editor?.type !== "source" ? '<p class="panel blank">入手先未登録</p>' : ""}
        ${m.sources.map((s, index) => {
          if (editor?.index === index) return sourceEditor(m, index);
          return `<div class="source-row panel">
            <div>${icon("pin")}${sourceText(s)}</div>
            <div>${button("edit-source", "編集", "edit", "plain", `data-id="${index}" ${busy}`)}
              ${button("delete-source", "削除", "trash", "plain red", `data-id="${index}" ${busy}`)}
            </div>
          </div>`;
        }).join("")}
      </div>
      ${methodLinks(m)}
      <div class="material-actions">
        ${button("delete-material", "素材を削除", "trash", "danger", used ? 'disabled aria-describedby="used"' : busy)}
        ${used ? '<small id="used">レシピで使用中のため削除<span class="desktop">できません。</span><span class="mobile">不可</span></small>' : ""}
      </div>`;
  }

  function productFields(d) {
    const current = book.recipe(d.id);
    const old = current && book.item(current.productId);
    const selected = book.named(d.name);
    const lock = (d.mode === "create" || d.mode === "replace") && selected?.product;
    const multiple = old && book.methods(old.id).length > 1;
    let notice = "";
    if (d.mode === "replace") {
      notice = "この作り方だけを別の完成品に付け替えます。";
      if (!multiple) notice += `付け替えると、${esc(old.name)}のカテゴリと効果・説明は消えます。`;
    } else if (d.mode === "rename") {
      notice = `${esc(old.name)}のすべての作り方${old.sources ? "と兼用する素材" : ""}に改名が反映されます。`;
    } else if (multiple) {
      notice = `カテゴリや効果・説明を変更すると、${esc(old.name)}のほかの作り方にも反映されます。`;
    }
    let name = combo("name", "product", d.name, "完成品名を入力または選択");
    if (d.mode === "edit") {
      name = `<div class="current-product">${image(old)}<strong>${esc(old.name)}</strong>
        <div>${button("rename-product", "改名")}${button("replace", "付け替え")}</div></div>`;
    } else if (d.mode === "rename") {
      name = input("name", d.name, "required");
    }
    return `<h2>${icon("book")}完成品 ${current ? '<span class="tag">共有項目</span>' : ""}</h2>
      <div class="field">
        ${d.mode === "edit" ? '<span class="label">完成品名<span class="required">必須</span></span>' : label("name", "完成品名", true)}
        ${name}
        <p class="hint" id="shared-hint" role="status" ${lock ? "" : "hidden"}>
          ${d.mode === "create" ? "別の作り方を追加します。カテゴリと効果・説明は共通です。" : "登録済みのカテゴリと効果・説明を使います。"}
        </p>
        ${current && d.mode !== "edit" ? button("keep-product", "元の完成品に戻す", "back", "plain") : ""}
      </div>
      <div class="field">${label("category", "カテゴリ", true)}${categorySelect(d.category, false, lock)}</div>
      <div class="field">${label("description", "効果・説明")}
        <textarea name="description" id="description" rows="2" ${lock ? "readonly" : ""}>${esc(d.description)}</textarea>
      </div>
      ${notice ? warning(notice) : ""}`;
  }

  function ingredientRows(d) {
    return `<h3>必要素材</h3>
      ${d.ingredients.map((row, index) => `<div class="ingredient-fields">
        <div>
          ${index === 0 ? label("ingredient-0", "素材名", true) : ""}
          ${combo("ingredient-" + index, "ingredient", row.name, "", `${index + 1}行目の素材名`)}
          ${row.added ? '<span class="new-tag tag">新規</span>' : ""}
        </div>
        <div>${index === 0 ? label("amount-0", "個数", true) : ""}
          ${input("amount-" + index, row.quantity, `inputmode="numeric" required aria-label="${index + 1}行目の個数"`)}
        </div>
        ${button("remove-row", "", "close", "plain", `data-id="${index}" aria-label="${index + 1}行目の素材を外す"`)}
      </div>`).join("")}
      ${button("add-row", "素材を追加", "plus", "outline", 'id="add"')}
      ${d.ingredients.some(i => i.added) ? `<p class="hint">${icon("info")}新規素材はレシピと一緒に保存します。</p>` : ""}`;
  }

  function recipeSubmitLabel(d) {
    if (d.id) return "変更を保存";
    return book.named(d.name)?.product ? "別の作り方を追加" : "登録する";
  }

  function recipeForm(d) {
    return shell("recipes", `<div class="page-title"><h1 tabindex="-1">レシピを${d.id ? "編集" : "登録"}</h1></div>
      <form id="recipe" autocomplete="off" novalidate>
        <div class="form-panels">
          <section class="panel" id="product-fields">${productFields(d)}</section>
          <section class="panel">
            <h2>${icon("leaf")}この作り方</h2>
            <div class="field quantities">
              <div><span class="label">レシピ番号</span>
                <span class="recipe-number">${d.id ? number(d, true) : "登録時に自動採番"}</span>
              </div>
              <div>${label("quantity", "完成個数", true)}${input("quantity", d.quantity, 'inputmode="numeric" required')}</div>
            </div>
            <div id="ingredient-rows">${ingredientRows(d)}</div>
            <div class="field">${label("memo", "自分用メモ")}<textarea rows="2" id="memo" name="memo">${esc(d.memo)}</textarea></div>
          </section>
        </div>
        <div class="form-actions">${button("cancel-form", "キャンセル")}
          <button class="btn primary" id="save-recipe" type="submit">${recipeSubmitLabel(d)}</button>
        </div>
      </form>`, true);
  }

  function confirmation(type, id, index) {
    const recipe = type === "recipe" && book.recipe(id);
    const target = book.item(recipe ? recipe.productId : id);
    let title, subtitle, text;
    if (recipe) {
      title = "レシピ";
      subtitle = number(recipe, true);
      text = "この作り方と自分用メモ、お気に入りが消えます。";
      if (book.methods(target.id).length === 1) {
        text += "最後の作り方なので、完成品のカテゴリと効果・説明も消えます。";
        if (target.sources) text += "素材としての名前は残ります。";
      } else {
        text += "ほかの作り方は残ります。";
      }
      text += "必要素材と入手先は残ります。";
    } else if (type === "material") {
      title = subtitle = "素材";
      text = "この素材の登録とすべての入手先が消えます。";
      if (target.product) text += "完成品の名前と作り方は残ります。";
    } else {
      title = "入手先";
      subtitle = sourceText(target.sources[index]);
      text = "この入手先だけが消えます。この素材を使うすべてのレシピに反映されます。";
    }
    return `<h2 id="question"><span>${icon("trash")}</span>${title}を削除しますか？</h2>
      <div class="target">${image(target)}<div><small>${subtitle}</small><strong>${esc(target.name)}</strong></div></div>
      <p id="consequence">${text}</p>
      <div class="confirm-actions">
        ${button("cancel-delete", "キャンセル", "", "outline", "autofocus")}
        ${button("confirm-delete", "削除する", "trash", "destructive")}
      </div>`;
  }

  return {
    login, catalogue, filters, results, recipeDetail, materialDetail, recipeForm,
    productFields, ingredientRows, confirmation, suggestions, recipeSubmitLabel,
  };
}

if (typeof module !== "undefined") module.exports = createViews;
