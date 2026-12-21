// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 목록, 08/02 langgraph_conditional_edge.py 94~116행의 상태별 분기.
// [PnJ 적용] 211의 등록 정보와 222의 프로필 계산식 → 제작자가 직접 표정을 고를 수 있는 로컬 비교 자료.
// [추가 개념] 파일의 상대경로로 원본을 참조한다. 운영 앱에 검증 도구를 넣거나 사진을 다시 저장하지 않는다.
import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { chromium } from 'playwright-core'
import { profileStyle } from '../src/222_chat_expression.js'

const src = fileURLToPath(new URL('../src/',import.meta.url))
let folder = path.resolve(src,'../../.verification/avatar-stay/preview')
const {friends} = JSON.parse(await readFile(path.join(src,'211_travel_friends.json'),'utf8'))
const friend = friends.find(f=>f.id===(process.argv[2] || 'yuri') && f.active)
assert.ok(friend, '211에 등록된 활성 친구 ID를 입력해 주세요.')
const labels = {welcome:'환영', listening:'경청', thinking:'생각', asking:'되묻기',
  empathyA:'조용한 공감', empathyB:'적극적인 공감', surprised:'놀람',bright:'설렘',sorry:'정정',present:'코스 소개',success:'저장 성공'}
const files = {welcome:{file:friend.greeting || friend.card}, listening:{file:friend.chat || friend.card},
  ...friend.expressions,present:{file:friend.present},success:{file:friend.success}}
const choices = Object.entries(files).filter(([,v])=>v.file).map(([key,v])=>{
  assert.equal(v.file.split('/')[0].toLowerCase(),friend.id)
  assert.match(v.file,/^[A-Za-z]+\/[a-zA-Z가-힣0-9_-]+\.(png|webp)$/)
  return {key,name:labels[key] || key,file:v.file,only:!!v.previewOnly,
    style:profileStyle({...friend.profile,...v})}
})
// 212의 원형 틀·색·좌표를 그대로 사용한다. 비교표의 상반신은 크롭 없는 전체 사진이다.
function manual({name,matte,choices}) {
  function photo(choice) {
    const img=document.createElement('img')
    img.src='../../../frontend/src/images/Avatar/'+choice.file
    img.alt=name+' '+choice.name
    return img
  }
  function mark(choice) {
    const frame=document.createElement('span')
    frame.className='friend-mark'
    const bg=document.createElement('span')
    bg.className='friend-photo'
    bg.style.background=matte
    const img=photo(choice)
    Object.assign(img.style,choice.style)
    bg.append(img)
    frame.append(bg)
    return frame
  }
  const buttons=document.querySelector('nav')
  for (const choice of choices) {
    const button=document.createElement('button')
    button.textContent=choice.name
    const badge=choice.only?'비교 전용':'자동 연동'
    button.onclick=()=>{
      for (const b of buttons.children) b.setAttribute('aria-pressed',String(b===button))
      document.querySelector('#current').replaceChildren(mark(choice))
      document.querySelector('#big').replaceChildren(photo(choice))
      document.querySelector('output').textContent=choice.name+' · '+badge
      document.querySelector('code').textContent=choice.file
    }
    buttons.append(button)
    const row=document.querySelector('template').content.cloneNode(true)
    row.querySelector('h3').textContent=choice.name
    row.querySelector('small').textContent=badge
    if (choice.only) row.querySelector('small').className='only'
    row.querySelector('.standard').append(mark(choice))
    row.querySelector('.zoom').append(mark(choice))
    row.querySelector('.full').append(photo(choice))
    document.querySelector('.matrix').append(row)
  }
  document.querySelector('b').textContent=name
  document.querySelector('h1').textContent=name+'의 표정 비교'
  buttons.firstElementChild.click()
}

