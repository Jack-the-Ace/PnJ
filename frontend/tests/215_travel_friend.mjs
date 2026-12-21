// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·사전 → 표시 순서와 서버 저장값 대조.
// 014가 만든 합성 회원·실제 브라우저 → 검증 수치와 화면. 실패 응답과 시험 이미지만 따로 모의한다.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { build } from 'vite'

const api = '**/api/me/avatar'
const dialog = '.friend-dialog[open]'
const current = (p, id) => p.locator('.friend-setting[data-friend="'+id+'"] button:enabled')
const button = p => p.locator('.friend-buttons .primary')
const radio = (p,id) => p.locator('.friend-choice input[value="'+id+'"]')
const pick = async (p,id) => id==='default' ? p.locator('.friend-preview button').click() : radio(p,id).check()
const opener = p => p.locator('.friend-setting > button')
const show = async (p,id) => {
  await opener(p).click()
  await pick(p,id)
  await button(p).click()
  await current(p,id).waitFor()
}

// 변경 통지에 따른 A의 재조회가 진행 중일 때 로그아웃하고 B로 가입한다.
// 브라우저의 요청 취소와 응답 지연은 별도로 관찰한다. 값은 서버가 실제 반환한 결과다.
export async function holdReply(page, nextTab) {
  await current(page,'default').waitFor()
  await current(nextTab,'default').waitFor()
  const queued = Promise.withResolvers()
  const gate = Promise.withResolvers()
  const done = Promise.withResolvers()
  await page.route(api, async route=>{
    const response = await route.fetch()
    queued.resolve((await response.json()).avatar_id)
    await gate.promise
    await route.fulfill({response}).catch(()=>{})
    done.resolve()
  },{times:1})
  await show(nextTab,'yuri')
  const timer = AbortSignal.timeout(8000)
  assert.equal(await Promise.race([queued.promise,new Promise(resolve=>timer.onabort=()=>resolve('timeout'))]), 'yuri')
  return async ()=>{
    await current(page,'default').waitFor()
    gate.resolve()
    await done.promise
    await current(page,'default').waitFor()
    await show(page,'jun')
    await nextTab.goto(new URL('/#me',page.url()).href)
    await current(nextTab,'jun').waitFor()
  }
}

