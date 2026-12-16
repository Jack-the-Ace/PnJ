// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·딕셔너리, 08/02 조건 분기 94~112행.
// [PnJ 적용] 로그인한 회원의 선택 ID와 211 목록 → 이름·표식과 선택 창. 추천 입력에는 쓰지 않는다.
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import catalog from './211_travel_friends.json'
import './213_friend.css'

const options = catalog.friends.filter(f=>f.active).sort((a,b)=>a.order-b.order)
const common = { id:null, ko:'PnJ 여행 친구', en:'PnJ travel friend', koMark:'PnJ', enMark:'PnJ', color:'common' }
const find = id => options.find(f=>f.id === id) || common
const Friend = createContext(null)

// [추가 개념] App의 회원 ID를 key로 쓴다. 계정 교체 때 이전 요청을 취소하고,
// 화면 안에서는 서버가 확인한 선택만 공유한다. 탭 간에는 변경 사실만 보낸다.
export function FriendProvider({ owner, lang, children }) {
  const [friend, setFriend] = useState(common)
  const [status, setStatus] = useState('loading')
  const channel = useRef(null)
  const pending = useRef(null)
  const writing = useRef(false)
  const dirty = useRef(false)

  const request = useCallback(async function send(id) {
    const save = id !== undefined
    if (writing.current) {
      if (!save) dirty.current = true
      return false
    }
    writing.current = save
    pending.current?.abort()
    const controller = new window.AbortController()
    pending.current = controller
    const timeout = window.setTimeout(()=>controller.abort(),12000)
    try {
      const data = await api('/me/avatar', save ? 'PATCH' : 'GET', save ? {avatar_id:id} : undefined, controller.signal, owner)
      if (pending.current !== controller) return false
      if (!data || !Object.hasOwn(data,'avatar_id') || (save && data.avatar_id !== id)) throw new Error()
      setFriend(find(data.avatar_id))
      setStatus('ready')
      if (save) channel.current?.postMessage('changed')
      return true
    } catch {
      if (!save && pending.current === controller) setStatus('failed')
      return false
    } finally {
      window.clearTimeout(timeout)
      if (pending.current === controller) {
        pending.current = null
        writing.current = false
        // 저장 중 다른 탭에서도 저장했다면 마지막 서버 값을 다시 확인한다.
        if (dirty.current) {
          dirty.current = false
          send()
        }
      }
    }
  }, [owner])

  useEffect(()=>{
    const bus = typeof window.BroadcastChannel === 'function' ? new window.BroadcastChannel('pnj-friend') : null
    channel.current = bus
    if (bus) bus.onmessage = () => request()
    request()
    return ()=>{
      bus?.close()
      pending.current?.abort()
      pending.current = null
    }
  }, [request])

  return <Friend.Provider value={{friend, en:lang==='en', status, request}}>{children}</Friend.Provider>
}

// 211에서 승인한 파일만 사용한다. 시험처럼 빌드 지문이 없을 때도 ID와 이미지 등록은 독립적이다.
function photo(file) {
  if (typeof file!=='string' || !/^[a-zA-Z가-힣0-9_-]+\.(?:png|webp)$/.test(file)) return null
  const urls = import.meta.env.PNJ_FRIEND_URLS
  return urls ? urls[file] ?? null : '/friends/'+file
}

