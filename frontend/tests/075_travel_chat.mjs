// 역할: 격리 회원의 실제 대화 입력 → 서버 추천 → 선택한 계획의 세 안내를 화면과 응답에서 대조한다.
// [수업 기반] 09 MCP 연동/01 github_mcp_client.py 73~98행의 호출·오류 확인·반환 항목 순회.
// [PnJ 적용] 장애 복구와 취소한 요청의 지연에는 HTTP 503을 주입한다. 성공·사진·영업·경로는 실제 응답으로 확인한다.
import {applyMode} from './243_trip_modes.mjs'
import { placeKind } from '../src/218_place_kind.js'
import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'

const recommend = '/api/travel/recommend'
const moods = '/api/travel/mood'
const photosById = JSON.parse(await readFile(new URL('../src/180_place_photos.json',import.meta.url),'utf8')).photos
const send = (page, name) => page.getByRole('button', { name, exact: true })
const link = (page, name) => page.getByRole('link', { name, exact: true })
const results = page => page.getByRole('region', { name: /^(개인맞춤 여행 추천|Personalised trips)$/ })

// 2026-12-11 금요일로 고정하면 날짜가 지난 뒤 운영 검증에 이르지 못한다.
// 한국 기준 다음 금요일부터 토·일요일을 고르며, 서버의 지난 날짜 검사는 그대로 사용한다.
const today = new Date(Date.now() + 9 * 3600000)
const dateFromFriday = delta => new Date(today.getTime() +
  (((5 - today.getUTCDay() + 7) % 7 || 7) + delta) * 86400000).toISOString().slice(0, 10)
const [friday, saturday, sunday, beyondWeek] = [0, 1, 2, 8].map(dateFromFriday)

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
  // 240을 같은 회원으로 먼저 실행한 경우 선택한 유리의 이름까지 정확히 확인한다.
  const label=process.argv.includes('--multiday')?'유리와 여행 찾기':'PnJ 여행 친구와 여행 찾기'
  await link(page, label).click()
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

// [PnJ 적용] 256은 좁은 화면에서 탭을 고른 뒤 한 장소씩 펼친다.
// DOM에만 남아 있는 다른 탭의 장소명으로 통과하지 않도록 실제 탭과 펼침 버튼을 누른다.
async function showCard(card) {
  const grid = card.locator('..')
  const tabs = grid.locator('.compare-tabs [role=tab]')
  if (await tabs.first().isVisible()) {
    const i = await card.evaluate(el => [...el.parentElement.querySelectorAll('article[data-option]')].indexOf(el))
    if (await tabs.nth(i).getAttribute('aria-selected') !== 'true') await tabs.nth(i).click()
  }
  await card.waitFor()
}

async function showInfo(scope, key) {
  const control = scope.locator('.compare-info button[data-info="'+key+'"]').first()
  if (await control.getAttribute('aria-expanded') !== 'true') await control.click()
  const info = scope.locator('.info-detail:visible').first()
  await info.waitFor()
  return info
}

async function showVisit(card, index=0) {
  const row = card.locator('.compare-visit').nth(index)
  const toggle = row.locator('button.compare-stop')
  if (await toggle.getAttribute('aria-expanded') !== 'true') await toggle.click()
  const frame = row.locator('.compare-open .place-view:not([data-stage="loading"])')
  await frame.waitFor({ timeout: 30000 })
  return frame
}

// 한 코스의 다른 방문지에서 빌린 사진은 행별 사진이 될 수 없다.
// 일차·순서·장소마다 ID와 사진의 실제 출처, 그림의 업종과 출처 분리를 함께 검증한다.
async function checkVisits(card, course) {
  const stops = course.days.flatMap(day => day.stops)
  assert.deepEqual(await card.locator('.compare-visit').evaluateAll(rows=>rows.map(row=>row.dataset.stopId)),
    stops.map(s => s.place.id))
  assert.deepEqual(await card.locator('.stop-name').allTextContents(), stops.map(s=>s.place.name_ko))
  for (const [i, {place}] of stops.entries()) {
    const frame = await showVisit(card, i)
    assert.equal(await frame.getAttribute('data-anchor-id'), place.id)
    assert.equal(await frame.getAttribute('data-id'), place.id)
    const image = frame.locator('img')
    await image.evaluate(el => el.decode())
    if (await frame.getAttribute('data-kind') === 'photo') {
      assert.ok(course.stop_ids.includes(place.id))
      assert.equal(await image.getAttribute('data-id'), place.id)
      const photo = photosById[place.id]
      const src = await image.getAttribute('src')
      const local = photo && src==='/api/place-photos/'+photo.file
      assert.ok(local || (place.image_url && src===place.image_url), '해당 방문지의 실제 사진 주소')
      const credit=frame.locator('figcaption a')
      assert.ok((await credit.innerText()).includes(local ? photo.license : place.image_license))
      assert.equal(await credit.getAttribute('href'),local ? photo.url : place.image_url)
    } else {
      const kind=placeKind(place)
      assert.equal(await image.getAttribute('alt'),(kind==='디폴트'?'PnJ':kind==='클럽나이트'?'클럽':kind)+' 대표 일러스트')
      if(kind==='일반음식점') assert.ok(place.category==='일반음식점' || place.activities?.includes('식사'))
      assert.equal(await frame.locator('figcaption a').count(),0)
    }
  }
  if (stops.length) await card.locator('button.compare-stop[aria-expanded="true"]').click()
  assert.equal(await card.locator('.compare-open').count(),0)
}

async function compareCards(page, body) {
  const panel = results(page)
  await panel.waitFor()
  const cards = panel.locator('.chat-course-grid').first().locator('article[data-option]')
  assert.ok(body.options.length > 0 && body.options.length <= 3)
  await panel.locator('article[data-option="'+body.options[0].option_id+'"]').waitFor({state:'attached'})
  assert.equal(await cards.count(), body.options.length)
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
    await showCard(card)
    const why = await showInfo(card,'reason')
    const label = await why.textContent()
    assert.equal(option.rank, i + 1)
    assert.equal(await card.getAttribute('data-option'),option.option_id)
    assert.equal((await card.locator('.chat-rank').innerText()).trim(), '추천 ' + option.rank)
    assert.equal(await card.locator('.chat-fit strong').innerText(), fitLabel(option))
    assert.ok((await card.locator('.chat-fit-note').innerText()).includes('알고리즘 점수'))
    if (option.match_reason) assert.ok(label.includes(option.match_reason))
    assert.ok(label.includes(option.concept))
    assert.ok(label.includes(option.personalization.profile_reason))
    assert.ok(label.includes(option.personalization.mood_reason))
    await why.locator('button.info-close').click()
    const stops = option.days.flatMap(day => day.stops)
    assert.deepEqual(stops.map(s => s.place.id), option.stop_ids)
    await checkVisits(card,option)
    await card.getByRole('button', { name: 'TOP ' + option.rank + ' 코스 선택', exact: true }).waitFor()
  }
  assert.equal(await panel.locator('.chat-shortage').count(), body.options.length < 3 ? 1 : 0)
  await showCard(cards.first())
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
      await showCard(card)
      const why=await showInfo(card,'reason')
      assert.equal(await card.locator('.chat-fit strong').innerText(), fitLabel(course))
      assert.equal(await card.locator('.chat-rank').count(), 0)
      if (course.match_reason) assert.ok((await card.innerText()).includes(course.match_reason))
      await why.locator('button.info-close').click()
      await checkVisits(card,course)
      const anchor = course.days.flatMap(day => day.stops).find(stop => stop.role === 'anchor')
      await card.getByRole('button', { name: title + ' · ' + anchor.place.name_ko + ' 코스 선택' }).waitFor()
    }
    if (extra.length) await showCard(region.locator('article[data-option]').first())
  }
  return cards
}

