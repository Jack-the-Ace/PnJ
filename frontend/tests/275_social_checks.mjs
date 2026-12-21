// [수업 기반] 01_Python/01_basic.py 69~83행의 목록과 사전.
// [PnJ 적용] 014가 발행한 격리 계정과 271의 저장 여행에서 실제 브라우저로 수다를 전송한다.
// [추가 개념] 고장·지연·이미지 누락만 Playwright로 모사한다. 실제 추천·수다·저장과 구분한다.
import assert from 'node:assert/strict'
import path from 'node:path'
import process from 'node:process'
import { writeFile } from 'node:fs/promises'

export async function inspectSocial(page, run) {
  const {origin,href} = new URL(page.url())
  assert.ok(origin.startsWith('http://127.0.0.1:') && href.includes('/#plan/'))
  const read=async()=> (await page.request.get(origin+'/api/plans/'+href.split('#plan/')[1])).json()
  const before = await read(), start = page.viewportSize()
  if (process.argv.includes('--social-long')) {
    await inspectLongSocial(page,run)
    assert.deepEqual(await read(),before)
    return
  }
  const record={turns:[], images:[], edits:[], mutations:[], synthetic:[],passed:[]}
  const dump=()=>writeFile(path.join(run,'social.json'), JSON.stringify(record,null,2))
  function observe(req) {
    const path=new URL(req.url()).pathname
    if (!path.startsWith('/api/') || req.method()==='GET' || path==='/api/companion') return
    if (path==='/api/travel/edit') {
      const body=req.postDataJSON()
      if(body.text==='cancel proposal'&&!body.confirm)record.cancellations=(record.cancellations||0)+1
      else record.edits.push({confirmation:!!body.confirm})
    }
    else if(path!=='/api/me/avatar') record.mutations.push(path)
  }
  page.on('request',observe)
  const dialog=page.locator('dialog.companion-dialog[open]')
  const input=dialog.locator('textarea'), user=dialog.locator('.companion-user'), answers=dialog.locator('.companion-answer')
  const reset=async()=>{await dialog.locator('.companion-reset').click();assert.equal(await user.count(),0)}
  const open=async()=>{
    await page.locator('button.trip-social').click()
    await input.waitFor()
    assert.equal(await page.locator('dialog[open]').count(),1)
  }
  const close=async()=>{
    await page.keyboard.press('Escape')
    await page.locator('dialog[open]').waitFor({state:'hidden'})
    await page.waitForTimeout(100)
  }
  async function shot(name) {
    const size=page.viewportSize()
    const file='social-'+size.width+'-'+name+'.png'
    await page.waitForTimeout(160)
    await page.screenshot({path:path.join(run,file)})
    const check=await dialog.evaluate(d=>{
      const nodes=[d,d.querySelector('.companion-log')]
      return {overflow:Math.max(...nodes.map(n=>n.scrollWidth-n.clientWidth)),
        interactive:[...d.querySelectorAll('header button,form button,textarea')].every(n=>{
          const b=n.getBoundingClientRect()
          return b.left>=0 && b.right<=innerWidth+1 && b.top>=0 && b.bottom<=innerHeight+1
        })}
    })
    record.images.push({...size,file,...check})
    await dump()
    assert.ok(check.overflow<2 && check.interactive, JSON.stringify(check))
  }
  const say=async(text,match,face)=>{
    const n=await user.count()
    const begin=Date.now()
    await input.fill(text)
    const visible=user.nth(n).waitFor().then(()=>Date.now()-begin)
    const [reply]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/companion')),input.press('Enter')])
    const data=await reply.json()
    assert.equal(reply.status(),200)
    await answers.nth(n+1).waitFor()
    const line=await answers.nth(n+1).locator('p').textContent()
    assert.equal(line,data.message)
    record.turns.push({text,line,face:data.expression,choices:data.choices,ms:Date.now()-begin,bubble:await visible})
    await dump()
    if(match)assert.match(line,match)
    if(face)assert.equal(data.expression,face)
    return data
  }
  const image=async name=>{
    await answers.last().locator('img:not([hidden])[src*="'+name+'"]').waitFor()
    assert.ok(await answers.last().locator('img:not([hidden])').evaluate(el=>el.complete&&el.naturalWidth>0))
  }
  const mobile=async(width,height)=>page.setViewportSize({width,height})
  await mobile(1366,768)
  await page.goto(origin+'/#home')
  await page.locator('.home-chat .trip-social').waitFor()
  await open()
  assert.match(await dialog.locator('h2').innerText(),/유리/)
  await say('오늘 별일 없어서 그냥 심심해.',/게임/,'curious')
  await image('Yuri_ask')
  await shot('home')
  await close()
  record.passed.push(25)
  await page.goto(href)
  await page.locator('button.trip-social').waitFor()
  await open()
  assert.equal(await user.count(),0)
  await say('버스 기다리는데 심심해.',/기다리/)
  await say('밸런스 게임 하자.',/둘/,'playful')
  await image('Yuri_present')
  await shot('game')
  await say('두 번째. 짐이 많거든.',/짐/)
  await say('근데 오늘은 가방 하나만 들고 나왔어.',/하나/)
  await say('이제 버스 왔다!',/챙기/)
  await shot('bus')
  await mobile(390,844)
  assert.equal(await user.count(),5)
  await shot('bus')
  assert.ok(await dialog.locator('.companion-log').evaluate(n=>n.scrollHeight-n.clientHeight-n.scrollTop<3))
  assert.match(await dialog.locator('.companion-history').first().innerText(),/창가/)
  await reset()
  await say('아까 고깃집 하나 더 넣을까 하다가 말았어. 근데 너는 삼겹살 좋아해?',/직접/)
  assert.equal(await dialog.locator('.companion-handoff').count(),0)
  assert.equal(record.edits.length,0)
  record.passed.push(26,27)

  const draft=async text=>{
    const a=await say(text,/일정/)
    await dialog.locator('.companion-handoff').click()
    const edit=page.locator('dialog.trip-editor textarea')
    await edit.waitFor()
    assert.equal(await edit.inputValue(),a.draft)
    assert.equal(await page.locator('dialog[open]').count(),1)
    assert.ok(!a.draft.includes('삼겹살') && !a.draft.includes('모자'))
    assert.equal(record.edits.length,0)
    return edit
  }
  await draft('2일차에 카페 하나 더 넣어 줘.')
  await close()
  assert.equal(record.edits.length,0)
  record.passed.push(28)
  await open()
  await say('요즘 모자를 모아.',/모자/)
  const edit=await draft('둘째 날에 카페를 추가해 줘.')
  const [proposal]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/travel/edit')),edit.press('Enter')])
  const result=await proposal.json()
  record.preview={action:result.action, ask:result.ask,message:result.message}
  await page.locator('.edit-pending').waitFor({state:'hidden'})
  const cancel=page.locator('.edit-cancel')
  if (await cancel.isVisible()) {
    const [cancelled]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/travel/edit')),cancel.click()])
    assert.ok(cancelled.ok())
    assert.equal(record.cancellations,1)
    record.preview.cancelled=true
  }
  assert.deepEqual(record.edits,[{confirmation:false}])
  await close()
  await open()
  await say('내가 아까 뭘 모은다고 했지?',/모자/)
  await shot('return')
  if(record.preview.cancelled)record.passed.push(29)
  await reset()
  for(const phrase of ['오늘은 위로도 조언도 말고 그냥 들어 줘.','미팅이 두 개나 취소됐어.','자꾸 질문하지 않았으면 좋겠어.']){
    const turn=await say(phrase)
    assert.ok(!turn.message.includes('?')&&!turn.choices.length)
  }
  await shot('quiet')
  record.passed.push(30)
  await reset()
  for(const [phrase,match] of [
    ['필름 카메라를 샀어.',/필름/],['아니, 정확히는 친구한테 빌렸어.',/빌린/],['사진은 흑백으로 찍고 싶어.',/흑백/],
    ['첫 장에는 뭐가 좋을까?',/흑백/],['그 친구한텐 뭐라고 고맙다고 할까?',/빌려.*흑백/],
  ])await say(phrase,match)
  await shot('camera')
  await mobile(1920,1080)
  await shot('camera')
  record.passed.push(31)
  await reset()
  await input.fill('조합')
  await input.dispatchEvent('compositionstart')
  await input.press('Enter')
  await input.dispatchEvent('compositionend')
  await input.press('Shift+Enter')
  assert.equal(await user.count(),0)
  assert.ok((await input.inputValue()).includes('\n'))
  await input.fill('')
  const endpoint='**/api/companion'
  for(const failure of ['empty','offline']){
    await page.route(endpoint,route=>failure==='empty'?route.fulfill({json:{}}):route.abort(),{times:1})
    await input.fill('오늘 좀 심심하네.')
    await input.press('Enter')
    await dialog.locator('.companion-retry').waitFor()
    assert.equal(await user.count(),1)
    await shot('error-'+failure)
    await dialog.locator('.companion-retry').click()
    await answers.nth(1).waitFor()
    assert.equal(await user.count(),1)
    await reset()
  }
  await page.route(endpoint,async route=>{
    const result=await route.fetch()
    await page.waitForTimeout(810)
    await route.fulfill({response:result}).catch(()=>{})
  },{times:1})
  await input.fill('내 가방은 보라색이야')
  await input.press('Enter')
  await dialog.locator('.companion-pending').waitFor()
  await shot('pending')
  await reset()
  await say('그냥 얘기하자')
  await page.waitForTimeout(850)
  assert.equal(await user.count(),1)
  assert.ok(!(await dialog.innerText()).includes('보라'))
  record.synthetic.push('empty','offline','delayed response after reset')
  record.passed.push(32)

  await reset()
  await say('오늘 진짜 지쳤어.',null,'empathyA')
  await image('Yuri_empathy_A')
  await say('아까보다는 나아졌어. 막 신나는 건 아니고.',null,'relief')
  await say('그냥 조용히 있고 싶어.',null,'listening')
  assert.deepEqual(await answers.evaluateAll(nodes=>nodes.map(node=>node.dataset.face)),['welcome','empathyA','relief','listening'])
  await shot('listening')
  await mobile(320,700)
  await shot('listening')
  await mobile(390,360)
  await shot('keyboard')
  await mobile(390,844)
  await reset()
  await say('친구는 힘들었다는데 나는 오늘 기분이 괜찮아.',/친구/,'listening')
  await say('친구 얘기 좀 들어 줬어.',/들어주/,'listening')
  await shot('perspective')
  record.passed.push(41,42)
  await reset()
  await say('오늘 뜻밖에 합격해서 기뻐!')
  await shot('news')
  await close()
  // 누락과 손상은 원본을 건드리지 않고 응답에서만 재현한다.
  for(const mode of ['missing','broken','slow']){
    const route=url=>url.pathname.endsWith('/Yuri_ask_1.png')
    let requests=0
    const stub=async r=>{
      requests++
      if(mode==='slow') {
        await page.waitForTimeout(440)
        return r.continue()
      }
      return mode==='missing'?r.abort():r.fulfill({contentType:'image/png',body:'unreadable'})
    }
    await page.route(route,stub)
    // 이미 디코딩한 정상 이미지가 브라우저에 남아 있으면 실패 상황이 재현되지 않는다.
    await page.reload()
    await page.locator('button.trip-social').waitFor()
    await open()
    await reset()
    await say('오늘은 심심하네.',null,'curious')
    await image('Yuri_chat')
    if(mode==='slow')await image('Yuri_ask')
    await shot('pose-'+mode)
    assert.ok(requests>=1)
    await close()
    await page.unroute(route,stub)
    record.synthetic.push('curious '+mode)
  }
  await inspectDedicatedRole(page,origin,run)
  record.synthetic.push('isolated role registration')
  record.passed.push(43)
  await mobile(1366,768)
  for(const [id,ko,name] of [['min','민','Min'],['jun','준','Jun'],['mia','미아','Mia'],['yuri','유리','Yuri']]){
    await page.goto(origin+'/#me')
    await page.locator('.friend-setting button[aria-haspopup="dialog"]').click()
    await page.locator('.friend-choice').filter({has:page.locator('input[value="'+id+'"]')}).click()
    await page.locator('.friend-buttons button.primary').click()
    await page.locator('.friend-setting[data-friend="'+id+'"]').waitFor()
    await page.goto(href)
    await page.locator('button.trip-social').waitFor()
    for(const en of [false,true]){
      if(en)await page.locator('.proof-language').click()
      await open()
      assert.equal(await user.count(),0)
      assert.ok((await dialog.locator('h2').innerText()).includes(en?name:ko))
      await say(en?'I am tired.':'오늘 좀 피곤하네.',null,'empathyA')
      await image(id==='yuri'?'Yuri_empathy_A':name+'_1')
      assert.ok(await dialog.locator('img').evaluateAll((nodes,name)=>nodes.every(n=>n.src.includes(name+'_')),name))
      await shot(id+(en?'-en':'-ko'))
      await close()
      if(en)await page.locator('.proof-language').click()
    }
  }
  record.passed.push(34)
  await dump()
  // 014가 로그인한 계정은 건드리지 않고 별도 쿠키 저장소에서 A → B 로그아웃 및 전환을 만든다.
  const ctx=await page.context().browser().newContext({viewport:{width:390,height:844}})
  try {
    const other=await ctx.newPage()
    other.setDefaultTimeout(8000)
    const signup=async()=>{
      const pw='isolation2026test'
      const res=await ctx.request.post(origin+'/api/register',{headers:{Origin:origin},data:{
        nickname:'수다검사',country:'KR',age:30,gender:'other',region:'서울',password:pw,password_confirm:pw,
        email:'check-social-'+Date.now()+'@example.com',
      }})
      assert.equal(res.status(),201)
      // API로 별도 가입한 후 해시만 바꾸면 직전 로그아웃 UI가 유지된다. /me부터 다시 읽는다.
      await other.goto(origin+'/#home')
      await other.reload()
      await other.locator('.trip-social').click()
    }
    await signup()
    // 본래 계정의 계획에 영향을 주지 않도록 이 창의 검사 계정에만 실추천 2건을 저장한다.
    async function setup(endpoint,data) {
      const response=await ctx.request.post(origin+'/api/'+endpoint,{headers:{Origin:origin},data,timeout:45000})
      assert.ok(response.ok(),endpoint+' '+response.status())
      return response.json()
    }
    const mood=await setup('travel/mood',{text:'오늘은 조용히 쉬고 싶어요.'})
    const result=await setup('travel/recommend',{mood:mood.state,text:'실내 전시를 보고 카페에서 쉬고 싶어요.'})
    assert.ok(result.options.length>=2)
    const urls=[]
    for(const option of result.options.slice(0,2)){
      const plan=await setup('plans',{option_id:option.option_id,style:'P&J'})
      urls.push(origin+'/#plan/'+plan.id)
    }
    await other.goto(urls[0])
    await other.locator('button.trip-social').click()
    record.isolatedTravelCount=urls.length
    let release
    const delayed=new Promise(resolve=>{release=resolve})
    await other.route(endpoint,async r=>{
      const response=await r.fetch()
      await delayed
      await r.fulfill({response}).catch(()=>{})
    },{times:1})
    const otherInput=other.locator('.companion-dialog textarea')
    await otherInput.fill('내 가방은 보라색이야')
    await otherInput.press('Enter')
    await other.locator('.companion-pending').waitFor()
    await other.goto(urls[1])
    await other.locator('button.trip-social').click()
    assert.equal(await other.locator('.companion-user').count(),0)
    await other.goto(origin+'/#me')
    await other.getByRole('button',{name:'로그아웃'}).click()
    await other.locator('.login-link').waitFor()
    await signup()
    release()
    await otherInput.fill('아까 내 가방은 무슨 색이었지?')
    await otherInput.press('Enter')
    await other.locator('.companion-answer').nth(1).waitFor()
    const text=await other.locator('.companion-dialog').innerText()
    assert.ok(!text.includes('보라')&&text.includes('듣지 못'))
    assert.ok(await other.evaluate(()=>![JSON.stringify(localStorage),JSON.stringify(sessionStorage)].join('').includes('보라')))
    await other.screenshot({path:path.join(run,'social-isolation.png')})
    record.synthetic.push('delayed across accounts')
    record.passed.push(33)
  } finally { await ctx.close() }
  page.off('request',observe)
  assert.deepEqual(record.edits,[{confirmation:false}])
  assert.deepEqual(record.mutations,[])
  assert.deepEqual(await read(),before)
  assert.equal(await page.locator('dialog[open]').count(),0)
  await page.setViewportSize(start)
  await dump()
  console.log('수다 화면·검증',record.images.length,record.passed)
}