// [수업 기반] 01_basic.py 56~83행. 용도별 등록명과 같은 친구의 정면을 순서대로 찾아 중복을 없앤다.
// [추가 개념] 전송 때 사진을 다시 만들지 않고, 인사 중에 현재 친구의 경청 사진 하나만
// 미리 준비한다. decode()가 끝난 사진 중 한 장만 보이므로 늦거나 깨진 사진이 자리를 비우지 않는다.
function Portrait({ friend, purpose, en }) {
  const [ready, setReady] = useState({})
  const greeting = purpose==='greeting'
  const card = photo(friend.card)
  const preferred = photo(friend[purpose])
  const sources = [...new Set([card, preferred, greeting && photo(friend.chat)].filter(Boolean))]
  const visible = ready[preferred] ? preferred : ready[card] ? card : null
  const initials = en ? friend.enMark : friend.koMark
  const crop = friend.profile
  // 원형 프로필은 눈을 위에서 약 43%에 두고, 큰 인사는 위쪽 여백만 조절한다.
  const y = crop?.eye ? 43 - crop.eye * crop.zoom + (crop.y ?? 0) : crop?.y ?? 0
  const style = greeting ? { '--headroom': Math.max(0, 34 - (crop?.eye ?? 28))+'%' } :
    {objectPosition:(crop?.x ?? 50)+'% top', top:y+'%',
      transformOrigin:(crop?.x ?? 50)+'% top', transform:'scale('+(crop?.zoom ?? 1)+')'}
  async function loaded(image, src) {
    let ok = false
    try {
      await image.decode()
      ok = image.naturalWidth > 0
    } catch { /* 손상된 파일은 같은 사람의 정면이나 기존 표식으로 대신한다. */ }
    if (image.isConnected) setReady(old=>({...old, [src]:ok}))
  }
  return <span className={greeting?'friend-mark friend-greeting':'friend-mark'} data-color={friend.color} aria-hidden="true">
    {greeting && <SeoulSky/>}
    {!visible && (greeting ? (friend.id ? <Silhouette kind={friend.silhouette}/> :
      <span className="friend-monogram">{initials}</span>) : initials)}
    <span className={greeting?'friend-welcome-photo':'friend-photo'} style={{background:visible&&!greeting?friend.matte:'transparent'}}>
      {sources.map(src=>ready[src]!==false && <img key={src} alt="" src={src} hidden={visible!==src}
        draggable={false} style={style} onLoad={event=>loaded(event.currentTarget,src)}
        onError={()=>setReady(old=>({...old,[src]:false}))}/>)}
    </span>
  </span>
}

function Mark({ friend, en, purpose='card' }) {
  // 같은 사람의 환영 → 경청에는 로딩 결과를 유지한다. 친구가 바뀌면 이전 요청과 분리한다.
  return <Portrait key={friend.id} friend={friend} en={en} purpose={purpose}/>
}

// 이름 뒤의 조사도 함께 선택한다. 영문에서는 한국어 조사를 쓰지 않는다.
export function FriendName({ withTrip=false, subject=false, mark=false }) {
  const {friend, en} = useContext(Friend)
  const name = en ? friend.en : friend.ko
  const consonant = (friend.ko.charCodeAt(friend.ko.length-1)-0xac00)%28 !== 0
  if (withTrip) return en ? 'Plan with '+name : name+(consonant?'과':'와')+' 여행 찾기'
  if (subject) return en ? 'What '+name+' understood' : name+(consonant?'이':'가')+' 이해한 내용'
  return <>{mark && <Mark friend={friend} en={en}/>}{name}</>
}

export function FriendSetting({ chat=false, welcome=false, listening=true }) {
  const {friend, en, status, request} = useContext(Friend)
  const [open, setOpen] = useState(false)
  const opener = useRef(null)
  const name = en ? friend.en : friend.ko
  const loading = status==='loading'
  const failed = status==='failed'
  const label = failed ? (en?'Retry':'다시 불러오기') : en?'Choose travel friend':'여행 친구 선택'
  const action = <button type="button" ref={opener} disabled={loading} aria-haspopup={failed?undefined:'dialog'}
    aria-label={label+' · '+name} className={chat?'friend-opener':'btn secondary'}
    onClick={()=>failed?request():setOpen(true)}>
    {chat && <><Mark friend={friend} en={en} purpose={welcome?'greeting':listening?'chat':'card'}/><b>{name}</b></>}
    <span>{loading ? (en?'Loading…':'불러오는 중') : failed ? label : chat ? (en?'Change':'친구 변경') : label}</span>
  </button>
  function dismiss() {
    setOpen(false)
    opener.current?.focus({preventScroll:true})
  }
  return <div data-friend={friend.id || 'default'} className={chat?'chat-avatar':'paper friend-setting'}>
    {!chat && <><Mark friend={friend} en={en}/><div>
      <h2>{en?'My travel friend':'나의 여행 친구'}</h2>
      <p>{name}</p>
    </div></>}
    {action}
    {failed && <small role="alert">{en?'Unable to load your choice.':'선택을 불러오지 못했어요.'}</small>}
    {open && <Picker close={dismiss}/>}
  </div>
}

