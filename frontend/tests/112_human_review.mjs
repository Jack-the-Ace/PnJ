/**
 * 035 검수 흐름을 참고해 109의 파일 저장·복원·주체/시점 추가·익명 평정을 격리 브라우저에서 확인한다.
 * 입력은 108이 만든 로컬 양식이며 출력은 검증 메시지와 화면이다. 사람 정답 파일은 만들지 않는다.
 */
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = fileURLToPath(new URL('../../', import.meta.url))
const study = path.join(root, 'data/processed/phase11-extra/human-v1/review.html')
const captures = path.join(root, '.verification/phase11-extra')
await mkdir(captures, { recursive: true })
let browser
for (const channel of ['chrome', 'msedge']) {
  try { browser = await chromium.launch({channel}); break } catch { /* 다음 설치 브라우저를 확인한다. */ }
}
assert.ok(browser, '설치한 Chromium 브라우저가 필요해요.')
try {
  for (const [name, width, height] of [['desktop', 1280, 840], ['mobile', 390, 844]]) {
    const ctx = await browser.newContext({ viewport:{width,height}, offline:true })
    const page = await ctx.newPage()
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
  console.log('검수지 PC·모바일, 네트워크 차단, 익명 두 답변, 초안 복원 및 화면 폭 통과')
} finally {
  await browser.close()
}
