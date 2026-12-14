/**
 * 035 검수 흐름을 참고해 109의 파일 저장·복원·주체/시점 추가·익명 평정을 격리 브라우저에서 확인한다.
 * 기본은 108, --v2는 120, --v3는 129의 개정 연습지다. 합성 입력만 쓰고 사람 정답 파일은 만들지 않는다.
 * --previous-drafts를 추가하면 보존해 둔 120 초안의 상태 표시만 네트워크 차단 탭에서 확인한다.
 */
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = fileURLToPath(new URL('../../', import.meta.url))
const study = path.join(root, 'data/processed/phase11-extra/human-v1/review.html')
const practice = process.argv.includes('--v2')
const revised = process.argv.includes('--v3')
const captures = path.join(root, '.verification', revised ? 'phase11-qu/practice' : practice ? 'phase11-kp/practice' : 'phase11-extra')
await mkdir(captures, { recursive: true })
let browser
for (const channel of ['chrome', 'msedge']) {
  try { browser = await chromium.launch({channel}); break } catch { /* 다음 설치 브라우저를 확인한다. */ }
}
assert.ok(browser, '설치한 Chromium 브라우저가 필요해요.')
try {
  for (const [name, width, height] of [['desktop', 1280, 840], ['mobile', 390, 844]]) {
    const mobile = revised && name === 'mobile'
    const ctx = await browser.newContext({ viewport:{width,height}, offline:true, isMobile:mobile, hasTouch:mobile })
    if(revised) console.log(name+' · Chromium '+browser.version()+' · '+width+'×'+height)
    const page = await ctx.newPage()
    if (revised || practice) {
      if (revised) await checkRevised(page, name)
      else await checkPractice(page, name)
      await ctx.close()
      continue
    }
    await page.goto(pathToFileURL(study).href)
    assert.equal(await page.locator('blockquote').count(), 1)
    await page.getByLabel('주체', {exact:true}).selectOption('불명확')
    await page.getByLabel('시점', {exact:true}).selectOption('불명확')
    await page.getByLabel('미확인', {exact:true}).fill('브라우저 복원 시험용 문자열')
    await page.getByRole('button',{name:'주체·시점 묶음 추가'}).click()
    assert.equal(await page.locator('fieldset').count(),2)
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button',{name:'초안 저장'}).click()
    const stream = await (await downloadPromise).createReadStream()
    const chunks=[]
    for await (const chunk of stream) chunks.push(chunk)
    await page.reload()
    await page.locator('#file').setInputFiles({name:'fixture.json', mimeType:'application/json', buffer:Buffer.concat(chunks)})
    await page.getByText('저장한 위치에서 이어서 작성할 수 있어요.').waitFor()
    assert.equal(await page.getByLabel('미확인',{exact:true}).first().inputValue(),'브라우저 복원 시험용 문자열')
    await page.getByRole('button',{name:'다음',exact:true}).click()
    await page.getByRole('heading',{name:'발화 2'}).waitFor()
    await page.getByLabel('검수 종류').selectOption('empathy')
    assert.equal(await page.locator('section select').count(),14)
    assert.equal(await page.locator('input[type=checkbox]').isDisabled(),true)
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await page.screenshot({path:path.join(captures,'review-'+name+'.png'),fullPage:true})
    await ctx.close()
  }
  console.log(revised ? '129 PC·모바일, 조건별 대상·중복 확인·선택 입력·평점 분모·기존 판본 분리 통과' :
    practice ? '연습지 PC·모바일, 임시 저장, 초안 검증, 보류·이동, 평점 및 제안 분리 통과' :
    '검수지 PC·모바일, 네트워크 차단, 익명 두 답변, 초안 복원 및 화면 폭 통과')
} finally {
  await browser.close()
}

// 파일을 디스크나 검수실에 제출하지 않고 다운로드 스트림의 연습용 데이터만 대조한다.
async function download(page, label) {
  const pending = page.waitForEvent('download')
  await page.getByRole('button', {name:label, exact:true}).click()
  const file = await pending
  const chunks=[]
  for await (const chunk of await file.createReadStream()) chunks.push(chunk)
  return JSON.parse(Buffer.concat(chunks).toString())
}

