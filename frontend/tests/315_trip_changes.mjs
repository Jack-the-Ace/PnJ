// [수업 기반] 01_Python/01_basic.py 69~83행 목록, 08/02 route_question 분기.
// [PnJ 적용] 격리된 실제 여행의 일차, 카드 요청, 적용 전후 및 재접속 약도를 비교한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import {readFile} from 'node:fs/promises'

export async function verifyChanges(page,helpers){
  const {run,report,l,read,names,post,shot,travel,select,record,restore,verifyMap,switchMode,frame,plans}=helpers
  const {sequence}=JSON.parse((await readFile(path.join(run,'../input/regression-cases.json'),'utf8')).replace(/^\uFEFF/,''))
  const [q1,q2,q3,hotel,photos,wider,target]=sequence.map(x=>x.value)
  const before=process.argv.includes('--before08')
  const day=process.argv.includes('--first08')?1:3
  const dialog=l('dialog.trip-editor')
  const flag=key=>process.argv.includes('--'+key+'08')
  const mobile=flag('mobile')||flag('short')
  const english=flag('english')
  const chat=dialog.locator('textarea')
  const open=async d=>{
    await l('.mode-days button').nth(d-1).click()
    const launch=l(flag('talk')||english?'.trip-social:visible':'.trip-amend:visible').first()
    if(mobile)await launch.tap()
    else await launch.click()
    await chat.waitFor()
  }
  const search=name=>l('.edit-hotel').filter({hasText:name}).last().locator('button')
  const choice=name=>l('.edit-choice').filter({hasText:name}).last()
  report.turns=[]
  const ask=async (text,trigger)=>{
    if(!trigger)await chat.fill(text)
    const count=await l('.edit-reply:not(.edit-pending)').count()
    const a=await post('travel/edit',trigger||(()=>chat.press('Enter')))
    await l('.edit-reply:not(.edit-pending)').nth(count).waitFor({timeout:45000})
    await l('.edit-pending').waitFor({state:'hidden',timeout:45000})
    report.turns.push({text,message:a.message,ask:a.ask,reply:await l('.edit-reply p').last().innerText(),context:a.context,day:a.day,
      hotels:a.hotels?.map(({name,id,reason,stay_id,stay_night})=>({name,id,reason,stay_id,stay_night})),choices:a.choices?.map(c=>c.label),action:a.action,before:a.before,after:a.after})
    await record()
    return a
  }
  report.requests=[]
  page.on('request',r=>{
    if(!r.url().endsWith('/api/travel/edit'))return
    const {hotel_id,stay_id,stay_night,day,id,version,confirm,turn}=r.postDataJSON()
    report.requests.push({hotel_id,stay_id,stay_night,day,id,version,turn,confirm:!!confirm})
  })
  await travel()
  const plan=await select(0)
  assert.equal(names(plan.course)[0][0],'나인브릭호텔')
  const view=async(d=day)=>{
    await l('.mode-days button').nth(d-1).click()
    await l('.guide-schedule > section').nth(d-1).locator('.mode-map').scrollIntoViewIfNeeded()
  }
  await view(1)
  await shot('original-map',l('.mode-map').first())
  const close=async how=>{
    if(how==='Esc')await page.keyboard.press('Escape')
    else await l('.edit-close').click()
    await dialog.waitFor({state:'hidden'})
    await page.waitForFunction(()=>!history.state?.pnjEditing)
  }
  const idle=async()=>{
    await dialog.waitFor({state:'hidden'})
    await l('.trip-updated').waitFor()
    await page.waitForFunction(()=>!history.state?.pnjEditing)
    await page.waitForTimeout(360)
  }
  if(english)await l('.proof-language').first().click()
  if(mobile)await frame('initial',flag('short')?320:390,flag('short')?700:844)
  await open(day)
  const endpoint='**/api/travel/edit'
  const reset=()=>dialog.locator('.talk-reset').click()
  const save=l('.edit-save')
  const assertSame=async()=>assert.deepEqual(await read(plan),plan)
  try{
    if(flag('misc')){
      let current=plan
      for(const [key,words] of [
        ['remove','아니, 그냥 맨 마지막 장소인 나이키를 빼달라고 그냥'],
        ['add','둘째 날에 카페 한 곳 더 추가해 줘'],
        ['priority','첫날 클럽 빼고 카페 먼저, 나머지는 그대로'],
      ]){
        if(key!=='remove'){await open(3);await reset()}
        const a=await ask(words)
        assert.ok(a.token && a.action===(key==='priority'?'replace':key),a.message)
        assert.equal(await save.count(),1)
        await shot(key+'-offer')
        await save.click()
        await idle()
        const newPlan=await read(current)
        assert.equal(newPlan.version,current.version+1)
        assert.equal(newPlan.course.rank,plan.course.rank)
        assert.deepEqual(newPlan.course,a.course)
        await verifyMap(newPlan.course)
        await shot(key+'-applied')
        current=newPlan
      }
      await restore(current)
      return
    }
    if(flag('peer')||flag('error')){
      const remove='마지막에 나이키는 빼고 거기 대신 카페로 대체해줘'
      const a=await ask(remove)
      assert.ok(a.token,a.message)
      await save.waitFor()
      if(flag('peer')){
        const other=await page.context().newPage()
        await other.goto(page.url())
        await other.locator('.trip-social:visible').first().click()
        await other.locator('.trip-editor textarea').fill('나이키를 빼줘')
        await other.locator('.trip-editor textarea').press('Enter')
        await other.locator('.edit-save').click()
        await other.locator('.trip-updated').waitFor()
        await other.close()
        const newer=await read(plan)
        assert.equal(newer.version,plan.version+1)
        await save.click()
        await l('.edit-sync').waitFor()
        await shot('stale')
        assert.equal(await save.count(),0)
        assert.deepEqual(await read(plan),newer)
        await l('.edit-sync').click()
        await l('.edit-pending').waitFor({state:'hidden'})
        await close('X')
        await verifyMap(newer.course)
        return
      }
      await page.route(endpoint,r=>r.fulfill({status:503,json:{detail:'controlled'}}),{times:1})
      await save.click()
      await l('.edit-retry').waitFor()
      await assertSame()
      await shot('unsaved')
      await page.route(endpoint,async r=>{
        const response=await r.fetch()
        assert.ok(response.ok())
        await r.abort('failed')
      },{times:1})
      await page.route('**/api/plans/'+plan.id,r=>r.abort('failed'),{times:1})
      await l('.edit-retry').click()
      await l('.edit-check').waitFor()
      await shot('read-failed')
      assert.equal(await save.count(),0)
      const count=report.requests.length
      await l('.edit-check').click()
      await idle()
      assert.equal(report.requests.length,count)
      const changed=await read(plan)
      assert.deepEqual(changed.course,a.course)
      assert.equal(changed.version,plan.version+1)
      await verifyMap(changed.course)
      await shot('read-back')
      return
    }
    if(flag('questions')){
      for(const text of [q1,q2,q3,'셋째 날 눈 와?','여행 당일 날씨 어때?','Will it rain during my trip?','비 올 확률은?','비 오면 실내로 바꿔줘']){
        if(await l('.talk-reset').count())await reset()
        const a=await ask(text)
        assert.ok(!a.token && a.message && a.ask==='weather',a.message)
        assert.equal(await save.count(),0)
        if(text.includes('실내'))await l('.edit-choice').first().waitFor()
      }
      await shot('rain-options')
      await assertSame()
      await close('Esc')
      return
    }
    if(flag('race')||flag('cancel')){
      const candidates=async()=>{
        if(await l('.talk-reset').count())await reset()
        const a=await ask(hotel)
        return a.hotels.map(h=>search(h.name))
      }
      const delay=async button=>{
        let release,ready
        const sent=new Promise(resolve=>{ready=resolve})
        const waiting=new Promise(resolve=>{release=resolve})
        await page.route(endpoint,async r=>{
          const reply=await r.fetch()
          ready()
          await waiting
          await r.fulfill({response:reply}).catch(()=>{})
        },{times:1})
        await button.click()
        await sent
        return release
      }
      if(flag('cancel')){
        for(const mode of ['cancel','X','Esc','waiting']){
          const [first]=await candidates()
          if(mode==='waiting'){
            const release=await delay(first)
            await close('X')
            release()
            await page.waitForTimeout(380)
            assert.equal(await dialog.count(),0)
          }else{
            await first.click()
            await save.waitFor()
            if(mode==='cancel'){
              await l('.edit-cancel').click()
              assert.equal(await save.count(),0)
            }else await close(mode)
          }
          await assertSame()
          ;(report.unchanged??=[]).push(mode)
          if(mode==='X'||mode==='Esc')await open(day)
        }
        assert.ok(report.requests.every(r=>!r.confirm))
        return
      }
      const [first,second]=await candidates()
      await first.click()
      await save.waitFor()
      const invalid=await ask(wider)
      assert.equal(await save.count(),0)
      assert.ok(invalid.hotels?.length || invalid.message)
      await reset()
      await ask(hotel)
      const release=await delay(first)
      await shot('busy')
      await second.click()
      await save.waitFor()
      release()
      await page.waitForTimeout(350)
      const last=report.requests.at(-1)
      assert.notEqual(last.hotel_id,report.requests.at(-2).hotel_id)
      assert.equal(last.hotel_id,await second.locator('..').getAttribute('data-id'))
      await shot('newest')
      await save.click()
      await idle()
      const current=await read(plan)
      assert.equal(current.course.days[0].lodging_request.place_id,last.hotel_id)
      assert.equal(current.version,plan.version+1)
      await verifyMap(current.course)
      await shot('newest-applied')
      return
    }
    if(day===3&&!flag('fresh')){
      for(const sentence of [q1,q2,q3])await ask(sentence)
    }
    const nearby=await ask(hotel)
    if(!before){
      assert.equal(nearby.context.stay_id,'kto:2918636')
      assert.equal(nearby.context.stay_night,1)
      assert.ok(nearby.context.luxury && nearby.context.higher_cost)
    }
    await shot('questions')
    const chip=choice(english?'Find hotels with photos again':photos)
    await ask(photos,await chip.isVisible()?()=>chip.click():null)
    await shot('hotels')
    const wide=choice(english?'Widen':wider)
    await ask(wider,await wide.isVisible()?()=>wide.click():null)
    await shot('wide')
    const targetID=report.turns.at(-1).hotels.find(h=>english?h.id==='stay:anook-anguk-a':h.name===target)?.id
    assert.equal(targetID,'stay:anook-anguk-a')
    const button=l('.edit-hotel[data-id="'+targetID+'"] button').last()
    await button.scrollIntoViewIfNeeded()
    await shot('card')
    const distant=await ask(target,()=>button.click())
    await shot('selected')
    assert.deepEqual(await read(plan),plan)
    const details=plan=>plan.course.days.map(d=>({
      night:d.lodging_request,from:d.from_lodging,legs:d.legs,totals:d.mode_summary,
      slots:d.slots.map(({id,label,from,to,status})=>({id,label,from,to,status})),
    }))
    if(before){
      await dialog.locator('.edit-close').click()
      return
    }
    assert.equal(report.requests.at(-1).hotel_id,'stay:anook-anguk-a')
    assert.equal(report.requests.at(-1).stay_id,'kto:2918636')
    assert.equal(report.requests.at(-1).stay_night,1)
    assert.ok(!distant.token && distant.message.includes('139'),distant.message)
    const relax=english?'Include hotels without photos':'사진 조건 풀기'
    const local=await ask(relax,()=>choice(relax).click())
    const next=local.hotels.filter(h=>!h.current)
    const pick=async h=>{
      const card=search(h.name)
      const found=await card.locator('..').getAttribute('data-id')
      assert.equal(found,h.id)
      const result=await ask(h.name,()=>mobile?card.tap():card.click())
      assert.equal(report.requests.at(-1).hotel_id,h.id)
      assert.equal(result.course?.days[0].lodging_request.place_id,h.id,result.message)
      if(!english)assert.equal(result.after,h.name,result.message)
      assert.equal(result.day,1)
      await l('.edit-save:enabled').waitFor()
      return result
    }
    await shot('nearby')
    const selected=next[0]
    const proposal=await pick(selected)
    assert.equal(await l('.edit-save').innerText(),english?'Update itinerary':'여행코스 수정하기')
    await shot('proposal')
    await ask('셋째 날 비나 눈이 오면 알려줘')
    await l('.edit-save:enabled').waitFor()
    assert.equal(await l('.edit-save').count(),1)
    await shot('weather-during')
    await l('.edit-thread').evaluate(e=>{e.scrollTop=0})
    for(const [w,h] of [[1366,768],[390,844],[320,700],[320,378],[390,420]]){
      await frame('proposal',w,h)
      const layout=await dialog.evaluate(e=>{
        const rect=s=>e.querySelector(s).getBoundingClientRect()
        const b=rect('.edit-save'),c=rect('.edit-cancel'),f=rect('textarea'),a=rect('.apply-change strong')
        return {h:innerHeight,summary:a.top,button:b.y,height:b.height,composer:f.y,thread:rect('.edit-thread').height,
          visible:a.top>=0 && b.x>=c.right && c.left>=0 && b.right<=innerWidth && b.bottom<=f.y && f.bottom<=innerHeight && a.bottom<=b.top+1}
      })
      report.layouts.at(-1).elements=layout
      await shot('controls-'+w+'-'+h)
      assert.ok(layout.visible,JSON.stringify(layout))
    }
    const width=flag('short')?320:mobile?390:1366
    await frame('confirm',width,flag('short')?378:mobile?844:768)
    assert.deepEqual(await read(plan),plan)
    const apply=l('.edit-save')
    const response=await post('travel/edit',()=>mobile?apply.tap():english?apply.press('Enter'):apply.evaluate(b=>{b.click();b.click()}))
    await dialog.waitFor({state:'hidden'})
    await l('.trip-updated').waitFor()
    await page.waitForTimeout(480)
    await shot('applied')
    const saved=await read(plan)
    assert.equal(saved.id,plan.id)
    assert.equal(saved.version,plan.version+1)
    assert.deepEqual(response.plan,saved)
    assert.deepEqual(saved.course,proposal.course)
    assert.equal(saved.course.rank,1)
    assert.equal(saved.course.days[0].lodging_request.place_id,selected.id)
    assert.equal(saved.course.days[1].from_lodging,proposal.after)
    assert.deepEqual(saved.course.days[2],plan.course.days[2])
    assert.equal(await l('.mode-days button').first().getAttribute('aria-pressed'),'true')
    assert.ok(await l('.trip-updated').evaluate(e=>e.getBoundingClientRect().y<innerHeight))
    assert.equal(report.requests.filter(r=>r.confirm).length,1)
    assert.equal((await plans()).length,1)
    const routeChecks=async course=>{
      const segments=await l('.guide-schedule > section').evaluateAll(sections=>sections.map(el=>
        [...el.querySelectorAll('.mode-map .segment-details li')].map(e=>[e.dataset.from||null,e.dataset.to||null,e.dataset.extra||null])))
      assert.ok(segments[0].some(([,to,kind])=>to===selected.id && kind==='return'),JSON.stringify(segments))
      assert.ok(segments[1].some(([from,,kind])=>from===selected.id && kind==='start'))
      assert.deepEqual(segments.map(day=>day.map(([from,to])=>[from,to])),
        course.days.map(day=>day.legs.map(leg=>[leg.from_id,leg.to_id])))
      return segments
    }
    report.segments=await routeChecks(saved.course)
    report.change={before:details(plan),after:details(saved),visits:names(saved.course),map:await verifyMap(saved.course)}
    await record()
    if(mobile)await frame('after',width,width===320?700:844)
    const section=l('.guide-schedule > section')
    for(let i=0;i<3;i++){
      await l('.mode-days button').nth(i).click()
      await section.nth(i).locator('.mode-map').scrollIntoViewIfNeeded()
      await page.waitForTimeout(1200)
      await shot('day-'+(i+1),section.nth(i))
    }
    report.densities={}
    const calls=report.actions.length
    for(const density of ['P','J','P&J']){
      const view=await switchMode(saved,density)
      assert.equal(view.course.rank,1)
      assert.equal(view.course.days[0].lodging_request.place_id,selected.id)
      assert.equal(view.course.days[1].from_lodging,selected.name)
      assert.equal(view.version,saved.version)
      report.densities[density]=names(view.course)
      assert.ok(await l('.trip-amend:visible').first().isEnabled())
    }
    assert.equal(report.actions.length,calls)
    if(english)await l('.proof-language').first().click()
    await page.reload()
    await verifyMap(saved.course)
    await shot('reload')
    await restore(saved)
    assert.deepEqual(await routeChecks(saved.course),report.segments)
    await section.first().scrollIntoViewIfNeeded()
    await shot('restored',section.first())
    await shot('restored-map',section.first().locator('.mode-map'))
    await frame('restore',1366,768)
  }finally{
    await shot('last')
    await record()
  }
}
