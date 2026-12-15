<script setup lang="ts">
import { nextTick, onUnmounted, ref, watch } from 'vue'
import { reason, type MaterialRow } from '../api/recipes'
import { useBook } from '../composables/book'

const { state, api } = useBook()
const text = ref('')
const matches = ref<MaterialRow[]>([])
const active = ref(-1)
const open = ref(false)
const loading = ref(false)
const error = ref('')
let order = 0
async function search() {
  const token = ++order
  active.value = -1
  matches.value = []
  open.value = loading.value = true
  error.value = ''
  try {
    const result = await api.materials(text.value)
    if (token === order) matches.value = result.items
  } catch (e) {
    if (token === order) error.value = reason(e)
  } finally {
    if (token === order) loading.value = false
  }
}
function close() {
  order++
  open.value = false
  active.value = -1
}
function choose(item?: MaterialRow) {
  close()
  state.materialName = item?.name ?? ''
  state.filters.materialId = item?.itemId
  text.value = ''
  void nextTick(() => document.getElementById(item ? 'remove-material' : 'material-choice')?.focus())
}
function key(e: KeyboardEvent) {
  if (e.isComposing) return
  if (e.key === 'Escape') return close()
  if (e.key === 'Enter') {
    // The selected chip receives focus before the native Enter click.
    e.preventDefault()
    if (open.value && active.value >= 0) choose(matches.value[active.value])
    return
  }
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
  e.preventDefault()
  if (!open.value) void search()
  const n = matches.value.length
  if (!n) return
  active.value = e.key === 'ArrowDown' ? (active.value + 1) % n : active.value <= 0 ? n - 1 : active.value - 1
  document.getElementById('option-' + active.value)?.scrollIntoView({ block: 'nearest' })
}
watch(text, () => {
  if (!state.filters.materialId && (document.activeElement?.id === 'material-choice' || open.value)) void search()
})
onUnmounted(close)
</script>

<template>
  <div class="relative min-w-0">
    <button v-if="state.filters.materialId" id="remove-material" class="btn mt-1 w-full justify-between text-left"
      :aria-label="state.materialName + 'の素材条件を解除'" @click="choose()">
      {{ state.materialName }} <span aria-hidden="true">×</span>
    </button>
    <template v-else>
      <input id="material-choice" v-model="text" role="combobox" autocomplete="off" aria-label="素材で絞り込み"
        placeholder="素材で絞り込み" aria-autocomplete="list" aria-controls="material-options"
        :aria-expanded="open && !!matches.length" :aria-activedescendant="active >= 0 ? 'option-' + active : undefined"
        @keydown="key" @focus="search" @compositionstart="close" @click="!open && search()" @blur="close" />
      <span class="pointer-events-none absolute top-4 right-3 text-pine" aria-hidden="true">▾</span>
      <ul v-show="open && matches.length" id="material-options" role="listbox" aria-label="素材の候補"
        class="absolute z-20 max-h-52 w-full overflow-auto rounded-lg border border-pine/30 bg-white shadow-md" @mousedown.prevent>
        <li v-for="(item, i) in matches" :id="'option-' + i" :key="item.itemId" role="option"
          :aria-selected="active === i" @click="choose(item)">{{ item.name }}</li>
      </ul>
      <p v-if="open && !loading && !matches.length" role="status" class="mt-1 text-sm">{{ error || '該当する素材はありません' }}</p>
    </template>
  </div>
</template>