async function checkPractice(page, name) {
  const errors=[]
  page.setDefaultTimeout(6500)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push('외부 연결')})
  page.on('dialog',dialog=>dialog.accept())
  const control=id=>page.locator('#'+id)
  const openFile=async obj=>control('file').setInputFiles({
    name:'practice.json', mimeType:'application/json', buffer:Buffer.from(JSON.stringify(obj))
  })
  const fits=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth && innerWidth===visualViewport.width))
  const check=async sel=>page.locator(sel).locator('..').click()
  await page.goto(pathToFileURL(path.join(root,'research/120_practice.html')).href)
  await page.locator('nav button').first().waitFor()
  await fits()
  assert.ok(await control('finish').isDisabled())
  await page.screenshot({path:path.join(captures,name+'-intent.png')})
  assert.equal(await page.evaluate(()=>sessionStorage.length),0)
  await control('find').click()
  assert.ok(await page.locator('.who select').first().evaluate(el=>el===document.activeElement))
  await control('autosave').check()
  await page.getByLabel('누구의 이야기인가요?',{exact:true}).selectOption('self')
  await page.getByLabel('언제의 이야기인가요?',{exact:true}).selectOption('present')
  await page.getByLabel('조건이 누구에게 필요한가요?',{exact:true}).selectOption('companion')
  await check('input[name="0-mood"][value=described]')
  const chips=page.locator('.entry:visible').first().locator('.choice')
  await chips.nth(1).click()
  await chips.nth(3).click()
  await page.locator('.entry:visible').last().locator('textarea').fill('연습용 추론')
  await control('find').click()
  assert.equal(await page.evaluate(()=>document.activeElement.name),'0-wish')
  await check('input[name="0-wish"][value=unclear]')
  await page.getByText('남은 빈칸은', {exact:false}).first().click()
  await page.getByText('＋ 다른 사람이나 다른 때의 이야기 추가').click()
  assert.ok(await control('finish').isDisabled())
  await page.reload()
  await page.getByText('이 탭의 임시 저장을 불러왔어요.').waitFor()
  assert.equal(await page.locator('#card section').count(),2)
  await page.getByText('이 이야기 삭제').last().click()
  assert.ok(await control('finish').isEnabled())
  await control('finish').click()
  await control('hold').click()
  assert.equal(await control('tally').textContent(),'미작성 1 · 작성 중 0 · 보류 1')
  await control('jump').click()
  assert.equal(await control('hold').textContent(),'보류 풀기')
  await control('hold').click()
  await fits()
  await page.screenshot({path:path.join(captures,name+'-ratings.png'),fullPage:true})
  for (const row of await page.locator('.rubric').all()) await row.locator('.choice').nth(2).click()
  assert.equal(await page.locator('.rubric input:checked').count(),14)
  assert.ok(await control('finish').isDisabled())
  for (const sel of await page.locator('.answers select').all()) await sel.selectOption('first')
  await check('input[name=preferred][value=neither]')
  await page.getByText('더 어울리는 답을 직접 써 보기',{exact:false}).click()
  await page.getByLabel('직접 제안하는 답변').fill('연습용 개선 제안')
  const suggestions=await download(page,'제안만 따로 저장')
  assert.deepEqual(suggestions.suggestions,{first:'연습용 개선 제안'})
  await control('finish').click()
  const obj=await download(page,'초안 저장')
  assert.equal(obj.index,2)
  assert.equal(obj.trainingAllowed,false)
  assert.equal(obj.practiceOnly,true)
  assert.equal(obj.cases.walk.status,'done')
  const entry=obj.cases.walk.people[0]
  assert.deepEqual(entry.values.mood.direct.tags,['피곤함','아쉬움'])
  assert.equal(entry.values.mood.inferred.text,'연습용 추론')
  assert.equal(entry.target,'companion')
  assert.equal(entry.values.wish.mode,'unclear')
  assert.equal(entry.values.ask.mode,'notMentioned')
  assert.equal(obj.cases.first.choice,'neither')
  assert.equal(obj.cases.first.status,'done')
  assert.equal(JSON.stringify(obj).includes('연습용 개선 제안'),false)
  await control('autosave').uncheck()
  assert.equal(await page.evaluate(()=>sessionStorage.length),0)
  await page.reload()
  await page.locator('nav button').first().waitFor()
  await openFile(obj)
  await page.getByText('초안을 불러왔어요.',{exact:false}).waitFor()
  assert.equal(await control('count').textContent(),'완료 2 / 3')
  const forged=structuredClone(obj)
  forged.cases.first.scores.A.tone=6
  for (const invalid of [ {...obj,version:'v1'}, {...obj,formHash:'wrong'}, suggestions, {...obj,cases:{}}, forged ]) {
    await openFile(invalid)
    await page.getByText('유효한 초안이 아니에요.',{exact:false}).waitFor()
    assert.equal(await control('count').textContent(),'완료 2 / 3')
    await control('prev').click()
    await control('next').click()
  }
  await control('prev').click()
  await page.locator('.rubric').first().locator('.choice').first().click()
  assert.equal(await control('count').textContent(),'완료 1 / 3')
  await control('finish').click()
  for (const row of await page.locator('.rubric').all()) await row.locator('.choice').nth(4).click()
  for (const sel of await page.locator('.answers select').all()) await sel.selectOption('similar')
  await control('find').click()
  assert.equal(await page.evaluate(()=>document.activeElement.name),'preferred')
  await check('input[name=preferred][value=both]')
  await control('finish').click()
  assert.equal(await control('count').textContent(),'완료 3 / 3')
  assert.ok(await control('jump').isDisabled())
  await fits()
  assert.deepEqual(errors,[])
}

