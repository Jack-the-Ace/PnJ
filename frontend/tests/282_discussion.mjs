// [수업 기반] 01_Python/01_basic.py 69~83행의 목록과 사전.
// [PnJ 적용] 격리 여행의 별도 대화에서만 응답과 문맥을 수집하고 DOM과 대조한다.
import path from 'node:path'
import assert from 'node:assert/strict'
import process from 'node:process'
import {writeFile} from 'node:fs/promises'

export async function checkDialogue(page,run){
  const prior=process.argv.includes('--original-chat')
  const original=['밸런스 게임','옆자리가 늘 비어 있기','이 대화 말고.... 혹시 와인에 대해서 좀 아니?','와인에 대해서 좀 아냐고...','와인을 사고 싶은데 달고 맛있는 저가형 와인 추천가능해?','방금 말한 그대로야..']
  const record={prior,turns:[],requests:[],layout:[]}
  const dump=()=>writeFile(path.join(run,'followup.json'),JSON.stringify(record,null,2))
  const dialog=page.locator('.companion-dialog[open]')
  const start=page.locator('button.trip-social')
  const shot=name=>page.screenshot({path:path.join(run,name+'.png')})
  const receive=r=>{if(new URL(r.url()).pathname.startsWith('/api/'))record.requests.push(new URL(r.url()).pathname)}
  for(const [width,height] of [[1366,768],[390,844],[320,700],[1920,1080]]){
    await page.setViewportSize({width,height})
    await start.waitFor()
    await page.waitForTimeout(250)
    await shot('entry-'+width)
    if(!prior){
      assert.equal(await page.locator('.trip-shortcuts .trip-social').count(),0)
      const face=page.locator('.companion-launch :is(.trip-present,.companion-face):visible').first()
      const b=await start.boundingBox(),f=await face.boundingBox()
      assert.ok(f && f.x>b.x+b.width && b.height>=44)
      assert.equal(await page.getByRole('button',{name:/수다 열기/}).count(),1)
      assert.equal(await page.locator('.trip-shortcuts .trip-amend:visible').count(),1)
    }
    await start.focus()
    await start.press('Enter')
    await dialog.locator('textarea').waitFor()
    assert.equal(await page.locator('dialog[open]').count(),1)
    const box=await start.boundingBox()
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
    record.layout.push({width,box,overflow})
    page.on('request',receive)
    const extras=[
      ['밸런스 게임','이거 말고 혹시 사진 찍는 법도 알아?'],
      ['밸런스 게임','이제 그만하자'],
      ['와인에 대해 좀 아냐고...','달고 저렴한 걸로. 자세한 건 몰라','1만원 정도면 돼','아니, 2만원까지 가능해. 단 건 여전히 좋아','그 조건으로','질문 더 하지 말고 있는 조건에서 추천해줘','와인 말고 사진 얘기하자','밤에 찍으면 왜 흔들리지?'],
      ['선물용으로 가볍고 저렴한 기념품이 좋아','방금 말한 그대로야..'],
      ['도심에 숙박 가능한 저렴한 호텔을 찾는 방법은?','비빔밥 잘하는 한식당 고르는 팁 좀 알려줘','아이들이 체험할 수 있는 박물관을 고르는 방법은?'],
      ['여행하면서 고깃집 한 군데 더 갈까 하다가 말았어','내일 카페 하나 넣어 줘'],
    ]
    for(const [i,series] of [original,original.slice(2),...(prior?[]:extras)].entries()){
      await dialog.locator('.companion-reset').click()
      for(const [turn,text] of series.entries()){
        const input=dialog.locator('textarea')
        await input.fill(text)
        const begin=Date.now()
        const [resp]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/companion')),input.press('Enter')])
        const answer=await resp.json()
        const line=dialog.locator('.companion-answer').nth(turn+1).locator('p')
        await line.waitFor()
        assert.equal(await line.textContent(),answer.message)
        record.turns.push({width,series:i,turn,text,before:resp.request().postDataJSON().context,answer,ms:Date.now()-begin})
        await dump()
        if(!prior){
          if(i<2 && turn===series.length-1)assert.match(answer.message,/저렴.*달콤.*당도/)
          if(i===2&&turn===1)assert.match(answer.message,/사진/)
          if(i===3&&turn===1)assert.equal(answer.context.round,-1)
          if(i===4&&turn===5)assert.match(answer.message,/2만원.*달콤/)
          if(i===4&&turn===7)assert.match(answer.message,/셔터/)
          if(i===5&&turn===1)assert.match(answer.message,/선물.*가볍.*저렴/)
          if(i===6){
            assert.equal(answer.context.model_used,process.env.PNJ_TOPIC_MODEL!=='off')
            if(turn===2)await shot(width+'-model')
          }
          if(i===7)assert.equal(!!answer.draft,turn===1)
        }
        if(!i&&[2,3,4,5].includes(turn))await shot(width+'-turn'+(turn+1))
      }
    }
    if(!prior){
      await dialog.locator('.companion-handoff').click()
      const draft=page.locator('dialog.trip-editor textarea')
      await draft.waitFor()
      assert.equal(await draft.inputValue(),'내일 카페 하나 넣어 줘')
      await shot(width+'-handoff')
      await page.keyboard.press('Escape')
      await draft.waitFor({state:'hidden'})
      await start.click()
      await dialog.waitFor()
    }
    page.off('request',receive)
    await page.keyboard.press('Escape')
    await dialog.waitFor({state:'hidden'})
    if(!prior){
      await page.waitForFunction(()=>document.activeElement.matches('.trip-social'))
      assert.ok(overflow<=1)
    }
  }
  if(!prior){
    // 1366×768에서 200% 확대에 대응하는 CSS 영역과 짧은 가로 화면도 점검한다.
    record.resize=[]
    await page.emulateMedia({reducedMotion:'reduce'})
    await page.locator('.proof-language').click()
    await page.getByRole('button',{name:/Open Chat with/}).waitFor()
    for(const [width,height] of [[683,384],[390,360],[844,390],[320,700]]){
      await page.setViewportSize({width,height})
      await start.click()
      await dialog.locator('textarea').waitFor()
      await page.waitForTimeout(190)
      const sizes=await dialog.evaluate(d=>[d,d.querySelector('textarea'),d.querySelector('.companion-send'),d.querySelector('.companion-close')].map(node=>{
        const {x,y,width,height}=node.getBoundingClientRect()
        return {x,y,width,height,overflow:node.scrollWidth-node.clientWidth}
      }))
      record.resize.push({width,height,sizes})
      await dump()
      await shot(width+'-reflow')
      assert.ok(sizes.every(b=>b.x>=-1&&b.x+b.width<=width+1&&b.y>=-1&&b.y+b.height<=height+1))
      await page.keyboard.press('Escape')
      await dialog.waitFor({state:'hidden'})
    }
    await page.locator('.proof-language').click()
  }
  assert.equal(record.requests.filter(k=>k!=='/api/companion').length,0)
  await dump()
}