function fitLabel(course) {
  const score = course.personalization.score
  return score == null ? '미산출' : (score * 100).toFixed(2) + '%'
}

// [수업 기반] 09/01 github_mcp_client.py 73~98행과 08/02 조건 분기 95~119행.
// [PnJ 적용] UI가 실제 전송한 요청과 서버 응답을 확인하고, 조건 수와 카드 정보만 로컬에 기록한다.
// [추가 개념] 캡처 직전에 보이는 사진의 실제 디코딩과 넘침을 측정한다.
// 테스트 입력만 쓰고 실패도 기록한다. 외부 경로는 공개 사진 이외에는 요청하지 않는다.
async function visual(page, {run, desktop, mobile, phase}) {
  const observations = []
  const save = () => writeFile(path.join(run,'visual.json'), JSON.stringify(observations,null,2))
  async function screens(name, body, elapsed) {
    for (const [device, size] of Object.entries({desktop, mobile})) {
      await page.setViewportSize(size)
      const metrics = await page.evaluate(async () => {
        const root = document.querySelector('main')
        const start = performance.now()
        const photos = [...root.querySelectorAll('img')]
        await Promise.all(photos.map(async el=>{
          el.loading='eager'
          await Promise.race([el.decode().catch(()=>{}),new Promise(done=>setTimeout(done,8000))])
        }))
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
        const entries = [...root.querySelectorAll('.chat-results > .chat-course-grid > article, [data-stop-id]')]
        // [추가 개념] 두 영역의 실제 경계 사각형이 겹치는지와 사진이 틀 밖으로 밀리는지 기록한다.
        const clashes = []
        for (const grid of root.querySelectorAll('.chat-course-grid')) {
          const cards = [...grid.children].map(el=>el.getBoundingClientRect())
          for (let i=0;i<cards.length;i++) for (const b of cards.slice(i+1)) {
            const a=cards[i]
            if (Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+1 && Math.min(a.right,b.right)>Math.max(a.left,b.left)+1) clashes.push(i)
          }
        }
        for (const img of root.querySelectorAll('.place-frame img')) {
          const rect=img.getBoundingClientRect(),frame=img.parentElement.getBoundingClientRect()
          if (!img.naturalWidth || !img.alt || rect.left<frame.left-1 || rect.right>frame.right+1 || rect.bottom>frame.bottom+1) clashes.push(img.dataset.id)
        }
        return {width:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,clashes,
          english:[...root.querySelectorAll('.place-en')].map(n=>n.innerText),
          titles:[...root.querySelectorAll('.chat-course h3')].map(n=>n.innerText),
          summary:[...root.querySelectorAll('.chat-card-reason')].map(n=>n.innerText),
          displayed:[...root.querySelectorAll('.place-view')].map(node=>({kind:node.dataset.kind,place:node.dataset.id,width:node.querySelector('img')?.naturalWidth})),
          photoWaitMs:Math.round(performance.now()-start),count:entries.length,
          photos:entries.map(e=>{const el=e.querySelector('img');return el?.naturalWidth?{width:el.naturalWidth,src:el.getAttribute('src'),name:el.alt,id:el.dataset.id}:null}),
          links:[...root.querySelectorAll('a[target="_blank"]')].map(a=>[a.innerText.trim()||a.querySelector('img')?.alt,a.href]),
          clips:[...root.querySelectorAll('h2,h3,p,li,button,summary')].filter(n=>n.clientWidth>0 && n.scrollWidth>n.clientWidth+3).map(n=>n.className),
          smallButtons:[...root.querySelectorAll('button')].filter(n=>n.offsetHeight>0 && (n.offsetHeight<24||n.offsetWidth<24)).length}
      })
      if(body?.options) {
        metrics.stops=body.options.map(o=>o.stop_ids)
        for(const [i,img] of metrics.photos.entries()) if(img?.id) assert.ok(metrics.stops[i].includes(img.id))
        if (phase==='plus') {
          const cards = [...body.options,...(body.related||[]),...(body.discovery||[])]
          assert.equal(metrics.displayed.length,cards.length)
          for(const [i,node] of metrics.displayed.entries()) assert.ok(cards[i].stop_ids.includes(node.place))
          if(name==='stay') assert.ok(metrics.english.some(s=>s.length>30))
        }
      }
      assert.deepEqual(metrics.clashes,[],name+'/'+device)
      observations.push({name,device,...metrics, responseMs:device==='desktop'?elapsed:undefined, empathy:body?.empathy||body?.welcome})
      await save()
      await page.evaluate(()=>window.scrollTo(0,0))
      await capture(page,run,name+'-'+device)
      await page.screenshot({path:path.join(run,name+'-'+device+'-view.png'), animations:'disabled'})
      if ((name==='art'||name==='stay') && phase==='plus') {
        await page.locator('.chat-results > .chat-course-grid').first().evaluate(node=>node.scrollIntoView({block:'start',behavior:'instant'}))
        await page.screenshot({path:path.join(run,name+'-'+device+'-cards.png'),animations:'disabled'})
        const extra = page.locator('.chat-more').first()
        if (await extra.count()) {
          await extra.evaluate(node=>node.scrollIntoView({block:'start',behavior:'instant'}))
          await page.screenshot({path:path.join(run,name+'-'+device+'-extra.png'),animations:'disabled'})
        }
        const detail=page.locator('.chat-more button.place-frame').first()
        if (await detail.count()) {
          await detail.click()
          await page.getByRole('dialog').waitFor()
          await page.keyboard.press('Escape')
          assert.equal(await page.getByRole('dialog').count(),0)
        }
      }
    }
    await page.setViewportSize(desktop)
  }
  for(const [type,mood,request] of [['stay','프로젝트를 열심히 해야 하는데 감기에 걸려서 기분이 우울해...','넷플릭스 보면서 치킨시켜먹으며 호캉스'],['art','오늘 많이 피곤해.','전시를 보고 싶어.']]) {
    await openConversation(page)
    if(type==='stay') await screens('start')
    const input=page.getByLabel('현재 기분',{exact:true})
    await input.fill(mood)
    const start=Date.now()
    const res=await postFromScreen(page,moods,()=>input.press('Enter'))
    await page.getByLabel('시작일',{exact:true}).waitFor()
    await screens(type+'-mood',res.body,Date.now()-start)
    await chooseDates(page,saturday,type==='stay'?dateFromFriday(3):saturday)
    const style=page.getByLabel('원하는 여행 스타일',{exact:true})
    await style.fill(request)
    const then=Date.now()
    const {body}=await postFromScreen(page,recommend,()=>style.press('Enter'))
    await results(page).locator('article[data-option]').first().waitFor({timeout:16000})
    await screens(type,body,Date.now()-then)
    if(phase==='plus'){
      const card=results(page).locator('.chat-course-grid article').first()
      await card.locator('summary').first().focus()
      await page.keyboard.press('Enter')
      await card.locator('details[open]').first().waitFor()
      await page.keyboard.press('Enter')
      if (type === 'art') {
        const img=card.locator('img')
        assert.ok(await img.evaluate(node=>node.naturalWidth>0))
        await img.evaluate(node=>{ node.src='/api/place-photos/'+'0'.repeat(64)+'.jpg' })
        await card.locator('.place-view[data-kind="illustration"]:not([data-stage="loading"])').waitFor()
        assert.equal(await card.locator('figcaption a').count(),0)
        await card.locator('.place-frame img').evaluate(node=>node.decode())
      }
    }
    const {body:pick}=await postFromScreen(page,'/api/plans',()=>send(page,'TOP 1 코스 선택').click())
    assert.deepEqual(pick.course.stop_ids,body.options[0].stop_ids)
    for(const mode of ['P&J','P','J']){
      await applyMode(page,mode)
      await page.locator('[data-guide="'+mode+'"]').first().waitFor()
      await screens(type+'-'+mode.replace('&','-'))
    }
  }
  console.log(run)
  return '동일 입력의 화면·사진·링크·가로 넘침·응답시간'
}

