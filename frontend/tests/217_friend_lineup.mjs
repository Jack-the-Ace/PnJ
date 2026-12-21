// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·사전, 08/02 조건 분기 94~116행.
// [PnJ 적용] 014의 격리 회원과 215의 선택 창을 받아 실제 전환과 모의 배치를 구분해 기록한다.
import { strict as assert } from 'node:assert'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { build } from 'vite'

const ids = ['yuri','min','mia','jun']
const modal = '.friend-dialog[open]'
const figure = id => '.friend-figure[data-id="'+id+'"]'
const opener = '.friend-setting > button'
const shot = async (p,run,name)=>{
  await p.locator(modal).screenshot({path:path.join(run,name+'.png')})
}

// 머리·발 좌표는 212가 여백을 제외하고 계산한 버튼의 상하단이다.
// 사진과 실루엣은 클릭을 가로채지 않아야 한다. 각 자리와 이름표도 실제 적중 대상을 확인한다.
async function measure(p,active,size,photos) {
  await p.locator('.friend-scene[data-preview="'+active+'"]').waitFor()
  await p.waitForFunction(()=>!document.querySelector('[data-asset="loading"]'))
  const row=await p.locator(modal).evaluate(async el=>{
    await Promise.all([...el.querySelectorAll('img[src]')].map(img=>img.decode()))
    await new Promise(resolve=>requestAnimationFrame(resolve))
    await Promise.all(el.getAnimations({subtree:true}).map(a=>a.finished.catch(()=>{})))
    const scene=el.querySelector('.friend-scene').getBoundingClientRect()
    const frames=[...el.querySelectorAll('.friend-figure')].map(f=>{
      const b=f.getBoundingClientRect()
      const front=f.dataset.seat==='0'
      const hits=(x,y)=>f.contains(document.elementFromPoint(x,y))
      const name=f.querySelector('.figure-name').getBoundingClientRect()
      const clear=[.09,.38,.61].every(y=>hits(b.x+b.width/2,b.y+b.height*y))
      const body=f.querySelector('img')
      const art=(body || f.querySelector('svg')).getBoundingClientRect()
      const portrait=el.querySelector('.friend-choice input[value="'+f.dataset.id+'"]').parentElement.querySelector('img')
      const file=img=>img ? decodeURIComponent(new URL(img.currentSrc).pathname.split('/friends/').at(-1)) : null
      return {id:f.dataset.id,seat:+f.dataset.seat,head:b.top-scene.top,foot:b.bottom-scene.top,
        x:b.left+b.width/2-scene.left,width:b.width,height:b.height,
        image:body?.naturalWidth || 0,asset:f.dataset.asset,clear,
        source:file(body),portrait:file(portrait),naturalHeight:body?.naturalHeight || 0,
        artTop:art.top-scene.top,artHeight:art.height,artWidth:art.width,artLeft:art.left-scene.left,
        focus:f.getAttribute('aria-pressed')==='true',
        name:front || (name.bottom<=scene.bottom && name.left>=scene.left && name.right<=scene.right &&
          hits(name.x+name.width/2,name.y+name.height/2)),
        toe:front || hits(b.x+b.width/2,b.bottom-2)}
    })
    const buttons=[...el.querySelectorAll('.friend-buttons button,.friend-choice,.friend-close')].map(b=>b.getBoundingClientRect())
    return {frames,roster:[...el.querySelectorAll('input')].map(i=>i.value),radio:el.querySelector('input:checked')?.value,
      label:el.querySelector('.scene-label').textContent,dialog:el.getBoundingClientRect().height,
      // 291에서 추가한 바깥 테두리를 빼고 실제 전신이 잘리는 안쪽 경계를 잰다.
      clipBottom:scene.height-parseFloat(getComputedStyle(el.querySelector('.friend-scene')).borderBottomWidth),
      hintSpace:[...el.querySelectorAll('.friend-hint')].reduce((h,p)=>h+p.getBoundingClientRect().height+parseFloat(getComputedStyle(p).marginTop),0),
      height:scene.height,width:scene.width,scroll:el.scrollHeight-el.clientHeight,
      overflow:Math.max(document.documentElement.scrollWidth-innerWidth,el.scrollWidth-el.clientWidth),
      clipped:buttons.some(b=>b.bottom>innerHeight+1||b.top<0||b.width<43||b.height<43)}
  })
  assert.deepEqual(row.roster,ids)
  assert.equal(row.radio,active)
  assert.equal(row.frames.length,4)
  const front=row.frames.find(f=>f.id===active)
  const rear=row.frames.filter(f=>f!==front)
  assert.ok(front.focus && front.seat===0 && rear.every(f=>!f.focus))
  assert.ok(row.overflow===0 && !row.clipped,JSON.stringify(row))
  assert.ok(row.frames.every(f=>f.name && f.clear && f.toe && f.head>=0),JSON.stringify(row))
  assert.deepEqual(row.frames.filter(f=>f.image).map(f=>f.id),Object.keys(photos))
  assert.equal(rear.filter(f=>f.x<front.x).length,1)
  assert.ok(rear.every(f=>f.foot<row.height && f.height<front.height))
  assert.ok(front.head/row.height>=.05 && front.head/row.height<=.08)
  // 서울 루프톱 291은 PC 위아래 여백을 합쳐 32px로 유지한다.
  // 전신 미등록 모의 자료에서만 추가되는 실루엣 안내 한 줄까지 포함한 공간이다.
  if(size==='pc') assert.ok(row.height+row.hintSpace>=620 && row.height+row.hintSpace<=650 && row.dialog===p.viewportSize().height-32,JSON.stringify(row))
  for (const f of row.frames) {
    const {head,knee,foot}=f.image ? photos[f.id] : {head:0,knee:72,foot:100}
    // 같은 전신 파일이 앞뒤에서 가로·세로 비율을 유지하는지 실제 디코딩 크기와 비교한다.
    if (f.image) {
      assert.equal(f.asset,'ready')
      assert.ok(Math.abs(f.artWidth-f.artHeight*f.image/f.naturalHeight)<1, JSON.stringify(f))
    }
    const y=percent=>f.artTop+f.artHeight*percent/100
    assert.ok(Math.abs(y(head)-f.head)<1)
    assert.ok(Math.abs(y(f===front?knee:foot)-(f===front?row.clipBottom:f.foot))<1,JSON.stringify(row))
  }
  return row
}

