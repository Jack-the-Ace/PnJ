// 역할: 공개 장소 또는 선택한 코스 → 사진 속 장소와 일치하는 검색 링크·출처. 수업 09/01 35~56행의 자료 확인 흐름.
// [추가 개념] React의 이미지 오류 이벤트로 사진 영역만 바꾼다. 추천 카드 선택과 계획은 유지한다.
import { createContext, useContext, useState } from 'react'
import { anchorStop, guideText, imagesFor, illustrationFor, theme } from './182_trip_story.js'

function external(link) {
  return typeof link === 'string' && /^https:\/\/[^/\s]+\/?/i.test(link) ? link : undefined
}

// 공공데이터포털의 API 소개는 개별 시설 안내가 아니다. 지점 주소를 확인한 경우에만 보충한다.
const pages = {
  'kto:129703': ['공식 안내','https://www.museum.go.kr/MUSEUM/contents/M0103010000.do'],
  'kto:129792': ['공식 안내','https://sejongkorea.org/main/sub.html?pageCode=34'],
  'kto:129798': ['공공 안내','https://www.much.go.kr/cooperation/net/hjb.do'],
}

function pageFor(place) {
  if (external(place.operator_url)) return ['공식 안내', place.operator_url]
  if (pages[place.id]) return pages[place.id]
  return []
}

function destination(place) {
  const [label, url] = pageFor(place)
  if (url) return [label, url]
  const query = [place.name_ko, place.address || place.district || '서울'].join(' ')
  return ['네이버지도 검색', 'https://map.naver.com/p/search/' + encodeURIComponent(query)]
}

// 영어 표시에서도 같은 지점의 URL을 유지한다. 검색 결과와 시설 자체 안내를 구별한다.
function linkText(label, en) {
  if (!en) return label
  return label.includes('검색') ? 'Naver Map search' : label === '공식 안내' ? 'Official site' : 'Public information'
}

export function PlaceName({ place, en = false }) {
  const [label, href] = destination(place)
  return <a className="place-search" href={href} title={linkText(label,en)} target="_blank" rel="noreferrer"
    aria-label={(en && place.name_en || place.name_ko)+' '+linkText(label,en)+(en?' · new tab':' · 새 창')}><span>{en && place.name_en || place.name_ko}</span><span aria-hidden="true"> ↗</span></a>
}

export function PlaceLinks({ place, map, en = false }) {
  const [label, site] = destination(place)
  return <div className="place-links">
    <a href={site} target="_blank" rel="noreferrer">{linkText(label,en)} ↗</a>
    {external(map) && map !== site && <a href={map} target="_blank" rel="noreferrer">{en?'View map':'지도 보기'} ↗</a>}
  </div>
}

// [PnJ 적용] 실제 시설과 혼동하지 않도록 기하학적 그림과 '일러스트' 표기를 함께 둔다.
function Illustration({ place, en }) {
  const type = theme(place)
  const subject = {
    '호텔': place.id.length % 2 ? <>
      <path d="M0 25V-9Q0 -14 6 -14H64Q70 -14 70 -8V25M0 14H70M0 8Q3 0 9 0H61Q67 0 70 8M9 0V-6H31V0M40 0V-6H61V0"/>
      <path d="M48 -34A11 11 0 0 0 62 -21A11 11 0 0 1 48 -34Z"/>
    </> : <><path d="M0 8H66L56 -21H10Z M33 8V30 M13 31H53 M54 8V19"/><circle cx="54" cy="21" r="2"/></>,
    '맛과 향': <path d="M0 -4H55Q55 28 28 28T0 -4M54 0C80 -5 70 21 52 17M-6 31H62M17 -11Q12 -18 18 -26M33 -11Q27 -21 35 -28"/>,
    '문화 산책': <path d="M0 28H70M5 22H65M12 14V-5M27 14V-5M43 14V-5M58 14V-5M0 -12H70L35 -30Z"/>,
    '음악과 만남': <><path d="M19 16V-15L58 -27V5M19 -4L58 -16"/><ellipse cx="10" cy="20" rx="10" ry="6"/><ellipse cx="49" cy="9" rx="10" ry="6"/></>,
    '초록 산책': <path d="M2 16L18 -23L34 16ZM18 17V28M30 16L49 -31L67 16ZM49 17V28M0 28H70"/>,
  }
  return <div className="trip-art" data-theme={type} data-variant={place.id.length % 2}>
    <svg aria-hidden="true" viewBox="0 0 360 185" preserveAspectRatio="xMidYMid slice">
      <circle cx="242" cy="50" r="29" fill="#f8ce80"/>
      <path fill="currentColor" opacity=".19" d="M0 99Q57 32 175 110T360 60V185H0Z"/>
      <path fill="currentColor" opacity=".38" d="M0 112Q72 75 172 128Q211 150 360 105V185H0Z"/>
      <path fill="currentColor" opacity=".77" d="M0 128Q53 165 182 130T360 144V185H0Z"/>
      <g stroke="currentColor" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" fill="none" transform="translate(139 73)">
        {subject[type] || <path d="M0 24L5 -20L26 -10L47 -20L67 -10L62 31L45 21L24 31ZM26 -10L24 31M47 -20L45 21"/>}
      </g>
    </svg>
    <span>{en?'Image unavailable':'이미지를 표시할 수 없어요'}</span>
  </div>
}

