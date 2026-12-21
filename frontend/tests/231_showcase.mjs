// [수업 기반] 01_Python/01_basic.py 69~83행의 목록·사전, 08/02 langgraph_conditional_edge.py 94~116행의 조건 분기.
// [PnJ 적용] 014 합성 회원의 실제 전시 추천을 받아 074의 소개·재시도·장소 사진과 230의 비교 결과를 검증한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import { readFile, writeFile } from 'node:fs/promises'
import { change, current, hold } from './220_friend_chat.mjs'
import { compareRoutes } from '../src/230_route_changes.js'

// 후보 번호와 점수가 달라져도 장소 순서가 같으면 새 동선이 아니다.
function compareCases() {
  const fixture = routes=>({options:routes.map(stop_ids=>({stop_ids,
    days:[{stops:stop_ids.map(id=>({place:{id,name_ko:'장소'+id}}))}]}))})
  const cases = [
    [[[1],[2]],[[1],[2]],0,[]],
    [[[1],[2]],[[2],[1]],0,['추천 순위 변경']],
    [[[1,2]],[[2,1]],1,['1번 코스 · 방문 순서 변경']],
    [[[1,2]],[[1,3]],1,['1번 코스 · 장소2 → 장소3']],
    [[[1,2]],[[1,2,3]],1,['1번 코스 · 장소3 추가']],
    [[[1,2]],[[2]],1,['1번 코스 · 장소1 제외']],
    [[[1],[2]],[[1]],0,['추천 수 · 2 → 1']],
    [[[1],[2]],[[1],[2],[3]],1,['추천 수 · 2 → 3','3번 코스 · 새 동선']],
    [[[1],[2]],[[2],[3]],1,['추천 순위 변경','2번 코스 · 새 동선']],
    [[[1,2],[3]],[[3],[2,1]],1,['추천 순위 변경','2번 코스 · 방문 순서 변경']],
  ]
  for (const [before, after, added, changes] of cases) {
    const value = compareRoutes(fixture(before), fixture(after))
    assert.equal(value.added, added)
    assert.deepEqual(value.changes, changes)
  }
  return cases.length
}

// [추가 개념] 실제 조회 자료를 메모리에서만 두 방문지로 조합한다. 사진 1의 404 이후
// 사진 2로 바뀔 때 장소명·출처·지도도 방문지 2의 정보인지 확인한다. 모의 코스는 저장하지 않는다.
async function checkCover(page, result, submit, run) {
  const read = async file=>JSON.parse(await readFile(new URL(file, import.meta.url),'utf8'))
  const { photos } = await read('../src/180_place_photos.json')
  const { places } = await read('../../data/processed/tourism/recommendations.json')
  const [a,b] = places.filter(p=>photos[p.id] && !p.operator_url &&
    !result.options.some(c=>c.stop_ids.includes(p.id)))
  assert.ok(a && b && photos[a.id].file !== photos[b.id].file)
  const first = structuredClone(result.options[0])
  const day = first.days[0]
  const stop = day.stops[0]
  day.stops = [{...stop,role:'anchor',place:{...a,image_url:null}},{...stop,role:'nearby',place:b}]
  first.stop_ids = [a.id,b.id]
  const broken = '**/api/place-photos/'+photos[a.id].file
  await page.route(broken,route=>route.fulfill({status:404}),{times:1})
  const failure = page.waitForResponse(broken)
  await submit([first])
  assert.equal((await failure).status(),404)
  const photo = page.locator('.chat-card-image .place-view[data-stage="photo"][data-anchor-id="'+a.id+'"][data-id="'+b.id+'"]')
  await photo.waitFor()
  const image = photo.locator('img[data-id]')
  assert.equal(await image.getAttribute('src'),'/api/place-photos/'+photos[b.id].file)
  assert.equal(await image.getAttribute('alt'),b.name_ko+' 사진')
  const caption = photo.locator('figcaption a')
  assert.equal(await caption.getAttribute('href'),photos[b.id].url)
  const text = await caption.innerText()
  assert.ok([b.name_ko,photos[b.id].credit,photos[b.id].license].every(x=>text.includes(x)))
  assert.ok(decodeURIComponent(await photo.locator('a.place-frame').getAttribute('href')).includes(b.name_ko))
  await photo.screenshot({path:path.join(run,'showcase-cover-mock.png')})
}

