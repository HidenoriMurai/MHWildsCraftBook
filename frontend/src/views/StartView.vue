<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { ApiError, detailPath, numberLabel, reason, type Category, type Detail, type Row } from '../api/recipes'
import { useBook } from '../composables/book'
import ItemIcon from '../components/ItemIcon.vue'
import DeleteRecipe from '../components/DeleteRecipe.vue'
import RecipeDetail from '../components/RecipeDetail.vue'

const { state, api } = useBook()
const route = useRoute()
const router = useRouter()
const media = window.matchMedia('(min-width: 1024px)')
const wide = ref(media.matches)
const rows = ref<Row[]>([])
const categories = ref<Category[]>([])
const detail = ref<Detail>()
const listError = ref('')
const detailError = ref('')
const removed = ref(false)
const loading = ref(true)
const list = useTemplateRef<HTMLElement>('list')
const heading = useTemplateRef<HTMLElement>('heading')
const requested = computed(() => route.params.id ? Number(route.params.id) : undefined)
const showList = computed(() => wide.value || requested.value === undefined)
const showDetail = computed(() => requested.value !== undefined || (wide.value && state.selected !== undefined))
const category = (id: number | null) => categories.value.find(v => v.categoryId === id)?.name ?? ''
const deleting = ref(false)
const deleteError = ref('')
const needsRefresh = ref(false)
onBeforeRouteLeave(() => {
  if (deleting.value && state.checkDeletion) return false
  remember()
})
onBeforeRouteUpdate(() => !deleting.value)
let generation = 0
let detailOrder = 0

function remember() {
  if (!showList.value) return
  state.listTop = wide.value ? list.value?.scrollTop ?? 0 : window.scrollY
}
function restore(focus: boolean) {
  if (!showList.value) return
  const target = list.value?.querySelector<HTMLElement>('[aria-current="true"]') ?? heading.value
  if (wide.value && list.value) list.value.scrollTop = state.listTop
  else window.scrollTo(0, state.listTop)
  if (focus) {
    target?.focus({ preventScroll: true })
    target?.scrollIntoView({ block: 'nearest' })
  }
}
function open(row: Row) {
  remember()
  state.notice = ''
  state.selected = row.recipeId
  state.position = rows.value.indexOf(row)
  if (requested.value !== row.recipeId) void router.push(detailPath(row.recipeId))
}
async function loadDetail(id: number) {
  const order = ++detailOrder
  detailError.value = ''
  removed.value = false
  detail.value = undefined
  try {
    const result = await api.detail(id)
    if (order !== detailOrder) return
    detail.value = result
    state.saved = undefined
    if (!wide.value) window.scrollTo(0, 0)
  } catch (error) {
    if (order !== detailOrder) return
    removed.value = error instanceof ApiError && error.code === 'NOT_FOUND'
    detailError.value = removed.value ? 'この作り方は削除されました。' : reason(error)
  }
}

async function remove() {
  const r = detail.value
  if (!r || deleting.value || needsRefresh.value) return
  deleting.value = true
  deleteError.value = ''
  state.checkDeletion = r.recipeId
  try {
    await api.remove(r)
    if (state.checkDeletion !== r.recipeId) return
    state.checkDeletion = undefined
    state.notice = 'No. ' + numberLabel(r.recipeId) + ' を削除しました。'
    deleting.value = false
    if (requested.value === undefined) await reload()
    else await router.replace('/')
  } catch (error) {
    if (state.checkDeletion !== r.recipeId) return
    const code = error instanceof ApiError ? error.code : 'SAVE_OUTCOME_UNKNOWN'
    if (code !== 'SAVE_OUTCOME_UNKNOWN') state.checkDeletion = undefined
    needsRefresh.value = ['NOT_FOUND', 'VERSION_CONFLICT', 'SAVE_OUTCOME_UNKNOWN'].includes(code)
    deleteError.value = code === 'SAVE_OUTCOME_UNKNOWN' ? '削除結果を確認できません。最新の状態を確認してください。' : reason(error)
  } finally {
    deleting.value = false
  }
}