// [수업 기반] 01_basic.py 56~83행의 목록과 사전, 08/02의 94~116행 조건 분기.
// [PnJ 적용] 사진 하나의 오류는 그 친구의 표시만 바꾼다. 나머지 인물과 선택 상태는 독립적이다.

// [추가 개념] 작은 검사 화면에서 투명 여백을 읽는다. 원본 픽셀과 사람의 비율은 바꾸지 않는다.
// 등록 좌표가 맞으면 정밀한 수동값을 유지한다. 교체 후 여백이 4%p 넘게 달라질 때만
// 새 머리~발 범위로 옮긴다. 무릎 위치는 기존 상대 비율로 추정하므로 자세가 바뀌면 다시 살핀다.
function readyBody(image, frame) {
  const canvas = document.createElement('canvas')
  const size = 128
  canvas.width = canvas.height = size
  const context = canvas.getContext('2d')
  context.drawImage(image,0,0,size,size)
  const pixels = context.getImageData(0,0,size,size).data
  let clear=0, visible=0, left=size, right=0, top=size, bottom=0
  for (let i=0;i<size*size;i++) {
    const alpha = pixels[i*4+3]
    if (alpha<10) clear++
    if (alpha<=180) continue
    visible++
    const x=i%size, y=Math.floor(i/size)
    left=Math.min(left,x)
    right=Math.max(right,x+1)
    top=Math.min(top,y)
    bottom=Math.max(bottom,y+1)
  }
  if (Math.min(clear,visible)<size*size*.02) return null
  const head=100*top/size, foot=100*bottom/size, center=50*(left+right)/size
  if (frame.autoFit===false || Math.max(Math.abs(head-frame.head), Math.abs(foot-frame.foot),
    Math.abs(center-frame.center))<=4) return frame
  const knee=head+(foot-head)*(frame.knee-frame.head)/(frame.foot-frame.head)
  return {...frame, head, foot, center, knee}
}

// 서울의 산과 강, 남산의 탑을 선과 면으로만 그린다. 실제 여행 장소나 추천 경로를 나타내지 않는다.
function SeoulSky() {
  return <svg className="friend-sky" aria-hidden="true" viewBox="0 0 800 420" preserveAspectRatio="none">
    <g fill="none" stroke="#fffdf1" strokeWidth="5" strokeLinecap="round" opacity=".87">
      <path d="M130 77h68m-46-9h29M430 49h42m11 0h12m178 49h54m-40-8h23"/>
    </g>
    <path fill="#bdcebf" d="M0 185Q63 126 105 139T228 161Q302 90 370 147T524 153Q578 137 618 163Q711 127 800 148V305H0Z"/>
    <g fill="#789d91" stroke="#789d91" transform="translate(-60 0)">
      <path d="M679 163l3-87h4l4 87M676 75h16l-2 9h-12zM677 68h14l2 5h-18zM682 64l2-36 2 36Z"/>
      <path d="M684 25v46m-5-11h10m-9-5h8" strokeWidth="1.7"/>
    </g>
    <path fill="#9dbca9" d="M0 152q37-27 76-14t105 38q61 13 126 32Q395 159 507 184Q565 199 634 155T800 170V308H0Z"/>
    <path fill="#719689" opacity=".68" d="M0 245v-43h22v-32h8v-7h4v7h10v54h17v-29h22v46h31v-33h31v24h16v-48h26v47h32v-20h41v42h40v-45h21v61h160v-52h17v17h15v-43h29v35h29v-17h30v41h46v-55h19v22h42v-28h18v29h12v-41h17v64h22v-51h24v118H0Z"/>
    <path fill="#a4c7be" d="M0 239h800v181H0z"/>
    <path d="M0 244h800M0 259q40-28 80 0t80 0t80 0t80 0t80 0t80 0t80 0t80 0t80 0t80 0M80 244v29m160-29v29m160-29v29m160-29v29m160-29v29" stroke="#f5f2dc" strokeWidth="3" fill="none"/>
    <path d="M0 281h55m56 10h76m489-12h73m-59 16h110M15 304h109m137-26h63m176 14h126M352 298h47m11 0h12m69-19h36" fill="none" stroke="#f5fae7" strokeWidth="2" strokeLinecap="round" opacity=".7"/>
    <path fill="#b1c9a2" d="M0 277Q65 290 109 306Q258 311 383 313Q653 314 800 274V420H0Z"/>
    <path fill="#d8e4bd" d="M0 292Q219 327 454 309T800 291V420H0Z"/>
    <path fill="#eeebd2" d="M0 307Q215 331 451 317T800 303V405Q615 375 348 394T0 397Z"/>
    <path fill="#e0e9ca" d="M0 378Q305 412 515 383T800 392V420H0Z"/>
  </svg>
}