export async function verifyShowcase(page,{origin,run,desktop,mobile}) {
  const checks = [], comparisons = compareCases()
  const draft = page.locator('.chat-compose textarea')
  const refine = page.locator('.chat-refine textarea')
  const cards = page.locator('.chat-results > .chat-course-grid > article[data-option]')
  const shown = page.locator('.chat-results [data-present="ready"]')
  const noImage = async ()=>assert.equal(await page.locator('.chat-results .trip-present img').count(),0)
  const endpoint = '**/api/travel/recommend'
  const picture = '**/friends/Yuri/Yuri_present_1.webp*'
  const calls = []
  const track = req=>{ if (req.url().endsWith('/api/travel/recommend')) calls.push(req.method()) }
  page.on('request',track)
  await page.setViewportSize({...desktop,height:768})
  await page.goto(origin+'/#home')
  await page.locator('a[href="#travel"]').click()
  await current(page,'default').waitFor()
  await draft.fill('오늘은 기분이 좋아요.')
  await draft.press('Enter')
  await page.locator('.chat-dates').waitFor()
  const day = new Date()
  day.setDate(day.getDate()+7+(6-day.getDay()))
  const date = [day.getFullYear(),String(day.getMonth()+1).padStart(2,'0'),String(day.getDate()).padStart(2,'0')].join('-')
  await page.getByLabel('시작일',{exact:true}).fill(date)
  await page.getByLabel('종료일',{exact:true}).fill(date)
  await page.getByRole('button',{name:'날짜 확인',exact:true}).click()
  await draft.fill('실내 전시를 보고 싶어요.')
  const pending = page.waitForResponse(endpoint,{timeout:125000})
  await draft.press('Enter')
  const response = await pending
  assert.equal(response.headers()['x-pnj-stage'],'lookup')
  const result = await response.json()
  assert.ok(result.retrieval.length && result.retrieval.every(call=>!call.failure))
  assert.equal(result.options.length,3)
  await refine.waitFor()
  assert.equal(await cards.count(),3)
  await noImage()
  await change(page,'min',true)
  await noImage()
  checks.push('실제 전시 추천, 미선택·민 소개 제외')

  // 첫 사진 요청 자체를 실패시켜 캐시에 남은 성공본으로 오류가 가려지지 않게 한다.
  await page.route(picture,route=>route.fulfill({status:404}),{times:1})
  const failure = page.waitForResponse(picture)
  await change(page,'yuri',true)
  assert.equal((await failure).status(),404)
  await page.locator('.chat-results .trip-present img').waitFor({state:'detached'})
  assert.ok(await page.locator('.chat-results h2').first().isVisible())
  assert.equal(await cards.count(),3)
  checks.push('소개 이미지 404 후 제목·카드 유지')
  await change(page,'jun',true)
  await noImage()
  await change(page,'yuri',true)
  await shown.waitFor()
  const size = await shown.evaluate(async img=>{
    await img.decode()
    return [new URL(img.currentSrc).pathname,img.naturalWidth,img.naturalHeight]
  })
  assert.ok(size[0]==='/friends/Yuri/Yuri_present_1.webp' && size[1]>0 && size[2]>0)
  assert.deepEqual(calls,['POST'])
  checks.push('준에서 유리 복귀, 이미지 복구, 추가 추천 호출 없음')

  const question = '다른 전시도 찾아주세요.'
  const delayed = await hold(page,'recommend',false)
  try {
    await refine.fill(question)
    await refine.press('Enter')
    await page.locator('.chat-refine .chat-wait').waitFor()
    await noImage()
  } finally {
    delayed.release()
  }
  await page.locator('.chat-refine [role="alert"]').waitFor()
  await noImage()
  assert.equal(await refine.inputValue(),question)
  checks.push('추가 요청 지연·503 소개 제외와 초안 유지')

  // 같은 실제 결과를 응답으로 다시 보내거나 개수만 줄인다. 실제 재추천 품질은 227에서 따로 확인한다.
  async function submit(options,retry=false) {
    const json = {...result,options,related:[],discovery:[],status:options.length?'ok':'empty',
      message:'화면 검증용 응답',keep_result:false,keep_draft:false}
    await page.route(endpoint,route=>route.fulfill({json}),{times:1})
    if (!retry) await refine.fill(question)
    const done = page.waitForResponse(endpoint)
    if (retry) await page.getByRole('button',{name:'다시 시도',exact:true}).click()
    else await refine.press('Enter')
    assert.ok((await done).ok())
    await page.waitForFunction(()=>document.querySelector('.chat-refine textarea')?.value==='')
    assert.equal(await cards.count(),options.length)
  }
  await submit(result.options,true)
  await shown.waitFor()
  assert.equal(await page.locator('.chat-refine [role="alert"]').count(),0)
  assert.ok((await page.locator('.chat-results .route-change').innerText()).includes('방문 장소와 순서는 이전 추천과 같아요.'))
  checks.push('재시도 성공, 같은 동선 유지')
  await page.setViewportSize(mobile)
  for (const count of [1,0]) {
    await submit(result.options.slice(0,count))
    await noImage()
    await page.locator('.chat-shortage').waitFor()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    checks.push('후보 '+count+'개, 소개 제외와 부족 안내')
  }
  await checkCover(page,result,submit,run)
  checks.push('표지 404 뒤 다른 방문지 사진·장소명·출처·지도 동기화')
  assert.equal(calls.length,6)
  await change(page,'default',true)
  await page.goto(origin+'/#home')
  await page.setViewportSize(mobile)
  page.off('request',track)
  const report = {checks,comparisons,size,real:1,mocked:calls.length-1}
  await writeFile(path.join(run,'showcase.json'),JSON.stringify(report,null,2),{flag:'wx'})
  return '소개·표지 '+checks.length+'묶음, 동선 비교 '+comparisons+'건'
}
