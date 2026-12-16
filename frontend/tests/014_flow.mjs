// 역할: 격리된 SQLite와 실제 브라우저에서 가입·검사·재로그인·오늘의 마음을 확인한다.
// 수업 외 추가: Playwright Core로 실제 클릭과 SVG 좌표를 검사한다.
// 입력은 빌드한 화면과 고정 설문, 출력은 성공/실패 상태와 .verification 안의 화면 캡처다.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises'
import { isDeepStrictEqual } from 'node:util'
import { createServer } from 'node:net'
import path from 'node:path'
import process from 'node:process'
import { setTimeout as sleep } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const project = fileURLToPath(new URL('../../', import.meta.url))
const survey = JSON.parse(await readFile(path.join(project, 'backend/000_questionnaire.json'), 'utf8'))
// [PnJ 적용] 전후 비교는 동일한 36개 답의 새 계정으로 한다. DB와 캡처는 판본마다 분리한다.
const phase = ['before','after','limits','visual','plus','handoff'].find(key=>process.argv.includes('--final-'+key))
const friends = process.argv.includes('--friends')
const expressions = process.argv.includes('--expressions')
const friendChat = process.argv.includes('--friend-chat')
const output = friendChat || expressions ? path.join(project, '.verification', 'phase12-4') : friends ? path.join(project, '.verification', 'phase12', 'browser') : phase ? path.join(project, '.verification', phase==='handoff'?'phase11-final-plus2':phase==='visual'||phase==='plus'?'phase11-plus':'phase11-final', 'browser') : path.join(project, '.verification')
await mkdir(output, { recursive: true })
const run = await mkdtemp(path.join(output, phase ? phase + '-' : 'browser-'))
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
      PNJ_COOKIE_SECURE: 'false', PNJ_WEATHER_ENABLED: '0', HF_HUB_OFFLINE: '1',
      TRANSFORMERS_OFFLINE: '1', LANGSMITH_TRACING: 'false', LANGCHAIN_TRACING_V2: 'false' },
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
// 가입 전 빈 양식을 제외하면 테스트용 회원정보도 이미지나 오류 로그로 남기지 않는다.
const capture = (page, name) => page.screenshot({
  path: path.join(run, name + '.png'), fullPage: true, animations: 'disabled',
  mask: [page.locator('.account-info h2, .account-info .email, .member-editor input, .member-editor select' +
    (name.endsWith('-register') ? '' : ', .auth-card input, .auth-card select'))],
  maskColor: '#dce4d5',
})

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

// 새 필드 값을 출력하지 않고 실제 폼과 회원 전용 API의 왕복만 비교한다.
async function checkProfile(page, expected) {
  await page.locator('#member-mbti').waitFor()
  const same = await page.evaluate(async expected => {
    const response = await fetch('/api/me/profile')
    const result = await response.json()
    return response.ok && response.headers.get('cache-control').includes('no-store') &&
      Object.entries(expected).every(([key, value]) => result[key] === value &&
        document.getElementById('member-' + key).value === String(value ?? ''))
  }, expected)
  assert.ok(same, '서버와 화면에 현재 회원의 정보가 일치해야 합니다.')
}

async function editProfile(page, origin) {
  await action(page, '마이페이지').click()
  const profile = { gender: 'other', age: 30, country: 'KR', region: '서울', mbti: null }
  await checkProfile(page, profile)
  await layout(page)
  await capture(page, 'member-mobile')
  await action(page, 'English').click()
  await page.locator('#member-region').fill('    ')
  await action(page, 'Save changes').click()
  await page.locator('#region-issue').filter({ hasText: 'city or region' }).waitFor()
  await page.setViewportSize(desktop)
  await page.locator('#member-gender').selectOption('female')
  await page.locator('#member-age').fill('31')
  await page.locator('#member-country').fill('Canada')
  await page.locator('#member-region').fill('Montréal')
  await page.locator('#member-mbti').selectOption('INFP')
  await action(page, 'Save changes').press('Enter')
  await page.getByText('Changes saved.', { exact: true }).waitFor()
  const updated = { gender: 'female', age: 31, country: 'Canada', region: 'Montréal', mbti: 'INFP' }
  await checkProfile(page, updated)
  await layout(page)
  await capture(page, 'member-desktop-en')
  await page.reload()
  await checkProfile(page, updated)
  await page.locator('#member-mbti').selectOption('ENTJ')
  await action(page, '회원정보 저장').click()
  await page.getByText('회원정보를 저장했어요.', { exact: true }).waitFor()
  await logout(page)
  await login(page, origin)
  await action(page, '마이페이지').click()
  await checkProfile(page, { ...updated, mbti: 'ENTJ' })
  await page.locator('#member-mbti').selectOption('')
  await action(page, '회원정보 저장').click()
  await page.getByText('회원정보를 저장했어요.', { exact: true }).waitFor()
  await page.reload()
  await checkProfile(page, { ...updated, mbti: null })
  await logout(page)
  await login(page, origin)
  await action(page, '마이페이지').click()
  await checkProfile(page, { ...updated, mbti: null })
  await switchMember(page, origin, { ...updated, mbti: null })
  await page.setViewportSize(mobile)
  await action(page, '검사 이어가기').click()
  notes.push('한·영 가입 및 마이페이지, 필드 오류·수정·새로고침·유형 변경·삭제·재로그인 복원')
}

