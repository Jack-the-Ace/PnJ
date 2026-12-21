// 역할: 014의 격리 회원으로 장소·행사 조회와 개인화 추천 서버 응답을 실제 브라우저에 대조한다.
// [수업 기반] 09 MCP 연동/01 github_mcp_client.py 81~98행의 응답 확인과 항목 순회.
// 입력은 소량 확보한 정제 관광 자료와 실제 HTTP 응답이다. 모의 응답 없이 화면 캡처·검증 결과를 남긴다.
import { placeKind, placeLabel } from '../src/218_place_kind.js'
import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'

// 원천 주소와 브라우저가 실제 읽는 로컬 캐시의 주소를 구분하고 장소 ID·사진 출처·표시 권리를 함께 대조한다.
const library = JSON.parse(await readFile(new URL('../src/180_place_photos.json',import.meta.url),'utf8')).photos
async function verifyPhoto(card,original) {
  const local = library[original.id]
  const frame = card.locator('figure.place-view')
  assert.equal(await frame.getAttribute('data-id'),original.id)
  const src = local ? '/api/place-photos/'+local.file :
    original.image_license && original.image_credit && original.image_url?.startsWith('https://tong.visitkorea.or.kr/') ? original.image_url : ''
  await frame.scrollIntoViewIfNeeded()
  await frame.locator('xpath=self::*[@data-stage!="loading"]').waitFor()
  const photo = frame.locator('img')
  await photo.evaluate(el=>el.decode())
  assert.equal(await frame.locator('a.place-frame').getAttribute('href'), await card.locator('.place-search').getAttribute('href'))
  if(src) {
    assert.equal(await photo.count(),1)
    assert.equal(await photo.getAttribute('src'),src)
    const source = frame.locator('figcaption a')
    assert.equal(await source.getAttribute('href'),local?.url || original.image_url)
    const caption=await source.innerText()
    assert.ok(caption.includes(local?.credit || original.image_credit) && caption.includes(local?.license || original.image_license))
  } else {
    assert.equal(await frame.getAttribute('data-kind'),'illustration')
    assert.equal(await frame.locator('figcaption a').count(),0)
    const type = placeKind(original)
    if (type==='일반음식점') assert.ok(original.category==='일반음식점' || original.activities?.includes('식사'))
    // 저장 파일명과 화면의 대표 업종명은 다를 수 있다. 정확한 문구·확장자 대조는 219에서 따로 한다.
    assert.equal(await photo.getAttribute('alt'),placeLabel(type)+' 대표 일러스트')
  }
}

// 053이 두 카탈로그에 합치는 관악구·서울 일반·야간 보완본도 실제 ID·출처 비교에 포함한다.
async function publicRows(project, catalogueFile) {
  const sources = ['data/processed/tourism/' + catalogueFile, 'backend/077_gwanak_places.json',
    'backend/079_seoul_places.json', 'backend/080_nightlife_places.json', 'backend/084_tourism_update.json']
  const catalogues = await Promise.all(sources.map(file => readFile(path.join(project, file), 'utf8')))
  // 089로 정제한 상세 후보는 배치 실행 시 생기며, 기본 장소 목록은 추천 대조에 쓰지 않는다.
  try { catalogues.push(await readFile(path.join(project, 'data/processed/tourism/bulk-recommendations.json'), 'utf8')) }
  catch (error) { if (error.code !== 'ENOENT') throw error }
  return catalogues.flatMap(raw => JSON.parse(raw.replace(/^\uFEFF/, '')).places)
}

async function submit(page) {
  const [response] = await Promise.all([
    page.waitForResponse(res => new URL(res.url()).pathname === '/api/tourism/search' && res.request().method() === 'POST', { timeout: 70000 }),
    page.getByRole('button', { name: '후보 조회' }).click(),
  ])
  assert.equal(response.status(), 200)
  const result = await response.json()
  await page.getByRole('region', { name: '관광 조회 결과' }).waitFor()
  assert.ok(['ok', 'empty'].includes(result.status), '관광 결과: ' + result.message)
  assert.ok(result.tool, '실제로 호출한 MCP 도구 이름')
  return { sent: response.request().postDataJSON(), result }
}

