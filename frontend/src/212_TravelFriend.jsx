// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·딕셔너리, 08/02 조건 분기 94~112행.
// [PnJ 적용] 로그인한 회원의 선택 ID와 211 목록 → 이름·표식과 선택 창. 추천 입력에는 쓰지 않는다.
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import catalog from './211_travel_friends.json'
import { firstPose, stillPose, useFriendMotion } from './279_FriendMotion.jsx'
import { profileStyle } from './222_chat_expression.js'
import { Rooftop, useRooftop } from './292_Rooftop.jsx'
import './213_friend.css'

const options = catalog.friends.filter(f=>f.active).sort((a,b)=>a.order-b.order)
const common = { id:null, ko:'PnJ 여행 친구', en:'PnJ travel friend', koMark:'PnJ', enMark:'PnJ', color:'common' }
const find = id => options.find(f=>f.id === id) || common
const Friend = createContext(null)

// [PnJ 적용] 네 명을 함께 보여 주는 수첩·공통 대기 전용. 개인 동작이나 요청 수명과 분리한다.
// 실패해도 안내와 취소 버튼은 남기고, 다음 진입에서 다시 시도할 수 있다.
export function TripGroup({variant, children}) {
  const photo = import.meta.env.PNJ_GROUP_PHOTO
  const waiting = variant==='wide' || variant==='compact'
  return <span className={'trip-group trip-group--'+variant+(variant==='wide'?' chat-wait':'')}
    role={waiting?'status':undefined}>
    {photo && <span className="group-picture" aria-hidden="true">
      <img src={photo} alt="" width="2112" height="1600" decoding="async" onError={e=>{ e.currentTarget.hidden=true }}/>
    </span>}
    {children && <span className="group-message">{children}</span>}
  </span>
}

// [추가 개념] App의 회원 ID를 key로 쓴다. 계정 교체 때 이전 요청을 취소하고,
// 화면 안에서는 서버가 확인한 선택만 공유한다. 탭 간에는 변경 사실만 보낸다.
export function FriendProvider({ owner, lang, children }) {
  // 계정별 Provider가 사라질 때 함께 폐기한다. 디스크나 요약 저장소에는 복사하지 않는다.
  const [daily]=useState(()=>new Map())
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

  return <Friend.Provider value={{daily, friend, owner, en:lang==='en', status, request}}>{children}</Friend.Provider>
}

// 211에서 승인한 파일만 사용한다. 시험처럼 빌드 지문이 없을 때도 ID와 이미지 등록은 독립적이다.
function photo(file) {
  if (typeof file!=='string' || !/^[A-Za-z]+\/[a-zA-Z가-힣0-9_-]+\.(?:png|webp)$/.test(file)) return null
  const urls = import.meta.env.PNJ_FRIEND_URLS
  return urls ? urls[file] ?? null : '/friends/'+file
}

// 비회원 표지에서만 대표 사진을 쓴다. 홈·대화는 회원의 선택을 그대로 표시한다.
export function CoverFriend() {
  const image = photo(find('yuri').card)
  return image && <Presentation image={image} sources={[image]} purpose="cover"/>
}

