// 014가 만든 격리 회원과 실제 서버에서 전환과 편집 요청을 구분한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 목록·사전, 08/02 94~116행의 분기.
// [PnJ 적용] 가입 및 날짜 선택은 기존 298과 같게 유지하고, 사용자 검수 대화를 재현한다.
import assert from 'node:assert/strict'
import {readFile,writeFile} from 'node:fs/promises'
import path from 'node:path'
import {change} from './220_friend_chat.mjs'
export async function densityChat(page,{origin,run,action,login,logout}) {
  const before=process.argv.includes('--course-before')
  const loc=s=>page.locator(s)
  const draft=loc('.chat-compose textarea')
  const dialog=loc('dialog.trip-editor')
  const editor=dialog.locator('textarea')
  const turns=['그냥 클럽은 안갈래... 대신 치킨 맛집을 제일 먼저 가고, 나머지 일정들은 그 뒤로 해줘','클럽을 삭제해달라고','홍대 NB2를 안갈꺼라고!']
  const output={before,turns,conversation:[],events:[]}
  const record=()=>writeFile(path.join(run,'course.json'),JSON.stringify(output,null,2))
  const snap=async name=>{
    await page.waitForTimeout(500)
    await page.screenshot({path:path.join(run,name+'.png')})
    await record()
  }
  const post=async (route,click)=>{
    const [r]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+route && r.request().method()==='POST',{timeout:120000}),click()])
    assert.ok(r.ok(),route+' '+r.status())
    return r.json()
  }
  // 06차는 output 아래에 app 단계를 두지 않는다. 기존 02차 입력을 읽기만 한다.
  const input=['finish-06','finish-07','finish-08'].includes(process.env.PNJ_CHECK_APP)?'../../course-fix/input':'../../input'
  const data=JSON.parse((await readFile(path.join(run,input,'01_stay_cases.json'),'utf8')).replace(/^\uFEFF/,''))
  await page.setViewportSize({width:1366,height:768})
  await page.goto(origin+'/#travel')
  await page.reload()
  await loc('.friend-opener:enabled').first().waitFor()
  await change(page,'min')
  const c=data.cases[0]
  await draft.fill(c.mood)
  await post('travel/mood',()=>draft.press('Enter'))
  for(const [idx,key]of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(c.dates[idx])
  await action(page,'날짜 확인').click()
  await draft.fill(c.style)
  const initial=await post('travel/recommend',()=>draft.press('Enter'))
  const result=initial.stay_question?await post('travel/recommend',()=>loc('.stay-confirm button').first().click()):initial
  const names=c=>c.days.map(d=>d.stops.map(s=>s.place.name_ko))
  output.options=result.options.map(names)
  const option=result.options[2]
  await snap('result')
  console.log('검증',run,JSON.stringify(output.options))
  if(process.argv.includes('--amend')) return amend(page,{run,origin,result,post,action,login,logout})
  if(process.argv.includes('--matrix')) return matrix(page,{run,origin,result,post,action})
  const first=await post('plans',()=>loc('[data-option="'+option.option_id+'"] button.compare-choose').click())
  const mode=style=>loc('.style-switch button[aria-label="'+style+'"]')
  const third=loc('.mode-days button').nth(2)
  await third.click()
  const left=loc('.trip-amend:visible').first()
  const top=loc('.trip-social:visible').first()
  const view=await post('plans/'+first.id+'/preview',()=>mode('P').click())
  output.original={style:first.style,visits:names(first.course)}
  output.shown={style:view.style,visits:names(view.course),day:view.course.days[2].mode_summary}
  await page.waitForTimeout(360)
  output.disabled=[await left.isDisabled(),await top.isDisabled()]
  await page.evaluate(()=>scrollTo(0,0))
  await snap('mode')
  if(before)await loc('.style-cancel').click()
  await left.click()
  for(const [i,words]of turns.entries()){
    await editor.fill(words)
    const answer=await post('travel/edit',()=>editor.press('Enter'))
    await loc('.edit-pending').waitFor({state:'hidden'})
    output.conversation.push({words,day:answer.day,ask:answer.ask,action:answer.action,message:answer.message,choices:answer.choices?.map(c=>c.label),proposal:!!answer.token})
    await snap('turn-'+(i+1))
  }
  if(!before && process.argv.includes('--confirm')){
    const read=()=>page.request.get(origin+'/api/plans/'+first.id).then(r=>r.json())
    const close=async()=>{
      await dialog.locator('.edit-close').click()
      await page.waitForFunction(()=>!history.state?.pnjEditing)
    }
    const change=style=>post('plans/'+first.id+'/preview',()=>mode(style).click())
    const revise='아니, 클럽만 빼. 치킨은 됐어'
    await editor.fill(revise)
    const only=await post('travel/edit',()=>editor.press('Enter'))
    assert.equal(only.action,'remove')
    assert.equal(only.day,1)
    assert.match(only.before,/NB2/)
    await loc('.edit-save:enabled').waitFor()
    await snap('correction')
    await editor.fill('이후의 초안')
    await close()
    await change('J')
    await top.click()
    await dialog.locator('.edit-choice').last().waitFor()
    assert.equal(await loc('.edit-save').count(),0)
    assert.equal(await editor.inputValue(),'이후의 초안')
    assert.equal(await loc('.edit-user').count(),4)
    await snap('recheck')
    const revised=await post('travel/edit',()=>dialog.locator('.edit-choice').last().click())
    assert.equal(revised.action,'remove')
    assert.equal(revised.before,only.before)
    assert.deepEqual(await read(),first)
    await loc('.edit-save:enabled').waitFor()
    await snap('ready')
    let count=0
    page.on('request',r=>{if(r.url().endsWith('/api/travel/edit')&&r.postDataJSON().confirm) count++})
    // 서버 저장 완료 뒤 첫 성공 응답만 끊는다. 화면은 같은 여행을 재조회해서 검산해야 한다.
    await page.route('**/api/travel/edit',async route=>{
      const response=await route.fetch()
      assert.equal(response.status(),200)
      await route.abort('failed')
    },{times:1})
    await loc('.edit-save').evaluate(button=>{button.click();button.click()})
    await dialog.waitFor({state:'hidden'})
    await loc('.trip-updated').waitFor()
    const current=await read()
    assert.equal(count,1)
    assert.equal(current.version,first.version+1)
    assert.ok(!names(current.course).flat().some(n=>n.includes('NB2')))
    assert.ok(!current.course.concept.includes('음악과 춤'))
    output.confirm={count,day:only.day,revise,before:only.before,message:only.message,was:first.version,now:current.version,
      rechecked:revised.course.style,visits:names(current.course),concept:current.course.concept}
    await snap('confirmed')
    await page.waitForFunction(()=>!history.state?.pnjEditing)
    output.confirm.modes={}
    for(const style of ['P','P&J','J']){
      const updated=await change(style)
      assert.equal(updated.id,first.id)
      assert.equal(updated.course.rank,3)
      assert.equal(updated.version,current.version)
      output.confirm.modes[style]=names(updated.course)
      assert.ok(!names(updated.course).flat().some(n=>n.includes('NB2')))
    }
    await page.reload()
    await mode('J').waitFor()
    assert.deepEqual(await read(),current)
    await snap('saved-third')
    await page.goto(origin+'/#home')
    return
  }
  for(const [i,words]of turns.entries()){
    await dialog.locator('.talk-reset').click()
    await editor.fill(words)
    const answer=await post('travel/edit',()=>editor.press('Enter'))
    await loc('.edit-pending').waitFor({state:'hidden'})
    ;(output.fresh??=[]).push({words,day:answer.day,ask:answer.ask,message:answer.message,choices:answer.choices?.map(c=>c.label),proposal:!!answer.token})
    await snap('fresh-'+(i+1))
  }
  await page.keyboard.press('Escape')
  await page.goto(origin+'/#home')
}

