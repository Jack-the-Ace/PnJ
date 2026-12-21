// 역할: 014의 격리 브라우저에서 실제 조작과 화면별 표시 크기를 기록한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 집합. [PnJ 적용] 반복된 조작을 하나의 행으로 모은다.
// [추가 개념] DOM 실측, 반투명 단색 합성, 상대 휘도. 사진과 그라데이션은 별도 확인한다.
import {appendFile, writeFile} from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const wait = ms => new Promise(resolve=>setTimeout(resolve,ms))
export async function auditControls(page,run){
  const seen=new Set()
  await page.exposeFunction('reportTargets', async rows=>{
    const add=rows.map(x=>JSON.stringify(x)).filter(key=>!seen.has(key)&&seen.add(key))
    if(add.length) await appendFile(path.join(run,'targets.jsonl'),add.join('\n')+'\n')
  })
  await page.addInitScript(()=>{
    const selector='button,a[href],summary,[role=button],label:has(input),[role=tab],[role=radio],[role=switch],input[type=submit]'
    const rgb=color=>color.match(/[\d.]+/g)?.map(Number) || []
    const mix=(base,top)=>base.map((v,i)=>v+((top[i]??v)-v)*(top[3]??1))
    const lum=c=>c.reduce((a,v,i)=>a+[.2126,.7152,.0722][i]*(v<=10?v/3294.6:((v/255+.055)/1.055)**2.4),0)
    const ratio=(c,b)=>Number(((Math.max(lum(c),lum(b))+.05)/(Math.min(lum(c),lum(b))+.05)).toFixed(2))
    function target(el,kind){
      // 명단의 실제 이름과 전신의 이름표, 기분 화면 교체 블록을 따로 잰다.
      const child=el.matches('.friend-choice')?'strong':el.matches('.friend-figure')?'.figure-name':el.matches('.friend-opener')?'span:last-child':null
      const visual=(child && el.querySelector(':scope > '+child))||el
      const r=el.getBoundingClientRect(),s=getComputedStyle(visual)
      if(!r.width||!r.height||s.visibility==='hidden'||el.closest('dialog:not([open])')||el.closest('details:not([open])')&&!el.closest('summary'))return
      const layers=[]
      let paint=false
      for(let p=visual;p;p=p.parentElement){
        const c=getComputedStyle(p),bg=rgb(c.backgroundColor)
        if(c.backgroundImage!=='none')paint=true
        layers.unshift(bg)
        if(p!==visual&&bg.length===3)break
      }
      const fill=layers.pop(),outside=layers.reduce(mix,[255,255,255]),b=mix(outside,fill)
      const edge=parseFloat(s.borderTopWidth)?mix(b,rgb(s.borderTopColor)):b
      const a=visual.getBoundingClientRect()
      const label=(el.ariaLabel||el.title||el.innerText||el.querySelector('input')?.ariaLabel||el.tagName).trim().replace(/\s+/g,' ').slice(0,48)
      const section=el.closest('dialog,header,form,nav,article,section,footer')
      return [kind,location.hash.split(/[/?]/)[0],innerWidth,innerHeight,section?.classList[0],el.tagName,el.classList[0],label,!!el.disabled,
        +r.width.toFixed(1),+r.height.toFixed(1),parseFloat(s.fontSize),ratio(mix(b,rgb(s.color)),b),ratio(edge,outside),paint,s.outlineStyle,+a.width.toFixed(1),+a.height.toFixed(1),s.color,s.backgroundColor,s.borderTopColor]
    }
    window.auditScreen=()=>window.reportTargets(Array.from(document.querySelectorAll(selector),e=>target(e,'view')).filter(Boolean))
    document.addEventListener('click',e=>{
      const el=e.target.closest?.(selector)
      const row=el&&target(el,'click')
      if(row)void window.reportTargets([row]).catch(()=>{})
    },true)
  })
  const take=page.screenshot.bind(page)
  page.screenshot=async opts=>{
    await page.evaluate(async()=>{
      // matchMedia가 새 탐색 메뉴를 붙이기 전에는 이전 레이아웃이 한 프레임 남는다.
      if(document.querySelector('.trip-shortcuts') && (innerWidth<1280)!==!!document.querySelector('.shortcut-list > [data-menu=days]')){
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
      }
      return window.auditScreen?.()
    }).catch(()=>{})
    return take(opts)
  }
}

