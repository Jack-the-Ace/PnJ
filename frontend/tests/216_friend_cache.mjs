// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·사전, 08/02 조건 분기 94~116행.
// [PnJ 적용] 정면·경청·전신·호텔 그림을 같은 이름으로 교체하고 민 한 명의 경청 사진만 추가해 비교한다.
// 회원 응답은 로컬 모의다. 원본·실제 회원 DB·통상 배포 폴더에는 쓰지 않는다.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { once } from 'node:events'
import { mkdir, mkdtemp, readFile, readdir, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import path from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { build, createServer as createViteServer, normalizePath } from 'vite'

const frontend = fileURLToPath(new URL('../', import.meta.url))
const output = path.resolve(frontend, '../.verification/avatar-stay/cache')
await mkdir(output, {recursive:true})
const run = await mkdtemp(path.join(output, 'cache-'))
// 개발 서버가 Windows에서 사용 중인 Chromium 쿠키 파일을 감시하지 않도록 별도 폴더를 둔다.
const root = path.join(run,'fixture')
const file = 'Yuri/Yuri_1.png'
const chatFile = 'Yuri/Yuri_chat_1.png'
const bodyFile = 'Yuri/Yuri_전신.png'
const hotelFile = 'PnJ_기본사진_호텔.png'
const minFile = 'Min/Min_1.png'
const minChat = 'Min/Min_chat_1.png'
const catalogPath = 'src/211_travel_friends.json'
const catalog = JSON.parse(await readFile(path.join(frontend, catalogPath), 'utf8'))
assert.equal(catalog.friends.find(f=>f.id==='yuri').chat,chatFile)
for (const friend of catalog.friends) {
  friend.card = friend.id==='yuri' ? file : null
  friend.greeting = null
  friend.motions = {}
  friend.fullBodyFallback = null
  friend.chat = friend.id==='yuri' ? chatFile : null
  friend.fullBody = friend.id==='yuri' ? bodyFile : null
}
const avatars = path.join(root,'src/images/Avatar')
const places = path.join(root,'src/images/장소_기본_이미지')
// 실제 원고를 읽어 복사하지 않는다. 이 이름으로 생성한 시험 도형도 승인 목록 밖이면 공개되면 안 된다.
const oldNames = ['Min_전신.png','Mia_전신.png','Yuri_chat.png','Yuri_chat_1.webp','Min_chat_1.webp']
const drafts = [
  'src/images/Avatar/draft.png', 'src/images/Avatar/원본 및 기타/Yuri_1.png',
  ...oldNames.map(name=>'src/images/Avatar/'+name),
  'src/images/장소_기본_이미지/ETC/'+hotelFile, 'public/friends/old.png',
]
for (const folder of [path.join(avatars,'Min'),path.join(avatars,'Yuri'),places]) await mkdir(folder,{recursive:true})
await writeFile(path.join(root, catalogPath), JSON.stringify(catalog), {flag:'wx'})
// 005의 실제 마이페이지에 시험용 호텔 그림 하나만 덧붙인다. 주소는 운영 앱과 같은 182가 결정한다.
const html = await readFile(path.join(frontend,'index.html'),'utf8')
await writeFile(path.join(root,'index.html'),html.replace('</body>', `
    <img id="hotel-test" alt="시험 호텔 그림">
    <script type="module">
      import { imagesFor } from '/src/182_trip_story.js'
      const hotel = imagesFor({id:'cache-hotel',category:'호텔',activities:[]}).at(-1)
      document.querySelector('#hotel-test').src = hotel.src
    </script>
  </body>`),{flag:'wx'})

// [추가 개념] 개발·빌드 모두 동일한 프런트 코드를 사용하고 211만 임시 폴더로 연결한다.
// 개발 미들웨어는 시험 서버가 합성 회원 요청을 처리한 뒤에만 실행한다. 실제 서버로 넘기지 않는다.
const config = {
  root, configFile:path.join(frontend,'vite.config.js'), configLoader:'runner', logLevel:'error',
  resolve:{alias:[
    // 격리 폴더 바깥의 앱과 동일한 React를 사용해 빌드의 수동 청크도 해석한다.
    ...['react-dom/client','react-dom','react/jsx-dev-runtime','react/jsx-runtime','react'].map(find=>({find,replacement:normalizePath(createRequire(import.meta.url).resolve(find))})),
    {find:'/src/005_main.jsx', replacement:normalizePath(path.join(frontend,'src/005_main.jsx'))},
    {find:'/src/182_trip_story.js', replacement:normalizePath(path.join(frontend,'src/182_trip_story.js'))},
    {find:'./211_travel_friends.json', replacement:normalizePath(path.join(root,catalogPath))},
  ]},
}
function startDev() {
  return createViteServer({...config,server:{
    middlewareMode:true,hmr:false,fs:{allow:[root,path.join(frontend,'src'),path.join(frontend,'node_modules')]},
  }})
}

// 파일 변경을 감지한 개발 서버가 교체한 파일의 새 주소를 모두 읽기까지 기다린다.
// 시험에서 직접 재시작하거나 여러 번 새로고침해 실패를 가리지 않는다.
async function waitForUpdates(images) {
  const start = Date.now()
  while (Date.now()-start < 15000) {
    const versions = Object.values(dev.config.define).join(' ')
    if (images.every(image=>versions.includes(image.hash.slice(0,16)))) return Date.now()-start
    await wait(100)
  }
  throw Error('Vite 개발 중 이미지 변경 감지 실패')
}

async function bundle(images, version) {
  const dist = path.join(root,'dist-'+version)
  await build({...config,build:{outDir:dist,emptyOutDir:false}})
  const files = new Map()
  for (const entry of await readdir(dist,{recursive:true,withFileTypes:true})) {
    if (!entry.isFile()) continue
    const absolute = path.join(entry.parentPath,entry.name)
    const key = normalizePath(path.relative(dist,absolute))
    files.set(key==='index.html'?'/':'/'+key,absolute)
  }
  for (const {asset,png} of images) {
    assert.equal((await readFile(files.get(asset))).equals(png),true)
  }
  // 기존 세 서울 원경도 빌드에 포함된다. 이름과 원본까지 확인한 것만 허용한다.
  const scenes = []
  for (const tag of ['day','day-rooftop','night']) {
    const name=[...files.keys()].find(p=>new RegExp('^/assets/Seoul-'+tag+'-[\\w-]{8}\\.webp$').test(p))
    assert.ok(name && (await readFile(files.get(name))).equals(await readFile(path.join(frontend,'src/images/Seoul/Seoul-'+tag+'.webp'))))
    scenes.push(name)
  }
  assert.deepEqual([...files.keys()].filter(name=>/\.(png|webp)$/.test(name)).sort(),[...scenes,...images.map(img=>img.asset)].sort())
  return files
}

// [추가 개념] 브라우저 요청 가로채기는 HTTP 캐시를 끌 수 있다. 한 로컬 주소와 한 탭을
// 유지하고 HTML은 매번 갱신, 이미지와 빌드 자산은 장기 캐시하여 버전 변경을 관찰한다.
let files, dev, selected = null, writes = 0
const hits = []
const fake = {
  '/api/questionnaire':{}, '/api/me':{user:{id:1,nickname:'테스트'}},
  '/api/results':{results:[]}, '/api/me/profile':{},
  '/api/travel/mood':{state:{emotions:[],purpose:{}},empathy:'시험 답변이에요.'},
}
const mime = {'.css':'text/css','.js':'text/javascript','.html':'text/html','.png':'image/png'}
const server = createServer(async (req,res)=>{
  const {pathname} = new URL(req.url,'http://127.0.0.1')
  if (pathname==='/api/me/avatar' || Object.hasOwn(fake,pathname)) {
    res.setHeader('Cache-Control','no-store')
    if (pathname==='/api/me/avatar' && req.method==='PATCH') {
      let body = ''
      for await (const part of req) body += part
      const id = ['yuri','min'][writes]
      if (!id || body!==JSON.stringify({avatar_id:id})) return res.writeHead(422).end()
      selected = id
      writes++
    }
    return res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify(fake[pathname]??{avatar_id:selected}))
  }
  if (pathname.startsWith('/api/')) return res.writeHead(404).end()
  if (pathname.startsWith('/friends/') || pathname.startsWith('/place-art/')) hits.push(req.url)
  if (dev) return dev.middlewares(req,res,()=>res.writeHead(404).end())
  const asset = files.get(decodeURIComponent(pathname))
  if (!asset) return res.writeHead(404).end()
  res.setHeader('Cache-Control',pathname==='/'?'no-store':'public, max-age=31536000, immutable')
  res.writeHead(200,{'Content-Type':mime[path.extname(asset)]||'application/octet-stream'}).end(await readFile(asset))
})

