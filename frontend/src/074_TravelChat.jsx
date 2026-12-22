// 역할: 기분·날짜·여행 희망을 한 대화에서 받고, 검증된 코스를 선택해 기존 계획 안내로 이동한다.
// [수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 단계 분기, 09/01 github_mcp_client.py 84~98행의 결과 검사·순회.
// [PnJ 적용] 사용자 답을 기다리는 단계는 React 상태, 실제 해석과 조회는 인증된 API가 담당한다.
import { chatExpression } from './222_chat_expression.js'
import { TripGuide, MealNotice } from './070_Courses.jsx'
import { compareRoutes } from './230_route_changes.js'
import { TripGroup, FriendSetting, TripPresenter } from './212_TravelFriend.jsx'
import { useEffect, useRef, useState } from 'react'
import { CompareInfo, CourseGrid, NoteList, commonInfo, critical, warningTitle } from './256_CourseCompare.jsx'
import CompanionButton from './268_Companion.jsx'
import { TripShortcuts } from './254_TripShortcuts.jsx'
import { RequestEvidence } from './183_PlaceView.jsx'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

const korean = {
  mood: '오늘은 어떤 기분이에요? 편하게 이야기해 주세요.',
  dates: '여행은 언제부터 언제까지 가능하세요?',
  style: '어떤 여행을 하고 싶으세요? 하고 싶은 일이나 피하고 싶은 것을 말씀해 주세요.',
}
const steps = [['mood', '기분', 'Mood'], ['dates', '날짜', 'Dates'], ['style', '스타일', 'Style'], ['result', '추천', 'Trips']]

function dateLabel(start, end, en) {
  if (!start || !end) return en?'Undecided':'아직 미정'
  if (start === end) return start + (en?' · Day trip':' · 당일 여행')
  // 달력의 날짜만 비교한다. 서머타임과 브라우저의 로컬 시각이 일수에 영향을 주지 않는다.
  const total = (Date.parse(end + 'T00:00:00Z') - Date.parse(start + 'T00:00:00Z')) / 86400000 + 1
  return start + ' ~ ' + end + ' · ' + total + (en?' days':'일')
}

function Reply({ children, editing, onEdit, disabled, en }) {
  return <div className="chat-reply"><p>{children}</p>
    <button type="button" className="chat-edit" aria-label={en?'Edit '+editing:editing+' 수정'} disabled={disabled} onClick={onEdit}>{en?'Edit':'수정'}</button>
  </div>
}

function Messages({ en, step, replying, changeStep, disabled, moodText, mood, dates, calendar, styleText, turns, removeTurn }) {
  const index = steps.findIndex(([key]) => key === step)
  const prompts = en ? {
    mood:'How are you feeling today? Tell me as much as you like.',
    dates:'When would you like to travel?',
    style:'What would you like to do or avoid on this trip?',
  } : korean
  // 처음부터 활동을 말한 사람에게는 선택적으로 더 받을 정보만 안내한다.
  const hasWishes = mood?.state?.desired?.length || mood?.state?.preferences?.length || mood?.state?.purpose?.pace
  const more = en ? 'Any travel preferences, like transport? Skip to see trips.' :
    '이동 방법처럼 더 알려 주실 게 있나요? 없으면 ‘스타일 생략’을 눌러 주세요.'
  return <div className="chat-messages">
    <p className="guide-bubble">{prompts.mood}</p>
    {replying && moodText.trim() && <div className="chat-reply"><p>{moodText.trim()}</p></div>}
    {index > 0 && <><Reply en={en} editing={en?'mood':'기분'} disabled={disabled} onEdit={() => changeStep('mood')}>{moodText || (en?'Mood skipped':'기분 생략')}</Reply>
      <p className="guide-bubble">{mood.empathy}{index===1 && (!dates.start || !dates.end) && <><br/>{prompts.dates}</>}</p></>}
    {index > 1 && <><Reply en={en} editing={en?'dates':'날짜'} disabled={disabled} onEdit={() => changeStep('dates')}>{calendarLabel(calendar,en) || dateLabel(dates.start, dates.end, en)}</Reply>
      <p className="guide-bubble">{hasWishes ? more : prompts.style}</p></>}
    {index > 2 && <Reply en={en} editing={en?'travel style':'여행 스타일'} disabled={disabled} onEdit={() => changeStep('style')}>{styleText || (en?'Style skipped':'스타일 생략')}</Reply>}
    {index >= 2 && turns.length > 0 && <div className="chat-turns">
      <b>{index === 2 ? (en?'Requests to include':'함께 반영할 추가 요청') : (en?'Additional requests':'추가로 말씀하신 내용')}</b>
      <ol>{turns.map((text, i) => <li key={i}>{text}
        {index === 2 && <button type="button" className="chat-edit" disabled={disabled}
          aria-label={en?`Remove request ${i+1}`:`${i + 1}번째 추가 요청 빼기`} onClick={() => removeTurn(i)}>{en?'Remove':'빼기'}</button>}</li>)}</ol>
    </div>}
  </div>
}

