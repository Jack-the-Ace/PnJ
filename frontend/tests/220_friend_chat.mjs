// [수업 기반] 01_Python/01_basic.py 56~83행 목록·사전, 08/02 조건 분기 94~116행.
// [PnJ 적용] 014의 격리 회원과 빌드 화면 → 전송·응답·추천·유지 단계별 검증값과 캡처.
// [추가 개념] 서버가 실제로 보낸 응답의 도착만 보류해, 선택창과 대화가 독립적인지 시험한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import { writeFile } from 'node:fs/promises'

const dialog = '.friend-dialog[open]'
const avatar = '.chat-panel:not(.chat-refine) .chat-avatar'
const current = (p,id)=>p.locator(avatar+'[data-friend="'+id+'"] .friend-opener:enabled')
const draft = '.chat-compose textarea'
const active = name=>'.travel-chat[data-activity="'+name+'"]'
const requested = (p,id)=>p.locator('.friend-choice input[value="'+id+'"]')
const open = (p,refine=false)=>p.locator((refine?'.chat-refine ':avatar+' ')+'.friend-opener')
const choose = (p,id)=> id==='default' ? p.locator('.friend-preview button').click() : requested(p,id).check()

async function confirm(p,id) {
  await p.locator('.friend-buttons .primary').click()
  await p.locator(dialog).waitFor({state:'detached'})
  await current(p,id).waitFor()
  assert.ok(await p.evaluate(()=>document.activeElement.matches('.friend-opener')))
}

async function change(p,id,refine=false) {
  await open(p,refine).click()
  await choose(p,id)
  await confirm(p,id)
}

async function hold(p,endpoint,real=true) {
  const gate=Promise.withResolvers()
  const fetched=Promise.withResolvers()
  await p.route('**/api/travel/'+endpoint,async route=>{
    const response=real ? await route.fetch({timeout:120000}) : null
    if (response) assert.ok(response.ok())
    fetched.resolve(response)
    await gate.promise
    await route.fulfill(real?{response}:{status:503,json:{detail:'지연 오류 시험'}}).catch(()=>{})
  },{times:1})
  return {release:gate.resolve,fetched:fetched.promise}
}

// 221에서도 같은 미리보기·확정 동작과 실제 응답 보류 방식을 사용한다.
export { current, open, choose, confirm, change, hold }

