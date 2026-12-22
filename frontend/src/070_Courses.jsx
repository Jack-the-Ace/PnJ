// 역할: 서버에서 제안한 코스를 조회하고, 같은 안의 P·P&J·J 일정을 비교한 뒤 선택한 계획만 저장한다.
// [수업 기반] 08/02 langgraph_conditional_edge.py의 route_question 분기, 09/01 github_mcp_client.py의 결과 검사·순회.
// 입력은 선택한 조건과 본인 세션, 출력은 코스 후보·방문 순서·진행 기록이다. 원문을 브라우저 저장소에 기록하지 않는다.
import { TripGroup, FriendName, TripPresenter, TripHint } from './212_TravelFriend.jsx'
import { useEffect, useRef, useState } from 'react'
import { PlaceStatus, PlacePhoto, CoursePhoto, PlaceName, PlaceLinks, FacilityList, RequestEvidence } from './183_PlaceView.jsx'
import { guideText, importantChecks } from './182_trip_story.js'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import CompanionButton from './268_Companion.jsx'
import { TripShortcuts } from './254_TripShortcuts.jsx'
import { CourseMap } from './248_CourseMap.jsx'

// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 집합. 모드 안내와 방문지 변경 비교에 쓴다.
// [PnJ 적용] 방문지 선택과 시간 합계는 서버가 계산한다. 버튼을 누른 뒤에도 저장본은 별도로 보관한다.
// 카드의 전체 방문 목록과 처음 열거나 저장할 일정의 밀도를 구분한다.
export const initialStyle = 'P&J'
const styles = {
  P: { name:'자유롭게', en:'Flexible', icon:'compass', guide:'핵심 장소 사이에 긴 자유시간을 둬요.', hint:'Enjoy more free time between key stops.' },
  'P&J': { name:'균형 있게', en:'Balanced', icon:'leaf', guide:'주요 방문과 자유시간을 섞어요.', hint:'Balance planned visits and free time.' },
  J: { name:'계획적으로', en:'Planned', icon:'clock', guide:'이동과 체류 시간을 따져 촘촘히 짜요.', hint:'Plan each visit and transfer in detail.' },
}
const roles = { anchor: '핵심 장소', meal: '식사', cafe: '카페', rest: '휴식', activity: '주변 경험' }
const modes = { walk: '도보', transit: '대중교통', drive: '자동차' }
const visits = { pending: '방문 전', visited: '방문 완료', skipped: '건너뜀' }
const statusText = { planned: '여행 예정', active: '여행 중', in_progress: '여행 중', completed: '마무리한 여행', finished: '마무리한 여행' }
const statusEnglish = { planned:'Planned', active:'In progress', in_progress:'In progress', completed:'Finished', finished:'Finished' }
const stopsOf = course => course.days.flatMap(day => day.stops)
const namesOf = (course, en = false) => course.days.flatMap(d => d.route_steps ?
  d.route_steps.map(row => (en && row.label_en || row.label) + (row.status==='pending'?(en?' (pending)':' (미확정)'):'')) :
  d.stops.map(s => en && s.place.name_en || s.place.name_ko)).join(' → ')
const kindText = course => course.kind==='sequence' ? '순서대로 여행' : course.stop_ids.length > 1 ? '여러 장소 코스' : '한 장소 경험'
const range = (min, max, unit = '분') => min == null ? '미확인' : min === max || max == null ? min + unit : min + '–' + max + unit

function SourceLink({ url, children }) {
  return url && <a href={url} target="_blank" rel="noopener noreferrer">{children} ↗</a>
}

// 089·237의 분류 코드와 화살표는 검색 근거다. 실제 메뉴와 운영 안내는 보존한다.
function publicActivity(place) {
  const basis = place.activity_basis || ''
  const menu = basis.match(/^(?:식사|카페) ← 관광공사 업종·공개 메뉴 (.+?)(?: \(FD\d{6}\))?$/)
    || basis.match(/^관광공사 (?:식사|카페) 분류 FD\d{6} · 공개 메뉴 (.+)$/)
  if (menu) return '관광공사 공개 메뉴 · '+menu[1]
  if (/^관광공사 EX\d{6} · 이용 시간과 체험 내용 명시$/.test(basis)) return '체험 내용과 이용 시간이 공개된 곳이에요.'
  if (basis==='관광공사 거리 분류와 공개 안내의 보행 공간') return '거리 곳곳을 걸으며 둘러볼 수 있어요.'
  return basis.replace(/^관광공사 호텔 분류 AC\d{6} · /,'관광공사 안내 · ')
}

// 숙소 소개에 이미 같은 입·퇴실 시각이 있으면 운영 줄을 반복하지 않는다.
// 숫자만 같고 조기 입실 등 추가 조건이 적힌 경우에는 원문 두 곳을 모두 남긴다.
function hoursKey(text) {
  return text.replace(/^관광공사 안내\s*·\s*/, '').replace(/체크인/g,'입실').replace(/체크아웃/g,'퇴실').replace(/[\s·.]/g,'')
}

export function StopStory({ stop, en=false, showHours=false }) {
  const {place} = stop
  // 원자료의 첫 문장에서 사실은 그대로 두고 문장 끝을 표시용으로만 다듬는다.
  const intro = place.description ? place.description.split(/(?<=[.!?])\s/)[0] : publicActivity(place)
  const hours = showHours && (stop.hours || place.hours)
  return <>
    {intro && <p className="stop-intro">{guideText(intro)}</p>}
    <PlaceLinks place={place} map={stop.map_url} en={en}/>
    {hours && hoursKey(hours)!==hoursKey(intro) && <p>{en?'Hours':'운영'} · {hours}</p>}
  </>
}

function Notes({ entries }) {
  const items = [...new Set((entries || []).filter(Boolean))]
  return items.length > 0 && <ul className="trip-notes">{items.map(item => <li key={item}>{guideText(item)}</li>)}</ul>
}