// 055·063과 저장한 일정에서도 앱의 표시 언어를 공유한다. 장소 원본과 저장 정보에는 쓰지 않는다.
const English = createContext(false)
export function PlaceLanguage({ lang, children }) {
  return <English.Provider value={lang==='en'}>{children}</English.Provider>
}

const common = illustrationFor('디폴트')
const placeholder = {id:'', category:''}

// API 대기·오류에서는 장소가 확정되지 않았다. 지도나 시설 출처를 연결하지 않는다.
export function PlaceStatus() {
  const en = useContext(English)
  return <div className="place-status"><Frame place={placeholder} images={[]} en={en} priority/></div>
}

export function PlacePhoto({ place, priority = false, en, hasLinks = false }) {
  const language = useContext(English)
  if (!place) return <PlaceStatus/>
  const images = imagesFor(place)
  return <Frame key={JSON.stringify([place.id, ...images.map(x=>x.src)])} place={place} images={images}
    priority={priority} en={en ?? language} hasLinks={hasLinks}/>
}

// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합으로 출처와 장소를 묶고 중복 요청을 피한다.
// [PnJ 적용] 코스 표지에만 허용한다. 방문지별 설명이나 일정 사진은 계속 PlacePhoto로 해당 장소만 쓴다.
export function CoursePhoto({ course, en, priority = false, hasLinks = false }) {
  const language = useContext(English)
  const stops = course.days.flatMap(day=>day.stops)
  const main = anchorStop(stops)?.place
  if (!main) return <PlaceStatus/>
  const photos = new Map()
  let art
  // 핵심 장소의 모든 실사진이 실패한 뒤에만 같은 코스의 다른 방문지를 순서대로 시도한다.
  for (const place of new Set([main, ...stops.map(stop=>stop.place)])) {
    for (const item of imagesFor(place)) {
      if (item.credit && !photos.has(item.src)) photos.set(item.src, {...item, place})
      if (place===main && !item.credit) art = item
    }
  }
  const images = [...photos.values()]
  if (art) images.push(art)
  const key = JSON.stringify([main.id, ...images.map(item=>[item.place?.id, item.src])])
  return <Frame key={key} place={main} images={images} cover
    priority={priority} en={en ?? language} hasLinks={hasLinks}/>
}

// [추가 개념] 바닥의 공통 그림과 현재 후보 한 장만 요청한다. 디코딩 성공 전에는 출처도 바꾸지 않는다.
// 장소·주소가 바뀌면 Frame 자체가 교체되므로 이전 요청의 늦은 결과가 새 카드에 들어가지 않는다.
function Frame({ place: anchor, images, priority, en, hasLinks, cover = false }) {
  const [index, setIndex] = useState(0)
  const [ready, setReady] = useState(false)
  const [lost, setLost] = useState(!common)
  const image = images[index]
  // 사진이 준비된 순간에만 표시 이름·링크·출처를 그 사진의 방문지로 동시에 전환한다.
  const place = ready && image?.place ? image.place : anchor
  const [label, href] = place===placeholder ? ['',''] : destination(place)
  const shown = ready ? image : lost ? null : common
  const real = Boolean(shown?.credit)
  const name = en && place.name_en || place.name_ko
  const describe = item => item?.credit ? (en ? name+' photo' : name+' 사진') :
    (en ? item?.altEn || 'Image unavailable' : item?.alt || '이미지를 표시할 수 없어요')
  const stage = ready ? (real ? 'photo':'art') : image ? 'loading' : lost ? 'icon':'default'
  const loading = priority ? 'eager' : 'lazy'
  function advance() {
    setReady(false)
    setIndex(i=>i===index ? i+1 : i)
  }
  async function loaded(event) {
    const el = event.currentTarget
    try {
      await el.decode()
      if (el.isConnected) setReady(true)
    } catch {
      if (el.isConnected) advance()
    }
  }
  const layers = <>
    {!ready && (lost ? <Illustration place={place} en={en}/> :
      <img key="base" src={common.src} alt={describe(common)} loading={loading}
        decoding="async" onError={()=>setLost(true)}/>)}
    {image && <img key={image.src} src={image.src} data-id={image.place?.id ?? place.id} alt={describe(image)}
      aria-hidden={!ready} loading={loading} decoding="async" referrerPolicy="no-referrer"
      onLoad={loaded} onError={advance}/>}
  </>
  return <figure className="place-view" data-kind={real?'photo':'illustration'} data-anchor-id={anchor.id} data-id={place.id} data-stage={stage}>
    {href ? <a className="place-frame" href={href}
      aria-label={name+' · '+describe(shown)+' · '+linkText(label,en)+(en?' · new tab':' · 새 창')}
      target="_blank" rel="noreferrer">{layers}</a> : <div className="place-frame">{layers}</div>}
    <figcaption>{real ? <a href={shown.url} target="_blank" rel="noreferrer">{cover && !shown.credit.includes(name) && <strong>{name} · </strong>}{en?'Photo credit':'사진 출처'} · {shown.credit} · {shown.license} ↗</a> :
      // 마지막 대체 아이콘에는 이미 오류 문구가 있다. 코스 표지의 장소명만 남긴다.
      shown ? <span>{cover && <strong>{name} · </strong>}{describe(shown)}{en?' · Not an actual photo':' · 실제 사진이 아니에요'}</span> :
      cover && <strong>{name}</strong>}
      {!hasLinks && label.includes('검색') && <small>{linkText(label,en)} ↗</small>}</figcaption>
  </figure>
}

