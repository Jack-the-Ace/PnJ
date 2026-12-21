// [수업 기반] 01_Python/01_basic.py 56~83행 사전·목록과 08/02 조건 분기 94~116행.
// [PnJ 적용] 014의 격리 계정과 실제 앱 → 대화 단계별로 화면에 보이는 파일·크기·요청 수를 기록한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import { writeFile } from 'node:fs/promises'
import { current, open, choose, confirm, change, hold } from './220_friend_chat.mjs'

const welcome='Yuri_1.png', listen='Yuri_chat_1.png', jun='Jun_1.png'
// 12차-5부터 같은 피로 발화의 응답 직후에는 경청에서 조용한 공감으로 바뀐다.
const support='Yuri_empathy_A_1.png'
const sizes={pc:{width:1366,height:920},wide:{width:1920,height:1080},mobile:{width:390,height:844},narrow:{width:320,height:740}}

// [추가 개념] 미리 받은 숨은 사진과 현재 그린 사진을 구별한다. 전환 중의 빈 프레임과
// 두 얼굴의 겹침은 최종 화면만으로 알 수 없어 한 프레임씩 표시 수를 함께 센다.
async function observe(page) {
  await page.evaluate(()=>{
    const stats={frames:0,blank:0,double:0}
    window.observed=stats
    function sample(){
      if (!window.observed) return
      const shown=[...document.querySelectorAll('.friend-opener img')].filter(i=>
        i.naturalWidth && i.getBoundingClientRect().width && getComputedStyle(i).visibility!=='hidden')
      stats.frames++
      if (!shown.length) stats.blank++
      if (shown.length>1) stats.double++
      requestAnimationFrame(sample)
    }
    sample()
  })
}