export function CourseOptions({ result, openPlan }) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  // 서버가 발급한 후보 ID로 선택해야 화면에 적힌 장소나 순서를 바꿔 저장할 수 없다.
  async function choose(id, style) {
    if (busy) return
    setBusy(id)
    setError('')
    try {
      let created
      const plan = await api('/plans', 'POST', { option_id: id, style }, undefined, undefined, {
        saved: value => { created = value },
      })
      openPlan(plan, created)
    } catch (problem) { setError(problem.message); setBusy('') }
  }
  return <section className="trip-results" aria-label="여행 코스 후보">
    <h2>{result.options.length ? '선택할 코스 ' + result.options.length + '개' : '여행 코스 조회 결과'}</h2>
    <p className="subtle" role="status">{result.message}</p>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="trip-options">{result.options.map((course, index) => <article className="paper trip-option" key={course.option_id} data-option={course.option_id}>
      <CoursePhoto course={course} priority={index===0}/>
      <div className="trip-brow">{course.alternative && '대안 코스 · '}{kindText(course)} · {course.stop_ids.length}곳</div><h3>{course.concept}</h3>
      <p className="trip-stop-line">{namesOf(course)}</p><Notes entries={course.reasons}/>
      <RequestEvidence course={course}/>
      {course.checks?.length > 0 && <details><summary>방문 전 확인사항</summary><Notes entries={course.checks}/></details>}
      <button className="btn primary" disabled={Boolean(busy)} onClick={() => choose(course.option_id, initialStyle)} aria-label={(index + 1) + '번 코스 저장하고 열기'}>
        {busy === course.option_id ? '저장 중…' : '이 코스 저장하고 열기'}<Icon name="arrow" size={16}/></button>
    </article>)}</div>
  </section>
}

export function CourseFinder({ previous, reuseInitially, openPlan }) {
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
    </form>{(!places || busy || placeError || error || result?.status==='unavailable') && <PlaceStatus/>}{result && <CourseOptions result={result} openPlan={openPlan}/>}
  </main>
}

export function SavedPlans({ lang }) {
  const en = lang === 'en'
  const [plans, setPlans] = useState(null)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  useEffect(() => {
    let active = true
    api('/plans').then(data => { if (active) { setPlans(data.plans); setError('') } })
      .catch(problem => { if (active) setError(problem.message) })
    return () => { active = false }
  }, [reload])
  return <main className="main-pad trip-page saved-trips"><a className="back-link" href="#me"><Icon name="back" size={16}/>{en?'My page':'마이페이지'}</a>
    <div className="page-title"><h1 className="notebook-title">{plans?.length>0 && <TripGroup variant="badge"/>}{en?'Saved trips':'저장한 여행'}</h1><a className="btn secondary" href="#travel"><FriendName withTrip/><Icon name="arrow" size={16}/></a></div>
    {error && <PlaceStatus/>}
    {error ? <p className="error" role="alert">{error} <button className="text-button" onClick={() => setReload(n => n + 1)}>{en?'Retry':'다시 읽기'}</button></p>
      : !plans ? <TripGroup variant="compact">{en?'Loading your trips…':'계획을 불러오는 중…'}</TripGroup> : !plans.length ? <TripGroup variant="empty">{en?'Choose a trip to find it here later.':'여행 코스를 선택하면 이곳에서 다시 열 수 있어요.'}</TripGroup> :
        <div className="trip-list">{plans.map((plan, index) => <article className="paper saved-preview" key={plan.id}>
          {/* 목록에 포함된 방문만 사용한다. 사진 링크와 계획 열기를 분리해 링크를 중첩하지 않는다. */}
          {plan.course?.days && <CoursePhoto course={plan.course} priority={index===0}/>}
          <a className="trip-saved" href={'#plan/' + plan.id}>
          <div className="saved-copy"><span className="trip-brow"><b>{plan.style} {en?styles[plan.style]?.en:styles[plan.style]?.name}</b>
            <span className="saved-dates">{plan.course?.date && <span>{plan.course.date}{plan.course.days?.length>1 && plan.course.days.at(-1).date && ' ~ '+plan.course.days.at(-1).date}</span>} {(en?statusEnglish:statusText)[plan.progress?.status || plan.status] || (en?'Saved trip':'저장한 코스')}</span></span><h2>{plan.course?.kind==='sequence' ? stopsOf(plan.course).map(s=>s.place.name_ko).join(' · ') : plan.course?.concept || plan.concept}</h2>
            <p>{plan.course ? namesOf(plan.course) : plan.stop_names?.join(' → ')}</p>
            <span className="saved-open">{en?'Open itinerary':'일정 열기'} <Icon name="arrow" size={16}/></span></div></a></article>)}</div>}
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

// 미확인 메뉴는 다른 식사나 숙소를 배정해도 충족되지 않는다. 구 저장본에는 표시하지 않는다.
export function MealNotice({ meal, en }) {
  if (meal?.status !== 'unverified' || !meal.menus?.length) return null
  return <strong className="meal-check">{en ? 'Menu unverified' : '메뉴 확인 필요'} · {meal.menus.join(' · ')}
    {meal.required && (en ? ' (required)' : ' (필수)')}</strong>
}

function FixedNotes({ course, en }) {
  if (!course.fixed?.length) return null
  return <aside className="trip-fixed"><Icon name="clock" size={20}/><div><b>{en?'Fixed reservations':'지킬 예약'}</b>
    {course.fixed.map(fixed => <p key={fixed.place_id}>{fixed.time} · {stopsOf(course).find(stop => stop.place.id === fixed.place_id)?.place.name_ko}</p>)}</div></aside>
}

function Nearby({ day }) {
  const onSite = day.stops.flatMap(stop => (stop.on_site_options || []).map(option => ({ ...option, at: stop.place.name_ko })))
  if (!day.options?.length && !onSite.length) return null
  return <aside className="trip-nearby"><h3>주변에서 골라보기</h3><p className="subtle">방문 순서에 포함되지 않은 선택지예요.</p>
    <ul>{day.options.map(place => <li key={place.id}><SourceLink url={place.operator_url || place.source_url}>{place.name_ko}</SourceLink></li>)}
      {onSite.map(option => <li key={option.at + option.name}>{option.at} 안 · <SourceLink url={option.source_url}>{option.name}</SourceLink></li>)}</ul></aside>
}

// [PnJ 적용] 장소와 지도를 먼저 보여 준다. 진행 기록과 GPS 위치는 구분한다.
function FreeGuide({ day, progress, nextId }) {
  const next = day.stops.find(stop => stop.place.id === nextId)
  const focus = next || day.stops[0]
  return <div className="free-guide" data-guide="P"><article className="free-focus">
    <PlacePhoto hasLinks place={focus.place} priority/>
    <div className="free-caption"><span className="trip-brow">{next && progress.status !== 'finished' ? '다음에 들를 곳' : '여행 속 장소'}</span>
      <h2><PlaceName place={focus.place}/></h2><p>{focus.place.address || focus.place.district}</p><StopStory stop={focus}/>
      {focus.place.hours && <p>운영 안내 · {focus.place.hours}</p>}{focus.place.reservation && <p>입장 안내 · {guideText(focus.place.reservation)}</p>}</div>
  </article><section className="paper trip-panel"><h3>가볍게 보는 순서</h3>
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
      {!day.mode_summary && i < day.stops.length - 1 && day.free_minutes > 0 && <aside className="balance-free"><Icon name="leaf" size={17}/><div><b>이전 계획의 여유 시간 제안 · {Math.floor(day.free_minutes / gaps)}분</b><p>실제 이동·대기시간은 다시 확인해 주세요.</p></div></aside>}
    </div>)}<Nearby day={day}/></div>
}

