// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합 대조로 허용 대상과 상태를 검사한다.
// [PnJ 적용] 격리한 모듈과 판정 자료만 변경한다. 입력은 합성 폴더, 출력은 Vite 개발·빌드 검증 결과다.
import assert from 'node:assert/strict'
import { copyFile, cp, mkdir, mkdtemp, readFile, readdir, rename, symlink, writeFile } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { build, createServer, preview } from 'vite'
import { chromium } from 'playwright-core'
import { privateDir, publicSummary, record, summarize } from '../299_public_summary.mjs'

// 299와 같은 검사 폴더를 써서 이전 회차의 자료를 건드리지 않는다.
const output = path.join(fileURLToPath(new URL('../../',import.meta.url)),privateDir,'trees')
await mkdir(output,{recursive:true})
const run=await mkdtemp(path.join(output,'check-'))
const site=path.join(run,'site')
const root=path.join(site,'frontend')
const proofs=path.join(site,privateDir)
const main=path.join(root,'src')
const server=path.join(site,'backend')
const outside=path.join(run,'outside')
const sentinel='PNJ_FAKE_KEY_303'
const evidence={environment:'isolated',changes:[],states:[],screens:[]}
// 공개 목록을 결정하는 합성 파일과 실제 관리자 화면 사본을 구분한다.
// 실행 중인 앱, 실제 검증 원본과 분리하고 로그인 없이 두 탭만 렌더링한다.
const ui=path.join(root,'ui')
const seoul=path.join(main,'images','Seoul')
for (const dir of [proofs,seoul,server,outside,ui]) await mkdir(dir,{recursive:true})
for (const name of ['011_TravelArt.jsx','012_styles.css','251_cozy.css','300_Architecture.jsx',
  '301_ProjectOverview.jsx','302_overview.css','308_FolderDiagram.jsx']) {
  await copyFile(new URL('../src/'+name,import.meta.url),path.join(ui,name))
}
for (const name of ['react','react-dom','scheduler']) {
  await cp(new URL('../node_modules/'+name,import.meta.url),path.join(root,'node_modules',name),{recursive:true})
}
await writeFile(path.join(root,'index.html'),`<!DOCTYPE html><html lang="ko"><meta charset="UTF-8"><body>
<div id="admin"></div><pre id="status" hidden></pre>
<script type="module">
import {createElement} from 'react'
import {createRoot} from 'react-dom/client'
import './ui/012_styles.css'
import './ui/251_cozy.css'
import ProjectOverview from './ui/301_ProjectOverview.jsx'
createRoot(document.getElementById('admin')).render(createElement(ProjectOverview,{initialLang:'ko'}))
const refresh=async()=>{
 const result=await (await fetch('/project-summary.json')).json()
 document.querySelector('#status').textContent=JSON.stringify(result)
}
window.addEventListener('pnj-summary',refresh)
refresh()
</script></body></html>`)
await writeFile(path.join(main,'001_view.js'),'export const ready = true')
await writeFile(path.join(server,'_004_main.py'),'# test')
await writeFile(path.join(outside,'_002_accounts.py'),sentinel)
await symlink(outside,path.join(site,'research'),'junction')
for (const name of ['999_private.js','995_TOKEN.js','777_api_key.js','996_dump.js','997_secret.js','998_raw.js','888_logs.js','hidden.log','app.sqlite3']) {
  await writeFile(path.join(main,name),sentinel)
}
await writeFile(path.join(server,'.env'),sentinel)
await mkdir(path.join(main,'unknown'))
await writeFile(path.join(main,'unknown','001_view.js'),sentinel)
const config={root,configFile:false,publicDir:false,logLevel:'error',esbuild:{jsx:'automatic'}}
const dev=await createServer({...config,plugins:[publicSummary()],server:{host:'127.0.0.1',port:0}})
const options=process.env.PNJ_BROWSER_PATH ? [{executablePath:process.env.PNJ_BROWSER_PATH}] : [{channel:'chrome'},{channel:'msedge'}]
let browser
try {
  for (const opt of options) {
    try { browser=await chromium.launch({...opt,headless:true}); break }
    catch { /* 설치된 다른 브라우저 확인 */ }
  }
  assert.ok(browser,'Chromium 필요')
  evidence.chromium=browser.version()
  const page=await browser.newPage()
  const errors=[]
  const watchPage=tab=>{
    tab.setDefaultTimeout(10000)
    tab.on('pageerror',error=>errors.push(error.message))
    tab.on('request',r=>{if (new URL(r.url()).pathname.startsWith('/api/')) errors.push('unexpected API')})
  }
  watchPage(page)
  await dev.listen()
  const url=dev.resolvedUrls.local[0]
  await page.goto(url)
  // 개발 탭은 새로고침하지 않고, 빌드는 매 단계 정적 파일을 다른 창에서 다시 연다.
  async function inspectTabs(tab,action,mode,summary) {
    const files=summary.tree.map(f=>f.path).sort()
    const folders=new Set([''])
    for (const file of files) {
      const parts=file.split('/')
      for (let i=1;i<parts.length;i++) folders.add(parts.slice(0,i).join('/'))
    }
    const expected=[...folders].sort()
    const id=action+'-'+mode
    const tabs=tab.getByRole('tab')
    await tabs.nth(1).click()
    const chart=tab.locator('svg[data-diagram="folders"]')
    await chart.waitFor()
    await tab.waitForFunction(paths=>{
      const shown=[...document.querySelectorAll('svg[data-diagram="folders"] g[data-folder-path]')]
      return JSON.stringify(shown.map(g=>g.dataset.folderPath).sort())===JSON.stringify(paths)
    },expected)
    const names=await chart.locator('g[data-folder-path]').evaluateAll(rows=>rows.map(row=>row.dataset.folderPath).sort())
    assert.deepEqual(names,expected)
    const edges=await chart.locator('path[data-child]').evaluateAll(rows=>rows.map(row=>[row.dataset.child,row.dataset.parent]))
    const parents=expected.filter(Boolean).map(name=>[name,name.split('/').slice(0,-1).join('/')])
    assert.deepEqual(edges.sort(),parents.sort())
    await tab.screenshot({path:path.join(run,id+'-2.png'),fullPage:true})

    await tabs.nth(4).click()
    const tree=tab.getByRole('tree')
    await tree.waitFor()
    await tab.waitForFunction(size=>document.querySelector('.project-tree-heading p')?.innerText.includes(String(size)),files.length)
    const selected=tree.locator('[aria-selected="true"]')
    const details=tab.locator('.project-file')
    const focused=await selected.getAttribute('data-path')
    assert.ok(folders.has(focused) || files.includes(focused),id)
    assert.equal(await details.locator('.project-crumbs').textContent(),['PnJ',...focused.split('/').filter(Boolean)].join(' › '))
    assert.equal(await details.locator('h3').textContent(),focused.split('/').at(-1)||'PnJ')
    if (mode==='dev' && action==='restore') assert.notEqual(focused,'frontend/tests/098_renamed.mjs')
    if (mode==='dev' && action==='rename-file') {
      // 이전 단계에서 선택한 파일을 지워도 이웃 가지의 펼침은 유지된다.
      assert.equal(await tree.locator('[data-path="backend"]').getAttribute('aria-expanded'),'true')
    }
    // 사라진 항목이 자동 재선택되는지 확인하는 구간에는 다른 클릭으로 선택을 덮지 않는다.
    const keepSelection=mode==='dev' && action==='rename-folder'
    if (!keepSelection) await tab.getByRole('button',{name:'모두 펼치기',exact:true}).click()
    const paths=await tree.locator('[role=treeitem]').evaluateAll(rows=>rows.map(row=>row.dataset.path).sort())
    assert.deepEqual(paths,[...files,...expected].sort())
    const target=summary.tree.find(f=>f.path.includes('098_') || f.path.includes('/Seoul/')) || summary.tree.find(f=>f.path.endsWith('_004_main.py'))
    if (!keepSelection) {
      await tree.locator('[data-path="'+target.path+'"]').click()
      assert.equal(await selected.getAttribute('data-path'),target.path)
      assert.equal(await details.locator('p').first().textContent(),target.ko)
      assert.equal(await details.locator('.project-crumbs').textContent(),['PnJ',...target.path.split('/')].join(' › '))
    }
    await tab.screenshot({path:path.join(run,id+'-5.png'),fullPage:true})
    evidence.screens.push({action,mode,at:summary.generatedAt,folders:names,edges,files,focused,selected:await selected.getAttribute('data-path')})
  }
  const verify=async (action,count,serverCount,readiness='unknown',expectedFile='',show=false)=>{
    const testPath=expectedFile.includes('tests/')
    await page.waitForFunction(([web,api,expected,expectedFile])=>{
      const text=document.querySelector('#status')?.textContent
      if (!text) return false
      const content=JSON.parse(text)
      const total=id=>content.folders.find(group=>group.id===id)?.count
      return total('frontend')===web && total('backend')===api && content.readiness===expected &&
        (content.tree.find(row=>row.path.includes('098_')||row.path.includes('/Seoul/'))?.path||'')===expectedFile
    }, [count,serverCount,readiness,expectedFile],{timeout:10000})
    const live=JSON.parse(await page.locator('#status').textContent())
    assert.equal(live.deployed,'unknown')
    assert.deepEqual(live.folders.map(group=>group.id),testPath?['frontend','backend','tests']:['frontend','backend'])
    assert.doesNotMatch(JSON.stringify(live),/private|unknown\/|\.env|\.verification|TOKEN|api_key|dump\.|secret|raw\.|PNJ_FAKE_KEY|outside|[A-Z]:[\\/]|\.sqlite3|hidden\.log|888_logs|_002_accounts/)
    assert.ok(live.tree.every(f=>Object.keys(f).sort().join(',')==='en,kind,ko,path'))
    assert.equal(live.tree.length,new Set(live.tree.map(item=>item.path)).size)
    await build({...config,plugins:[publicSummary()]})
    const dist=path.join(root,'dist')
    for (const file of await readdir(dist,{recursive:true,withFileTypes:true})) {
      if (!file.isFile()) continue
      assert.ok(!file.name.endsWith('.map'))
      const data=await readFile(path.join(file.parentPath,file.name),'utf8')
      assert.ok(!data.includes(sentinel) && !data.includes(run))
    }
    const output=JSON.parse(await readFile(path.join(dist,'project-summary.json'),'utf8'))
    assert.deepEqual(output.folders,live.folders)
    assert.deepEqual(output.tree,live.tree)
    assert.equal(output.readiness,readiness)
    assert.equal(output.deployed,'unknown')
    evidence.changes.push({action,count,serverCount,readiness,expectedFile,treeMatch:true})
    if (show) {
      await inspectTabs(page,action,'dev',live)
      const built=await preview({...config,preview:{host:'127.0.0.1',port:0}})
      const next=await browser.newPage()
      try {
        watchPage(next)
        await next.goto(built.resolvedUrls.local[0])
        await next.waitForFunction(()=>document.querySelector('#status')?.textContent)
        assert.deepEqual(JSON.parse(await next.locator('#status').textContent()),output)
        await inspectTabs(next,action,'built',output)
      } finally {
        await next.close()
        await built.close()
      }
    }
  }
  await verify('initial',2,1)
  const html=await page.content()
  assert.ok(!html.includes(sentinel))
  assert.equal((await fetch(url+'project-summary.json',{method:'POST'})).status,405)
  assert.equal((await fetch(url+'299_public_summary.mjs?raw')).status,403)
  const file=path.join(main,'098_view.js')
  const moved=path.join(server,'_098_feature.py')
  await writeFile(file,'// mock')
  await verify('add',3,1,'unknown','frontend/src/098_view.js')
  const renamed=path.join(main,'098_rename.js')
  await rename(file,renamed)
  await verify('rename',3,1,'unknown','frontend/src/098_rename.js')
  await rename(renamed,moved)
  await verify('move',2,2,'unknown','backend/_098_feature.py')
  await rename(moved,path.join(outside,'archived.py'))
  await verify('remove',2,1)
  // 비어 있던 승인 이미지 폴더의 첫 파일 추가도 별개 변경 없이 감지되어야 한다.
  const stage=(id,name='')=>verify(id,2,1,'unknown',name,true)
  await stage('base')
  const background=path.join(seoul,'Seoul-day.webp')
  await copyFile(new URL('../src/images/Seoul/Seoul-day.webp',import.meta.url),background)
  await stage('add-first','frontend/src/images/Seoul/Seoul-day.webp')
  await rename(background,path.join(outside,'removed.webp'))
  await stage('remove-last')
  // 첫 파일 추가부터 같은 경로 복원과 다른 tests 가지로의 이동, 마지막 가지 제거까지 비교한다.
  const uiTests=path.join(root,'tests')
  const tests=path.join(site,'tests')
  const before=path.join(uiTests,'098_first.mjs')
  const after=path.join(uiTests,'098_renamed.mjs')
  await mkdir(uiTests)
  await writeFile(before,'// synthetic')
  await stage('add-file','frontend/tests/098_first.mjs')
  await rename(before,after)
  await stage('rename-file','frontend/tests/098_renamed.mjs')
  await rename(uiTests,path.join(root,'unlisted'))
  await stage('rename-folder')
  await rename(path.join(root,'unlisted'),uiTests)
  await stage('restore','frontend/tests/098_renamed.mjs')
  await rename(uiTests,tests)
  await rename(path.join(tests,path.basename(after)),path.join(tests,'_098_test_visit.py'))
  await stage('move-folder','tests/_098_test_visit.py')
  // 격리 사본의 공개 루트에서 제거하고 원본과 무관한 시험용 파일도 바깥에 보관한다.
  await rename(tests,path.join(outside,'retired'))
  await stage('remove-folder')
  // 통제한 증빙만 사용한다. 실제 운영의 성공 건수나 배포 기록으로 집계하지 않는다.
  const checks=Object.fromEntries(Object.keys(summarize(site).checks).map(id=>[id,'pass']))
  const register=async ()=>{
    await writeFile(path.join(proofs,'app.json'),JSON.stringify({checks}))
    await writeFile(path.join(proofs,'unit.txt'),'2 passed, 1 warning in 0.1s')
    await writeFile(path.join(proofs,'build.txt'),'✓ built in 500ms')
    await writeFile(path.join(proofs,'lint.txt'),'> eslint .')
    const paths={tests:'unit.txt',research:'unit.txt',build:'build.txt',lint:'lint.txt'}
    record(site,Object.keys(checks).map(id=>id+'='+(paths[id]??'app.json')))
    const summary=summarize(site)
    evidence.states.push({check:summary.checks.target.state,readiness:summary.readiness,deployed:summary.deployed})
    assert.equal(summary.deployed,'unknown')
    return summary
  }
  assert.equal((await register()).readiness,'pass')
  await verify('controlled pass',2,1,'pass')
  const expired=summarize(site,false,Date.now()+31*86400000)
  assert.equal(expired.readiness,'stale')
  assert.equal(expired.checks.tests.reason,'age')
  assert.equal(expired.state,'pass')
  for (const state of ['fail','unknown','na']) {
    checks.target=state
    const current=await register()
    assert.equal(current.checks.target.state,state)
    assert.equal(current.readiness,state==='fail'?'fail':'unknown')
  }
  checks.target='pass'
  assert.equal((await register()).readiness,'pass')
  await writeFile(path.join(server,'_004_main.py'),'# changed')
  await verify('source changed',2,1,'stale')
  assert.equal(summarize(site).checks.backend.reason,'source')
  assert.equal(summarize(site).checks.frontend.state,'pass')
  await register()
  await verify('recheck',2,1,'pass')
  await writeFile(path.join(proofs,'app.json'),'{}')
  assert.equal(summarize(site).readiness,'stale')
  assert.equal(summarize(site).checks.db.reason,'proof')
  await rename(path.join(proofs,'summary','checks.json'),path.join(outside,'checks.json'))
  assert.equal(summarize(site).readiness,'unknown')
  assert.deepEqual(errors,[])
  await writeFile(path.join(run,'result.json'),JSON.stringify(evidence,null,2))
  console.log(JSON.stringify(evidence))
} finally {
  await browser?.close()
  await dev.close()
}
