// F-21, ST-01..03, ST-05, ST-11, ST-16..18. Runs only in the test web network.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const { packet, origin, open, login, relay, prepare, run } = require('./browser.cjs')

const button = (p, name) => p.getByRole('button', { name, exact: true })
const link = (p, name) => p.getByRole('link', { name, exact: true })
const row = (p, number) => p.locator('.entry').filter({ hasText: 'No. ' + number })
const detail = (p, text) => p.locator('article').filter({ hasText: text }).waitFor()
const memo = p => p.getByLabel('自分用メモ')
const go = (p, path = '/') => p.goto(origin + path, { waitUntil: 'domcontentloaded' })

async function recipe(p, number) {
  await go(p, '/recipes/' + Number(number))
  await detail(p, 'No. ' + number)
}

async function material(p) {
  await go(p, '/materials')
  await p.locator('.entry strong').filter({ hasText: /^ハチミツ$/ }).click()
  await detail(p, 'ハチミツ')
}

async function alternate(p, count) {
  await link(p, '登録').click()
  const choices = p.locator('input[role=combobox]')
  await choices.first().fill('回復薬')
  await choices.nth(1).fill('薬草')
  await p.getByLabel('必要個数 1').fill(String(count))
}

// A fresh profile lives only in this disposable browser container. Check
// persistence by quitting Chromium and reopening, without exporting cookies.
async function reopen() {
  const profile = require('node:fs').mkdtempSync('/tmp/stage7-')
  let expiresAt
  for (const first of [true, false]) {
    const context = await chromium.launchPersistentContext(profile, { headless: true })
    try {
      const p = context.pages()[0]
      await prepare(p)
      const response = p.waitForResponse(r => r.url() === origin + '/api/v1/session' &&
        r.request().method() === (first ? 'POST' : 'GET'))
      await go(p)
      if (first) await login(p)
      await row(p, '001').waitFor()
      const session = await (await response).json()
      assert.ok(session.expiresAt)
      if (first) expiresAt = session.expiresAt
      else assert.equal(session.expiresAt, expiresAt)
    } finally {
      await context.close()
    }
  }
}

async function initial(p) {
  const [recipes, ingredients, sources] = packet.initial
  await row(p, '012').waitFor()
  assert.equal(await p.locator('.entry + .star[aria-pressed=false]').count(), 12)
  for (const width of [390, 1023, 1024, 1025, 1280]) {
    await p.setViewportSize({ width, height: 850 })
    // Narrowing a two-column view preserves its detail. Open the list
    // explicitly before measuring list controls at each viewport.
    await go(p)
    await row(p, '012').waitFor()
    assert.ok(await p.evaluate(() => {
      const rect = selector => document.querySelector(selector).getBoundingClientRect()
      const star = rect('.entry + .star')
      const search = rect('#book-search')
      return [star, search].every(r => r.width >= 44 && r.height >= 44) &&
        rect('.entry strong').right <= star.left && document.documentElement.scrollWidth <= innerWidth
    }))
  }
  for (const [id, name, category, count, description] of recipes) {
    const number = String(id).padStart(3, '0')
    await row(p, number).click()
    await detail(p, 'No. ' + number)
    const article = p.locator('article')
    assert.equal(await article.getByRole('heading', { level: 2 }).textContent(), name)
    assert.equal(await article.locator('.badge').textContent(), category)
    assert.ok((await article.innerText()).includes(description))
    await article.getByText(new RegExp('完成個数\\s*' + count + ' 個')).waitFor()
    const parts = ingredients.filter(([n]) => n === id)
    assert.equal(await article.locator(':scope > ul > li').count(), parts.length)
    for (const [, ingredient, n] of parts) {
      const part = button(p, ingredient + 'の素材詳細')
      assert.match(await part.innerText(), new RegExp('×\\s*' + n + '(?!\\d)'))
      const labels = sources.filter(([k]) => k === ingredient).map(([, field, area, note]) =>
        [field, area == null ? null : 'エリア' + area, note].filter(Boolean).join(' · '))
      assert.deepEqual(await part.locator('..').locator('li span').allTextContents(), labels)
    }
  }
  await button(p, 'レシピを削除').click()
  assert.ok(await button(p, 'キャンセル').evaluate(el => el === document.activeElement))
  await p.keyboard.press('Tab')
  assert.ok(await button(p, '削除する').evaluate(el => el === document.activeElement))
  await p.keyboard.press('Shift+Tab')
  await p.keyboard.press('Escape')
  await p.locator('.delete-recipe:focus').waitFor()
  await detail(p, 'No. 012')
}