function TravelLeg({ leg }) {
  if (!leg) return null
  return <div className="trip-leg"><Icon name="arrow" size={15}/><div><b>{modes[leg.mode] || '이동'} · {leg.status === 'route_estimate' ? '경로 추정 ' + range(leg.min_minutes, leg.max_minutes) : '소요 시간 미확인'}</b>
    {leg.basis && <p>{leg.basis}</p>}</div>{leg.directions_url && <SourceLink url={leg.directions_url}>길찾기</SourceLink>}</div>
}

// [추가 개념] 서버가 계산한 범위와 근거를 그대로 읽는다. 모르는 이동시간을 브라우저의 고정 분으로 채우지 않는다.
function DetailedGuide({ day, course }) {
  const cost = day.cost || course.cost
  const routed = day.legs.some(leg => leg.status === 'route_estimate')
  return <section className="detailed-guide" data-guide="J"><h2>상세 일정표</h2>
    <div className="trip-stats"><div><span>출발 기준</span><b>{day.start_time || (day.day_index === 1 && course.start_time) || '시각 미정'}</b></div>
      <div><span>예상 소요</span><b>{day.elapsed_max_minutes == null ? '상한 미확인' : range(day.elapsed_min_minutes, day.elapsed_max_minutes)}</b>
        {day.elapsed_max_minutes == null && day.elapsed_min_minutes > 0 && <small>최소 {day.elapsed_min_minutes}분</small>}</div>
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
    {routed && <RouteAttribution/>}
  </section>
}

function RouteAttribution() {
  return <p className="trip-attribution"><SourceLink url="https://www.openstreetmap.org/copyright">© OpenStreetMap 기여자</SourceLink> · <SourceLink url="https://www.openstreetmap.org/fixthemap">지도 수정</SourceLink> · <SourceLink url="https://routing.openstreetmap.de/about.html">경로 FOSSGIS</SourceLink></p>
}

// 232의 요청 순번은 장소 개수와 다를 수 있다. 비어 있는 칸을 다음 장소로 당기지 않는다.
// 실제 방문 ID가 있는 곳에만 지도·방문 기록을 연결한다. 숙소와 경유지는 서로 독립적이다.
export function RouteSteps({day, style, en=false}) {
  const places = new Map(day.stops.map(stop=>[stop.place.id, stop]))
  return <ol className="ordered-visits" data-guide={style}>
    {day.route_steps.map((row,i)=>{
      const stop = row.status==='planned' ? places.get(row.place_id) : null
      return <li key={i} data-stage={row.kind} data-stop-id={stop?.place.id}>
        <span className="visit-number">{i+1}</span>
        <div><strong>{en && row.label_en || row.label}</strong>{' '}
          {stop ? <PlaceName place={stop.place} en={en}/> :
            <b className="unresolved">{en?'Unconfirmed':'미확정'}</b>}
          {(!stop || style && style!=='P') && row.reason && <p>{en && row.reason_en || row.reason}</p>}
          {stop && style && <><PlacePhoto hasLinks place={stop.place}/><StopStory stop={stop} en={en}/></>}
          {stop && style==='J' && <p>{stop.place.address} {stop.place.check_in && (' · 공개 입실 안내 '+stop.place.check_in)}</p>}
        </div>
      </li>
    })}
    {style==='J' && <li className="route-reminder">{en?'Check travel times, hours and costs before leaving.':'단계별 이동 시간·운영 시간·비용을 방문 전에 확인해 주세요.'}</li>}
  </ol>
}

