// 역할: 격리된 SQLite와 실제 브라우저에서 가입·검사·재로그인·오늘의 마음을 확인한다.
// 수업 외 추가: Playwright Core로 실제 클릭과 SVG 좌표를 검사한다.
// 입력은 빌드한 화면과 고정 설문, 출력은 성공/실패 상태와 .verification 안의 화면 캡처다.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdir, mkdtemp, readFile } from 'node:fs/promises'
import { createServer } from 'node:net'
import path from 'node:path'
import process from 'node:process'
import { setTimeout as sleep } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const project = fileURLToPath(new URL('../../', import.meta.url))
const survey = JSON.parse(await readFile(path.join(project, 'backend/000_questionnaire.json'), 'utf8'))
const output = path.join(project, '.verification')
await mkdir(output, { recursive: true })
const run = await mkdtemp(path.join(output, 'browser-'))
const email = `browser-${Date.now()}@example.com`
const password = 'PnJ-e2e-review-2026'
const desktop = { width: 1366, height: 920 }
const mobile = { width: 390, height: 844 }
const notes = []

// 시스템이 고른 빈 포트에서 테스트 서버를 띄운다. 지정한 DB는 이 실행에서만 사용한다.
async function startServer() {
  const probe = createServer()
  probe.listen(0, '127.0.0.1')
  await once(probe, 'listening')
  const port = probe.address().port
  await new Promise(resolve => probe.close(resolve))
  const origin = `http://127.0.0.1:${port}`
  const python = path.join(project, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  // Windows의 venv 실행기는 실제 Python을 자식으로 둔다. 입력을 닫으면 실제 Uvicorn이 직접 종료한다.
  // [추가 개념] Windows에서는 종료 감시 스레드가 stdin 읽기를 점유하면 NumPy DLL 초기화가 멈출 수 있다.
  // PeekNamedPipe로 부모 파이프의 연결 상태만 확인한다. Node가 종료돼도 이 테스트의 서버는 함께 닫힌다.
  const serve = [
    'import sys, threading, time, uvicorn',
    'server = uvicorn.Server(uvicorn.Config("backend._004_main:app", host="127.0.0.1", port=int(sys.argv[1])))',
    'def stop_on_eof():',
    '    if sys.platform == "win32":',
    '        import ctypes, msvcrt',
    '        pipe = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))',
    '        while ctypes.windll.kernel32.PeekNamedPipe(pipe, None, 0, None, None, None):',
    '            time.sleep(0.2)',
    '    else:',
    '        sys.stdin.buffer.read()',
    '    server.should_exit = True',
    'threading.Thread(target=stop_on_eof, daemon=True).start()',
    'server.run()',
  ].join('\n')
  const child = spawn(python, ['-c', serve, String(port)], {
    cwd: project, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PNJ_DB_PATH: path.join(run, 'browser-test.sqlite3'), PNJ_ORIGINS: origin,
      PNJ_COOKIE_SECURE: 'false', PNJ_WEATHER_ENABLED: '0' },
  })
  let log = ''
  let startError
  child.on('error', error => { startError = error })
  child.stderr.on('data', chunk => { log = (log + chunk).slice(-3000) })
  child.stdout.resume()
  try {
    for (let attempt = 0; attempt < 150; attempt++) {
      if (startError) throw startError
      if (child.exitCode !== null) throw new Error(`테스트 서버 시작 실패\n${log}`)
      // 이 API의 로그인 전 응답도 서버가 준비되었음을 알려 준다.
      if (await fetch(origin + '/api/me').then(r => [200, 401].includes(r.status)).catch(() => false)) {
        return { child, origin }
      }
      await sleep(100)
    }
    throw new Error(`테스트 서버 응답 시간 초과\n${log}`)
  } catch (error) {
    child.stdin.end()
    throw error
  }
}

// 테스트 프로필과 브라우저 임시 파일을 프로젝트 안에 두고 설치된 브라우저를 실행한다.
async function startBrowser() {
  const temp = path.join(run, 'temp')
  await mkdir(temp)
  for (const key of ['TMP', 'TEMP', 'TMPDIR']) process.env[key] = temp
  const choices = process.env.PNJ_BROWSER_PATH
    ? [{ executablePath: process.env.PNJ_BROWSER_PATH }]
    : [{ channel: 'chrome' }, { channel: 'msedge' }]
  const errors = []
  for (const choice of choices) {
    try { return await chromium.launch({ ...choice, headless: true }) }
    catch (error) { errors.push(error.message) }
  }
  throw new Error('Chrome/Edge를 실행할 수 없습니다. PNJ_BROWSER_PATH로 설치된 브라우저를 지정하세요.\n' + errors.join('\n'))
}

