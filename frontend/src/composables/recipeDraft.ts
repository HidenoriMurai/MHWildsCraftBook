import type { Detail, Item, ItemRef } from '../api/recipes'

export interface Selection { name: string; picked?: ItemRef; added?: boolean }
export interface IngredientLine extends Selection { quantity: string }
export interface ProductLine extends Selection { picked?: Item; categoryId: number | null; description: string }
export interface Draft {
  original?: Detail
  mode: 'shared' | 'rename' | 'replace'
  product: ProductLine
  target: ProductLine
  output: string
  memo: string
  lines: IngredientLine[]
  uncertain: boolean
}
export type Errors = Record<string, string>

export const emptyLine = (): IngredientLine => ({ name: '', quantity: '1' })
export function newDraft(original?: Detail): Draft {
  const p = original?.product
  return {
    original, mode: 'shared', uncertain: false,
    product: { name: p?.name ?? '', categoryId: p?.categoryId ?? null, description: p?.description ?? '' },
    target: { name: '', categoryId: null, description: '' },
    output: String(original?.outputQuantity ?? 1), memo: original?.memo ?? '',
    lines: original?.ingredients.map(i => ({ name: i.name, picked: i, quantity: String(i.quantity) })) ?? [emptyLine()],
  }
}

export const choosing = (d: Draft) => !d.original || d.mode === 'replace'
export const productOf = (d: Draft) => choosing(d) ? d.target : d.product
export function chooseProduct(d: Draft, name: string, picked?: Item) {
  const t = d.target
  if (t.picked?.categoryId || picked?.categoryId) {
    t.categoryId = picked?.categoryId ?? null
    t.description = picked?.description ?? ''
  }
  t.name = name
  t.picked = picked
}

export const sameVersion = (a: ItemRef, b?: ItemRef) => a.itemId === b?.itemId && a.itemVersion === b.itemVersion
const validCount = (n: string) => /^[0-9]+$/.test(n) && Number(n) > 0 && Number(n) <= 4294967295
const tooLong = (s: string) => new TextEncoder().encode(s.trim()).length > 65535
const invalidCount = '1〜4294967295の整数を入力してください。'
const invalidText = '65,535バイト以内で入力してください。'

export function validate(d: Draft, candidates: Item[]): Errors {
  const errors: Errors = {}
  function check(row: Selection, key: string) {
    const name = row.name.trim()
    const match = candidates.find(i => i.name === name)
    if (!name || Array.from(name).length > 100) errors[key] = '名前は1〜100文字で入力してください。'
    else if (key === 'product' && !choosing(d)) {
      if (match && match.itemId !== d.original?.product.itemId) errors[key] = 'この名前は登録済みです。別の名前を入力してください。'
    } else if (row.picked ? !sameVersion(row.picked, match) : match || (key !== 'product' && !row.added)) {
      errors[key] = '最新の候補を選択するか、新しい名前で追加してください。'
    }
  }
  const p = productOf(d)
  check(p, 'product')
  if (p.picked && p.picked.itemId === d.original?.product.itemId) errors.product = '別の完成品を指定してください。'
  if (!p.categoryId) errors.categoryId = 'カテゴリを選択してください。'
  if (tooLong(p.description)) errors.description = invalidText
  if (!validCount(d.output)) errors.outputQuantity = invalidCount
  if (!d.lines.length) errors.ingredients = '必要素材を1種類以上追加してください。'
  const seen = new Set<string>()
  d.lines.forEach((line, i) => {
    const key = 'ingredients[' + i + ']'
    check(line, key)
    const name = line.name.trim()
    if (name && seen.has(name)) errors[key] = '同じ素材があります。先の行の個数を変更してください。'
    seen.add(name)
    if (!validCount(line.quantity)) errors[key + '.quantity'] = invalidCount
  })
  if (tooLong(d.memo)) errors.memo = invalidText
  return errors
}

function choice(s: Selection) {
  return s.picked ? { itemId: s.picked.itemId, itemVersion: s.picked.itemVersion } : { name: s.name.trim() }
}

// Use only versions from the user's selection. Refreshing candidates must never rebase a draft.
export function payload(d: Draft): Record<string, unknown> {
  const r = d.original
  const p = productOf(d)
  const body: Record<string, unknown> = {}
  const description = p.description.trim() || null
  if (choosing(d)) {
    body[r ? 'replaceProduct' : 'product'] = p.picked?.categoryId ? choice(p)
      : { ...choice(p), categoryId: p.categoryId, description }
  } else if (r) {
    const changes: Record<string, unknown> = {}
    if (d.mode === 'rename' && p.name.trim() !== r.product.name) changes.name = p.name.trim()
    if (p.categoryId !== r.product.categoryId) changes.categoryId = p.categoryId
    if (description !== r.product.description) changes.description = description
    if (Object.keys(changes).length) body.productChanges = changes
  }
  const changed = !r || d.lines.length !== r.ingredients.length || d.lines.some(l =>
    !r.ingredients.some(i => i.itemId === l.picked?.itemId && i.quantity === Number(l.quantity)))
  if (changed) body.ingredients = d.lines.map(l => ({ ...choice(l), quantity: Number(l.quantity) }))
  if (r && Object.keys(body).length) body.productVersion = r.product.itemVersion
  if (Number(d.output) !== r?.outputQuantity) body.outputQuantity = Number(d.output)
  const memo = d.memo.trim() || null
  if (memo !== r?.memo) body.memo = memo
  if (r && Object.keys(body).length) body.recipeVersion = r.recipeVersion
  return body
}
