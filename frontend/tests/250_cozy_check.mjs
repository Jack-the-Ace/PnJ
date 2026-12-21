// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 상태 분기.
// [PnJ 적용] 격리 회원과 일반 앱의 각 화면을 같은 브라우저 크기로 비교한다.
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { access, readFile, writeFile } from 'node:fs/promises'

// 014에서 만든 계정과 243에서 선택한 같은 코스 하나로 화면을 비교한다.
// 입력값·계정 정보는 측정 자료에 기록하지 않는다.
export function cozyCheck(run) {
  const audit=[], translated=[]
  return async (page,view,anchor)=>{
    const original=page.viewportSize()
    const offset=await page.evaluate(()=>scrollY)
    const modal=view==='picker'
    for(const [width,height] of [[1366,900],[1920,1080],[390,844],[320,720]]) {
      await page.setViewportSize({width,height})
      if(anchor)await page.locator(anchor).first().waitFor()
      // 이미지가 준비된 뒤 실제 표시 상자와 스크롤 위치를 측정한다.
      const state=await page.evaluate(async ({anchor,modal})=>{
        const paint=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
        const align=()=>{
          const target=anchor && document.querySelector(anchor)
          if(!modal)window.scrollTo({top:target?target.getBoundingClientRect().top+scrollY-16:0,behavior:'instant'})
        }
        await document.fonts.ready
        await paint()
        align()
        await paint()
        const root=modal?document.querySelector('dialog[open]'):document
        const visible=el=>{
          const b=el.getBoundingClientRect()
          return b.width>0 && b.height>0 && b.bottom>0 && b.top<innerHeight
        }
        await Promise.all([...root.querySelectorAll('img')].filter(visible).map(i=>i.decode().catch(()=>{})))
        await paint()
        align()
        const controls=[...root.querySelectorAll('.btn, .compare-stop, .compare-tabs button, .compare-info button, .trip-shortcuts button, .style-switch button, .mode-days button, .friend-choice, .friend-close, .friend-opener, textarea, .hero-actions a, form input:not([type=radio]), form select, label:has(input[type=radio])')]
          .filter(visible).map(el=>{
            const b=el.getBoundingClientRect()
            return {role:el.className || el.tagName,w:Math.round(b.width),h:Math.round(b.height),
              clipped:b.left< -1 || b.right>innerWidth+1}
          })
        return {overflow:document.documentElement.scrollWidth-innerWidth,
          modalOverflow:modal?root.scrollWidth-root.clientWidth:0,controls}
      },{anchor,modal})
      const file='cozy-'+width+'-'+view+'.png'
      await page.screenshot({path:path.join(run,file),animations:'disabled',
        mask:[page.locator('p.email')],maskColor:'#e7f2e6'})
      audit.push({view,width,height,file,...state})
    }
    await writeFile(path.join(run,'cozy.json'),JSON.stringify(audit,null,2))
    // 같은 안을 둔 채 표시 언어만 바꾼다. 입력값·회원 식별자는 기록하지 않는다.
    const language=page.locator('main:visible .proof-language:visible')
    if(['welcome','results','preview-PJ'].includes(view) && await language.count()===1){
      await language.click()
      for(const [width,height] of [[1366,900],[1920,1080],[390,844],[320,720]]){
        await page.setViewportSize({width,height})
        const state=await page.evaluate(async anchor=>{
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
          const target=anchor && document.querySelector(anchor)
          window.scrollTo({top:target?target.getBoundingClientRect().top+scrollY-16:0,behavior:'instant'})
          const shown=[...document.querySelectorAll('main :is(.btn,.proof-language, .compare-stop, .compare-tabs button, .compare-info button, .trip-shortcuts button, .style-switch button, .mode-days button, .friend-opener, .chat-steps li, textarea)')]
            .filter(el=>el.clientWidth>0 && el.getBoundingClientRect().top<innerHeight && el.getBoundingClientRect().bottom>0)
          return {overflow:document.documentElement.scrollWidth-innerWidth,
            clipped:shown.filter(el=>el.scrollWidth>el.clientWidth+1).length,
            controls:shown.length, english:document.querySelector('main .proof-language')?.textContent==='한국어'}
        },anchor)
        const file='en-'+width+'-'+view+'.png'
        await page.screenshot({path:path.join(run,file),animations:'disabled'})
        translated.push({view,width,height,file,...state})
      }
      await writeFile(path.join(run,'cozy-en.json'),JSON.stringify(translated,null,2))
      await language.click()
    }
    await page.setViewportSize(original)
    if(!modal)await page.evaluate(top=>window.scrollTo({top,behavior:'instant'}),offset)
  }
}