// 11차 인계용. 실제 서버로 저장·복원한 뒤, 사진 오류 세 가지만 합성 응답에서 분리 재현한다.
async function verifyHandoff(page,{run,origin,login,logout,desktop,mobile}) {
  const metrics = []
  const cards = page.locator('.chat-results > .chat-course-grid article')
  async function submitStyle(text) {
    await openConversation(page)
    await send(page,'기분 생략').click()
    await send(page,'아직 미정').click()
    const field = page.getByLabel('원하는 여행 스타일',{exact:true})
    await field.fill(text)
    const {body} = await postFromScreen(page,recommend,()=>field.press('Enter'))
    assert.equal(body.status,'ok',body.message)
    await cards.first().waitFor()
    return body
  }
  async function shot(label, item, size) {
    await page.setViewportSize(size)
    await item.scrollIntoViewIfNeeded()
    // 카드의 로딩용 그림과 최종 사진을 구분하고 뒤늦게 이름이나 버튼이 밀리는지 본다.
    await item.locator('.place-view[data-stage="loading"]').first().waitFor({state:'detached'})
    const stats = await item.evaluate(async root=>{
      const img = root.querySelector('img')
      if (img) await img.decode()
      return {overflow:document.documentElement.scrollWidth-innerWidth,
        width:img?.naturalWidth,fit:img&&getComputedStyle(img).objectFit,
        frame:root.querySelector('.place-frame')?.getBoundingClientRect().height}
    })
    assert.ok(stats.overflow<=1,label)
    metrics.push({label,...stats})
    await item.screenshot({path:path.join(run,label+'.png'),animations:'disabled'})
  }
  const views = [['pc',desktop],['wide',{width:1920,height:1080}],['narrow',{width:320,height:740}],['mobile',mobile]]
  // 합성 회원의 205 편집을 거쳐 074가 실제 073의 새 답을 표시하는지 확인한다.
  const answers=[]
  for (const [kind,code] of [['basic',''],['thinking','ISTP'],['feeling','ISFJ'],['cleared','']]) {
    if(kind!=='basic'){
      await link(page,'마이페이지').click()
      await page.locator('#member-mbti').selectOption(code)
      await send(page,'회원정보 저장').click()
      await page.getByText('회원정보를 저장했어요.',{exact:true}).waitFor()
    }
    await openConversation(page)
    const field=page.getByLabel('현재 기분',{exact:true})
    await field.fill('감기 때문에 프로젝트를 못 해서 우울해요. 오늘은 조용히 쉬고 싶어요.')
    const {body}=await postFromScreen(page,moods,()=>field.press('Enter'))
    const bubble=page.locator('.guide-bubble').filter({hasText:body.empathy})
    await bubble.waitFor()
    assert.match(body.empathy,/감기.*프로젝트.*우울.*조용/)
    for (const [name,screen] of views) await shot(kind+'-'+name,bubble,screen)
    answers.push(body.empathy)
  }
  assert.equal(new Set(answers).size,3)
  assert.equal(answers[0],answers[3])
  const art = await submitStyle('전시를 보고 싶어요')
  assert.equal(art.options.length,3)
  assert.equal(new Set(art.options.map(v=>v.personalization.score)).size,1)
  assert.deepEqual(await cards.locator('.chat-fit strong').allTextContents(),Array(3).fill('84.52%'))
  for (const [name,screen] of views) await shot('tie-'+name,cards.first(),screen)
  const more = page.getByLabel('추가 여행 요청',{exact:true})
  for (const [text,action] of [['전시는 그대로, 카페만 바꿔 줘','partial'],['아니, 그건 그냥 둘게','keep'],
    ['그 조건은 없어도 돼요. 장소는 그대로.','clarify_target'],['왜 여길 추천했어?','explain'],
    ['예약이 취소돼서 짜증 나요','feeling'],['검색은 이제 그만해 주세요','chat']]) {
    await more.fill(text)
    const {body} = await postFromScreen(page,recommend,()=>more.press('Enter'))
    assert.equal(body.dialog.action,action)
    assert.equal(body.keep_result,true)
    await page.getByText(body.message,{exact:false}).first().waitFor()
    assert.equal(await cards.first().getAttribute('data-option'),art.options[0].option_id)
  }
  const both = await submitStyle('조용한 실내 전시를 보고, 많이 걷지 않고, 카페에서 쉬고 싶어요')
  for (const section of ['options','related','discovery']) {
    for (const c of both[section]||[]) {
      const node = page.locator('article[data-option="'+c.option_id+'"] .request-proof')
      assert.ok(c.request_evidence.length>0)
      assert.deepEqual(await node.locator('li').evaluateAll(xs=>xs.map(x=>x.dataset.status)),
        c.request_evidence.map(r=>r.status))
    }
  }
  assert.match(await cards.first().innerText(),/많이 걷지 않는 일정/)
  assert.match(await cards.first().innerText(),/조용한 곳/)
  for (const [name,screen] of views) await shot('requests-'+name,cards.first(),screen)
  await send(page,'English').tap()
  await cards.first().getByText('Your requests',{exact:true}).waitFor()
  await shot('requests-en',cards.first(),mobile)
  await send(page,'한국어').tap()
  const coffee = await submitStyle('서초구에서 카페에 가고 싶어요.')
  const cafeCard = cards.filter({has:page.locator('img[alt="카페 대표 일러스트"]')}).first()
  await cafeCard.waitFor()
  const cafeId = await cafeCard.locator('.place-view').first().getAttribute('data-id')
  const cafe = coffee.options.flatMap(c=>c.days.flatMap(d=>d.stops)).find(s=>s.place.id===cafeId).place
  assert.ok(cafe.activities.includes('카페') && cafe.activity_basis && !cafe.image_url)
  assert.equal(await cafeCard.getByText(/사진 출처/).count(),0)
  for(const [name,screen] of views) await shot('cafe-'+name,cafeCard,screen)
  const meal = await submitStyle('한정식을 먹고 싶어요.')
  // 핵심 식당에 사진이 없어도 같은 코스 카페의 사진이 먼저 나온다.
  // 실제 표지와 출처를 검증한 다음 그 한 요청만 실패시켜 기존 그림 대체 검사도 계속한다.
  const mealCard=cards.first()
  const cover=mealCard.locator('.place-view[data-stage="photo"]')
  await cover.waitFor()
  const [restaurant,second]=meal.options[0].stop_ids
  assert.equal(await cover.getAttribute('data-anchor-id'),restaurant)
  assert.equal(await cover.getAttribute('data-id'),second)
  assert.equal(await cover.locator('figcaption a').getAttribute('href'),photosById[second].url)
  await shot('meal-course-photo',mealCard,mobile)
  const failCover=async view=>view.locator('img[data-id]').evaluate(el=>{el.src='/api/place-photos/'+'f'.repeat(64)+'.jpg'})
  await failCover(cover)
  const artCard = cards.first().filter({has:page.locator('img[alt="일반음식점 대표 일러스트"]')})
  await artCard.waitFor()
  const selectedId = await artCard.getAttribute('data-option')
  const choice = meal.options.find(c=>c.option_id===selectedId)
  const photo = artCard.locator('.place-frame')
  assert.equal(await photo.getAttribute('href'),await artCard.locator('.place-search').first().getAttribute('href'))
  assert.ok(await photo.getAttribute('target')==='_blank')
  assert.equal(await artCard.getByText(/사진 출처/).count(),0)
  assert.equal(await artCard.locator('.place-links a').filter({hasText:'네이버지도 검색'}).count(),1)
  assert.equal(await artCard.locator('.request-proof a[href*="map.naver.com/p/search"]').count(),0)
  assert.match(await artCard.innerText(),/일요일은 사전 예약제로 운영해요/)
  for (const [name,screen] of views) await shot('restaurant-'+name,artCard,screen)
  const {body:pick} = await postFromScreen(page,'/api/plans',()=>artCard.locator('button.primary').tap())
  await page.waitForURL('**/#plan/'+pick.id)
  assert.deepEqual(pick.course.request_evidence,choice.request_evidence)
  for(const mode of ['P&J','P','J']){
    await applyMode(page,mode)
    await page.locator('[data-guide="'+mode+'"]').first().waitFor()
    for(const [name,screen] of views) await shot('plan-'+mode.replace('&','-')+'-'+name,page.locator('.trip-guide'),screen)
  }
  await logout(page)
  await login(page,origin)
  await link(page,'마이페이지').click()
  await link(page,'저장한 여행').click()
  const savedRow=page.locator('.saved-preview').filter({has:page.locator('a[href="#plan/'+pick.id+'"]')})
  const savedPhoto=savedRow.locator('.place-view[data-stage="photo"]')
  await savedPhoto.waitFor()
  assert.equal(await savedPhoto.getAttribute('data-id'),second)
  await shot('saved-course-photo',savedRow,mobile)
  await failCover(savedPhoto)
  await savedRow.locator('.place-view[data-stage="art"] img').evaluate(node=>node.decode())
  assert.equal(await savedRow.locator('.place-view').getAttribute('data-id'),choice.stop_ids[0])
  for(const [name,screen] of views) await shot('saved-list-'+name,savedRow,screen)
  await page.locator('a[href="#plan/'+pick.id+'"]').click()
  await page.locator('[data-guide="J"]').first().waitFor()
  const url = origin+'/api/plans/'+pick.id
  const stored = await (await page.request.get(url)).json()
  assert.deepEqual(stored.course,pick.course)
  assert.equal(await page.locator('.request-proof li').count(),choice.request_evidence.length)
  for (const [name,screen] of views) {
    await shot('restored-'+name,page.locator('.trip-guide'),screen)
    // 중립 표시까지 전환되는지, 다른 카드로 오류가 번지지 않는지 확인한다.
    const frame = page.locator('.place-view[data-id="'+choice.stop_ids[0]+'"]').first()
    await frame.locator('img[alt="일반음식점 대표 일러스트"]').waitFor()
    const height = await frame.locator('.place-frame').evaluate(el=>el.offsetHeight)
    await frame.locator('img[aria-hidden="false"]').evaluate(el=>{el.src='/api/place-photos/'+'f'.repeat(64)+'.jpg'})
    const fallback = frame.locator('img[alt="PnJ 대표 일러스트"]')
    await fallback.waitFor()
    await fallback.evaluate(async el=>{await el.decode();el.src='/api/place-photos/'+'e'.repeat(64)+'.jpg'})
    await frame.locator('.trip-art').waitFor()
    assert.equal(await frame.locator('.place-frame').evaluate(el=>el.offsetHeight),height)
    assert.equal(await frame.locator('img').count(),0)
    await shot('failed-art-'+name,frame,screen)
    const mock = structuredClone(stored)
    const venue = mock.course.days[0].stops[0].place
    Object.assign(venue,{image_credit:'테스트',image_license:'테스트',image_url:'https://tong.visitkorea.or.kr/fixture-test.jpg'})
    await page.route(url,route=>route.fulfill({json:mock}),{times:1})
    let calls=0
    await page.route(venue.image_url,route=>{calls++;return route.fulfill({status:404})})
    await page.reload()
    await frame.locator('img[alt="일반음식점 대표 일러스트"]').scrollIntoViewIfNeeded()
    await shot('failed-photo-'+name,frame,screen)
    assert.equal(calls,1)
    assert.equal(await frame.getByText(/사진 출처/).count(),0)
    await page.unroute(venue.image_url)
    // 혼동하기 쉬운 업종에는 이 그림을 보여 주지 않는다. 실제 저장 내용은 바꾸지 않는다.
    // 실제 목록에 단독 펍이 없어 업종만 모의한다. 펍 행사와 확정된 개별 업종은 따로 시험한다.
    Object.assign(venue,{image_url:null,category:'펍',name_ko:'합성 펍',activities:[]})
    await page.route(url,route=>route.fulfill({json:mock}),{times:1})
    await page.reload()
    await frame.locator('img[alt="펍 대표 일러스트"]').waitFor()
    assert.equal(await frame.getByText(/사진 출처/).count(),0)
    await shot('mock-pub-'+name,frame,screen)
    Object.assign(venue,{category:'카페',name_ko:'합성 카페'})
    await page.route(url,route=>route.fulfill({json:mock}),{times:1})
    await page.reload()
    await frame.locator('img[alt="카페 대표 일러스트"]').waitFor()
    assert.equal(await frame.locator('img[alt="일반음식점 대표 일러스트"]').count(),0)
    assert.equal(await frame.getByText(/사진 출처/).count(),0)
    await shot('mock-cafe-'+name,frame,screen)
    for(const category of ['주류판매음식점','가이드 동행 펍','클럽 교류 행사','호텔','모텔','미분류']){
      Object.assign(venue,{image_url:null,category})
      delete mock.course.request_evidence
      await page.route(url,route=>route.fulfill({json:mock}),{times:1})
      await page.reload()
      const type=['주류판매음식점','호텔','모텔'].includes(category)?category:'PnJ'
      await frame.locator('img[alt="'+type+' 대표 일러스트"]').evaluate(el=>el.decode())
      assert.equal(await frame.locator('img[alt="일반음식점 대표 일러스트"]').count(),0)
      assert.equal(await frame.locator('figcaption a').count(),0)
      assert.equal(await page.locator('.request-proof').count(),0)
    }
    await page.reload()
    await page.locator('[data-guide="J"]').first().waitFor()
  }
  // 합성 사례의 원문은 회원 DB에 넣지 않고 화면에서만 전달한다.
  async function exchange(mood,style) {
    await openConversation(page)
    const feeling=page.getByLabel('현재 기분',{exact:true})
    await feeling.fill(mood)
    await postFromScreen(page,moods,()=>feeling.press('Enter'))
    await send(page,'아직 미정').click()
    const input=page.getByLabel('원하는 여행 스타일',{exact:true})
    await input.fill(style)
    const {body}=await postFromScreen(page,recommend,()=>input.press('Enter'))
    await results(page).waitFor()
    return body
  }
  const actor=await exchange('어린이 연극 대본을 썼어요','마지막 장면에서 아이들이 통 웃질 않아 속상하네.')
  assert.equal(actor.dialog.action,'feeling')
  assert.deepEqual(actor.mood_update.emotions,['슬픔'])
  assert.ok(!actor.retrieval.length && !actor.options.length)
  assert.match(await page.locator('.chat-result-heading').innerText(),/아이들이.*속상/)
  for (const [name,screen] of views) await shot('actor-'+name,page.locator('.chat-result-heading'),screen)
  const recovered=await exchange('친한 사이가 멀어진 것 같아서 속상했어요','그 얘길 하고 나니 한결 가벼워졌어요. 강변에 산책하러 갈래요')
  assert.ok(!recovered.state.emotions.includes('슬픔') && recovered.state.desired.includes('산책'))
  assert.match(recovered.welcome,/가벼워/)
  for (const [name,screen] of views) await shot('resolved-'+name,page.locator('.chat-return .guide-bubble').first(),screen)
  const solo=await exchange('사람들 앞에서 일했더니 진이 빠져요','혼자 있고 시퍼요. 서울 시내 만화방에서요.')
  assert.ok(!solo.options.length && !solo.retrieval.some(c=>c.tool==='seoul_hotels'))
  assert.match(solo.message,/만화방/)
  for (const [name,screen] of views) await shot('comics-'+name,page.locator('.chat-result-heading'),screen)
  const night=await exchange('기분 좋게 하루 보내고 싶어요','해질 무렵부터 야경 보러 갈래')
  assert.ok(night.options.length)
  await more.fill('그다음엔 독립서점도 한 군데 가고 싶어')
  const {body:book}=await postFromScreen(page,recommend,()=>more.press('Enter'))
  assert.ok(book.options.length && book.state.visit_requests['독립서점']==='추가')
  assert.ok(book.retrieval.some(c=>c.filters?.tags?.includes('독립서점') && !c.failure && c.count===0))
  for(const c of [...book.options,...book.related,...book.discovery]) {
    const note=c.request_evidence.find(r=>r.label==='독립서점')
    assert.ok(note?.status==='check' && !note.place_id && !note.day)
    assert.match(note.detail,/넣지 못했어요/)
  }
  await cards.first().locator('.request-proof').getByText('독립서점',{exact:true}).waitFor()
  assert.equal(await cards.first().locator('.place-links a').filter({hasText:'네이버지도 검색'}).count(),1)
  assert.equal(await cards.first().locator('.request-proof a[href*="map.naver.com/p/search"]').count(),0)
  for (const [name,screen] of views) await shot('bookshop-'+name,cards.first(),screen)
  const {body:saved}=await postFromScreen(page,'/api/plans',()=>cards.first().locator('button.primary').tap())
  await page.waitForURL('**/#plan/'+saved.id)
  await page.reload()
  await page.locator('.all-conditions > summary').click()
  await page.locator('.request-proof').getByText('독립서점',{exact:true}).first().waitFor()
  const plan=await (await page.request.get(origin+'/api/plans/'+saved.id)).json()
  assert.deepEqual(plan.course.request_evidence,book.options[0].request_evidence)
  assert.deepEqual(plan.course.stop_ids,book.options[0].stop_ids)
  for (const [name,screen] of views) await shot('saved-bookshop-'+name,page.locator('.request-proof').first(),screen)
  await writeFile(path.join(run,'bookshop.json'),JSON.stringify({stops:plan.course.stop_ids,
    evidence:plan.course.request_evidence,tools:book.retrieval.map(c=>[c.tool,c.count,c.failure])},null,2),{flag:'wx'})
  await openConversation(page)
  await send(page,'English').tap()
  const feeling=page.getByLabel('How you feel',{exact:true})
  await feeling.fill('I am exhausted after work. I would like to rest somewhere quiet.')
  const reply=await postFromScreen(page,moods,()=>feeling.press('Enter'))
  await page.getByText(reply.body.empathy,{exact:false}).waitFor()
  await send(page,'Undecided').tap()
  const style=page.getByLabel('Travel style',{exact:true})
  await style.fill('I would like to see an exhibition.')
  const {body}=await postFromScreen(page,recommend,()=>style.press('Enter'))
  assert.ok(body.options.length)
  await cards.first().waitFor()
  await cards.first().locator('.chat-fit').filter({hasText:'Match'}).waitFor()
  await cards.first().locator('figcaption').filter({hasText:/Photo credit|Not an actual photo/}).waitFor()
  for(const [name,screen] of views) await shot('english-'+name,cards.first(),screen)
  await send(page,'한국어').click()
  await writeFile(path.join(run,'handoff.json'),JSON.stringify(metrics,null,2),'utf8')
  await link(page,'홈').click()
  return '84.52% 원점수·카드, 부분 변경 보류, 일반음식점 그림·실제 전시 사진, 근거 저장과 재로그인, 모의 404·그림 실패, 한영·터치'
}

