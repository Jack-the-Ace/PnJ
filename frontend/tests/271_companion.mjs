// 역할: 실제 여행중 수정·수다·바로가기 조작 점검
// [수업 기반] 01_Python/01_basic.py 69~83행. 실제 응답을 순서 목록으로 대조하고 수다와 일정 요청을 나눈다.
import path from 'node:path'
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
import process from 'node:process'

const original='제외하는 장소 없이 고깃집 추가는 불가능한가?'
const sizes=[[1366,768],[390,844],[320,700],[1920,1080]]
export async function inspect(page,origin,run,options,login,logout){
  const fixture=process.argv.includes('--companion-fixture')
  const before=process.argv.includes('--old-ui')
  const result={before,turns:[],timing:[],images:[]}
  const dump=()=>writeFile(path.join(run,'companion.json'),JSON.stringify(result,null,2))
  if(process.argv.includes('--matrix'))return (await import('./287_unified.mjs')).inspectFriends(page,run,origin)
  if(process.argv.includes('--options'))return (await import('./287_unified.mjs')).compare(page,options,run)
  const choice=options.find(c=>c.days[0].stops[0].place.name_ko.includes('라이즈'))||options.at(-1)
  const select=page.locator('[data-option="'+choice.option_id+'"] button.compare-choose')
  const [res]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/plans')&&r.request().method()==='POST'),select.click()])
  const plan=await res.json()
  const read=async()=> (await page.request.get(origin+'/api/plans/'+plan.id)).json()
  const url=origin+'/#plan/'+plan.id
  const nav=page.locator('button.trip-amend'),input=page.locator('dialog.trip-editor textarea')
  const shot=async name=>{
    const w=page.viewportSize().width
    await page.waitForTimeout(170)
    const file=w+'-'+name+'.png'
    await page.screenshot({path:path.join(run,file)})
    result.images.push({file,overflow:await page.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth,...Array.from(document.querySelectorAll('dialog[open],.edit-thread,.companion-log'),e=>e.scrollWidth-e.clientWidth)))})
    await dump()
  }
  const close=async()=>{
    await page.keyboard.press('Escape')
    await page.locator('dialog[open]').waitFor({state:'hidden'})
    await page.waitForTimeout(150)
  }
  const start=async(day=1)=>{
    if(!fixture)await page.locator('.mode-days button').nth(day-1).click()
    await nav.click()
    await input.waitFor()
    // 예전 검사는 각 장면을 독립 실행한다. 새 연속성 검사는 이 초기화를 사용하지 않는다.
    if(!['--unified','--discussion','--gestures','--social-only'].some(f=>process.argv.includes(f)) && await page.locator('.talk-reset').count())await page.locator('.talk-reset').click()
  }
  const say=async(text,button)=>{
    if(!button)await input.fill(text)
    const t=Date.now()
    const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/travel/edit'),{timeout:35000}),
      button?button.click():input.press('Enter')])
    const data=await r.json()
    await page.locator('.edit-pending').waitFor({state:'hidden'})
    const {message,action,ask,day,before,after,insert_after,insert_before,when}=data
    result.turns.push({text,message,action,ask,day,before,after,insert_after,insert_before,when,ms:Date.now()-t,status:r.status(),w:page.viewportSize().width})
    await dump()
    return data
  }
  await nav.waitFor()
  // 275·280·282는 구버전 연구 기록이다. 사용자 화면 회귀는 새 공통 대화창에서 한다.
  const tools={page,run,plan,read,origin,login,logout,shot,start,say,close,result,dump,url,input,fixture}
  if(process.argv.includes('--saved-matrix'))return (await import('./287_unified.mjs')).inspectFriends(page,run,origin,tools)
  if(process.argv.includes('--tabs'))return (await import('./287_unified.mjs')).checkTabs(tools)
  if(['--unified','--discussion','--gestures','--social-only'].some(flag=>process.argv.includes(flag)))return (await import('./287_unified.mjs')).testUnified(tools)
  if(process.argv.includes('--travel-before')){
    for(const [width,height] of sizes.slice(0,2)){
      await page.setViewportSize({width,height})
      await page.evaluate(()=>window.scrollTo(0,0))
      await shot('entry')
      await page.locator('.companion-launch button').first().click()
      const field=page.locator('.companion-dialog textarea')
      for(const text of ['버스 기다리는 중','그냥 얘기하자','웃어봐']){
        await field.fill(text)
        const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/companion')),field.press('Enter')])
        result.turns.push({text,message:(await r.json()).message,w:width})
      }
      await shot('social')
      await close()
      const nb=page.locator('figure[data-id="seoul-guide:nb2"]').first()
      if(await nb.count()){
        await nb.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}))
        await page.waitForTimeout(540)
        result.club=await nb.locator('img').evaluateAll(xs=>xs.map(e=>[e.currentSrc,e.naturalWidth]))
        await shot('club')
      }
      await start(2)
      await say('나 너무 피곤해')
      await shot('edit')
      await close()
    }
    return verify(tools)
  }
  if(process.argv.includes('--profile-only'))return measure(tools,before)
  if(fixture||process.argv.includes('--save-only'))return verify(tools)
  if(process.argv.includes('--motion-only'))return (await import('./259_cozy_v2.mjs')).inspectMotion(page,run)
  // 같은 여행·같은 브라우저, 첫 1회 예열 뒤 3회의 저장 상세와 첫 응답을 측정한다.
  for(let k=0;k<4;k++){
    const begin=Date.now()
    await page.goto(url)
    await page.reload()
    await page.locator('.guide-schedule [data-stop-id]').first().waitFor()
    const first=Date.now()-begin
    await start(2)
    const t=Date.now()
    await input.fill(original)
    const shown=page.locator('.edit-user').first().waitFor().then(()=>Date.now()-t)
    const answer=await say(original)
    const firstBubble=await shown
    if(k)result.timing.push({first,firstBubble,answer:result.turns.at(-1).ms})
    console.log('detail',k,answer.ask||answer.action,answer.message)
    await close()
  }
  for(const [width,height] of sizes.slice(0,2)){
    await page.setViewportSize({width,height})
    for(const state of ['first','context','remove']){
      await start(2)
      if(state==='context'){
        await say('방문 장소를 변경하고 싶어')
        await say('홍대 벽화거리',page.locator('.edit-choice').filter({hasText:'홍대 벽화거리'}).first())
      }
      if(state==='remove')await say('홍대 벽화거리만 빼 줘')
      const reply=await say(original)
      console.log(width,state,reply.ask||reply.action,reply.before,reply.after)
      await shot(state)
      if(!before)assert.ok(!['remove','replace'].includes(reply.action))
      if(!before&&state==='first'&&reply.context?.pending==='ask_day'){
        const follow=await say('응')
        assert.equal(follow.ask,'day')
        assert.ok(!follow.token)
        await shot('next-day')
      }
      await close()
    }
    await start(2)
    for(const text of ['제외하는 곳 없이 장소 추가 가능할까?','기존 코스는 다 가고 고기집도 하나 더 넣을 수 있어?','한군데도안빼고고기집하나더갈수없어?'])await say(text)
    await shot('similar')
    await close()
    assert.deepEqual(await read(),plan)
  }
  await dump()
  if(!before)await verify(tools)
}

