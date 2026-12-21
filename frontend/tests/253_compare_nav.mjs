// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 집합을 화면 폭별 측정과 중복 검사에 적용.
// [PnJ 적용] 014·243의 격리 추천 결과 → 기본 상태 측정, 비교 조작과 바로가기 화면 검증.
import assert from 'node:assert/strict'
import path from 'node:path'
import {readFile,writeFile} from 'node:fs/promises'
import process from 'node:process'

const sizes = [[1366,768],[1920,1080],[390,844],[320,720]]
const snap = (page,run,name) => page.screenshot({path:path.join(run,name+'.png'),animations:'disabled'})
// 세 바로가기 모두 같은 화면 상단 허용 오차로 검사한다.
function startsInView(el) {
  const {top}=el.getBoundingClientRect()
  return top>=-1 && top<innerHeight
}

async function waitLayout(page) {
  await page.evaluate(async()=>{
    await document.fonts.ready
    await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
  })
}

// 같은 결과의 첫 번째 '일차별 방문지 이름'을 비교한다. 사진 출처에 우연히 등장한 이름은 세지 않는다.
export async function measure(page,run,first,baseline) {
  const original=page.viewportSize()
  const routes=first.options.map(c=>c.days.map(d=>({date:d.date,ids:d.stops.map(s=>s.place.id),names:d.stops.map(s=>s.place.name_ko)})))
  const selector=baseline?'.chat-route .place-search > span:first-child':'.compare-stop .stop-name'
  const firstPlace=page.locator('.chat-course-grid').first().locator(selector).first()
  await firstPlace.waitFor()
  assert.equal((await firstPlace.innerText()).trim(),routes[0][0].names[0])
  const measures=[]
  for (const [width,height] of sizes) {
    await page.setViewportSize({width,height})
    await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
    await waitLayout(page)
    await page.waitForTimeout(250)
    const values=await firstPlace.evaluate(el=>{
      const root=document.documentElement
      const rect=el.getBoundingClientRect()
      const box=document.querySelector('.chat-results')
      const length=node=>Array.from(node.innerText.replace(/\s/g,'')).length
      const menu=document.querySelector('.trip-shortcuts')?.getBoundingClientRect()
      const covered=menu && innerWidth>=1280 && menu.right>box.getBoundingClientRect().left
      return {width:innerWidth,height:innerHeight,covered,scrollHeight:root.scrollHeight,firstY:rect.top+scrollY,
        fromResults:rect.top-box.getBoundingClientRect().top,firstVisible:rect.top>=0 && rect.bottom<=innerHeight,
        text:length(document.body),resultsText:length(box),overflow:root.scrollWidth-innerWidth}
    })
    measures.push(values)
    await snap(page,run,width+'-compare')
    await page.screenshot({path:path.join(run,width+'-full.png'),fullPage:true,animations:'disabled'})
    assert.ok(values.overflow<=1 && !values.covered)
  }
  await writeFile(path.join(run,'metrics.json'),JSON.stringify({baseline,routes,measures},null,2))
  if(!baseline) {
    const previous=process.env.PNJ_COMPARE_BEFORE
    if(previous) {
      assert.match(previous,/^browser-[a-zA-Z0-9_-]+$/)
      const old=JSON.parse(await readFile(path.join(run,'..',previous,'metrics.json'),'utf8'))
      assert.equal(old.baseline,true)
      assert.deepEqual(routes,old.routes,'동일 추천 결과의 일차·장소·순서 대조')
      const reduction=measures.map((row,i)=>{
        const before=old.measures[i]
        assert.deepEqual([row.width,row.height],[before.width,before.height])
        return {width:row.width,scrollHeight:before.scrollHeight-row.scrollHeight,
          firstY:before.firstY-row.firstY,resultsText:before.resultsText-row.resultsText}
      })
      await writeFile(path.join(run,'delta.json'),JSON.stringify({previous,reduction},null,2))
      assert.ok(reduction.every(r=>r.scrollHeight>0 && r.firstY>0 && r.resultsText>0))
    }
    assert.ok(measures.every(row=>row.firstVisible),'첫 일차의 실제 장소명이 첫 화면에 있어야 한다.')
  }
  await page.setViewportSize(original)
}

// 조작 도중 요청 횟수는 전송 시점에 측정한다. URL 파라미터와 계정 정보는 기록하지 않는다.
function observePosts(page) {
  const paths=[]
  function record(r) {
    const url=new URL(r.url())
    if(url.pathname.startsWith('/api/') && r.method()!=='GET' && r.method()!=='OPTIONS')paths.push(url.pathname)
  }
  page.on('request',record)
  return ()=>{page.off('request',record);return paths}
}

