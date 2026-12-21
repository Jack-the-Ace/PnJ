// [수업 기반] 01_basic.py 69~83행 사전·목록, 02 langgraph_conditional_edge.py 94~116행 조건별 분기.
// [PnJ 적용] 014 합성 회원 → 독립된 유리 대화 → 실제 추천·수정 → 저장 계획의 동일성 검사.
// 합성 문장은 시험 입력 전용이다. 화면·보고 자료에는 회원 정보와 서버에서 받은 임시 ID를 남기지 않는다.
import {applyMode} from './243_trip_modes.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import { constants, copyFile, mkdir, readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { setTimeout as sleep } from 'node:timers/promises'
import { change } from './220_friend_chat.mjs'

const story='요즘 회사 일 때문에 너무 지쳤어요. 혼자 조용히 쉬고 싶은데 어디로 가야 할지 잘 모르겠어요.'
const travel='대중교통으로 이동하고 싶어요.'
const update='처음 조건은 그대로 유지하고, 이번에는 실내에서 편하게 쉴 수 있는 장소 위주로 바꿔 주세요.'
const sizes=[[1366,768],[1920,1080],[390,844]]
const guide='.trip-guide'
const fields='.chat-compose textarea'
const cards='.chat-results > .chat-course-grid > article[data-option]'

function futureSaturday(){
  const day=new Date()
  day.setDate(day.getDate()+7+(6-day.getDay()))
  return [day.getFullYear(),String(day.getMonth()+1).padStart(2,'0'),String(day.getDate()).padStart(2,'0')].join('-')
}

async function receive(page,route,act,method='POST'){
  const started=Date.now()
  const [response]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname===route &&
    r.request().method()===method,{timeout:125000}),act()])
  assert.equal(response.status(),200)
  const data=await response.json()
  return {data, ms:Date.now()-started, sent:method==='POST'?response.request().postDataJSON():null}
}

// [추가 개념] 외부 녹화 프로그램 없이 별도 빈 탭에 실제 Chromium 화면만 순서대로 전달한다.
// 인증 화면은 녹화하지 않는다. 서버 응답에 손대지 않고 읽고 클릭하는 시간만 확보한다.
async function record(page,run,name) {
  const reel=await page.context().newPage()
  const ext=await reel.evaluate(({width,height})=>{
    const canvas=Object.assign(document.createElement('canvas'),{width,height})
    const ctx=canvas.getContext('2d')
    const stream=canvas.captureStream(10)
    const mimeType=['video/mp4;codecs=avc1.42E01F','video/webm;codecs=vp9'].find(t=>MediaRecorder.isTypeSupported(t))
    const video=new MediaRecorder(stream,{mimeType,videoBitsPerSecond:4600000})
    const parts=[]
    video.ondataavailable=e=>parts.push(e.data)
    window.finish=()=>new Promise(resolve=>{
      video.onstop=()=>{
        const blob=new Blob(parts,{type:mimeType})
        window.movie=blob
        resolve(blob.size)
      }
      video.stop()
    })
    window.frame=async bytes=>{
      const img=new Image()
      img.src='data:image/png;base64,'+bytes
      await img.decode()
      ctx.drawImage(img,0,0)
      if (video.state==='inactive') video.start(1000)
    }
    return mimeType.includes('mp4')?'mp4':'webm'
  },page.viewportSize())
  await page.bringToFront()
  let running=true,frames=0,captureError
  const began=Date.now()
  const loop=(async()=>{
    while(running){
      // 긴 일정의 전체 화면 캡처와 녹화가 한 탭을 쓴다. 녹화만 별도로 기다리고 앱 응답에는 개입하지 않는다.
      const data=await page.screenshot({timeout:30000})
      await reel.evaluate(bytes=>window.frame(bytes),data.toString('base64'))
      frames++
      await sleep(120)
    }
  })().catch(error=>{captureError=error})
  return async()=>{
    running=false
    await loop
    if (captureError) { await reel.close(); throw captureError }
    const bytes=await reel.evaluate(()=>window.finish())
    const chunks=[]
    for(let start=0;start<bytes;start+=500000){
      const part=await reel.evaluate(pos=>new Promise(resolve=>{
        const reader=new FileReader()
        reader.onload=()=>resolve(reader.result.split(',')[1])
        reader.readAsDataURL(window.movie.slice(pos,pos+500000))
      }),start)
      chunks.push(Buffer.from(part,'base64'))
    }
    const file=name+'.'+ext
    await writeFile(path.join(run,file),Buffer.concat(chunks),{flag:'wx'})
    await reel.close()
    return {file,frames,bytes,elapsed:(Date.now()-began)/1000}
  }
}