// [수업 기반] 01_basic.py 56~83행. 용도별 등록명과 같은 친구의 정면을 순서대로 찾아 중복을 없앤다.
// [추가 개념] 전송 때 사진을 다시 만들지 않고, 인사 중에 현재 친구의 경청 사진 하나만
// 미리 준비한다. decode()가 끝난 사진 중 한 장만 보이므로 늦거나 깨진 사진이 자리를 비우지 않는다.
function Portrait({ friend, purpose, en, expression, upper, action, event }) {
  const motion = useFriendMotion(friend, action, event, upper)
  const [ready, setReady] = useState({})
  const previous = useRef(null)
  const greeting = purpose==='greeting'
  const card = photo(friend.card)
  const chat = purpose==='chat'
  const listening = photo(friend.chat)
  // 211의 같은 역할에 새 전용 사진을 등록하면 기존 대체 표정보다 우선한다.
  // 제작자 비교용 사진은 여기서 쓰지 않는다. 실패 시에도 본인의 경청·정면으로 돌아간다.
  const role = chat && catalog.reactions[expression]
  const dedicated = chat && friend.expressions?.[expression]
  const active = dedicated && !dedicated.previewOnly && photo(dedicated.file)
  const fallback = ['present','success','bright','guide','letsgo','profile'].includes(expression) ? expression : role?.fallback
  const variant = chat && (active ? dedicated : expression!=='welcome' && friend.expressions?.[fallback])
  // 소개 첫 장을 불러올 때 이미 양손을 펼친 예전 사진이 먼저 나타나지 않게 한다.
  const still = action==='present' && stillPose(friend,motion)
  const preferred = still || (variant && !variant.previewOnly ? photo(variant.file) :
    chat && ['present','success','guide','letsgo'].includes(fallback) ? photo(friend[fallback]) :
    chat && expression==='welcome' ? photo(friend.greeting) || card :
    chat && (fallback==='bright' || fallback==='profile') ? card : photo(friend[purpose]))
  // 한 친구 안에서 이미 디코딩한 사진만 남긴다. 새 표정 도착 전·실패 시엔
  // 경청 → 정면 → 고유 표식 순으로 표시한다. 다른 표정이나 다른 사람을 빌리지 않는다.
  const alternate = (!card || ready[card]===false) && (listening || photo(friend.greeting))
  // 기분 입력은 전용 원고가 실패하기 전까지 다른 표정을 먼저 띄우지 않는다.
  const waiting = greeting && friend.greeting && preferred && ready[preferred]!==false
  // 최근에 읽은 파일과 실제로 표시한 자세는 다르다. 새 컷을 해독하는 동안에만
  // 직전 자세를 유지한다. 명백한 실패는 정면으로 복구하고 친구 교체 시 Mark의 key로 폐기한다.
  const holding = !waiting && !motion?.src && preferred && ready[preferred]===undefined && previous.current
  const sources = waiting ? [preferred] : [...new Set([card, (greeting || chat) && listening, preferred, alternate, holding].filter(Boolean))]
  const visible = motion?.src || holding || (waiting ? ready[preferred] && preferred :
    [preferred, chat && listening, card, alternate].find(src=>src && ready[src]))
  useLayoutEffect(()=>{previous.current=visible},[visible])
  const initials = en ? friend.enMark : friend.koMark
  const crop = visible && variant && preferred===visible ? {...friend.profile,...variant} : friend.profile
  const style = upper ? undefined : greeting ? { '--headroom': Math.max(0, 34 - (crop?.eye ?? 28))+'%' } : profileStyle(crop)
  async function loaded(image, src) {
    let ok = false
    try {
      await image.decode()
      ok = image.naturalWidth > 0
    } catch { /* 손상된 파일은 같은 사람의 정면이나 기존 표식으로 대신한다. */ }
    if (image.isConnected) setReady(old=>({...old, [src]:ok}))
  }
  return <span className={greeting?'friend-mark friend-greeting':upper?'friend-mark companion-upper':'friend-mark'}
    data-expression={greeting?'welcome':chat?expression:'profile'} data-color={friend.color} aria-hidden="true">
    {!visible && (greeting ? (friend.id ? <Silhouette kind={friend.silhouette}/> :
      <span className="friend-monogram">{initials}</span>) : initials)}
    <span className={greeting?'friend-welcome-photo':'friend-photo'} style={{background:visible&&!greeting?friend.matte:'transparent'}}>
      {motion?.src && <img {...motion} alt="" draggable={false} style={style}/>}
      {sources.map(src=>ready[src]!==false && <img key={src} alt="" src={src} hidden={!!motion?.src || visible!==src}
        draggable={false} style={style} onLoad={event=>loaded(event.currentTarget,src)}
        onError={()=>setReady(old=>({...old,[src]:false}))}/>)}
    </span>
  </span>
}

function Mark({ friend, en, purpose='card', expression, upper, action, event }) {
  // 같은 사람의 환영 → 경청에는 로딩 결과를 유지한다. 친구가 바뀌면 이전 요청과 분리한다.
  return <Portrait key={friend.id} friend={friend} en={en} purpose={purpose} expression={expression} upper={upper} action={action} event={event}/>
}

