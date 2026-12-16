import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ApiError, detailPath, numberLabel, reason, type Category, type Detail, type Item } from '../api/recipes'
import { useBook } from './book'
import { newDraft, payload, sameVersion, validate, type Errors } from './recipeDraft'

export function useRecipeForm() {
  const { state, api } = useBook()
  state.notice = ''
  state.saved = undefined
  const router = useRouter()
  const route = useRoute()
  const id = computed(() => route.params.id ? Number(route.params.id) : undefined)
  const draft = computed(() => state.draft)
  const items = ref<Item[]>([])
  const categories = ref<Category[]>([])
  const latest = ref<Detail[]>([])
  const missing = ref(false)
  const comparing = ref(false)
  const loading = ref(false)
  const saving = ref(false)
  const failure = ref('')
  const message = ref('')
  const errors = ref<Errors>({})
  const stale = computed(() => {
    const current = latest.value[0]
    const r = draft.value?.original
    return !!(r && current && (current.recipeVersion !== r.recipeVersion || !sameVersion(r.product, current.product)))
  })
  let generation = 0

  async function refresh() {
    const token = ++generation
    loading.value = true
    failure.value = ''
    const d = draft.value
    const key = id.value
    try {
      const [groups, candidates] = await Promise.all([api.categories(), api.items()])
      if (token !== generation) return
      categories.value = groups
      items.value = candidates
      const results: Detail[] = []
      missing.value = false
      if (d?.uncertain && key === undefined) {
        const product = candidates.find(item => item.itemId === d.target.picked?.itemId)
        const name = product?.name ?? d.target.name.trim()
        const { items: rows } = await api.list({ q: name })
        for (const row of rows) {
          if (token !== generation) return
          if (row.name === name) results.push(await api.detail(row.recipeId))
        }
      } else if (key !== undefined) {
        if (d?.uncertain) await api.list()
        if (token !== generation) return
        try {
          results.push(await api.detail(key))
        } catch (err) {
          if (!(err instanceof ApiError && err.code === 'NOT_FOUND')) throw err
        }
      }
      if (token !== generation) return
      missing.value = key !== undefined && !results.length
      latest.value = results
      comparing.value = !!d
      if (d) {
        if (d.uncertain) {
          // A matching name or an unchanged version cannot rule out a request still in progress.
          if (missing.value || stale.value) d.uncertain = false
          message.value = '最新の内容を取得しました。入力と照合してください。自動では再送しません。'
        } else if (!message.value) message.value = '入力中の内容を復元しました。最新の内容を確認してください。'
      } else if (!missing.value) {
        state.draft = newDraft(results[0])
      }
    } catch (err) {
      if (token === generation) failure.value = reason(err)
    } finally {
      if (token === generation) loading.value = false
    }
  }

  watch(id, () => {
    if (draft.value?.original?.recipeId !== id.value) state.draft = undefined
    latest.value = []
    message.value = ''
    errors.value = {}
    void refresh()
  }, { immediate: true })
  onBeforeRouteLeave(() => {
    if (saving.value && state.draft) return false
    state.draft = undefined
  })
  onUnmounted(() => { generation++ })

  function reset(current: Detail) {
    state.draft = newDraft(current)
    errors.value = {}
    comparing.value = false
    message.value = '最新の内容から編集を始めました。'
  }
  async function focusError() {
    await nextTick()
    document.querySelector<HTMLElement>('.editor [aria-invalid="true"], .editor .problem[tabindex]')?.focus()
  }
  async function save() {
    const d = draft.value
    if (!d || saving.value || loading.value || d.uncertain || stale.value || missing.value || failure.value) return
    message.value = ''
    errors.value = validate(d, items.value)
    if (Object.keys(errors.value).length) return focusError()
    const input = payload(d)
    if (!Object.keys(input).length) {
      message.value = '変更はありません。'
      return
    }
    const token = generation
    comparing.value = false
    saving.value = d.uncertain = true
    try {
      const result = await api.save(id.value, input)
      if (state.draft !== d || token !== generation) return
      d.uncertain = false
      state.saved = state.selected = result.recipeId
      state.notice = 'No. ' + numberLabel(result.recipeId) + ' を保存しました。'
      state.draft = undefined
      saving.value = false
      await router.replace(detailPath(result.recipeId))
    } catch (err) {
      if (state.draft !== d) return
      if (err instanceof ApiError && err.code === 'SESSION_REQUIRED') {
        d.uncertain = false
        return
      }
      if (token !== generation || !(err instanceof ApiError)) return
      d.uncertain = err.code === 'SAVE_OUTCOME_UNKNOWN'
      message.value = '保存できませんでした。' + err.message
      for (const { field, message } of err.fields) {
        const key = field.replace(/^(productChanges|replaceProduct|product)\./, '')
          .replace(/^(name|replaceProduct|productChanges|itemId|itemVersion)$/, 'product')
          .replace(/\.(name|itemId|itemVersion)$/, '')
        errors.value[key] = message
      }
      if (err.duplicateRecipeId) {
        errors.value.ingredients = 'No. ' + numberLabel(err.duplicateRecipeId) + ' と同じ配合です。素材か個数を変更してください。'
      }
      if (['NAME_CONFLICT', 'VERSION_CONFLICT', 'NOT_FOUND'].includes(err.code)) await refresh()
    } finally {
      saving.value = false
    }
    await focusError()
  }

  return { draft, id, items, categories, latest, missing, comparing, loading, saving, failure, message,
    errors, stale, reset, save, refresh }
}