// 두 탭이 같은 쿠키를 공유한다. 다른 탭이 새로 가입한 뒤 예전 탭의 입력으로
// 새 회원을 조회·수정할 수 없는지 확인하고 첫 회원으로 다시 로그인한다.
async function switchMember(page, origin, original) {
  const id = (await me(page)).user.id
  const nextTab = await page.context().newPage()
  try {
    await nextTab.goto(origin + '/#me')
    await checkProfile(nextTab, original)
    // 합성 회원 A의 응답을 늦춰, 계정을 바꾼 뒤에도 이전 표시가 복귀하지 않는지 본다.
    const release = friends && await (await import('./215_travel_friend.mjs')).holdReply(page, nextTab)
    await logout(page)
    await action(nextTab, '로그인').waitFor()
    assert.equal(await nextTab.locator('.member-editor').count(), 0)
    await nextTab.goto(origin + '/#register')
    await action(nextTab, 'English').click()
    const form = nextTab.locator('form')
    const other = { gender: 'other', age: 22, country: 'NZ', region: 'Wellington', mbti: 'ENFP' }
    await form.getByLabel('Nickname').fill('다른수첩')
    await form.getByLabel('Email').fill('temporary-' + Date.now() + '@example.com')
    await form.getByLabel('Password', { exact:true }).fill(password)
    await form.getByLabel('Confirm password').fill(password)
    for (const key of ['gender', 'mbti']) await form.locator('#member-' + key).selectOption(other[key])
    for (const key of ['age', 'country', 'region']) await form.locator('#member-' + key).fill(String(other[key]))
    await action(nextTab, 'Sign up').press('Enter')
    await question(nextTab, survey.questions[0].id).waitFor()
    await action(page, '마이페이지').click()
    await checkProfile(page, other)
    if (friends) await release()
    const stale = await page.evaluate(async id => {
      const response = await fetch('/api/me/profile', { method: 'PATCH', body: JSON.stringify({ mbti: null }),
        headers: { 'X-PnJ-Account': String(id), 'Content-Type': 'application/json' } })
      return response.status
    }, id)
    assert.equal(stale, 401)
    await checkProfile(page, other)
    await logout(page)
  } finally {
    await nextTab.close()
  }
  await login(page, origin)
  await action(page, '마이페이지').click()
  await checkProfile(page, original)
  if (friends) {
    await page.locator('.friend-setting[data-friend="yuri"]').waitFor()
    await page.locator('.friend-setting button').click()
    await page.locator('.friend-preview button').click()
    await page.locator('.friend-buttons .primary').click()
    await page.locator('.friend-setting[data-friend="default"] button:enabled').waitFor()
  }
  notes.push('별도 탭 영어 가입, 계정 전환·오래된 화면 수정 거절, 원래 계정 복원')
}

