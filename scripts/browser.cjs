const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const https = require('node:https')
const packet = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))

const { credentials, origin, ca } = packet

// Trust the project certificate for these requests only. Do not disable TLS
// verification or modify a browser/host trust store.
async function relay(request) {
  const url = new URL(request.url())
  assert.equal(url.origin, origin)
  const headers = await request.allHeaders()
  headers['accept-encoding'] = 'identity'
  return new Promise((resolve, reject) => {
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
}

async function forward(route) {
  if (new URL(route.request().url()).origin !== origin) return route.abort()
  await route.fulfill(await relay(route.request()))
}

async function login(page) {
  await page.locator('#login-id').fill(credentials.loginId)
  await page.locator('#password').fill(credentials.password)
  await page.locator('form [type=submit]').click()
}

async function prepare(page) {
  page.setDefaultTimeout(15000)
  await page.route('**/*', forward)
  await page.routeWebSocket('**/*', () => {})
}

async function open(browser, width = 1280) {
  const context = await browser.newContext({ viewport: { width, height: 850 } })
  const page = await context.newPage()
  await prepare(page)
  await page.goto(origin, { waitUntil: 'domcontentloaded' })
  await login(page)
  return page
}

// Report only case IDs, code locations and numeric results. Never print
// assertion messages, credentials, request/response headers or page contents.
async function run(test) {
  let browser
  let result
  try {
    assert.equal(new URL(origin).hostname, 'nginx')
    browser = await chromium.launch({ headless: true })
    const data = await test(browser)
    result = { passed: true, version: browser.version(), data }
  } catch (error) {
    const line = Number(error.stack?.match(/\/cases\/\w+\.cjs:(\d+):/)?.[1] || 0)
    result = { passed: false, line, timeout: error.name === 'TimeoutError' }
  } finally {
    if (browser) await browser.close()
  }
  process.stdout.write(JSON.stringify(result))
}

module.exports = { packet, origin, login, open, prepare, relay, run }