// 호텔은 첫날 방문 한 건으로 기록한다. 숙소 ID가 없는 과거 숙박 전용 계획만 첫 장소로 복원한다.
function StayGuide({ day, style, hotel, checks, fit }) {
  if (!hotel) return <p>저장한 숙소를 확인할 수 없어요. 예약 내역을 확인해 주세요.</p>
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

const dayName = (day,en) => en ? 'Day '+day.day_index : day.day_index+'일차'
const placeName = (place,en) => en && place.name_en || place.name_ko
const minuteText = (n,en) => Number.isFinite(n) ? n+(en?' min':'분') : en?'Unknown':'미확인'
const distanceText = (m,en) => !Number.isFinite(m) ? (en?'Unknown':'미확인') :
  m < 1000 ? Math.round(m)+' m' : (m/1000).toFixed(2)+' km'

// 245의 고정 안내만 번역한다. 원문에 장소명·충돌 시각이 들어가면 그 근거를 그대로 남긴다.
const modeEnglish = {
  '마지막 숙소 복귀까지 포함해요. 심야 통행·교통편과 재입실 가능 여부는 확인해 주세요.':'Includes the return to your stay. Check late-night transport and re-entry.',
  '운영·입장 시각이 미확인인 방문지가 있어요. 실제 방문 전 확인해 주세요.':'Check opening and admission times before you go. Some are unverified.',
  '보행 시간은 직선거리의 1.35배를 분당 65m로 걷는다고 가정했어요. 실측 경로가 아니에요.':'Walking estimate based on 1.35 × straight-line distance at 65 m/min. Actual routes may differ.',
  '이동시간 미확인 구간이 있어 남는 시간을 확정하지 않았어요. 출발 전에 경로를 확인해 주세요.':'Free time is uncertain because part of the journey time is unknown. Check the route before leaving.',
  '직접 비워 둔 날이에요. 사용 가능한 시간 범위는 정해지지 않았어요.':'Left open at your request. The available hours are unspecified.',
  '순서가 정해졌거나 방문 근거가 부족해 기존 일정을 유지해요. 여유 시간은 미산정이에요.':'The order is fixed or details are limited. Stops are unchanged and free time is unknown.',
  '이전 일정의 필수·선택 구분이 없어 방문을 그대로 유지해요.':'This older plan does not mark optional stops. All visits are retained.',
  '필수 일정과 선택 가능한 장소 수에 따라 스타일별 방문 수가 같을 수 있어요.':'Fixed visits and limited alternatives may leave the same number of stops in each style.',
  '이동·체류·운영 제약 때문에 일부 선택 방문은 함께 넣기 어려워요.':'Some optional stops do not fit within travel, visit or opening hours.',
  '출발·종료 범위가 없어 기존 방문을 유지해요. 시작과 종료 시각을 정하면 자유시간을 계산할 수 있어요.':'The time window is missing. Set start and end times to estimate free time.',
  '체류시간을 확인할 수 없어 임의로 줄이거나 다른 방문을 더하지 않았어요.':'Visit lengths are unknown. No stops have been shortened or added.',
  '출발·종료 시각이 미정이라 공개 영업시간과 이동·체류 예상으로 편성한 제안이에요.':'Without fixed start and end times, the proposal uses published hours and estimated travel and visit times.',
  '편성을 위한 제안 시간 · 평균 이용시간 미확인':'Planning allowance · average visit length unknown',
  '지정한 체류시간':'Your requested visit length',
  '호텔 체크인':'Hotel check-in', '호텔 체크아웃':'Hotel check-out', '둘째 밤 숙소':'Second night',
  '오후 한 곳':'Afternoon stop', '아침 겸 점심':'Brunch', '저녁 식사':'Dinner',
  '음악과 춤':'Music and dancing', '밤 활동':'Night out', '가벼운 아침':'Morning outing', '점심 식사':'Lunch',
  '쉬어 가기':'Take a break', '늦은 시작':'Late start', '필수 대기':'Required wait', '야간 이동':'Late-night travel',
}
const localText = (text,en) => en && modeEnglish[text] || text

// 사용자가 선택한 날짜의 수치와 미리보기 전후의 실제 방문 ID를 비교한다.
// 0분과 미산정을 구별하고, 확인 가능한 일부 구간의 합은 전체 시간으로 표시하지 않는다.
function ModeMetrics({ stats, count, en }) {
  if (!stats) return <p className="subtle">{en?'Time totals unavailable for this plan.':'이 계획에는 저장된 시간 합계가 없어요.'}</p>
  const time = key => minuteText(stats[key],en)
  const total = key => <>{time(key)}{stats[key]==null && stats['known_'+key]>0 &&
    <small>{en?'Known segments ':'산정 구간 '}{time('known_'+key)}</small>}</>
  const status = { conflict:en?'Schedule conflict':'일정 충돌', unknown:en?'Partially verified':'일부 미확인',
    estimated:en?'Estimates included':'추정 포함', confirmed:en?'Calculated':'계산 완료' }
  return <>
    <dl className="mode-stats">
      <div><dt><Icon name="pin" size={17}/>{en?'Visits':'방문 장소'}</dt><dd>{count}{!en && '곳'}</dd></div>
      <div><dt><Icon name="leaf" size={17}/>{en?'Free time':'자유시간'}</dt><dd>{total('free_min')}</dd></div>
      <div><dt><Icon name="clock" size={17}/>{en?'Longest break':'가장 긴 자유시간'}</dt><dd>{total('longest_free_min')}</dd></div>
      <div><dt><Icon name="compass" size={17}/>{en?'Travel estimate':'예상 이동'}</dt><dd>{total('travel_min')}</dd></div>
    </dl>
    <details className="mode-breakdown">
      <summary>{en?'Time and distance':'시간과 거리 내역'} · {status[stats.status] || (en?'Please check':'확인 필요')}</summary>
      <dl className="mode-stats">
        <div><dt>{en?'Time window':'일정 범위'}</dt><dd>{time('window_min')}</dd></div>
        <div><dt>{en?'On site':'체류'}</dt><dd>{time('visit_min')}</dd></div>
        <div><dt>{en?'Waiting':'필수 대기'}</dt><dd>{time('wait_min')}</dd></div>
        <div><dt>{en?'Transfer buffer':'이동 완충'}</dt><dd>{time('buffer_min')}</dd></div>
        <div><dt>{en?'Scheduled rest':'별도 휴식'}</dt><dd>{time('rest_min')}</dd></div>
        <div><dt>{en?'Route distance':'경로 거리'}</dt><dd>{distanceText(stats.travel_m,en)}
          {stats.travel_m==null && stats.known_travel_m>0 && <small>{en?'Known segments ':'산정 구간 '}{distanceText(stats.known_travel_m,en)}</small>}</dd></div>
        <div><dt>{en?'Straight line':'직선거리 합계'}</dt><dd>{distanceText(stats.straight_m,en)}</dd></div>
      </dl>
      <p>{en?'Free time excludes travel, waits, buffers and scheduled rest. Check actual transport and opening hours before departure.':'이동·대기·완충·고정 휴식은 자유시간에서 제외해요. 실제 교통편과 운영 시간은 출발 전 다시 확인해 주세요.'}</p>
      <Notes entries={en && stats.notes_en || stats.notes?.map(note=>localText(note,en))}/>
    </details>
  </>
}

function ModeSummary({ course, en, index, setIndex, jump }) {
  const day = course.days[index] || course.days[0]
  const multi = course.days.length>1
  return <section className="mode-summary" aria-label={en?'Itinerary at a glance':'일정 한눈에 보기'}>
    {multi && <div className="mode-days" role="group" aria-label={en?'Compare one day':'날짜별 일정 비교'}>
      {course.days.map((d,i)=><button key={d.day_index} type="button" aria-pressed={day===d}
        onClick={()=>setIndex(i)}>{day===d && <Icon name="check" size={16}/>}{dayName(d,en)}</button>)}
      <button type="button" className="mode-scroll" onClick={jump}>
        {day.date && day.date+' · '}{en?'See day plan':'이날 일정 보기'} ↓
      </button>
    </div>}
    <ModeMetrics stats={day.mode_summary} count={day.stops.length} en={en}/>
    {multi && course.mode_summary && <details className="mode-trip">
      <summary>{en?'Entire trip':'전체 여행 합계'}</summary>
      <ModeMetrics stats={course.mode_summary} count={course.stop_ids.length} en={en}/>
    </details>}
  </section>
}

// 날짜를 넘긴 시각은 현지 방문 날짜를 남긴다. 알려지지 않은 다음 교통편은 분 단위로 추정하지 않는다.
export function SlotClock({ slot, en }) {
  if (!slot.from) return null
  const tomorrow = slot.next_day || slot.start_date && slot.end_date && slot.end_date!==slot.start_date
  const afterMidnight = tomorrow && slot.start_date && slot.start_date===slot.end_date
  return <span className="slot-clock">{afterMidnight && slot.start_date+' '}{slot.from}
    {slot.to && <> – {tomorrow && !afterMidnight && (slot.end_date || (en?'Next day':'다음 날'))+' '}{slot.to}</>}</span>
}

function DayNote({ slot, next, en, detail }) {
  const {leg, status} = slot
  const names = {
    rest: en?'Scheduled break':'휴식', limit: en?'Travel window':'시간 조건',
    check: en?'Please check':'확인 필요', missing: en?'Not scheduled':'미편성',
    wait: en?'Waiting':'필수 대기', buffer: en?'Transfer buffer':'이동 완충',
    free: en?'Free time':'자유시간', travel: en?'Travel':'이동',
  }
  const mode = leg && (en ? {walk:'Walk',transit:'Transit',drive:'Drive'} : modes)[leg.mode]
  const label = en && slot.label_en || localText(slot.label,en)
  const reason = en && slot.reason_en || slot.reason
  return <div className="day-note" data-status={status}>
    <b>{mode || names[status] || label}
      {leg ? <> · {leg.status==='route_estimate' ? (en?'Route estimate ':'경로 추정 ') :
        leg.status==='planning_estimate' ? (en?'Planning estimate ':'계획용 추정 ') : (en?'Travel time ':'이동시간 ')}
        {minuteText(leg.travel_min,en)}</> : Number.isFinite(slot.minutes) && ' · '+minuteText(slot.minutes,en)}</b>
    <SlotClock slot={slot} en={en}/>
    {label && label!==names[status] && label!==mode && <span>{label}</span>}
    {en && status==='free' && next && <span>Up next · {placeName(next.place,en)}</span>}
    {!leg && reason && reason!==label && <span>{reason}</span>}
    {leg && <>
      {Number.isFinite(leg.distance_m) ? <span>{en?'Route':'경로'} {distanceText(leg.distance_m,en)}</span> :
        Number.isFinite(leg.straight_m) && <span>{en?'Straight line':'직선'} {distanceText(leg.straight_m,en)}</span>}
      {detail && leg.basis && <details><summary>{en?'Travel basis':'이동 근거'}</summary><span>{en && leg.status==='planning_estimate' && leg.mode==='walk'
        ? 'Walking estimate · straight-line distance × 1.35 at 65 m/min' : en && leg.basis_en || leg.basis}</span></details>}
      <SourceLink url={leg.source_url}>{en?'Route source':'경로 출처'}</SourceLink>
      <SourceLink url={leg.directions_url}>{en?'Directions':'길찾기'}</SourceLink>
    </>}
  </div>
}

function OptionalStops({ day, en }) {
  if (!day.optional_stops?.length) return null
  return <details className="mode-options">
    <summary>{en?'Optional stops during free time':'자유시간에 들러볼 만한 곳'} · {day.optional_stops.length}</summary>
    <p>{en?'These ideas are outside the route and time totals. Check travel and opening hours first.':'방문 순서와 시간 합계에 포함하지 않은 후보예요. 이동과 운영 시간을 확인하고 선택하세요.'}</p>
    <ul>{day.optional_stops.map(({place})=><li key={place.id}><PlaceName place={place} en={en}/></li>)}</ul>
  </details>
}

// [PnJ 적용] 241·245가 편성한 한 날짜의 일정이다. 배정된 장소 ID로만 카드와 사진을 연결한다.
// 경로 추정이 없는 구간의 직선거리를 소요 시간으로 바꾸지 않고, 자정 뒤 종료일도 유지한다.
function DayPlan({ day, style, en }) {
  const visitById = new Map(day.stops.map(s=>[s.place.id,s]))
  const detail = style==='J'
  return <div data-guide={style} className="day-plan">
    {day.allocation==='requested' && <p className="paper trip-panel">{en?'Left free at your request.':'요청하신 자유 일정이에요.'}</p>}
    {day.mode_summary && style==='P&J' && <b>{en?'Free time':'자유 시간'} · {minuteText(day.mode_summary.free_min,en)}</b>}
    {day.mode_summary && detail && <b>{en?'Transfer buffer':'이동 여유'} · {minuteText(day.mode_summary.buffer_min,en)}</b>}
    {day.from_lodging && <p className="subtle">{en?'Leaving from':'출발 숙소'} · {day.from_lodging}</p>}
    {day.slots.map((slot,i)=>{
      const stop = slot.status==='visit' && visitById.get(slot.id)
      if (!stop) return <DayNote key={i} slot={slot} en={en} detail={detail}
        next={slot.status==='free' && visitById.get(day.slots.slice(i+1).find(s=>s.status==='visit')?.id)}/>
      const { place } = stop
      const hotel = day.lodging_request?.place_id===place.id
      return <article className={'paper day-visit'+(style==='P&J'?' balance-block':'')} key={'stop-'+slot.id} data-stop-id={slot.id}>
        <PlacePhoto place={place} hasLinks en={en}/>
        <div>
          <div className="trip-brow">{en && slot.label_en || localText(slot.label,en)}
            {(slot.required || stop.required) && <span>{en?'Core stop':'핵심 방문'}</span>}
            {slot.from && !detail && <span>{stop.fixed_time?(en?'Fixed':'고정'):(en?'Proposed':'제안')} <SlotClock slot={slot} en={en}/></span>}
            {Number.isFinite(slot.minutes) && <span>{en?'Stay':'체류'} {minuteText(slot.minutes,en)}</span>}
          </div>
          <h3><PlaceName place={place} en={en}/></h3>
          {(en?slot.reason_en:slot.reason) && <p className="day-why">{en?slot.reason_en:slot.reason}</p>}
          <StopStory stop={stop} en={en}/>
          {detail && <dl className="trip-facts">
            <div><dt>{en?'Visit starts':'방문 시작'} · {stop.fixed_time?(en?'Fixed':'고정'):(en?'Proposed':'제안')}</dt>
              <dd>{slot.start_date} {slot.from || (en?'Unknown':'미확인')}</dd></div>
            <div><dt>{en?'Expected departure':'출발 예상'}</dt>
              <dd>{slot.end_date || (slot.next_day && (en?'Next day':'다음 날'))} {slot.to || (en?'Unknown':'미확인')}</dd></div>
          </dl>}
          {detail && <details className="visit-facts"><summary>{en?'Hours, fees & sources':'운영·비용·출처'}</summary><dl className="trip-facts">
            <div><dt>{en?'Hours and closures':'운영·휴무'}</dt>
              <dd>{stop.hours || place.hours || (en?'Unknown':'미확인')}{place.closed && <small>{place.closed}</small>}</dd></div>
            <div><dt>{en?'Admission and booking':'예약·입장'}</dt>
              <dd>{stop.fixed_time || guideText(place.reservation) || (en?'Unknown':'미확인')}</dd></div>
            <div><dt>{en?'Base fee':'기본 이용요금'}</dt><dd>{Number.isFinite(stop.fee_won)? stop.fee_won.toLocaleString('ko-KR')+(en?' KRW':'원'):(en?'Unknown':'미확인')}
              {stop.fee_source_url && stop.fee_source_url!==stop.detail_source_url && <small><SourceLink url={stop.fee_source_url}>{en?'Fee source':'요금 안내 출처'}</SourceLink></small>}</dd></div>
            <div><dt>{en?'Stay basis':'체류 근거'}</dt><dd>{en && slot.basis_en || localText(slot.basis || stop.stay?.basis,en) || (en?'Unknown':'미확인')}</dd></div>
          </dl><Notes entries={stop.checks}/>
            <SourceLink url={stop.detail_source_url || place.source_url}>{en?'Source':'정보 출처'}</SourceLink></details>}
          {detail && !day.mode_summary && Number.isFinite(slot.km) && <p>{en?'From previous stop, straight line':'직전 장소에서 직선'} {slot.km} km</p>}
          {hotel ? <p className="visit-caution">{en?'Confirm the suggested check-in time with the property.':'제안한 시각에 입실할 수 있는지 숙소에 확인해 주세요.'}</p>
            : !slot.hours_checked && <p className="visit-caution">{en?'Opening hours unverified':'해당 시간의 운영 여부는 미확인이에요.'}</p>}
        </div>
      </article>
    })}
    <OptionalStops day={day} en={en}/>
    {day.legs?.some(leg=>leg.status==='route_estimate') && <RouteAttribution/>}
  </div>
}

function NightPlan({ day, en }) {
  const stay = day.lodging_request
  const hotel = day.stops.find(s=>s.place.id===stay.place_id)?.place
  // 244가 같은 호텔 연박을 명시한 경우에만 2박이다. 다른 숙소의 거리·퇴실일은 첫 호텔에서 복사하지 않는다.
  const duration = stay.nights===2 ? (en?'Two-night option':'2박 후보') : (en?'One-night option':'1박 후보')
  return <aside className="paper trip-panel night-plan" aria-label={en?'Accommodation request':'숙박 희망'}>
    {hotel ? <>
      <h3>{duration} · {placeName(hotel,en)}</h3>
      {stay.night && <p>{stay.night}{stay.checkout && ' ~ '+stay.checkout} · {en?'Not booked':'예약 미확정'}</p>}
      {Number.isFinite(stay.km)
        ? <p>{en?'Straight line to the main activity':'핵심 활동 장소와 직선'} {stay.km} km · {en?'Confirm late re-entry and transport':'심야 재입실과 교통편 확인 필요'}</p>
        : <p>{en?'Distance to the main activity is unknown. Check transport and time for your bags.':'핵심 활동 장소와의 거리는 미확인이에요. 교통편과 짐을 옮길 시간을 확인해 주세요.'}</p>}
      {stay.nights===2 && <p>{en?'Confirm both nights and the final check-out time.':'연박 가능 여부와 마지막 날 퇴실 시각을 확인해 주세요.'}</p>}
    </> : <h3>{en?'Nearby stay requested':'이날 밤 · 근처 '+stay.kind+' 숙박 희망'}</h3>}
    <p>{en?'Check rooms, price, travel time and check-in hours before booking.':'예약 전 빈방과 요금, 실제 이동 시간과 입실 가능 시각을 확인해 주세요.'}</p>
  </aside>
}

// 과거 free_day에는 배정 실패도 섞여 있어 사용자가 비워 달라고 했다는 증거가 아니다.
// 원본과 방문 기록은 그대로 두고, 출처를 구분하지 못하는 옛 표시만 재조회에서 교정한다.
function savedView(course) {
  const gaps = course.days.filter(d=>d.free_day && !d.allocation && !d.stops.length).map(d=>d.day_index)
  if (!gaps.length) return course
  return {...course,request_evidence:course.request_evidence?.map(r=>
    gaps.includes(r.day) && r.label==='자유 시간' ?
      {...r,status:'check',priority:true,label:'일정 미정',label_en:'Unscheduled',
        detail:'방문 배정 기록이 없어요. 자유 일정 요청 여부는 확인되지 않았어요.',
        detail_en:'No visit is recorded. A request for a free day is unverified.'} : r)}
}

// 저장 전 후보와 저장 여행 모두 같은 일차·약도·대화 컴포넌트를 쓴다.
// 후보는 확정한 임시 변경만 상위 목록에 돌려주고, 밀도를 읽는 작업으로는 저장하지 않는다.
export function TripGuide({ id, lang, onLanguage, onReturn, created, offer, initialChange, onAmend, onSave, saving, saveError }) {
  const [amend,setAmend]=useState(null)
  const [celebrate, setCelebrate] = useState(created)
  const asOption = course => ({
    course, id:course.option_id, style:course.style || initialStyle,
    progress:{visits:{}, revision:0, status:'planned'}
  })
  const [plan, setPlan] = useState(()=>offer ? asOption(offer) : null)
  const [pending, setPending] = useState('')
  const [dayIndex, setDayIndex] = useState(()=>Math.max(0,(initialChange?.day||1)-1))
  const [applied,setApplied]=useState(initialChange)
  const request = useRef(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState('')
  const [reload, setReload] = useState(0)
  const path = '/plans/' + encodeURIComponent(id)
  const schedule = useRef(null)
  const en = lang === 'en'
  function jump() {
    const destination = schedule.current?.children[dayIndex] || schedule.current
    destination?.focus({preventScroll:true})
    destination?.scrollIntoView({block:'start'})
  }
  const navigation = <nav className="guide-nav" aria-label={en ? 'Trip navigation' : '여행 화면 이동'}>
    {onReturn && <button className="text-button" type="button" disabled={!!saving} onClick={onReturn}><Icon name="back" size={16}/>{en?'Results':'추천 결과로'}</button>}
    <a className="back-link" href="#plans"><Icon name={onReturn?'book':'back'} size={16}/>{en?'Saved trips':'저장한 여행'}</a>
    {onLanguage && <button className="text-button proof-language" type="button" onClick={()=>onLanguage(en?'ko':'en')}>{en?'한국어':'English'}</button>}
  </nav>
  useEffect(() => {
    let active = true
    if (!offer) api(path).then(data => { if (active) { setPlan(data); setError('') } })
      .catch(problem => { if (active) setError(problem.message) })
    return () => {
      active = false
      request.current?.abort()
    }
  }, [path, reload, offer])
  // 같은 여행의 기준 일정을 서버가 다시 편성한다. 느린 이전 밀도 응답은 폐기한다.
  async function compare(style) {
    if (busy || saving || style===pending) return
    request.current?.abort()
    setCelebrate(false); setConfirm(''); setError('')
    if (style===plan.style) { setPending(''); return }
    const controller = new window.AbortController()
    request.current = controller
    const {signal} = controller
    setPending(style)
    try {
      const url = offer ? '/travel/options/'+encodeURIComponent(plan.id)+'/density' : path+'/preview'
      const data = await api(url,'POST',{style},signal)
      if (signal.aborted) return
      const view = offer ? asOption(data) : data
      if (!view?.course || view.style!==style || view.id!==plan.id) {
        throw new Error(en?'Check the trip and try again.':'다시 여행을 열고 시도해 주세요.')
      }
      setPlan(view)
    } catch (problem) {
      if (!signal.aborted) setError(problem.message)
    } finally {
      if (!signal.aborted) setPending('')
    }
  }
  // 저장은 사용자 확인 뒤 한 번만 요청한다. 다른 탭에서 방문했거나 계획이 바뀌면 최신 저장본을 다시 읽는다.
  async function changeProgress(action) {
    if (busy || pending || offer) return
    setCelebrate(false)
    setBusy(true); setError(''); setConfirm('')
    try {
      const saved = await api(path+'/progress', 'PATCH', {action, revision:plan.progress.revision, style:plan.style})
      setPlan(saved)
    }
    catch (problem) {
      if (problem.status === 409) {
        try { setPlan(await api(path)) } catch (refreshError) { setError(refreshError.message); return }
      }
      setError(problem.message)
    } finally { setBusy(false) }
  }
  // 대화창 닫기와 브라우저의 이전 스크롤 복원이 끝난 뒤 변경된 첫날의 약도로 이동한다.
  useEffect(()=>{
    if(!applied)return
    const section=schedule.current?.querySelector('[data-jump="day-'+applied.day+'"]')
    if(!section)return
    const item=Array.from(section.querySelectorAll('[data-stop-id]')).find(el=>applied.after && el.textContent.includes(applied.after))
    if(item)item.dataset.changed='true'
    let frame
    const focus=()=>{
      window.cancelAnimationFrame(frame)
      frame=window.requestAnimationFrame(()=>{
        section.focus({preventScroll:true})
        section.scrollIntoView({block:'start',behavior:'instant'})
      })
    }
    focus()
    if(window.history.state?.pnjEditing)window.addEventListener('popstate',focus,{once:true})
    const timer=window.setTimeout(()=>setApplied(null),4700)
    return ()=>{
      if(item)delete item.dataset.changed
      window.removeEventListener('popstate',focus)
      window.cancelAnimationFrame(frame)
      window.clearTimeout(timer)
    }
  },[applied])
  if (!plan) return <main className="main-pad trip-loading">{navigation}
    {error && <PlaceStatus/>}{error ? <p className="error" role="alert">{error} <button className="text-button" onClick={() => setReload(n => n + 1)}>{en?'Retry':'다시 읽기'}</button></p> : <TripGroup variant="compact">{en?'Loading your itinerary…':'여행 계획을 펼치는 중…'}</TripGroup>}</main>
  const { progress,style } = plan
  const course = savedView(plan.course)
  const conflicting = course.mode_summary?.status==='conflict' || course.days.some(d=>d.mode_summary?.status==='conflict')
  const stops = stopsOf(course)
  const next = stops.find(stop => progress.visits[stop.place.id] === 'pending')
  // 상세 일정에는 모든 방문을 표시하고 상단에 반복되는 긴 목록만 접어 둔다.
  const order = !course.daily_story && course.kind!=='sequence' && stops.some(s => !course.concept?.includes(s.place.name_ko)) &&
    <p className="trip-stop-line">{namesOf(course,en)}</p>
  const important = importantChecks(course)
  const extraNotes = [...(course.reasons||[]), ...(course.checks||[]), ...course.days.flatMap(day => day.checks||[])]
    .filter(text => text && !important.includes(text))
  const completed = Object.values(progress.visits).filter(value => value === 'visited').length
  const activeDay=course.days[dayIndex]?.day_index||1
  // 저장 직후에도 날짜를 직접 고르면 그날의 안내와 여행 기록을 다시 보여 준다.
  function selectDay(index) {
    if (!course.days[index]) return
    setCelebrate(false)
    setDayIndex(index)
  }
  const unavailable=busy || !!pending || !!saving || progress.status==='finished'
  const openTalk=(day=activeDay)=>setAmend({day})
  return <main className="main-pad trip-page trip-guide">
    <TripShortcuts onDaily={()=>setAmend({daily:true})} en={en} days={course.days.map(day=>day.day_index)}
      activeDay={course.days[dayIndex]?.day_index} busy={unavailable} onAmend={()=>openTalk()}
      onDay={day=>selectDay(course.days.findIndex(d=>d.day_index===day))}/>
     {navigation}
    <header data-jump="courses" tabIndex={-1} className="guide-heading-block">
      <CompanionButton scope={offer?'candidate:'+id:'plan:'+plan.id} en={en}
        plan={offer?undefined:plan} options={offer?[course]:undefined} open={amend}
        disabled={unavailable} onOpen={copy=>setAmend({day:activeDay,copy})} close={()=>setAmend(null)} success={celebrate&&!error&&!saveError&&!amend}
        expression={error || saveError ? 'sorry' : conflicting ? 'check' : 'profile'}
        refresh={updated=>{setPlan(updated);setCelebrate(false);setError('');setConfirm('')}}
        commit={({plan:updated,option},index,change)=>{
          setDayIndex((updated?.course||option).days.findIndex(d=>d.day_index===change.day))
          setApplied(change)
          if (offer) {setPlan(asOption(option));onAmend(option)}
          else {setPlan(updated);setCelebrate(true)}
          setConfirm('');setError('')
        }}/>
      <p className="trip-brow"><span className="saved-mark"><Icon name={offer?'book':'check'} size={16}/>{offer ? (en?'Trip option':'추천 코스') :
        celebrate && !error ? (en?'Saved · Find it in My page':'저장 완료 · 마이페이지에서 다시 볼 수 있어요') : (en?'Saved trip':'저장한 여행')}</span>
        {course.alternative && <b>{en?'Alternative route':'대안 코스'}{course.stay_unconfirmed && (en?' · Stay unconfirmed':' · 숙소 미정')}</b>}
        {course.rank>0 && <b>{en?'Rank '+course.rank:'추천 '+course.rank+'순위'}</b>}
        {en ? course.stop_ids.length+' stops' : course.kind === 'stay' ? '숙박 중심' + (course.days.length > 1 ? ' · ' + (course.days.length - 1) + '박 ' + course.days.length + '일' : '') :
        kindText(course) + ' · ' + course.stop_ids.length + '곳'} {course.date && <span className="mode-range">{course.date}
        {course.days.length > 1 && course.days.at(-1).date && ' ~ ' + course.days.at(-1).date}</span>}</p>
      <h1>{course.concept}</h1>
      {course.daily_story ? <details className="trip-why"><summary>{en?'Why this trip':'추천 이유'}</summary><p className="trip-stop-line">{course.daily_story}</p></details>
        : order && stops.length >= 3 ? <details className="trip-why quiet-details"><summary>{en?'Stop order':'방문 순서'}</summary>{order}</details> : order}
      {course.kind==='sequence' && <p className="subtle">{course.match_reason}</p>}
    </header>
    <div className="plan-mode" aria-busy={Boolean(pending)}>
    {(!celebrate || error) && <TripPresenter purpose="guide" expression={offer?'plan':dayIndex ? 'direction' : undefined}/>}
    <div className="guide-views">
    <div className="style-switch" role="group" aria-label={en?'Trip style':'여행 스타일'}>{Object.entries(styles).map(([key, label]) =>
        <button key={key} type="button" aria-label={key} aria-describedby={'view-'+key} aria-pressed={style === key} disabled={busy || !!saving}
        onClick={() => { if (style !== key || pending) compare(key) }}>
        <Icon name={style===key?'check':label.icon} size={18}/><strong>{key}</strong><span id={'view-'+key}>{en?label.en:label.name}</span></button>)}</div>
      <div className="style-hint" role="status">
        <b>{en ? styles[style].hint : styles[style].guide}</b>
        {pending && <span>{en?'Updating itinerary · ':'일정 계산 중 · '}{pending}…</span>}
        {offer && <button className="btn primary save-option" type="button" disabled={unavailable || conflicting}
          onClick={()=>onSave(plan.id,initialStyle)}>{saving?(en?'Saving…':'저장 중…'):(en?'Save this trip':'이 여행 저장')}</button>}
      </div>
      {/* 조건을 펼쳐 읽은 뒤에도 일정으로 바로 이동할 수 있다. */}
      {course.request_evidence?.length > 0 && <button className="text-button schedule-jump" type="button" onClick={jump}>{en?'View itinerary':'일정 바로 보기'} ↓</button>}
    </div>
    </div>
    {(error || saveError) && <p className="error" role="alert">{error || saveError}</p>}
    {conflicting && <p role="alert">{en?'The available time conflicts with a fixed stop. Check your schedule.':'고정 일정과 시간이 맞지 않아요. 방문 시간을 확인해 주세요.'}</p>}
    {course.mode_summary && <ModeSummary course={course} en={en}
      index={dayIndex} setIndex={selectDay} jump={jump}/>}
    <MealNotice meal={course.meal_request} en={en}/>
    <FixedNotes course={course} en={en}/>
    <TripHint course={course} day={course.days[dayIndex]||course.days[0]} checks={important}/>
    {course.request_evidence?.length>0 && <details key={id} className="all-conditions">
      <summary>{en?'Your requests':'말씀하신 조건'}</summary>
      <RequestEvidence course={course} lang={lang} hasLinks expanded titled={false}/>
    </details>}
    <div className="guide-columns">
    <div className="guide-schedule" ref={schedule} tabIndex={-1}>
    {course.days.map((day,i) => <section key={day.day_index} data-jump={'day-'+day.day_index} aria-label={dayName(day,en)} tabIndex={-1}>
      {course.days.length > 1 && <h2 className="guide-day"><span>{dayName(day,en)}</span> {day.date}</h2>}
      {applied?.day===day.day_index && <div className="trip-updated" role="status">
        <Icon name="check" size={18}/>{offer ? (en?'Option updated':'추천안 반영') : (en?'Saved':'수정 완료')} · {applied.detail}
      </div>}
      <CourseMap planId={id} day={day} course={course} style={style} en={en} selected={dayIndex===i}/>
      {Array.isArray(day.slots) ? <DayPlan day={day} style={style} en={en}/> : day.route_steps ? <>
        <RouteSteps day={day} style={style} en={en}/>
        {day.stay?.items.length>0 && <p className="subtle">{en?'At your stay':'숙소에서'} · {day.stay.items.join(' → ')}</p>}
      </> :
        day.stay ? <StayGuide day={day} style={style} hotel={(day.stay.id ? stops.find(s=>s.place.id===day.stay.id) : course.kind==='stay' && stops[0])?.place} checks={course.checks} fit={course.request_evidence?.length ? null : course.personalization}/> :
        !day.stops.length ? <p className="paper trip-panel">{day.allocation==='requested'?(en?'Left free at your request.':'요청하신 자유 일정이에요.'):(en?'No stops scheduled yet.':'일정 미정 · 배정된 방문 장소가 없어요.')}</p> :
        style === 'P' ? <FreeGuide day={day} progress={progress} nextId={next?.place.id}/> : style === 'P&J' ? <BalancedGuide day={day}/> : <DetailedGuide day={day} course={course}/>}
      {day.lodging_request && <NightPlan day={day} en={en}/>}
    </section>)}
    </div></div>
    {!offer && <section className="paper trip-progress">
      {progress.status==='planned' && !error && !celebrate &&
        <TripPresenter purpose="letsgo" expression={dayIndex ? 'departure' : undefined}/>}
      <div><h2>{en?'Trip log':'여행 기록'}</h2><p>{(en?statusEnglish:statusText)[progress.status]} · {en?'Visited':'방문 완료'} {completed}/{course.stop_ids.length}{!en && '곳'}</p></div>
      {progress.status !== 'finished' && <div>{next && <p>{en?'Next stop':'이번 방문'} · <b>{placeName(next.place,en)}</b></p>}
        {confirm ? <div className="trip-confirm"><p>{confirm === 'finish' ? (en?'Finish your trip here?':'여기서 여행을 마무리할까요?') :
          (en?'Skip '+placeName(next.place,en)+'?':next?.place.name_ko + ' 방문을 건너뛸까요?')}</p>
          <button className="btn primary" disabled={unavailable} onClick={() => changeProgress(confirm)}>{en?'Confirm':'확인'}</button> <button className="btn secondary" disabled={unavailable} onClick={() => setConfirm('')}>{en?'Cancel':'취소'}</button></div>
          : <div className="action-row">{next && <button className="btn primary" disabled={unavailable} onClick={() => changeProgress('next')}>{en?'Mark visited':'방문 완료'}</button>}
            {next && !next.fixed_time && <button className="btn secondary" disabled={unavailable} onClick={() => setConfirm('skip')}>{en?'Skip this stop':'이 장소 건너뛰기'}</button>}
            <button className="text-button" disabled={unavailable} onClick={() => setConfirm('finish')}>{en?'Finish trip':'여행 마무리'}</button></div>}</div>}
    </section>}
    {extraNotes.length > 0 && <details className="trip-details"><summary>{en?'Why this trip and what to check':'추천 이유와 방문 전 확인사항'}</summary><Notes entries={extraNotes}/></details>}
  </main>
}