function action(page, name) {
  const match = { name, exact: true }
  return page.getByRole('button', match).or(page.getByRole('link', match)).filter({ visible: true }).first()
}

const question = (page, id) => page.locator(`[data-question-id="${id}"]`)
const radio = (page, value) => page.locator(`label:has(input[type="radio"][data-value="${value}"])`)
const capture = (page, name) => page.screenshot({ path: path.join(run, name + '.png'), fullPage: true, animations: 'disabled' })

async function me(page) {
  return page.evaluate(async () => {
    const res = await fetch('/api/me')
    if (!res.ok) throw new Error('내 정보 조회 ' + res.status)
    return res.json()
  })
}

async function login(page, origin) {
  await page.goto(origin + '/#login')
  const form = page.locator('form')
  await form.getByLabel('이메일', { exact: true }).fill(email)
  await form.getByLabel('비밀번호', { exact: true }).fill(password)
  await form.getByRole('button', { name: '로그인', exact: true }).click()
  await page.waitForURL(url => !url.hash.startsWith('#login'))
}

async function logout(page) {
  await action(page, '마이페이지').click()
  await action(page, '로그아웃').click()
  await page.waitForFunction(async () => {
    const response = await fetch('/api/me')
    return response.status === 401 || (response.ok && !(await response.json()).user)
  })
}

// 응답 ID와 위치가 서버에 도달한 뒤 새로고침한다. 화면 색만으로 저장 성공을 판단하지 않는다.
async function saved(page, position, id, value) {
  await page.waitForFunction(async ({ position, id, value }) => {
    const response = await fetch('/api/me')
    if (!response.ok) return false
    const { draft } = await response.json()
    return draft?.position === position && draft.answers.some(a => a.id === id && a.value === value)
  }, { position, id, value })
}

async function checked(page, value) {
  await page.locator(`input[type="radio"][data-value="${value}"]:checked`).waitFor({ state: 'attached' })
}

// 문항 ID로 화면 이동을 확인해야 이전 문항에 연속 클릭하는 오류를 발견할 수 있다.
async function complete(page, from, valueAt) {
  for (let i = from; i < survey.questions.length; i++) {
    await question(page, survey.questions[i].id).waitFor()
    await radio(page, valueAt(i)).click()
    await action(page, i === survey.questions.length - 1 ? '검사 완료' : '다음').click()
  }
  await page.locator('[data-profile="scores"]').waitFor()
}

// 수기 공식으로 계산한 점수, API 원값, 텍스트 및 SVG 꼭짓점을 독립적으로 대조한다.
async function verifyChart(page, latest, valueAt) {
  const polygon = page.locator('polygon[data-profile="scores"]')
  const vertices = await polygon.evaluate(node => Array.from(node.points, p => [p.x, p.y]))
  assert.equal(vertices.length, 12)
  for (const [axis, trait] of survey.traits.entries()) {
    const total = survey.questions.reduce((sum, q, i) => {
      if (q.trait_id !== trait.id) return sum
      return sum + (q.reverse ? 6 - valueAt(i) : valueAt(i))
    }, 0)
    const score = (total - 3) / 12 * 100
    assert.ok(Math.abs(latest.scores[trait.id] - score) < 1e-7, trait.id + ' 서버 점수')
    const row = page.locator(`[data-trait="${trait.id}"]`)
    assert.ok(Math.abs(Number(await row.getAttribute('data-score')) - score) < 1e-7)
    assert.equal((await row.locator('b').textContent()).trim(), Math.round(score) + '점', trait.id + ' 표시 점수')
    const angle = (axis * 30 - 90) * Math.PI / 180
    const radius = 110 * score / 100
    assert.ok(Math.abs(vertices[axis][0] - (160 + radius * Math.cos(angle))) < 0.12, trait.id + ' x 좌표')
    assert.ok(Math.abs(vertices[axis][1] - (160 + radius * Math.sin(angle))) < 0.12, trait.id + ' y 좌표')
  }
}

