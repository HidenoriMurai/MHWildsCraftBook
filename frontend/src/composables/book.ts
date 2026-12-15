import type { Draft } from './recipeDraft'
import { inject, reactive, type InjectionKey } from 'vue'
import { recipeApi } from '../api/recipes'

export interface Reading {
  draft?: Draft
  selected?: number
  position: number
  listTop: number
  notice: string
  saved?: number
  checkDeletion?: number
}

export function createBook(expire: () => void) {
  const api = recipeApi(expire)
  const state = reactive<Reading>({ position: 0, listTop: 0, notice: '' })
  function clear() {
    api.invalidate()
    state.draft = undefined
    state.selected = state.saved = state.checkDeletion = undefined
    state.position = state.listTop = 0
    state.notice = ''
  }
  return { state, api, clear }
}

export const bookKey: InjectionKey<ReturnType<typeof createBook>> = Symbol('book')
export function useBook() {
  const book = inject(bookKey)
  if (!book) throw new Error('図鑑が初期化されていません。')
  return book
}
