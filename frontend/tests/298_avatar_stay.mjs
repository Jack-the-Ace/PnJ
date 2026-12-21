// 역할: 014가 준비한 격리 앱에서 같은 기분·스타일의 전송과 후속 응답, 실제 인물 노출을 검증한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 목록·집합, 08/02 94~116행 상태 분기.
// [PnJ 적용] 전사본은 로컬 자료로만 읽는다. 검증표에 원문과 회원 식별자를 남기지 않는다.
import assert from 'node:assert/strict'
import {readFile, writeFile} from 'node:fs/promises'
import path from 'node:path'
import {applyMode} from './243_trip_modes.mjs'
import {change} from './220_friend_chat.mjs'

export async function avatarStay(page,{origin,run,action,login,logout}) {
  const data=JSON.parse((await readFile(path.join(run,['finish-06','finish-07','finish-08'].includes(process.env.PNJ_CHECK_APP)?'../../avatar-stay/input/01_stay_cases.json':process.env.PNJ_CHECK_APP==='course-fix'?'../../input/01_stay_cases.json':'../input/01_stay_cases.json'),'utf8')).replace(/^\uFEFF/,''))
  const before=process.argv.includes('--stay-before')
  // 같은 여행을 다른 친구로 재실행할 때도 모든 화면에서 본인 사진만 실제 표시되어야 한다.
  const override=process.argv.find(arg=>arg.startsWith('--as-friend='))?.split('=')[1]
  if(override)assert.ok(['jun','min','mia','yuri'].includes(override))
  const report=[]
  const put=()=>writeFile(path.join(run,'stay-browser.json'),JSON.stringify(report,null,2))
  const loc=s=>page.locator(s)
  const draft=loc('.chat-compose textarea')
  const follow=loc('.chat-refine textarea:enabled')
  const capture=async(name,fullPage=false)=>{
    await page.evaluate(()=>document.fonts.ready)
    const rendered=await page.evaluate(()=>[...document.images].filter(e=>e.getBoundingClientRect().width>0&&e.currentSrc.includes('/friends/')).map(e=>[decodeURIComponent(e.currentSrc.split('/friends/')[1].split('?')[0]),e.naturalWidth]))
    if(override){
      assert.ok(rendered.length && rendered.every(([file,w])=>w>0 && file.toLowerCase().startsWith(override+'/')),JSON.stringify({name,rendered}))
    }
    report.push({name,rendered,overflow:await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)})
    await put()
    await page.screenshot({path:path.join(run,name+'.png'),fullPage})
  }
  const post=async (endpoint,doIt)=>{
    const [resp]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+endpoint&&r.request().method()==='POST',{timeout:125000}),doIt()])
    assert.ok(resp.ok(),endpoint+' '+resp.status())
    return [resp.request().postDataJSON(),await resp.json()]
  }
  const start=async (width,height,id)=>{
    await page.goto(origin+'/#home')
    await loc('a[href="#travel"]').first().waitFor()
    await page.setViewportSize({width,height})
    await page.goto(origin+'/#travel')
    await page.reload()
    const av=loc('.chat-avatar').first()
    await av.locator('.friend-opener:enabled').waitFor()
    if(await av.getAttribute('data-friend')!==id)await change(page,id)
    await draft.waitFor()
    await page.waitForTimeout(500)
  }
  // 캡처 전 실제로 그려진 친구와 경로를 검사한다. 보이지 않는 미리 읽기 요소는 제외한다.
  async function oneFace(label,owner,file,root='.chat-avatar') {
    const mark=loc(root+' img[src*="/'+owner+'/'+file+'?"]:visible').first()
    await mark.waitFor()
    await mark.evaluate(i=>i.decode())
    await page.waitForTimeout(240)
    await capture(label)
    const row=report.at(-1)
    assert.ok(row.rendered.some(([path])=>path===owner+'/'+file) && row.rendered.every(([path,w])=>path.startsWith(owner+'/') && w>0),JSON.stringify(row))
    assert.ok(row.overflow<=1)
  }
  // 메뉴가 없는 자동 숙소와 실제 객실 필수 조건을 각각 한·영 화면에서 확인한다.
  if(process.argv.includes('--stay-guards')){
    for(const [w,h,id] of [[1366,768,'C01'],[390,844,'C03']]){
      const c=data.cases.find(row=>row.id===id)
      await start(w,h,c.traveler)
      await draft.fill(c.mood)
      await post('travel/mood',()=>draft.press('Enter'))
      for(const [i,key]of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(c.dates[i])
      await action(page,'날짜 확인').click()
      await draft.fill(c.style)
      const [request,body]=await post('travel/recommend',()=>draft.press('Enter'))
      assert.equal(request.text,c.style)
      await follow.waitFor()
      report.push({id,status:body.status,count:body.options.length,reason:body.reason_code,room:body.room_conditions})
      if(id==='C01'){
        assert.ok(body.options.length && body.options.every(o=>o.days[0].lodging_request?.automatic && o.days[0].lodging_request.place_id))
        await loc('.chat-results .compare-choose').first().waitFor()
      }else{
        assert.equal(body.reason_code,'room_unverified')
        assert.equal(body.options.length,0)
        await loc('.trip-headline [role=status]').filter({hasText:'욕조'}).waitFor()
      }
      for(const lang of ['ko','en']){
        await page.waitForTimeout(400)
        if(id==='C03' && lang==='en')await loc('.trip-headline [role=status]').filter({hasText:'bathtub'}).waitFor()
        // 맨 위의 언어 버튼을 누른 뒤 같은 카드로 돌아와 두 언어를 한 위치에서 비교한다.
        await loc('.chat-result-heading').evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
        await capture(id+'-'+lang)
        assert.equal(report.at(-1).overflow,0)
        await loc('.proof-language').first().click()
      }
    }
    await page.goto(origin+'/#home')
    return
  }
  if(process.argv.includes('--portraits')){
    for(const [w,h]of [[1920,1080],[320,700]]){
      for(const who of ['Jun','Mia','Yuri','Min']){
        await start(w,h,who.toLowerCase())
        const card=who+'_1.png'
        await oneFace(w+'-'+who,who,who==='Min'?'Min_mood_1.webp':card)
        await loc('.proof-language').first().click()
        await draft.fill('I want to relax.')
        await post('travel/mood',()=>draft.press('Enter'))
        await loc('.chat-dates').waitFor()
        await oneFace(w+'-en-'+who,who,who==='Yuri'?'Yuri_ask_1.png':who==='Min'?'Min_ask_1.webp':card)
        await loc('.proof-language').first().click()
      }
      for(const [phrase,pose]of [['지금 너무 설레요.','excited'],['뜻밖의 선물을 받아서 너무 행복해요.','surprise'],
        ['오늘 회사 때문에 스트레스를 많이 받아요.','empathy'],['전시를 보고 싶어요.','ask']]){
        await start(w,h,'min')
        await draft.fill(phrase)
        await post('travel/mood',()=>draft.press('Enter'))
        await loc('.chat-dates').waitFor()
        await oneFace(w+'-'+pose,'Min','Min_'+pose+'_1.webp')
      }
      await start(w,h,'min')
      await draft.fill('오늘은 기분이 좋아요.')
      await post('travel/mood',()=>draft.press('Enter'))
      for(const [i,key]of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(data.cases[0].dates[i])
      await action(page,'날짜 확인').click()
      await draft.fill(data.cases[1].style)
      const sending=post('travel/recommend',()=>draft.press('Enter'))
      await oneFace(w+'-think','Min','Min_think_1.webp','[data-purpose=preparing]')
      const [,search]=await sending
      assert.ok(search.options.length,search.message)
      await follow.waitFor()
      await loc('.trip-amend:visible').first().click()
      const editor=loc('dialog.trip-editor textarea')
      await editor.fill('버스 기다리는 중')
      await page.waitForTimeout(460)
      await editor.press('Enter')
      await loc('.edit-reply').last().waitFor()
      await capture(w+'-talk')
      await page.waitForTimeout(1500)
      await editor.fill('둘째 날에 카페 추가하고 싶어')
      await editor.press('Enter')
      const courseButton=loc('dialog .edit-choice').nth(1)
      await courseButton.waitFor()
      await capture(w+'-which')
      // 첫 요청만 503으로 끊는다. 자동 복원된 글은 새 입력이 아니며 재시도는 실제 서버를 사용한다.
      await page.route('**/api/travel/edit',route=>route.fulfill({status:503,json:{detail:'temporary'}}),{times:1})
      await courseButton.click()
      await loc('.edit-retry:visible').last().waitFor()
      await page.waitForTimeout(460)
      assert.match(await editor.inputValue(),/카페/)
      await loc('.talk-portrait[data-face=sorry] img[src*="Min_sorry"]:visible').waitFor()
      await capture(w+'-error')
      const [,reply]=await post('travel/edit',()=>loc('.edit-retry:visible').last().click())
      await loc('.edit-pending').waitFor({state:'hidden'})
      await page.waitForTimeout(520)
      report.push({response:reply.ask,expression:reply.expression,added:!!reply.after})
      await capture(w+'-proposal')
      assert.equal(reply.action,'add')
      await loc('.talk-portrait img[src*="Min_present"]:visible').waitFor()
      await loc('.edit-cancel').last().click()
      await page.waitForTimeout(215)
      await capture(w+'-cancel')
      await page.keyboard.press('Escape')
    }
    await page.goto(origin+'/#home')
    return
  }
  for (const [w,h] of [[1366,768],[390,844]]) {
    const c=data.cases[0]
    const friend=override || c.traveler
    await start(w,h,friend)
    await capture(w+'-welcome')
    await draft.fill(c.mood)
    const [,mood]=await post('travel/mood',()=>draft.press('Enter'))
    for(const [idx,key]of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(c.dates[idx])
    await page.waitForTimeout(300)
    if(!before)assert.equal(await loc('.chat-avatar img[src*="Min_excited"]:visible').count(),0)
    await capture(w+'-mood')
    await action(page,'날짜 확인').click()
    await draft.fill(c.style)
    await capture(w+'-draft')
    const send=async (name,box,answer)=>{
      if(answer)await box.fill(answer)
      const [request,body]=await post('travel/recommend',()=>box.press('Enter'))
      assert.equal(request.text,c.style)
      assert.deepEqual([request.start_date,request.end_date],c.dates)
      assert.deepEqual(request.mood,mood.state)
      if(answer)assert.equal(request.refinements.at(-1),answer)
      await follow.waitFor()
      await page.waitForTimeout(520)
      const summary={name,status:body.status,emotions:mood.state.emotions,lines:request.text.split('\n').length,chars:request.text.length,
        message:body.message,action:body.dialog?.action,reply:body.dialog?.message,stay:body.stay_question,count:body.options.length,
        calls:body.retrieval?.map(r=>[r.tool,r.count,r.failure]),courses:body.options.map(o=>o.days.map(d=>d.stops.map(s=>[s.role,s.place.name_ko])))}
      report.push(summary)
      await capture(w+'-'+name)
      await capture(w+'-'+name+'-full',true)
      return body
    }
    const initial=await send('initial',draft)
    const resumed=await send('resume',follow,'추천해 줘')
    if (before) {
      assert.ok(initial.message.includes('객실') && resumed.message.includes('객실'),initial.message)
      continue
    }
    assert.ok(initial.options.length>0 && initial.stay_question,initial.message)
    assert.ok(resumed.keep_result && !resumed.retrieval?.length)
    await loc('.chat-results .meal-check').waitFor()
    await loc('.proof-language').first().click()
    await loc('.meal-check').filter({hasText:'Menu unverified'}).first().waitFor()
    await capture(w+'-en',true)
    await loc('.proof-language').first().click()
    await loc('.stay-confirm').scrollIntoViewIfNeeded()
    await capture(w+'-confirm')
    const pick=loc('.stay-confirm button').nth(w===1366?0:1)
    const [,result]=await post('travel/recommend',()=>pick.click())
    assert.ok(!result.stay_question && result.options.length,result.message)
    const option=result.options[0]
    const count=()=>loc('.guide-schedule > section .mode-map').evaluateAll(els=>els.map(el=>({
      ids:[...el.querySelectorAll('.route-stop-list li[data-id]')].map(n=>n.dataset.id),
      legs:[...el.querySelectorAll('.route-segments li')].map(n=>[n.dataset.from||null,n.dataset.to||null])})))
    const verify=async (s,stage)=>{
      const days=s.course.days
      await loc('.trip-guide .meal-check').waitFor()
      assert.equal(s.course.meal_request.status,'unverified')
      assert.deepEqual(await count(),days.map(d=>({ids:d.stops.map(x=>x.place.id),legs:d.legs.map(l=>[l.from_id||null,l.to_id||null])})))
      const hotels=days.slice(0,2).map(d=>d.lodging_request?.place_id || d.stay_over)
      assert.ok(hotels.every(Boolean),JSON.stringify(hotels))
      assert.equal(hotels[0]===hotels[1],w===1366)
      report.push({stage,style:s.style,hotels,menu:s.course.meal_request,route:await count()})
      await put()
    }
    const choice=loc('[data-option="'+option.option_id+'"] button.compare-choose')
    await choice.waitFor()
    await page.waitForTimeout(550)
    await loc('.chat-result-heading').scrollIntoViewIfNeeded()
    await capture(w+'-selected')
    const [,first]=await post('plans',()=>choice.click())
    await loc('.trip-guide').waitFor()
    await page.waitForTimeout(660)
    await capture(w+'-saved')
    assert.deepEqual(first.course.stop_ids,option.stop_ids)
    await verify(first,'saved')
    let last=first
    for(const style of ['P','P&J','J']){
      last=await applyMode(page,style)
      await verify(last,'mode')
      await capture(w+'-'+style.replace('&',''),true)
    }
    await logout(page)
    await login(page,origin)
    await action(page,'마이페이지').click()
    await loc('.friend-setting[data-friend="'+friend+'"] img:visible').first().waitFor()
    await capture(w+'-profile')
    await loc('a[href="#plans"]').first().click()
    const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/plans/'+last.id)),
      loc('a[href="#plan/'+last.id+'"]').click()])
    const restored=await response.json()
    assert.deepEqual(restored,last)
    await verify(restored,'restored')
    await loc('[data-role="guide"] img:visible').first().waitFor()
    await page.waitForTimeout(790)
    await capture(w+'-restored')
    if(['yuri','min'].includes(friend)){
      await loc('[data-role="letsgo"]').scrollIntoViewIfNeeded()
      await page.waitForTimeout(760)
      await capture(w+'-wave')
    }else assert.equal(await loc('[data-role="letsgo"]').count(),0)
    await loc('.trip-amend:visible').first().click()
    const editor=loc('dialog.trip-editor textarea')
    await editor.waitFor()
    await editor.fill('빼달라고 말한 적 없어요')
    await page.waitForTimeout(460)
    await capture(w+'-editor')
    const [,edit]=await post('travel/edit',()=>editor.press('Enter'))
    await loc('.edit-pending').waitFor({state:'hidden'})
    await page.waitForTimeout(380)
    report.push({action:edit.action,face:edit.expression})
    await capture(w+'-correction')
    await page.keyboard.press('Escape')
    await logout(page)
    await login(page,origin)
  }
}
