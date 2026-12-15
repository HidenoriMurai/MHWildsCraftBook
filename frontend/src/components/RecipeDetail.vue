<script setup lang="ts">
import { detailPath, numberLabel, sourceLabel, type Detail } from '../api/recipes'
import ItemIcon from './ItemIcon.vue'

defineProps<{ recipe: Detail; category: string }>()
defineEmits<{ material: [id: number] }>()
</script>

<template>
  <article class="sheet detail">
    <div class="flex items-center gap-4">
      <ItemIcon :name="recipe.product.name" :category="recipe.product.categoryId" class="size-16 lg:size-20" />
      <div class="min-w-0 grow">
        <div class="flex flex-wrap items-center gap-3">
          <span class="text-sm font-semibold text-muted">No. {{ numberLabel(recipe.recipeId) }}</span>
          <span class="badge" :data-category="recipe.product.categoryId">{{ category }}</span>
        </div>
        <h2 tabindex="-1" class="mt-1">{{ recipe.product.name }}</h2>
      </div>
      <slot name="favorite" />
    </div>
    <p class="mt-5 font-bold text-pine">完成個数　{{ recipe.outputQuantity }} 個</p>
    <p v-if="recipe.product.description" class="mt-2 whitespace-pre-wrap">{{ recipe.product.description }}</p>
    <h3 class="rule">必要素材と入手先</h3>
    <ul class="grid gap-3">
      <li v-for="item in recipe.ingredients" :key="item.itemId" class="rounded-xl border border-pine/15 p-4">
        <button :id="'ingredient-' + item.itemId" class="flex min-h-11 w-full items-center gap-3 text-left text-pine hover:underline"
          :aria-label="item.name + 'の素材詳細'" @click="$emit('material', item.itemId)">
          <ItemIcon :name="item.name" class="size-10" />
          <span class="min-w-0 grow">
            <strong class="text-lg">{{ item.name }}</strong>
            <span v-if="item.hasRecipes" class="ml-2 inline-block text-xs font-semibold text-pine">作り方あり</span>
          </span>
          <strong class="text-lg tabular-nums text-pine">× {{ item.quantity }}</strong>
          <span aria-hidden="true">›</span>
        </button>
        <p v-if="!item.sources.length" class="mt-2 text-sm text-muted">入手先未登録</p>
        <ul v-else class="mt-3 grid gap-2 text-[15px]">
          <li v-for="s in item.sources" :key="s.sourceId" class="flex items-start gap-2">
            <svg class="mt-1 size-4 shrink-0 text-pine" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path d="M20 10C20 16 12 22 12 22S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0" />
            </svg>
            <span class="whitespace-pre-wrap">{{ sourceLabel(s) }}</span>
          </li>
        </ul>
      </li>
    </ul>
    <h3 class="rule">自分用メモ</h3>
    <p class="whitespace-pre-wrap text-muted">{{ recipe.memo || 'メモはありません' }}</p>
    <div class="mt-7 flex flex-wrap items-center justify-between gap-3">
      <RouterLink :to="detailPath(recipe.recipeId) + '/edit'" class="btn">編集</RouterLink>
      <slot />
    </div>
  </article>
</template>
