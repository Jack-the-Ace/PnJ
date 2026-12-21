// [수업 기반] 01_Python/01_basic.py 69~83행의 순서 목록과 사전.
// [PnJ 적용] 격리 여행에서 두 입구를 교차해 대화·계산·명시적 저장과 실제 화면을 검증한다.
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
import path from 'node:path'
import {applyMode} from './243_trip_modes.mjs'

const edit='**/api/travel/edit'
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
const nb='[data-id="seoul-guide:nb2"]'
const launch='.companion-launch button'
const sizes=[[1366,768],[390,844],[320,700],[320,415],[844,390],[1920,1080],[683,384],[800,640],[801,640]]
async function inspectClub(page){
  const figure=page.locator('figure'+nb).first()
  await figure.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}))
  await figure.locator('img[aria-hidden="false"]').waitFor()
  const data=await figure.evaluate(async e=>{
    const image=e.querySelector('img[aria-hidden="false"]')
    await image.decode()
    return [decodeURI(image.currentSrc),image.naturalWidth,image.naturalHeight,e.innerText]
  })
  assert.match(data[0],/클럽나이트\.webp/)
  assert.match(data[3],/클럽 대표 일러스트/)
  return data
}
async function geometry(page){
  const m=await page.evaluate(()=>{
    const rect=s=>{
      const el=document.querySelector(s)
      if(!el)return null
      const {width,height,x,y}=el.getBoundingClientRect()
      return [width,height,x,y].map(Math.round)
    }
    const avatar=document.querySelector('.talk-portrait img:not([hidden])')
    return {width:innerWidth,height:innerHeight,dialog:rect('.trip-editor'),entry:rect('.companion-face .friend-mark'),
      launch:rect('.trip-social'),font:getComputedStyle(document.querySelector('.trip-social')).fontSize,
      face:rect('.talk-portrait .friend-mark'),expression:document.querySelector('.talk-portrait').dataset.face,
      image:avatar?.currentSrc?.split('/').pop(),heading:document.querySelector('.editor-head').innerText,
      close:rect('.edit-close'),send:rect('.edit-send'),feed:rect('.edit-thread'),
      overflow:Math.max(...[document.documentElement,...document.querySelectorAll('.trip-editor,.edit-thread')].map(e=>e.scrollWidth-e.clientWidth)),
      count:document.querySelectorAll('dialog[open]').length}
  })
  assert.equal(m.count,1)
  assert.ok(m.overflow<=1 && m.face[0]===m.face[1] && m.face[0]>=96,JSON.stringify(m))
  for(const [w,h,x,y] of [m.face,m.send,m.close,m.feed].filter(Boolean))assert.ok(x>=0&&y>=0&&x+w<=m.width+1&&y+h<=m.height+1&&h>38,JSON.stringify(m))
  return m
}

