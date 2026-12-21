// 역할: 저장된 서버 점수와 고정 특성 순서를 받아 12각형과 점수 목록, 검사 이력을 보여준다.
// 수업 참고: 03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 24번째 셀(In[66])의 축과 실제 값 짝짓기.
// 수업 외 추가: 삼각함수로 SVG 좌표 계산, 기록 ID별 조회, 화면에서만 반올림.
import { FriendSetting } from './212_TravelFriend.jsx'
import { useEffect, useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import { MemberEditor } from './205_MemberFields.jsx'

export function displayDate(iso) {
  return new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'Asia/Seoul' }).format(new Date(iso))
}

// 첫 번째 축은 위쪽이다. 중심에서 점까지의 거리만 점수에 비례하므로 각 축을 독립적으로 읽는다.
function point(index, radius) {
  const angle = (-90 + index * 30) * Math.PI / 180
  return [160 + radius * Math.cos(angle), 160 + radius * Math.sin(angle)]
}

function Radar({ traits, scores }) {
  const ring = radius => traits.map((_, index) => point(index, radius).join(',')).join(' ')
  return <figure className="radar">
    <svg viewBox="0 0 320 320" role="img" aria-labelledby="radar-title radar-desc">
      <title id="radar-title">12개 특성의 성향 프로필</title>
      <desc id="radar-desc">중심은 0점, 가장자리는 100점입니다. 각 축의 점수는 특성별 목록에서 확인할 수 있습니다.</desc>
      {[110, 82.5, 55, 27.5].map((r, i) => <polygon key={r} points={ring(r)} fill={i === 0 ? '#f2f2e5' : 'none'} stroke="#d3d7c3" />)}
      {traits.map((trait, index) => {
        const [x, y] = point(index, 110)
        const [tx, ty] = point(index, 130)
        return <g key={trait.id}><line x1="160" y1="160" x2={x} y2={y} stroke="#d4d9c7"/><text x={tx} y={ty + 4} textAnchor="middle">{trait.id}</text></g>
      })}
      <polygon data-profile="scores" points={traits.map((trait, index) => point(index, 110 * scores[trait.id] / 100).join(',')).join(' ')} fill="#477a5c" fillOpacity=".28" stroke="#345f47" strokeWidth="2" strokeLinejoin="round"/>
      {traits.map((trait, index) => {
        const [cx, cy] = point(index, 110 * scores[trait.id] / 100)
        return <circle key={trait.id} cx={cx} cy={cy} r="3.2" fill="#345f47" stroke="#fffaf0" strokeWidth="1"/>
      })}
    </svg>
    <figcaption>중심 0 · 눈금 간격 25 · 가장자리 100</figcaption>
  </figure>
}

export function ResultPage({ id, latest, traits }) {
  const [stored, setStored] = useState(null)
  const [error, setError] = useState('')
  const isLatest = String(latest?.id) === id
  useEffect(() => {
    if (isLatest) return
    let active = true
    api('/results/' + encodeURIComponent(id)).then(result => {
      if (active) setStored(result)
    }).catch(problem => { if (active) setError(problem.message) })
    return () => { active = false }
  }, [id, isLatest])
  const result = isLatest ? latest : stored
  if (!result) return <main className="narrow main-pad"><p role="status">{error || '성향 기록을 불러오는 중…'}</p><a href="#me">마이페이지</a></main>
  return <main className="main-pad">
    <div className="page-title"><div><div className="section-context"><Icon name="chart" size={18}/>{isLatest ? '현재 성향 기록' : '이전 성향 기록'}</div>
      <h1>나의 성향 프로필</h1><time className="subtle" dateTime={result.completed_at}>{displayDate(result.completed_at)} (한국시간)</time></div>
      <a className="btn primary" href="#home">홈으로<Icon name="arrow" size={17}/></a></div>
    <div className="result-layout"><section className="paper chart-card"><div className="section-context">12개 특성 · 0~100점</div>
      <Radar traits={traits} scores={result.scores}/><p className="chart-note">바깥쪽에 가까울수록 자주 나타나는 특성이에요.</p>
      <details className="quiet-details"><summary>검사 정보</summary>
        <p>특성별 점수는 각각 계산해 반올림해 표시해요.</p>
        <p>설문 {result.version} · 채점 {result.scoring_version}</p>
      </details></section>
      <section className="paper traits"><h2>특성별 점수</h2>
        {/* 12축과 같은 값을 사용해 작은 화면에서도 이름 옆에서 각 특성의 길이를 읽게 한다.
            수치 반올림은 기존처럼 텍스트에만 적용한다. */}
        <ul>{traits.map(trait => <li key={trait.id} data-trait={trait.id} data-score={result.scores[trait.id]}
          style={{ '--score': result.scores[trait.id] + '%' }}>
          <details className="trait-info">
            <summary><span className="trait-code">{trait.id}</span><strong>{trait.ko}</strong>
              <b>{Math.round(result.scores[trait.id])}<small>점</small></b></summary>
            <p>{trait.description}</p>
          </details>
        </li>)}</ul></section></div>
  </main>
}

export function MyPage({ session, startSurvey, logout, busy, lang, onLanguage }) {
  const en = lang === 'en'
  const [history, setHistory] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api('/results').then(data => { if (active) setHistory(data.results) })
      .catch(problem => { if (active) setError(problem.message) })
    return () => { active = false }
  }, [])
  const { user, latest, draft } = session
  const previous = history.filter(row => row.id !== latest?.id)
  return <main className="main-pad" lang={lang}>
    <h1>{en ? 'My page' : '마이페이지'}</h1>
    <FriendSetting/>
    <div className="account-grid"><section className="paper account-info"><span className="icon-tile"><Icon name="user"/></span>
      <h2>{user.nickname}</h2><p className="subtle email">{user.email}</p>
      <p><a className="back-link" href="#plans"><Icon name="map" size={19}/>{en ? 'Saved trips' : '저장한 여행'}<Icon name="arrow" size={17}/></a></p>
      <button className="btn secondary" onClick={logout} disabled={busy}>{en ? 'Sign out' : '로그아웃'}</button></section>
      <section className="paper history"><h2>{en ? 'Travel profile history' : '성향 검사 기록'}</h2>
        {latest && <a className="latest-result" href={'#result/' + latest.id}><strong>{en ? 'View profile' : '성향 프로필 보기'} <Icon name="arrow" size={18}/></strong>
          <small>{displayDate(latest.completed_at)}</small></a>}
        <p className="subtle">{en ? (draft ? 'You have an unfinished survey.' : latest ? 'Your next result will update your profile.' : 'Your results will appear here.')
          : draft ? '저장 중인 검사 초안이 있어요.' : latest ? '재검사 후 새 결과가 적용돼요.' : '첫 검사를 완료하면 이곳에 결과가 쌓여요.'}</p>
        <button className="btn primary" onClick={startSurvey} disabled={busy}>{en ? (draft ? 'Resume survey' : latest ? 'Retake survey' : 'Start survey')
          : draft ? '검사 이어가기' : latest ? '재검사 시작' : '검사 시작'}<Icon name="arrow" size={16}/></button>
        {previous.length>0 && <h3>{en ? 'Previous results' : '이전 검사'}</h3>}{error && <p role="alert" className="error">{en ? 'Could not load your results.' : error}</p>}
        {previous.map(r => <a className="history-link" key={r.id} href={'#result/' + r.id}><span>{displayDate(r.completed_at)}</span><Icon name="arrow" size={16}/></a>)}
      </section></div>
    <MemberEditor owner={user.id} lang={lang} onLanguage={onLanguage}/>
  </main>
}