// API와 저장 자료 양쪽에서 나온 이름·근거·날짜를 대조한다. 화면 문구만으로 조회 성공을 판정하지 않는다.
async function verifyPlaces(page, result, catalogue) {
  assert.equal(result.status, 'ok', result.message)
  assert.ok(result.places.length >= 1 && result.places.length <= 3)
  const cards = page.locator('[data-place-id]')
  assert.equal(await cards.count(), result.places.length)
  for (const [index, place] of result.places.entries()) {
    const original = catalogue.find(row => row.id === place.id)
    assert.ok(original, '정제 원본 레코드 ' + place.id)
    assert.equal(original.name_ko, place.name_ko)
    const card = cards.nth(index)
    assert.equal(await card.getAttribute('data-place-id'), place.id)
    await card.getByRole('heading', { name: place.name_ko, exact: true }).waitFor()
    assert.ok((await card.innerText()).includes(place.reason), '실제 선택 근거')
    const source = card.locator('footer')
    assert.ok((await source.innerText()).includes(place.source), '조회 출처')
    assert.equal(await source.getByRole('link', { name: /자료 출처/ }).getAttribute('href'), new URL(original.source_url).href)
    if (original.operator_url && new URL(original.operator_url).href !== new URL(original.source_url).href) {
      assert.equal(await source.getByRole('link', { name: /운영기관 안내/ }).getAttribute('href'), new URL(original.operator_url).href)
    }
    assert.equal(await source.locator('time').getAttribute('datetime'), place.retrieved_at)
    await verifyPhoto(card,original)
    if (!place.hours) assert.match(await card.getByText('운영시간', { exact: true }).locator('..').innerText(), /확인 필요/)
    if (!place.cost_verified) assert.match(await card.getByText('이용요금', { exact: true }).locator('..').innerText(), /확인 필요/)
  }
}

export async function verifyTourism(page, { project, run, mobile, desktop }) {
  const catalogue = await publicRows(project, 'places.json')
  const knownPlace = catalogue.find(row => row.kind !== 'event' && row.district)
  const knownEvent = catalogue.find(row => row.kind === 'event' && row.district && row.event_start && row.event_end)
  assert.ok(knownPlace && knownEvent, '실제 장소와 지역·기간이 확인된 행사가 필요합니다.')
  await page.goto(new URL('#tourism', page.url()).href)
  await page.getByRole('heading', { name: '서울 관광 후보 찾기' }).waitFor()
  const reuse = page.getByRole('checkbox', { name: '오늘의 마음에서 정리한 조건 사용' })
  assert.equal(await reuse.isChecked(), false)
  await page.getByLabel('조회 대상').selectOption('place')
  await page.getByLabel('자치구').selectOption(knownPlace.district)
  const places = await submit(page)
  assert.equal(places.sent.previous, undefined)
  await verifyPlaces(page, places.result, catalogue)
  assert.ok(places.result.places.every(row => row.kind !== 'event' && row.district === knownPlace.district))
  await page.setViewportSize(desktop)
  const photo = page.locator('[data-place-id] img').first()
  if (await photo.count()) {
    await photo.scrollIntoViewIfNeeded()
    await page.waitForFunction(() => {
      const image = document.querySelector('[data-place-id] img')
      return image?.complete && image.naturalWidth > 0
    })
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  await page.screenshot({ path: path.join(run, '12-desktop-tourism.png'), fullPage: true })

  await page.setViewportSize(mobile)
  await page.getByLabel('조회 대상').selectOption('event')
  await page.getByLabel('자치구').selectOption(knownEvent.district)
  await page.getByLabel('방문 날짜').fill(knownEvent.event_start)
  const events = await submit(page)
  await verifyPlaces(page, events.result, catalogue)
  assert.ok(events.result.places.every(row => row.kind === 'event' && row.district === knownEvent.district
    && row.event_start <= knownEvent.event_start && row.event_end >= knownEvent.event_start))
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
  assert.ok(overflow <= 1, '모바일 가로 넘침 ' + overflow)
  await page.screenshot({ path: path.join(run, '13-mobile-event.png'), fullPage: true })
  await page.getByLabel('방문 날짜').fill('2125-10-12')
  const empty = await submit(page)
  assert.equal(empty.result.status, 'empty')
  assert.equal(await page.locator('[data-place-id]').count(), 0)
  await page.getByRole('heading', { name: '조건에 맞는 후보가 없어요' }).waitFor()

  await page.getByRole('link', { name: '홈', exact: true }).click()
  await page.goto(new URL('#mind', page.url()).href)
  await page.getByLabel('지금의 마음과 여행 희망').fill('색다른 전시를 보고 싶어.')
  await page.getByRole('button', { name: '해석하기', exact: true }).click()
  await page.getByRole('link', { name: '이 조건으로 관광 후보 찾기' }).click()
  assert.equal(await reuse.isChecked(), true)
  const fromMind = await submit(page)
  assert.equal(fromMind.sent.text, '')
  assert.ok(fromMind.sent.previous.desired.includes('전시'))
  await verifyPlaces(page, fromMind.result, catalogue)
  assert.ok(fromMind.result.places.every(row => row.activities.includes('전시')), '해석한 실제 활동이 모든 후보에 있어야 함')
  assert.ok(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  await page.reload()
  await page.getByRole('heading', { name: '서울 관광 후보 찾기' }).waitFor()
  assert.equal(await reuse.count(), 0)
  await page.getByRole('link', { name: '홈', exact: true }).click()
  return `관광 장소 ${places.result.places.length}건(${places.result.tool}), 행사 ${events.result.places.length}건(${events.result.tool}), 빈 결과 및 명시적 전시 희망에 대한 후보 ${fromMind.result.places.length}건 확인`
}

// [PnJ 적용] 추천 요청, 서버가 받은 MCP 결과, 화면에 표시된 장소를 차례로 연결해 확인한다.
async function getRecommendations(page, button) {
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/recommendations'
      && r.request().method() === 'POST', { timeout: 90000 }),
    page.getByRole('button', { name: button, exact: true }).click(),
  ])
  assert.equal(response.status(), 200)
  const result = await response.json()
  await page.getByRole('region', { name: '개인화 추천 결과' }).waitFor()
  assert.equal(result.status, 'ok', result.message)
  assert.ok(result.profile_used, '36문항이 끝난 회원 본인의 평소 성향을 서버에서 읽어야 한다.')
  assert.ok(result.retrieval.some(call => call.tool === 'recommendation_candidates' && !call.failure && call.count > 0))
  return { sent: response.request().postDataJSON(), result }
}

