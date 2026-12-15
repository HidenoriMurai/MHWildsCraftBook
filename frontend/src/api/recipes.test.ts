import { afterEach, expect, it, vi } from 'vitest'
import { recipeApi } from './recipes'

afterEach(() => vi.unstubAllGlobals())

it('成功応答は版と番号を検査し、同一オリジンの変更だけに専用ヘッダーを付ける', async () => {
  const saved = { recipeId: 13, recipeVersion: 1, productId: 2, productVersion: 3 }
  const request = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ items: [] }))
    .mockResolvedValueOnce(Response.json(saved, { status: 201 })).mockResolvedValueOnce(new Response(null, { status: 204 }))
  vi.stubGlobal('fetch', request)
  const api = recipeApi(vi.fn())
  await api.items(' 薬草 ')
  expect(await api.save(undefined, { outputQuantity: 1 })).toEqual(saved)
  await api.remove({ ...saved, product: { itemVersion: 3 } })
  const [[url, read], [, change], [deletion, remove]] = request.mock.calls
  expect(url).toBe('/api/v1/items?q=' + encodeURIComponent('薬草'))
  expect(new Headers(read?.headers).has('X-Requested-With')).toBe(false)
  expect(new Headers(change?.headers).get('X-Requested-With')).toBe('MHWildsCraftBook')
  expect(change).toMatchObject({ credentials: 'same-origin', mode: 'same-origin', method: 'POST', cache: 'no-store' })
  expect(deletion).toBe('/api/v1/recipes/13?recipeVersion=1&productVersion=3')
  expect(remove?.method).toBe('DELETE')
  expect(remove?.body).toBeUndefined()
})

it('不明な応答や通信断を確定失敗とみなさず、変更を自動再送しない', async () => {
  const request = vi.fn<typeof fetch>().mockRejectedValueOnce(new Error())
    .mockResolvedValueOnce(new Response('<html>', { status: 503 }))
    .mockResolvedValueOnce(Response.json({ recipeId: 1 }, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ code: 'VALIDATION_ERROR', message: '入力不備', fields: {} }, { status: 422 }))
    .mockResolvedValueOnce(Response.json({ recipeId: 2, recipeVersion: 1, productId: 2, productVersion: 1 }))
  vi.stubGlobal('fetch', request)
  const api = recipeApi(vi.fn())
  for (let i = 0; i < 5; i++) {
    await expect(api.save(i === 4 ? 1 : undefined, {})).rejects.toMatchObject({ code: 'SAVE_OUTCOME_UNKNOWN' })
  }
  expect(request).toHaveBeenCalledTimes(5)
})

it('古い応答に含まれる401で再ログイン後の状態を消さない', async () => {
  const expire = vi.fn()
  const api = recipeApi(expire)
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ code: 'SESSION_REQUIRED', message: '期限切れ' }, { status: 401 })))
  const before = api.list()
  api.invalidate()
  await expect(before).rejects.toThrow()
  expect(expire).not.toHaveBeenCalled()
})

it('不完全な一覧や詳細の応答を失敗として扱い、本文のない401でも個人データを隠す', async () => {
  const expire = vi.fn()
  const api = recipeApi(expire)
  const request = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json({ items: null }))
    .mockResolvedValueOnce(Response.json({ recipeId: 13 })).mockResolvedValueOnce(new Response(null, { status: 401 }))
  vi.stubGlobal('fetch', request)
  await expect(api.list()).rejects.toThrow()
  await expect(api.detail(13)).rejects.toThrow()
  await expect(api.categories()).rejects.toMatchObject({ code: 'SESSION_REQUIRED' })
  expect(expire).toHaveBeenCalledOnce()
})
