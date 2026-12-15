<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ApiError, detailPath, materialPath, reason, sourceLabel, type Source } from '../api/recipes'
import { useBook } from '../composables/book'
import { fields, materialDraft, validate, type MaterialDraft } from '../composables/materialDraft'
import { useReading } from '../composables/useReading'
import ItemIcon from '../components/ItemIcon.vue'
import MaterialDetail from '../components/MaterialDetail.vue'
import MaterialEditor from '../components/MaterialEditor.vue'

const { state, api } = useBook()
const cursor = state.materials
const pending = ref(false)
const checked = ref(false)
const failure = ref('')
const errors = ref<Record<string, string>>({})
const { showList, showDetail, requested, caller, rows, detail, loading, listError, detailError, removed, total,
  remember, open, follow, back, loadDetail, reload, filter, index } = useReading({
  cursor, home: '/materials', path: materialPath, key: row => row.itemId,
  list: () => api.materials(cursor.q), detail: api.material,
  missing: 'この素材は削除されています。', busy: () => pending.value && !!state.materialDraft,
  editing: () => state.materialDraft?.original.itemId,
})
const target = computed(() => requested.value ?? state.materialDraft?.original.itemId ?? cursor.selected)
const editing = computed(() => showDetail.value && state.materialDraft && state.materialDraft.original.itemId === target.value &&
  (!pending.value || ['name', 'source'].includes(state.materialDraft.kind)))
watch(() => cursor.q.trim(), filter)
watch(target, () => { failure.value = '' })
watch(detail, item => {
  if (item && state.filters.materialId === item.itemId) state.materialName = item.name
})

function method(id: number) {
  if (detail.value) void follow(detailPath(id), detail.value.name, 'method-' + id)
}
function edit(kind: 'name' | 'source', source?: Source) {
  if (!detail.value || pending.value) return
  failure.value = ''
  checked.value = false
  errors.value = {}
  state.materialDraft = materialDraft(detail.value, kind, source)
  void nextTick(() => document.querySelector<HTMLInputElement>('form.editor input')?.focus())
}
function restart() {
  const d = state.materialDraft
  if (d && (d.kind === 'name' || d.kind === 'source')) edit(d.kind, detail.value?.sources.find(s => s.sourceId === d.sourceId))
}
function cancel() {
  if (pending.value) return
  const d = state.materialDraft
  state.materialDraft = undefined
  failure.value = ''
  if (removed.value) return index()
  const anchor = d?.kind === 'name' ? 'rename' : d?.sourceId ? 'edit-' + d.sourceId : 'add-source'
  void nextTick(() => (document.getElementById(anchor) ?? document.getElementById('add-source'))?.focus())
}
async function refresh() {
  if (pending.value) return
  checked.value = true
  await reload()
}
function remove(source?: Source) {
  if (!detail.value || pending.value || (!source && detail.value.usedByCount)) return
  state.materialDraft = materialDraft(detail.value, source ? 'deleteSource' : 'delete', source)
  void save()
}
async function save() {
  const d = state.materialDraft
  if (!d || !detail.value || d.status !== 'editing' || pending.value || d.original.itemVersion !== detail.value.itemVersion ||
    d.original.itemId !== detail.value.itemId) return
  failure.value = state.notice = ''
  errors.value = validate(d)
  if (Object.keys(errors.value).length) return focusError()
  remember()
  pending.value = true
  d.status = 'uncertain'
  const item = d.original
  try {
    await write(d)
    if (state.materialDraft !== d) return
    state.materialDraft = undefined
    pending.value = false
    if (d.kind === 'delete') {
      if (state.filters.materialId === item.itemId) {
        state.filters.materialId = undefined
        state.materialName = ''
      }
      state.notice = '「' + item.name + '」の素材登録を削除しました。'
      index()
    } else {
      if (d.kind === 'name' && state.filters.materialId === item.itemId) state.materialName = d.name.trim()
      state.notice = d.kind === 'deleteSource' ? '入手先を削除しました。' : '保存しました。'
      await reload(true)
    }
  } catch (e) {
    if (state.materialDraft !== d) return
    const code = e instanceof ApiError ? e.code : 'SAVE_OUTCOME_UNKNOWN'
    const deletion = d.kind === 'deleteSource' || d.kind === 'delete'
    if (code === 'SESSION_REQUIRED') {
      if (deletion) state.materialDraft = undefined
      else d.status = 'editing'
      return
    }
    failure.value = reason(e)
    if (['VERSION_CONFLICT', 'NOT_FOUND', 'MATERIAL_IN_USE'].includes(code)) {
      d.status = 'conflict'
      pending.value = false
      await refresh()
    } else if (code !== 'SAVE_OUTCOME_UNKNOWN') {
      if (deletion) state.materialDraft = undefined
      else {
        d.status = 'editing'
        if (e instanceof ApiError) {
          for (const err of e.fields) errors.value[err.field] = err.message
          if (code === 'NAME_CONFLICT') errors.value.name = e.message
        }
        void focusError()
      }
    }
  } finally {
    pending.value = false
  }
}
async function focusError() {
  await nextTick()
  document.querySelector<HTMLElement>('form.editor [aria-invalid="true"]')?.focus()
}
async function write(d: MaterialDraft) {
  switch (d.kind) {
    case 'name': return api.rename(d.original, d.name.trim())
    case 'source': return api.saveSource(d.original, fields(d), d.sourceId)
    case 'delete': return api.deleteMaterial(d.original)
    case 'deleteSource': return api.deleteSource(d.original, d.sourceId!)
  }
}
</script>