// 카드와 저장 안내 모두 당시 서버가 보낸 항목만 렌더링한다. 구버전 코스에 새 근거를 덧붙이지 않는다.
const statuses = {
  confirmed:['확인됨','Confirmed'], scheduled:['일정에 반영','Scheduled'],
  check:['확인 필요','Check first'], conflict:['충족 불가','Unavailable'],
}
// 표시용 명칭만 바꾸고 동행인·필수·회피와 조건 판정은 서버가 정한 그대로 남긴다.
function requestLabel(label) {
  return label.replace(/(^| · )(?:선호 · )?보행 최소$/, '$1많이 걷지 않는 일정')
    .replace(/(^| · )(?:선호 · )?조용한 환경$/, '$1조용한 곳')
    .replace(/^선호 · 실내$/, '실내 선호')
}

export function RequestEvidence({ course, lang, hasLinks = false, common, expanded = false, titled = true }) {
  const rows = course.request_evidence
  if (!rows?.length) return null
  const en = lang === 'en'
  const places = course.days.flatMap(d=>d.stops).map(s=>s.place)
  const main = rows.filter(r=>r.priority || r.status==='conflict')
  const rest = rows.filter(r=>!main.includes(r))
  main.push(...rest.splice(0,expanded ? rest.length : Math.max(0,5-main.length)))
  // [수업 기반] 01/01_basic.py 74~81행. 카드 안에서 같은 지점의 같은 출처는 한 번만 연결한다.
  // 사진과 장소명은 각각 클릭할 수 있다. 지도 검색을 조건 충족의 근거로 오해하지 않게 분리한다.
  const linked = new Set()
  function list(entries) {
    return <ul>{entries.map((r,i)=>{
      const p = places.find(p=>p.id===r.place_id)
      const [label,url] = p ? destination(p) : []
      const official = external(r.source_url) && !/data\.go\.kr|openapi|api\.visitkorea/.test(r.source_url)
      const link = official ? r.source_url : !hasLinks && url
      const key = JSON.stringify([r.place_id,link])
      const show = link && !linked.has(key)
      if (show) linked.add(key)
      // 지점 공식 안내가 곧 시설 근거인 경우 출처는 남기고 같은 주소로 가는 세 번째 안내는 생략한다.
      const sourceText = official ? (en?'Source':r.source || '출처') : label && linkText(label,en)
      return <li key={i} data-status={r.status}>
        <b>{statuses[r.status]?.[Number(en)]} </b><strong>{en?r.label_en:requestLabel(r.label)}</strong>
        {r.day && <small>{en?'Day '+r.day:r.day+'일차'}</small>}
        <p className={common?.has(JSON.stringify(r))?'shared-detail':undefined}>{en?r.detail_en:guideText(r.detail)}{show && (hasLinks && url===link ?
          <small>{en?'Source · '+linkText(label,en):sourceText}</small> :
          <> <a href={link} target="_blank" rel="noreferrer">{sourceText} ↗</a></>)}</p>
      </li>
    })}</ul>
  }
  return <div className={'request-proof'+(course.kind==='stay'?' facility':'')}>
    {titled && <h4>{en?'Your requests':'말씀하신 조건'}</h4>}
    {list(main)}
    {rest.length>0 && <details><summary>{en?'More requests ('+rest.length+')':'조건 '+rest.length+'개 더 보기'}</summary>{list(rest)}</details>}
  </div>
}
export function FacilityList({ fit, hotel }) {
  const { matched, requested } = fit.positive_coverage
  const unknown = requested.filter(k => !matched.includes(k))
  const app = requested.includes('넷플릭스') && fit.netflix
  return <div className="facility">
    <p><b>시설 안내</b> {matched.filter(k=>k!=='넷플릭스').join(' · ')}</p>
    {!fit.netflix && requested.includes('넷플릭스') && <p>넷플릭스 이용 가능 여부는 호텔에 문의해 주세요.</p>}
    {app && <p>{app.source ? <><a href={app.url} target="_blank" rel="noreferrer">넷플릭스 · {app.source} ↗</a><br/>
      객실에 따라 달라요. {app.account}.</> : app.description}</p>}
    {matched.includes('배달 수령') && hotel?.delivery && <p>{hotel.delivery}</p>}
    {matched.includes('객실 취식') && hotel?.dining && <p>{hotel.dining}</p>}
    {unknown.some(k=>k!=='넷플릭스') && <p className="visit-caution">별도 확인 · {unknown.filter(k=>k!=='넷플릭스').join(' · ')}</p>}
  </div>
}
