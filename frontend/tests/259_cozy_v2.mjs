// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 목록. 폭별로 방문과 측정 영역을 고정한다.
// [PnJ 적용] 014의 격리 계정과 243의 실제 코스 → 선택 전과 상세의 기본 노출량을 같은 기준으로 측정한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import {writeFile} from 'node:fs/promises'

export async function capture(page,run,scope,options) {
  const detail=scope==='detail'
  const original=page.viewportSize()
  const rows=[]
  const routes=options.map(c=>c.days.map(d=>[d.date,...d.stops.map(s=>s.place.id)]))
  const root=page.locator(detail?'.trip-guide':'.chat-results')
  const first=root.locator(detail?'[data-stop-id] h3 .place-search':'.compare-stop .stop-name').first()
  await first.waitFor()
  for(const [width,height] of [[1366,768],[1920,1080],[390,844],[320,720],[1279,720],[1280,720]]){
    await page.setViewportSize({width,height})
    await page.evaluate(async()=>{scrollTo({top:0,behavior:'instant'});await document.fonts.ready})
    await page.waitForTimeout(230)
    const stats=await first.evaluate((el,detail)=>{
      const box=el.closest(detail?'.trip-guide':'.chat-results')
      const nav=document.querySelector('.trip-shortcuts').getBoundingClientRect()
      const root=document.documentElement
      const rect=el.getBoundingClientRect()
      const text=Array.from(box.innerText.replace(/\s/g,'')).length
      return {width:innerWidth,height:innerHeight,text,scrollHeight:root.scrollHeight,firstY:rect.top+scrollY,
        overflow:root.scrollWidth-innerWidth,overlap:innerWidth>=1280 && nav.right>box.getBoundingClientRect().left,
        font:getComputedStyle(el).fontSize,first:el.innerText,visible:rect.bottom<=innerHeight}
    },detail)
    rows.push(stats)
    await page.screenshot({path:path.join(run,scope+'-'+width+'.png'),animations:'disabled'})
    assert.ok(!stats.overflow && !stats.overlap,JSON.stringify(stats))
    if(detail){
      const target=page.locator('.mode-days').first()
      await target.evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
      await page.screenshot({path:path.join(run,'notes-'+width+'.png'),animations:'disabled'})
    }
  }
  await writeFile(path.join(run,scope+'.json'),JSON.stringify({routes,rows},null,2))
  await page.setViewportSize(original)
  await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
}