export async function verifyExpressions(page,{run,origin,desktop,mobile,login,logout}) {
  const checks=[], screens={}, calls=[]
  const draft=page.locator('.chat-compose textarea')
  const track=req=>{
    const url=decodeURIComponent(new URL(req.url()).pathname)
    if (/^\/(api\/travel|friends)\//.test(url)) calls.push(url)
  }
  page.on('request',track)
  const travelCalls=()=>calls.filter(s=>s.startsWith('/api/travel/')).length
  const toChat=async id=>{
    await page.goto(origin+'/#home')
    await page.locator('a[href="#travel"]').click()
    await current(page,id).waitFor()
    await page.locator('.friend-greeting').waitFor()
  }
  async function image(file,both=false) {
    const target=both?open(page,true):open(page)
    await target.locator('img:not([hidden])[src*="/'+file+'?v="]').waitFor()
    const actual=await page.locator('.friend-opener img:not([hidden])').evaluateAll(async list=>{
      await Promise.all(list.map(i=>i.decode()))
      return list.map(i=>[new URL(i.currentSrc).pathname.split('/').pop(),i.naturalWidth,i.naturalHeight])
    })
    assert.deepEqual(actual,Array(both?2:1).fill([file,1254,1254]))
  }
  async function shot(name,file,area=null,both=false) {
    await image(file,both)
    const info=await page.evaluate(()=>{
      const rect=el=>el.getBoundingClientRect()
      const marks=[...document.querySelectorAll('.friend-opener .friend-mark')].map(rect)
      const buttons=[...document.querySelectorAll('.chat-panel button')].filter(b=>b.offsetWidth)
      return {viewport:[innerWidth,innerHeight],overflow:document.documentElement.scrollWidth-innerWidth,
        stage:document.querySelector('.travel-chat').dataset.activity,
        sizes:marks.map(m=>[m.width,m.height]),outside:buttons.some(b=>rect(b).x<0 || rect(b).right>innerWidth+1),
        overlap:[...document.querySelectorAll('.guide-bubble, .chat-compose textarea, .chat-compose button')].some(el=>{
          const r=rect(el)
          return marks.some(m=>r.width && m.left<r.right && m.right>r.left && m.top<r.bottom && m.bottom>r.top)
        })}
    })
    assert.ok(info.overflow<=0 && !info.outside && !info.overlap,name+JSON.stringify(info))
    screens[name]={file,...info}
    if (file===listen) assert.ok(info.sizes.every(([w,h])=>w===52 && h===52))
    const surface=area?page.locator(area):page
    await surface.screenshot({path:path.join(run,name+'.png'),animations:'disabled',
      ...(name.startsWith('listening-')?{fullPage:true}:{})})
  }

  await page.setViewportSize(desktop)
  await toChat('default')
  await change(page,'jun')
  await shot('jun-first',jun)
  await logout(page)
  await login(page,origin)
  await toChat('jun')
  await image(jun)
  assert.equal(calls.filter(s=>s.includes(listen)).length,0)
  await change(page,'yuri')
  await shot('yuri-welcome',welcome)
  await page.locator('.friend-greeting img[src*="Yuri_chat_1"]').evaluate(i=>i.decode())
  assert.equal(calls.filter(s=>s.includes(listen)).length,1)
  checks.push('Jun restored on login, preload only in selected Yuri chat')

  await draft.focus()
  await draft.fill('   ')
  await draft.press('Enter')
  assert.ok(await page.locator('.chat-compose .primary').isDisabled())
  // maxlength는 실제 타이핑을 막는다. DOM으로도 주입해 전송 함수에서 거절하는지 확인한다.
  await draft.evaluate(el=>{
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set.call(el,'가'.repeat(1001))
    el.dispatchEvent(new Event('input',{bubbles:true}))
  })
  assert.equal((await draft.inputValue()).length,1001)
  await draft.evaluate(el=>el.form.requestSubmit())
  await draft.fill('')
  await draft.fill('오늘은')
  await draft.dispatchEvent('compositionstart')
  await draft.press('Enter')
  await draft.dispatchEvent('compositionend')
  await draft.fill('오늘은 오랜 회의가 끝나서 조금 지쳤어요.')
  await image(welcome)
  assert.equal(travelCalls(),0)
  await page.route('**/api/travel/mood',r=>r.fulfill({status:422,json:{detail:'입력 확인'}}),{times:1})
  await draft.press('Enter')
  await page.locator('.chat-active [role="alert"]').waitFor()
  await image(welcome)
  assert.ok(await page.locator('.chat-welcome').count() && !await page.evaluate(()=>history.state?.pnjCompact))
  await draft.fill('오늘 회의가 길어서 피곤해요. 조용히 쉬고 싶어요.')
  await shot('01-writing',welcome)
  checks.push('focus, blank, oversized, erase, IME, rejected first request')

  const pending=await hold(page,'mood')
  await observe(page)
  await draft.press('Enter')
  await page.locator('.chat-wait').waitFor()
  await shot('02-sent',listen)
  await pending.fetched
  await shot('03-wait',listen)
  const transition=await page.evaluate(()=>{const result=window.observed;window.observed=null;return result})
  assert.ok(transition.frames>1 && !transition.blank && !transition.double,JSON.stringify(transition))
  pending.release()
  await page.locator('.chat-dates').waitFor()
  await shot('04-answer',support)
  assert.equal(calls.filter(s=>s.includes(listen)).length,1)
  checks.push('ready at first send and held response, one visible face, no second request')
  for (const [name,viewport] of Object.entries(sizes)) {
    await page.setViewportSize(viewport)
    await shot('empathy-'+name,support)
  }
  await page.locator('.proof-language').click()
  await shot('empathy-en',support)
  await page.locator('.proof-language').click()
  await page.setViewportSize(desktop)
  await page.locator('.chat-dates .text-button').click()
  await draft.fill('실내 전시를 보고 싶어요.')
  await open(page).click()
  await choose(page,'jun')
  await image(listen)
  await page.keyboard.press('Escape')
  await image(listen)
  await page.route('**/api/me/avatar',r=>r.fulfill({status:503,json:{}}),{times:1})
  await open(page).click()
  await choose(page,'jun')
  await page.locator('.friend-buttons .primary').click()
  await page.locator('.friend-dialog [role=alert]').waitFor()
  await image(listen)
  await confirm(page,'jun')
  await shot('jun-chat',jun)
  await change(page,'yuri')
  await shot('back-to-yuri',listen)
  assert.equal(await draft.inputValue(),'실내 전시를 보고 싶어요.')
  assert.equal(travelCalls(),2)
  checks.push('four sizes, English, cancel, failed save, Jun and back with draft')

  await page.route('**/api/travel/recommend',r=>r.fulfill({status:503,json:{detail:'잠시 후 다시 시도해 주세요.'}}),{times:1})
  await draft.press('Enter')
  await page.locator('.chat-active [role=alert]').waitFor()
  await shot('yuri-retry',listen)
  const trips=await hold(page,'recommend')
  await draft.press('Enter')
  await page.locator('.chat-wait').waitFor()
  await shot('yuri-search',listen)
  await change(page,'jun')
  await image(jun)
  await change(page,'yuri')
  await image(listen)
  assert.equal(travelCalls(),4)
  const options=(await (await trips.fetched).json()).options
  assert.ok(options.length)
  trips.release()
  await page.locator('.chat-refine textarea').waitFor()
  const ids=()=>page.locator('.chat-course-grid').first().locator('article').evaluateAll(els=>els.map(el=>el.dataset.option))
  assert.deepEqual(await ids(),options.map(o=>o.option_id))
  await page.evaluate(()=>scrollTo(0,0))
  await shot('yuri-results',listen,null,true)
  await shot('yuri-followup',listen,'.chat-refine',true)
  checks.push('recommendation failure and real retry, two changes during one request')

  await page.setViewportSize(mobile)
  for(const [i,text] of ['그대로 진행해줘','카페도 가고 싶어요.'].entries()) {
    const response=page.waitForResponse(r=>r.url().endsWith('/api/travel/recommend'),{timeout:120000})
    await draft.fill(text)
    await page.locator('.chat-refine .chat-compose .primary').tap()
    const result=await (await response).json()
    await draft.waitFor()
    assert.equal(Boolean(result.keep_result),i===0)
    assert.deepEqual(await ids(),(i?result.options:options).map(o=>o.option_id))
    await shot(i?'yuri-updated':'yuri-kept',listen,'.chat-refine',true)
  }
  assert.equal(travelCalls(),6)
  await page.reload()
  await current(page,'yuri').waitFor()
  await image(listen)
  assert.equal(await draft.inputValue(),'')
  assert.ok(await page.evaluate(()=>!localStorage.length && !sessionStorage.length))
  await toChat('yuri')
  await shot('yuri-new-mobile',welcome)
  checks.push('keep, refine, reload without text and deliberate new visit')

  // 실제 PNG 응답을 잠시 보류한다. 파일 도착 전후의 표식·날짜 입력 영역 좌표도 비교한다.
  await page.locator('.chat-compose .text-button').tap()
  await page.locator('.chat-dates').waitFor()
  await image(welcome)
  assert.equal(await page.locator('.friend-greeting').count(),0)
  await page.locator('.chat-dates .text-button').tap()
  await draft.fill('인천에서 산책하고 싶어요.')
  await image(welcome)
  await draft.press('Enter')
  await page.locator('.travel-chat[data-activity=outside]').waitFor()
  await image(listen,true)
  await toChat('yuri')
  checks.push('explicit skip uses compact front, first recommendation begins listening')

  const pattern='**/friends/Yuri/Yuri_chat_1.png*'
  async function delayPortrait(){
    const waiting=page.waitForRequest(pattern), gate=Promise.withResolvers(), done=Promise.withResolvers()
    await page.route(pattern,async route=>{
      const response=await route.fetch()
      await gate.promise
      await route.fulfill({response}).catch(()=>{})
      done.resolve()
    },{times:1})
    await page.reload({waitUntil:'domcontentloaded'})
    await waiting
    await image(welcome)
    await draft.fill('조용한 시간이 필요해요.')
    await draft.press('Enter')
    await page.locator('.chat-dates').waitFor()
    await image(welcome)
    return async()=>{gate.resolve();await done.promise}
  }
  const positions=()=>page.locator('.friend-opener .friend-mark,.guide-bubble,.chat-dates').evaluateAll(nodes=>
    nodes.map(el=>{const r=el.getBoundingClientRect();return [r.x,r.y,r.width,r.height]}))
  await page.emulateMedia({reducedMotion:'reduce'})
  const release=await delayPortrait()
  const before=await positions()
  await release()
  await image(listen)
  assert.deepEqual(await positions(),before)
  assert.equal(await open(page).locator('.friend-mark').evaluate(el=>el.getAnimations().length),0)
  await toChat('yuri')
  const obsolete=await delayPortrait()
  await change(page,'jun')
  await image(jun)
  await obsolete()
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))))
  await image(jun)
  await open(page).tap()
  await page.locator('.friend-dialog').evaluate(el=>{
    for (const id of ['mia','jun','yuri','min','yuri']) el.querySelector('input[value="'+id+'"]').click()
  })
  await confirm(page,'yuri')
  await image(listen)
  checks.push('slow image, stable geometry, no late overwrite, rapid change and reduced motion')

  // 모의 장애는 이 탭의 응답에만 적용한다. 원본이나 배포 파일을 교체하지 않는다.
  for(const status of [404,200]){
    await toChat('yuri')
    await page.route(pattern,r=>r.fulfill({status,contentType:'image/png',body:'broken'}),{times:1})
    await page.reload()
    await image(welcome)
    await draft.fill('조용한 시간이 필요해요.')
    await draft.press('Enter')
    await page.locator('.chat-dates').waitFor()
    await image(welcome)
    assert.equal(await open(page).locator('img').count(),1)
    assert.equal(await page.locator('.friend-greeting').count(),0)
  }
  await page.reload()
  await image(listen)
  checks.push('404 and undecodable response, same friend fallback and recovery')

  await page.route(/\/friends\/Jun\/Jun_.*\?v=/,r=>r.fulfill({status:404}))
  await open(page).click()
  await choose(page,'jun')
  await page.locator('.friend-figure[data-id="jun"][data-asset="failed"] .friend-standin').waitFor()
  await confirm(page,'jun')
  await page.waitForFunction(()=>!document.querySelector('.friend-opener img'))
  assert.equal(await open(page).locator('.friend-mark').textContent(),'준')
  await page.unroute(/\/friends\/Jun\/Jun_.*\?v=/)
  await page.reload()
  await image(jun)
  await change(page,'default')
  await page.reload()
  await current(page,'default').waitFor()
  assert.equal(await open(page).locator('img').count(),0)
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.goto(origin+'/#home')
  await page.setViewportSize(mobile)
  page.off('request',track)
  checks.push('missing Jun portrait and body, stable ID, restore then reset')
  await writeFile(path.join(run,'expressions.json'),JSON.stringify({checks,screens,transition,
    before,travelCalls:travelCalls()},null,2),{flag:'wx'})
  return '환영과 경청 전환·복구 '+checks.length+'묶음, '+Object.keys(screens).length+'화면'
}