// 공통 배경 위에 놓는 단색 인물 표식이다. 각 모양은 200×640의 같은 머리·무릎·발 기준을 쓴다.
// 같은 실루엣을 확대하고 내리므로 앞뒤가 바뀌어도 자세나 얼굴 비율은 바뀌지 않는다.
function Silhouette({ kind }) {
  const ribbon = kind==='ribbon'
  const dress = kind==='dress'
  const jacket = kind==='jacket'
  return <svg viewBox="0 0 200 640" className="friend-standin" aria-hidden="true" fill="currentColor">
    {ribbon || dress ? <>
      <path d="M90 70H111L115 100Q155 104 159 147L154 192L130 237H70L49 178Q37 108 83 99Z"/>
      <path d="M60 144Q57 82 65 42Q72 3 102 4Q143 3 144 71Q143 103 158 141L148 186H47Z"/>
      {ribbon && <path d="M99 11C80 -6 61 -3 67 25L89 19L72 49L98 22L135 46L111 19L134 24Q139 -12 99 11Z"/>}
      <path d="M132 120Q156 117 158 152L178 230L173 308Q179 331 168 345Q161 352 161 332L157 335L159 312L151 239L129 179Z"/>
      {ribbon ? <path d="M71 119Q53 103 40 150L33 182L25 127Q38 114 37 105Q35 102 28 112L26 88Q22 84 22 103L17 83Q13 80 15 103L8 86Q4 85 8 105Q-2 90 2 105L11 132Q5 221 32 223Q52 219 67 153Z"/>
        : <path d="M67 107Q44 103 42 154L23 247L44 307Q62 337 76 322L62 297L44 242L69 169Z"/>}
      <path d="M60 392L76 589L66 621Q54 638 72 639H90L98 613L98 401H108L116 588L115 623L124 639L152 638Q158 631 135 608L144 401Z"/>
      <path d={ribbon?'M68 201Q39 248 25 436Q108 459 180 435Q171 292 133 201Z'
        :'M73 193Q38 256 56 333L26 591Q55 618 92 617L128 417L124 616L182 597Q156 484 150 319Q162 272 130 203Z'}/>
      <path fill="white" opacity=".29" d={ribbon?'M65 105Q95 169 131 104Q102 189 65 105M65 212L136 212V217H63Z'
        :'M55 116L142 90L147 107L62 126ZM68 201L134 226L132 232Z'}/>
      {ribbon && <path fill="#fff2d8" d="M82 12L60 2Q53 11 59 25L83 18V12L108 1Q113 10 110 24L83 18Z"/>}
    </> : <>
      <path d="M82 69L78 95L101 123L124 95L117 66Q137 51 130 21Q111 -8 75 15Q53 49 82 69Z"/>
      <path d={jacket?'M68 59Q52 36 68 19L60 20Q85 -9 115 5Q139 3 138 48L132 40L128 59L108 23L83 46L84 34Z'
        :'M66 55L61 27L71 15L69 6Q103 -6 124 9L140 9L132 18L139 44L131 54L123 30L78 26Z'}/>
      <path d="M52 256L39 609L36 623Q17 638 44 639H77L84 610L101 331L121 612L126 639H168Q177 635 153 612L150 257Z"/>
      <path d="M79 86L38 102Q19 110 17 157L9 234L37 312L52 309L33 225L51 157L44 283Q102 294 161 281L151 150L171 235L148 300L163 318Q189 268 190 229L182 127Q179 106 155 100L121 86Z"/>
      {jacket ? <>
        <path d="M81 78L56 94L44 115L33 308L83 307L99 204L117 306H166L152 107L119 79L99 116Z"/>
        <path fill="white" opacity=".25" d="M74 86L99 108L124 86L105 260L102 298L96 289L96 260ZM43 211L78 230L76 235L43 219ZM152 210L123 230L125 235L153 218Z"/>
      </> : <>
        <path d="M40 100L12 114L2 184L51 191L41 257H163L149 190L197 182L185 114L161 101Z"/>
        <path fill="white" opacity=".27" d="M72 88Q98 112 127 88Q100 127 72 88M33 107L151 266L147 284L26 114ZM115 157H145V162H115Z"/>
      </>}
    </>}
  </svg>
}