// 이름 뒤의 조사도 함께 선택한다. 영문에서는 한국어 조사를 쓰지 않는다.
export function FriendName({ withTrip=false, subject=false, mark=false, editing=false, social=false }) {
  const {friend, en} = useContext(Friend)
  const name = en ? friend.en : friend.ko
  const consonant = (friend.ko.charCodeAt(friend.ko.length-1)-0xac00)%28 !== 0
  if (social) return en ? 'Talk with '+name : name+(consonant?'과':'와')+' 대화하기'
  if (editing) return en ? <><span className="talk-title-long">Travel talk with </span>{name}</> : <>{name}<span className="talk-title-long">{consonant?'과':'와'} 여행 이야기</span></>
  if (withTrip) return en ? 'Plan with '+name : name+(consonant?'과':'와')+' 여행 찾기'
  if (subject) return en ? 'What '+name+' understood' : name+(consonant?'이':'가')+' 이해한 내용'
  return <>{mark && <Mark friend={friend} en={en}/>}{name}</>
}

// 261은 상단 한 자리에 최신 발화의 표정만 표시한다. 보유하지 않은 표정은 같은 친구의 사진으로 돌아간다.
export function EditPortrait({ expression='listening', upper=false, action, event, proposal=false }) {
  const {friend, en} = useContext(Friend)
  // 제안 소개를 마치면 오른쪽 변경안에 시선을 유도한다. 저장 확인은 한 번만 축하한다.
  const [settled,setSettled]=useState(null)
  const success=expression==='success'
  useEffect(()=>{
    if (!success && !(proposal && friend.expressions?.revise)) return
    const timer=window.setTimeout(()=>setSettled({event,friend,expression}),2400)
    return ()=>window.clearTimeout(timer)
  },[success,proposal,friend,event,expression])
  const done=settled?.friend===friend && settled.event===event && settled.expression===expression
  if (done && success) expression='listening'
  if (done && proposal && friend.expressions?.revise) {
    expression='revise'
    action=null
  }
  // 끄덕임 원고가 없는 친구는 기존 답변 동작을 유지한다. 한 자리에 한 동작만 재생한다.
  const gesture = action==='nod' && !friend.motions?.nod ? 'chat' : action
  return <Mark friend={friend} en={en} purpose="chat" expression={expression} upper={upper} action={gesture} event={event}/>
}

// 계정·여행·친구가 바뀌면 268의 메모리도 새로 만든다. 외형 ID를 서버 요청에 싣지 않는다.
export function SocialSession({ children }) {
  const {owner, friend, status, daily} = useContext(Friend)
  return children(owner, friend.id, status, daily)
}

// [수업 기반] 01_basic.py 69~83행. 같은 친구 안에서 사용처별로 허용된 사진만 찾는다.
// [PnJ 적용] 대화와 결과에는 52px 프로필이 있고, 여행 상세에는 프로필이 없어서
// 전용 손짓이 없는 친구는 상세 상단에만 정면을 한 번 표시한다.
export function TripPresenter({purpose='present', expression, event}) {
  const {friend, status, en} = useContext(Friend)
  // 저장 상세의 안내·출발 동작은 각 영역이 실제로 보일 때 한 번만 준비한다.
  const area = useRef(null)
  const [appearance] = useState(()=>({}))
  const [visible,setVisible] = useState(null)
  const scene=friend.expressions?.[expression]
  const pose=purpose!=='preparing' && scene && !scene.previewOnly && photo(scene.file)
  const arrival = pose ? null : purpose==='guide' ? 'guide' : purpose==='letsgo' ? 'wave' : null
  const action = arrival || (purpose==='present' ? 'present' : purpose==='preparing' && expression==='thinking' ? 'think' : null)
  useLayoutEffect(()=>{
    if (!arrival || !friend.motions?.[arrival] || !area.current || !window.IntersectionObserver) return
    const watcher = new window.IntersectionObserver(([item])=>setVisible(item.intersectionRatio>=.5),{threshold:.5})
    watcher.observe(area.current)
    return ()=>watcher.disconnect()
  },[friend,arrival,status])
  const trigger = arrival ? visible && appearance : event
  const motion = useFriendMotion(friend,action,status==='ready'?trigger:null)
  if (status !== 'ready' || !friend.id) return null
  const preparing = purpose==='preparing'
  // 074가 실제 조회 신호를 받은 뒤에만 생각으로 전환한다. 조용한 대화는 경청을 유지한다.
  const thinking = expression==='thinking' && friend.expressions?.thinking
  const starting = (visible===null || motion?.preparing) && firstPose(friend,arrival)
  const image = preparing ? (thinking && !thinking.previewOnly && photo(thinking.file)) :
    pose || starting || (action==='present' && stillPose(friend,motion)) || photo(friend[purpose])
  const alternate = arrival && photo(friend.motions?.[arrival]?.[1])
  const sources = [...new Set([image, photo(friend[purpose]),
    alternate, (preparing || purpose==='present') && photo(friend.chat), photo(friend.card), photo(friend.greeting)].filter(Boolean))]
  // 전용 출발 손짓이 없으면 안내에 이미 있는 정면을 중복 표시하지 않는다.
  if (purpose==='letsgo' && !friend.letsgo) return null
  return <Presentation key={friend.id+purpose} area={area} purpose={purpose} image={image} sources={sources}
    alternate={alternate} layout={purpose==='guide' ? friend.guideLayout : undefined}
    initials={en ? friend.enMark : friend.koMark} motion={motion}/>
}