async function reload() {
  const token = ++generation
  deleteError.value = ''
  needsRefresh.value = false
  ++detailOrder
  const id = requested.value
  const focus = id === undefined && state.selected !== undefined
  listError.value = detailError.value = ''
  loading.value = true
  detail.value = undefined
  try {
    const [groups, result] = await Promise.all([api.categories(), api.list()])
    if (token !== generation) return
    categories.value = groups
    rows.value = result.items
    if (state.checkDeletion && !deleting.value) {
      const target = state.checkDeletion
      const exists = result.items.some(r => r.recipeId === target)
      state.notice = 'No. ' + numberLabel(target) + (exists ? ' は現在も一覧にあります。' : ' は削除されています。')
      state.checkDeletion = undefined
      if (target === id && !exists) {
        await router.replace('/')
        return
      }
    }
    const previous = rows.value.findIndex(r => r.recipeId === (id ?? state.selected))
    state.position = previous >= 0 ? previous : Math.max(0, Math.min(state.position, rows.value.length - 1))
    state.selected = rows.value[state.position]?.recipeId
    loading.value = false
    removed.value = id !== undefined && previous < 0
    if (removed.value) {
      detailError.value = 'この作り方は削除されました。'
    } else if (showDetail.value && state.selected) {
      void loadDetail(state.selected)
    }
    await nextTick()
    if (generation === token) restore(focus)
  } catch (error) {
    if (token !== generation) return
    loading.value = false
    listError.value = reason(error)
  }
}
function resize() {
  const viewing = showDetail.value && requested.value === undefined && state.selected
  wide.value = media.matches
  if (!wide.value && viewing) void router.replace(detailPath(viewing))
  else if (wide.value && state.selected && !detail.value && !removed.value && !loading.value) void loadDetail(state.selected)
}
media.addEventListener('change', resize)
watch(requested, reload, { immediate: true })
onUnmounted(() => {
  generation++
  detailOrder++
  media.removeEventListener('change', resize)
})
</script>

<template>
  <main class="book">
    <p v-if="state.notice" role="status" class="notice mb-4">{{ state.notice }}</p>
    <p v-if="listError" class="sheet" role="alert">{{ listError }} <button class="btn" @click="reload">再読み込み</button></p>
    <p v-else-if="loading && !rows.length" role="status">レシピを読み込んでいます…</p>
    <div v-else class="reading">
      <section v-show="showList">
        <div class="mb-4 flex items-center justify-between gap-2">
          <h1 ref="heading" tabindex="-1">レシピ一覧</h1>
          <RouterLink class="btn solid" to="/recipes/new" @click="remember">
            <span aria-hidden="true" class="text-xl">＋</span><span>登録</span>
          </RouterLink>
        </div>
        <div class="mb-3 flex items-center justify-between text-sm text-muted">
          <span role="status">{{ loading ? '読込中…' : '全 ' + rows.length + ' 件' }}</span>
          <span>レシピ番号順</span>
        </div>
        <div v-if="!rows.length" class="sheet">
          <p>レシピがありません。</p>
          <RouterLink class="btn mt-3" to="/recipes/new">レシピを登録</RouterLink>
        </div>
        <ol ref="list" class="space-y-2 lg:max-h-[calc(100dvh-13rem)] lg:overflow-y-auto lg:p-1">
          <li v-for="row in rows" :key="row.recipeId">
            <button class="entry" :aria-current="state.selected === row.recipeId" @click="open(row)">
              <ItemIcon :name="row.name" :category="row.categoryId" />
              <span class="min-w-0 grow">
                <span class="flex flex-wrap items-center gap-2 text-sm font-semibold text-muted">
                  No. {{ numberLabel(row.recipeId) }}
                  <span class="badge" :data-category="row.categoryId">{{ category(row.categoryId) }}</span>
                </span>
                <strong class="mt-1 block text-[17px]">{{ row.name }}</strong>
              </span>
              <span class="star" role="img" :aria-label="row.favorite ? 'お気に入り' : '星なし'">{{ row.favorite ? '★' : '☆' }}</span>
              <span class="text-2xl text-muted lg:hidden" aria-hidden="true">›</span>
            </button>
          </li>
        </ol>
      </section>
      <section v-if="showDetail" class="min-w-0">
        <RouterLink to="/" class="btn mb-4 lg:hidden">← 一覧へ戻る</RouterLink>
        <div v-if="detailError" class="sheet" role="alert">
          <p>{{ !removed && state.saved && state.saved === requested ? '保存しました。詳細を読み込めませんでした。' : detailError }}</p>
          <button v-if="state.selected && !removed" class="btn mt-3" @click="loadDetail(state.selected)">詳細を再読み込み</button>
          <button v-else class="btn mt-3" @click="requested === undefined ? reload() : router.replace('/')">一覧を更新</button>
        </div>
        <p v-else-if="!detail" role="status">詳細を読み込んでいます…</p>
        <RecipeDetail v-else :recipe="detail" :category="category(detail.product.categoryId)">
          <DeleteRecipe :recipe="detail" :pending="deleting" :failure="deleteError" :refresh="needsRefresh"
            @confirm="remove" @reload="reload" />
        </RecipeDetail>
      </section>
    </div>
  </main>
</template>
