import type { Material, Source, SourceFields } from '../api/recipes'

export interface MaterialDraft {
  original: Material
  kind: 'name' | 'source' | 'delete' | 'deleteSource'
  sourceId?: number
  name: string
  fieldName: string
  areaNo: string
  note: string
  status: 'editing' | 'uncertain' | 'conflict'
}

export function materialDraft(item: Material, kind: MaterialDraft['kind'], source?: Source): MaterialDraft {
  return {
    original: item, kind, sourceId: source?.sourceId, status: 'editing',
    name: item.name, fieldName: source?.fieldName ?? '', areaNo: String(source?.areaNo ?? ''), note: source?.note ?? '',
  }
}

export function fields(d: MaterialDraft): SourceFields {
  return {
    fieldName: d.fieldName.trim() || null,
    areaNo: d.areaNo.trim() ? Number(d.areaNo.trim()) : null,
    note: d.note.trim() || null,
  }
}
export function validate(d: MaterialDraft): Record<string, string> {
  if (d.kind === 'name') {
    if (!d.name.trim() || Array.from(d.name.trim()).length > 100) return { name: '素材名を1〜100文字で入力してください。' }
  }
  if (d.kind === 'source') {
    const input = fields(d)
    if (input.fieldName && Array.from(input.fieldName).length > 100) return { fieldName: '100文字以内で入力してください。' }
    if (input.areaNo !== null && (!/^[0-9]+$/.test(d.areaNo.trim()) || input.areaNo > 65535)) {
      return { areaNo: '0〜65535の整数を入力してください。' }
    }
    if (input.note && new TextEncoder().encode(input.note).length > 65535) return { note: 'メモはUTF-8で65535バイトまでです。' }
    if (!input.fieldName && input.areaNo === null && !input.note) return { fieldName: 'フィールド名、エリア番号、メモのいずれかを入力してください。' }
  }
  return {}
}

// Report what can actually be observed. A matching addition need not be ours.
export function compare(d: MaterialDraft, latest: Material) {
  if (d.kind === 'name') return latest.name === d.name.trim() ? '現在の名前は入力と一致します。' : '現在の名前は入力と異なります。'
  if (d.kind === 'delete') return '現在も素材が登録されています。'
  const row = latest.sources.find(s => s.sourceId === d.sourceId)
  if (d.sourceId && !row) return '対象の入手先は削除されています。'
  if (d.kind === 'deleteSource') return '対象の入手先は現在も登録されています。'
  const input = fields(d)
  const matches = (s: Source) => s.fieldName === input.fieldName && s.areaNo === input.areaNo && s.note === input.note
  if (row) return matches(row) ? '現在の入手先は入力と一致します。' : '現在の入手先は入力と異なります。'
  const fresh = latest.sources.filter(s => !d.original.sources.some(old => old.sourceId === s.sourceId))
  const n = fresh.filter(matches).length
  return n ? '入力に一致する新しい入手先が ' + n + ' 件あります。重複登録にご注意ください。' : '入力に一致する新しい入手先はありません。'
}
