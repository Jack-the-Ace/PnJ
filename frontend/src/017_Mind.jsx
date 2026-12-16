// 역할: 자유 입력과 명시적으로 선택한 이전 해석을 받아, 서버가 정리한 현재 마음과 여행 조건을 표시한다.
// 수업 외 추가: React의 탭 메모리와 상태 없는 HTTP 요청. 원문 입력은 편집 화면 안에서만 관리한다.
import { FriendName } from './212_TravelFriend.jsx'
import { useEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import { RecommendationResults } from './063_Recommendations.jsx'
import { CourseOptions } from './070_Courses.jsx'

const fields = [
  ['emotions', '감정과 상태'], ['desired', '하고 싶은 활동'], ['avoided', '피하고 싶은 것'],
  ['required', '필수 조건'], ['preferences', '이번 여행의 선호'],
]
const contextFields = [['time', '시간'], ['place', '장소'], ['budget', '예산'], ['transport', '이동수단']]
const operationNames = { add: '추가', withdraw: '철회', replace: '대체' }

// 긴 원문을 다시 노출할 필요 없이 사용자가 재사용할 구조화 항목을 검토할 수 있게 한다.
function SlotList({ labels, values }) {
  return <dl className="mind-slots">{labels.map(([key, label]) =>
    <div key={key}><dt>{label}</dt><dd data-slot={key}>{values[key].length
      ? values[key].map(value => <span className="mind-chip" key={value}>{value}</span>)
      : <span className="mind-missing">미정</span>}</dd></div>
  )}</dl>
}

// 검색에서도 사용자가 어떤 해석을 전달할지 직접 펼쳐서 확인할 수 있다.
export function PreviousMind({ state }) {
  return <details><summary>직전 해석 보기</summary>
    <SlotList labels={fields} values={state}/><SlotList labels={contextFields} values={state.context}/></details>
}

function Interpretation({ result, headingRef }) {
  const { status, state, changes, unknowns } = result
  const title = status === 'skipped' ? '입력을 건너뛰었어요' : <FriendName subject/>
  return <section className="paper mind-result" aria-labelledby="mind-result-title">
    <div className="section-context"><Icon name="book" size={17}/> 개발용 해석 결과</div>
    <h2 id="mind-result-title" tabIndex={-1} ref={headingRef}>{title}</h2>
    {status === 'skipped' ? <p className="subtle">이번에는 마음과 여행 조건을 비워 두었어요.</p> : <>
      {status === 'reused' && <p className="subtle">선택한 직전 해석을 그대로 불러왔어요.</p>}
      {status === 'uncertain' && <p className="subtle">뜻을 확정하기 어려운 표현이 있어요. 다른 말로 다시 적을 수 있어요.</p>}
      <div className="mind-columns"><div><h3>마음과 희망</h3><SlotList labels={fields} values={state}/></div>
        <div><h3>여행 상황</h3><SlotList labels={contextFields} values={state.context}/></div></div>
      {changes.length > 0 && <div className="mind-detail"><h3>요청의 변화</h3><ul>{changes.map((change, i) =>
        <li key={i}><b>{operationNames[change.operation]}</b>{[change.from_value, change.to_value].filter(Boolean).join(' → ')}</li>
      )}</ul></div>}
      {unknowns.length > 0 && <p className="mind-detail"><b>아직 확인할 내용</b> {unknowns.join(' · ')}</p>}
      <p className="mind-footnote">단어와 어구를 바탕으로 정리한 결과예요. 감정 강도와 분류 신뢰도는 미측정이에요.</p>
      <div className="mind-actions"><a className="btn primary" href="#tourism-mind">이 조건으로 관광 후보 찾기<Icon name="arrow" size={16}/></a></div>
    </>}
    <a className="btn secondary" href={status === 'skipped' ? '#recommend' : '#recommend-mind'}>이 항목으로 개인화 추천받기<Icon name="arrow" size={16}/></a>
    <a className="btn secondary" href={status === 'skipped' ? '#courses' : '#courses-mind'}>이 마음으로 코스 구성하기<Icon name="map" size={16}/></a>
    <a className="back-link" href="#home"><Icon name="back" size={16}/>홈으로</a>
  </section>
}

export default function Mind({ previous, onRemember }) {
  const [text, setText] = useState('')
  const [reuse, setReuse] = useState(false)
  const [result, setResult] = useState(null)
  const [recommendations, setRecommendations] = useState(null)
  const [courses, setCourses] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const mounted = useRef(false)
  const heading = useRef(null)
  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => { if (result) heading.current?.focus() }, [result])

  // 생략은 항상 빈 요청이다. 재사용 체크가 있어야 직전 상태를 전달한다. 전송 실패 시에는 입력란에서 재시도할 수 있다.
  async function analyze(skip) {
    if (busy) return
    const payload = { text: skip ? '' : text.trim() }
    if (!skip && reuse && previous) payload.previous = previous
    setBusy(true)
    setError('')
    setResult(null)
    setCourses(null)
    setRecommendations(null)
    if (skip) setText('')
    try {
      const next = await api('/mind/analyze', 'POST', payload)
      if (!mounted.current) return
      setText('')
      setResult(next)
      setReuse(false)
      if (next.status !== 'skipped') onRemember(next.state)
    } catch (problem) {
      if (mounted.current) setError(problem.message)
    } finally {
      if (mounted.current) setBusy(false)
    }
  }

  // 입력 원문이 남아 있는 동안 추천 API로 직접 요청하면 추가 활동과 세부 주제도 함께 검사할 수 있다.
  async function recommend(wantCourse) {
    if (busy) return
    setBusy(true)
    setError('')
    setResult(null)
    setRecommendations(null)
    setCourses(null)
    try {
      const found = await api(wantCourse ? '/courses/propose' : '/recommendations', 'POST', {
        text: text.trim(), ...(reuse && previous && { previous }),
      })
      if (!mounted.current) return
      if (wantCourse) setCourses(found)
      else setRecommendations(found)
      if (found.status !== 'unavailable') {
        if (found.mind && (text.trim() || reuse)) onRemember(found.mind)
        setText('')
        setReuse(false)
      }
    } catch (problem) { if (mounted.current) setError(problem.message) }
    finally { if (mounted.current) setBusy(false) }
  }

  function forget() {
    onRemember(null)
    setReuse(false)
    setResult(null)
    setRecommendations(null)
    setCourses(null)
    setError('')
  }

  return <main className="main-pad mind-page">
    <a className="back-link" href="#home"><Icon name="back" size={16}/>나의 여행 수첩</a>
    <h1>오늘의 마음</h1>
    <div className="mind-compose">
      <aside className="mind-guide">
        <span className="icon-tile gold"><Icon name="leaf" size={22}/></span>
        <h2><FriendName/></h2><p>지금 어떤 하루를 보내고 있나요? 기분은 잠시 비워 두고, 하고 싶은 일만 이야기해도 좋아요.</p>
      </aside>
      <form className="paper mind-form" onSubmit={event => { event.preventDefault(); analyze(false) }}>
        <label htmlFor="mind-text">지금의 마음과 여행 희망</label>
        <textarea id="mind-text" autoComplete="off" maxLength={1000} rows={4} value={text} disabled={busy}
          onChange={event => setText(event.target.value)} placeholder="예를 들어, 지쳤지만 춤추고 싶어. 술은 마시고 싶지 않아."
          aria-describedby="mind-privacy"/>
        <div className="mind-help"><p id="mind-privacy">원문은 분석 후 저장하지 않아요. 평소 성향 프로필은 그대로예요.</p>
          <span>{text.length}/1000</span></div>
        {previous && <div className="mind-reuse">
          <label><input type="checkbox" checked={reuse} disabled={busy} onChange={event => setReuse(event.target.checked)}/>직전 해석 함께 쓰기</label>
          <p>새 입력을 비우면 직전 해석을 그대로 쓸 수 있어요. 새로고침하면 이 탭의 해석이 사라져요.</p>
          <div className="mind-memory"><PreviousMind state={previous}/>
            <button type="button" className="text-button" disabled={busy} onClick={forget}>직전 해석 지우기</button></div>
        </div>}
        {error && <p role="alert" className="error">{error}</p>}
        <div className="mind-actions"><button className="btn primary" disabled={busy || (!text.trim() && !reuse)}>
          {busy ? '정리하는 중…' : reuse && !text.trim() ? '직전 해석 사용하기' : '해석하기'}<Icon name="arrow" size={16}/></button>
          <button type="button" className="text-button" disabled={busy} onClick={() => analyze(true)}>입력 없이 건너뛰기</button>
          <button type="button" className="btn secondary" disabled={busy} onClick={() => recommend(false)}>바로 여행 경험 추천받기<Icon name="arrow" size={16}/></button>
          <button type="button" className="btn secondary" disabled={busy} onClick={() => recommend(true)}>바로 여행 코스 찾기<Icon name="map" size={16}/></button>
        </div>
      </form>
    </div>
    {result && <Interpretation result={result} headingRef={heading}/>}
    <RecommendationResults result={recommendations}/>
    {courses && <CourseOptions result={courses}/>}
  </main>
}
