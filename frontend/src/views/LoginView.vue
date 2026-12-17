<script setup lang="ts">
import { nextTick, reactive, ref, useTemplateRef } from 'vue'
import type { Credentials } from '../api/session'

const props = defineProps<{ pending: boolean; message: string }>()
const emit = defineEmits<{ login: [input: Credentials] }>()
const loginId = defineModel<string>('loginId', { required: true })
const form = reactive({ loginId, password: '' })
const revealed = ref(false)
const idError = ref('')
const passwordError = ref('')
const idField = useTemplateRef<HTMLInputElement>('idField')
const passwordField = useTemplateRef<HTMLInputElement>('passwordField')

async function submit() {
  if (props.pending) return
  const length = Array.from(form.loginId).length
  idError.value = length < 1 || length > 64 ? 'ログインIDを1〜64文字で入力してください。' : ''
  passwordError.value = form.password ? '' : 'パスワードを入力してください。'
  if (idError.value || passwordError.value) {
    await nextTick()
    const target = idError.value ? idField : passwordField
    target.value?.focus()
    return
  }
  emit('login', { ...form })
  revealed.value = false
  form.password = ''
}
</script>

<template>
  <form novalidate :aria-busy="pending" @submit.prevent="submit">
    <h2 id="session-title" class="mb-7 font-serif text-[22px] font-bold lg:mb-10 lg:text-[26px]">ログイン</h2>
    <label for="login-id">ログインID <span>必須</span></label>
    <div class="relative">
      <svg class="field-icon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 21v-2a8 6 0 0 1 16 0v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0" />
      </svg>
      <input
        id="login-id" ref="idField" v-model="form.loginId" required autocomplete="username"
        autocapitalize="none" spellcheck="false" :disabled="pending"
        :aria-invalid="!!idError" :aria-describedby="idError ? 'id-error' : undefined"
        @input="idError = ''"
      />
    </div>
    <p v-if="idError" id="id-error" class="mt-2 text-sm text-danger" role="alert">{{ idError }}</p>

    <label for="password" class="mt-6">パスワード <span>必須</span></label>
    <div class="relative">
      <svg class="field-icon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3" />
      </svg>
      <input
        id="password" ref="passwordField" v-model="form.password" required autocomplete="current-password"
        :type="revealed ? 'text' : 'password'" :disabled="pending" class="pr-13"
        :aria-invalid="!!passwordError" :aria-describedby="passwordError ? 'password-error' : undefined"
        @input="passwordError = ''"
      />
      <button
        type="button" class="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-lg text-muted hover:text-pine"
        :disabled="pending" :aria-pressed="revealed" :aria-label="revealed ? 'パスワードを隠す' : 'パスワードを表示'"
        @click="revealed = !revealed"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M2 12Q12-3 22 12 12 27 2 12ZM15.2 12a3.2 3.2 0 1 1-6.4 0 3.2 3.2 0 1 1 6.4 0" />
          <path v-if="revealed" d="M3 3l18 18" />
        </svg>
      </button>
    </div>
    <p v-if="passwordError" id="password-error" class="mt-2 text-sm text-danger" role="alert">{{ passwordError }}</p>

    <div class="grid min-h-20 items-center py-3 text-sm">
      <p v-if="message && !idError && !passwordError" role="alert" class="rounded-lg bg-[#fceee8] px-3 py-2 text-danger">
        {{ message }}
      </p>
      <p v-else class="text-muted">ログイン状態は最長30日間続きます。</p>
    </div>
    <button type="submit" class="primary" :disabled="pending">{{ pending ? 'ログイン中…' : 'ログイン' }}</button>
  </form>
</template>

<style scoped>
label {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
  font-weight: 600;
  font-size: 15px;
}

label span {
  font-size: 12px;
  color: var(--color-muted);
}

input {
  width: 100%;
  min-height: 50px;
  background: white;
  border: 1px solid #879a86;
  border-radius: 8px;
  padding-left: 40px;
}

input[aria-invalid='true'] {
  border-color: var(--color-danger);
}

svg {
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  width: 20px;
  height: 20px;
}

.field-icon {
  position: absolute;
  top: 15px;
  left: 12px;
  pointer-events: none;
  color: var(--color-muted);
}
</style>