// [추가 개념] 같은 쿠키와 완료한 검사 회차를 유지한 채 말투만 바꾼다. 새 후보·계획의
// 발급 번호와 생성 시각을 빼고 중첩된 일정과 근거까지 대조한다. 차이가 나도 회원 값은 출력하지 않는다.
async function verifyVoice(page, origin, initial) {
  const sample = '감기 때문에 프로젝트를 못 해서 우울해요. 오늘은 조용히 쉬고 싶어요.'
  const style = '실내 전시를 보고 카페에서 쉬고 싶어요.'
  async function api(method, endpoint, data) {
    const response = await page.request.fetch(origin + '/api/' + endpoint,
      { method, headers: { Origin: origin }, data, timeout: 120000 })
    assert.ok(response.ok(), method + ' ' + endpoint.split('/')[0] + ' ' + response.status())
    return response.json()
  }
  const evidence = []
  let baseline
  let original
  assert.ok((await api('GET', 'me/profile')).mbti === null)
  try {
    for (const [kind, mbti] of [['기본', null], ['T', 'ENTJ'], ['F', 'ENFP'], ['삭제', null]]) {
      const updated = await api('PATCH', 'me/profile', { mbti })
      assert.ok(updated.mbti === mbti && (await api('GET', 'me/profile')).mbti === mbti)
      assert.ok(isDeepStrictEqual((await me(page)).latest, initial.latest))
      const { empathy, ...mood } = await api('POST', 'travel/mood', { text: sample })
      const { empathy: english, ...enMood } = await api('POST', 'travel/mood', {
        text: 'I am exhausted after work. I would like to rest somewhere quiet.',
      })
      const { welcome, ...result } = await api('POST', 'travel/recommend', { mood: mood.state, text: style })
      assert.equal(result.status, 'ok')
      assert.ok(result.options.length > 0)
      for (const tool of ['recommendation_candidates', 'course_neighborhoods']) {
        assert.ok(result.retrieval.some(call => call.tool === tool && !call.failure))
      }
      const plan = await api('POST', 'plans', { option_id: result.options[0].option_id, style: 'P&J' })
      assert.ok(plan.owner_id === initial.user.id && plan.style === 'P&J')
      original ??= plan
      assert.ok(isDeepStrictEqual(await api('GET', 'plans/' + original.id), original))
      for (const section of ['options', 'related', 'discovery']) {
        for (const option of result[section]) delete option.option_id
      }
      assert.ok(isDeepStrictEqual(plan.course, result.options[0]))
      const saved = { ...plan }
      delete saved.id
      delete saved.created_at
      const stable = { mood, enMood, ...result, saved }
      baseline ??= stable
      const differences = Object.keys(stable).filter(key => !isDeepStrictEqual(stable[key], baseline[key]))
      evidence.push({ kind, empathy, english, welcome, differences,
        counts: [result.options.length, result.related.length, result.discovery.length],
        places: result.options.map(o => o.stop_ids), scores: result.options.map(o => o.personalization.score) })
    }
  } finally {
    await api('PATCH', 'me/profile', { mbti: null })
  }
  await writeFile(path.join(run, 'voice.json'), JSON.stringify(evidence, null, 2), { flag: 'wx' })
  assert.ok(evidence.every(row => !row.differences.length), '말투 변경이 다른 필드에 영향을 줬어요.')
  assert.equal(new Set(evidence.map(row => row.empathy)).size, 3)
  for (const key of ['empathy', 'english', 'welcome']) assert.ok(evidence[0][key] === evidence[3][key])
  return '기본·T·F·미입력 복원, 한영 공감, 동일 12축·추천·추가 후보·일정·근거·저장 계획 대조'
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

// 84.52% 동일 표시를 25번째 문항만 다르게 답한 합성 프로필로 재현한다.
const varied = phase==='handoff' ? i => i===24 ? 4 : 3 : i => (i * 3) % 5 + 1
const neutral = () => 3
const { child, origin } = await startServer()
let browser
let page
try {
  browser = await startBrowser()
  const context = await browser.newContext({ viewport: desktop, locale: 'ko-KR', hasTouch: friends || friendChat || expressions || phase==='handoff' })
  if (phase || friends || friendChat || expressions) await context.route('**/*', route => new URL(route.request().url()).origin === origin ||
    (phase==='visual' && route.request().resourceType()==='image' && new URL(route.request().url()).origin==='https://tong.visitkorea.or.kr')
    ? route.continue() : route.abort())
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
  await form.locator('#member-mbti').waitFor()
  assert.equal(await form.locator('#member-mbti option').count(), 17)
  assert.equal(await form.locator('#member-mbti').inputValue(), '')
  await layout(page)
  await capture(page, '02-desktop-register')
  await page.setViewportSize(mobile)
  await layout(page)
  await capture(page, '02-mobile-register')
  await form.getByLabel('닉네임', { exact: true }).fill('브라우저검증')
  await form.getByLabel('이메일', { exact: true }).fill(email)
  await form.getByLabel('비밀번호', { exact: true }).fill(password)
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password)
  await form.getByRole('button', { name: '회원가입', exact: true }).click()
  assert.equal(await form.locator('.member-issue').count(), 4)
  await action(page, 'English').click()
  await form.locator('#member-gender').selectOption('other')
  await form.locator('#member-age').fill('1.5')
  await form.locator('#member-country').fill('KR')
  await form.locator('#member-region').fill('서울')
  await action(page, 'Sign up').click()
  await form.locator('#age-issue').filter({ hasText: 'whole years' }).waitFor()
  await layout(page)
  await action(page, '한국어').click()
  await form.locator('#member-age').fill('30')
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password + 'x')
  await form.getByRole('button', { name: '회원가입', exact: true }).click()
  await form.getByRole('alert').filter({ hasText: '비밀번호 확인이 일치하지' }).waitFor()
  await form.getByLabel('비밀번호 확인', { exact: true }).fill(password)
  await form.getByRole('button', { name: '회원가입', exact: true }).click()

  const [first, second] = survey.questions
  await question(page, first.id).waitFor()
  await editProfile(page, origin)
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
  if (expressions) {
    const { verifyExpressions } = await import('./221_friend_expressions.mjs')
    notes.push(await verifyExpressions(page, { run, origin, desktop, mobile, login, logout }))
  }
  if (friendChat) {
    const { verifyFriendChat } = await import('./220_friend_chat.mjs')
    notes.push(await verifyFriendChat(page, { run, origin, desktop, mobile }))
  }
  if (friends) {
    const { verifyFriends } = await import('./215_travel_friend.mjs')
    notes.push(await verifyFriends(page, { project, run, desktop, mobile, login, logout, origin }))
  }
  if (phase) {
    const { verifyFinal } = await import('./075_travel_chat.mjs')
    notes.push(await verifyFinal(page, { phase, run, origin, desktop, mobile, login, logout }))
  }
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
  if (process.argv.includes('--voice')) notes.push(await verifyVoice(page, origin, initial))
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
    console.error('실패 화면', new URL(page.url()).hash.split('/')[0])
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