const sizes=[[1366,768],[1920,1080],[975,696],[390,844],[360,740],[320,700],[320,415],[683,384],[844,390],[799,640],[800,640],[801,640]]
export async function dayScenes(page,{origin,run,login,logout}){
  const old=process.argv.includes('--day-before')
  if(process.argv.includes('--roof-check')){
    const nightResources=await page.evaluate(()=>performance.getEntriesByType('resource').filter(r=>r.name.includes('Seoul-night')).length)
    assert.equal(nightResources,0,'일반 페이지에서 야경을 미리 요청하지 않는다')
  }
  const shots=[],calls=[],assets=new Set()
  const ids=['yuri','min','mia','jun']
  const get=s=>page.locator(s), dialog=get('.friend-dialog'), open=get('.friend-opener'),text=get('.chat-compose textarea')
  const figure=id=>get('.friend-figure[data-id="'+id+'"]')
  const card=id=>get('.friend-choice').nth(ids.indexOf(id))
  const save=get('.friend-buttons .primary')
  const begin=async()=>{
    await open.click()
    await get('.friend-scene').waitFor()
    await page.waitForFunction(()=>document.querySelectorAll('.friend-figure[data-asset=ready]').length===4)
    await wait(140)
  }
  page.on('request',r=>{
    if(r.resourceType()==='image')assets.add(decodeURI(new URL(r.url()).pathname))
    if(r.url().endsWith('/me/avatar')&&r.method()!=='GET')calls.push(r.method())
  })
  const capture=async (name,pendingSky=false)=>{
    // 낮 배경이 CSS에서 img로 바뀌어도 지연 사례만큼은 실제 응답을 받기 전에 기록한다.
    await page.evaluate(pending=>Promise.all([...document.images]
      .filter(x=>x.loading!=='lazy' && !(pending&&x.closest('.day-sky')))
      .map(i=>i.decode().catch(()=>{}))),pendingSky)
    await page.screenshot({path:path.join(run,name+'.png')})
    const info=await page.evaluate(()=>{
      const box=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(n=>+n.toFixed(1))}
      const dialog=document.querySelector('.friend-dialog')
      const people=[...document.querySelectorAll('.friend-figure')].map(el=>({
        id:el.dataset.id,seat:el.dataset.seat,body:box(el.querySelector('img')),name:box(el.querySelector('.figure-name')),
        feet:[...el.querySelectorAll('.shoe-shadow')].map(box), duration:getComputedStyle(el).transitionDuration
      }))
      return {overflow:document.documentElement.scrollWidth-innerWidth,
        inside:dialog?dialog.scrollWidth-dialog.clientWidth:0,scroll:dialog?dialog.scrollHeight-dialog.clientHeight:0,
        boxes:[...document.querySelectorAll('.friend-dialog,.friend-scene,.friend-ground,.friend-buttons .primary,.friend-opener,.chat-compose .primary')].map(box),people}
    })
    shots.push({name,...info})
    await writeFile(path.join(run,'scene.json'),JSON.stringify({shots,calls,assets:[...assets]},null,1))
    if(!old)assert.ok(info.overflow<=1&&info.inside<=1,name)
    return info
  }
  await page.goto(origin+'/#travel')
  await text.fill('   ')
  assert.ok(await get('.chat-compose .primary').isDisabled())
  assert.ok(await get('.chat-compose .text-button').isEnabled())
  await capture('empty')
  await text.fill('조금 설레는 하루')
  assert.ok(await get('.chat-compose .primary').isEnabled())
  const moodCalls=[]
  page.on('request',r=>{if(r.method()==='POST'&&r.url().includes('/api/travel'))moodCalls.push(r.method())})
  await text.dispatchEvent('compositionstart')
  await text.dispatchEvent('keydown',{key:'Enter',isComposing:true})
  await text.dispatchEvent('compositionend')
  assert.equal(moodCalls.length,0)
  await begin()
  await figure('mia').click()
  if(!old){
    await card('min').click()
    await card('yuri').click()
    await card('jun').click()
    assert.equal(await figure('jun').getAttribute('aria-pressed'),'true')
  }
  await page.keyboard.press('Escape')
  assert.equal(await text.inputValue(),'조금 설레는 하루')
  await begin()
  await card('yuri').click()
  await get('.friend-close').click()
  assert.equal(calls.length,0)
  for(const id of ['default',...ids]){
    if(id!=='default'){
      await begin()
      await card(id).click()
      await save.click()
      await dialog.waitFor({state:'hidden'})
      await get('.chat-avatar[data-friend="'+id+'"]').waitFor()
      assert.equal(calls.length,ids.indexOf(id)+1)
    }
    for(const [width,height] of [sizes[0],sizes[3]]){
      await page.setViewportSize({width,height})
      for(const lang of ['ko','en']){
        await wait(240)
        await capture('mood-'+width+'-'+id+'-'+lang)
        await get('.proof-language').click()
      }
    }
  }
  assert.equal(await text.inputValue(),'조금 설레는 하루')
  await begin()
  for(const [width,height] of (old?sizes.slice(0,6):sizes)){
    await page.setViewportSize({width,height})
    for(const id of ids){
      if(await figure(id).getAttribute('data-seat')!=='0'){
        if(id==='min'||id==='jun')await card(id).click()
        else await figure(id).evaluate(el=>el.querySelector('.figure-name').scrollIntoView({block:'nearest'})).then(()=>figure(id).locator('.figure-name').click())
      }
      if(!old&&id==='mia'&&[1366,390].includes(width)){
        await wait(100)
        await capture('transition-'+width)
      }
      await wait(450)
      assert.equal(await figure(id).getAttribute('aria-pressed'),'true')
      assert.equal(await card(id).locator('input').isChecked(),true)
      await page.mouse.move(1,1)
      await dialog.evaluate(d=>d.scrollTop=0)
      const state=await capture('pick-'+width+'x'+height+'-'+id)
      if(!old){
        const plaza=state.boxes.find(b=>b[2]===state.boxes[2][2])
        for(const actor of state.people.filter(a=>a.seat!=='0')){
          const [x,y,w,h]=actor.name
          assert.ok(x>=plaza[0]&&x+w<=plaza[0]+plaza[2]&&y+h<=plaza[1]+plaza[3],JSON.stringify({width,height,actor,plaza}))
        }
      }
      if(!old&&[1366,390].includes(width)&&id==='mia'){
        for(const key of ['friend-ground','day-sky']){
          await get('.'+key).evaluate(e=>e.style.visibility='hidden')
          const test=await capture('off-'+key+'-'+width)
          assert.deepEqual(test.people,state.people)
          await get('.'+key).evaluate(e=>e.style.visibility='')
        }
      }
      if(old&&id==='mia')break
    }
  }
  await get('.friend-preview button').click()
  await get('.friend-buttons .secondary').click()
  assert.equal(calls.length,4)
  await page.setViewportSize({width:390,height:844})
  await page.emulateMedia({reducedMotion:'reduce'})
  await get('.proof-language').click()
  await begin()
  await card('yuri').click()
  await capture('english')
  assert.equal(await figure('yuri').evaluate(e=>getComputedStyle(e).transitionDuration),'0s')
  await page.keyboard.press('Escape')
  await get('.proof-language').click()
  await begin()
  await card('yuri').click()
  await page.route('**/api/me/avatar',r=>r.fulfill({status:503,json:{}}),{times:1})
  await save.click()
  await dialog.locator('[role=alert]').waitFor()
  await capture('retry')
  await save.click()
  await dialog.waitFor({state:'hidden'})
  assert.equal(calls.length,6)
  assert.equal(await text.inputValue(),'조금 설레는 하루')
  await page.reload()
  await get('.chat-avatar[data-friend=yuri]').waitFor()
  if(!old){
    await page.route('**/*Seoul-day*',r=>r.abort())
    await begin()
    await card('min').click()
    await capture('image-unavailable')
    assert.ok([...assets].some(a=>a.includes('Seoul-day')))
    await page.keyboard.press('Escape')
    await page.unroute('**/*Seoul-day*')
    await page.reload()
    await get('.chat-avatar[data-friend=yuri]').waitFor()
    let releaseDay
    const gate=new Promise(resolve=>{releaseDay=resolve})
    await page.route('**/*Seoul-day*',async r=>{await Promise.all([gate,wait(1200)]);await r.continue()})
    try{
      await begin()
      if(process.argv.includes('--roof-check')){
        assert.equal(await get('.day-sky img').evaluate(img=>img.complete),false)
        await card('min').click()
        assert.equal(await figure('min').getAttribute('aria-pressed'),'true')
        await wait(450)
      }
      await capture('slow-sky',true)
    }finally{releaseDay()}
    if(process.argv.includes('--roof-check'))await get('.day-sky img').evaluate(img=>img.decode())
    await page.unroute('**/*Seoul-day*')
    await get('.friend-close').click()
    // 낮만 연 동안의 요청은 기존처럼 0건이다. 명시적인 밤 선택부터는 아래에서 별도 집계한다.
    assert.deepEqual([...assets].filter(a=>/night|야경/i.test(a)),[])
  }
  await page.goto(origin+'/#home')
  await logout(page)
  await login(page,origin)
  await page.goto(origin+'/#me')
  await get('.friend-setting[data-friend=yuri]').waitFor()
  await capture('restored')
  if(!old){
    await get('.friend-setting > button').click()
    await get('.friend-preview button').tap()
    await save.tap()
    await get('.friend-setting[data-friend=default]').waitFor()
    assert.equal(calls.length,7)
    await page.reload()
    await get('.friend-setting[data-friend=default] button:enabled').waitFor()
    await capture('reset')
  }
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.goto(origin+'/#home')
  if(process.argv.includes('--roof-check')){
    await roofChecks(page,{origin,run,login,logout})
  }
}