async function browserForTest() {
  const temp = path.join(run,'temp')
  await mkdir(temp)
  for (const key of ['TMP','TEMP','TMPDIR']) process.env[key] = temp
  const choices = process.env.PNJ_BROWSER_PATH ? [{executablePath:process.env.PNJ_BROWSER_PATH}]
    : [{channel:'chrome'},{channel:'msedge'}]
  for (const choice of choices) {
    try { return await chromium.launch({...choice,headless:true}) }
    catch (error) { if (choice===choices.at(-1)) throw error }
  }
}

// 시험 폴더에만 쓰는 도형이다. 종류와 판본에 따라 크기를 달리해 브라우저가 받은 화상을 구별한다.
async function shape(page, name, size) {
  const height = name===bodyFile ? size*2 : name===hotelFile ? size/2 : size
  const png = Buffer.from(await page.evaluate(([n,h])=>{
    const canvas = document.createElement('canvas')
    canvas.width = n
    canvas.height = h
    const ctx = canvas.getContext('2d')
    ctx.fillStyle = n===64 ? '#205140' : '#bd715f'
    if (h<=n) ctx.fillRect(8,8,n-16,h-16)
    else {
      ctx.beginPath()
      ctx.arc(n/2,h*.13,n*.16,0,2*Math.PI)
      ctx.fill()
      ctx.fillRect(n*.32,h*.2,n*.36,h*.38)
      for (const x of [.33,.53]) ctx.fillRect(n*x,h*.58,n*.14,h*.38)
    }
    return canvas.toDataURL('image/png').split(',')[1]
  },[size,height]),'base64')
  const hash = createHash('sha256').update(png).digest('hex')
  const asset = (name===hotelFile ? '/place-art/' : '/friends/')+name
  return {name,png,hash,asset,url:encodeURI(asset)+'?v='+hash.slice(0,16),width:size,height}
}