// 애니메이션 시간의 절반에서 실제 브라우저 화면을 찍고, 다시 재생해 마지막 상태를 별도 확인한다.
async function halfway(p,run,key) {
  const moves=await p.locator(modal).evaluate(async el=>{
    el.querySelector('.friend-figure[data-id="mia"]').click()
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
    return el.getAnimations({subtree:true}).map(a=>{
      const ms=a.effect.getTiming().duration
      a.pause()
      a.currentTime=ms*.5
      return {key:a.transitionProperty,ms}
    })
  })
  assert.ok(moves.some(a=>a.key==='height' && a.ms>=350 && a.ms<=450))
  await shot(p,run,key)
  await p.locator(modal).evaluate(el=>el.getAnimations({subtree:true}).forEach(a=>a.play()))
  return moves
}

async function cycle(p,settings,records,photos,tag) {
  const {run,desktop,mobile}=settings
  for (const [size,view] of [['pc',desktop],['wide',{width:1920,height:1080}],['mobile',mobile],['narrow',{width:320,height:740}]]) {
    await p.setViewportSize(view)
    await p.locator(opener).click()
    for(const [i,id] of ids.entries()) {
      const key=tag+'-'+size+'-'+id
      if (i) {
        const oldSeat=await p.locator(figure(id)).getAttribute('data-seat')
        if (size==='pc' || size==='wide') await p.locator(figure(id)).click()
        else await p.locator(figure(id)).tap()
        assert.equal(await p.locator(figure(ids[i-1])).getAttribute('data-seat'),oldSeat)
      }
      const row=await measure(p,id,size,photos)
      assert.ok(row.label.endsWith(['유리','민','미아','준'][i]))
      records[key]=row
      await shot(p,run,key)
    }
    await p.locator('.friend-choice input[value="yuri"]').check()
    await measure(p,'yuri',size,photos)
    const mid=tag+'-'+size+'-half'
    records[mid]=await halfway(p,run,mid)
    await measure(p,'mia',size,photos)
    await shot(p,run,mid+'-end')
    await p.locator('.friend-close').click()
    await p.locator(modal).waitFor({state:'detached'})
    assert.ok(await p.locator(opener).evaluate(el=>document.activeElement===el))
    assert.equal(await p.locator('.friend-setting').getAttribute('data-friend'),'default')
  }
}