function Presentation({image, purpose, sources, motion, area, initials, layout, alternate}) {
  // 친구별로 로딩 결과를 분리한다. 실패한 URL은 재요청하지 않고 다음 사진만 읽는다.
  // 먼저 본 경청 사진은 생각 이미지가 준비되는 동안에만 유지한다.
  const [decoded, setDecoded] = useState({})
  const target = sources.find(url=>decoded[url]!==false)
  if (!target) return initials ? <div className="trip-present" data-purpose="portrait" data-role={purpose}>{initials}</div> : null
  const visible = sources.find(url=>decoded[url])
  const kind = ['preparing','present'].includes(purpose) || target===image || target===alternate ? purpose : 'portrait'
  function done(url, ok) {
    setDecoded(prev=>({...prev,[url]:ok}))
  }
  return <div ref={area} className="trip-present" data-purpose={kind} data-role={purpose} data-layout={layout} aria-hidden="true">
    {motion?.src && <img {...motion} alt="" draggable={false} data-present="ready"/>}
    {sources.filter(url=>url===target || url===visible).map(url=>
      <img key={url} data-present={!motion?.src && url===visible?'ready':'loading'} hidden={!!motion?.src || (!!visible && url!==visible)}
        src={url} alt="" loading={purpose==='letsgo'?'lazy':'eager'} draggable={false}
        onLoad={e=>e.currentTarget.decode().then(()=>done(url,true),()=>done(url,false))}
        onError={()=>done(url,false)}/>)}
  </div>
}

export function FriendSetting({ chat=false, welcome=false, listening=true, expression='listening', reply }) {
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
    {chat && <><Mark friend={friend} en={en} expression={expression} action={reply && 'chat'} event={reply} purpose={welcome?'greeting':listening?'chat':'card'}/><b>{name}</b></>}
    <span>{chat && <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none"
      stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 8h17l-4-4m5 12H4l4 4"/>
    </svg>}{loading ? (en?'Loading…':'불러오는 중') : failed ? label : chat ? (en?'Change':'친구 변경') : label}</span>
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
  // 캔버스 권한이 없을 때도 승인된 전신의 머리·발 기준으로 선택을 계속할 수 있다.
  if (!context) return frame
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
  // 실제 승인 전신이 없거나 손상된 경우에만 같은 친구의 기존 전신을 한 번 시도한다.
  const primary = photo(friend.fullBody)
  const [backup,setBackup] = useState(!primary)
  const src = backup ? photo(friend.fullBodyFallback) : primary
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
  function failed() {
    if (!backup && photo(friend.fullBodyFallback)) setBackup(true)
    else setBounds(null)
  }
  function check(event) {
    try {
      const bounds = readyBody(event.currentTarget, frame)
      if (bounds) setBounds(bounds)
      else failed()
    } catch {
      failed()
    }
  }
  return <button type="button" className="friend-figure" data-id={friend.id} style={style}
    data-seat={seat} data-color={friend.color} data-asset={usable?status:'missing'}
    aria-pressed={selected} disabled={saving}
    aria-label={(en?'Preview ':'미리보기 · ')+name} onClick={()=>select(friend.id)}>
    <span className="shoe-plane" aria-hidden="true"><span className="shoe-shadow"/><span className="shoe-shadow"/></span>
    {src && usable && status!=='failed' && <img className="friend-body" alt="" draggable={false}
      key={src} src={src} hidden={!loaded} onLoad={check} onError={failed}
      style={{height:(10000/span)+'%',top:(-100*head/span)+'%',transform:'translateX(-'+center+'%)'}}/>}
    {!loaded && <Silhouette kind={friend.silhouette}/>}
    <span className="figure-name">{name}</span>
  </button>
}

