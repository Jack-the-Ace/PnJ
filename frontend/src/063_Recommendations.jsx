// 역할: 오늘의 요청 → 인증된 추천 API → 근거와 확인사항이 있는 한 장소 경험 카드.
// [수업 기반] 09/01 github_mcp_client.py 81~98행의 오류 확인과 결과 순회를 따른다.
// [PnJ 적용] 알고리즘은 서버에 두고, 화면은 정해진 방문 순서와 실제 출처를 표시한다.
import { useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

const components = { activity: '현재 활동', mood: '현재 상태', profile: '평소 성향', semantic: '의미 유사도' }
const percent = number => (number * 100).toFixed(1)
const formatTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'medium' })

function ScoreDetails({ trace }) {
  return <details className="rec-trace"><summary>계산 근거 보기</summary>
    <table><caption>사용 가능한 항목의 가중치를 다시 합산한 결과</caption>
      <thead><tr><th>항목</th><th>반영 비율</th><th>기여점 / 100</th></tr></thead>
      <tbody>{Object.entries(trace.components).map(([key, item]) => <tr key={key}>
        <th scope="row">{components[key]}</th><td>{percent(item.effective_weight)}%</td>
        <td>{item.value == null ? '미반영' : percent(item.contribution)}</td></tr>)}</tbody></table>
  </details>
}

export function RecommendationResults({ result }) {
  if (!result) return null
  return <section className="rec-results" aria-label="개인화 추천 결과">
    <div role="status"><h2>{result.status === 'ok' ? `추천 경험 ${result.recommendations.length}개`
      : result.status === 'unavailable' ? '관광 자료를 불러오지 못했어요' : '조건에 맞는 경험을 찾지 못했어요'}</h2>
      <p className="subtle">{result.message}</p></div>
    {result.recommendations.map(rec => {
      const place = rec.place
      return <article className="paper rec-card" key={place.id} data-recommendation-id={place.id}>
        {place.image_url && place.image_license && <figure className="rec-photo">
          <img src={place.image_url} alt={place.name_ko + ' 대표 사진'} loading="lazy" referrerPolicy="no-referrer"/>
          <figcaption>{[place.image_credit, place.image_license].filter(Boolean).join(' · ')}</figcaption></figure>}
        <div className="rec-content"><div className="rec-kicker"><span>{rec.rank}순위</span>
          <span>{[place.district, place.kind === 'event' ? '행사' : '한 장소 경험'].filter(Boolean).join(' · ')}</span></div>
          <h3>{rec.concept}</h3><p className="rec-stop"><Icon name="pin" size={16}/><span>방문 1</span><b>{place.name_ko}</b></p>
          <ul className="rec-reasons">{[...rec.reasons, ...rec.profile_reasons].map((reason, i) => <li key={i}>{reason}</li>)}</ul>
          {place.activity_basis && <details className="tourism-description"><summary>활동을 확인한 근거</summary><p>{place.activity_basis}</p></details>}
          <dl className="tourism-facts">
            {place.kind === 'event' && <div><dt>행사 기간</dt><dd>{[place.event_start, place.event_end].filter(Boolean).join(' ~ ') || '확인 필요'}</dd></div>}
            <div><dt>이용요금</dt><dd>{place.cost_verified ? place.cost : '확인 필요'}</dd></div>
            <div><dt>운영시간</dt><dd>{place.hours || '확인 필요'}</dd></div>
            {place.reservation && <div><dt>예약·입장</dt><dd>{place.reservation}</dd></div>}
          </dl>
          {(rec.conditional || rec.checks.length > 0) && <div className="rec-checks"><b>{rec.conditional ? '조건 확인 후 방문' : '방문 전 확인'}</b>
            <ul>{rec.checks.map(check => <li key={check}>{check}</li>)}</ul></div>}
          <div className="tourism-source"><span><a href={place.source_url} target="_blank" rel="noopener noreferrer">{place.source} · 자료 출처 ↗</a>
            {place.operator_url && place.operator_url !== place.source_url && <> · <a href={place.operator_url} target="_blank" rel="noopener noreferrer">운영기관 ↗</a></>}</span>
            <time dateTime={place.retrieved_at}>{formatTime.format(new Date(place.retrieved_at))} 조회</time></div>
          {import.meta.env.DEV && <ScoreDetails trace={rec.trace}/>}
        </div></article>
    })}
  </section>
}

export default function Recommendations({ previous, previousSummary }) {
  const [text, setText] = useState('')
  const [date, setDate] = useState('')
  const [reuse, setReuse] = useState(Boolean(previous))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const found = await api('/recommendations', 'POST', {
        text: text.trim(), ...(date && { date }), ...(reuse && previous && { previous }),
      })
      setResult(found)
      if (found.status !== 'unavailable') setText('')
    } catch (problem) { setError(problem.message) }
    finally { setBusy(false) }
  }
  return <main className="main-pad rec-page">
    <a className="back-link" href="#home"><Icon name="back" size={16}/>나의 여행 수첩</a>
    <h1>나를 위한 서울 여행</h1>
    <p className="subtle">오늘 하고 싶은 일과 평소 성향을 함께 살펴 한 장소에서 즐길 경험을 골라요.</p>
    <form className="paper mind-form" onSubmit={submit}>
      <label htmlFor="rec-text">오늘 하고 싶은 일과 여행 조건</label>
      <textarea id="rec-text" rows={3} maxLength={1000} autoComplete="off" disabled={busy}
        placeholder="예를 들어, 오늘은 직접 춤을 배우고 싶어." value={text} onChange={event => setText(event.target.value)}/>
      {previous && <div className="mind-reuse"><label><input type="checkbox" checked={reuse} disabled={busy}
        onChange={event => setReuse(event.target.checked)}/>오늘의 마음에서 정리한 항목 사용</label>
        {previousSummary}</div>}
      <label className="field rec-date">방문 날짜 (선택)<input type="date" value={date} disabled={busy} onChange={event => setDate(event.target.value)}/></label>
      <div className="mind-actions"><button className="btn primary" disabled={busy}>{busy ? '경험을 고르는 중…' : '여행 경험 추천받기'}<Icon name="arrow" size={16}/></button></div>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    <RecommendationResults result={result}/>
  </main>
}
