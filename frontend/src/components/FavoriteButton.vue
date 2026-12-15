<script setup lang="ts">
import { numberLabel, type Favorite } from '../api/recipes'

defineProps<{ value: Favorite; name: string; pending: boolean }>()
</script>

<template>
  <button type="button" class="star size-11 shrink-0 rounded-full hover:bg-[#f5e9cd] disabled:opacity-60"
    :aria-label="'No. ' + numberLabel(value.recipeId) + ' ' + name + (value.favorite ? 'のお気に入りを解除' : 'をお気に入りに登録')"
    :aria-pressed="!!value.favorite" :disabled="pending">{{ value.favorite ? '★' : '☆' }}</button>
</template>