// 화면 가로 넘침과 레이더 라벨의 SVG 경계를 수치로 검사하고 캡처로 실제 배치를 검토한다.
async function layout(page, chart = false) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  assert.ok(overflow <= 1, `가로 넘침 ${overflow}px`)
  if (!chart) return
  const clipping = await page.locator('svg:has([data-profile="scores"])').evaluate(svg => {
    const frame = svg.getBoundingClientRect()
    const labels = [...svg.querySelectorAll('text')]
    return { count: labels.length, outside: labels.filter(n => {
      const b = n.getBoundingClientRect()
      return b.left < frame.left - 1 || b.right > frame.right + 1 || b.top < frame.top - 1 || b.bottom > frame.bottom + 1
    }).map(n => n.textContent) }
  })
  assert.ok(clipping.count >= 12)
  assert.deepEqual(clipping.outside, [])
}

// 네트워크 본문과 화면을 함께 확인한다. 직전 해석은 명시적으로 선택한 요청에만 전달되어야 한다.
async function submitMind(page, buttonName) {
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/mind/analyze' && r.request().method() === 'POST'),
    action(page, buttonName).click(),
  ])
  assert.equal(response.status(), 200)
  await page.locator('#mind-result-title').waitFor()
  assert.equal(await page.getByLabel('지금의 마음과 여행 희망').inputValue(), '')
  return { sent: response.request().postDataJSON(), result: await response.json() }
}

