// 역할: 074의 추천 후보 → 일차별 비교, 방문 단위 펼침과 코스별 근거. 선택은 명시적인 저장 버튼만 처리한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합과 목록 순회. [추가 개념] React useId와 CSS subgrid.
import { useId, useRef, useState } from 'react'
import { Icon } from './011_TravelArt.jsx'
import { initialStyle, SlotClock, StopStory, RouteSteps } from './070_Courses.jsx'
import { anchorStop, story, guideText, importantChecks } from './182_trip_story.js'
import { FacilityList, PlacePhoto, RequestEvidence } from './183_PlaceView.jsx'

const unique = items => [...new Set(items.filter(Boolean))]
const nameOf = (p,en) => en && p.name_en || p.name_ko
const dayOf = (i,en) => en ? 'Day '+i : i+'일차'
const minutes = (a,b,en) => Number.isFinite(a) && Number.isFinite(b) ?
  (a===b ? a : a+'–'+b)+(en?' min':'분') : (en?'Unverified':'미확인')

// 245의 직선거리 기반 도보 편성값과 실제 경로 자료에 근거한 이동 범위를 구분한다.
// 상세 일정(070)과 같은 구간을 보여 주되 시간이 없는 구간에 새 수치를 만들어 넣지 않는다.
function travelLabel(leg,en) {
  if (leg?.status==='planning_estimate' && Number.isFinite(leg.travel_min)) {
    return (en?'Planning estimate ':'계획용 추정 ')+minutes(leg.travel_min,leg.travel_min,en)
  }
  if (leg?.status==='route_estimate') {
    if (Number.isFinite(leg.min_minutes) && Number.isFinite(leg.max_minutes)) {
      return (en?'Route estimate ':'경로 추정 ')+minutes(leg.min_minutes,leg.max_minutes,en)
    }
    if (Number.isFinite(leg.travel_min)) {
      return (en?'Route estimate ':'경로 추정 ')+minutes(leg.travel_min,leg.travel_min,en)
    }
  }
  return en?'Travel time unverified':'이동 시간 미확인'
}

// 한 줄 도움말은 포커스·마우스에만, 전체 내용은 명시적으로 열었을 때만 표시한다.
// 설명이 길어져도 카드 안에 별도 스크롤이나 클릭 영역을 만들지 않는다.
export function CompareInfo({items,en}) {
  const id = useId()
  const [active,setActive] = useState(null)
  const [hint,setHint] = useState(null)
  const triggers = useRef({})
  const current = items.find(item=>item && item.key===active)
  function close() {
    const button = triggers.current[active]
    setActive(null)
    button?.focus({preventScroll:true})
    setHint(null)
  }
  if (!items.some(Boolean)) return null
  return <div className="compare-info" onKeyDown={event=>{
    if (event.key==='Escape') { event.stopPropagation(); close() }
  }}>
    <div className="info-choices">{items.filter(Boolean).map(({key,label,important})=>
      <span key={key} onMouseLeave={()=>setHint(null)}>
        <button type="button" data-info={key} aria-label={label} className={important?'important':undefined}
          aria-controls={id} aria-expanded={active===key} aria-describedby={id+key}
          ref={el=>{triggers.current[key]=el}}
          onMouseEnter={()=>setHint(key)} onFocus={()=>setHint(key)} onBlur={()=>setHint(null)}
          onClick={()=>{setHint(null);setActive(active===key?null:key)}}>
          <Icon name={['weather','caution','stay'].includes(key)?key:key==='difference'?'edit':'info'}/>
          {!['weather','caution'].includes(key) && label}
          <span aria-hidden="true" className="compare-toggle"/></button>
        <span role="tooltip" id={id+key} hidden={hint!==key || active===key}>{label}</span>
      </span>)}</div>
    <div id={id} hidden={!current} className="info-detail">
      {current && <><button className="info-close" type="button" onClick={close}>{en?'Close':'닫기'} ×</button>
        <strong>{current.label}</strong>{current.content}</>}
    </div>
  </div>
}

export function NoteList({values}) {
  const entries=unique(values)
  return entries.length ? <ul>{entries.map(t=><li key={t}>{guideText(t)}</li>)}</ul> : null
}