// [추가 개념] Chromium의 가비지 수집 뒤 관찰자와 전역 핸들러 개수를 비교한다.
// 실제 앱 생성자나 이벤트 처리기를 바꾸지 않고 검사 후 참조도 즉시 해제한다.
async function closedCounts(cdp){
  const counts={}
  await cdp.send('HeapProfiler.collectGarbage')
  const objectGroup='roof-probes'
  try{
    for(const expression of ['window','document','ResizeObserver.prototype','MutationObserver.prototype','IntersectionObserver.prototype']){
      const {result}=await cdp.send('Runtime.evaluate',{expression,objectGroup})
      if(!expression.endsWith('.prototype')){
        counts[expression]=(await cdp.send('DOMDebugger.getEventListeners',{objectId:result.objectId})).listeners.length
        continue
      }
      const {objects}=await cdp.send('Runtime.queryObjects',{prototypeObjectId:result.objectId,objectGroup})
      const size=await cdp.send('Runtime.callFunctionOn',{objectId:objects.objectId,functionDeclaration:'function(){return this.length}'})
      counts[expression.split('.')[0]]=size.result.value
    }
  }finally{
    await cdp.send('Runtime.releaseObjectGroup',{objectGroup})
  }
  return counts
}

// 014의 격리 DB에만 합성 계정을 하나 더 만든다. 계정 값은 결과에 기록하지 않는다.
async function anotherMember(page,origin){
  await page.goto(origin+'/#register')
  const form=page.locator('form')
  const password='Roof-review-'+Date.now()
  await form.getByLabel('닉네임',{exact:true}).fill('다른여행자')
  await form.getByLabel('이메일',{exact:true}).fill('roof-'+Date.now()+'@example.com')
  await form.getByLabel('비밀번호',{exact:true}).fill(password)
  await form.getByLabel('비밀번호 확인',{exact:true}).fill(password)
  await form.locator('#member-gender').selectOption('other')
  for(const [key,value] of Object.entries({age:'33',country:'KR',region:'서울'})){
    await form.locator('#member-'+key).fill(value)
  }
  await form.getByRole('button',{name:'회원가입',exact:true}).click()
  await page.getByRole('progressbar').waitFor()
  await page.goto(origin+'/#me')
  await page.locator('.friend-setting[data-friend=default] > button:enabled').waitFor()
}

