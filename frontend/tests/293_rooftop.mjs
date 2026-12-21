// 역할: 014가 띄운 격리된 실제 앱에서 기준 12크기와 경계·영문을 두 모드로 비교한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 목록 순회와 집합을 관측값과 요청 대조에 적용.
// [추가 개념] Playwright의 화면 좌표와 CSS 전환 완료 신호를 사용한다. 회원 DB 경로는 014가 관리한다.
import assert from 'node:assert/strict'
import { Buffer } from 'node:buffer'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'

const sizes = [
  [1366,768],[1920,1080],[975,696],[390,844],[360,740],[320,700],
  [320,415],[683,384],[844,390],[799,640],[800,640],[801,640],
  [920,640],[921,640],[320,415],[390,844],[920,390],[921,390],[683,384],
]
const ids = ['yuri','min','mia','jun']

// [PnJ 적용] 212에서 앞사람과 선택한 자리만 서로 바뀐다. 매번 실제 명단을 한 번
// 누르는 방식으로 가능한 모든 좌석 순서를 한 번씩 방문할 수 있는 순서를 구한다.
function seatWalk(start) {
  const seen=new Set(), order=[]
  const total=start.reduce((n,_,i)=>n*(i+1),1)
  function visit(slots) {
    const key=slots.join('-')
    if(seen.has(key))return false
    seen.add(key)
    order.push(slots)
    if(order.length===total)return true
    for(let i=1;i<slots.length;i++){
      const next=slots.slice()
      next[0]=slots[i]
      next[i]=slots[0]
      if(visit(next))return true
    }
    order.pop()
    seen.delete(key)
    return false
  }
  assert.ok(visit(start))
  return order
}

function geometry() {
  const scene=document.querySelector('.friend-scene'), dialog=scene.closest('dialog')
  const box=(e,digits=1)=>{
    const r=e.getBoundingClientRect()
    return [r.x,r.y,r.width,r.height].map(n=>+n.toFixed(digits))
  }
  const people=[...scene.querySelectorAll('.friend-figure')].map(el=>({
    id:el.dataset.id,seat:el.dataset.seat,body:box(el.querySelector('img')),name:box(el.querySelector('.figure-name')),
    feet:[...el.querySelectorAll('.shoe-shadow')].map(e=>box(e)),
    opacity:getComputedStyle(el.querySelector('.shoe-plane')).opacity,
  }))
  const buttons=[...scene.querySelectorAll('.roof-switch button')]
  const controls=buttons.map(b=>({name:b.textContent,box:box(b),active:b.getAttribute('aria-pressed')==='true'}))
  const shade=scene.querySelector('.night-sky')
  const day=scene.querySelector('.day-sky img')
  const daylight=day ? {dayPhoto:box(day,3), daySize:[day.naturalWidth,day.naturalHeight],
    dayFit:getComputedStyle(day).objectFit,dayPosition:getComputedStyle(day).objectPosition,
    art:scene.dataset.dayArt,dayLayer:box(day.parentElement,3)} : {}
  return {...daylight,scene:box(scene),deck:box(scene.querySelector('.friend-ground')),label:box(scene.querySelector('.scene-label')),
    preview:scene.dataset.preview,mode:scene.dataset.roof,lang:dialog.lang,dpr:devicePixelRatio,
    photo:box(shade.querySelector('img')),switchBox:box(scene.querySelector('.roof-switch')),
    skyOpacity:getComputedStyle(shade).opacity,ms:getComputedStyle(shade).transitionDuration,
    controls,people,overflow:Math.max(document.documentElement.scrollWidth-innerWidth,dialog.scrollWidth-dialog.clientWidth),
    canSave:!dialog.querySelector('.primary').disabled}
}

