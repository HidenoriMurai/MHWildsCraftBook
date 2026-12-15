<script setup lang="ts">
import { RouterView } from 'vue-router'
import { useSession } from './composables/useSession'
import LoginView from './views/LoginView.vue'

const { phase, message, check, login, logout } = useSession()
</script>

<template>
  <div v-if="phase === 'active'" class="flex min-h-dvh flex-col">
    <header class="border-b border-pine/15 bg-[#fffdf7]">
      <div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2 lg:px-12">
        <span class="flex items-center gap-2 font-serif text-xl font-bold text-pine">
          <img src="./assets/crest.svg" alt="" width="36" height="36" />
          調合図鑑
        </span>
        <button type="button" class="min-h-11 rounded-lg px-3 font-semibold text-pine hover:bg-pine/10" @click="logout">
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
        <LoginView
          v-if="phase === 'anonymous' || phase === 'signing-in'"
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
