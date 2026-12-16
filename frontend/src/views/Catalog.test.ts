import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { bookKey, createBook } from '../composables/book'
import { ApiError, type Detail, type Filters, type Material, type Row } from '../api/recipes'
import StartView from './StartView.vue'
import MaterialView from './MaterialView.vue'

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  vi.stubGlobal('scrollTo', vi.fn())
  HTMLElement.prototype.scrollIntoView = vi.fn()
  HTMLDialogElement.prototype.showModal = function () { this.open = true }
  HTMLDialogElement.prototype.close = function () { this.open = false }
})
afterEach(() => vi.unstubAllGlobals())

async function render(path = '/') {
  const book = createBook(vi.fn())
  const { api, state } = book
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', component: StartView }, { path: '/recipes/:id', component: StartView },
    { path: '/materials', component: MaterialView }, { path: '/materials/:id', component: MaterialView },
  ] })
  const rows: Row[] = ['回復薬', '回復薬グレート'].map((name, i) =>
    ({ recipeId: i + 1, recipeVersion: 1, categoryId: 1, name, favorite: false }))
  const items: Material[] = [
    { itemId: 2, name: '回復薬', itemVersion: 1, usedByCount: 1, sources: [],
      recipes: [{ recipeId: 1, ingredients: [{ name: '薬草', itemId: 7, quantity: 1 }] }] },
    { itemId: 6, name: 'ハチミツ', itemVersion: 1, usedByCount: 2, recipes: [],
      sources: [{ sourceId: 12, fieldName: '森', areaNo: 0, note: null }, { sourceId: 18, fieldName: null, areaNo: 2, note: '採取' }] },
    { itemId: 7, name: '薬草', itemVersion: 1, usedByCount: 1, recipes: [], sources: [] },
  ]
  api.categories = vi.fn().mockResolvedValue([{ categoryId: 1, name: '回復' }])
  const list = async (f: Filters = {}) => ({
    totalCount: rows.length, favoriteCount: rows.filter(r => r.favorite).length,
    items: rows.filter(r => r.name.includes(f.q?.trim() ?? '') && (!f.favoritesOnly || r.favorite) &&
      (!f.materialId || r.recipeId === (f.materialId === 7 ? 1 : 2))).map(r => ({ ...r })),
  })
  api.list = vi.fn(list)
  api.detail = vi.fn(async (id: number) => ({
    ...rows[id - 1], product: { name: rows[id - 1].name, recipeCount: 1, categoryId: 1,
      itemId: id + 1, itemVersion: 1, isMaterial: id === 1, description: null }, outputQuantity: 1, memo: null,
    ingredients: (id === 2 ? items.slice(0, 2) : items.slice(2)).map(m => ({ ...m, quantity: 1, hasRecipes: !!m.recipes.length })),
  } as Detail))
  api.materials = vi.fn(async (q = '') => ({
    totalCount: items.length, items: items.filter(i => i.name.includes(q)).map(i => ({
      ...i, hasRecipes: !!i.recipes.length, firstSource: i.sources[0] ?? null, sourceCount: i.sources.length,
    })),
  }))
  api.material = vi.fn(async (id: number) => structuredClone(items.find(m => m.itemId === id)!))
  api.favorite = vi.fn(async ({ recipeId, favorite }) => {
    const r = rows[recipeId - 1]
    r.favorite = !favorite
    r.recipeVersion++
    return { ...r }
  })
  await router.push(path)
  const mountView = () => mount({ template: '<RouterView />' }, {
    attachTo: document.body, global: { plugins: [router], provide: { [bookKey as symbol]: book } },
  })
  const w = mountView()
  await flushPromises()
  async function click(selector: string) {
    await w.get(selector).trigger('click')
    await flushPromises()
  }
  function registerAfterNextList() {
    vi.mocked(api.list).mockClear().mockImplementationOnce(async filters => {
      const snapshot = await list(filters)
      rows[0].favorite = true
      rows[0].recipeVersion++
      return snapshot
    })
  }
  return { w, api, state, items, rows, router, click, mountView, book, registerAfterNextList }
}

