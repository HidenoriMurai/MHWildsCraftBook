import { onMounted, onUnmounted, ref } from 'vue'
import { session, type Credentials } from '../api/session'

type Phase = 'checking' | 'anonymous' | 'signing-in' | 'active' | 'signing-out' | 'retry-check' | 'retry-logout'

export function useSession(onLeave: () => void) {
  const phase = ref<Phase>('checking')
  const message = ref('')
  let generation = 0
  let timer: number | undefined
  let channel: BroadcastChannel | undefined
  let leaving = false
  let hidden = false

  function transition(next: Phase, notice = '') {
    window.clearTimeout(timer)
    phase.value = next
    message.value = notice
    return ++generation
  }

  function signedOut(notice = '') {
    leaving = false
    transition('anonymous', notice)
  }

  function show(expires: number) {
    if (hidden) {
      transition('checking')
      return
    }
    const current = transition('active')
    function schedule() {
      if (generation !== current) return
      const remaining = expires - Date.now()
      if (remaining <= 0) {
        signedOut('ログインの有効期限が切れました。もう一度ログインしてください。')
        return
      }
      // A 30-day timeout exceeds the browser's signed 32-bit timer range.
      timer = window.setTimeout(schedule, Math.min(remaining, 86_400_000))
    }
    schedule()
  }

  async function check(interruptedLogin = false) {
    const current = transition('checking')
    const result = await session('GET')
    if (current !== generation) return
    if (result.kind === 'signed-out') {
      signedOut(interruptedLogin ? 'ログインを確認できませんでした。もう一度入力してください。' : '')
    } else if (result.kind === 'active') {
      if (leaving) transition('retry-logout', 'まだログインしています。もう一度ログアウトしてください。')
      else show(result.expires)
    } else {
      transition('retry-check', result.message ?? 'ログイン状態を確認できませんでした。通信環境をご確認ください。')
    }
  }

  async function login(input: Credentials) {
    if (phase.value !== 'anonymous') return
    const current = transition('signing-in')
    const result = await session('POST', input)
    if (current !== generation) return
    if (result.kind === 'active') show(result.expires)
    else if (result.kind === 'rejected') signedOut(result.message)
    else await check(true)
  }

  async function logout() {
    if (phase.value !== 'active' && phase.value !== 'retry-logout') return
    onLeave()
    leaving = true
    const current = transition('signing-out')
    channel?.postMessage('leaving')
    const result = await session('DELETE')
    if (current !== generation) return
    if (result.kind === 'signed-out') {
      channel?.postMessage('signed-out')
      signedOut()
    } else {
      channel?.postMessage('check')
      await check()
    }
  }

  function conceal() {
    hidden = true
    if (phase.value === 'active' || phase.value === 'checking' || phase.value === 'anonymous') transition('checking')
  }

  function resume() {
    if (!hidden) return
    hidden = false
    if (phase.value !== 'signing-out' && phase.value !== 'signing-in') void check()
  }

  function visibility() {
    if (document.hidden) conceal()
    else resume()
  }

  onMounted(() => {
    if (typeof BroadcastChannel !== 'undefined') {
      channel = new BroadcastChannel('craftbook-session')
      channel.onmessage = ({ data }) => {
        if (data === 'leaving' || data === 'signed-out') onLeave()
        if (data === 'leaving') {
          leaving = true
          transition('retry-check', '別のタブでログアウト中です。')
        } else if (data === 'signed-out') {
          signedOut()
        } else if (data === 'check') {
          leaving = true
          void check()
        }
      }
    }
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pagehide', conceal)
    window.addEventListener('pageshow', resume)
    void check()
  })

  onUnmounted(() => {
    generation++
    window.clearTimeout(timer)
    channel?.close()
    document.removeEventListener('visibilitychange', visibility)
    window.removeEventListener('pagehide', conceal)
    window.removeEventListener('pageshow', resume)
  })

  function expire() {
    if (phase.value === 'active') signedOut('ログインの有効期限が切れました。もう一度ログインしてください。')
  }

  return { phase, message, check, login, logout, expire }
}