async function verify({page,run,plan,read,origin,login,logout,shot,start,say,close,result,dump,url,input,fixture}){
  const {applyMode}=await import('./243_trip_modes.mjs')
  const path='**/api/travel/edit'
  const save=page.locator('.edit-save')
  // 아래에서 편집 기준을 P&J로 바꿔도 확정 직전까지 DB는 처음 선택한 일정 그대로다.
  const stored=plan
  const unchanged=async()=>assert.deepEqual(await read(),stored)
  const dayIndex=fixture?0:1
  const route=day=>({date:day.date,ids:day.stops.map(s=>s.place.id),names:day.stops.map(s=>s.place.name_ko),
    summary:day.mode_summary,legs:day.legs,slots:day.slots.filter(s=>s.status==='visit').map(s=>[s.from,s.to,s.id])})
  const selected=()=>page.locator('.guide-schedule [data-stop-id]').first().waitFor()
  const show=async()=>{await page.goto(url); await selected()}
  const dayMap=page.locator('.guide-schedule > section').nth(dayIndex).locator('.mode-map')
  const restore=async after=>{
    await page.waitForFunction(()=>!history.state?.pnjEditing)
    await logout(page)
    await login(page,origin)
    await show()
    assert.deepEqual(await read(),after)
    // 첫날이 아닌 실제 변경 일차를 다시 열고 약도의 모든 방문 순서를 대조한다.
    if(!fixture)await page.locator('.mode-days button').nth(dayIndex).click()
    const map=dayMap
    await map.locator('.route-stop-list li').first().waitFor()
    result.restoredMap=await map.locator('.route-stop-list li').evaluateAll(rows=>rows.map(n=>n.dataset.id))
    assert.deepEqual(result.restoredMap,after.course.days[dayIndex].stops.map(s=>s.place.id))
    await map.evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
    await shot('restored')
    result.restored=true
    await dump()
  }
  const mapCheck=async change=>{
    const diff=page.locator('.edit-diff').last()
    assert.match(await diff.innerText(),/한 곳 추가 제안/)
    await diff.locator('summary').first().click()
    await diff.locator('.route-stop-list li').first().waitFor()
    assert.deepEqual(await diff.locator('.route-stop-list li').evaluateAll(rows=>rows.map(n=>n.dataset.id)),
      change.course.days[dayIndex].stops.map(s=>s.place.id))
    await diff.locator('.mode-map').evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
    await shot('new-route')
    await diff.locator('summary').first().click()
  }
  await page.setViewportSize({width:1366,height:768})
  await show()
  if(!fixture){
    plan=await applyMode(page,'P&J')
    assert.equal(plan.style,'P&J')
  }
  result.fixture=fixture
  result.beforeDay=route(plan.course.days[dayIndex])
  if(!fixture)await page.locator('.mode-days button').nth(dayIndex).click()
  await dayMap.locator('.route-stop-list li').first().waitFor()
  assert.deepEqual(await dayMap.locator('.route-stop-list li').evaluateAll(rows=>rows.map(n=>n.dataset.id)),result.beforeDay.ids)
  await dayMap.evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
  await shot('old-route')
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    await start(dayIndex+1)
    const a=await say(original)
    console.log('add',width,a.action||a.ask,a.message)
    assert.equal(a.action,'add')
    await save.waitFor({timeout:4500})
    assert.ok(!await page.locator('.edit-diff').getByText('방문 제외').count())
    assert.deepEqual(a.course.stop_ids.filter(k=>k!==a.new_id),plan.course.stop_ids)
    result.afterDay=route(a.course.days[dayIndex])
    await shot('add')
    if([1366,390].includes(width))await mapCheck(a)
    if(width===390 && a.has_next){
      const b=await say('다른 제안',page.locator('.edit-choice').filter({hasText:'다른 제안'}))
      assert.equal(b.action,'add')
      assert.ok(a.new_id!==b.new_id||a.when!==b.when)
      await shot('another')
      const replay=await say('첫 번째 제안',page.locator('.edit-choice').filter({hasText:'첫 번째 제안'}))
      assert.deepEqual(replay.course,a.course)
      assert.notEqual(replay.token,a.token)
    }
    await close()
    await unchanged()
  }
  if(!fixture){
    await page.setViewportSize({width:1366,height:768})
    await start(2)
    // FOLLOW-27. 번호 버튼 없이 자연어만으로 시간과 보존 범위를 이어간다.
    const chain=[]
    const dayOnly=process.argv.includes('--precise')?'둘째 날에만':'둘째 날만'
    const keep=process.argv.includes('--precise')?'저녁 예약은 그대로야':'저녁 약속은 그대로야'
    for(const text of [original,dayOnly,keep,'다른 시간은?','아까 첫 번째 시간으로']){
      const item=await say(text)
      chain.push({text,day:item.day,action:item.action,ask:item.ask,when:item.when,message:item.message})
      result.follow27=chain
      await dump()
      if(item.action==='add'){
        assert.deepEqual(item.course.stop_ids.filter(k=>k!==item.new_id),plan.course.stop_ids)
        assert.deepEqual(item.course.days[dayIndex].slots.filter(s=>s.status==='visit'&&s.id!==item.new_id)
          .map(s=>[s.from,s.to,s.id]),result.beforeDay.slots)
      }
    }
    await shot('follow27')
    assert.equal(chain.at(-1).action,'add')
    assert.equal(chain[0].when,chain.at(-1).when)
    await close()
    await unchanged()
    await start(2)
    const ask=await say('하나도 빼지 말고 더 갈 수 있어?')
    assert.equal(ask.ask,'kind')
    const food=await say('고깃집이면 좋겠어.')
    assert.equal(food.action,'add')
    const alt=await say('다른 제안')
    assert.equal(alt.action,'add')
    const first=await say('아까 첫 번째 제안으로')
    assert.deepEqual(first.course,food.course)
    const only=await say('아니 그냥 가능하냐고 물어본 거야.')
    assert.equal(only.ask,'info')
    assert.equal(await save.count(),0)
    const cancel=await say('원래대로 하자')
    assert.equal(cancel.ask,'cancel')
    await shot('six-turns')
    await close()
    await unchanged()
  }
  if(fixture){
    await start()
    await say('제외하는 곳 없이 장소 추가 가능할까?')
    const draft=await say('고깃집이면 좋겠어.')
    assert.equal(draft.action,'add')
    await shot('follow')
    assert.equal((await say('아냐 그냥 원래대로 하자.')).ask,'cancel')
    assert.equal((await say('응')).token,undefined)
    await close()
    // 정상 응답에서 기존 방문을 한 번 지운 값을 보내도 버튼은 활성화되지 않는다.
    await start()
    await page.route(path,async r=>{
      const json=await (await r.fetch()).json()
      json.course.days[0].stops.pop()
      await r.fulfill({json})
    },{times:1})
    await say(original)
    await page.locator('.edit-error').waitFor()
    assert.equal(await save.count(),0)
    await close()
    await unchanged()
    await start()
    let resume,ack
    const wait=new Promise(r=>resume=r),arrived=new Promise(r=>ack=r)
    await page.route(path,async r=>{
      const response=await r.fetch()
      ack()
      await wait
      await r.fulfill({response}).catch(()=>{})
    },{times:1})
    await input.fill('고깃집 더 넣어줘')
    await input.press('Enter')
    await arrived
    await page.locator('.edit-pending').waitFor()
    const more=await say('아니다. 빵집으로 추가해 줘.')
    resume()
    await page.waitForTimeout(300)
    assert.equal(more.context.activity,'빵집')
    assert.equal(await save.count(),0)
    await shot('correction')
    await close()
    await unchanged()
    result.lateAndCorrupt=true
  }
  const preview=async()=>{
    await start(dayIndex+1)
    const item=await say(original)
    await save.waitFor()
    assert.equal(item.action,'add')
    return item
  }
  await page.setViewportSize({width:390,height:844})
  await preview()
  await page.route(path,r=>r.abort(),{times:1})
  await save.click()
  await page.locator('.edit-retry').waitFor()
  await unchanged()
  await shot('save-retry')
  await page.locator('.edit-cancel').click()
  await page.locator('.edit-retry').waitFor({state:'hidden'})
  await close()
  await unchanged()
  // NEXT-20. 짧은 호응만으로 저장되지 않고 바로 앞 제안을 계속 검토할 수 있어야 한다.
  await start(dayIndex+1)
  const requested=await say('고깃집을 하나 더 추가해 줘.')
  assert.equal(requested.action,'add')
  const check=await say('응')
  assert.equal(check.action,'add')
  assert.deepEqual(check.course,requested.course)
  await save.waitFor()
  await shot('before-confirm')
  await unchanged()
  // 실제 일정에서는 서버 도달 전 끊어진 동일 제안을 다시 보내고, 통제 일정에서는 응답만 잃는다.
  if(!fixture){
    await page.route(path,r=>r.abort(),{times:1})
    await save.click()
    await page.locator('.edit-retry').waitFor()
    await unchanged()
    result.retried=true
  }
  let calls=0
  page.on('request',r=>{if(r.url().endsWith('/api/travel/edit')&&r.postDataJSON()?.confirm)calls++})
  if(fixture){
    // 응답을 전달하기 전에 서버에 먼저 반영한 뒤 원래 응답만 유실시킨다.
    await page.route(path,async r=>{
      const response=await r.fetch()
      assert.ok(response.ok())
      await r.abort()
    },{times:1})
  }
  await (fixture?save:page.locator('.edit-retry')).evaluate(b=>{b.click();b.click()})
  await page.locator('dialog.trip-editor').waitFor({state:'hidden',timeout:11000})
  await page.locator('.trip-updated').waitFor()
  await shot('saved')
  const after=await read()
  assert.deepEqual(after.course,check.course)
  assert.equal(after.version,plan.version+1)
  assert.equal(calls,1)
  result.saved={calls,version:after.version,was:plan.version,interrupted:fixture}
  await restore(after)
  assert.ok(result.images.every(s=>s.overflow<=1),JSON.stringify(result.images.filter(s=>s.overflow>1)))
  if(process.argv.includes('--all-checks')){
    await (await import('./259_cozy_v2.mjs')).inspectMotion(page,run)
    // 저장으로 일정이 바뀌기 전 별도로 실행한다. 같은 원안이 필요한 --unified와 혼합하지 않는다.
    console.log('대화 연속성은 별도 격리 일정에서 --unified로 확인하세요.')
  }
}