it('変換中に検索せず、入力確定・候補の選択・解除とタブの条件を分ける', async () => {
  const { w, api, state, click } = await render()
  const search = w.get<HTMLInputElement>('#book-search')
  await search.trigger('compositionstart')
  search.element.value = '回復薬'
  await search.trigger('input')
  expect(api.list).toHaveBeenCalledOnce()
  await search.trigger('compositionend')
  await flushPromises()
  expect(w.findAll('.entry')).toHaveLength(2)
  const picker = w.get('#material-choice')
  await picker.trigger('focus')
  await picker.setValue('薬草')
  await flushPromises()
  expect(state.filters.materialId).toBeUndefined()
  const requests = vi.mocked(api.materials).mock.calls.length
  await picker.trigger('keydown', { key: 'ArrowDown' })
  const enter = new KeyboardEvent('keydown', { key: 'Enter', cancelable: true, bubbles: true })
  picker.element.dispatchEvent(enter)
  expect(enter.defaultPrevented).toBe(true)
  await flushPromises()
  expect(state.filters.materialId).toBe(7)
  expect(api.materials).toHaveBeenCalledTimes(requests)
  expect(w.findAll('.entry')).toHaveLength(1)
  await click('[aria-label="薬草の素材条件を解除"]')
  expect(w.findAll('.entry')).toHaveLength(2)
  await w.get('[aria-label=並べ替え]').setValue('newest')
  await w.get('[aria-label=カテゴリ]').setValue('1')
  await click('fieldset [aria-pressed=false]')
  expect(w.text()).toContain('お気に入りがありません')
  expect(state.filters).toMatchObject({ favoritesOnly: true, q: '回復薬', categoryId: 1, sort: 'newest' })
  await click('fieldset [aria-pressed=false]')
  expect(w.findAll('.entry')).toHaveLength(2)
})

it('遅れて届いた検索結果が0件表示を上書きしない', async () => {
  const { w, api, rows } = await render()
  let finish!: () => void
  vi.mocked(api.list).mockImplementationOnce(() => new Promise(resolve => {
    finish = () => resolve({ items: rows, totalCount: 2, favoriteCount: 1 })
  }))
  await w.get('#book-search').setValue('回')
  await w.get('#book-search').setValue('なし')
  await flushPromises()
  finish()
  await flushPromises()
  expect(w.text()).toContain('条件に合うレシピがありません')
  expect(w.find('.detail').exists()).toBe(false)
})

it('星は確定後にだけ両画面に反映し、解除してもすべてに残る', async () => {
  const { w, api, router, click } = await render()
  const star = w.get('.entry + .star')
  await Promise.all([star.trigger('click'), star.trigger('click')])
  await flushPromises()
  expect(router.currentRoute.value.path).toBe('/')
  expect(api.favorite).toHaveBeenCalledOnce()
  expect(w.findAll('.star[aria-pressed=true]')).toHaveLength(2)
  await click('fieldset [aria-pressed=false]')
  expect(w.findAll('.entry')).toHaveLength(1)
  await click('.detail .star')
  expect(w.text()).toContain('お気に入りがありません')
  await click('fieldset [aria-pressed=false]')
  expect(w.findAll('.entry')).toHaveLength(2)
  expect(w.findAll('.star[aria-pressed=true]')).toHaveLength(0)
})

it.each(['/', '/recipes/1'])('マイリストで別の行の星を外しても001の選択と詳細を保つ（%s）', async path => {
  const { w, click, rows, state, router } = await render()
  rows.push({ ...rows[0], recipeId: 3, name: '解毒薬' })
  rows.forEach(row => { row.favorite = true })
  await click('fieldset [aria-pressed=false]')
  if (path !== '/') await click('.entry')
  const star = 'ol li:last-child .star'
  w.get<HTMLButtonElement>(star).element.focus()
  await click(star)
  expect(w.findAll('.entry')).toHaveLength(2)
  expect(state.selected).toBe(1)
  expect(state.position).toBe(0)
  expect(router.currentRoute.value.path).toBe(path)
  expect(w.get('.entry[aria-current=true]').text()).toContain('No. 001')
  expect(w.get('.detail').text()).toContain('No. 001')
  expect(document.activeElement).toBe(w.get('.entry[aria-current=true]').element)
})