export async function verifyFriendChat(page,{run,origin,desktop,mobile}) {
  const sizes={pc:desktop,wide:{width:1920,height:1080},mobile,narrow:{width:320,height:740}}
  const screens={}
  const proofs=[]
  const calls=[]
  const watch=req=>{
    const endpoint=decodeURIComponent(new URL(req.url()).pathname)
    if (/^\/api\/travel\/|^\/friends\//.test(endpoint)) calls.push(endpoint)
  }
  page.on('request',watch)
  const count=()=>calls.filter(s=>s.startsWith('/api/travel/')).length
  const top=()=>page.evaluate(()=>window.scrollTo(0,0))
  async function shot(key,area,full=false) {
    await page.locator('.friend-opener img').evaluateAll(images=>Promise.all(images.map(i=>i.decode())))
    const state=await page.evaluate(()=>{
      const box=selector=>document.querySelector(selector)?.getBoundingClientRect()
      const panel=box('.chat-panel'), badge=box('.friend-opener .friend-mark')
      const editor=box('.chat-compose textarea')
      const send=box('.chat-compose .primary')
      const friend=document.querySelector('.chat-avatar')
      return {width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth-innerWidth,
        panelOverflow:Math.max(...Array.from(document.querySelectorAll('.chat-panel'),p=>p.scrollWidth-p.clientWidth)),
        friend:friend.dataset.friend,stage:document.querySelector('.travel-chat').dataset.activity,
        profile:[badge.width,badge.height],opener:box('.friend-opener').height,top:panel.top,
        overlaps:editor && badge.bottom>editor.top && badge.right>editor.left,
        sendBottom:send?.bottom,profileSource:friend.querySelector('img:not([hidden])')?.getAttribute('src')??null}
    })
    screens[key]=state
    assert.ok(state.overflow<=1 && state.panelOverflow<=1 && !state.overlaps && state.opener>=44,key+' '+JSON.stringify(state))
    if (state.stage==='welcome' || key==='retry-pc') {
      assert.ok(state.profile[0]>=100 && state.sendBottom<=state.height,key+' '+JSON.stringify(state))
    } else assert.ok(state.profile[0]<=54,key)
    const file={path:path.join(run,key+'.png'),animations:'disabled'}
    if (area) await page.locator(area).screenshot(file)
    else await page.screenshot({...file,fullPage:full})
  }
  const lang=async name=>page.locator('.proof-language').filter({hasText:name}).click()
  const box=page.locator(draft)
  const travel=async()=>{
    await page.goto(origin+'/#home')
    await page.locator('a[href="#travel"]').click()
    await page.locator('.chat-welcome').waitFor()
    await open(page).waitFor()
  }
  await travel()
  await current(page,'default').waitFor()
  for(const id of ['default','jun','mia','min','yuri']) {
    if(id!=='default') await change(page,id)
    const offset=calls.length
    await page.reload()
    await current(page,id).waitFor()
    const photos={jun:'Jun_1.png',mia:'Mia_1.png',min:'Min_mood_1.webp',yuri:'Yuri_1.png'}
    if (photos[id]) assert.ok((await open(page).locator('img:not([hidden])').getAttribute('src')).includes(photos[id]))
    else assert.equal(await open(page).locator('img').count(),0)
    for (const [size,v] of Object.entries(sizes)) {
      await page.setViewportSize(v)
      await top()
      await shot('hello-'+size+'-'+id)
    }
    assert.equal(calls.slice(offset).filter(s=>s.includes('전신')).length,0)
    assert.equal(count(),0)
  }
  await lang('English')
  await shot('hello-en-narrow')
  await lang('한국어')
  proofs.push('5 states x 4 sizes, no travel or body request on entry')
  await page.setViewportSize(desktop)
  await page.emulateMedia({reducedMotion:'reduce'})
  const text='감기 때문에 프로젝트를 못 해서 우울해요. 오늘은 조용히 쉬고 싶어요.'
  await box.fill(text)
  await open(page).focus()
  await page.keyboard.press('Enter')
  await choose(page,'jun')
  await page.keyboard.press('Escape')
  assert.ok(await open(page).evaluate(el=>el===document.activeElement))
  assert.equal(await box.inputValue(),text)
  await current(page,'yuri').waitFor()
  await page.route('**/api/me/avatar',r=>r.fulfill({status:503,json:{}}),{times:1})
  await open(page).click()
  await choose(page,'min')
  await page.locator('.friend-buttons .primary').click()
  await page.locator('.friend-dialog [role=alert]').waitFor()
  await current(page,'yuri').waitFor()
  await confirm(page,'min')
  assert.equal(await box.inputValue(),text)
  assert.equal(count(),0)
  proofs.push('keyboard, cancel, failed save, retry and unsent text')
  // 실패·시간 초과는 모의한다. 실제 대화의 전송 횟수에는 아래 시험 요청도 포함한다.
  await page.route('**/api/travel/mood',r=>r.fulfill({status:503,json:{detail:'연결을 확인하고 다시 시도해 주세요.'}}),{times:1})
  await box.press('Enter')
  await page.locator(active('error')).waitFor()
  await shot('retry-pc')
  assert.equal(await box.inputValue(),text)
  assert.equal(await page.locator('.chat-wait').count(),0)
  const stalled=await hold(page,'mood',false)
  await box.press('Enter')
  await page.locator('.chat-cancel').click()
  await page.locator('.chat-wait').waitFor({state:'detached'})
  stalled.release()
  assert.equal(await box.inputValue(),text)
  const late=await hold(page,'mood',false)
  await page.clock.install()
  await box.press('Enter')
  await page.locator('.chat-wait').waitFor()
  await page.clock.fastForward(120001)
  await page.getByRole('alert').filter({hasText:'오래'}).waitFor()
  late.release()
  assert.equal(await box.inputValue(),text)
  assert.equal(await page.locator('.chat-wait').count(),0)
  proofs.push('mood HTTP 503, cancel, timeout and retry')
  const pending=await hold(page,'mood')
  await box.evaluate(el=>{
    const form=el.form
    form.requestSubmit()
    form.requestSubmit()
  })
  await page.locator(active('reply')+' .chat-wait').waitFor()
  await pending.fetched
  await shot('waiting-pc')
  await change(page,'mia')
  await page.locator('.chat-wait').waitFor()
  assert.equal(await page.locator('.chat-reply p').textContent(),text)
  assert.equal(count(),4)
  pending.release()
  await page.locator('.chat-dates').waitFor()
  const answer=await (await pending.fetched).json()
  assert.ok(answer.empathy)
  await page.getByText(answer.empathy,{exact:false}).first().waitFor()
  assert.equal(await page.locator('.chat-wait,.friend-greeting').count(),0)
  assert.equal(await open(page).locator('.friend-mark').evaluate(el=>el.getAnimations().length),0)
  await page.emulateMedia({reducedMotion:'no-preference'})
  for (const [size,v] of Object.entries(sizes)) {
    await page.setViewportSize(v)
    await top()
    await shot('talk-'+size,null,true)
  }
  proofs.push('actual mood reply held during save, duplicate blocked, reduced motion')
  await page.setViewportSize(desktop)
  await page.locator('.chat-dates .text-button').click()
  await box.fill('실내 전시를 보고 싶어요.')
  const history=page.locator('.chat-messages').first()
  const before=await history.textContent()
  await change(page,'min')
  assert.equal(await history.textContent(),before)
  assert.equal(await box.inputValue(),'실내 전시를 보고 싶어요.')
  assert.equal(count(),4)
  await top()
  await shot('changed-pc')
  const trips=await hold(page,'recommend')
  await box.press('Enter')
  await page.locator(active('recommend')+' .chat-wait').waitFor()
  await shot('looking-pc')
  await open(page).click()
  await choose(page,'yuri')
  await current(page,'min').waitFor()
  const actual=await (await trips.fetched).json()
  assert.ok(actual.options.length>0)
  trips.release()
  await page.locator('.chat-course').first().waitFor()
  assert.ok(await requested(page,'yuri').isChecked())
  assert.ok(await page.evaluate(()=>document.activeElement.closest('.friend-dialog')!==null))
  await confirm(page,'yuri')
  const cards=()=>page.locator('.chat-course-grid').first().locator('article').evaluateAll(nodes=>
    nodes.map(el=>[el.dataset.option,el.querySelector('h3').textContent,el.querySelector('.chat-fit')?.textContent]))
  const saved=await cards()
  assert.deepEqual(saved.map(c=>c[0]),actual.options.map(o=>o.option_id))
  assert.equal(count(),5)
  await top()
  await page.locator('.chat-course-grid').first().locator('.place-view[data-stage="loading"]').first().waitFor({state:'detached'})
  await shot('results-pc')
  await shot('followup-pc','.chat-refine')
  proofs.push('actual trip response arrived during preview, no focus theft')
  await page.setViewportSize(mobile)
  await box.fill('그대로 진행해줘')
  const same=await hold(page,'recommend')
  await box.press('Enter')
  await page.locator(active('refine')+' .chat-wait').waitFor()
  const kept=await (await same.fetched).json()
  assert.equal(kept.keep_result,true)
  await change(page,'jun',true)
  assert.equal(count(),6)
  same.release()
  await page.locator(active('keep')).waitFor()
  assert.deepEqual(await cards(),saved)
  assert.equal(await page.locator('.chat-avatar[data-friend=jun]').count(),2)
  await shot('kept-mobile','.chat-refine')
  const long='전시는 그대로 두고 카페도 가고 싶어요. '.repeat(36)
  await box.fill(long)
  await page.setViewportSize({width:320,height:460})
  await box.focus()
  // 키보드 높이를 가정해 화면이 낮아지면 제목까지 스크롤한 다음 버튼을 누르게 된다.
  // Playwright가 화면 밖 버튼을 누르기 전에 자동으로 이동한 양은 변경 자체와 구별한다.
  await open(page,true).scrollIntoViewIfNeeded()
  const at=await page.evaluate(()=>window.scrollY)
  await change(page,'mia',true)
  assert.equal(await box.inputValue(),long)
  assert.equal(await page.evaluate(()=>window.scrollY),at)
  assert.deepEqual(await cards(),saved)
  await shot('short-viewport','.chat-refine')
  await page.setViewportSize(mobile)
  await box.fill('카페도 가고 싶어요.')
  const updated=page.waitForResponse(r=>r.url().endsWith('/api/travel/recommend'),{timeout:125000})
  await box.press('Enter')
  const reply=await updated
  assert.ok(reply.ok())
  assert.deepEqual(reply.request().postDataJSON().refinements,['카페도 가고 싶어요.'])
  await page.locator('.chat-refine textarea:enabled').waitFor()
  assert.equal(count(),7)
  assert.ok((await reply.json()).options.length)
  assert.equal(await page.locator('.chat-avatar[data-friend=mia]').count(),2)
  await shot('updated-mobile','.chat-refine')
  await top()
  await shot('results-mobile')
  await lang('English')
  await shot('updated-en','.chat-refine')
  await lang('한국어')
  proofs.push('held keep request, both profiles, 320x460 draft and scroll, one new request')
  await page.reload()
  await current(page,'mia').waitFor()
  assert.equal(await page.locator('.friend-greeting').count(),0)
  assert.equal(await box.inputValue(),'')
  assert.ok(await page.evaluate(()=>window.history.state.pnjCompact===true &&
    !localStorage.length && !sessionStorage.length))
  await travel()
  await current(page,'mia').waitFor()
  await change(page,'default')
  await page.reload()
  await current(page,'default').waitFor()
  await page.locator('.friend-greeting').waitFor()
  assert.equal(count(),7)
  proofs.push('same visit compact, new visit large, no stored dialogue, reset')
  // 긴 단일 토큰으로 줄바꿈을 확인한다. 회원 정보와 대화 원문은 기록 파일에 넣지 않는다.
  await page.setViewportSize(sizes.narrow)
  await box.fill('한'.repeat(1000))
  await box.press('Enter')
  await page.locator('.chat-dates').waitFor()
  assert.equal((await page.locator('.chat-reply p').textContent()).length,1000)
  await shot('long-narrow',null,true)
  await page.goto(origin+'/#home')
  await page.setViewportSize(mobile)
  page.off('request',watch)
  proofs.push('1000 characters with no spaces')
  await writeFile(path.join(run,'friend-chat.json'),JSON.stringify({screens,proofs,travelPosts:count()},null,2),{flag:'wx'})
  return '여행 친구 첫 인사·대기 중 변경·실제 대화 및 회복 '+proofs.length+'묶음, '+Object.keys(screens).length+'화면'
}