export async function rooftopGrid(page,{origin,run}) {
  const get=s=>page.locator(s), scene=get('.friend-scene'), first=get('.friend-opener')
  const rows=[], photos=[], changed=[]
  const seats=process.argv.includes('--roof-seats')
  const dimensions=seats ? [[1366,768],[390,844],[320,700]] : sizes
  if(seats)await page.emulateMedia({reducedMotion:'reduce'})
  // 느린 환경에서는 고정 시간이 지난 뒤에도 자리 이동이 진행 중이라 실제 종료 신호를 기다린다.
  const settled=async()=>page.waitForFunction(()=>{
    const el=document.querySelector('.friend-scene')
    return el && el.getAnimations({subtree:true}).every(a=>a.playState==='finished')
  },null,{timeout:5000})
  // page.screenshot은 독립 CDP 세션으로 바꾼 DPR을 1로 되돌릴 수 있다.
  // 측정한 화면 그대로 캡처하고 PNG 헤더까지 확인해 한 묶음의 배율을 고정한다.
  const take=async name=>{
    const png=path.join(run,name+'.png')
    const {w,h,d}=await page.evaluate(()=>({w:innerWidth,h:innerHeight,d:devicePixelRatio}))
    const {data}=await session.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false})
    const bytes=Buffer.from(data,'base64')
    assert.deepEqual([bytes.readUInt32BE(16),bytes.readUInt32BE(20)],[w*d,h*d],name)
    await writeFile(png,bytes)
  }
  const card=id=>get('.friend-choice').nth(ids.indexOf(id))
  const open=async()=>{
    await first.click()
    await page.waitForFunction(()=>document.querySelectorAll('.friend-figure[data-asset=ready]').length===4)
    assert.equal(await scene.getAttribute('data-roof'),'day')
  }
  page.on('request',r=>{
    if(r.url().includes('Seoul-night'))photos.push(new URL(r.url()).pathname)
    if(r.url().endsWith('/me/avatar')&&r.method()!=='GET')changed.push(r.method())
  })
  await page.goto(origin+'/#travel')
  const draft=get('.chat-compose textarea')
  await draft.fill('조금 설레는 하루')
  await open()
  // 290과 같은 저장 친구·앞뒤 자리 순서로 비교를 시작한다.
  await card('jun').click()
  await get('.friend-buttons .primary').click()
  await get('.chat-avatar[data-friend=jun]').waitFor()
  await open()
  assert.equal(photos.length,0)
  const session=await page.context().newCDPSession(page)
  for(const [i,[width,height]] of dimensions.entries()){
    const extra=seats||i>=12, en=i>=14
    await page.setViewportSize({width,height})
    if(i===14){
      await page.keyboard.press('Escape')
      await get('.proof-language').click()
      await page.emulateMedia({reducedMotion:'reduce'})
      await open()
    }
    if(i===18)await session.send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:2,mobile:false})
    await page.waitForFunction(([w,h])=>innerWidth===w&&innerHeight===h,[width,height])
    assert.equal(await page.evaluate(()=>devicePixelRatio),i===18?2:1)
    // 같은 글꼴과 전신·원경이 모두 준비된 뒤 전후 장면을 비교한다.
    await page.evaluate(async()=>{
      await document.fonts.ready
      const pictures=[...document.querySelectorAll('.friend-scene img[src]')]
      await Promise.all(pictures.map(img=>img.decode()))
    })
    const screen=width+'x'+height+(en?'-en':'')
    const order=seats ? seatWalk(await scene.locator('.friend-figure').evaluateAll(es=>
      es.sort((a,b)=>a.dataset.seat-b.dataset.seat).map(e=>e.dataset.id))) : ids.map(id=>[id])
    for(const slots of order){
      const id=slots[0]
      await card(id).click()
      if(!seats && !en && (width===1366||width===390) && id==='min'){
        await wait(130)
        await take(screen+'-swap')
      }
      await settled()
      const start=await scene.getAttribute('data-roof')
      const actors=await scene.locator('img.friend-body').elementHandles()
      let prev
      for(const mode of [start,start==='day'?'night':'day']){
        const name=screen+'-'+slots.join('-')+'-'+mode
        if(prev){
          const button=get('.roof-switch [data-mode='+mode+']')
          if(width<500)await button.tap()
          else await button.click()
          await get('.friend-scene[data-roof='+mode+']').waitFor()
          if(!seats && width===1366 && id==='yuri'){
            await wait(140)
            await take('fade')
          }
          await settled()
        }
        await page.mouse.move(1,1)
        // 아주 낮은 가로 창은 인물 크기를 유지하는 대신 대화상자 안에서 세로로 이동한다.
        const needsScroll=await scene.evaluate(el=>{
          const d=el.closest('dialog')
          d.scrollTop=0
          return el.getBoundingClientRect().bottom>d.getBoundingClientRect().bottom
        })
        if(needsScroll){
          await take(name+'-top')
          await scene.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}))
        }
        await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))))
        const s=await page.evaluate(geometry)
        assert.equal(s.dpr,i===18?2:1,name)
        if(process.env.PNJ_CHECK_APP==='seoul-rooftop-day' && !process.argv.includes('--day-before')){
          assert.equal(s.art,'seoul-morning')
          assert.deepEqual(s.daySize,[1962,802])
          assert.equal(s.dayFit,'cover')
        }
        const [x,y,w,h]=s.scene, label=s.label
        assert.equal(s.overflow,0,name)
        const {y:top,height:dh}=await get('.friend-dialog').boundingBox()
        assert.ok(s.switchBox[1]>=top,name+' 배경 버튼')
        for (const a of s.people)if(a.seat!=='0')assert.ok(a.name[1]+a.name[3]<=top+dh,name+' 이름표 도달')
        assert.equal(s.mode,mode)
        assert.equal(s.lang,en?'en':'ko')
        assert.equal(s.skyOpacity,mode==='day'?'0':'1')
        assert.equal(s.preview,id)
        assert.equal(s.people.find(a=>a.seat==='0').id,id)
        assert.deepEqual(s.controls.map(b=>b.active),[mode==='day',mode==='night'])
        assert.ok(s.controls.every(b=>Math.min(...b.box.slice(2))>=44 && b.box[0]+b.box[2]<=x+w),name)
        assert.ok(label[0]+label[2]<s.switchBox[0],name)
        assert.ok(Math.abs((s.deck[1]-y)/h-.66)<.01,name)
        if(en||seats)assert.equal(s.ms,'0s')
        if(seats)assert.deepEqual(s.people.slice().sort((a,b)=>a.seat-b.seat).map(a=>a.id),slots)
        for(const actor of s.people){
          assert.equal(actor.opacity,actor.seat==='0'?'0':'1')
          if(actor.seat==='0')continue
          const [nx,ny,nw,nh]=actor.name
          assert.ok(nx>=x&&nx+nw<=x+w&&ny+nh<=y+h,name+' '+JSON.stringify(actor))
          for(const [,sy,,sh]of actor.feet)assert.ok(sy+sh/2>s.deck[1],name)
        }
        if(prev){
          for(const k of ['scene','deck','label','people','canSave'])assert.deepEqual(s[k],prev[k],name)
          assert.equal(await draft.inputValue(),'조금 설레는 하루')
          for(const actor of actors)assert.ok(await actor.evaluate(el=>el.isConnected))
        }
        await take(name)
        rows.push({name,width,height,extra,needsScroll,...s})
        await writeFile(path.join(run,seats?'seats.json':'grid.json'),JSON.stringify({rows,photos,changed},null,1))
        if(!seats&&[1366,390].includes(width)&&id==='mia'&&!en){
          for (const key of ['roof-view','friend-ground']){
            const layer=get('.'+key)
            await layer.evaluate(e=>{e.style.visibility='hidden'})
            await take(name+'-off-'+key)
            assert.deepEqual((await page.evaluate(geometry)).people,s.people)
            await layer.evaluate(e=>{e.style.visibility=''})
          }
        }
        prev=s
      }
      for(const actor of actors)await actor.dispose()
    }
    if(i===11)assert.equal(photos.length,1)
  }
  if(seats){
    assert.equal(new Set(rows.map(r=>r.name)).size,dimensions.length*24*2)
    assert.equal(photos.length,1)
  }else assert.equal(rows.filter(r=>!r.extra).length,96)
  assert.deepEqual(changed,['PATCH'])
  await session.send('Emulation.clearDeviceMetricsOverride')
  await session.detach()
  await page.keyboard.press('Escape')
  if(!seats)await get('.proof-language').click()
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.setViewportSize({width:1366,height:768})
}
