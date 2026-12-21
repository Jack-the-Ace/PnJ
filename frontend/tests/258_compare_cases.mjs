// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 상태 분기.
// [PnJ 적용] 합성 코스 → 실제 256의 일차 정렬·장소 펼침·선택 경계. 249와 같이 메모리에만 검사 화면을 둔다.
import assert from 'node:assert/strict'
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const root = fileURLToPath(new URL('../', import.meta.url))
const folder = path.resolve(root,'../.verification/'+(process.env.PNJ_CHECK_APP==='cozy-companion'?'cozy-companion':process.env.PNJ_CHECK_APP==='cozy-chat'?'cozy-chat':process.env.PNJ_CHECK_APP==='cozy-v2'?'cozy-v2':'cozy-nav'))
await mkdir(folder,{recursive:true})
const run = await mkdtemp(path.join(folder,'compare-cases-'))
console.log(run)
const server = await createServer({
  root, logLevel:'error', envFile:false, // 공개 가능한 의존성 캐시와 내부 화면 증빙의 저장 위치를 분리한다.
  cacheDir:path.join(root,'node_modules','.vite-pnj-compare'),
  optimizeDeps:{include:['react','react/jsx-dev-runtime','react/jsx-runtime','react-dom','react-dom/client']},
  server:{host:'127.0.0.1',port:5173,strictPort:false,hmr:false},
  plugins:[{name:'compare-check',enforce:'pre',configureServer(dev) {
    dev.middlewares.use('/compare-check',(_req,res)=>{
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'})
      res.end('<meta charset=utf-8><div id="root"></div><script type="module" src="/src/005_main.jsx?comparecheck"></script>')
    })
  },load(id) {
    if (!id.endsWith('/src/005_main.jsx?comparecheck')) return
    return `
      import {createRoot} from 'react-dom/client'
      import {flushSync} from 'react-dom'
      import {TripShortcuts} from './254_TripShortcuts.jsx'
      import {CourseGrid} from './256_CourseCompare.jsx'
      import {PlaceLanguage} from './183_PlaceView.jsx'
      import './012_styles.css'
      import './184_trip.css'
      import './251_cozy.css'
      import './252_cozy_forms.css'
      import './255_shortcuts.css'
      import './257_compare.css'
      const host=createRoot(document.querySelector('#root'))
      window.chosen=[]
      window.draw=({courses,lang,key,busy})=>{
        document.documentElement.lang=lang
        flushSync(()=>host.render(<div className="site"><div className="wrap body-wrap">
          <PlaceLanguage lang={lang}>
            <main className="main-pad travel-chat" data-stage="result">
              {key==='shortcuts' && <TripShortcuts days={courses[0].days.map(d=>d.day_index)}
                onEdit={item=>window.chosen.push(item)} en={lang==='en'}/>}
              <b>{lang==='ko'?'합성 자료 · 코스 비교 검사':'Synthetic courses'}</b>
              <section className="chat-results"><CourseGrid key={key} courses={courses}
                lang={lang} busy={busy} choose={(id,style)=>window.chosen.push([id,style])}/></section>
            </main>
          </PlaceLanguage>
        </div></div>))
        window.scrollTo(0,0)
        return new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))
      }`
  }}],
})