it.each(['SAVE_OUTCOME_UNKNOWN', 'VERSION_CONFLICT'])('星の%s後は再送せず詳細で現在値を確認', async code => {
  const { w, api, rows, click } = await render()
  api.favorite = vi.fn().mockRejectedValue(new ApiError(code, '保存結果を確認'))
  await click('.detail .star')
  expect(w.get('.entry + .star').attributes('disabled')).toBeDefined()
  rows[0].favorite = true
  await click('[role=alert] button')
  expect(api.favorite).toHaveBeenCalledOnce()
  expect(w.findAll('.star[aria-pressed=true]')).toHaveLength(2)
})

it.each(['.entry + .star', '.detail .star'])('最後の星を外すと詳細が消え、空の案内にフォーカスが移る（%s）', async selector => {
  const { w, rows, click } = await render()
  rows[0].favorite = true
  await click('fieldset [aria-pressed=false]')
  w.get<HTMLButtonElement>(selector).element.focus()
  await click(selector)
  expect(w.find('article').exists()).toBe(false)
  expect(w.find('.entry').exists()).toBe(false)
  expect(document.activeElement?.getAttribute('role')).toBe('status')
  expect(document.activeElement?.textContent).toContain('お気に入りがありません')
})

it('星の結果が不明で元の版が返っても再確認でき、反映後は一覧と詳細を更新する', async () => {
  const { w, api, rows, click } = await render()
  api.favorite = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await click('.detail .star')
  await click('[role=alert] button')
  expect(w.get('[role=alert]').text()).toContain('最新の星を確認')
  expect(w.get('.entry + .star').attributes('disabled')).toBeDefined()
  rows[0].favorite = true
  rows[0].recipeVersion++
  await click('[role=alert] button')
  expect(api.favorite).toHaveBeenCalledOnce()
  expect(w.findAll('.star[aria-pressed=true]:enabled')).toHaveLength(2)
  expect(w.find('[role=alert]').exists()).toBe(false)
})

it('星の再照会中に一覧の取得後に変更が反映されても一覧と詳細の状態を揃える', async () => {
  const { w, api, click, registerAfterNextList } = await render()
  api.favorite = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await click('.detail .star')
  registerAfterNextList()
  await click('[role=alert] button')
  expect(w.findAll('.star[aria-pressed=true]')).toHaveLength(2)
  expect(w.get('fieldset [aria-pressed=false]').text()).toContain('(1)')
  expect(api.favorite).toHaveBeenCalledOnce()
})

it.each(['', 'グレート'])('マイリストにないレシピの登録が再照会中に確定したら一覧と件数を更新する（検索語「%s」）', async q => {
  const { w, api, router, click, registerAfterNextList } = await render()
  await click('fieldset [aria-pressed=false]')
  await w.get('#book-search').setValue(q)
  await router.push('/recipes/1')
  await flushPromises()
  expect(w.text()).toContain('お気に入りがありません')
  api.favorite = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await click('.detail .star')
  vi.mocked(api.list).mockClear()
  await click('[role=alert] button')
  expect(api.list).toHaveBeenCalledOnce()
  expect(w.get('[role=alert]').text()).toContain('星はまだ変わっていません')

  registerAfterNextList()
  await click('[role=alert] button')
  expect(api.favorite).toHaveBeenCalledOnce()
  expect(router.currentRoute.value.path).toBe('/recipes/1')
  expect(w.find('[role=alert]').exists()).toBe(false)
  expect(w.get('.detail .star').attributes('aria-pressed')).toBe('true')
  expect(w.get('fieldset [aria-pressed=true]').text()).toContain('(1)')
  expect(w.get<HTMLInputElement>('#book-search').element.value).toBe(q)
  if (q) {
    expect(w.text()).toContain('条件に合うレシピがありません')
  } else {
    expect(w.get('.entry[aria-current=true] + .star').attributes('aria-pressed')).toBe('true')
  }
  expect(api.list).toHaveBeenCalledTimes(2)
})

