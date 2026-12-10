// 역할: 합성 픽스처와 전용 임시 SQLite에서 검수 결정을 재현한다. 실제 028~034는 읽지 않는다.
// 수업 외 Playwright Core. 입력은 격리한 036과 로컬 039 빌드, 출력은 검사 결과와 브라우저 캡처다.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {mkdir, mkdtemp, readFile, writeFile} from 'node:fs/promises'
import {createServer} from 'node:net'
import path from 'node:path'
import process from 'node:process'
import {setTimeout as sleep} from 'node:timers/promises'
import {fileURLToPath} from 'node:url'
import {chromium} from 'playwright-core'
import '../review/039_build.mjs'

const project = fileURLToPath(new URL('../../', import.meta.url))
const site = path.join(project,'.verification/review-ui')
const run = await mkdtemp(path.join(project,'.verification/review-browser-'))
const root = path.join(run,'fixture')
const base = {emotions:[],desired:[],avoided:[],required:[],preferences:[],context:{time:[],place:[],budget:[],transport:[]}}
const example = {state:{...base,desired:['카페']},mentions:[],changes:[],uncertainty:'none'}
const files = new Map()

function row(name,text) {
  return {id:'ui-test-'+name,family:'ui-test-family-'+name,language:'ko',text,previous:null,
    source:'ui_test_fixture',human_review:'pending',gold:example}
}

// 실자료 ID·정답과 무관한 화면용 문장만 만든다. 검수 전 원본 바이트를 마지막에 다시 비교한다.
async function fixtures() {
  const train = [row('a','화면 테스트에서 카페 대신 전시를 보고 싶어요.'),row('b','두 번째 화면 테스트 문장입니다.')]
  train[0].previous = {...base,desired:['카페']}
  train[0].previous_dialogue = [{role:'사용자',content:'카페로 가요.'}]
  const final = row('f','입력 전용 테스트 문장은 산책을 요청합니다.')
  delete final.gold
  const validation = row('v','검증 탭 확인용 문장입니다.')
  const candidate = row('c','추가 후보 탭 확인용 문장입니다.')
  function verdict(queue,source,status,gold,reason,question=null) {
    // 035와 같은 정규 JSON을 사용해 테스트 원문 지문을 생성한다.
    const canonical = JSON.stringify([queue,source],(_,v) =>
      v && typeof v==='object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a],[b]) => a<b ? -1 : a>b ? 1 : 0)) : v)
    return {id:source.id,queue,status,gold,source_hash:createHash('sha256').update(canonical).digest('hex'),reason,question}
  }
  const reviewed = rows => ({version:'codex-semantic-v1',reviewer:'Codex',rows})
  const proposal = {...example,state:{...base,desired:['전시']}}
  const content = {
    'tests/018_intent_cases.json':{cases:[]}, 'research/022_development.json':{train:[],validation:[]},
    'research/023_final.json':{final:[]}, 'data/pnj/028_travel.json':{train,validation:[validation]},
    'data/pnj/029_blind.json':{final:[row('r','공개 회귀 탭 확인용 문장입니다.')]},
    'data/pnj/033_candidates.json':{train:[candidate]}, 'data/pnj/034_final_intake.json':{final:[final]},
    'data/pnj/046_codex_train_a.json':reviewed([verdict('train',train[0],'ai_reviewed',proposal,'전시 희망으로 수정했다.')]),
    'data/pnj/047_codex_train_b.json':reviewed([verdict('train',train[1],'excluded',null,'문장에 여행 요청이 없다.')]),
    'data/pnj/048_codex_validation_candidates.json':reviewed([
      verdict('validation',validation,'needs_review',null,'활동을 확인해야 한다.','카페 방문을 원하는지 확인해 주세요.'),
      {...verdict('candidate',candidate,'ai_reviewed',proposal,'테스트용 제안은 전시다.'),
        human_advice:{decision:'recommend_change',revision:1,reason:'기존 사람 정답의 카페를 전시로 바꿀지 확인해 주세요.'}}
    ])
  }
  for (const [name,body] of Object.entries(content)) {
    const dest = path.join(root,name)
    await mkdir(path.dirname(dest),{recursive:true})
    files.set(dest,JSON.stringify(body))
    await writeFile(dest,files.get(dest),'utf8')
  }
}

async function server() {
  const probe = createServer()
  probe.listen(0,'127.0.0.1')
  await once(probe,'listening')
  const port = probe.address().port
  await new Promise(resolve => probe.close(resolve))
  const origin = 'http://127.0.0.1:'+port
  const python = path.join(project,'.venv',process.platform==='win32' ? 'Scripts/python.exe' : 'bin/python')
  const script = [
    'import sys, threading, uvicorn',
    'from research._036_review_api import create_app',
    'root, db, site, port = sys.argv[1:]',
    'app = create_app(root=root, db_path=db, static_dir=site, port=int(port))',
    'server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=int(port), proxy_headers=False))',
    'def stop():',
    '    sys.stdin.buffer.read()',
    '    server.should_exit = True',
    'threading.Thread(target=stop, daemon=True).start()',
    'server.run()'
  ].join('\n')
  const child = spawn(python,['-c',script,root,path.join(run,'fixture.sqlite3'),site,String(port)],
    {cwd:project,windowsHide:true,stdio:['pipe','ignore','pipe']})
  let log = '', startError
  child.on('error',e => {startError=e})
  child.stderr.on('data',b => {log=(log+b).slice(-2500)})
  for (let i=0;i<150;i++) {
    if (startError) throw startError
    if (child.exitCode!==null) throw new Error(log)
    if (await fetch(origin+'/api/review').then(r => r.ok).catch(() => false)) return {origin,child}
    await sleep(100)
  }
  child.stdin.end()
  throw new Error('검수 테스트 서버 시작 시간 초과 '+log)
}

async function browser() {
  const temp = path.join(run,'temp')
  await mkdir(temp)
  for (const key of ['TMP','TEMP','TMPDIR']) process.env[key]=temp
  if (process.env.PNJ_BROWSER_PATH) return chromium.launch({executablePath:process.env.PNJ_BROWSER_PATH,headless:true})
  try {return await chromium.launch({channel:'chrome',headless:true})}
  catch {return chromium.launch({channel:'msedge',headless:true})}
}

const button = (page,name) => page.getByRole('button',{name,exact:true})
const field = (page,label) => page.getByLabel(label,{exact:true})
const heading = (page,name) => page.getByRole('heading',{name,exact:true})
async function save(page,name) {
  await button(page,name).click()
  await page.getByRole('status').getByText(name+' 상태로 저장했습니다.',{exact:true}).or(
    page.getByText(name+' 상태로 저장했습니다.',{exact:true})).first().waitFor()
}
async function compact(page) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth+1),'화면 가로 넘침')
}

