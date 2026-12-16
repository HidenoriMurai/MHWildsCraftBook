"use strict";

// From the repository root, using the existing Playwright image:
// docker run --rm --network=none -v "$PWD/mock:/home/pwuser/mock:ro" mhw-recipe-browser:local node mock/tests/recipe-hover.cjs
const assert = require("node:assert/strict");
const { test } = require("node:test");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { chromium } = require("playwright");
const createBook = require("../js/store.js");
const createViews = require("../js/views.js");
const seed = require("../js/data.js");

test("完成品のホバーで選択枠を保ち、未選択の行全体だけを淡緑にする", async t => {
  const browser = await chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await page.goto(pathToFileURL(resolve(__dirname, "../index.html")).href);
  const book = createBook(seed);
  const view = createViews(book);
  book.toggleFavorite(4);
  book.toggleFavorite(5);
  const background = locator => locator.evaluate(el => getComputedStyle(el).backgroundColor);

  for (const favorites of [false, true]) {
    const rows = view.results("recipes", book.search({ favorites }), 4, { favorites });
    await page.evaluate(html => {
      document.getElementById("app").innerHTML = '<div class="columns"><div id="list" style="width:420px">' + html + "</div></div>";
    }, rows);
    const selected = page.locator(".recipe-row:has(#row-4[aria-current])");
    const other = page.locator(".recipe-row:has(#row-5)");
    await page.mouse.move(900, 300);
    const initial = await selected.screenshot();
    await selected.locator("strong").hover();
    assert.ok(initial.equals(await selected.screenshot()), "選択中の枠や背景が変わりました");

    // 子ボタンに旧ホバー色を重ねても、上下の枠は星の側まで途切れない。
    const { x, y, width, height } = await selected.boundingBox();
    const edge = offset => page.screenshot({ clip: { x: x + 12, y: y + offset, width: width - 24, height: 2 } });
    const top = await edge(0);
    const bottom = await edge(height - 2);
    await selected.locator(".row").evaluate(el => { el.style.backgroundColor = "#eef3e9"; });
    assert.ok(top.equals(await edge(0)), "ボタンの背景で上の枠が隠れました");
    assert.ok(bottom.equals(await edge(height - 2)), "ボタンの背景で下の枠が隠れました");

    const paper = await background(other);
    const bounds = await other.boundingBox();
    await other.locator("strong").hover();
    assert.equal(await background(other), "rgb(238, 243, 233)");
    assert.equal(await background(other.locator(".row")), "rgba(0, 0, 0, 0)");
    assert.deepEqual(await other.boundingBox(), bounds);

    await other.locator(".star").hover();
    assert.equal(await background(other), paper);
    assert.notEqual(await background(other.locator(".star")), "rgba(0, 0, 0, 0)");
  }
});