export async function verifyFinal(page, settings) {
  if(settings.phase==='handoff') return verifyHandoff(page,settings)
  if (['visual','plus'].includes(settings.phase)) return visual(page,settings)
  const { phase, run, desktop, mobile, origin, login, logout } = settings
  if (phase === 'limits') return verifyLimitScreen(page, run)
  const rows = []
  const outside = '사실 그냥 인천 계양구청 근처에서 혼술하고 편의점에서 과자 몇개 산 후 소울하다호텔에서 넷플릭스 보다가 잠들고싶어'
  const stay = '넷플릭스 보면서 치킨시켜먹으며 호캉스'
  // 원래 사례 날짜가 지나면 같은 요일·기간으로 옮기고 결과에 실제 사용 날짜를 남긴다.
  const move = Math.max(0, Math.ceil((Date.parse(today.toISOString().slice(0,10)) - Date.parse('2026-12-15')) / 604800000))
  const day = offset => new Date(Date.parse('2026-12-15') + (7 * move + offset) * 86400000).toISOString().slice(0,10)
  const style = page.getByLabel('원하는 여행 스타일', { exact: true })
  const field = page.getByLabel('추가 여행 요청', { exact: true })
  async function start(mood, from, to) {
    await openConversation(page)
    const editor = page.getByLabel('현재 기분', { exact: true })
    await editor.fill(mood)
    const { body } = await postFromScreen(page, moods, () => editor.press('Enter'))
    await page.getByText(body.empathy, { exact: false }).waitFor()
    if (from) await chooseDates(page, from, to)
    else await send(page, '아직 미정').click()
    return body
  }
  async function record(name, body, sent) {
    const list = body.options.map(o => ({
      days: o.days.map(d => d.stops.map(s => s.place.name_ko)), score: o.personalization?.score, label: fitLabel(o),
    }))
    rows.push({ name, status: body.status, message: body.message, list,
      dates:[sent.start_date,sent.end_date], keep:body.keep_result, dialog:body.dialog?.message,
      desired: body.state?.desired, avoided: body.state?.avoided, refinements: sent.refinements?.length || 0,
      related: body.related?.length, discovery: body.discovery?.length, retrieval: body.retrieval?.map(x=>[x.tool,x.count]) })
    console.log(name, body.status, list.map(item => item.label))
    await writeFile(path.join(run, 'measurements.json'), JSON.stringify(rows, null, 2), 'utf8')
  }
  async function submit(name, text, refine = false) {
    const input = refine ? field : style
    await input.fill(text)
    const { body, sent } = await postFromScreen(page, recommend, () => input.press('Enter'))
    await field.waitFor({ timeout: 15000 })
    await record(name, body, sent)
    return body
  }
  async function both(name) {
    await capture(page, run, name + '-pc')
    await page.setViewportSize(mobile)
    await capture(page, run, name + '-mobile')
    await page.setViewportSize(desktop)
  }
  await page.setViewportSize(desktop)
  const localMood = await start('기분이 꿀꿀해... 계양구청 부근에서 혼술하고싶어', day(3), day(4))
  const area = await submit('outside', outside)
  await submit('proceed', '그대로 진행해줘', true)
  await submit('explain', '도대체 무슨 말을 원하는거야?', true)
  await page.locator('.chat-history summary').filter({hasText:'대화 내용과 조건 수정'}).click()
  if (phase === 'after') await page.locator('summary').filter({hasText:'이전 대화 보기'}).click()
  await both('outside')
  if (phase === 'after') {
    assert.equal(area.options.length, 0)
    assert.match(await page.locator('main').innerText(), /서울/)
    assert.deepEqual(rows.map(row=>row.refinements), [0,1,1], '이전 설명·진행 요청을 조건으로 다시 보내지 않음')
    assert.ok(rows.slice(1).every(row=>row.keep && row.dialog))
    assert.notEqual(rows[1].dialog, rows[2].dialog)
    assert.equal(await page.locator('article[data-option]').count(), 0)
    assert.equal(await page.locator('.chat-turns li').count(),0)
    const switched = await submit('seoul-consent','서울에서 비슷하게',true)
    assert.equal(switched.dialog.action,'switch')
    await capture(page,run,'consent-pc')
  }
  const mood = await start('프로젝트를 열심히 해야 하는데 감기에 걸려서 기분이 우울해...', day(0), day(2))
  const hotel = await submit('stay', stay)
  await page.locator('.chat-history summary').click()
  await both('stay')
  console.log('전후 화면', phase, run)
  if (phase === 'before') return '지역·숙박 여행 화면'
  assert.match(mood.empathy, /우울|울적/)
  assert.equal(hotel.status, 'ok', hotel.message)
  assert.ok(hotel.options.length > 0 && hotel.options.length <= 3)
  assert.ok(hotel.retrieval.some(tool=>!tool.failure && tool.count > 0))
  const cards = results(page).locator(':scope > .chat-course-grid article[data-option]')
  assert.equal(await cards.count(), hotel.options.length)
  const firstStops = new Set()
  for (const [i, course] of hotel.options.entries()) {
    assert.deepEqual(course.days.map(d => d.date), [day(0),day(1),day(2)])
    assert.equal(course.kind,'stay')
    assert.equal(course.stop_ids.length,1)
    assert.ok(course.days.every(d=>d.stay.id===course.stop_ids[0]))
    assert.equal(course.personalization.rules.booking,'unverified')
    assert.equal(await cards.nth(i).locator('.chat-fit').count(), 0)
    assert.ok((await cards.nth(i).locator('.facility').innerText()).includes('호텔'))
    assert.doesNotMatch(await cards.nth(i).innerText(), /[0-9]+\.[0-9]+%/)
    if (i) assert.ok(hotel.options[i-1].personalization.score >= course.personalization.score)
    firstStops.add(course.stop_ids[0])
    const label = await cards.nth(i).innerText()
    for (const stop of course.days.flatMap(d=>d.stops)) assert.ok(label.includes(stop.place.name_ko))
  }
  assert.equal(firstStops.size, hotel.options.length, '숙박 중심 세 코스는 서로 다른 숙소여야 한다')
  await page.setViewportSize(mobile)
  const { body: pick } = await postFromScreen(page, '/api/plans', () => send(page,'TOP 1 코스 선택').click())
  const saved = origin + '/api/plans/' + pick.id
  await page.waitForURL('**/#plan/' + pick.id)
  assert.deepEqual(pick.course.stop_ids, hotel.options[0].stop_ids)
  for (const mode of ['P&J','P','J']) {
    const actual=await applyMode(page,mode)
    await page.locator('[data-guide="'+mode+'"]').first().waitFor()
    assert.deepEqual(await (await page.request.get(saved)).json(),pick)
    assert.equal(actual.style, mode)
    assert.deepEqual(actual.course, {...pick.course, style:mode})
    assert.equal(actual.version,pick.version)
    await capture(page, run, 'stay-guide-' + mode.replace('&','-'))
    if (mode === 'J') {
      await page.setViewportSize(desktop)
      await capture(page, run, 'stay-guide-J-pc')
      await page.setViewportSize(mobile)
    }
  }
  await logout(page)
  await login(page, origin)
  await link(page, '마이페이지').click()
  await link(page, '저장한 여행').click()
  await page.locator('a[href="#plan/' + pick.id + '"]').click()
  await page.locator('[data-guide="J"]').first().waitFor()
  await verifyLimits(page, settings, mood.state)
  await verifyTravelChat(page, { ...settings, offline: true,
    // 같은 요청에서 회원 성향만 제외한다. 화면 가입 절차가 끝나지 않은 회원이므로 인증 API로 비교한다.
    noProfile: async (request,headers) => {
      assert.equal((await (await request.get(origin+'/api/me')).json()).latest, null)
      for (const [name,text,state,n] of [['outside',outside,localMood.state,3],['stay',stay,mood.state,0]]) {
        const data = { mood:state, text, start_date:day(n), end_date:day(n ? 4 : 2) }
        const response = await request.post(origin+recommend, { data, headers, timeout:180000 })
        assert.equal(response.status(),200)
        const body = await response.json()
        await record(name+'-no-profile',body,data)
        assert.equal(body.options.length > 0,name === 'stay')
      }
    } })
  assert.deepEqual((await (await page.request.get(saved)).json()).course, pick.course)
  await page.setViewportSize(mobile)
  return '실제 회원·추천·숙박·추가 코스 및 안내 복원, 별도 회원 비교, 경계와 수정·취소'
}

