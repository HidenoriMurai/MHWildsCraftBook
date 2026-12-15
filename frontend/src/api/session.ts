export type Credentials = { loginId: string; password: string }

type Result =
  | { kind: 'active'; expires: number }
  | { kind: 'signed-out' }
  | { kind: 'rejected'; message: string }
  | { kind: 'unknown'; message?: string }

export async function session(method: 'GET' | 'DELETE'): Promise<Result>
export async function session(method: 'POST', input: Credentials): Promise<Result>
export async function session(method: 'GET' | 'POST' | 'DELETE', input?: Credentials): Promise<Result> {
  const headers = new Headers({ Accept: 'application/json' })
  if (method !== 'GET') headers.set('X-Requested-With', 'MHWildsCraftBook')
  if (method === 'POST') headers.set('Content-Type', 'application/json')

  try {
    const response = await fetch('/api/v1/session', {
      method,
      headers,
      ...(method === 'POST' && { body: JSON.stringify(input) }),
      credentials: 'same-origin',
      mode: 'same-origin',
      redirect: 'error',
      cache: 'no-store',
      signal: AbortSignal.timeout(15000),
    })
    const status = response.status
    if (method === 'DELETE' && status === 204) return { kind: 'signed-out' }

    const body = await response.json()
    if ((method === 'GET' && status === 200) || (method === 'POST' && status === 201)) {
      const expires = Date.parse(body.expiresAt)
      if (typeof body.expiresAt === 'string' && body.expiresAt.endsWith('Z') && Number.isFinite(expires)) {
        return { kind: 'active', expires }
      }
    }
    if (method !== 'POST' && status === 401 && body.code === 'SESSION_REQUIRED') {
      return { kind: 'signed-out' }
    }
    if (status === 500 && body.code === 'INTERNAL_ERROR') {
      const id = response.headers.get('X-Request-ID')
      return { kind: 'unknown', message: id ? `処理に失敗しました。リクエストID ${id}` : undefined }
    }
    if (method === 'POST') {
      if (status === 401 && body.code === 'INVALID_CREDENTIALS') {
        return { kind: 'rejected', message: 'ログインIDまたはパスワードが違います。もう一度入力してください。' }
      }
      if (status === 429 && body.code === 'LOGIN_RATE_LIMITED') {
        const seconds = Number(response.headers.get('Retry-After'))
        if (Number.isSafeInteger(seconds) && seconds > 0) {
          const at = new Date(Date.now() + seconds * 1000).toLocaleTimeString('ja-JP')
          return { kind: 'rejected', message: `ログインを一時停止しています。${at}（${seconds}秒後）から再試行できます。` }
        }
        return { kind: 'rejected', message: '時間を置いて、もう一度ログインしてください。' }
      }
      if (status === 403 && body.code === 'REQUEST_FORBIDDEN') {
        return { kind: 'rejected', message: '図鑑の画面を開き直してログインしてください。' }
      }
      if ((status === 422 && body.code === 'VALIDATION_ERROR') || (status === 400 && body.code === 'INVALID_REQUEST')) {
        return { kind: 'rejected', message: '入力内容を確認してください。' }
      }
      if (status === 503 && body.code === 'SERVICE_UNAVAILABLE') {
        return { kind: 'rejected', message: '現在ログインできません。時間を置いてお試しください。' }
      }
    }
  } catch {
    // A failed fetch or unreadable response does not establish whether a write committed.
  }
  return { kind: 'unknown' }
}
