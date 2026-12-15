<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { ApiError, detailPath, materialPath, numberLabel, reason, type Category, type Favorite } from '../api/recipes'
import { useBook } from '../composables/book'
import { useReading } from '../composables/useReading'
import ItemIcon from '../components/ItemIcon.vue'
import DeleteRecipe from '../components/DeleteRecipe.vue'
import FavoriteButton from '../components/FavoriteButton.vue'
import MaterialPicker from '../components/MaterialPicker.vue'
import RecipeDetail from '../components/RecipeDetail.vue'

const { state, api } = useBook()
const filters = state.filters
const categories = ref<Category[]>([])
const category = (id: number | null) => categories.value.find(v => v.categoryId === id)?.name ?? ''
const deleting = ref(false)
const deleteError = ref('')
const needsRefresh = ref(false)
const starring = ref(false)
const starError = ref('')
const pickerKey = ref(0)
let active = true
onUnmounted(() => { active = false })
// A shared name may have changed while the recipe index was closed.
if (filters.materialId) {
  const id = filters.materialId
  void api.material(id).then(item => {
    if (active && filters.materialId === id) state.materialName = item.name
  }).catch((e: unknown) => {
    if (active && filters.materialId === id && e instanceof ApiError && e.code === 'NOT_FOUND') {
      filters.materialId = undefined
      state.materialName = ''
    }
  })
}
const busy = () => (deleting.value && !!state.checkDeletion) || (starring.value && !!state.checkFavorite)
const { showList, showDetail, requested, caller, rows, detail, loading, listError, detailError, removed, total, favorites,
  remember, open, follow, back, loadDetail, reload, filter, index } = useReading({
  cursor: state, home: '/', path: detailPath, key: row => row.recipeId, busy,
  async list() {
    const [groups, result] = await Promise.all([
      categories.value.length ? categories.value : api.categories(), api.list({ ...filters }),
    ])
    categories.value = groups
    return result
  },
  detail: api.detail, missing: 'この作り方は削除されました。',
})
const target = computed(() => requested.value ?? state.selected)
watch(target, () => {
  deleteError.value = ''
  needsRefresh.value = false
})
const empty = computed(() => {
  if (!total.value) return 'レシピがありません。'
  if (filters.favoritesOnly && !favorites.value) return 'お気に入りがありません。星を押すとマイリストに登録できます。'
  return '条件に合うレシピがありません。'
})
watch(filters, filter)
function clear() {
  pickerKey.value++
  filters.q = ''
  filters.materialId = filters.categoryId = undefined
  state.materialName = ''
}
function ingredient(id: number) {
  if (detail.value) void follow(materialPath(id), 'No. ' + numberLabel(detail.value.recipeId) + ' ' + detail.value.product.name, 'ingredient-' + id)
}

async function toggle(row: Favorite) {
  if (starring.value || state.checkFavorite || deleting.value) return
  starring.value = true
  starError.value = state.notice = ''
  const id = row.recipeId
  const source = document.activeElement
  const fromDetail = source?.matches('article .star')
  let restoreStar = !!source?.matches('.star')
  state.checkFavorite = { id, desired: !row.favorite }
  try {
    const saved = await api.favorite(row)
    if (state.checkFavorite?.id !== id) return
    state.checkFavorite = undefined
    const current = rows.value.find(r => r.recipeId === id)
    if (current) Object.assign(current, saved)
    if (detail.value?.recipeId === id) detail.value = { ...detail.value, ...saved }
    state.notice = 'No. ' + numberLabel(id) + (saved.favorite ? ' をマイリストに登録しました。' : ' のお気に入りを解除しました。')
    remember()
    if (!saved.favorite && filters.favoritesOnly && (target.value === id || !fromDetail)) {
      const position = rows.value.findIndex(r => r.recipeId === id)
      if (position >= 0) {
        state.selected = id
        state.position = position
      }
      restoreStar = false
      index()
    } else {
      await reload()
    }
  } catch (e) {
    if (state.checkFavorite?.id !== id) return
    const code = e instanceof ApiError ? e.code : 'SAVE_OUTCOME_UNKNOWN'
    if (!['VERSION_CONFLICT', 'NOT_FOUND', 'SAVE_OUTCOME_UNKNOWN'].includes(code)) state.checkFavorite = undefined
    starError.value = reason(e)
  } finally {
    starring.value = false
    if (restoreStar) {
      await nextTick()
      const star = fromDetail ? document.querySelector<HTMLElement>('article .star') : source as HTMLElement
      if (active && document.activeElement === document.body) star?.focus({ preventScroll: true })
    }
  }
}