async function verifyRecommendationCards(page, result, catalogue) {
  const cards = page.locator('[data-recommendation-id]')
  assert.ok(result.recommendations.length > 0 && result.recommendations.length <= 3)
  assert.equal(await cards.count(), result.recommendations.length)
  for (const [index, rec] of result.recommendations.entries()) {
    const card = cards.nth(index)
    const place = rec.place
    const original = catalogue.find(p => p.id === place.id)
    assert.ok(original, '추천 원천 레코드')
    assert.equal(await card.getAttribute('data-recommendation-id'), place.id)
    assert.equal(rec.rank, index + 1)
    await card.getByText(rec.rank + '순위', { exact: true }).waitFor()
    await card.getByRole('heading', { name: rec.concept, exact: true }).waitFor()
    await card.getByText('방문 1', { exact: true }).waitFor()
    await card.getByText(original.name_ko, { exact: true }).first().waitFor()
    assert.equal(rec.plan.kind, 'single_place')
    assert.deepEqual(rec.plan.stop_ids, [place.id])
    const display = await card.innerText()
    for (const reason of [...rec.reasons, ...rec.profile_reasons, ...rec.checks]) assert.ok(display.includes(reason), reason)
    if (rec.conditional) assert.ok(display.includes('조건 확인 후 방문'))
    if (place.reservation) assert.ok(display.includes(place.reservation), '예약·참가 조건')
    if (!place.cost_verified) assert.match(await card.getByText('이용요금', { exact: true }).locator('..').innerText(), /확인 필요/)
    if (!place.hours) assert.match(await card.getByText('운영시간', { exact: true }).locator('..').innerText(), /확인 필요/)
    assert.equal(new URL(await card.getByRole('link', { name: /자료 출처/ }).getAttribute('href')).href,
      new URL(original.source_url).href)
    assert.equal(await card.locator('time').getAttribute('datetime'), original.retrieved_at)
    await verifyPhoto(card,original)
  }
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  assert.ok(overflow <= 1, '추천 화면 가로 넘침 ' + overflow)
}

