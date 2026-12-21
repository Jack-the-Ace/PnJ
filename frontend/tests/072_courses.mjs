// 역할: 014의 격리 회원·실제 브라우저에서 입력 → MCP 코스 → 세 안내 → 저장·재로그인을 검증한다.
// [수업 기반] 09/01 github_mcp_client.py 81~98행처럼 오류를 먼저 확인하고 반환한 실제 장소를 순회한다.
// [추가 개념] 서버 계획의 불변 부분과 화면 순서를 대조해 스타일 전환으로 일정을 다시 만드는 회귀를 잡는다.
import {applyMode} from './243_trip_modes.mjs'
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

async function actionResponse(page, path, method, name) {
  const [res] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === path && r.request().method() === method, { timeout: 90000 }),
    page.getByRole('button', { name, exact: true }).click(),
  ])
  assert.equal(res.status(), 200, path + ' (' + res.status() + ')')
  return { sent: res.request().postDataJSON(), body: await res.json() }
}

async function checkWidth(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  assert.ok(overflow <= 1, '가로 넘침 ' + overflow + 'px')
}

export async function verifyCourses(page, { origin, run, desktop, mobile, login, logout }) {
  const get = async path => {
    const response = await page.request.get(origin + path)
    assert.equal(response.status(), 200)
    return response.json()
  }
  const home = page.getByRole('link', { name: '홈', exact: true })
  const link = name => page.getByRole('link', { name, exact: true })
  const profile = (await get('/api/me')).latest
  const snapshots = []
  async function propose(name, scenario) {
    const result = await actionResponse(page, '/api/courses/propose', 'POST', name)
    const region = page.getByRole('region', { name: '여행 코스 후보' })
    await region.waitFor()
    assert.ok((await region.innerText()).includes(result.body.message))
    assert.equal(await region.locator('[data-option]').count(), result.body.options.length)
    assert.ok(result.body.options.length <= 3)
    snapshots.push({ scenario, status: result.body.status, message: result.body.message, calls: result.body.retrieval,
      courses: result.body.options.map(c => ({ places: c.days[0].stops.map(s => s.place.name_ko), timing: c.timing_status, fixed: c.fixed })) })
    return result
  }
  await page.setViewportSize(mobile)
  await page.goto(origin + '/#mind')
  await page.getByLabel('지금의 마음과 여행 희망').fill('오늘은 피곤해.')
  const mood = await propose('바로 여행 코스 찾기', '마음만 입력')
  assert.deepEqual(mood.sent, { text: '오늘은 피곤해.' })
  assert.equal(mood.body.status, 'ok')
  assert.ok(mood.body.options.every(c => c.date === null && c.start_time === null))
  assert.ok(mood.body.retrieval.some(call => call.tool === 'course_neighborhoods' && !call.failure))
  await page.getByLabel('지금의 마음과 여행 희망').fill('전시를 보고 싶어.')
  await page.getByRole('button', { name: '해석하기', exact: true }).click()
  await link('이 마음으로 코스 구성하기').click()
  await page.getByRole('heading', { name: '여행 코스 찾기', exact: true }).waitFor()
  assert.equal(await page.getByLabel('직전 해석 함께 쓰기').isChecked(), true)
  const previous = await propose('코스 조회하기', '구조화된 전시 희망 재사용')
  assert.ok(previous.sent.previous.desired.includes('전시'))
  assert.equal(previous.sent.text, '')
  await home.click()
  await page.goto(origin + '/#courses')
  await page.getByRole('heading', { name: '여행 코스 찾기', exact: true }).waitFor()
  assert.equal(await page.getByLabel('직전 해석 함께 쓰기').isChecked(), false)
  const wish = page.getByLabel('오늘의 마음과 하고 싶은 일')
  await wish.fill('덕수궁에 가고 싶어.')
  await page.locator('summary').filter({ hasText: '예약 조건' }).click()
  const knownId = 'kto:126509'
  await page.getByLabel('여행 날짜').fill('2026-12-11')
  await page.getByLabel('출발 시각').fill('10:00')
  await page.getByLabel('출발 장소').selectOption(knownId)
  await page.getByLabel('이미 예약한 장소').selectOption(knownId)
  await page.getByLabel('고정 예약 시각').fill('10:30')
  const multi = await propose('코스 조회하기', '금요일 덕수궁 고정 약속')
  const chosen = multi.body.options.find(c => c.stop_ids.length > 1 && c.days[0].legs.some(l => l.status === 'route_estimate'))
  assert.ok(chosen, multi.body.message + ' / ' + JSON.stringify(multi.body.options.map(c => c.stop_ids)))
  assert.deepEqual(chosen.fixed, [{ place_id: knownId, time: '10:30' }])
  await checkWidth(page)
  await page.screenshot({ path: path.join(run, '16-mobile-course-options.png'), fullPage: true })
  const saved = await actionResponse(page, '/api/plans', 'POST', (multi.body.options.indexOf(chosen) + 1) + '번 코스 저장하고 열기')
  assert.deepEqual(saved.sent, { option_id: chosen.option_id, style: 'J' })
  const plan = saved.body
  const persisted = '/api/plans/' + plan.id
  await page.waitForURL('**/#plan/' + plan.id)
  let recalculations = 0
  const observe = req => { if (/\/api\/(recommendations|courses\/propose)$/.test(req.url())) recalculations++ }
  page.on('request', observe)
  try {
    for (const [mode, filename] of [['P&J', 'balance'], ['P', 'free'], ['J', 'detail']]) {
      const same=await applyMode(page,mode)
      const guide = page.locator('[data-guide="' + mode + '"]')
      await guide.waitFor()
      assert.deepEqual(await get(persisted),plan)
      assert.equal(same.style, mode)
      assert.equal(same.id, plan.id)
      assert.equal(same.version,plan.version)
      const ids=same.course.stop_ids
      assert.ok(ids.includes(knownId))
      assert.deepEqual([...ids,...same.course.days.flatMap(d=>d.optional_stops.map(s=>s.place.id))].sort(),[...chosen.stop_ids].sort())
      if(mode==='J')assert.deepEqual(same.course,plan.course)
      if(mode==='P')assert.deepEqual(ids,[knownId])
      assert.deepEqual(same.course.fixed,plan.course.fixed)
      assert.deepEqual(same.progress,{...plan.progress,visits:Object.fromEntries(ids.map(id=>[id,'pending']))})
      assert.deepEqual(await guide.locator('[data-stop-id]').evaluateAll(nodes => nodes.map(el => el.dataset.stopId)), ids)
      // 약도는 세 스타일에 공통인 날짜 영역으로 이동했다. 조작 가능한 핀과 실제 일정을 함께 확인한다.
      const route=page.locator('.guide-schedule > section > details.mode-map[open]')
      const scene=route.getByRole('group', { name:'북쪽이 위인 방문 순서 약도' })
      await scene.waitFor()
      assert.equal(await scene.count(), 1)
      assert.deepEqual(await scene.locator('.route-pin').evaluateAll(nodes=>nodes.map(n=>n.dataset.id)),ids)
      assert.match(await page.locator('.trip-fixed').innerText(), /10:30/)
      if (mode === 'P') {
        assert.ok(await guide.getByRole('link', { name: /지도/ }).count() >= ids.length)
        assert.equal(await guide.locator('.trip-facts').count(), 0)
      } else if (mode === 'P&J') {
        assert.match(await guide.innerText(), /자유\s*시간/)
        assert.equal(await guide.locator('.balance-block').count(), ids.length)
      } else {
        for(const block of await guide.locator('.visit-facts').all()){
          if(!await block.evaluate(el=>el.open))await block.locator('summary').click()
        }
        const details = await guide.innerText()
        for (const label of ['방문 시작', '출발 예상', '운영·휴무', '예약·입장', '이용요금', '경로 추정', '이동 여유', '10:30']) assert.ok(details.includes(label), label)
        assert.ok(await guide.getByRole('link', { name: /경로 FOSSGIS/ }).count())
      }
      for (const [width, tag] of [[desktop, 'desktop'], [mobile, 'mobile']]) {
        await page.setViewportSize(width)
        await page.evaluate(() => window.scrollTo(0, 0))
        await checkWidth(page)
        await page.screenshot({ path: path.join(run, '17-' + tag + '-' + filename + '.png'), fullPage: true })
      }
    }
    assert.equal(recalculations, 0)
  } finally { page.off('request', observe) }

  const completed = await actionResponse(page, persisted + '/progress', 'PATCH', '방문 완료')
  assert.equal(completed.body.progress.visits[chosen.stop_ids[0]], 'visited')
  assert.equal(completed.body.version,plan.version)
  assert.deepEqual(completed.body.course, plan.course)
  await logout(page)
  await login(page, origin)
  await link('마이페이지').click()
  await link('저장한 여행').click()
  await page.locator('a[href="#plan/' + plan.id + '"]').click()
  await page.locator('[data-guide="J"]').waitFor()
  assert.deepEqual((await get(persisted)).progress, completed.body.progress)
  await page.getByRole('button', { name: '이 장소 건너뛰기' }).click()
  await page.getByRole('button', { name: '취소', exact: true }).click()
  assert.deepEqual((await get(persisted)).progress, completed.body.progress)
  await page.getByRole('button', { name: '이 장소 건너뛰기' }).click()
  const skipped = await actionResponse(page, persisted + '/progress', 'PATCH', '확인')
  assert.equal(skipped.body.progress.visits[chosen.stop_ids[1]], 'skipped')
  assert.equal(skipped.body.progress.status, 'finished')
  assert.deepEqual(skipped.body.course, plan.course)

  const other = await page.context().browser().newContext()
  try {
    const headers = { Origin: origin }
    const password = 'PnJ-browser-partition-2026'
    const created = await other.request.post(origin + '/api/register', { headers,
      data: { nickname: '코스격리검증', email: 'courses-other-' + Date.now() + '@example.com', password, password_confirm: password,
        gender: 'other', age: 30, country: 'KR', region: '서울' } })
    assert.equal(created.status(), 201)
    assert.deepEqual((await (await other.request.get(origin + '/api/plans')).json()).plans, [])
    assert.equal((await other.request.get(origin + persisted)).status(), 404)
    for (const [endpoint, data] of [['style', { style: 'P' }], ['progress', { action: 'finish', revision: completed.body.progress.revision }]]) {
      assert.equal((await other.request.patch(origin + persisted + '/' + endpoint, { headers, data })).status(), 404)
    }
    const second = await other.newPage()
    await second.goto(origin + '/#plan/' + plan.id)
    await second.getByRole('alert').filter({ hasText: '찾을 수 없어요' }).waitFor()
    assert.equal(await second.locator('[data-stop-id]').count(), 0)
  } finally { await other.close() }

  await home.click()
  await page.goto(origin + '/#courses')
  await wish.fill('덕수궁에 가고 싶어.')
  await page.locator('summary').filter({ hasText: '예약 조건' }).click()
  await page.getByLabel('여행 날짜').fill('2026-12-11')
  await page.getByLabel('이미 예약한 장소').selectOption(knownId)
  await page.getByLabel('고정 예약 시각').fill('02:00')
  const closed = await propose('코스 조회하기', '운영 시작 전 예약 충돌')
  assert.equal(closed.body.options.length, 0)
  await page.getByLabel('이미 예약한 장소').selectOption('')
  await page.getByLabel('고정 예약 시각').fill('')
  await page.getByLabel('여행 날짜').fill('')
  await wish.fill('1박 2일 서울 여행')
  const several = await propose('코스 조회하기', '다일 여행')
  assert.equal(several.body.status, 'unsupported')
  assert.equal(several.body.options.length, 0)
  assert.match(several.body.message, /당일/)
  await wish.fill('춤은 추고 싶지만 술은 마시기 싫어.')
  const dance = await propose('코스 조회하기', '춤 희망과 음주 회피')
  assert.ok(dance.body.options.length > 0)
  for (const course of dance.body.options) {
    assert.equal(course.stop_ids.length, 1)
    assert.ok(course.days[0].stops[0].place.activities.includes('음주 없는 활동'))
  }
  await page.getByLabel('가능한 시간 (분)').fill('1')
  const brief = await propose('코스 조회하기', '1분 이내 체류 불가능')
  assert.equal(brief.body.options.length, 0)
  // 대중교통 시간표를 확보하지 못한 장소 쌍은 수치로 메우지 않고 J에 미확인으로 표시한다.
  await wish.fill('덕수궁 한 곳만 가고 싶어.')
  await page.getByLabel('가능한 시간 (분)').fill('')
  await page.getByLabel('출발 장소').selectOption('kto:130071')
  await page.getByLabel('이동수단').selectOption('transit')
  const unknown = await propose('코스 조회하기', '대중교통 소요시간·출발 시각 미정')
  assert.ok(unknown.body.options.length)
  const single = unknown.body.options[0]
  assert.equal(single.stop_ids.length, 1)
  assert.equal(single.days[0].legs[0].status, 'unknown')
  const secondPlan = (await actionResponse(page, '/api/plans', 'POST', '1번 코스 저장하고 열기')).body
  await page.waitForURL('**/#plan/' + secondPlan.id)
  const secondPath = '/api/plans/' + secondPlan.id
  await applyMode(page,'J')
  await page.getByText('대중교통 · 소요 시간 미확인', { exact: true }).waitFor()
  assert.ok((await page.locator('[data-guide="J"]').innerText()).includes('시간 미확인'))
  await page.getByRole('button', { name: '여행 마무리', exact: true }).click()
  const finished = (await actionResponse(page, secondPath + '/progress', 'PATCH', '확인')).body
  assert.equal(finished.progress.status, 'finished')
  assert.ok(Object.values(finished.progress.visits).every(status => status === 'pending'))
  await home.click()
  await page.goto(origin + '/#mind')
  await page.getByLabel('지금의 마음과 여행 희망').fill('1박 2일 서울 여행을 가고 싶어.')
  await page.getByRole('button', { name: '해석하기', exact: true }).click()
  await link('이 마음으로 코스 구성하기').click()
  const reusedDays = await propose('코스 조회하기', '직전 해석에서 다일 요청 재사용')
  assert.ok(reusedDays.sent.previous.context.time.includes('다일 여행'))
  assert.equal(reusedDays.body.status, 'unsupported')
  assert.equal(reusedDays.body.options.length, 0)
  await home.click()
  await page.goto(origin + '/#courses')
  await wish.fill('수담한정식 다음 맷카페')
  const meal = await propose('코스 조회하기', '식사 다음 카페 · 미확인 주문금액')
  assert.deepEqual(meal.body.options[0].stop_ids, ['kto:2393103', 'kto:2847035'])
  const mealPlan = (await actionResponse(page, '/api/plans', 'POST', '1번 코스 저장하고 열기')).body
  await page.waitForURL('**/#plan/' + mealPlan.id)
  await applyMode(page,'J')
  const mealCost = page.locator('.trip-stats > div').filter({ hasText: '확인한 기본 이용료' })
  assert.equal(await mealCost.locator('b').innerText(), '미확인')
  assert.ok((await mealCost.innerText()).includes('미확인 금액 2건'))
  assert.deepEqual((await get('/api/me')).latest, profile)
  assert.ok(await page.evaluate(() => !sessionStorage.length && !localStorage.length))
  await writeFile(path.join(run, 'course-browser.json'), JSON.stringify(snapshots, null, 2), 'utf8')
  await home.click()
  return '당일 코스 실조회·고정 약속·운영 충돌·기간/회피 제약, P/P&J/J 필수·선택 분리와 순서·진행, 재로그인 복원·다른 회원 404, 데스크톱/모바일 확인'
}