async function motion(p,settings,records,photos) {
  await p.setViewportSize(settings.desktop)
  await p.locator(opener).click()
  await p.locator(modal).evaluate(el=>{
    for(const name of ['min','jun','mia','min','yuri','jun']) el.querySelector('input[value="'+name+'"]').click()
  })
  const rapid=await measure(p,'jun','pc',photos)
  assert.match(rapid.label,/준$/)
  await p.emulateMedia({reducedMotion:'reduce'})
  await p.locator(figure('min')).click()
  assert.equal(await p.locator(modal).evaluate(el=>el.getAnimations({subtree:true}).length),0)
  await p.emulateMedia({reducedMotion:'no-preference'})
  await p.keyboard.press('Escape')
  await p.locator(modal).waitFor({state:'detached'})
  records.fastAndReduced=true
  // 화면 높이가 낮을 때 바닥의 버튼까지 스크롤해도 인물과 버튼이 겹치지 않아야 한다.
  await p.setViewportSize({width:320,height:480})
  await p.locator(opener).click()
  await p.locator('.friend-buttons .primary').scrollIntoViewIfNeeded()
  records.short=await p.locator(modal).evaluate(el=>{
    const action=el.querySelector('.friend-buttons').getBoundingClientRect()
    return {scroll:el.scrollTop,space:action.top-el.querySelector('.friend-scene').getBoundingClientRect().bottom,
      visible:action.bottom<=innerHeight && action.top>0 && el.scrollWidth<=el.clientWidth}
  })
  assert.ok(records.short.visible && records.short.space>0 && records.short.scroll>0)
  await p.keyboard.press('Escape')
}

// 새 전신 도형은 브라우저 메모리에만 둔다. 원본 폴더나 앱에는 파일을 만들지 않는다.
async function shapes(page) {
  const png=await page.evaluate(()=>['#db7351','#4c90bf','#9379b5','#34614f','#777','#b295d1'].map((color,i)=>{
    const c=document.createElement('canvas')
    c.width=200
    c.height=640
    const pen=c.getContext('2d')
    pen.fillStyle=color
    // 같은 파일명에 세로 여백과 가로 중심이 달라진 새 전신을 넣어 자동 보정을 점검한다.
    if (i===5) {
      c.width=256
      c.height=1024
      pen.fillRect(96,128,128,768)
      return c.toDataURL().split(',')[1]
    }
    if (i===4) pen.fillRect(0,0,200,640)
    pen.beginPath()
    pen.arc(100,69,37,0,Math.PI*2)
    pen.fill()
    pen.fillRect(28,107,144,36)
    pen.fillRect(56,104,88,210)
    for(const x of [58,107]) pen.fillRect(x,309,35,299)
    pen.fillStyle='white'
    pen.font='bold 56px sans-serif'
    pen.fillText(String(i+1),83,210)
    pen.fillRect(60,456,30,5)
    return c.toDataURL().split(',')[1]
  }))
  return png.map(s=>Buffer.from(s,'base64'))
}

