// [수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행 상태별 분기,
// 01_Python/01_basic.py 69~83행 목록·딕셔너리. [PnJ 적용] 현재 계획 또는 임시 후보 → 한 창에서 대화·제안·동의.
// [추가 개념] 말풍선은 이 창의 메모리에만 쌓고, 다음 요청에는 서버가 정리한 조건과 새 발화만 보낸다.
import { useLayoutEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { EditPortrait, FriendName } from './212_TravelFriend.jsx'
import { Icon } from './011_TravelArt.jsx'
import { CourseMap } from './248_CourseMap.jsx'

function useChatWindow(modal,input,visible) {
  useLayoutEffect(()=>{
    if(!visible)return
    const el=modal.current
    const opener=document.activeElement
    const address=window.location.href
    const top=window.scrollY
    // 브라우저 기록에는 여행이나 대화 정보 없이 창 열림 여부만 남긴다.
    if(!window.history.state?.pnjEditing) window.history.pushState({...window.history.state,pnjEditing:true},'')
    function back(){
      if(window.location.href===address && !window.history.state?.pnjEditing) el.requestClose()
    }
    window.addEventListener('popstate',back)
    el.showModal()
    document.dispatchEvent(new window.Event('pnj-travel-open'))
    const viewport=window.visualViewport
    function measure(){
      const height=viewport?.height || window.innerHeight
      const offset=viewport?.offsetTop || 0
      el.dataset.short=String(height<470)
      el.style.setProperty('--editor-space',height+'px')
      el.style.setProperty('--editor-top',offset+'px')
      el.style.setProperty('--editor-floor',Math.max(0,window.innerHeight-height-offset)+'px')
    }
    measure()
    viewport?.addEventListener('resize',measure)
    viewport?.addEventListener('scroll',measure)
    // 모바일 첫 화면에서는 키보드가 인사를 가리지 않도록 터치 전까지 열지 않는다.
    if(window.matchMedia('(pointer:fine)').matches) input.current?.focus({preventScroll:true})
    return ()=>{
      viewport?.removeEventListener('resize',measure)
      viewport?.removeEventListener('scroll',measure)
      window.removeEventListener('popstate',back)
      el.close()
      // 폭이 바뀌면 254가 왼쪽 메뉴를 하단 메뉴로 교체한다. 사라진 버튼 대신 같은 여행의 새 버튼으로 복귀한다.
      if(window.location.href===address) {
        const button=opener?.isConnected && opener!==document.body ? opener : document.querySelector('.trip-amend')
        button?.focus({preventScroll:true})
        window.scrollTo({top,behavior:'instant'})
      }
    }
  },[modal,input,visible])
}

// 사진의 출처가 있어도 현재 브라우저에서 열리지 않으면 순번을 주지 않는다.
// 같은 호텔의 다른 공개 사진까지만 시도한다. 재시도와 닫기가 가능하도록 대기를 제한한다.
async function readHotel(hotel,signal){
  for(const photo of hotel.photos || []) {
    if(signal.aborted) break
    if(!photo.url || !photo.source || !photo.source_url || !photo.license) continue
    if(!/^https?:\/\//.test(photo.source_url) ||
        !/^\/api\/place-photos\/[^/]+\.(?:jpg|png)$|^https:\/\/tong\.visitkorea\.or\.kr\/cms\//i.test(photo.url)) continue
    const img=new window.Image()
    img.referrerPolicy='no-referrer'
    img.src=photo.url
    const cancel=()=>img.removeAttribute('src')
    const timer=window.setTimeout(cancel,5500)
    signal.addEventListener('abort',cancel,{once:true})
    try {
      await img.decode()
      if(!signal.aborted && img.naturalWidth && img.naturalHeight)
        return {...hotel,photo:{...photo,width:img.naturalWidth,height:img.naturalHeight}}
    } catch { /* 404·손상·시간 초과는 대체 그림으로 채우지 않는다. */ }
    finally {
      window.clearTimeout(timer)
      signal.removeEventListener('abort',cancel)
    }
  }
  return null
}

async function verifiedResponse(data,signal,en){
  if(!data?.hotels?.length) return data
  const checked=await Promise.all(data.hotels.map(h=>h.no_photo ? h : readHotel(h,signal)))
  const hotels=checked.filter(Boolean)
  // 후보가 줄면 “두 번째”는 실제로 보인 두 번째 호텔이어야 한다. 추가 사진 조회는 순번을 바꾸지 않는다.
  const context=data.more_photos ? data.context : {...data.context,hotel_ids:hotels.map(h=>h.id)}
  if(hotels.length) return {...data,hotels,context}
  return {
    context, retry:true,
    message:context?.wide ?
      (en?'The photos didn’t load. Retry or include hotels without photos.':
        '사진이 열리지 않아요. 다시 시도하거나 사진 없이도 살펴볼까요?') :
      en?'I couldn’t open the hotel photos. Try again or widen the search.':
      '호텔 자료는 찾았지만 사진을 불러오지 못했어요. 다시 시도하거나 범위를 넓혀 볼까요?',
    choices:[...(!context?.wide ? [{label:en?'Widen search':'범위 넓히기'}] : []),
      {label:en?'Include hotels without photos':'사진 조건 풀기'}],
  }
}

function HotelCard({hotel,number,en,choose,selected,busy}) {
  const {photo,name,current}=hotel
  return <article className="edit-hotel" data-id={hotel.id} data-current={!!current} data-selected={selected}>
    <div className="edit-hotel-main">
      {photo ? <img src={photo.url} alt={en?name+' photo':name+' 사진'} referrerPolicy="no-referrer"
        width={photo.width} height={photo.height}/> :
        <span className="edit-no-photo">{en?'No verified photo':'사진 미확인'}</span>}
      <div>
        <strong>{number && number+'. '}{name}</strong>
        {current && <p><b>{en?'Current stay':'현재 숙소'}</b></p>}
        <p>{hotel.district || hotel.address}</p>
        {(!current || hotel.distance_m>0) && <p>{hotel.reason}</p>}
      </div>
    </div>
    {photo && <a href={photo.source_url} target="_blank" rel="noreferrer">
      {en?'Photo':'사진 출처'} · {photo.source} · {photo.license} ↗
    </a>}
    {choose && !current && <button className="primary" type="button" aria-pressed={selected} disabled={busy}
      aria-label={(en?'Switch to this hotel':'이 호텔로 수정하기')+' · '+name}
      onClick={()=>choose({hotel_id:hotel.id,stay_id:hotel.stay_id,stay_night:hotel.stay_night,
        text:en?'Switch to this hotel':'이 호텔로 바꿔 줘',label:name+(en?' · Switch here':' · 이 호텔로 바꿔 줘')})}>
      {selected && busy ? (en?'Checking…':'계산 중…') : en?'Switch to this hotel':'이 호텔로 수정하기'}
    </button>}
  </article>
}

function TimeChanges({before,after,en}) {
  const values=[['travel_min','예상 이동','Travel estimate'],['travel_m','경로 거리','Route distance'],
    ['straight_m','직선 합계','Straight-line total'],['visit_min','체류','Stay'],
    ['buffer_min','완충','Buffer'],['free_min','자유시간','Free time']]
  const measure=(key,n)=>Number.isFinite(n)?n+(key.endsWith('_m')?' m':en?' min':'분'):en?'Unknown':'미확인'
  return <dl>{values.map(([key,ko,eng])=>{
    const old=before?.[key], next=after?.[key]
    return <div key={key}><dt>{en?eng:ko}</dt>
      <dd>{measure(key,old)} → {measure(key,next)}</dd></div>
  })}</dl>
}

function ChangedDay({day,old,course,en,evidence}){
  // 첫날 숙소를 바꾸면 이튿날 출발까지 달라질 수 있다. 영향받은 날만 새 약도와 함께 보여 준다.
  const [open,setOpen]=useState(false)
  const before=old?.mode_summary, after=day.mode_summary
  const duration=minutes=>Number.isFinite(minutes)?minutes+(en?' min':'분'):en?'Unknown':'미확인'
  const distance=s=>Number.isFinite(s?.straight_m)?s.straight_m+'m':en?'Unknown':'미확인'
  return <details className="edit-metrics" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>
      {en?'Day '+day.day_index+' · Route and time':day.day_index+'일차 · 동선과 시간'}
      <span>{en?'Travel est. ':'예상 이동 '}{duration(before?.travel_min)} → {duration(after?.travel_min)}</span>
      <span>{en?'Straight-line total ':'직선 합계 '}{distance(before)} → {distance(after)}</span>
    </summary>
    {open && <>
      {evidence && <p>{evidence}</p>}
      <TimeChanges before={before} after={after} en={en}/>
      {day.from_lodging && <p>{en?'From':'출발 숙소'} · {day.from_lodging}</p>}
      <CourseMap day={day} course={course} style={course.style} en={en} selected/>
    </>}
  </details>
}

// 추가안은 원래 순서와 방문 시각, 변경하지 않는 날짜가 모두 맞는지 화면에서도 확인한다.
function sameValue(a,b){
  if(a===b) return true
  if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false
  const keys=Object.keys(a)
  return keys.length===Object.keys(b).length && keys.every(k=>Object.hasOwn(b,k)&&sameValue(a[k],b[k]))
}

function intact(original,data){
  const {new_id:key,course,day}=data
  if(!key || data.action!=='add'|| !course?.days || course.days.length!==original.days.length)return false
  const ids=course.days.flatMap(d=>d.stops.map(s=>s.place.id))
  if(!sameValue(ids,course.stop_ids) || ids.filter(k=>k===key).length!==1 ||
    !sameValue(ids.filter(k=>k!==key),original.stop_ids))return false
  return course.days.every((d,i)=>{
    const old=original.days[i]
    if(d.day_index!==day)return sameValue(old,d)
    const visits=a=>a.slots.filter(s=>s.status==='visit'&&s.id!==key).map(s=>[s.id,s.from,s.to])
    return d.date===old.date && sameValue(old.stops,d.stops.filter(s=>s.place.id!==key)) &&
      sameValue(visits(d),visits(old)) && d.slots.some(s=>s.status==='visit'&&s.id===key)
  })
}

function AddedVisit({proposal,original,changed,en}){
  const delta=key=>{
    const old=original.mode_summary?.[key], next=changed.mode_summary?.[key]
    if(!Number.isFinite(next)||!Number.isFinite(old))return en?'Unknown':'미확인'
    return (next>old?'+':'')+(next-old)+(en?' min':'분')
  }
  const fixed=original.stops.filter(s=>s.fixed_time||s.reserved).map(s=>s.place.name_ko)
  return <div className="added-visit">
    <div>{proposal.insert_after && <span>{proposal.insert_after} → </span>}
      <b>+ {proposal.after}</b>{proposal.insert_before && <span> → {proposal.insert_before}</span>}</div>
    <div>{en?'Travel est. ':'예상 이동 '}{delta('travel_min')} · {en?'Free time ':'자유시간 '}{delta('free_min')}</div>
    {fixed.length>0 && <div>{en?'Kept · ':'그대로 · '}{fixed.join(', ')}</div>}
  </div>
}

function Proposal({entry,en,saved}){
  const {proposal,course}=entry
  const {before,after,action,last,day}=proposal
  const original=course.days.find(d=>d.day_index===day)
  const changed=proposal.course.days.find(d=>d.day_index===day)
  const slots=(changed.slots||[]).filter(v=>v.status==='visit' && !original?.stops.some(s=>s.place.id===v.id))
  const dayName=en?'Day '+day:day+'일차'
  return <section className="edit-diff">
    <strong>{dayName} · {action==='add'?((en?'Add one stop · ':'한 곳 추가 제안 · ')+(proposal.position||1)):en?'Proposed change':'일정 변경안'}</strong>
    {action==='add'?<AddedVisit proposal={proposal} original={original} changed={changed} en={en}/>:<dl>
      <dt>{en?'Before':'기존'}</dt><dd>{before}</dd>
      <dt>{en?'After':'변경'}</dt><dd><strong>{action==='store' && '+ '}{after || (en?'Skip':'방문 제외')}</strong></dd>
    </dl>}
    {slots.map(v=><p key={v.id}>{v.from} – {v.to} · {en?'Suggested time · verify hours':'제안 시각 · 영업 확인 필요'}</p>)}
    {last && <p>{en?'Mark visited through ':'방문 기록 반영 · '}{last}{!en&&'까지'}</p>}
    {!saved && <p>{en?'Only this option changes until you choose it.':'코스 선택 전까지 추천안에만 반영돼요.'}</p>}
    {proposal.course.days.filter(d=>(proposal.affected_days || [day]).includes(d.day_index)).map(d=>
      <ChangedDay day={d} evidence={proposal.evidence} key={d.day_index} course={proposal.course}
        old={course.days.find(prev=>prev.day_index===d.day_index)} en={en}/>)}
  </section>
}

// [PnJ 적용] 변경 내용은 말풍선에서 자세히 보고, 실행은 키보드 위 한 곳에서만 한다.
function hotelName(course,day,name){
  const night=course.days.find(d=>d.day_index===day)?.lodging_request
  return course.days.flatMap(d=>d.stops).find(s=>s.place.id===night?.place_id)?.place.name_en || name
}

function ApplyChange({entry,en,cancel,busy}){
  const {day,action,before,after,affected_days:days=[],course}=entry.proposal
  const date=course.days.find(d=>d.day_index===day)?.date?.slice(5).replace('-','/')
  const hotel=action==='hotel'
  const unresolved=hotel && course.request_evidence?.some(r=>r.label==='둘째 밤 숙소' && !r.place_id)
  const when=hotel ? (en?'Night '+day:(['첫째','둘째','셋째','넷째','다섯째','여섯째','일곱째'][day-1] || day+'번째')+' 밤') : en?'Day '+day:day+'일차'
  const title=[when,date].filter(Boolean).join(' ')+' · '+(action==='add'||action==='store' ? '+ '+after :
    before+' → '+(after || (en?'Remove stop':'방문 제외')))
  return <section className="apply-change" aria-label={en?'Review change':'변경 내용'}>
    <div role="status">
      <strong title={title}>{title}</strong>
      {hotel && days.length>1 && <span>{en?'Routes updated · Days ':'동선 변경 · '}{days.join(', ')}{!en&&'일차'}
        {unresolved && (en?' · Second night open':' · 둘째 밤 미정')}</span>}
    </div>
    <div className="edit-actions">
      <button type="button" className="edit-cancel" disabled={busy} onClick={cancel}>{en?'Cancel':'취소'}</button>
      <button type="button" className="edit-save primary" disabled={busy} onClick={entry.save}>
        {busy?(en?'Applying…':'반영 중…'):en?'Update itinerary':'여행코스 수정하기'}
      </button>
    </div>
  </section>
}

// 비교 중에는 명시된 코스만 고른다. 날짜나 호텔 순번을 추천안 번호로 쓰지 않는다.
function courseIndex(phrase,asked){
  const text=phrase.replace(/\s/g,'')
  const match=text.match(/(?:추천안?|코스|option|course)(\d+)|(\d+)(?:번째|번)?(?:추천안?|코스)|(?:^|[^a-z\d])([1-3])안(?!갈|가|돼|되|하|했|할|빼|넣|바꿔|바꾸)/i)
  if(match) return Number(match[1]||match[2]||match[3])-1
  if(!asked) return -1
  return [/^(?:첫번째|첫째|일번|1(?!일)|first)/i,/^(?:두번째|둘째(?!날)|이번으로|2(?!일)|second)/i,
    /^(?:세번째|셋째(?!날)|삼번|3(?!일)|third)/i].findIndex(re=>re.test(text))
}

// 이 문구는 진행 안내에만 쓴다. 검색과 변경 가능 여부는 반드시 서버에서 판단한다.
function waiting(payload){
  if(payload.refresh)return payload.lang==='en'?'Loading the latest trip…':'최신 일정을 불러오고 있어요…'
  if(payload.confirm) return payload.lang==='en'?'Applying the change…':'변경을 반영하고 있어요…'
  if(payload.hotel_id || payload.stay_all)
    return payload.lang==='en'?'Checking the route to this hotel…':'숙소를 바꾸면 동선이 어떻게 달라질지 확인하고 있어요…'
  if(/호텔|숙소|hotel|lodging/i.test(payload.text) && /사진|photo|picture/i.test(payload.text) ||
      payload.context.topic==='stay' && /넓|가깝|사진|widen|closer|photo/i.test(payload.text))
    return payload.lang==='en'?'Checking hotel photos…':'호텔 사진을 확인하고 있어요…'
  return payload.lang==='en'?'Checking your itinerary and options…':'일정에 맞는 방법을 찾고 있어요…'
}

// 서버에서 여행 내용을 읽을 필요가 없는 단독 표현만 여기서 마친다.
// 복합 문장은 끝까지 같은 요청으로 넘겨 뒤쪽의 보존·수정 조건을 잃지 않는다.
// [PnJ 적용] 제안은 버려도 여행자가 남긴 보호 조건은 다음 요청에 이어 간다.
function retained(context={}) {
  const {day,through,locked,dinner,protected:visits,access,walking_ok,companion,restroom,avoid_meat,avoid_alcohol}=context
  return {day,through,locked,dinner,protected:visits,access,walking_ok,companion,restroom,avoid_meat,avoid_alcohol}
}

function lightReply(text,en){
  const clean=text.toLowerCase().replace(/[\s.!?~,ㅋㅎ…]+/g,'')
  if(/^(?:유리야|민아|미아야|준아|친구야)?(?:잠깐|한번|살짝|좀|환하게|활짝|밝게|예쁘게){0,2}(?:웃는(?:얼굴|모습|표정)(?:을)?(?:보여줘|볼래|보자)|웃어(?:봐|줘|보여|볼래|줄래)?|미소(?:좀)?(?:지어|보여)(?:봐|줘)?|smile(?:please)?)(?:요)?$/.test(clean))
    return {expression:'bright',message:en?'Like this? 😊':'이렇게요? 😊'}
  if(/^(?:(?:지금|나|나는|지금은)*(?:버스|지하철|택시|기차)(?:를|을)?기다리(?:고있어|는중|는중이야|는중이에요|고있어요)|waitingfor(?:a|the)?bus)$/.test(clean))
    return {expression:'chat',message:en?'Shall we look at your next stop while you wait?':'기다리는 동안 다음 코스를 같이 볼까요?'}
  if(/^(?:그냥)?(?:얘기|이야기|대화|수다)(?:나)?(?:하자|해요|할까|떨자)$|^justtalk$/.test(clean))
    return {expression:'asking',message:en?'What place would you love to revisit?':'지금 다시 가 보고 싶은 여행지가 있어요?'}
  return null
}

// [PnJ 적용] 닫기는 보이기만 바꾼다. 이전 버전의 저장 버튼이나 다른 일차의 재시도는 남기지 않는다.
export function TripEdit({open,plan,options=[],en,close,commit,owner,refresh}){
  const modal=useRef(null)
  const input=useRef(null)
  const body=useRef(null)
  const request=useRef(null)
  const composing=useRef(false)
  const follow=useRef(true)
  const reading=useRef(false)
  const [dialog]=useState(()=>window.crypto.randomUUID?.() || Array.from(window.crypto.getRandomValues(new Uint32Array(4))).join('-'))
  const turn=useRef(0)
  const [entries,setEntries]=useState([])
  const [text,setText]=useState('')
  // 일상대화에서 직접 넘긴 문장은 초안이다. 기존 글과 제안은 사용자가 결정할 때까지 보존한다.
  const [copied,setCopied]=useState(null)
  const [extra,setExtra]=useState('')
  if(open?.copy && copied!==open){
    setCopied(open)
    if(!text)setText(open.copy)
    else if(text!==open.copy)setExtra(open.copy)
  }
  const [pending,setPending]=useState('')
  const [thinking,setThinking]=useState(null)
  // 짧은 조회에서 생각 정지 컷을 따로 받지 않는다. 대기 표시와 답변은 지연시키지 않는다.
  useLayoutEffect(()=>{
    if(!pending)return
    const timer=window.setTimeout(()=>setThinking(pending.motion),170)
    return ()=>window.clearTimeout(timer)
  },[pending])
  const [context,setContext]=useState({})
  const [index,setIndex]=useState(plan || options.length===1 ? 0 : -1)
  const course=plan?.course || options[Math.max(index,0)]
  const [day,setDay]=useState(1)
  // 같은 여행에서 밀도를 바꿔도 대화와 입력은 유지한다. 현재 편성과 다른 제안만 새로 검산한다.
  const density=plan?.style || (options.length===1 && course?.style) || ''
  const version=[plan?.version,plan?.progress.revision,density].join(':')
  const [checked,setChecked]=useState(version)
  const canEdit=!!course
  const selected=course?.days.find(d=>d.day_index===day) || course?.days[0]
  const date=d=>d?.slice(5).replace('-','.')
  const range=canEdit ? [date(course.days[0].date),course.days.length>1 && date(course.days.at(-1).date)].filter(Boolean).join('–') : ''
  const district=index>=0 && selected?.stops.find(s=>s.place.district)?.place.district
  const labelDay=context.day||selected?.day_index
  const optionName=!plan && index>=0 && (en?'Option ':'추천 ')+(course?.rank || index+1)
  const trip=canEdit && [optionName,district,range,labelDay && (en?'Day '+labelDay:labelDay+'일차')].filter(Boolean).join(' · ')
  const prompt=en?'Ask about your trip':'궁금한 곳이나 바꿀 일정이 있나요?'
  const latest=entries.at(-1)
  const [expired,setExpired]=useState(null)
  const activeReply=entries.findLast(entry=>!entry.local && !entry.user)
  // 서버 260이 관리하는 한 시간 유효기간을 넘겨 오래된 저장 조작이 남지 않게 한다.
  const expires=activeReply?.expires
  useLayoutEffect(()=>{
    if(!expires)return
    function check(){if(Date.now()>=expires)setExpired(expires)}
    const timer=window.setTimeout(check,Math.max(0,expires-Date.now())+1)
    document.addEventListener('visibilitychange',check)
    return ()=>{window.clearTimeout(timer);document.removeEventListener('visibilitychange',check)}
  },[expires])
  const latestCards=entries.findLast(entry=>entry.hotels?.length && !entry.more)
  const visible=!!open
  useChatWindow(modal,input,visible)
  useLayoutEffect(()=>()=>{request.current?.abort();request.current=null},[])
  if(version!==checked || (open?.day && open.day!==day)){
    const sameRevision=checked.split(':').slice(0,2).join(':')===version.split(':').slice(0,2).join(':')
    const densityOnly=sameRevision && version!==checked && (!open?.day || open.day===day)
    setChecked(version)
    if(open?.day) setDay(open.day)
    if(!latest?.applied && !latest?.success && !latest?.refreshed){
      if(!densityOnly)setContext({})
      if(entries.length && (!densityOnly || activeReply?.proposal || activeReply?.retry || activeReply?.choices)){
        const repeat=densityOnly && activeReply?.requestText
        // 원래 제안의 저장 토큰·오래된 후보 순번은 재사용하지 않는다. 재검토도 사용자가 직접 선택한다.
        setEntries(old=>[...old.map(({user,message,face})=>({user,message,face})),{face:'listening',
          message:repeat ? (en?'The itinerary changed. Recheck this request before saving.':'방문 일정이 달라졌어요. 같은 요청을 다시 계산해 볼까요?') :
            (en?'The day or plan changed. Let’s check the new schedule.':'선택한 일차나 일정이 달라졌어요. 새 일정에 맞춰 살펴볼게요.'),
          requestText:repeat, choices:repeat ? [{text:repeat,label:en?'Recheck in '+density:density+' 일정에서 다시 계산'}] : undefined,
        }])
      }
    }
  }
  useLayoutEffect(()=>{
    if(!visible) return
    const panel=body.current
    reading.current=false
    function reveal(){
      if(!follow.current || !panel.lastElementChild) return
      const last=panel.lastElementChild
      const bounds=panel.getBoundingClientRect()
      if(last.offsetHeight>panel.clientHeight-24){
        // 확정은 아래 고정 영역에 있으므로 긴 답변은 첫 줄부터 읽는다.
        panel.scrollTop+=last.getBoundingClientRect().top-bounds.top-10
      } else panel.scrollTop=panel.scrollHeight
    }
    reveal()
    const observer=new window.ResizeObserver(reveal)
    observer.observe(panel)
    return ()=>observer.disconnect()
  },[visible,entries,pending])

  function dismiss(){
    if(pending?.confirm) return
    if(request.current){
      request.current.abort()
      request.current=null
      setPending('')
      setText(old=>old||pending.text)
      append({message:en?'Paused. You can resend your message.':'요청을 멈췄어요. 다시 보낼 수 있어요.',error:true,
        retryText:pending.text,sync:pending.refresh,retry:pending.refresh?null:()=>{setText(old=>old===pending.text?'':old);pending.repeat()}})
    }
    follow.current=true
    composing.current=false
    if(window.history.state?.pnjEditing) window.history.back()
    close()
  }
  function reset(){
    if(pending?.confirm) return
    request.current?.abort()
    request.current=null
    setPending('')
    setText('')
    setEntries([])
    setContext({})
    setIndex(plan || options.length===1 ? 0 : -1)
    follow.current=true
    input.current?.focus()
  }
  function append(entry){
    if(entry.success) follow.current=true
    const calm=entry.error || entry.retry || ['shortage','protected','impossible','unavailable','conflict','time'].includes(entry.ask)
    const offer=entry.hotels?.length || entry.proposal
    // 처리 실패와 단순 후보 부족을 구분한다. 완료 표정은 저장 응답 검증을 통과한 뒤에만 쓴다.
    const face=entry.error || entry.retry ? 'sorry' : calm ? 'listening' : offer ? 'present' :
      entry.success ? 'success' : entry.expression==='success' ? 'listening' : entry.expression || (entry.ask?'asking':'listening')
    // 방문을 지키거나 제안을 거두는 확인과 실제 저장을 구분한다. 단순 '네'만으로 동의로 판단하지 않는다.
    const acknowledged=entry.applied || ['hold','cancel'].includes(entry.ask)
    const action=calm ? null : offer ? 'present' :
      ['chat','listening'].includes(face) ? (acknowledged ? 'nod' : 'chat') : null
    // 이전 제안의 지도와 저장 콜백을 계속 쌓지 않는다. 보낸 내용과 설명은 기록으로 남긴다.
    setEntries(old=>{
      const history=entry.user || entry.local ? old : old.map(row=>
        row.proposal || row.retry || row.check || row.choices ?
          {message:row.message,face:row.face,hotels:row.hotels,more:row.more} : row)
      return [...history,{opening:open,face,action,...entry}]
    })
  }
  async function synchronize(){
    if(request.current || !plan || !refresh)return
    const task=new window.AbortController()
    request.current=task
    const limit=window.setTimeout(()=>task.abort(),12000)
    follow.current=true
    setPending({text:'',lang:en?'en':'ko',context:{},motion:{},refresh:true})
    try {
      const newest=await api('/plans/'+plan.id,'GET',undefined,task.signal,owner)
      if(request.current!==task)return
      if(newest?.id!==plan.id || !newest.course?.days?.length)throw new Error()
      refresh(newest)
      setContext({})
      append({refreshed:true,message:en?'Latest schedule loaded. Tell me what to check again.':'최신 일정을 불러왔어요. 바꾸고 싶은 부분을 다시 말씀해 주세요.'})
    } catch {
      if(request.current===task)append({error:true,sync:true,message:en?'Could not load the trip. Please try again.':'최신 일정을 불러오지 못했어요. 다시 시도해 주세요.'})
    } finally {
      window.clearTimeout(limit)
      if(request.current===task){request.current=null;setPending('')}
    }
  }
  function cancel(){
    // 취소하는 것은 제안뿐이다. 예약·완료·유지 요청이나 방금 본 후보 번호를 다시 묻지 않는다.
    const clean=context.topic==='stay' && context.hotel_ids?.length ?
      {...context,selected:'',pending:''} : {...retained(context),topic:''}
    setContext(clean)
    // 취소 즉시 버튼을 폐기하고 서버에도 이전 순번을 무효화한다. 저장 요청은 보내지 않는다.
    if(activeReply?.proposal || activeReply?.failedSave){
      const req={chat:true,context:clean,text:'cancel proposal',dialog,turn:++turn.current,
        kind:plan?'plan':'option',id:plan?.id||course.option_id,version:plan?.version||0,
        revision:plan?.progress.revision||0,day:selected.day_index,style:plan?.style||course.style}
      api('/travel/edit','POST',req,window.AbortSignal.timeout(5000),owner).catch(()=>{})
    }
    append({ask:'cancel',expression:'listening',motion:{},
      message:en?'I’ve dropped that proposal. Your trip is unchanged.':'제안을 취소했어요. 원래 일정은 그대로예요.'})
  }

  // 후보·대상 칩도 같은 전송을 거친다. 미지정 추천은 사용자에게 코스를 확인한 뒤 원래 요청을 이어 보낸다.
  function talk(choice={}){
    const {label,text:phrase=label || text.trim(),courseChoice,...extra}=choice
    if(!phrase || composing.current || pending?.confirm) return
    if(request.current){
      if(!pending || pending.refresh)return
      // 다른 카드를 고른 경우만 앞선 계산을 중단한다. 두 카드의 전송 문장은 같을 수 있다.
      if(extra.hotel_id ? pending.hotel_id===extra.hotel_id : pending.text===phrase || label)return
      request.current.abort()
      request.current=null
      setPending('')
    }
    follow.current=true
    append({user:label||phrase})
    if(!label) setText('')
    const local=lightReply(phrase,en)
    if(local){
      append({...local,local:true,motion:{}})
      return
    }
    // 상세에서 다른 추천안을 지목해도 지금 열린 코스를 그 순위로 간주하지 않는다.
    const named=courseIndex(phrase,!!activeReply?.askCourse)
    const single=plan || options.length===1
    if(single && named>=0 && named+1!==(course?.rank || 1)){
      append({message:en?'Open the requested option to edit it. This itinerary is unchanged.':
        '다른 코스를 바꾸려면 해당 코스에서 대화해 주세요. 지금 일정은 그대로예요.',local:true})
      return
    }
    const explicit=courseChoice ?? (single ? -1 : named)
    const next=explicit>=0 ? explicit : index
    if(!plan && !options[next]){
      append({
        message:en?'Which option should we adjust?':'어느 추천안을 함께 살펴볼까요?',
        askCourse:activeReply?.askCourse || phrase,expression:'asking',
        choices:options.map((_,i)=>({courseChoice:i,label:(en?'Option ':'추천 ')+(i+1)})),
      })
      return
    }
    // ‘추천 2, 저녁은 그대로’에서 추천안 번호만 떼고 나머지 조건은 원래 발화와 함께 검토한다.
    const extraWords=activeReply?.askCourse && courseChoice==null ?
      phrase.replace(/(?:추천안?|코스|option|course)\s*\d+(?:번)?|\d+\s*(?:번째|번)?\s*(?:추천안?|코스)|[1-3]안/i,'')
        .replace(/^\s*(?:첫\s*번째|두\s*번째|세\s*번째|[1-3]번|first|second|third)(?!\s*날)/i,'').trim() : ''
    const message=activeReply?.askCourse ? [activeReply.askCourse,extraWords].filter(Boolean).join(' ') : phrase
    if(message.length>600){
      setText(phrase)
      append({message:en?'Please shorten the change to 600 characters.':'수정할 내용을 600자 안으로 줄여 주세요.'})
      return
    }
    if(next!==index){
      setContext({})
      if(index>=0)setEntries([{user:phrase}])
    }
    const current=plan?.course||options[next]
    setIndex(next)
    run({
      kind:plan?'plan':'option',id:plan?.id||current.option_id,version:plan?.version||0,
      revision:plan?.progress.revision||0,day:selected.day_index,style:plan?.style||current.style,lang:en?'en':'ko',
      chat:true,dialog,turn:++turn.current,context:index===next ? context : {},
      text:message,...extra,
    },next,current)
  }
  async function run(payload,which,original,proposal){
    if(request.current) return
    follow.current=true
    const task=new window.AbortController()
    request.current=task
    const limit=window.setTimeout(()=>task.abort(),30000)
    // 서버에 보내지 않는 표시용 표식이다. 재시도마다 새로 만든다.
    const motion = {}
    setPending({...payload,motion,repeat:()=>run({...payload,turn:++turn.current},which,original)})
    // 확정 응답이 저장된 원본이다. 응답이 끊긴 경우에만 읽기로 검증한다.
    function applied(data){
      const {day}=proposal
      const englishStay=en && proposal.action==='hotel'
      const after=englishStay ? hotelName(proposal.course,day,proposal.after) : proposal.after
      const before=englishStay ? hotelName(original,day,proposal.before) : proposal.before
      const label=en?'Day '+day:day+'일차'
      const detail=after ? (['add','store'].includes(proposal.action) ? '+ '+after : [before,after].filter(Boolean).join(' → ')) :
        (en?'Skipped '+before:before+' 방문 제외')
      const message=plan ? (en?label+' updated. ':label+' 변경을 저장했어요. ')+detail :
        (en?'Option updated. Choose it to save your trip.':'추천안에 반영했어요. 코스를 선택하면 여행이 저장돼요.')
      commit(data,which,{day,after,detail})
      setContext(retained(proposal.context))
      append({success:!!plan,applied:true,motion,expression:plan?'success':'listening',message})
      if(window.history.state?.pnjEditing)window.history.back()
      close()
    }
    const retry=()=>{
      if(request.current) return
      follow.current=true
      if(!proposal) setText(old=>old===payload.text?'':old)
      append({user:en?'Try again':'다시 시도'})
      run(payload,which,original,proposal)
    }
    try {
      const raw=await api('/travel/edit','POST',payload,task.signal,owner)
      const data=await verifiedResponse(raw,task.signal,en)
      if(request.current!==task) return
      if(task.signal.aborted || !data) throw new Error()
      if(proposal){
        // 저장 시에는 새로 쓴 문장을 섞지 않고, 제안을 만든 본문과 확인 토큰을 그대로 재검증한다.
        if(plan ? data.plan?.id!==plan.id : !data.option?.option_id) throw new Error()
        applied(data)
        return
      }
      if(!data.message && !data.token && !data.hotels?.length) throw new Error()
      setContext(data.context || {})
      if(data.retry) setText(old=>old || payload.text)
      const entry={
        requestText:payload.text,hotelId:payload.hotel_id,local:data.ask==='chat'||data.preserve_proposal===true,message:data.message, expression:data.expression, motion, ask:data.ask,
        hotels:data.hotels, choices:data.choices, more:data.more_photos,
        retry:data.retry?retry:null,retryText:data.retry?payload.text:undefined,
      }
      if(data.token){
        if((data.action==='add'||data.context?.topic==='add')&&!intact(original,data))throw new Error()
        if(!data.course?.days?.some(d=>d.day_index===data.day)) throw new Error()
        entry.message ||= en?'Here’s a change to consider.':'이렇게 바꾸면 어떨까요?'
        entry.expires=Date.now()+3600000
        // 영문 지점명이 있는 경우 카드와 같은 이름으로 보여 주고, 서버 검산용 응답은 바꾸지 않는다.
        entry.proposal=en && data.action==='hotel' ? {...data,
          before:hotelName(original,data.day,data.before),after:hotelName(data.course,data.day,data.after)} : data
        entry.course=original
        entry.save=()=>run({...payload,confirm:data.token},which,original,data)
      } else if(!entry.message) entry.message=en?'Take a look at these hotels.':'이 호텔들을 살펴보세요.'
      append(entry)
    } catch(problem) {
      if(request.current!==task) return
      // 응답과 재조회가 함께 끊겼다면 다시 읽기만 제공한다. 이전 버전 확인 전에는 쓰기를 재전송하지 않는다.
      let stale=[404,409].includes(problem.status)
      if(proposal && (plan || proposal.next_option_id)){
        async function verify(controller){
          const signal=window.AbortSignal.timeout(6500)
          // 선택 전에는 임시안만 교체한다. 새 임시안이 실제로 생겼는지도 읽기 전용 밀도 조회로 확인한다.
          const fresh=plan ? await api('/plans/'+plan.id,'GET',undefined,signal,owner).catch(()=>null) :
            await api('/travel/options/'+proposal.next_option_id+'/density','POST',{style:proposal.course.style},signal,owner)
              .catch(e=>e.status===404 ? {missing:true} : null)
          if(request.current!==controller)return true
          if(!fresh){
            append({error:true,check:checkOnly,message:en?'Could not verify the saved trip. Check again before applying.':
              '저장 결과를 확인하지 못했어요. 먼저 여행을 다시 확인해 주세요.'})
            return true
          }
          if(!plan){
            if(fresh.missing)return false
            if(sameValue(fresh,{...proposal.course,option_id:proposal.next_option_id})){
              applied({option:fresh})
              return true
            }
            stale=true
            return false
          }
          if(fresh.id===plan.id && fresh.version===payload.version+1 && sameValue(fresh.course,proposal.course) &&
            sameValue(fresh.progress,proposal.progress)){
            applied({plan:fresh})
            return true
          }
          stale ||= fresh.id!==plan.id || fresh.version!==payload.version || fresh.progress.revision!==payload.revision
          return false
        }
        async function checkOnly(){
          if(request.current)return
          const controller=new window.AbortController()
          request.current=controller
          setPending({refresh:true,confirm:true,motion:{},lang:payload.lang})
          try {
            if(!await verify(controller))failure()
          } finally {
            if(request.current===controller){request.current=null;setPending('')}
          }
        }
        if(await verify(task))return
      }
      failure()
      function failure(){
        const message=stale ? (en?'Your trip changed or expired. Please reopen it.':'여행이 바뀌었거나 만료됐어요. 다시 열어 확인해 주세요.') :
          proposal ? (en?'I couldn’t confirm the change. Your proposal is still here.':'변경 결과를 확인하지 못했어요. 제안은 그대로 두었어요.') :
          (en?'I couldn’t get the result. Please try again.':'답을 받지 못했어요. 다시 시도해 주세요.')
        if(stale)setContext({})
        append({message,error:true,retryText:proposal?undefined:payload.text,sync:stale && plan && !!refresh,failedSave:!!proposal && !stale,retry:!stale && retry,
          ...(proposal && !stale ? {proposal,course:original}: {})})
        // 연결이 끊겨도 뒤이어 쓰던 초안을 덮지 않는다. 전송 내용은 위의 말풍선에도 남는다.
        if(!proposal) setText(old=>old || payload.text)
      }
    } finally {
      window.clearTimeout(limit)
      if(request.current===task){request.current=null;setPending('')}
    }
  }

  if(!visible) return null
  // 실패한 요청의 자동 복원과 새 초안을 구별한다. 재시도 전에는 오류 표정을 유지한다.
  const typing=text && text!==latest?.retryText
  const face=pending ? (thinking===pending.motion?'thinking':'listening') : typing ? 'listening' : latest?.face || 'welcome'
  // 같은 창의 입력 대기 첫 회에만 눈을 깜빡인다. 키 입력마다 다시 재생하지 않는다.
  const action=pending ? 'think' : typing ? 'blink' : latest?.action
  const event=pending ? pending.motion : typing ? open : latest?.opening===open && latest.motion
  const heading=canEdit ? trip : en?'Start a journey':'나만의 여행 만들기'
  function navigate(){
    window.history.replaceState({...window.history.state,pnjEditing:false},'')
    close()
  }
  return <dialog className="trip-editor" ref={modal} aria-labelledby="trip-editor-title"
    onCancel={e=>{e.preventDefault();dismiss()}}>
    <aside className="talk-portrait" data-face={face}>
      <EditPortrait expression={face} upper action={action} event={event}
        proposal={!pending && !typing && !!latest?.proposal && face==='present'}/>
    </aside>
    <div className="editor-head">
      <div>
        <h2 id="trip-editor-title"><FriendName editing/></h2>
        <p>{heading}</p>
      </div>
      {entries.length>0 && <button type="button" className="talk-reset" disabled={!!pending?.confirm}
        onClick={reset}>{en?'New chat':'새 대화'}</button>}
      <button className="edit-close" type="button" disabled={!!pending?.confirm} onClick={dismiss} aria-label={en?'Close':'닫기'}>
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 4l16 16M20 4L4 20" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
      </button>
    </div>
    <div className="edit-thread" ref={body}
      tabIndex={0} onWheel={()=>{reading.current=true}} onTouchStart={()=>{reading.current=true}}
      onPointerDown={()=>{reading.current=true}} onKeyDown={()=>{reading.current=true}}
      onScroll={e=>{if(reading.current){const p=e.currentTarget;follow.current=p.scrollHeight-p.scrollTop-p.clientHeight<40}}}
      role="log" aria-label={en?'Trip chat':'여행중 수정 대화'}>
      {!canEdit ? <div className="edit-welcome">
        <p><strong>{en?'Where should we start?':'어떤 여행 이야기를 나눌까요?'}</strong></p>
        <a className="btn primary" href="#travel" onClick={navigate}>{en?'Plan a trip':'새 코스 짜기'}</a>
        <a className="btn" href="#plans" onClick={navigate}>{en?'Open saved trips':'저장 여행 열기'}</a>
      </div> : !entries.length && <div className="edit-welcome">
        <p><strong>{en?'Which stop would you like to add or change?':'더 들르거나 바꾸고 싶은 곳이 있나요?'}</strong></p>
      </div>}
      {entries.map((entry,i)=>{
        if(entry.user) return <p key={i} className="edit-user">{entry.user}</p>
        const old=entry===activeReply && entry.expires && expired===entry.expires
        const active=entry===activeReply && !pending && !old
        return <div key={i}>
          <div className={'edit-reply'+(entry.success || entry.applied?' edit-result':'')+(entry.error?' edit-error':'')}
            data-face={entry.face} role={entry.error?'alert':undefined}>
            <p>{entry.message}</p>
          </div>
          {(entry.hotels?.length || entry.proposal || (active && (entry.check || entry.choices?.length || entry.sync || entry.retry))) ?
            <div className="edit-extra">
              {entry.hotels?.map((hotel,n)=>{
                // 추가 사진을 묻거나 한 후보가 맞지 않아도 최신 목록에서 다른 곳을 다시 누를 수 있다.
                const listed=entry===latestCards && context.topic==='stay' && context.hotel_ids?.includes(hotel.id)
                return <HotelCard key={hotel.id} hotel={hotel} number={entry.more?null:n+1}
                  en={en} choose={(active || listed) && talk}
                  selected={!!listed && hotel.id===(pending?.hotel_id || (activeReply?.proposal && (activeReply.hotelId || context.selected)))}
                  busy={!!pending && (!pending.hotel_id || pending.hotel_id===hotel.id || !!pending.confirm)}/>
              })}
              {old ? <p role="status">{en?'This proposal expired. Please ask for a fresh one.':'제안 시간이 지났어요. 다시 계산해 달라고 말씀해 주세요.'}</p> :
               entry.proposal && <Proposal entry={entry} en={en} saved={!!plan}/>}
              {active && <div className="edit-choices">
                {entry.choices?.map((choice,k)=><button className="edit-choice" type="button" key={k}
                  onClick={()=>talk(choice)}>{choice.label}</button>)}
                {entry.check && <button type="button" className="edit-check" onClick={entry.check}>
                  {en?'Check changes':'반영 결과 다시 확인'}</button>}
                {entry.sync && <button className="edit-sync" type="button" onClick={synchronize}>
                  {en?'Load latest schedule':'최신 일정 불러오기'}</button>}
                {entry.failedSave && <button type="button" className="edit-cancel" onClick={cancel}>{en?'Cancel proposal':'제안 취소'}</button>}
                {entry.retry && <button type="button" className="edit-retry" onClick={entry.retry}>
                  {en?'Retry':'다시 시도'}</button>}
              </div>}
            </div> : null}
        </div>
      })}
      {pending && <div className="edit-reply edit-pending" role="status">
        <p>{waiting(pending)}</p>
      </div>}
    </div>
    {canEdit && <form onSubmit={e=>{e.preventDefault();talk()}}>
      {activeReply?.save && expired!==activeReply.expires && (!pending || pending.confirm) &&
        <ApplyChange entry={activeReply} en={en} cancel={cancel} busy={!!pending}/>}
      {extra && <div className="edit-choices"><span>{extra}</span>
        <button type="button" disabled={text.length+extra.length+(text?1:0)>600}
          onClick={()=>{setText([text,extra].filter(Boolean).join(' '));setExtra('')}}>
          {en?'Append to draft':'초안에 덧붙이기'}</button>
        <button type="button" onClick={()=>setExtra('')}>{en?'Dismiss':'닫기'}</button></div>}
      <div className="edit-composer">
        <textarea rows="1" maxLength={600} aria-label={prompt}
          placeholder={entries.length ? prompt : en?'Try “Add a café.”':'예) 카페를 추가해 줘.'} value={text} ref={input}
          onChange={e=>setText(e.target.value)}
          onCompositionStart={()=>{composing.current=true}} onCompositionEnd={()=>{composing.current=false}}
          onKeyDown={e=>{
            if(e.key!=='Enter' || e.shiftKey || composing.current || e.nativeEvent.isComposing || e.keyCode===229) return
            e.preventDefault()
            if(!e.repeat) talk()
          }}/>
        <button type="submit" className="edit-send primary" disabled={!text.trim() || !!pending?.confirm || !!pending?.refresh || pending.text===text.trim()} aria-label={en?'Send':'보내기'}>
          <Icon name="arrow" size={25}/>
        </button>
      </div>
    </form>}
  </dialog>
}
