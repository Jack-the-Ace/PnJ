// 역할: 기분·날짜·여행 희망을 한 대화에서 받고, 검증된 코스를 선택해 기존 계획 안내로 이동한다.
// [수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 단계 분기, 09/01 github_mcp_client.py 84~98행의 결과 검사·순회.
// [PnJ 적용] 사용자 답을 기다리는 단계는 React 상태, 실제 해석과 조회는 인증된 API가 담당한다.
import { FriendSetting } from './212_TravelFriend.jsx'
import { useEffect, useRef, useState } from 'react'
import { anchorStop, story, importantChecks, guideText } from './182_trip_story.js'
import { PlaceStatus, PlaceName, PlaceLinks, PlacePhoto, FacilityList, RequestEvidence } from './183_PlaceView.jsx'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

const korean = {
  mood: '오늘은 어떤 기분이에요? 편하게 이야기해 주세요.',
  dates: '여행은 언제부터 언제까지 가능하세요?',
  style: '어떤 여행을 하고 싶으세요? 하고 싶은 일이나 피하고 싶은 것을 말씀해 주세요.',
}
const steps = [['mood', '기분'], ['dates', '날짜'], ['style', '스타일'], ['result', '추천']]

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

function Messages({ en, step, replying, changeStep, disabled, moodText, mood, dates, styleText, turns, removeTurn }) {
  const index = steps.findIndex(([key]) => key === step)
  const prompts = en ? {
    mood:'How are you feeling today? Tell me as much as you like.',
    dates:'When would you like to travel?',
    style:'What would you like to do or avoid on this trip?',
  } : korean
  return <div className="chat-messages">
    <p className="guide-bubble">{prompts.mood}</p>
    {replying && moodText.trim() && <div className="chat-reply"><p>{moodText.trim()}</p></div>}
    {index > 0 && <><Reply en={en} editing={en?'mood':'기분'} disabled={disabled} onEdit={() => changeStep('mood')}>{moodText || (en?'Mood skipped':'기분 생략')}</Reply>
      <p className="guide-bubble">{mood.empathy}<br/>{prompts.dates}</p></>}
    {index > 1 && <><Reply en={en} editing={en?'dates':'날짜'} disabled={disabled} onEdit={() => changeStep('dates')}>{dateLabel(dates.start, dates.end, en)}</Reply>
      <p className="guide-bubble">{prompts.style}</p></>}
    {index > 2 && <Reply en={en} editing={en?'travel style':'여행 스타일'} disabled={disabled} onEdit={() => changeStep('style')}>{styleText || (en?'Style skipped':'스타일 생략')}</Reply>}
    {index >= 2 && turns.length > 0 && <div className="chat-turns">
      <b>{index === 2 ? '함께 반영할 추가 요청' : '추가로 말씀하신 내용'}</b>
      <ol>{turns.map((text, i) => <li key={i}>{text}
        {index === 2 && <button type="button" className="chat-edit" disabled={disabled}
          aria-label={`${i + 1}번째 추가 요청 빼기`} onClick={() => removeTurn(i)}>빼기</button>}</li>)}</ol>
    </div>}
  </div>
}

function ChatInput({ en, step, text, onChange, disabled, submit, skip, retry }) {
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
      onKeyDown={enter} disabled={disabled} placeholder={en ? (refine?'Keep the exhibition and add a café.':feeling?'Tell me what’s on your mind.':'Activities, places or things to avoid') : refine ? '예를 들어, 전시는 그대로 두고 카페만 추가해 주세요.' :
        feeling ? '지금의 마음을 적어 주세요.' : '하고 싶은 활동이나 가고 싶은 동네, 피하고 싶은 게 있다면 알려 주세요.'}/>
    <div className="chat-compose-actions">
      {refine ? <small>{en?'Your saved trips won’t change.':'저장한 여행은 그대로예요.'}</small> :
        <button type="button" className="text-button" disabled={disabled} onClick={skip}>{en?'Skip':feeling ? '기분 생략' : '스타일 생략'}</button>}
      <button className="btn primary" disabled={disabled || !text.trim() || text.length>1000}>
        {en?(retry?'Retry':refine?'Update suggestions':'Send'):retry ? '다시 시도' : refine ? '다시 추천받기' : '전송'}<Icon name="arrow" size={17}/></button>
    </div>
  </form>
}

