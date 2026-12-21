// [수업 기반] 01_Python/01_basic.py 56~83행의 목록과 사전, 08/02 조건 분기 94~116행.
// [PnJ 적용] 183을 실제 브라우저에 띄우고 격리한 장소·지연·실패를 입력해 그림, 출처와 크기를 확인한다.
import assert from 'node:assert/strict'
import { readFile, mkdir, mkdtemp, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import { createHash } from 'node:crypto'
import { placeKind, placeNames } from '../src/218_place_kind.js'

const root = fileURLToPath(new URL('../',import.meta.url))
const folder = path.resolve(root, process.env.PNJ_CHECK_APP==='travel-chat-unified'?'../.verification/travel-chat-unified':
  process.env.PNJ_CHECK_APP==='11'?'../.verification/phase12-11/assets':process.env.PNJ_CHECK_APP==='10'?'../.verification/phase12-10/assets':
  process.env.PNJ_SHOWCASE==='1'?'../.verification/phase12-8':'../.verification/phase12-2c')
await mkdir(folder,{recursive:true})
const run = await mkdtemp(path.join(folder,'places-'))
const photo = JSON.parse(await readFile(path.join(root,'src/180_place_photos.json'),'utf8')).photos['kto:1018855']
const bytes = await readFile(path.resolve(root,'../data/cache/phase11-plus',photo.file))
const checks = []
const errors = []
const stages = []
const clubFile = 'PnJ_기본사진_클럽나이트.webp'
const clubDigest = createHash('sha256').update(await readFile(path.join(root,'src/images/장소_기본_이미지',clubFile))).digest('hex')
// 별도 시험 진입점은 개발 서버 메모리에만 둔다. 실제 005의 장애 화면은 아래에서 별도로 확인한다.
const server=await createServer({root,logLevel:'error',server:{host:'127.0.0.1',port:5173,strictPort:false,hmr:false},
  plugins:[{name:'isolated-gallery',enforce:'pre',load(id){
    if (!id.endsWith('/src/005_main.jsx?gallery')) return
    return `
      import {createRoot} from 'react-dom/client'
      import {PlacePhoto, PlaceLanguage} from './183_PlaceView.jsx'
      import './012_styles.css'
      import './184_trip.css'
      const root=createRoot(document.getElementById('root'))
      window.draw=(data,lang)=>root.render(<PlaceLanguage lang={lang}><main style={{
        display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,230px),1fr))',
        gap:15,maxWidth:data.length===1?400:1320,margin:'15px auto',padding:10}}>
        {data.map((place,i)=><PlacePhoto key={i} place={place} priority hasLinks/>)}
      </main></PlaceLanguage>)`
  }}]})
let browser
try {
  await server.listen()
  const origin='http://127.0.0.1:'+server.httpServer.address().port
  browser=await chromium.launch(process.env.PNJ_BROWSER_PATH?{executablePath:process.env.PNJ_BROWSER_PATH}:{channel:'chrome'})
  const page=await browser.newPage({viewport:{width:1366,height:920}})
  page.setDefaultTimeout(8000)
  page.on('pageerror',e=>errors.push(e.message))
  const shot = name=>page.screenshot({path:path.join(run,name+'.png'),fullPage:true,animations:'disabled'})
  await page.route(origin+'/?fixture',route=>route.fulfill({contentType:'text/html',body:'<meta charset=utf-8><div id="root"></div><script type="module" src="/src/005_main.jsx?gallery"></script>'}))
  // 직전 화면의 디코딩된 그림을 재사용하면 새 장애 시험의 HTTP 요청이 생략된다.
  async function fresh() {
    await page.goto(origin+'/?fixture')
    await page.waitForFunction(()=>window.draw!==undefined)
  }
  await fresh()
  const draw = (data,lang='ko')=>page.evaluate(([d,l])=>window.draw(d,l),[data,lang])
  const gallery = Object.keys(placeNames).map(category=>({category,id:category,name_ko:'시험 '+category}))
  for(const [lang,width] of [['ko',1366],['en',390],['ko',320],['en',1920]]){
    await page.setViewportSize({width,height:width===1366?920:width===1920?1080:844})
    await draw(gallery,lang)
    await page.waitForFunction(total=>document.querySelectorAll('figure:not([data-stage="loading"])').length===total,gallery.length)
    const results=await page.locator('figure').evaluateAll(async frames=>Promise.all(frames.map(async f=>{
      const img=f.querySelector('img')
      await img.decode()
      return {category:f.dataset.id,path:decodeURIComponent(img.src),alt:img.alt,caption:f.innerText,
        visible:img.naturalWidth>0 && getComputedStyle(img).objectFit==='contain',credits:f.querySelectorAll('figcaption a').length}
    })))
    for(const item of results){
      const club=item.category==='클럽나이트'
      assert.ok(item.path.includes(club ? clubFile+'?v='+clubDigest.slice(0,16) : 'PnJ_기본사진_'+item.category+'.png?v='))
      const kind=club?'클럽':item.category==='디폴트'?'PnJ':item.category
      assert.equal(item.alt,lang==='en'?placeNames[item.category]+' illustration':kind+' 대표 일러스트')
      assert.ok(item.visible && item.caption.includes(item.alt) && !item.credits)
    }
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
    await shot('gallery-'+width)
    checks.push('gallery-'+width+'-'+lang)
  }
  for(const category of ['음식점','숙박','관광지','쇼핑','미확인','클럽 교류 행사',undefined]) {
    assert.equal(placeKind({category,name_ko:'호텔 펍 테마파크'}),'디폴트')
  }
  assert.equal(placeKind({category:'풀빌라펜션'}),'풀빌라')
  const meal={category:'음식점',activities:['식사']}
  for (const [evidence, expected] of [
    ['식사 ← 관광공사 업종·공개 메뉴 정식 (FD010100)','일반음식점'],
    ['관광공사 식사 분류 FD010100 · 공개 메뉴 정식','일반음식점'],
    ['관광공사 식사 분류 FD010100','디폴트'],
    ['관광공사 식사 분류 FD040100 · 공개 메뉴 정식','디폴트'],
  ]) assert.equal(placeKind({...meal,activity_basis:evidence}),expected)
  assert.equal(placeKind({category:'카페',kind:'event'}),'디폴트')
  checks.push('broad-and-ambiguous')
  await page.setViewportSize({width:390,height:844})
  const frame=page.locator('figure').first()
  async function waitFor(id,stage){
    await page.waitForFunction(([id,stage])=>{
      const f=document.querySelector('figure')
      return f?.dataset.id===id && f.dataset.stage===stage
    },[id,stage])
    await frame.locator('img').evaluateAll(imgs=>Promise.all(imgs.filter(el=>el.getAttribute('aria-hidden')!=='true').map(el=>el.decode())))
  }
  const local=origin+'/api/place-photos/'+photo.file
  const place={id:'kto:1018855',category:'미분류',name_ko:'삼청동 카페달',image_url:'https://tong.visitkorea.or.kr/test-only.jpg',
    image_credit:'모의 출처',image_license:'모의 조건'}
  const jpg={body:bytes,contentType:'image/jpeg'}
  let external=0
  // 동일 지점의 사진 바이트를 격리 응답으로 재사용한다. 관광공사 서버를 호출하지 않는다.
  await page.route(place.image_url,route=>{external++;return route.fulfill(jpg)})
  await page.route(local,route=>route.fulfill(jpg),{times:1})
  await draw([place])
  await waitFor(place.id,'photo')
  assert.equal(external,0)
  assert.equal(await frame.locator('figcaption a').getAttribute('href'),photo.url)
  await shot('real-priority')
  checks.push('real-priority')
  await draw([{id:'unknown'}])
  await waitFor('unknown','default')
  await shot('unknown')
  await fresh()
  await page.route(local,route=>route.fulfill({status:404}),{times:1})
  await draw([place])
  await waitFor(place.id,'photo')
  assert.equal(external,1)
  assert.equal(await frame.locator('figcaption a').getAttribute('href'),place.image_url)
  checks.push('404-secondary')
  const hotel={id:'stay-test',name_ko:'모의 숙소',category:'호텔'}
  const hotelUrl=url=>decodeURIComponent(url.pathname).endsWith('_호텔.png')
  const common=url=>decodeURIComponent(url.pathname).endsWith('_디폴트.png')
  // 080과 180의 현행 지점·행사는 원문대로 읽는다. 분류 반례는 격리한 입력이다.
  const nights=JSON.parse(await readFile(path.resolve(root,'../backend/080_nightlife_places.json'),'utf8')).places
  const nb=nights.find(p=>p.id==='seoul-guide:nb2')
  assert.deepEqual(nights.filter(p=>placeKind(p)==='클럽나이트').map(p=>p.id).sort(),
    ['seoul-guide:nb2','seoul-guide:teller'])
  for(const key of ['댄스클럽','나이트 클럽','dance club','Nightclub'])assert.equal(placeKind({category:key}),'클럽나이트')
  for(const key of ['골프클럽','스포츠 클럽','동호회','클럽샌드위치','펍','바','음식점','클럽','공연장','라이브 뮤직 바']){
    assert.notEqual(placeKind({category:key,name_ko:'나이트클럽',activities:['클럽','춤','음주']}),'클럽나이트')
  }
  assert.equal(placeKind({category:'댄스클럽',kind:'event'}),'디폴트')
  checks.push('club-boundaries')
  const isClub=url=>decodeURIComponent(url.pathname).endsWith('/'+clubFile)
  async function observe(place,stage,scenario) {
    await draw([place])
    await waitFor(place.id,stage)
    const item=await frame.evaluate(async f=>{
      const image=f.querySelector('img:not([aria-hidden="true"])')
      if(image) await image.decode()
      return {id:f.dataset.id,stage:f.dataset.stage,src:image&&decodeURIComponent(image.currentSrc),
        width:image?.naturalWidth,height:image?.naturalHeight,caption:f.innerText,links:f.querySelectorAll('figcaption a').length}
    })
    stages.push({scenario,...item})
    if(stage==='icon') assert.equal(item.caption,'이미지를 표시할 수 없어요')
    if(stage==='art'){
      assert.equal(item.width,1920)
      assert.equal(item.height,1080)
      assert.match(item.caption,/클럽 대표 일러스트/)
      assert.ok(item.src.endsWith(clubFile+'?v='+clubDigest.slice(0,16)))
    }
    assert.equal(item.links,stage==='photo'?1:0)
  }
  await fresh()
  await observe(nb,'art','080 NB2')
  await shot('nb2')
  await draw([{id:'unknown'}])
  await waitFor('unknown','default')
  await observe(nb,'art','공통 그림 표시 후 동일 지점 재진입')
  checks.push('club-real-catalog')
  // 분류 경계와 로딩 순서 검사용으로만 쓰는 가상 ID와 응답. 실제 시설의 사진으로 등록하지 않는다.
  const testClub={id:'test-only',category:'댄스클럽',name_ko:'가상 클럽',image_credit:'시험 응답',image_license:'모의',
    image_url:'https://tong.visitkorea.or.kr/club-mock-only.jpg'}
  let hits=0
  await fresh()
  await page.route(testClub.image_url,route=>{
    hits++
    return route.fulfill(hits===1 ? {contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>'} :
      {status:404})
  })
  await observe(testClub,'photo','모의 사진 URL 우선')
  await fresh()
  await observe(testClub,'art','모의 사진 404')
  await fresh()
  let failures=0
  const corrupt=route=>{failures++;return route.fulfill({contentType:'image/webp',body:'corrupt'})}
  await page.route(isClub,corrupt,{times:2})
  await observe(testClub,'default','클럽 그림 해독 오류')
  await fresh()
  await page.route(common,corrupt,{times:1})
  await observe(testClub,'icon','공통 그림까지 해독 오류')
  await shot('club-safe')
  assert.equal(failures,3)
  assert.equal(hits,4)
  await fresh()
  await observe(nb,'art','오류 이후 복귀')
  checks.push('club-photo-errors')
  const size=()=>frame.locator('.place-frame').evaluate(el=>el.offsetHeight)
  const h=await size()
  const hold=async url=>{
    let release, started
    const gate=new Promise(resolve=>{release=resolve})
    const seen=new Promise(resolve=>{started=resolve})
    await page.route(url,async route=>{started();await gate;await route.continue().catch(()=>{})},{times:1})
    return {release,seen}
  }
  await fresh()
  const first=await hold(hotelUrl)
  await draw([hotel])
  await first.seen
  await waitFor(hotel.id,'loading')
  await shot('delay')
  assert.equal(await frame.locator('img[alt="PnJ 대표 일러스트"]').count(),1)
  first.release()
  await waitFor(hotel.id,'art')
  await shot('hotel')
  checks.push('loading-to-category')
  await fresh()
  const stale=await hold(url=>url.pathname.endsWith('/test-only.jpg'))
  await draw([{...place,id:'delayed'}])
  await stale.seen
  await waitFor('delayed','loading')
  await draw([{...hotel,id:'new',category:'카페'}])
  await waitFor('new','art')
  stale.release()
  await page.waitForTimeout(250)
  assert.equal(await frame.locator('img').getAttribute('alt'),'카페 대표 일러스트')
  assert.equal(await frame.locator('figcaption a').count(),0)
  checks.push('late-photo')
  await fresh()
  await page.route(hotelUrl,r=>r.fulfill({status:404}),{times:1})
  await draw([hotel])
  await waitFor(hotel.id,'default')
  await shot('missing')
  checks.push('missing-art')
  await fresh()
  let attempts=0
  for(const url of [hotelUrl,common]) await page.route(url,r=>{attempts++;return r.fulfill({contentType:'image/png',body:'corrupt'})})
  await draw([{...hotel,id:'broken'}])
  await waitFor('broken','icon')
  await page.waitForTimeout(350)
  assert.equal(attempts,2)
  assert.equal(await frame.locator('img').count(),0)
  assert.equal(await size(),h)
  await shot('icon')
  checks.push('decode-icon')
  await page.unroute(common)
  await page.route('**/api/me',route=>route.fulfill({status:401,json:{}}))
  await page.route('**/api/questionnaire',route=>route.fulfill({status:503,json:{detail:'시험 중'}}))
  await page.goto(origin)
  await page.locator('.place-status img').evaluate(el=>el.decode())
  await page.getByRole('alert').waitFor()
  await shot('page-failure')
  await page.route('**/api/questionnaire',route=>route.fulfill({json:{}}))
  await page.getByRole('button',{name:'다시 불러오기'}).click()
  await page.locator('.place-status').waitFor({state:'detached'})
  await page.locator('main').waitFor()
  assert.equal(await page.getByRole('alert').count(),0)
  checks.push('page-retry')
  assert.deepEqual(errors,[])
  console.log({run,checks})
} finally {
  await writeFile(path.join(run,'checks.json'),JSON.stringify({version:browser?.version(),checks,errors,clubDigest,stages},null,2))
  await browser?.close()
  await server.close()
}
