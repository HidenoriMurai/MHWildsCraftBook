import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { bookKey, createBook } from '../composables/book'
import { ApiError, numberLabel, type Detail } from '../api/recipes'
import StartView from './StartView.vue'

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  vi.stubGlobal('scrollTo', vi.fn())
  HTMLDialogElement.prototype.showModal = function () { this.open = true }
  HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new Event('close')) }
  HTMLElement.prototype.scrollIntoView = vi.fn()
})
afterEach(() => vi.unstubAllGlobals())
async function render(empty = false) {
  const book = createBook(vi.fn())
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', component: StartView }, { path: '/recipes/:id', component: StartView },
  ] })
  await router.push('/')
  book.api.categories = vi.fn().mockResolvedValue([{ categoryId: 1, name: '回復' }])
  book.api.list = vi.fn().mockResolvedValue({ items: empty ? [] : [
    { recipeId: 1, name: '回復薬', categoryId: 1 }, { recipeId: 2, name: '回復薬グレート', categoryId: 1 },
  ] })
  const fixture = {
    recipeId: 2, product: { name: '回復薬グレート', categoryId: 1 }, outputQuantity: 1,
    ingredients: [
      { itemId: 4, name: '回復薬', quantity: 1, sources: [] },
      { itemId: 6, name: 'ハチミツ', quantity: 1, sources: [{ sourceId: 1, note: '砂原' }, { sourceId: 2, note: '森' }] },
    ],
  } as Detail
  let resolve!: (v: Detail) => void
  book.api.detail = vi.fn().mockImplementationOnce(() => new Promise<Detail>(r => { resolve = r })).mockResolvedValue(fixture)
  const wrapper = mount({ template: '<RouterView />' }, { attachTo: document.body, global: { plugins: [router], provide: { [bookKey as symbol]: book } } })
  await flushPromises()
  return { wrapper, book, resolve: (value: Detail) => resolve(value), fixture }
}

it('番号を切り捨てず、0件なら登録に案内する', async () => {
  expect([1,999,1000].map(numberLabel)).toEqual(['001','999','1000'])
  const { wrapper, book } = await render(true)
  expect(wrapper.text()).toContain('レシピがありません')
  expect(book.api.detail).not.toHaveBeenCalled()
})

it('先に選んだ行の遅い応答が詳細を上書きしない。入手先が複数でも個数は1回', async () => {
  const { wrapper, resolve, fixture } = await render()
  await wrapper.findAll('.entry')[1].trigger('click')
  await flushPromises()
  resolve({ ...fixture, product: { ...fixture.product, name: '古い値' } })
  await flushPromises()
  const article = wrapper.get('article')
  expect(article.text()).not.toContain('古い値')
  expect(article.text()).toContain('入手先未登録')
  expect(article.text()).toContain('砂原')
  expect(article.text()).toContain('森')
  expect(article.text().match(/× 1/g)).toHaveLength(2)
})

it('削除を取り消すと要求は発生せず、確定後の二重操作も一度だけ送信する', async () => {
  const { wrapper, book, resolve, fixture } = await render()
  const record = { ...fixture, recipeId: 1, product: { ...fixture.product, recipeCount: 1, isMaterial: true } }
  resolve(record)
  await flushPromises()
  const trigger = wrapper.get('article .delete-recipe')
  await trigger.trigger('click')
  const dialog = wrapper.get('dialog')
  expect(dialog.text()).toContain('素材として残ります')
  expect(dialog.text()).toContain('最後の作り方')
  book.api.remove = vi.fn().mockResolvedValue(undefined)
  await dialog.get('[autofocus]').trigger('click')
  expect(book.api.remove).not.toHaveBeenCalled()
  await trigger.trigger('click')
  book.api.list = vi.fn().mockResolvedValue({ items: [{ recipeId: 2, name: '回復薬グレート' }] })
  const button = dialog.get('.remove')
  await Promise.all([button.trigger('click'), button.trigger('click')])
  await flushPromises()
  expect(book.api.remove).toHaveBeenCalledExactlyOnceWith(record)
  expect(book.state.selected).toBe(2)
  expect(wrapper.text()).toContain('No. 001 を削除しました')
})

it('削除時に競合したら再取得まで確定させない', async () => {
  const { wrapper, book, resolve, fixture } = await render()
  resolve(fixture)
  await flushPromises()
  book.api.remove = vi.fn().mockRejectedValue(new ApiError('VERSION_CONFLICT', '別の端末で変更されました。'))
  await wrapper.get('article .delete-recipe').trigger('click')
  await wrapper.get('dialog .remove').trigger('click')
  await flushPromises()
  expect(wrapper.find('dialog .remove').exists()).toBe(false)
  expect(wrapper.get('dialog').text()).toContain('最新の状態を確認')
  expect(book.api.remove).toHaveBeenCalledOnce()
})