it('削除の結果が不明で元の版が返っても再確認でき、対象が消えたら一覧を取り直す', async () => {
  const { w, api, click, rows, router } = await render('/recipes/2')
  api.remove = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await click('article .delete-recipe')
  await click('dialog .remove')
  await click('dialog button:last-child')
  expect(w.get('main > [role=alert]').text()).toContain('最新の状態を確認')
  expect(w.get('.delete-recipe').attributes('disabled')).toBeDefined()
  vi.mocked(api.detail).mockRejectedValueOnce(new Error('通信中断'))
  await click('main > [role=alert] button')
  expect(w.text()).toContain('通信に失敗しました')
  expect(w.get('main > [role=alert]').text()).toContain('最新の状態を確認')
  expect(w.get('main > [role=alert]').text()).not.toContain('現在も登録されています')
  rows.pop()
  vi.mocked(api.detail).mockRejectedValueOnce(new ApiError('NOT_FOUND', '対象なし'))
  await click('main > [role=alert] button')
  expect(api.remove).toHaveBeenCalledOnce()
  expect(router.currentRoute.value.path).toBe('/')
  expect(w.text()).toContain('No. 002 は削除されています')
  expect(w.findAll('.entry')).toHaveLength(1)
})

it('削除結果の確認を手動で終えても、改めて確定するまで再送しない', async () => {
  const { w, api, click } = await render('/recipes/2')
  api.remove = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '結果不明'))
  await click('article .delete-recipe')
  await click('dialog .remove')
  await click('dialog button:last-child')
  await click('main > [role=alert] button:last-child')
  expect(w.find('dialog[open]').exists()).toBe(false)
  await click('article .delete-recipe')
  expect(w.get('dialog[open] .remove').text()).toBe('削除する')
  expect(api.remove).toHaveBeenCalledOnce()
})

