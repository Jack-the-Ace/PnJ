// 역할: 격리 회원의 실제 대화 입력 → 서버 추천 → 선택한 계획의 세 안내를 화면과 응답에서 대조한다.
// [수업 기반] 09 MCP 연동/01 github_mcp_client.py 73~98행의 호출·오류 확인·반환 항목 순회.
// [PnJ 적용] 장애 복구와 취소한 요청의 지연에는 HTTP 503을 주입한다. 성공·사진·영업·경로는 실제 응답으로 확인한다.
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

const recommend = '/api/travel/recommend'
const moods = '/api/travel/mood'
const send = (page, name) => page.getByRole('button', { name, exact: true })
const link = (page, name) => page.getByRole('link', { name, exact: true })
const results = page => page.getByRole('region', { name: '개인맞춤 여행 추천' })

// 2026-12-11 금요일로 고정하면 날짜가 지난 뒤 운영 검증에 이르지 못한다.
// 한국 기준 다음 금요일부터 토·일요일을 고르며, 서버의 지난 날짜 검사는 그대로 사용한다.
const today = new Date(Date.now() + 9 * 3600000)
const dateFromFriday = delta => new Date(today.getTime() +
  (((5 - today.getUTCDay() + 7) % 7 || 7) + delta) * 86400000).toISOString().slice(0, 10)
const [friday, saturday, sunday, tuesday] = [0, 1, 2, 4].map(dateFromFriday)

function responseFor(page, pathname) {
  return page.waitForResponse(res => new URL(res.url()).pathname === pathname && res.request().method() === 'POST',
    { timeout: 180000 })
}

async function postFromScreen(page, pathname, act) {
  const [response] = await Promise.all([responseFor(page, pathname), act()])
  assert.equal(response.status(), 200)
  return { body: await response.json(), sent: response.request().postDataJSON() }
}

async function openConversation(page) {
  await link(page, '홈').click()
  await link(page, '미호와 여행 찾기').click()
  await page.getByText('오늘은 어떤 기분이에요? 편하게 이야기해 주세요.', { exact: true }).waitFor()
}

async function enterMood(page, text) {
  const editor = page.getByLabel('현재 기분', { exact: true })
  await editor.fill(text)
  const { body } = await postFromScreen(page, moods, () => editor.press('Enter'))
  assert.ok(body.empathy && body.state)
  await page.getByText(body.empathy, { exact: false }).waitFor()
  await page.getByText('여행은 언제부터 언제까지 가능하세요?', { exact: false }).waitFor()
  return body.state
}

async function capture(page, run, file) {
  // 전체 페이지의 가로 넘침을 수치로 확인한 뒤 캡처한다. 세로로 긴 대화 기록도 포함한다.
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), file)
  await page.screenshot({ path: path.join(run, file + '.png'), fullPage: true, animations: 'disabled' })
}

async function chooseDates(page, start, end, useEnter = false) {
  await page.getByLabel('시작일', { exact: true }).fill(start)
  const endInput = page.getByLabel('종료일', { exact: true })
  await endInput.fill(end)
  if (useEnter) await endInput.press('Enter')
  else await send(page, '날짜 확인').click()
  await page.getByLabel('원하는 여행 스타일', { exact: true }).waitFor()
}