// [PnJ 적용] 시험 중에는 실행하지 않는다. 두 번의 독립된 검사 자료를 모두 확보한 뒤
// --compare <변경 전 폴더> <변경 후 폴더>로 인터넷이나 서버 없이 여는 목차를 만든다.
const screens = {
  landing:'첫 화면',login:'로그인',register:'회원가입',survey:'성향 검사','survey-en':'성향 검사 · 영어',
  profile:'성향 분석 결과',home:'로그인 후 홈',welcome:'유리의 첫 인사',picker:'여행 친구 선택',
  dates:'여행 날짜',conversation:'여행 대화',results:'추천 결과',cards:'여행 코스 카드',
  revised:'조건을 바꾼 추천',failure:'조회 실패와 재시도', 'saved-detail':'저장한 일정 요약',
  'detail-map':'동선 약도','preview-P':'P 미리보기','preview-PJ':'P&J 미리보기',
  'preview-J':'J 미리보기',account:'마이페이지',saved:'저장한 여행 목록',
}
async function compareScreens(before,after) {
  const base=fileURLToPath(new URL('../../.verification/cozy-v1/',import.meta.url))
  async function load(location){
    if(!location)throw new Error('--compare <변경 전 폴더> <변경 후 폴더>를 지정하세요.')
    const folder=path.basename(location)==='cozy.json'?path.dirname(location):location
    const dir=path.resolve(path.dirname(folder)==='.'?base:process.cwd(),folder)
    const rows=JSON.parse(await readFile(path.join(dir,'cozy.json'),'utf8'))
    const relative=path.relative(base,dir).split(path.sep).map(encodeURIComponent).join('/')
    const captures=new Map()
    for(const {file,view,width,height} of rows){
      // 측정 파일에서 HTML로 가져오는 것은 화면 키와 크기가 일치하는 로컬 PNG뿐이다.
      if(!Object.hasOwn(screens,view)||!Number.isInteger(width)||!Number.isInteger(height)||
        file!=='cozy-'+width+'-'+view+'.png'||captures.has(file))throw new Error('캡처 항목 확인 필요 '+file)
      await access(path.join(dir,file))
      captures.set(file,{view,width,height,href:relative+'/'+file})
    }
    return captures
  }
  const [old,latest]=await Promise.all([load(before),load(after)])
  if(!old.size||old.size!==latest.size)throw new Error('두 판본의 화면 개수를 확인하세요.')
  const sizes=[...new Set([...old.values()].map(row=>row.width))]
  const sections=sizes.map(width=>{
    const rows=[...old.values()].filter(row=>row.width===width)
    const title=(width>=1000?'PC':'모바일 모사')+' · '+width+' × '+rows[0].height
    const index=rows.map(({view})=>`<a href="#${view}-${width}">${screens[view]}</a>`).join('')
    const pairs=rows.map(({width,height,view,href})=>{
      const next=latest.get('cozy-'+width+'-'+view+'.png')
      if(next?.height!==height||next.href===href)throw new Error('전후 화면 불일치 '+view+' '+width)
      const image=(url,label)=>`<a class="frame" href="${url}" target="_blank" rel="noopener">
        <strong>${label}</strong><span>원본 열기 ↗</span>
        <img loading="lazy" width="${width}" height="${height}" src="${url}" alt="${screens[view]} ${width}px ${label} · 새 탭">
      </a>`
      return `<article id="${view}-${width}"><div class="row"><h3>${screens[view]}</h3>
        <a href="#w${width}">${width}px 목차 ↑</a></div>
        <div class="pair" style="max-width:${2*width+24}px">${image(href,'변경 전')}${image(next.href,'변경 후')}</div>
        </article>`
    }).join('')
    return `<section id="w${width}"><div class="row"><h2>${title}</h2><a href="#top">처음으로 ↑</a></div>
      <nav aria-label="${title} 화면">${index}</nav>${pairs}</section>`
  }).join('')
  const html=`<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PnJ · Cozy Mode 디자인 전후 비교</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1660px;padding:clamp(12px,3vw,48px);background:#faf9f3;color:#20382f;font:1rem/1.6 system-ui,sans-serif;word-break:keep-all}
h1,h2,h3{margin:0;line-height:1.35}h1{font-size:clamp(1.6rem,4vw,2.6rem)}h3{font-size:1.3rem}
a{color:#235440;text-underline-offset:4px;min-height:44px;display:inline-flex;align-items:center}
a:focus-visible{outline:3px solid #8b4200;outline-offset:3px}a:hover{text-decoration:underline}
nav,.row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.row{justify-content:space-between;margin-bottom:12px}
nav a{padding:6px 16px;border-radius:30px;background:#e7f2e6;text-decoration:none}header nav a{background:#235440;color:white}
section{margin-top:3rem}section,article{scroll-margin-top:16px}article{padding:24px 0;border-top:1px solid #cbdcce;margin-top:24px}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(8px,2vw,24px);margin:auto}
.frame{display:flex;flex-wrap:wrap;justify-content:space-between;align-content:start;text-decoration:none;background:white;border-radius:16px;box-shadow:0 4px 16px #20382f12}
.frame strong,.frame span{padding:9px 12px}.frame span{font-size:.875rem}.frame:last-child{background:#ddf2eb}
img{display:block;width:100%;height:auto;outline:1px solid #20382f22}
@media(max-width:520px){.frame span{width:100%;padding-top:0}.frame strong{padding-bottom:0}}
</style>
<header id="top"><h1>PnJ · Cozy Mode 전후 비교</h1>
<p>Chromium에서 같은 조건으로 확인한 ${old.size}쌍입니다. 왼쪽은 변경 전, 오른쪽은 변경 후예요.
화면을 누르면 새 탭에서 원본을 볼 수 있어요.</p>
<nav aria-label="화면 너비">${sizes.map(w=>`<a href="#w${w}">${w>=1000?'PC':'모바일'} ${w}px</a>`).join('')}</nav>
</header><main>${sections}</main></html>`
  const output=path.join(base,'compare.html')
  await writeFile(output,html)
  console.log(output)
}
if(process.argv[2]==='--compare' && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  await compareScreens(process.argv[3],process.argv[4])
}
