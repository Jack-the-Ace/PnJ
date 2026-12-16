// 역할: 여행 희망을 코스로 조회하고, 선택한 서버 계획 하나를 P·P&J·J에서 함께 표시한다.
// [수업 기반] 08/02 langgraph_conditional_edge.py의 route_question 분기, 09/01 github_mcp_client.py의 결과 검사·순회.
// 입력은 선택한 조건과 본인 세션, 출력은 코스 후보·방문 순서·진행 기록이다. 원문을 브라우저 저장소에 기록하지 않는다.
import { FriendName } from './212_TravelFriend.jsx'
import { useEffect, useState } from 'react'
import { PlaceStatus, PlacePhoto, PlaceName, PlaceLinks, FacilityList, RequestEvidence } from './183_PlaceView.jsx'
import { anchorStop, guideText, importantChecks } from './182_trip_story.js'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

const styles = { P: '자유롭게', 'P&J': '여유 있게', J: '상세하게' }
const roles = { anchor: '핵심 장소', meal: '식사', cafe: '카페', rest: '휴식', activity: '주변 경험' }
const modes = { walk: '도보', transit: '대중교통', drive: '자동차' }
const visits = { pending: '방문 전', visited: '방문 완료', skipped: '건너뜀' }
const statusText = { planned: '여행 예정', active: '여행 중', in_progress: '여행 중', completed: '마무리한 여행', finished: '마무리한 여행' }
const stopsOf = course => course.days.flatMap(day => day.stops)
const namesOf = course => stopsOf(course).map(stop => stop.place.name_ko).join(' → ')
const kindText = course => course.stop_ids.length > 1 ? '여러 장소 코스' : '한 장소 경험'
const range = (min, max, unit = '분') => min == null ? '미확인' : min === max || max == null ? min + unit : min + '–' + max + unit

function SourceLink({ url, children }) {
  return url && <a href={url} target="_blank" rel="noopener noreferrer">{children} ↗</a>
}

function StopStory({ stop }) {
  const {place} = stop
  // 원자료의 첫 문장에서 사실은 그대로 두고 문장 끝을 표시용으로만 다듬는다.
  const intro = String(place.description || place.activity_basis || '').split(/(?<=[.!?])\s/)[0]
  return <>
    {intro && <p className="stop-intro">{guideText(intro)}</p>}
    <PlaceLinks place={place} map={stop.map_url}/>
  </>
}

function Notes({ entries }) {
  const items = [...new Set((entries || []).filter(Boolean))]
  return items.length > 0 && <ul className="trip-notes">{items.map(item => <li key={item}>{guideText(item)}</li>)}</ul>
}

export function CourseOptions({ result }) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  // 서버가 발급한 후보 ID로 선택해야 화면에 적힌 장소나 순서를 바꿔 저장할 수 없다.
  async function choose(id) {
    if (busy) return
    setBusy(id)
    setError('')
    try {
      const plan = await api('/plans', 'POST', { option_id: id, style: 'P&J' })
      window.location.hash = 'plan/' + plan.id
    } catch (problem) { setError(problem.message); setBusy('') }
  }
  return <section className="trip-results" aria-label="여행 코스 후보">
    <h2>{result.options.length ? '선택할 코스 ' + result.options.length + '개' : '여행 코스 조회 결과'}</h2>
    <p className="subtle" role="status">{result.message}</p>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="trip-options">{result.options.map((course, index) => <article className="paper trip-option" key={course.option_id} data-option={course.option_id}>
      <PlacePhoto place={anchorStop(stopsOf(course))?.place} priority={index===0}/>
      <div className="trip-brow">{kindText(course)} · {course.stop_ids.length}곳</div><h3>{course.concept}</h3>
      <p className="trip-stop-line">{namesOf(course)}</p><Notes entries={course.reasons}/>
      <RequestEvidence course={course}/>
      {course.checks?.length > 0 && <details><summary>방문 전 확인사항</summary><Notes entries={course.checks}/></details>}
      <button className="btn primary" disabled={Boolean(busy)} onClick={() => choose(course.option_id)} aria-label={(index + 1) + '번 코스 저장하고 열기'}>
        {busy === course.option_id ? '저장 중…' : '이 코스 저장하고 열기'}<Icon name="arrow" size={16}/></button>
    </article>)}</div>
  </section>
}