// 화면에 연결된 실제 이미지의 주소·디코딩 크기와 HTTP 요청을 각 빌드의 원본 지문에 대조한다.
async function inspect(locator,origin,{url,hash,width,height}) {
  await locator.waitFor({state:'visible'})
  const result = await locator.evaluate(async img=>{
    await img.decode()
    return {src:img.currentSrc,width:img.naturalWidth,height:img.naturalHeight}
  })
  assert.deepEqual(result,{src:origin+url,width,height})
  assert.ok(hits.includes(url))
  return {url,hash,width,height,selected,writes}
}

// [PnJ 적용] 승인 경로 밖에 실제로 파일이 있어도 공개되지 않는지 모의 원본으로 확인한다.
// 배포 파일 목록과는 별개로 Vite 개발 서버에서 직접 요청한 결과를 남긴다.
async function checkExcluded(origin) {
  const paths = [...drafts.map(p=>'/'+p),'/src/images/Avatar/'+file,'/src/images/Avatar/'+chatFile,
    ...oldNames.map(name=>'/friends/'+name),
    '/src/images/장소_기본_이미지/'+hotelFile,'/friends/draft.png','/friends/old.png','/place-art/ETC/'+hotelFile]
  const status = {}
  const exposed = []
  for (const url of paths) {
    const response = await fetch(origin+url,{headers:{Accept:'image/png'}})
    status[url] = response.status
    if (![403,404].includes(response.status)) {
      exposed.push({url,code:response.status,type:response.headers.get('content-type')})
    }
    await response.body?.cancel()
  }
  assert.deepEqual(exposed,[])
  return status
}

