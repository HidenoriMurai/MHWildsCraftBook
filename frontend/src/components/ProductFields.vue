<script setup lang="ts">
import { computed } from 'vue'
import type { Category, Item } from '../api/recipes'
import { chooseProduct, choosing, productOf, type Draft, type Errors } from '../composables/recipeDraft'
import ItemChoice from './ItemChoice.vue'

const props = defineProps<{ draft: Draft; items: Item[]; categories: Category[]; errors: Errors }>()
const original = computed(() => props.draft.original?.product)
const product = computed(() => productOf(props.draft))
const fixed = computed(() => !!product.value.picked?.categoryId)
function switchTo(mode: Draft['mode']) {
  const d = props.draft
  d.mode = mode
  if (mode === 'shared' && original.value) d.product.name = original.value.name
}
</script>

<template>
  <section class="sheet space-y-4">
    <h2>完成品</h2>
    <div v-if="original" class="flex flex-wrap gap-2" role="group" aria-label="完成品の変更方法">
      <button type="button" class="btn" :aria-pressed="draft.mode === 'shared'" @click="switchTo('shared')">共有情報</button>
      <button type="button" class="btn" :aria-pressed="draft.mode === 'rename'" @click="switchTo('rename')">改名</button>
      <button type="button" class="btn" :aria-pressed="draft.mode === 'replace'" @click="switchTo('replace')">付け替え</button>
    </div>
    <p v-if="original && draft.mode === 'replace'" class="notice">
      この作り方だけを「{{ original.name }}」から付け替えます。元の共有項目の編集は反映されません。
      <template v-if="original.recipeCount === 1">最後の作り方のため、元のカテゴリと効果・説明は消えます。{{ original.isMaterial ? '素材名と入手先は残ります。' : '' }}</template>
    </p>
    <ItemChoice v-if="choosing(draft)" label="完成品名" :items="items" :value="product" :error="errors.product"
      @change="(name, item) => { chooseProduct(draft, name, item); delete errors.product }" />
    <div v-else>
      <label>完成品名 <small>必須</small>
        <input v-model="product.name" required :readonly="draft.mode !== 'rename'" :aria-invalid="!!errors.product" />
      </label>
      <p v-if="errors.product" class="problem">{{ errors.product }}</p>
      <p v-if="draft.mode === 'rename'" class="notice mt-2">「{{ original?.name }}」の改名は、すべての作り方{{ original?.isMaterial ? 'と素材名' : '' }}に反映されます。</p>
    </div>
    <p v-if="fixed" class="notice">登録済みの完成品です。共有のカテゴリと効果・説明をそのまま使います。</p>
    <p v-else-if="product.picked" class="notice">登録済みの素材に完成品情報を追加します。素材名と入手先は残ります。</p>
    <p v-else-if="original && !choosing(draft)" class="text-sm text-muted">カテゴリと効果・説明の変更は、この完成品の全{{ original.recipeCount }}件の作り方に反映されます。</p>
    <div>
      <label>カテゴリ <small>必須</small>
        <select v-model="product.categoryId" required :disabled="fixed" :aria-invalid="!!errors.categoryId">
          <option :value="null" disabled>選択してください</option>
          <option v-for="c in categories" :key="c.categoryId" :value="c.categoryId">{{ c.name }}</option>
        </select>
      </label>
      <p v-if="errors.categoryId" class="problem">{{ errors.categoryId }}</p>
    </div>
    <div>
      <label>効果・説明
        <textarea v-model="product.description" rows="4" :readonly="fixed" :aria-invalid="!!errors.description" />
      </label>
      <p v-if="errors.description" class="problem">{{ errors.description }}</p>
    </div>
  </section>
</template>