// 실제 여행 대화의 공개 조건·장소와 점수만 남기고 대화 원문과 응답 임시 식별자는 제외한다.
function inspect(data){
  const s=data.state||{}
  return {status:data.status,action:data.dialog?.action,day:data.start_date,end:data.end_date,
    preferences:s.preferences,desired:s.desired,required:s.required,context:s.context,stay:s.stay_tags,
    tools:[...new Set((data.retrieval||[]).map(c=>c.tool))],
    errors:(data.retrieval||[]).filter(c=>c.failure).length,
    options:data.options.map(c=>({places:c.stop_ids,names:c.days.flatMap(d=>d.stops.map(s=>s.place.name_ko)),
      score:c.personalization?.score,proof:c.request_evidence,notes:c.checks}))}
}

export async function graduation(page,{run,origin,login,logout,action,pilot,film}) {
  const day=futureSaturday(), results=[]
  const file=(name,data)=>writeFile(path.join(run,name+'.json'),JSON.stringify(data,null,2),{flag:'wx'})
  const counters={post:0,save:0,fail:0}
  page.on('response',res=>{
    const u=new URL(res.url())
    if(u.origin!==origin || res.request().method()!=='POST') return
    if (u.pathname==='/api/travel/recommend') counters.post++
    if (u.pathname==='/api/plans') counters.save++
    if (u.pathname.startsWith('/api/') && res.status()>=400) counters.fail++
  })
  await page.locator('a[href="#travel"]').click()
  await page.locator('.friend-opener:enabled').waitFor()
  await change(page,'yuri')
  for(const [i,[width,height]] of sizes.entries()){
    if (pilot && i>0) break
    if (process.argv.includes('--mobile-covers') && width!==390) continue
    const before={...counters}, checks=[]
    const report={width,height,day,checks}
    const screen=async (name,full=false)=>{
      const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
      const images=await page.evaluate(()=>[...document.images].filter(el=>el.offsetWidth && el.complete && !el.naturalWidth).length)
      checks.push({name,overflow,broken:images})
      await page.screenshot({path:path.join(run,width+'-'+name+'.png'),fullPage:full,animations:'disabled',
        mask:[page.locator('.account-info,.member-editor,.auth-card input')],maskColor:'#dce4d5'})
    }
    const slow=film && i===0
    const pause=ms=>sleep(slow?ms:240)
    const move=async (locator,block='center')=>{
      await locator.evaluate((el,block)=>el.scrollIntoView({behavior:'instant',block}),block)
      await sleep(260)
    }
    const top=()=>page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
    await logout(page)
    await page.setViewportSize({width,height})
    await page.goto(origin+'/#start')
    await page.locator('.landing-hero').waitFor()
    await screen('01-start')
    await login(page,origin)
    const link=page.locator('a[href="#travel"]')
    await link.filter({hasText:'유리'}).waitFor()
    await top()
    await screen('02-home')
    // 일반 검증·예비 확인은 녹화하지 않는다. 녹화는 별도 명시 요청에서만 허용한다.
    const stop=film && i===0 ? await record(page,run,!pilot?'PnJ-Yuri-12-8':'pilot') : null
    const fill=async text=>{
      const field=page.locator(fields)
      await field.fill(text)
      await pause(3800)
    }
    let snapshot
    try {
      await pause(3500)
      await action(page,'성향 프로필 보기').click()
      await page.locator('polygon[data-profile="scores"]').waitFor()
      await top()
      await screen('03-profile')
      await pause(4400)
      await page.locator('a[href="#home"]').first().click()
      await link.click()
      await page.locator('.friend-greeting img:not([hidden])').waitFor()
      await top()
      await screen('04-welcome')
      await pause(3500)
      await move(page.locator(fields))
      await fill(story)
      const mood=await receive(page,'/api/travel/mood',()=>page.locator(fields).press('Enter'))
      assert.ok(mood.data.state.emotions.includes('피로'))
      await page.locator('.chat-dates').waitFor()
      await page.locator('.friend-opener img[src*="empathy_A"]:not([hidden])').waitFor()
      await move(page.locator('.chat-messages .guide-bubble').last())
      await screen('05-reply')
      await pause(5000)
      await move(page.locator('.chat-dates'))
      await page.getByLabel('시작일',{exact:true}).fill(day)
      await page.getByLabel('종료일',{exact:true}).fill(day)
      await screen('06-date')
      await pause(2700)
      await action(page,'날짜 확인').click()
      await page.getByText(/이동 방법처럼/).first().waitFor()
      const search=async (key,text)=>{
        const editor=page.locator(fields)
        await move(editor)
        await fill(text)
        await screen(key+'-input')
        const req=receive(page,'/api/travel/recommend',()=>editor.press('Enter'))
        await page.locator('.chat-wait').waitFor()
        await move(page.locator('.chat-wait'))
        await screen(key+'-wait')
        const {data,ms,sent}=await req
        await page.locator('.chat-wait').waitFor({state:'detached'})
        assert.equal(sent.start_date,day)
        assert.equal(sent.end_date,day)
        assert.equal(sent.text,travel)
        assert.deepEqual(sent.mood,mood.data.state)
        if(key==='B')assert.deepEqual(sent.refinements,[update])
        report[key]={ms,...inspect(data)}
        await file(width+'-'+key,report[key])
        assert.equal(data.status,'ok')
        assert.ok(data.options.length>0 && data.options.length<=3)
        assert.equal(data.start_date,day)
        assert.equal(data.end_date,day)
        assert.equal(report[key].errors,0)
        const observed=report[key]
        assert.ok(observed.desired.includes('휴식') && observed.preferences.includes('조용한 환경'))
        assert.ok(observed.stay.includes('혼자 여행') && observed.context.transport.includes('대중교통'))
        assert.ok(observed.tools.includes('recommendation_candidates'))
        if(key==='B') {
          assert.ok(observed.preferences.includes('실내') && !observed.required.includes('실내'))
          assert.ok(observed.options.some(o=>o.proof.some(r=>r.status==='confirmed' && r.label.includes('실내'))))
        }
        const list=page.locator(cards)
        await list.first().waitFor()
        assert.deepEqual(await list.evaluateAll(nodes=>nodes.map(n=>n.dataset.option)),data.options.map(c=>c.option_id))
        for(let j=1;j<data.options.length;j++)assert.ok(data.options[j-1].personalization.score>=data.options[j].personalization.score)
        await move(page.locator('.chat-results'),'start')
        await pause(1500)
        const presenter=page.locator('.chat-results [data-present="ready"]')
        await presenter.waitFor()
        const visual=await presenter.evaluate(async el=>{
          await el.decode()
          const {width,height}=el.getBoundingClientRect()
          const bottom=document.querySelector('.course-schedule summary').getBoundingClientRect().bottom
          const covers=[...document.querySelectorAll('.chat-results > .chat-course-grid .place-view')].map(p=>({
            anchor:p.dataset.anchorId, id:p.dataset.id, shown:p.dataset.stage
          }))
          return {file:new URL(el.src).pathname,width,height,bottom,covers}
        })
        assert.equal(visual.file,'/friends/Yuri/Yuri_present_1.webp')
        assert.equal(visual.width,visual.height)
        if(width===1366)assert.ok(visual.bottom<=height,'첫 코스 일정 버튼이 화면 밖에 있어요.')
        visual.covers.forEach((p,i)=>assert.ok(data.options[i].stop_ids.includes(p.id)))
        report[key].visual=visual
        if(key==='B') {
          report.changes=await page.locator('.route-comparison').innerText()
          for(const label of [day,'혼자 여행','대중교통','실내']) assert.ok(report.changes.includes(label))
        }
        await screen(key+'-top')
        if(width===390) {
          // 첫 화면만 보면 세 번째 표지는 아직 지연 로딩 중일 수 있다. 실제로 스크롤해 디코딩 후 기록한다.
          visual.scrolled=[]
          for(const [index, option] of data.options.entries()) {
            const card=list.nth(index)
            await move(card,'start')
            const figure=card.locator('.place-view')
            await figure.locator('img:not([aria-hidden="true"])').first().waitFor()
            await page.waitForFunction(id=>document.querySelector('[data-option="'+id+'"] .place-view')?.dataset.stage!=='loading',option.option_id)
            const cover=await figure.evaluate(async node=>{
              const photo=node.querySelector('img:not([aria-hidden="true"])')
              await photo.decode()
              return {id:node.dataset.id,stage:node.dataset.stage,width:photo.naturalWidth}
            })
            assert.ok(option.stop_ids.includes(cover.id) && cover.width>0)
            visual.scrolled.push(cover)
            await screen(key+'-card-'+(index+1))
          }
          await move(page.locator('.chat-results'),'start')
        }
        await screen(key+'-full',true)
        await pause(3400)
        await move(list.first().locator('.request-proof'))
        await screen(key+'-reasons')
        await pause(3600)
        return data
      }
      const a=await search('A',travel)
      await action(page,'조건 더하기').click()
      assert.ok(await page.locator('.chat-refine textarea').evaluate(el=>document.activeElement===el))
      await move(page.locator('.chat-refine'))
      await screen('07-refine')
      await pause(2300)
      const b=await search('B',update)
      report.changed=JSON.stringify(a.options.map(o=>o.stop_ids))!==JSON.stringify(b.options.map(o=>o.stop_ids))
      // 첫 회는 새 동선에서 이동 구간까지 보여 주고, 나머지 두 회는 최고 점수 코스를 저장한다.
      const route=b.options.findIndex(o=>o.days.some(d=>d.legs?.length) && !a.options.some(old=>JSON.stringify(old.stop_ids)===JSON.stringify(o.stop_ids)))
      const choice=i===0 && route>=0 ? route : 0
      report.rank=choice+1
      const chosen=page.locator(cards).nth(choice)
      await move(chosen.locator('.request-proof'))
      await pause(2400)
      await chosen.locator('.course-schedule summary').click()
      await move(chosen.locator('.course-schedule'))
      await screen('preview')
      await pause(2400)
      await chosen.locator('.course-schedule summary').click()
      await move(chosen.locator('button.btn.primary'))
      await chosen.locator('.chat-card-notes summary').click()
      await pause(3400)
      await move(chosen.locator('button.btn.primary'))
      await pause(1400)
      const {data:saved}=await receive(page,'/api/plans',()=>chosen.locator('button.btn.primary').click())
      // 069는 1회용 선택 키만 소비한다. 점수·장소·근거·일정은 통째로 대조한다.
      const {option_id,...chosenCourse}=b.options[choice]
      assert.ok(option_id)
      assert.deepEqual(saved.course,chosenCourse)
      report.guide=saved.course.days.map(d=>({legs:d.legs,cost:d.cost,free:d.free_minutes,buffer:d.buffer_minutes,range:[d.elapsed_min_minutes,d.elapsed_max_minutes]}))
      const url='/api/plans/'+saved.id
      await page.locator(guide).waitFor()
      await top()
      await page.locator('[data-purpose=success] [data-present=ready]').waitFor()
      await screen('08-saved')
      await pause(3000)
      let final=saved
      for (const style of ['P','P&J','J']){
        const btn=page.locator('.style-switch button[aria-label="'+style+'"]')
        await move(btn,'center')
        const view=await applyMode(page,style)
        assert.equal(view.style,style)
        assert.equal(view.id,saved.id)
        assert.equal(view.version,saved.version)
        await page.locator('.style-switch [aria-pressed=true][aria-label="'+style+'"]').waitFor()
        if (width>760) await page.locator('[data-purpose=guide] [data-present=ready]').waitFor()
        assert.equal(await page.locator('[data-purpose=success]').count(),0)
        await move(page.locator('.plan-mode'),'start')
        await pause(1800)
        await screen('09-'+style.replace('&','and'))
        await screen('09-'+style.replace('&','and')+'-full',true)
        await pause(3500)
        const section=page.locator('.trip-guide section[aria-label="1일차"]').first()
        await move(section,'start')
        await screen('detail-'+style.replace('&','and'))
        await pause(4300)
        if(style==='J' && await section.locator('.trip-leg').count()){
          await move(section.locator('.trip-leg').first())
          await screen('route')
          await pause(4500)
        }
      }
      await top()
      await pause(2200)
      const check=async act=>{
        const {data}=await receive(page,url,act,'GET')
        assert.deepEqual(data,final)
        await page.locator('.style-switch [aria-pressed=true][aria-label="J"]').waitFor()
      }
      snapshot=final
      // 같은 탭으로 돌아온 직후에도 재조회 없이 제안 순서와 선택 키가 유지되어야 한다.
      await action(page,'추천 결과로').click()
      await page.locator(cards).first().waitFor()
      assert.deepEqual(await page.locator(cards).evaluateAll(nodes=>nodes.map(n=>n.dataset.option)),b.options.map(c=>c.option_id))
      await pause(1800)
      await check(()=>page.goBack())
      await check(()=>page.reload())
      await top()
      await pause(2500)
      await page.locator('a[href="#plans"]').first().click()
      const item=page.locator('a[href="#plan/'+saved.id+'"]')
      await item.waitFor()
      await top()
      await screen('10-plans')
      await pause(4500)
      await check(()=>item.click())
      await top()
      await pause(3200)
    } finally {
      if(stop)report.movie=await stop()
    }
    const savedUrl=new URL(page.url()).hash
    assert.match(savedUrl,/^#plan\//)
    await logout(page)
    await login(page,origin)
    await link.filter({hasText:'유리'}).waitFor()
    await action(page,'마이페이지').click()
    await page.locator('a[href="#plans"]').first().click()
    const item=page.locator('a[href="'+savedUrl+'"]')
    await item.waitFor()
    const {data:restored}=await receive(page,'/api/plans/'+savedUrl.slice(6),()=>item.click(),'GET')
    const {data:listed}=await page.evaluate(async()=>({data:await (await fetch('/api/plans')).json()}))
    assert.deepEqual(restored,snapshot)
    assert.deepEqual(restored,listed.plans.find(p=>p.id===restored.id))
    await page.locator('.style-switch [aria-pressed=true][aria-label="J"]').waitFor()
    await top()
    await screen('11-restored')
    report.requests=counters.post-before.post
    report.saves=counters.save-before.save
    report.fail=counters.fail-before.fail
    assert.equal(report.requests,2)
    assert.equal(report.saves,1)
    assert.equal(report.fail,0)
    assert.ok(checks.every(s=>s.overflow<=1 && !s.broken))
    results.push(report)
    await file(width+'-report',report)
    await page.locator('a[href="#home"]').first().click()
  }
  await page.setViewportSize({width:390,height:844})
  await file('graduation',results)
  return '유리 여행 발표 검증 '+results.length+'회'
}

// [추가 개념] Chromium에서 실제 재생과 끝부분 탐색이 가능한지 확인한 뒤 영상만 보관한다.
// 같은 이름의 다른 판본은 보존한다. 동시 실행에서도 COPYFILE_EXCL은 기존 파일을 덮지 않는다.
export async function archiveVideo(browser,source,folder=fileURLToPath(new URL('../../발표자료/시연영상/',import.meta.url))) {
  const {name,ext}=path.parse(source)
  assert.match(name,/^PnJ-[\w-]+$/)
  assert.ok(['.mp4','.webm'].includes(ext))
  const digest=async file=>createHash('sha256').update(await readFile(file)).digest('hex')
  const hash=await digest(source)
  const page=await browser.newPage()
  let seconds
  try {
    await page.goto(pathToFileURL(source).href)
    await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2)
    await page.evaluate(async()=>{const v=document.querySelector('video');v.muted=true;await v.play()})
    await page.waitForFunction(()=>document.querySelector('video').currentTime>0.3)
    seconds=await page.evaluate(()=>{
      const v=document.querySelector('video')
      v.pause()
      v.currentTime=v.duration-0.5
      return v.duration
    })
    assert.ok(Number.isFinite(seconds) && seconds>1)
    await page.waitForFunction(()=>{const v=document.querySelector('video');return !v.seeking && v.readyState>=2 && v.currentTime>=v.duration-1})
  } finally {await page.close()}
  await mkdir(folder,{recursive:true})
  for(let version=1; ;version++) {
    const file=path.join(folder,name+(version===1?'':'-v'+version)+ext)
    let copied=true
    try { await copyFile(source,file,constants.COPYFILE_EXCL) }
    catch(error) {
      if(error.code!=='EEXIST')throw error
      if(await digest(file)!==hash)continue
      copied=false
    }
    assert.equal(await digest(file),hash)
    console.log(copied?'시연 영상 보관 완료':'같은 영상 보관 확인',file,seconds.toFixed(1)+'초')
    return {file,seconds,hash,copied}
  }
}
