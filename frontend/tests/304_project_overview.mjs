// 역할: 014 격리 앱의 푸터·공개 화면과 회원 경계, 대화 복귀를 확인하고 실제 구조도를 내보낸다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 목록 순회. [추가 개념] Playwright의 독립 브라우저 문맥과 SVG 검사.
import assert from 'node:assert/strict'
import path from 'node:path'
import {writeFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'

export async function verifyOverview(member,{origin,run}) {
  const browser=member.context().browser()
  const context=await browser.newContext({hasTouch:true,locale:'ko-KR'})
  const guest=await context.newPage()
  guest.setDefaultTimeout(6500)
  const report={version:browser.version(),sizes:[],exported:{},errors:[],api:0,returning:[]}
  const publicRequests=[]
  guest.on('request',r=>publicRequests.push({url:new URL(r.url()),method:r.method()}))
  const shot=(page,name,fullPage=false)=>page.screenshot({path:path.join(run,name+'.png'),fullPage})
  const save=(name,body)=>writeFile(path.join(run,name),body)
  const tabs=guest.getByRole('tab')
  const panel=guest.getByRole('tabpanel')
  const link=guest.locator('.overview-link')
  const pathTo=route=>origin+'/#'+route
  const goto=async route=>{await guest.goto(pathTo(route));await guest.reload()}
  const keyboard=async (key,i)=>{
    await guest.keyboard.press(key)
    assert.equal(await tabs.nth(i).getAttribute('aria-selected'),'true')
    assert.equal(await tabs.nth(i).evaluate(el=>document.activeElement===el),true)
  }
  const widthCheck=async page=>{
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth)
    assert.ok(overflow<=1,'가로 넘침 '+overflow)
    return overflow
  }
  const record=async name=>{
    const svg=await guest.locator('.project-chart').evaluate(el=>el.outerHTML)
    assert.ok(!/\.verification|\b[A-Z]:[\\/]|localhost|127\.0\.0\.1|data:image|<script|href=/i.test(svg))
    await save(name+'.svg',svg)
    // 독립 SVG 문서와 PNG를 각각 연다. 텍스트 경계는 대체 글꼴도 별도로 검사한다.
    const art=await context.newPage()
    await art.setViewportSize({width:1920,height:1080})
    await art.goto(pathToFileURL(path.join(run,name+'.svg')).href)
    await art.locator('svg').first().waitFor()
    await art.screenshot({path:path.join(run,name+'.png')})
    // 색상 외에 화살촉, 점선, 화면 동선의 방향을 확인한다. 포함 관계는 화살촉이 없다.
    const geometry=await art.evaluate(()=>{
      const root=document.documentElement
      const texts=[...root.querySelectorAll('text')].map(el=>el.getBoundingClientRect())
      const wires=[...root.querySelectorAll('[data-edge] path,path[data-child]')]
      const collisions=[]
      const nodes=[...root.querySelectorAll('[data-node] > rect,[data-folder-path] > rect')].map(el=>el.getBoundingClientRect())
      for(const wire of wires){
        const length=wire.getTotalLength()
        for(let i=2;i<length-2;i+=2){
          const {x,y}=wire.getPointAtLength(i)
          if([...texts,...nodes].some(r=>x>r.left && x<r.right && y>r.top && y<r.bottom)){
            collisions.push([wire.parentElement.dataset.edge,x,y])
            break
          }
        }
      }
      return {collisions,paths:wires.length,labels:texts.length,
        branches:[...root.querySelectorAll('[data-folder-path]')].map(el=>el.dataset.folderPath),
        end:wires.filter(n=>n.hasAttribute('marker-end')).length,
        start:wires.filter(n=>n.hasAttribute('marker-start')).length,
        weather:root.querySelector('[data-edge="10 11"] path')?.hasAttribute('stroke-dasharray'),
        result:root.querySelector('[data-edge="UI-01"]')?.textContent}
    })
    report.exported[name]=geometry
    assert.deepEqual(geometry.collisions,[],name+' 연결선')
    if(name.startsWith('architecture')){
      assert.equal(geometry.end+geometry.start,18)
      assert.ok(geometry.weather && geometry.result)
    }else{
      assert.equal(geometry.end+geometry.start,0)
      assert.equal(geometry.paths,geometry.branches.length-1)
      assert.ok(['frontend/src/images','tests','frontend/tests','backend','research'].every(k=>geometry.branches.includes(k)))
    }
    for(const fallback of [false,true]){
      const problems=await art.evaluate(async fallback=>{
        if(fallback)document.documentElement.style.fontFamily='sans-serif'
        await document.fonts.ready
        const bounds=[...document.querySelectorAll('text')].map(node=>node.getBoundingClientRect())
        return bounds.flatMap((a,i)=>a.x<0 || a.y<0 || a.right>1920 || a.bottom>1080 || bounds.some((b,j)=>j<i && a.x<b.right && a.right>b.x && a.y<b.bottom && a.bottom>b.y)?[i]:[])
      },fallback)
      assert.deepEqual(problems,[],name+' 글자 간격')
    }
    await art.goto(pathToFileURL(path.join(run,name+'.png')).href)
    assert.deepEqual(await art.locator('img').evaluate(el=>[el.naturalWidth,el.naturalHeight]),[1920,1080])
    await art.close()
  }
  guest.on('pageerror',err=>report.errors.push(err.name))
  guest.on('request',req=>{if(new URL(req.url()).pathname.startsWith('/api/'))report.api++})
  try {
    await goto('admin')
    await tabs.first().waitFor()
    await guest.locator('.project-stamp').filter({hasText:'KST'}).waitFor()
    assert.equal(report.api,0)
    assert.equal(await guest.locator('.site').count(),0)
    assert.deepEqual(await tabs.allTextContents(),['시스템 아키텍처','폴더 구조','구현·DB·배포 현황','검증 기록·한계','프로그램 구조 상세'])
    for(const i of [0,1]){
      await tabs.nth(i).focus()
      await guest.keyboard.press('Enter')
      const frame=panel.getByRole('region')
      const zoomControl=panel.locator('.project-chart-heading button')
      await zoomControl.focus()
      await guest.keyboard.press('Space')
      assert.ok(await frame.evaluate(el=>el===document.activeElement))
      await guest.keyboard.press('ArrowRight')
      await guest.waitForFunction(()=>document.activeElement.scrollLeft>0)
      await guest.keyboard.press('Escape')
      assert.equal(await zoomControl.getAttribute('aria-pressed'),'false')
      assert.ok(await zoomControl.evaluate(el=>el===document.activeElement))
    }
    await record('folder-overview')
    await tabs.first().click()
    await record('architecture')
    await guest.getByText('English',{exact:true}).click()
    await record('architecture-en')
    await tabs.first().focus()
    await keyboard('ArrowRight',1)
    await record('folder-overview-en')
    await keyboard('End',4)
    // 파일 경로는 읽기 전용이다. 실물 원본 열기 없이 계층·정렬·키보드·탭 이동을 확인한다.
    const tree=panel.getByRole('tree')
    const entry=path=>tree.locator('[data-path="'+path+'"]')
    const portrait='frontend/src/images/Avatar/Min/Min_1.png'
    await entry(portrait).waitFor()
    assert.equal(await entry(portrait).getAttribute('aria-level'),'7')
    await entry(portrait).focus()
    await guest.keyboard.press('ArrowLeft')
    const owner=entry('frontend/src/images/Avatar/Min')
    assert.equal(await owner.evaluate(n=>n===document.activeElement),true)
    await guest.keyboard.press('ArrowLeft')
    assert.equal(await entry(portrait).count(),0)
    await guest.keyboard.press('ArrowRight')
    await entry(portrait).waitFor()
    await guest.keyboard.press('Enter')
    await guest.keyboard.press('Space')
    await panel.getByText('Collapse all',{exact:true}).click()
    assert.equal(await entry(portrait).count(),0)
    await panel.getByText('Expand all',{exact:true}).click()
    await entry('backend/_004_main.py').waitFor()
    const visible=await tree.locator('[role=treeitem]').evaluateAll(rows=>rows.map(row=>[row.dataset.path,row.getAttribute('aria-level')]))
    const listed=new Set()
    for(const [relative,depth] of visible){
      const parts=relative.split('/')
      if(relative) {
        assert.equal(parts.length+1,Number(depth))
        assert.ok(listed.has(parts.slice(0,-1).join('/')))
      }
      assert.ok(!listed.has(relative))
      listed.add(relative)
    }
    report.tree={items:visible.length,depth:Math.max(...visible.map(row=>Number(row[1]))),pathsUnique:true}
    // 새 배경의 상세 설명과 대표 가지를 실제 공통 목록에서 각각 확인한다.
    const moodPath='frontend/src/images/Seoul/Seoul-mood-day.webp'
    assert.ok(listed.has(moodPath))
    await entry(moodPath).click()
    await panel.locator('.project-file').getByText('Seoul backdrop for mood entry',{exact:true}).waitFor()
    await shot(guest,'mood-path-en',true)
    report.tree.mood=moodPath
    // 2·5번 탭의 같은 공개 목록에 새 대표 컷과 실제 원고만 올라간다.
    for (const name of ['Min_mood_1','Min_think_1_f04','Min_present_1_open_f03','Min_compare_1']) {
      const path='frontend/src/images/Avatar/Min/'+name+'.webp'
      assert.ok(listed.has(path))
      await entry(path).click()
      await panel.locator('.project-file h3').getByText(name+'.webp',{exact:true}).waitFor()
    }
    assert.ok(!visible.some(([path])=>path.includes('/Avatar/') && /comparison|preview|원본|empathy_B/i.test(path)))
    await entry(portrait).click()
    await panel.locator('.project-file h3').getByText('Min_1.png').waitFor()
    await panel.getByText('Collapse all',{exact:true}).click()
    await tabs.nth(1).focus()
    await keyboard('End',4)
    await keyboard('ArrowLeft',3)
    await keyboard('ArrowLeft',2)
    await keyboard('Home',0)
    await guest.getByText('한국어',{exact:true}).click()
    assert.equal(report.api,0)
    // 개발 서버와 배포용 정적 화면 모두 로그인 없이 열리며 개인 화면은 로그인으로 돌아가야 한다.
    assert.ok(publicRequests.every(r=>r.method==='GET' && r.url.origin===origin))
    report.direct={api:report.api,get:publicRequests.length,summaries:publicRequests.filter(r=>r.url.pathname==='/project-summary.json').length}
    assert.ok(report.direct.summaries>=1)
    await guest.getByRole('link',{name:'홈',exact:true}).click()
    await link.waitFor()
    for(const target of ['me','plans','plan/1']){
      await goto(target)
      await guest.locator('input[type=password]').first().waitFor()
      assert.equal(await guest.locator('.trip-guide').count(),0)
    }
    await goto('start')
    await guest.getByText('나의 성향 알아보기',{exact:true}).waitFor()
    for (const [width,height,large] of [[1366,768],[1920,1080],[390,844],[320,700],[740,360],[683,384],[390,844,true]]) {
      const key=width+(large?'-text200':'')
      await guest.setViewportSize({width,height})
      await guest.evaluate(large=>document.documentElement.style.fontSize=large?'200%':'',Boolean(large))
      await link.evaluate(a=>a.scrollIntoView({behavior:'instant',block:'center'}))
      const box=await link.boundingBox()
      assert.ok(box.height>=44 && box.width>=44 && box.x>=0 && box.x+box.width<=width+1)
      await widthCheck(guest)
      await shot(guest,key+'-footer')
      await link.tap()
      await tabs.first().waitFor()
      const sample={width,height,large:!!large,button:[box.width,box.height],overflow:[],tabs:[]}
      for (const en of [false,true]) {
        if(en)await guest.getByText('English',{exact:true}).tap()
        for (const i of [0,1,2,3,4]){
          await tabs.nth(i).tap()
          assert.equal(await tabs.nth(i).getAttribute('aria-selected'),'true')
          assert.equal(await panel.getAttribute('aria-labelledby'),'project-tab-'+i)
          const rect=await tabs.nth(i).boundingBox()
          assert.ok(rect.height>=44 && rect.x>=0 && rect.x+rect.width<=width+1)
          if(large)assert.ok(rect.width>=width*.8,'큰 글자에서도 한 단어를 자르지 않는 탭 폭')
          let graphic
          if(i<2){
            const diagram=panel.getByRole('region')
            const toggle=panel.locator('.project-chart-heading button')
            await diagram.locator('svg').waitFor()
            graphic=await diagram.locator('svg').boundingBox()
            assert.ok(await diagram.evaluate(el=>el.scrollWidth<=el.clientWidth+1 && el.scrollHeight<=el.clientHeight+1))
            if(width>=1366)assert.ok(graphic.y>=0 && graphic.y+graphic.height<=height+1,JSON.stringify(graphic))
            await toggle.tap()
            await diagram.locator('svg').waitFor()
            await diagram.evaluate(el=>{el.scrollLeft=el.scrollWidth; el.scrollTop=el.scrollHeight})
            assert.ok(await diagram.evaluate(el=>el.scrollLeft>0))
            await widthCheck(guest)
            if(!large && width===390) await shot(guest,'diagram-pan-'+i+'-'+(en?'en':'ko'))
            await toggle.tap()
            assert.deepEqual(await diagram.evaluate(el=>[el.scrollLeft,el.scrollTop]),[0,0])
          }
          if (i===4) {
            await tree.waitFor()
            assert.equal(await panel.locator('.project-warning').count(),0)
          }
          if (i===2) await panel.getByText(en?'Deployment unknown':'배포 여부 미확인',{exact:true}).waitFor()
          await guest.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}))
          sample.overflow.push(await widthCheck(guest))
          const name=key+'-'+(en?'en-':'')+i
          if(i===1)await panel.locator('svg').getByText(en?'Mood and rooftop':'기분 입력과 루프톱',{exact:true}).first().waitFor()
          sample.tabs.push({name,title:await tabs.nth(i).innerText(),height:rect.height,graphic})
          await shot(guest,name,true)
          if(i<2 && width>=1366)await shot(guest,name+'-viewport')
          if(i===4 && !en){
            if(width===1920) await shot(guest,'tree-open',true)
            await panel.getByText('모두 펼치기',{exact:true}).tap()
            if(width===1366){
              await entry(moodPath).tap()
              await panel.locator('.project-file').getByText('첫 기분 입력 카드의 서울 배경',{exact:true}).waitFor()
              await shot(guest,'mood-path-ko',true)
            }
            await entry('frontend/src/images/장소_기본_이미지/PnJ_기본사진_주류판매음식점.png').tap()
            await widthCheck(guest)
            const clipped=await tree.evaluate(el=>el.scrollWidth-el.clientWidth)
            assert.ok(clipped<=1,'트리 넘침 '+clipped)
            assert.ok((await panel.locator('.project-crumbs').textContent()).includes('주류판매음식점'))
            if(width===390 && !large) await shot(guest,'tree-long',true)
            await owner.tap()
            assert.equal(await entry(portrait).count(),0)
            await entry('backend/_004_main.py').waitFor()
            await owner.tap()
            await entry(portrait).tap()
            await tree.evaluate(el=>el.scrollTop=0)
          }
        }
      }
      report.sizes.push(sample)
      await guest.getByRole('button',{name:'Back',exact:true}).click()
      await link.waitFor()
      assert.equal(await link.evaluate(a=>document.activeElement===a),true)
    }
    report.normalAppRequests=report.api
    await guest.evaluate(()=>document.documentElement.style.fontSize='')
    const zoom=await browser.newPage({viewport:{width:683,height:384},deviceScaleFactor:2})
    await zoom.goto(pathTo('admin'))
    await zoom.getByRole('tab').first().waitFor()
    assert.ok(await zoom.locator('#overview-graphic').isVisible())
    await widthCheck(zoom)
    await shot(zoom,'zoom200')
    // 1366×768 장치에서 CSS 폭 절반·기기 배율 2를 사용한 추가 확대 대조.
    for(const en of [false,true]){
      if(en)await zoom.getByText('English',{exact:true}).click()
      for(let i=0;i<5;i++){
        await zoom.getByRole('tab').nth(i).click()
        if(i===4)await zoom.getByRole('tree').waitFor()
        await widthCheck(zoom)
        await shot(zoom,'dpr2-'+(en?'en-':'ko-')+i,true)
      }
    }
    await zoom.close()
    // 모사한 요약 갱신을 열어 둔 탐색기로 보낸다. 사라진 경로와 아직 있는 가지를 분리한다.
    const summary=await guest.evaluate(async()=>await (await fetch('/project-summary.json')).json())
    await guest.route('**/project-summary.json',r=>r.fulfill({json:summary}))
    await goto('admin')
    await tabs.nth(4).click()
    await entry('frontend/src/images/Avatar/Min').tap()
    const sample={...summary.tree[0],path:'frontend/src/001_public.js'}
    const twins=['backend','research'].map(dir=>dir+'/_501_shared.py')
    summary.tree.push(sample,...twins.map(path=>({...sample,path})))
    summary.checks.frontend={state:'stale',reason:'source',at:summary.generatedAt}
    summary.checks.backend={state:'stale',reason:'age',at:summary.generatedAt}
    await guest.evaluate(()=>window.dispatchEvent(new Event('pnj-summary')))
    await entry(sample.path).waitFor()
    assert.equal(await entry(portrait).count(),0)
    await entry('research').click()
    for (const twin of twins) {
      await entry(twin).click()
      assert.equal(await entry(twin).getAttribute('aria-selected'),'true')
      assert.equal(await panel.locator('.project-crumbs').textContent(),'PnJ › '+twin.split('/').join(' › '))
    }
    await tabs.nth(1).click()
    await tabs.nth(4).click()
    assert.equal(await entry(twins[1]).getAttribute('aria-selected'),'true')
    assert.equal(await entry(portrait).count(),0)
    for (const step of ['rename','move','delete']) {
      const oldPath=sample.path
      if (step==='delete') summary.tree=summary.tree.filter(n=>n!==sample)
      else sample.path=step==='rename'?'frontend/src/001_renamed.js':'backend/_001_moved.py'
      await guest.evaluate(()=>window.dispatchEvent(new Event('pnj-summary')))
      await entry(oldPath).waitFor({state:'detached'})
      if(step!=='delete') await entry(sample.path).waitFor()
      assert.equal(await entry(portrait).count(),0)
      assert.equal(await entry(twins[1]).getAttribute('aria-selected'),'true')
    }
    assert.equal(await panel.locator('.project-warning').count(),0)
    await tabs.nth(2).click()
    await panel.getByText('검사 후 관련 파일 변경',{exact:true}).first().waitFor()
    await panel.getByText('검사 후 30일 경과',{exact:true}).first().waitFor()
    assert.equal(await panel.getByText('배포 준비 완료',{exact:true}).count(),0)
    report.controlled={openBranchPreserved:true,twins:true,updates:['add','rename','move','delete'],staleReasons:['source','age']}
    await guest.unroute('**/project-summary.json')
    await guest.route('**/project-summary.json',r=>r.abort())
    await goto('admin')
    await guest.locator('.project-state.stale').first().waitFor()
    await tabs.nth(2).click()
    assert.ok(!(await panel.innerText()).includes('배포 준비 완료'))
    await shot(guest,'missing',true)
    await guest.unroute('**/project-summary.json')
    await guest.route('**/project-summary.json',r=>r.fulfill({json:{state:'pass',folders:[{}],checks:{frontend:null},readiness:'pass'}}))
    await guest.reload()
    await guest.locator('.project-state.stale').first().waitFor()
    await tabs.nth(4).click()
    assert.equal(await panel.locator('summary').count(),0)
    assert.deepEqual(report.errors,[])
    // 여행 입력과 결과는 DOM을 유지하되 접근성 트리와 화면에서 제외한다. 표시만으로 요청하지 않는다.
    await member.goto(pathTo('travel'))
    const mood=member.locator('#chat-draft')
    const footer=member.locator('.overview-link')
    const actions=[]
    member.on('request',r=>{if(r.method()==='POST') actions.push(new URL(r.url()).pathname)})
    async function returnToDraft(input,msg,back) {
      await input.fill(msg)
      await footer.evaluate(a=>a.scrollIntoView({block:'end',behavior:'instant'}))
      await member.waitForTimeout(280)
      const before=await member.evaluate(()=>window.scrollY)
      const count=actions.length
      await footer.click()
      await member.locator('.overview').getByRole('tab').first().waitFor()
      assert.ok(!await input.isVisible())
      if(back) await member.goBack()
      else await member.getByRole('button',{name:'이전 화면'}).click()
      await input.waitFor()
      await member.waitForTimeout(250)
      assert.equal(await input.inputValue(),msg)
      assert.ok(await footer.evaluate(a=>document.activeElement===a))
      const after=await member.evaluate(()=>window.scrollY)
      report.returning.push({before,after,posts:actions.length-count})
      assert.equal(actions.length,count)
      assert.ok(Math.abs(after-before)<3,JSON.stringify(report.returning))
    }
    await member.setViewportSize({width:390,height:844})
    // 영문 푸터도 기존 수첩에서 열고 돌아올 때 사용자가 선택한 언어를 보존해야 한다.
    await mood.waitFor()
    await member.locator('.proof-language').first().click()
    assert.equal(await footer.innerText(),'Admin page')
    for(const width of [1366,1920,390,320,740,683]){
      await member.setViewportSize({width,height:width===740?360:768})
      await footer.evaluate(a=>a.scrollIntoView({behavior:'instant',block:'end'}))
      await widthCheck(member)
      assert.ok((await footer.boundingBox()).height>=44)
      await shot(member,'footer-en-'+width)
    }
    await footer.click()
    await member.getByRole('heading',{name:'Admin page',exact:true}).waitFor()
    await member.getByRole('button',{name:'Back',exact:true}).click()
    await footer.waitFor()
    assert.equal(await footer.innerText(),'Admin page')
    await member.locator('.proof-language').first().click()
    await member.setViewportSize({width:390,height:844})
    await returnToDraft(mood,'천천히 산책하고 싶어요.',true)
    await mood.press('Enter')
    await member.getByText('아직 미정',{exact:true}).click()
    await mood.fill('서울 공원에서 산책하고 싶어요.')
    await mood.press('Enter')
    const choose=member.locator('.compare-choose')
    await choose.first().waitFor({timeout:120000})
    const count=await choose.count()
    await returnToDraft(member.locator('.chat-refine textarea').first(),'저녁은 그대로 둘게요.',false)
    assert.equal(await choose.count(),count)
    await shot(member,'travel-back')
    await member.goto(pathTo('home'))
    await member.locator('a[href="#travel"]').first().waitFor()
    report.checks={frontend:'pass',browser:'pass'}
    await save('overview.json',JSON.stringify(report,null,2))
  } catch (e) {
    await shot(guest,'guest-failure')
    throw e
  } finally { await context.close() }
}