it.each([false, true])('削除競合では対象の詳細を取り直し、影響を改めて確認する（広い画面 %s）', async wide => {
  vi.stubGlobal('matchMedia', () => ({ matches: wide, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  const { w, api, click, router, rows } = await render('/recipes/2')
  api.remove = vi.fn().mockRejectedValueOnce(new ApiError('VERSION_CONFLICT', '競合'))
  await click('article .delete-recipe')
  expect(w.get('dialog').text()).toContain('最後の作り方')
  const updated = await api.detail(2)
  updated.product.recipeCount = 2
  updated.product.itemVersion++
  updated.product.name = rows[1].name = '変更後の完成品'
  vi.mocked(api.detail).mockClear().mockResolvedValue(updated)
  await click('dialog .remove')
  expect(w.find('dialog .remove').exists()).toBe(false)
  await click('dialog button:last-child')
  expect(api.detail).toHaveBeenCalledWith(2)
  expect(router.currentRoute.value.path).toBe('/recipes/2')
  expect(w.get('article h2').text()).toContain('変更後の完成品')
  expect(w.find('dialog[open]').exists()).toBe(false)
  await click('article .delete-recipe')
  expect(w.get('dialog[open]').text()).not.toContain('最後の作り方')
  expect(api.remove).toHaveBeenCalledOnce()
  await click('dialog .remove')
  expect(api.remove).toHaveBeenLastCalledWith(updated)
})

it('削除要求が404のときは削除済みと案内し、更新した一覧に戻る', async () => {
  const { w, api, click, rows, router } = await render('/recipes/2')
  api.remove = vi.fn().mockRejectedValue(new ApiError('NOT_FOUND', '指定した対象が見つかりません。'))
  await click('article .delete-recipe')
  rows.pop()
  await click('dialog .remove')
  expect(w.get('dialog [role=alert]').text()).toContain('削除されました')
  await click('dialog button:last-child')
  expect(router.currentRoute.value.path).toBe('/')
  expect(w.findAll('.entry')).toHaveLength(1)
  expect(api.remove).toHaveBeenCalledOnce()
})

it('002→回復薬→検索対象外の001→薬草から1段ずつ元の検索結果まで戻る', async () => {
  const { w, state, router, click } = await render()
  await w.get('#book-search').setValue('グレート')
  await flushPromises()
  await click('.entry')
  await click('#ingredient-2')
  await click('#method-1')
  expect(w.get('article').text()).toContain('No. 001')
  expect(w.findAll('.entry')).toHaveLength(1)
  await click('#ingredient-7')
  expect(w.get('article h2').text()).toBe('薬草')
  expect(w.find('[id^=method-]').exists()).toBe(false)
  for (const path of ['/recipes/1', '/materials/2', '/recipes/2', '/']) {
    await click('section:nth-of-type(2) > button')
    expect(router.currentRoute.value.path).toBe(path)
  }
  expect(state.trail).toHaveLength(0)
  expect(state.filters.q).toBe('グレート')
  expect(state.selected).toBe(2)
  expect(w.findAll('.entry')).toHaveLength(1)
})

it('検索対象外の001を読み込み中に2列にしても一覧の002で上書きしない', async () => {
  const media = Object.assign(new EventTarget(), { matches: false })
  vi.stubGlobal('matchMedia', () => media)
  const { w, api, click, router, state } = await render()
  await w.get('#book-search').setValue('グレート')
  await flushPromises()
  await click('.entry')
  await click('#ingredient-2')
  const getDetail = api.detail
  let finish!: () => void
  const pending = new Promise<void>(resolve => { finish = resolve })
  api.detail = vi.fn(async (id: number) => {
    if (id === 1) await pending
    return getDetail(id)
  })
  await click('#method-1')
  expect(api.detail).toHaveBeenCalledExactlyOnceWith(1)
  expect(state.selected).toBe(2)
  media.matches = true
  media.dispatchEvent(new Event('change'))
  await flushPromises()
  finish()
  await flushPromises()
  expect(router.currentRoute.value.path).toBe('/recipes/1')
  expect(w.get('.detail').text()).toContain('No. 001')
  expect(api.detail).toHaveBeenCalledExactlyOnceWith(1)
  expect(w.get('.entry').text()).toContain('No. 002')
})

it('作り方が複数ある場合は配合で選択し、消失した候補を再取得する', async () => {
  const { w, api, items, click, router } = await render('/materials/2')
  items[0].recipes.push({ recipeId: 13, ingredients: [{ itemId: 7, name: '薬草', quantity: 2 }] })
  await router.push('/materials')
  await flushPromises()
  expect(w.get('#method-13').text()).toContain('薬草 × 2')
  expect(api.detail).not.toHaveBeenCalled()
  items[0].recipes.pop()
  vi.mocked(api.detail).mockRejectedValueOnce(new ApiError('NOT_FOUND', '削除済み'))
  await click('#method-13')
  expect(api.detail).toHaveBeenCalledExactlyOnceWith(13)
  expect(w.find('#method-13').exists()).toBe(false)
  expect(w.get('#method-1').text()).toContain('作り方を開く')
})

it('入手先1件の更新でエリア0を保持し、送信中に再送しない', async () => {
  const { w, api, click, items } = await render('/materials/6')
  expect(w.text()).toContain('ほか 1 件')
  expect(w.get('article button[disabled]').text()).toBe('素材を削除')
  api.saveSource = vi.fn().mockResolvedValue({})
  await click('#edit-12')
  await w.get('textarea').setValue('道路沿い')
  await Promise.all([w.get('form').trigger('submit'), w.get('form').trigger('submit')])
  await flushPromises()
  expect(api.saveSource).toHaveBeenCalledExactlyOnceWith(items[1], { fieldName: '森', areaNo: 0, note: '道路沿い' }, 12)
  expect(api.material).toHaveBeenCalledTimes(2)
})

it('入手先の競合時に順番が変わってもIDで照合し、入力と最新を残す', async () => {
  const { w, api, click, items } = await render('/materials/6')
  await click('#edit-12')
  await w.get('textarea').setValue('手元のメモ')
  items[1].itemVersion++
  items[1].sources.reverse()[1].note = '先行変更'
  api.saveSource = vi.fn().mockRejectedValue(new ApiError('VERSION_CONFLICT', '競合'))
  await w.get('form').trigger('submit')
  await flushPromises()
  expect(w.get('aside').text()).toContain('先行変更')
  expect(w.get('textarea').element.value).toBe('手元のメモ')
  expect(w.get('form [type=submit]').attributes('disabled')).toBeDefined()
  await click('aside button')
  expect(w.get('textarea').element.value).toBe('先行変更')
})

it('入手先の通信断では保存状況の照会だけを許し、追加の重複を避ける', async () => {
  const { w, api, click, items } = await render('/materials/6')
  await click('#add-source')
  await w.get('form').trigger('submit')
  expect(w.text()).toContain('いずれか')
  await w.get('textarea').setValue('物資補給所')
  api.saveSource = vi.fn().mockRejectedValue(new ApiError('SAVE_OUTCOME_UNKNOWN', '通信断'))
  await w.get('form').trigger('submit')
  await flushPromises()
  items[1].sources.push({ sourceId: 22, fieldName: null, areaNo: null, note: '物資補給所' })
  items[1].itemVersion++
  await click('form .notice button')
  expect(w.get('aside').text()).toContain('新しい入手先が 1 件')
  await w.get('form').trigger('submit')
  expect(api.saveSource).toHaveBeenCalledOnce()
})

it('401で非表示になっても改名の下書きを復元し、明示ログアウトで消す', async () => {
  const { w, state, api, click, book, mountView } = await render('/materials/2')
  await click('#rename')
  await w.get('form input').setValue('手元の名前')
  api.rename = vi.fn().mockRejectedValue(new ApiError('SESSION_REQUIRED', '期限切れ'))
  await w.get('form').trigger('submit')
  await flushPromises()
  w.unmount()
  const resumed = mountView()
  await flushPromises()
  expect(resumed.get<HTMLInputElement>('form input').element.value).toBe('手元の名前')
  expect(api.rename).toHaveBeenCalledOnce()
  book.clear()
  expect(state.materialDraft).toBeUndefined()
  expect(state.materials.selected).toBeUndefined()
})

it('使用先がない素材だけを確認付きで解除し、キャンセル時は送らない', async () => {
  const { w, api, click, router, items } = await render('/materials/2')
  items[0].usedByCount = 0
  await router.push('/materials')
  await flushPromises()
  api.deleteMaterial = vi.fn().mockResolvedValue(undefined)
  await click('article .rule button.border-danger')
  expect(w.get('dialog').text()).toContain('完成品と作り方は残ります')
  await click('dialog [autofocus]')
  expect(api.deleteMaterial).not.toHaveBeenCalled()
  await click('article .rule button.border-danger')
  await click('dialog .remove')
  expect(api.deleteMaterial).toHaveBeenCalledExactlyOnceWith(items[0])
})

it('マイリストの末尾を解除すると直前の作り方に移り、確定した失敗では残りの星を保つ', async () => {
  const { w, click, api, rows, state } = await render()
  rows.forEach(row => { row.favorite = true })
  await click('fieldset [aria-pressed=false]')
  await w.findAll('.entry')[1].trigger('click')
  await flushPromises()
  await click('.detail .star')
  expect(state.selected).toBe(1)
  expect(w.get('.detail').text()).toContain('No. 001')
  api.favorite = vi.fn().mockRejectedValue(new ApiError('SERVICE_UNAVAILABLE', '時間を置いてお試しください。'))
  await click('.entry + .star')
  expect(w.findAll('.entry')).toHaveLength(1)
  expect(w.findAll('.star[aria-pressed=true]:enabled')).toHaveLength(2)
})

it('素材名と入手先の変更はID単位で扱い、再取得した親の版で次の操作を送る', async () => {
  const { w, click, api, state, items } = await render('/materials/6')
  state.filters.materialId = 6
  state.materialName = 'ハチミツ'
  api.rename = vi.fn(async (_, name) => {
    items[1].name = name
    items[1].itemVersion++
    return { ...items[1] }
  })
  await click('#rename')
  await w.get('form input').setValue(' 新しい名前 ')
  await w.get('form').trigger('submit')
  await flushPromises()
  expect(state.materialName).toBe('新しい名前')
  expect(w.get('article h2').text()).toBe('新しい名前')
  api.deleteSource = vi.fn().mockResolvedValue(undefined)
  await click('[aria-label="入手先2を削除"]')
  await click('dialog [autofocus]')
  expect(api.deleteSource).not.toHaveBeenCalled()
  await click('[aria-label="入手先2を削除"]')
  await click('dialog .remove')
  expect(api.deleteSource).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ itemId: 6, itemVersion: 2 }), 18)
})

it('削除確認中に使用開始した素材は再取得後に削除不可にする', async () => {
  const { w, click, api, items, router } = await render('/materials/2')
  items[0].usedByCount = 0
  await router.push('/materials')
  await flushPromises()
  await click('article .rule button.border-danger')
  items[0].usedByCount = 1
  api.deleteMaterial = vi.fn().mockRejectedValue(new ApiError('MATERIAL_IN_USE', '使用中です。'))
  await click('dialog .remove')
  expect(w.text()).toContain('使用中です。')
  await click('form .btn')
  expect(w.get('article .rule button.border-danger').attributes('disabled')).toBeDefined()
  expect(api.deleteMaterial).toHaveBeenCalledOnce()
})