function ChatInput({ en, step, text, onChange, disabled, submit, skip, retry, pending = false }) {
  const feeling = step === 'mood'
  const refine = step === 'result'
  const composing = useRef(false)
  // [추가 개념] 한글 조합 중 Enter는 글자를 완성한다. 조합이 끝난 Enter만 전송하고 Shift+Enter는 줄바꿈한다.
  function enter(event) {
    if (event.key !== 'Enter' || event.shiftKey || composing.current || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return
    event.preventDefault()
    if (!event.repeat && !disabled) event.currentTarget.form.requestSubmit()
  }
  return <form className="chat-compose" onSubmit={event => { event.preventDefault(); if (!composing.current && !disabled && text.trim() && text.length<=1000) submit() }}>
    <label className="sr-only" htmlFor="chat-draft">{en ? (refine?'Change your trip':feeling?'How you feel':'Travel style') : refine ? '추가 여행 요청' : feeling ? '현재 기분' : '원하는 여행 스타일'}</label>
    <textarea id="chat-draft" rows="3" maxLength={1000} autoComplete="off" value={text} onChange={event => onChange(event.target.value)}
      onCompositionStart={() => { composing.current = true }} onCompositionEnd={() => { composing.current = false }}
      onKeyDown={enter} disabled={disabled} placeholder={pending ? (en?'Continue or clarify just one detail.':'이어서 찾거나 바꿀 부분만 알려 주세요.') : en ? (refine?'Keep the exhibition and add a café.':feeling?'Tell me what’s on your mind.':'Activities, places or things to avoid') : refine ? '예를 들어, 전시는 그대로 두고 카페만 추가해 주세요.' :
        feeling ? '지금의 마음을 적어 주세요.' : '하고 싶은 일, 가고 싶은 동네, 피할 곳'}/>
    <div className="chat-compose-actions">
      {refine ? <small>{en?'Your saved trips won’t change.':'저장한 여행은 그대로예요.'}</small> :
        <button type="button" className="text-button" disabled={disabled} onClick={skip}>{en?'Skip':feeling ? '기분 생략' : '스타일 생략'}</button>}
      <button className="btn primary" disabled={disabled || !text.trim() || text.length>1000}>
        {pending && !retry ? (en?'Continue':'이어서 찾기') : en?(retry?'Retry':refine?'Update suggestions':'Send'):retry ? '다시 시도' : refine ? '다시 추천받기' : '전송'}<Icon name="arrow" size={17}/></button>
    </div>
  </form>
}

// 서버의 내부 진행률은 추측하지 않고 실제 발송한 요청만 구별한다.
function Hourglass({ en, action }) {
  const message = action==='mood' ? (en?'Preparing a reply…':'답변을 준비하고 있어요…') :
    action==='refine' ? (en?'Checking your request…':'말씀하신 내용을 확인하고 있어요…') :
      (en?'Looking for trips for you…':'잘 어울리는 여행을 찾고 있어요…')
  if(action!=='mood')return <TripGroup variant="wide">{message}</TripGroup>
  return <div className="chat-wait" role="status" aria-live="polite">
    <svg className="chat-hourglass" aria-hidden="true" viewBox="0 0 28 28" width="30" height="30" fill="none">
      <path d="M5 3h18M5 25h18M7 4c0 5 2 7 7 10-5 3-7 5-7 10m14-20c0 5-2 7-7 10 5 3 7 5 7 10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
      <path d="M9 7h10l-5 5zm5 10 5 5H9z" fill="currentColor"/>
    </svg><p>{message}</p>
  </div>
}

function RouteChanges({diff, en}) {
  return <div className="route-comparison">
    {[[en?'Kept':'유지',diff.kept],[en?'Added':'추가 요청',diff.extra],[en?'Removed':'해제',diff.removed]].map(([label,items])=>
      items.length>0 && <span key={label} data-extra={items===diff.extra}><b>{label}</b> {items.join(' · ')}</span>)}
    <p className="route-change">{diff.added>0 && <strong>{en?'New routes: '+diff.added:'새 동선 '+diff.added+'개'}</strong>}
      {diff.changes.length ? diff.changes.join(' / ') : (en?'The stops and their order are unchanged.':'방문 장소와 순서는 이전 추천과 같아요.')}</p>
  </div>
}

// 날짜 범위와 실제로 선택된 여행일을 분리한다. 여행일의 강수확률을 비 예보로 바꾸지 않는다.
function calendarLabel(plan, en) {
  if (!plan?.flexible || !plan.windows.length) return ''
  const range = plan.windows[0][0] + ' ~ ' + plan.windows.at(-1)[1]
  return range + (en ? ' · '+plan.days+' days' : ' 중 '+(plan.days>1 ? (plan.days-1)+'박 ' : '')+plan.days+'일')
}

function WeatherDecision({plan, en, message}) {
  if (!plan) return null
  const label = en ? {dry:'No rain forecast',rain:'Rain forecast',unknown:'Not confirmed',error:'Lookup failed'} :
    {dry:'비 예보 없음',rain:'비 예보 있음',unknown:'미확인',error:'조회 실패'}
  const scope = calendarLabel(plan, en)
  const rule = en ? {required:'Rain-free days only',preferred:'Prefer no rain',withdrawn:'Rain allowed'} :
    {required:'비 없는 날만',preferred:'비 없는 날 선호',withdrawn:'비 조건 해제'}
  return <div className="weather-decision">
    <strong>{[scope || dateLabel(plan.start, plan.end, en), rule[plan.rain]].filter(Boolean).join(' · ')}</strong>
    {scope && <span> · {plan.start ? dateLabel(plan.start,plan.end,en) : en?'Dates unconfirmed':'날짜 미확정'}</span>}
    {plan.message && message !== plan.message && <p>{plan.message}</p>}
    {plan.candidates.length>0 && <details className="chat-card-notes">
      <summary>{en?'Forecast by date range':'날짜별 예보 근거'} · {plan.candidates.length}{en?' windows':'개 조합'}</summary>
      <ul>{plan.candidates.map(c=><li key={c.start}>{c.start} ~ {c.end} · {label[c.status]}</li>)}</ul>
      <p>{en?'Hourly precipitation type for every visit district. A regional outlook cannot confirm the entire day.':'방문 구별로 하루 24시간의 강수 형태를 확인해요. 강수확률과 수도권 중기 전망은 참고용이에요.'}</p>
      <ul>{plan.checks.map(c=><li key={c.date+c.district}>{c.date} · {c.district} · {label[c.decision]} {c.issued_at?.slice(0,16).replace('T',' ')}</li>)}</ul>
      {plan.outlooks.some(c=>c.status==='ok') && <details><summary>{en?'Regional outlook only':'수도권 중기 전망 · 참고용'}</summary>
        <ul>{plan.outlooks.filter(c=>c.status==='ok').map(c=><li key={c.date}>{c.date} · {Object.entries(c.outlook).map(([k,v])=>k+' '+v).join(' / ')}</li>)}</ul></details>}
      <a href="https://www.weather.go.kr/w/weather/forecast/short-term.do" target="_blank" rel="noreferrer">{en?'KMA forecast':'기상청 예보 보기'}</a>
    </details>}
  </div>
}

function TravelResults({ lang, result, busy, choose, inspect, changeStep, error, headingRef, presenting, dates, go }) {
  const en=lang==='en'
  const {options,weather_plan:weather,message,forecasts=[]}=result
  const count=options.length
  const conditional=['error','unknown','no_match'].includes(weather?.status)
  const diff=result.comparison?.[en?'en':'ko']
  const common=commonInfo(options)
  const sharedChecks=[...new Set([...common.checks,...(result.travel_notes || [])])]
  const openMenu=options.find(c=>c.meal_request?.status==='unverified')?.meal_request
  // 숙소 희망과 실제 동선 검증은 구분한다. 숙소를 찾지 못한 경우에는 기존 사유를 우선한다.
  const checkStayRoute=result.trip_needs?.nearby_stay && options.some(c=>
    c.days.some(d=>d.route_steps?.some(s=>s.kind==='hotel' && s.status==='planned')))
  // 296에서 분리한 실제 객실 조건만 번역한다. 새 속성은 원래 이름을 남긴다.
  const roomNames={'욕조':'bathtub','주방':'kitchenette','세탁기':'washing machine','발코니':'balcony','금연 객실':'non-smoking room'}
  const roomCheck=en && result.reason_code==='room_unverified' && result.room_conditions?.length
    ? 'Please check with the hotel. We couldn’t verify the following for this room type · '+result.room_conditions.map(item=>roomNames[item] || item).join(' · ') : ''
  // 세 코스와 함께 보류한 객실 조건은 조회 성공 여부와 분리해 표시한다.
  const roomPending=options.some(c=>c.alternative && c.stay_unconfirmed) && result.room_conditions?.length
  const labels=critical(common.rows.filter(r=>!result.stay_question || r.label!=='둘째 밤 숙소'),en)
  // 일차별 기상 조건은 일반 예보 목록이 비어도 응답에 남아 있을 수 있다.
  const dailyWeather=options.flatMap((c,i)=>c.days.filter(d=>d.weather?.message).map(d=>({
    rank:c.rank??i+1,day:d.day_index,message:d.weather.message,status:d.weather.status,
  })))
  const missingWeather=[...new Set(dailyWeather.filter(w=>['unknown','error'].includes(w.status)).map(w=>w.day))]
  const weatherText=[...new Set(dailyWeather.map(w=>w.message))].map(text=>{
    const ranks=dailyWeather.filter(w=>w.message===text).map(w=>w.rank)
    return ranks.length===count ? text : (en?'Trip ':'추천 ')+ranks.join(', ')+' · '+text
  })
  const warning=warningTitle(sharedChecks,en)
  const complete=!conditional && count===3 && result.status==='ok' && !options.some(c=>
    c.room_tv?.status==='check' || c.days.some(d=>d.route_steps?.some(r=>r.status==='pending')))
  const forecastsView= <>
    <WeatherDecision plan={weather} en={en} message={message}/>
    <NoteList values={weatherText}/>
    {forecasts.length>0 && <><ul>{forecasts.map((item,i)=><li key={i}>{item.date} · {item.district} · {item.message}
      {item.status==='ok' && item.issued_at && <> · {item.issued_at.slice(0,16).replace('T',' ')} {en?'KST':'발표 (한국시간)'}</>}</li>)}</ul>
      <a href="https://www.weather.go.kr/w/weather/forecast/short-term.do" target="_blank" rel="noreferrer">{en?'KMA forecast':'기상청 단기예보 확인'}</a></>}
  </>
  const details=[
    (weather || forecasts.length>0 || dailyWeather.length>0) && {key:'weather',label:en?'Weather':'날씨',tip:en?'Forecast for trip dates':'날짜별 예보와 확인 범위',content:forecastsView,important:conditional || !!missingWeather.length},
    {key:'conditions',important:labels.length>0,label:en?'Requests':'조건',tip:en?'Shared preferences':'공통 조건과 추천 안내',
      content:<>{labels.length>0 && <strong>{en?'Check':'확인 필요'} · {labels.join(' · ')}</strong>}<p>{message}</p>{result.welcome && <p>{result.welcome}</p>}
        {common.rows.length>0 && <RequestEvidence course={{days:[],request_evidence:common.rows}} lang={lang} expanded/>}
        <button type="button" className="text-button" disabled={!!busy} onClick={()=>go('style')}>{en?'Edit places':'여행지 수정'}</button></>},
    sharedChecks.length>0 && {key:'caution',label:en?'Check':'주의',tip:en?'Important checks':'입장·예약 등 방문 전 확인',content:<NoteList values={sharedChecks}/>,important:!!warning},
    diff && {key:'difference',label:en?'Changes':'변경',tip:en?'Changes to stops and requests':'변경된 장소와 조건',content:<RouteChanges diff={diff} en={en}/>},
  ]
  const first=options[0]?.days
  const period=dateLabel(first?.[0]?.date || dates.start,first?.at(-1)?.date || dates.end,en)
  return <section className="chat-results" data-jump="courses" tabIndex={-1} aria-label={en?'Personalised trips':'개인맞춤 여행 추천'}>
    <div className="chat-result-heading" data-empty={!count}>
      {presenting && complete && result.displayReply!=='support' && <TripPresenter event={result.gesture}/>}
      <div className="trip-headline">
        <h2 ref={headingRef} tabIndex="-1">{count ? (en?'Your trips':'나의 추천 코스') :
          result.dialog?.action === 'feeling' ? (en?'What you shared':'들려주신 이야기') :
            (en?'Check your requests':'여행 조건 확인')}</h2>
        <span className="trip-period">{period}</span>
        {!count && <><p className="subtle" role="status">{roomCheck || message}</p>{forecastsView}
          <NoteList values={sharedChecks.filter(t=>!message?.includes(t))}/></>}
      </div>
      {count>0 ? <>
        {result.stay_question && <button type="button" disabled={!!busy} className="second-night" onClick={()=>go('stay')}>
          <Icon name="stay" size={18}/>{en?'Second night open · Choose':'둘째 밤 숙소 미정'} ›</button>}
        <CompareInfo items={details} en={en}/>
      </> : <div className="trip-controls">
        <button type="button" className="text-button" disabled={!!busy} onClick={()=>changeStep('dates')}>{en?'Change dates':'날짜 조정'}</button>
        <button type="button" className="text-button" disabled={!!busy} onClick={()=>changeStep('style')}>{en?'Edit activities or area':'희망 활동·지역 조정'}</button>
      </div>}
    </div>
    {count>0 && (openMenu || roomPending || conditional || missingWeather.length>0 || warning || labels.length>0 || result.trip_needs || result.status!=='ok') &&
      <div className="compare-alert" role="status">
        <MealNotice meal={openMenu} en={en}/>
        {!!roomPending && <span>{en?'Room details unverified':'객실 조건 확인 필요'}</span>}
        {!conditional && missingWeather.length>0 && <span>{en?'Forecast unconfirmed':'예보 미확인'}</span>}
        {conditional && <strong>{weather.message || (en?'Weather unconfirmed':'날씨 미확인')}</strong>}
        {warning && <span>{warning} {en?'to check':'확인'}</span>}
        {labels.map(label=><span key={label}>{label} · {en?'Check':'확인 필요'}</span>)}
        {result.trip_needs && <strong className="place-count">{en?'Available options':'장소 후보'} · {count}{en?'':'개'}</strong>}
        {checkStayRoute && <span>{en?'Distance and travel time to the stay are unverified.':'숙소까지 실제 이동 거리·시간 미확인'}</span>}
        {result.status!=='ok' && message!==weather?.message && <span>{message}</span>}
      </div>}
    {error && <p className="error" role="alert">{error}</p>}
    {count>0 && Number.isInteger(result.edited) && <p role="status">{en?'Trip '+(result.edited+1)+' updated.':
      '추천 '+(result.edited+1)+'에 반영했어요.'}</p>}
    {count>0 && <CourseGrid courses={options} initialTab={result.edited} lang={lang} busy={busy} choose={choose} inspect={inspect} mood={result.state?.emotions} common={common}/>}
    {count>0 && count<3 && !result.trip_needs && result.status==='ok' && <aside className="chat-shortage">
      <span>{en?'These are all the matches.':'지금 조건에 맞는 코스는 여기까지예요.'}</span>
      <button className="text-button" type="button" disabled={!!busy} onClick={()=>go('dates')}>{en?'Change dates':'날짜 조정'}</button>
      <button className="text-button" type="button" disabled={!!busy} onClick={()=>go('style')}>{en?'Edit activities or area':'희망 활동·지역 조정'}</button>
    </aside>}
    {[['related', en?'Other options':'또 다른 선택'], ['discovery', en?'Unexpected finds':'뜻밖의 발견']].map(([key,title])=>result[key]?.length>0 &&
      <section key={key} className="chat-more" aria-label={title}><h2>{title}</h2>
        <CourseGrid courses={result[key]} lang={lang} section={title} busy={busy} choose={choose} inspect={inspect} mood={result.state?.emotions}/>
      </section>)}
  </section>
}

// 바로가기는 이전 결과를 둔 채 초안만 편집한다. 취소·다른 메뉴 이동으로 대화를 다시 보내지 않는다.
function RequestEditor({en,name,values,setValues,onApply,onClose,disabled}) {
  const label={dates:en?'Edit dates':'날짜 수정',style:en?'Edit places':'여행지 수정',mood:en?'Edit mood':'기분 수정'}[name]
  const adjust=(key,value)=>setValues(old=>({...old,[key]:value}))
  return <form className="compare-edit" data-jump={name} onSubmit={e=>{e.preventDefault();onApply()}}
    onKeyDown={e=>{if(e.key==='Escape' && !e.nativeEvent.isComposing)onClose()}}>
    <strong>{label}</strong>
    {name==='dates' ? <div className="chat-date-fields">{['start','end'].map((key,i)=>
      <label key={key}>{en?['Start date','End date'][i]:['시작일','종료일'][i]}
        <input type="date" required value={values[key]} min={i?values.start:undefined}
          onChange={e=>adjust(key,e.target.value)}/></label>)}</div> :
      <textarea aria-label={label} value={values[name]} maxLength={1000} rows="3" onChange={e=>adjust(name,e.target.value)}/>}
    <div className="trip-controls">
      <button type="button" className="text-button edit-cancel" onClick={onClose}>{en?'Cancel':'취소'}</button>
      <button className="btn primary" disabled={disabled}>{en?'Continue editing':'수정 이어가기'}</button>
    </div>
  </form>
}

export default function TravelChat({ openPlan, created, lang='ko', onLanguage, planId }) {
  const en = lang === 'en'
  const [step, setStep] = useState('mood')
  // [추가 개념] 현재 #travel 방문에만 인사 크기 표시를 둔다. 새로고침·뒤로 가기 때
  // 인물 사진을 다시 크게 띄우지 않는다. 대화 원문이나 회원 식별자는 기록하지 않는다.
  const [started, setStarted] = useState(()=>window.history.state?.pnjCompact===true)
  const [moodText, setMoodText] = useState('')
  const [styleText, setStyleText] = useState('')
  const [mood, setMood] = useState(null)
  const [dates, setDates] = useState({ start: '', end: '' })
  const [amend,setAmend]=useState(null)
  const openTalk=day=>setAmend({day})
  const [result, setResult] = useState(null)
  // 추천 순위는 표시용이다. 임시안은 서버가 발급한 번호와 같은 추천 묶음 안에서만 교체한다.
  const [detail,setDetail] = useState(null)
  // 기존 스타일과 후속 발화를 섞어 한 문장으로 만들면 '아까'와 '지금'의 순서가 사라진다.
  // 탭의 메모리에서만 완성된 요청과 작성 중인 입력을 분리하고 실패한 턴은 기록하지 않는다.
  const [turns, setTurns] = useState([])
  // 화면에만 남길 대화와 서버가 계산에 재사용할 조건을 분리한다. 다시 입력한 조건은 매번 서버에서 판정한다.
  const [conversation, setConversation] = useState([])
  const [draft, setDraft] = useState('')
  const [quickReply,setQuickReply]=useState('')
  const [refineError, setRefineError] = useState('')
  const [busy, setBusy] = useState('')
  const [searching, setSearching] = useState(false)
  const [gesture, setGesture] = useState(null)
  const [error, setError] = useState('')
  const request = useRef(null)
  const panel = useRef(null)
  const resultHeading = useRef(null)
  // 이 대화의 입력은 화면을 떠날 때 함께 해제한다. 회원 DB·브라우저 저장소·URL에는 기록하지 않는다.
  useEffect(() => () => { request.current?.abort(); request.current = null }, [])
  useEffect(() => {
    // 응답 중 선택창을 열었다면 배경으로 포커스와 스크롤을 가져가지 않는다.
    if (planId || document.querySelector('.friend-dialog[open]')) return
    if (step === 'result') {
      resultHeading.current?.focus({preventScroll:true})
      resultHeading.current?.closest('.chat-results')?.scrollIntoView({block:'start'})
    }
    else if (step!=='mood' || window.history.state?.pnjCompact) {
      // [수업 기반] 08/02 langgraph_conditional_edge.py 94~110행의 단계 분기.
      // 긴 대화 다음 날짜·희망 입력이 화면 밑으로 밀리면 필요한 만큼만 이동한다.
      // 타이핑이나 친구 교체로는 실행하지 않고, 읽던 말풍선을 가능한 한 남긴다.
      const form = panel.current
      form?.focus({ preventScroll: true })
      if (form && form.getBoundingClientRect().bottom > window.innerHeight) {
        form.scrollIntoView({block:'nearest'})
      }
    }
  }, [step, result, planId])
  useEffect(() => {
    if (step === 'result' && error && !document.querySelector('.friend-dialog[open]')) {
      resultHeading.current?.closest('.chat-results')?.scrollIntoView({block:'start'})
    }
  }, [error, step])

  // 타이핑이나 친구 변경으로는 움직이지 않는다. 실제 조회가 길어질 때만
  // 전송 직전 보던 입력창 밑으로 밀려난 진행 안내와 취소 버튼을 보여 준다.
  useEffect(()=>{
    if (!searching || planId || document.querySelector('dialog[open]')) return
    const indicator = document.querySelector('.travel-chat .trip-present[data-role="preparing"]')
    const cancel = indicator?.parentElement.querySelector('.chat-cancel')
    if (!cancel || indicator.getBoundingClientRect().top>window.innerHeight+90) return
    const floor = document.querySelector('.trip-shortcuts')?.getBoundingClientRect()
    const limit = floor?.width>window.innerWidth*0.7 ? floor.top : window.innerHeight
    const extra = cancel.getBoundingClientRect().bottom+14-limit
    if (extra>0) window.scrollBy({top:extra,behavior:'instant'})
  },[searching,planId])

  const [editor,setEditor]=useState('')
  const [edits,setEdits]=useState({})
  const historyBox=useRef(null)
  const editFrame=useRef(0)
  useEffect(()=>()=>window.cancelAnimationFrame(editFrame.current),[])
  const comparing=step==='result' && result?.options.length>0
  function moveTo(action) {
    window.cancelAnimationFrame(editFrame.current)
    if (['mood','style','dates'].includes(action)) {
      if (busy) return
      setEdits(v=>({mood:moodText,style:styleText,...dates,...v}))
      setEditor(action)
      historyBox.current.open=true
    }
    editFrame.current=window.requestAnimationFrame(()=>{
      const main=historyBox.current?.closest('main')
      if(!main) return
      const selectors={refine:'.chat-refine textarea',stay:'.stay-confirm button, .chat-refine textarea',friend:'.friend-opener'}
      const node=main.querySelector(selectors[action] || '.compare-edit :is(input,textarea)')
      if(!node) return
      node.focus({preventScroll:true})
      if(action==='friend') { if (node.hasAttribute('aria-haspopup')) node.click();return }
      const target=action==='stay' ? main.querySelector('.stay-confirm') || node : node
      target.scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
    })
  }
  function closeEditor() {
    const key=editor
    setEdits(old=>{
      const next={...old}
      for(const field of key==='dates'?['start','end']:[key]) delete next[field]
      return next
    })
    setEditor('')
    historyBox.current.open=false
    historyBox.current.querySelector('summary').focus()
  }
  function applyEditor(){
    if(busy)return
    if(editor==='dates')setDates({start:edits.start,end:edits.end})
    else if(editor==='mood')setMoodText(edits.mood)
    else setStyleText(edits.style)
    changeStep(editor)
  }
  function changeStep(nextStep) {
    setEditor('');setEdits({})
    setError('')
    setRefineError('')
    setResult(null)
    setStep(nextStep)
  }
  // 상태 렌더 전의 연속 클릭도 차단한다. 지연되거나 취소된 이전 응답이 새 대화를 덮지 않게 한다.
  async function send(name, path, payload, accept) {
    if (request.current) return
    const controller = new window.AbortController()
    request.current = controller
    const cue = {}
    setGesture(cue)
    setBusy(name)
    setError('')
    setRefineError('')
    const fail = name === 'refine' ? setRefineError : setError
    const timeout = window.setTimeout(() => controller.abort(), 120000)
    // 검색 없는 설명·유지·정정에는 신호가 오지 않는다. 타이머는 사진만 늦추며
    // 응답은 바로 처리한다. 친구를 바꾸어도 타이머와 요청의 소유자는 이 전송 한 건이다.
    let timer, reply, saved
    // 224가 현재 희망과 감정을 함께 판별해 허용한 실제 조회 신호만 표시한다.
    const display = {
      reply: kind => { reply = kind },
      saved: value => { saved = value },
      lookup: path === '/travel/recommend' ? () => {
        if (request.current !== controller || controller.signal.aborted) return
        timer = window.setTimeout(() => {
          if (request.current === controller && !controller.signal.aborted) setSearching(true)
        }, 350)
      } : null,
    }
    try {
      const response = await api(path, 'POST', payload, controller.signal, undefined, display)
      if (request.current === controller) {
        if (controller.signal.aborted) throw controller.signal.reason
        accept(response, reply, saved, cue)
      }
    } catch (problem) {
      if (request.current === controller) fail(controller.signal.aborted ? (en?'This is taking longer than expected. Please retry with the same input.':'응답이 오래 걸리고 있어요. 입력하신 내용으로 다시 시도해 주세요.') : problem.message)
    } finally {
      window.clearTimeout(timeout)
      window.clearTimeout(timer)
      if (request.current === controller) { request.current = null; setBusy(''); setSearching(false) }
    }
  }
  // 답변이 오기 전에는 busy로 표시하고, 서버가 받은 뒤에만 현재 방문의 표시를 고정한다.
  // 생략만 하고 날짜를 고르는 동안은 작은 정면을 유지한다. 첫 추천 요청도 대화의 시작이다.
  function markStarted() {
    if (started) return
    setStarted(true)
    window.history.replaceState({...window.history.state,pnjCompact:true}, '')
  }
  function enterMood(skip = false) {
    // 입력 중과 전송 요청을 구별한다. 공백은 '기분 생략' 버튼으로만 보낼 수 있다.
    if (request.current || (!skip && (!moodText.trim() || moodText.length>1000))) return
    const text = skip ? '' : moodText.trim()
    if (skip) setMoodText('')
    return send('mood', '/travel/mood', { text }, (response, reply) => {
      if (!response?.state || typeof response.empathy !== 'string') throw new Error('마음 해석을 읽지 못했어요. 다시 시도해 주세요.')
      // 요청 중에는 즉시 작은 표식을 보여 주되 첫 요청이 거절되면 환영으로 돌아간다.
      // 한 번이라도 정상 접수된 대화는 수정·오류·재시도 때도 처음으로 되돌리지 않는다.
      if (text) markStarted()
      setMoodText(text); setMood({...response, reply}); changeStep('dates')
    })
  }
  function enterDates(skip = false) {
    if (!skip && (!dates.start || !dates.end || dates.start > dates.end)) {
      setError(en ? 'Choose both dates in order or select Undecided.' : !dates.start || !dates.end ? '시작일과 종료일을 모두 선택하거나 ‘아직 미정’을 눌러 주세요.' : '종료일은 시작일과 같거나 늦어야 해요.')
      return
    }
    if (skip) setDates({ start: '', end: '' })
    changeStep('style')
  }
  function recommend(skip = false, refine = false, answer = draft) {
    if (request.current || (refine && !answer.trim())) return
    // 빠른 답변도 같은 전송·취소 경로를 거친다. 작성 중이던 글을 대신 보내지 않는다.
    if (refine) setQuickReply(answer!==draft ? answer.trim() : '')
    const text = skip ? '' : styleText.trim()
    const next = refine ? [...turns, answer.trim()] : turns
    if (skip) setStyleText('')
    return send(refine ? 'refine' : 'recommend', '/travel/recommend', { mood: mood.state, text,
      ...(next.length ? { refinements: next.slice(0, 32) } : {}),
      ...(next.length > 32 ? { question: next.at(-1) } : {}),
      ...(refine ? { empty_result:!result.options.length && ['empty','pending_stay','unavailable','clarify'].includes(result.status), seoul_offer: result.status === 'outside' && !conversation.at(-1)?.retained,
        omit: result.options.flatMap(c => c.days.flatMap(d => d.stops.filter(s => result.trip_needs || s.role === 'anchor').map(s => s.place.id))) } : {}),
      start_date: dates.start || null, end_date: dates.end || null }, (response, displayReply, _saved, cue) => {
      if (!response || !Array.isArray(response.options)) throw new Error('여행 코스를 읽지 못했어요. 다시 시도해 주세요.')
      // 해석이 보류된 문장을 다음 턴마다 다시 적용하면 같은 오류가 이어진다. 수정 가능한 초안으로 둔다.
      if (refine && ['unavailable', 'clarify', 'unsupported'].includes(response.status)) {
        throw new Error(response.message)
      }
      markStarted()
      // 스타일 단계의 감정 정정도 이후 요청에만 반영한다. 앞서 표시한 공감 말풍선은 유지한다.
      if (response.mood_update) {
        const { emotions, talk_cues, purpose } = response.mood_update
        setMood(old=>({...old, reply:displayReply, state:{...old.state,emotions,talk_cues,purpose:purpose || {...old.state.purpose,tired:emotions.includes('피로')}}}))
      }
      if (refine) {
        const { action, message } = response.dialog || {}
        setConversation(previous => [...previous, { user: answer.trim(), retained: response.keep_result, displayReply,
          reply: message || response.message }])
        if (!response.keep_draft && answer===draft) setDraft('')
        if (response.keep_result) return
        if (action === 'undo') setTurns(turns.slice(0, -1))
        else if (action === 'switch') setTurns([...turns, response.dialog.consent_only ? '서울에서 비슷하게' : answer.trim()])
        else if (!['more','resume'].includes(action)) setTurns(next)
      } else setConversation([])
      setStyleText(text)
      setDates({ start: response.start_date || '', end: response.end_date || '' })
      // 재발급된 후보 번호나 점수 변화는 새 동선이 아니다. 방문 순서끼리만 비교한다.
      const comparison = refine ? {ko:compareRoutes(result,response), en:compareRoutes(result,response,true)} : null
      setEditor('');setEdits({})
      if (historyBox.current && response.options.length) historyBox.current.open=false
      setResult({...response, thread:response.options.map(c=>c.option_id).join(':'), displayReply, comparison, gesture:cue}); setStep('result')
    })
  }
  function inspect(id,style) {
    const group=['options','related','discovery'].find(key=>result[key]?.some(c=>c.option_id===id))
    if(!group || request.current)return
    const slot=result[group].findIndex(c=>c.option_id===id)
    return send('schedule','/travel/options/'+encodeURIComponent(id)+'/density',{style},course=>{
      if(course.option_id!==id || course.style!==style)throw new Error(en?'Try again.':'다시 시도해 주세요.')
      setDetail({group,slot,course,origin:id})
      window.scrollTo(0,0)
    })
  }
  function choose(id, style) {
    // 현재 결과에 없는 이전 후보의 클릭은 저장으로 이어지지 않는다.
    if (request.current || ![...result.options,...(result.related||[]),...(result.discovery||[])].some(c=>c.option_id===id)) return
    return send(id, '/plans', { option_id: id, style }, (plan, reply, saved) => { setDetail(null); openPlan(plan, saved) })
  }
  function cancel() { request.current?.abort(); request.current = null; setBusy(''); setSearching(false); setError('') }
  const index = steps.findIndex(([key]) => key === step)
  // 08/02 조건 분기처럼 실제 대화 단계와 요청 종류에서 표시 상태만 고른다.
  // 대화 입력·추천 조건에는 표시 상태나 선택한 친구를 전달하지 않는다.
  const welcome = !started && step==='mood' && !mood && busy!=='mood'
  const listening = started || (busy==='mood' && Boolean(moodText.trim())) || busy==='recommend'
  const activity = busy ? (busy==='mood' ? 'reply' : ['recommend','refine'].includes(busy) ? busy : 'save') :
    (refineError || error) ? 'error' : welcome ? 'welcome' : step==='result' ?
      (conversation.at(-1)?.retained ? 'keep' : result.status) : step
  // 결과의 위쪽은 기존 안내다. 아래 추가 대화의 표정으로 과거 안내를 바꾸지 않는다.
  const expression = chatExpression({ step, busy, searching, failed: error || refineError,
    confirming:result?.stay_question || ['clarify','pending_stay'].includes(result?.status),
    reply: step === 'result' ? (conversation.length ? conversation.at(-1).displayReply : result?.displayReply) : mood?.reply })
  if (planId) return <TripGuide created={created} key={planId} id={planId} lang={lang} onLanguage={onLanguage}
    onReturn={step==='result' && result?.options.length ? ()=>{ window.location.hash='travel' } : undefined}/>
  if(detail) {
    const {group,slot,course,origin}=detail
    return <TripGuide key={origin} id={origin} offer={course} initialChange={detail.change} lang={lang} onLanguage={onLanguage}
      onSave={choose} saving={!!busy} saveError={error}
      onReturn={()=>{
        setDetail(null);setError('')
        window.requestAnimationFrame(()=>document.querySelector('.chat-results')?.scrollIntoView({block:'start'}))
      }}
      onAmend={updated=>{
        setDetail({...detail,course:updated})
        setResult(old=>({...old,comparison:null,edited:group==='options'?slot:old.edited,
          [group]:old[group].map((c,i)=>i===slot?updated:c)}))
      }}/>
  }
  const messages = <Messages en={en} replying={busy==='mood'} step={busy === 'recommend' ? 'result' : step} changeStep={changeStep} disabled={Boolean(busy)}
    moodText={moodText} mood={mood} dates={dates} calendar={step==='result' ? result?.weather_plan : null} styleText={styleText}
    turns={turns} removeTurn={index => setTurns(turns.filter((_, i) => i !== index))}/>
  const results=step === 'result' && result && <TravelResults key={result.options.map(c=>c.option_id).join(':')} dates={dates} go={moveTo} lang={lang} result={result} busy={busy} choose={choose} inspect={inspect} changeStep={changeStep} error={error} headingRef={resultHeading}
      presenting={!busy && !refineError && !error && !conversation.at(-1)?.retained}/>
  return <main className="main-pad travel-chat" data-stage={step} data-activity={activity} data-comparing={!!comparing}>
    {step==='result' && <TripShortcuts onDaily={()=>setAmend({daily:true})} en={en} days={[...new Set(result.options.flatMap(c=>c.days.map(d=>d.day_index)))].sort((a,b)=>a-b)}
      onEdit={moveTo} onAmend={openTalk}
      busy={!!busy}/>}
    <a className="back-link" href="#home"><Icon name="back" size={16}/>{en?'My notebook':'나의 수첩'}</a>
    {onLanguage && <button className="text-button proof-language" type="button" onClick={()=>onLanguage(en?'ko':'en')}>{en?'한국어':'English'}</button>}
    {step==='result' && <CompanionButton scope={'options:'+result.thread} en={en}
      expression={['asking','sorry','empathyA'].includes(expression) ? expression :
        !busy && result.status==='ok' && result.options.length>1 ? 'compare' : busy ? 'profile' : 'check'}
      options={result.options} open={amend} onOpen={copy=>setAmend({day:undefined,copy})} close={()=>setAmend(null)} disabled={!!busy}
      commit={({option},index,change)=>{
        setDetail({group:'options',slot:index,course:option,origin:option.option_id,change})
        // 바뀐 임시안만 교체한다. 이전 결과와의 차이는 더 이상 유효하지 않다.
        setResult(old=>({...old,edited:index,comparison:null,options:old.options.map((c,i)=>i===index?option:c)}))
      }}/>}
    {!comparing && <header className="chat-heading"><h1>{en?'Your Seoul trip':'나를 위한 서울 여행'}</h1>
      <ol className="chat-steps" aria-label={en?'Trip progress':'여행 대화 진행'}>{steps.map(([key, label, english], i) =>
        <li key={key} aria-current={step === key ? 'step' : undefined} className={i < index ? 'is-done' : ''}>
          <span aria-hidden="true">{i < index ? <Icon name="check" size={15}/> : i+1}</span>
          {en?english:label}
        </li>)}</ol></header>}
    {comparing && results}
    <div data-jump={step==='result'?'friend':undefined} className={'paper chat-panel'+(welcome?' chat-welcome':'')}>
      <FriendSetting chat welcome={welcome} listening={listening} expression={step==='result' ? 'listening' : expression}
        reply={step==='dates' && !busy && !error && expression==='listening' && !mood?.state.emotions.length && moodText && mood}/>
      {step === 'result' ? <div className="chat-return">{!comparing && result.welcome && <p className="guide-bubble">{result.welcome}</p>}
        <details ref={historyBox} className="chat-history" open={!result.options.length}><summary>{en?'Review and edit requests':'대화 내용과 조건 수정'}</summary>{messages}
          {editor && <RequestEditor en={en} name={editor} values={edits} setValues={setEdits} disabled={!!busy}
            onApply={applyEditor} onClose={closeEditor}/>}</details></div> : messages}
      <div ref={panel} tabIndex="-1" role="group" className="chat-active" aria-label={steps[index][en?2:1]}>
        {step === 'style' && busy==='recommend' && <TripPresenter purpose="preparing" expression={expression} event={gesture}/>}
        {step !== 'result' && error && <p className="error" role="alert">{error}</p>}
        {busy === 'mood' && <><Hourglass en={en} action={busy}/>
          <button type="button" className="text-button chat-cancel" onClick={cancel}>{en?'Cancel request':'요청 취소'}</button></>}
        {busy === 'recommend' ? <><Hourglass en={en} action={busy}/><button type="button" className="text-button chat-cancel" onClick={cancel}>{en?'Back to input':'입력으로 돌아가기'}</button></> :
          busy!=='mood' && (step === 'mood' || step === 'style') && <ChatInput en={en} step={step} text={step === 'mood' ? moodText : styleText}
            onChange={value => { setError(''); (step === 'mood' ? setMoodText : setStyleText)(value) }}
            disabled={Boolean(busy)} submit={step === 'mood' ? enterMood : recommend} skip={() => (step === 'mood' ? enterMood(true) : recommend(true))} retry={Boolean(error)}/>}
        {step === 'dates' && <form className="chat-dates" noValidate onSubmit={event => { event.preventDefault(); enterDates() }}>
          <div className="chat-date-fields">{[['start', en?'Start date':'시작일'], ['end', en?'End date':'종료일']].map(([key, label]) => <label key={key}>{label}
            <input type="date" value={dates[key]} min={key === 'end' && dates.start ? dates.start : undefined} onChange={event => {
              setError(''); setDates({ ...dates, [key]: event.target.value })
            }}/></label>)}</div>
          {(!dates.start || !dates.end) && <small className="subtle">{en?'For a day trip, use the same date twice.':'당일 여행은 두 날짜를 같게 골라 주세요.'}</small>}
          {dates.start && dates.end && dates.start <= dates.end && <output className="chat-period">{dateLabel(dates.start, dates.end, en)}</output>}
          <div className="chat-compose-actions"><button type="button" className="text-button" onClick={() => enterDates(true)}>{en?'Undecided':'아직 미정'}</button>
            <button className="btn primary">{en?'Confirm dates':'날짜 확인'}<Icon name="arrow" size={16}/></button></div>
        </form>}
      </div>
    </div>
    {!comparing && results}
    {step === 'result' && result && <section data-jump="refine" className="paper chat-panel chat-refine" aria-label={en?'Continue your trip':'여행 추천 이어가기'}>
      <FriendSetting chat expression={expression}
        reply={!busy && !error && !refineError && expression==='listening' && conversation.at(-1)?.retained && conversation.at(-1)}/>
      <div className="chat-messages">
        {conversation.length > 1 && <details><summary>{en?'Earlier messages':'이전 대화 보기'}</summary>
          {conversation.slice(0, -1).map((item, i) => <div key={i}><p>{item.user}</p><p>{item.reply}</p></div>)}</details>}
        {conversation.length > 0 && <><div className="chat-reply"><p>{conversation.at(-1).user}</p></div>
          <p className="guide-bubble" role="status">{conversation.at(-1).reply}</p></>}
        {conversation.at(-1)?.retained && result.options.length>0 && <button type="button" className="text-button"
          onClick={()=>{ resultHeading.current?.focus({preventScroll:true}); resultHeading.current?.closest('.chat-results')?.scrollIntoView({block:'start'}) }}>
          {en?'View matching routes':'찾아 둔 코스 보기'} ↑</button>}
        {result.status === 'outside' && !conversation.at(-1)?.retained && <p>{en?'If you’d like to switch to Seoul, please say “yes”.':'서울로 바꾸셔도 괜찮으면 ‘네’라고 말씀해 주세요.'}</p>}
        {result.stay_question && !busy && <div className="stay-confirm">
          <p>{en?'Would you like to stay at the same hotel on the second night?':result.stay_question}</p>
          {draft.trim() && <small>{en?'Your draft will be kept if you choose an answer.':'아래에서 선택해도 작성 중인 글은 유지돼요.'}</small>}
          <div className="trip-controls">{['같은 곳','다른 곳','일단 장소부터'].map((answer,i)=>
            <button type="button" className="btn secondary" key={answer}
              onClick={()=>recommend(false,true,answer)}>{en?['Same hotel','Another hotel','Places first'][i]:answer}</button>)}</div>
        </div>}
        {!busy && !draft.trim() && !result.options.length && ['unavailable','empty','pending_stay'].includes(result.status) &&
          <button type="button" className="btn secondary" onClick={()=>recommend(false,true,'추천해 줘')}>
            {en?'Retry with my preferences':'기존 조건으로 다시 조회'}</button>}
        {!result.stay_question && !conversation.length && result.options.length>0 && !result.trip_needs && result.status !== 'outside' && <p className="guide-bubble">{en?'What would you like to change?':'바꾸고 싶은 부분만 말씀해 주세요.'}</p>}
        {busy==='refine' && <div className="chat-reply"><p>{quickReply || draft.trim()}</p></div>}
        {busy==='refine' && <TripPresenter purpose="preparing" expression={expression} event={gesture}/>}
        {refineError && <p role="alert" className="error">{refineError===result.message ?
          (en?'The same issue came up. You can retry without retyping your request.':'같은 문제가 이어지고 있어요. 입력한 내용은 그대로 다시 보낼 수 있어요.') : refineError}</p>}
        {busy === 'refine' ? <div><Hourglass en={en} action={busy}/><button className="text-button chat-cancel" type="button" onClick={cancel}>{en?'Cancel request':'요청 취소'}</button></div> :
          <ChatInput en={en} step="result" pending={!result.options.length || Boolean(result.stay_question)} text={draft} onChange={value => { setDraft(value); setRefineError('') }}
            disabled={Boolean(busy)} submit={() => recommend(false, true)} retry={Boolean(refineError)}/>}
      </div>
    </section>}
  </main>
}