// 129는 한 이야기의 부탁한 사람과 각 조건의 적용 대상을 다르게 저장할 수 있어야 한다.
// 모든 캡처는 합성 연습 중에만 남긴다. 이전 판본의 개인 파일을 여는 검사는 맨 마지막에 별도 진행한다.
async function checkRevised(page,name) {
  page.setDefaultTimeout(6000)
  const errors=[]
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push('외부 연결')})
  page.on('pageerror',e=>errors.push(e.name))
  let approve=true
  page.on('dialog',d=>approve?d.accept():d.dismiss())
  const id=k=>page.locator('#'+k)
  const action=label=>page.getByRole('button',{name:label,exact:true}).click()
  const pick=(key,val)=>page.locator('input[name="'+key+'"][value="'+val+'"]').locator('..').click()
  const title=s=>page.locator('summary').filter({hasText:s}).first().click()
  const fits=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  const shot=async s=>{
    await fits()
    await page.screenshot({path:path.join(captures,name+'-'+s+'.png')})
  }
  const open=async data=>id('file').setInputFiles({name:'demo.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))})
  await page.goto(pathToFileURL(path.join(root,'research/129_practice.html')).href)
  await page.locator('nav button').first().waitFor()
  await shot('intent')
  assert.equal(await page.evaluate(()=>sessionStorage.length),0)
  const targets=page.getByLabel('이 조건이 누구에게 필요한가요?',{exact:true})
  assert.equal(await targets.count(),0)
  await id('find').click()
  const actor=page.getByLabel('누구의 이야기인가요?',{exact:true}).first()
  assert.ok(await actor.evaluate(el=>el===document.activeElement))
  await actor.selectOption('self')
  await page.getByLabel('언제의 이야기인가요?',{exact:true}).selectOption('present')
  await pick('0-mood','fill')
  const mood=page.locator('.entry').first()
  await mood.locator('.editor').first().locator('.pill').nth(1).click()
  await mood.locator('.editor').first().locator('.pill').nth(2).click()
  await mood.locator('textarea').last().fill('피곤함')
  assert.ok((await id('warning-0').innerText()).includes('양쪽'))
  await pick('0-wish','unsure')
  assert.equal(await targets.count(),0)
  await title('조건이나 계획 변경')
  await pick('0-must','fill')
  await page.getByLabel('조건 1의 내용').fill('접근 가능한 객석')
  const levels=page.getByLabel('어떻게 알 수 있나요?',{exact:true})
  await levels.first().selectOption('direct')
  await targets.first().selectOption('companion')
  await action('＋ 이 항목에 조건 추가')
  await page.getByLabel('조건 2의 내용').fill('기차 시각')
  await levels.nth(1).selectOption('direct')
  await targets.nth(1).selectOption('self')
  await page.locator('.condition').first().scrollIntoViewIfNeeded()
  await shot('conditions')
  await title('모호한 부분')
  await page.getByLabel('현재 말에서 확실하지 않은 부분',{exact:true}).fill('연극 종료 시각')
  await page.getByLabel('AI가 추가로 물어보면 좋을 질문',{exact:true}).fill('몇 시 공연인가요?')
  await id('cache').check()
  await action('남은 빈칸은 ‘언급 없음’으로 표시')
  await action('＋ 다른 사람이나 다른 때의 이야기 추가')
  assert.ok(await id('finish').isDisabled())
  await page.reload()
  await page.getByText('이 탭의 임시 저장을 불러왔어요.').waitFor()
  assert.equal(await page.locator('section').count(),2)
  await page.getByText('이 이야기 삭제').last().click()
  assert.equal(await targets.count(),2)
  approve=false
  await id('finish').click()
  assert.equal(await id('count').textContent(),'완료 0 / 3')
  approve=true
  await id('finish').click()
  await id('hold').click()
  assert.ok((await id('status').textContent()).includes('보류 1'))
  await id('jump').click()
  assert.equal(await id('hold').textContent(),'보류 풀기')
  await id('hold').click()
  await page.locator('.prompt').evaluate(el=>el.scrollIntoView())
  await shot('ratings')
  for (const [index,row] of (await page.locator('.rating').all()).entries()){
    await row.locator('.pill').nth(index===0?5:index===1?0:3).click()
  }
  for(const sel of await page.locator('#page select').all())await sel.selectOption('first')
  await id('find').click()
  assert.equal(await page.evaluate(()=>document.activeElement.name),'choice')
  await pick('choice','neither')
  await title('이번 문항 평균')
  assert.match(await id('average-A').textContent(),/4\.00점.*6개.*1개/)
  assert.match(await id('average-B').textContent(),/3\.57점.*7개.*0개/)
  await title('직접 답변 제안')
  await page.getByLabel('더 어울리는 답').fill('제안 저장 시험')
  const suggestion=await download(page,'제안만 따로 저장')
  assert.deepEqual(suggestion.suggestions,{camera:'제안 저장 시험'})
  await id('finish').click()
  const obj=await download(page,'초안 저장')
  assert.equal(obj.practiceOnly,true)
  assert.equal(obj.trainingAllowed,false)
  assert.equal(obj.cases.camera.scores.A.feeling,'na')
  assert.equal(obj.cases.camera.choice,'neither')
  assert.equal(obj.cases.wheels.stories.length,1)
  const story=obj.cases.wheels.stories[0]
  assert.equal(story.subject,'self')
  assert.deepEqual(story.values.must.items.map(c=>c.target),['companion','self'])
  assert.deepEqual(story.values.mood.direct.tags,['피곤함','설렘'])
  assert.equal(story.values.mood.inferred.text,'피곤함')
  assert.equal(obj.cases.wheels.question,'몇 시 공연인가요?')
  assert.equal(obj.cases.wheels.unknown,'연극 종료 시각')
  assert.equal(JSON.stringify(obj).includes('제안 저장 시험'),false)
  await id('cache').uncheck()
  assert.equal(await page.evaluate(()=>sessionStorage.length),0)
  await page.reload()
  await page.locator('nav button').first().waitFor()
  await open(obj)
  await page.getByText('초안을 불러왔어요.',{exact:false}).waitFor()
  const bad=structuredClone(obj)
  bad.cases.camera.scores.A.tone='na'
  for(const invalid of [bad,{...obj,version:'v1'}, {...obj,formHash:'wrong'},suggestion]){
    await open(invalid)
    await page.getByText('올바른 초안이 아니에요.',{exact:false}).waitFor()
    assert.equal(await id('count').textContent(),'완료 2 / 3')
    await id('back').click()
    await id('next').click()
  }
  for(const row of await page.locator('.rating').all())await row.locator('.pill').first().click()
  for(const sel of await page.locator('#page select').all())await sel.selectOption('similar')
  await pick('choice','unsure')
  await id('finish').click()
  assert.equal(await id('count').textContent(),'완료 3 / 3')
  assert.ok(await id('jump').isDisabled())
  if(process.argv.includes('--previous-drafts')){
    for(const [file,status] of [['complete','완료 3 / 3 · 첫 문항 완료 · 이야기 2개'],['writing','완료 2 / 3 · 첫 문항 작성 중 · 이야기 2개']]){
      await id('file').setInputFiles(path.join(root,'.verification/phase11-qu/private',file+'.json'))
      await id('legacy').waitFor()
      assert.equal(await id('old-status').textContent(),status)
      await id('close').click()
      await page.waitForFunction(()=>document.getElementById('old-data').textContent==='')
      assert.equal(await id('count').textContent(),'완료 3 / 3')
    }
    console.log(name+' · 120의 두 연습 파일 상태 일치 및 새 판본 초안 독립성 확인')
  }else{
    const demo={study:'human-v2-practice',version:'2026-12-14.1',practiceOnly:true,trainingAllowed:false,
      formHash:'8ec88adc0379a971c02a015aafa49f2cd7fbc99501bca49d3a17e2ef49e98d75',
      cases:{walk:{people:[{}],status:'held'},first:{status:'blank'},time:{status:'blank'}}}
    await open(demo)
    await id('legacy').waitFor()
    assert.equal(await id('old-status').textContent(),'완료 0 / 3 · 첫 문항 보류 · 이야기 1개')
    await id('close').click()
  }
  await fits()
  assert.deepEqual(errors,[])
}