async function compareCards(page, body) {
  const panel = results(page)
  await panel.waitFor()
  const cards = panel.locator(':scope > .chat-course-grid article[data-option]')
  assert.equal(await cards.count(), body.options.length)
  assert.ok(body.options.length > 0 && body.options.length <= 3)
  // 점수가 없는 후보는 측정값이 있는 후보 뒤에 온다. 동점을 허용하고 0점도 실제 수치로 비교한다.
  let previousScore = Infinity
  for (const { personalization: { score } } of body.options) {
    assert.ok(score === null || Number.isFinite(score), '코스의 적합도는 숫자 또는 미정')
    const current = score ?? -Infinity
    assert.ok(previousScore >= current, '추천 코스는 서버 적합도 내림차순')
    previousScore = current
  }
  assert.deepEqual(body.forecasts, [], '격리 브라우저 회귀는 외부 예보를 호출하지 않는다')
  assert.ok(body.retrieval.some(c => c.tool === 'recommendation_candidates' && !c.failure && c.count > 0))
  assert.ok(body.retrieval.some(c => c.tool === 'course_neighborhoods' && !c.failure))
  for (const [i, option] of body.options.entries()) {
    const card = cards.nth(i)
    const label = await card.innerText()
    assert.equal(option.rank, i + 1)
    assert.ok(label.includes('TOP ' + option.rank))
    assert.equal(await card.locator('.chat-fit strong').innerText(), fitLabel(option))
    if (option.match_reason) assert.ok(label.includes(option.match_reason))
    assert.ok(label.includes(option.concept))
    assert.ok(label.includes(option.personalization.profile_reason))
    assert.ok(label.includes(option.personalization.mood_reason))
    const stops = option.days.flatMap(day => day.stops)
    for (const { place } of stops) assert.ok(label.includes(place.name_ko), place.name_ko)
    assert.deepEqual(stops.map(s => s.place.id), option.stop_ids)
    for (const img of await card.locator('img').all()) {
      const src = await img.getAttribute('src')
      const verified = stops.find(({ place }) => place.image_url === src && place.image_license)
      assert.ok(verified, '카드에 연결한 대표사진의 장소·이용조건')
      assert.ok(label.includes(verified.place.image_license))
    }
    await card.getByRole('button', { name: 'TOP ' + option.rank + ' 코스 선택', exact: true }).waitFor()
  }
  assert.equal(await panel.locator('.chat-shortage').count(), body.options.length < 3 ? 1 : 0)
  assert.ok((await panel.locator('.chat-fit-note').innerText()).includes('알고리즘 점수'))
  const seen = new Set(body.options.flatMap(course => course.stop_ids))
  for (const [key, title] of [['related', '또 다른 선택'], ['discovery', '뜻밖의 발견']]) {
    const extra = body[key]
    assert.ok(Array.isArray(extra) && extra.length <= 2, title + '은 최대 두 코스')
    const region = panel.getByRole('region', { name: title, exact: true })
    assert.equal(await region.count(), extra.length ? 1 : 0)
    for (const course of extra) {
      for (const id of course.stop_ids) {
        assert.ok(!seen.has(id), title + '에 앞서 표시한 장소 중복: ' + id)
        seen.add(id)
      }
      const card = region.locator('article[data-option="' + course.option_id + '"]')
      assert.equal(await card.locator('.chat-fit strong').innerText(), fitLabel(course))
      assert.equal(await card.locator('.chat-rank').count(), 0)
      if (course.match_reason) assert.ok((await card.innerText()).includes(course.match_reason))
      const anchor = course.days.flatMap(day => day.stops).find(stop => stop.role === 'anchor')
      await card.getByRole('button', { name: title + ' · ' + anchor.place.name_ko + ' 코스 선택' }).waitFor()
    }
  }
  return cards
}

function fitLabel(course) {
  const score = course.personalization.score
  return score == null ? '미산출' : (score * 100).toFixed(2) + '%'
}

