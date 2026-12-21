// 역할: 014의 격리 앱에서 화면별 노출 글자 수와 넘침, 친구 변경 및 설명 열기를 비교한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 조건별 목록 순회.
// [PnJ 적용] 합성 계정의 화면에서 수치만 모은다. 로그인 값·대화·DB 내용은 기록하지 않는다.
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { change } from './220_friend_chat.mjs'

export function finishCheck(run) {
  const rows=[]
  const previous=process.argv.includes('--day-before')
  async function measure(page,key) {
    const initial=page.viewportSize()
    for (const [width,height] of [[1366,768],[390,844],[320,700],[740,360]]) {
      await page.setViewportSize({width,height})
      await page.evaluate(async()=>{
        window.scrollTo(0,0)
        await document.fonts.ready
        await Promise.all([...document.querySelectorAll('main img:not([hidden])')].map(img=>img.decode().catch(()=>{})))
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))
      })
      const row=await page.evaluate(()=>{
        const root=document.documentElement
        const main=document.querySelector('main')
        const change=main.querySelector('.friend-opener > span:last-child,.friend-setting > button.btn.secondary')
        const rect=change?.getBoundingClientRect()
        return {overflow:root.scrollWidth-innerWidth,height:root.scrollHeight,
          letters:main.innerText.replace(/\s/g,'').length,
          change:change && {width:rect.width,height:rect.height,fill:getComputedStyle(change).backgroundColor,
            ink:getComputedStyle(change).color}}
      })
      rows.push({key,width,...row})
      await page.screenshot({path:path.join(run,key+'-'+width+'.png'),fullPage:true,animations:'disabled'})
      await writeFile(path.join(run,'layout.json'),JSON.stringify(rows,null,2))
      if(!previous) assert.equal(row.overflow,0,key+' '+width)
      if(!previous && key==='travel'){
        assert.ok(row.change.height>=44)
        assert.equal(row.change.ink,'rgb(255, 255, 255)')
      }
    }
    await page.setViewportSize(initial)
    if(!previous && key==='profile'){
      const descriptions=page.locator('[data-trait] summary')
      assert.equal(await descriptions.count(),12)
      for(const row of await descriptions.all()){
        const info=row.locator('..').locator('p')
        assert.equal(await info.isVisible(),false)
        await row.press('Enter')
        assert.ok(await info.isVisible())
        await row.press('Space')
        assert.equal(await info.isVisible(),false)
      }
    }
  }
  measure.checkRoutes=async(page,origin)=>{
    for (const [key,selector] of Object.entries({
      me:'.member-editor #member-mbti',plans:'.saved-trips',mind:'#mind-privacy',tourism:'.tourism-page',
      recommend:'.rec-page',courses:'.trip-page',travel:'.friend-greeting'
    })) {
      await page.goto(origin+'/#'+key)
      await page.locator(selector).first().waitFor()
      if(key==='travel'){
        if (!await page.locator('.chat-avatar[data-friend="min"]').count()) await change(page,'min')
        await page.locator('.chat-avatar[data-friend="min"] .friend-greeting img:not([hidden])').waitFor()
      }
      await measure(page,key)
    }
    if (!previous) {
      // 관리 화면 파일만 통제해도 이전 화면으로 돌아오면 여행 입력 초안이 남아 있어야 한다.
      const tab=await page.context().newPage()
      try {
        await tab.setViewportSize({width:390,height:844})
        await tab.route('**/301_ProjectOverview*',route=>route.abort())
        await tab.goto(origin+'/#travel')
        const draft=tab.locator('#chat-draft')
        await draft.fill('아직 작성 중')
        await tab.locator('.overview-link').click()
        await tab.locator('main .auth-card [role=alert]').waitFor()
        assert.equal(await tab.locator('a[target=_blank][href="#admin"]').count(),1)
        await tab.screenshot({path:path.join(run,'admin-recovery.png'),fullPage:true})
        await tab.locator('main .auth-card button').click()
        await draft.waitFor()
        assert.equal(await draft.inputValue(),'아직 작성 중')
      } finally {
        await tab.close()
      }
    }
    await page.goto(origin+'/#home')
    await page.locator('.travel-home').waitFor()
  }
  return measure
}
