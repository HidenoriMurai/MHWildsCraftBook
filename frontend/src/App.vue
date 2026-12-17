<script setup lang="ts">
import { computed, inject, nextTick, provide, ref, watch } from 'vue'
import { RouterView, routerKey } from 'vue-router'
import { bookKey, createBook } from './composables/book'
import { useSession } from './composables/useSession'
import LoginView from './views/LoginView.vue'

const router = inject(routerKey, null)
// 再照会でログイン画面を作り直す間も、入力中のIDだけはこのタブに残す。
const loginId = ref('')
const { phase, message, check, login, logout, expire } = useSession(() => {
  loginId.value = ''
  book.clear()
  void router?.replace('/')
})
const book = createBook(expire)
provide(bookKey, book)
const current = computed(() => router?.currentRoute.value.path ?? '/')
const home = computed(() => current.value.startsWith('/materials') ? '/materials' : '/')
const form = computed(() => /\/(new|edit)$/.test(current.value))
async function navigate(path: string, focus = false) {
  await router?.push(path)
  if (current.value !== path) return
  book.state.trail = []
  book.state.notice = ''
  if (focus) {
    await nextTick()
    document.getElementById('book-search')?.focus()
  }
}
watch(phase, (value, previous) => {
  if (value !== 'active') book.api.invalidate()
  if (value === 'active' || (previous === 'signing-in' && value === 'checking')) loginId.value = ''
}, { flush: 'sync' })
</script>

<template>
  <div v-if="phase === 'active'" class="flex min-h-dvh flex-col">
    <header class="bg-pine text-white">
      <div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2 lg:px-12">
        <span class="flex items-center gap-2 font-serif text-xl font-bold">
          <img class="rounded-full bg-paper p-1" src="./assets/crest.svg" alt="" width="36" height="36" />
          <span class="hidden sm:inline">MHWildsCraftBook</span><span class="sm:hidden">調合図鑑</span>
        </span>
        <nav v-if="router" aria-label="図鑑" class="book-nav" :class="{ editing: form }">
          <button :aria-current="home === '/' ? 'page' : undefined" @click="navigate('/')">レシピ</button>
          <button :aria-current="home === '/materials' ? 'page' : undefined" @click="navigate('/materials')">素材</button>
          <button class="lg:hidden" @click="navigate(home, true)">検索</button>
        </nav>
        <button type="button" class="min-h-11 rounded-lg px-3 font-semibold text-white hover:bg-white/10 focus-visible:outline-white" @click="logout">
          ログアウト
        </button>
      </div>
    </header>
    <RouterView />
  </div>

  <main v-else class="cover-page min-h-dvh lg:grid lg:grid-cols-2">
    <div class="cover text-center text-pine lg:border-r lg:border-[#d6dbce]">
      <img src="./assets/crest.svg" alt="" width="74" height="74" class="mx-auto lg:w-[103px]" />
      <h1 class="mt-2 leading-tight font-bold lg:mt-5">MHWildsCraftBook</h1>
      <p class="mt-2 flex items-center justify-center gap-5 font-serif text-[19px] font-bold lg:mt-5 lg:text-[26px]">
        調合図鑑
      </p>
    </div>

    <div class="flex justify-center px-4 lg:items-center lg:px-9 lg:py-12">
      <section
        class="w-full max-w-[472px] rounded-2xl border border-[#d6dbce] bg-[#fffdf7] px-6 py-7 shadow-[0_6px_0_#14261a0f] lg:px-10 lg:py-12"
        aria-labelledby="session-title"
      >
        <p v-if="book.state.draft || book.state.materialDraft" class="notice mb-4" role="status">このタブで再ログインすると入力を復元できます。再読み込みやタブを閉じると入力は消えます。</p>
        <LoginView
          v-if="phase === 'anonymous' || phase === 'signing-in'"
          v-model:login-id="loginId"
          :pending="phase === 'signing-in'"
          :message="message"
          @login="login"
        />
        <template v-else>
          <h2 id="session-title" class="font-serif text-[22px] font-bold lg:text-[26px]">
            {{ phase === 'signing-out' || phase === 'retry-logout' ? 'ログアウト' : 'ログイン状態の確認' }}
          </h2>
          <p role="status" class="mt-5 wrap-anywhere text-muted">
            {{ message || (phase === 'signing-out' ? 'ログアウトしています…' : '確認しています…') }}
          </p>
          <button v-if="phase === 'retry-check'" class="primary mt-6" @click="check()">もう一度確認する</button>
          <button v-if="phase === 'retry-logout'" class="primary mt-6" @click="logout">ログアウトする</button>
        </template>
      </section>
    </div>
  </main>
</template>

<style scoped>
.cover-page {
  background: url('./assets/landscape.svg') center bottom / min(100%, 640px) auto no-repeat;
  padding-bottom: clamp(108px, 39vw, 230px);
}

.cover {
  padding: clamp(28px, 6dvh, 56px) 0 40px;
}

h1 {
  font-family: Georgia, 'Times New Roman', serif;
  font-size: clamp(23px, 8vw, 31px);
}

.cover p::before,
.cover p::after {
  content: '';
  width: clamp(48px, 6vw, 76px);
  height: 8px;
  background: #b99254;
  clip-path: polygon(0 50%, 4px 0, 8px 43%, 100% 43%, 100% 57%, 8px 57%, 4px 100%);
}

.cover p::after {
  transform: scaleX(-1);
}

@media (min-width: 64rem) {
  .cover-page {
    padding-bottom: 0;
    background: none;
  }

  .cover {
    position: relative;
    min-height: 650px;
    padding: 0 16px max(325px, 50dvh);
    display: flex;
    flex-direction: column;
    justify-content: center;
  }

  .cover::after {
    content: '';
    position: absolute;
    inset: 50% 0 0;
    background: url('./assets/landscape.svg') center top / cover no-repeat;
  }

  h1 {
    font-size: clamp(36px, 3.6vw, 46px);
  }
}
</style>