// Vite의 메모리 빌드에서만 선택지를 바꾼다. 실제 앱과 DB, 211 원본에는 쓰지 않는다.
// 시험용 PNG는 설치된 도구의 아이콘이다. 최종 초상화나 회원 이미지와 혼동하지 않는다.
async function tryAssets(page,project,origin,metrics) {
  const root = path.join(project,'frontend')
  const catalog = JSON.parse(await readFile(path.join(root,'src/211_travel_friends.json'),'utf8'))
  for (const f of catalog.friends) f.card = f.chat = f.greeting = f.fullBody = null
  catalog.friends[0].card = 'Yuri/sample.png'
  // 마이페이지·인사는 정면을 기본으로, 대화는 전용 사진을 먼저 쓴다.
  catalog.friends[1].card = catalog.friends[1].chat = 'Min/missing.webp'
  catalog.friends[0].greeting = catalog.friends[0].chat = 'Yuri/missing.webp'
  catalog.friends.push({...catalog.friends[2],id:'trial',order:5,ko:'시험',en:'Test'})
  const built = await build({root,configFile:false,publicDir:false,logLevel:'silent',esbuild:{jsx:'automatic'},
    // 실서비스 Vite가 만든 승인 목록 대신 시험용 두 주소만 메모리 빌드에 전달한다.
    define:{'import.meta.env.PNJ_FRIEND_URLS':JSON.stringify({
      'Yuri/sample.png':'/friends/Yuri/sample.png','Min/missing.webp':'/friends/Min/missing.webp','Yuri/missing.webp':'/friends/Yuri/missing.webp',
    })},
    plugins:[{name:'fixture',enforce:'pre',load(id){
      if(id.endsWith('211_travel_friends.json')) return JSON.stringify(catalog)
    }}],build:{write:false}})
  const files = new Map((Array.isArray(built)?built[0]:built).output.map(asset=>['/'+asset.fileName,asset]))
  const trial = await page.context().newPage()
  let id = null, failed = 0
  trial.setDefaultTimeout(7000)
  try {
    await trial.route('**/*',async route=>{
      const req = route.request()
      const url = new URL(req.url())
      if (url.origin!==origin) return route.abort()
      const file = url.pathname
      if (file==='/api/me/avatar') {
        if (req.method()==='PATCH') id=req.postDataJSON().avatar_id
        return route.fulfill({json:{avatar_id:id}})
      }
      if (file==='/friends/Min/missing.webp'||file==='/friends/Yuri/missing.webp') {
        failed++
        return route.fulfill({status:404,body:''})
      }
      if (file==='/friends/Yuri/sample.png') return route.fulfill({
        path:path.join(root,'node_modules/playwright-core/lib/server/chromium/appIcon.png')})
      const asset = files.get(file==='/'?'/index.html':file)
      if (!asset) return route.continue()
      const contentType = file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':'text/html'
      return route.fulfill({contentType:contentType+'; charset=utf-8',body:asset.code??asset.source})
    })
    await trial.goto(origin+'/#me')
    await current(trial,'default').waitFor()
    await opener(trial).click()
    assert.equal(await trial.locator('.friend-choice').count(),5)
    await trial.locator('.friend-choice img[src$="sample.png"]').evaluate(img=>img.decode())
    await trial.keyboard.press('Escape')
    await show(trial,'trial')
    await trial.reload()
    await current(trial,'trial').waitFor()
    await show(trial,'min')
    await trial.waitForFunction(()=>!document.querySelector('.friend-setting img'))
    assert.equal(id,'min')
    assert.equal(await trial.locator('.friend-setting .friend-mark').textContent(),'민')
    const count = failed
    const box = () => trial.locator('.friend-setting .friend-mark').boundingBox()
    const missing = await box()
    await show(trial,'yuri')
    await trial.locator('.friend-setting img').evaluate(img=>img.decode())
    assert.equal(id,'yuri')
    assert.deepEqual(await box(),missing)
    assert.ok(count>=1 && failed<=count+1)
    await trial.goto(origin+'/#travel')
    const first = trial.locator('.friend-opener')
    await first.locator('img[src$="sample.png"]').evaluate(img=>img.decode())
    const initial = await first.locator('.friend-mark').boundingBox()
    for (const key of ['min','yuri']) {
      await first.click()
      await pick(trial,key)
      await button(trial).click()
      await trial.locator('.chat-avatar[data-friend="'+key+'"]').waitFor()
      if (key==='min') {
        await trial.waitForFunction(()=>!document.querySelector('.friend-opener img'))
        assert.equal(await first.locator('b').textContent(),'민')
      } else await first.locator('img[src$="sample.png"]').evaluate(img=>img.decode())
      assert.equal(id,key)
      assert.deepEqual(await first.locator('.friend-mark').boundingBox(),initial)
    }
    await trial.locator('.chat-compose textarea').fill('오늘은 조용히 쉬고 싶어요.')
    await trial.locator('.chat-compose textarea').press('Enter')
    await trial.locator('.chat-dates').waitFor()
    await first.locator('img[src$="sample.png"]').evaluate(img=>img.decode())
    assert.equal(await first.locator('.friend-greeting').count(),0)
    metrics.fixture = {fifth:true,missingRequests:failed,recovered:true,width:missing.width,height:missing.height,
      chatWidth:initial.width,chatHeight:initial.height}
  } finally {
    await trial.close()
  }
}