// 실제 메뉴 버튼으로만 이동한다. 넓은 화면은 키보드로, 모바일에서는 터치로 도착 확인.
function shortcuts(page,run) {
  const {width}=page.viewportSize()
  const nav=page.locator('nav.trip-shortcuts')
  const bottom=width<1280
  const narrow=width<500
  async function jump(key,shot) {
    const button=nav.locator('[data-go="'+key+'"]')
    if(bottom && ['top','bottom'].includes(key)){
      assert.equal(await button.count(),0)
      await page.evaluate(k=>scrollTo({top:k==='top'?0:document.documentElement.scrollHeight,behavior:'instant'}),key)
      await waitLayout(page)
      return
    }
    if(bottom && key!=='courses')await nav.locator(key.startsWith('day-')?'[data-menu=days]':'[data-menu=more]').tap()
    await button.waitFor()
    if(shot)await snap(page,run,width+'-'+shot)
    if(narrow)await button.tap()
    else await button.press('Enter')
    if(bottom && key!=='courses')await button.waitFor({state:'hidden'})
    await waitLayout(page)
  }
  return jump
}

async function checkDayRows(page) {
  const groups=await page.locator('.chat-course-grid').first().evaluate(node=>{
    const result={}
    for(const day of node.querySelectorAll('[data-jump^="day-"]')) {
      const rect=day.getBoundingClientRect()
      if(!rect.width)continue
      const key=day.dataset.jump
      const starts=result[key]??=[]
      starts.push(rect.top)
    }
    return result
  })
  for(const starts of Object.values(groups))assert.ok(Math.max(...starts)-Math.min(...starts)<2)
  return groups
}

export async function inspectComparison(page,run,first) {
  const {width}=page.viewportSize()
  const mobile=width<500
  const close=observePosts(page)
  const jump=shortcuts(page,run)
  const tabs=page.locator('.compare-tabs [role=tab]:visible')
  const firstGrid=page.locator('.chat-course-grid').first()
  const options=first.options
  const card=i=>firstGrid.locator('[data-option="'+options[i].option_id+'"]')
  const stop=i=>card(i).locator('.compare-stop').first()
  const expanded=i=>card(i).locator('.compare-open:visible')
  await page.emulateMedia({reducedMotion:'reduce'})
  const aligned=await checkDayRows(page)
  assert.equal(Object.keys(aligned).length,options[0].days.length)
  if(mobile)assert.equal(await tabs.count(),options.length)
  for(const [i,option] of options.entries()){
    if(mobile)await tabs.nth(i).tap()
    assert.deepEqual(await card(i).locator('.compare-stop .stop-name:visible').allInnerTexts(),
      option.days.flatMap(day=>day.stops.map(s=>s.place.name_ko)))
    assert.equal(await expanded(i).count(),0)
    if(mobile)await stop(i).tap()
    else await stop(i).press('Space')
    assert.equal(await stop(i).getAttribute('aria-expanded'),'true')
    await expanded(i).locator('.place-view').waitFor()
    assert.equal(await expanded(i).locator('.place-view').getAttribute('data-id'),option.days[0].stops[0].place.id)
    assert.ok(await expanded(i).locator('a[href]').count()>0)
    if(i===0) {
      await stop(0).evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
      await page.waitForTimeout(220)
      await snap(page,run,width+'-opened')
    }
  }
  if(!mobile) {
    assert.equal(await firstGrid.locator('.compare-open:visible').count(),options.length)
    await checkDayRows(page)
  }
  for(let i=options.length-1;i>=0;i--){
    if(mobile)await tabs.nth(i).tap()
    if(await stop(i).getAttribute('aria-expanded')==='true')await stop(i).click()
    assert.equal(await expanded(i).count(),0)
  }
  const why=card(0).locator('.compare-info button').filter({hasText:'이유'}).first()
  await why.focus()
  await why.press('Enter')
  assert.equal(await why.getAttribute('aria-expanded'),'true')
  await page.keyboard.press('Escape')
  assert.equal(await why.getAttribute('aria-expanded'),'false')
  await jump('top')
  await page.waitForFunction(()=>scrollY===0)
  await jump('bottom')
  await page.waitForFunction(()=>scrollY+innerHeight>=document.documentElement.scrollHeight-1)
  await jump('courses')
  for(let i=1;i<=options[0].days.length;i++){
    await jump('day-'+i,i===2?'shortcut':null)
    const row=card(0).locator('[data-jump="day-'+i+'"]')
    assert.ok(await row.evaluate(startsInView))
    // 모바일 일차 목록은 닫으면 DOM에서 사라진다. 하단에 남는 현재 일차 버튼으로 검사한다.
    const current=width<1280
      ? page.locator('[data-menu=days][aria-current="location"]').filter({hasText:i+'일차'})
      : page.locator('[data-go="day-'+i+'"][aria-current="location"]')
    await current.waitFor({state:'visible'})
    if(mobile && i===2){
      // 추천 탭을 넘겨도 읽던 일차가 화면에서 사라지지 않는지 확인한다.
      for(const n of [1,0]){
        await tabs.nth(n).tap()
        await waitLayout(page)
        const next=card(n).locator('[data-jump="day-2"]')
        assert.ok(await next.evaluate(startsInView))
      }
    }
  }
  const refine=page.locator('.chat-refine textarea')
  const draft='작성 중인 추가 조건'
  await jump('refine')
  assert.ok(await refine.evaluate(el=>el===document.activeElement))
  await refine.fill(draft)
  for (const name of ['dates','style','mood']) {
    await jump(name)
    const form=page.locator('.compare-edit[data-jump="'+name+'"]')
    const field=form.locator('textarea, input[type=date]').first()
    await field.waitFor()
    assert.ok(await field.evaluate(el=>el===document.activeElement),name)
    if(name==='dates')await snap(page,run,width+'-edit')
    await form.locator('button.edit-cancel').click()
    assert.equal(await refine.inputValue(),draft)
  }
  await jump('friend')
  await page.locator('dialog.friend-dialog[open]').waitFor()
  await page.keyboard.press('Escape')
  await page.locator('dialog.friend-dialog[open]').waitFor({state:'hidden'})
  assert.equal(await refine.inputValue(),draft)
  await refine.fill('')
  await page.locator('.second-night:visible').first().click()
  await page.locator('.stay-confirm button:visible').first().waitFor()
  await waitLayout(page)
  // 모바일 다국어에서 같은 코스와 날짜, 날씨의 미확인 근거를 계속 열 수 있어야 한다.
  const change=page.locator('.travel-chat > .proof-language')
  await change.click()
  await page.getByRole('heading',{name:'Your trips',exact:true}).waitFor()
  await page.locator('.chat-result-heading button[data-info=weather]').click()
  const report=page.locator('.chat-result-heading .info-detail')
  assert.ok((await report.innerText()).includes(options[0].days.at(-1).date))
  await snap(page,run,width+'-weather-en')
  await report.locator('button.info-close').click()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await change.click()
  const writes=close()
  await writeFile(path.join(run,width+'-actions.json'),JSON.stringify({aligned,writes,options:options.length,days:options[0].days.length,
    interaction:mobile?'touch':'keyboard',edits:['dates','style','mood','friend','refine']},null,2))
  assert.deepEqual(writes,[])
  await page.emulateMedia({reducedMotion:'no-preference'})
}