// [PnJ 적용] 212의 현재 친구·미리보기·기분 초안과 292의 일회성 모드는 서로 독립이다.
// 014의 종전 낮 회귀를 모두 끝낸 뒤 새 구간의 이미지 요청 및 설정 쓰기만 센다.
async function roofChecks(page,{origin,run,login,logout}){
  const cdp=await page.context().newCDPSession(page)
  const get=s=>page.locator(s), scene=get('.friend-scene')
  const chat=get('.friend-opener'), me=get('.friend-setting > button'), text=get('.chat-compose textarea')
  const day=get('.roof-switch button[data-mode=day]'), night=get('.roof-switch button[data-mode=night]')
  const save=get('.friend-buttons .primary'), restore=get('.friend-preview button')
  const card=id=>get('.friend-choice:has(input[value="'+id+'"])')
  const figure=id=>get('.friend-figure[data-id="'+id+'"]')
  const isNight=url=>url.pathname.includes('Seoul-night')
  const requests=[],writes=[],steps=[],dayImages=[]
  let stage='home'
  const onRequest=r=>{
    const url=new URL(r.url())
    if(isNight(url))requests.push({stage,path:url.pathname,type:r.resourceType()})
    if(r.resourceType()==='image' && url.pathname.includes('Seoul-day')){
      dayImages.push({stage,path:url.pathname,art:url.pathname.includes('Seoul-day-rooftop')?'morning':'legacy'})
    }
    if(url.pathname.startsWith('/api/me')&&r.method()!=='GET'){
      const payload=r.postDataJSON()
      writes.push({stage,method:r.method(),path:url.pathname,fields:Object.keys(payload),avatar:payload.avatar_id})
    }
  }
  page.on('request',onRequest)
  const shot=name=>page.screenshot({path:path.join(run,'roof-'+name+'.png')})
  const preview=async id=>{
    await get('.friend-scene[data-preview="'+id+'"]').waitFor()
    const pressed=await get('.friend-figure[aria-pressed=true]').evaluateAll(els=>els.map(e=>e.dataset.id))
    assert.deepEqual(pressed,id==='default'?[]:[id])
    assert.deepEqual(await get('.friend-choice input:checked').evaluateAll(els=>els.map(e=>e.value)),pressed)
    if(id!=='default')assert.equal(await figure(id).getAttribute('data-seat'),'0')
  }
  const mode=async value=>{
    await get('.friend-scene[data-roof="'+value+'"]').waitFor()
    assert.equal(await day.getAttribute('aria-pressed'),String(value==='day'))
    assert.equal(await night.getAttribute('aria-pressed'),String(value==='night'))
  }
  const open=async (trigger=chat,id='yuri')=>{
    assert.equal(await get('.roof-switch').count(),0)
    await trigger.click()
    await mode('day')
    await page.waitForFunction(()=>document.querySelectorAll('.friend-figure[data-asset=ready]').length===4)
    await preview(id)
  }
  const focused=el=>el.evaluate(e=>e===document.activeElement)
  const close=async (how='escape',trigger=chat)=>{
    if(how==='escape')await page.keyboard.press('Escape')
    else await get(how==='cancel'?'.friend-buttons .secondary':'.friend-close').click()
    await scene.waitFor({state:'detached'})
    assert.ok(await focused(trigger),how+' 후 초점')
  }
  const draft='오늘은 천천히 걸을래요'
  const prepare=async ()=>{
    await page.reload()
    await get('.chat-avatar[data-friend=default] .friend-opener:enabled').waitFor()
    await text.fill(draft)
    await open()
  }
  const decoded=async()=>{
    await mode('night')
    const image=get('.night-sky img[src*="Seoul-night"]')
    const dimensions=await image.evaluate(img=>[img.naturalWidth,img.naturalHeight])
    assert.ok(dimensions.every(n=>n>0))
    return dimensions
  }
  const geometry=()=>scene.evaluate(el=>Array.from(el.querySelectorAll('.friend-body,.figure-name,.shoe-shadow,.friend-ground'),e=>{
    const r=e.getBoundingClientRect(),p=el.getBoundingClientRect()
    return [r.x-p.x,r.y-p.y,r.width,r.height]
  }))
  const storage=()=>page.evaluate(()=>JSON.stringify([localStorage,sessionStorage]))
  // [PnJ 적용] 로딩 중 프레임을 완성 화면으로 기록하지 않도록 글꼴과 실제 무대 전환을 기다린다.
  const settled=async()=>{
    await page.evaluate(()=>document.fonts.ready)
    await page.waitForFunction(()=>document.querySelector('.friend-scene')
      ?.getAnimations({subtree:true}).every(a=>a.playState==='finished'))
  }
  const dayArt=async value=>{
    await get('.friend-scene[data-day-art="'+value+'"]').waitFor()
    const image=get('.day-sky img')
    if(value==='plain'){
      assert.equal(await image.count(),0)
      assert.ok(await get('.roof-view').evaluate(el=>[el,el.parentElement,el.querySelector('.day-sky')].some(e=>
        e && (getComputedStyle(e).backgroundImage.includes('gradient') || getComputedStyle(e).backgroundColor!=='rgba(0, 0, 0, 0)'))))
      return null
    }
    const info=await image.evaluate(async img=>{
      await img.decode()
      return {size:[img.naturalWidth,img.naturalHeight],file:new URL(img.currentSrc).pathname,
        layerRatio:img.closest('.day-sky').getBoundingClientRect().height/img.closest('.roof-view').getBoundingClientRect().height}
    })
    const morning=value==='seoul-morning'
    assert.equal(info.file.includes('Seoul-day-rooftop'),morning)
    assert.deepEqual(info.size,morning?[1962,802]:[1825,862])
    assert.ok(morning?Math.abs(info.layerRatio-1)<.001:info.layerRatio>=1.47)
    return info
  }
  try{
    await cdp.send('Network.enable')
    await cdp.send('Network.clearBrowserCache')
    await page.setViewportSize({width:1366,height:768})
    await page.emulateMedia({colorScheme:'dark'})
    await page.reload()
    await get('a[href="#me"]').first().waitFor()
    assert.equal(await get('.roof-switch').count(),0)
    await page.goto(origin+'/#me')
    stage='my-page'
    await open(me)
    await dayArt('seoul-morning')
    assert.deepEqual(dayImages.filter(r=>r.stage===stage).map(r=>r.art),['morning'])
    await close('escape',me)
    stage='travel'
    await page.goto(origin+'/#travel')
    await prepare()
    const morning=await dayArt('seoul-morning')
    assert.deepEqual(dayImages.filter(r=>r.stage===stage).map(r=>r.art),['morning'])
    assert.equal(requests.length,0)
    steps.push({case:'RT-01',entries:['010','074'],initialNightRequests:requests.length,morning})

    stage='cold'
    const prior=await storage()
    const original=await page.evaluateHandle(()=>[...document.querySelectorAll('.friend-figure,.friend-body')])
    // 첫 전신이 자리 잡을 때의 400ms 이동이 끝난 뒤 같은 좌석끼리 잰다.
    await settled()
    const layout=await geometry()
    const response=page.waitForResponse(r=>isNight(new URL(r.url())))
    await night.click()
    const sky=await response
    assert.equal(sky.status(),200)
    const dimensions=await decoded()
    const duration=await get('.night-sky').evaluate(e=>getComputedStyle(e).transitionDuration)
    assert.ok(duration.split(',').some(s=>parseFloat(s)>=.3&&parseFloat(s)<=.4),duration)
    await wait(450)
    await shot('first-night')
    for(const button of [day,night,day,night]){
      await button.click()
      await mode(button===day?'day':'night')
      await wait(450)
      assert.ok(await focused(button))
      await preview('yuri')
      assert.deepEqual(await geometry(),layout)
      assert.ok(await original.evaluate(nodes=>nodes.length===8&&nodes.every(n=>n.isConnected)))
      assert.ok(await save.isEnabled())
      assert.equal(await text.inputValue(),draft)
    }
    await original.dispose()
    assert.equal(requests.length,1)
    assert.equal(requests[0].type,'image')
    assert.equal(dayImages.filter(r=>r.stage==='cold').length,0)
    steps.push({case:'RT-04,14',status:sky.status(),dimensions,duration,cycles:2,requests:requests.length,bytes:(await sky.body()).length})

    stage='pick'
    // 이름표 외에는 실제 얼굴과 몸 위치로 포인터를 보내 장식이 눌림을 가로채는지도 검사한다.
    for(const [id,part] of [['min','face'],['mia','body'],['jun','name'],['yuri','card']]){
      if(part==='card')await card(id).click()
      else if(part==='name')await figure(id).locator('.figure-name').click()
      else{
        const box=await figure(id).boundingBox()
        await page.mouse.click(box.x+box.width/2,box.y+box.height*(part==='face' ? .1 : .47))
      }
      await preview(id)
      await mode('night')
      await wait(450)
    }
    await restore.click()
    await preview('default')
    await mode('night')
    assert.ok(await save.isDisabled())
    await day.click()
    await mode('day')
    assert.ok(await save.isDisabled())
    await night.click()
    await mode('night')
    await card('min').click()
    await preview('min')
    await mode('night')
    await day.click()
    await card('mia').click()
    await night.click()
    await wait(450)
    await preview('mia')
    await mode('night')
    const planes=await scene.evaluate(el=>Array.from(el.querySelectorAll('.shoe-plane'),e=>[e.parentElement.dataset.seat,getComputedStyle(e).opacity,e.childElementCount]))
    assert.equal(planes.length,4)
    for(const [seat,opacity,pairs] of planes){
      assert.equal(opacity,seat==='0'?'0':'1')
      assert.equal(pairs,2)
    }
    assert.ok(await storage()===prior,'모드·미리보기 중 저장소 변경')
    steps.push({case:'RT-07,08,09',clicked:['face','body','name','card','day','night','default'],planes})
    for(const method of ['cancel','x','escape']){
      await close(method)
      assert.equal(await text.inputValue(),draft)
      await open()
      await card('jun').click()
      await night.click()
      await decoded()
    }
    await close()
    assert.equal(writes.length,0)
    steps.push({case:'RT-10',methods:['cancel','x','escape'],writes:writes.length})

    // [추가 개념] 이미지 요청의 응답과 decode 완료를 각각 보류한다.
    // 대기 시간이 짧거나 긴 기기 모두에서 마지막 선택 뒤에야 이전 신호를 보낸다.
    stage='slow'
    await prepare()
    await card('jun').click()
    let release
    const barrier=new Promise(resolve=>{release=resolve})
    await page.route(isNight,async route=>{await barrier;await route.continue()},{times:1})
    const start=requests.length
    const pending=page.waitForRequest(r=>isNight(new URL(r.url())))
    try{
      await night.click()
      await pending
      await night.click()
      assert.equal(await night.getAttribute('aria-busy'),'true')
      await mode('day')
      await day.click()
      assert.equal(await night.getAttribute('aria-busy'),'false')
      await shot('pending-day')
    }finally{release()}
    await get('.night-sky img').evaluate(img=>img.decode())
    await wait(450)
    await mode('day')
    await preview('jun')
    await night.click()
    await decoded()
    assert.equal(requests.length-start,1)
    await close()
    await prepare()
    await get('.night-sky img').evaluate(img=>{
      const decode=img.decode.bind(img)
      img.decode=async()=>{
        await decode()
        await new Promise(done=>{window.releaseNight=done})
      }
    })
    await night.click()
    await page.waitForFunction(()=>!!window.releaseNight)
    await mode('day')
    await close('x')
    await open()
    await card('min').click()
    await page.evaluate(()=>{window.releaseNight();delete window.releaseNight})
    await wait(450)
    await mode('day')
    await preview('min')
    assert.equal(await text.inputValue(),draft)
    await close()
    steps.push({case:'RT-12',network:'night ×2 → day → response → day',decode:'close → reopen → resolve → day'})

    stage='retry'
    await prepare()
    await card('mia').click()
    await page.route(isNight,r=>r.fulfill({status:503,body:''}),{times:1})
    const statuses=[]
    for(const expected of [503,200]){
      const received=page.waitForResponse(r=>isNight(new URL(r.url())))
      await night.click()
      const status=(await received).status()
      assert.equal(status,expected)
      statuses.push(status)
      if(status===503){
        await get('.roof-status[role=status]').filter({hasText:/다시/}).waitFor()
        await mode('day')
      }else{
        await decoded()
        assert.equal(await get('.roof-status').textContent(),'')
      }
      await preview('mia')
      await wait(450)
      await shot(status===503?'load-failed':'recovered')
    }
    await close()
    steps.push({case:'RT-13',statuses,preview:'mia'})

    // [추가 개념] 실제 브라우저에서 파일 조회 실패와 200 응답의 손상된 WebP를 구분한다.
    // 첫 그림 실패 후 구 원경 한 장만 요청하고, 둘 다 실패해도 조작·야경·초안을 보존한다.
    for(const [name,art] of [['morning-503','legacy'],['morning-broken','legacy'],['both-unavailable','plain']]){
      stage=name
      const start=requests.length
      const match=url=>url.pathname.includes('Seoul-day') && !url.searchParams.has('import')
      await page.route(match,route=>{
        if(route.request().resourceType()!=='image')return route.fallback()
        if(name==='both-unavailable')return route.abort()
        if(!route.request().url().includes('Seoul-day-rooftop'))return route.continue()
        if(name==='morning-503')return route.fulfill({status:503,body:''})
        return route.fulfill({status:200,contentType:'image/webp',body:'broken'})
      })
      try{
        await prepare()
        const fallback=await dayArt(art)
        await card('min').click()
        await preview('min')
        await settled()
        await mode('day')
        await shot(name)
        assert.equal(requests.length,start)
        await night.click()
        await decoded()
        await settled()
        await shot(name+'-night')
        await day.click()
        await settled()
        await mode('day')
        await dayArt(art)
        await preview('min')
        assert.equal(requests.length-start,1)
        const sequence=dayImages.filter(r=>r.stage===stage).map(r=>r.art)
        assert.deepEqual(sequence,['morning','legacy'])
        await close()
        assert.equal(await text.inputValue(),draft)
        assert.equal(writes.length,0)
        steps.push({case:name,sequence,art,fallback,nightRequests:requests.length-start,writes:writes.length})
      }finally{await page.unroute(match)}
    }
    // 한 창에서 빠르게 왕복한 뒤 밤 전환 중 Esc로 닫아도 새 창은 다시 맑은 낮이어야 한다.
    stage='morning-rapid'
    await prepare()
    await dayArt('seoul-morning')
    const initial=requests.length
    await night.click()
    await decoded()
    for(const button of [day,night,day,night])await button.click()
    await mode('night')
    await settled()
    await day.click()
    await settled()
    await night.click()
    const mid=await page.waitForFunction(()=>{
      const opacity=Number(getComputedStyle(document.querySelector('.night-sky')).opacity)
      return opacity>0 && opacity<1 && opacity
    })
    await close()
    assert.equal(requests.length-initial,1)
    await open()
    await dayArt('seoul-morning')
    await settled()
    await mode('day')
    assert.equal(await get('.night-sky').evaluate(e=>getComputedStyle(e).opacity),'0')
    assert.equal(requests.length-initial,1)
    assert.equal(await text.inputValue(),draft)
    await shot('morning-reopen')
    await close()
    steps.push({case:stage,nightRequests:requests.length-initial,closingOpacity:await mid.jsonValue(),reopen:'day'})
    await mid.dispose()

    stage='keyboard'
    await page.setViewportSize({width:390,height:844})
    await page.emulateMedia({reducedMotion:'reduce'})
    for(const [dayLabel,nightLabel] of [['서울의 낮','서울의 밤'],['Seoul by day','Seoul at night']]){
      await open()
      await page.mouse.move(1,1)
      const sizes=[]
      // 680px 미디어 경계 전후에는 버튼의 가로폭이 다른 두 언어를 별도로 측정한다.
      // 294와 같은 좌표계를 기록해, 실제 cover 잘림과 안테나·전환 버튼 사이 간격을 검산한다.
      const lang=await get('.friend-dialog').getAttribute('lang')
      const clearance=[]
      await dayArt('seoul-morning')
      for(const [width,height] of [[920,681],[920,680],[844,390],[920,390]]){
        await page.setViewportSize({width,height})
        await settled()
        const name='morning-'+lang+'-'+width+'x'+height
        await shot(name)
        clearance.push(await scene.evaluate((s,name)=>{
          const img=s.querySelector('.day-sky img'),style=getComputedStyle(img)
          const box=node=>{const b=node.getBoundingClientRect();return [b.x,b.y,b.width,b.height]}
          return {name,art:s.dataset.dayArt,dayPhoto:box(img),dayLayer:box(img.parentElement),
            daySize:[img.naturalWidth,img.naturalHeight],dayFit:style.objectFit,dayPosition:style.objectPosition,
            switchBox:box(s.querySelector('.roof-switch')),deck:box(s.querySelector('.friend-ground'))}
        },name))
      }
      steps.push({case:'morning-clearance',lang,clearance})
      await page.setViewportSize({width:390,height:844})
      await settled()
      for(const [button,label] of [[day,dayLabel],[night,nightLabel]]){
        assert.equal(await button.getAttribute('type'),'button')
        assert.equal(await button.getAttribute('aria-label'),label)
        const {width,height}=await button.boundingBox()
        assert.ok(width>=44&&height>=44)
        sizes.push([width,height])
      }
      await day.focus()
      await page.keyboard.press('Tab')
      assert.ok(await focused(night))
      await page.keyboard.press('Space')
      await decoded()
      assert.ok(await focused(night))
      assert.ok(await night.evaluate(e=>e.matches(':focus-visible')&&getComputedStyle(e).outlineStyle!=='none'))
      assert.equal(await get('.night-sky').evaluate(e=>getComputedStyle(e).transitionDuration),'0s')
      assert.equal(await get('.night-sky').evaluate(e=>getComputedStyle(e).opacity),'1')
      await shot('focus-'+await get('.friend-dialog').getAttribute('lang'))
      await page.keyboard.press('Shift+Tab')
      assert.ok(await focused(day))
      await page.keyboard.press('Enter')
      await mode('day')
      await close()
      steps.push({case:'RT-16',labels:[dayLabel,nightLabel],sizes,keys:['Tab','Space','Shift+Tab','Enter','Escape']})
      await get('.proof-language').click()
    }

    stage='rotation'
    await page.emulateMedia({reducedMotion:'no-preference'})
    const counts=[]
    for(let i=0;i<5;i++){
      await open()
      await night.tap()
      await decoded()
      for(const [width,height] of [[320,700],[844,390],[390,844]]){
        await page.setViewportSize({width,height})
        await mode('night')
        assert.ok(await scene.evaluate(el=>el.closest('dialog').scrollWidth<=el.closest('dialog').clientWidth+1))
      }
      await card('jun').tap()
      await preview('jun')
      assert.equal(await scene.evaluate(el=>el.getAnimations({subtree:true}).filter(a=>a.effect.getTiming().iterations===Infinity).length),0)
      if(i===0){
        await wait(500)
        assert.equal(await scene.evaluate(el=>el.getAnimations({subtree:true}).length),0)
      }
      await day.tap()
      await mode('day')
      await close()
      if([0,2,4].includes(i))counts.push(await closedCounts(cdp))
    }
    steps.push({case:'RT-15',opens:5,resizes:15,counts})
    for(const sample of counts.slice(1))assert.deepEqual(sample,counts[0])

    stage='no-canvas'
    await page.emulateMedia({reducedMotion:'reduce'})
    // 현재 문서의 전신 픽셀 검사만 제한하고 다시 읽을 때는 브라우저 원래 구현으로 돌아간다.
    await page.evaluate(()=>{
      const original=HTMLCanvasElement.prototype.getContext
      window.blocked2D=0
      HTMLCanvasElement.prototype.getContext=function(type,...args){
        if(type==='2d'){window.blocked2D++;return null}
        return original.call(this,type,...args)
      }
    })
    await open()
    await night.tap()
    await decoded()
    await card('min').tap()
    await preview('min')
    await mode('night')
    const blocked=await page.evaluate(()=>window.blocked2D)
    assert.ok(blocked>=4)
    assert.ok(await get('.roof-city').isVisible())
    assert.ok(await get('.friend-ground').evaluate(el=>getComputedStyle(el).backgroundImage!=='none'))
    assert.ok(await scene.evaluate(el=>[...el.querySelectorAll('.roof-view,.friend-ground,.shoe-plane')].every(
      e=>getComputedStyle(e).pointerEvents==='none'&&e.getAttribute('aria-hidden')==='true')))
    await shot('no-canvas')
    await close()
    assert.equal(writes.length,0)
    steps.push({case:'RT-18',blocked2D:blocked,preview:'min',writes:writes.length})

    stage='save'
    await prepare()
    const storageBefore=await storage()
    await card('mia').click()
    await night.click()
    await decoded()
    await page.route('**/api/me/avatar',async route=>{await wait(350);await route.continue()},{times:1})
    await save.scrollIntoViewIfNeeded()
    const box=await save.boundingBox()
    const saved=page.waitForResponse(r=>r.url().endsWith('/api/me/avatar')&&r.request().method()==='PATCH')
    await page.mouse.dblclick(box.x+box.width/2,box.y+box.height/2,{delay:20})
    assert.equal((await saved).status(),200)
    await get('.chat-avatar[data-friend=mia]').waitFor()
    await scene.waitFor({state:'detached'})
    assert.equal(await text.inputValue(),draft)
    assert.ok(await storage()===storageBefore,'친구 확정 중 브라우저 저장소 변경')
    assert.deepEqual(writes,[{stage,method:'PATCH',path:'/api/me/avatar',fields:['avatar_id'],avatar:'mia'}])
    await page.goto(origin+'/#home')
    await logout(page)
    stage='account'
    const beforeAccount=requests.length
    await anotherMember(page,origin)
    await open(me)
    await close('escape',me)
    await page.goto(origin+'/#home')
    await logout(page)
    await login(page,origin)
    await page.goto(origin+'/#me')
    await get('.friend-setting[data-friend=mia] > button:enabled').waitFor()
    await open(me,'mia')
    assert.ok(await save.isDisabled())
    assert.equal(requests.length,beforeAccount)
    await night.tap()
    await decoded()
    assert.ok(await save.isDisabled())
    await card('jun').tap()
    await close('cancel',me)
    await open(me,'mia')
    await close('x',me)
    assert.equal(writes.length,1)
    await page.goto(origin+'/#home')
    steps.push({case:'RT-11',clicks:2,writes:writes.length,accounts:['mia','default','mia'],modeOnReopen:'day'})
    stage='complete'
  }finally{
    page.off('request',onRequest)
    await cdp.detach()
    await writeFile(path.join(run,'roof-check.json'),JSON.stringify({stage,steps,writes,requests,dayImages},null,2))
    await page.emulateMedia({reducedMotion:'no-preference',colorScheme:'light'})
  }
}