// 32건의 수동 검수 중 실제 서버·회원 경계가 필요한 항목. 제출문·세션은 파일에 저장하지 않는다.
const editPath='/api/travel/edit'
const example='둘째 날 점심까지 다녀왔어. 비가 와서 오늘 오후 산책만 실내로 바꿔 줘. 저녁 예약은 그대로야.'
const item=(page,text)=>page.locator('.trip-editor').getByRole('button',{name:text})
const click=async(page,node)=>page.viewportSize().width<600?node.tap():node.click()
async function shot(page,run,name){
  const w=page.viewportSize().width
  await page.waitForTimeout(160)
  await page.screenshot({path:path.join(run,w+'-v2-'+name+'.png'),animations:'disabled'})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
}
async function submit(page,button){
  const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(editPath)),click(page,button)])
  assert.equal(r.status(),200)
  return r.json()
}
const sendButton=page=>page.locator('.trip-editor .edit-send')
async function begin(page){
  await click(page,page.locator('button.trip-amend'))
  await page.locator('.trip-editor[open]').waitFor()
  if(await page.locator('.talk-reset').count())await page.locator('.talk-reset').click()
  await page.locator('.edit-welcome').waitFor()
  const modal=page.locator('dialog.trip-editor[open]')
  assert.equal(await modal.locator('select,.edit-save,.edit-cancel,button[data-method]').count(),0)
  assert.doesNotMatch(await modal.innerText(),/기준일|바꿀 방문|요청에서 찾기|기존 일정 유지|미리보기/)
  return modal.locator('textarea')
}
async function closeChat(page){
  await page.keyboard.press('Escape')
  await page.locator('.trip-editor').waitFor({state:'hidden'})
}
async function optionChat(page){
  const input=await begin(page)
  await input.fill('둘째 날 산책을 카페로 바꿔 줘')
  await click(page,sendButton(page))
  if(page.viewportSize().width<500) return submit(page,item(page,'추천 2'))
  await item(page,'추천 2').waitFor()
  await input.fill('추천 2, 저녁은 그대로')
  const result=await submit(page,sendButton(page))
  assert.equal(result.context.dinner,true)
  return result
}
// [PnJ 적용] 254·255의 고정 기준과 움직이는 안쪽을 각각 잰다. 합성 스냅숏이나 좌표 강제 주입은 쓰지 않는다.
export async function inspectMotion(page,run){
  const initial=page.viewportSize()
  const nav=page.locator('.trip-shortcuts')
  const opener=nav.locator('.trip-amend')
  const social=page.locator('.companion-launch .trip-social')
  assert.equal(await nav.locator('.trip-social').count(),0)
  const report=[]
  const touch=await page.context().newCDPSession(page)
  async function record(ms){
    const rows=await nav.evaluate(async (n,duration)=>{
      const panel=n.querySelector('.shortcut-list')
      const button=n.querySelector('.trip-amend')
      const icon=button.querySelector('svg')
      const samples=[]
      const start=performance.now()
      do {
        await new Promise(done=>requestAnimationFrame(done))
        samples.push({
          ms:Math.round(performance.now()-start),
          rootTop:n.getBoundingClientRect().top,bodyTop:panel.getBoundingClientRect().top,
          buttonTop:button.getBoundingClientRect().top,iconTop:icon.getBoundingClientRect().top,
          shadow:getComputedStyle(panel).boxShadow,
          animation:getComputedStyle(panel).animationName,
          state:getComputedStyle(panel).animationPlayState
        })
        if(duration)await new Promise(done=>setTimeout(done,duration>500?140:50))
      }while(performance.now()-start<duration)
      return samples
    },ms)
    const span=key=>Math.max(...rows.map(s=>s[key]))-Math.min(...rows.map(s=>s[key]))
    return {root:span('rootTop'),body:span('bodyTop'),button:span('buttonTop'),
      icon:span('iconTop'),shadowCount:new Set(rows.map(s=>s.shadow)).size,rows}
  }
  async function leave(){
    await page.mouse.move(page.viewportSize().width-12,10)
    await page.evaluate(()=>document.activeElement.blur())
    await page.waitForTimeout(110)
  }
  async function still(group,key,off=false){
    await page.waitForTimeout(130)
    const result=group[key]=await record(220)
    assert.ok(result.icon<.1 && result.button<.1 && result.shadowCount===1,key+' 때 정지')
    assert.ok(result.rows.every(s=>off?s.animation==='none':s.state==='paused'),key+' 상태')
  }
  async function toggle(value){
    await click(page,nav.locator('[data-menu=more]'))
    await nav.locator('.shortcut-reduce input').setChecked(value)
    await page.keyboard.press('Escape')
    await page.waitForFunction(()=>document.activeElement.dataset.menu==='more')
    await leave()
  }
  try{
    await page.emulateMedia({reducedMotion:'no-preference'})
    for(const [width,height] of [[1366,768],[1920,1080],[390,844],[320,700]]){
      const group={width,height}
      report.push(group)
      const narrow=width<1280
      await page.setViewportSize({width,height})
      await nav.locator(narrow?'[data-menu=days]':'[data-go=top]').waitFor()
      await social.waitFor()
      await leave()
      assert.equal(await nav.locator('.nav-motion,strong button').count(),0)
      const active=group.running=await record(4000)
      assert.ok(active.root<.1 && active.shadowCount>6 && active.rows.every(s=>s.state==='running'))
      assert.ok(narrow?active.button<.1 && active.icon>2 && active.icon<3.1:active.body>4 && active.body<6.1)
      group.bounds=await nav.evaluate(n=>Array.from(n.querySelectorAll('.shortcut-list>button'),b=>{
        const {x,y,width,height}=b.getBoundingClientRect()
        return [b.innerText,x,y,width,height]
      }))
      assert.ok(group.bounds.every(([s,x,y,w,h])=>s&&x>=0&&y>=0&&x+w<=width+1&&y+h<=height+1&&h>=44&&w>=44))
      await page.screenshot({path:path.join(run,width+'-nav.png')})
      if(narrow){
        const {x,y,width:w,height:h}=await opener.boundingBox()
        await touch.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:x+w/2,y:y+h/2}]})
        await still(group,'touch')
        await touch.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]})
      }else{
        const {x,y}=await nav.boundingBox()
        await page.mouse.move(x+50,y+25)
        await still(group,'hover')
        await page.mouse.down()
        await page.mouse.move(width-15,15)
        await still(group,'drag')
        await page.mouse.up()
      }
      await leave()
      await opener.focus()
      await still(group,'focus')
      for(const [kind,button,selector] of [['edit',opener,'.trip-editor'],['talk',social,'.trip-editor']]){
        await click(page,button)
        await page.locator(selector+'[open]').waitFor()
        assert.equal(await page.locator('dialog[open]').count(),1)
        await page.mouse.move(width-10,15)
        await still(group,kind)
        await page.keyboard.press('Tab')
        assert.ok(await page.evaluate(sel=>document.activeElement.closest(sel)!==null,selector))
        await page.keyboard.press('Escape')
        await page.locator(selector+'[open]').waitFor({state:'hidden'})
        await page.waitForFunction(sel=>document.activeElement.matches(sel),kind==='edit'?'.trip-amend':'.trip-social')
      }
      await leave()
      await page.emulateMedia({reducedMotion:'reduce'})
      await still(group,'system',true)
      await page.emulateMedia({reducedMotion:'no-preference'})
      await toggle(true)
      if(width===1366){
        await page.reload()
        await opener.waitFor()
        await leave()
      }
      await still(group,'preference',true)
      await toggle(false)
      await page.waitForFunction(()=>getComputedStyle(document.querySelector('.shortcut-list')).animationName!=='none')
      assert.ok((await record(500)).icon>.01)
    }
    if(process.argv.includes('--motion-only'))await inspectResize(page,run,nav)
  }finally{
    await touch.detach()
    await page.emulateMedia({reducedMotion:'no-preference'})
    await page.setViewportSize(initial)
    await writeFile(path.join(run,'nav-motion.json'),JSON.stringify(report,null,2))
  }
}

