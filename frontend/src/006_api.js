// 역할: 화면의 입력을 같은 출처의 /api에 전달하고 서버 JSON 또는 오류를 돌려준다.
// 수업 외 추가: 브라우저 fetch, HttpOnly 세션 쿠키, HTTP 상태별 처리.

export class ApiError extends Error {
  constructor(status, message, fields = []) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

// 쿠키는 브라우저가 보낸다. 페이지가 직접 비밀번호나 인증 토큰을 저장할 필요가 없다.
export async function api(path, method = 'GET', body, signal, account, display) {
  let response
  try {
    response = await fetch('/api' + path, {
      method,
      credentials: 'same-origin',
      // 회원별 설정 요청에서 탭의 예상 소유자를 덧붙인다. 인증은 기존 세션 쿠키로만 한다.
      headers: {
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
        ...(display?.lookup ? { 'X-PnJ-Stage': 'observe' } : {}),
        ...(account === undefined ? {} : { 'X-PnJ-Account': String(account) }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: 'no-store',
      signal,
    })
  } catch {
    // 대화 화면을 나가거나 다시 작성하면 이전 요청의 응답을 기다리는 작업을 끝낸다.
    if (signal?.aborted) throw signal.reason
    throw new ApiError(0, '서버에 연결할 수 없어요. 연결을 확인한 뒤 다시 시도해 주세요.')
  }
  if (response.status === 204) return null
  // 224가 실제 조회 시작을 먼저 알린 경우에만 대기 표시를 바꾼다. 별도 요청은 없다.
  const streaming = response.headers.get('X-PnJ-Stage') === 'lookup'
  if (streaming && response.ok) display?.lookup?.()
  const result = await response.json().catch(() => null)
  const status = streaming && result?.stream_error || response.status
  if (!response.ok || status >= 400) {
    if (status === 401 && !signal?.aborted && !['/login', '/me'].includes(path)) {
      window.dispatchEvent(new window.CustomEvent('pnj-session-ended', { detail:account }))
    }
    const detail = typeof result?.detail === 'string' ? result.detail : '입력 내용과 서버 연결을 확인해 주세요.'
    throw new ApiError(status, detail, result?.fields)
  }
  display?.saved?.(response.headers.get('X-PnJ-Plan') === 'created')
  display?.reply?.(response.headers.get('X-PnJ-Reply'))
  return result
}