// 같은 원안의 세 밀도를 각 방향으로 확인한다. 순위 숫자와 저장 ID를 서로 바꿔 쓰지 않는다.
async function matrix(page,{run,origin,result,post,action}) {
  const loc=s=>page.locator(s)
  const grid=loc('.chat-course-grid').first()
  const dialog=loc('dialog.trip-editor')
  const box=dialog.locator('textarea')
  const mode=s=>loc('.style-switch button[aria-label="'+s+'"]')
  const selected=()=>loc('.style-switch [aria-pressed=true]').getAttribute('aria-label')
  const left=loc('.trip-amend:visible').first(), right=loc('.trip-social:visible').first()
  const stored=id=>page.request.get(origin+'/api/plans/'+id).then(r=>r.json())
  const shots=async name=>{
    await page.waitForTimeout(310)
    await page.screenshot({path:path.join(run,name+'.png')})
  }
  const close=async()=>{
    await dialog.locator('.edit-close').click()
    await dialog.waitFor({state:'hidden'})
    await page.waitForFunction(()=>!history.state?.pnjEditing)
  }
  const audit={transitions:[],writes:0,messages:0,saved:[]}
  const log=()=>writeFile(path.join(run,'matrix.json'),JSON.stringify(audit,null,2))
  page.on('request',r=>{
    const url=new URL(r.url()).pathname
    if(url==='/api/travel/edit'){
      audit.messages++
      if(r.postDataJSON().confirm)audit.writes++
    }
    if((r.method()==='POST'&&url==='/api/plans')||r.method()==='PATCH')audit.writes++
  })
  const pairs=[['J','P'],['P','P&J'],['P&J','J'],['J','P&J'],['P&J','P'],['P','J']]
  assert.equal(result.options.length,3)
  for(const [i,option]of result.options.entries()){
    const rank=i+1
    const card=grid.locator('[data-option="'+option.option_id+'"]')
    await card.locator('.compare-inspect').click()
    await loc('.mode-days button').nth(1).click()
    let plan
    for(const saved of [false,true]){
      if(saved){
        plan=await post('plans',()=>loc('.save-option').click())
        await page.waitForURL('**/#plan/'+plan.id)
        await loc('.mode-days button').nth(1).click()
        audit.saved.push({rank,version:plan.version})
      }
      const address=saved?'plans/'+plan.id+'/preview':'travel/options/'+option.option_id+'/density'
      const start=await selected()
      assert.equal(start,'P&J')
      if(start!=='J')await post(address,()=>mode('J').click())
      const key=saved?'saved':'option'
      const check=new Map()
      const fromWrites=audit.writes,fromChats=audit.messages
      const views=[]
      for(const [from,to]of pairs){
        assert.equal(await selected(),from)
        const response=await post(address,()=>mode(to).click())
        await loc('.style-switch [aria-pressed=true][aria-label="'+to+'"]').waitFor()
        const c=saved?response.course:response
        assert.equal(c.rank,option.rank)
        assert.equal(saved?response.id:response.option_id,saved?plan.id:option.option_id)
        assert.equal(c.style,to)
        assert.equal(await loc('.style-confirm,.style-cancel,.style-apply').count(),0)
        assert.equal(await loc('.mode-days button').nth(1).getAttribute('aria-pressed'),'true')
        const ids=c.days.map(d=>d.stops.map(s=>s.place.id))
        assert.deepEqual(await loc('.guide-schedule > section').evaluateAll(els=>els.map(e=>[...e.querySelectorAll('.mode-map .route-stop-list li[data-id]')].map(l=>l.dataset.id))),ids)
        if(check.has(to))assert.deepEqual(check.get(to),c)
        check.set(to,c)
        const entry={rank,key,from,to,sameID:true,version:response.version??null,
          days:c.days.map(d=>({places:d.stops.map(s=>s.place.name_ko),free:d.mode_summary?.free_min,travel:d.mode_summary?.travel_min,partial:d.mode_summary?.known_free_min}))}
        const marker=key+' '+rank+' '+from+' → '+to
        const openers=views.length%2?[right,left]:[left,right]
        for(const [j,button]of openers.entries()){
          await button.click()
          await box.waitFor()
          if(j)assert.equal(await box.inputValue(),marker)
          else await box.fill(marker)
          await close()
        }
        if(saved)assert.deepEqual(await stored(plan.id),plan)
        assert.equal(audit.writes,fromWrites)
        assert.equal(audit.messages,fromChats)
        audit.transitions.push({...entry,edits:0,writes:0,draft:true})
        await log()
        if(views.length<3){
          await page.evaluate(()=>scrollTo(0,0))
          await shots(key+'-'+rank+'-'+to.replace('&',''))
        }
        views.push(to)
      }
      if(saved && i===2){
        const prior=await selected()
        const scroll=await loc('.overview-link').evaluate(el=>{el.scrollIntoView();return window.scrollY})
        await loc('.overview-link').click()
        // 두 번째 요약과 다섯 번째 상세 탐색기를 거쳐도 여행 맥락을 보존한다.
        await page.getByRole('tab').nth(4).click()
        await page.getByRole('tree').waitFor()
        await page.getByRole('tab').nth(1).click()
        await page.locator('[data-diagram=folders]').waitFor()
        await page.getByRole('tab').first().click()
        await page.goBack()
        await left.waitFor()
        await page.waitForTimeout(600)
        assert.equal(await selected(),prior)
        const restored=await page.evaluate(()=>scrollY)
        assert.ok(Math.abs(restored-scroll)<3,[scroll,restored].join('/'))
        await right.click()
        assert.match(await box.inputValue(),/saved 3/)
        await close()
        audit.admin={scroll,restored,prior,posts:audit.messages-fromChats,day:2}
        await log()
      }
    }
    await action(page,'추천 결과로').click()
    await grid.waitFor()
  }
  assert.equal(audit.writes,3)
  assert.equal(audit.transitions.length,36)
  await log()
  await page.goto(origin+'/#home')
}