async function verifyMind(page, originalMember) {
  // 10차 홈에서 통합한 기능의 기존 URL도 같은 세션으로 회귀 검사한다.
  const oldMind = new URL('#mind', page.url()).href
  await page.goto(oldMind)
  const input = page.getByLabel('지금의 마음과 여행 희망')
  const reuse = page.getByRole('checkbox', { name: '직전 해석 함께 쓰기' })
  const panel = page.locator('.mind-result')
  assert.equal(await input.inputValue(), '')
  assert.equal(await reuse.count(), 0)
  await capture(page, '09-mobile-mind-input')
  const original = '오늘 지쳤지만 클럽에서 춤추고 싶어. 술은 마시기 싫어.'
  await input.fill(original)
  // 첫 전송만 끊어 편집 중인 문장을 잃지 않고 다시 보낼 수 있는지 확인한다.
  await page.route('**/api/mind/analyze', route => route.abort(), { times: 1 })
  await action(page, '해석하기').click()
  await page.getByRole('alert').filter({ hasText: '서버에 연결할 수 없어요' }).waitFor()
  assert.equal(await input.inputValue(), original)
  const first = await submitMind(page, '해석하기')
  assert.equal(first.sent.previous, undefined)
  assert.ok(first.result.state.emotions.includes('피로'))
  for (const activity of ['클럽', '춤']) assert.ok(first.result.state.desired.includes(activity))
  assert.ok(first.result.state.avoided.includes('음주'))
  assert.equal(await panel.locator('[data-slot="avoided"]').innerText(), '음주')
  assert.ok(!(await page.locator('body').innerText()).includes(original))
  assert.ok(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  await layout(page)
  await capture(page, '10-mobile-mind-result')
  await action(page, '홈으로').click()
  await page.goto(oldMind)
  assert.equal(await reuse.isChecked(), false)
  await reuse.check()
  const unchanged = await submitMind(page, '직전 해석 사용하기')
  assert.equal(unchanged.result.status, 'reused')
  assert.deepEqual(unchanged.sent.previous, first.result.state)
  assert.deepEqual(unchanged.result.state, first.result.state)

  await input.fill('아까 말한 클럽 말고 지금은 카페가 좋아.')
  await reuse.check()
  const corrected = await submitMind(page, '해석하기')
  assert.deepEqual(corrected.sent.previous, first.result.state)
  assert.ok(!corrected.result.state.desired.includes('클럽'))
  assert.ok(corrected.result.changes.some(c => c.operation === 'replace' && c.from_value === '클럽' && c.to_value === '카페'))
  await panel.getByText('클럽 → 카페', { exact: false }).waitFor()
  await page.setViewportSize(desktop)
  await layout(page)
  await capture(page, '11-desktop-mind-correction')
  await page.setViewportSize(mobile)

  // 생략은 체크한 문맥도 보내지 않는다. 다음 자유 입력 역시 새 요청으로 출발한다.
  await reuse.check()
  const skipped = await submitMind(page, '입력 없이 건너뛰기')
  assert.deepEqual(skipped.sent, { text: '' })
  assert.equal(skipped.result.status, 'skipped')
  await input.fill('I want to join a book club.')
  const fresh = await submitMind(page, '해석하기')
  assert.equal(fresh.sent.previous, undefined)
  assert.ok(fresh.result.state.desired.includes('독서 모임'))
  assert.deepEqual(fresh.result.state.emotions, [])
  assert.deepEqual(await me(page), originalMember)
  await action(page, '직전 해석 지우기').click()
  assert.equal(await reuse.count(), 0)
  assert.equal(await panel.count(), 0)
  await input.fill('피곤하지만 신나게 춤추고 싶어.')
  await submitMind(page, '해석하기')
  await reuse.waitFor()
  await page.reload()
  await input.waitFor()
  assert.equal(await reuse.count(), 0)
  // 이 결과를 남겨 뒤의 로그아웃·재로그인 검증에서 직전 해석이 제거되는지 살핀다.
  await input.fill('피곤하지만 신나게 춤추고 싶어.')
  await submitMind(page, '해석하기')
  await action(page, '홈으로').click()
  notes.push('모바일 마음 입력·생략, 직전 결과 명시적 재사용·정정·삭제, 새로고침 시 원문/기억 폐기 및 평소 프로필 보존')
}

const varied = i => (i * 3) % 5 + 1
const neutral = () => 3
const { child, origin } = await startServer()
let browser
let page
try {
  browser = await startBrowser()
  const context = await browser.newContext({ viewport: desktop, locale: 'ko-KR' })
  page = await context.newPage()
  page.setDefaultTimeout(9000)
  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.message))
  await page.goto(origin)
  await action(page, '나의 성향 알아보기').waitFor()
  await layout(page)
  await capture(page, '01-desktop-start')
  await action(page, '나의 성향 알아보기').click()
  const form = page.locator('form')
  await page.setViewportSize(mobile)
  await form.getByLabel('닉네임', { exact: true }).fill('브라우저검증')
  await form.getByLabel('이메일', { exact: true }).fill(email)
  await form.getByLabel('비밀번호', { exact: true }).fill(password)
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password)
  await layout(page)
  await capture(page, '02-mobile-register')
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password + 'x')
  await form.getByRole('button', { name: '회원가입', exact: true }).click()
  await form.getByRole('alert').filter({ hasText: '비밀번호 확인이 일치하지' }).waitFor()
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password)
  await form.getByRole('button', { name: '회원가입', exact: true }).click()

  const [first, second] = survey.questions
  await question(page, first.id).waitFor()
  assert.equal(await page.locator('input[type="radio"]:checked').count(), 0)
  assert.equal((await me(page)).user.onboarding_complete, false)
  const sessionCookie = (await page.context().cookies()).find(cookie => cookie.httpOnly && cookie.sameSite === 'Lax')
  assert.ok(sessionCookie, '브라우저가 실제 수신한 세션 쿠키 속성')
  assert.ok(!(await page.evaluate(() => document.cookie)).includes(sessionCookie.value))
  await page.getByText('미응답', { exact: true }).waitFor()
  const progress = page.getByRole('progressbar', { name: '응답 진행률' })
  assert.equal(await progress.getAttribute('value'), '0')
  assert.equal(await progress.getAttribute('max'), '36')
  const options = await page.locator('label:has(input[type="radio"])').evaluateAll(items => items.map(item => item.getBoundingClientRect().height))
  assert.equal(options.length, 5)
  assert.ok(options.every(height => height >= 40), '모바일 응답 버튼 높이')
  await layout(page)
  await radio(page, varied(0)).click()
  await action(page, '다음').click()
  await question(page, second.id).waitFor()
  await radio(page, varied(1)).click()
  await action(page, '이전').click()
  await question(page, first.id).waitFor()
  await checked(page, varied(0))
  await action(page, '다음').click()
  await saved(page, 1, second.id, varied(1))
  await page.reload()
  await question(page, second.id).waitFor()
  await checked(page, varied(1))
  assert.equal(await progress.getAttribute('value'), '2')
  await action(page, 'English').click()
  await page.getByText(second.en, { exact: true }).waitFor()
  await checked(page, varied(1))
  await action(page, '한국어').click()
  await page.getByText(second.ko, { exact: true }).waitFor()
  await capture(page, '03-mobile-survey')
  await page.setViewportSize(desktop)
  await layout(page)
  await capture(page, '04-desktop-survey')
  notes.push('가입, 빈 응답, 이전/다음, 새로고침 및 한·영 전환 후 기존 응답 확인')
  await logout(page)
  await login(page, origin)
  if (new URL(page.url()).hash === '#home') await action(page, '검사 이어가기').click()
  await question(page, second.id).waitFor()
  await checked(page, varied(1))
  await complete(page, 1, varied)
  const initial = await me(page)
  assert.equal(initial.user.onboarding_complete, true)
  assert.equal(initial.latest.version, survey.version)
  await verifyChart(page, initial.latest, varied)
  await layout(page, true)
  await capture(page, '05-desktop-profile')
  await page.setViewportSize(mobile)
  await layout(page, true)
  await capture(page, '06-mobile-profile')
  notes.push('재로그인 후 초안 복원, 36개 응답 완료, 첫 결과의 12개 좌표·점수·모바일 라벨 대조')
  await action(page, '홈으로').click()
  await capture(page, '07-mobile-home')
  await verifyMind(page, initial)
  // 관광 자료가 마련된 환경에서만 기존 브라우저·세션·격리 DB로 실제 MCP 경로까지 검사한다.
  if (process.argv.includes('--tourism')) {
    const { verifyTourism } = await import('./058_tourism.mjs')
    notes.push(await verifyTourism(page, { project, run, desktop, mobile }))
  }
  if (process.argv.includes('--recommendations')) {
    const { verifyRecommendations } = await import('./058_tourism.mjs')
    notes.push(await verifyRecommendations(page, { project, run, desktop, mobile }))
  }
  if (process.argv.includes('--courses')) {
    const { verifyCourses } = await import('./072_courses.mjs')
    notes.push(await verifyCourses(page, { origin, run, desktop, mobile, login, logout }))
  }
  if (process.argv.includes('--chat')) {
    const { verifyTravelChat } = await import('./075_travel_chat.mjs')
    notes.push(await verifyTravelChat(page, { origin, run, desktop, mobile, login, logout }))
  }
  const otherTab = await context.newPage()
  await otherTab.goto(origin + '/#me')
  await otherTab.getByRole('heading', { name: '브라우저검증', exact: true }).waitFor()
  await logout(page)
  await action(otherTab, '로그인').waitFor()
  assert.equal(await otherTab.getByRole('heading', { name: '브라우저검증', exact: true }).count(), 0)
  await otherTab.close()
  await login(page, origin)
  await page.goto(origin + '/#mind')
  await page.getByLabel('지금의 마음과 여행 희망').waitFor()
  assert.equal(await page.getByRole('checkbox', { name: '직전 해석 함께 쓰기' }).count(), 0)
  await action(page, '홈').click()
  await action(page, '성향 프로필 보기').click()
  await page.locator('polygon[data-profile="scores"]').waitFor()
  assert.equal((await me(page)).latest.id, initial.latest.id)
  await action(page, '마이페이지').click()
  await action(page, '재검사 시작').click()
  await question(page, first.id).waitFor()
  assert.equal(await page.locator('input[type="radio"]:checked').count(), 0)
  assert.equal((await me(page)).latest.id, initial.latest.id)
  await complete(page, 0, neutral)
  const repeated = (await me(page)).latest
  assert.notEqual(repeated.id, initial.latest.id)
  await verifyChart(page, repeated, neutral)
  await action(page, '마이페이지').click()
  const previous = page.locator(`a[href="#result/${initial.latest.id}"]`)
  await previous.waitFor()
  await capture(page, '08-mobile-history')
  await previous.click()
  await page.getByText('이전 성향 기록', { exact: true }).waitFor()
  await page.locator('polygon[data-profile="scores"]').waitFor()
  await verifyChart(page, initial.latest, varied)
  const old = await page.evaluate(async id => (await fetch('/api/results/' + id)).json(), initial.latest.id)
  assert.deepEqual(old.scores, initial.latest.scores)
  notes.push('로그아웃 시 다른 탭의 회원 화면 닫힘, 재로그인 후 프로필, 재검사 12축 50점, 이전 검사 점수 보존')
  assert.deepEqual(pageErrors, [])
  console.log('Chromium ' + browser.version() + '\n' + notes.join('\n') + '\n캡처 및 검증용 DB: ' + run)
} catch (error) {
  if (page) {
    await capture(page, 'failure').catch(() => {})
    console.error('실패 화면', page.url(), (await page.locator('body').innerText().catch(() => '')).slice(0, 1600))
  }
  console.error('검증 위치', run)
  throw error
} finally {
  // 이 실행이 시작한 브라우저와 자식 서버만 정리한다.
  if (browser) await browser.close()
  if (child.exitCode === null && child.signalCode === null) {
    const closed = once(child, 'exit')
    child.stdin.end()
    await closed
  }
  assert.equal(await fetch(origin + '/api/me').then(() => true).catch(() => false), false, '검증 서버 포트 해제')
}
