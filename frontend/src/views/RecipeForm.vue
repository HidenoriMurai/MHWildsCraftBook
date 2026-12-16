<script setup lang="ts">
import { detailPath, numberLabel } from '../api/recipes'
import { emptyLine } from '../composables/recipeDraft'
import { useRecipeForm } from '../composables/useRecipeForm'
import ItemChoice from '../components/ItemChoice.vue'
import ProductFields from '../components/ProductFields.vue'

const { draft, id, items, categories, latest, missing, comparing, loading, saving, failure, message,
  errors, stale, reset, save, refresh } = useRecipeForm()
const lineKey = (index: number) => 'ingredients[' + index + ']'
</script>

<template>
  <main class="book">
    <div class="mb-5 flex flex-wrap items-center justify-between gap-2">
      <h1>{{ id === undefined ? 'レシピ登録' : 'レシピ編集' }}</h1>
      <span class="font-bold text-muted">{{ id === undefined ? '登録時に自動採番' : 'No. ' + numberLabel(id) }}</span>
    </div>
    <p v-if="loading" role="status" class="mb-4">最新の内容を読み込んでいます…</p>
    <p v-if="failure" role="alert" class="notice mb-4">{{ failure }} <button class="btn" @click="refresh">再読み込み</button></p>
    <p v-if="missing" role="alert" class="notice mb-4">この作り方は削除されました。</p>
    <RouterLink v-if="!draft && !loading" class="btn" to="/">一覧へ戻る</RouterLink>
    <form v-if="draft" class="editor" autocomplete="off" novalidate @submit.prevent="save">
      <aside v-if="comparing && !loading && !failure" class="sheet mb-5 space-y-3">
        <h2>最新の内容</h2>
        <p v-if="stale" role="alert" class="notice">編集開始時から内容が変わりました。入力中の内容を確認し、最新の内容から編集し直してください。</p>
        <template v-if="latest.length">
          <div v-for="r in latest" :key="r.recipeId" class="space-y-2 border-l-4 border-pine/40 pl-3">
            <strong>No. {{ numberLabel(r.recipeId) }}　{{ r.product.name }} × {{ r.outputQuantity }}　{{ categories.find(c => c.categoryId === r.product.categoryId)?.name }}</strong>
            <p class="whitespace-pre-wrap">効果・説明　{{ r.product.description || 'なし' }}</p>
            <p>必要素材　{{ r.ingredients.map(i => i.name + ' × ' + i.quantity).join('、') }}</p>
            <p class="whitespace-pre-wrap">自分用メモ　{{ r.memo || 'なし' }}</p>
            <p>マイリスト　{{ r.favorite ? '★ 登録済み' : '☆ 未登録' }}</p>
            <button v-if="id && !draft.uncertain" type="button" class="btn" :disabled="saving" @click="reset(r)">入力を破棄して最新の内容から編集</button>
            <RouterLink v-if="!id" class="btn" :to="detailPath(r.recipeId)">詳細を開く</RouterLink>
          </div>
        </template>
        <p v-else-if="draft.uncertain">同じ名前の完成品はまだ見つかりません。時間をおいて再確認できます。</p>
        <p v-else-if="!missing">最新のアイテム候補を取得しました。名前と配合を確認してください。</p>
        <button v-if="draft.uncertain" type="button" class="btn" @click="draft.uncertain = false">確認を終えて入力に戻る</button>
        <h3>入力中</h3>
      </aside>
      <fieldset :disabled="saving || loading || draft.uncertain" class="grid min-w-0 items-start gap-5 lg:grid-cols-2">
        <ProductFields :draft="draft" :items="items" :categories="categories" :errors="errors" />
        <section class="sheet">
          <h2 class="mb-4">この作り方</h2>
          <label>完成個数 <small>必須</small>
            <input v-model="draft.output" inputmode="numeric" required :aria-invalid="!!errors.outputQuantity" />
          </label>
          <p v-if="errors.outputQuantity" class="problem">{{ errors.outputQuantity }}</p>
          <h3 class="rule">必要素材</h3>
          <p v-if="errors.ingredients" class="problem" tabindex="-1">{{ errors.ingredients }}</p>
          <p v-if="!items.length" class="mb-3 text-muted">素材名を入力し、「この名前で追加」を選んでください。</p>
          <div v-for="(line, i) in draft.lines" :key="i" class="mb-3 grid grid-cols-[minmax(0,1fr)_5.5rem_auto] items-start gap-2">
            <ItemChoice :value="line" :items="items" :label="'素材名 ' + (i + 1)" material :error="errors[lineKey(i)]"
              @change="(name, picked, added) => { Object.assign(line, { name, picked, added }); delete errors[lineKey(i)] }" />
            <div>
              <label>個数 <small>必須</small>
                <input v-model="line.quantity" inputmode="numeric" :aria-label="'必要個数 ' + (i + 1)" required
                  :aria-invalid="!!errors[lineKey(i) + '.quantity']" />
              </label>
              <p v-if="errors[lineKey(i) + '.quantity']" class="problem">{{ errors[lineKey(i) + '.quantity'] }}</p>
            </div>
            <button type="button" class="btn mt-7 px-0 text-xl" :aria-label="'素材 ' + (i + 1) + ' を外す'"
              @click="draft.lines.splice(i, 1); errors = {}">×</button>
          </div>
          <button type="button" class="btn" @click="draft.lines.push(emptyLine())">＋ 素材を追加</button>
          <p v-if="draft.lines.some(line => line.added)" class="notice mt-3">新規素材はレシピと一緒に保存されます。</p>
          <label class="mt-5 block">自分用メモ
            <textarea v-model="draft.memo" rows="3" :aria-invalid="!!errors.memo" />
          </label>
          <p v-if="errors.memo" class="problem">{{ errors.memo }}</p>
        </section>
      </fieldset>
      <footer class="sticky bottom-0 mt-5 border-t border-pine/20 bg-paper py-3">
        <p v-if="message && !draft.uncertain" role="status" class="notice mb-3">{{ message }}</p>
        <p v-if="draft.uncertain && !saving" class="notice mb-3" role="alert">保存結果を確認できません。処理中の可能性があります。自動では再送しません。</p>
        <div class="flex flex-wrap justify-end gap-3">
          <RouterLink v-if="!saving" :to="id && !missing ? detailPath(id) : '/'" replace class="btn">{{ missing ? '一覧へ戻る' : 'キャンセル' }}</RouterLink>
          <button v-if="draft.uncertain && !saving" type="button" class="btn solid" :disabled="loading" @click="refresh">保存状況を確認</button>
          <button v-else type="submit" class="btn solid" :disabled="loading || saving || stale || missing || !!failure">
            {{ saving ? '保存中…' : id ? '変更を保存' : draft.target.picked?.categoryId ? '別の作り方を追加' : '登録する' }}
          </button>
        </div>
      </footer>
    </form>
  </main>
</template>