async function sharing(pc, mobile) {
  await alternate(pc, 2)
  await button(pc, '別の作り方を追加').click()
  await detail(pc, 'No. 013')
  await go(mobile)
  await row(mobile, '013').click()
  await detail(mobile, /薬草[\s\S]*×\s*2/)
  await mobile.locator('article .star[aria-pressed=false]').click()
  await mobile.locator('article .star[aria-pressed=true]:enabled').waitFor()
  await pc.reload()
  await pc.locator('article .star[aria-pressed=true]').waitFor()
  await detail(pc, 'No. 013')

  // A favorite and a memo share a version. A stale draft must not overwrite it.
  await recipe(mobile, '002')
  await link(mobile, '編集').click()
  await memo(mobile).fill('手元のメモ')
  await recipe(pc, '002')
  await pc.locator('article .star').click()
  await pc.locator('article .star[aria-pressed=true]:enabled').waitFor()
  await button(mobile, '変更を保存').click()
  await mobile.locator('aside').filter({ hasText: '★ 登録済み' }).waitFor()
  assert.equal(await memo(mobile).inputValue(), '手元のメモ')
  assert.ok(await button(mobile, '変更を保存').isDisabled())

  await recipe(mobile, '002')
  await button(mobile, 'レシピを削除').click()
  await link(pc, '編集').click()
  await memo(pc).fill('先に保存した内容')
  await button(pc, '変更を保存').click()
  await detail(pc, '先に保存した内容')
  await button(mobile, '削除する').click()
  await button(mobile, '最新の状態を確認').click()
  await detail(mobile, '先に保存した内容')

  await material(mobile)
  await button(mobile, '名前を編集').click()
  const name = mobile.getByLabel('素材名', { exact: true })
  await name.fill('手元の素材名')
  await material(pc)
  await button(pc, '入手先1を編集').click()
  await pc.getByLabel('入手方法・メモ').fill('共有後の入手先')
  await button(pc, '入手先を保存').click()
  await detail(pc, '共有後の入手先')
  await button(mobile, '名前を保存').click()
  await mobile.locator('aside').filter({ hasText: '共有後の入手先' }).waitFor()
  assert.equal(await name.inputValue(), '手元の素材名')
  assert.ok(await button(mobile, '名前を保存').isDisabled())
  for (const id of ['002', '005']) {
    await recipe(mobile, id)
    await detail(mobile, '共有後の入手先')
    assert.equal(await button(mobile, 'ハチミツの素材詳細').locator('..').locator('li').count(), 2)
  }
  // Reverse the race. Renaming must not allow an older source edit to win.
  await material(mobile)
  await button(mobile, '入手先1を編集').click()
  const note = mobile.getByLabel('入手方法・メモ')
  await note.fill('手元の入手先')
  await button(pc, '名前を編集').click()
  const pcName = pc.getByLabel('素材名', { exact: true })
  await pcName.fill('共有後のハチミツ')
  await button(pc, '名前を保存').click()
  await detail(pc, '共有後のハチミツ')
  await button(mobile, '入手先を保存').click()
  await mobile.locator('aside').filter({ hasText: '共有後のハチミツ' }).waitFor()
  assert.equal(await note.inputValue(), '手元の入手先')
  assert.ok(await button(mobile, '入手先を保存').isDisabled())
  for (const id of ['002', '005']) {
    await recipe(mobile, id)
    await detail(mobile, '共有後の入手先')
    await button(mobile, '共有後のハチミツの素材詳細').waitFor()
  }
  await button(pc, '名前を編集').click()
  await pcName.fill('ハチミツ')
  await button(pc, '名前を保存').click()
  await pc.locator('article').getByRole('heading', { name: 'ハチミツ', exact: true }).waitFor()
}

// Let the real server finish the write, then drop only the response on its way
// back to Vue. Observe every subsequent write, including unintentional retries.
async function loseReply(page, path, click, recover) {
  let saved = false
  let writes = 0
  const count = request => {
    if (request.method() !== 'GET' && new URL(request.url()).pathname === path) writes++
  }
  page.on('request', count)
  await page.route(origin + path, async route => {
    const response = await relay(route.request())
    saved = response.status === 201
    await route.abort('connectionreset')
  }, { times: 1 })
  await click()
  await button(page, '保存状況を確認').click()
  await recover()
  assert.ok(saved)
  assert.equal(writes, 1)
  page.off('request', count)
}