// [PnJ 적용] 같은 제안에 초안이 있을 때 양방향 진입과 해상도 경계를 연속 통과한다.
export async function sweepEditor(tools,geometry){
  const {page,input,close,shot,run}=tools
  const intro=page.locator('.companion-launch button')
  const nav=page.locator('.trip-amend')
  const draft=await input.inputValue(), rows=[]
  const checkDraft=async()=>{
    assert.equal(await input.inputValue(),draft)
    assert.equal(await page.locator('.edit-save').count(),1)
    assert.ok(await input.evaluate(e=>document.activeElement===e))
  }
  await close()
  await nav.click()
  await input.waitFor()
  // 터치 환경에서는 키보드를 의도하지 않게 열지 않는다. 실제로 입력란을 누른 뒤 회전한다.
  await input.tap()
  await checkDraft()
  await close()
  await intro.click()
  await input.waitFor()
  const summary=page.locator('.edit-metrics summary').first()
  await summary.focus()
  await page.keyboard.press('Enter')
  await page.locator('.edit-metrics[open] .mode-map').first().waitFor()
  await shot('expanded-row')
  await summary.click()
  await input.focus()
  const log=page.locator('.edit-thread')
  await log.evaluate(el=>{
    el.dispatchEvent(new WheelEvent('wheel',{bubbles:true}))
    el.scrollTop=0
    el.dispatchEvent(new Event('scroll'))
  })
  const first=await log.locator('.edit-user').first().textContent()
  for(const [width,height] of [[799,640],[800,640],[801,640],[800,640],[390,844],[844,390],[390,844],[320,415],[683,384],[975,696],[360,740],[320,700],[1920,1080],[1366,768]]){
    await page.setViewportSize({width,height})
    await wait(180)
    await checkDraft()
    const m=await geometry(page)
    const state=await page.evaluate(()=>{
      const el=document.querySelector('.edit-thread')
      const r=document.querySelector('.edit-user').getBoundingClientRect()
      const rect=s=>{const b=document.querySelector(s).getBoundingClientRect();return [b.width,b.height].map(Math.round)}
      return {start:r.y<el.getBoundingClientRect().bottom&&r.bottom>el.getBoundingClientRect().y,
        imageBox:rect('.talk-portrait img:not([hidden])'),offset:el.scrollTop,
        save:rect('.edit-save'),cancel:rect('.edit-cancel'),alt:rect('.edit-choice')}
    })
    assert.equal(await log.locator('.edit-user').first().textContent(),first)
    rows.push({...m,...state})
    await writeFile(path.join(run,'boundary.json'),JSON.stringify(rows,null,2))
    await shot('reading-'+rows.length)
    if(width===320&&height===415){
      for(const key of ['.edit-save','.edit-cancel','.edit-choice']){
        await page.locator(key).first().click({trial:true})
        await shot('key-'+key.slice(1))
      }
      await log.evaluate(el=>el.scrollTop=0)
    }
  }
  assert.ok(rows.slice(0,4).every(r=>r.start))
}