// 일차·코스마다 방문 수를 달리한다. 같은 장소가 여러 날에 등장해도 클릭한 날의 시각만 보여야 한다.
function testCourse(rank, length) {
  const days = Array.from({length},(_,i)=>{
    const day_index=i+1, count=(rank+i)%3+1
    const stops=Array.from({length:count},(_,j)=>{
      const id=j===0?'repeat':'check-'+rank+'-'+i+'-'+j
      const place={id,district:'시험구',category:'카페',activities:['카페'],
        name_ko:j===0?'동일한 시험 카페':id+' 아주긴장소이름과주의할지점정보를빠짐없이읽을수있는지확인하는시험용장소',
        name_en:j===0?'Shared test café':id+' VeryLongNameWithoutSpacesForNarrowScreenChecksOnMobileAndDesktop',
        description:'비교용 방문 안내예요.',operator_url:'https://example.invalid/'+id}
      return {place,role:j===0?'anchor':'activity',stay:{min_minutes:40,max_minutes:50},
        checks:[],map_url:'https://example.invalid/map/'+id}
    })
    // 한 코스 안에서 같은 장소를 다시 방문한 경우도 별도의 시각과 열림 상태를 가진다.
    if(length===3 && i===1 && rank===1)stops[2]=stops[0]
    const day={day_index,date:'2027-01-0'+day_index,stops,legs:[],checks:[],
      slots:stops.map(({place},j)=>({id:place.id,status:'visit',minutes:45,label:'합성 방문',
        from:(10+i+j)+':00',to:(10+i+j)+':45',hours_checked:false}))}
    if (length===7 && i===1) return {...day,allocation:'requested',free_day:true,stops:[],slots:[]}
    if (length===7 && i===2) return {...day,stops:[],slots:[{status:'missing',label:'시험 방문',reason:'후보 부족'}]}
    if (length===3 && i===1) return {...day,lodging_request:{kind:'호텔',status:'unverified'}}
    return day
  })
  const evidence={status:'check',priority:true,label:'둘째 밤 숙소',label_en:'Second night',
    detail:'둘째 밤 숙박은 미확정이에요.',detail_en:'The second night is unconfirmed.',day:2}
  return {rank,option_id:'case-'+rank,days,stop_ids:days.flatMap(day=>day.stops.map(s=>s.place.id)),
    mode_summary:{status:'estimated'},concept:'시험 코스 '+rank,personalization:{score:0.8731},
    reasons:['날짜별로 조건을 비교해요.'],checks:[],request_evidence:length>=3?[evidence]:[]}
}