// [추가 개념] 원본 크기를 기준으로 정한 네 좌표(%)를 배치에 사용한다. 뒤에서는 머리~발,
// 앞에서는 머리~무릎 아래가 보이는 높이다. 원본 한 장의 비율을 유지하고 공통 바닥에서만 자른다.
const fallback = {center:50,head:0,knee:72,foot:100}
function Figure({ friend, seat, selected, select, en, saving }) {
  const src = photo(friend.fullBody)
  const [bounds,setBounds] = useState(undefined)
  const status = !src ? 'missing' : bounds===undefined ? 'loading' : bounds ? 'ready' : 'failed'
  const frame = friend.frame
  const usable = frame && frame.head>=0 && frame.head<frame.knee && frame.knee<frame.foot &&
    frame.foot<=100 && frame.center>0 && frame.center<100
  const loaded = status==='ready' && usable
  const {center,head,knee,foot} = bounds ?? fallback
  const span = foot-head
  const name = en ? friend.en : friend.ko
  // 비율은 유지하고 앞뒤의 표시 높이만 조절한다. 전신이 없는 친구는 공통 기준선을 쓴다.
  const style = {
    '--front-size':(93.5*span/(knee-head)*(loaded ? frame.frontScale ?? 1 : 1))+'%',
    '--back-scale': loaded ? frame.backScale ?? 1 : 1,
  }
  function check(event) {
    try {
      setBounds(readyBody(event.currentTarget, frame))
    } catch {
      setBounds(null)
    }
  }
  return <button type="button" className="friend-figure" data-id={friend.id} style={style}
    data-seat={seat} data-color={friend.color} data-asset={usable?status:'missing'}
    aria-pressed={selected} disabled={saving}
    aria-label={(en?'Preview ':'미리보기 · ')+name} onClick={()=>select(friend.id)}>
    {src && usable && status!=='failed' && <img className="friend-body" alt="" draggable={false}
      src={src} hidden={!loaded} onLoad={check} onError={()=>setBounds(null)}
      style={{height:(10000/span)+'%',top:(-100*head/span)+'%',transform:'translateX(-'+center+'%)'}}/>}
    {!loaded && <Silhouette kind={friend.silhouette}/>}
    <span className="figure-name">{name}</span>
  </button>
}

function Scene({ selection, en, saving, select }) {
  const {draft, slots} = selection
  return <div className="friend-scene" data-preview={draft || 'default'}>
    <SeoulSky/>
    <span className="scene-label" role="status" aria-live="polite" aria-atomic="true">
      <span>{en?'Preview':'미리보기'}</span> <b>{en?find(draft).en:find(draft).ko}</b>
    </span>
    {options.map(f=><Figure key={f.id+photo(f.fullBody)} friend={f} seat={slots.indexOf(f.id)} selected={draft===f.id}
      en={en} saving={saving} select={select}/>)}
    {!draft && <div className="scene-default"><Mark friend={common} en={en}/>{en?common.en:common.ko}</div>}
  </div>
}