export async function checkDialogue(tools,clear){
  const {page,input,shot,say}=tools
  const choice=page.locator('.edit-choice').filter({hasText:'다른 제안'}).first()
  await clear()
  await say('고깃집 하나 더 넣어 줘')
  await say('다른 제안',choice)
  await shot('alternative')
  await page.locator('.edit-cancel').click()
  await clear()
  // 별도 문맥으로 실제 화면에 넣는 공개 회귀 사례다. 회원 대화나 DB의 원문을 읽지 않는다.
  for(const [group,turns] of Object.entries({
    F08:['첫날 저녁 식사 전에 카페 한 곳 넣어 줘','그날 식사 끝나고로 옮길까 해','제안만 볼게. 저장은 하지 마'],
    F09:['둘째 날 식사 장소를 확인하고 싶어','거기 말고 다음 날 점심은?','마지막 날 식당은 꼭 지켜 줘'],
    F17:['마지막 날에 쇼핑할 만한 곳 좀 더 넣고 싶어','상점은 비가 와도 실내에서 볼 수 있어야 해','계단 오르기는 힘들어'],
    F19:['사진전 구경하고 싶어','아니 사진보다 조각이 좋아','2일차에 1시간만 있으면 돼'],
    F20:['잠깐 웃는 모습 볼래','우리 둘째 날엔 어디부터 가는지 알려 줘','아직 다녀오진 않았어']
  })){
    for(const [i,t] of turns.entries()){
      if(group==='F20'&&i===0){
        await input.fill(t)
        await input.press('Enter')
        await page.locator('.talk-portrait[data-face=bright]').waitFor()
      } else await say(t)
      await shot(group+(i+1))
    }
    if(group==='F08')assert.equal(await page.locator('.edit-save').count(),1)
    if(['F09','F20'].includes(group))assert.equal(await page.locator('.edit-save').count(),0)
    await clear()
  }
}

