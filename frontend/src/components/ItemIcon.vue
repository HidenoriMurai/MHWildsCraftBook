<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ name: string; category?: number | null }>()
const icons = new Map(Object.entries({
  回復薬: 'potion', 回復薬グレート: 'great', 解毒薬: 'antidote', 漢方薬: 'medicine',
  増強剤: 'catalyst', ハチミツ: 'honey', げどく草: 'antidote-herb', 薬草: 'herb',
  クモの巣: 'web', ネット: 'web', 怪力の種: 'seed', 忍耐の種: 'seed',
  アオキノコ: 'mushroom', ドキドキノコ: 'mushroom',
}))
const image = computed(() => icons.get(props.name) ?? ['herb','potion','boost','trap','catalyst','orb'][props.category ?? 0])
</script>

<template>
  <img :src="'/' + image + '.svg'" width="44" height="44" alt="" class="shrink-0" />
</template>
