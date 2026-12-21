// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 조건 분기.
// [PnJ 적용] 합성 좌표와 이동 근거 → 실제 248의 브라우저상 중심·거리·순서·오류 경계. 219처럼 검증 화면은 메모리에서만 연다.
import assert from 'node:assert/strict'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const root = fileURLToPath(new URL('../', import.meta.url))
const folder = path.resolve(root, '../.verification', process.env.PNJ_CHECK_APP === 'travel-chat-unified' ? 'travel-chat-unified' : process.env.PNJ_CHECK_APP === 'cozy-companion' ? 'cozy-companion' : process.env.PNJ_CHECK_APP === 'cozy-chat' ? 'cozy-chat' : process.env.PNJ_CHECK_APP === 'cozy-v2' ? 'cozy-v2' : process.env.PNJ_CHECK_APP === 'compare-nav' ? 'cozy-nav'
  : process.env.PNJ_CHECK_APP === 'cozy' ? 'cozy-v1' : 'phase12-12')
await mkdir(folder, { recursive: true })
const run = await mkdtemp(path.join(folder, 'route-cases-'))
console.log(run)
const server = await createServer({
  // 014가 사용하는 개발 서버와 의존성 캐시를 나눈다. 첫 실행 중 504로 모듈이 교체되지 않게 한다.
  // 299가 내부 증빙 경로의 웹 접근을 막는다. 브라우저가 읽는 최적화 모듈은 의존성 폴더에 둔다.
  cacheDir: path.join(root,'node_modules','.vite-pnj-route'),
  optimizeDeps: { include: ['react','react/jsx-dev-runtime','react/jsx-runtime','react-dom','react-dom/client'] },
  root, logLevel: 'error', envFile: false,
  server: { host:'127.0.0.1', port:5173, strictPort:false, hmr:false },
  plugins: [{ name:'route-check', enforce:'pre', configureServer(dev) {
    // 브라우저의 실제 출처가 로컬 개발 서버여야 스타일시트 개발 소켓도 이 서버에만 연결된다.
    dev.middlewares.use('/route-check',(_req,res)=>{
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'})
      res.end('<meta charset=utf-8><div id="root"></div><script type="module" src="/src/005_main.jsx?routecheck"></script>')
    })
  }, load(id) {
    if (!id.endsWith('/src/005_main.jsx?routecheck')) return
    return `
      import { createRoot } from 'react-dom/client'
      import { flushSync } from 'react-dom'
      import { CourseMap } from './248_CourseMap.jsx'
      import './012_styles.css'
      import './184_trip.css'
      import './251_cozy.css'
      import './252_cozy_forms.css'
      import './255_shortcuts.css'
      import './257_compare.css'
      const host = createRoot(document.querySelector('#root'))
      window.draw = ({day, en, key}) => {
        const course = { days:[day], stop_ids:day.stops.map(s=>s.place.id) }
        flushSync(()=>host.render(<main style={{maxWidth:900, margin:'auto', padding:16}}>
          <small>{en?'Synthetic test data':'합성 좌표 시험'}</small>
          <CourseMap key={key} day={day} course={course} style="J" en={en}/>
        </main>))
        return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))
      }
      window.restore = async style => {
        const {TripGuide} = await import('./070_Courses.jsx')
        const {FriendProvider} = await import('./212_TravelFriend.jsx')
        host.render(<FriendProvider key={style} lang="ko" owner="synthetic">
          <TripGuide id="synthetic" lang="ko"/>
        </FriendProvider>)
      }`
  }}],
})