// [PnJ 적용] 저장한 2일차에서 초안·창·포커스가 폭 변경으로 사라지지 않아야 한다.
// 200%는 1366×768의 절반 CSS 뷰포트 모사이며 실제 브라우저 확대율과 구분한다.
async function inspectResize(page,run,nav){
  const log={frames:[],floor:[],sent:[]}
  const track=request=>{
    if(request.method()==='POST')log.sent.push(new URL(request.url()).pathname)
  }
  const resize=async(width,height)=>{
    await page.setViewportSize({width,height})
    await page.waitForTimeout(220)
  }
  const title='VeryLongPlaceNameWithoutSpacesForNarrowScreenChecks'.repeat(4)
  const input=page.locator('.trip-editor textarea')
  try {
    await page.emulateMedia({reducedMotion:'reduce'})
    for(const size of [[390,844],[844,390],[320,700],[700,320]]){
      await resize(...size)
      await page.evaluate(()=>window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'}))
      await page.waitForTimeout(180)
      const result=await nav.evaluate(n=>({width:innerWidth,height:innerHeight,
        bottom:document.querySelector('.trip-progress').getBoundingClientRect().bottom,
        top:n.getBoundingClientRect().top,overflow:document.documentElement.scrollWidth-innerWidth}))
      log.floor.push(result)
      assert.ok(result.overflow<=1 && result.bottom>0 && result.bottom<=result.top,JSON.stringify(result))
    }
    await resize(1366,768)
    await nav.locator('[data-go=day-2]').press('Enter')
    await nav.locator('[data-go=day-2][aria-current=location]').waitFor()
    page.on('request',track)
    await nav.locator('.trip-amend').press('Enter')
    await input.fill('지금은 조금 쉬고 싶어요. '+title)
    const draft=await input.inputValue()
    for(const size of [[1366,768],[1279,740],[683,384],[390,844],[844,390],[320,415],[1280,740],[320,415]]){
      await resize(...size)
      const frame=await input.evaluate(el=>{
        const dialog=el.closest('dialog')
        const send=dialog.querySelector('.edit-send')
        const action=dialog.querySelector('.edit-close')
        const visible=[send,el,action].every(control=>{
          const b=control.getBoundingClientRect()
          return b.top>=0 && b.left>=0 && b.bottom<=innerHeight+1 && b.right<=innerWidth+1 &&
            b.width>0 && b.height>0 && !!control.getAttribute('aria-label')
        })
        return {width:innerWidth,height:innerHeight,visible,count:document.querySelectorAll('dialog[open]').length,
          focused:dialog.contains(document.activeElement),overflow:Math.max(dialog.scrollWidth-dialog.clientWidth,document.documentElement.scrollWidth-innerWidth)}
      })
      log.frames.push(frame)
      assert.ok(frame.visible && frame.count===1 && frame.focused && frame.overflow<=1,JSON.stringify(frame))
      assert.equal(await input.inputValue(),draft)
    }
    await input.dispatchEvent('compositionstart')
    await input.press('Enter')
    await input.dispatchEvent('compositionend')
    await input.press('Shift+Enter')
    assert.match(await input.inputValue(),/\n/)
    assert.deepEqual(log.sent,[])
    const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(editPath)),input.press('Enter')])
    assert.equal(r.status(),200)
    assert.equal(r.request().postDataJSON().day,2)
    await page.locator('.edit-pending').waitFor({state:'hidden'})
    await shot(page,run,'nav-ime')
    await closeChat(page)
    await page.waitForFunction(()=>document.activeElement.matches('.trip-amend'))
    assert.deepEqual(log.sent,[editPath])
  }finally{
    page.off('request',track)
    await writeFile(path.join(run,'nav-resize.json'),JSON.stringify(log,null,2))
  }
}