// 서버의 내부 진행률은 추측하지 않고 실제 발송한 요청만 구별한다.
function Hourglass({ en, action }) {
  const message = action==='mood' ? (en?'Preparing a reply…':'답변을 준비하고 있어요…') :
    action==='refine' ? (en?'Checking your request…':'말씀하신 내용을 확인하고 있어요…') :
      (en?'Looking for trips for you…':'잘 어울리는 여행을 찾고 있어요…')
  return <div className="chat-wait" role="status" aria-live="polite">
    <svg className="chat-hourglass" aria-hidden="true" viewBox="0 0 28 28" width="30" height="30" fill="none">
      <path d="M5 3h18M5 25h18M7 4c0 5 2 7 7 10-5 3-7 5-7 10m14-20c0 5-2 7-7 10 5 3 7 5 7 10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
      <path d="M9 7h10l-5 5zm5 10 5 5H9z" fill="currentColor"/>
    </svg><p>{message}</p>
  </div>
}

// 조건과 점수는 서버의 원본을 유지하고, 첫 화면에는 경험과 방문에 영향을 주는 확인사항을 남긴다.
function CourseCard({ lang, course, rank, section, busy, choose, mood }) {
  const fit = course.personalization || {}
  const {profile_reason: profile, mood_reason: reason, score} = fit
  const lodging = course.kind === 'stay'
  const stops = course.days.flatMap(day => day.stops)
  const main = anchorStop(stops)
  const label = rank ? 'TOP ' + rank : section + ' · ' + (main?.place.name_ko || course.concept)
  const en = lang === 'en'
  const [title, lead] = story(course, mood, lang)
  const total = course.days.length
  const duration = en ? (total === 1 ? (course.days[0].date ? 'Day trip' : 'Dates undecided') : total+' days') :
    total===1 ? (course.days[0].date?'당일':'날짜 미정') : (lodging ? (total-1)+'박 ' : '')+total+'일'
  const checks = [...new Set([...(course.checks||[]), ...course.days.flatMap(d=>d.checks||[]), ...stops.flatMap(s=>s.checks||[])])]
  const keyChecks = importantChecks(course)
  const detail = [...new Set([course.concept,...course.reasons,...checks])].filter(t=>t && ![profile,reason,course.match_reason,...keyChecks].includes(t))
  const value = Number.isFinite(score) ? (score*100).toFixed(2)+'%' : en ? 'Not scored' : '미산출'
  return <article className="paper chat-course" data-option={course.option_id}>
    <header className="postmark">{rank && <strong className="chat-rank">TOP {rank}</strong>}
      <span>{main?.place.district || '서울'} · {duration}</span>
      {!lodging && <span className="chat-fit">{en?'Match':'추천 적합도'} <strong>{value}</strong></span>}</header>
    <div className="chat-card-image"><PlacePhoto place={main?.place} en={en} priority={rank === 1} hasLinks/></div>
    <div className="chat-card-body">
      <h3>{lodging ? <PlaceName place={main.place} en={en}/> : title}</h3>
      {lodging && !en && main.place.name_en && <p className="place-en" lang="en">{main.place.name_en}</p>}
      <p className="chat-card-reason">{guideText(lead)}</p>
      {lodging ? <>
        <PlaceLinks place={main.place} map={main.map_url} en={en}/>
        {!course.request_evidence?.length && <FacilityList fit={fit} hotel={main.place}/>}
        <p className="visit-caution">{en?'Check rates and room availability before you book.':'예약 전 빈방과 요금을 확인해 주세요.'}</p>
      </> : <ol className="chat-route">{course.days.map(day => <li key={day.day_index}>
        {total > 1 && <small>{en?'Day '+day.day_index:day.day_index+'일차'} · {day.date}</small>}
        {day.free_day ? (en?'Free time':'자유 일정') : day.stops.map((s,i)=><span key={s.place.id}>{i>0 && ' → '}<PlaceName place={s.place} en={en}/></span>)}
        {day.lodging_request && <small>{en?'Nearby lodging requested. Rooms, rates and travel are unverified.':<>근처 {day.lodging_request.kind} 숙박 희망 · 객실·요금·이동 미확인</>}</small>}</li>)}</ol>}
      {!lodging && <PlaceLinks place={main.place} map={main.map_url} en={en}/>}
      <RequestEvidence course={course} lang={lang} hasLinks/>
      {!lodging && course.match_reason && <p className="chat-match">{course.match_kind === 'nearby' && <strong>가까운 대안 · </strong>}{course.match_reason}</p>}
      {!lodging && (course.timing_status === 'conditional' || stops.some(s=>!s.place.reservation || /미확인|별도 확인/.test(s.place.reservation))) && <p className="visit-caution">{en?'Check opening hours and booking requirements before your visit.':'운영 시간과 예약 조건을 방문 전에 확인해 주세요.'}</p>}
      {keyChecks.map(t=><p key={t} className="visit-caution">{guideText(t)}</p>)}
      <details className="chat-card-notes"><summary>{lang==='en'?'Why this trip and what to check':'추천 근거와 확인사항'}</summary>
        {lodging && <ol>{course.days.map(day=><li key={day.day_index}>{day.day_index}일차 · {day.stay.items.join(' → ')}</li>)}</ol>}
        {!lodging && <dl className="chat-factors">{reason && <><dt>현재 마음</dt><dd>{reason}</dd></>}
          {profile && <><dt>평소 성향</dt><dd>{profile}</dd></>}</dl>}
        <ul>{detail.map(t=><li key={t}>{guideText(t)}</li>)}</ul>
      </details>
      <button type="button" className="btn primary" disabled={Boolean(busy)} aria-label={label + (lang==='en'?' Choose course':' 코스 선택')}
        onClick={() => choose(course.option_id)}>{busy === course.option_id ? (en?'Saving…':'저장 중…') : lang==='en'?'Choose this course':'이 코스 선택'}<Icon name="arrow" size={16}/></button>
    </div>
  </article>
}

