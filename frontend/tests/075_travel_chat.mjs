// 역할: 격리 회원의 실제 대화 입력 → 서버 추천 → 선택한 계획의 세 안내를 화면과 응답에서 대조한다.
// [수업 기반] 09 MCP 연동/01 github_mcp_client.py 73~98행의 호출·오류 확인·반환 항목 순회.
// [PnJ 적용] 장애 복구만 HTTP 503을 한 번 주입한다. 성공·사진·영업·경로는 실제 응답으로 확인한다.
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

const recommend = '/api/travel/recommend'
const moods = '/api/travel/mood'
const send = (page, name) => page.getByRole('button', { name, exact: true })
const link = (page, name) => page.getByRole('link', { name, exact: true })
const results = page => page.getByRole('region', { name: '개인맞춤 여행 추천' })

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
  await page.getByText('오늘은 어떤 기분이야? 편하게 이야기해 줘!', { exact: true }).waitFor()
}

async function enterMood(page, text) {
  const editor = page.getByLabel('현재 기분', { exact: true })
  await editor.fill(text)
  const { body } = await postFromScreen(page, moods, () => editor.press('Enter'))
  assert.ok(body.empathy && body.state)
  await page.getByText(body.empathy, { exact: false }).waitFor()
  await page.getByText('여행을 떠난다면 언제부터 언제까지 가능해?', { exact: false }).waitFor()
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
  const cards = panel.locator('article[data-option]')
  assert.equal(await cards.count(), body.options.length)
  assert.ok(body.options.length > 0 && body.options.length <= 3)
  assert.ok(body.retrieval.some(c => c.tool === 'recommendation_candidates' && !c.failure && c.count > 0))
  assert.ok(body.retrieval.some(c => c.tool === 'course_neighborhoods' && !c.failure))
  for (const [i, option] of body.options.entries()) {
    const card = cards.nth(i)
    const label = await card.innerText()
    assert.equal(option.rank, i + 1)
    assert.ok(label.includes('TOP ' + option.rank))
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
  return cards
}

export async function verifyTravelChat(page, { origin, run, desktop, mobile, login, logout }) {
  const get = async url => {
    const response = await page.request.get(origin + url)
    assert.equal(response.status(), 200)
    return response.json()
  }
  const me = await get('/api/me')
  assert.equal(Object.keys(me.latest.scores).length, 12)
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
  await capture(page, run, '20-dates-desktop')
  await page.getByLabel('시작일', { exact: true }).fill('2026-12-12')
  await page.getByLabel('종료일', { exact: true }).fill('2026-12-11')
  await send(page, '날짜 확인').click()
  assert.equal(await page.getByLabel('원하는 여행 스타일', { exact: true }).isVisible(), false)
  await page.getByRole('alert').filter({ hasText: '종료일' }).waitFor()
  await chooseDates(page, '2026-12-12', '2026-12-12', true)
  await page.getByText('원하는 여행 스타일에 대해 구체적으로 말해봐!', { exact: true }).waitFor()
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
  const waiting = page.getByText('너에게 어울리는 여행을 찾고 있어...', { exact: true })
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
    evidence.push({ name, status: body.status, message: body.message, calls: body.retrieval,
      options: body.options.map(o => ({ rank: o.rank, concept: o.concept, days: o.days.map(d => ({ date: d.date,
        stops: d.stops.map(s => s.place.name_ko) })), profile: o.personalization.profile_reason, mood: o.personalization.mood_reason })) })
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
    assert.equal(failedPayload.start_date, '2026-12-12')
    assert.equal(failedPayload.end_date, '2026-12-12')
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
    const selected = await postFromScreen(page, '/api/plans', () => send(page, 'TOP 1 코스 선택').click())
    assert.equal(selected.sent.option_id, body.options[0].option_id)
    pick = selected.body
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
  } finally { page.off('request', watch) }
  await logout(page)
  await login(page, origin)
  await link(page, '마이페이지').click()
  await link(page, '저장한 여행').click()
  await page.locator('a[href="#plan/' + pick.id + '"]').click()
  await page.locator('[data-guide="J"]').first().waitFor()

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
  await chooseDates(page, '2026-12-12', '2026-12-13')
  const several = await postFromScreen(page, recommend, () => send(page, '스타일 생략').click())
  await compareCards(page, several.body)
  for (const course of several.body.options) {
    assert.deepEqual(course.days.map(d => d.date), ['2026-12-12', '2026-12-13'])
    assert.equal(new Set(course.stop_ids).size, course.stop_ids.length)
  }
  note('2일 코스 · 날짜별 서로 다른 방문지', several.body)
  await capture(page, run, '25-multiday-mobile')
  await openConversation(page)
  await send(page, '기분 생략').click()
  await chooseDates(page, '2026-12-12', '2026-12-15')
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
  assert.ok(district.body.options.some(c => c.stop_ids.includes('kto:756594')))
  note('관악구 산책 · 지역 안의 실제 근거', district.body)
  await send(page, '여행 스타일 수정').filter({ visible: true }).click()
  await editor.fill('관악구에서 춤을 추고 싶어. 술은 마시기 싫어.')
  const sparse = await postFromScreen(page, recommend, () => editor.press('Enter'))
  assert.equal(sparse.body.status, 'empty')
  assert.equal(sparse.body.options.length, 0)
  await results(page).getByRole('status').filter({ hasText: sparse.body.message }).waitFor()
  assert.deepEqual(sparse.sent.mood, district.sent.mood)
  note('스타일 정정 · 관악구 춤과 음주 회피 · 적합한 후보 없음', sparse.body)
  assert.deepEqual((await get('/api/me')).latest, me.latest)
  assert.ok(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  await writeFile(path.join(run, 'travel-chat-browser.json'), JSON.stringify(evidence, null, 2), 'utf8')
  await link(page, '홈').click()
  return '2개 홈 메뉴 → 미호 대화·공감·날짜 → 실제 MCP 개인화 TOP3 → 동일 계획 P/P&J/J, 재로그인 복원, 다일·날짜 미정·모의 503 재시도와 실제 성공'
}
