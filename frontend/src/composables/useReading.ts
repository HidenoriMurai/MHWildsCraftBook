import { computed, nextTick, onUnmounted, ref, shallowRef, useTemplateRef, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { ApiError, reason } from '../api/recipes'
import { useBook, type Cursor } from './book'

interface Shelf<Row, Detail> {
  cursor: Cursor
  home: string
  path: (id: number) => string
  key: (row: Row) => number
  list: () => Promise<{ items: Row[]; totalCount: number; favoriteCount?: number }>
  detail: (id: number) => Promise<Detail>
  missing: string
  busy: () => boolean
  editing?: () => number | undefined
}

// Both indices have their own cursor. A nested visit also needs a snapshot of
// the caller, since the same index can occur twice in one chain of recipes.
export function useReading<Row, Detail>(shelf: Shelf<Row, Detail>) {
  const { state } = useBook()
  const { cursor, home } = shelf
  const route = useRoute()
  const router = useRouter()
  const media = window.matchMedia('(min-width: 1024px)')
  const wide = ref(media.matches)
  const rows = shallowRef<Row[]>([])
  const total = ref(0)
  const favorites = ref(0)
  const detail = shallowRef<Detail>()
  const listError = ref('')
  const detailError = ref('')
  const removed = ref(false)
  const loading = ref(true)
  const list = useTemplateRef<HTMLElement>('list')
  const emptyNotice = useTemplateRef<HTMLElement>('emptyNotice')
  const heading = useTemplateRef<HTMLElement>('heading')
  const requested = computed(() => route.params.id === undefined ? undefined : Number(route.params.id))
  const explicitId = computed(() => requested.value ?? shelf.editing?.())
  const showList = computed(() => wide.value || requested.value === undefined)
  const showDetail = computed(() => requested.value !== undefined || (wide.value && cursor.selected !== undefined))
  const caller = computed(() => {
    const last = state.trail.at(-1)
    return last?.child === route.path ? last : undefined
  })
  let order = 0
  let detailOrder = 0

  function remember() {
    if (!showList.value || !list.value) return
    cursor.listTop = wide.value ? list.value.scrollTop : window.scrollY
  }
  function restore(focus: boolean) {
    if (!showList.value || !list.value) return
    const typing = document.activeElement?.closest('fieldset.editor')
    const row = list.value.querySelector<HTMLElement>('[aria-current="true"]')
    if (wide.value) list.value.scrollTop = cursor.listTop
    else if (!typing) window.scrollTo(0, cursor.listTop)
    if (focus && !typing) {
      const target = row ?? emptyNotice.value ?? heading.value
      target?.focus({ preventScroll: true })
      target?.scrollIntoView({ block: 'nearest' })
    }
  }
  function open(row: Row) {
    if (shelf.busy()) return
    remember()
    state.notice = ''
    state.trail = []
    cursor.selected = shelf.key(row)
    cursor.position = rows.value.indexOf(row)
    if (requested.value !== cursor.selected) void router.push(shelf.path(cursor.selected))
  }
  async function follow(child: string, label: string, anchor: string) {
    if (shelf.busy()) return
    remember()
    const { selected, position, listTop } = cursor
    state.notice = ''
    state.trail.push({ parent: route.path, child, label, anchor, top: window.scrollY, selected, position, listTop })
    if (await router.push(child)) state.trail.pop()
  }
  function back() {
    const previous = router.options.history.state.back
    if (caller.value && typeof previous === 'string' && previous !== caller.value.parent) {
      // Saving an edit replaces the form entry with another copy of this detail.
      void router.replace(caller.value.parent)
    } else if (caller.value) router.back()
    else void router.replace(home)
  }
  onBeforeRouteLeave(to => {
    if (shelf.busy()) return false
    remember()
    const step = caller.value
    if (step?.parent === to.path) {
      state.returning = state.trail.pop()
      const parent = to.path.startsWith('/materials') ? state.materials : state
      parent.selected = step.selected
      parent.position = step.position
      parent.listTop = step.listTop
    }
  })
  onBeforeRouteUpdate(() => !shelf.busy())
  async function loadDetail(id: number, focus = false) {
    const token = ++detailOrder
    detailError.value = ''
    removed.value = false
    detail.value = undefined
    try {
      const result = await shelf.detail(id)
      if (token !== detailOrder) return
      detail.value = result
      if (home === '/') state.saved = undefined
      await nextTick()
      if (token !== detailOrder) return
      const step = state.returning
      if (step?.parent === route.path) {
        state.returning = undefined
        window.scrollTo(0, step.top)
        const anchor = document.getElementById(step.anchor) ?? document.querySelector<HTMLElement>('.detail h2')
        anchor?.focus({ preventScroll: true })
      } else if (focus) {
        if (!wide.value) window.scrollTo(0, 0)
        document.querySelector<HTMLElement>('.detail h2')?.focus({ preventScroll: true })
      }
    } catch (error) {
      if (token !== detailOrder) return
      removed.value = error instanceof ApiError && error.code === 'NOT_FOUND'
      detailError.value = removed.value ? shelf.missing : reason(error)
      if (removed.value && caller.value && !shelf.editing?.()) {
        state.notice = shelf.missing + ' 呼び出し元を更新しました。'
        back()
      }
    }
  }
  async function reload(focus = false, id = explicitId.value) {
    const token = ++order
    ++detailOrder
    listError.value = detailError.value = ''
    removed.value = false
    loading.value = true
    detail.value = undefined
    try {
      const { items: result, totalCount, favoriteCount } = await shelf.list()
      if (token !== order) return
      total.value = totalCount ?? result.length
      favorites.value = favoriteCount ?? 0
      rows.value = result
      const previous = result.findIndex(row => shelf.key(row) === (id ?? cursor.selected))
      // A direct detail can be outside the current filter. Only a detail 404 means deletion.
      if (previous >= 0 || id === undefined) {
        cursor.position = previous >= 0 ? previous : Math.max(0, Math.min(cursor.position, result.length - 1))
        cursor.selected = result.length ? shelf.key(result[cursor.position]) : undefined
      }
    } catch (error) {
      if (token !== order) return
      listError.value = reason(error)
      rows.value = []
    }
    loading.value = false
    const target = id ?? (wide.value && !listError.value ? cursor.selected : undefined)
    const reading = target !== undefined ? loadDetail(target, focus && id !== undefined) : undefined
    await nextTick()
    if (order === token) restore(focus && id === undefined && !state.returning)
    await reading
  }

  function index(focus = true) {
    state.trail = []
    if (requested.value !== undefined) void router.replace(home)
    else void reload(focus)
  }
  let filtering = false
  function filter() {
    cursor.listTop = 0
    cursor.position = 0
    state.notice = ''
    filtering = requested.value !== undefined
    index(false)
  }
  function resize() {
    const viewing = showDetail.value && requested.value === undefined && cursor.selected
    wide.value = media.matches
    if (!wide.value && viewing) void router.replace(shelf.path(viewing))
    else if (wide.value) {
      // reload already requests an explicit detail at either width, even outside the list.
      if (explicitId.value === undefined && cursor.selected && !loading.value && !listError.value && !detail.value && !detailError.value) {
        void loadDetail(cursor.selected)
      }
      void nextTick(() => restore(false))
    }
  }
  media.addEventListener('change', resize)
  watch(requested, id => {
    void reload(!filtering && (id !== undefined || cursor.selected !== undefined))
    filtering = false
  }, { immediate: true })
  onUnmounted(() => {
    order++
    detailOrder++
    media.removeEventListener('change', resize)
  })
  return { showList, showDetail, requested, caller, rows, detail, loading, listError, detailError, removed,
    total, favorites, remember, open, follow, back, loadDetail, reload, filter, index }
}