function TravelResults({ lang, result, busy, choose, changeStep, error, headingRef }) {
  const notes = [...new Set(result.travel_notes || [])].filter(note => note && !result.message.includes(note))
  const mood = result.state?.emotions
  const en = lang === 'en'
  const missing = 3 - result.options.length
  return <section className="chat-results" aria-label="개인맞춤 여행 추천">
    <div className="chat-result-heading"><div><h2 ref={headingRef} tabIndex="-1">{result.options.length ? (lang==='en'?'Your trips':'나의 추천 코스') :
        result.dialog?.action === 'feeling' ? (lang==='en'?'What you shared':'들려주신 이야기') :
          (lang==='en'?'Check your requests':'여행 조건 확인')}</h2>
      <p className="subtle" role="status">{result.message}</p></div>
      <button type="button" className="text-button" disabled={Boolean(busy)} onClick={() => changeStep(result.status === 'unsupported' ? 'dates' : 'style')}>
        {result.status === 'unsupported' ? (en?'Change dates':'날짜 다시 선택') : (en?'Edit trip preferences':'여행 스타일 수정')}</button></div>
    {notes.length > 0 && <ul className="chat-notes">{notes.map(note => <li key={note}>{note}</li>)}</ul>}
      {result.forecasts?.length > 0 && <details className="chat-card-notes"><summary>여행 날짜별 기상청 예보</summary>
        <ul>{result.forecasts.map(item => <li key={item.date}>{item.date} · {item.district} · {item.message}
          {item.status === 'ok' && <> · {item.issued_at.slice(0, 16).replace('T', ' ')} 발표 (한국시간)</>}</li>)}</ul>
        <a href="https://www.weather.go.kr/w/weather/forecast/short-term.do" target="_blank" rel="noreferrer">기상청 단기예보 확인</a>
      </details>}
    {error && <p className="error" role="alert">{error}</p>}
    {result.options.length > 0 && result.options[0].kind !== 'stay' && <details className="fit-guide"><summary>{en?'How is the match calculated?':'추천 적합도는 어떻게 읽나요?'}</summary>
      <p className="chat-fit-note">{en?'The score measures how closely each route fits your requests and travel preferences. It cannot predict your satisfaction.':'추천 적합도는 현재 요청과 평소 성향을 바탕으로 각 코스에 계산한 알고리즘 점수예요. 만족 확률과는 달라요.'}</p></details>}
    <div className="chat-course-grid" aria-label="메인 추천">{result.options.map((course, index) =>
      <CourseCard key={course.option_id} lang={lang} course={course} mood={mood} rank={course.rank ?? index + 1} busy={busy} choose={choose}/>)}
      {missing > 0 && ['ok', 'empty'].includes(result.status) && <aside className="chat-shortage">
        <h3>{en?'Explore more options?':'다른 코스도 찾아볼까요?'}</h3>
        <p>{en?'We have fewer than three matches. You can try a different date or area.':'지금 조건으로 더 제안할 코스가 부족해요. 원하는 지역이나 날짜를 바꿔 다시 찾아볼 수 있어요.'}</p>
        <button className="text-button" type="button" disabled={Boolean(busy)} onClick={() => changeStep('dates')}>{en?'Change dates':'날짜 조정'}</button>
        <button className="text-button" type="button" disabled={Boolean(busy)} onClick={() => changeStep('style')}>{en?'Edit activities or area':'희망 활동·지역 조정'}</button>
      </aside>}
    </div>
    {[['related', en?'Other options':'또 다른 선택'], ['discovery', en?'Unexpected finds':'뜻밖의 발견']].map(([key, title]) => result[key]?.length > 0 &&
      <section key={key} className="chat-more" aria-label={title}><h2>{title}</h2><div className="chat-course-grid">
        {result[key].map(course => <CourseCard key={course.option_id} lang={lang} course={course} section={title} mood={mood} busy={busy} choose={choose}/>)}
      </div></section>)}
  </section>
}

