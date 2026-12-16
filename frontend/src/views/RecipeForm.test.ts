import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '../App.vue'
import { ApiError, type Detail, type Item } from '../api/recipes'
import { bookKey, createBook } from '../composables/book'
import { chooseProduct, newDraft, payload, validate } from '../composables/recipeDraft'
import RecipeForm from './RecipeForm.vue'

const potion: Item = { name: '回復薬', itemId: 1, itemVersion: 2, isMaterial: true, recipeCount: 2, categoryId: 1, description: '回復' }
const herb: Item = { name: '薬草', itemId: 5, itemVersion: 1, isMaterial: true, recipeCount: 0, categoryId: null, description: null }
const items = [potion, herb]
const categories = [{ categoryId: 1, name: '回復' }, { categoryId: 2, name: '補助' }]
const record: Detail = {
  recipeId: 13, recipeVersion: 1, product: potion, favorite: false, outputQuantity: 1, memo: '初期値',
  ingredients: [{ ...herb, quantity: 2, hasRecipes: false, sources: [] }],
}
const routerFor = async (path: string) => {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', component: { template: '<p>一覧</p>' } },
    { path: '/recipes/new', component: RecipeForm }, { path: '/recipes/:id/edit', component: RecipeForm },
    { path: '/recipes/:id', component: { template: '<p>詳細</p>' } },
  ] })
  await router.push(path)
  return router
}
enableAutoUnmount(afterEach)
beforeEach(() => { HTMLElement.prototype.scrollIntoView = vi.fn() })
afterEach(() => vi.unstubAllGlobals())

async function page(path = '/recipes/new') {
  const router = await routerFor(path)
  const book = createBook(vi.fn())
  book.api.items = vi.fn().mockResolvedValue(items)
  book.api.categories = vi.fn().mockResolvedValue(categories)
  book.api.detail = vi.fn().mockResolvedValue(record)
  book.api.save = vi.fn()
  const wrapper = mount({ template: '<RouterView />' }, {
    attachTo: document.body, global: { plugins: [router], provide: { [bookKey as symbol]: book } },
  })
  await flushPromises()
  return { wrapper, book, router }
}

it('編集は個別変更、共有変更、付け替えを区別し、変更しない項目を送らない', () => {
  const d = newDraft(record)
  expect(payload(d)).toEqual({})
  d.memo = ' '
  expect(payload(d)).toEqual({ recipeVersion: 1, memo: null })
  d.mode = 'rename'
  d.product.name = '新しい回復薬'
  d.product.categoryId = 2
  d.product.description = ''
  expect(payload(d)).toEqual({ recipeVersion: 1, productVersion: 2, memo: null,
    productChanges: { name: '新しい回復薬', categoryId: 2, description: null } })
  d.mode = 'replace'
  chooseProduct(d, '薬草', herb)
  d.target.categoryId = 2
  expect(payload(d)).toEqual({ recipeVersion: 1, productVersion: 2, memo: null,
    replaceProduct: { itemId: 5, itemVersion: 1, categoryId: 2, description: null } })
})

it('空行、重複素材、数量の範囲、UTF-8バイト数、選択した版を検査する', () => {
  const d = newDraft(record)
  expect(validate(d, items)).toEqual({})
  d.lines.push({ ...d.lines[0] })
  expect(validate(d, items)['ingredients[1]']).toContain('先の行')
  d.lines.pop()
  for (const qty of ['', '0', '-1', '1.1', '1e3', '4294967296']) {
    d.output = qty
    expect(validate(d, items).outputQuantity).toBeTruthy()
  }
  d.output = '4294967295'
  d.memo = 'あ'.repeat(21846)
  const errors = validate(d, [potion, { ...herb, itemVersion: 2 }])
  expect(errors.outputQuantity).toBeUndefined()
  expect(errors.memo).toBeTruthy()
  expect(errors['ingredients[0]']).toContain('最新')
  d.lines = []
  expect(validate(d, items).ingredients).toBeTruthy()
})