async function recovery(p) {
  await go(p)
  await link(p, '登録').click()
  const choices = p.locator('input[role=combobox]')
  const quantity = p.getByLabel('必要個数 1')
  let posts = 0
  p.on('request', r => { if (r.method() === 'POST' && r.url() === origin + '/api/v1/recipes') posts++ })
  await choices.first().fill('　')
  await button(p, '登録する').click()
  await p.getByText('名前は1〜100文字で入力してください。').first().waitFor()
  const longName = '長い名前'.repeat(25)
  await choices.first().fill(longName)
  await choices.nth(1).fill('未確定の新規素材')
  await p.getByRole('option', { name: /この名前で追加/ }).click()
  for (const width of [390, 1023, 1024, 1025, 1280]) {
    await p.setViewportSize({ width, height: 850 })
    assert.equal(await choices.first().inputValue(), longName)
    assert.equal(await choices.nth(1).inputValue(), '未確定の新規素材')
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await link(p, 'キャンセル').click()
  await link(p, '登録').click()
  await choices.first().fill('取消試験品')
  await p.getByLabel('カテゴリ').selectOption('1')
  await choices.nth(1).fill('取消試験素材')
  await p.getByRole('option', { name: /この名前で追加/ }).click()
  for (const value of ['', '0', '-1', '1.5']) {
    await quantity.fill(value)
    await button(p, '登録する').click()
    assert.equal(await quantity.getAttribute('aria-invalid'), 'true')
  }
  assert.equal(posts, 0)
  await quantity.fill('777')
  await button(p, '登録する').click()
  await p.getByText(/保存できませんでした/).waitFor()
  assert.equal(await quantity.inputValue(), '777')
  assert.equal(posts, 1)
  await link(p, 'キャンセル').click()
  await alternate(p, 3)
  await loseReply(p, '/api/v1/recipes',
    () => button(p, '別の作り方を追加').click({ clickCount: 2 }),
    () => p.locator('aside').filter({ hasText: /薬草 × 3/ }).waitFor())
  assert.equal(await quantity.inputValue(), '3')
  assert.equal(posts, 2)

  // Interruption after the successful POST must retry only the detail read.
  await link(p, 'キャンセル').click()
  await alternate(p, 4)
  await p.route(/\/api\/v1\/recipes\/\d+$/, route => route.abort(), { times: 1 })
  await button(p, '別の作り方を追加').click()
  await p.getByText('保存しました。詳細を読み込めませんでした。').waitFor()
  await button(p, '詳細を再読み込み').click()
  await detail(p, /薬草[\s\S]*×\s*4/)
  assert.equal(posts, 3)

  await material(p)
  const id = new URL(p.url()).pathname.split('/').pop()
  await button(p, '入手先を追加').click()
  await p.getByLabel('入手方法・メモ').fill('試験用の入手先')
  await loseReply(p, '/api/v1/materials/' + id + '/sources',
    () => button(p, '入手先を保存').click(),
    () => p.locator('aside').filter({ hasText: '試験用の入手先' }).waitFor())
}

async function expiry(pc, mobile) {
  // Real login and reload. Advance only this tab's client clock, then restore
  // real time before requesting a new 30-day session from the actual API.
  await pc.clock.install()
  await recipe(pc, '001')
  let edits = 0
  pc.on('request', request => { if (request.method() === 'PATCH') edits++ })
  async function expire() {
    await pc.clock.setSystemTime(new Date(Date.now() + 31 * 86400000))
    await pc.clock.fastForward(86400001)
    await pc.locator('#login-id').waitFor()
    assert.equal(await pc.locator('form.editor').count(), 0)
    await pc.clock.setSystemTime(new Date())
  }

  await link(pc, '編集').click()
  await memo(pc).fill('再認証前の入力')
  await expire()
  await recipe(mobile, '001')
  await link(mobile, '編集').click()
  await memo(mobile).fill('別端末で確定')
  await button(mobile, '変更を保存').click()
  await detail(mobile, '別端末で確定')
  await login(pc)
  await pc.locator('aside').filter({ hasText: '別端末で確定' }).waitFor()
  assert.equal(await memo(pc).inputValue(), '再認証前の入力')
  assert.ok(await button(pc, '変更を保存').isDisabled())

  await material(pc)
  await button(pc, '入手先1を編集').click()
  const note = pc.getByLabel('入手方法・メモ')
  await note.fill('再認証前の入手先')
  await expire()
  await login(pc)
  assert.equal(await note.inputValue(), '再認証前の入手先')
  await expire()
  await pc.reload()
  // The simulated deadline is local to this page. The server session remains valid.
  await detail(pc, '共有後の入手先')
  assert.equal(await note.count(), 0)
  assert.equal(edits, 0)

  // Two tabs share the desktop session. The other device remains signed in.
  const tab = await pc.context().newPage()
  await prepare(tab)
  await go(tab)
  await row(tab, '001').waitFor()
  await button(pc, '名前を編集').click()
  await pc.getByLabel('素材名', { exact: true }).fill('ログアウトで破棄')
  await button(tab, 'ログアウト').click()
  for (const page of [tab, pc]) {
    await page.locator('#login-id').waitFor()
    assert.equal(await page.locator('.book').count(), 0)
    assert.equal(await page.getByText(/入力を復元できます/).count(), 0)
  }
  await mobile.reload()
  await detail(mobile, '別端末で確定')
  await login(pc)
  await row(pc, '001').waitFor()
  assert.equal(await pc.locator('form.editor').count(), 0)
  await tab.close()
}

run(async browser => {
  const pc = await open(browser)
  await row(pc, '001').waitFor()
  if (packet.phase === 'restart') {
    await detail(pc, '別端末で確定')
    assert.equal(await row(pc, '002').count(), 0)
    await row(pc, '013').waitFor()
    return
  }
  await initial(pc)
  await reopen()
  const mobile = await open(browser, 390)
  await row(mobile, '012').waitFor()
  await sharing(pc, mobile)
  await recovery(pc)
  await expiry(pc, mobile)
  await recipe(mobile, '002')
  await button(mobile, 'レシピを削除').click()
  await button(mobile, '削除する').click()
  await mobile.getByText(/を削除しました/).waitFor()
  await go(pc, '/recipes/1')
  await detail(pc, '別端末で確定')
  assert.equal(await row(pc, '002').count(), 0)
})
