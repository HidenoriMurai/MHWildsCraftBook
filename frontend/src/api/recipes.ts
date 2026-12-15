export interface Category { categoryId: number; name: string }
export interface ItemRef { itemId: number; itemVersion: number; name: string }
export interface Item extends ItemRef {
  isMaterial: boolean
  recipeCount: number
  categoryId: number | null
  description: string | null
}
export interface Source {
  sourceId: number
  fieldName: string | null
  areaNo: number | null
  note: string | null
}
export interface Ingredient extends ItemRef {
  quantity: number
  hasRecipes: boolean
  sources: Source[]
}
export interface Row extends Category { recipeId: number; recipeVersion: number; favorite: boolean }
export interface List { items: Row[]; totalCount: number; favoriteCount: number }
export interface Detail {
  recipeId: number
  recipeVersion: number
  product: Item
  outputQuantity: number
  ingredients: Ingredient[]
  memo: string | null
  favorite: boolean
}
export interface Saved { recipeId: number; recipeVersion: number; productId: number; productVersion: number }
export const numberLabel = (n: number) => String(n).padStart(3, '0')
export const detailPath = (n: number) => '/recipes/' + n

export class ApiError extends Error {
  constructor(readonly code: string, message: string,
    readonly fields: { field: string; message: string }[] = [], readonly duplicateRecipeId?: number) {
    super(message)
  }
}
export function reason(error: unknown) {
  return error instanceof ApiError ? error.message : '通信に失敗しました。もう一度お試しください。'
}

function validID(n: number) {
  return Number.isSafeInteger(n) && n > 0 && n <= 4294967295
}

function validDetail(r: Detail, id: number) {
  return r.recipeId === id && validID(r.recipeVersion) && validID(r.product?.itemId) &&
    validID(r.product.itemVersion) && validID(r.outputQuantity) && Array.isArray(r.ingredients) &&
    r.ingredients.every(i => validID(i?.itemId) && validID(i.itemVersion) && validID(i.quantity) && Array.isArray(i.sources))
}

type Deletion = Pick<Detail, 'recipeId' | 'recipeVersion'> & { product: Pick<Item, 'itemVersion'> }

export function recipeApi(expire: () => void) {
  let generation = 0
  async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
    const current = generation
    const change = method !== 'GET'
    const headers = new Headers({ Accept: 'application/json' })
    if (change) headers.set('X-Requested-With', 'MHWildsCraftBook')
    if (body) headers.set('Content-Type', 'application/json')
    try {
      const response = await fetch('/api/v1' + path, {
        method, headers, body: body && JSON.stringify(body), credentials: 'same-origin',
        mode: 'same-origin', redirect: 'error', cache: 'no-store', signal: AbortSignal.timeout(15000),
      })
      if (current !== generation) throw new Error()
      if (response.status === 401) {
        expire()
        throw new ApiError('SESSION_REQUIRED', 'もう一度ログインしてください。')
      }
      const data = response.status === 204 ? undefined : await response.json()
      if (current !== generation) throw new Error()
      if (!response.ok) {
        if (typeof data?.code !== 'string' || typeof data.message !== 'string' ||
          (data.fields !== undefined && (!Array.isArray(data.fields) || !data.fields.every(
            (f: { field: string; message: string }) => typeof f?.field === 'string' && typeof f.message === 'string')))) throw new Error()
        const id = response.headers.get('X-Request-ID')
        const message = response.status === 500 && id ? data.message + ' リクエストID ' + id : data.message
        throw new ApiError(data.code, message, data.fields, data.duplicateRecipeId)
      }
      if (method === 'DELETE') {
        if (response.status !== 204) throw new Error()
        return undefined as T
      }
      if (response.status !== (method === 'POST' ? 201 : 200) || !data) throw new Error()
      if (change && ![data.recipeId, data.recipeVersion, data.productId, data.productVersion]
        .every(validID)) throw new Error()
      if (method === 'PATCH' && path !== detailPath(data.recipeId)) throw new Error()
      return data
    } catch (error) {
      if (error instanceof ApiError) throw error
      if (change) throw new ApiError('SAVE_OUTCOME_UNKNOWN', '保存結果を確認できません。')
      throw error
    }
  }
  async function collection<T extends { items: unknown[] }>(path: string) {
    const data = await request<T>(path)
    if (!Array.isArray(data.items)) throw new Error()
    return data
  }

  return {
    invalidate() { generation++ },
    categories: async () => (await collection<{ items: Category[] }>('/categories')).items,
    items: async (q = '') => (await collection<{ items: Item[] }>('/items?q=' + encodeURIComponent(q.trim()))).items,
    list: (q = '') => collection<List>('/recipes' + (q ? '?q=' + encodeURIComponent(q.trim()) : '')),
    async detail(id: number) {
      const data = await request<Detail>(detailPath(id))
      if (!validDetail(data, id)) throw new Error()
      return data
    },
    save: (id: number | undefined, input: object) => id
      ? request<Saved>(detailPath(id), 'PATCH', input)
      : request<Saved>('/recipes', 'POST', input),
    remove: (r: Deletion) => request<void>(detailPath(r.recipeId) + '?recipeVersion=' + r.recipeVersion +
      '&productVersion=' + r.product.itemVersion, 'DELETE'),
  }
}