function Picker({ close }) {
  const {friend, en, request} = useContext(Friend)
  // 첫 후보를 보여 주는 것과 회원이 저장한 친구는 별개다. 초기화도 저장 전까지는 임시 선택이다.
  const [selection,setSelection] = useState(()=>{
    const draft = friend.id ?? options[0]?.id ?? null
    return {draft,slots:[draft,...options.map(f=>f.id).filter(id=>id!==draft)]}
  })
  const {draft} = selection
  const [state, setState] = useState('idle')
  const dialog = useRef(null)
  const saving = state==='saving'
  const name = f=>en?f.en:f.ko

  useLayoutEffect(()=>{
    const el = dialog.current
    el.showModal()
    const first = el.querySelector('input:checked') || el.querySelector('input')
    first?.focus({preventScroll:true})
    return ()=>el.close()
  }, [])
  function finish() {
    dialog.current?.close()
    close()
  }
  function select(id) {
    if (saving) return
    setSelection(old=>{
      if (!id) return {...old, draft:null}
      const slots = old.slots.slice()
      const seat = slots.indexOf(id)
      slots[seat] = slots[0]
      slots[0] = id
      return {draft:id, slots}
    })
    setState('idle')
  }
  async function save() {
    if (saving || draft===friend.id) return
    setState('saving')
    const ok = await request(draft)
    if (!dialog.current) return
    if (ok) finish()
    else setState('failed')
  }
  return <dialog className="friend-dialog" lang={en?'en':'ko'} ref={dialog}
    aria-labelledby="friend-title" aria-describedby="friend-hint"
    onCancel={event=>{event.preventDefault(); if (!saving) finish()}}>
    <div className="friend-kicker"><Icon name="compass" size={19}/>{en?'My travel friend':'나의 여행 친구'}</div>
    <button className="friend-close" type="button" aria-label={en?'Close':'닫기'} onClick={finish} disabled={saving}>×</button>
    <h2 id="friend-title">{en?'Who would you like to travel with?':'오늘은 누구와 여행 이야기를 나눠볼까요?'}</h2>
    <p id="friend-hint">{en?'Preview a friend, then save your choice. You can change it anytime.':'친구를 눌러 미리 보세요. 여행 친구는 언제든 바꿀 수 있어요.'}</p>
    <div className="friend-layout">
      <fieldset className="friend-grid" disabled={saving} aria-labelledby="friend-title">
        {options.map(f=><label className="friend-choice" key={f.id}>
          <input type="radio" name="travel-friend" value={f.id} checked={draft===f.id}
            onChange={()=>select(f.id)} aria-label={name(f)}/>
          <Mark friend={f} en={en}/>
          <strong>{name(f)}<small>{en?f.ko:f.en}</small></strong>
          <span className="friend-check">{draft===f.id && <Icon name="check" size={15}/>}</span>
        </label>)}
      </fieldset>
      <Scene selection={selection} en={en} saving={saving} select={select}/>
    </div>
    {options.some(f=>!f.fullBody) && <p className="friend-hint">{en?'You can choose a silhouette, too.':'실루엣으로 보이는 친구도 선택할 수 있어요.'}</p>}
    {state==='failed' && <p role="alert" className="error">{en?'Could not confirm your change. Please retry.':'저장 결과를 확인하지 못했어요. 다시 시도해 주세요.'}</p>}
    <div className="friend-footer">
      <div className="friend-preview">
        <div><span>{en?'Current travel friend':'현재 여행 친구'}</span><strong>{name(friend)}</strong></div>
        <button type="button" className="text-button" disabled={saving || draft===null}
          onClick={()=>select(null)}>{en?'Use default':'기본으로 돌아가기'}</button>
      </div>
      <div className="friend-buttons">
        <button type="button" className="btn secondary" onClick={finish} disabled={saving}>{en?'Cancel':'취소'}</button>
        <button type="button" className="btn primary" disabled={saving || draft===friend.id} onClick={save}>
          {saving ? (en?'Saving…':'저장 중…') : state==='failed' ? (en?'Retry':'다시 시도') :
            draft ? (en?'Choose this friend':'이 친구와 함께하기') : (en?'Save default':'기본으로 저장')}
          <Icon name="arrow" size={17}/>
        </button>
      </div>
    </div>
  </dialog>
}
