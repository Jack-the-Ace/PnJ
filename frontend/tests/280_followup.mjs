// [수업 기반] 01_Python/01_basic.py 69~83행, 순서 목록과 사전.
// [PnJ 적용] 014의 격리 DB와 271에서 고른 실제 여행. 프레임마다 화면에 보이는 사진과 해독·시각을 검사한다.
// [추가 개념] 응답을 붙들거나 이미지 한 장을 손상시킨 경우는 자연 속도 실앱 검사와 분리한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import { writeFile } from 'node:fs/promises'
import { applyMode } from './243_trip_modes.mjs'

export async function inspectGestures(page,run) {
  const home = page.url()
  assert.ok(home.startsWith('http://127.0.0.1:') && home.includes('/#plan/'))
  const log = []
  const dump = ()=>writeFile(path.join(run,'motion.json'),JSON.stringify(log,null,2))
  const close = async()=>{
    await page.keyboard.press('Escape')
    await page.locator('dialog[open]').waitFor({state:'hidden'})
    await page.waitForTimeout(120)
  }
  const chat = page.locator('button.trip-social')
  const edit = page.locator('button.trip-amend')
  const speech = page.locator('.companion-dialog textarea')
  const request = page.locator('.trip-editor textarea')
  const submit = async(field,text)=>{
    await field.fill(text)
    await field.press('Enter')
  }
  const shot = async tag=>{
    const name='motion-'+page.viewportSize().width+'-'+tag+'.png'
    await page.screenshot({path:path.join(run,name)})
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    return name
  }
  // requestAnimationFrame 기준으로 해독이 끝난 실측 사진만 센다. 숨겨진 태그·사전 로드는 제외한다.
  async function observe(title,controlled=false) {
    await page.evaluate(()=>{
      const audit={start:performance.now(),frames:[],multiple:0}
      window.pnjMotionAudit=audit
      function inspect() {
        const visible=Array.from(document.querySelectorAll('img[data-motion]')).filter(image=>
          !image.hidden && image.naturalWidth && image.complete && image.checkVisibility({visibilityProperty:true}))
        audit.multiple=Math.max(audit.multiple,visible.length)
        for(const image of visible) {
          const {motion,frame}=image.dataset
          const prev=audit.frames.at(-1)
          if (prev?.motion===motion && prev.frame===+frame) continue
          const {x,y,width,height}=image.getBoundingClientRect()
          const box=image.closest('.friend-mark,.trip-present').getBoundingClientRect()
          audit.frames.push({motion,frame:+frame,ms:Math.round(performance.now()-audit.start),
            file:new URL(image.currentSrc).pathname.split('/').at(-1),
            pixels:image.naturalWidth,shown:[x,y,width,height].map(Math.round),box:[box.width,box.height].map(Math.round)})
        }
        audit.tick=requestAnimationFrame(inspect)
      }
      inspect()
    })
    return async (expected, file)=>{
      const result = await page.evaluate(()=>{
        const audit=window.pnjMotionAudit
        cancelAnimationFrame(audit.tick)
        return {frames:audit.frames,peak:audit.multiple,ms:Math.round(performance.now()-audit.start)}
      })
      log.push({title,controlled,file,...page.viewportSize(),...result})
      await dump()
      assert.ok(result.peak<=1,title)
      const sequence=result.frames.map(f=>f.motion+f.frame)
      if (expected) assert.deepEqual(sequence,expected,title)
      for (const frame of result.frames) {
        assert.match(frame.file,new RegExp('^Yuri_'+frame.motion+'_1_(open_)?f0'+frame.frame+'\\.webp$'))
        assert.ok(frame.shown[2]===frame.shown[3] && frame.box[0]>30)
        if (frame.motion==='present') assert.equal(frame.shown[2],frame.box[0])
      }
      return sequence
    }
  }

  const talking = [1,2,3,2,4,2,1].map(n=>'chat'+n)
  const thinking = [1,2,3,4].map(n=>'think'+n)
  const presenting = [1,2,3,4].map(n=>'present'+n)
  const endpoint='**/api/travel/edit'
  const add='제외하는 장소 없이 고깃집 추가는 불가능한가?'
  const bag='내 가방은 보라색이야'
  const openEdit=async()=>{
    await page.locator('.mode-days button').nth(1).click()
    await edit.click()
    await request.waitFor()
  }
  const plan=await applyMode(page,'P&J')
  for(const [width,height] of [[1366,768],[390,844]]) {
    await page.setViewportSize({width,height})
    await chat.click()
    await page.locator('.companion-reset').click()
    let finish=await observe('수다 새 답변')
    await submit(speech,bag)
    await page.locator('.companion-answer').nth(1).waitFor()
    await page.waitForTimeout(130)
    const social=await shot('social')
    await page.waitForTimeout(2000)
    await finish(talking,social)
    assert.equal(await page.locator('img[data-motion]').count(),0)
    await close()
    finish=await observe('수다 기록 복원과 입력')
    await chat.click()
    await speech.fill('아까')
    await page.locator('.companion-log').evaluate(n=>n.scrollTop=0)
    await page.waitForTimeout(450)
    await finish([])
    await close()

    await openEdit()
    finish=await observe('수정 대화 새 답변')
    await submit(request,'기존 일정은 그대로 두자')
    await page.locator('.edit-reply:not(.edit-pending)').first().waitFor()
    await page.waitForTimeout(130)
    const reply=await shot('answer')
    await page.waitForTimeout(2000)
    await finish(talking,reply)
    await close()

    await openEdit()
    let release
    const wait=new Promise(resolve=>{release=resolve})
    await page.route(endpoint,async r=>{
      const response=await r.fetch()
      await wait
      await r.fulfill({response}).catch(()=>{})
    },{times:1})
    finish=await observe('수정 제안, 실제 응답을 보류해 긴 처리 모사',true)
    try {
      await submit(request,add)
      await page.locator('[data-motion=think][data-frame="3"]').waitFor({timeout:4000})
      await shot('thinking')
      await page.waitForTimeout(760)
    } finally { release() }
    await page.locator('.edit-save').waitFor()
    await page.locator('[data-motion=think][data-frame="4"]').waitFor({timeout:1500})
    await shot('ready')
    await page.locator('[data-motion=present][data-frame="4"]').waitFor({timeout:3000})
    await page.waitForTimeout(380)
    await finish([...thinking,...presenting],await shot('proposal'))
    await close()
    await openEdit()
    finish=await observe('수정 제안, 정상 속도')
    await submit(request,add)
    await page.locator('.edit-save').waitFor()
    await page.waitForTimeout(1900)
    assert.deepEqual((await finish(null,await shot('actual'))).slice(-4),presenting)
    await close()
  }
  // 정지 컷, 취소, 오류는 브라우저에서 강제로 재현한다. 사용자 계획에는 커밋하지 않는다.
  await chat.click()
  await page.locator('.companion-reset').click()
  let finish=await observe('조용한 경청과 무거운 대화')
  for (const [i,text] of ['오늘 정말 많이 지쳤어.','그냥 내 얘기만 들어 줘.'].entries()) {
    await submit(speech,text)
    await page.locator('.companion-answer').nth(i+1).waitFor()
    await page.waitForTimeout(400)
  }
  await page.locator('.companion-answer[data-face=empathyA]').first().waitFor()
  await finish([],await shot('support'))
  await close()
  await page.emulateMedia({reducedMotion:'reduce'})
  await openEdit()
  finish=await observe('동작 줄이기',true)
  await submit(request,add)
  await page.locator('.edit-save').waitFor()
  await page.waitForTimeout(600)
  await finish([],await shot('reduce'))
  // 저장 실패는 서버에 저장 요청을 보내지 않고 HTTP 오류를 반환한다.
  finish=await observe('저장 오류',true)
  await page.route(endpoint,r=>r.fulfill({status:503,json:{detail:'통제한 서버 오류'}}),{times:1})
  await page.locator('.edit-save').click()
  await page.locator('.edit-error').waitFor()
  assert.equal(await page.locator('.edit-result').count(),0)
  await finish([],await shot('save-error'))
  await close()
  await page.emulateMedia({reducedMotion:'no-preference'})
  await openEdit()
  let release
  const hold=new Promise(resolve=>{release=resolve})
  await page.route(endpoint,async r=>{
    const response=await r.fetch()
    await hold
    await r.fulfill({response}).catch(()=>{})
  },{times:1})
  finish=await observe('처리 도중 창 닫기',true)
  try {
    await submit(request,add)
    await page.locator('[data-motion=think][data-frame="1"]').waitFor()
    await close()
  } finally { release() }
  await page.waitForTimeout(850)
  const ended=await finish(null)
  assert.ok(ended.length && ended.every(frame=>frame.startsWith('think') && frame!=='think4'))
  assert.equal(await page.locator('img[data-motion]').count(),0)
  for (const mode of ['broken','slow']) {
    const frame=/\/Yuri_chat_1_f03\.webp/
    let hits=0
    await page.route(frame,async r=>{
      hits++
      if (mode==='broken') return r.fulfill({contentType:'image/webp',body:'invalid'})
      await page.waitForTimeout(1250)
      return r.continue()
    })
    await page.reload()
    await chat.click()
    finish=await observe('프레임 '+mode,true)
    await submit(speech,bag)
    await page.locator('.companion-answer').nth(1).waitFor()
    await page.waitForTimeout(1500)
    await finish([],await shot(mode))
    assert.ok(hits>0)
    await page.locator('.companion-answer').last().locator('img:not([hidden])[src*="Yuri_chat_1.png"]').waitFor()
    await close()
    await page.unroute(frame)
  }

  const {origin}=new URL(home)
  // 두 탭의 실제 계정 알림으로 재생 중 친구를 교체한다. 상대 계정이나 운영 DB는 사용하지 않는다.
  const other=await page.context().newPage()
  try {
    await other.goto(origin+'/#me')
    const select=async id=>{
      await other.locator('.friend-setting button[aria-haspopup="dialog"]').click()
      await other.locator('.friend-choice').filter({has:other.locator('input[value="'+id+'"]')}).click()
    }
    const apply=async id=>{
      await other.locator('.friend-buttons button.primary').click()
      await other.locator('.friend-setting[data-friend="'+id+'"]').waitFor()
      await page.getByRole('button',{name:id==='min'?/민과 수다/:/유리와 수다/}).waitFor()
    }
    await select('min')
    await page.bringToFront()
    await chat.click()
    await page.locator('.companion-reset').click()
    finish=await observe('대화 동작 중 실제 친구 변경')
    await submit(speech,bag)
    await page.locator('[data-motion=chat][data-frame="1"]').waitFor()
    await apply('min')
    await page.locator('.companion-dialog').waitFor({state:'hidden'})
    await chat.click()
    await submit(speech,bag)
    await page.locator('.companion-answer').nth(1).locator('img[src*="Min_1"]:not([hidden])').waitFor()
    await page.waitForTimeout(700)
    assert.equal(await page.locator('.companion-dialog img[src*=Yuri],img[data-motion]').count(),0)
    const swap=await finish(null,await shot('friend'))
    assert.equal(swap[0],'chat1')
    await close()
    await select('yuri')
    await apply('yuri')
  } finally { await other.close() }

  for (const [width,height] of [[1366,768],[390,844]]) {
    await page.setViewportSize({width,height})
    // 상세에서 해시만 바꾸면 기존 코스와 추가 대화를 복원하므로, 새 여행은 최초 진입으로 시작한다.
    await page.goto(origin+'/#travel')
    await page.reload()
    const composer=page.locator('.chat-compose textarea')
    await page.locator('.chat-avatar[data-friend=yuri]').first().waitFor()
    finish=await observe('여행 대화의 짧은 답변')
    await submit(composer,'오늘은 평범한 하루였어요.')
    await page.locator('form.chat-dates').waitFor()
    await page.waitForTimeout(2100)
    await finish(talking)
    await page.getByLabel('시작일',{exact:true}).fill('2026-12-21')
    await page.getByLabel('종료일',{exact:true}).fill('2026-12-21')
    await page.getByRole('button',{name:'날짜 확인'}).click()
    finish=await observe('일반 추천 처리와 소개, 정상 속도')
    const pending=page.locator('[data-motion=think][data-frame="3"]').waitFor({timeout:12000})
      .then(()=>shot('preparing'),()=>null)
    const [res]=await Promise.all([
      page.waitForResponse(r=>r.url().endsWith('/api/travel/recommend'),{timeout:90000}),
      submit(composer,'서울에서 산책하고 카페에 갈래요.')
    ])
    const data=await res.json()
    await pending
    assert.ok(res.ok() && data.options.length)
    await page.locator('.chat-course[data-option]').first().waitFor()
    await page.waitForTimeout(2000)
    const sequence=await finish(null,await shot('recommend'))
    assert.deepEqual(sequence.slice(-4),presenting)
    await page.goto(home)
  }
  const read=async()=> (await page.request.get(new URL('/api/plans/'+plan.id,home).href)).json()
  assert.deepEqual(await read(),plan)
}