export async function selectCourse(page,button,option,simulateFailure,run) {
  const close=observePosts(page)
  const saving=r=>new URL(r.url()).pathname==='/api/plans' && r.request().method()==='POST'
  if(simulateFailure) {
    // 저장 요청을 가로채므로 첫 실패 때 DB에 쓴 항목은 없다. 재시도만 실제 서버에 도달한다.
    await page.route('**/api/plans',r=>r.fulfill({status:503,json:{detail:'저장 연결을 확인해 주세요.'}}),{times:1})
    const [failure]=await Promise.all([page.waitForResponse(saving),button.click()])
    assert.equal(failure.status(),503)
    await page.getByText('저장 연결을 확인해 주세요.').first().waitFor()
    await snap(page,run,page.viewportSize().width+'-save-failed')
  }
  await button.waitFor()
  assert.ok(await button.isEnabled())
  const [response]=await Promise.all([page.waitForResponse(saving),button.evaluate(el=>{el.click();el.click()})])
  assert.ok(response.ok())
  assert.equal(response.request().postDataJSON().option_id,option.option_id)
  const saved=await response.json()
  assert.equal(saved.style,'P&J')
  assert.equal(saved.course.style,'P&J')
  await page.locator('.trip-guide .mode-map').first().waitFor()
  assert.deepEqual(close(),simulateFailure?['/api/plans','/api/plans']:['/api/plans'])
  return saved
}

export async function inspectDetail(page,run,plan) {
  const close=observePosts(page)
  const {width}=page.viewportSize()
  const jump=shortcuts(page,run)
  if(width>=1280)assert.ok(await page.evaluate(()=>document.querySelector('.trip-shortcuts').getBoundingClientRect().right<=document.querySelector('.trip-guide').getBoundingClientRect().left),'고정 메뉴와 상세 본문 분리')
  const stops=page.locator('.trip-guide [data-stop-id]')
  assert.equal(await stops.locator('.place-view:visible').count(),plan.course.stop_ids.length)
  assert.equal(await stops.locator('h3 .place-search:visible').count(),plan.course.stop_ids.length)
  const days=page.locator('.mode-days button[aria-pressed]')
  await jump('top')
  await snap(page,run,width+'-selected')
  for(const [i,d] of plan.course.days.entries()){
    await jump('day-'+(i+1))
    assert.equal(await days.nth(i).getAttribute('aria-pressed'),'true')
    const title=page.locator('.guide-day').nth(i)
    assert.ok((await title.innerText()).includes(d.date))
    assert.ok(await title.evaluate(startsInView))
    if(!i)await snap(page,run,width+'-day-detail')
  }
  await jump('day-1')
  assert.deepEqual(close(),[])
}