const report={data:'synthetic',cases:[],layouts:[],blocked:[],errors:[]}
let browser
try {
  await server.listen()
  const origin='http://127.0.0.1:'+server.httpServer.address().port
  browser=await chromium.launch(process.env.PNJ_BROWSER_PATH?{executablePath:process.env.PNJ_BROWSER_PATH}:{channel:'chrome'})
  const page=await browser.newPage({hasTouch:true,reducedMotion:'reduce'})
  page.setDefaultTimeout(6000)
  page.on('pageerror',e=>report.errors.push(e.message))
  page.on('console',msg=>{if(msg.type()==='error')report.errors.push(msg.text())})
  await page.route('**/*',route=>{
    const url=new URL(route.request().url())
    if(url.origin===origin && !url.pathname.startsWith('/api/'))return route.continue()
    report.blocked.push(url.pathname)
    return route.abort()
  })
  await page.goto(origin+'/compare-check')
  await page.waitForFunction(()=>typeof window.draw==='function',null,{timeout:18000})
  const draw=(key,lengths,lang='ko',busy='')=>page.evaluate(data=>window.draw(data),
    {key,lang,busy,courses:lengths.map((length,i)=>testCourse(i+1,length))})
  const shot=name=>page.screenshot({path:path.join(run,name+'.png'),fullPage:true,animations:'disabled'})
  const cards=page.locator('.chat-course-grid > article[data-option]')
  const tabs=page.locator('.compare-tabs [role=tab]:visible')
  const day=(card,n)=>card.locator('[data-jump="day-'+n+'"]')
  const row=(card,n,i=0)=>day(card,n).locator('button.compare-stop').nth(i)
  const chosen=()=>page.evaluate(()=>window.chosen)
  async function measure(id,columns) {
    const layout=await cards.evaluateAll(nodes=>{
      const visible=nodes.filter(node=>node.getClientRects().length>0)
      const starts={},clipped=[]
      for(const card of visible) {
        for(const el of card.querySelectorAll('[data-jump^="day-"]')) {
          const row=starts[el.dataset.jump] ??= []
          row.push(Math.round(el.getBoundingClientRect().top+scrollY))
        }
        for(const el of card.querySelectorAll('.stop-name,button.compare-stop,button.compare-choose')) {
          const box=el.getBoundingClientRect()
          if(box.right>innerWidth+1 || box.left< -1 || (el.clientWidth && el.scrollWidth>el.clientWidth+1) ||
            (el.clientHeight && el.scrollHeight>el.clientHeight+1))clipped.push(el.textContent)
        }
      }
      return {starts,clipped,columns:visible.length,overflow:document.documentElement.scrollWidth-innerWidth}
    })
    report.layouts.push({id,...layout})
    assert.equal(layout.columns,columns,id)
    assert.equal(layout.overflow,0,id)
    assert.deepEqual(layout.clipped,[],id)
    assert.ok(Object.keys(layout.starts).length,id)
    for(const row of Object.values(layout.starts))assert.ok(Math.max(...row)-Math.min(...row)<=1,id)
    assert.equal(await page.locator('button a,button button,a button').count(),0,id)
  }
  for(const [width,height] of [[1366,768],[1920,1080],[390,844],[320,720]]) {
    await page.setViewportSize({width,height})
    for(const lang of ['ko','en']) {
      for(const lengths of [[1],[3,3],[7,7,7],[3,2,1]]) {
        const id=[lang,width,...lengths].join('-')
        await draw(id,lengths,lang)
        const mobile=width<900
        assert.equal(await cards.count(),lengths.length)
        assert.equal(await page.locator('.compare-open:visible').count(),0)
        assert.equal(await page.locator('.place-view:visible').count(),0)
        assert.equal(await tabs.count(),mobile && lengths.length>1 ? lengths.length : 0,id)
        await measure(id,mobile?1:lengths.length)
        for(const [i,length] of lengths.entries()) {
          if(mobile && i)await tabs.nth(i).tap()
          const card=cards.nth(i)
          const names=testCourse(i+1,length).days.flatMap(d=>d.stops.map(s=>s.place['name_'+lang]))
          assert.deepEqual(await card.locator('button.compare-stop .stop-name:visible').allTextContents(),names,id)
          assert.ok(await card.locator('button.compare-choose').isVisible())
          if(length===3)assert.match(await day(card,2).innerText(),lang==='ko'?/숙소 미정/:/stay unconfirmed/i)
          if(length===7) {
            assert.match(await day(card,2).innerText(),lang==='ko'?/자유/:/free/i)
            assert.match(await day(card,3).innerText(),lang==='ko'?/미정|미편성|확인|부족/:/unconfirmed|open|pending|unknown|unscheduled|not scheduled/i)
            assert.equal(await day(card,3).locator('button.compare-stop').count(),0)
          }
        }
        if(lengths[0]===7)await shot(id)
        report.cases.push(id)
      }
    }
  }
  assert.deepEqual(await chosen(),[])
  await page.setViewportSize({width:1366,height:768})
  // 같은 시각의 단순 반복은 합치되 운영 조건이 다른 시각까지 없애지 않는다.
  const sample=testCourse(1,1)
  for(const [index,stop] of sample.days[0].stops.entries()) {
    stop.place.description='입실 15:00 · 퇴실 11:00'
    stop.place.hours='체크인 15:00 · 체크아웃 11:00'+(index?' (휴일 제외)':'')
  }
  await page.evaluate(course=>window.draw({courses:[course],lang:'ko',key:'hours'}),sample)
  await row(cards.first(),1).click()
  assert.equal(((await cards.first().innerText()).match(/15:00/g)||[]).length,1)
  await row(cards.first(),1,1).click()
  assert.match(await cards.first().innerText(),/휴일 제외/)
  report.cases.push('same-hours-once','additional-restrictions-preserved')
  await draw('overlap',[3,3,3])
  const [a,b]=[cards.first(),cards.nth(1)]
  await row(a,1).press('Enter')
  await row(b,1).press('Space')
  for(const card of [a,b]) {
    assert.equal(await row(card,1).getAttribute('aria-expanded'),'true')
    const opened=day(card,1).locator('.compare-open')
    assert.match(await opened.innerText(),/10:00/)
    await opened.locator('.place-view[data-id="repeat"]:not([data-stage="loading"])').waitFor()
    assert.match(await opened.innerText(),/실제 사진이 아니에요/)
    assert.ok(await opened.locator('a[href="https://example.invalid/map/repeat"]').isVisible())
  }
  await measure('parallel-expanded',3)
  await shot('parallel-expanded')
  await row(a,2).click()
  assert.equal(await row(a,1).getAttribute('aria-expanded'),'false')
  assert.equal(await row(b,1).getAttribute('aria-expanded'),'true')
  assert.match(await day(a,2).locator('.compare-open').innerText(),/11:00/)
  await row(a,2,2).click()
  assert.equal(await row(a,2).getAttribute('aria-expanded'),'false')
  assert.match(await day(a,2).locator('.compare-open').innerText(),/13:00/)
  await row(a,2,2).click()
  assert.equal(await a.locator('.compare-open:visible').count(),0)
  await row(b,1).click()
  report.cases.push('repeated-place-by-day-and-course','same-day-revisit','aligned-while-expanded','keyboard-and-place-credit')

  const reason=a.locator('.compare-info button').filter({hasText:'이유'}).first()
  const hint=a.locator('[role=tooltip]:visible')
  await reason.hover()
  await hint.waitFor()
  await page.mouse.move(0,0)
  await hint.waitFor({state:'hidden'})
  await reason.focus()
  await hint.waitFor()
  await reason.press('Space')
  assert.equal(await reason.getAttribute('aria-expanded'),'true')
  assert.match(await a.innerText(),/87\.31%/)
  await page.keyboard.press('Escape')
  assert.equal(await reason.getAttribute('aria-expanded'),'false')
  await reason.press('Enter')
  await reason.click()
  assert.equal(await reason.getAttribute('aria-expanded'),'false')
  report.cases.push('info-hover-focus','info-keyboard-escape')
  await page.setViewportSize({width:320,height:720})
  await draw('switch',[7,7,7])
  await row(a,5).evaluate(el=>el.scrollIntoView({block:'start',behavior:'instant'}))
  await tabs.nth(1).tap()
  const target=await day(b,5).boundingBox()
  assert.ok(target.y<720 && target.y+target.height>0,'다른 코스의 같은 일차를 유지')
  await row(b,5).tap()
  await tabs.nth(2).tap()
  await tabs.first().tap()
  await tabs.nth(1).tap()
  assert.equal(await row(b,5).getAttribute('aria-expanded'),'true')
  assert.equal(await tabs.nth(1).getAttribute('aria-selected'),'true')
  await measure('touch',1)
  report.cases.push('mobile-switch-same-day','mobile-open-persists')
  // 7일차까지 메뉴가 길어져도 본문을 가리지 않고 위·아래 끝까지 갈 수 있는지 확인한다.
  const mixed=[1,2,3].map(rank=>testCourse(rank,3))
  for (const [i,count] of [2,1,4].entries()){
    const first=mixed[i].days[0]
    const source=testCourse(1,3).days[1]
    first.stops=Array.from({length:count},(_,j)=>source.stops[j%3])
    first.slots=first.stops.map((stop,j)=>({...source.slots[0],id:stop.place.id,from:(10+j)+':00',to:(10+j)+':45'}))
    mixed[i].stop_ids=mixed[i].days.flatMap(d=>d.stops.map(s=>s.place.id))
  }
  await page.setViewportSize({width:1366,height:768})
  await page.evaluate(courses=>window.draw({key:'mixed',courses,lang:'ko'}),mixed)
  await measure('C06-mixed',3)
  const numbers=await cards.evaluateAll(cs=>cs.map(c=>[...c.querySelector('.visit-order').querySelectorAll('.stop-number')].map(b=>Number(b.textContent))))
  assert.deepEqual(numbers,[[1,2],[1],[1,2,3,4]])
  report.cases.push('mixed-counts-2-1-4')
  await shot('mixed')
  for (const duration of [4,5,6]){
    await draw('duration-'+duration,[duration])
    await measure('duration-'+duration,1)
    assert.equal(await a.locator('.compare-day').count(),duration)
  }
  report.cases.push('four-five-six-days')
  for (const width of [1366,320]) {
    await page.setViewportSize({width,height:440})
    await draw('shortcuts',[7,7,7])
    const nav=page.locator('.trip-shortcuts')
    for (const key of [...Array.from({length:7},(_,i)=>'day-'+(i+1)),'bottom','top']) {
      if(width===320 && key.startsWith('day-'))await nav.locator('[data-menu=days]').tap()
      const button=nav.locator('[data-go="'+key+'"]')
      if(width===320 && !key.startsWith('day-')){
        assert.equal(await button.count(),0)
        await page.evaluate(k=>scrollTo({top:k==='top'?0:document.documentElement.scrollHeight,behavior:'instant'}),key)
      } else if(width===320)await button.tap()
      else {await button.focus();await button.press('Enter')}
      await page.waitForFunction(k=> {
        if (k==='top')return window.scrollY<=1
        if (k==='bottom')return window.scrollY+innerHeight>=document.documentElement.scrollHeight-1
        const title=document.querySelector('article[data-selected="true"] [data-jump="'+k+'"] h4').getBoundingClientRect()
        return document.activeElement.dataset.jump===k && title.y>=(innerWidth<900?54:0) && title.bottom<innerHeight
      },key).catch(async error=>{
        const bounds=key.startsWith('day-')?await day(a,Number(key.slice(4))).locator('h4').boundingBox():null
        console.log(width,key,bounds,await page.evaluate(()=>[scrollY,document.activeElement.dataset.jump]))
        await page.screenshot({path:path.join(run,'shortcuts-failed.png')})
        throw error
      })
      assert.equal(await nav.locator('dialog[open]').count(),0)
      assert.deepEqual(await chosen(),[])
    }
    report.cases.push('short-viewport-seven-days-'+width)
  }
  for(const width of [1280,1279,844,1280]){
    await page.setViewportSize({width,height:390})
    const nav=page.locator('nav.trip-shortcuts')
    await nav.locator(width>=1280?'[data-go=top]':'[data-menu=days]').waitFor()
    assert.equal(await nav.count(),1)
    assert.equal(await nav.locator('button.trip-amend:visible').count(),1)
    assert.equal(await nav.locator('[data-go=bottom]').count(),width>=1280?1:0)
    for(const selector of ['.shortcut-list','.trip-amend svg']){
      assert.equal(await nav.locator(selector).evaluate(n=>getComputedStyle(n).animationName),'none')
    }
    assert.equal(await nav.locator('.nav-motion,strong button').count(),0)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
    await nav.locator('[data-go=courses]').click()
    if(width<1280)await nav.locator('[data-menu=days]').tap()
    await nav.locator('[data-go=day-4]').click()
    await page.waitForFunction(()=>document.activeElement.dataset.jump==='day-4')
  }
  assert.deepEqual(await chosen(),[])
  report.cases.push('boundary-and-landscape-reduced-motion')
  await page.setViewportSize({width:320,height:720})
  // 방문이 없는 연박 확인일과 퇴실일에는 같은 호텔만 반복해 표시하지 않는다.
  for (const lang of ['ko','en']) {
    const stay=testCourse(1,3)
    for (const d of stay.days.slice(1)) {
      d.stops=[]
      d.slots=[]
      delete d.lodging_request
      d.stay={id:'repeat',items:[d.day_index===2?'다음 밤 숙소 · 연박 여부 확인':'퇴실']}
    }
    await page.evaluate(data=>window.draw(data),{key:'nights-'+lang,courses:[stay],lang})
    assert.match(await day(cards.first(),2).innerText(),lang==='ko'?/연박 여부 확인/:/Confirm whether/)
    assert.match(await day(cards.first(),3).innerText(),lang==='ko'?/퇴실/:/Check-out/)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
    report.cases.push('stay-only-'+lang)
  }
  await draw('busy',[1],'ko','refine')
  assert.ok(await a.locator('button.compare-choose').isDisabled())
  assert.deepEqual(await chosen(),[])
  await draw('fresh',[1])
  assert.equal(await a.locator('.compare-open:visible').count(),0)
  await a.locator('button.compare-choose').tap()
  assert.deepEqual(await chosen(),[['case-1','J']])
  report.cases.push('only-choose-calls-parent','no-api-or-external-network')
  assert.deepEqual(report.blocked,[])
  assert.deepEqual(report.errors,[])
  console.log(report.cases.length+' checks passed')
} finally {
  await writeFile(path.join(run,'results.json'),JSON.stringify(report,null,2))
  await browser?.close()
  await server.close()
}
