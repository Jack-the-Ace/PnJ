// [수업 기반] 01_Python/01_basic.py 69~83행 사전·목록, 08/02 조건 분기 94~110행.
// [PnJ 적용] 014의 격리 회원으로 최초 응답과 저장·재조회 시점의 날짜별 방문 ID를 비교한다.
import {applyMode,itinerary} from './243_trip_modes.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import {writeFile} from 'node:fs/promises'
import {change} from './220_friend_chat.mjs'

export async function multiday(page,{run,origin,action,login,logout,baseline}) {
  const mood='회사에서 대규모프로젝트를 진행하느라 많이 지쳤어... 하지만 오늘 프로젝트가 완료되었기 때문에, 힘들더라도 뭔가 활동적인 경험을 하고싶어...'
  const request='밤 늦게까지 술을 마시며 예쁜 여자들과 춤을 추고 싶고, 그곳 근처의 호텔에서 하루 묵고싶어. 예산은 얼마든 상관없고, 사람이 너무 적은 한산한 동네는 피하고 싶어...'
  const input=page.locator('.chat-compose textarea')
  async function receive(url,act,method='POST'){
    const [r]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+url && r.request().method()===method,{timeout:125000}),act()])
    assert.equal(r.status(),200)
    return r.json()
  }
  for(const [width,height] of [[1366,900],[390,844]]){
    const actual=async (role,file)=> {
      const image=page.locator('[data-role="'+role+'"] img[data-present="ready"]').first()
      await image.scrollIntoViewIfNeeded({timeout:4000})
      await image.evaluate(el=>el.decode())
      assert.ok(decodeURIComponent(await image.getAttribute('src')).includes(file),role)
    }
    const settle=async ()=>{
      for(const el of await page.locator('.day-visit .place-view').all())await el.scrollIntoViewIfNeeded()
      await page.locator('.day-visit [data-stage="loading"]').first().waitFor({state:'hidden'})
    }
    const shot=async label=>{
      await page.screenshot({path:path.join(run,width+'-'+label+'.png'),animations:'disabled',fullPage:true})
      if(!baseline)assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),label)
    }
    await page.setViewportSize({width,height})
    await page.goto(origin+'/#travel')
    const who=page.locator('.chat-avatar').first()
    await who.locator('.friend-opener:enabled').waitFor()
    if(await who.getAttribute('data-friend')!=='yuri')await change(page,'yuri')
    await input.fill(mood)
    const feeling=await receive('travel/mood',()=>input.press('Enter'))
    for(const [i,key] of ['시작일','종료일'].entries())await page.getByLabel(key,{exact:true}).fill(['2026-12-24','2026-12-26'][i])
    await action(page,'날짜 확인').click()
    await input.fill(request)
    const body=await receive('travel/recommend',async()=>{
      await input.press('Enter')
      await page.locator('.chat-cancel').first().waitFor({timeout:1800}).catch(()=>{})
      if(!baseline) {
        await page.locator('[data-role="preparing"] img[src*="think"][data-present="ready"]').waitFor({timeout:6000})
        await actual('preparing','Yuri_think')
        assert.equal(await page.locator('.place-status').count(),0)
      }
      await shot('busy')
    })
    await page.locator('.chat-refine textarea:enabled').waitFor()
    const view=c=>({concept:c.concept,story:c.daily_story,score:c.personalization.score,kind:c.kind,ids:c.stop_ids,evidence:c.request_evidence,days:c.days.map(d=>({...d,stops:d.stops.map(s=>[s.place.id,s.place.name_ko])}))})
    const checks={feeling,decision:body.day_decisions,state:body.state,status:body.status,tools:body.retrieval,message:body.message,options:body.options.map(view)}
    const save=()=>writeFile(path.join(run,width+'-result.json'),JSON.stringify(checks,null,2))
    await save()
    if(!baseline){
      assert.match(feeling.empathy,/프로젝트.+지치.+즐기/)
      assert.equal(body.options.length,3)
      assert.equal(new Set(body.options.map(o=>[...o.stop_ids].sort().join())).size,3)
      await actual('present','Yuri_present')
      for(const c of body.options){
        const [a,b,z]=c.days
        assert.ok(c.days.every(d=>d.stops.length && !d.free_day))
        assert.ok(a.slots.some(r=>r.next_day && r.end_date===b.date))
        assert.equal(a.lodging_request.night,a.date)
        assert.equal(a.lodging_request.checkout,b.date)
        assert.equal(a.lodging_request.status,'candidate')
        assert.ok(b.slots.find(s=>s.id).from>='11:00')
        assert.ok(z.slots.some(r=>r.label==='점심' && r.id))
        assert.ok(c.request_evidence.every(e=>e.label!=='자유 시간'))
      }
      // 기본 비교에는 대표 사진이 없다. 순위별 실제 방문과 눌렀을 때 열린 사진이 같은지 확인한다.
      const grid=page.locator('.chat-course-grid').first()
      assert.equal(await grid.locator('.place-view').count(),0)
      const tabs=grid.locator('.compare-tabs [role=tab]:visible')
      for(const [i,option] of body.options.entries()){
        if(await tabs.count())await tabs.nth(i).tap()
        const card=grid.locator('[data-option="'+option.option_id+'"]')
        const button=card.locator('.compare-stop').first()
        await button.click()
        const frame=card.locator('.compare-open .place-view:not([data-stage="loading"])')
        await frame.waitFor()
        assert.equal(await frame.getAttribute('data-id'),option.days[0].stops[0].place.id)
        await button.click()
      }
      if(await tabs.count())await tabs.first().tap()
      await grid.scrollIntoViewIfNeeded()
    }
    await shot('courses')
    const first=body.options[0]
    assert.ok(first,body.message)
    const card=page.locator('[data-option="'+first.option_id+'"]')
    const saved=await receive('plans',()=>card.locator('button.btn.primary').click())
    await page.locator('.trip-guide').waitFor()
    assert.deepEqual(saved.course.stop_ids,first.stop_ids)
    if(!baseline){
      await actual('success','Yuri_success')
      await shot('saved')
    }
    const url='plans/'+saved.id
    for(const style of ['P','P&J','J']){
      const updated=await applyMode(page,style,async ()=>{await actual('guide','Yuri_guide')})
      checks.modes??={}
      checks.modes[style]=itinerary(updated.course)
      await save()
      for(const [i,d] of first.days.entries()){
        const mandatory=d.stops.filter(s=>s.role==='anchor'||s.required||s.place.id===d.lodging_request?.id)
        for(const s of mandatory)assert.ok(updated.course.days[i].stops.some(x=>x.place.id===s.place.id))
      }
      assert.equal(updated.course.days[0].stops.length,{P:2,'P&J':3,J:4}[style])
      await page.locator('.style-switch button[aria-pressed="true"][aria-label="'+style+'"]').waitFor({timeout:2000}).catch(()=>{})
      if(!baseline){
        await page.locator('.day-plan[data-guide="'+style+'"]').first().waitFor()
        assert.deepEqual(await page.locator('.day-visit').evaluateAll(els=>els.map(el=>el.dataset.stopId)),updated.course.stop_ids)
        await settle()
        if(style==='J')assert.deepEqual(updated.course,saved.course)
      }
      await shot(style)
    }
    if(!baseline){
      // 추천 순위는 스타일과 독립적이다. 동일 세션의 다른 두 코스도 세 모드로 비교한다.
      checks.matrix=[Object.values(checks.modes)]
      for(const alternative of body.options.slice(1)){
        const headers={Origin:origin}
        const selected=await page.request.post(origin+'/api/plans',{headers,data:{option_id:alternative.option_id,style:'J'}})
        assert.equal(selected.status(),200)
        const other=await selected.json()
        const previews=[]
        for(const style of ['P','P&J','J']){
          const response=await page.request.post(origin+'/api/plans/'+other.id+'/preview',{headers,data:{style}})
          assert.equal(response.status(),200)
          const preview=await response.json()
          assert.equal(preview.style,style)
          for(const [i,d] of alternative.days.entries()){
            for(const row of d.slots.filter(row=>row.id&&row.required)){
              assert.ok(preview.course.days[i].stops.some(s=>s.place.id===row.id))
            }
          }
          if(style==='J')assert.deepEqual(preview.course,other.course)
          previews.push(itinerary(preview.course))
        }
        checks.matrix.push(previews)
      }
      await save()
      // 069의 저장본을 그대로 두고 날짜별 요청을 바꿔 별도의 후보를 받는다.
      await action(page,'추천 결과로').click()
      const edit=page.locator('.chat-refine textarea:enabled')
      await edit.fill('둘째 날은 비워 줘')
      const changed=await receive('travel/recommend',()=>edit.press('Enter'))
      assert.ok(changed.options.length,changed.message)
      const days=changed.options[0].days
      assert.deepEqual(days.map(d=>d.date),first.days.map(d=>d.date))
      assert.deepEqual(days.map(d=>d.allocation),['visits','requested','visits'])
      assert.ok(changed.options[0].request_evidence.some(e=>e.label==='자유 시간' && e.day===2))
      await edit.waitFor()
      checks.changed=changed.options.map(view)
      await shot('revised')
    }
    await logout(page)
    await login(page,origin)
    await action(page,'마이페이지').click()
    await page.locator('a[href="#plans"]').first().click()
    const restored=await receive(url,()=>page.locator('a[href="#plan/'+saved.id+'"]').click(),'GET')
    assert.deepEqual(restored.course,saved.course)
    assert.equal(restored.style,'J')
    await page.locator('.trip-guide').waitFor()
    checks.restored=view(restored.course)
    assert.deepEqual(checks.restored.days,checks.options[0].days)
    await save()
    if(!baseline){
      await settle()
      await actual('letsgo','Yuri_letsgo')
      await page.screenshot({path:path.join(run,width+'-departure.png')})
    }
    await shot('restored')
  }
  await page.goto(origin+'/#home')
  return '실제 다일 여행 추천·세 스타일·저장·재조회 비교'
}
