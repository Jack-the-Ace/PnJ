// [수업 기반] 01_Python/01_basic.py 69~83행 사전·목록, 08/02 조건 분기 94~116행.
// [PnJ 적용] 014 합성 회원과 실제 073·069 응답 → 화면·저장 순서 검증. 실패 응답과 이미지 차단만 모사한다.
import {applyMode} from './243_trip_modes.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import { writeFile } from 'node:fs/promises'
import { change } from './220_friend_chat.mjs'

export async function release(page,{run,origin,action,login,logout}) {
  const mood='스트레스 받는 일이 있었는데 원영적 사고를 발휘해서 열심히 운동했더니 기분이 한결 나아졌어!'
  const request='간단한 산책 후 대패삼겹살 맛집을 갔다가 편의점 갔다가 호텔 가고 싶어.'
  const input=page.locator('.chat-compose textarea')
  const results=page.locator('.chat-results > .chat-course-grid > article[data-option]')
  const success=page.locator('[data-purpose=success]')
  const guide=page.locator('[data-purpose=guide]')
  const trip=page.locator('.trip-guide')
  const summary=[]
  const shot=async(name,fullPage=false)=>{
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    await page.screenshot({path:path.join(run,name+'.png'),animations:'disabled',fullPage})
  }
  const receive=async(url,runAction,method='POST')=>{
    const [res]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+url && r.request().method()===method,{timeout:125000}),runAction()])
    assert.equal(res.status(),200)
    return {data:await res.json(),created:res.headers()['x-pnj-plan']}
  }
  // 1박을 입력한다. 완성된 4곳을 가정하지 않고 서버가 찾은 장소와 화면을 비교한다.
  const when=n=>new Date(Date.now()+86400000*n).toISOString().slice(0,10)
  const check=data=>{
    assert.ok(data.options.length>0,data.message)
    for(const option of data.options){
      const rows=option.days[0].route_steps
      assert.deepEqual(rows?.map(x=>x.kind),['walk','meal','store','hotel'])
      assert.equal(rows[0].label,'짧은 산책')
      assert.match(rows[1].label,/대패삼겹살/)
      assert.deepEqual(rows.filter(x=>x.status==='planned').map(x=>x.place_id),option.stop_ids)
      assert.ok(rows.filter(x=>x.status==='pending').every(x=>!x.place_id && x.reason))
    }
    return data.options[0].days[0].route_steps
  }
  for(const [id,width,height] of [['min',1366,768],['yuri',1366,768],['yuri',390,844]]){
    await page.setViewportSize({width,height})
    const tag=width+'-'+id
    await page.goto(origin+'/#travel')
    const who=page.locator('.chat-avatar').first()
    await who.locator('.friend-opener:enabled').waitFor()
    if(await who.getAttribute('data-friend')!==id) await change(page,id)
    await input.fill(mood)
    const response=await receive('travel/mood',()=>input.press('Enter'))
    assert.doesNotMatch(response.data.empathy,/스트레스를 느끼고 계시는군요/)
    assert.match(response.data.empathy,/운동.*(나아|풀|나으|회복)/)
    await page.locator('.chat-dates').waitFor()
    assert.equal(await page.getByText(/여행은 언제부터 언제까지 가능하세요/).count(),1)
    await shot(tag+'-mood')
    await page.getByLabel('시작일',{exact:true}).fill(when(6))
    await page.getByLabel('종료일',{exact:true}).fill(when(7))
    await action(page,'날짜 확인').click()
    await input.fill(request)
    const initial=await receive('travel/recommend',()=>input.press('Enter'))
    const before=check(initial.data)
    await results.first().waitFor()
    await page.locator('.chat-results').evaluate(n=>n.scrollIntoView())
    await shot(tag+'-route')
    await shot(tag+'-route-full',true)
    const follow=page.locator('.chat-refine textarea')
    await follow.fill('같은 순서로 다른 곳도 추천해 줘')
    const revised=await receive('travel/recommend',()=>follow.press('Enter'))
    const rows=check(revised.data)
    // 같은 순서를 유지해도 '다른 곳'이면 앞선 숙소를 재선택하지 않아야 한다.
    assert.equal(revised.data.dialog.action,'more')
    const previous=new Set(initial.data.options.flatMap(c=>c.days[0].stops.filter(s=>s.role==='anchor').map(s=>s.place.id)))
    assert.ok(previous.size && revised.data.options.every(c=>c.stop_ids.every(id=>!previous.has(id))))
    const first=revised.data.options[0]
    const card=page.locator('[data-option="'+first.option_id+'"]')
    await card.waitFor()
    await card.locator('summary').filter({hasText:'상세 일정 보기'}).first().click()
    const order=async list=>{
      const items=list.locator('[data-stage]')
      assert.deepEqual(await items.evaluateAll(nodes=>nodes.map(n=>n.dataset.stage)),rows.map(x=>x.kind))
      assert.equal(await list.locator('.unresolved').count(),rows.filter(x=>x.status==='pending').length)
    }
    await order(card.locator('.course-schedule .ordered-visits'))
    await shot(tag+'-preview')
    const choose=card.locator('button.btn.primary')
    if(id==='yuri' && width>760){
      await page.route('**/api/plans',r=>r.fulfill({status:503,json:{detail:'저장 오류 시험'}}),{times:1})
      await choose.click()
      await page.getByText(/저장 오류 시험/).first().waitFor()
      assert.equal(await success.count(),0)
    }
    const saved=await receive('plans',()=>choose.click())
    assert.equal(saved.created,'created')
    const url='plans/'+saved.data.id
    await trip.waitFor()
    await order(trip.locator('.ordered-visits'))
    if(id==='yuri') await success.locator('img[data-present=ready]').waitFor()
    else assert.equal(await success.count(),0)
    await shot(tag+'-saved')
    // 새 탭에서 첫 안내 사진 요청을 막아 기존 탭의 메모리 캐시와 분리한다.
    if(id==='yuri' && width>760) {
      const other=await page.context().newPage()
      try {
        const pattern='**/friends/Yuri/Yuri_guide_right_1.webp*'
        await other.route(pattern,r=>r.fulfill({status:404}),{times:1})
        const failed=other.waitForResponse(pattern)
        await other.goto(page.url())
        assert.equal((await failed).status(),404)
        await other.locator('[data-purpose=guide]').waitFor({state:'detached'})
        await other.locator('.style-switch button[aria-label="P"]:enabled').waitFor()
        await other.screenshot({path:path.join(run,'guide-missing.png')})
      } finally {await other.close()}
    }
    let last
    for(const key of ['P','P&J','J']){
      const view=await applyMode(page,key)
      assert.equal(view.id,saved.data.id)
      assert.equal(view.style,key)
      last=saved.data
      await trip.locator('.ordered-visits[data-guide="'+key+'"]').waitFor()
      await order(trip.locator('.ordered-visits'))
      assert.equal(await success.count(),0)
      if(id==='yuri' && width>760)await guide.locator('img[data-present=ready]').waitFor()
      if(id!=='yuri')assert.equal(await guide.count(),0)
      await page.locator('.plan-mode').evaluate(n=>n.scrollIntoView())
      await shot(tag+'-'+key.replace('&','and'))
      if(key==='J') await shot(tag+'-itinerary',true)
    }
    await action(page,'추천 결과로').click()
    const duplicate=await receive('plans',()=>choose.click())
    assert.equal(duplicate.created,undefined)
    assert.deepEqual(duplicate.data,last)
    await trip.waitFor()
    assert.equal(await success.count(),0)
    await logout(page)
    await login(page,origin)
    await action(page,'마이페이지').click()
    await page.locator('a[href="#plans"]').first().click()
    const item=page.locator('a[href="#plan/'+saved.data.id+'"]')
    const restored=await receive(url,()=>item.click(),'GET')
    await trip.waitFor()
    assert.deepEqual(restored.data,last)
    await order(trip.locator('.ordered-visits'))
    assert.equal(await success.count(),0)
    await shot(tag+'-restored',true)
    summary.push({tag,reply:response.data.empathy,before,rows,options:revised.data.options.length,restored:true})
    await page.locator('a[href="#home"]').first().click()
  }
  await writeFile(path.join(run,'release.json'),JSON.stringify(summary,null,2),{flag:'wx'})
  return '감정 회복·4단계 요청·재추천·저장·재로그인 3회, 실패·중복 저장·사진 누락'
}