it('既存完成品の共有値を固定し、重複なら入力を残し、個数を変更して一度だけ保存できる', async () => {
  const { book, wrapper, router } = await page()
  const [product, material] = wrapper.findAll('[role=combobox]')
  await product.setValue('回復薬')
  expect(wrapper.text()).toContain('別の作り方を追加')
  expect(wrapper.get('select').attributes('disabled')).toBeDefined()
  await material.setValue('薬草')
  const save = vi.mocked(book.api.save).mockRejectedValueOnce(new ApiError('DUPLICATE_RECIPE', '重複', [], 1))
    .mockResolvedValue({ recipeId: 13, productId: 1, productVersion: 3, recipeVersion: 1 })
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.text()).toContain('No. 001 と同じ配合')
  expect(book.state.draft?.target.name).toBe('回復薬')
  await wrapper.get('[aria-label="必要個数 1"]').setValue('2')
  const form = wrapper.get('form')
  await Promise.all([form.trigger('submit'), form.trigger('submit')])
  await flushPromises()
  expect(save).toHaveBeenCalledTimes(2)
  expect(save).toHaveBeenLastCalledWith(undefined, {
    product: { itemId: 1, itemVersion: 2 }, outputQuantity: 1, memo: null,
    ingredients: [{ itemId: 5, itemVersion: 1, quantity: 2 }],
  })
  expect(book.state.draft).toBeUndefined()
  expect(router.currentRoute.value.path).toBe('/recipes/13')
})

it('新規素材の明示選択前は送信せずキャンセルでメモリから破棄する', async () => {
  const { book, wrapper } = await page()
  const [product, material] = wrapper.findAll('[role=combobox]')
  await product.setValue('回復薬')
  await material.setValue('試験素材')
  await wrapper.get('form').trigger('submit')
  expect(book.api.save).not.toHaveBeenCalled()
  await material.trigger('keydown', { key: 'ArrowDown' })
  await material.trigger('keydown', { key: 'Enter' })
  expect(wrapper.text()).toContain('新規素材は')
  expect(payload(book.state.draft!).ingredients).toEqual([{ name: '試験素材', quantity: 1 }])
  await wrapper.get('footer a').trigger('click')
  await flushPromises()
  expect(book.state.draft).toBeUndefined()
  expect(book.api.save).not.toHaveBeenCalled()
})

it('保存結果不明なら照会だけを行い、古い版を上書きせず明示操作で最新値に戻す', async () => {
  const { book, wrapper } = await page('/recipes/13/edit')
  vi.mocked(book.api.save).mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  book.api.list = vi.fn().mockResolvedValue({ items: [{ recipeId: 13 }] })
  vi.mocked(book.api.detail).mockResolvedValue({ ...record, recipeVersion: 2, memo: '変更後' })
  await wrapper.findAll('textarea')[1].setValue('手元の入力')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  await wrapper.get('footer button').trigger('click')
  await flushPromises()
  expect(book.api.list).toHaveBeenCalledOnce()
  expect(book.api.save).toHaveBeenCalledOnce()
  expect(wrapper.get('aside').text()).toContain('変更後')
  expect(book.state.draft?.memo).toBe('手元の入力')
  expect(wrapper.get('[type=submit]').attributes('disabled')).toBeDefined()
  await wrapper.get('aside button').trigger('click')
  expect(book.state.draft?.memo).toBe('変更後')
  expect(book.state.draft?.original?.recipeVersion).toBe(2)
})

it('登録の結果が不明で候補がまだないときは入力を保ち、再照会で同名の配合を比較できる', async () => {
  const { book, wrapper } = await page()
  vi.mocked(book.api.save).mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  book.api.list = vi.fn().mockResolvedValueOnce({ items: [] })
    .mockResolvedValue({ items: [{ recipeId: 13, name: '回復薬' }] })
  const [product, material] = wrapper.findAll('[role=combobox]')
  await product.setValue('回復薬')
  await material.setValue('薬草')
  await wrapper.get('[aria-label="必要個数 1"]').setValue('2')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  await wrapper.get('footer button').trigger('click')
  await flushPromises()
  expect(wrapper.get('footer button').text()).toBe('保存状況を確認')
  expect(wrapper.get('fieldset').attributes('disabled')).toBeDefined()
  await wrapper.get('form').trigger('submit')
  await wrapper.get('footer button').trigger('click')
  await flushPromises()
  expect(book.api.list).toHaveBeenCalledTimes(2)
  expect(book.api.list).toHaveBeenLastCalledWith({ q: '回復薬' })
  expect(wrapper.get('aside').text()).toContain('No. 013')
  expect(wrapper.get('aside').text()).toContain('薬草 × 2')
  expect(wrapper.get('footer button').text()).toBe('保存状況を確認')
  await wrapper.get('aside button').trigger('click')
  expect(wrapper.get('fieldset').attributes('disabled')).toBeUndefined()
  expect(book.state.draft?.lines[0].quantity).toBe('2')
  expect(book.api.save).toHaveBeenCalledOnce()
})

