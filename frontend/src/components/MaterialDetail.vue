<script setup lang="ts">
import { ref, useTemplateRef } from 'vue'
import { numberLabel, sourceLabel, type Material, type Source } from '../api/recipes'
import ItemIcon from './ItemIcon.vue'

defineProps<{ item: Material; pending: boolean; failure: string }>()
defineEmits<{
  open: [id: number]
  edit: [kind: 'name' | 'source', source?: Source]
  remove: [source?: Source]
}>()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const deleting = ref<Source>()
function ask(source?: Source) {
  deleting.value = source
  dialog.value?.showModal()
}
</script>

<template>
  <article class="sheet detail">
    <div class="flex flex-wrap items-center gap-3">
      <ItemIcon :name="item.name" class="size-14" />
      <h2 tabindex="-1" class="min-w-0 grow">{{ item.name }}</h2>
      <button id="rename" class="btn" @click="$emit('edit', 'name')">名前を編集</button>
    </div>
    <h3 class="rule">作り方</h3>
    <p v-if="!item.recipes.length" class="text-muted">作り方は登録されていません。</p>
    <div v-else class="grid gap-2">
      <button v-for="r in item.recipes" :id="'method-' + r.recipeId" :key="r.recipeId"
        class="btn flex-wrap justify-start text-left" @click="$emit('open', r.recipeId)">
        <span v-if="item.recipes.length === 1">作り方を開く</span>
        <span v-else>
          No. {{ numberLabel(r.recipeId) }}　{{ r.ingredients.map(i => i.name + ' × ' + i.quantity).join('、') }}
        </span>
        <span class="ml-auto" aria-hidden="true">›</span>
      </button>
    </div>
    <div class="rule flex items-center justify-between gap-2">
      <h3>入手先</h3>
      <button id="add-source" class="btn" @click="$emit('edit', 'source')">入手先を追加</button>
    </div>
    <p v-if="!item.sources.length" class="text-muted">入手先未登録</p>
    <ul class="grid gap-3">
      <li v-for="(s, index) in item.sources" :key="s.sourceId" class="rounded-xl border border-pine/15 p-3">
        <p class="whitespace-pre-wrap">{{ sourceLabel(s) }}</p>
        <div class="mt-2 flex justify-end gap-2">
          <button :id="'edit-' + s.sourceId" :aria-label="'入手先' + (index + 1) + 'を編集'" class="btn" @click="$emit('edit', 'source', s)">編集</button>
          <button :aria-label="'入手先' + (index + 1) + 'を削除'" class="btn border-danger text-danger" @click="ask(s)">削除</button>
        </div>
      </li>
    </ul>
    <div class="rule space-y-3">
      <p v-if="item.usedByCount">{{ item.usedByCount }} 件の作り方で使用中のため削除できません。</p>
      <p v-else>この素材はどの作り方にも使われていません。</p>
      <button class="btn border-danger text-danger" :disabled="!!item.usedByCount" @click="ask()">素材を削除</button>
    </div>
    <dialog ref="dialog" class="sheet fixed inset-0 m-auto max-h-[90dvh] w-[min(29rem,92vw)] space-y-4 text-ink backdrop:bg-ink/55"
      aria-labelledby="delete-title" @cancel="pending && $event.preventDefault()">
      <h2 id="delete-title">「{{ item.name }}」{{ deleting ? 'の入手先' : '' }}を削除しますか？</h2>
      <p v-if="deleting" class="notice whitespace-pre-wrap">{{ sourceLabel(deleting) }} の1件だけを削除します。</p>
      <p v-else class="notice">素材登録とすべての入手先が消えます。兼用する完成品と作り方は残ります。</p>
      <p v-if="failure" role="alert" class="problem">{{ failure }}</p>
      <div class="flex flex-wrap justify-end gap-2">
        <button autofocus class="btn" :disabled="pending" @click="dialog?.close()">キャンセル</button>
        <button class="btn remove" :disabled="pending" @click="$emit('remove', deleting)">{{ pending ? '削除中…' : '削除する' }}</button>
      </div>
    </dialog>
  </article>
</template>
