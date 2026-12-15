// Run only through verify_recipes.py --browser in the isolated web network.
// The test image supplies Playwright. No browser or credentials on the host.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const https = require('node:https')
const { credentials, origin, ca } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))

// Trust the project certificate for these requests only. Do not disable TLS
// verification or modify a browser/host trust store.
async function forward(route) {
  const request = route.request()
  const url = new URL(request.url())
  if (url.origin !== origin) return route.abort()
  const headers = await request.allHeaders()
  headers['accept-encoding'] = 'identity'
  const response = await new Promise((resolve, reject) => {
    const req = https.request(url, { ca, method: request.method(), headers }, res => {
      const chunks = []
      res.on('data', chunk => chunks.push(chunk))
      res.on('error', reject)
      res.on('end', () => {
        const values = Object.fromEntries(Object.entries(res.headers).filter(([k]) =>
          !['transfer-encoding', 'connection', 'content-length'].includes(k))
          .map(([k, v]) => [k, Array.isArray(v) ? v.join('\n') : v]))
        resolve({ status: res.statusCode, headers: values, body: Buffer.concat(chunks) })
      })
    })
    req.on('error', reject)
    req.setTimeout(15000, () => req.destroy())
    req.end(request.postDataBuffer())
  })
  await route.fulfill(response)
}

async function login(page) {
  await page.locator('#login-id').fill(credentials.loginId)
  await page.locator('#password').fill(credentials.password)
  await page.locator('form [type=submit]').click()
}

async function open(browser) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 850 } })
  page.setDefaultTimeout(15000)
  await page.route('**/*', forward)
  await page.routeWebSocket('**/*', () => {})
  await page.goto(origin, { waitUntil: 'domcontentloaded' })
  await login(page)
  return page
}

async function test(browser) {
  const page = await open(browser)
  const button = name => page.getByRole('button', { name, exact: true })
  const read = async (area, content) => page.locator(area).filter({ hasText: content }).first().waitFor()
  const widths = [390, 1023, 1024, 1025, 1280]
  async function resize(width) {
    await page.setViewportSize({ width, height: 850 })
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  }
  const rows = page.locator('.entry')
  await rows.nth(11).waitFor()
  assert.deepEqual((await rows.allTextContents()).map(s => Number(s.match(/No\.\s*(\d+)/)[1])),
    Array.from({ length: 12 }, (_, i) => i + 1))
  assert.equal(await rows.getByLabel('星なし').count(), 12)
  await rows.nth(1).click()
  await read('article', '回復薬グレート')
  const honey = page.locator('article > ul > li').filter({ hasText: 'ハチミツ' })
  assert.equal(await honey.locator('li').count(), 2)
  assert.equal(await page.locator('article > ul > li').filter({ hasText: /×\s*1/ }).count(), 2)
  for (const width of widths) {
    await resize(width)
    await read('article', 'No. 002')
    assert.equal(await rows.first().isVisible(), width >= 1024)
    if (width >= 1024) assert.equal(await rows.nth(1).getAttribute('aria-current'), 'true')
  }
  const choices = page.locator('input[role=combobox]')
  const count = page.getByLabel('必要個数 1')
  async function alternate(number) {
    await page.getByRole('link', { name: '登録', exact: true }).click()
    await choices.first().fill('回復薬')
    await choices.nth(1).fill('薬草')
    if (number === '013') {
      await button('別の作り方を追加').click()
      await read('.problem', 'No. 001 と同じ配合')
    }
    await count.fill('2')
    for (const width of widths) {
      await resize(width)
      assert.equal(await choices.first().inputValue(), '回復薬')
      assert.equal(await choices.nth(1).inputValue(), '薬草')
      assert.equal(await count.inputValue(), '2')
    }
    await button('別の作り方を追加').click()
    await read('article', 'No. ' + number)
  }
  await alternate('013')
  await page.getByRole('link', { name: '編集' }).click()
  await page.getByLabel('効果・説明').fill('共有する説明')
  await page.getByLabel('自分用メモ').fill('013だけのメモ')
  await button('変更を保存').click()
  await read('article', '013だけのメモ')
  await page.reload({ waitUntil: 'domcontentloaded' })
  await read('article', '013だけのメモ')
  await button('レシピを削除').click()
  assert.ok(await button('キャンセル').evaluate(el => el === document.activeElement))
  await button('キャンセル').click()
  await read('article', '013だけのメモ')
  await button('レシピを削除').click()
  await button('削除する').click()
  await read('[role=status]', '削除しました')
  await rows.nth(11).waitFor()
  assert.equal(await rows.count(), 12)
  await alternate('014')
  await page.getByRole('link', { name: '編集' }).click()
  await page.getByRole('button', { name: /素材を追加/ }).click()
  await choices.last().fill('試験の新規素材')
  await page.getByRole('option', { name: /この名前で追加/ }).click()
  await button('変更を保存').click()
  await read('article', '試験の新規素材')

  // Both editors read the same recipe before the other client saves.
  const other = await open(browser)
  await other.locator('.entry').filter({ hasText: 'No. 014' }).click()
  await other.locator('article').filter({ hasText: 'No. 014' }).waitFor()
  await page.getByRole('link', { name: '編集' }).click()
  const memo = page.getByLabel('自分用メモ')
  await memo.fill('手元の入力')
  await other.getByRole('link', { name: '編集' }).click()
  await other.getByLabel('自分用メモ').fill('別端末の更新')
  await other.getByRole('button', { name: '変更を保存' }).click()
  await other.locator('article').filter({ hasText: '別端末の更新' }).waitFor()
  await button('変更を保存').click()
  await read('aside', '別端末の更新')
  assert.equal(await memo.inputValue(), '手元の入力')
  assert.ok(await button('変更を保存').isDisabled())
  await button('入力を破棄して最新の内容から編集').click()
  assert.equal(await memo.inputValue(), '別端末の更新')

  // Inject only this 401. Reauthentication and reloading use the actual API.
  await memo.fill('再認証前の下書き')
  await page.route('**/api/v1/recipes/14', route => {
    assert.equal(route.request().method(), 'PATCH')
    return route.fulfill({ status: 401, json: { code: 'SESSION_REQUIRED', message: 'ログインしてください。' } })
  }, { times: 1 })
  await button('変更を保存').click()
  await page.locator('#login-id').waitFor()
  assert.equal(await memo.count(), 0)
  await login(page)
  await read('aside', '別端末の更新')
  assert.equal(await memo.inputValue(), '再認証前の下書き')
  await page.getByRole('link', { name: 'キャンセル' }).click()
  await read('article', '別端末の更新')
  await button('ログアウト').click()
  await page.locator('#login-id').waitFor()
}

async function main() {
  assert.equal(new URL(origin).hostname, 'nginx')
  const browser = await chromium.launch({ headless: true })
  try {
    await test(browser)
    process.stdout.write(JSON.stringify({ passed: true, version: browser.version() }))
  } finally {
    await browser.close()
  }
}
// Emit only a source line for diagnosis. Assertions, headers, login values
// and page contents must not leak to the host output.
main().catch(error => {
  const line = Number(error.stack?.match(/\[eval\]:(\d+):/)?.[1] || 0)
  process.stdout.write(JSON.stringify({ passed: false, line }))
})