export async function compareEdit(page,run,origin,options){
  const nav=page.locator('nav.trip-shortcuts')
  const mobile=page.viewportSize().width<500
  const plans=async()=>(await (await page.request.get(origin+'/api/plans')).json()).plans
  const start=await plans()
  assert.ok(await nav.locator('.trip-amend').isEnabled())
  for(const key of ['top','bottom'])assert.equal(await nav.locator('[data-go='+key+']').count(),mobile?0:1)
  assert.equal(await page.locator('.compare-day:visible ol.visit-order').evaluateAll(lists=>lists.length>0 &&
    lists.every(list=>[...list.children].every((li,i)=>li.tagName==='LI' && +li.querySelector('.stop-number').textContent===i+1))),true)
  assert.equal(await nav.locator('.nav-motion,strong button').count(),0)
  const list=nav.locator('.shortcut-list')
  assert.equal(await nav.locator('.trip-social').count(),0)
  assert.equal(await page.locator('.companion-launch .trip-social:visible').count(),1)
  await click(page,nav.locator('[data-menu=more]'))
  const motion=nav.locator('.shortcut-reduce input')
  await motion.check()
  assert.equal(await nav.getAttribute('data-reduced'),'true')
  assert.equal(await list.evaluate(n=>getComputedStyle(n).animationName),'none')
  await motion.uncheck()
  assert.equal(await nav.getAttribute('data-reduced'),'false')
  await page.keyboard.press('Escape')
  await page.waitForFunction(()=>document.activeElement.dataset.menu==='more')
  const second=options[1]
  if(!mobile){
    await page.mouse.move(700,600)
    await nav.locator('.trip-amend').focus()
    assert.equal(await list.evaluate(n=>getComputedStyle(n).animationPlayState),'paused')
    await page.locator('.chat-results').focus()
    await page.mouse.move(700,600)
    assert.equal(await list.evaluate(n=>getComputedStyle(n).animationPlayState),'running')
    await page.emulateMedia({reducedMotion:'reduce'})
    assert.equal(await list.evaluate(n=>getComputedStyle(n).animationName),'none')
    await page.emulateMedia({reducedMotion:'no-preference'})
  }
  for(const key of ['weather','caution','reason']){
    const b=page.locator('[data-info='+key+']:visible').first()
    if(mobile)await b.tap()
    else await b.press('Enter')
    const info=page.locator('.info-detail:visible').first()
    await info.waitFor()
    if(key==='reason'){
      for(const topic of ['stay','source']){
        const toggle=info.locator('[data-topic='+topic+'] summary')
        if(mobile)await toggle.tap()
        else await toggle.press('Enter')
        assert.ok(await toggle.evaluate(n=>n.closest('details').open))
        await toggle.click()
      }
    }
    await page.keyboard.press('Escape')
    await info.waitFor({state:'hidden'})
  }
  const view=await optionChat(page)
  assert.ok(view.token,view.message)
  assert.equal(view.before,second.days[1].stops.find(s=>s.place.activities.includes('산책')).place.name_ko)
  await shot(page,run,'option-preview')
  await page.locator('.edit-cancel').click()
  await closeChat(page)
  assert.deepEqual(await plans(),start)
  assert.equal(await page.locator('[data-option="'+second.option_id+'"]').count(),1)
}
export async function conditions(page,run){
  const box=page.locator('details.all-conditions')
  const title=box.locator('summary').first()
  await title.hover()
  await title.focus()
  const days=page.locator('.mode-days button')
  await days.nth(1).click()
  assert.equal(await box.evaluate(e=>e.open),false)
  await title.press('Enter')
  assert.ok(await box.locator('.request-proof').isVisible())
  await days.first().click()
  assert.equal(await box.evaluate(e=>e.open),true)
  await title.evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}))
  await shot(page,run,'conditions')
  await click(page,title)
  assert.equal(await box.evaluate(e=>e.open),false)
  await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
}
export async function editSaved(page,run,origin,initial,logout,login,other){
  const read=async()=> (await page.request.get(origin+'/api/plans/'+initial.id)).json()
  const open=async()=> {
    await page.goto(origin+'/#plan/'+initial.id)
    await page.locator('.trip-guide .mode-days').waitFor()
    assert.equal(await page.locator('.all-conditions').evaluate(e=>e.open),false)
  }
  const metrics=plan=>plan.course.days.map(d=>({date:d.date,ids:d.stops.map(s=>s.place.id),
    visits:d.slots.filter(s=>s.status==='visit').map(s=>[s.label,s.from,s.to]),summary:d.mode_summary}))
  const nav=page.locator('.trip-amend')
  const w=page.viewportSize().width
  const input=page.locator('.trip-editor textarea')
  const previews=[]
  // A 요청의 서버 응답을 보류한 채 닫은 다음 B에서 이전 결과가 나타나는지 확인한다.
  let release,arrive
  const gate=new Promise(done=>{release=done})
  const arrived=new Promise(done=>{arrive=done})
  await page.route('**'+editPath,async route=>{
    const response=await route.fetch()
    arrive()
    await gate
    await route.fulfill({response}).catch(()=>{})
  },{times:1})
  await begin(page)
  await input.fill('둘째 날 산책만 카페로 바꿔 줘')
  await sendButton(page).click()
  await arrived
  await page.goBack()
  await input.waitFor({state:'hidden'})
  assert.ok(other && other.id!==initial.id)
  const showTrip=async id=>{
    await Promise.all([
      page.waitForResponse(r=>r.url().endsWith('/api/plans/'+id)&&r.status()===200),
      page.goto(origin+'/#plan/'+id)
    ])
    await page.locator('.trip-guide .mode-days').waitFor()
  }
  await showTrip(other.id)
  await page.locator('.mode-days button').nth(1).click()
  await begin(page)
  await input.fill('둘째 날 산책만 제외해 줘')
  const newer=await submit(page,sendButton(page))
  assert.equal(newer.action,'remove',newer.message)
  release()
  await page.waitForTimeout(200)
  assert.match(await page.locator('.edit-diff').innerText(),/방문 제외/)
  await closeChat(page)
  await input.waitFor({state:'hidden'})
  assert.deepEqual(await read(),initial)
  assert.deepEqual(await (await page.request.get(origin+'/api/plans/'+other.id)).json(),other)
  await showTrip(initial.id)
  if(w===390){
    await page.setViewportSize({width:320,height:415})
    await begin(page)
    await input.fill(example)
    const checkActions=async()=>assert.ok(await page.locator('.edit-actions').evaluate(n=>{
      const r=n.getBoundingClientRect()
      return r.top>=0 && r.bottom<=innerHeight && r.left>=0 && r.right<=innerWidth
    }))
    assert.ok(await input.evaluate(n=>{
      const r=n.getBoundingClientRect(), parent=n.closest('dialog').getBoundingClientRect()
      return r.top>=parent.top && r.bottom<=parent.bottom+1
    }))
    await shot(page,run,'keyboard')
    assert.equal((await submit(page,sendButton(page))).ask,'shortage')
    const small=await submit(page,item(page,'카페로 다시 찾기'))
    assert.ok(small.token)
    await item(page,'여행코스 수정하기').waitFor()
    await checkActions()
    await shot(page,run,'keyboard-save')
    await closeChat(page)
    await input.waitFor({state:'hidden'})
    await page.setViewportSize({width:w,height:844})
  }
  await page.locator('.mode-days button').nth(1).click()
  await page.locator('.mode-scroll').click()
  const top=await page.evaluate(()=>scrollY)
  await begin(page)
  await input.fill(example)
  await shot(page,run,'chat')
  let view=await submit(page,sendButton(page))
  assert.equal(view.ask,'shortage',view.message)
  await shot(page,run,'indoor')
  view=await submit(page,item(page,'카페로 다시 찾기'))
  assert.ok(view.token,view.message)
  previews.push(view)
  await page.keyboard.press('Escape')
  await input.waitFor({state:'hidden'})
  assert.ok(Math.abs(top-await page.evaluate(()=>scrollY))<2)
  assert.deepEqual(await read(),initial)
  await logout(page)
  await login(page,origin)
  await open()
  assert.deepEqual(await read(),initial)
  await begin(page)
  await input.fill('지금부터는 걷기 싫어. 가까운 데서 쉴래.')
  assert.equal((await submit(page,sendButton(page))).ask,'through')
  await input.fill(example)
  await shot(page,run,'quick')
  await page.route('**'+editPath,r=>r.fulfill({status:503,json:{detail:'일시적인 조회 실패'}}),{times:1})
  await sendButton(page).click()
  await page.locator('.trip-editor [role=alert]').waitFor()
  assert.equal(await input.inputValue(),example)
  assert.equal((await submit(page,item(page,'다시 시도'))).ask,'shortage')
  const result=await submit(page,item(page,'카페로 다시 찾기'))
  // 260은 열린 창과 요청 순서를 묶어 이전 제안의 재사용을 막는다. 표시할 내용은 같아야 한다.
  const {token:previousToken,...previous}=previews[0]
  const {token,...proposal}=result
  assert.ok(token && token!==previousToken)
  assert.deepEqual(proposal,previous)
  await shot(page,run,'diff')
  for(const i of [0,2])assert.deepEqual(initial.course.days[i],result.course.days[i])
  const save=item(page,'여행코스 수정하기')
  await page.route('**'+editPath,r=>r.fulfill({status:503,json:{detail:'일시적인 저장 실패'}}),{times:1})
  await save.click()
  await page.locator('.trip-editor [role=alert]').waitFor()
  await shot(page,run,'save-error')
  assert.deepEqual(await read(),initial)
  const sent=[]
  const track=r=>{if(r.url().endsWith(editPath))sent.push(r.method())}
  page.on('request',track)
  await page.locator('.edit-retry').evaluate(b=>{b.click();b.click()})
  await page.locator('dialog.trip-editor').waitFor({state:'hidden'})
  await page.locator('.trip-updated').waitFor()
  page.off('request',track)
  assert.equal(sent.length,1)
  const final=await read()
  assert.equal(final.version,initial.version+1)
  assert.deepEqual(final.course,result.course)
  assert.deepEqual(final.progress,result.progress)
  await logout(page)
  await login(page,origin)
  await open()
  assert.deepEqual(await read(),final)
  const panel=page.locator('.guide-schedule > [data-jump=day-2]')
  await panel.evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}))
  assert.deepEqual(await panel.locator('.route-stop-list li').evaluateAll(rows=>rows.map(n=>n.dataset.id)),final.course.days[1].stops.map(s=>s.place.id))
  await shot(page,run,'restored-map')
  await panel.locator('[data-stop-id]').nth(1).scrollIntoViewIfNeeded()
  await shot(page,run,'restored-stop')
  assert.ok(await nav.isEnabled())
  await guidance(page,run,origin,final)
  await writeFile(path.join(run,w+'-edit.json'),JSON.stringify({style:final.style,before:metrics(initial),after:metrics(final),
    previewWrites:0,saveRequests:sent.length,change:final.version-initial.version,progress:final.progress.visits,restored:true},null,2))
}