export function CourseFinder({ previous, reuseInitially }) {
  const [text, setText] = useState('')
  const [reuse, setReuse] = useState(reuseInitially && Boolean(previous))
  const [places, setPlaces] = useState(null)
  const [placeError, setPlaceError] = useState('')
  const [options, setOptions] = useState({})
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadNumber, setLoadNumber] = useState(0)
  useEffect(() => {
    let active = true
    api('/courses/places').then(data => { if (active) { setPlaces(data.places); setPlaceError('') } })
      .catch(problem => { if (active) setPlaceError(problem.message) })
    return () => { active = false }
  }, [loadNumber])
  const change = key => event => setOptions({ ...options, [key]: event.target.value })
  const list = <><option value="">미정</option>{places?.map(place => <option key={place.id} value={place.id}>{place.name_ko}{place.district && ' · ' + place.district}</option>)}</>
  // 선택하지 않은 조건은 전송하지 않는다. 출발 시각·금액 0·미입력을 서버가 구별해야 한다.
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    const payload = { text: text.trim() }
    if (reuse && previous) payload.previous = previous
    for (const key of ['date', 'start_time', 'origin_id', 'mode']) if (options[key]) payload[key] = options[key]
    for (const key of ['days', 'duration_minutes', 'budget_won']) if (options[key]) payload[key] = Number(options[key])
    if (options.fixedId && options.fixedTime) payload.fixed = { place_id: options.fixedId, time: options.fixedTime }
    setBusy(true); setError(''); setResult(null)
    try { setResult(await api('/courses/propose', 'POST', payload)) }
    catch (problem) { setError(problem.message) }
    finally { setBusy(false) }
  }
  return <main className="main-pad trip-page"><a className="back-link" href="#home"><Icon name="back" size={16}/>나의 여행 수첩</a>
    <div className="page-title"><div><h1>여행 코스 찾기</h1><p className="subtle">오늘 하고 싶은 일을 담아 서울의 방문 순서를 골라보세요.</p></div><a className="btn secondary" href="#plans">저장한 여행</a></div>
    <form className="paper trip-form mind-form" onSubmit={submit}>
      <label htmlFor="course-wish">오늘의 마음과 하고 싶은 일</label>
      <textarea id="course-wish" rows={3} maxLength={1000} value={text} onChange={e => setText(e.target.value)} placeholder="예를 들어, 조용한 전시를 보고 카페에 들르고 싶어." autoComplete="off"/>
      {previous && <label className="trip-check"><input type="checkbox" checked={reuse} onChange={e => setReuse(e.target.checked)}/>직전 해석 함께 쓰기</label>}
      <details><summary>날짜·시간·예산·예약 조건</summary><div className="trip-fields">
        <label>여행 날짜<input type="date" value={options.date || ''} onChange={change('date')}/></label>
        <label>출발 시각<input type="time" value={options.start_time || ''} onChange={change('start_time')}/></label>
        <label>여행 기간 (일)<input type="number" min="1" max="366" step="1" placeholder="미정" value={options.days || ''} onChange={change('days')}/></label>
        <label>가능한 시간 (분)<input type="number" min="1" max="1440" step="1" placeholder="미정" value={options.duration_minutes || ''} onChange={change('duration_minutes')}/></label>
        <label>예산 (원)<input type="number" min="0" max="100000000" step="1" placeholder="미정" value={options.budget_won || ''} onChange={change('budget_won')}/></label>
        <label>출발 장소<select value={options.origin_id || ''} onChange={change('origin_id')}>{list}</select></label>
        <label>이동수단<select value={options.mode || ''} onChange={change('mode')}><option value="">기본 안내 · 도보</option>{Object.entries(modes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>이미 예약한 장소<select required={Boolean(options.fixedTime)} value={options.fixedId || ''} onChange={change('fixedId')}>{list}</select></label>
        <label>고정 예약 시각<input type="time" required={Boolean(options.fixedId)} value={options.fixedTime || ''} onChange={change('fixedTime')}/></label>
      </div>{placeError && <p role="alert">{placeError} <button type="button" className="text-button" onClick={() => setLoadNumber(n => n + 1)}>장소 다시 읽기</button></p>}
        <p className="subtle">정해진 조건만 입력하세요. 이미 잡은 예약은 방문 순서와 시간 검사에 반영해요.</p></details>
      {error && <p role="alert" className="error">{error}</p>}
      <button className="btn primary" disabled={busy}>{busy ? '코스를 구성하는 중…' : '코스 조회하기'}<Icon name="arrow" size={16}/></button>
    </form>{(!places || busy || placeError || error || result?.status==='unavailable') && <PlaceStatus/>}{result && <CourseOptions result={result}/>}
  </main>
}

export function SavedPlans() {
  const [plans, setPlans] = useState(null)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  useEffect(() => {
    let active = true
    api('/plans').then(data => { if (active) { setPlans(data.plans); setError('') } })
      .catch(problem => { if (active) setError(problem.message) })
    return () => { active = false }
  }, [reload])
  return <main className="main-pad trip-page"><a className="back-link" href="#me"><Icon name="back" size={16}/>마이페이지</a>
    <div className="page-title"><h1>저장한 여행</h1><a className="btn secondary" href="#travel"><FriendName withTrip/><Icon name="arrow" size={16}/></a></div>
    {(!plans || error) && <PlaceStatus/>}
    {error ? <p className="error" role="alert">{error} <button className="text-button" onClick={() => setReload(n => n + 1)}>다시 읽기</button></p>
      : !plans ? <p role="status">계획을 불러오는 중…</p> : !plans.length ? <p>여행 코스를 선택하면 이곳에서 다시 열 수 있어요.</p> :
        <div className="trip-list">{plans.map(plan => <article className="paper saved-preview" key={plan.id}>
          {/* 목록에 포함된 방문만 사용한다. 사진 링크와 계획 열기를 분리해 링크를 중첩하지 않는다. */}
          {plan.course?.days && <PlacePhoto place={anchorStop(stopsOf(plan.course))?.place}/>}
          <a className="trip-saved" href={'#plan/' + plan.id}>
          <div><span className="trip-brow">{plan.style} · {statusText[plan.progress?.status || plan.status] || '저장한 코스'}</span><h2>{plan.course?.concept || plan.concept}</h2>
            <p>{plan.course ? namesOf(plan.course) : plan.stop_names?.join(' → ')}</p></div><Icon name="arrow"/></a></article>)}</div>}
  </main>
}

function SlotTime({ moment, basis }) {
  if (moment?.earliest) {
    if (!moment.latest) return moment.earliest + ' 이후 · 상한 미확인'
    return moment.latest === moment.earliest ? moment.earliest : moment.earliest + '–' + moment.latest
  }
  if (moment?.offset_min == null) return '시간 미확인'
  if (moment.offset_max == null) return basis + ' 후 최소 ' + moment.offset_min + '분'
  if (moment.offset_min === 0 && moment.offset_max === 0) return basis + ' 시점'
  return basis + ' 후 ' + range(moment.offset_min, moment.offset_max)
}

function FixedNotes({ course }) {
  if (!course.fixed?.length) return null
  return <aside className="trip-fixed"><Icon name="clock" size={20}/><div><b>지킬 예약</b>
    {course.fixed.map(fixed => <p key={fixed.place_id}>{fixed.time} · {stopsOf(course).find(stop => stop.place.id === fixed.place_id)?.place.name_ko}</p>)}</div></aside>
}

function Nearby({ day }) {
  const onSite = day.stops.flatMap(stop => (stop.on_site_options || []).map(option => ({ ...option, at: stop.place.name_ko })))
  if (!day.options?.length && !onSite.length) return null
  return <aside className="trip-nearby"><h3>주변에서 골라보기</h3><p className="subtle">방문 순서에 포함되지 않은 선택지예요.</p>
    <ul>{day.options.map(place => <li key={place.id}><SourceLink url={place.operator_url || place.source_url}>{place.name_ko}</SourceLink></li>)}
      {onSite.map(option => <li key={option.at + option.name}>{option.at} 안 · <SourceLink url={option.source_url}>{option.name}</SourceLink></li>)}</ul></aside>
}

function CourseMap({ stops }) {
  const known = stops.filter(({ place }) => Number.isFinite(place.lat) && Number.isFinite(place.lon))
  if (!known.length) return null
  // [추가 개념] 좁은 서울 권역의 좌표를 같은 축척의 평면에 놓는다. 선은 두 방문의 순서만 뜻한다.
  const latitude = known[0].place.lat * Math.PI / 180
  const xs = known.map(stop => stop.place.lon * Math.cos(latitude))
  const ys = known.map(stop => stop.place.lat)
  const east = Math.max(...xs), west = Math.min(...xs), north = Math.max(...ys), south = Math.min(...ys)
  const scale = Math.min(245 / Math.max(east - west, .0001), 94 / Math.max(north - south, .0001))
  const pins = known.map((stop, i) => ({ stop, number: stops.indexOf(stop) + 1,
    x: 160 + (xs[i] - (west + east) / 2) * scale, y: 73 - (ys[i] - (south + north) / 2) * scale }))
  return <figure className="course-map"><svg viewBox="0 0 320 146" role="img" aria-label="확인한 장소 좌표와 방문 순서">
    <text x="15" y="23" className="map-north">↑ 북</text>
    <polyline points={pins.map(pin => pin.x + ',' + pin.y).join(' ')} fill="none" stroke="#647f68" strokeWidth="2" strokeDasharray="4 5"/>
    {pins.map(({ stop, number, x, y }) => <g key={stop.place.id} transform={'translate(' + x + ',' + y + ')'}><title>{number + ' · ' + stop.place.name_ko}</title>
      <circle r="14" fill="#2c543b"/><text textAnchor="middle" dy="5" fill="#fffdf2">{number}</text></g>)}</svg>
    <figcaption>장소 위치 · 번호는 방문 순서예요. 실제 이동 경로는 길찾기에서 확인하세요.</figcaption></figure>
}

// [PnJ 적용] 장소와 지도를 먼저 보여 준다. 진행 기록과 GPS 위치는 구분한다.
function FreeGuide({ day, progress, nextId }) {
  const next = day.stops.find(stop => stop.place.id === nextId)
  const focus = next || day.stops[0]
  return <div className="free-guide" data-guide="P"><article className="free-focus">
    <PlacePhoto hasLinks place={focus.place} priority/>
    <div className="free-caption"><span className="trip-brow">{next && progress.status !== 'finished' ? '다음에 들를 곳' : '여행 속 장소'}</span>
      <h2><PlaceName place={focus.place}/></h2><p>{[focus.place.district, focus.place.address].filter(Boolean).join(' · ')}</p><StopStory stop={focus}/>
      {focus.place.hours && <p>운영 안내 · {focus.place.hours}</p>}{focus.place.reservation && <p>입장 안내 · {guideText(focus.place.reservation)}</p>}</div>
  </article><section className="paper trip-panel"><h3>가볍게 보는 순서</h3><CourseMap stops={day.stops}/>
    <ol className="free-stops">{day.stops.map(stop => <li key={stop.place.id} data-stop-id={stop.place.id}>
      {focus !== stop && <PlacePhoto hasLinks place={stop.place}/>}<span><b><PlaceName place={stop.place}/></b><small>{roles[stop.role]} · {visits[progress.visits[stop.place.id]]}</small></span>{focus !== stop && <StopStory stop={stop}/>}<small>권장 체류 {range(stop.stay.min_minutes, stop.stay.max_minutes)}</small></li>)}</ol>
    <Nearby day={day}/></section></div>
}

function BalancedGuide({ day }) {
  const gaps = Math.max(day.stops.length - 1, 1)
  return <div className="balanced-guide" data-guide="P&J"><h2>주요 일정과 자유 시간</h2>
    {day.stops.map((stop, i) => <div className="balanced-pair" key={stop.place.id}>
      <article className="paper balance-block" data-stop-id={stop.place.id}><div className="balance-time">
        <Icon name="clock" size={18}/><span>{stop.fixed_time || (stop.arrival?.earliest ? Number(stop.arrival.earliest.slice(0, 2)) < 12 ? '오전' : Number(stop.arrival.earliest.slice(0, 2)) < 18 ? '오후' : '저녁' : '방문 ' + (i + 1))}</span></div>
        <PlacePhoto hasLinks place={stop.place}/><div><span className="trip-brow">{roles[stop.role]}</span><h3><PlaceName place={stop.place}/></h3><StopStory stop={stop}/>{stop.place.reservation && <p className="visit-caution">{guideText(stop.place.reservation)}</p>}<p>권장 체류 {range(stop.stay.min_minutes, stop.stay.max_minutes)}</p>
          {i < day.stops.length - 1 && <p className="subtle">다음 이동 준비 · <SlotTime moment={stop.departure} basis={day.offset_basis}/></p>}</div></article>
      {i < day.stops.length - 1 && day.free_minutes > 0 && <aside className="balance-free"><Icon name="leaf" size={17}/><div><b>자유 시간 · {Math.floor(day.free_minutes / gaps)}분</b><p>잠시 쉬거나 주변을 둘러보세요.</p></div></aside>}
    </div>)}<Nearby day={day}/></div>
}

function TravelLeg({ leg }) {
  if (!leg) return null
  return <div className="trip-leg"><Icon name="arrow" size={15}/><div><b>{modes[leg.mode] || '이동'} · {leg.status === 'route_estimate' ? '경로 추정 ' + range(leg.min_minutes, leg.max_minutes) : '소요 시간 미확인'}</b>
    <p>{leg.basis}</p>{leg.directions_url && <SourceLink url={leg.directions_url}>길찾기</SourceLink>}</div></div>
}

// [추가 개념] 서버가 계산한 범위와 근거를 그대로 읽는다. 모르는 이동시간을 브라우저의 고정 분으로 채우지 않는다.
function DetailedGuide({ day, course }) {
  const cost = day.cost || course.cost
  const routed = day.legs.some(leg => leg.status === 'route_estimate')
  return <section className="detailed-guide" data-guide="J"><h2>상세 일정표</h2>
    <div className="trip-stats"><div><span>출발 기준</span><b>{day.start_time || (day.day_index === 1 && course.start_time) || '시각 미정'}</b></div>
      <div><span>예상 소요</span><b>{day.elapsed_max_minutes == null ? '상한 미확인' : range(day.elapsed_min_minutes, day.elapsed_max_minutes)}</b></div>
      <div><span>확인한 기본 이용료</span><b>{day.stops.some(stop => stop.fee_won != null) ? cost.known_won.toLocaleString('ko-KR') + '원' : '미확인'}</b><small>{cost.unknown_count ? '미확인 금액 ' + cost.unknown_count + '건' : '교통·선택 구매 별도'}</small></div>
      <div><span>이동 여유</span><b>{day.buffer_minutes}분</b></div></div>
    {day.stops.map((stop, i) => <div key={stop.place.id}><TravelLeg leg={day.legs.find(leg => leg.to_id === stop.place.id)}/>
      <article className="paper detail-stop" data-stop-id={stop.place.id}><header className="stop-heading"><PlacePhoto hasLinks place={stop.place}/><div><span className="trip-brow">방문 {i + 1} · {roles[stop.role]}</span><h3><PlaceName place={stop.place}/></h3><StopStory stop={stop}/></div></header>
        <dl className="trip-facts"><div><dt>방문 시작</dt><dd><SlotTime moment={stop.arrival} basis={day.offset_basis}/></dd></div>
          <div><dt>출발 예상</dt><dd><SlotTime moment={stop.departure} basis={day.offset_basis}/></dd></div>
          <div><dt>체류</dt><dd>{range(stop.stay.min_minutes, stop.stay.max_minutes)}<small>{stop.stay.basis}</small></dd></div>
          <div><dt>운영·휴무</dt><dd>{stop.hours || '운영시간 미확인'}{stop.place.closed && <small>{stop.place.closed}</small>}</dd></div>
          <div><dt>이용요금</dt><dd>{stop.fee_won != null && <b>{stop.fee_won.toLocaleString('ko-KR')}원 · </b>}{stop.cost || '비용 미확인'}</dd></div>
          <div><dt>예약·입장</dt><dd>{stop.fixed_time ? stop.fixed_time + ' 고정 예약' : guideText(stop.place.reservation) || '예약 조건 미확인'}</dd></div>
        </dl><Notes entries={stop.checks}/><footer><SourceLink url={stop.detail_source_url || stop.place.operator_url || stop.place.source_url}>운영 정보 출처</SourceLink>
          {stop.fee_source_url && stop.fee_source_url !== stop.detail_source_url && <SourceLink url={stop.fee_source_url}>요금 안내 출처</SourceLink>}
          {(stop.checked_at || stop.place.retrieved_at) && <small>{(stop.checked_at || stop.place.retrieved_at).slice(0, 10)} 확인</small>}</footer>
      </article></div>)}
    {routed && <p className="trip-attribution"><SourceLink url="https://www.openstreetmap.org/copyright">© OpenStreetMap 기여자</SourceLink> · <SourceLink url="https://www.openstreetmap.org/fixthemap">지도 수정</SourceLink> · <SourceLink url="https://routing.openstreetmap.de/about.html">경로 FOSSGIS</SourceLink></p>}
  </section>
}

// 호텔은 첫날 방문 한 건으로 기록한다. 이후 날짜는 같은 시설에서의 활동만 보여 준다.
function StayGuide({ day, style, hotel, checks, fit }) {
  return <article className="paper trip-panel" data-guide={style} data-stop-id={day.stops.length ? hotel.id : undefined}>
    {day.day_index===1 && <PlacePhoto hasLinks place={hotel} priority/>}
    <h3><PlaceName place={hotel}/></h3>
    {style === 'P' ? <p>{day.stay.items.join(' · ')}</p> : <ol>{day.stay.items.map(item => <li key={item}>{item}</li>)}</ol>}
    {day.day_index === 1 && <>
      <p>{hotel.address}</p>
      {hotel.operator_url && hotel.source_url !== hotel.operator_url && <SourceLink url={hotel.source_url}>시설 정보 출처</SourceLink>}{' '}
      <PlaceLinks place={hotel} map={day.stops[0].map_url}/>
      {fit?.positive_coverage && <FacilityList fit={fit} hotel={hotel}/>}
      <p className="visit-caution">예약 전 객실별 이용 조건과 요금을 확인해 주세요.</p>
      {style !== 'P' && <p>공개 입실 안내 {hotel.check_in || '미확인'} · 퇴실 {hotel.check_out || '미확인'} · 예약 전 재확인</p>}
      {style === 'J' && <Notes entries={checks}/>}
    </>}
  </article>
}

export function TripGuide({ id, lang, onLanguage }) {
  const [plan, setPlan] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState('')
  const [reload, setReload] = useState(0)
  const path = '/plans/' + encodeURIComponent(id)
  useEffect(() => {
    let active = true
    api(path).then(data => { if (active) { setPlan(data); setError('') } })
      .catch(problem => { if (active) setError(problem.message) })
    return () => { active = false }
  }, [path, reload])
  // 스타일은 표현만 바꾸고, 방문 기록은 현재 revision으로 별도 변경한다. 충돌 시 최신 계획을 다시 읽는다.
  async function update(part, payload) {
    if (busy) return
    setBusy(true); setError(''); setConfirm('')
    try { setPlan(await api(path + '/' + part, 'PATCH', payload)) }
    catch (problem) {
      if (problem.status === 409) {
        try { setPlan(await api(path)) } catch (refreshError) { setError(refreshError.message); return }
      }
      setError(problem.message)
    } finally { setBusy(false) }
  }
  if (!plan) return <main className="main-pad"><a className="back-link" href="#plans">저장한 여행</a>
    <PlaceStatus/>{error ? <p className="error" role="alert">{error} <button className="text-button" onClick={() => setReload(n => n + 1)}>다시 읽기</button></p> : <p role="status">여행 계획을 펼치는 중…</p>}</main>
  const { course, style, progress } = plan
  const next = stopsOf(course).find(stop => progress.visits[stop.place.id] === 'pending')
  const completed = Object.values(progress.visits).filter(value => value === 'visited').length
  const changeProgress = action => update('progress', { action, revision: progress.revision })
  return <main className="main-pad trip-page trip-guide"><a className="back-link" href="#plans"><Icon name="back" size={16}/>저장한 여행</a>
    {onLanguage && <button className="text-button proof-language" type="button" onClick={()=>onLanguage(lang==='en'?'ko':'en')}>{lang==='en'?'한국어':'English'}</button>}
    <header className="guide-heading-block"><p className="trip-brow">{course.kind === 'stay' ? '숙박 중심' + (course.days.length > 1 ? ' · ' + (course.days.length - 1) + '박 ' + course.days.length + '일' : '') :
        kindText(course) + ' · ' + course.stop_ids.length + '곳'}{course.date && ' · ' + course.date}
        {course.kind === 'stay' && course.days.length > 1 && course.days.at(-1).date && ' ~ ' + course.days.at(-1).date}</p>
      <h1>{course.concept}</h1><p className="trip-stop-line">{namesOf(course)}</p>
      {course.timing_status === 'conditional' && <p className="subtle">날짜·이동·운영 조건을 방문 전에 확인해 주세요.</p>}</header>
    <RequestEvidence course={course} lang={lang} hasLinks/>
    <div className="style-switch" role="group" aria-label="여행 안내 방식">{Object.entries(styles).map(([key, label]) =>
      <button key={key} type="button" aria-label={key} aria-pressed={style === key} disabled={busy} onClick={() => { if (style !== key) update('style', { style: key }) }}>
        <strong>{key}</strong><span>{label}</span></button>)}</div>
    {error && <p className="error" role="alert">{error}</p>}<FixedNotes course={course}/>
    <Notes entries={importantChecks(course)}/>
    {course.days.map(day => <section key={day.day_index} aria-label={day.day_index + '일차'}>
      {course.days.length > 1 && <h2>{day.day_index}일차 {day.date}</h2>}
      {day.stay ? <StayGuide day={day} style={style} hotel={stopsOf(course)[0].place} checks={course.checks} fit={course.request_evidence?.length ? null : course.personalization}/> :
        day.free_day ? <p className="paper trip-panel">자유 일정 · 정해 둔 방문 장소가 없어요.</p> :
        style === 'P' ? <FreeGuide day={day} progress={progress} nextId={next?.place.id}/> : style === 'P&J' ? <BalancedGuide day={day}/> : <DetailedGuide day={day} course={course}/>}
      {/* 숙박 희망은 장소나 예약이 아니다. 같은 일차에만 표시하고 방문 완료 개수와 비용에 합산하지 않는다. */}
      {day.lodging_request && <aside className="paper trip-panel" aria-label="숙박 희망">
        <h3>이날 밤 · 근처 {day.lodging_request.kind} 숙박 희망</h3>
        <p>객실, 요금, 이동 시간은 아직 확인되지 않았어요. 예약 전 체크인 가능 시간을 확인해 주세요.</p>
      </aside>}
    </section>)}
    <section className="paper trip-progress"><div><h2>여행 기록</h2><p>{statusText[progress.status]} · 방문 완료 {completed}/{course.stop_ids.length}곳</p></div>
      {progress.status !== 'finished' && <div>{next && <p>이번 방문 · <b>{next.place.name_ko}</b></p>}
        {confirm ? <div className="trip-confirm"><p>{confirm === 'finish' ? '여기서 여행을 마무리할까요?' : next?.place.name_ko + ' 방문을 건너뛸까요?'}</p>
          <button className="btn primary" disabled={busy} onClick={() => changeProgress(confirm)}>확인</button> <button className="btn secondary" disabled={busy} onClick={() => setConfirm('')}>취소</button></div>
          : <div className="action-row">{next && <button className="btn primary" disabled={busy} onClick={() => changeProgress('next')}>방문 완료</button>}
            {next && !next.fixed_time && <button className="btn secondary" disabled={busy} onClick={() => setConfirm('skip')}>이 장소 건너뛰기</button>}
            <button className="text-button" disabled={busy} onClick={() => setConfirm('finish')}>여행 마무리</button></div>}</div>}
    </section>
    <details className="trip-details"><summary>추천 이유와 방문 전 확인사항</summary><Notes entries={[...course.reasons, ...course.checks, ...course.days.flatMap(day => day.checks)]}/></details>
  </main>
}
