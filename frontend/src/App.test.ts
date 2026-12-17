import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import App from './App.vue'

enableAutoUnmount(afterEach)
const request = vi.fn<typeof fetch>()
const postMessage = vi.fn()
let receive: (event: { data: string }) => void

beforeEach(() => {
  request.mockReset()
  postMessage.mockReset()
  vi.stubGlobal('fetch', request)
  vi.stubGlobal('BroadcastChannel', class {
    set onmessage(fn: typeof receive) { receive = fn }
    postMessage = postMessage
    close() {}
  })
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function open() {
  return mount(App, {
    attachTo: document.body,
    global: { stubs: { RouterView: { template: '<main>起動確認</main>' } } },
  })
}

function signedOut() {
  return Response.json({ code: 'SESSION_REQUIRED' }, { status: 401 })
}

function active(status = 200) {
  return Response.json({ expiresAt: new Date(Date.now() + 30 * 86400000).toISOString() }, { status })
}

async function fill(wrapper: ReturnType<typeof open>) {
  await wrapper.get('#login-id').setValue(' 試験 ')
  await wrapper.get('#password').setValue(' 仮の値 ')
}

it('起動時と再表示時の照会が終わるまで図鑑を隠し、失敗時に再確認できる', async () => {
  request.mockResolvedValueOnce(active()).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(signedOut())
  const wrapper = open()
  expect(wrapper.text()).not.toContain('起動確認')
  await flushPromises()
  expect(wrapper.text()).toContain('起動確認')
  window.dispatchEvent(new Event('pagehide'))
  await wrapper.vm.$nextTick()
  expect(wrapper.text()).not.toContain('起動確認')
  window.dispatchEvent(new Event('pageshow'))
  await flushPromises()
  expect(wrapper.text()).toContain('もう一度確認する')
  expect(wrapper.text()).not.toContain('起動確認')
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(true)
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'GET', 'GET'])
})

it('別のアプリから戻ると状態を再確認し、入力中のIDを保持する', async () => {
  request.mockImplementation(async () => signedOut())
  const wrapper = open()
  await flushPromises()
  await wrapper.get('#login-id').setValue(' 試験 ')
  const hidden = vi.spyOn(document, 'hidden', 'get')
  for (const away of [true, false]) {
    hidden.mockReturnValue(away)
    document.dispatchEvent(new Event('visibilitychange'))
    await wrapper.vm.$nextTick()
    if (away) expect(wrapper.find('form').exists()).toBe(false)
  }
  await flushPromises()
  expect(wrapper.get<HTMLInputElement>('#login-id').element.value).toBe(' 試験 ')
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'GET'])
  expect(postMessage).not.toHaveBeenCalled()

  wrapper.unmount()
  const reopened = open()
  await flushPromises()
  expect(reopened.get<HTMLInputElement>('#login-id').element.value).toBe('')
})

it('再確認の通信失敗後もIDだけを残し、別タブのログアウト通知で破棄する', async () => {
  request.mockResolvedValueOnce(signedOut()).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(signedOut())
  const wrapper = open()
  await flushPromises()
  await fill(wrapper)
  await wrapper.get('[aria-label="パスワードを表示"]').trigger('click')
  window.dispatchEvent(new Event('pagehide'))
  window.dispatchEvent(new Event('pageshow'))
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(false)
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.get<HTMLInputElement>('#login-id').element.value).toBe(' 試験 ')
  expect(wrapper.get<HTMLInputElement>('#password').element.value).toBe('')
  expect(wrapper.get('#password').attributes('type')).toBe('password')
  receive({ data: 'leaving' })
  receive({ data: 'signed-out' })
  await wrapper.vm.$nextTick()
  expect(wrapper.get<HTMLInputElement>('#login-id').element.value).toBe('')
})

it('未入力とIDの文字数を判定し、目のボタンで表示を切り替える', async () => {
  request.mockResolvedValueOnce(signedOut())
  const wrapper = open()
  await flushPromises()
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.findAll('[aria-invalid="true"]')).toHaveLength(2)
  expect(document.activeElement).toBe(wrapper.get('#login-id').element)
  await wrapper.get('#login-id').setValue('界'.repeat(65))
  await wrapper.get('form').trigger('submit')
  expect(wrapper.get('#id-error').text()).toContain('64')
  expect(wrapper.get('#password').attributes('type')).toBe('password')
  await wrapper.get('[aria-label="パスワードを表示"]').trigger('click')
  expect(wrapper.get('#password').attributes('type')).toBe('text')
  expect(wrapper.get('[aria-label="パスワードを隠す"]').attributes('aria-pressed')).toBe('true')
  expect(request).toHaveBeenCalledTimes(1)
})