const html=`<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PnJ · 여행 친구 표정 비교</title>
<link rel="stylesheet" href="../../../frontend/src/012_styles.css">
<link rel="stylesheet" href="../../../frontend/src/213_friend.css">
<style>
main{max-width:1540px;margin:auto;padding:22px clamp(12px,3vw,44px)}
header,nav{display:flex;align-items:center;flex-wrap:wrap;gap:8px 18px}
header{justify-content:space-between}
h1{font-size:clamp(1.6rem,3vw,2rem)}
header p,small,code{color:var(--muted);font-size:.82rem}
nav{gap:8px;margin:16px 0}
button{border:1px solid #9cae9f;border-radius:22px;background:var(--paper);min-height:44px;padding:6px 17px;font-weight:650}
button[aria-pressed=true]{color:white;background:var(--green);border-color:var(--green)}
.example,.matrix{border:1px solid var(--line);background:var(--paper);border-radius:18px}
.example{display:grid;grid-template-columns:1fr minmax(245px,31%) minmax(150px,19%);align-items:center}
.chat-panel{padding:18px;gap:12px}
.chat-avatar{gap:4px;font-size:.9rem}
.chat-messages{gap:10px}
.chat-messages p{font-size:.98rem;padding:10px 15px}
.example aside{padding:14px 20px;border-left:1px solid var(--line)}
output{display:block;font-size:1rem;font-weight:700;line-height:1.6;word-break:keep-all}
code{overflow-wrap:anywhere}
aside p{font-size:.85rem;margin-top:8px;color:var(--muted)}
#big img,.full img{display:block;width:100%;aspect-ratio:1;object-fit:contain}
#big img{max-width:208px;margin:auto}
h2{font-size:1.15rem;margin:22px 0 10px}
.matrix{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(135px,100%),1fr));gap:1px;overflow:hidden}
figure{outline:1px solid var(--line);padding-top:14px;text-align:center}
h3{font-size:1rem}
small{display:inline-block;margin-top:6px;font-weight:650;color:#2e684b}
.only{color:#893e23}
.standard,.zoom{margin-top:14px}
.zoom .friend-mark{width:112px}
.full{margin:16px auto 0;max-width:240px}
@media(max-width:880px){
  .example{grid-template-columns:1fr 42%}
  .chat-panel{grid-column:1/-1;grid-template-columns:auto 1fr}
  .example aside{border:0;padding:12px}
  button{padding:6px 12px;font-size:.9rem}
}
@media(max-width:450px){
  .matrix{grid-template-columns:repeat(2,minmax(0,1fr))}
  figure:last-child:nth-child(odd){grid-column:1/-1}
  figure:last-child:nth-child(odd) .full{width:50%}
  h2{font-size:.95rem}
  h2 span{display:none}
  output{font-size:.9rem}
  h3{font-size:.92rem}
  .chat-panel{padding:12px}
  .chat-messages p{padding:7px 10px;font-size:.9rem}
}
</style>
<main>
<header><h1></h1><p>PnJ · 제작자용 &nbsp; / &nbsp; 친구별 표정</p></header>
<nav aria-label="같은 대화에서 표정 바꾸기"></nav>
<section class="example">
<div class="chat-panel">
  <div class="chat-avatar"><div id="current"></div><b></b></div>
  <div class="chat-messages">
    <div class="chat-reply"><p>여행 이야기를 더 해도 될까요?</p></div>
    <p class="guide-bubble">네, 편하게 말씀해 주세요.</p>
  </div>
</div>
<aside><output></output><code></code><p>같은 예시 대화에서 사진만 바꿔 봐요. 비교 전용 사진은 실제 대화에 나오지 않아요.</p></aside>
<div id="big"></div>
</section>
<h2><span>위에서부터 &nbsp; </span>모바일·PC 52px &nbsp; / &nbsp; 확대 112px &nbsp; / &nbsp; 상반신</h2>
<div class="matrix"></div>
<template><figure><h3></h3><small></small><div class="standard"></div><div class="zoom"></div><div class="full"></div></figure></template>
</main>
<script>(${manual.toString()})(${JSON.stringify({name:friend.ko,matte:friend.matte,choices}).replaceAll('<','\\u003c')})</script>
</html>`

// 같은 검사를 다시 할 때 이전 화면을 덮지 않고 같은 깊이의 새 폴더에 둔다.
await mkdir(path.dirname(folder),{recursive:true})
try { await mkdir(folder) } catch (error) {
  if (error.code!=='EEXIST') throw error
  folder=await mkdtemp(folder+'-')
}
assert.match(friend.id,/^[a-z0-9_-]+$/)
const index=path.join(folder, friend.id==='yuri'?'index.html':friend.id+'.html')
await writeFile(index,html,{flag:'wx'})
const browser=await chromium.launch(process.env.PNJ_BROWSER_PATH?{executablePath:process.env.PNJ_BROWSER_PATH}:{channel:'chrome'})
try {
  const page=await browser.newPage({viewport:{width:1366,height:920},hasTouch:true})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto(pathToFileURL(index).href)
  const results=[]
  for (const width of [1366,1920,390,320]) {
    await page.setViewportSize({width,height:width>400?920:844})
    for (const choice of choices) {
      const button=page.getByRole('button',{name:choice.name,exact:true})
      if (width>400) await button.click()
      else await button.tap()
      const sizes=await page.evaluate(async()=>{
        await Promise.all([...document.images].map(i=>i.decode()))
        return [...document.querySelectorAll('#current .friend-mark,.standard .friend-mark,.zoom .friend-mark')].map(s=>s.getBoundingClientRect().width)
      })
      assert.equal(sizes[0],52)
      assert.ok(sizes.slice(1).every((v,i)=>v===(i%2?112:52)))
      assert.equal(await page.locator('#current img').getAttribute('src'),'../../../frontend/src/images/Avatar/'+choice.file)
      assert.equal(await page.locator('button[aria-pressed=true]').count(),1)
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth),0)
      results.push({width,file:choice.file,diameter:sizes[0]})
    }
    await page.getByRole('button',{name:friend.id==='yuri'?'적극적인 공감':choices[0].name,exact:true}).click()
    await page.screenshot({path:path.join(folder,friend.id+'-'+width+'.png'),fullPage:true})
  }
  assert.deepEqual(errors,[])
  await writeFile(path.join(folder,friend.id+'.json'),JSON.stringify({browser:browser.version(),results},null,2),{flag:'wx'})
  console.log(index,results.length,'개 화면·표정 조합에서 원본 디코딩, 수동 선택, 지름과 가로 넘침 확인')
} finally {await browser.close()}