async function measure({page,plan,start,close,shot,input,result,dump,read},before){
  await page.setViewportSize({width:1366,height:768})
  result.rounds=[]
  await page.addInitScript(()=>{
    window.layoutTotal=0
    window.shiftNodes=[]
    new PerformanceObserver(list=>list.getEntries().forEach(e=>{
      if(!e.hadRecentInput){
        window.layoutTotal+=e.value
        window.shiftNodes.push([e.value,e.sources.map(s=>[s.node?.className?.toString(),s.previousRect.top,s.currentRect.top])])
      }
    })).observe({type:'layout-shift',buffered:true})
  })
  const send=async text=>{
    await input.fill(text)
    const start=Date.now()
    await input.press('Enter')
    await page.locator('.edit-pending').waitFor({state:'hidden'})
    return Date.now()-start
  }
  if(process.argv.includes('--cache-check')){
    const net=await page.context().newCDPSession(page)
    await net.send('Network.enable')
    await net.send('Network.clearBrowserCache')
    result.cache='첫 회 캐시 비움, 나머지 3회 같은 탭 재사용'
  }
  for(let i=0;i<4;i++){
    const begin=Date.now()
    await page.reload()
    await page.locator('.guide-schedule [data-stop-id]').first().waitFor()
    const first=Date.now()-begin
    await start(2)
    const startTime=Date.now()
    const feedback=page.locator('.edit-user').first().waitFor().then(()=>Date.now()-startTime)
    const answer=await send('요즘 많이 지쳤어요')
    const firstBubble=await feedback
    for(let j=0;j<20;j++)await send(j%2?'오늘은 너무 피곤해요':'아니야 원래대로 하자')
    const tail=await send('그냥 오늘 너무 힘들어요')
    const stats=await page.evaluate(()=>{
      const icons=performance.getEntriesByType('resource').filter(e=>e.initiatorType==='img')
      const feed=document.querySelector('.edit-thread')
      return {shift:window.layoutTotal,sources:window.shiftNodes,images:icons.length,duplicates:icons.length-new Set(icons.map(e=>e.name)).size,
        bytes:icons.reduce((n,e)=>n+e.encodedBodySize,0),wire:icons.reduce((n,e)=>n+e.transferSize,0),resources:icons.map(e=>[e.name.split('/').pop(),e.transferSize]),turns:document.querySelectorAll('.edit-user').length,
        gap:feed.scrollHeight-feed.clientHeight-feed.scrollTop}
    })
    if(i)result.rounds.push({first,firstBubble,answer,tail,...stats})
    else result.cold={first,firstBubble,answer,tail,...stats}
    await close()
    await dump()
  }
  if(!before){
    await page.setViewportSize({width:683,height:384})
    await start()
    await send(original)
    await shot('zoom-equivalent')
    await close()
    await page.setViewportSize({width:320,height:405})
    await start()
    await page.evaluate(()=>{document.documentElement.style.fontSize='125%'})
    await send('첫째 날에 들를 수 있는 식당을 한 곳 더 넣어줘')
    await shot('keyboard-large')
    await page.evaluate(()=>{document.documentElement.style.fontSize=''})
    await close()
    await page.setViewportSize({width:1366,height:768})
    await start()
    let count=0
    page.on('request',r=>{if(r.url().endsWith('/api/travel/edit'))count++})
    await input.fill('제외하지 말고 고깃집 하나 추가해 줘')
    await input.dispatchEvent('compositionstart')
    await input.press('Enter')
    assert.equal(count,0)
    await input.dispatchEvent('compositionend')
    await input.press('Enter')
    await page.locator('.edit-user').waitFor()
    await page.locator('.edit-pending').waitFor({state:'hidden'})
    assert.equal(count,1)
    await close()
    assert.deepEqual(await read(),plan)
    result.ime=true
    await dump()
  }
}