await fixtures()
const {origin,child} = await server()
let instance
try {
  instance = await browser()
  const context = await instance.newContext({viewport:{width:1366,height:920}})
  const page = await context.newPage()
  const errors = []
  page.on('pageerror',e => errors.push(e.message))
  page.setDefaultTimeout(6000)
  const item = async (q,i=0) => (await fetch(origin+'/api/review/'+q+'/'+i)).json()
  const summary = async () => (await fetch(origin+'/api/review')).json()
  const human = await item('candidate')
  const seeded = await fetch(origin+'/api/review/candidate/0',{method:'PUT',headers:{origin,'Content-Type':'application/json'},
    body:JSON.stringify({revision:human.revision,source_hash:human.source_hash,status:'approved',gold:example,
      reviewer:'격리 테스트 검수자',note:'테스트용 기존 사람 승인'})})
  assert.equal(seeded.status,200)
  assert.equal((await fetch(origin+'/api/review/cursor',{method:'POST',headers:{origin,'Content-Type':'application/json'},
    body:JSON.stringify({queue:'train',index:0})})).status,200)
  await page.goto(origin)
  await heading(page,'학습 문장 검수').waitFor()
  assert.equal((await summary()).queues.train.counts.approved,0)
  await page.getByText('사용자 · 카페로 가요.',{exact:true}).waitFor()
  await page.getByText('AI 생성 원안',{exact:true}).waitFor()
  await page.getByText('전시 희망으로 수정했다.',{exact:true}).waitFor()
  assert.equal(await field(page,'희망 활동').inputValue(),'카페')
  await button(page,'AI 제안을 편집기에 복사').click()
  assert.equal(await field(page,'희망 활동').inputValue(),'전시')
  assert.equal((await item('train')).status,'pending')
  await field(page,'검수 메모').fill('테스트에서 수정한 정답')
  await field(page,'검수자 별칭').fill('격리 테스트')
  await button(page,'주체·시점').click()
  await button(page,'＋ 언급 추가').click()
  await field(page,'종류').selectOption('activity')
  await field(page,'표제어').selectOption('전시')
  await field(page,'주체').selectOption('self')
  await field(page,'시점').selectOption('present')
  await button(page,'정정·불확실성').click()
  await button(page,'＋ 정정 추가').click()
  await field(page,'연산').selectOption('replace')
  await field(page,'이전 값').selectOption('카페')
  await field(page,'새 값').selectOption('전시')
  await save(page,'임시 저장')
  const draft = await item('train')
  assert.equal(draft.status,'draft')
  assert.deepEqual(draft.original_gold,example)
  assert.equal(draft.gold.mentions[0].subject,'self')
  assert.equal(draft.gold.changes[0].from_value,'카페')
  assert.deepEqual(draft.gold.state.desired,['전시'])
  await button(page,'다음 문장').click()
  await page.getByText('ui-test-b',{exact:true}).waitFor()
  await page.reload()
  await page.getByText('ui-test-b',{exact:true}).waitFor()
  await save(page,'판단 보류')
  await button(page,'이전 문장').click()
  await page.getByText('ui-test-a',{exact:true}).waitFor()
  assert.equal(await field(page,'희망 활동').inputValue(),'전시')
  assert.equal(await field(page,'검수 메모').inputValue(),'테스트에서 수정한 정답')
  const stale = await context.newPage()
  await stale.goto(origin)
  await stale.getByText('ui-test-a',{exact:true}).waitFor()
  await save(page,'승인')
  await button(stale,'판단 보류').click()
  await stale.getByRole('alert').waitFor()
  assert.match(await stale.getByRole('alert').innerText(),/변경/)
  await stale.close()
  assert.equal((await item('train')).status,'approved')
  await page.evaluate(() => window.scrollTo(0,0))
  await compact(page)
  await page.screenshot({path:path.join(run,'desktop.png'),fullPage:true})
  await page.locator('.experiment summary').click()
  await button(page,'검증 1번 열기').click()
  await page.getByText('ui-test-v',{exact:true}).waitFor()
  await save(page,'제외')
  assert.equal((await summary()).queues.validation.counts.excluded,1)
  await button(page,'검증 1번 열기').waitFor({state:'detached'})
  await button(page,'추가 후보 1번 열기').click()
  await page.getByText('현재 실험 자료 상태 · 추가 확인 필요',{exact:true}).waitFor()
  await page.getByText('기존 사람 정답의 카페를 전시로 바꿀지 확인해 주세요.',{exact:false}).last().waitFor()
  assert.equal(await field(page,'희망 활동').inputValue(),'카페')
  await button(page,'AI 제안을 편집기에 복사').click()
  assert.equal(await field(page,'희망 활동').inputValue(),'전시')
  assert.deepEqual((await item('candidate')).gold,example)
  await save(page,'승인')
  await button(page,'추가 후보 1번 열기').waitFor({state:'detached'})
  await page.getByText('현재 실험 자료 상태 · 사람 검수 완료',{exact:true}).waitFor()
  assert.equal((await item('candidate')).revision,2)
  await page.getByRole('button',{name:/^공개 회귀/}).click()
  await page.getByText('ui-test-r',{exact:true}).waitFor()
  const blind = await context.newPage()
  const blindRows = []
  blind.on('request',req => {if (req.url().includes('/api/review/')) blindRows.push(new URL(req.url()).pathname)})
  await blind.goto(origin+'/#final')
  await blind.getByText('ui-test-f',{exact:true}).waitFor()
  assert.deepEqual(blindRows,['/api/review/final/0'])
  assert.equal(await blind.getByRole('navigation').getByRole('button').count(),1)
  assert.equal(await blind.getByText('AI 생성 원안',{exact:true}).count(),0)
  assert.equal(await blind.locator('.codex-decision,.experiment').count(),0)
  await blind.close()
  await page.getByRole('button',{name:/^독립 평가/}).click()
  await page.getByText('ui-test-f',{exact:true}).waitFor()
  assert.equal(await page.getByText('AI 생성 원안',{exact:true}).count(),0)
  assert.equal(await page.locator('.codex-decision,.experiment').count(),0)
  assert.equal((await item('final')).original_gold,null)
  assert.equal(await field(page,'희망 활동').inputValue(),'')
  await field(page,'희망 활동').fill('산책')
  await save(page,'승인')
  page.once('dialog',d => d.accept())
  await button(page,'평가 정답 봉인').click()
  await page.getByText('봉인된 독립 평가 정답입니다.',{exact:true}).waitFor()
  assert.ok(await field(page,'희망 활동').isDisabled())
  await page.reload()
  await page.getByText('봉인된 독립 평가 정답입니다.',{exact:true}).waitFor()
  assert.equal(await field(page,'희망 활동').inputValue(),'산책')
  await page.setViewportSize({width:390,height:844})
  await page.getByRole('button',{name:/^추가 후보/}).click()
  await page.getByText('ui-test-c',{exact:true}).waitFor()
  await field(page,'회피 대상 항목 추가').selectOption('음주')
  assert.equal(await field(page,'회피 대상').inputValue(),'음주')
  await compact(page)
  await page.screenshot({path:path.join(run,'mobile.png'),fullPage:true})
  assert.deepEqual(errors,[])
  for (const [name,original] of files) assert.equal(await readFile(name,'utf8'),original)
  console.log('통과 · 데스크톱과 모바일, 원안과 수정본, 네 결정, 재접속, 낙관적 충돌, 독립 평가 수동 작성·봉인, 원본 바이트 보존\n'+run)
} finally {
  try {if (instance) await instance.close()} finally {
    const stopped = child.exitCode===null ? once(child,'exit') : Promise.resolve()
    child.stdin.end()
    await stopped
  }
}
