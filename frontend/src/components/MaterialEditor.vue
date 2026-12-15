<script setup lang="ts">
import { computed } from 'vue'
import { sourceLabel, type Material } from '../api/recipes'
import { compare, type MaterialDraft } from '../composables/materialDraft'

const d = defineModel<MaterialDraft>({ required: true })
const props = defineProps<{
  latest?: Material; pending: boolean; checked: boolean; missing: boolean
  errors: Record<string, string>; failure: string
}>()
defineEmits<{ save: []; cancel: []; refresh: []; restart: [] }>()
const stale = computed(() => props.latest && props.latest.itemVersion !== d.value.original.itemVersion)
const editing = computed(() => d.value.kind === 'name' || d.value.kind === 'source')
const blocked = computed(() => props.pending || !props.latest || stale.value || d.value.status !== 'editing')
const currentRow = computed(() => props.latest?.sources.find(s => s.sourceId === d.value.sourceId))
</script>

<template>
  <form class="editor sheet mb-4 space-y-3" autocomplete="off" novalidate @submit.prevent="$emit('save')" @keydown.esc="$emit('cancel')">
    <h2>{{ d.original.name }}の{{ editing ? '編集' : '削除結果' }}</h2>
    <p v-if="failure" class="problem" role="alert">{{ failure }}</p>
    <p v-if="missing" class="notice" role="alert">この素材は削除されています。</p>
    <p v-else-if="!pending && d.status === 'uncertain'" class="notice" role="alert">
      保存結果を確認できません。自動で再送しません。
      <button type="button" class="btn" @click="$emit('refresh')">保存状況を確認</button>
    </p>
    <p v-else-if="stale || d.status === 'conflict'" class="notice" role="alert">別の端末で変更されました。最新の内容を確認してください。</p>
    <aside v-if="latest && !pending && (checked || stale || d.status === 'conflict')" class="space-y-2 border-l-4 border-pine/40 pl-3">
      <h3>最新の内容</h3>
      <p>{{ latest.name }} · {{ latest.usedByCount }} 件で使用</p>
      <p v-for="s in latest.sources" :key="s.sourceId" class="whitespace-pre-wrap">
        <strong v-if="s.sourceId === d.sourceId">対象の入手先　</strong>{{ sourceLabel(s) }}
      </p>
      <p>{{ compare(d, latest) }}</p>
      <button v-if="editing && (!d.sourceId || currentRow)" type="button" class="btn" @click="$emit('restart')">入力を破棄して最新の内容から編集</button>
    </aside>
    <fieldset v-if="editing" :disabled="!!blocked" class="grid min-w-0 gap-3">
      <legend v-if="blocked" class="mb-2 font-bold">入力中</legend>
      <p class="notice">この素材を使うすべてのレシピに反映されます。<template v-if="d.kind === 'name'">兼用する完成品の名前も変わります。</template></p>
      <label v-if="d.kind === 'name'">素材名
        <input v-model="d.name" :aria-invalid="!!errors.name" required />
        <small v-if="errors.name">{{ errors.name }}</small>
      </label>
      <template v-else>
        <label>フィールド名
          <input v-model="d.fieldName" :aria-invalid="!!errors.fieldName" />
          <small v-if="errors.fieldName">{{ errors.fieldName }}</small>
        </label>
        <label>エリア番号
          <input v-model="d.areaNo" inputmode="numeric" placeholder="0〜65535" :aria-invalid="!!errors.areaNo" />
          <small v-if="errors.areaNo">{{ errors.areaNo }}</small>
        </label>
        <label>入手方法・メモ
          <textarea v-model="d.note" rows="3" :aria-invalid="!!errors.note" />
          <small v-if="errors.note">{{ errors.note }}</small>
        </label>
      </template>
    </fieldset>
    <div class="flex flex-wrap justify-end gap-2">
      <button type="button" class="btn" :disabled="pending" @click="$emit('cancel')">{{ editing ? 'キャンセル' : '閉じる' }}</button>
      <button v-if="editing" type="submit" class="btn solid" :disabled="!!blocked">
        {{ pending ? '保存中…' : d.kind === 'name' ? '名前を保存' : '入手先を保存' }}
      </button>
    </div>
  </form>
</template>