async function verifyLimitScreen(page,run) {
  // 32번의 실제 화면 전송은 관광 조회 전 종료되는 지역으로 분리한다. 검색까지 포함한 검사는 verifyLimits에서 한다.
  await openConversation(page)
  await send(page,'기분 생략').click()
  await send(page,'아직 미정').click()
  const style = page.getByLabel('원하는 여행 스타일',{exact:true})
  await style.fill('가'.repeat(1001))
  assert.equal((await style.inputValue()).length,1000)
  await style.fill('인천에서 산책하고 싶어요.')
  await postFromScreen(page,recommend,()=>style.press('Enter'))
  const field = page.getByLabel('추가 여행 요청',{exact:true})
  await field.fill('나'.repeat(1001))
  assert.equal((await field.inputValue()).length,1000)
  const turns = []
  async function add(text) {
    await field.fill(text)
    const {body,sent} = await postFromScreen(page,recommend,()=>field.press('Enter'))
    await field.waitFor()
    assert.equal(body.options.length,0)
    turns.push({count:sent.refinements.length,question:Boolean(sent.question),action:body.dialog.action,
      keep:Boolean(body.keep_result),status:body.status})
    return body
  }
  for (let count = 1;count<=32;count++) {
    const answer = await add('걷는 시간은 '+(count+20)+'분으로 바꿔 주세요.')
    assert.equal(answer.status,'outside')
    assert.equal(turns.at(-1).count,count)
  }
  const why = await add('왜 추천이 안 돼?')
  assert.ok(why.keep_result && turns.at(-1).question)
  const extra = await add('카페도 추가해 주세요.')
  assert.ok(extra.keep_result && turns.at(-1).question)
  assert.match(extra.message,/32/)
  assert.equal(await field.inputValue(),'카페도 추가해 주세요.')
  await page.locator('.chat-history summary').filter({hasText:'대화 내용과 조건 수정'}).click()
  assert.equal(await page.locator('.chat-turns li').count(),32)
  await page.locator('.chat-refine').screenshot({path:path.join(run,'boundary-32.png')})
  const undo = await add('방금 말한 조건은 취소할게.')
  assert.equal(undo.dialog.action,'undo')
  assert.equal(await page.locator('.chat-turns li').count(),31)
  await writeFile(path.join(run,'turn-counts.json'),JSON.stringify(turns,null,2),'utf8')
  return '화면에서 32개 조건 후 질문과 33번째 조건을 구분하고 마지막 조건 취소로 31개 복귀'
}