// 표현 단서는 통제하되 프로필은 합성 회원의 실제 저장과 다시 읽기를 거친다.
async function guidance(page,run,origin,plan){
  const endpoint='**/api/plans/'+plan.id
  const w=page.viewportSize().width
  const hint=page.locator('.trip-hint')
  for(const kind of ['present','weather','late','min','empty']){
    const data=structuredClone(plan)
    const course=data.course
    course.checks=[];course.reasons=[];course.weather_notice=null;course.weather_pending=false
    for(const d of course.days){
      d.weather=null;d.checks=[]
      for(const s of d.stops){s.checks=[];s.place.reservation=null}
      for(const s of d.slots)s.hours_checked=true
      d.mode_summary.notes=[]
      d.mode_summary.return_min=0
    }
    // 확인 전인 심야 입실은 숙소로 돌아오는 경우와 별도로 검사한다.
    if(kind==='late'){
      const first=course.days[0]
      const room=first.slots.find(s=>s.id===first.lodging_request.place_id)
      assert.ok(room)
      room.from='23:00'
    }
    if(kind==='empty')course.days[0].mode_summary.travel_min=0
    if(kind==='weather')course.days[0].weather={status:'unknown',message:'예보 미확인'}
    if(kind==='min' || kind==='empty'){
      const response=await page.request.patch(origin+'/api/me/avatar',{headers:{Origin:origin},data:{avatar_id:kind==='min'?'min':'yuri'}})
      assert.ok(response.ok())
    }
    await page.route(endpoint,r=>r.fulfill({json:data}),{times:1})
    await page.reload()
    await page.locator('.mode-days').waitFor()
    if(kind==='empty'){assert.equal(await hint.count(),0);continue}
    if(kind==='min')await page.locator('.guide-nav .text-button').last().click()
    const expect=kind==='min'?'Min_1':['weather','late'].includes(kind)?'Yuri_think':'Yuri_present'
    await hint.locator('img[src*="'+expect+'"]:visible').waitFor()
    const phrase=await hint.innerText()
    if(kind!=='min')assert.match(phrase,/해야 해요!/)
    else assert.match(phrase,/Check/)
    if(kind==='late')assert.match(phrase,/입실/)
    if(kind==='weather')assert.doesNotMatch(phrase,/비가|강수/)
    await hint.screenshot({path:path.join(run,w+'-v2-controlled-'+kind+'.png')})
    if(kind==='min')await page.locator('.guide-nav .text-button').last().click()
  }
  await page.reload()
  await page.locator('.trip-guide .mode-days').waitFor()
}