async function checkFavorite() {
  const check = state.checkFavorite
  if (!check || starring.value) return
  starring.value = true
  try {
    const current = await api.detail(check.id)
    if (state.checkFavorite !== check) return
    state.notice = 'No. ' + numberLabel(check.id) + (check.desired ? ' の登録' : ' の解除') + 'をリクエストしました。現在は' +
      (current.favorite ? '★ 登録済み' : '☆ 未登録') + 'です。'
  } catch (e) {
    if (state.checkFavorite !== check) return
    if (!(e instanceof ApiError) || e.code !== 'NOT_FOUND') {
      starError.value = reason(e)
      return
    }
    state.notice = 'この作り方は削除されました。'
  } finally {
    starring.value = false
  }
  state.checkFavorite = undefined
  starError.value = ''
  if (target.value === check.id && filters.favoritesOnly) index()
  else void reload()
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
    index()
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
async function checkDeletion() {
  if (deleting.value) return
  const id = state.checkDeletion
  if (id) {
    deleting.value = true
    try {
      await api.detail(id)
      if (state.checkDeletion !== id) return
      state.notice = 'No. ' + numberLabel(id) + ' は現在も登録されています。'
    } catch (e) {
      if (state.checkDeletion !== id) return
      if (!(e instanceof ApiError) || e.code !== 'NOT_FOUND') {
        deleteError.value = reason(e)
        return
      }
      state.notice = 'No. ' + numberLabel(id) + ' は削除されています。'
    } finally {
      deleting.value = false
    }
    state.checkDeletion = undefined
  }
  needsRefresh.value = false
  deleteError.value = ''
  index()
}
</script>

<template>
  <main class="book">
    <p v-if="state.notice" role="status" class="notice mb-4">{{ state.notice }}</p>
    <p v-if="starError || (state.checkFavorite && !starring)" class="notice mb-4" role="alert">
      {{ starError }}
      <template v-if="state.checkFavorite">
        No. {{ numberLabel(state.checkFavorite.id) }} の{{ state.checkFavorite.desired ? '登録' : '解除' }}結果を確認してください。
        <button class="btn" :disabled="starring" @click="checkFavorite">最新の星を確認</button>
      </template>
    </p>
    <p v-if="state.checkDeletion && !deleting && !needsRefresh" class="notice mb-4" role="alert">
      {{ deleteError || '削除結果を確認してください。' }} <button class="btn" @click="checkDeletion">最新の状態を確認</button>
    </p>
    <div class="reading">
      <section v-show="showList" class="min-w-0">
        <div class="mb-3 flex items-center justify-between gap-2">
          <h1 ref="heading" tabindex="-1">レシピ一覧</h1>
          <RouterLink class="btn solid" to="/recipes/new" @click="remember">
            <span aria-hidden="true" class="text-xl">＋</span><span>登録</span>
          </RouterLink>
        </div>
        <fieldset class="editor mb-2 grid min-w-0 gap-1" :disabled="starring || deleting">
          <div class="mb-1 grid grid-cols-2 gap-1 rounded-xl bg-pine/10 p-1">
            <button class="min-h-11 rounded-lg font-bold" :aria-pressed="!filters.favoritesOnly" @click="filters.favoritesOnly = false">すべて</button>
            <button class="min-h-11 rounded-lg font-bold" :aria-pressed="!!filters.favoritesOnly" @click="filters.favoritesOnly = true">
              ★ マイリスト<span v-if="!loading && !listError" aria-hidden="true" class="ml-1 text-sm tabular-nums">({{ favorites }})</span>
            </button>
          </div>
          <input id="book-search" v-model="filters.q" type="search" aria-label="完成品名で検索" placeholder="完成品名で検索" autocomplete="off" />
          <div class="grid grid-cols-2 gap-2">
            <MaterialPicker :key="pickerKey" />
            <select v-model="filters.categoryId" aria-label="カテゴリ">
              <option :value="undefined">全カテゴリ</option>
              <option v-for="c in categories" :key="c.categoryId" :value="c.categoryId">{{ c.name }}</option>
            </select>
          </div>
          <div class="flex flex-wrap items-center justify-between gap-1 text-sm text-muted">
            <span role="status">{{ loading ? '検索中…' : listError ? '' : rows.length + ' 件' }}</span>
            <button class="min-h-11 px-1 font-bold text-pine underline" @click="clear">条件クリア</button>
            <div><select v-model="filters.sort" aria-label="並べ替え">
              <option value="number">番号順</option><option value="newest">新着順</option>
            </select></div>
          </div>
        </fieldset>
        <p v-if="listError" class="sheet" role="alert">{{ listError }} <button class="btn" @click="reload()">再読み込み</button></p>
        <div v-else-if="!loading && !rows.length" class="sheet" role="status">
          <p>{{ empty }}</p>
          <RouterLink v-if="!total" class="btn mt-3" to="/recipes/new">レシピを登録</RouterLink>
        </div>
        <ol ref="list" class="space-y-2 lg:max-h-[max(15rem,calc(100dvh-26rem))] lg:overflow-y-auto lg:p-1" :aria-busy="loading">
          <li v-for="row in rows" :key="row.recipeId" class="relative">
            <button class="entry" :aria-current="target === row.recipeId" :disabled="starring || loading" @click="open(row)">
              <ItemIcon :name="row.name" :category="row.categoryId" />
              <span class="min-w-0 grow pr-12">
                <span class="flex flex-wrap items-center gap-2 text-sm font-semibold text-muted">
                  No. {{ numberLabel(row.recipeId) }}
                  <span class="badge" :data-category="row.categoryId">{{ category(row.categoryId) }}</span>
                </span>
                <strong class="mt-1 block text-[17px]">{{ row.name }}</strong>
              </span>
            </button>
            <FavoriteButton class="absolute top-1/2 right-2 -translate-y-1/2" :value="row" :name="row.name"
              :pending="starring || !!state.checkFavorite || loading || deleting" @click="toggle(row)" />
          </li>
        </ol>
      </section>
      <section v-if="showDetail" class="min-w-0">
        <button v-if="caller || requested !== undefined" class="btn mb-4" :disabled="starring" @click="back">
          ← {{ caller?.label ?? '一覧' }}へ戻る
        </button>
        <div v-if="detailError" class="sheet" role="alert">
          <p>{{ !removed && state.saved && state.saved === requested ? '保存しました。詳細を読み込めませんでした。' : detailError }}</p>
          <button v-if="target !== undefined && !removed" class="btn mt-3" @click="loadDetail(target)">詳細を再読み込み</button>
          <button v-else class="btn mt-3" @click="index()">一覧を更新</button>
        </div>
        <p v-else-if="!detail && !listError" role="status">詳細を読み込んでいます…</p>
        <RecipeDetail v-else-if="detail" :recipe="detail" :category="category(detail.product.categoryId)" @material="ingredient">
          <template #favorite>
            <FavoriteButton :value="detail" :name="detail.product.name" :pending="starring || !!state.checkFavorite || deleting" @click="toggle(detail)" />
          </template>
          <DeleteRecipe :recipe="detail" :pending="deleting || starring || !!state.checkDeletion && !needsRefresh" :failure="deleteError"
            :refresh="needsRefresh" @confirm="remove" @reload="checkDeletion" />
        </RecipeDetail>
      </section>
    </div>
  </main>
</template>
