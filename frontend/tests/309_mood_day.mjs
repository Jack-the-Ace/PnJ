// 역할: 014의 격리 회원으로 첫 기분 카드의 인물·버튼 실측과 서울 배경의 전송 범위를 확인한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 조건별 목록 순회.
// [PnJ 적용] 220의 실제 선택·확정을 쓴다. 공개 결과에는 회원 정보와 입력 원문을 남기지 않는다.
import assert from 'node:assert/strict'
import { writeFile, mkdir } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { change, choose, open } from './220_friend_chat.mjs'

const sizes=[[1366,768],[1920,1080],[390,844],[320,700],[740,360],[768,1024],[683,384],[390,844,true]]
const heroes=['min','yuri','mia','jun']
const photo='.friend-greeting img:not([hidden])'
const sky=/\/Seoul-mood-day(?:-[^/?]+)?\.webp(?:\?|$)/
const settle=p=>p.evaluate(async()=>{
  await document.fonts.ready
  await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))
})
const capture=(p,dir,key)=>p.screenshot({path:path.join(dir,key+'.png'),animations:'disabled',fullPage:true})
async function ready(p,id) {
  await p.locator('.chat-avatar[data-friend="'+id+'"] '+photo).waitFor()
  await p.locator(photo).evaluate(img=>img.decode())
  await settle(p)
}
async function matrix(p,action,dir,original) {
  const records=[]
  await mkdir(dir)
  const draft=p.locator('#chat-draft')
  await draft.waitFor()
  const usage=[]
  const transfer=async at=>{
    const entries=await p.evaluate(()=>performance.getEntriesByType('resource')
      .filter(e=>e.name.includes('/Seoul-mood-day')).map(e=>({status:e.responseStatus,transfer:e.transferSize,encoded:e.encodedBodySize})))
    usage.push({at,entries})
  }
  for(const id of heroes){
    await p.setViewportSize({width:1366,height:768})
    if(!await p.locator('.chat-avatar[data-friend="'+id+'"]').count()) await change(p,id)
    await ready(p,id)
    if(!original){
      await p.waitForFunction(()=>performance.getEntriesByType('resource').some(e=>e.name.includes('/Seoul-mood-day')))
      await transfer(id)
    }
    for (const lang of ['ko','en']){
      if(lang==='en') await action(p,'English').click()
      for (const [width,height,big] of sizes){
        const key=[id,width+(big?'-text200':''),lang].join('-')
        await p.setViewportSize({width,height})
        await p.evaluate(b=>{ document.documentElement.style.fontSize=b?'200%':'';window.scrollTo(0,0) },!!big)
        await ready(p,id)
        const info=await p.evaluate(original=>{
          const q=s=>document.querySelector(s)
          const mark=q('.friend-greeting')
          const layer=getComputedStyle(mark).backgroundImage
          const url=layer.match(/url\("([^"]+)"\)/)?.[1]
          if(!original){
            if(!url?.includes('/Seoul-mood-day')) throw Error('기분 배경 연결 누락')
          }
          const boxes={}
          for(const selector of ['.chat-welcome','.friend-greeting','.friend-greeting img:not([hidden])','.friend-opener','.guide-bubble','.chat-compose','#chat-draft','.chat-compose .text-button','.chat-compose .primary']){
            const {x,y,width,height}=q(selector).getBoundingClientRect()
            boxes[selector]=[x,y,width,height]
          }
          const img=q('.friend-greeting img:not([hidden])')
          return {boxes,overflow:document.documentElement.scrollWidth-innerWidth,
            name:q('.friend-opener b').innerText,original:decodeURIComponent(img.currentSrc.split('/').at(-1)),
            mood:url?.split('/').at(-1),art:!!q('.friend-greeting .seoul-walk'),expression:mark.dataset.expression,
            decorative:mark.getAttribute('aria-hidden'),radius:getComputedStyle(mark).borderRadius}
        },original)
        records.push({key,width,height,...info})
        assert.equal(info.art,original && !process.argv.includes('--portrait-pair'))
        if(process.argv.includes('--portrait-pair') && id==='min'){
          assert.ok(info.original.startsWith(original?'Min_welcome_1.webp':'Min_mood_1.webp'))
        }
        assert.equal(info.overflow,0)
        assert.equal(info.decorative,'true')
        assert.equal(info.expression,'welcome')
        await capture(p,dir,key)
      }
      await p.evaluate(()=>document.documentElement.style.fontSize='')
      if(lang==='en') await action(p,'한국어').click()
    }
  }
  await writeFile(path.join(dir,'metrics.json'),JSON.stringify(records,null,2),{flag:'wx'})
  await p.setViewportSize({width:1366,height:768})
  await change(p,'min')
  await ready(p,'min')
  await draft.fill('오늘은 조금 설레요')
  for(const [width,height] of [[320,700],[740,360],[390,844],[1366,768]]) await p.setViewportSize({width,height})
  await open(p).click()
  for(const mode of ['day','night']){
    if(mode==='night')await p.locator('.roof-switch [data-mode="night"]').click()
    await p.locator('.friend-scene[data-roof="'+mode+'"]').waitFor()
    await p.locator('.friend-scene img[src]').evaluateAll(list=>Promise.all(list.map(i=>i.decode())))
    await settle(p)
    await capture(p,dir,'rooftop-'+mode)
  }
  for(const id of ['jun','yuri','mia']) await choose(p,id)
  await p.locator('.friend-buttons .secondary').click()
  await ready(p,'min')
  assert.equal(await draft.inputValue(),'오늘은 조금 설레요')
  assert.ok(await p.locator('.friend-opener').evaluate(el=>el===document.activeElement))
  await transfer('after-cancel')
  await writeFile(path.join(dir,'transfer.json'),JSON.stringify(usage,null,2),{flag:'wx'})
  if(!original){
    const loaded=usage[0].entries
    assert.equal(loaded.length,1)
    assert.ok(loaded[0].encoded>0)
    for(const state of usage)assert.equal(state.entries.filter(r=>r.transfer>0).length,loaded.filter(r=>r.transfer>0).length,'친구 변경 중 중복 전송')
  }
  return records
}