// 미리보기와 별도로 두 번째 임시안을 바꿔도 다른 후보와 영구 계획이 그대로인지 확인한다.
export async function applyTemporary(page,origin,options){
  const plans=async()=> (await (await page.request.get(origin+'/api/plans')).json()).plans
  const old=await plans()
  const preview=await optionChat(page)
  assert.ok(preview.token,preview.message)
  const {option}=await submit(page,item(page,'여행코스 수정하기'))
  await page.locator('dialog.trip-editor').waitFor({state:'hidden'})
  await page.locator('.trip-updated').waitFor()
  await page.locator('.guide-nav button').first().click()
  assert.notEqual(option.option_id,options[1].option_id)
  assert.deepEqual(option.days,preview.course.days)
  await page.locator('[data-option="'+option.option_id+'"][data-selected=true]').waitFor()
  assert.equal(await page.locator('[data-option="'+options[0].option_id+'"]').count(),1)
  assert.deepEqual(await plans(),old)
}

const original='호텔은인터넷에 사진이 있는 곳들만 추천해줘'
export async function inspectChat(page,origin,run,options,login,logout){
  console.log(options.map(c=>[c.concept,c.days[0].stops[0].place.name_ko]))
  const choice=options.find(c=>c.days[0].stops[0].place.name_ko.includes('라이즈'))||options.at(-1)
  const [res]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/plans')&&r.request().method()==='POST'),
    page.locator('[data-option="'+choice.option_id+'"] button.compare-choose').click()])
  const plan=await res.json()
  const hotel=plan.course.days[0].stops[0].place
  console.log(plan.style,hotel.name_ko,plan.course.concept)
  await page.locator('.trip-guide .mode-days').waitFor()
  const log=[]
  const read=async()=> (await page.request.get(origin+'/api/plans/'+plan.id)).json()
  const input=page.locator('dialog.trip-editor textarea')
  const hotelCards=page.locator('.edit-hotel')
  const close=async()=>{
    await closeChat(page)
    await page.waitForTimeout(120)
    assert.ok(await page.evaluate(()=>document.activeElement.classList.contains('trip-amend')))
  }
  const check=async tag=>{
    const w=page.viewportSize().width
    const stats=await page.locator('dialog.trip-editor').evaluate(el=>{
      const inside=e=>{
        const b=e.getBoundingClientRect()
        return b.left>=-1 && b.right<=innerWidth+1 && b.top>=-1 && b.bottom<=innerHeight+1
      }
      return {overflow:Math.max(0,el.scrollWidth-el.clientWidth,el.querySelector('.edit-thread').scrollWidth-el.querySelector('.edit-thread').clientWidth),
        fits:[el,...el.querySelectorAll('textarea,.edit-send,.edit-close')].every(inside)}
    })
    log.push({w,tag,...stats})
    await shot(page,run,tag)
    assert.ok(stats.fits && stats.overflow<=1,JSON.stringify(stats))
  }
  const say=async text=>{
    await input.fill(text)
    const data=await submit(page,sendButton(page))
    await page.locator('.edit-pending').waitFor({state:'hidden'})
    assert.ok(data.message)
    log.push({w:page.viewportSize().width,reply:data.message,ask:data.ask,day:data.day,before:data.before,after:data.after,
      names:data.hotels?.map(h=>[h.name,h.reason,h.photos[0].source])})
    return data
  }
  const same=async()=>assert.deepEqual(await read(),plan)
  const sent=[]
  page.on('request',r=>{if(r.url().endsWith(editPath))sent.push(!!r.postDataJSON().confirm)})
  const sizes=[[1366,768],[390,844],[320,700]]
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    await begin(page)
    await check('open')
    await input.fill(original)
    const n=sent.length
    await input.dispatchEvent('compositionstart')
    await input.press('Enter')
    await input.dispatchEvent('compositionend')
    assert.equal(sent.length,n)
    // 실제 조회를 그대로 전달한다. 대기 표시를 관찰하는 동안만 응답 전달을 잡아 둔다.
    let release
    const gate=new Promise(f=>{release=f})
    await page.route('**'+editPath,async route=>{
      const response=await route.fetch()
      await gate
      await route.fulfill({response})
    },{times:1})
    const result=say(original)
    try{
      await page.locator('.edit-pending').waitFor()
      await check('sending')
    } finally { release() }
    const data=await result
    assert.ok(data.hotels?.length,data.message)
    await hotelCards.first().waitFor()
    await check('photos')
    assert.ok(await hotelCards.first().locator('img').evaluate(i=>i.complete && i.naturalWidth>0))
    assert.match(await hotelCards.first().innerText(),/사진 출처/)
    assert.equal(await page.locator('.edit-save').count(),0)
    await same()
    const view=await submit(page,hotelCards.first().locator('button.primary'))
    assert.ok(view.token,view.message)
    assert.equal(view.before,hotel.name_ko)
    assert.equal(view.after,data.hotels[0].name)
    await page.locator('.edit-save').waitFor()
    await check('proposal')
    for (const day of view.affected_days){
      const details=page.locator('.edit-diff .edit-metrics').nth(view.affected_days.indexOf(day))
      await details.locator(':scope > summary').click()
      await details.locator('.route-stop-list li').first().waitFor()
      assert.deepEqual(await details.locator('.route-stop-list li').evaluateAll(rows=>rows.map(n=>n.dataset.id)),
        view.course.days[day-1].stops.map(s=>s.place.id))
      await details.locator('.mode-map').evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
      await check('route-'+day)
      await details.locator(':scope > summary').click()
    }
    await click(page,page.locator('.edit-cancel'))
    await close()
    await same()
    await begin(page)
    const spaced=await say('호텔은 인터넷에 사진이 있는 곳들만 추천해 줘')
    assert.deepEqual(spaced.hotels,data.hotels)
    assert.equal((await say('범위 넓히기')).hotels.length>=2,true)
    const details=await say('두 번째 호텔 사진만 보여줘')
    assert.equal(details.hotels.length,1)
    assert.equal(details.token,undefined)
    assert.equal(details.hotels[0].id,details.context.hotel_ids[1])
    await check('photo-only')
    const photo=await say('두 번째 호텔 사진 좀 더 보여줘')
    assert.equal(photo.ask,'photo')
    const nearby=await say('좀 더 가까운 데는?')
    assert.equal(nearby.ask,'photos')
    const second=await say('아까 두 번째 호텔로 해줘')
    assert.equal(second.context.selected,nearby.hotels[1].id)
    assert.ok(second.token || second.message.includes(nearby.hotels[1].name) && /입퇴실|이동|숙소/.test(second.message),second.message)
    await check('second')
    const late=await say('자정 넘어도 다시 들어갈 수 있어?')
    assert.equal(late.ask,'info')
    assert.equal(late.context.selected,second.context.selected)
    assert.equal(late.token,undefined)
    assert.match(late.message,/재입실.*확인되지/)
    await check('reentry')
    await same()
    assert.equal((await say('아니야 원래대로 하자')).ask,'cancel')
    await close()
    await begin(page)
    await say('나 지금 너무 피곤해')
    await check('tired')
    await say('근처 카페에서 커피나 마시고 싶어')
    const cafe=await say('응')
    assert.ok(cafe.token,cafe.message)
    await check('fatigue')
    await say('아니야 원래대로 하자')
    const walk=await say('둘째 날 점심까지 다녀왔어. 오후 산책 대신 카페 가고 싶어')
    assert.equal(walk.day,2)
    assert.ok(walk.token)
    const keep=await say('저녁은 그대로야')
    assert.equal(keep.after,walk.after)
    assert.deepEqual(keep.course,walk.course)
    await check('keep')
    await close()
    await same()
    // 1일차와 달리 2일차에는 점심과 산책이 실제로 있다. 질문 뒤 선택한 날짜로 연결한다.
    await page.locator('.mode-days button').nth(1).click()
    await begin(page)
    await say('나 지금 너무 피곤해')
    assert.equal((await say('숙소 말고 근처에서 쉴래')).ask,'destination')
    const nearbyCafe=await say('점심 먹은 곳 근처 카페로. 저녁은 그대로')
    assert.equal(nearbyCafe.day,2)
    assert.equal(nearbyCafe.after,walk.after)
    assert.equal(nearbyCafe.last,walk.last)
    await check('lunch')
    // 닫기 버튼도 Esc와 같은 복귀 조건을 지킨다. 입력만 해 둔 문장은 전송하지 않는다.
    const beforeClose=sent.length
    await input.fill('내일도 바꾸고 싶어')
    await click(page,page.locator('.trip-editor .edit-close'))
    await input.waitFor({state:'hidden'})
    await page.waitForFunction(()=>document.activeElement.classList.contains('trip-amend'))
    assert.equal(sent.length,beforeClose)
    await same()
    await page.locator('.mode-days button').first().click()
    await same()
    // 통제된 응답은 화면의 0건과 실패를 검사할 때만 사용한다.
    await begin(page)
    const broken=structuredClone(data)
    for(const card of broken.hotels)card.photos[0].url='/api/place-photos/'+'0'.repeat(64)+'.jpg'
    await page.route('**'+editPath,r=>r.fulfill({json:broken}),{times:1})
    await say(original)
    await page.locator('.edit-retry').waitFor()
    assert.equal(await hotelCards.count(),0)
    assert.equal(await input.inputValue(),original)
    await check('broken')
    await click(page,page.locator('.edit-retry'))
    await hotelCards.first().waitFor()
    await close()
    await begin(page)
    await page.route('**'+editPath,r=>r.fulfill({json:{message:'공개 실사진을 찾지 못했어요.',hotels:[],context:{topic:'stay'},choices:[{text:'범위 넓히기',label:'범위 넓히기'}]}}),{times:1})
    await say(original)
    await check('empty')
    const broad=await submit(page,item(page,'범위 넓히기'))
    assert.ok(broad.hotels.length>1)
    await hotelCards.first().waitFor()
    await close()
    for(const failure of [{status:503,json:{detail:'일시적 응답 오류'}},{json:{}}]){
      await begin(page)
      await page.route('**'+editPath,r=>r.fulfill(failure),{times:1})
      await input.fill(original)
      await sendButton(page).click()
      await page.locator('.edit-error').waitFor()
      assert.equal(await input.inputValue(),original)
      await check(failure.status?'failure':'empty-body')
      await click(page,page.locator('.edit-retry'))
      await hotelCards.first().waitFor()
      await close()
      await same()
    }
    // 다른 친구·다른 언어에서도 같은 원안과 호텔 ID를 사용한다.
    const lang=page.locator('.guide-nav .text-button').last()
    const friend=width===1366?'jun':width===390?'min':'mia'
    for(const avatar_id of [friend,'yuri']){
      const patch=await page.request.patch(origin+'/api/me/avatar',{headers:{Origin:origin},data:{avatar_id}})
      assert.ok(patch.ok())
      await page.reload()
      await page.locator('.trip-guide .mode-days').waitFor()
      if(avatar_id==='yuri') break
      await lang.click()
      await begin(page)
      await page.locator('.trip-editor img[src*="'+avatar_id[0].toUpperCase()+avatar_id.slice(1)+'_1"]').first().waitFor()
      const english=await say('Show me nearby hotels with real photos')
      assert.equal(english.hotels[0].id,data.hotels[0].id)
      assert.match(english.message,/photo/)
      await check('english-'+friend)
      await close()
      await lang.click()
      await same()
    }
    console.log(width,'대화·호텔·유지·취소·조회 오류 확인')
  }
  assert.equal(sent.filter(Boolean).length,0)
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    if(await page.locator('.trip-editor').count()===0)await begin(page)
    if(await page.locator('.edit-save').count()===0){
      await say(original)
      await hotelCards.first().locator('button.primary').click()
      await page.locator('.edit-save').waitFor()
    }
    await check('confirm')
  }
  await page.route('**'+editPath,r=>r.fulfill({status:503,json:{detail:'일시적 저장 실패'}}),{times:1})
  await page.locator('.edit-save').click()
  await page.locator('.edit-error').waitFor()
  await check('save-retry')
  await same()
  const count=sent.length
  await page.locator('.edit-retry').evaluate(b=>{b.click();b.click()})
  await page.locator('.trip-editor').waitFor({state:'hidden'})
  await page.locator('.trip-updated').waitFor()
  assert.equal(sent.length,count+1)
  const final=await read()
  assert.equal(final.version,plan.version+1)
  assert.deepEqual(final.course.days[2],plan.course.days[2])
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    await page.locator('.trip-updated').scrollIntoViewIfNeeded()
    assert.ok(await page.locator('.trip-updated').evaluate(el=>{
      const box=el.getBoundingClientRect()
      return box.top>=-1 && box.bottom<=innerHeight+1 && el.scrollWidth<=el.clientWidth+1
    }))
    await shot(page,run,'saved-'+width)
  }
  await logout(page);await login(page,origin)
  await page.goto(origin+'/#plan/'+plan.id)
  await page.locator('.trip-guide .mode-days').waitFor()
  assert.deepEqual(await read(),final)
  // 저장된 화면에서도 서버에 남은 방문과 약도의 실제 순서가 세 날짜 모두 같은지 확인한다.
  for(const day of final.course.days){
    const map=page.locator('.guide-schedule > [data-jump=day-'+day.day_index+'] .route-stop-list li')
    await map.first().waitFor({state:'attached'})
    assert.deepEqual(await map.evaluateAll(rows=>rows.map(row=>row.dataset.id)),day.stops.map(s=>s.place.id))
  }
  await begin(page)
  await say(original)
  await page.locator('.edit-hotel[data-current=true]').waitFor()
  assert.equal((await say('첫 번째 호텔로 바꿔 줘')).ask,'same')
  await check('current')
  await close()
  const metrics=p=>p.course.days.map(d=>({places:d.stops.map(s=>s.place.name_ko),summary:d.mode_summary}))
  await writeFile(path.join(run,'chat.json'),JSON.stringify({log,before:metrics(plan),after:metrics(final),
    previewWrites:0,confirmed:final.version-plan.version,restored:true},null,2))
}