it('削除結果が分からないままダイアログを閉じても再確認の案内を残す', async () => {
  const { wrapper, book, resolve, fixture } = await render()
  resolve({ ...fixture, recipeId: 1, recipeVersion: 1, product: { ...fixture.product, itemVersion: 1 } })
  await flushPromises()
  book.api.remove = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await wrapper.get('article .delete-recipe').trigger('click')
  await wrapper.get('dialog .remove').trigger('click')
  await flushPromises()
  await wrapper.get('dialog [autofocus]').trigger('click')
  expect(wrapper.get('main > [role=alert]').text()).toContain('最新の状態を確認')
  expect(document.activeElement).toBe(wrapper.get('main > [role=alert] button').element)
  expect(wrapper.get('article .delete-recipe').attributes('disabled')).toBeDefined()
  expect(book.api.remove).toHaveBeenCalledOnce()
})

it('1024pxで一覧の表示を切り替えても選んだ番号を維持する', async () => {
  const media = { matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }
  const match = vi.fn(() => media)
  vi.stubGlobal('matchMedia', match)
  const { wrapper, book, fixture, resolve } = await render()
  expect(match).toHaveBeenCalledWith('(min-width: 1024px)')
  expect(book.api.detail).not.toHaveBeenCalled()
  await wrapper.findAll('.entry')[1].trigger('click')
  await flushPromises()
  resolve(fixture)
  await flushPromises()
  for (const width of [390, 1023, 1024, 1025, 1280, 390]) {
    media.matches = width >= 1024
    media.addEventListener.mock.calls[0][1]()
    await flushPromises()
    expect(wrapper.get('section').isVisible()).toBe(media.matches)
    expect(book.state.selected).toBe(2)
    expect(wrapper.get('article').text()).toContain('No. 002')
  }
})

it('保存成功後の読み込み失敗では指定した詳細だけを再取得する', async () => {
  const { wrapper, book, resolve, fixture } = await render()
  resolve(fixture)
  await flushPromises()
  book.state.saved = 2
  vi.mocked(book.api.detail).mockRejectedValueOnce(new Error())
  await wrapper.findAll('.entry')[1].trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('保存しました。詳細を読み込めませんでした')
  const calls = vi.mocked(book.api.list).mock.calls.length
  await wrapper.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(book.api.detail).toHaveBeenLastCalledWith(2)
  expect(book.api.list).toHaveBeenCalledTimes(calls)
  expect(book.state.saved).toBeUndefined()
  expect(wrapper.get('article').text()).toContain('回復薬グレート')
})

it('一覧と詳細の取得中に削除されたら一覧から再確認できる', async () => {
  const { wrapper, book, resolve, fixture } = await render()
  resolve(fixture)
  await flushPromises()
  vi.mocked(book.api.detail).mockRejectedValueOnce(new ApiError('NOT_FOUND', '削除済み'))
  await wrapper.findAll('.entry')[1].trigger('click')
  await flushPromises()
  expect(wrapper.get('[role=alert]').text()).toContain('この作り方は削除されました')
  book.api.list = vi.fn().mockResolvedValue({ items: [] })
  await wrapper.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('レシピがありません')
})

it('001〜012を星なしで表示し、別配合013を削除すると一覧の末尾に戻る', async () => {
  const names = ['回復薬', '回復薬グレート', '解毒薬', '漢方薬', '増強剤', '鬼人薬', '硬化薬', 'モドリ玉', 'けむり玉', 'ネット', '落とし穴', 'シビレ罠']
  const rows = names.map((name, i) => ({ recipeId: i + 1, recipeVersion: 1, categoryId: 1, favorite: false, name }))
  const book = createBook(vi.fn())
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', component: StartView }, { path: '/recipes/:id', component: StartView },
  ] })
  await router.push('/')
  book.api.list = vi.fn().mockResolvedValue({ items: rows })
  book.api.categories = vi.fn().mockResolvedValue([{ categoryId: 1, name: '回復' }])
  book.api.detail = vi.fn().mockImplementation(async (recipeId: number) => ({
    recipeId, recipeVersion: 1, outputQuantity: 1, ingredients: [], favorite: false, memo: null,
    product: { name: names[recipeId - 1] ?? names[0], recipeCount: 2, itemVersion: 1, categoryId: 1 },
  }))
  book.api.remove = vi.fn().mockResolvedValue(undefined)
  const wrapper = mount({ template: '<RouterView />' }, {
    global: { plugins: [router], provide: { [bookKey as symbol]: book } },
  })
  await flushPromises()
  expect(wrapper.findAll('.entry')).toHaveLength(12)
  expect(wrapper.findAll('.entry + .star[aria-pressed=false]')).toHaveLength(12)
  wrapper.findAll('.entry').forEach((entry, i) => {
    expect(entry.text()).toContain('No. ' + String(i + 1).padStart(3, '0'))
    expect(entry.text()).toContain(names[i])
  })
  vi.mocked(book.api.list).mockResolvedValueOnce({ totalCount: 13, favoriteCount: 0, items: [...rows, { ...rows[0], recipeId: 13 }] })
  await router.push('/recipes/13')
  await flushPromises()
  await wrapper.get('article .delete-recipe').trigger('click')
  await wrapper.get('dialog .remove').trigger('click')
  await flushPromises()
  expect(router.currentRoute.value.path).toBe('/')
  expect(book.state.selected).toBe(12)
  expect(wrapper.text()).toContain('No. 013 を削除しました')
})
