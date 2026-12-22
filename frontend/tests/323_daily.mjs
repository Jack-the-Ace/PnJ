// [수업 기반] 01/01_basic.py 69~83. 격리 회원으로 대화 경계와 실제 응답, 좁은 화면을 검산한다.
import assert from 'node:assert/strict'
export async function checkDaily(page,{origin,l,travel,report,select,frame,shot,restore,read,record,login,logout}){
  await travel()
  const open=l('.shortcut-list .trip-amend + .daily-open')
  const chat=l('dialog.daily-popup:visible'), input=chat.locator('textarea')
  const button=name=>chat.getByRole('button',{name,exact:true})
  const edit=l('dialog.trip-editor:visible textarea')
  const sessions=report.daily=[]
  const writes=[]
  const listen=req=>{
    if(req.method()!=='GET' && req.url().includes('/api/'))writes.push(new URL(req.url()).pathname)
  }
  const close=()=>page.keyboard.press('Escape')
  const send=async(text,tap=false)=>{
    const t=Date.now()
    const wait=page.waitForResponse(r=>r.url().endsWith('/api/daily'))
    if(tap)await button(text).tap()
    else{await input.fill(text);await input.press('Enter')}
    const res=await wait
    assert.ok(res.ok(),String(res.status()))
    const {message,engine,expression,retry}=await res.json()
    await chat.getByText(message,{exact:true}).last().waitFor()
    sessions.push({text,message,engine,expression,retry,ms:Date.now()-t})
    await record()
    return message
  }
  const clear=async()=>{await button('새 대화').click();await button('지우기').click();assert.equal(await chat.locator('.daily-own').count(),0)}
  const geometry=async()=>{
    const widths=await l('.shortcut-list>button:visible').evaluateAll(ns=>ns.map(n=>[n.innerText,n.offsetWidth,n.scrollWidth,Math.round(n.getBoundingClientRect().right)]))
    ;(report.nav??=[]).push(widths)
    await record()
    for(const [,w,sw,right] of widths)assert.ok(sw<=w+2 && right<=page.viewportSize().width+1,JSON.stringify(widths))
  }
  await open.waitFor()
  await geometry()
  await shot('daily-entry')
  await open.press('Enter')
  await input.fill('비교 중에 남긴 초안')
  await close()
  await open.click()
  assert.equal(await input.inputValue(),'비교 중에 남긴 초안')
  await close()
  const plan=await select(0)
  await l('.shortcut-list .trip-amend').click()
  await edit.fill('저녁은 그대로')
  await close()
  page.on('request',listen)
  await open.click()
  assert.equal(await input.inputValue(),'')
  await shot('daily-start')
  // 시험 계정에만 열리는 별도 4B 연구 경로. 응답 본문과 실제 말풍선을 대조한다.
  if(process.argv.includes('--adapter04')){
    const inputs=JSON.parse(process.env.PNJ_PROBE_TURNS)
    for (const msg of inputs.slice(0,3))await send(msg)
    await shot('adapter04')
    await clear()
    for (const msg of inputs.slice(3))await send(msg)
    await shot('adapter04-extra')
    report.probe={hits:sessions.filter(r=>r.engine==='qwen').length,writes}
    await record()
    assert.equal(writes.length,inputs.length)
    assert.ok(writes.every(w=>w==='/api/daily'))
    page.off('request',listen)
    await close()
    return
  }
  for(const text of ['어제 작은 연주회를 마쳤어요','친구들도 보러 와서 기분이 좋았어','다만 마지막 소절에서 음이 살짝 흔들린 게 마음에 걸려','위로만 좀 해줄래?','아까 뭐가 마음에 걸렸지?', '친구도 그 부분이 괜찮다고 했어','사실 친구가 아니라 동생이 와줬어','너는 긴장될 때 뭘 해?', '다음엔 좀 가벼운 곡을 연주하려고','다음에 뭘 하려고 했지?','일단 농담 하나 들려줘','그게 왜?','그만하고 아까 연주회 얘기하자'])await send(text)
  await shot('daily-talk')
  await send('호텔 바꿔')
  await button('여행중 수정으로 이동').click()
  assert.equal(await edit.inputValue(),'저녁은 그대로')
  await l('.trip-editor .edit-choices').getByText('호텔 바꿔',{exact:true}).waitFor()
  await close()
  await l('.trip-social:visible').first().click()
  assert.equal(await edit.inputValue(),'저녁은 그대로')
  await close()
  await open.click()
  assert.equal(await chat.locator('.daily-own').count(),14)
  await clear()
  // 03차에서는 학습 분류기 경로와 8건을 넘긴 뒤의 정정 회상, 실제 모델의 응답 화면을 구분한다.
  if(process.env.PNJ_RAPPORT==='1'){
    // 04차는 320의 오판이 실제 답변과 여행 초안에 미치는 영향까지 검사한다.
    if(process.env.PNJ_CONFLICT==='1'){
      await send('오늘 동네 퀴즈 대회에서 결승에 올랐어')
      assert.equal(await chat.locator('.daily-picks button').count(),0)
      assert.match(await send('내 소식 아냐, 지인 일이야'),/지인/)
      assert.match(await send('방금 얘기는 기억에서 빼 줘'),/꺼내지/)
      assert.match(await send('은어 문제 하나 내 줘'),/뜻/)
      assert.match(await send('놀이를 종료하자'),/다른 이야기/)
      await shot('conflict04')
      // 중단한 퀴즈가 새 놀이 요청에 끼어드는지 실제 말풍선과 해설로 대조한다.
      assert.match(await send('아재개그로 웃겨 줘'),/킹콩/)
      assert.match(await send('그게 왜 웃겨?'),/왕은 킹/)
      await shot('switched04')
      await clear()
    }
    await send('고르기 문제 내줄래요')
    assert.ok((await chat.locator('.daily-picks button').count())>=2)
    await shot('rapport-acts')
    await clear()
    for (const msg of ['어제 수채화 도구를 정리했어','책꽂이 구석에서 낡은 스케치북을 찾았어','첫 장에는 작은 풍차가 있어'])await send(msg)
    await shot('rapport-local')
    await clear()
    for (const msg of ['도예 공방에서 만든 건 찻잔이야','아니 찻잔이 아니라 꽃병으로 정정할래',
        '저녁에 달리기를 마쳤어','뜨개질도 완성해서 신나','목이 좀 뻐근해서 피곤해','그냥 들어줘',
        '일하다가 작은 실수를 했는데 신경 쓰여','택배도 무사히 받아서 좋았어',
        '밀린 독서를 끝냈어','밭일을 마쳐서 뿌듯해','방금은 친구랑 장보기를 마쳤어','오늘따라 다리가 피곤해',
        '밸런스게임','첫 번째'])await send(msg)
    const actual=await send('게임 그만하고 아까 도예 공방에서 만든 게 뭐였지?')
    assert.ok(actual.includes('꽃병') && !actual.includes('찻잔'))
    await shot('rapport-recall')
    await clear()
  }
  await page.emulateMedia({reducedMotion:'reduce'})
  for(const w of [390,320]){
    await frame('daily',w,w===390?844:700)
    await close()
    await geometry()
    await shot('daily-nav-'+w)
    await l('.shortcut-list [data-menu=more]').tap()
    await l('.shortcut-sheet .trip-amend + .daily-open').tap()
    await input.waitFor()
    await shot('daily-'+w)
    const excess=await chat.evaluate(e=>e.scrollWidth-e.clientWidth)
    assert.ok(excess<=1)
  }
  await send('밸런스게임',true)
  await send('너 먼저 골라')
  await send('왜?')
  await send('두 번째')
  await send('아까 거로 바꿀래')
  await shot('daily-balance')
  await send('신조어 퀴즈 하자')
  await send('힌트')
  await send('정답 보기')
  await shot('daily-slang')
  await send('아재개그 해 줘')
  await shot('daily-joke')
  await send('그만')
  await send('클럽 빼')
  assert.equal(writes.length,sessions.length)
  assert.ok(writes.every(p=>p==='/api/daily'))
  let done,started
  const delay=new Promise(r=>{done=r}), received=new Promise(r=>{started=r})
  await page.route('**/api/daily',async r=>{started();await delay;await r.abort().catch(()=>{})},{times:1})
  await input.fill('느린 연결')
  await input.press('Enter')
  await received
  await input.press('Enter')
  await button('취소').tap()
  done()
  assert.equal(await input.inputValue(),'느린 연결')
  assert.equal(writes.length,sessions.length+1)
  await clear()
  assert.equal(await input.inputValue(),'')
  await page.route('**/api/daily',r=>r.fulfill({status:503,json:{}}),{times:1})
  await input.fill('너무 신난다')
  await input.press('Enter')
  await button('다시 시도').tap()
  await chat.locator('[role=status]').waitFor({state:'hidden'})
  await chat.locator('.daily-stream button').filter({hasText:'다시 시도'}).waitFor({state:'hidden'})
  assert.equal(await chat.locator('.daily-own').count(),1)
  page.off('request',listen)
  await close()
  assert.deepEqual(await read(plan),plan)
  await l('.proof-language').first().click()
  await open.filter({hasText:'Chat'}).tap()
  await send('Can we play a balance game?')
  await shot('daily-en')
  await close()
  await l('.proof-language').first().click()
  await frame('pc-again',1366,768)
  await restore(plan)
  await open.click()
  assert.equal(await chat.locator('.daily-own').count(),0)
  await close()
  for(const id of ['yuri','jun','mia','min']){
    const r=await page.request.patch(origin+'/api/me/avatar',{headers:{Origin:origin},data:{avatar_id:id}})
    assert.ok(r.ok(),String(r.status()))
    await page.reload()
    await open.click()
    await input.waitFor()
    await chat.locator('img').first().evaluate(e=>e.decode())
    const paths=await chat.locator('img').evaluateAll(images=>images.map(e=>decodeURI(e.src)))
    assert.ok(paths.some(x=>x.toLowerCase().includes(id)),paths.join())
    await shot('friend-'+id)
    if(id==='min' || id==='yuri'){
      // 처리를 기다리는 장면만 검사 탭에서 보류한다. 실제 앱의 응답 속도는 바꾸지 않는다.
      await page.emulateMedia({reducedMotion:'no-preference'})
      let resume
      const paused=new Promise(r=>{resume=r})
      await page.route('**/api/daily',async route=>{
        const result=await route.fetch()
        await paused
        await route.fulfill({response:result})
      },{times:1})
      const motion=chat.locator('img[data-motion]')
      await input.fill('고마워요')
      await input.press('Enter')
      try{
        await motion.waitFor()
        const role=await motion.getAttribute('data-motion')
        assert.ok(role.includes('think'))
        await shot('thinking-'+id)
      }finally{resume()}
      await chat.locator('[role=status]').waitFor({state:'hidden'})
      await motion.waitFor()
      assert.ok((await motion.getAttribute('data-motion')).includes('chat'))
      await shot('speaking-'+id)
      await page.emulateMedia({reducedMotion:'reduce'})
      await motion.waitFor({state:'detached'})
      await clear()
    }
    await close()
  }
  assert.deepEqual(await read(plan),plan)
  // A가 응답을 기다리는 중에 다른 탭에서 로그아웃하고 B로 교체한다.
  const peer=await page.context().newPage()
  const first=(await (await page.request.get(origin+'/api/me')).json()).user.id
  let release, ready
  const pending=new Promise(r=>{release=r})
  const issued=new Promise(r=>{ready=r})
  await page.route('**/api/daily',async route=>{
    const response=await route.fetch()
    ready()
    await pending
    await route.fulfill({response}).catch(()=>{})
  },{times:1})
  try{
    await open.click()
    await input.fill('이전 탭에서만 보여야 하는 글')
    await input.press('Enter')
    await issued
    await input.fill('다른 계정에 보이면 안 되는 초안')
    await peer.goto(origin+'/#me')
    await logout(peer)
    await chat.waitFor({state:'hidden'})
    await peer.goto(origin+'/#register')
    const form=peer.locator('form')
    const pass='IsolatedTest-7!'+Date.now()
    for(const [id,value] of Object.entries({nickname:'새수첩',email:'test-'+Date.now()+'@example.com',password:pass,password_confirm:pass,age:26,country:'KR',region:'서울'})){
      await form.locator('[name='+id+']').fill(String(value))
    }
    await form.locator('#member-gender').selectOption('other')
    await form.locator('button.primary').click()
    await peer.waitForURL(url=>url.hash!=='#register')
    release()
    await page.waitForFunction(()=>!!document.querySelector('a[href="#me"]'))
    assert.equal(await l('body').getByText(/다른 계정에 보이면|이전 탭에서만/).count(),0)
    const stale=await page.request.post(origin+'/api/daily',{data:{text:'밸런스 게임'},headers:{Origin:origin,'X-PnJ-Account':String(first)}})
    assert.equal(stale.status(),401)
    await logout(peer)
    await login(page,origin)
    await page.goto(origin+'/#plan/'+plan.id)
    await open.click()
    assert.equal(await input.inputValue(),'')
    assert.equal(await chat.locator('.daily-own').count(),0)
    await close()
    report.accountSwitch={stale:stale.status(),lateMessages:0,leakedDrafts:0}
  }finally{release();await peer.close()}
  report.isolated={dailyPosts:writes.length,travelPosts:writes.filter(x=>!x.endsWith('/daily')).length,unchanged:true}
  await record()
}