const browser = await browserForTest()
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(10000)
  const draft = await shape(page,'draft.png',52)
  const webp = Buffer.from(await page.evaluate(()=>{
    const canvas = document.createElement('canvas')
    canvas.getContext('2d').fillRect(0,0,80,80)
    return canvas.toDataURL('image/webp').split(',')[1]
  }),'base64')
  for (const name of drafts) {
    const target = path.join(root,name)
    await mkdir(path.dirname(target),{recursive:true})
    await writeFile(target,name.endsWith('.webp')?webp:draft.png,{flag:'wx'})
  }
  server.listen(0,'127.0.0.1')
  await once(server,'listening')
  const origin = 'http://127.0.0.1:'+server.address().port
  const checks = []
  async function replaceImages(size) {
    const images = []
    for (const name of [file,bodyFile,hotelFile,chatFile]) {
      const image = await shape(page,name,name===chatFile ? size+2 : size)
      const folder = name===hotelFile?places:avatars
      await writeFile(path.join(folder,name),image.png,{flag:checks.length?'w':'wx'})
      images.push(image)
    }
    return images
  }
  // 실제 074의 첫 전송과 날짜 단계까지 진행한다. 숨겨진 사전 로드 그림을 표시 성공으로 세지 않는다.
  async function travel(face, chat) {
    await page.goto(origin+'/#travel')
    const opener = page.locator('.chat-avatar[data-friend="'+selected+'"] .friend-opener')
    const visible = image=>opener.locator('img:not([hidden])[src*="'+image.name+'"]')
    const welcome = await inspect(visible(face),origin,face)
    const input = page.locator('.chat-compose textarea')
    await input.fill('쉬고 싶어요.')
    await input.press('Enter')
    await page.locator('.travel-chat[data-stage="dates"]').waitFor()
    const listening = await inspect(visible(chat),origin,chat)
    assert.equal(await opener.locator('img:visible').count(),1)
    await page.goto(origin+'/#me')
    await page.locator('.friend-setting[data-friend="'+selected+'"]').waitFor()
    return {welcome,listening}
  }
  async function verify(mode, [face,body,hotel,chat]) {
    if (!checks.length) {
      await page.goto(origin+'/#me')
      await page.locator('.friend-setting > button').click()
      await page.locator('.friend-choice input[value="yuri"]').check()
      await page.locator('.friend-buttons .primary').click()
    } else await page.reload()
    const setting = page.locator('.friend-setting[data-friend="yuri"]')
    const portrait = await inspect(setting.locator('img:not([hidden])'),origin,face)
    const illustration = await inspect(page.locator('#hotel-test'),origin,hotel)
    // 다시 열었을 때도 같은 회원의 유리가 맨 앞에 있어야 한다. 미리보기만 열고 닫으면 추가 저장은 없다.
    await page.locator('.friend-setting[data-friend="yuri"] > button').click()
    const front = page.locator('.friend-figure[data-id="yuri"][data-seat="0"][aria-pressed="true"]')
    const figure = {...await inspect(front.locator('img.friend-body'),origin,body),seat:0}
    await page.keyboard.press('Escape')
    await page.locator('.friend-dialog[open]').waitFor({state:'detached'})
    const conversation = await travel(face,chat)
    assert.equal(selected,'yuri')
    assert.equal(writes,1)
    checks.push({mode,portrait,figure,illustration,...conversation})
  }
  let rebuilt
  for (const size of [64,96]) {
    const images = await replaceImages(size)
    files = await bundle(images,checks.length+1)
    await verify(checks.length?'rebuild-reload':'build',images)
    rebuilt = images
  }
  // 정면·전신·호텔은 그대로 두고 경청 원본 한 장만 같은 이름으로 덮어쓴다.
  const changed = await shape(page,chatFile,100)
  await writeFile(path.join(avatars,chatFile),changed.png)
  const isolated = [...rebuilt.slice(0,3),changed]
  files = await bundle(isolated,'chat-only')
  await verify('rebuild-chat-only',isolated)
  for (const key of ['portrait','figure','illustration','welcome']) assert.deepEqual(checks[1][key],checks[2][key])
  assert.notEqual(checks[1].listening.url,checks[2].listening.url)
  const all = [...checks.slice(0,2).flatMap(row=>[row.portrait,row.figure,row.illustration,row.listening]),checks[2].listening]
  assert.equal(new Set(all.map(row=>row.url)).size,9)
  assert.deepEqual(new Set(hits),new Set(all.map(row=>row.url)))
  // 서버는 최신 빌드만 제공한다. 정면·전신·호텔 2개씩과 경청 3개 URL을 다시 읽을 때 추가 요청이 없고
  // 각 바이트가 해당 빌드와 같아야 캐시를 비우지 않고도 판본이 실제로 구분됐다고 볼 수 있다.
  const before = hits.length
  for (const {url,hash} of all) {
    const digest = await page.evaluate(async src=>{
      const data = await (await fetch(src,{cache:'force-cache'})).arrayBuffer()
      return [...new Uint8Array(await crypto.subtle.digest('SHA-256',data))]
        .map(n=>n.toString(16).padStart(2,'0')).join('')
    },url)
    assert.equal(digest,hash)
  }
  assert.equal(hits.length,before)
  // 캐시를 지우지 않고 동일 주소에서 개발 서버로 전환한다. 변경 감지 뒤 한 번의 일반 새로고침과
  // 서버 종료 중 교체 후 재시작을 별개로 시험하며 어느 경우에도 회원의 설정은 다시 쓰지 않는다.
  const first = await replaceImages(72)
  dev = await startDev()
  await verify('dev',first)
  const live = await replaceImages(80)
  const updateMs = await waitForUpdates(live)
  await verify('dev-live-reload',live)
  await dev.close()
  const restart = await replaceImages(88)
  dev = await startDev()
  await verify('dev-restart-reload',restart)
  const imageHits = hits.slice()
  const excluded = await checkExcluded(origin)
  await dev.close()
  dev = undefined

  // [PnJ 적용] 별도의 검증 폴더에만 민의 경청 그림을 추가한다. 등록한 PNG가 없는 상태,
  // 파일만 놓고 등록하지 않은 상태, 211의 chat 한 필드만 추가한 상태를 순서대로 대조한다.
  const min = catalog.friends.find(f=>f.id==='min')
  const minPortrait = await shape(page,minFile,110)
  const minListening = await shape(page,minChat,112)
  min.card = minFile
  await writeFile(path.join(avatars,minFile),minPortrait.png,{flag:'wx'})
  const minChecks = []
  async function testMin(mode,chat) {
    await page.reload()
    if (!minChecks.length) {
      await page.locator('.friend-setting[data-friend="yuri"] > button').click()
      await page.locator('.friend-choice input[value="min"]').check()
      await page.locator('.friend-buttons .primary').click()
    }
    const setting = page.locator('.friend-setting[data-friend="min"]')
    const portrait = await inspect(setting.locator('img:not([hidden])'),origin,minPortrait)
    const conversation = await travel(minPortrait,chat)
    assert.equal(selected,'min')
    assert.equal(writes,2)
    minChecks.push({mode,portrait,...conversation})
  }
  async function minBundle(mode,registered,available) {
    min.chat = registered ? minChat : null
    await writeFile(path.join(root,catalogPath),JSON.stringify(catalog))
    const expected = registered && available ? [minListening] : []
    files = await bundle([...restart,minPortrait,...expected],mode)
    await testMin(mode,expected[0] ?? minPortrait)
  }
  await minBundle('missing-png',true,false)
  await writeFile(path.join(avatars,minChat),minListening.png,{flag:'wx'})
  await minBundle('unregistered-png',false,true)
  await minBundle('registered-png',true,true)
  const excludedBuild = await checkExcluded(origin)
  dev = await startDev()
  await testMin('dev-registered-png',minListening)
  const evidence = {chromium:browser.version(),mockAccount:true,mockMood:true,syntheticPng:true,
    hits:imageHits,checks,updateMs,cacheHits:all.length,excluded,excludedBuild,minChecks}
  await writeFile(path.join(run,'cache.json'),JSON.stringify(evidence,null,2),{flag:'wx'})
  console.log('정면·전신·호텔·경청 동일 이름 PNG 교체와 민 단독 등록 검증 성공',
    checks.map(c=>c.mode),minChecks.map(c=>c.mode),run)
} finally {
  await browser.close()
  await dev?.close()
  if (server.listening) server.close()
}