export async function compare(page,options,run){
  const file=path.join(run,'compare.json')
  const data={screens:[],count:options.length}
  const dump=()=>writeFile(file,JSON.stringify(data,null,2))
  let saves=0
  page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/api/plans'))saves++})
  const modal=page.locator('.trip-editor')
  const trigger=page.locator(launch)
  const snap=async name=>page.screenshot({path:path.join(run,name+'.png')})
  const card=page.locator('[data-stop-id="seoul-guide:nb2"] .compare-stop').first()
  await card.click()
  data.club=await inspectClub(page)
  await snap('club-in-comparison')
  // 비교에서도 245가 계산한 계획용 도보 시간은 상세와 같은 값이어야 한다.
  const visit=page.locator('.compare-visit:has(.compare-open)').first()
  const id=await visit.getAttribute('data-stop-id')
  const optionId=await visit.evaluate(el=>el.closest('[data-option]').dataset.option)
  const option=options.find(o=>o.option_id===optionId)
  const leg=option.days.flatMap(d=>d.legs).find(l=>l.to_id===id && !l.return)
  assert.equal(leg.status,'planning_estimate')
  assert.ok(Number.isFinite(leg.travel_min))
  const detail=visit.locator('.compare-open p').nth(1)
  const language=page.locator('.proof-language').first()
  data.leg={status:leg.status,minutes:leg.travel_min,straight_m:leg.straight_m,ko:await detail.innerText()}
  assert.ok(data.leg.ko.includes('계획용 추정 '+leg.travel_min+'분'))
  await language.click()
  await detail.filter({hasText:'Planning estimate '+leg.travel_min+' min'}).waitFor()
  data.leg.en=await detail.innerText()
  await detail.scrollIntoViewIfNeeded()
  await snap('club-in-comparison-en')
  await language.click()
  await card.click()
  for(const [width,height] of sizes.slice(0,6)){
    await page.setViewportSize({width,height})
    for(const opener of [trigger,page.locator('.trip-amend')]){
      await opener.click()
      await modal.waitFor()
      await sleep(160)
      data.screens.push(await geometry(page))
      await snap(width+'x'+height+'-comparison-'+(opener===trigger?'top':'side'))
      await page.keyboard.press('Escape')
      await modal.waitFor({state:'hidden'})
      await sleep(120)
    }
    await dump()
  }
  const signature=()=>page.locator('.compare-grid').first().locator('article').evaluateAll(cards=>cards.map(c=>
    [c.dataset.option,...Array.from(c.querySelectorAll('[data-stop-id]'),e=>e.dataset.stopId)]))
  data.before=await signature()
  await trigger.click()
  const send=async text=>{
    await modal.locator('textarea').fill(text)
    await modal.locator('textarea').press('Enter')
  }
  await send('둘째 날에 카페 추가하고 싶어')
  await modal.locator('.edit-choice').first().waitFor()
  await snap('choose-option')
  const answer=page.waitForResponse(r=>r.url().endsWith('/api/travel/edit'))
  await send('추천 2만')
  const add=await (await answer).json()
  data.add=[add.message,add.action,add.day]
  await dump()
  assert.equal(add.action,'add')
  assert.equal(add.day,2)
  await modal.locator('.edit-save').click()
  await modal.waitFor({state:'hidden'})
  await page.locator('.trip-updated').waitFor()
  await snap('option-updated')
  await page.locator('.guide-nav button').first().click()
  await page.locator('.compare-grid').first().waitFor()
  data.after=await signature()
  data.saves=saves
  await dump()
  assert.equal(saves,0)
  assert.deepEqual(data.before[0],data.after[0])
  assert.ok(data.after[1].includes(add.new_id))
  await page.keyboard.press('Escape')
}