<template>
  <main class="book">
    <p v-if="state.notice" role="status" class="notice mb-4">{{ state.notice }}</p>
    <div class="reading">
      <section v-show="showList" class="min-w-0">
        <h1 ref="heading" tabindex="-1" class="mb-4">素材一覧</h1>
        <fieldset :disabled="!!editing || pending" class="editor mb-2 min-w-0">
          <input id="book-search" v-model="cursor.q" type="search" placeholder="素材名で検索" aria-label="素材名で検索" autocomplete="off" />
          <div class="flex min-h-11 items-center justify-between text-sm text-muted">
            <span role="status">{{ loading ? '検索中…' : listError ? '' : rows.length + ' 件' }}</span>
            <button v-if="cursor.q" class="min-h-11 px-2 font-bold text-pine underline" @click="cursor.q = ''">条件クリア</button>
          </div>
        </fieldset>
        <p v-if="listError" class="sheet" role="alert">{{ listError }} <button class="btn" @click="reload()">再読み込み</button></p>
        <div v-else-if="!loading && !rows.length" class="sheet" role="status">
          <p v-if="total">条件に合う素材がありません。検索条件を解除してください。</p>
          <template v-else>
            <p>素材はレシピの登録・編集時に追加できます。</p>
            <RouterLink to="/recipes/new" class="btn mt-3">レシピを登録</RouterLink>
          </template>
        </div>
        <ol ref="list" class="space-y-2 lg:max-h-[max(15rem,calc(100dvh-17rem))] lg:overflow-y-auto lg:p-1" :aria-busy="loading">
          <li v-for="row in rows" :key="row.itemId">
            <button class="entry" :aria-current="target === row.itemId" :disabled="!!editing || pending || loading" @click="open(row)">
              <ItemIcon :name="row.name" />
              <span class="min-w-0 grow">
                <strong class="text-[17px]">{{ row.name }}</strong>
                <span v-if="row.hasRecipes" class="badge ml-2" data-category="1">作り方あり</span>
                <span class="mt-1 flex gap-1 text-sm text-muted">
                  <span class="line-clamp-2">{{ row.firstSource ? sourceLabel(row.firstSource) : '入手先未登録' }}</span>
                  <span v-if="row.sourceCount > 1" class="shrink-0">ほか {{ row.sourceCount - 1 }} 件</span>
                </span>
              </span>
              <span class="text-2xl text-muted" aria-hidden="true">›</span>
            </button>
          </li>
        </ol>
      </section>
      <section v-if="showDetail" class="min-w-0">
        <button v-if="caller || requested !== undefined" class="btn mb-4" :disabled="pending" @click="back">
          ← {{ caller?.label ?? '素材一覧' }}へ戻る
        </button>
        <p v-if="detailError && !(editing && removed)" class="sheet mb-3" role="alert">
          {{ detailError }}
          <button v-if="!removed && target !== undefined" class="btn" @click="loadDetail(target)">詳細を再読み込み</button>
          <button v-else class="btn" @click="index()">一覧を更新</button>
        </p>
        <MaterialEditor v-if="editing && state.materialDraft" v-model="state.materialDraft" :latest="detail"
          :checked="checked" :pending="pending" :missing="removed" :failure="failure" :errors="errors"
          @cancel="cancel" @restart="restart" @save="save" @refresh="refresh" />
        <MaterialDetail v-else-if="detail" :item="detail" :pending="pending" :failure="failure"
          @open="method" @edit="edit" @remove="remove" />
        <p v-else-if="!detailError && !listError" role="status">詳細を読み込んでいます…</p>
      </section>
    </div>
  </main>
</template>