function Scene({ selection, en, saving, select, roof }) {
  const {draft, slots} = selection
  return <Rooftop roof={roof} preview={draft || 'default'} en={en}>
    <span className="scene-label" role="status" aria-live="polite" aria-atomic="true">
      <span>{en?'Preview':'미리보기'}</span> <b>{en?find(draft).en:find(draft).ko}</b>
    </span>
    {options.map(f=><Figure key={f.id+photo(f.fullBody)} friend={f} seat={slots.indexOf(f.id)} selected={draft===f.id}
      en={en} saving={saving} select={select}/>)}
    {!draft && <div className="scene-default"><Mark friend={common} en={en}/>{en?common.en:common.ko}</div>}
  </Rooftop>
}

function Picker({ close }) {
  const roof = useRooftop()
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
    <p id="friend-hint" className={roof.state==='error'?'roof-error':undefined}>
      <span className="roof-status" role="status">{roof.state==='error'
        ? (en?'Night view unavailable. Select Night to retry.':'야경을 못 불러왔어요. 밤을 다시 눌러 주세요.')
        : ''}</span>
      <span>{en?'Preview a friend, then save your choice. You can change it anytime.':'친구를 눌러 미리 보세요. 여행 친구는 언제든 바꿀 수 있어요.'}</span>
    </p>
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
      <Scene roof={roof} selection={selection} en={en} saving={saving} select={select}/>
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

// [PnJ 적용] 이번 일차의 실제 근거 중 한 가지만 앞에 두고, 같은 친구의 사진만 사용한다.
export function TripHint({course, day, checks}) {
  const {friend,en}=useContext(Friend)
  const stats=day.mode_summary
  const notes=en && stats?.notes_en || stats?.notes || []
  const change=stats?.status==='conflict'
  const access=checks.some(t=>/안전|휠체어|알레르|접근/.test(t))
  const pending=['unknown','error'].includes(day.weather?.status) || course.weather_pending || /미확인|확인하지 못|확인할 수 없/.test(course.weather_notice)
  const checkIn=day.slots?.some(s=>s.status==='visit' && s.id===day.lodging_request?.place_id && s.from && (s.from>='21:00'||s.from<'06:00'))
  const late=stats?.return_min>0 && stats?.end && Number(stats.end.split(':')[0])<6
  const hours=day.slots?.some(s=>s.status==='visit' && !s.hours_checked)
  const facts=[...new Set([...checks,day.weather?.message,course.weather_notice,...notes].filter(Boolean))]
  if(!facts.length && !change && !hours && !late && !checkIn && !pending && !stats?.travel_min) return null
  // 안전·일정 점검은 반가운 소식이 아니다. 민은 이때 확인 질문을 쓴다.
  const face=change || access ? (friend.reviewFace || 'surprised') : checkIn || late || pending || checks.length || hours ? 'thinking' : 'present'
  const [ko,english]=access ? ['방문 전 안전과 이용 조건을 확인','Check safety and access requirements'] :
    stats?.status==='conflict' ? ['저장 전에 겹치는 시간을 조정','Resolve overlapping times before saving'] :
    checkIn ? ['늦은 입실이 가능한지 숙소에 확인','Check late arrival with your hotel'] :
    late ? ['심야 이동과 숙소 재입실을 확인','Check late travel and hotel re-entry'] :
    pending ? ['출발 전 날씨를 다시 확인','Forecast unavailable. Check again before departure'] :
    checks.length ? ['방문 전에 이용 조건을 확인','Check admission requirements'] :
    hours ? ['방문 전에 운영 시간을 확인','Check opening hours before visiting'] :
    stats?.travel_min ? ['실제 이동 시간을 확인','Check travel times before leaving'] :
    ['출발 전에 일정 안내를 확인','Review the itinerary notes']
  const phrase=en ? english+'.' : ko+(friend.id==='yuri'?'해야 해요!':'해 주세요.')
  const label=<><Mark friend={friend} en={en} purpose="chat" expression={face}/><span>{phrase}</span></>
  return <div className="trip-hint" data-face={face}>{facts.length ?
    <details key={day.day_index} onKeyDown={event=>{
      if(event.key==='Escape'){event.currentTarget.open=false;event.currentTarget.querySelector('summary').focus()}
    }}><summary>{label}</summary><ul>{facts.map(t=><li key={t}>{t}</li>)}</ul></details> : <div>{label}</div>}</div>
}
