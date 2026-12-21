// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합, 08/02 94~110행 상태 확인.
// [PnJ 적용] 014의 격리 회원으로 초안과 실제 전송값, 대화 복구, 모드 변경·저장 결과를 대조한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import {readFile,writeFile} from 'node:fs/promises'
import {change} from './220_friend_chat.mjs'

// 첨부 자료는 회귀용 입력으로만 읽고 실제 대화와 회원 정보는 결과 파일에 남기지 않는다.
export async function tripModes(page,{origin,run,action,login,logout,baseline,routes,compare,compareNav}) {
  const audit=['cozy-v2','cozy-chat','cozy-companion','cozy-companion-followup','travel-chat-unified'].includes(process.env.PNJ_CHECK_APP) && compareNav ? await import('./259_cozy_v2.mjs'):null
  const nav=compareNav?await import('./253_compare_nav.mjs'):null
  const {setup,cases}=JSON.parse(await readFile(path.join(run,process.env.PNJ_CHECK_APP==='course-fix'?'../../../phase12-11/source/cases.json':'../../phase12-11/source/cases.json'),'utf8'))
  const companion=process.argv.includes('--companion')
  const chatTest=companion || process.argv.includes('--edit-chat')
  if(chatTest)setup.selected_dates=['2026-12-21','2026-12-23']
  const [prompt,...follow]=cases[0].turns
  const input=page.locator('.chat-compose textarea')
  const refine=page.locator('.chat-refine textarea:enabled')
  // 모바일에서 탭 하나만 보여도 실제 비교 가능한 안은 탭 전체다. 보조 추천을 합산하지 않는다.
  const cards=page.locator('.chat-course-grid').first().locator('.chat-course[data-option]')
  const tabs=page.locator('.chat-course-grid').first().locator('.compare-tabs [role=tab]:visible')
  const countCards=async()=>await tabs.count() || await cards.count()
  const receive=async (path,act,method='POST')=>{
    const [r]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+path && r.request().method()===method,{timeout:125000}),act()])
    assert.ok(r.ok(),path+' '+r.status())
    return r.json()
  }
  const desktop=[1366,compareNav?768:900]
  for(const [width,height] of (baseline?[desktop]:[desktop,[390,844]])){
    const view=width===1366?compare:null
    const shot=async tag=>{
      await page.screenshot({path:path.join(run,width+'-'+tag+'.png'),animations:'disabled',fullPage:true})
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),tag)
    }
    const record=[]
    const save=async()=>writeFile(path.join(run,width+'-trace.json'),JSON.stringify(record,null,2))
    await page.setViewportSize({width,height})
    await page.goto(origin+'/#travel')
    const who=page.locator('.chat-avatar').first()
    await who.locator('.friend-opener:enabled').waitFor()
    if(await who.getAttribute('data-friend')!=='yuri')await change(page,'yuri')
    if(view) {
      await view(page,'welcome')
      const opener=who.locator('.friend-opener')
      await opener.press('Enter')
      await page.locator('dialog.friend-dialog[open]').waitFor()
      await view(page,'picker')
      await page.keyboard.press('Escape')
      await page.locator('dialog.friend-dialog').waitFor({state:'detached'})
      assert.ok(await opener.evaluate(el=>el===document.activeElement))
    }
    await input.fill(setup.mood)
    const mood=await receive('travel/mood',()=>input.press('Enter'))
    record.push({empathy:mood.empathy,emotions:mood.state.emotions})
    for(const [i,key] of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(setup.selected_dates[i])
    await view?.(page,'dates')
    await action(page,'날짜 확인').click()
    let first
    async function submit(i,value){
      const box=i===0?input:refine
      await box.fill(value)
      if(!i)await shot('draft')
      else if(typeof i==='number')await shot('before'+i)
      if(!i)await view?.(page,'conversation')
      const [sent,body]=await Promise.all([
        page.waitForRequest(r=>r.url().endsWith('/api/travel/recommend')&&r.method()==='POST'),
        receive('travel/recommend',()=>box.press('Enter'))
      ])
      const req=sent.postDataJSON()
      assert.equal(req.text,prompt)
      await refine.waitFor()
      const count=await countCards()
      record.push({i,length:req.text.length,lines:req.text.split('\n').length,dates:[req.start_date,req.end_date],
        turns:req.refinements?.length||0,status:body.status,dialog:body.dialog?.action,message:body.message,reply:body.dialog?.message,
        calls:body.retrieval?.map(r=>[r.tool,r.count,r.failure]), options:body.options.length,count})
      if(i===0)record.at(-1).forecasts=body.forecasts?.map(r=>[r.date,r.status,r.district])
      await save()
      await shot('turn'+i)
      return body
    }
    first=await submit(0,prompt)
    if(companion){
      const {inspect}=await import('./271_companion.mjs')
      await inspect(page,origin,run,first.options,login,logout)
      return '여행 대화와 일정 추가 검사'
    }
    if(chatTest){
      const {inspectChat}=await import('./259_cozy_v2.mjs')
      await inspectChat(page,origin,run,first.options,login,logout)
      return '마포구 여행중 수정 검사'
    }
    if(audit && width===1366)await audit.capture(page,run,'compare',first.options)
    if(nav && width===1366)await nav.measure(page,run,first,baseline)
    if(nav && !baseline)await nav.inspectComparison(page,run,first)
    if(audit)await audit.compareEdit(page,run,origin,first.options)
    await view?.(page,'results','.chat-result-heading')
    await view?.(page,'cards','.chat-course')
    for(const [k,v] of follow.entries())await submit(k+1,v)
    if(baseline)continue
    assert.ok(first.options.length && !mood.state.emotions.includes('기쁨'))
    assert.equal(await countCards(),first.options.length)
    assert.ok(record.slice(2).every(x=>x.count===first.options.length && !x.calls?.length && x.reply))
    assert.ok(first.stay_question)
    const ready=page.locator('.trip-guide')
    const cardCount=await countCards()
    const jump=page.locator('.chat-refine button').filter({hasText:'찾아 둔 코스 보기'})
    await jump.click()
    assert.equal(await countCards(),cardCount)
    const savedTrips=[]
    const open=async (option,rank=0)=>{
      // 해시 이동 직후에는 이전 상세 화면이 남아 있을 수 있다. 이번 결과가 그려진 뒤 탭을 찾는다.
      const choice=page.locator('[data-option="'+option.option_id+'"] button.compare-choose')
      await choice.waitFor({state:'attached'})
      if(await tabs.count())await tabs.nth(rank).click()
      const saved=nav ? await nav.selectCourse(page,choice,option,rank===0 && !savedTrips.length,run)
        : await receive('plans',()=>choice.click())
      await ready.waitFor()
      // 비교 카드는 J 원안이다. 최초 저장과 상세 화면은 P&J, 원안 방문 전체는 J로 대조한다.
      assert.equal(saved.style,'P&J')
      assert.equal(saved.course.style,'P&J')
      assert.deepEqual(await ready.locator('[data-stop-id]').evaluateAll(nodes=>nodes.map(n=>n.dataset.stopId)),saved.course.stop_ids)
      const full=await page.request.post(origin+'/api/plans/'+saved.id+'/preview',{headers:{Origin:origin},data:{style:'J'}})
      assert.ok(full.ok())
      const original=await full.json()
      assert.equal(original.style,'J')
      assert.deepEqual(original.course.stop_ids,option.stop_ids)
      assert.deepEqual(await read(saved.id),saved)
      return saved
    }
    const read=async id=>(await page.request.get(origin+'/api/plans/'+id)).json()
    const checkDays=course=>{
      assert.deepEqual(course.days.map(d=>d.date),[setup.selected_dates[0],'2026-12-25',setup.selected_dates[1]])
      const [a,b,c]=course.days
      assert.ok(a.slots.some(s=>s.id&&s.next_day))
      assert.ok(b.slots.filter(s=>s.id).every(s=>s.from>='15:00'))
      // 이동과 완충까지 포함한 외출 시작 시각을 확인한다.
      assert.equal(b.mode_summary.start,'15:00')
      assert.equal(b.legs[0].from_id,a.lodging_request.place_id)
      assert.equal(b.legs[0].to_id,b.stops[0].place.id)
      assert.ok(b.slots.some(s=>s.id && s.label==='산책'))
      assert.equal(b.weather.status,'irrelevant')
      assert.deepEqual(c.weather.avoid.slice().sort(),['눈','비'])
      for (const d of course.days)assert.ok(d.stops.length)
    }
    const main=first.options[0]
    const modes={}
    checkDays(main)
    const initial=await open(main)
    const maps=routes?routeChecks(page,run,width,height):null
    await maps?.controls(initial)
    if(audit && width===1366)await audit.capture(page,run,'detail',[initial.course])
    await nav?.inspectDetail(page,run,initial)
    if(audit)await audit.conditions(page,run)
    await view?.(page,'saved-detail')
    await view?.(page,'detail-map','.guide-day')
    const btn=style=>page.locator('.style-switch button[aria-label="'+style+'"]')
    // 07차부터 최초 저장은 P&J다. J의 비교 기준은 같은 여행에서 따로 조회한다.
    assert.equal(initial.style,'P&J')
    assert.equal(await btn('P&J').getAttribute('aria-pressed'),'true')
    const detailed=await applyMode(page,'J')
    assert.equal(detailed.style,'J')
    // 먼저 전송된 밀도 응답만 지연한다. 실제 일정과 저장 이력은 그대로 대조한다.
    let release,entered
    const gate=new Promise(resolve=>{release=resolve})
    const arrived=new Promise(resolve=>{entered=resolve})
    const endpoint='**/api/plans/'+initial.id+'/preview'
    await page.route(endpoint,async route=>{
      const response=await route.fetch()
      entered()
      await gate
      await route.fulfill({response}).catch(()=>{})
    },{times:1})
    await btn('P').click()
    await arrived
    await btn('J').click()
    const middle=await receive('plans/'+initial.id+'/preview',()=>btn('P&J').click())
    await page.locator('.style-switch [aria-label="P&J"][aria-pressed=true]').waitFor()
    release()
    await page.waitForTimeout(180)
    assert.equal(await btn('P&J').getAttribute('aria-pressed'),'true')
    await maps?.verify(middle,'late')
    if(audit){
      await page.locator('.trip-hint').first().waitFor()
      assert.ok(await page.locator('.trip-amend').isEnabled())
      assert.ok(await page.locator('.trip-social').isEnabled())
    }
    const lastPreview=await receive('plans/'+initial.id+'/preview',()=>btn('P').click())
    await page.locator('.style-switch [aria-label=P][aria-pressed=true]').waitFor()
    assert.equal(lastPreview.style,'P')
    assert.equal(await btn('P').getAttribute('aria-pressed'),'true')
    await maps?.verify(lastPreview,'preview')
    assert.equal(await page.locator('.style-confirm,.style-cancel,.style-apply').count(),0)
    const again=await applyMode(page,'J')
    assert.deepEqual(again.course,detailed.course)
    assert.deepEqual(await read(initial.id),initial)
    await maps?.verify(detailed,'cancel')
    for(const style of ['P','P&J','J','P']){
      const changed=await applyMode(page,style,async proposed=>{
        await page.locator('.day-plan[data-guide="'+style+'"]').first().waitFor()
        assert.deepEqual(await ready.locator('[data-stop-id]').evaluateAll(nodes=>nodes.map(n=>n.dataset.stopId)),proposed.course.stop_ids)
        checkDays(proposed.course)
        if(!modes[style]){
          await maps?.capture(proposed)
          await view?.(page,'preview-'+style.replace('&',''),'.style-switch')
          await shot('mode-'+style)
        }
      })
      await maps?.verify(changed,'saved')
      if(style==='J')assert.deepEqual(changed.course,detailed.course)
      if(style==='P&J')assert.deepEqual(changed.course,initial.course)
      if(modes[style])assert.deepEqual(changed.course,modes[style])
      modes[style]=changed.course
      if(style==='P'){
        assert.deepEqual(changed.course,lastPreview.course)
        savedTrips[0]=initial
      }
    }
    record.push({modes:Object.values(modes).map(itinerary),unchanged:true,late:true})
    await save()
    await action(page,'추천 결과로').click()
    if(maps && first.options.length>1){
      const another=await open(first.options[1],1)
      await maps.verify(another,'alternative')
      savedTrips.push(another)
      await action(page,'추천 결과로').click()
    }
    // 숙박 선택과 일차 정정을 기존 문맥에 덧붙인다.
    const hotel=await receive('travel/recommend',()=>page.locator('.stay-confirm button').first().click())
    assert.ok(hotel.options.length,hotel.message)
    assert.equal(hotel.options[0].days[0].lodging_request.nights,2)
    assert.equal(hotel.options[0].days[1].stay_over,hotel.options[0].days[0].lodging_request.place_id)
    assert.equal(hotel.options[0].days[2].legs[0].from_id,hotel.options[0].days[1].stay_over)
    await refine.waitFor()
    record.push({sameHotel:itinerary(hotel.options[0])})
    await save()
    const revised=await submit(3,cases.find(c=>c.id==='T15').turns.at(-1))
    await view?.(page,'revised','.chat-result-heading')
    assert.ok(revised.options.length,revised.message)
    const changed=revised.options[0]
    assert.ok(!changed.days[1].slots.some(s=>s.id&&s.label==='산책'))
    assert.ok(changed.days[1].slots.some(s=>s.id&&s.label.includes('식사')))
    for(const index of [0,2]) assert.deepEqual(changed.days[index].stops.map(s=>s.place.id),hotel.options[0].days[index].stops.map(s=>s.place.id))
    const previous=hotel.options[0].days[1]
    const removed=previous.slots.find(s=>s.label==='산책'&&s.id)
    assert.deepEqual(changed.days[1].stops.map(s=>s.place.id),previous.stops.map(s=>s.place.id).filter(id=>id!==removed.id))
    record.push({edited:itinerary(changed)})
    await save()
    const edit=await open(changed)
    await maps?.verify(edit,'edited')
    await applyMode(page,'P&J')
    savedTrips.push(edit)
    await logout(page)
    await login(page,origin)
    await action(page,'마이페이지').click()
    await page.locator('a[href="#plans"]').first().waitFor()
    await view?.(page,'account')
    await page.locator('a[href="#plans"]').first().click()
    await page.locator('a[href="#plan/'+savedTrips[0].id+'"]').waitFor()
    await view?.(page,'saved')
    for(const expected of savedTrips){
      const got=await receive('plans/'+expected.id,()=>page.locator('a[href="#plan/'+expected.id+'"]').click(),'GET')
      assert.deepEqual(got,expected)
      await ready.waitFor()
      await maps?.verify(got,'restored')
      await shot('restored-'+got.style)
      if(audit && expected===savedTrips[0])await audit.editSaved(page,run,origin,
        width===390?await applyMode(page,'J'):got,logout,login,savedTrips[1])
      await page.goto(origin+'/#plans')
    }
    record.push({restored:savedTrips.map(x=>x.style)})
    await save()
    if(maps)await page.emulateMedia({reducedMotion:'no-preference'})
    // 이전 판의 보류 및 조회 실패를 첫 응답에서만 재현한다. 이후 A/B는 일반 서버가 처리한다.
    for(const i of [1,2]){
      await page.goto(origin+'/#home')
      await page.locator('a[href="#travel"]').first().waitFor()
      await page.goto(origin+'/#travel')
      await input.fill(setup.mood)
      await receive('travel/mood',()=>input.press('Enter'))
      for(const [j,key] of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(setup.selected_dates[j])
      await action(page,'날짜 확인').click()
      const pending={...first,options:[],related:[],discovery:[],retrieval:[],status:i===1?'pending_stay':'unavailable',stay_question:null,
        message:i===1?'일차 확인이 필요해요.':'관광 자료를 읽지 못했어요. 다시 조회해 주세요.'}
      await page.route('**/api/travel/recommend',r=>r.fulfill({json:pending}),{times:1})
      await input.fill(prompt)
      await receive('travel/recommend',()=>input.press('Enter'))
      await refine.waitFor()
      assert.equal(await cards.count(),0)
      assert.ok(!/카페/.test(await refine.getAttribute('placeholder')))
      await shot('pending'+i)
      if(i===2){
        // T17 · 같은 장애가 두 번 더 이어지면 이유·입력값을 보여 주고, 복구 뒤 같은 값으로 재시도한다.
        await page.route('**/api/travel/recommend',r=>r.fulfill({json:pending}),{times:2})
        for(const text of follow){
          await refine.fill(text)
          await receive('travel/recommend',()=>refine.press('Enter'))
          await page.locator('.chat-refine [role="alert"]').waitFor()
          await refine.waitFor()
          assert.equal(await refine.inputValue(),text)
          assert.equal(await cards.count(),0)
        }
        await shot('continued-outage')
        await view?.(page,'failure','.chat-refine')
      }
      const resumed=await submit('resume'+i,follow[i-1])
      assert.ok(resumed.retrieval.length && resumed.options.length,resumed.message)
      checkDays(resumed.options[0])
      if(i===1){
        const kept=await submit('afterRecovery',follow[1])
        assert.ok(kept.keep_result && !kept.retrieval?.length)
        assert.equal(await countCards(),resumed.options.length)
      } else if(audit)await audit.applyTemporary(page,origin,resumed.options)
    }
    await save()
    await logout(page)
    await login(page,origin)
  }
  if(baseline)return '검수 요청과 후속 전송 2회 확인'
  return '유리 · 최초와 후속 A/B · 3모드·응답 역전·원안 유지·첫 저장·재로그인 · 연박·일차 수정 · 보류·지속 장애 후 재개'
    +(routes?' · 4폭 약도·3모드·방향·재생·키보드·터치·저장본 대조':'')
}