function StopDetail({stop,slot,leg,en}) {
  const {place,stay}=stop
  const source=stop.detail_source_url || place.source_url
  return <div className="compare-open">
    <PlacePhoto place={place} en={en} hasLinks priority/>
    <p className="visit-time">{stop.fixed_time ? (en?'Fixed':'고정') : (en?'Suggested':'제안 시간')} · {' '}
      {slot?.from ? <SlotClock slot={slot} en={en}/> : stop.fixed_time || stop.arrival?.earliest || (en?'Undecided':'미정')}
      <br/>{en?'Stay':'체류'} · {Number.isFinite(slot?.minutes) ? minutes(slot.minutes,slot.minutes,en) : minutes(stay?.min_minutes,stay?.max_minutes,en)}
    </p>
    {leg && <p>{en?'Travel from previous stop':'직전 장소에서 이동'} · {travelLabel(leg,en)}</p>}
    <StopStory stop={stop} en={en} showHours/>
    {slot && !slot.hours_checked && <p className="visit-caution">{en?'Hours at this time are unverified.':'해당 시각 운영 여부는 미확인이에요.'}</p>}
    {place.reservation && <p>{guideText(place.reservation)}</p>}
    {Number.isFinite(stop.fee_won) && <p>{en?'Base fee':'기본료'} · ₩{stop.fee_won.toLocaleString('ko-KR')}</p>}
    {/^https:\/\//i.test(source) && <a target="_blank" rel="noreferrer" href={source}>{en?'Source':'정보 출처'} ↗</a>}
  </div>
}

// 방문 ID는 재방문·연박·코스 간에 같을 수 있다. 화면 상태는 날짜와 방문 순번으로 구별한다.
function VisitRow({stop,day,index,en,expanded,toggle,order}) {
  const id=useId()
  const occurrence=day.stops.slice(0,index).filter(s=>s.place.id===stop.place.id).length
  const slot=day.slots?.filter(s=>s.id===stop.place.id && s.status==='visit')[occurrence]
  return <div className="compare-visit" data-stop-id={stop.place.id}>
    <button type="button" className="compare-stop" onClick={toggle} aria-expanded={expanded} aria-controls={id}>
      <span className="stop-number">{order}</span>
      <span className="stop-name">{nameOf(stop.place,en)}</span>
      <span className="compare-toggle" aria-hidden="true"/>
    </button>
    <div hidden={!expanded} id={id}>{expanded && <StopDetail stop={stop} slot={slot} leg={day.legs?.filter(l=>!l.return && l.to_id===stop.place.id)[occurrence]} en={en}/>}</div>
  </div>
}

// 238에서 숙소만 남긴 날은 호텔명만 반복하면 확인 전인 연박도 확정으로 오해할 수 있다.
// 이름이나 날짜 순서에서 추정하지 않고 서버가 반환한 활동을 그대로 구분한다.
function staySummary(day, stay, en) {
  const items=day.stay?.items || []
  if (items.includes('다음 밤 숙소 · 연박 여부 확인')) return en?'Next night · Confirm whether to stay again':'다음 밤 숙소 · 연박 여부 확인'
  if (day.stay && stay) {
    const name=nameOf(stay.place,en)
    return items.includes('퇴실') ? name+(en?' · Check-out':' · 퇴실') : name
  }
  return en?'No visits confirmed':'일정 미정 · 배정된 장소 없음'
}

function CompareDay({day,en,open,setOpen,stay}) {
  const number=day.day_index
  const free=day.allocation==='requested'
  const visits=day.stops
  // 순서 요청 중 찾지 못한 단계도 원래 위치에 둔다. 미확인 활동에는 링크나 장소를 붙이지 않는다.
  const rows=[]
  const used=new Set()
  for (const step of day.route_steps || []) {
    const index=visits.findIndex((s,i)=>!used.has(i) && step.status==='planned' && s.place.id===step.place_id)
    if (index>=0) used.add(index)
    rows.push({index,step})
  }
  visits.forEach((_,index)=>{if(!used.has(index)) rows.push({index})})
  return <section className="compare-day" data-jump={'day-'+number} tabIndex={-1} aria-label={dayOf(number,en)}>
    <h4><b>{dayOf(number,en)}</b><span>{day.date?.slice(5).replace('-','.') || (en?'Undated':'날짜 미정')}</span></h4>
    {free && <p>{en?'Free day by request':'요청한 자유 일정'}</p>}
    {!rows.length && !free && <p>{staySummary(day,stay,en)}</p>}
    {rows.length>0 && <ol className="visit-order" role="list">{rows.map(({index,step},i)=>{
      const key=number+'-'+i
      return <li key={key}>{index<0 ?
        <p className="visit-caution"><span className="stop-number">{i+1}</span> {en&&step.label_en || step.label} · {en?'Unconfirmed':'미확정'}</p> :
        <VisitRow stop={visits[index]} day={day} index={index} order={i+1} en={en}
          expanded={open===key} toggle={()=>setOpen(open===key?null:key)}/>}</li>
    })}</ol>}
    {day.slots?.some(s=>s.status==='missing') && <p className="visit-caution">{en?'Some steps unconfirmed':'일부 일정 미정'}</p>}
    {day.lodging_request && day.lodging_request.status!=='candidate' &&
      <p className="night-label">{en?'Stay unconfirmed':'숙소 미정'}</p>}
  </section>
}

const warnings = course => unique([...importantChecks(course), ...(course.checks||[]),
  ...course.days.flatMap(d=>[...(d.checks||[]),...d.stops.flatMap(s=>s.checks||[])])])
// 여러 코스에 완전히 동일하게 붙은 설명만 공통으로 뺀다. 일차·상태·출처가 다르면 그대로 둔다.
const shared = lists => lists.length>1 ? unique(lists[0]).filter(v=>lists.every(xs=>xs.includes(v))) : []
export function commonInfo(courses) {
  const rows=shared(courses.map(c=>(c.request_evidence||[]).filter(r=>!r.place_id && !r.source_url).map(r=>JSON.stringify(r))))
  return {rows:rows.map(s=>JSON.parse(s)),checks:shared(courses.map(warnings))}
}
export function critical(rows,en) {
  return unique(rows.filter(r=>r.status==='conflict' || r.status==='check' && (r.priority || /^필수/.test(r.label))).map(r=>en && r.label_en || r.label))
}
export function warningTitle(checks,en) {
  const text=checks.join(' ')
  // 접근·알레르기·입장 제한은 근거를 접더라도 위험의 종류를 먼저 알려 준다.
  return [
    /접근|계단|휠체어|단차/.test(text) && (en?'Access':'접근성'),
    /알레르|안전|위험/.test(text) && (en?'Safety':'안전'),
    /연령|신분증|입장 제한|보호자|미성년|음주 조건|입장 불가/.test(text) && (en?'Entry':'입장 조건'),
    /예약 필|고정 예약|사전 예약|사전 신청|예약 마감/.test(text) && (en?'Booking':'예약'),
  ].filter(Boolean).join(' · ')
}
// 저장하기 전에도 실제 방문 순서와 확인된 기본료를 볼 수 있다.
// 자유 일정이나 숙박은 이동 추정치와 섞지 않고 서버의 일차별 안내를 따른다.
function Preview({course, en}) {
  const day = course.days.length === 1 && !course.days[0].stay && !course.daily_story ? course.days[0] : null
  const duration = (min,max) => Number.isFinite(min) && Number.isFinite(max) ?
    (min===max ? min : min+'–'+max)+(en?' min':'분') : (en?'Time unverified':'시간 미확인')
  const cost = day?.cost || course.cost
  return <>
    {day && <p className="trip-basics">
      {Number.isFinite(day.elapsed_max_minutes) && (en?'Est. ':'예상 ')}
      {day.elapsed_max_minutes==null && day.elapsed_min_minutes>0 ?
        (en?'At least ':'최소 ')+day.elapsed_min_minutes+(en?' min · upper limit unknown':'분 · 상한 미확인') :
        duration(day.elapsed_min_minutes,day.elapsed_max_minutes)} · {cost && Number.isFinite(cost.known_won) && day.stops.some(s=>s.fee_won!=null)
        ? cost.unknown_count ? (en?'Some fees unknown':'일부 요금 미확인') :
          (en?'Basic fees ₩':'기본료 ')+cost.known_won.toLocaleString('ko-KR')+(en?'':'원')
        : (en?'Fees unverified':'요금 미확인')}</p>}
      <div className="course-schedule">
        {/* 공통 주의는 한 번만, 실제 영업 미확인은 각 장소 옆에 남긴다. */}
        {course.days.some(d=>d.slots?.length>0) && <p>{en?'Suggested times · please check hours and transfers':'제안한 시각이에요. 영업시간과 실제 이동 시간을 확인해 주세요.'}</p>}
        {course.days.map(d=><section key={d.day_index}>
          <strong>{en?'Day '+d.day_index:d.day_index+'일차'} · {d.date || (en?'Open date':'날짜 미정')}</strong>
          {d.slots?.length ? d.slots.map((slot,i)=>{
              const place=d.stops.find(s=>s.place.id===slot.id)?.place
              return place ? <p key={i}><strong><SlotClock slot={slot} en={en}/></strong> · {en && place.name_en || place.name_ko}
                {!slot.hours_checked && <small>{en?' · Hours unverified':' · 운영 시간 미확인'}</small>}</p> :
                <p key={i} className={slot.status==='missing'?'visit-caution':undefined}>{slot.from && slot.to && <strong>{slot.from}–{slot.to} · </strong>}{(en && slot.label_en) || slot.label}{slot.reason && ' · '+((en && slot.reason_en) || slot.reason)}</p>
            }) : d.route_steps ? <><RouteSteps day={d} en={en}/>{d.stay?.items.length>0 && <p>{d.stay.items.join(' → ')}</p>}</> : d.stay ? <p>{d.stay.items.join(' → ')}</p> : d.allocation==='requested' ? <p>{en?'Free day by request':'요청한 자유 일정'}</p> :
            d.stops.map((s,i)=>{
              const leg=d.legs?.find(l=>!l.return && l.to_id===s.place.id && l.from_id===d.stops[i-1]?.place.id)
              return <div key={s.place.id+i}>
                {i>0 && <small>↓ {travelLabel(leg,en)}</small>}
                <p>{i+1}. {en && s.place.name_en || s.place.name_ko}
                  {s.stay && <small> · {en?'Suggested ':'권장 체류 '}{duration(s.stay.min_minutes,s.stay.max_minutes)}</small>}</p>
              </div>
            })}
        </section>)}
        {cost?.unknown_count>0 && Number.isFinite(cost.known_won) && course.days.some(d=>d.stops.some(s=>s.fee_won!=null)) &&
          <p>{en?'Known fees ₩'+cost.known_won.toLocaleString('ko-KR')+' · Unverified items '+cost.unknown_count :
            '확인한 기본료 '+cost.known_won.toLocaleString('ko-KR')+'원 · 미확인 '+cost.unknown_count+'건'}</p>}
        <small>{en?'Travel fares and optional purchases are separate.':'교통비와 선택 구매 비용은 별도예요.'}</small>
      </div>
  </>
}

function CourseColumn({course,rank,section,en,busy,choose,inspect,mood,common,days,selected}) {
  const [open,setOpen]=useState(null)
  const stops=course.days.flatMap(day=>day.stops)
  const main=anchorStop(stops)
  const fit=course.personalization || {}
  const ordered=course.kind==='sequence'
  const lodging=course.kind==='stay'
  const [title,lead]=course.daily_story || ordered || !main ? [course.concept,course.daily_story] : story(course,mood,en?'en':'ko')
  const conflicts=course.mode_summary?.status==='conflict'
  const checks=warnings(course).filter(t=>!common.checks.includes(t))
  const evidence=(course.request_evidence||[]).filter(r=>!common.rows.some(x=>JSON.stringify(x)===JSON.stringify(r)))
  const required=critical(evidence.filter(r=>r.status==='conflict'||/^필수/.test(r.label)),en)
  // 공통 경고에 이미 나온 조건은 세 열에 반복하지 않는다. 명칭은 근거와 같은 번역을 쓴다.
  const unmet=(course.unmet_activities || []).filter(label=>
    !common.rows.some(r=>r.label===label && r.priority && r.status==='check')
  ).map(label=>en && course.request_evidence?.find(r=>r.label===label)?.label_en || label)
  const warning=warningTitle(checks,en)
  const pending=course.weather_pending || course.days.some(d=>d.slots?.some(s=>s.status==='missing') || d.route_steps?.some(r=>r.status==='pending'))
  const aria=section ? section+' · '+(main?.place.name_ko || course.concept) : 'TOP '+rank
  const source=unique(stops.flatMap(s=>[s.detail_source_url,s.place.source_url,s.place.operator_url]).filter(v=>/^https:\/\//i.test(v)))
  const reasons=unique([title,lead,course.match_reason,fit.mood_reason,fit.profile_reason,course.concept,...(course.reasons||[])])
  const stayDays=course.days.filter(d=>d.stay || d.lodging_request)
  const more=[
    {key:'reason',label:en?'Why':'이유',tip:en?'Match and reasons':'적합도와 추천 근거',content:<>
      {!ordered && !lodging && <><p className="chat-fit">{en?'Match':'추천 적합도'} <strong>{Number.isFinite(fit.score)?(fit.score*100).toFixed(2)+'%':en?'Not scored':'미산출'}</strong></p>
        <p className="chat-fit-note">{course.alternative
          ? fit.score===0 ? (en?'None of the requested activities were verified.':'요청한 활동과 일치하는 근거를 찾지 못했어요.')
            : (en?'No personal score was calculated for this alternative.':'이 대안은 개인화 점수를 따로 계산하지 않았어요.')
          : (en?'Based on requests and preferences. This is not a satisfaction forecast.':'요청과 평소 성향을 반영한 알고리즘 점수예요. 만족 확률과는 달라요.')}</p></>}
      <NoteList values={reasons}/></>},
    evidence.length>0 && {key:'conditions',label:en?'Requests':'조건',tip:en?'How requests were handled':'요청별 반영 여부',important:!!required.length,
      content:<RequestEvidence course={{...course,request_evidence:evidence}} lang={en?'en':'ko'} hasLinks expanded/>},
    (stayDays.length>0 || lodging) && {key:'stay',label:en?'Stay':'숙소',tip:en?'Rooms and check-in':'숙박 후보와 입실 조건',content:<>
      {stayDays.map(d=><p key={d.day_index}>{dayOf(d.day_index,en)} · {d.stay?.items?.join(' → ') || d.lodging_request?.kind}
        {d.lodging_request?.nights>0 && <> · {d.lodging_request.nights}{en?' night(s)':'박'}</>}
        {Number.isFinite(d.lodging_request?.km) && <> · {en?'Straight line from night activity':'야간 장소에서 직선'} {d.lodging_request.km} km</>}</p>)}
      {lodging && fit.positive_coverage && !course.request_evidence?.length && main && <FacilityList fit={fit} hotel={main.place}/>}
      <p>{en?'Verify rates, availability and late return before booking.':'예약 전 빈방·요금·심야 입실 여부를 확인해 주세요.'}</p></>},
    checks.length>0 && {key:'caution',label:en?'Check':'주의',tip:en?'Hours and restrictions':'영업·입장 및 예약 주의사항',important:!!warning,content:<NoteList values={checks}/>},
    {key:'schedule',label:en?'Times':'시간',tip:en?'Times and costs':'일정과 비용',content:<Preview course={course} en={en}/>},
    source.length>0 && {key:'source',label:en?'Sources':'출처',tip:en?'Place information':'장소별 정보 출처',content:<ul>{source.map(url=>{
      const p=stops.find(s=>[s.detail_source_url,s.place.source_url,s.place.operator_url].includes(url)).place
      return <li key={url}><a href={url} target="_blank" rel="noreferrer">{nameOf(p,en)} · {url.split('/')[2]} ↗</a></li>
    })}</ul>},
  ]
  return <article className="paper chat-course" data-selected={selected} data-option={course.option_id} style={{gridRow:'span '+(days.length+2)}}>
    <header className="compare-rank">
      <h3><b className={!section?'chat-rank':undefined}>{section || (en?'Trip':'추천')} {rank}</b>
        {main?.place.district && <span>{main.place.district}</span>}</h3>
      {course.alternative ? <span className="alternative">{en?'Alternative route':'대안 코스'}
        {course.stay_unconfirmed && (en?' · Stay unconfirmed':' · 숙소 미정')}
        {unmet.length>0 && <span className="alternative-gap">{en?'Unverified activities':'미확인 활동'} · {unmet.join(' · ')}</span>}
      </span> : course.match_kind==='nearby' && <span>{en?'Alternative':'가까운 대안'}</span>}
      {conflicts && <p role="alert">{course.mode_summary.notes.join(' ')}</p>}
    </header>
    {days.map(n=>{
      const day=course.days.find(d=>d.day_index===n)
      return day ? <CompareDay key={n} day={day} en={en} open={open} setOpen={setOpen}
        stay={stops.find(s=>s.place.id===day.stay?.id) || (lodging && main)}/> : <div key={n} aria-hidden="true"/>
    })}
    <footer className="compare-footer">
      {(required.length>0 || warning) && <p className="visit-caution">{en?'Check':'확인 필요'} · {[...required,warning].filter(Boolean).join(' · ')}</p>}
      {/* 코스 근거는 한 곳에서 열고 선택 버튼과 구별한다. */}
      <CompareInfo en={en} items={[{...more[0],label:en?'Why & details':'이유와 상세',content:<>
        {more.filter(Boolean).map(item=><section key={item.key} data-topic={item.key}>
          {item.key==='reason' ? item.content : <details>
            <summary><Icon name={item.key==='stay'?'stay':item.key==='schedule'?'clock':item.key==='caution'?'caution':item.key==='source'?'book':'info'} size={18}/>{item.label}</summary>
            {item.content}
          </details>}</section>)}
      </>}]}/>
      {inspect && <button type="button" className="btn secondary compare-inspect" disabled={Boolean(busy)}
        onClick={()=>inspect(course.option_id,initialStyle)}>{en?'View and edit itinerary':'일정 보기 · 수정'}</button>}
      <div className="choose-area">
        {pending && <span>{en?'Open steps':'미확정 포함'}</span>}
        <span className="chat-save-hint">{en?'You’ll see the P&J version first :)':'선택시 P&J버전으로 먼저 보여집니다 :)'}</span>
        <button type="button" className="btn primary compare-choose" disabled={Boolean(busy)||conflicts}
          aria-label={aria+(en?' Choose course':' 코스 선택')} onClick={()=>choose(course.option_id,initialStyle)}>
          {conflicts ? (en?'Adjust times first':'시간 조정 필요') : busy===course.option_id ? (en?'Saving…':'저장 중…') : (en?'Choose this course':'이 코스 선택')}
        </button>
      </div>
    </footer>
  </article>
}

export function CourseGrid({courses,initialTab=0,lang='ko',busy,choose,inspect,mood,section,common={rows:[],checks:[]}}) {
  const [tab,setTab]=useState(initialTab)
  const grid=useRef(null)
  const en=lang==='en'
  const days=unique(courses.flatMap(c=>c.days.map(d=>d.day_index))).sort((a,b)=>a-b)
  // 같은 날을 비교하던 중 탭을 바꾸면 새 열에서 그 날짜를 찾는다. 창 크기를 바꿔도 비교한 방문을 유지한다.
  function switchTab(i) {
    const root=grid.current
    const visible=root.querySelector('article[data-selected=true]')
    const current=[...visible.querySelectorAll('.compare-day')].find(el=>el.getBoundingClientRect().bottom>128)
    const day=current?.dataset.jump
    const scrolled=current && current.getBoundingClientRect().top<=136
    setTab(i)
    if (scrolled) window.requestAnimationFrame(()=>{
      if (!root.isConnected) return
      const active=root.querySelector('article[data-selected=true]')
      const target=active.querySelector('[data-jump="'+day+'"]') || active.querySelector('.compare-day')
      target?.scrollIntoView({block:'start',behavior:'instant'})
    })
  }
  return <div ref={grid} className="chat-course-grid compare-grid" data-count={courses.length} aria-label={section || (en?'Main trips':'메인 추천')}
    style={{'--columns':courses.length}}>
    {courses.length>1 && <div role="tablist" className="compare-tabs" aria-label={section || (en?'Compare trips':'코스 비교')}>
      {courses.map((c,i)=><button key={c.option_id} role="tab" type="button" aria-selected={tab===i} tabIndex={tab===i?0:-1}
        onKeyDown={event=>{
          const next={ArrowRight:(i+1)%courses.length,ArrowLeft:(i+courses.length-1)%courses.length,Home:0,End:courses.length-1}[event.key]
          if (next==null) return
          event.preventDefault()
          event.currentTarget.parentElement.children[next].focus({preventScroll:true})
          switchTab(next)
        }} onClick={()=>switchTab(i)}>{en?'Trip ':'추천 '}{c.rank??i+1}</button>)}
    </div>}
    {courses.map((course,i)=><CourseColumn key={course.option_id} course={course} rank={course.rank??i+1} section={section} days={days}
      en={en} mood={mood} common={common} selected={tab===i} busy={busy} choose={choose} inspect={inspect}/>)}
  </div>
}
