// 역할: 기분·날짜·여행 희망을 한 대화에서 받고, 검증된 코스를 선택해 기존 계획 안내로 이동한다.
// [수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 단계 분기, 09/01 github_mcp_client.py 84~98행의 결과 검사·순회.
// [PnJ 적용] 사용자 답을 기다리는 단계는 React 상태, 실제 해석과 조회는 인증된 API가 담당한다.
import { useEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

const prompts = {
  mood: '오늘은 어떤 기분이에요? 편하게 이야기해 주세요.',
  dates: '여행은 언제부터 언제까지 가능하세요?',
  style: '어떤 여행을 하고 싶으세요? 하고 싶은 일이나 피하고 싶은 것을 말씀해 주세요.',
}
const steps = [['mood', '기분'], ['dates', '날짜'], ['style', '스타일'], ['result', '추천']]

function dateLabel(start, end) {
  if (!start || !end) return '아직 미정'
  if (start === end) return start + ' · 당일 여행'
  // 달력의 날짜만 비교한다. 서머타임과 브라우저의 로컬 시각이 일수에 영향을 주지 않는다.
  const total = (Date.parse(end + 'T00:00:00Z') - Date.parse(start + 'T00:00:00Z')) / 86400000 + 1
  return start + ' ~ ' + end + ' · ' + total + '일'
}

function Reply({ children, editing, onEdit, disabled }) {
  return <div className="chat-reply"><p>{children}</p>
    <button type="button" className="chat-edit" aria-label={editing + ' 수정'} disabled={disabled} onClick={onEdit}>수정</button>
  </div>
}

function Messages({ step, changeStep, disabled, moodText, mood, dates, styleText, turns, removeTurn }) {
  const index = steps.findIndex(([key]) => key === step)
  return <div className="chat-messages">
    <p className="guide-bubble">{prompts.mood}</p>
    {index > 0 && <><Reply editing="기분" disabled={disabled} onEdit={() => changeStep('mood')}>{moodText || '기분 생략'}</Reply>
      <p className="guide-bubble">{mood.empathy}<br/>{prompts.dates}</p></>}
    {index > 1 && <><Reply editing="날짜" disabled={disabled} onEdit={() => changeStep('dates')}>{dateLabel(dates.start, dates.end)}</Reply>
      <p className="guide-bubble">{prompts.style}</p></>}
    {index > 2 && <Reply editing="여행 스타일" disabled={disabled} onEdit={() => changeStep('style')}>{styleText || '스타일 생략'}</Reply>}
    {index >= 2 && turns.length > 0 && <div className="chat-turns">
      <b>{index === 2 ? '함께 반영할 추가 요청' : '추가로 말씀하신 내용'}</b>
      <ol>{turns.map((text, i) => <li key={i}>{text}
        {index === 2 && <button type="button" className="chat-edit" disabled={disabled}
          aria-label={`${i + 1}번째 추가 요청 빼기`} onClick={() => removeTurn(i)}>빼기</button>}</li>)}</ol>
    </div>}
  </div>
}

function ChatInput({ step, text, onChange, disabled, submit, skip, retry }) {
  const feeling = step === 'mood'
  const refine = step === 'result'
  const composing = useRef(false)
  // [추가 개념] 한글 조합 중 Enter는 글자를 완성한다. 조합이 끝난 Enter만 전송하고 Shift+Enter는 줄바꿈한다.
  function enter(event) {
    if (event.key !== 'Enter' || event.shiftKey || composing.current || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return
    event.preventDefault()
    if (!event.repeat && !disabled) event.currentTarget.form.requestSubmit()
  }
  return <form className="chat-compose" onSubmit={event => { event.preventDefault(); submit() }}>
    <label className="sr-only" htmlFor="chat-draft">{refine ? '추가 여행 요청' : feeling ? '현재 기분' : '원하는 여행 스타일'}</label>
    <textarea id="chat-draft" rows="3" maxLength={1000} autoComplete="off" value={text} onChange={event => onChange(event.target.value)}
      onCompositionStart={() => { composing.current = true }} onCompositionEnd={() => { composing.current = false }}
      onKeyDown={enter} disabled={disabled} placeholder={refine ? '예를 들어, 전시는 그대로 두고 카페만 추가해 주세요.' :
        feeling ? '지금의 마음을 적어 주세요.' : '하고 싶은 활동이나 가고 싶은 동네, 피하고 싶은 게 있다면 알려 주세요.'}/>
    <div className="chat-compose-actions">
      {refine ? <small>저장한 여행은 그대로예요.</small> :
        <button type="button" className="text-button" disabled={disabled} onClick={skip}>{feeling ? '기분 생략' : '스타일 생략'}</button>}
      <button className="btn primary" disabled={disabled || (refine && !text.trim())}>
        {retry ? '다시 시도' : refine ? '다시 추천받기' : '전송'}<Icon name="arrow" size={17}/></button>
    </div>
  </form>
}

function Hourglass() {
  return <div className="chat-wait" role="status" aria-live="polite">
    <svg className="chat-hourglass" aria-hidden="true" viewBox="0 0 28 28" width="30" height="30" fill="none">
      <path d="M5 3h18M5 25h18M7 4c0 5 2 7 7 10-5 3-7 5-7 10m14-20c0 5-2 7-7 10 5 3 7 5 7 10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
      <path d="M9 7h10l-5 5zm5 10 5 5H9z" fill="currentColor"/>
    </svg><p>잘 어울리는 여행을 찾고 있어요…</p>
  </div>
}

function CoursePhoto({ days }) {
  const [failed, setFailed] = useState(false)
  const stops = days.flatMap(day => day.stops)
  const place = [...stops.filter(stop => stop.role === 'anchor'), ...stops]
    .map(stop => stop.place).find(place => place.image_url && place.image_license)
  if (!place || failed) return <div className="chat-no-photo"><Icon name="map" size={30}/><span>{failed ? '사진을 불러오지 못했어요' : '공개 대표사진 미확인'}</span></div>
  return <figure className="chat-photo"><img src={place.image_url} alt={place.name_ko + ' 대표사진'} loading="lazy"
    referrerPolicy="no-referrer" onError={() => setFailed(true)}/>
    <figcaption>{[place.image_credit || place.name_ko, place.image_license].join(' · ')}</figcaption></figure>
}

function CourseCard({ course, rank, section, busy, choose }) {
  const { profile_reason: profile, mood_reason: mood, score } = course.personalization || {}
  const reasons = [...new Set(course.reasons)].filter(line => line !== profile && line !== mood && line !== course.match_reason)
  const checks = [...new Set([...reasons.slice(1), ...(course.checks || [])])]
  const firstVisit = course.days.flatMap(day => day.stops).find(stop => stop.role === 'anchor')
  const label = rank ? 'TOP ' + rank : section + ' · ' + (firstVisit?.place.name_ko || course.concept)
  // [PnJ 적용] 서버가 비교한 0~1 수치는 표시할 때만 반올림한다. 미산출과 실제 0점을 구분한다.
  const fit = Number.isFinite(score) ? (score * 100).toFixed(2) + '%' : '미산출'
  const factors = <dl className="chat-factors">{mood && <><dt>현재 마음</dt><dd>{mood}</dd></>}
    {profile && <><dt>평소 성향</dt><dd>{profile}</dd></>}</dl>
  return <article className="paper chat-course" data-option={course.option_id}>
    <div className="chat-card-image"><CoursePhoto days={course.days}/>{rank && <strong className="chat-rank">TOP {rank}</strong>}</div>
    <div className="chat-card-body">
      <p className="chat-fit">추천 적합도 <strong>{fit}</strong></p>
      <h3>{course.concept}</h3>
      <ol className="chat-route">{course.days.map(day => <li key={day.day_index}>
        {course.days.length > 1 && <small>{day.day_index}일차 · {day.date}</small>}
        {day.free_day ? '자유 일정' : day.stops.map(stop => stop.place.name_ko).join(' → ')}
        {day.lodging_request && <small>근처 {day.lodging_request.kind} 숙박 희망 · 객실·요금·이동 미확인</small>}</li>)}</ol>
      {course.match_reason && <p className="chat-match">{course.match_kind === 'nearby' && <strong>가까운 대안 · </strong>}{course.match_reason}</p>}
      {reasons.length > 0 && <p className="chat-card-reason">{reasons[0]}</p>}
      {rank && factors}
      {(checks.length > 0 || !rank) && <details className="chat-card-notes"><summary>추천 근거와 확인사항</summary>
        {!rank && factors}
        {checks.length > 0 && <ul>{checks.map(line => <li key={line}>{line}</li>)}</ul>}</details>}
      <button type="button" className="btn primary" disabled={Boolean(busy)} aria-label={label + ' 코스 선택'}
        onClick={() => choose(course.option_id)}>{busy === course.option_id ? '저장 중…' : '이 코스 선택'}<Icon name="arrow" size={16}/></button>
    </div>
  </article>
}

function TravelResults({ result, busy, choose, changeStep, error, headingRef }) {
  const notes = [...new Set(result.travel_notes || [])].filter(note => note && !result.message.includes(note))
  const missing = 3 - result.options.length
  return <section className="chat-results" aria-label="개인맞춤 여행 추천">
    <div className="chat-result-heading"><div><h2 ref={headingRef} tabIndex="-1">{result.options.length ? '나의 추천 코스' : '여행 조건 확인'}</h2>
      <p className="subtle" role="status">{result.message}</p></div>
      <button type="button" className="text-button" disabled={Boolean(busy)} onClick={() => changeStep(result.status === 'unsupported' ? 'dates' : 'style')}>
        {result.status === 'unsupported' ? '날짜 다시 선택' : '여행 스타일 수정'}</button></div>
    {notes.length > 0 && <ul className="chat-notes">{notes.map(note => <li key={note}>{note}</li>)}</ul>}
      {result.forecasts?.length > 0 && <details className="chat-card-notes"><summary>여행 날짜별 기상청 예보</summary>
        <ul>{result.forecasts.map(item => <li key={item.date}>{item.date} · {item.district} · {item.message}
          {item.status === 'ok' && <> · {item.issued_at.slice(0, 16).replace('T', ' ')} 발표 (한국시간)</>}</li>)}</ul>
        <a href="https://www.weather.go.kr/w/weather/forecast/short-term.do" target="_blank" rel="noreferrer">기상청 단기예보 확인</a>
      </details>}
    {error && <p className="error" role="alert">{error}</p>}
    {result.options.length > 0 && <p className="chat-fit-note">추천 적합도는 현재 요청과 평소 성향을 바탕으로 각 코스에 계산한 알고리즘 점수예요. 만족 확률과는 달라요.</p>}
    <div className="chat-course-grid" aria-label="메인 추천">{result.options.map((course, index) =>
      <CourseCard key={course.option_id} course={course} rank={course.rank ?? index + 1} busy={busy} choose={choose}/>)}
      {missing > 0 && ['ok', 'empty'].includes(result.status) && <aside className="chat-shortage">
        <h3>다른 코스도 찾아볼까요?</h3>
        <p>지금 조건으로 더 제안할 코스가 부족해요. 원하는 지역이나 날짜를 바꿔 다시 찾아볼 수 있어요.</p>
        <button className="text-button" type="button" disabled={Boolean(busy)} onClick={() => changeStep('dates')}>날짜 조정</button>
        <button className="text-button" type="button" disabled={Boolean(busy)} onClick={() => changeStep('style')}>희망 활동·지역 조정</button>
      </aside>}
    </div>
    {[['related', '또 다른 선택'], ['discovery', '뜻밖의 발견']].map(([key, title]) => result[key]?.length > 0 &&
      <section key={key} className="chat-more" aria-label={title}><h2>{title}</h2><div className="chat-course-grid">
        {result[key].map(course => <CourseCard key={course.option_id} course={course} section={title} busy={busy} choose={choose}/>)}
      </div></section>)}
  </section>
}

export default function TravelChat() {
  const [step, setStep] = useState('mood')
  const [moodText, setMoodText] = useState('')
  const [styleText, setStyleText] = useState('')
  const [mood, setMood] = useState(null)
  const [dates, setDates] = useState({ start: '', end: '' })
  const [result, setResult] = useState(null)
  // 기존 스타일과 후속 발화를 섞어 한 문장으로 만들면 '아까'와 '지금'의 순서가 사라진다.
  // 탭의 메모리에서만 완성된 요청과 작성 중인 입력을 분리하고 실패한 턴은 기록하지 않는다.
  const [turns, setTurns] = useState([])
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
    if (step === 'result') {
      resultHeading.current?.focus()
      resultHeading.current?.scrollIntoView({ block: 'start' })
    }
    else panel.current?.focus({ preventScroll: true })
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
      const [response] = await Promise.all([api(path, 'POST', payload, controller.signal),
        ['recommend', 'refine'].includes(name) ? new Promise(resolve => window.setTimeout(resolve, 1000)) : null])
      if (request.current === controller) {
        if (controller.signal.aborted) throw controller.signal.reason
        accept(response)
      }
    } catch (problem) {
      if (request.current === controller) fail(controller.signal.aborted ? '응답이 오래 걸리고 있어요. 입력하신 내용으로 다시 시도해 주세요.' : problem.message)
    } finally {
      window.clearTimeout(timeout)
      if (request.current === controller) { request.current = null; setBusy('') }
    }
  }
  function enterMood(skip = false) {
    const text = skip ? '' : moodText.trim()
    if (skip) setMoodText('')
    return send('mood', '/travel/mood', { text }, response => {
      if (!response?.state || typeof response.empathy !== 'string') throw new Error('마음 해석을 읽지 못했어요. 다시 시도해 주세요.')
      setMoodText(text); setMood(response); changeStep('dates')
    })
  }
  function enterDates(skip = false) {
    if (!skip && (!dates.start || !dates.end || dates.start > dates.end)) {
      setError(!dates.start || !dates.end ? '시작일과 종료일을 모두 선택하거나 ‘아직 미정’을 눌러 주세요.' : '종료일은 시작일과 같거나 늦어야 해요.')
      return
    }
    if (skip) setDates({ start: '', end: '' })
    changeStep('style')
  }
  function recommend(skip = false, refine = false) {
    if (request.current || (refine && !draft.trim())) return
    if (refine && turns.length >= 32) {
      setRefineError('추가 요청을 32개까지 담을 수 있어요. 여행 스타일 수정에서 이전 요청을 정리해 주세요.')
      return
    }
    const text = skip ? '' : styleText.trim()
    const next = refine ? [...turns, draft.trim()] : turns
    if (skip) setStyleText('')
    return send(refine ? 'refine' : 'recommend', '/travel/recommend', { mood: mood.state, text,
      ...(next.length ? { refinements: next } : {}),
      start_date: dates.start || null, end_date: dates.end || null }, response => {
      if (!response || !Array.isArray(response.options)) throw new Error('여행 코스를 읽지 못했어요. 다시 시도해 주세요.')
      // 해석이 보류된 문장을 다음 턴마다 다시 적용하면 같은 오류가 이어진다. 수정 가능한 초안으로 둔다.
      if (response.status === 'unavailable' || (refine && ['clarify', 'unsupported'].includes(response.status))) {
        throw new Error(response.message)
      }
      if (refine) { setTurns(next); setDraft('') }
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
  const messages = <Messages step={busy === 'recommend' ? 'result' : step} changeStep={changeStep} disabled={Boolean(busy)}
    moodText={moodText} mood={mood} dates={dates} styleText={styleText}
    turns={turns} removeTurn={index => setTurns(turns.filter((_, i) => i !== index))}/>
  return <main className="main-pad travel-chat">
    <a className="back-link" href="#home"><Icon name="back" size={16}/>나의 수첩</a>
    <header className="chat-heading"><h1>나를 위한 서울 여행</h1>
      <ol className="chat-steps" aria-label="여행 대화 진행">{steps.map(([key, label], i) =>
        <li key={key} aria-current={step === key ? 'step' : undefined} className={i < index ? 'is-done' : ''}>{label}</li>)}</ol></header>
    <div className="paper chat-panel">
      <div className="chat-avatar"><span className="chat-avatar-mark" aria-hidden="true">미</span><b>미호</b></div>
      {step === 'result' ? <details className="chat-history"><summary>대화 내용과 조건 수정</summary>{messages}</details> : messages}
      <div ref={panel} tabIndex="-1" className="chat-active" aria-label={steps[index][1]}>
        {step !== 'result' && error && <p className="error" role="alert">{error}</p>}
        {busy === 'recommend' ? <><Hourglass/><button type="button" className="text-button chat-cancel" onClick={cancel}>입력으로 돌아가기</button></> :
          (step === 'mood' || step === 'style') && <ChatInput step={step} text={step === 'mood' ? moodText : styleText}
            onChange={value => { setError(''); (step === 'mood' ? setMoodText : setStyleText)(value) }}
            disabled={Boolean(busy)} submit={step === 'mood' ? enterMood : recommend} skip={() => (step === 'mood' ? enterMood(true) : recommend(true))} retry={Boolean(error)}/>}
        {step === 'dates' && <form className="chat-dates" noValidate onSubmit={event => { event.preventDefault(); enterDates() }}>
          <div className="chat-date-fields">{[['start', '시작일'], ['end', '종료일']].map(([key, label]) => <label key={key}>{label}
            <input type="date" value={dates[key]} min={key === 'end' && dates.start ? dates.start : undefined} onChange={event => {
              setError(''); setDates({ ...dates, [key]: event.target.value })
            }}/></label>)}</div>
          {dates.start && dates.end && dates.start <= dates.end && <output className="chat-period">{dateLabel(dates.start, dates.end)}</output>}
          <div className="chat-compose-actions"><button type="button" className="text-button" onClick={() => enterDates(true)}>아직 미정</button>
            <button className="btn primary">날짜 확인<Icon name="arrow" size={16}/></button></div>
        </form>}
      </div>
    </div>
    {step === 'result' && result && <TravelResults result={result} busy={busy} choose={choose} changeStep={changeStep} error={error} headingRef={resultHeading}/>}
    {step === 'result' && result && <section className="paper chat-panel chat-refine" aria-label="여행 추천 이어가기">
      <div className="chat-avatar"><span className="chat-avatar-mark" aria-hidden="true">미</span><b>미호</b></div>
      <div className="chat-messages">
        {turns.length > 0 && <div className="chat-reply"><p>{turns.at(-1)}</p></div>}
        <p className="guide-bubble">{turns.length ? '더 바꾸고 싶은 부분이 있으세요? 이어서 말씀해 주세요.' :
          '마음에 드는 코스가 없으세요? 더 말씀해 주시면 그 내용까지 반영해서 다시 추천해 드릴게요!'}</p>
        {refineError && <p role="alert" className="error">{refineError}</p>}
        {busy === 'refine' ? <div><Hourglass/><button className="text-button chat-cancel" type="button" onClick={cancel}>요청 취소</button></div> :
          <ChatInput step="result" text={draft} onChange={value => { setDraft(value); setRefineError('') }}
            disabled={Boolean(busy)} submit={() => recommend(false, true)} retry={Boolean(refineError)}/>}
      </div>
    </section>}
  </main>
}