// 같은 브라우저 세션에서 옛 빌드의 정적 자산만 읽는다. 세션과 회원 API는 014의 격리 서버 그대로다.
async function compareOriginal(page,origin,run,action,after){
  const p=await page.context().newPage()
  try{
    await p.route(url=>url.origin===origin && (url.pathname==='/' || /^\/assets\/[\w가-힣.-]+$/.test(decodeURIComponent(url.pathname))),route=>{
      const file=decodeURIComponent(new URL(route.request().url()).pathname)
      return route.fulfill({path:path.join(run,'../initial-build',file==='/'?'index.html':file)})
    })
    await p.goto(origin+'/#travel')
    const before=await matrix(p,action,path.join(run,'before'),true)
    for(const [index,old] of before.entries()){
      const current=after[index]
      const keys=['key','name','boxes','expression','radius','decorative']
      if(process.argv.includes('--portrait-pair'))keys.push('mood')
      if(!process.argv.includes('--portrait-pair') || !old.key.startsWith('min-'))keys.push('original')
      for (const k of keys)assert.deepEqual(current[k],old[k],old.key+' '+k)
    }
  }finally{await p.close()}
}

async function submit(p,skip){
  const calls=[]
  const watch=r=>{if(r.url().endsWith('/api/travel/mood'))calls.push(r.request().postDataJSON().text.length)}
  p.on('response',watch)
  try{
    const submit=p.locator(skip?'.chat-compose .text-button':'.chat-compose .primary')
    await submit.click()
    await p.locator('.travel-chat input[type=date]').first().waitFor()
    assert.equal(calls.length,1)
    assert.equal(calls[0]===0,skip)
    assert.equal(await p.locator('.friend-greeting').count(),0)
    return {skip,count:calls.length,empty:calls[0]===0}
  }finally{p.off('response',watch)}
}

// 404, 연결 단절, 정상 상태 코드로 도착한 손상 파일을 따로 처리한다. 실제 입력 API는 가로채지 않는다.
async function failCase(page,origin,run,mode){
  const p=await page.context().newPage()
  const gate=Promise.withResolvers()
  const errors=[]
  const seen=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(10000)
  try{
    await p.setViewportSize({width:390,height:844})
    await p.route(sky,async route=>{
      seen.push(mode)
      if(mode==='slow'){
        await gate.promise
        return route.continue()
      }
      if(mode==='offline')return route.abort('failed')
      if(mode==='missing')return route.fulfill({status:404})
      return route.fulfill({contentType:'image/webp',body:'invalid'})
    })
    const end=p.waitForEvent(mode==='offline'?'requestfailed':'requestfinished',{predicate:r=>sky.test(r.url())})
    await p.goto(origin+'/#travel',{waitUntil:'domcontentloaded'})
    await ready(p,'min')
    const panel=p.locator('.chat-welcome')
    const before=await panel.boundingBox()
    const draft=p.locator('#chat-draft')
    await draft.fill('조용히 걷고 싶어요')
    await open(p).click()
    await choose(p,'jun')
    await p.locator('.friend-close').click()
    assert.ok(await draft.inputValue())
    assert.ok(seen.length)
    await capture(p,run,mode)
    gate.resolve()
    const req=await end
    await settle(p)
    if(mode==='slow')await capture(p,run,mode+'-loaded')
    const after=await panel.boundingBox()
    assert.deepEqual(after,before)
    const result=await submit(p,mode==='missing'||mode==='offline')
    assert.deepEqual(errors,[])
    return {mode,status:(await req.response())?.status()??req.failure()?.errorText,before,after,errors,...result}
  }finally{gate.resolve();await p.close()}
}