// [PnJ 적용] T01의 실제 응답을 기준으로 날짜별 본문·약도와 변경 전후 저장 상태를 대조한다.
// 이름이나 좌표를 예시에서 가져오지 않는다. 아래 숫자만 12차-11의 동일 입력 회귀 기준이다.
function routeChecks(page,run,width,height){
  const maps=page.locator('.guide-schedule > section .mode-map')
  const first=maps.first()
  const records=[]
  const days=page.locator('.mode-days button[aria-pressed]')
  const language=page.locator('.trip-guide .proof-language')
  async function log(result){
    records.push(result)
    await writeFile(path.join(run,width+'-routes.json'),JSON.stringify(records,null,2))
  }
  async function verify(plan,step){
    const days=plan.course.days
    const shown=await maps.evaluateAll(nodes=>nodes.map(el=>({
      open:el.open,title:el.querySelector('summary').innerText.trim(),
      ids:[...el.querySelectorAll('.route-stop-list li[data-id]')].map(n=>n.dataset.id),
      legs:[...el.querySelectorAll('.route-segments li')].map(n=>[n.dataset.from||null,n.dataset.to||null])
    })))
    // 3일차 숙소 미확정으로 양쪽 ID가 하나씩 없는 구간도 그대로 남는지 검사한다.
    assert.deepEqual(shown,days.map(d=>({open:true,title:'동선 간의 거리 짐작해보기',
      ids:d.stops.map(s=>s.place.id),legs:d.legs.map(l=>[l.from_id||null,l.to_id||null])})),step+' '+plan.style)
    assert.deepEqual(await page.locator('.trip-guide [data-stop-id]').evaluateAll(nodes=>nodes.map(n=>n.dataset.stopId)),plan.course.stop_ids)
    assert.equal(await page.locator('.mode-breakdown[open],.mode-trip[open]').count(),0)
    await log({step,style:plan.style,days:shown})
  }
  async function controls(plan){
    await verify(plan,'initial')
    const state=value=>page.waitForFunction(value=>document.querySelector('.mode-map').dataset.state===value,value)
    const toggle=async i=>maps.nth(i).locator('summary').first().press('Enter')
    const opened=()=>maps.evaluateAll(nodes=>nodes.map(el=>el.open))
    await first.locator('svg.route-scene').evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}))
    await state('playing')
    assert.equal(await page.locator('.mode-map[data-state="playing"]').count(),1)
    await first.locator('.route-stop').press('Enter')
    await state('done')
    await first.locator('.route-replay').press('Enter')
    await state('playing')
    // 순서를 그리는 동안 실제 핀과 목록의 강조가 함께 움직이는지 화면을 읽는다.
    const play=first.evaluate(el=>new Promise(resolve=>{
      const order=[],positions=new Set(),start=performance.now()
      const sample=()=>{
        const ms=Math.round(performance.now()-start)
        if(el.dataset.state!=='playing'||ms>7000)return resolve({order,ms,moves:positions.size})
        const pin=el.querySelector('.route-pin.is-active')?.dataset
        const item=el.querySelector('.route-stop-list li.is-active')?.dataset
        if(pin && pin.id===item?.id && order.at(-1)!==pin.id)order.push(pin.id)
        const marker=el.querySelector('.route-traveler[visibility="visible"]')
        if(marker)positions.add(marker.getAttribute('transform'))
        requestAnimationFrame(sample)
      }
      sample()
    }))
    await first.locator('.route-traveler[visibility="visible"]').waitFor()
    await page.waitForTimeout(250)
    await page.screenshot({path:path.join(run,width+'-route-playing.png')})
    await state('done')
    const playback=await play
    assert.deepEqual(playback.order,plan.course.days[0].stops.map(s=>s.place.id))
    assert.ok(playback.moves>1)
    assert.equal(await first.locator('.route-stop-list a.place-search[href]').count(),playback.order.length)
    await first.locator('.route-replay').waitFor()
    await snap(first,width+'-route-J-done.png')
    const pin=first.locator('.route-pin').nth(2).locator('text').first()
    if(width<500)await pin.tap()
    else await pin.click()
    assert.equal(await first.locator('.route-stop-list li.is-active').getAttribute('data-id'),playback.order[2])
    const pair=await first.locator('.route-segments li.is-active').evaluate(el=>[el.dataset.from,el.dataset.to])
    assert.deepEqual(pair,playback.order.slice(1,3))
    await snap(first,width+'-route-J-select3.png')
    await first.locator('.route-pin').nth(1).press('Space')
    assert.equal(await first.locator('.route-stop-list li.is-active').getAttribute('data-id'),playback.order[1])
    const last=first.locator('.route-stop-list button').last()
    if(width<500)await last.tap()
    else await last.press('Enter')
    assert.equal(await first.locator('.route-pin.is-active').getAttribute('data-id'),playback.order.at(-1))
    // 같은 날짜의 재렌더링과 새 날짜 진입은 접힘 처리 기준이 다르다.
    await toggle(0)
    await days.first().click()
    assert.deepEqual(await opened(),[false,true,true])
    await language.click()
    assert.match(await first.locator('summary').first().innerText(),/[A-Za-z]/)
    await language.click()
    assert.deepEqual(await opened(),[false,true,true])
    await toggle(0)
    assert.equal(await first.getAttribute('data-state'),'done')
    await toggle(0)
    await days.nth(1).click()
    assert.deepEqual(await opened(),[false,true,true])
    await toggle(1)
    await days.first().click()
    assert.deepEqual(await opened(),[true,false,true])
    await days.nth(1).click()
    await days.first().click()
    assert.deepEqual(await opened(),[true,true,true])
    await page.emulateMedia({reducedMotion:'reduce'})
    await log({step:'controls',auto:true,stopped:true,playback,pair,reopened:true,touch:width<500})
  }
  // 언어·너비 변경 뒤 화면 밖에 있던 SVG가 다시 그려질 때까지 기다린 뒤 실제 표시 영역을 캡처한다.
  async function snap(map,file){
    await map.locator('svg.route-scene').evaluate(el=>{
      el.scrollIntoView({block:'center',behavior:'instant'})
      return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))
    })
    await map.locator('.route-pin').first().waitFor()
    await map.screenshot({path:path.join(run,file)})
  }
  async function capture(plan){
    const {course,style}=plan
    await verify(plan,'preview')
    const day=course.days[0]
    assert.deepEqual([day.stops.length,day.mode_summary.free_min,course.stop_ids.length],
      ({P:[2,312,7],'P&J':[3,240,9],J:[4,180,10]})[style])
    const ids=day.stops.map(s=>s.place.id)
    const legs=day.legs.filter(l=>!l.return)
    const pairs=legs.map(l=>[l.from_id,l.to_id])
    assert.deepEqual(pairs,ids.slice(1).map((id,i)=>[ids[i],id]))
    const extra=width===1366?[1920,1080]:[320,720]
    for(const [w,h] of [[width,height],extra]){
      await page.setViewportSize({width:w,height:h})
      const file=w+'-route-'+style.replace('&','')+'.png'
      await snap(first,file)
      const distances=first.locator('.segment-details')
      if(!await distances.evaluate(n=>n.open))await distances.locator('summary').click()
      const diagram=await first.evaluate(el=>{
        const scene=el.querySelector('svg.route-scene').getBoundingClientRect()
        const side=document.querySelector('.guide-columns .request-proof')?.getBoundingClientRect()
        const all=selector=>[...el.querySelectorAll(selector)]
        const edges=selector=>all(selector).map(n=>[n.dataset.from,n.dataset.to])
        const pins=all('g.route-pin').map(n=>{
          const {e,f}=n.getScreenCTM()
          return {id:n.dataset.id,number:Number(n.dataset.number),x:e-scene.left,y:f-scene.top}
        })
        // 번호·ID가 맞더라도 화살촉이 반대로 그려질 수 있어 좌표축의 실제 방향도 검사한다.
        const directions=all('path.route-arrow:not([data-extra])').map((n,i)=>{
          const {a,b}=n.getScreenCTM()
          return a*(pins[i+1].x-pins[i].x)+b*(pins[i+1].y-pins[i].y)
        })
        // 실제 글리프와 방향 표식의 화면상 사각형을 대조한다. 글자 대신 SVG 전체를 재면 빈 부분도 포함된다.
        const boxes=all('svg.route-scene text, .route-arrow').map(n=>n.getBoundingClientRect()).filter(b=>b.width>0)
        const collisions=boxes.some((a,i)=>a.left<scene.left-1 || a.right>scene.right+1 ||
          a.top<scene.top-1 || a.bottom>scene.bottom+1 || boxes.slice(i+1).some(b=>
            Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 && Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1))
        return {state:el.dataset.state,collisions,pins,legs:edges('path.route-leg:not([data-extra])'),
          directions,
          labelCount:all('.route-label text').filter(n=>n.textContent).length,
          pills:all('.route-scene rect[rx="10"]').length,
          arrows:edges('path.route-arrow:not([data-extra])'),segments:edges('.route-segments li:not([data-extra])'),
          distances:all('.route-segments li:not([data-extra])').map(n=>n.innerText),
          names:all('.route-stop-list li[data-id]').map(n=>n.innerText),
          returns:all('path.route-return').length,scene:[scene.width,scene.height],
          overflow:Math.max(document.documentElement.scrollWidth-innerWidth,el.scrollWidth-el.clientWidth),
          overlap:!!side && side.left<scene.right && side.right>scene.left && side.bottom>scene.top && side.top<scene.bottom}
      })
      const {pins}=diagram
      const straight=legs.map(l=>l.straight_m)
      // 곡선의 호 길이는 의도적으로 다르므로 SVG가 실제 그려진 핀 중심을 화면 좌표에서 잰다.
      const px=pins.slice(1).map((p,i)=>Math.hypot(p.x-pins[i].x,p.y-pins[i].y))
      await log({step:'compare',file,w,h,style,straight,px,free:day.mode_summary.free_min,total:course.stop_ids.length,...diagram})
      assert.equal(diagram.state,'done')
      assert.ok(!diagram.collisions && !diagram.overlap && diagram.overflow<=1,file)
      assert.deepEqual(pins.map(p=>p.id),ids)
      assert.deepEqual(pins.map(p=>p.number),ids.map((_,i)=>i+1))
      for(const key of ['legs','arrows','segments'])assert.deepEqual(diagram[key],pairs,key)
      assert.ok(diagram.directions.every(dot=>dot>0),file)
      assert.equal(diagram.returns,day.legs.length-legs.length)
      for(const [i,s] of day.stops.entries())assert.ok(diagram.names[i].includes(s.place.name_ko))
      for(const [i,d] of straight.entries()){
        assert.ok(diagram.distances[i].includes(String(d)),diagram.distances[i])
        assert.ok(Math.abs(px[i]/px[0]-d/straight[0])<0.02,file)
      }
      if(style==='J'){
        const [,b,c,d]=pins
        assert.ok(px[2]<px[1] && (c.x-b.x)*(d.x-c.x)+(c.y-b.y)*(d.y-c.y)<0)
        await language.click()
        await snap(first,w+'-route-J-en.png')
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
        await language.click()
      }
    }
    await page.setViewportSize({width,height})
    if(style==='J'){
      for(const i of [1,2]){
        await days.nth(i).click()
        await page.locator('.mode-scroll').click()
        await snap(maps.nth(i),width+'-route-J-day'+(i+1)+'.png')
      }
      await days.first().click()
    }
  }
  return {verify,controls,capture}
}