export async function verifyFriends(page,{project,run,desktop,mobile,login,logout,origin}) {
  const metrics = {screens:{},requests:0,images:0,restored:[]}
  const { friends } = JSON.parse(await readFile(path.join(project,'frontend/src/211_travel_friends.json'),'utf8'))
  const listed = friends.filter(f=>f.active).sort((a,b)=>a.order-b.order)
  const approved = new Set()
  const unexpected = []
  // 배포 자산의 내용과 실제 화면이 요청한 버전이 일치해야 한다.
  metrics.versions={}
  const expressions = listed.flatMap(f=>Object.values(f.expressions ?? {})).filter(x=>!x.previewOnly).map(x=>x.file)
  const sources = new Set([...listed.flatMap(f=>[f.card,f.greeting,f.chat,f.present,f.success,f.guide,f.letsgo,f.fullBody,f.fullBodyFallback,...Object.values(f.motions??{}).flat()]).filter(Boolean), ...expressions])
  for (const requested of sources) {
    // 211의 등록명은 유지하고 같은 이름의 PNG·WebP 중 Vite가 실제 선택한 판본을 대조한다.
    assert.match(requested,/^(Yuri|Min|Mia|Jun)\/[a-zA-Z가-힣0-9_-]+\.(png|webp)$/)
    const alternate=requested.replace(/\.[^.]+$/,requested.endsWith('.png')?'.webp':'.png')
    const exact=expressions.includes(requested) || listed.some(f=>f.chat===requested || f.greeting===requested || [f.present,f.success,f.guide,f.letsgo].includes(requested))
    for (const name of exact?[requested]:[requested,alternate]) {
      const bytes=await readFile(path.join(project,'frontend/src/images/Avatar',name)).catch(error=>{
        if (error.code!=='ENOENT') throw error
        return null
      })
      if (!bytes) continue
      const file='/friends/'+name
      approved.add(file)
      metrics.versions[file]=createHash('sha256').update(bytes).digest('hex').slice(0,16)
      break
    }
  }
  function track(req) {
    const url = new URL(req.url())
    if (url.pathname.startsWith('/friends/')) {
      metrics.images++
      const file=decodeURIComponent(url.pathname)
      if (!approved.has(file) || url.searchParams.get('v')!==metrics.versions[file]) unexpected.push(file)
    }
    if (url.pathname.includes('/images/Avatar/')) unexpected.push(url.pathname)
    if (req.url().endsWith('/travel/recommend')) metrics.requests++
  }
  page.on('request',track)
  const capture = async (name,selector,cols)=>{
    const element = page.locator(selector)
    await element.locator('img[src]').evaluateAll(imgs=>Promise.all(imgs.map(img=>img.decode())))
    const result = await element.evaluate(el=>{
      const rects = [...el.querySelectorAll('.friend-choice')].map(x=>x.getBoundingClientRect())
      return {width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth-innerWidth,
        inside:el.scrollWidth-el.clientWidth,columns:new Set(rects.map(box=>box.x)).size}
    })
    assert.ok(result.overflow<=1 && result.inside<=1,name)
    if (cols) assert.equal(result.columns,cols)
    metrics.screens[name]=result
    await element.screenshot({path:path.join(run,name+'.png'),animations:'disabled'})
  }
  const language = lang => page.getByRole('button',{name:lang,exact:true}).click()
  const close = () => page.locator(dialog).waitFor({state:'detached'})
  const restore = async id=>{
    await page.reload()
    await current(page,id).waitFor()
    metrics.restored.push(id)
  }
  // 007 비회원 표지의 대표 사진 요청과 회원 미선택 상태의 요청을 분리한다.
  await page.evaluate(()=>performance.clearResourceTimings())
  await page.goto(origin+'/#me')
  await current(page,'default').waitFor()
  metrics.initialPictures=await page.evaluate(()=>performance.getEntriesByType('resource')
    .filter(e=>/^\/(friends|place-art)\//.test(new URL(e.name).pathname)).length)
  assert.equal(metrics.initialPictures,0)
  await page.setViewportSize(desktop)
  await opener(page).press('Enter')
  await page.keyboard.press('Space')
  assert.ok(await radio(page,'yuri').isChecked())
  await page.keyboard.press('ArrowRight')
  assert.ok(await radio(page,'min').isChecked())
  await page.keyboard.press('ArrowLeft')
  assert.deepEqual(await page.locator('.friend-choice input').evaluateAll(els=>els.map(el=>el.value)),listed.map(f=>f.id))
  assert.equal(await page.locator('.friend-hint').count(),Number(listed.some(f=>!f.fullBody)))
  await capture('pick-pc-ko',dialog,1)
  await button(page).press('Enter')
  await current(page,'yuri').waitFor()
  assert.ok(await opener(page).evaluate(el=>document.activeElement===el))
  await capture('me-pc-ko','.friend-setting')
  await restore('yuri')
  await logout(page)
  await login(page,origin)
  await page.goto(origin+'/#me')
  await current(page,'yuri').waitFor()
  await show(page,'min')
  await restore('min')
  await opener(page).click()
  await pick(page,'mia')
  await page.keyboard.press('Escape')
  await close()
  await current(page,'min').waitFor()
  await language('English')
  await capture('me-pc-en','.friend-setting')
  await opener(page).click()
  await pick(page,'jun')
  await capture('pick-pc-en',dialog,1)
  await page.setViewportSize(mobile)
  await capture('pick-mobile-en',dialog,4)
  await page.route(api,route=>route.fulfill({status:503,json:{}}),{times:1})
  await button(page).tap()
  await page.locator('.friend-dialog [role="alert"]').waitFor()
  assert.ok(await radio(page,'jun').isChecked())
  assert.equal(await page.locator('.friend-setting').getAttribute('data-friend'),'min')
  await capture('retry-mobile-en',dialog,4)
  let patches = 0
  const delay = async route=>{
    patches++
    const response=await route.fetch()
    await new Promise(resolve=>setTimeout(resolve,220))
    await route.fulfill({response})
  }
  await page.route(api,delay)
  await button(page).dblclick()
  await current(page,'jun').waitFor()
  assert.equal(patches,1)
  await page.unroute(api,delay)
  await capture('me-mobile-en','.friend-setting')
  await restore('jun')
  await capture('me-mobile-ko','.friend-setting')
  await opener(page).tap()
  await radio(page,'mia').tap()
  // 터치 직후의 일시적인 브라우저 탭 강조가 사라진 뒤 정지 화면을 보존한다.
  await page.waitForTimeout(350)
  await capture('pick-mobile-ko',dialog,4)
  await page.setViewportSize({width:320,height:600})
  await page.evaluate(()=>document.documentElement.style.fontSize='125%')
  await capture('narrow',dialog)
  await page.evaluate(()=>document.documentElement.style.removeProperty('font-size'))
  await page.setViewportSize(mobile)
  await page.locator('.friend-buttons .secondary').tap()
  await show(page,'default')
  await restore('default')
  await show(page,'mia')
  await restore('mia')
  await page.goto(origin+'/#home')
  await page.getByRole('link',{name:'미아와 여행 찾기',exact:true}).waitFor()
  await page.goto(origin+'/#plans')
  await page.getByRole('link',{name:'미아와 여행 찾기',exact:true}).waitFor()
  await page.goto(origin+'/#mind')
  await page.getByRole('heading',{name:'미아',exact:true}).waitFor()
  await page.goto(origin+'/#travel')
  const first = '.chat-panel:not(.chat-refine)'
  const mood = page.locator(first+' textarea')
  await mood.fill('오늘은 기쁜 날이에요.')
  await page.locator(first+' .friend-opener').tap()
  await radio(page,'yuri').tap()
  await button(page).tap()
  await close()
  assert.equal(await mood.inputValue(),'오늘은 기쁜 날이에요.')
  const bilingual = async (prefix, selector)=>{
    for (const [size,viewport] of [['mobile', mobile],['pc', desktop]]) {
      await page.setViewportSize(viewport)
      await capture(prefix+'-'+size+'-ko',selector)
      await language('English')
      await capture(prefix+'-'+size+'-en',selector)
      await language('한국어')
    }
  }
  await bilingual('chat',first)
  await mood.press('Enter')
  await page.getByRole('button',{name:'아직 미정'}).click()
  const style = page.getByLabel('원하는 여행 스타일',{exact:true})
  await style.fill('전시를 보고 싶어요.')
  await style.press('Enter')
  await page.locator('.chat-course-grid article').first().waitFor({timeout:180000})
  const editor = page.locator('.chat-refine textarea')
  await editor.fill('카페에도 가고 싶어요.')
  const state = ()=>page.evaluate(()=>[scrollY,document.querySelector('.chat-history').textContent,
    ...[...document.querySelectorAll('article[data-option]')].map(el=>[el.dataset.option,el.textContent])])
  // 지연 로딩 중에는 공통 그림 문구가 실사진 출처로 바뀐다. 각 사진을 먼저 열고
  // 로딩이 끝난 두 시점의 전체 카드 문구·ID·스크롤을 같은 기준으로 대조한다.
  for (const picture of await page.locator('.chat-course .place-view').all()) {
    await picture.scrollIntoViewIfNeeded()
    await picture.locator('xpath=self::*[@data-stage!="loading"]').waitFor()
  }
  await page.locator('.chat-refine').scrollIntoViewIfNeeded()
  const before = await state()
  await page.locator('.chat-refine .friend-opener').click()
  await pick(page,'min')
  await button(page).click()
  await close()
  assert.equal(await editor.inputValue(),'카페에도 가고 싶어요.')
  assert.deepEqual(await state(),before)
  assert.equal(await page.locator('.chat-avatar[data-friend="min"]').count(),2)
  assert.equal(metrics.requests,1)
  await bilingual('refine','.chat-refine')
  // 224는 조회 시작을 헤더로 먼저 보낸다. 본문이 끝난 뒤에 입력창 복귀를 확인한다.
  const [response]=await Promise.all([
    page.waitForResponse(res=>res.url().endsWith('/travel/recommend') && res.ok(),{timeout:180000}),
    editor.press('Enter'),
  ])
  assert.equal(await response.finished(),null)
  await editor.waitFor()
  assert.equal(metrics.requests,2)
  assert.deepEqual(unexpected,[])
  if (!approved.size) assert.equal(metrics.images,0)
  else for (const file of approved) {
    // 실제 연결 후에는 빌드 결과에 파일이 존재하고 브라우저에서 열려야 한다.
    assert.ok(await page.evaluate(async src=>{
      const image = new Image()
      image.src=src
      return image.decode().then(()=>image.naturalWidth>0).catch(()=>false)
    },file+'?v='+metrics.versions[file]),file)
  }
  page.off('request',track)
  await page.goto(origin+'/#me')
  await current(page,'min').waitFor()
  await page.route(api,route=>route.fulfill({status:503,json:{}}),{times:1})
  await page.reload()
  await page.locator('.friend-setting [role="alert"]').waitFor()
  await opener(page).click()
  await current(page,'min').waitFor()
  await show(page,'default')
  await tryAssets(page,project,origin,metrics)
  const {verifyLineup} = await import('./217_friend_lineup.mjs')
  await verifyLineup(page,{project,run,desktop,mobile,origin})
  await page.goto(origin+'/#home')
  await page.setViewportSize(mobile)
  await writeFile(path.join(run,'friends.json'),JSON.stringify(metrics,null,2),{flag:'wx'})
  return '여행 친구 4명·초기화 복원, 두 탭·두 계정·저장 재시도, 입력·추천 보존, 한영 키보드·터치, 모의 이미지와 다섯 번째 선택지'
}
