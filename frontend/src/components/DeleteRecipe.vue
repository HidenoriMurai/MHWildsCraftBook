<script setup lang="ts">
import { ref, useTemplateRef } from 'vue'
import { numberLabel, type Detail } from '../api/recipes'

defineProps<{ recipe: Detail; pending: boolean; failure: string; refresh: boolean }>()
const emit = defineEmits<{ confirm: []; reload: []; dismiss: [] }>()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const trigger = useTemplateRef<HTMLButtonElement>('trigger')
const visible = ref(false)
function ask() {
  if (visible.value) return
  visible.value = true
  dialog.value?.showModal()
}
function close() {
  visible.value = false
  trigger.value?.focus()
  emit('dismiss')
}
</script>

<template>
  <button ref="trigger" type="button" class="btn delete-recipe border-danger text-danger" :disabled="pending" @click="ask">
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3M10 10v7m4-7v7" />
    </svg>
    レシピを削除
  </button>
  <dialog ref="dialog" class="sheet fixed inset-0 m-auto max-h-[90dvh] w-[min(29rem,92vw)] space-y-4 text-ink backdrop:bg-ink/55"
    aria-labelledby="confirm-title" aria-describedby="lost kept" @cancel="pending && $event.preventDefault()" @close="close">
    <h2 id="confirm-title">No. {{ numberLabel(recipe.recipeId) }}「{{ recipe.product.name }}」を削除しますか？</h2>
    <p id="lost" class="notice">
      この作り方、メモ、星が消えます。
      <template v-if="recipe.product.recipeCount === 1">最後の作り方のため、完成品のカテゴリと効果・説明も消えます。</template>
    </p>
    <p id="kept">ほかの作り方と必要素材の登録・入手先は残ります。
      <template v-if="recipe.product.isMaterial">「{{ recipe.product.name }}」は素材として残ります。</template>
    </p>
    <p v-if="failure" role="alert" class="problem">{{ failure }}</p>
    <div class="flex flex-wrap justify-end gap-2">
      <button type="button" autofocus class="btn" :disabled="pending" @click="dialog?.close()">キャンセル</button>
      <button v-if="refresh" class="btn" @click="$emit('reload')">最新の状態を確認</button>
      <button v-else class="btn remove" :disabled="pending" @click="$emit('confirm')">{{ pending ? '削除中…' : '削除する' }}</button>
    </div>
  </dialog>
</template>