it('入力は加工せず一度だけ送信し、発行から30日で表示を止める', async () => {
  vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout'] })
  request.mockResolvedValueOnce(signedOut()).mockResolvedValueOnce(active(201))
  const wrapper = open()
  await flushPromises()
  await fill(wrapper)
  const form = wrapper.get('form')
  await Promise.all([form.trigger('submit'), form.trigger('submit')])
  await flushPromises()
  expect(request).toHaveBeenCalledTimes(2)
  const [path, init] = request.mock.calls[1]
  expect(path).toBe('/api/v1/session')
  expect(init?.body).toBe(JSON.stringify({ loginId: ' 試験 ', password: ' 仮の値 ' }))
  expect(new Headers(init?.headers).get('X-Requested-With')).toBe('MHWildsCraftBook')
  expect(init?.mode).toBe('same-origin')
  await vi.advanceTimersByTimeAsync(30 * 86400000 - 1)
  expect(wrapper.text()).toContain('起動確認')
  await vi.advanceTimersByTimeAsync(1)
  expect(wrapper.text()).toContain('有効期限')
  expect(wrapper.get<HTMLInputElement>('#login-id').element.value).toBe('')
  expect(wrapper.text()).not.toContain('起動確認')
})

it.each([
  [401, 'INVALID_CREDENTIALS', 'ログインIDまたはパスワード'],
  [429, 'LOGIN_RATE_LIMITED', '123秒後'],
  [403, 'REQUEST_FORBIDDEN', '画面を開き直して'],
] as const)('ログイン拒否 %i の案内を区別し自動再送しない', async (status, code, expected) => {
  request.mockResolvedValueOnce(signedOut()).mockResolvedValueOnce(
    Response.json({ code }, { status, headers: { 'Retry-After': '123' } }),
  )
  const wrapper = open()
  await flushPromises()
  await fill(wrapper)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.get('[role="alert"]').text()).toContain(expected)
  expect(wrapper.get<HTMLInputElement>('#password').element.value).toBe('')
  expect(request).toHaveBeenCalledTimes(2)
})

it('ログイン応答が失われたら確認だけを送る', async () => {
  request.mockResolvedValueOnce(signedOut()).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(active())
  const wrapper = open()
  await flushPromises()
  await fill(wrapper)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.text()).toContain('起動確認')
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'POST', 'GET'])
})

it('ログインの成否が確認できず未認証のときは再入力を促す', async () => {
  request.mockResolvedValueOnce(signedOut()).mockResolvedValueOnce(new Response('<html>'))
    .mockResolvedValueOnce(signedOut())
  const wrapper = open()
  await flushPromises()
  await fill(wrapper)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.get('[role="alert"]').text()).toContain('もう一度入力')
  expect(wrapper.get<HTMLInputElement>('#login-id').element.value).toBe('')
  expect(wrapper.get<HTMLInputElement>('#password').element.value).toBe('')
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'POST', 'GET'])
})

it.each([204, 401])('ログアウトで別タブに通知し、%i で終了する', async status => {
  request.mockResolvedValueOnce(active()).mockResolvedValueOnce(status === 401 ? signedOut() : new Response(null, { status }))
  const wrapper = open()
  await flushPromises()
  await wrapper.get('header button').trigger('click')
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(true)
  expect(postMessage.mock.calls).toEqual([['leaving'], ['signed-out']])
  expect(request.mock.calls[1][1]?.method).toBe('DELETE')
  expect(request.mock.calls[1][1]?.body).toBeUndefined()
})

it('ログアウトの成否が不明なら非表示を維持し、利用者が再操作する', async () => {
  request.mockResolvedValueOnce(active()).mockRejectedValueOnce(new Error())
    .mockRejectedValueOnce(new Error()).mockResolvedValueOnce(active()).mockResolvedValueOnce(signedOut())
  const wrapper = open()
  await flushPromises()
  await wrapper.get('header button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).not.toContain('起動確認')
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('もう一度ログアウト')
  expect(wrapper.text()).not.toContain('起動確認')
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(true)
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'DELETE', 'GET', 'GET', 'DELETE'])
})

it('ログアウト応答が失われても再照会で失効済みならログイン画面に戻る', async () => {
  request.mockResolvedValueOnce(active()).mockRejectedValueOnce(new Error()).mockResolvedValueOnce(signedOut())
  const wrapper = open()
  await flushPromises()
  await wrapper.get('header button').trigger('click')
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(true)
  expect(request.mock.calls.map(([, init]) => init?.method)).toEqual(['GET', 'DELETE', 'GET'])
})

it('別タブのログアウト後、遅れて届いた照会結果で再表示しない', async () => {
  let resolve!: (response: Response) => void
  request.mockReturnValueOnce(new Promise<Response>(done => { resolve = done }))
  const wrapper = open()
  receive({ data: 'leaving' })
  receive({ data: 'signed-out' })
  resolve(active())
  await flushPromises()
  expect(wrapper.find('form').exists()).toBe(true)
  expect(wrapper.text()).not.toContain('起動確認')
})