// 경로 자료와 별개로 시험용 평면에서 동쪽·북쪽 미터를 경위도로 돌린다.
function point(id, east, north, category) {
  const unit = 180 / (Math.PI * 6371000)
  const place = {
    id, category, lat:37.55+north*unit, lon:126.95+east*unit/Math.cos(37.55*Math.PI/180),
    name_ko:id+' 시험 '+category, name_en:'Test place '+id, operator_url:'https://example.invalid/places/'+id,
  }
  return {place}
}
const A = point('A',0,0,'호텔'), B = point('B',0,100,'식당')
const C = point('C',300,100,'공원'), D = point('D',300,300,'박물관')
const stops = [A,B,C,D]
const missing = ({place}) => ({place:{...place,lat:null,lon:null}})
const route = (from_id,to_id,distance_m) => ({
  from_id, to_id, mode:'walk', status:'route_estimate', travel_min:8, distance_m,
  basis:'시험 경로 자료', source_url:'https://example.invalid/leg/'+from_id+to_id,
})
const report = { data:'synthetic', cases:[], layout:[], blocked:[], errors:[] }
let browser
try {
  await server.listen()
  const origin = 'http://127.0.0.1:'+server.httpServer.address().port
  browser = await chromium.launch(process.env.PNJ_BROWSER_PATH ? {executablePath:process.env.PNJ_BROWSER_PATH} : {channel:'chrome'})
  const page = await browser.newPage({reducedMotion:'reduce'})
  page.setDefaultTimeout(6000)
  page.on('pageerror',error=>report.errors.push(error.message))
  page.on('console',msg=>{ if (msg.type()==='error') report.errors.push(msg.text().replace(/token=[^'\s]+/g,'token=…')) })

  // 외부 지도나 회원 API 호출이 생기면 네트워크로 나가지 않고 검사를 실패시킨다.
  let network
  await page.route('**/*', async request=>{
    const url = new URL(request.request().url())
    if (url.origin===origin && !url.pathname.startsWith('/api/')) return request.continue()
    report.blocked.push(network)
    if (network==='denied') return request.fulfill({status:403})
    if (network==='empty-tile') return request.fulfill({status:204})
    if (network==='delayed') await new Promise(resolve=>setTimeout(resolve,500))
    return request.abort()
  })
  async function fresh(mode) {
    network=mode
    await page.goto(origin+'/route-check')
    await page.waitForFunction(()=>window.draw!==undefined)
  }
  const draw = (key, visits, legs=[], en=false, extra={}) => page.evaluate(data=>window.draw(data),
    {key,en,day:{date:'2027-01-01',day_index:1,stops:visits,legs,...extra}})
  async function showDistances(){
    const el=page.locator('.segment-details')
    if(!await el.evaluate(d=>d.open))await el.locator('summary').click()
  }
  const shot = name=>page.screenshot({path:path.join(run,name+'.png'),fullPage:true,animations:'disabled'})
  const map = page.locator('details.mode-map')
  const pairs = selector=>page.locator(selector).evaluateAll(nodes=>nodes.map(n=>n.dataset.from+n.dataset.to))
  const ids = selector=>page.locator(selector).evaluateAll(nodes=>nodes.map(n=>n.dataset.id))
  const segment = pair => page.locator('.route-segments li[data-from="'+pair[0]+'"][data-to="'+pair[1]+'"]')
  const visits = '.route-stop-list li[data-id]'
  const pins = 'svg.route-scene .route-pin'

  for (const mode of ['no-key','delayed','denied','empty-tile']) {
    await fresh(mode)
    await draw(mode,stops)
    assert.deepEqual(await ids(pins),['A','B','C','D'])
    assert.deepEqual(await pairs('.route-leg'),['AB','BC','CD'])
    assert.deepEqual(report.blocked,[])
    report.cases.push('R07-'+mode)
  }

  // 화면을 교체한 뒤 이전 애니메이션이 남거나, 접힘·크기 변경으로 다시 출발하면 안 된다.
  await page.emulateMedia({reducedMotion:'no-preference'})
  const state = name=>page.waitForFunction(n=>document.querySelector('.mode-map').dataset.state===n,name)
  await draw('motion',stops)
  await state('playing')
  await map.locator('summary').first().click()
  await state('done')
  await map.locator('summary').first().click()
  await page.setViewportSize({width:390,height:844})
  await state('done')
  await page.locator('.route-replay').click()
  await state('playing')
  await draw('motion',[C,D])
  await state('playing')
  assert.deepEqual(await pairs('.route-leg'),['CD'])
  assert.equal(await page.locator('.route-traveler').count(),1)
  await page.emulateMedia({reducedMotion:'reduce'})
  await state('done')
  assert.equal(await page.locator('.route-traveler[visibility=visible]').count(),0)
  assert.deepEqual(await ids(pins),['C','D'])
  assert.equal(await page.locator('.route-leg').evaluate(p=>p.style.strokeDasharray),'')
  report.cases.push('R10-replace-during-motion','R11-stop-resize-reduce')

  // 정적 비교에서는 가려지는 재생 버튼도 가장 좁은 화면에서 따로 확인한다.
  await page.setViewportSize({width:320,height:720})
  await page.emulateMedia({reducedMotion:'no-preference'})
  for (const en of [false,true]) {
    await draw('controls-'+en,stops,[],en)
    await state('playing')
    await map.locator('.route-stop').click()
    await state('done')
    const button=map.locator('.route-replay')
    await button.waitFor()
    const box=await button.boundingBox()
    const title=await map.locator('summary').first().evaluate(el=>{
      const range=document.createRange()
      range.selectNodeContents(el)
      return range.getBoundingClientRect().right
    })
    const scene=await map.locator('svg.route-scene').boundingBox()
    assert.ok(box.x>title && box.x+box.width<=320 && box.y+box.height<=scene.y)
    await shot(en?'control-en':'control-ko')
  }
  report.cases.push('R12-small-buttons')
  await page.emulateMedia({reducedMotion:'reduce'})

  // 라벨을 포함한 경계 사각형이 아니라 SVG의 실제 핀 원점을 CSS 픽셀로 읽는다.
  for (const [width,height] of [[1366,768],[1920,1080],[390,844],[320,720]]) {
    await page.setViewportSize({width,height})
    for (const en of [false,true]) {
      const id = (en?'en-':'ko-')+width
      const names = stops.map(({place})=>({place:{...place,
        name_ko:place.name_ko+' 아주긴장소이름과분점이름까지온전히읽을수있는지확인하기',
        name_en:place.name_en+' InternationalCulturalHeritageCentreWithAnExtraordinarilyLongName'}}))
      await draw(id,names,[],en)
      assert.ok(await map.evaluate(m=>m.open))
      const summary = map.locator('summary').first()
      await summary.focus()
      await page.keyboard.press('Enter')
      assert.ok(!await map.evaluate(m=>m.open))
      await draw(id,names,[],en)
      assert.ok(!await map.evaluate(m=>m.open))
      await page.keyboard.press('Space')
      await page.waitForFunction(()=>document.querySelector('details.mode-map').open)
      const centres = await page.locator(pins).evaluateAll(nodes=>nodes.map(n=>{
        const {x,y} = new DOMPoint(0,0).matrixTransform(n.getScreenCTM())
        return {x,y,number:n.dataset.number}
      }))
      assert.deepEqual(centres.map(p=>p.number),['1','2','3','4'])
      const [a,b,c,d] = centres
      assert.ok(a.y>b.y && b.x<c.x && c.y>d.y)
      assert.ok(Math.abs(a.x-b.x)<1 && Math.abs(c.y-b.y)<1 && Math.abs(c.x-d.x)<1)
      const distances = [a.y-b.y,c.x-b.x,c.y-d.y]
      assert.ok(Math.abs(distances[1]-3*distances[0])<1 && Math.abs(distances[2]-2*distances[0])<1)
      assert.deepEqual(await pairs('.route-arrow'),['AB','BC','CD'])
      assert.deepEqual(await ids(visits),['A','B','C','D'])
      for (const {place} of names) {
        const link = page.locator(visits+'[data-id="'+place.id+'"] a').first()
        assert.equal(await link.getAttribute('href'),place.operator_url)
        assert.ok((await link.innerText()).includes(en?place.name_en:place.name_ko))
      }
      // 좁은 화면에서 일부 지명을 목록으로 내려도 지도 안에 남은 글자와 화살표는 서로 구분돼야 한다.
      const collisions = await page.locator('svg.route-scene').evaluate(svg=>{
        const area = svg.getBoundingClientRect()
        const boxes = [...svg.querySelectorAll('text, .route-arrow')].map(node=>({
          text:node.textContent || 'arrow', rect:node.getBoundingClientRect(),
        })).filter(({rect})=>rect.width>0 && rect.height>0)
        return boxes.flatMap(({text,rect:r},i)=>{
          const hits = boxes.slice(i+1).filter(({rect:s})=>
            Math.min(r.right,s.right)-Math.max(r.left,s.left)>1 && Math.min(r.bottom,s.bottom)-Math.max(r.top,s.top)>1)
          if (r.left<area.left-1 || r.top<area.top-1 || r.right>area.right+1 || r.bottom>area.bottom+1)
            hits.push({text:'clipped'})
          return hits.map(b=>[text,b.text])
        })
      })
      const overflow = await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
      assert.equal(overflow,0)
      report.layout.push({id,distances,overflow,collisions})
      await shot(id)
      assert.deepEqual(collisions,[])
      await page.locator(pins+'[data-id="C"]').press('Enter')
      assert.deepEqual(await ids(visits+'.is-active'),['C'])
      assert.deepEqual(await pairs('.route-segments .is-active'),['BC'])
      assert.equal(await page.locator('.route-stop, .route-replay').count(),0)
    }
  }
  report.cases.push('R05-centres','R12-layout-and-keyboard')

  await page.setViewportSize({width:1366,height:768})
  await draw('supplied',stops,[{...route('B','C',470),straight_m:300}])
  await showDistances()
  const supplied = await segment('BC').innerText()
  assert.match(supplied,/경로/)
  assert.match(supplied,/470\s*m/)
  assert.equal(await segment('BC').locator('a').getAttribute('href'),route('B','C',470).source_url)
  assert.match(await map.innerText(),/직선 합계 약 600m/)
  assert.doesNotMatch(await map.innerText(),/770\s*m/)
  await shot('supplied')
  await draw('straight',stops,[route('C','B',470)])
  await showDistances()
  const straight = await segment('BC').innerText()
  assert.deepEqual(await pairs('.route-leg'),['AB','BC','CD'])
  assert.match(straight,/직선/)
  assert.match(straight,/300\s*m/)
  assert.doesNotMatch(straight,/470\s*m/)
  await draw('walk',stops,[{from_id:'B',to_id:'C',mode:'walk',status:'planning_estimate',
    travel_min:7,straight_m:300,distance_m:null,basis:'보행 편성 추정'}])
  await showDistances()
  const walk = await segment('BC').innerText()
  assert.match(walk,/추정/)
  assert.doesNotMatch(walk,/405\s*m/)
  report.distances={supplied,straight,walk}
  report.cases.push('R06-distance-evidence')

  await draw('partial',[A,missing(B),C,D])
  assert.deepEqual(await ids(visits),['A','B','C','D'])
  assert.deepEqual(await ids(pins),['A','C','D'])
  assert.deepEqual(await pairs('.route-leg'),['CD'])
  assert.deepEqual(await pairs('.route-arrow'),['CD'])
  assert.match(await page.locator(visits+'[data-id="B"]').innerText(),/미확인|위치|좌표/)
  await shot('missing-middle')
  await draw('bars',stops.slice(0,3).map(missing),[route('A','B',120),route('B','C',360)])
  assert.deepEqual(await ids(pins),[])
  const rects = await page.locator('.route-bar').evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().toJSON()))
  const bars = rects.map(r=>r.width)
  assert.ok(bars.length===2 && bars[0]>0 && Math.abs(bars[1]-3*bars[0])<1)
  assert.match(await map.innerText(),/방향/)
  report.bars=bars
  await shot('distances-only')
  assert.ok(Math.abs(rects[0].left-rects[1].left)<1)
  await draw('unknown',stops.map(missing))
  assert.deepEqual(await ids(visits),['A','B','C','D'])
  await showDistances()
  assert.match(await segment('AB').innerText(),/미확인|알 수 없/)
  // 일정에 미정 활동이 남으면 확정한 두 장소가 배열에서 이웃해도 연속 방문으로 잇지 않는다.
  await draw('unassigned',[A,C],[],false,{route_steps:[{place_id:'A'},{place_id:null},{place_id:'C'}]})
  assert.deepEqual(await pairs('.route-leg'),[])
  assert.deepEqual(await page.locator(pins).evaluateAll(nodes=>nodes.map(n=>n.dataset.number)),['1','3'])
  // 구형 응답에 직통 거리까지 남아 있어도 미정 단계 양쪽을 잇지 않는다.
  await draw('missing-slot',[A,C],[route('A','C',870)],false,{slots:[
    {status:'visit',id:'A'},{status:'missing'},{status:'visit',id:'C'}]})
  assert.deepEqual(await pairs('.route-leg'),[])
  assert.ok(!(await map.innerText()).includes('870'))
  report.cases.push('R08-partial-slot')
  report.cases.push('R08-gap','R08-bars','R08-unknown','R08-unassigned')

  for (const [key,rows] of [['empty',[]],['single',[A]],['same',[A,point('B',0,0,'카페')]],['close',[A,point('B',.05,0,'카페'),C]]]) {
    await draw(key,rows)
    assert.deepEqual(await ids(visits),rows.map(s=>s.place.id))
    assert.doesNotMatch(await page.locator('main').innerText(),/NaN|Infinity|(?:^|\s)0\s*m\b/)
    if (rows.length<2) assert.deepEqual(await pairs('.route-leg'),[])
    if (rows.length>1) {
      assert.deepEqual(await page.locator(pins+' > g:not(.route-label) text').allTextContents(),rows.map((_,i)=>String(i+1)))
      await shot(key)
    }
    report.cases.push('R09-'+key)
  }
  await draw('return',stops,[{...route('D','A',675),return:true}])
  assert.deepEqual(await ids(visits),['A','B','C','D'])
  assert.deepEqual(await pairs('.route-return'),['DA'])
  assert.deepEqual(await pairs('.route-leg'),['AB','BC','CD'])
  assert.match(await map.innerText(),/직선 합계 약 600m \(숙소 복귀 제외\)/)
  await showDistances()
  assert.match(await map.innerText(),/숙소 복귀/)
  await shot('hotel-return')
  report.cases.push('R09-return')

  // 245 이전 계획에는 slots, mode_summary가 없다. 저장소에 쓰지 않고 070의 실제 조회 화면에 합성 JSON만 전달한다.
  const oldDay = {day_index:1, date:'2027-01-01', legs:[], checks:[], buffer_minutes:10,
    stops:stops.map(s=>({...s, role:'activity', stay:{}, checks:[]}))}
  const course = {days:[oldDay], concept:'구형 저장 계획 · 합성 자료', stop_ids:stops.map(s=>s.place.id),
    cost:{unknown_count:4}, checks:[], reasons:[]}
  const progress = {status:'planned', visits:Object.fromEntries(course.stop_ids.map(id=>[id,'pending']))}
  let savedStyle
  await page.route(origin+'/api/me/avatar',r=>r.fulfill({json:{avatar_id:null}}))
  await page.route(origin+'/api/plans/synthetic',r=>r.fulfill({json:{course,progress,style:savedStyle}}))
  for (savedStyle of ['P','P&J','J']) {
    await page.evaluate(style=>window.restore(style),savedStyle)
    await page.locator('[data-guide="'+savedStyle+'"]').waitFor()
    assert.ok(await map.evaluate(el=>el.open))
    assert.deepEqual(await ids(pins),course.stop_ids)
    assert.deepEqual(await pairs('.route-leg'),['AB','BC','CD'])
    await shot('legacy-'+savedStyle)
    report.cases.push('R13-legacy-'+savedStyle)
  }
  assert.deepEqual(report.blocked,[])
  assert.deepEqual(report.errors,[])
  console.log(JSON.stringify(report))
} finally {
  await writeFile(path.join(run,'results.json'),JSON.stringify(report,null,2))
  await browser?.close()
  await server.close()
}
