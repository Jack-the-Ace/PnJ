// [수업 기반] 01_Python/01_basic.py 69~83행 목록과 사전, 08/02 조건 분기 94~116행.
// [PnJ 적용] 선택 입력과 초안을 구분해 개발 앱의 세 요청, 실제 회신과 다음 화면을 검사한다.
import {applyMode} from './243_trip_modes.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import { readFile, writeFile } from 'node:fs/promises'
import { change } from './220_friend_chat.mjs'

export async function naturalTrip(page,{origin,run,action,project,login,logout,baseline}){
  const spec=JSON.parse(await readFile(path.join(project,'PnJ_12_9/pnj_natural_language_cases.json'),'utf8'))
  const inputs=Object.values(spec.recorded_inputs)
  const req='/api/travel/recommend'
  let posts=0
  page.on('request',r=>{if(new URL(r.url()).pathname===req)posts++})
  await page.setViewportSize({width:1366,height:900})
  await page.goto(origin+'/#travel')
  await page.locator('.friend-opener:enabled').first().waitFor()
  await change(page,'yuri')
  await action(page,'기분 생략').click()
  for(const [i,title] of ['시작일','종료일'].entries())await page.getByLabel(title,{exact:true}).fill(spec.initial_state.date_range[i])
  await action(page,'날짜 확인').click()
  for(const [i,text] of inputs.entries()){
    const input=page.locator(i?'.chat-refine textarea':'.chat-compose textarea')
    await input.fill(text)
    assert.equal(posts,i)
    const [response]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname===req,{timeout:125000}),input.press('Enter')])
    assert.equal(response.status(),200)
    const body=await response.json()
    const payload=response.request().postDataJSON()
    assert.equal(payload.text,inputs[0])
    assert.deepEqual(payload.refinements||[],inputs.slice(1,i+1))
    await page.locator('.chat-refine textarea:enabled').waitFor()
    const record={turn:i+1,requestDates:[payload.start_date,payload.end_date],turnCount:payload.refinements?.length||0,
      status:body.status,action:body.dialog?.action,dates:[body.start_date,body.end_date],state:body.state,
      tools:body.retrieval,message:body.message,reason:body.reason_code,weather:body.weather_plan,needs:body.trip_needs,
      options:body.options.map(c=>({ids:c.stop_ids,steps:c.days[0].route_steps}))}
    await writeFile(path.join(run,'turn-'+(i+1)+'.json'),JSON.stringify(record,null,2))
    const history=page.locator('.chat-history')
    if(await history.count())await history.evaluate(node=>node.open=true)
    if(!i) await page.locator('.chat-refine textarea').fill(inputs[1])
    await page.evaluate(()=>scrollTo(0,0))
    await page.screenshot({path:path.join(run,'turn-'+(i+1)+'.png'),fullPage:true,animations:'disabled'})
    assert.equal(posts,i+1)
    if(baseline){
      assert.match(body.message,/요청한 활동이나 지역/)
      assert.equal(body.options.length,0)
    }else{
      assert.doesNotMatch(body.message,/요청한 활동이나 지역/)
      assert.equal(await page.locator('.chat-shortage').count(),0)
      assert.equal(body.trip_needs.meal,'고기 식사')
      assert.ok(body.trip_needs.drink && body.trip_needs.tv && body.trip_needs.lodging==='모텔')
      assert.equal(body.weather_plan.rain,'required')
      assert.equal(body.weather_plan.windows.length,i?6:1)
      if(i) assert.deepEqual(body.weather_plan.windows,spec.expected_date_windows)
      assert.ok(body.retrieval.some(row=>row.tool==='recommendation_candidates' && row.count>0))
    }
  }
  if(!baseline) {
    const shot=async name=>{
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1), name)
      // 가로 넘침 없이도 제목이 한 글자 폭으로 찌그러질 수 있으므로 실제 너비도 검사한다.
      const heading=page.locator('.chat-results .trip-headline h2')
      if(await heading.isVisible())assert.ok((await heading.boundingBox()).width>=90,name)
      await page.screenshot({path:path.join(run,name+'.png'),fullPage:true,animations:'disabled'})
    }
    const receive=async (url,fire,method='POST')=>{
      const [res]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+url && r.request().method()===method,{timeout:125000}),fire()])
      assert.equal(res.status(),200)
      return res.json()
    }
    const extra=[]
    const ask=async text=>{
      const input=page.locator('.chat-refine textarea')
      await input.fill(text)
      const before=posts
      const data=await receive('travel/recommend',()=>input.press('Enter'))
      await page.locator('.chat-refine textarea:enabled').waitFor()
      assert.equal(posts,before+1)
      extra.push({action:data.dialog.action,needs:data.trip_needs,reason:data.reason_code,weather:data.weather_plan,
        visits:data.options.map(c=>c.stop_ids),count:data.options.length})
      return data
    }
    await page.locator('.weather-decision details').first().evaluate(n=>{n.open=true})
    await shot('forecasts')
    await page.locator('.weather-decision details').first().evaluate(n=>{n.open=false})
    await page.setViewportSize({width:390,height:844})
    await shot('mobile')
    const yes=await ask('응, 장소부터 보여 줘')
    assert.equal(yes.weather_plan.rain,'required')
    if(yes.weather_plan.status==='unknown')assert.equal(yes.start_date,null)
    if(yes.options.length){
      const first=yes.options[0]
      const card=page.locator('[data-option="'+first.option_id+'"]')
      const saved=await receive('plans',()=>card.locator('button.btn.primary').click())
      const trip=page.locator('.trip-guide')
      await trip.waitFor()
      assert.deepEqual(saved.course.stop_ids,first.stop_ids)
      assert.equal(saved.course.weather_notice,first.weather_notice)
      const url='plans/'+saved.id
      for (const style of ['P','P&J','J']){
        const updated=await applyMode(page,style)
        assert.deepEqual(updated.course,{...saved.course,style})
        await trip.locator('.ordered-visits[data-guide="'+style+'"]').waitFor()
      }
      await shot('saved')
      await action(page,'추천 결과로').click()
      const other=await ask('다른 곳으로')
      assert.equal(other.dialog.action,'more')
      assert.ok(other.keep_result || other.options.every(c=>c.stop_ids.every(id=>!yes.options.some(p=>p.stop_ids.includes(id)))))
      const noDrink=await ask('술은 빼 줘')
      assert.ok(!noDrink.trip_needs.drink && noDrink.trip_needs.tv && noDrink.trip_needs.lodging==='모텔')
      const lift=await ask('비가 와도 괜찮아')
      assert.equal(lift.weather_plan.rain,'withdrawn')
      assert.equal(lift.trip_needs.drink,false)
      await shot('withdraw')
      await logout(page)
      await login(page,origin)
      await action(page,'마이페이지').click()
      await page.locator('a[href="#plans"]').first().click()
      const restored=await receive(url,()=>page.locator('a[href="#plan/'+saved.id+'"]').click(),'GET')
      assert.equal(restored.style,'J')
      assert.deepEqual(restored.course,saved.course)
      await trip.waitFor()
      await shot('restored')
    }
    // 검증 기준일 다음날부터의 이틀도 조회한다. 예보를 무조건 맑음으로 가정하지 않는다.
    await page.goto(origin+'/#home')
    await page.locator('a[href="#travel"]').first().waitFor()
    await page.goto(origin+'/#travel')
    await action(page,'기분 생략').click()
    for(const [i,title] of ['시작일','종료일'].entries()){
      const day=new Date(spec.test_now)
      day.setUTCDate(day.getUTCDate()+i+1)
      await page.getByLabel(title,{exact:true}).fill(day.toISOString().slice(0,10))
    }
    await action(page,'날짜 확인').click()
    const input=page.locator('.chat-compose textarea')
    await input.fill(inputs[0])
    const short=await receive('travel/recommend',()=>input.press('Enter'))
    assert.equal(short.weather_plan.flexible,false)
    assert.equal(short.weather_plan.windows.length,1)
    assert.ok(short.trip_needs.drink)
    await page.locator('.weather-decision details').first().evaluate(n=>{n.open=true})
    await shot('short-range')
    await writeFile(path.join(run,'checks.json'),JSON.stringify({extra,near:{visits:short.options.map(c=>c.stop_ids),forecast:short.weather_plan}},null,2))
  }
  await page.goto(origin+'/#home')
  return '선택 날짜·기분 생략·최초 요청과 초안·후속 2회 확인'
}