export default function TravelChat({ lang='ko', onLanguage }) {
  const en = lang === 'en'
  const [step, setStep] = useState('mood')
  // [추가 개념] 현재 #travel 방문에만 인사 크기 표시를 둔다. 새로고침·뒤로 가기 때
  // 인물 사진을 다시 크게 띄우지 않는다. 대화 원문이나 회원 식별자는 기록하지 않는다.
  const [started, setStarted] = useState(()=>window.history.state?.pnjCompact===true)
  const [moodText, setMoodText] = useState('')
  const [styleText, setStyleText] = useState('')
  const [mood, setMood] = useState(null)
  const [dates, setDates] = useState({ start: '', end: '' })
  const [result, setResult] = useState(null)
  // 기존 스타일과 후속 발화를 섞어 한 문장으로 만들면 '아까'와 '지금'의 순서가 사라진다.
  // 탭의 메모리에서만 완성된 요청과 작성 중인 입력을 분리하고 실패한 턴은 기록하지 않는다.
  const [turns, setTurns] = useState([])
  // 화면에만 남길 대화와 서버가 계산에 재사용할 조건을 분리한다. 다시 입력한 조건은 매번 서버에서 판정한다.
  const [conversation, setConversation] = useState([])
  const [draft, setDraft] = useState('')
  const [refineError, setRefineError] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const request = useRef(null)
  const panel = useRef(null)
  const resultHeading = useRef(null)
  // 이 대화의 입력은 화면을 떠날 때 함께 해제한다. 회원 DB·브라우저 저장소·URL에는 기록하지 않는다.
  useEffect(() => () => { request.current?.abort(); request.current = null }, [])
  useEffect(() => {
    // 응답 중 선택창을 열었다면 배경으로 포커스와 스크롤을 가져가지 않는다.
    if (document.querySelector('.friend-dialog[open]')) return
    if (step === 'result') {
      resultHeading.current?.focus()
      resultHeading.current?.scrollIntoView({ block: 'start' })
    }
    else if (step!=='mood' || window.history.state?.pnjCompact) panel.current?.focus({ preventScroll: true })
  }, [step, result])

  function changeStep(nextStep) {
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
    setBusy(name)
    setError('')
    setRefineError('')
    const fail = name === 'refine' ? setRefineError : setError
    const timeout = window.setTimeout(() => controller.abort(), 120000)
    try {
      const response = await api(path, 'POST', payload, controller.signal)
      if (request.current === controller) {
        if (controller.signal.aborted) throw controller.signal.reason
        accept(response)
      }
    } catch (problem) {
      if (request.current === controller) fail(controller.signal.aborted ? (en?'This is taking longer than expected. Please retry with the same input.':'응답이 오래 걸리고 있어요. 입력하신 내용으로 다시 시도해 주세요.') : problem.message)
    } finally {
      window.clearTimeout(timeout)
      if (request.current === controller) { request.current = null; setBusy('') }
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
    return send('mood', '/travel/mood', { text }, response => {
      if (!response?.state || typeof response.empathy !== 'string') throw new Error('마음 해석을 읽지 못했어요. 다시 시도해 주세요.')
      // 요청 중에는 즉시 작은 표식을 보여 주되 첫 요청이 거절되면 환영으로 돌아간다.
      // 한 번이라도 정상 접수된 대화는 수정·오류·재시도 때도 처음으로 되돌리지 않는다.
      if (text) markStarted()
      setMoodText(text); setMood(response); changeStep('dates')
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
  function recommend(skip = false, refine = false) {
    if (request.current || (refine && !draft.trim())) return
    const text = skip ? '' : styleText.trim()
    const next = refine ? [...turns, draft.trim()] : turns
    if (skip) setStyleText('')
    return send(refine ? 'refine' : 'recommend', '/travel/recommend', { mood: mood.state, text,
      ...(next.length ? { refinements: next.slice(0, 32) } : {}),
      ...(next.length > 32 ? { question: next.at(-1) } : {}),
      ...(refine ? { seoul_offer: result.status === 'outside' && !conversation.at(-1)?.retained,
        omit: result.options.flatMap(c => c.days.flatMap(d => d.stops.filter(s => s.role === 'anchor').map(s => s.place.id))) } : {}),
      start_date: dates.start || null, end_date: dates.end || null }, response => {
      if (!response || !Array.isArray(response.options)) throw new Error('여행 코스를 읽지 못했어요. 다시 시도해 주세요.')
      // 해석이 보류된 문장을 다음 턴마다 다시 적용하면 같은 오류가 이어진다. 수정 가능한 초안으로 둔다.
      if (response.status === 'unavailable' || (refine && ['clarify', 'unsupported'].includes(response.status))) {
        throw new Error(response.message)
      }
      markStarted()
      // 스타일 단계의 감정 정정도 이후 요청에만 반영한다. 앞서 표시한 공감 말풍선은 유지한다.
      if (response.mood_update) {
        const { emotions, talk_cues } = response.mood_update
        setMood(old=>({...old, state:{...old.state,emotions,talk_cues}}))
      }
      if (refine) {
        const { action, message } = response.dialog || {}
        setConversation(previous => [...previous, { user: draft.trim(), retained: response.keep_result,
          reply: response.keep_result && !result.options.length && result.status !== 'outside' && ['keep', 'go', 'yes', 'explain'].includes(action)
            ? (en?'Your requests are unchanged. Please see the current guidance. ':'입력하신 조건은 그대로예요. 현재 안내를 확인해 주세요. ') + result.message : message || response.message }])
        if (!response.keep_draft) setDraft('')
        if (response.keep_result) return
        if (action === 'undo') setTurns(turns.slice(0, -1))
        else if (action === 'switch') setTurns([...turns, response.dialog.consent_only ? '서울에서 비슷하게' : draft.trim()])
        else if (action !== 'more') setTurns(next)
      } else setConversation([])
      setStyleText(text)
      setDates({ start: response.start_date || '', end: response.end_date || '' })
      setResult(response); setStep('result')
    })
  }
  function choose(id) {
    return send(id, '/plans', { option_id: id, style: 'P&J' }, plan => { window.location.hash = 'plan/' + plan.id })
  }
  function cancel() { request.current?.abort(); request.current = null; setBusy(''); setError('') }
  const index = steps.findIndex(([key]) => key === step)
  // 08/02 조건 분기처럼 실제 대화 단계와 요청 종류에서 표시 상태만 고른다.
  // 대화 입력·추천 조건에는 표시 상태나 선택한 친구를 전달하지 않는다.
  const welcome = !started && step==='mood' && !mood && busy!=='mood'
  const listening = started || (busy==='mood' && Boolean(moodText.trim())) || busy==='recommend'
  const activity = busy ? (busy==='mood' ? 'reply' : ['recommend','refine'].includes(busy) ? busy : 'save') :
    (refineError || error) ? 'error' : welcome ? 'welcome' : step==='result' ?
      (conversation.at(-1)?.retained ? 'keep' : result.status) : step
  const messages = <Messages en={en} replying={busy==='mood'} step={busy === 'recommend' ? 'result' : step} changeStep={changeStep} disabled={Boolean(busy)}
    moodText={moodText} mood={mood} dates={dates} styleText={styleText}
    turns={turns} removeTurn={index => setTurns(turns.filter((_, i) => i !== index))}/>
  return <main className="main-pad travel-chat" data-stage={step} data-activity={activity}>
    <a className="back-link" href="#home"><Icon name="back" size={16}/>{en?'My notebook':'나의 수첩'}</a>
    {onLanguage && <button className="text-button proof-language" type="button" onClick={()=>onLanguage(en?'ko':'en')}>{en?'한국어':'English'}</button>}
    <header className="chat-heading"><h1>{en?'Your Seoul trip':'나를 위한 서울 여행'}</h1>
      <ol className="chat-steps" aria-label={en?'Trip progress':'여행 대화 진행'}>{steps.map(([key, label], i) =>
        <li key={key} aria-current={step === key ? 'step' : undefined} className={i < index ? 'is-done' : ''}>{en?['Mood','Dates','Style','Trips'][i]:label}</li>)}</ol></header>
    <div className={'paper chat-panel'+(welcome?' chat-welcome':'')}>
      <FriendSetting chat welcome={welcome} listening={listening}/>
      {step === 'result' ? <div className="chat-return">{result.welcome && <p className="guide-bubble">{result.welcome}</p>}
        <details className="chat-history"><summary>{en?'Review and edit requests':'대화 내용과 조건 수정'}</summary>{messages}</details></div> : messages}
      <div ref={panel} tabIndex="-1" className="chat-active" aria-label={steps[index][1]}>
        {step === 'style' && (busy==='recommend' || error) && <PlaceStatus/>}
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
          {dates.start && dates.end && dates.start <= dates.end && <output className="chat-period">{dateLabel(dates.start, dates.end, en)}</output>}
          <div className="chat-compose-actions"><button type="button" className="text-button" onClick={() => enterDates(true)}>{en?'Undecided':'아직 미정'}</button>
            <button className="btn primary">{en?'Confirm dates':'날짜 확인'}<Icon name="arrow" size={16}/></button></div>
        </form>}
      </div>
    </div>
    {step === 'result' && result && <TravelResults lang={lang} result={result} busy={busy} choose={choose} changeStep={changeStep} error={error} headingRef={resultHeading}/>}
    {step === 'result' && result && <section className="paper chat-panel chat-refine" aria-label={en?'Continue your trip':'여행 추천 이어가기'}>
      <FriendSetting chat/>
      <div className="chat-messages">
        {conversation.length > 1 && <details><summary>{en?'Earlier messages':'이전 대화 보기'}</summary>
          {conversation.slice(0, -1).map((item, i) => <div key={i}><p>{item.user}</p><p>{item.reply}</p></div>)}</details>}
        {conversation.length > 0 && <><div className="chat-reply"><p>{conversation.at(-1).user}</p></div>
          {conversation.at(-1).reply !== result.message && <p className="guide-bubble" role="status">{conversation.at(-1).reply}</p>}</>}
        {result.status === 'outside' && !conversation.at(-1)?.retained && <p>{en?'If you’d like to switch to Seoul, please say “yes”.':'서울로 바꾸셔도 괜찮으면 ‘네’라고 말씀해 주세요.'}</p>}
        {!conversation.length && result.status !== 'outside' && <p className="guide-bubble">{en?'What would you like to change?':turns.length ? '더 바꾸고 싶은 부분이 있으세요? 이어서 말씀해 주세요.' :
          '조금 더 끌리는 여행이 있으세요? 바꾸고 싶은 부분만 편하게 말씀해 주세요.'}</p>}
        {busy==='refine' && <div className="chat-reply"><p>{draft.trim()}</p></div>}
        {(busy==='refine' || refineError) && <PlaceStatus/>}
        {refineError && <p role="alert" className="error">{refineError}</p>}
        {busy === 'refine' ? <div><Hourglass en={en} action={busy}/><button className="text-button chat-cancel" type="button" onClick={cancel}>{en?'Cancel request':'요청 취소'}</button></div> :
          <ChatInput en={en} step="result" text={draft} onChange={value => { setDraft(value); setRefineError('') }}
            disabled={Boolean(busy)} submit={() => recommend(false, true)} retry={Boolean(refineError)}/>}
      </div>
    </section>}
  </main>
}