export async function verifyTravelChat(page, { origin, run, desktop, mobile, login, logout }) {
  const get = async url => {
    const response = await page.request.get(origin + url)
    assert.equal(response.status(), 200)
    return response.json()
  }
  const me = await get('/api/me')
  assert.equal(Object.keys(me.latest.scores).length, 12)
  if (process.argv.includes('--scope-only')) {
    // 11-V. 공감 문구와 별개로 전송한 상태 → 실제 추천 응답 → 화면 카드까지 같은 요청인지 확인한다.
    const checks = []
    for (const [view, size] of [['desktop', desktop], ['mobile', mobile]]) {
      await page.setViewportSize(size)
      await openConversation(page)
      const split = view === 'mobile'
      const mood = await enterMood(page, split ? '친구는 술을 마시고 싶어 해요.' : '오늘은 기분이 좋아요.')
      if (split) {
        assert.ok(mood.companions.some(x => x.person === '친구' && x.label === '음주'))
        assert.ok(!mood.desired.includes('음주'))
      }
      await send(page, '아직 미정').click()
      const style = page.getByLabel('원하는 여행 스타일', { exact: true })
      await style.fill(split ? '나는 오늘 안 마시고 싶어요. 춤은 추고 싶어요.' :
        '친구는 술을 마시고 싶지만 저는 안 마실래요. 춤추고 싶어요.')
      const { body } = await postFromScreen(page, recommend, () => style.press('Enter'))
      assert.equal(body.status, 'ok', body.message)
      assert.ok(body.state.desired.includes('춤') && !body.state.desired.includes('음주'))
      assert.ok(body.state.avoided.includes('음주'))
      assert.ok(body.retrieval.length > 0)
      await compareCards(page, body)
      await page.getByLabel('추가 여행 요청', {exact: true}).waitFor()
      await capture(page, run, 'scope-' + view)
      checks.push({ view, size, desired: body.state.desired, avoided: body.state.avoided,
        places: body.options.map(c => c.days.flatMap(d => d.stops.map(s => s.place.name_ko))),
        scores: body.options.map(c => c.personalization.score) })
    }
    await writeFile(path.join(run, 'scope.json'), JSON.stringify(checks, null, 2), 'utf8')
    return '동행인의 희망과 본인의 거절 구분 · 단일 및 여러 발화'
  }
  if (process.argv.includes('--refine-only')) {
    await verifyRefinements(page, run, desktop, mobile)
    return '추가 요청 브라우저 검사'
  }
  // 이미 완료한 36문항 프로필이 있는 회원이 다시 로그인한 시점부터 대화를 시작한다.
  await logout(page)
  await login(page, origin)
  await page.getByRole('heading', { name: '나를 위한 서울 여행', exact: true }).waitFor()
  const homeHeadings = await page.locator('main h2').allTextContents()
  assert.deepEqual(homeHeadings.sort(), ['나를 위한 서울 여행', '평소 성향 프로필'].sort())
  assert.equal(await page.locator('main a[href="#plans"]').count(), 0)
  await page.setViewportSize(desktop)
  await capture(page, run, '18-home-desktop')
  await openConversation(page)
  await capture(page, run, '19-mood-desktop')
  const mind = await enterMood(page, '오늘 많이 피곤해.')
  assert.ok(mind.emotions.includes('피로'))
  await page.getByText('천천히 이야기 나눠도 좋아요.', { exact: false }).waitFor()
  await capture(page, run, '20-dates-desktop')
  await page.getByLabel('시작일', { exact: true }).fill(saturday)
  await page.getByLabel('종료일', { exact: true }).fill(friday)
  await send(page, '날짜 확인').click()
  assert.equal(await page.getByLabel('원하는 여행 스타일', { exact: true }).isVisible(), false)
  await page.getByRole('alert').filter({ hasText: '종료일' }).waitFor()
  await chooseDates(page, saturday, saturday, true)
  await page.getByText('어떤 여행을 하고 싶으세요? 하고 싶은 일이나 피하고 싶은 것을 말씀해 주세요.', { exact: true }).waitFor()
  const editor = page.getByLabel('원하는 여행 스타일', { exact: true })
  const styleText = '전시를 보고 싶어.'
  await editor.fill(styleText)
  // 한글 조합 확정·줄바꿈을 전송으로 취급하면 사용자가 문장을 마치기 전에 추천이 시작된다.
  await editor.dispatchEvent('keydown', { key: 'Enter', code: 'Enter', isComposing: true, keyCode: 229 })
  await editor.press('Shift+Enter')
  assert.ok((await editor.inputValue()).includes('\n'))
  await editor.fill(styleText)
  await capture(page, run, '21-style-desktop')

  // 실제 발송 직전 오류 한 번을 따로 기록하고, 재시도에서는 같은 내용을 실제 서버로 전달한다.
  let failedPayload
  await page.route('**' + recommend, async route => {
    failedPayload = route.request().postDataJSON()
    await route.fulfill({ status: 503, json: { detail: '브라우저 검증용 일시 장애' } })
  }, { times: 1 })
  await editor.press('Enter')
  const waiting = page.getByText('잘 어울리는 여행을 찾고 있어요…', { exact: true })
  const retry = send(page, '다시 시도')
  await retry.waitFor()
  assert.equal(failedPayload.text, styleText)
  assert.equal(await editor.inputValue(), styleText)
  const calls = []
  const watch = req => {
    if (new URL(req.url()).pathname === recommend && req.method() === 'POST') calls.push(req)
  }
  page.on('request', watch)
  let pick
  const evidence = []
  function note(name, body) {
    function summary(o) {
      return { rank: o.rank, score: o.personalization.score, displayed: fitLabel(o), match_kind: o.match_kind,
        match_reason: o.match_reason, concept: o.concept, days: o.days.map(d => ({ date: d.date, stops: d.stops.map(s => s.place.name_ko) })),
        profile: o.personalization.profile_reason, mood: o.personalization.mood_reason }
    }
    evidence.push({ name, status: body.status, message: body.message, calls: body.retrieval,
      options: body.options.map(summary), related: (body.related || []).map(summary), discovery: (body.discovery || []).map(summary) })
  }
  try {
    const response = responseFor(page, recommend)
    await retry.click()
    await waiting.waitFor()
    await capture(page, run, '22-loading-desktop')
    // 대기 중 Enter를 다시 보내도 같은 추천 요청이 추가되지 않아야 한다.
    await page.keyboard.press('Enter')
    const replied = await response
    assert.deepEqual(replied.request().postDataJSON(), failedPayload)
    assert.equal(replied.status(), 200)
    const body = await replied.json()
    const cards = await compareCards(page, body)
    assert.equal(calls.length, 1)
    assert.deepEqual(failedPayload.mood, mind)
    assert.equal(failedPayload.start_date, saturday)
    assert.equal(failedPayload.end_date, saturday)
    assert.equal(body.options.length, 3)
    note('당일 전시 희망 · 503 이후 실제 성공', body)
    const bounds = await cards.evaluateAll(items => items.map(it => it.getBoundingClientRect().top))
    assert.ok(Math.max(...bounds) - Math.min(...bounds) <= 2, '세 추천 카드가 PC에서 같은 행')
    // 첫 화면에 실제로 사용한 사진이 아직 디코딩 중인 상태에서 캡처하지 않는다.
    for (const image of await cards.locator('img').all()) {
      await image.scrollIntoViewIfNeeded()
      await image.evaluate(node => node.decode())
    }
    assert.ok(await cards.locator('img').count(), '전시 사례의 권리 확인 대표사진')
    await page.evaluate(() => window.scrollTo(0, 0))
    await capture(page, run, '23-top3-desktop')
    await page.setViewportSize(mobile)
    await capture(page, run, '24-top3-mobile')
    assert.ok(body.related.length && body.discovery.length, '전시 요청의 연관·발견 영역이 각각 표시되어야 한다')
    const alternative = body.related[0]
    const selected = await postFromScreen(page, '/api/plans', () => page.getByRole('region', { name: '또 다른 선택', exact: true })
      .locator('[data-option="' + alternative.option_id + '"] button').click())
    assert.equal(selected.sent.option_id, alternative.option_id)
    pick = selected.body
    assert.deepEqual(pick.course.stop_ids, alternative.stop_ids)
    assert.ok(!JSON.stringify(pick.course).includes(styleText))
    await page.waitForURL('**/#plan/' + pick.id)
    for (const mode of ['P&J', 'P', 'J']) {
      if (mode !== 'P&J') await send(page, mode).click()
      const guide = page.locator('[data-guide="' + mode + '"]')
      await guide.first().waitFor()
      const actual = await get('/api/plans/' + pick.id)
      assert.equal(actual.style, mode)
      assert.equal(actual.version, pick.version)
      assert.deepEqual(actual.course, pick.course)
      assert.deepEqual(actual.progress, pick.progress)
    }
    assert.equal(calls.length, 1)
    evidence.push({ selection: '또 다른 선택', ids: pick.course.stop_ids, styles: ['P&J', 'P', 'J'], recommendationRequests: calls.length })
  } finally { page.off('request', watch) }
  await logout(page)
  await login(page, origin)
  await link(page, '마이페이지').click()
  await link(page, '저장한 여행').click()
  await page.locator('a[href="#plan/' + pick.id + '"]').click()
  await page.locator('[data-guide="J"]').first().waitFor()

  const other = await page.context().browser().newContext()
  try {
    const headers = { Origin: origin }
    const password = 'PnJ-browser-extra-2026'
    const created = await other.request.post(origin + '/api/register', { headers, data: { nickname: '검증동행',
      email: 'extra-' + Date.now() + '@example.com', password, password_confirm: password } })
    assert.equal(created.status(), 201)
    assert.equal((await other.request.get(origin + '/api/plans/' + pick.id)).status(), 404)
    assert.equal((await other.request.patch(origin + '/api/plans/' + pick.id + '/style', { headers, data: { style: 'P' } })).status(), 404)
    evidence.push({ selection: '또 다른 선택', relogin: 'J', otherMemberRead: 404, otherMemberWrite: 404 })
  } finally { await other.close() }

  await openConversation(page)
  await enterMood(page, '피곤해.')
  await send(page, '아직 미정').click()
  const blank = await postFromScreen(page, recommend, () => send(page, '스타일 생략').click())
  assert.ok(blank.sent.start_date == null && blank.sent.end_date == null)
  assert.equal(blank.sent.text, '')
  await compareCards(page, blank.body)
  assert.ok(blank.body.options.every(c => c.days.every(day => day.date == null)))
  note('기분만 입력 · 날짜 미정 · 스타일 생략', blank.body)

  await openConversation(page)
  await send(page, '기분 생략').click()
  await chooseDates(page, saturday, sunday)
  const several = await postFromScreen(page, recommend, () => send(page, '스타일 생략').click())
  await compareCards(page, several.body)
  for (const course of several.body.options) {
    assert.deepEqual(course.days.map(d => d.date), [saturday, sunday])
    assert.equal(new Set(course.stop_ids).size, course.stop_ids.length)
  }
  note('2일 코스 · 날짜별 서로 다른 방문지', several.body)
  await capture(page, run, '25-multiday-mobile')
  await openConversation(page)
  await send(page, '기분 생략').click()
  await chooseDates(page, saturday, tuesday)
  const over = await postFromScreen(page, recommend, () => send(page, '스타일 생략').click())
  assert.equal(over.body.status, 'unsupported')
  assert.equal(over.body.options.length, 0)
  await results(page).getByRole('status').filter({ hasText: over.body.message }).waitFor()
  note('4일 범위 안내', over.body)
  await openConversation(page)
  await enterMood(page, '설레.')
  await send(page, '아직 미정').click()
  await editor.fill('관악구에서 산책하고 싶어.')
  const district = await postFromScreen(page, recommend, () => editor.press('Enter'))
  await compareCards(page, district.body)
  for (const course of district.body.options) {
    const stops = course.days.flatMap(d => d.stops)
    assert.ok(stops.every(s => s.place.district === '관악구'))
    assert.ok(stops.some(s => s.place.activities.includes('산책')))
  }
  // 확충 전의 호수공원도 계속 조회되지만 산책 근거가 있는 새 공원도 TOP 3에 들 수 있다.
  assert.ok((await get('/api/courses/places')).places.some(p => p.id === 'kto:756594' && p.district === '관악구'))
  assert.ok(district.body.options.length > 0)
  note('관악구 산책 · 지역 안의 실제 근거', district.body)
  await send(page, '여행 스타일 수정').filter({ visible: true }).click()
  await editor.fill('관악구에서 춤을 추고 싶어. 술은 마시기 싫어.')
  const sparse = await postFromScreen(page, recommend, () => editor.press('Enter'))
  assert.ok(['ok', 'empty'].includes(sparse.body.status))
  if (sparse.body.options.length) {
    await compareCards(page, sparse.body)
    for (const course of [...sparse.body.options, ...sparse.body.related, ...sparse.body.discovery]) {
      assert.ok(course.days.flatMap(d => d.stops).every(s => s.place.district === '관악구' && !s.place.activities.includes('음주')))
    }
  }
  if (sparse.body.options.length < 3) await results(page).getByRole('button', { name: '희망 활동·지역 조정' }).waitFor()
  await results(page).getByRole('status').filter({ hasText: sparse.body.message }).waitFor()
  assert.deepEqual(sparse.sent.mood, district.sent.mood)
  note('스타일 정정 · 관악구 춤과 음주 회피', sparse.body)
  await openConversation(page)
  await send(page, '기분 생략').click()
  await send(page, '아직 미정').click()
  await editor.fill('술 없이 춤추고 싶어.')
  const sober = await postFromScreen(page, recommend, () => editor.press('Enter'))
  await compareCards(page, sober.body)
  assert.equal(sober.body.options.length, 3)
  const close = sober.body.options.filter(course => course.match_kind === 'nearby')
  assert.ok(close.length > 0 && close.every(c => c.match_reason), '직접 춤과 가까운 활동의 차이를 설명')
  for (const course of [...sober.body.options, ...sober.body.related, ...sober.body.discovery]) {
    assert.ok(course.days.flatMap(d => d.stops).every(s => !s.place.activities.includes('음주')))
  }
  await capture(page, run, '26-sober-alternative-mobile')
  note('술 없이 춤 · 직접 참여와 근접 경험', sober.body)
  await openConversation(page)
  await enterMood(page, '오늘 많이 피곤해.')
  await chooseDates(page, saturday, saturday)
  await editor.fill(styleText)
  const another = await postFromScreen(page, recommend, () => editor.press('Enter'))
  await compareCards(page, another.body)
  const surprise = another.body.discovery[0]
  assert.ok(surprise)
  const discovered = await postFromScreen(page, '/api/plans', () => page.getByRole('region', { name: '뜻밖의 발견', exact: true })
    .locator('[data-option="' + surprise.option_id + '"] button').click())
  assert.equal(discovered.sent.option_id, surprise.option_id)
  assert.deepEqual(discovered.body.course.stop_ids, surprise.stop_ids)
  await page.waitForURL('**/#plan/' + discovered.body.id)
  for (const mode of ['P&J', 'P', 'J']) {
    if (mode !== 'P&J') await send(page, mode).click()
    await page.locator('[data-guide="' + mode + '"]').first().waitFor()
    const current = await get('/api/plans/' + discovered.body.id)
    assert.equal(current.style, mode)
    assert.deepEqual(current.course, discovered.body.course)
    assert.equal(current.version, discovered.body.version)
  }
  evidence.push({ selection: '뜻밖의 발견', ids: surprise.stop_ids, styles: ['P&J', 'P', 'J'] })
  await openConversation(page)
  await enterMood(page, '설레.')
  await chooseDates(page, friday, saturday)
  await editor.fill('술을 마시며 춤추고 사람들과 어울리고 싶어.')
  const night = await postFromScreen(page, recommend, () => editor.press('Enter'))
  await compareCards(page, night.body)
  for (const option of night.body.options) {
    assert.equal(option.days.filter(day => day.free_day).length, 1)
    const core = option.days.flatMap(day => day.stops).find(stop => stop.role === 'anchor')
    assert.ok(['자유 댄스', '음주'].every(activity => core.place.activities.includes(activity)))
  }
  note('음주·춤·교류 · 밤 문화 방문과 자유 일정', night.body)
  const nightPick = await postFromScreen(page, '/api/plans', () => send(page, 'TOP 1 코스 선택').click())
  await page.waitForURL('**/#plan/' + nightPick.body.id)
  for (const mode of ['P&J', 'P', 'J']) {
    if (mode !== 'P&J') await send(page, mode).click()
    await page.locator('[data-guide="' + mode + '"]').first().waitFor()
    await page.getByText('자유 일정 · 정해 둔 방문 장소가 없어요.').waitFor()
  }
  assert.deepEqual((await get('/api/me')).latest, me.latest)
  await page.setViewportSize(mobile)
  await openConversation(page)
  const bilingual = await enterMood(page, "I'm tired but I want to dance.")
  assert.ok(bilingual.emotions.includes('피로') && bilingual.desired.includes('춤'))
  await page.getByText("dancing still appeals to you", { exact: false }).waitFor()
  await capture(page, run, '27-empathy-mobile-en')
  await verifyRefinements(page, run, desktop, mobile)
  assert.deepEqual((await get('/api/plans/' + pick.id)).course, pick.course)
  assert.deepEqual((await get('/api/me')).latest, me.latest)
  assert.ok(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  await writeFile(path.join(run, 'travel-chat-browser.json'), JSON.stringify(evidence, null, 2), 'utf8')
  await link(page, '홈').click()
  return '2개 홈 메뉴 → 미호 대화·공감·날짜 → 실제 MCP 개인화 TOP3 → 동일 계획 P/P&J/J, 재로그인 복원, 다일·날짜 미정·모의 503 재시도와 실제 성공'
}

async function verifyRefinements(page, run, desktop, mobile) {
  const box = page.getByRole('region', { name: '여행 추천 이어가기' })
  const field = page.getByLabel('추가 여행 요청', { exact: true })
  const rows = []
  async function follow(message, count) {
    await field.fill(message)
    const response = await postFromScreen(page, recommend, () => field.press('Enter'))
    assert.equal(response.sent.refinements.length, count)
    const body = response.body
    assert.equal(body.status, 'ok', body.message)
    await box.getByText(message, {exact:true}).waitFor()
    await compareCards(page, body)
    assert.equal(await field.inputValue(), '')
    rows.push({turn:count,dates:[body.start_date,body.end_date],scores:body.options.map(x=>x.personalization.score),
      days:body.options.map(x=>x.days.map(d=>({names:d.stops.map(s=>s.place.name_ko),lodging:d.lodging_request})))})
    return response
  }
  await page.setViewportSize(desktop)
  await openConversation(page)
  const state = await enterMood(page, '회사 일이 드디어 끝났어. 몸은 힘든데 기분은 홀가분하네.')
  await page.getByText('일을 마치고 나니 힘은 들어도 마음은 한결 가벼워지셨군요.',{exact:false}).waitFor()
  await chooseDates(page,saturday,saturday)
  const style = page.getByLabel('원하는 여행 스타일', {exact:true})
  await style.fill('전시를 보고 싶어요. 술은 피하고 싶어요.')
  const first = await postFromScreen(page,recommend,()=>style.press('Enter'))
  await compareCards(page,first.body)
  const text='전시는 그대로 두고 카페만 추가해 주세요.'
  await field.fill(text)
  const posts=[]
  const watch=req=>{ if(new URL(req.url()).pathname===recommend) posts.push(req) }
  page.on('request',watch)
  await field.dispatchEvent('keydown',{key:'Enter',isComposing:true,keyCode:229})
  await field.press('Shift+Enter')
  assert.equal(posts.length,0)
  await field.fill(text)
  await page.route('**'+recommend,r=>r.fulfill({status:503,json:{detail:'재추천 장애 시험'}}),{times:1})
  await field.press('Enter')
  await box.getByRole('alert').waitFor()
  assert.equal(await field.inputValue(),text)
  assert.equal(posts.length,1)
  // 첫 발송을 잡아 둔 사이 취소하고 다음 성공 뒤 늦은 오류가 새 결과를 덮지 않는지 확인한다.
  let release
  const waiting=new Promise(resolve=>{release=resolve})
  await page.route('**'+recommend,async r=>{
    await waiting
    await r.fulfill({status:503,json:{detail:'취소한 응답'}}).catch(()=>{})
  },{times:1})
  await field.fill('지연된 입력')
  await field.press('Enter')
  await send(page,'요청 취소').waitFor()
  await page.keyboard.press('Enter')
  await send(page,'요청 취소').click()
  const a=await follow(text,1)
  release()
  assert.equal(posts.length,3)
  page.off('request',watch)
  assert.deepEqual(a.sent.mood,state)
  assert.equal(a.sent.start_date,saturday)
  assert.equal(a.sent.end_date,saturday)
  assert.deepEqual(a.sent.refinements,[text])
  assert.ok(['전시','카페'].every(t=>a.body.state.desired.includes(t)))
  assert.ok(a.body.state.avoided.includes('음주'))
  // 음주 회피와 두 방문지 모두를 입증할 수 없는 때에는 보류 사유를 화면에 표시해야 한다.
  if (a.body.options.some(o=>!o.days.some(d=>d.stops.some(s=>s.place.activities.includes('카페'))))) {
    assert.ok(a.body.travel_notes.some(line=>line.includes('카페') && line.includes('보류')))
    await results(page).locator('.chat-notes').filter({hasText:'추가 방문은 보류'}).waitFor()
  }
  await box.scrollIntoViewIfNeeded()
  assert.equal(await page.getByRole('alert').count(),0)
  const b=await follow('카페만 취소해 주세요.',2)
  assert.deepEqual(b.body.state.desired,['전시'])
  assert.ok(b.body.state.avoided.includes('음주') && !b.body.state.avoided.includes('카페'))
  await page.locator('.chat-history summary').click()
  assert.deepEqual(await page.locator('.chat-turns li').allTextContents(),b.sent.refinements)
  await results(page).getByRole('button',{name:'여행 스타일 수정',exact:true}).click()
  await send(page,'2번째 추가 요청 빼기').click()
  assert.equal(await page.locator('.chat-turns li').count(),1)
  // 일반적인 '추가'가 실제로 두 활동이 들어 있는 경로를 만드는지도 별도 대화로 확인한다.
  await openConversation(page)
  await enterMood(page,'피곤해요.')
  await send(page,'아직 미정').click()
  await style.fill('전시를 보고 싶어요.')
  await postFromScreen(page,recommend,()=>style.press('Enter'))
  const linked=await follow(text,1)
  for(const option of linked.body.options) {
    const activities=option.days.flatMap(day=>day.stops.flatMap(stop=>stop.place.activities))
    assert.ok(['전시','미술 감상','박물관 탐방','역사'].some(t=>activities.includes(t))
      && activities.includes('카페'),JSON.stringify(activities))
  }
  assert.equal(linked.sent.start_date,null)
  await box.scrollIntoViewIfNeeded()
  await box.screenshot({path:path.join(run,'28-refinement-desktop.png')})
  await page.setViewportSize(mobile)
  await openConversation(page)
  await enterMood(page,'프로젝트가 끝나서 피곤하지만 활동적인 경험을 하고 싶어요.')
  await chooseDates(page,friday,saturday)
  await style.fill('밤늦게까지 술을 마시며 춤추고 싶어요. 예산 제한 없음. 지나치게 한산한 동네는 피하고 싶어요.')
  const night=await postFromScreen(page,recommend,()=>style.press('Enter'))
  await compareCards(page,night.body)
  const stay=await follow('그 근처에 호텔도 함께 추천해 주세요.',1)
  assert.ok(stay.body.options.every(o=>o.days[0].lodging_request?.status==='unverified' && o.days[1].free_day))
  const days=await follow('첫날 밤에 클럽을 가고 둘째 날은 쉬고 싶어요.',2)
  assert.ok(days.body.options.every(o=>o.days[0].lodging_request?.kind==='호텔'))
  assert.ok(days.body.options.every(o=>o.days[0].stops.length && o.days[1].stops.length))
  await box.scrollIntoViewIfNeeded()
  await box.screenshot({path:path.join(run,'29-refinement-mobile.png')})
  await capture(page,run,'30-night-mobile')
  const saved=await postFromScreen(page,'/api/plans',()=>send(page,'TOP 1 코스 선택').click())
  await page.waitForURL('**/#plan/'+saved.body.id)
  for (const mode of ['P&J','P','J']) {
    if(mode!=='P&J') await send(page,mode).click()
    await page.locator('[data-guide="'+mode+'"]').first().waitFor()
    await page.getByLabel('숙박 희망',{exact:true}).waitFor()
    const plan=await (await page.request.get(new URL('/api/plans/'+saved.body.id,page.url()).href)).json()
    assert.deepEqual(plan.course,saved.body.course)
    assert.equal(plan.style,mode)
  }
  assert.ok(!JSON.stringify(saved.body.course).includes(days.sent.refinements[1]))
  await writeFile(path.join(run,'refinements.json'),JSON.stringify(rows,null,2),'utf8')
  assert.ok(await page.evaluate(()=>!localStorage.length && !sessionStorage.length))
  await link(page,'홈').click()
}
