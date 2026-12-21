// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록. 014의 격리 세션만 쓴다.
// [PnJ 적용] 실제 화면에서 그려진 프레임 시각과 파일, 같은 순간의 브라우저 캡처를 대조한다.
// 캡처 실패나 시험용 응답 보류를 정상 속도 시험으로 집계하지 않는다.
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
import path from 'node:path'
import {change,open,choose} from './220_friend_chat.mjs'

export async function checkMotion(page,{origin,run,action}){
  assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/)
  const $=s=>page.locator(s)
  const photo='.friend-greeting img:not([hidden])'
  const draft=$('#chat-draft')
  const api=[],states=[],frames=[],captures=[]
  const file=name=>path.join(run,name)
  const shot=name=>page.screenshot({path:file(name+'.png')})
  let scene=''
  const trace=r=>{
    const u=new URL(r.url())
    if(u.pathname.startsWith('/api/') && r.method()!=='GET')api.push([scene,r.method(),u.pathname])
  }
  page.on('request',trace)
  const net=await page.context().newCDPSession(page)
  await net.send('Performance.enable')
  const memory=async label=>{
    await net.send('HeapProfiler.collectGarbage')
    const {metrics}=await net.send('Performance.getMetrics')
    states.push({label,...Object.fromEntries(metrics.filter(m=>['JSHeapUsedSize','Nodes','JSEventListeners','LayoutCount'].includes(m.name)).map(m=>[m.name,m.value]))})
  }
  // 전환 시각과 화면에 실제 노출된 단일 원고만 수집한다. 회원·대화 내용과 경로 인자는 제외한다.
  await page.exposeFunction('pnjPaint',row=>{
    row.scene=scene
    const {box}=row
    frames.push(row)
    if(!row.role || !box || !/^(min|yuri)-/.test(scene))return
    const name=scene+'-'+String(frames.length).padStart(3,'0')+'-'+row.role+row.frame+'.png'
    captures.push(net.send('Page.captureScreenshot',{format:'png',clip:{...box,scale:1},captureBeyondViewport:false})
      .then(async({data})=>{await writeFile(file(name),Buffer.from(data,'base64'));row.capture=name}).catch(()=>{row.captureError=true}))
  })
  function observe(){
    if(window.pnjObserving)return
    window.pnjObserving=true
    let prev=''
    function next(){
      if(!window.pnjObserving)return
      const pics=[...document.querySelectorAll('.friend-greeting img:not([hidden]),img[data-motion],.talk-portrait img:not([hidden])')]
      const shown=pics.filter(i=>i.naturalWidth>0 && i.getBoundingClientRect().width>0 &&
        (!document.querySelector('dialog[open]')||i.closest('dialog[open]')))
      const img=shown.find(i=>i.dataset.motion)||shown[0]
      const key=img && [img.currentSrc,img.dataset.motion,img.dataset.frame].join('|')
      if(key && key!==prev){
        const r=img.getBoundingClientRect()
        const x=Math.max(0,Math.floor(r.x)),y=Math.max(0,Math.floor(r.y))
        const width=Math.min(innerWidth,Math.ceil(r.right))-x, height=Math.min(innerHeight,Math.ceil(r.bottom))-y
        window.pnjPaint({ms:Math.round(performance.now()),role:img.dataset.motion||'',frame:+img.dataset.frame||0,
          file:img.currentSrc.split('/').at(-1).split('?')[0],width:img.naturalWidth,
          box:width>0 && height>0?{x:x+scrollX,y:y+scrollY,width,height}:null,shown:shown.length})
      }
      prev=key
      requestAnimationFrame(next)
    }
    requestAnimationFrame(next)
  }
  const travel=async id=>{
    await page.goto(origin+'/#home')
    await $('a[href="#travel"]').first().waitFor()
    await page.goto(origin+'/#travel')
    await $('.friend-opener:enabled').first().waitFor()
    if(!await $('.chat-avatar[data-friend="'+id+'"]').count())await change(page,id)
    await $(photo).waitFor()
    await $(photo).evaluate(i=>i.decode())
  }
  const moodFile=async()=>decodeURIComponent((await $(photo).getAttribute('src')).split('/').at(-1).split('?')[0])
  const waitFrame=(role,n)=>$('img[data-motion="'+role+'"][data-frame="'+n+'"]:visible').first().waitFor({timeout:12000})
  const post=async (endpoint,send)=>{
    const [r]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+endpoint&&r.request().method()==='POST',{timeout:120000}),send()])
    assert.ok(r.ok(),endpoint+' '+r.status())
    return r.json()
  }
  async function idle(){
    scene='idle'
    await travel('yuri')
    await page.evaluate(observe)
    await change(page,'min')
    const verify=async label=>{
      await $(photo).waitFor()
      assert.equal(await moodFile(),'Min_mood_1.webp')
      await shot(label)
    }
    await verify('min-enter')
    await page.waitForTimeout(10000)
    await verify('min-wait')
    await draft.fill('즐거운 여행을 하고 싶어요')
    await verify('min-typing')
    await open(page).click()
    await choose(page,'mia')
    await $('.friend-buttons .secondary').click()
    await verify('min-cancel')
    assert.ok(await draft.inputValue())
    await page.reload()
    await verify('min-reload')
    await page.goto(origin+'/#home')
    await travel('min')
    await verify('min-return')
    assert.ok(!frames.some(f=>f.scene==='idle' && /^Min_/.test(f.file) && f.file!=='Min_mood_1.webp'))
    states.push({label:'idle',files:await page.evaluate(()=>performance.getEntriesByType('resource').filter(r=>r.name.includes('/friends/')).map(r=>r.name.split('/').at(-1).split('?')[0]))})
    // 위조된 사진을 넣지 않고 한 번씩 404·디코딩 실패를 준다.
    for(const test of ['404','corrupt']){
      await page.route('**/Min_mood_1.webp*',r=>r.fulfill({status:test==='404'?404:200,contentType:'image/webp',body:'bad'}),{times:1})
      await page.reload()
      await $(photo).waitFor()
      assert.equal(await moodFile(),'Min_1.png')
      await shot('idle-'+test)
    }
  }
  async function check(id,width){
    scene=id+'-'+width
    await page.setViewportSize({width,height:width===390?844:768})
    await travel(id)
    await page.evaluate(observe)
    const start=api.length
    const words=async text=>{await draft.fill(text);await draft.press('Enter')}
    await post('travel/mood',()=>words('오늘은 평범한 하루였어요.'))
    await $('.chat-dates').waitFor()
    await page.waitForTimeout(1850)
    const date=new Date(Date.now()+14*86400000).toISOString().slice(0,10)
    for(const label of ['시작일','종료일'])await page.getByLabel(label,{exact:true}).fill(date)
    await action(page,'날짜 확인').click()
    const then=Date.now()
    const response=await post('travel/recommend',()=>words('서울에서 산책하고 카페에 갈래요.'))
    states.push({label:scene,results:response.options.length,status:response.status,ms:Date.now()-then})
    await $('.chat-course[data-option]').first().waitFor()
    await page.waitForTimeout(2100)
    await shot(scene+'-result')
    assert.deepEqual(api.slice(start).map(r=>r[2]),['/api/travel/mood','/api/travel/recommend'])
    const sequence=role=>frames.filter(row=>row.scene===scene&&row.role===role).map(row=>row.frame)
    if(['jun','mia'].includes(id)){
      assert.ok(!sequence('present').length)
      const visible=await $('.chat-results img[src*="/friends/"]:visible,.companion-face img:visible').evaluateAll(list=>list.map(img=>img.currentSrc))
      assert.ok(visible.length && visible.every(s=>s.toLowerCase().includes('/friends/'+id+'/')))
      return
    }
    assert.deepEqual(sequence('present'),[1,2,3,4],scene+' 소개')
    await $('.trip-social:visible').first().click()
    const editor=$('dialog.trip-editor textarea')
    await editor.fill('버스 기다리는 중')
    await page.waitForTimeout(500)
    scene+='-reply'
    await editor.press('Enter')
    await page.waitForTimeout(2100)
    assert.deepEqual(sequence('chat'),[1,2,3,2,4,2,1])
    await editor.fill('웃어봐')
    await editor.press('Enter')
    await $('.talk-portrait[data-face=bright]').waitFor()
    await page.waitForTimeout(300)
    await shot(scene+'-bright')
    assert.equal(api.length,start+2)
    await page.keyboard.press('Escape')
    await $('dialog[open]').waitFor({state:'detached'})
    if(id==='min' && width===1366){
      await controlled()
      scene='min-detail'
      const plan=await post('plans',()=>$('.compare-choose:visible').first().click())
      await $('.trip-guide').waitFor()
      await $('.companion-face img[src*="Min_success"]:visible').waitFor()
      await shot('min-success')
      await $('.companion-face img[src*="Min_1.png"]:visible').waitFor()
      await page.reload()
      await $('.trip-guide').waitFor()
      await page.waitForTimeout(1400)
      await $('.trip-progress').scrollIntoViewIfNeeded()
      await page.waitForTimeout(1100)
      await $('.trip-amend:visible').first().click()
      await editor.fill('첫날 '+plan.course.days[0].stops.at(-1).place.name_ko+'만 제외해 줘')
      // 실서버 제안을 그대로 보류해, 장시간 계산 때만 두 번째 생각 재생을 확인한다.
      scene='min-delay'
      await page.route('**/api/travel/edit',async route=>{
        const res=await route.fetch()
        await page.waitForTimeout(6400)
        await route.fulfill({response:res})
      },{times:1})
      const offer=await post('travel/edit',()=>editor.press('Enter'))
      await page.waitForTimeout(1500)
      await shot('min-offer')
      const thoughts=sequence('think')
      assert.deepEqual(thoughts.slice(0,5),[1,2,3,4,1])
      states.push({label:scene,proposal:!!offer.course,ask:offer.ask})
      if(offer.course){
        await $('.talk-portrait img[src*="Min_revise"]:visible').waitFor()
        await shot('min-revise')
        const ready=frames.filter(f=>f.scene===scene)
        const index=ready.findLastIndex(f=>f.role==='present'&&f.frame===4)
        assert.ok(index>=0)
        assert.ok(ready.slice(index).every(f=>/Min_(present|revise)/.test(f.file)),'제안 중 정면 끼어듦')
        await $('.edit-cancel:visible').last().click()
        await page.waitForTimeout(900)
      }
      await page.keyboard.press('Escape')
    }
  }
  // 첫 저장 직후 새로고침 없이 일차를 바꿔도 성공 표시가 방향·출발 안내를 막지 않아야 한다.
  async function nextDay(){
    scene='min-days'
    await travel('min')
    const words=async text=>{await draft.fill(text);await draft.press('Enter')}
    const pose=async name=>{
      const img=$('img[src*="Min_'+name+'_1.webp"]:visible').first()
      await img.waitFor()
      await img.scrollIntoViewIfNeeded()
      await img.evaluate(i=>i.decode())
      await page.waitForTimeout(300)
      await shot('pose-'+name)
    }
    await post('travel/mood',()=>words('오늘은 날씨가 좋아요.'))
    await $('.chat-dates').waitFor()
    const base=Date.now()+14*86400000
    for(const [offset,label] of ['시작일','종료일'].entries()){
      await page.getByLabel(label,{exact:true}).fill(new Date(base+offset*86400000).toISOString().slice(0,10))
    }
    await action(page,'날짜 확인').click()
    await post('travel/recommend',()=>words('첫날은 미술관에서 전시를 보고 근처 카페에서 쉬고 싶어요. 둘째 날은 가볍게 산책하고 쇼핑하고 싶어요.'))
    await pose('compare')
    await $('.trip-social:visible').first().click()
    await pose('welcome')
    await page.keyboard.press('Escape')
    await $('.compare-inspect:visible').first().click()
    await pose('plan')
    await action(page,'추천 결과로').click()
    await post('plans',()=>$('.compare-choose:visible').first().click())
    await $('.trip-guide').waitFor()
    const writes=api.length
    await $('.mode-days button').nth(1).click()
    await pose('guide_right')
    await $('.trip-progress').scrollIntoViewIfNeeded()
    await pose('letsgo')
    assert.equal(api.length,writes)
  }
  async function switchDuringReply(){
    // 창을 빠르게 닫거나 원고가 실패해도 대화 요청을 다시 보내지 않는다.
    await page.setViewportSize({width:1366,height:768})
    await travel('min')
    scene='switch'
    await draft.fill('오늘은 평범한 하루였어요.')
    await post('travel/mood',()=>draft.press('Enter'))
    await waitFrame('chat',1)
    await change(page,'jun')
    await page.waitForTimeout(1600)
    assert.equal(await $('[data-motion]').count(),0)
    await $('.chat-avatar img[src*="/Jun/"]:visible').waitFor()
    await change(page,'min')
    assert.equal(await $('[data-motion]').count(),0)
  }
  async function controlled(){
    const edit=$('.trip-editor textarea')
    const launch=()=>$('.trip-social:visible').first().click()
    const close=async()=>{await page.keyboard.press('Escape');await $('dialog[open]').waitFor({state:'detached'})}
    await launch()
    await edit.waitFor()
    await page.evaluate(observe)
    await memory('start')
    scene='repeat'
    for(let i=0;i<12;i++){
      await edit.fill('버스 기다리는 중')
      await edit.press('Enter')
      await page.waitForFunction(()=>!!document.querySelector('.talk-portrait [data-motion=chat]'))
      await close()
      await launch()
      await edit.waitFor()
    }
    await page.waitForTimeout(650)
    await memory('12-dialogs')
    assert.equal(await $('[data-motion]').count(),0)
    await $('.talk-reset').click()
    await page.waitForTimeout(500)
    await memory('new-chat')
    // 브라우저가 보내는 숨김 이벤트와 같은 경계에서 타이머 중지를 통제 점검한다.
    scene='hidden-event'
    await edit.fill('버스 기다리는 중')
    await edit.press('Enter')
    await waitFrame('chat',1)
    await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
    await page.waitForTimeout(1300)
    assert.equal(await $('[data-motion]').count(),0)
    scene='reduced'
    await page.emulateMedia({reducedMotion:'reduce'})
    await edit.fill('버스 기다리는 중')
    await edit.press('Enter')
    await page.waitForTimeout(1450)
    assert.equal(frames.filter(f=>f.scene===scene && f.role).length,0)
    await page.emulateMedia({reducedMotion:'no-preference'})
    for (const mode of ['404','corrupt','late']){
      scene=mode
      let blocked=0
      await page.route('**/Min_chat_1_f03.webp*',async r=>{
        blocked++
        if(mode==='late'){await page.waitForTimeout(2350);await r.continue().catch(()=>{});return}
        await r.fulfill({status:mode==='404'?404:200,contentType:'image/webp',body:'bad'})
      },{times:1})
      await edit.fill('버스 기다리는 중')
      await edit.press('Enter')
      await page.waitForTimeout(mode==='late'?2600:800)
      assert.equal(blocked,1,mode)
      assert.equal(frames.filter(f=>f.scene===mode && f.role==='chat').length,0)
      const img=$('.talk-portrait img:visible')
      assert.match(await img.getAttribute('src'),/\/Min\//)
      await img.evaluate(i=>i.decode())
      await shot('motion-'+mode)
    }
    await close()
    assert.equal(api.filter(row=>['repeat','hidden-event','reduced','404','corrupt','late'].includes(row[0])).length,0)
  }
  try{
    await page.addInitScript(observe)
    await page.setViewportSize({width:1366,height:768})
    await idle()
    await switchDuringReply()
    for (const width of [1366,390])
      for (const id of ['min','yuri'])await check(id,width)
    await check('mia',390)
    await check('jun',1366)
    await nextDay()
    await page.goto(origin+'/#home')
    await $('a[href="#travel"]').first().waitFor()
  }finally{
    await page.evaluate(()=>{window.pnjObserving=false}).catch(()=>{})
    await Promise.all(captures)
    await writeFile(file('motions.json'),JSON.stringify({states,frames,api},null,2))
    page.off('request',trace)
    await net.detach()
  }
}
