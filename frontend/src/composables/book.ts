import type { Draft } from './recipeDraft'
import type { MaterialDraft } from './materialDraft'
import { inject, reactive, type InjectionKey } from 'vue'
import { recipeApi, type Filters } from '../api/recipes'

export interface Cursor {
  selected?: number
  position: number
  listTop: number
}
interface Step extends Cursor {
  parent: string
  child: string
  anchor: string
  label: string
  top: number
}
export interface PendingChange {
  id: number
  recipeVersion: number
  unchanged?: boolean
}
interface Reading extends Cursor {
  draft?: Draft
  materialDraft?: MaterialDraft
  filters: Filters
  materialName: string
  materials: Cursor & { q: string }
  trail: Step[]
  returning?: Step
  notice: string
  saved?: number
  checkDeletion?: PendingChange & { productVersion: number }
  checkFavorite?: PendingChange & { desired: boolean }
}

function initial(): Reading {
  return {
    position: 0, listTop: 0, selected: undefined, notice: '',
    filters: { q: '', sort: 'number', favoritesOnly: false }, materialName: '',
    materials: { q: '', position: 0, listTop: 0 }, trail: [], returning: undefined,
    draft: undefined, materialDraft: undefined, saved: undefined,
    checkDeletion: undefined, checkFavorite: undefined,
  }
}
export function createBook(expire: () => void) {
  const api = recipeApi(expire)
  const state = reactive(initial())
  function clear() {
    api.invalidate()
    Object.assign(state, initial())
  }
  return { state, api, clear }
}

export const bookKey: InjectionKey<ReturnType<typeof createBook>> = Symbol('book')
export function useBook() {
  const book = inject(bookKey)
  if (!book) throw new Error('図鑑が初期化されていません。')
  return book
}
