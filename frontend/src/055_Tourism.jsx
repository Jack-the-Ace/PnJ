// 역할: 로그인한 회원의 장소·활동 조건을 서버에 보내고 실제 조회된 서울 관광 후보를 보여 준다.
// [수업 기반] 09 MCP 연동/01 github_mcp_client.py 81~98행의 오류 확인과 구조화 결과 순회.
// [PnJ 적용] MCP 연결은 서버가 맡고, 화면은 조건과 이용 근거, 확인해야 할 항목을 함께 표시한다.
import { useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import { PreviousMind } from './017_Mind.jsx'

const districts = '강남구 강동구 강북구 강서구 관악구 광진구 구로구 금천구 노원구 도봉구 동대문구 동작구 마포구 서대문구 서초구 성동구 성북구 송파구 양천구 영등포구 용산구 은평구 종로구 중구 중랑구'.split(' ')
const kinds = [['auto', '자동'], ['place', '장소'], ['event', '행사']]
const retrievedTime = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short',
})

// [추가 개념] 외부 문구는 React 텍스트로만 표시한다. 링크·사진에는 웹 주소만 허용한다.
function webLink(value) {
  try {
    const url = new window.URL(value)
    if (!url.username && !url.password && ['https:', 'http:'].includes(url.protocol)) return url.href
  } catch { /* 주소가 없는 자료는 출처 이름만 보여 준다. */ }
  return null
}

function Place({ place }) {
  const image = webLink(place.image_url)
  const link = webLink(place.source_url)
  const operator = webLink(place.operator_url)
  const retrieved = Date.parse(place.retrieved_at)
  const period = [place.event_start, place.event_end].filter(Boolean)
  const activities = place.activities || []
  return <article className="paper tourism-place" data-place-id={place.id}>
    {image?.startsWith('https://') && place.image_license && <figure className="tourism-image">
      <img src={image} alt={place.name_ko + ' 대표 사진'} loading="lazy" referrerPolicy="no-referrer"/>
      <figcaption>{[place.image_credit, place.image_license].filter(Boolean).join(' · ')}</figcaption>
    </figure>}
    <div className="tourism-place-content">
      <p className="section-context"><Icon name="pin" size={16}/>{[place.district, place.category || (place.kind === 'event' ? '행사' : '장소')].filter(Boolean).join(' · ')}</p>
      <h3>{place.name_ko}</h3>
      {place.name_en && <p className="tourism-en" lang="en">{place.name_en}</p>}
      {place.reason && <p className="tourism-reason">{place.reason}</p>}
      <dl className="tourism-facts">
        {activities.length > 0 && <div><dt>PnJ 활동 태그</dt><dd>{activities.join(' · ')}</dd></div>}
        <div><dt>위치</dt><dd>{[...new Set([place.venue, place.address].filter(Boolean))].join(' · ') || '장소 확인 필요'}</dd></div>
        {place.kind === 'event' && <div><dt>행사 기간</dt><dd>{period.length === 2 && period[0] === period[1] ? period[0] : [place.event_start || '시작일 미확인', place.event_end || '종료일 미확인'].join(' ~ ')}</dd></div>}
        <div><dt>운영시간</dt><dd>{place.hours || '확인 필요'}</dd></div>
        <div><dt>이용요금</dt><dd>{place.cost_verified && place.cost ? place.cost : '확인 필요'}</dd></div>
        {place.closed && <div><dt>휴무일</dt><dd>{place.closed}</dd></div>}
        {place.reservation && <div><dt>입장·예약</dt><dd>{place.reservation}</dd></div>}
      </dl>
      {place.description && <details className="tourism-description"><summary>장소 설명</summary><p>{place.description}</p></details>}
      <footer className="tourism-source">
        <div className="tourism-links">
          {link ? <a href={link} target="_blank" rel="noopener noreferrer">{place.source} · 자료 출처 ↗</a> : <span>{place.source}</span>}
          {operator && operator !== link && <a href={operator} target="_blank" rel="noopener noreferrer">운영기관 안내 ↗</a>}
        </div>
        {Number.isFinite(retrieved) && <span>자료 조회 <time dateTime={place.retrieved_at}>{retrievedTime.format(retrieved)} KST</time></span>}
      </footer>
    </div>
  </article>
}

export default function Tourism({ previous, useMind }) {
  const [text, setText] = useState('')
  const [kind, setKind] = useState('auto')
  const [district, setDistrict] = useState('')
  const [date, setDate] = useState('')
  const [reuse, setReuse] = useState(Boolean(previous && useMind))
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  // 사용자가 선택한 구조화 조건만 재사용한다. 기분 원문·회원 정보는 검색 화면으로 복사하지 않는다.
  async function search(event) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setResult(null)
    setError('')
    try {
      const query = { text: text.trim(), kind }
      if (reuse && previous) query.previous = previous
      if (district) query.district = district
      if (date) query.date = date
      const found = await api('/tourism/search', 'POST', query)
      setResult(found)
      if (found.status !== 'unavailable') setText('')
    } catch (problem) { setError(problem.message) }
    finally { setBusy(false) }
  }

  return <main className="main-pad tourism-page">
    <a className="back-link" href="#home"><Icon name="back" size={16}/>나의 여행 수첩</a>
    <h1>서울 관광 후보 찾기</h1>
    <p className="subtle">서울의 장소와 행사를 찾아보고, 마음에 드는 후보의 이용 정보를 확인하세요.</p>
    <form onSubmit={search} className="paper tourism-search">
      <label className="field" htmlFor="tourism-query">장소 이름 또는 하고 싶은 활동
        <input id="tourism-query" maxLength={1000} autoComplete="off" value={text} disabled={busy}
          onChange={event => setText(event.target.value)} placeholder="예를 들어, 종로에서 전시를 보고 싶어."/>
      </label>
      <div className="tourism-filters">
        <label className="field">조회 대상<select value={kind} disabled={busy} onChange={event => setKind(event.target.value)}>
          {kinds.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label className="field">자치구<select value={district} disabled={busy} onChange={event => setDistrict(event.target.value)}>
          <option value="">서울 전체</option>{districts.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <label className="field">방문 날짜 <input type="date" value={date} disabled={busy} onChange={event => setDate(event.target.value)}/></label>
      </div>
      {previous && <div className="mind-reuse tourism-reuse"><label><input type="checkbox" checked={reuse} disabled={busy}
        onChange={event => setReuse(event.target.checked)}/>오늘의 마음에서 정리한 조건 사용</label>
        <div className="mind-memory"><PreviousMind state={previous}/></div></div>}
      <button className="btn primary" disabled={busy}>{busy ? '조회 중…' : '후보 조회'}<Icon name="arrow" size={16}/></button>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {busy && <p className="tourism-notice" role="status">관광 자료에서 조건에 맞는 후보를 찾고 있어요.</p>}
    {result && <section className="tourism-results" aria-label="관광 조회 결과">
      <div role="status"><h2>{result.status === 'ok' ? `조회된 후보 ${result.places.length}곳` : result.status === 'empty' ? '조건에 맞는 후보가 없어요' : '관광 정보를 불러오지 못했어요'}</h2>
        {result.message && <p className="subtle">{result.message}</p>}</div>
      {result.status === 'ok' && result.places.map(place => <Place key={place.id} place={place}/>)}
    </section>}
  </main>
}