export async function verifyMoodDay(page,{origin,run,action}){
  const original=process.argv.includes('--mood-original')
  const report={browser:page.context().browser().version(),errors:[],requests:[],failures:[]}
  // Resource Timing의 헤더 포함 추정량과 캐시 재검증을 구별하기 위해 실제 응답 본문 전송량도 기록한다.
  const net=await page.context().newCDPSession(page)
  await net.send('Network.enable')
  const trace=new Map()
  let stage='unrelated'
  net.on('Network.requestWillBeSent',({requestId,request})=>{
    if(sky.test(request.url))trace.set(requestId,{stage,asset:new URL(request.url).pathname.split('/').at(-1),bytes:0})
  })
  net.on('Network.responseReceived',({requestId,response})=>{
    const item=trace.get(requestId)
    if(item)Object.assign(item,{status:response.status,disk:response.fromDiskCache})
  })
  net.on('Network.responseReceivedExtraInfo',({requestId,statusCode})=>{
    const item=trace.get(requestId)
    if(item)item.http=statusCode
  })
  net.on('Network.dataReceived',({requestId,encodedDataLength})=>{
    const item=trace.get(requestId)
    if(item)item.bytes+=encodedDataLength
  })
  net.on('Network.loadingFinished',({requestId,encodedDataLength})=>{
    const item=trace.get(requestId)
    if(item)item.wire=encodedDataLength
  })
  for(const view of ['admin','home']){
    await page.goto(origin+'/#'+view)
    await page.locator(view==='admin'?'.project-stamp':'.travel-home').waitFor()
  }
  assert.equal(trace.size,0)
  stage='initial'
  const response=original?null:page.waitForResponse(sky)
  await page.goto(origin+'/#travel')
  await page.locator('.friend-greeting').waitFor()
  if(response)await (await response).finished()
  stage='switch'
  const rows=await matrix(page,action,path.join(run,original?'before':'after'),original)
  if(!original){
    const r=await response
    assert.ok(r.ok())
    report.matrix=rows.length
    report.asset=(await r.body()).length
    const draft=page.locator('#chat-draft')
    await page.emulateMedia({reducedMotion:'reduce'})
    await page.keyboard.press('Tab')
    assert.ok(await draft.evaluate(e=>e===document.activeElement))
    report.focus=['friend','draft']
    await capture(page,run,'focus')
    await writeFile(path.join(run,'accessible.txt'),await page.locator('.chat-welcome').ariaSnapshot(),{flag:'wx'})
    for(const selector of ['.text-button','.primary']){
      await page.keyboard.press('Tab')
      assert.ok(await page.locator('.chat-compose '+selector).evaluate(e=>e===document.activeElement))
      report.focus.push(selector)
    }
    stage='dates'
    report.sent=await submit(page,false)
    await capture(page,run,'dates')
    await page.goto(origin+'/#home')
    await page.locator('.travel-home').waitFor()
    stage='return'
    await page.goto(origin+'/#travel')
    await ready(page,'min')
    await settle(page)
    report.revisit=await page.evaluate(()=>performance.getEntriesByType('resource')
      .filter(e=>e.name.includes('/Seoul-mood-day')).map(e=>({transfer:e.transferSize,status:e.responseStatus})))
    report.requests=[...trace.values()]
    await writeFile(path.join(run,'network.json'),JSON.stringify(report.requests,null,2),{flag:'wx'})
    assert.equal(report.requests.filter(item=>item.stage==='switch' && item.bytes>0).length,0)
    report.skip=await submit(page,true)
    await page.emulateMedia({reducedMotion:'no-preference'})
    for(const mode of ['slow','missing','offline','corrupt']) report.failures.push(await failCase(page,origin,run,mode))
    if(process.argv.includes('--mood-pair')){
      await compareOriginal(page,origin,run,action,rows)
      report.paired=true
    }
    await writeFile(path.join(run,'mood.json'),JSON.stringify(report,null,2),{flag:'wx'})
  }
  await net.detach()
  await page.goto(origin+'/#home')
  await page.locator('a[href="#travel"]').first().waitFor()
}