async function verifyLimits(page, { origin, run }, mood) {
  // [변경 이유] 화면은 길이 초과분을 막으므로 서버의 거부 경로도 같은 격리 회원 쿠키로 따로 확인한다.
  const text = '반드시 실내여야 해요. 술은 싫어요'
  const full = text.padEnd(1000,'가')
  const chunk = '가'.repeat(1000-text.length-2)
  const refinements = ['반드시 실내여야 해요.', '술은 싫어요.', ...Array(29).fill('적당히'),'전시 대신 산책을 원해요.']
  const rows = []
  for (const [data,expected] of [
    [{text:full},200], [{text:full+'!'},422], [{text:'전시를 보고 싶어요.',refinements},200],
    [{text,refinements:[...refinements,'춤도 추가해 주세요.']},422],
    [{text,refinements:[chunk]},200], [{text,refinements:[chunk+'나']},200],
    [{text,refinements,question:'왜 이 장소를 추천하는 거야?'},200],
    [{text,refinements,question:'카페도 추가해 주세요.'},200],
  ]) {
    const response = await page.request.post(origin + recommend, {
      data:{mood,...data}, headers:{Origin:origin}, timeout:180000,
    })
    const body = await response.json()
    rows.push({length:data.text.length, turns:data.refinements?.length||0, http:response.status(),
      status:body.status, message:body.message||body.detail, avoided:body.state?.avoided})
    await writeFile(path.join(run,'limits.json'),JSON.stringify(rows,null,2),'utf8')
    assert.equal(response.status(),expected)
    if (expected === 200) {
      if (data.question) {
        assert.equal(body.keep_result,true)
        assert.equal(body.message.includes('32'),data.question.includes('카페'))
      } else if (data.refinements?.[0] === chunk+'나') {
        assert.equal(body.status,'clarify')
        assert.match(body.message,/전체 조건/)
      } else {
        assert.ok(body.state.avoided.includes('음주'))
        assert.ok(body.state.required.includes('실내'))
      }
    }
  }
}