export async function testUnified(tools){
  const {page,read,origin,login,logout,shot,start,say,close,result,dump,url,input}=tools
  const panel=page.locator('.edit-thread'),trigger=page.locator(launch),nav=page.locator('.trip-amend')
  const avatar=page.locator('.talk-portrait')
  const clear=async()=>{
    if(await page.locator('.talk-reset').count())await page.locator('.talk-reset').click()
    await page.locator('.edit-welcome').waitFor()
  }
  const seen=[]
  page.on('request',r=>{
    if(/\/api\/(travel\/edit|companion|travel\/recommend)$/.test(r.url()))seen.push([r.url().split('/').pop(),!!r.postDataJSON()?.confirm])
  })
  result.metrics=[]
  const check=async name=>{
    await sleep(150)
    result.metrics.push({name,...await geometry(page)})
    if(name)await shot(name)
    await dump()
  }
  const fromTop=async()=>{
    await trigger.click()
    await input.waitFor()
  }
  const local=async text=>{
    await input.fill(text)
    await input.press('Enter')
    await input.waitFor()
  }
  const observe=()=>page.evaluate(()=>{
    window.framesSeen=[]
    window.maxActors=0
    window.watcher?.disconnect()
    const log=()=>{
      const all=[...document.querySelectorAll('.talk-portrait img[data-motion]')]
      window.maxActors=Math.max(window.maxActors,all.length)
      for(const i of all){
        const tag=i.dataset.motion+i.dataset.frame
        if(i.naturalWidth&&window.framesSeen.at(-1)?.[0]!==tag)window.framesSeen.push([tag,Math.round(performance.now()),i.naturalWidth,i.naturalHeight,i.clientWidth,i.clientHeight,i.currentSrc.split('/').pop()])
      }
    }
    window.watcher=new MutationObserver(log)
    window.watcher.observe(document.body,{attributes:true,subtree:true,childList:true})
    document.addEventListener('load',log,true)
  })
  const motions=()=>page.evaluate(()=>({actors:window.maxActors,frames:window.framesSeen}))
  const detail=()=>page.locator('.guide-schedule [data-stop-id]').first().waitFor()
  await detail()
  result.club=[]
  for(const [width,height] of sizes.slice(0,2)){
    await page.setViewportSize({width,height})
    await page.evaluate(()=>window.scrollTo(0,0))
    await shot('entry')
    result.club.push(await inspectClub(page))
    await shot('club')
  }
  await page.setViewportSize({width:1366,height:768})
  // 밀도는 현재 화면에서만 바뀐다. 미확정 대화 중 비교 대상은 최초로 저장한 여행이다.
  const displayed=await applyMode(page,'P&J')
  assert.equal(displayed.id,tools.plan.id)
  assert.equal(displayed.style,'P&J')
  const same=async()=>assert.deepEqual(await read(),tools.plan)
  await page.locator('.mode-days button').nth(1).click()
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    await sleep(130)
    await fromTop()
    await clear()
    await check('welcome-'+height)
    const n=seen.length
    await input.fill('저녁 예약은')
    await input.dispatchEvent('compositionstart')
    await input.press('Enter')
    await input.dispatchEvent('compositionend')
    // 실제 IME가 없는 Chromium 합성 Enter는 기본 줄바꿈을 넣을 수 있다. 조합 중 전송과 Shift 줄바꿈을 따로 대조한다.
    assert.equal(seen.length,n)
    await input.fill('저녁 예약은')
    await input.press('Shift+Enter')
    assert.equal(await input.inputValue(),'저녁 예약은\n')
    await input.press('Tab')
    await close()
    assert.ok(await trigger.evaluate(e=>document.activeElement===e))
    await nav.click()
    await input.waitFor()
    assert.equal(await input.inputValue(),'저녁 예약은\n')
    assert.equal(await page.locator('.edit-welcome').count(),1)
    await check('draft-'+height)
    if(width===1366||width===390){
      await observe()
      await local('버스 기다리는 중')
      await sleep(1810)
      result['chat'+width]=await motions()
      for(const text of ['그냥 얘기하자','웃어봐'])await local(text)
      await check('social')
      assert.equal(await avatar.getAttribute('data-face'),'bright')
      assert.equal(await page.locator('.edit-user').count(),3)
      await close()
      await fromTop()
      assert.equal(await page.locator('.edit-user').count(),3)
      assert.equal(await avatar.locator('[data-motion]').count(),0)
      await clear()
    }
    await close()
    assert.equal(seen.length,n)
  }
  for(const [width,height] of sizes.slice(0,2)){
    await page.setViewportSize({width,height})
    await start(2)
    await clear()
    await observe()
    await page.route(edit,async r=>{const response=await r.fetch();await sleep(2150);await r.fulfill({response})},{times:1})
    await local('한 군데도 빼지 말고 고깃집 하나 더 갈 수 있어?')
    await sleep(710)
    await check('thinking')
    await page.locator('.edit-save').waitFor()
    await sleep(1400)
    result['gesture'+width]=await motions()
    await check('proposed')
    const n=seen.length
    await input.fill('저녁 예약은')
    await close()
    await fromTop()
    assert.equal(await input.inputValue(),'저녁 예약은')
    assert.equal(await page.locator('.edit-save').count(),1)
    assert.equal(seen.length,n)
    await check('resume')
    if(width===1366 && process.argv.includes('--day-sweep')){
      await (await import('./290_seoul_day.mjs')).sweepEditor(tools,geometry)
      assert.equal(seen.length,n)
    }
    const one=await say('저녁 예약은 그대로야')
    const two=await say('다른 시간은?')
    const again=await say('아까 첫 번째 시간으로')
    assert.ok(one.when!==two.when && one.when===again.when)
    assert.equal(await page.locator('.edit-diff').count(),1)
    await check('time')
    await say('응')
    await close()
    await nav.click()
    await page.locator('.edit-cancel').click()
    assert.equal(await page.locator('.edit-save').count(),0)
    await clear()
    await say('걷느라 지쳤어')
    await check('tired')
    if(width===1366 && process.argv.includes('--day-sweep')){
      await (await import('./290_seoul_day.mjs')).checkDialogue(tools,clear)
    }
    await clear()
    await say('오늘 좋은 일이 생겼어')
    await check('joy')
    for(const [name,text] of [['surprise','오늘 뜻밖의 좋은 일이 생겼어'],['go','이제 여행 출발하자'],['guide','지하철 막차는 어떻게 확인해?']]){
      await clear()
      await say(text)
      await check(name)
    }
    await clear()
    const a=await say('카페 하나 더 넣어줘')
    await close()
    await fromTop()
    const b=await say('다른 시간은?')
    result['cafe'+width]=[a.when,b.when]
    assert.ok(a.when&&b.when&&a.when!==b.when)
    await check('cafe')
    await clear()
    await say('웃어봐. 근데 둘째 날 산책은 그대로 두고 카페 하나 더 갈 수 있어?')
    await check('mixed')
    assert.equal(result.turns.at(-1).action,'add')
    await clear()
    await close()
    await same()
  }
  await page.setViewportSize({width:1366,height:768})
  await page.reload()
  await detail()
  await same()
  await applyMode(page,'P&J')
  await page.route(/think_1_f02.*webp/,r=>r.abort())
  await start(2)
  await observe()
  await page.route(edit,async r=>{const response=await r.fetch();await sleep(2200);await r.fulfill({response}).catch(()=>{})},{times:1})
  await local('기존 장소를 그대로 두고 고깃집도 추가하고 싶어')
  await sleep(1110)
  await check('broken')
  await close()
  await fromTop()
  await sleep(1600)
  result.broken=await motions()
  assert.ok((await input.inputValue()).length)
  assert.equal(await page.locator('.edit-save').count(),0)
  await check('aborted')
  await page.locator('.edit-retry').click()
  await page.locator('.edit-save').waitFor()
  await check('retry')
  await clear()
  await page.emulateMedia({reducedMotion:'reduce'})
  await observe()
  await local('버스 기다리는 중')
  for(let i=0;i<8;i++)await local('웃어봐')
  await sleep(450)
  result.reduced=await motions()
  assert.equal(result.reduced.actors,0)
  await panel.hover()
  await page.mouse.wheel(0,-3000)
  await sleep(400)
  result.scroll=await panel.evaluate(e=>e.scrollTop)
  await input.fill('둘째 날 커피 한 잔 할 수 있을까?')
  await page.route(edit,async r=>{const response=await r.fetch();await sleep(850);await r.fulfill({response})},{times:1})
  await input.press('Enter')
  await page.locator('.edit-pending').waitFor()
  await panel.hover()
  await page.mouse.wheel(0,-3000)
  await page.locator('.edit-pending').waitFor({state:'hidden'})
  result.scrollAfter=await panel.evaluate(e=>e.scrollTop)
  await check('reading')
  await close()
  await same()
  result.seen=seen
  assert.equal(seen.filter(([,confirm])=>confirm).length,0)
  await logout(page)
  await login(page,origin)
  await page.goto(url)
  await detail()
  await same()
  result.club.push(await inspectClub(page))
  await shot('restored-club')
  await fromTop()
  assert.equal(await page.locator('.edit-user').count(),0)
  await close()
  for(const target of ['#travel','#plans']){
    await page.goto(origin+'/#home')
    await trigger.click()
    await page.locator('.edit-welcome a[href="'+target+'"]').click()
    await page.waitForURL('**/'+target)
    await sleep(360)
    await shot(target.slice(1))
  }
  await dump()
}

