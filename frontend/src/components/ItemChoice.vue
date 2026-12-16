<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import type { Item } from '../api/recipes'
import { sameVersion, type Selection } from '../composables/recipeDraft'

const props = defineProps<{ label: string; items: Item[]; value: Selection; material?: boolean; error?: string }>()
const emit = defineEmits<{ change: [name: string, picked?: Item, added?: boolean] }>()
const id = useId()
const open = ref(false)
const active = ref(-1)
const current = computed(() => props.value.picked && props.items.find(i => i.itemId === props.value.picked?.itemId))
const matches = computed(() => props.items.filter(i => i.name.includes(props.value.name.trim())))
const canAdd = computed(() => props.material && props.value.name.trim() && !props.value.added &&
  !matches.value.some(i => i.name === props.value.name.trim()))
const options = computed(() => matches.value.length + (canAdd.value ? 1 : 0))
function type(event: Event) {
  const name = (event.target as HTMLInputElement).value
  const exact = props.items.find(i => i.name === name.trim())
  emit('change', name, exact)
  active.value = -1
  open.value = true
}
function move(step: number) {
  open.value = true
  if (!options.value) return
  active.value = active.value < 0 && step < 0 ? options.value - 1 : (active.value + step + options.value) % options.value
  document.getElementById(id + '-' + active.value)?.scrollIntoView({ block: 'nearest' })
}
function pick(index: number) {
  const item = matches.value[index]
  if (item) emit('change', item.name, item)
  else if (canAdd.value) emit('change', props.value.name.trim(), undefined, true)
  open.value = false
  active.value = -1
}
function enter(e: KeyboardEvent) {
  if (e.isComposing) return
  e.preventDefault()
  if (open.value && active.value >= 0) pick(active.value)
  else open.value = false
}
</script>

<template>
  <div class="min-w-0">
    <label :for="id" class="font-bold">{{ label }} <small>必須</small></label>
    <div class="relative">
      <input :id="id" role="combobox" autocomplete="off" aria-autocomplete="list" :aria-controls="id + '-list'"
        :aria-expanded="!!(open && options)" :aria-invalid="!!error" :aria-describedby="error ? id + '-error' : undefined"
        :aria-activedescendant="open && active >= 0 ? id + '-' + active : undefined"
        :value="value.name" placeholder="名前で候補を探す" required
        @input="type" @focus="open = true" @click="open = true" @blur="open = false; active = -1"
        @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.esc="open = false" @keydown.enter="enter" />
      <span class="pointer-events-none absolute top-4 right-3 text-pine" aria-hidden="true">▾</span>
      <ul v-show="open && options" :id="id + '-list'" role="listbox" :aria-label="label + 'の候補'"
        class="absolute z-20 max-h-52 w-full overflow-auto rounded-lg border border-pine/30 bg-white shadow-md"
        @mousedown.prevent>
        <li v-for="(item, i) in matches" :id="id + '-' + i" :key="item.itemId" role="option"
          :aria-selected="i === active" @click="pick(i)">{{ item.name }}</li>
        <li v-if="canAdd" :id="id + '-' + matches.length" role="option" :aria-selected="active === matches.length"
          class="font-bold text-pine" @click="pick(matches.length)">＋ この名前で追加</li>
      </ul>
    </div>
    <p v-if="value.added" class="badge mt-1">新規</p>
    <div v-if="value.picked && !sameVersion(value.picked, current)" class="notice mt-2" role="status">
      <template v-if="current">
        <p v-if="value.picked.name !== current.name">選択時「{{ value.picked.name }}」　現在「{{ current.name }}」</p>
        <p v-else>「{{ current.name }}」の情報が更新されました。</p>
        <button type="button" class="btn mt-2" :aria-label="label + ' で「' + current.name + '」を選び直す'"
          @click="emit('change', current.name, current)">選び直す</button>
      </template>
      <p v-else>「{{ value.picked.name }}」は候補にありません。選び直してください。</p>
    </div>
    <p v-if="error" :id="id + '-error'" class="problem">{{ error }}</p>
  </div>
</template>
