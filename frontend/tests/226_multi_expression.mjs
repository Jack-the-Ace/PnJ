// [수업 기반] 01_basic.py 69~83행의 사전, 02 langgraph_conditional_edge.py 94~116행 조건 분기.
// [PnJ 적용] 014의 격리 회원과 Chromium → 실제로 디코딩된 표정, 요청 횟수, 화면 크기.
// [추가 개념] 파일명 등록만으로 통과시키지 않고 실제 보이는 사진과 요청의 시작·끝을 대조한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import { writeFile } from 'node:fs/promises'
import { change, open, current, hold, choose } from './220_friend_chat.mjs'

export async function verifyMulti(page,{run,origin,desktop,mobile}) {
  const names={welcome:'Yuri_1',listening:'Yuri_chat_1',thinking:'Yuri_think_1',asking:'Yuri_ask_1',
    empathyA:'Yuri_empathy_A_1',surprised:'Yuri_surprise_1',bright:'Yuri_1',jun:'Jun_1',min:'Min_1',mia:'Mia_1'}
  const sizes={pc:desktop,mobile,small:{width:320,height:740},wide:{width:1920,height:1080}}
  const checks=[], screens={}, calls=[], real=[]
  const draft=page.locator('.chat-compose textarea')
  const track=r=>{
    const file=decodeURIComponent(new URL(r.url()).pathname)
    if (file.startsWith('/friends/') || file.startsWith('/api/travel/')) calls.push(file)
  }
  page.on('request',track)
  const trips=()=>calls.filter(s=>s==='/api/travel/recommend').length
  async function face(type,below=false) {
    const visible=open(page,below).locator('img:not([hidden])')
    const file=type==='min' ? 'Min_empathy_1.webp' : names[type]+'.png'
    await open(page,below).locator('img:not([hidden])[src*="/'+file+'?v="]').waitFor()
    const actual=await visible.evaluate(async i=>{
      await i.decode()
      // 스크롤 중에는 뷰포트 좌표에 소수점 오차가 생긴다. CSS 지름과 실제 그린 크기를 함께 확인한다.
      const mark=i.closest('.friend-mark'), r=mark.getBoundingClientRect()
      const style=getComputedStyle(mark)
      if (Math.abs(r.width-parseFloat(style.width))>0.01 || Math.abs(r.height-parseFloat(style.height))>0.01)
        throw new Error('프로필 표시 배율이 달라졌어요.')
      return [new URL(i.currentSrc).pathname,i.naturalWidth,i.naturalHeight,parseFloat(style.width),parseFloat(style.height)]
    })
    assert.equal(actual[0],'/friends/'+file.split('_')[0]+'/'+file)
    assert.ok(actual[1]>0 && actual[1]===actual[2])
    if (type!=='welcome') assert.deepEqual(actual.slice(3),[52,52])
    return actual
  }
  async function shot(label,type,below=false) {
    const info=await face(type,below)
    const surface=below?page.locator('.chat-refine'):page.locator('.chat-panel').first()
    const geometry=await surface.evaluate(panel=>{
      const r=panel.querySelector('.friend-mark').getBoundingClientRect()
      const boxes=[...panel.querySelectorAll('button,textarea,.guide-bubble')].filter(x=>x.offsetWidth)
        .map(el=>el.getBoundingClientRect())
      return {width:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,
        collision:boxes.some(b=>b.x<0 || b.right>innerWidth+1 || (b.left<r.right && b.right>r.left &&
          b.top<r.bottom && b.bottom>r.top && b.top>r.top+1))}
    })
    assert.ok(!geometry.collision && geometry.overflow<=0,label+JSON.stringify(geometry))
    screens[label]={info,...geometry}
    await surface.screenshot({path:path.join(run,'face-'+label+'.png'),animations:'disabled'})
    await face(type,below)
  }
  async function fresh(){
    await page.goto(origin+'/#home')
    await page.locator('a[href="#travel"]').click()
    await current(page,'yuri').waitFor()
    await face('welcome')
  }
  async function sendMood(text,type) {
    await draft.fill(text)
    await draft.press('Enter')
    await page.locator('.chat-dates').waitFor()
    await face(type)
  }
  const nextDates=()=>page.locator('.chat-dates .text-button').click()
  const recommendation='**/api/travel/recommend'
  async function search(text,label,below=false) {
    const count=trips()
    const response=page.waitForResponse(r=>r.url().endsWith('/api/travel/recommend'),{timeout:120000})
    await draft.fill(text)
    await draft.press('Enter')
    await page.locator('.chat-wait').waitFor()
    await face('listening',below)
    const res=await response
    assert.equal(res.headers()['x-pnj-stage'],'lookup')
    await shot(label,'thinking',below)
    // 12차-10. 일반 장소 그림을 보이던 공간도 현재 선택한 친구로 이어져야 한다.
    const preparing=page.locator('[data-purpose="preparing"]')
    async function prepared(file) {
      // 279의 유리 생각 프레임과 동작 줄이기 정지본을 모두 검사한다.
      const photo=preparing.locator('img[data-present="ready"]:visible')
      await page.waitForFunction(stem=>[...document.querySelectorAll('[data-purpose="preparing"] img[data-present="ready"]')].some(el=>
        el.naturalWidth && el.offsetWidth && new URL(el.currentSrc).pathname.endsWith('/'+stem+'.png') ||
        stem==='Yuri_think_1' && el.offsetWidth && /\/Yuri\/Yuri_think_1_f0[1-4]\.webp$/.test(new URL(el.currentSrc).pathname)),file)
      assert.ok(await photo.evaluate(el=>el.naturalWidth>0))
      assert.equal(await preparing.locator('img:visible').count(),1)
      assert.equal(await page.locator('.chat-panel .place-status').count(),0)
    }
    await prepared(names.thinking)
    if (below) {
      await face('listening')
      await page.setViewportSize(sizes.small)
      await shot('refine-small','thinking',true)
      await page.setViewportSize(mobile)
    } else {
      await page.setViewportSize(sizes.wide)
      await shot('search-wide','thinking')
      await page.setViewportSize(desktop)
      // 실제 조회가 진행되는 동안 저장한 친구를 바꿔도 호출은 한 번이다.
      await change(page,'mia')
      await face('mia')
      await prepared(names.mia)
      await change(page,'yuri')
      await face('thinking')
      await prepared(names.thinking)
    }
    const result=await res.json()
    await page.locator('.chat-wait').waitFor({state:'detached',timeout:120000})
    assert.equal(trips(),count+1)
    assert.ok(result.options.length && result.retrieval.length && result.retrieval.every(x=>!x.failure))
    const cards=await page.locator('.chat-course-grid').first().locator('article').evaluateAll(els=>els.map(e=>e.dataset.option))
    assert.deepEqual(cards,result.options.map(o=>o.option_id))
    await face('listening',true)
    real.push({label,status:result.status,cards:cards.length,tools:[...new Set(result.retrieval.map(x=>x.tool))]})
  }
  await page.setViewportSize(desktop)
  await page.locator('a[href="#travel"]').click()
  await current(page,'default').waitFor()
  await change(page,'yuri')
  await face('welcome')
  // 같은 화면에서 한 프레임에 정확히 한 장만 보이는지 확인한다.
  await page.evaluate(()=>{
    window.framesSeen={frames:0,wrong:0}
    function observe(){
      if (!window.framesSeen) return
      const images=document.querySelectorAll('.friend-opener img:not([hidden])')
      window.framesSeen.frames++
      if (images.length!==1 || !images[0].naturalWidth || !images[0].offsetWidth) window.framesSeen.wrong++
      requestAnimationFrame(observe)
    }
    observe()
  })
  for (const [size,viewport] of Object.entries(sizes)) {
    await page.setViewportSize(viewport)
    await shot('welcome-'+size,'welcome')
  }
  await page.setViewportSize(desktop)
  await draft.fill('오늘은 기분이 좋아요.')
  await face('welcome')
  const pending=await hold(page,'mood')
  await draft.press('Enter')
  await pending.fetched
  for (const [size,viewport] of Object.entries(sizes)) {
    await page.setViewportSize(viewport)
    await shot('wait-'+size,'listening')
  }
  pending.release()
  await page.locator('.chat-dates').waitFor()
  for (const [size,viewport] of Object.entries(sizes)) {
    await page.setViewportSize(viewport)
    await shot('ask-'+size,'asking')
  }
  const frames=await page.evaluate(()=>{const measured=window.framesSeen;window.framesSeen=null;return measured})
  assert.ok(frames.frames>2 && frames.wrong===0)
  await nextDates()
  await face('asking')
  assert.equal(calls.filter(x=>x.includes('Yuri_ask_1')).length,1)
  checks.push('welcome → listening → dates → style, same image used once')
  await page.setViewportSize(desktop)
  await search('실내 전시를 보고 싶어요.','search-pc')
  await page.setViewportSize(mobile)
  await search('카페도 가고 싶어요.','refine-mobile',true)
  await shot('result-mobile','listening',true)
  checks.push('real search and refinement, retrieval tools, returned option order, stable upper history')
  const kept=await hold(page,'recommend')
  await draft.fill('왜 여길 추천했어?')
  await draft.press('Enter')
  const previous=await kept.fetched
  assert.ok((await previous.json()).keep_result && !previous.headers()['x-pnj-stage'])
  await page.waitForTimeout(470)
  await face('listening',true)
  kept.release()
  await draft.waitFor()
  const count=trips()
  await draft.fill('오늘은 피곤해요.')
  await draft.press('Enter')
  await face('empathyA',true)
  await face('listening')
  await draft.fill('메시지 초안')
  await change(page,'jun',true)
  await face('jun',true)
  await change(page,'yuri',true)
  await face('empathyA',true)
  assert.equal(await draft.inputValue(),'메시지 초안')
  assert.equal(trips(),count+1)
  await shot('followup-mobile','empathyA',true)
  checks.push('explanation without search, actual feeling reply, return from Jun, draft and count preserved')

  await fresh()
  await sendMood('요즘 지쳤는데 조용히 쉴 곳이 있을까요?','empathyA')
  for(const [size,viewport] of Object.entries(sizes)){
    await page.setViewportSize(viewport)
    await shot('support-'+size,'empathyA')
  }
  await nextDates()
  await face('listening')
  await draft.fill('실내 전시를 보고 싶어요.')
  const calm=page.waitForResponse(r=>r.url().endsWith('/api/travel/recommend'),{timeout:120000})
  await draft.press('Enter')
  await page.locator('.chat-wait').waitFor()
  await page.waitForTimeout(500)
  await face('listening')
  assert.ok(!(await calm).headers()['x-pnj-stage'])
  await page.locator('.chat-refine textarea').waitFor({timeout:120000})
  checks.push('support excludes bright question and thinking in actual recommendation')

  await fresh()
  await sendMood('아무것도 하고 싶지 않아요.','empathyA')
  await shot('no-activity','empathyA')
  checks.push('explicit current wish to do nothing with a matching reply')
  const cases=['친구가 힘들어해요.','예전에는 힘들었지만 지금은 괜찮아요.','저는 지금 안 힘들어요.',
    '위로는 됐고 여행지만 추천해 주세요.','오늘은 위로받고 싶어요.','그냥 누가 좀 위로해 줬으면 좋겠어요.',
    '지금은 해결책보다 위로가 필요해요.','우와 깜짝 놀랐어요.','요즘 마음이 좀 복잡해요.']
  await page.setViewportSize(mobile)
  for(const [i,text] of cases.entries()){
    await fresh()
    await sendMood(text,'listening')
    assert.equal(await open(page).locator('img').count(),2)
    if (i===4) await shot('comfort-unknown','listening')
  }
  checks.push('nine conservative fallbacks including comfort, rejection and surprise')

  await fresh()
  const bad='**/friends/Yuri/Yuri_empathy_A_1.png*'
  // 같은 문서 안에서 이미 표시한 사진은 브라우저가 재사용한다. 새 문서에서 404 수신까지 확인한다.
  await page.route(bad,r=>r.fulfill({status:404}),{times:1})
  await page.reload()
  await face('welcome')
  const missing=page.waitForResponse(bad)
  await sendMood('요즘 너무 지쳐요.','listening')
  assert.equal((await missing).status(),404)
  await page.waitForFunction(()=>document.querySelectorAll('.friend-opener img').length===2)
  await face('listening')
  await fresh()
  const gate=Promise.withResolvers(), reached=Promise.withResolvers(), done=Promise.withResolvers()
  await page.route(bad,async r=>{
    const response=await r.fetch()
    reached.resolve()
    await gate.promise
    await r.fulfill({response}).catch(()=>{})
    done.resolve()
  },{times:1})
  await page.reload()
  await face('welcome')
  await sendMood('요즘 너무 지쳐요.','listening')
  await reached.promise
  await open(page).click()
  await choose(page,'mia')
  await page.keyboard.press('Escape')
  await face('listening')
  await change(page,'min')
  gate.resolve()
  await done.promise
  await face('min')
  await change(page,'yuri')
  await face('empathyA')
  checks.push('404, late support, cancelled preview, Min and back')
  await fresh()
  await sendMood('전시를 보고 싶어요.','asking')
  await nextDates()
  await draft.fill('전시를 보고 싶어요.')
  // 아래는 신호가 있는 짧은 응답·전송 중 실패를 격리 재현한다. 실제 관광 조회와 구분한다.
  const mock=async json=>page.route(recommendation,r=>r.fulfill({headers:{'X-PnJ-Stage':'lookup'},json}),{times:1})
  const thinking=calls.filter(x=>x.includes('Yuri_think_1')).length
  await mock({stream_error:500,detail:'조회 중 오류'})
  await draft.press('Enter')
  await page.locator('.chat-active [role=alert]').waitFor()
  await face('listening')
  assert.equal(await draft.inputValue(),'전시를 보고 싶어요.')
  await mock({status:'empty',message:'모의 빠른 결과',options:[],related:[],discovery:[]})
  await draft.press('Enter')
  await page.locator('.chat-refine textarea').waitFor()
  await page.waitForTimeout(470)
  await face('listening',true)
  assert.equal(calls.filter(x=>x.includes('Yuri_think_1')).length,thinking)
  assert.ok(!calls.some(f=>/surprise|empathy_B/.test(f)))
  checks.push('simulated stream error, fast retry, no stale timer, no preview-only requests')
  // 처음으로 긍정적 놀람을 실제로 표현하는 턴이다. 앞의 단순 놀람과 과거·타인 사례는 경청이다.
  const countBeforeNews=trips()
  await fresh()
  await sendMood('기대도 안 했는데 깜짝 선물 받아서 기뻐요.','surprised')
  await shot('surprise-mobile','surprised')
  await page.setViewportSize(desktop)
  await shot('surprise-pc','surprised')
  await nextDates()
  await face('listening')
  await fresh()
  await sendMood('우와, 합격해서 진짜 기뻐요!','bright')
  await shot('bright-pc','bright')
  await page.setViewportSize(mobile)
  await shot('bright-mobile','bright')
  assert.equal(trips(),countBeforeNews)
  assert.ok(!calls.some(f=>f.includes('empathy_B')))
  checks.push('explicit positive surprise, return to listening, current good news, no extra search')
  await change(page,'default')
  await page.goto(origin+'/#home')
  await page.setViewportSize(mobile)
  page.off('request',track)
  await writeFile(path.join(run,'multi.json'),JSON.stringify({checks,real,screens,frames,conservative:cases.length},null,2),{flag:'wx'})
  return '다중 표정 '+checks.length+'묶음, '+Object.keys(screens).length+'화면'
}