// [추가 개념] 같은 세션의 두 탭. 한쪽이 먼저 저장한 뒤 다른 쪽의 이전 제안을 다시 검증한다.
export async function checkTabs({page,origin,plan,read,start,input,close,say,result,shot,dump,url}){
  const saved=await applyMode(page,'P&J')
  const peer=await page.context().newPage()
  peer.setDefaultTimeout(8000)
  await peer.goto(url)
  await peer.locator('.mode-days button').nth(1).click()
  await page.bringToFront()
  await page.emulateMedia({reducedMotion:'reduce'})
  await peer.emulateMedia({reducedMotion:'reduce'})
  const modal=page.locator('.trip-editor')
  const trigger=page.locator(launch)
  const also=page.locator('.trip-amend')
  const save=page.locator('.edit-save')
  const clear=page.locator('.talk-reset')
  await page.locator('.mode-days button').nth(1).click()
  await page.evaluate(()=>{document.querySelector('.trip-social').click();document.querySelector('.trip-amend').click()})
  await input.waitFor()
  assert.equal(await page.locator('dialog[open]').count(),1)
  await input.fill('아직 보내지 않은 초안')
  await page.setViewportSize({width:390,height:844})
  await shot('rotate')
  await close()
  await also.click()
  assert.equal(await input.inputValue(),'아직 보내지 않은 초안')
  await say('둘째 날 카페 하나 더 넣어줘')
  await save.waitFor()
  await close()
  await page.setViewportSize({width:1366,height:768})
  await applyMode(page,'J')
  await trigger.click()
  await input.waitFor()
  result.styleRetired=await save.count()===0
  assert.ok(result.styleRetired)
  await shot('style-expired')
  await close()
  const current=await applyMode(page,'P&J')
  await start(2)
  if(await clear.count())await clear.click()
  const delay=async r=>{
    const response=await r.fetch()
    await sleep(1400)
    await r.fulfill({response}).catch(()=>{})
  }
  const send=async s=>{await input.fill(s);await input.press('Enter')}
  await page.route(edit,delay,{times:1})
  await send('여행 둘째 날 카페도 추가해줘')
  await page.locator('.edit-pending').waitFor()
  await clear.click()
  await sleep(1590)
  assert.equal(await modal.locator('.edit-user,.edit-save').count(),0)
  result.resetRetired=true
  await page.route(edit,delay,{times:1})
  await send('둘째 날 카페도 추가해줘')
  await page.locator('.edit-pending').waitFor()
  await input.fill('나만의 메모')
  const avatar=async id=>{
    const patch=await peer.request.patch(origin+'/api/me/avatar',{headers:{Origin:origin},data:{avatar_id:id}})
    assert.ok(patch.ok())
    await peer.evaluate(()=>{const bus=new BroadcastChannel('pnj-friend');bus.postMessage('changed');bus.close()})
  }
  await avatar('jun')
  await modal.locator('.editor-head h2').filter({hasText:'준'}).waitFor()
  await sleep(1700)
  assert.equal(await input.inputValue(),'')
  assert.equal(await modal.locator('.edit-user,.edit-save').count(),0)
  await shot('switched')
  result.friendRetired=true
  await avatar('yuri')
  await modal.locator('.editor-head h2').filter({hasText:'유리'}).waitFor()
  await close()
  await start(2)
  const proposal=await say('기존 방문은 모두 유지하고 고깃집 하나 더 추가해줘')
  assert.equal(proposal.action,'add')
  await input.fill('놓치면 안 되는 글')
  await close()
  await peer.bringToFront()
  await peer.reload()
  await peer.locator('.mode-days button').nth(1).click()
  await peer.locator('.trip-amend').click()
  await peer.locator('.edit-composer textarea').fill('카페 하나 더 추가해줘')
  await peer.locator('.edit-send').click()
  await peer.locator('.edit-save').click()
  await peer.locator('.trip-editor').waitFor({state:'hidden'})
  await peer.locator('.trip-updated').waitFor()
  await page.bringToFront()
  const b=await read()
  assert.equal(b.version,current.version+1)
  await trigger.click()
  const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/travel/edit')),save.click()])
  await modal.locator('.edit-error').waitFor()
  assert.equal(response.status(),409)
  assert.equal(await save.count(),0)
  assert.equal(await input.inputValue(),'놓치면 안 되는 글')
  assert.deepEqual(await read(),b)
  result.twoTabs={plan:saved.id===plan.id,before:current.version,after:b.version,stale:response.status()}
  await shot('stale')
  await page.locator('.edit-sync').click()
  await modal.getByText('최신 일정을 불러왔어요.',{exact:false}).waitFor()
  assert.equal(await input.inputValue(),'놓치면 안 되는 글')
  assert.deepEqual(await read(),b)
  result.synced=true
  await shot('synced')
  await close()
  await peer.close()
  await dump()
}