// 211 사본을 검사 탭에서만 응답으로 대체한다. 파일·빌드·본창을 수정하거나 미승인 사진을 읽지 않는다.
// 전용 신규 사진이 없는 상태라 같은 친구의 등록된 생각 사진을 임시 시험 자원으로만 사용한다.
async function inspectDedicatedRole(page, origin, run) {
  const preview=await page.context().newPage()
  preview.setDefaultTimeout(8000)
  try {
    let installed=false
    await preview.route(/\/(?:assets\/[^/]+\.js|src\/211_travel_friends\.json)(?:\?.*)?$/,async r=>{
      const response=await r.fetch()
      const source=await response.text()
      const original=/("?(?:expressions)"?\s*:\s*\{)(\s*"?thinking"?\s*:\s*\{[^{}]*?Yuri_think_1\.png)/
      if(!original.test(source))return r.fulfill({response})
      installed=true
      const body=source.replace(original,'$1"curious":{"file":"Yuri/Yuri_think_1.png","eye":32,"x":55,"zoom":1.35},$2')
      await r.fulfill({response,body})
    })
    await preview.goto(origin+'/#home')
    await preview.locator('.trip-social').click()
    assert.ok(installed)
    const draft=preview.locator('.companion-dialog textarea')
    await draft.fill('오늘 좀 심심해.')
    await draft.press('Enter')
    await preview.locator('.companion-answer[data-face=curious] img:not([hidden])[src*="Yuri_think"]').waitFor()
    await preview.screenshot({path:path.join(run,'social-synthetic-role.png')})
  } finally { await preview.close() }
}

// 합성 대화 스트레스 시험. 날짜나 장소 입력 없이 40회 경계를 넘기고, 길이·응답 반복·요청 수를 확인한다.
async function inspectLongSocial(page,run){
  const input=page.locator('.companion-dialog textarea')
  const dialog=page.locator('.companion-dialog')
  const samples=[], assets=[], other=[]
  const messages=[
    '안녕하세요!',  '오늘 너무 외로워서요.',  '버스 정류장에서 기다리는데 한참 남았네.',
    '좋아요',  '창가가 더 좋아',  '저는 한 도시에서 한 달',
    '바다!',  '사진만 남기기',  '마지막은 돌아와서 쉬기',
    '버스 도착했네',  '어제 친구랑 강릉에 여행 갔다 왔어',  '파란 바다가 생각나',
    '우체국 앞에서 우표를 사 왔어.',  '요새 우표를 모으고 있어.',  '처음 산 우표가 제일 좋아.',
    '내가 뭘 모은다고 했지?',  '나는 필름 카메라를 장만했어.',  '아니 친구가 전에 빌려준 거야.',
    '그걸로 흑백 사진 찍고 싶어.',  '첫 컷에 뭘 찍을까?',  '다른 건?',
    '이번에는 컬러로!',  '그 친구한테 어떻게 감사 인사를 할까?',  '지금 비 와?',
    '내 위치는 알 수 있어?',  '농담이야',  '내 가방은 주황색이야',
    '내 가방은 무슨 색이지?',  '음악을 좀 듣고 있는데',  '바다 소리로 시작하는 재즈야',
    '내 취미는 뜨개질이야',  '할머니 선물이 만들고 싶어서',  '내 취미를 기억해?',
    '오늘 회사에서 정말 힘들었어',  '지금은 좀 괜찮아졌어',  '내일 시험이라 응원해 줘',
    '기분 전환하려고 빵을 구웠어',  '반죽이 생각한 대로 부풀지 않았어.',  '요새 가끔 잠이 안 와.',
    '그냥 내 얘기만 들어줘',  '회사에서 잡았던 약속이 취소됐어',  '잠시 조용히 있고 싶어',
    '이제 질문해도 돼',  '우산을 놓고 왔는데 지금 비 와?',  '오늘 내 얘기 들어줘서 고마워',
  ]
  function count(req) {
    const url=new URL(req.url()).pathname
    if (url.startsWith('/friends/'))assets.push(url)
    if (url.startsWith('/api/') && req.method()!=='GET' && url!=='/api/companion')other.push(url)
  }
  page.on('request',count)
  await page.locator('.trip-social').click()
  await input.waitFor()
  const size=page.viewportSize()
  for(const [i,text] of messages.entries()) {
    if(i===20)await page.setViewportSize({width:320,height:700})
    await input.fill(text)
    const at=Date.now()
    const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/companion')),input.press('Enter')])
    const data=await response.json()
    assert.equal(response.status(),200)
    assert.ok(!data.draft&&data.message)
    await page.waitForFunction(expected=>{
      const all=document.querySelectorAll('.companion-answer p')
      return all[all.length-1]?.innerText===expected
    },data.message)
    const ms=Date.now()-at
    const n=await dialog.locator('.companion-user').count()
    assert.equal(n,Math.min(i+1,40))
    samples.push({index:i+1,text,reply:data.message,face:data.expression,ms,visibleTurns:n})
    if([8,20,32,45].includes(i+1))await page.screenshot({path:path.join(run,'social-long-'+(i+1)+'.png')})
  }
  assert.deepEqual(other,[])
  const urls=[...new Set(assets)]
  const times=samples.map(x=>x.ms).sort((a,b)=>a-b)
  const results={samples,distinct:new Set(samples.map(x=>x.reply)).size,
    repeated:samples.filter((x,i)=>i&&samples[i-1].reply===x.reply).length,
    min:times[0],median:times[22],max:times.at(-1),other,
    assets:urls.map(url=>({url,requests:assets.filter(x=>x===url).length}))}
  await writeFile(path.join(run,'social-long.json'),JSON.stringify(results,null,2))
  assert.ok(await dialog.locator('.companion-log').evaluate(n=>n.scrollWidth<=n.clientWidth+1 && n.scrollHeight-n.scrollTop-n.clientHeight<3))
  await page.keyboard.press('Escape')
  page.off('request',count)
  await page.setViewportSize(size)
}