// [추가 개념] 1366×768에서 200%에 해당하는 683×384 CSS px와 2배 렌더링.
// 같은 격리 회원 세션만 메모리로 전달한다. 사용자의 실제 브라우저 배율은 바꾸지 않는다.
export async function zoomCheck(page,{origin,run}){
  const context=await page.context().browser().newContext({
    storageState:await page.context().storageState(),viewport:{width:683,height:384},deviceScaleFactor:2,
  })
  try{
    const p=await context.newPage()
    await p.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort())
    await auditControls(p,run)
    await p.goto(origin+'/#travel')
    const opener=p.locator('.friend-opener:enabled')
    const rows=[]
    async function sample(key,loc){
      await loc.scrollIntoViewIfNeeded()
      await wait(150)
      const row=await loc.evaluate(e=>{
        const s=getComputedStyle(e),r=e.getBoundingClientRect(),d=document.querySelector('dialog[open]')
        return {size:[innerWidth,innerHeight,devicePixelRatio],w:r.width,h:r.height,
          overflow:Math.max(document.documentElement.scrollWidth-innerWidth,d?d.scrollWidth-d.clientWidth:0),
          focus:s.outlineColor,outline:s.outlineWidth,top:r.y,bottom:r.bottom}
      })
      assert.ok(!row.overflow && row.bottom<=385 && row.top>=-1,JSON.stringify(row))
      rows.push({key,...row})
      await p.screenshot({path:path.join(run,'zoom-'+key+'.png')})
    }
    await opener.focus()
    await p.keyboard.press('Enter')
    await p.locator('.friend-figure[data-asset=ready]').nth(3).waitFor({timeout:7000})
    await p.keyboard.press('ArrowDown')
    await wait(500)
    await sample('list',p.locator('.friend-choice:has(input:checked)'))
    await p.keyboard.press('Escape')
    assert.ok(await opener.evaluate(e=>e===document.activeElement))
    await p.locator('.proof-language').click()
    await opener.click()
    await p.locator('.friend-buttons .secondary').focus()
    await p.keyboard.press('Tab')
    await sample('confirm',p.locator('.friend-buttons .primary'))
    await p.keyboard.press('Shift+Tab')
    await sample('cancel',p.locator('.friend-buttons .secondary'))
    await p.keyboard.press('Enter')
    await p.locator('.chat-compose textarea').fill('A calm evening, please.')
    await sample('send',p.locator('.chat-compose .primary'))
    await writeFile(path.join(run,'zoom.json'),JSON.stringify(rows,null,2))
  }finally{await context.close()}
}