// 새 추천을 만들지 않고 같은 두 코스에서 친구와 언어만 바꾼다.
export async function inspectFriends(page,run,origin,tools){
  const table=[]
  const dump=()=>writeFile(path.join(run,'friends.json'),JSON.stringify(table,null,2))
  const before=await page.locator('article[data-option]').evaluateAll(rows=>rows.map(r=>r.dataset.option))
  let edits=0
  page.on('request',r=>{if(/\/api\/(companion|travel\/edit|travel\/recommend|plans)$/.test(r.url())&&r.method()==='POST')edits++})
  const change=async (id,name)=>{
    assert.ok((await page.request.patch(origin+'/api/me/avatar',{headers:{Origin:origin},data:{avatar_id:id}})).ok())
    await page.evaluate(()=>{const bus=new BroadcastChannel('pnj-friend');bus.postMessage('changed');bus.close()})
    await page.locator('.companion-face').filter({hasText:name}).waitFor()
  }
  const read=async (key,where)=>{
    const button=page.locator(launch)
    // 장식 문구가 접근성 이름에 중복되지 않도록 실제 접근성 트리도 확인한다.
    const name=await page.locator('.companion-face > span:last-child').textContent()
    const title='Talk with '+name.trim()
    assert.equal(await page.getByRole('button',{name:title,exact:true}).count(),1,JSON.stringify([title,await button.ariaSnapshot()]))
    await button.click()
    await page.locator('dialog.trip-editor[open]').waitFor()
    await sleep(350)
    const box=await geometry(page)
    const source=box.image
    assert.ok(box.heading.includes(name.trim()),box.heading)
    table.push({key,title,where,source,box,edits})
    await dump()
    if(key)assert.ok(source?.toLowerCase().startsWith(key+'_'),JSON.stringify(table.at(-1)))
    else assert.equal(source,undefined)
    await page.screenshot({path:path.join(run,where+'-'+(key||'default')+'.png')})
    await page.keyboard.press('Escape')
    await sleep(140)
  }
  const friends=[['min','Min'],['mia','Mia'],['jun','Jun'],[null,'PnJ'],['yuri','Yuri']]
  await page.setViewportSize({width:683,height:384})
  if(tools){
    // 저장 상세에서도 같은 일정으로 친구만 바꾸고 실제 조회한 호텔 순서를 비교한다.
    const original=await tools.read()
    await page.locator('.guide-nav .text-button').last().click()
    await page.locator('.companion-face').filter({hasText:'Yuri'}).waitFor()
    let ids
    for(const [key,name] of friends){
      await change(key,name)
      await read(key,'saved')
      await page.locator(launch).click()
      await tools.input.waitFor()
      const data=await tools.say('Show me nearby hotels with real photos')
      const found=data.hotels.map(h=>h.id)
      assert.ok(found.length)
      if(!ids) ids=found
      assert.deepEqual(found,ids)
      table.at(-1).hotelIds=found
      await dump()
      await tools.close()
      assert.deepEqual(await tools.read(),original)
    }
    return
  }
  await page.locator('.proof-language').first().click()
  await page.locator('.companion-face').filter({hasText:'Yuri'}).waitFor()
  for(const [key,name] of friends){
    await change(key,name)
    await read(key,'compare')
    assert.deepEqual(await page.locator('article[data-option]').evaluateAll(rows=>rows.map(r=>r.dataset.option)),before)
  }
  await page.goto(origin+'/#home')
  await page.setViewportSize({width:320,height:415})
  for(const [key,name] of friends){
    await change(key,name)
    await read(key,'home')
  }
  assert.equal(edits,0)
  await page.locator(launch).click()
  await page.locator('.edit-welcome a[href="#plans"]').click()
  await page.waitForURL('**/#plans')
  await sleep(350)
  await page.screenshot({path:path.join(run,'no-plans.png')})
}
