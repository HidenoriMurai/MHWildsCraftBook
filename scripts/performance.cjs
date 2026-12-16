// PT-01..10. Normal Chromium cache, direct HTTPS, no Playwright routing.
const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const { packet, origin, login, run } = require('./browser.cjs')

function trustTestServer() {
  // The client has no host home directory or key mounted. Only trust the test
  // server's leaf certificate (not an issuing CA) for this disposable container.
  const home = require('node:os').homedir()
  const old = path.join(home, '.pki/nssdb')
  const db = fs.existsSync(old) ? old : path.join(home, '.local/share/pki/nssdb')
  fs.mkdirSync(db, { recursive: true })
  const args = ['-d', 'sql:' + db]
  execFileSync('certutil', [...args, '-N', '--empty-password'])
  execFileSync('certutil', [...args, '-A', '-a', '-t', 'P,,', '-n', 'stage7'], { input: packet.ca })
}

const button = (p, name) => p.getByRole('button', { name, exact: true })
const link = (p, name) => p.getByRole('link', { name, exact: true })
const search = p => p.locator('#book-search')

async function prepare(p, id) {
  const honey = '/materials/' + packet.honey
  const routes = ['', '/', '/', '/', '/', '/materials', '/', '/', '/recipes/1', honey, honey]
  await p.goto(origin + routes[id], { waitUntil: 'domcontentloaded' })
  if (id === 6) {
    await button(p, 'ログアウト').click()
    await p.locator('#login-id').fill(packet.credentials.loginId)
    await p.locator('#password').fill(packet.credentials.password)
    return p.locator('form [type=submit]')
  }
  await p.locator('ol[aria-busy=false] .entry:nth-child(1)').first().waitFor()
  assert.equal(await p.locator('.entry').count(), 500)
  await p.locator('article h2:visible').waitFor()
  switch (id) {
    case 1:
      await button(p, '★ マイリスト').click()
      await p.getByText(/お気に入りがありません/).waitFor()
      return button(p, 'すべて')
    case 2:
      return button(p, '素材')
    case 3:
    case 5:
      return search(p)
    case 4:
      await search(p).fill('回復薬')
      await p.waitForFunction(() => document.querySelectorAll('ol[aria-busy=false] .entry').length === 2)
      await p.locator('#material-choice').fill('薬草')
      return p.getByRole('option', { name: '薬草', exact: true })
    case 7: {
      await link(p, '登録').click()
      const choices = p.locator('input[role=combobox]')
      await choices.first().fill('回復薬')
      await choices.nth(1).fill('薬草')
      await p.getByLabel('必要個数 1').fill('2')
      return button(p, '別の作り方を追加')
    }
    case 8:
      await link(p, '編集').click()
      await p.getByLabel('完成個数').fill('2')
      return button(p, '変更を保存')
    case 9:
      await button(p, '名前を編集').click()
      await p.getByLabel('素材名', { exact: true }).fill('試験用ハチミツ')
      return button(p, '名前を保存')
    case 10:
      await button(p, '入手先1を編集').click()
      await p.getByLabel('入手方法・メモ').fill('試験用')
      return button(p, '入手先を保存')
  }
}

// Both timestamps come from the page. Exclude Playwright's actionability
// checks and IPC. Verify the actual result and allow a paint before stopping.
function arm(element, { id, honey }) {
  const composing = id === 3 || id === 5
  element.addEventListener(composing ? 'compositionend' : 'click', () => {
    const start = performance.now()
    function complete() {
      const list = document.querySelector('ol[aria-busy=false]')
      const article = document.querySelector('article')
      if (id <= 6) {
        if (!list || !list.getClientRects().length) return false
        const rows = list.children
        const first = rows[0]?.querySelector('.entry')?.textContent || ''
        switch (id) {
          case 1:
          case 6: return rows.length === 500 && first.includes('No. 001') && first.includes('回復薬')
          case 2: return rows.length === 500 && document.querySelector('h1')?.textContent === '素材一覧'
          case 3: return rows.length === 2 && first.includes('No. 001') && rows[1].textContent.includes('No. 002')
          case 4: return rows.length === 1 && first.includes('No. 001') && !!document.querySelector('#remove-material')
          case 5: return rows.length === 1 && first.includes('ハチミツ') && first.includes('ほか 1 件')
        }
      }
      if (!article || !article.getClientRects().length) return false
      const title = article.querySelector('h2').textContent
      const number = Number(location.pathname.split('/').pop())
      if (id === 7) return number > 500 && title === '回復薬' &&
        article.textContent.includes('No. ' + number) && /薬草\s*×\s*2/.test(article.innerText)
      if (id === 8) return number === 1 && /完成個数\s*2 個/.test(article.innerText)
      if (location.pathname !== '/materials/' + honey) return false
      if (id === 9) return title === '試験用ハチミツ'
      const notes = article.querySelectorAll('li > p')
      return notes.length === 2 && notes[0].textContent.endsWith(' · 試験用') &&
        notes[1].textContent === '緋の森 · エリア6 · ハチミツを採取'
    }
    function observe() {
      if (!complete()) return requestAnimationFrame(observe)
      requestAnimationFrame(() => {
        if (complete()) window.measured = performance.now() - start
        else requestAnimationFrame(observe)
      })
    }
    requestAnimationFrame(observe)
  }, { capture: true, once: true })
  if (composing) {
    const word = id === 3 ? '回復薬' : 'ハチミツ'
    element.focus()
    element.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
    element.value = word
    element.dispatchEvent(new InputEvent('input', { bubbles: true, data: word, isComposing: true }))
    element.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: word }))
  }
}

async function measure(p, id, target) {
  const writes = []
  const failed = []
  function observe(r) {
    if (!r.url().startsWith(origin + '/api/v1/')) return
    if (!r.ok()) failed.push(r.status())
    if (r.request().method() !== 'GET') writes.push(r)
  }
  p.on('response', observe)
  try {
    await target.evaluate(arm, { id, honey: packet.honey })
    if (id !== 3 && id !== 5) await target.click()
    const ms = await (await p.waitForFunction(() => window.measured)).jsonValue()
    assert.equal(failed.length, 0)
    assert.equal(writes.length, id >= 6 ? 1 : 0)
    if (id >= 6) {
      const response = writes[0]
      assert.equal(response.status(), id <= 7 ? 201 : 200)
      const saved = await response.json()
      if (id === 6) assert.ok(saved.expiresAt)
      if (id === 7 || id === 8) assert.equal(new URL(p.url()).pathname, '/recipes/' + saved.recipeId)
      if (id >= 9) assert.equal(saved.itemId, packet.honey)
      if (id === 10) assert.equal(saved.source.sourceId, packet.source)
    }
    return ms
  } catch (error) {
    return error.name === 'TimeoutError' ? 'timeout' : 'error'
  } finally {
    p.off('response', observe)
  }
}

trustTestServer()
run(async browser => {
  const p = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  p.setDefaultTimeout(15000)
  await p.goto(origin, { waitUntil: 'domcontentloaded' })
  await login(p)
  await p.locator('article h2:visible').waitFor()
  const results = []
  for (let id = packet.first; id <= packet.last; id++) {
    const target = await prepare(p, id)
    results.push(await measure(p, id, target))
  }
  return results
})