// 전송 지연은 응답 순서만 바꾼다. 방문 선택·검산과 저장은 격리된 실제 API를 쓴다.
async function amend(page,{run,origin,result,post,action,login,logout}){
  const rank=3, option=result.options[rank-1]
  const loc=s=>page.locator(s)
  const modal=loc('dialog.trip-editor')
  const box=modal.locator('textarea')
  const names=c=>c.days.map(d=>d.stops.map(s=>s.place.name_ko))
  const report={rank,before:names(option),turns:[],creation:0,saved:0,order:[]}
  const record=async label=>{
    await writeFile(path.join(run,'edit.json'),JSON.stringify(report,null,2))
    await page.waitForTimeout(410)
    await page.screenshot({path:path.join(run,label+'.png')})
  }
  const read=async()=> (await page.request.get(origin+'/api/plans')).json().then(d=>d.plans)
  const ask=async text=>{
    await box.fill(text)
    const a=await post('travel/edit',()=>box.press('Enter'))
    report.turns.push({text,message:a.message,action:a.action,day:a.day,before:a.before})
    await loc('.edit-pending').waitFor({state:'hidden'})
    return a
  }
  const mode=s=>loc('.style-switch button[aria-label="'+s+'"]')

  const open=()=>loc('.trip-social:visible').first().click()
  page.on('request',r=>{
    if(r.method()!=='POST')return
    const url=new URL(r.url()).pathname
    if(url==='/api/plans')report.creation++
    if(url==='/api/travel/edit'){
      const msg=r.postDataJSON()
      if(msg.confirm && msg.kind==='plan')report.saved++
      report.order.push([msg.style,msg.kind,msg.day,!!msg.confirm])
    }
  })
  await loc('[data-option="'+option.option_id+'"] .compare-inspect').click()
  await loc('.mode-days button').nth(2).click()
  await mode('P&J').and(loc('[aria-pressed=true]')).waitFor()
  await post('travel/options/'+option.option_id+'/density',()=>mode('J').click())
  const timing=[]
  await page.route('**/density',async route=>{
    const style=route.request().postDataJSON().style
    const response=await route.fetch()
    await page.waitForTimeout(style==='P'?1350:50)
    timing.push(style)
    await route.fulfill({response}).catch(()=>{})
  })
  const pending=page.waitForRequest(r=>r.url().endsWith('/density'))
  await mode('P').click()
  await pending
  await mode('J').click()
  const endpoint='travel/options/'+option.option_id+'/density'
  const view=await post(endpoint,()=>mode('P&J').click())
  await page.waitForTimeout(1700)
  report.reversed={returned:timing,selected:await loc('.style-switch [aria-pressed=true]').getAttribute('aria-label'),shown:names(view)}
  assert.deepEqual(timing,['P&J','P'])
  assert.equal(report.reversed.selected,'P&J')
  await page.unroute('**/density')
  await open()
  await ask('홍대 NB 2 안 갈래')
  assert.deepEqual(report.order[0],['P&J','option',3,false])
  await record('candidate')
  await loc('.edit-cancel').click()
  assert.equal((await read()).length,0)
  await ask('홍대 NB2를 빼 줘')
  let changed
  if(process.argv.includes('--lost-option')){
    await page.route('**/api/travel/edit',async route=>{
      const response=await route.fetch()
      assert.equal(response.status(),200)
      changed=await response.json()
      await route.abort('failed')
    },{times:1})
    await loc('.edit-save').click()
    await modal.waitFor({state:'hidden'})
    report.recovered=true
  } else changed=await post('travel/edit',()=>loc('.edit-save').click())
  report.temporary=names(changed.option)
  assert.ok(!report.temporary.flat().some(n=>n.includes('NB2')))
  assert.equal((await read()).length,0)
  await loc('dialog.trip-editor').waitFor({state:'hidden'})
  await loc('.trip-updated').waitFor()
  const first=await post('plans',()=>loc('.save-option').click())
  await page.waitForURL('**/#plan/'+first.id)
  assert.deepEqual(names(first.course),report.temporary)
  assert.equal(first.style,'P&J')
  const views={}
  for(const style of ['J','P','P&J']){
    const v=await post('plans/'+first.id+'/preview',()=>mode(style).click())
    assert.equal(v.version,first.version)
    views[style]=names(v.course)
    assert.ok(!views[style].flat().some(n=>n.includes('NB2')))
    report.views=views
    await record('confirmed-'+style.replace('&',''))
  }
  await logout(page)
  await login(page,origin)
  await action(page,'마이페이지').click()
  await loc('a[href="#plans"]').first().click()
  await loc('a[href="#plan/'+first.id+'"]').click()
  await mode('P&J').waitFor()
  const plans=await read()
  assert.equal(plans.length,1)
  assert.deepEqual(plans[0],first)
  assert.equal(report.creation,1)
  assert.equal(report.saved,0)
  report.restore={count:plans.length,style:first.style,version:first.version,unchanged:true}
  await record('restored')
  await page.goto(origin+'/#home')
}