// 화면의 변경 저장과 서버의 저장본을 함께 대조한다. 비교만 했을 때와 저장 후를 구별한다.
export async function applyMode(page,style,onPreview) {
  const button=page.locator('.style-switch button[aria-label="'+style+'"]')
  await button.waitFor({timeout:9000})
  const path='/api/plans/'+page.url().split('#plan/')[1]
  const get=async()=>(await page.request.get(new URL(path,page.url()).href)).json()
  const before=await get()
  // 조회 밀도와 마지막으로 저장한 밀도는 다를 수 있다. 재클릭 시 화면을 다시 쓰지 않는다.
  if (await button.getAttribute('aria-pressed')==='true'){
    if(before.style===style)return before
    const response=await page.request.post(new URL(path+'/preview',page.url()).href,{headers:{Origin:new URL(page.url()).origin},data:{style}})
    assert.ok(response.ok())
    return response.json()
  }
  async function changeState(endpoint,act) {
    const [res]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname===path+endpoint && r.request().method()!=='OPTIONS',{timeout:8000}),act()])
    assert.ok(res.ok(),endpoint+' '+res.status())
    return res.json()
  }
  const proposal=await changeState('/preview',()=>button.click())
  await page.locator('.style-switch [aria-label="'+style+'"][aria-pressed=true]').waitFor()
  assert.equal(await page.locator('.style-confirm,.style-apply').count(),0)
  assert.equal(proposal.style,style)
  assert.equal(proposal.id,before.id)
  assert.equal(proposal.version,before.version)
  assert.equal(proposal.progress.revision,before.progress.revision)
  assert.deepEqual(Object.keys(proposal.progress.visits).sort(),[...new Set(proposal.course.stop_ids)].sort())
  if(onPreview)await onPreview(proposal)
  assert.deepEqual(await get(),before)
  return proposal
}
export function itinerary(course) {
  return {style:course.style,summary:course.mode_summary,ids:course.stop_ids,days:course.days.map(d=>({
    date:d.date,names:d.stops.map(s=>s.place.name_ko),optional:d.optional_stops?.map(s=>s.place.name_ko),
    summary:d.mode_summary,slots:d.slots,weather:d.weather,hotel:d.lodging_request,legs:d.legs
  }))}
}