export async function verifyRecommendations(page, { project, run, mobile, desktop }) {
  const catalogue = await publicRows(project, 'recommendations.json')
  const origin = new URL(page.url()).origin
  const endpoint = origin + '/api/recommendations'
  const anonymous = await page.context().browser().newContext()
  try {
    assert.equal((await anonymous.request.post(endpoint, { headers: { Origin: origin }, data: { text: '' } })).status(), 401)
    assert.equal((await page.request.post(endpoint, { headers: { Origin: 'https://unrelated.invalid' },
      data: { text: '' } })).status(), 403)
  } finally { await anonymous.close() }

  const profile = (await (await page.request.get(origin + '/api/me')).json()).latest
  const home = page.getByRole('link', { name: '홈', exact: true })
  const input = page.getByLabel('지금의 마음과 여행 희망')
  const prompt = '춤은 추고 싶지만 술은 마시기 싫어.'
  await page.setViewportSize(mobile)
  await page.goto(origin + '/#mind')
  await input.fill(prompt)
  const dance = await getRecommendations(page, '바로 여행 경험 추천받기')
  assert.deepEqual(dance.sent, { text: prompt })
  assert.equal(await input.inputValue(), '')
  assert.ok(dance.result.mind.avoided.includes('음주'))
  assert.ok(dance.result.recommendations.every(r => r.place.activities.includes('춤')
    && r.place.activities.includes('음주 없는 활동')))
  await verifyRecommendationCards(page, dance.result, catalogue)
  await page.screenshot({ path: path.join(run, '14-mobile-recommendations.png'), fullPage: true })

  await input.fill('전시를 보고 싶어.')
  await page.getByRole('button', { name: '해석하기', exact: true }).click()
  await page.getByRole('link', { name: '이 항목으로 개인화 추천받기' }).click()
  const previous = page.getByRole('checkbox', { name: '오늘의 마음에서 정리한 항목 사용' })
  assert.equal(await previous.isChecked(), true)
  await page.setViewportSize(desktop)
  const exhibit = await getRecommendations(page, '여행 경험 추천받기')
  assert.equal(exhibit.sent.text, '')
  assert.ok(exhibit.sent.previous.desired.includes('전시'))
  assert.ok(exhibit.result.recommendations.every(r => r.place.activities.includes('전시')))
  await verifyRecommendationCards(page, exhibit.result, catalogue)
  const photo = page.locator('[data-recommendation-id] img').first()
  if (await photo.count()) {
    await photo.scrollIntoViewIfNeeded()
    await page.waitForFunction(() => {
      const img = document.querySelector('[data-recommendation-id] img')
      return img.complete && img.naturalWidth > 0
    })
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  await page.screenshot({ path: path.join(run, '15-desktop-recommendations.png'), fullPage: true })

  await home.click()
  await page.goto(origin + '/#recommend')
  assert.equal(await previous.count(), 0, '홈에서 새 추천을 열면 이전 요청을 자동 적용하지 않는다.')
  const blank = await getRecommendations(page, '여행 경험 추천받기')
  assert.deepEqual(blank.sent, { text: '' })
  assert.deepEqual(blank.result.mind.emotions, [])
  assert.deepEqual(blank.result.mind.desired, [])
  await verifyRecommendationCards(page, blank.result, catalogue)
  const latest = (await (await page.request.get(origin + '/api/me')).json()).latest
  assert.deepEqual(latest, profile)
  assert.ok(await page.evaluate(() => !localStorage.length && !sessionStorage.length))
  const evidence = [dance, exhibit, blank].map(({ result }, i) => ({
    scenario: ['오늘의 마음에서 춤·음주 회피 직접 추천', '명시적으로 재사용한 전시 희망', '홈에서 공란 추천'][i],
    calls: result.retrieval, places: result.recommendations.map(r => ({ id: r.place.id, name: r.place.name_ko,
      rank: r.rank, conditional: r.conditional, photo: Boolean(r.place.image_url) })),
  }))
  await writeFile(path.join(run, 'recommendation-browser.json'), JSON.stringify(evidence, null, 2), 'utf8')
  await home.click()
  return '추천 화면 3경로(춤·음주 회피, 이전 전시 희망, 공란), 실제 MCP 도구·순위·사진 권리·비용·조건·장소 ID·성향 보존, 미로그인 401·다른 Origin 403 확인'
}