it('編集の結果が不明で元の版が返っても確認を続け、変更後の版を下書きに自動適用しない', async () => {
  const { book, wrapper } = await page('/recipes/13/edit')
  vi.mocked(book.api.save).mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  book.api.list = vi.fn().mockResolvedValue({ items: [{ recipeId: 13 }] })
  await wrapper.findAll('textarea')[1].setValue('入力中のメモ')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  await wrapper.get('footer button').trigger('click')
  await flushPromises()
  expect(wrapper.get('footer button').text()).toBe('保存状況を確認')
  expect(wrapper.get('aside').text()).toContain('初期値')
  vi.mocked(book.api.detail).mockResolvedValue({ ...record, recipeVersion: 2, memo: '変更後' })
  await wrapper.get('footer button').trigger('click')
  await flushPromises()
  expect(book.api.list).toHaveBeenCalledTimes(2)
  expect(wrapper.get('aside').text()).toContain('変更後')
  expect(book.state.draft).toMatchObject({ memo: '入力中のメモ', original: { recipeVersion: 1 } })
  expect(wrapper.get('[type=submit]').attributes('disabled')).toBeDefined()
  expect(book.api.save).toHaveBeenCalledOnce()
})

it('選択済み素材の改名をIDで照合し、元の名前と個数を保ち、選び直したときだけ新しい版を使う', async () => {
  const { book, wrapper } = await page()
  const [product, material] = wrapper.findAll<HTMLInputElement>('[role=combobox]')
  await product.setValue('回復薬')
  await material.setValue('薬草')
  await wrapper.get('[aria-label="必要個数 1"]').setValue('3')
  vi.mocked(book.api.save).mockRejectedValueOnce(new ApiError('VERSION_CONFLICT', '別の端末で変更されました。'))
  const renamed = { ...herb, name: '緑の葉', itemVersion: 2 }
  vi.mocked(book.api.items).mockResolvedValue([potion, { ...herb, itemId: 9 }, renamed])
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(material.element.value).toBe('薬草')
  expect(wrapper.text()).toContain('緑の葉')
  expect(book.state.draft?.lines[0].picked).toEqual(herb)
  await wrapper.get('form').trigger('submit')
  expect(book.api.save).toHaveBeenCalledOnce()
  await wrapper.get('button[aria-label="素材名 1 で「緑の葉」を選び直す"]').trigger('click')
  expect(material.element.value).toBe('緑の葉')
  expect(material.attributes('aria-invalid')).toBe('false')
  expect(payload(book.state.draft!).ingredients).toEqual([{ itemId: 5, itemVersion: 2, quantity: 3 }])
  expect(book.api.save).toHaveBeenCalledOnce()
})

it('401で下書きを隠し、再認証後に最新値と比較して明示ログアウトで破棄する', async () => {
  const router = await routerFor('/recipes/13/edit')
  let changed = false
  const request = vi.fn<typeof fetch>(async (url, init) => {
    if (String(url).endsWith('/session')) {
      if (init?.method === 'DELETE') return new Response(null, { status: 204 })
      return Response.json({ expiresAt: new Date(Date.now() + 3600000).toISOString() }, { status: init?.method === 'POST' ? 201 : 200 })
    }
    if (init?.method === 'PATCH') {
      changed = true
      return Response.json({ code: 'SESSION_REQUIRED', message: '期限切れ' }, { status: 401 })
    }
    if (String(url).endsWith('/recipes/13')) return Response.json(changed ? { ...record, recipeVersion: 3, memo: '別の端末' } : record)
    return Response.json({ items: String(url).endsWith('/categories') ? categories : items })
  })
  vi.stubGlobal('fetch', request)
  const wrapper = mount(App, { global: { plugins: [router] } })
  await flushPromises()
  await wrapper.findAll('textarea')[1].setValue('作業中')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.text()).toContain('このタブ')
  expect(wrapper.find('textarea').exists()).toBe(false)
  expect(wrapper.text()).not.toContain('回復薬')
  await wrapper.get('#login-id').setValue('テスト')
  await wrapper.get('#password').setValue('試験用')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(wrapper.get('aside').text()).toContain('別の端末')
  expect(wrapper.findAll('textarea')[1].element.value).toBe('作業中')
  expect(wrapper.html()).not.toContain('試験用')
  expect(request.mock.calls.filter(([, init]) => init?.method === 'PATCH')).toHaveLength(1)
  await wrapper.get('header button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).not.toContain('このタブ')
  expect(router.currentRoute.value.path).toBe('/')
})