export async function verifyTravelChat(page, { origin, run, desktop, mobile, login, logout, offline, noProfile }) {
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
  await page.getByText('피곤할 때는 일정을 정하는 것도 일이죠.', { exact: false }).waitFor()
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
  assert.equal(await page.locator('.place-status img').count(),0)
  await capture(page,run,'21-image-retry')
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
    assert.equal(await page.locator('.place-status img').count(),0)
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
    // 위에서 각 방문의 사진을 모두 대조했다. 기본 비교 화면에는 사진이 없어야 한다.
    assert.equal(await cards.locator('.place-view').count(),0)
    await page.evaluate(() => window.scrollTo(0, 0))
    await capture(page, run, '23-top3-desktop')
    for (const card of await cards.all()) {
      const photo = await showVisit(card)
      if (offline) await photo.locator('.place-frame > :is(img,.trip-art)').waitFor()
      else await photo.locator('img').evaluate(el=>el.decode())
    }
    assert.equal(await cards.locator('.place-view').count(),body.options.length)
    await capture(page,run,'23-top3-visits-desktop')
    for (const card of await cards.all()) await card.locator('button.compare-stop[aria-expanded="true"]').click()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.setViewportSize(mobile)
    await capture(page, run, '24-top3-mobile')
    assert.ok(body.related.length && body.discovery.length, '전시 요청의 연관·발견 영역이 각각 표시되어야 한다')
    const alternative = body.related[0]
    const selected = await postFromScreen(page, '/api/plans', () => page.getByRole('region', { name: '또 다른 선택', exact: true })
      .locator('[data-option="' + alternative.option_id + '"] button.compare-choose').click())
    assert.equal(selected.sent.option_id, alternative.option_id)
    pick = selected.body
    assert.deepEqual(pick.course.stop_ids, alternative.stop_ids)
    assert.ok(!JSON.stringify(pick.course).includes(styleText))
    await page.waitForURL('**/#plan/' + pick.id)
    for (const mode of ['P&J', 'P', 'J']) {
      const actual=await applyMode(page,mode)
      const guide = page.locator('[data-guide="' + mode + '"]')
      await guide.first().waitFor()
      assert.deepEqual(await get('/api/plans/'+pick.id),pick)
      assert.equal(actual.style, mode)
      assert.equal(actual.version,pick.version)
      assert.deepEqual(actual.course, {...pick.course, style:mode})
      assert.deepEqual(actual.progress,pick.progress)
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
    const created = await other.request.post(origin + '/api/register', { headers, data: { nickname: '검증동행', gender:'other', age:30, country:'KR', region:'서울',
      email: 'extra-' + Date.now() + '@example.com', password, password_confirm: password } })
    assert.equal(created.status(), 201)
    if (noProfile) await noProfile(other.request,headers)
    assert.equal((await other.request.get(origin + '/api/plans/' + pick.id)).status(), 404)
    assert.equal((await other.request.post(origin+'/api/plans/'+pick.id+'/preview',{headers,data:{style:'P'}})).status(),404)
    assert.equal((await other.request.patch(origin+'/api/plans/'+pick.id+'/progress',{headers,data:{action:'next',revision:pick.progress.revision,style:'P'}})).status(),404)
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
  await chooseDates(page, saturday, beyondWeek)
  const over = await postFromScreen(page, recommend, () => send(page, '스타일 생략').click())
  assert.equal(over.body.status, 'unsupported')
  assert.equal(over.body.options.length, 0)
  await results(page).getByRole('status').filter({ hasText: over.body.message }).waitFor()
  note('8일 범위 안내', over.body)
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
  await page.locator('.chat-history summary').click()
  await send(page, '여행 스타일 수정').click()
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
  if (sparse.body.options.length) {
    const info=await showInfo(results(page).locator('.chat-result-heading'),'conditions')
    assert.ok((await info.innerText()).includes(sparse.body.message))
  } else await results(page).getByRole('status').filter({ hasText: sparse.body.message }).waitFor()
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
    .locator('[data-option="' + surprise.option_id + '"] button.compare-choose').click())
  assert.equal(discovered.sent.option_id, surprise.option_id)
  assert.deepEqual(discovered.body.course.stop_ids, surprise.stop_ids)
  await page.waitForURL('**/#plan/' + discovered.body.id)
  for (const mode of ['P&J', 'P', 'J']) {
    const current=await applyMode(page,mode)
    await page.locator('[data-guide="' + mode + '"]').first().waitFor()
    assert.deepEqual(await get('/api/plans/'+discovered.body.id),discovered.body)
    assert.equal(current.style, mode)
    assert.deepEqual(current.course, {...discovered.body.course,style:mode})
    assert.equal(current.version,discovered.body.version)
  }
  evidence.push({ selection: '뜻밖의 발견', ids: surprise.stop_ids, styles: ['P&J', 'P', 'J'] })
  await openConversation(page)
  await enterMood(page, '설레.')
  await chooseDates(page, friday, saturday)
  await editor.fill('술을 마시며 춤추고 사람들과 어울리고 싶어.')
  const night = await postFromScreen(page, recommend, () => editor.press('Enter'))
  await compareCards(page, night.body)
  for (const option of night.body.options) {
    assert.equal(option.days.filter(day => day.free_day).length, 0)
    assert.ok(option.days.every(day=>day.stops.length>0))
    const core = option.days.flatMap(day => day.stops).find(stop => stop.role === 'anchor')
    assert.ok(['자유 댄스', '음주'].every(activity => core.place.activities.includes(activity)))
  }
  note('음주·춤·교류 · 밤 문화 방문과 다음 날 방문', night.body)
  const nightPick = await postFromScreen(page, '/api/plans', () => send(page, 'TOP 1 코스 선택').click())
  await page.waitForURL('**/#plan/' + nightPick.body.id)
  for (const mode of ['P&J', 'P', 'J']) {
    await applyMode(page,mode)
    await page.locator('[data-guide="' + mode + '"]').first().waitFor()
    assert.equal(await page.locator('[data-guide="'+mode+'"]').count(),2)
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
  // [PnJ 적용] 합성 문장으로 첫 공감의 피로 오인과 결과 아래 후속 대화의 기존 카드 보존을 확인한다.
  await page.setViewportSize(desktop)
  await openConversation(page)
  const gameState = await enterMood(page, '게임에서 포켓몬 방전 기술을 썼어요.')
  assert.ok(!gameState.emotions.includes('피로') && !gameState.talk_cues.includes('피로'))
  await page.getByText('게임에서 쓰는 기술 얘기군요.',{exact:false}).waitFor()
  await capture(page, run, '31-context-desktop')
  await page.setViewportSize(mobile)
  await openConversation(page)
  await enterMood(page, '오늘은 혼코노 갔다가 혼밥하고 싶어요.')
  await page.getByText('이어서 혼자서 맛있는 한 끼', {exact:false}).waitFor()
  await capture(page, run, '32-context-mobile')
  await openConversation(page)
  await enterMood(page, '회사 일이 드디어 끝났어. 몸은 힘든데 기분은 홀가분하네.')
  await chooseDates(page,saturday,saturday)
  const styleField = page.getByLabel('원하는 여행 스타일', {exact:true})
  await styleField.fill('전시를 보고 싶어요. 술은 피하고 싶어요.')
  const initialTurn = await postFromScreen(page,recommend,()=>styleField.press('Enter'))
  assert.ok(initialTurn.body.options.length > 0)
  const extraField = page.getByLabel('추가 여행 요청',{exact:true})
  for (const [phrase,action] of [['아니 그냥 됐어','chat'],['두 번째 코스에서 카페만 빼 줘','partial']]) {
    await extraField.fill(phrase)
    const {body} = await postFromScreen(page,recommend,()=>extraField.press('Enter'))
    assert.ok(body.keep_result)
    assert.equal(body.dialog.action,action)
    await page.getByText(body.message,{exact:false}).first().waitFor()
    await compareCards(page,initialTurn.body)
  }
  await capture(page,run,'33-kept-mobile')
  await writeFile(path.join(run, 'travel-chat-browser.json'), JSON.stringify(evidence, null, 2), 'utf8')
  await link(page, '홈').click()
  return '2개 홈 메뉴 → 여행 친구 대화·공감·날짜 → 실제 MCP 개인화 TOP3 → 동일 계획 P/P&J/J, 재로그인 복원, 다일·날짜 미정·모의 503 재시도와 실제 성공'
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
    const info=await showInfo(results(page).locator('.chat-result-heading'),'caution')
    await info.filter({hasText:'추가 방문은 보류'}).waitFor()
  }
  await box.scrollIntoViewIfNeeded()
  assert.equal(await page.getByRole('alert').count(),0)
  const b=await follow('카페만 취소해 주세요.',2)
  assert.deepEqual(b.body.state.desired,['전시'])
  assert.ok(b.body.state.avoided.includes('음주') && !b.body.state.avoided.includes('카페'))
  await page.locator('.chat-history summary').filter({hasText:'대화 내용과 조건 수정'}).click()
  assert.deepEqual(await page.locator('.chat-turns li').allTextContents(),b.sent.refinements)
  await send(page,'여행 스타일 수정').click()
  await send(page,'2번째 추가 요청 빼기').click()
  assert.equal(await page.locator('.chat-turns li').count(),1)
  // 화면에서 요청을 뺀 뒤 서버가 최신 배열로 재계산하는지 확인한다. 이전 결과를 그대로 보여주면 실패한다.
  const edited=await postFromScreen(page,recommend,()=>style.press('Enter'))
  assert.deepEqual(edited.sent.refinements,[text])
  assert.ok(edited.body.state.desired.includes('카페') && edited.body.state.avoided.includes('음주'))
  await compareCards(page,edited.body)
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
  assert.ok(stay.body.options.every(o=>['candidate','unverified'].includes(o.days[0].lodging_request?.status) && !o.days[1].free_day && o.days[1].stops.length))
  const days=await follow('첫날 밤에 클럽을 가고 둘째 날은 쉬고 싶어요.',2)
  assert.ok(days.body.options.every(o=>o.days[0].lodging_request?.kind==='호텔'))
  assert.ok(days.body.options.every(o=>o.days[0].stops.length && o.days[1].stops.length))
  await box.scrollIntoViewIfNeeded()
  await box.screenshot({path:path.join(run,'29-refinement-mobile.png')})
  await capture(page,run,'30-night-mobile')
  const saved=await postFromScreen(page,'/api/plans',()=>send(page,'TOP 1 코스 선택').click())
  await page.waitForURL('**/#plan/'+saved.body.id)
  for (const mode of ['P&J','P','J']) {
    const plan=await applyMode(page,mode)
    await page.locator('[data-guide="'+mode+'"]').first().waitFor()
    await page.getByLabel('숙박 희망',{exact:true}).waitFor()
    assert.deepEqual(await (await page.request.get(new URL('/api/plans/'+saved.body.id,page.url()).href)).json(),saved.body)
    assert.deepEqual(plan.course.days.map(d=>d.date),saved.body.course.days.map(d=>d.date))
    for(const d of saved.body.course.days)for(const stop of d.stops.filter(s=>s.role==='anchor'||s.required))assert.ok(plan.course.stop_ids.includes(stop.place.id))
    assert.equal(plan.style,mode)
  }
  assert.ok(!JSON.stringify(saved.body.course).includes(days.sent.refinements[1]))
  await writeFile(path.join(run,'refinements.json'),JSON.stringify(rows,null,2),'utf8')
  assert.ok(await page.evaluate(()=>!localStorage.length && !sessionStorage.length))
  await link(page,'홈').click()
}