// 0·2·4인 모의 자료와 실패 응답은 별도 탭에서만 사용한다.
// Vite가 211의 등록명을 승인 URL로 바꾸는 과정도 이 탭 안에서는 시험 주소로 대체한다.
async function variants(page,settings,records,catalog) {
  const {project,origin,run}=settings
  const root=path.join(project,'frontend')
  const drawings=await shapes(page)
  for (const scenario of ['zero','two','four','missing','opaque','unregistered','portrait-error','padding']) {
    const fixture=structuredClone(catalog)
    const photos={}
    const urls={}
    for (const [i,f] of fixture.friends.entries()) {
      const connected=scenario!=='zero' && (scenario!=='two' || i===0 || i===2)
      f.fullBodyFallback=f.chat=null
      f.card=connected?'Test/test-'+i+'.png':null
      f.fullBody=connected?'Test/body-'+i+'.png':null
      f.frame={head:5,knee:72,foot:95,center:50}
      if (!connected) continue
      urls[f.card]='/friends/'+f.card.split('/')[1]
      // 등록명은 있지만 실제 원본이 없을 때는 Vite의 승인 목록에 해당 URL 자체가 없다.
      if (i===2 && scenario==='unregistered') continue
      urls[f.fullBody]='/friends/'+f.fullBody.split('/')[1]
      if(!(i===2 && ['missing','opaque'].includes(scenario))) photos[f.id]=scenario==='padding' && i===2 ? {head:12.5,foot:87.5,knee:12.5+75*67/90}:f.frame
    }
    const built=await build({root,configFile:false,publicDir:false,logLevel:'silent',esbuild:{jsx:'automatic'},
      define:{'import.meta.env.PNJ_FRIEND_URLS':JSON.stringify(urls)},
      plugins:[{name:'stage-fixture',enforce:'pre',load(id){
        if (id.endsWith('211_travel_friends.json')) return JSON.stringify(fixture)
      }}],build:{write:false}})
    const files=new Map((Array.isArray(built)?built[0]:built).output.map(a=>['/'+a.fileName,a]))
    const trial=await page.context().newPage()
    trial.setDefaultTimeout(10000)
    const requests=[]
    try {
      await trial.route('**/*',async route=>{
        const request=route.request()
        const url=new URL(request.url())
        if (url.origin!==origin) return route.abort()
        if (url.pathname==='/api/me/avatar') {
          assert.equal(request.method(),'GET')
          return route.fulfill({json:{avatar_id:null}})
        }
        const match=url.pathname.match(/^\/friends\/(body|test)-(\d)\.png$/)
        if (match) {
          const index=Number(match[2])
          const body=match[1]==='body'
          if(body) requests.push(index)
          if(body && index===2 && scenario==='missing') return route.fulfill({status:404,body:''})
          if(!body && index===2 && scenario==='portrait-error') return route.fulfill({contentType:'image/png',body:'damaged'})
          const bytes=drawings[body && index===2 && scenario==='padding' ? 5 : body && index===2 && scenario==='opaque'?4:index]
          return route.fulfill({body:bytes,contentType:'image/png'})
        }
        const asset=files.get(url.pathname==='/'?'/index.html':url.pathname)
        if (!asset) return route.fallback()
        return route.fulfill({contentType:(asset.type==='chunk'?'text/javascript':url.pathname.endsWith('.css')?'text/css':'text/html')+'; charset=utf-8',
          body:asset.code??asset.source})
      })
      await trial.goto(origin+'/#me')
      await trial.locator('.friend-setting[data-friend="default"] > button:enabled').waitFor()
      if (scenario==='two' || scenario==='four') await cycle(trial,settings,records,photos,scenario)
      else {
        await trial.setViewportSize(settings.desktop)
        await trial.locator(opener).click()
        if(scenario==='portrait-error') await trial.locator('.friend-choice:has(input[value="mia"]) img').waitFor({state:'detached'})
        const stats=await measure(trial,'yuri','pc',photos)
        const expected=fixture.friends.flatMap((f,i)=>urls[f.fullBody]?[i]:[])
        assert.deepEqual([...requests].sort(),expected)
        assert.equal(await trial.locator('.friend-choice img').count(),scenario==='zero'?0:scenario==='portrait-error'?3:4)
        await shot(trial,run,'fixture-'+scenario)
        await trial.setViewportSize(settings.mobile)
        await trial.locator('.friend-choice input[value="mia"]').tap()
        const compact=await measure(trial,'mia','mobile',photos)
        assert.deepEqual([...requests].sort(),expected)
        const mia=compact.frames.find(f=>f.id==='mia')
        if (scenario==='padding') {
          assert.ok(Math.abs(mia.artLeft+mia.artWidth*.625-mia.x)<1)
          assert.equal(mia.source,'body-2.png')
        } else if(scenario==='portrait-error') {
          assert.equal(mia.portrait,null)
          assert.equal(mia.source,'body-2.png')
        } else if (scenario!=='zero') {
          assert.equal(mia.portrait,'test-2.png')
          assert.equal(mia.source,null)
        }
        records[scenario]={requests,stats,compact}
        await shot(trial,run,'fixture-mobile-'+scenario)
      }
    } finally {await trial.close()}
  }
}

export async function verifyLineup(page,settings) {
  const records={}
  const writes=[]
  const track=r=>{if(r.method()==='PATCH' && r.url().endsWith('/me/avatar')) writes.push(r.method())}
  page.on('request',track)
  const catalog=JSON.parse(await readFile(path.join(settings.project,'frontend/src/211_travel_friends.json'),'utf8'))
  const photos=Object.fromEntries(catalog.friends.filter(f=>f.active && f.fullBody).map(f=>[f.id,f.frame]))
  await cycle(page,settings,records,photos,'lineup')
  // 브라우저가 실제로 그린 파일을 211에서 승인된 같은 인물의 정면·전신과 대조한다.
  // 한글 URL은 디코딩하고, 파일명은 같고 PNG ↔ WebP 확장자만 바뀌는 교체를 허용한다.
  const stem=file=>file?.replace(/\.(png|webp)$/,'')??null
  for(const row of Object.values(records)) {
    if(!row.frames) continue
    for(const f of row.frames) {
      const registered=catalog.friends.find(friend=>friend.id===f.id)
      assert.equal(stem(f.source),stem(registered.fullBody))
      assert.equal(stem(f.portrait),stem(registered.card))
    }
  }
  await motion(page,settings,records,photos)
  page.off('request',track)
  assert.deepEqual(writes,[])
  records.previewWrites=writes.length
  await variants(page,settings,records,catalog)
  await writeFile(path.join(settings.run,'lineup.json'),JSON.stringify(records,null,2),{flag:'wx'})
}
