// [수업 기반] 01_Python/01_basic.py 69~83행 목록·집합과 08/02 분기 94~112행.
// [PnJ 적용] 014의 격리 회원·실제 관광 자료 → 카드, 저장본, 약도, 방문 변경을 같은 ID로 대조한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import {readFile,writeFile} from 'node:fs/promises'
import {change} from './220_friend_chat.mjs'

export async function verifyRoutes(page,{origin,run,action,login,logout}) {
  const report={initial:[],dialogs:[],layouts:[],actions:[],groups:[]}
  const record=()=>writeFile(path.join(run,'routes.json'),JSON.stringify(report,null,2))
  const l=s=>page.locator(s)
  const get=async path=>(await page.request.get(origin+'/api/'+path)).json()
  const plans=async()=>(await get('plans')).plans
  const read=plan=>get('plans/'+plan.id)
  const shot=async(name,element=page)=>{
    await element.screenshot({path:path.join(run,name+'.png'),animations:'disabled'})
    await record()
  }
  const post=async(route,click)=>{
    const [r]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+route && r.request().method()==='POST',{timeout:120000}),click()])
    assert.ok(r.ok(),route+' '+r.status())
    return r.json()
  }
  const names=c=>c.days.map(d=>d.stops.map(s=>s.place.name_ko))
  const mode=s=>l('.style-switch button[aria-label="'+s+'"]')
  const shown=s=>mode(s).and(l('[aria-pressed=true]')).waitFor()
  const mapIDs=()=>l('.guide-schedule > section').evaluateAll(els=>els.map(e=>[...e.querySelectorAll('.mode-map .route-stop-list li[data-id]')].map(v=>v.dataset.id)))
  const verifyMap=async c=>{
    await l('.mode-map .route-stop-list li[data-id]').first().waitFor({state:'attached'})
    const ids=await mapIDs()
    assert.deepEqual(ids,c.days.map(d=>d.stops.map(s=>s.place.id)))
    return ids
  }
  const resize=(width,height)=>page.setViewportSize({width,height})
  const frame=async(label,w,h,zoom=100)=>{
    await resize(w,h)
    await page.evaluate(z=>{document.documentElement.style.fontSize=z===100?'':z+'%'},zoom)
    await page.waitForTimeout(170)
    const excess=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
    report.layouts.push({label,w,h,zoom,excess})
    assert.ok(excess<=1,label+' overflow '+excess)
  }
  const group=async (variant,name)=>{
    const box=l('.trip-group--'+variant)
    await box.waitFor()
    await box.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}))
    const metrics=await box.evaluate(async el=>{
      const img=el.querySelector('img')
      await img.decode()
      const {width,height}=img.getBoundingClientRect()
      return {count:document.querySelectorAll('.trip-group').length,width,height,source:img.naturalWidth,group:decodeURI(img.src).includes('/friends/단체사진2.webp')}
    })
    assert.equal(metrics.count,1)
    assert.ok(metrics.source && metrics.group && metrics.width>0)
    report.groups.push({name,...metrics})
    await shot(name)
  }
  // 대기 중인 화면을 관찰하는 동안만 브라우저에서 응답을 보류한다. 서버와 앱에는 지연을 넣지 않는다.
  const hold=async (route,trigger,variant,name)=>{
    let release
    const wait=new Promise(r=>{release=r})
    await page.route('**/api/'+route,async r=>{const response=await r.fetch(); await wait; await r.fulfill({response})},{times:1})
    try{await trigger();await group(variant,name)}finally{release()}
  }
  const events=r=>{
    const url=new URL(r.url()).pathname
    if(r.method()==='POST' && ['/api/plans','/api/travel/edit'].includes(url)){
      const {style,confirm}=r.postDataJSON()
      report.actions.push({url,style,confirm:!!confirm})
    }
  }
  page.on('request',events)
  const entry=async hash=>{await page.goto(origin+'/#'+hash)}
  const draft=l('.chat-compose textarea')
  const card=i=>l('.compare-grid').first().locator('.chat-course').nth(i)
  const sample=JSON.parse((await readFile(path.join(run,'../../course-fix/input/01_stay_cases.json'),'utf8')).replace(/^\uFEFF/,'')).cases[0]
  const travel=async (other=null,relax=false)=>{
    await entry('travel')
    await page.reload()
    await l('.friend-opener:enabled').first().waitFor()
    if(!await l('.chat-avatar[data-friend=min]').count())await change(page,'min')
    await draft.fill(relax?'편하게 쉬고 싶어':other?'설레요':sample.mood)
    await post('travel/mood',()=>draft.press('Enter'))
    for(const [i,key]of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(sample.dates[other?1:i])
    await action(page,'날짜 확인').click()
    const quiet='마포구에서 첫째 날 밤에 술 마시고 춤춘 뒤 근처 호텔에서 하루 묵고 싶어. 이튿날에는 오후 1시까지 자고 세 시쯤부터 주변 맛집과 산책. 마지막 날은 아침 조깅, 체크아웃, 점심, 기념품 쇼핑 후 귀가. 둘째 날은 날씨 무관. 셋째 날 비나 눈은 피하고 싶어. 3일차에 비나 눈이 내린다면 알려줘.\n여행 중 한 끼는 대패삼겹살 식당에서 냉동삼겹살을 꼭 먹고 싶어요.'
    await draft.fill(relax?quiet:other || sample.style)
    const start=Date.now()
    const results=await post('travel/recommend',async()=>{
      await draft.press('Enter')
      if(!other)await group('wide','group-search')
    })
    await card(0).waitFor()
    const os=results.options
    report.initial.push({ms:Date.now()-start,question:!!results.stay_question,options:os.map(c=>({rank:c.rank,alternative:!!c.alternative,score:c.personalization?.score,visits:names(c)}))})
    await record()
    assert.deepEqual(os.map(c=>c.rank),[1,2,3])
    assert.equal(new Set(os.map(c=>c.option_id)).size,3)
    assert.equal(new Set(os.map(c=>[...c.stop_ids].sort().join('|'))).size,3)
    assert.equal(await l('.compare-grid').first().locator('article.chat-course').count(),3)
    assert.equal(await l('.chat-shortage').count(),0)
    await shot(other?'alternative':'seoul',l('.chat-results'))
    return os
  }
  const select=async(i,retry=false)=>{
    const btn=card(i).locator('.compare-choose')
    const writes=()=>report.actions.filter(x=>x.url==='/api/plans').length
    const before=writes()
    await page.evaluate(()=>{
      window.firstViews=[]
      const observe=new MutationObserver(()=>{
        const tab=document.querySelector('.style-switch [aria-pressed=true]')
        if(tab){window.firstViews.push(tab.getAttribute('aria-label'));observe.disconnect()}
      })
      observe.observe(document.body,{subtree:true,childList:true})
    })
    if(retry){
      await page.route('**/api/plans',async route=>{
        const response=await route.fetch()
        assert.equal(response.status(),200)
        await route.abort('failed')
      },{times:1})
      await btn.evaluate(b=>{b.click();b.click()})
      await l('.chat-results [role=alert]').first().waitFor()
      assert.equal(writes(),before+1)
    }
    const plan=await post('plans',()=>btn.click())
    await shown('P&J')
    assert.equal(writes(),before+(retry?2:1))
    assert.equal(plan.style,'P&J')
    assert.equal(plan.course.style,'P&J')
    assert.equal(plan.course.rank,i+1)
    assert.deepEqual(await page.evaluate(()=>window.firstViews),['P&J'])
    assert.deepEqual(await read(plan),plan)
    await verifyMap(plan.course)
    ;(report.saves??=[]).push({rank:i+1,style:plan.style,retry,visits:names(plan.course),version:plan.version,stored:(await plans()).length})
    await shot('plan-'+report.saves.length)
    return plan
  }
  const restore=async plan=>{
    await logout(page)
    await login(page,origin)
    await entry('plans')
    const link=l('a[href="#plan/'+plan.id+'"]')
    await link.click()
    await shown(plan.style)
    assert.deepEqual(await read(plan),plan)
    await verifyMap(plan.course)
    ;(report.restored??=[]).push({style:plan.style,rank:plan.course.rank,version:plan.version})
    await record()
  }
  await resize(1366,768)
  const switchMode=async (plan,style)=>{
    const v=await post('plans/'+plan.id+'/preview',()=>mode(style).click())
    await shown(style)
    assert.equal(v.style,style)
    assert.equal(v.id,plan.id)
    await verifyMap(v.course)
    return v
  }
  if(process.argv.includes('--trial04')){
    const os=await travel('초록빛 공원에 가고 싶어')
    const stops=os[0].days.flatMap(day=>day.stops)
    assert.ok(stops.some(s=>s.place.activities?.includes('자연')))
    assert.equal(report.actions.length,0)
    await shot('trial04-response')
    await record()
    page.off('request',events)
    return
  }
  if(process.argv.includes('--daily')){
    const {checkDaily}=await import('./323_daily.mjs')
    await checkDaily(page,{origin,l,travel,report,select,frame,shot,restore,read,record,login,logout})
    page.off('request',events)
    return
  }
  if(process.argv.includes('--finish08')){
    const {verifyChanges}=await import('./315_trip_changes.mjs')
    await verifyChanges(page,{run,report,l,read,names,post,shot,travel,select,restore,switchMode,verifyMap,entry,record,card,frame,plans})
    page.off('request',events)
    return
  }
  const alternative=process.argv.includes('--reserve07') || process.argv.includes('--zero07')
  // 가로채기 없이 같은 문서에서 다시 연다. 304 응답과 실제 파일 전송을 구별한다.
  if(process.argv.includes('--network07')){
    assert.ok(process.argv.includes('--cache-check'))
    await page.evaluate(()=>performance.setResourceTimingBufferSize(2000))
    const metrics=()=>page.evaluate(()=>performance.getEntriesByType('resource')
      .filter(e=>decodeURI(e.name).includes('/friends/단체사진2.webp'))
      .map(e=>[e.transferSize,e.encodedBodySize]))
    for(const width of [1366,390,320]){
      await frame('network',width,width===320?700:768,width===320?150:100)
      await entry('plans')
      await group('empty','cache-'+width)
      const next=l('.saved-trips .page-title a[href="#travel"]')
      if(width===1366)await next.press('Enter')
      else await next.tap()
      await draft.waitFor()
      await entry('home')
      await l('.trip-group').waitFor({state:'detached'})
    }
    report.network=await metrics()
    await record()
    assert.equal(report.network.filter(([size])=>size>1024).length,1)
    page.off('request',events)
    return
  }
  // 따로 요청한 두 응답을 순서대로 보류하고 사진 오류와 빈 수첩·API 오류를 구별한다.
  if(process.argv.includes('--group07')){
    await page.emulateMedia({reducedMotion:'reduce'})
    const match=url=>decodeURI(url.pathname)==='/friends/단체사진2.webp'
    const delayed=async (url,fn)=>{
      let release
      const wait=new Promise(done=>{release=done})
      await page.route('**/api/'+url,async route=>{
        const response=await route.fetch()
        await wait
        await route.fulfill({response}).catch(()=>{})
      },{times:1})
      try{await fn()}finally{release()}
    }
    for(const fault of ['404','corrupt','delay']){
      await entry('home')
      let release
      const wait=new Promise(done=>{release=done})
      await page.route(match,async r=>{
        if(fault==='delay'){await wait;await r.continue().catch(()=>{});return}
        await r.fulfill({status:fault==='404'?404:200,contentType:'image/webp',body:'broken'})
      })
      await delayed('plans',async()=>{
        await entry('plans')
        const text=l('.trip-group--compact [class=group-message]')
        await text.waitFor()
        assert.match(await text.innerText(),/계획/)
        if(fault!=='delay')await l('.trip-group img[hidden]').waitFor({state:'attached'})
        await shot('photo-'+fault)
      })
      await l('.trip-group--empty').waitFor()
      await entry('home')
      release()
      await page.unroute(match)
      assert.equal(await l('.trip-group').count(),0)
    }
    await page.route('**/api/plans',r=>r.abort(),{times:1})
    await entry('plans')
    await l('.saved-trips [role=alert]').waitFor()
    assert.equal(await l('.trip-group').count(),0)
    await l('.saved-trips .error button').press('Enter')
    await l('.trip-group--empty').waitFor()
    // 3안이 정상 반환되는 중에 나간 뒤, 뒤늦은 응답이 새 입력창을 덮지 않는지 확인한다.
    await entry('travel')
    await draft.fill('기대돼요')
    await post('travel/mood',()=>draft.press('Enter'))
    for(const key of ['시작일','종료일'])await page.getByLabel(key,{exact:true}).fill(sample.dates[1])
    await action(page,'날짜 확인').click()
    await draft.fill('서울에서 한강 공원 산책하고 싶어요')
    let done,release,payload
    const responded=new Promise(resolve=>{done=resolve})
    const holdImage=new Promise(resolve=>{release=resolve})
    await page.route(match,async r=>{await holdImage;await r.continue().catch(()=>{})},{times:1})
    await page.route('**/api/travel/recommend',async r=>{
      const response=await r.fetch()
      payload=await response.json()
      await r.fulfill({response}).catch(()=>{})
      done()
    },{times:1})
    await draft.press('Enter')
    await l('.trip-group--wide').waitFor()
    await entry('home')
    await l('.trip-group').waitFor({state:'detached'})
    await entry('travel')
    await draft.waitFor()
    release()
    await responded
    await page.waitForTimeout(150)
    assert.equal(await l('.trip-group,.chat-results').count(),0)
    await page.unroute(match)
    await page.route(match,r=>r.fulfill({status:404,body:''}))
    await travel('서울에서 한강 공원 산책하고 싶어요')
    assert.equal(await l('.trip-group').count(),0)
    await page.unroute(match)
    // API의 실제 응답을 즉시 돌려줘서 종료 후 늦게 받은 사진이 다시 나타나지 않는지 검사한다.
    let late
    const imageWaiting=new Promise(resolve=>{late=resolve})
    await page.route(match,async route=>{await imageWaiting;await route.continue().catch(()=>{})})
    await page.route('**/api/travel/recommend',route=>route.fulfill({json:payload}),{times:1})
    try{
      await travel('서울에서 한강 공원 산책하고 싶어요')
      assert.equal(await l('.trip-group').count(),0)
    }finally{late()}
    await page.unroute(match)
    await page.waitForTimeout(200)
    assert.equal(await l('.trip-group').count(),0)
    report.imageFailures=['fast-replay','404','corrupt','delay','list-error/retry','leave-during-search','recommend-404']
    await record()
    await entry('home')
    page.off('request',events)
    return
  }
  if(process.argv.includes('--stay07')){
    const os=await travel(null,true)
    assert.ok(!os[0].alternative && os.slice(1).every(c=>c.alternative))
    await l('.meal-check').first().waitFor()
    await l('.second-night').waitFor()
    const answer=await post('travel/recommend',()=>l('.stay-confirm button').last().click())
    assert.equal(answer.options.length,3)
    await l('[data-option="'+answer.options[0].option_id+'"]').waitFor()
    await shot('stay-followup',l('.chat-results'))
    await select(2)
    await entry('home')
    page.off('request',events)
    return
  }
  if(process.argv.includes('--legacy07')){
    // 지난 선택 계약으로 별도 회원의 진행 중 여행을 준비하고, 화면 비교 뒤 저장 원본을 다시 읽는다.
    const options=await travel()
    for(const [i,style] of ['P','J'].entries()){
      const send=async (url,method,data)=>{
        const r=await page.request.fetch(origin+'/api/'+url,{method,data,headers:{Origin:origin}})
        assert.equal(r.status(),200)
        return r.json()
      }
      const old=await send('plans','POST',{option_id:options[i].option_id,style})
      const fixed=await send('plans/'+old.id+'/progress','PATCH',{action:'next',revision:0})
      assert.equal(fixed.style,style)
      assert.ok(Object.values(fixed.progress.visits).includes('visited'))
      await entry('plan/'+old.id)
      await shown(style)
      await switchMode(fixed,'P&J')
      await restore(fixed)
      await shot('legacy-'+style)
    }
    await travel()
    await select(2)
    await entry('home')
    await record()
    page.off('request',events)
    return
  }
  if(!alternative){
    await hold('plans',()=>entry('plans'),'compact','group-loading')
    for(const w of [1366,390,320]){
      await frame('empty',w,w===390?844:768,w===320?150:100)
      await group('empty','empty-'+w)
    }
    await frame('start',1366,768)
  }
  const dialog=l('dialog.trip-editor')
  const chat=dialog.locator('textarea')
  const ask=async (words,name)=>{
    await chat.fill(words)
    const a=await post('travel/edit',()=>chat.press('Enter'))
    await l('.edit-pending').waitFor({state:'hidden'})
    report.dialogs.push({name,words,day:a.day,action:a.action,before:a.before,after:a.after,message:a.message,visits:a.course&&names(a.course)})
    await record()
    assert.ok(a.token,name+': '+a.message)
    await dialog.locator('.edit-save').waitFor()
    await shot(name)
    return a
  }
  const close=async()=>{
    await dialog.locator('.edit-close').click()
    await page.waitForFunction(()=>!history.state?.pnjEditing)
  }
  const confirm=async plan=>{
    await post('travel/edit',()=>dialog.locator('.edit-save').evaluate(b=>{b.click();b.click()}))
    await dialog.waitFor({state:'hidden'})
    await l('.trip-updated').waitFor()
    await page.waitForFunction(()=>!history.state?.pnjEditing)
    const stored=await read(plan)
    assert.equal(stored.version,plan.version+1)
    await verifyMap(stored.course)
    return stored
  }
  const recordDay=async (plan,key)=>{
    const d=plan.course.days[2]
    const area=l('.guide-schedule > section').nth(2)
    report[key]={style:plan.style,visits:names(plan.course)[2],legs:d.legs,summary:d.mode_summary,slots:d.slots}
    await area.locator('.mode-map').scrollIntoViewIfNeeded()
    await page.waitForTimeout(2500)
    await shot(key+'-map',area.locator('.mode-map'))
    await shot(key+'-schedule',area)
  }
  if(!alternative){
    await travel()
    for(const [w,h,z] of [[1920,1080,100],[1366,768,100],[844,390,100],[390,844,100],[320,700,100],[320,700,150],[683,384,100]]){
      for(const en of [false,true]){
        if(en)await l('.proof-language').first().click()
        await frame('cards-'+(en?'en':'ko'),w,h,z)
        const visibleLabels=await l('.compare-grid').first().evaluate(el=>[el.innerText,...Array.from(el.querySelectorAll('[title],[aria-label]'),e=>e.title+' '+e.getAttribute('aria-label'))].join(' '))
        assert.doesNotMatch(visibleLabels,/자동 *저장|auto[- ]?save/i)
        const hints=await l('.choose-area .chat-save-hint').allTextContents()
        assert.deepEqual(hints.slice(0,3),Array(3).fill(en?'You’ll see the P&J version first :)':'선택시 P&J버전으로 먼저 보여집니다 :)'))
        for(let i=0;i<3;i++){
          if(!await card(i).isVisible())await l('.compare-grid').first().getByRole('tab').nth(i).click()
          const box=card(i).locator('.choose-area')
          const noOverlap=await box.evaluate(e=>e.querySelector('.chat-save-hint').getBoundingClientRect().bottom<=e.querySelector('button').getBoundingClientRect().top+1 && e.scrollWidth<=e.clientWidth+1)
          assert.ok(noOverlap,'choose-area '+w)
          if(!i)await shot('choose-'+w+'-'+z+(en?'-en':''),box)
        }
        if(en)await l('.proof-language').first().click()
      }
    }
    await frame('save',1366,768)
    const first=await select(0)
    await l('.mode-days button').nth(2).click()
    const original=await switchMode(first,'J')
    assert.deepEqual(names(original.course)[2],['망원한강공원','산띠','나이키 스타일 홍대'])
    await recordDay(original,'before')
    await l(process.argv.includes('--talk08')?'.trip-social:visible':'.trip-amend:visible').first().click()
    const words=['마지막에 나이키는 빼고 거기 대신 카페로 대체해줘','아니, 그냥 맨 마지막 장소인 나이키를 빼달라고 그냥','나이키스타일 홍대 방문 대신 근처 카페로 변경']
    for(const fresh of [false,true])for(const [i,word] of words.entries()){
      if(fresh)await dialog.locator('.talk-reset').click()
      const answer=await ask(word,(fresh?'fresh':'thread')+(i+1))
      assert.equal(answer.day,3)
      assert.ok(answer.before.includes('나이키'))
      assert.equal(answer.action,i===1?'remove':'cafe')
      assert.deepEqual(names(answer.course)[2],['망원한강공원','산띠',...(i===1?[]:[answer.after])])
      assert.deepEqual(await read(first),first)
    }
    if(!process.argv.includes('--replace07')){
      await dialog.locator('.edit-cancel').click()
      assert.deepEqual(await read(first),first)
      await ask(words[1],'remove')
    }
    const now=await confirm(first)
    await recordDay(now,'after')
    assert.ok(!names(now.course).flat().some(n=>n.includes('나이키')))
    for(const style of ['P','P&J','J']){
      const v=await switchMode(now,style)
      assert.ok(!names(v.course).flat().some(n=>n.includes('나이키')))
    }
    await restore(now)
    await entry('plans')
    for(const w of [1366,390,320]){
      await frame('badge',w,768,w===320?150:100)
      await group('badge','notebook-'+w)
    }
    await frame('itinerary',1366,768)
    await hold('plans/'+now.id,()=>l('a[href="#plan/'+now.id+'"]').click(),'compact','group-detail')
    await shown(now.style)
  }else{
    // 실시간 관광 조회가 끊긴 격리 서버에서도 실제 대안 세 개가 모두 선택 가능해야 한다.
    for(let i=0;i<3;i++){
      const os=await travel('서울에서 독립서점에 가고 싶어요.')
      assert.ok(os.every(c=>c.alternative && c.personalization.score===0))
      if(i===0){
        for(let n=0;n<3;n++){
          await card(n).locator('[data-info=reason]').click()
          assert.match(await card(n).locator('.chat-fit').innerText(),/0[.]00%/)
        }
        await shot('score-zero',l('.chat-results'))
      }
      await card(i).locator('.compare-inspect').click()
      await shown('P&J')
      for(const key of ['P','J']){
        await post('travel/options/'+os[i].option_id+'/density',()=>mode(key).click())
        await shown(key)
      }
      await action(page,'추천 결과로').click()
      assert.equal((await plans()).length,i)
      const saved=await select(i,i===2)
      assert.equal((await plans()).length,i+1)
      await restore(saved)
      const visits=names(saved.course).flat()
      assert.ok(visits.length>1,'대안의 실제 방문 수 확인')
      await l('.trip-amend:visible').first().click()
      const proposal=await ask(visits.at(-1)+' 방문은 빼 줘','reserve-remove-'+(i+1))
      assert.deepEqual(names(proposal.course).flat(),visits.slice(0,-1))
      assert.deepEqual(await read(saved),saved)
      if(i<2){
        await dialog.locator('.edit-cancel').click()
        await close()
        assert.deepEqual(await read(saved),saved)
      }else{
        const updated=await confirm(saved)
        assert.deepEqual(names(updated.course).flat(),visits.slice(0,-1))
        await restore(updated)
      }
    }
  }
  page.off('request',events)
  assert.equal(report.actions.filter(e=>e.confirm).length,1)
  await record()
  await entry('home')
}
