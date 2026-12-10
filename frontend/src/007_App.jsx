// 역할: 로그인 상태와 URL을 읽고 첫 화면·검사·결과·수첩을 연결한다. 회원 상태의 기준은 /me 응답이다.
// 수업 외 추가: React 컴포넌트, 해시 주소, 같은 출처의 인증 요청.
import { useEffect, useState, useSyncExternalStore } from 'react'
import { api } from './006_api.js'
import Auth from './008_Auth.jsx'
import Survey from './009_Survey.jsx'
import { displayDate, MyPage, ResultPage } from './010_Profile.jsx'
import { Icon, TravelMap } from './011_TravelArt.jsx'
import Mind, { PreviousMind } from './017_Mind.jsx'
import Tourism from './055_Tourism.jsx'
import Recommendations from './063_Recommendations.jsx'
import { CourseFinder, SavedPlans, TripGuide } from './070_Courses.jsx'

// 다른 탭에는 상태 변경 신호만 전달한다. 어느 회원인지는 해당 탭이 서버에서 다시 확인한다.
const accountChanges = typeof window.BroadcastChannel === 'function' ? new window.BroadcastChannel('pnj-account') : null

function watchRoute(listener) {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}
function readRoute() { return window.location.hash.slice(1) || 'start' }

function Landing() {
  function showGuide() { document.getElementById('profile-guide').scrollIntoView({ behavior: 'smooth', block: 'start' }) }
  return <main>
    <section className="landing-hero">
      <div className="hero-copy"><div className="section-context"><span className="tiny-rule"/>서울 여행 수첩</div>
        <h1>나의 속도로,<br/><em>서울을 걷다.</em></h1>
        <p>36개의 짧은 질문으로 평소의 나를 알아가세요.<br className="desktop-br"/> 서울 여행을 위한 나만의 성향 프로필이 완성돼요.</p>
        <div className="hero-actions"><a className="btn primary" href="#register">나의 성향 알아보기<Icon name="arrow" size={18}/></a>
          <button className="text-button" onClick={showGuide}>검사 안내<span aria-hidden="true">↓</span></button></div>
      </div>
      <div className="map-mount"><TravelMap/></div>
    </section>
    <section className="guide" id="profile-guide"><div className="guide-heading"><span className="tiny-rule"/><h2>성향 프로필 만드는 법</h2></div>
      <div className="guide-grid">
        <article><span className="icon-tile"><Icon name="book"/></span><div><h3>여행 수첩 열기</h3><p>가입하면 작성 중인 응답을 저장하고<br className="desktop-br"/> 멈춘 문항에서 이어갈 수 있어요.</p></div></article>
        <article><span className="icon-tile gold"><Icon name="compass"/></span><div><h3>36문항에 답하기</h3><p>평소 나와 얼마나 가까운지<br className="desktop-br"/> 다섯 가지 응답 중에서 골라요.</p></div></article>
        <article><span className="icon-tile mint"><Icon name="chart"/></span><div><h3>12각형으로 살펴보기</h3><p>여행 추천을 위한 평소 성향 프로필을<br className="desktop-br"/> 열두 가지 특성으로 확인해요.</p></div></article>
      </div>
      <p className="source-note">IPIP 공개 문항을 한국어로 옮기고 간추린 개발용 설문이에요.</p>
    </section>
  </main>
}

function Home({ session, startSurvey, busy }) {
  const { user, latest, draft } = session
  return <main className="main-pad">
    <div className="section-context"><Icon name="book" size={17}/> 나의 여행 수첩</div>
    <h1>{user.nickname}님의 수첩</h1><p className="subtle home-greeting"><b>미호</b> · {latest ? '평소의 나를 기록했어요. 성향 프로필을 다시 펼쳐 볼까요?' : '반가워요. 평소의 나를 알아가는 질문부터 시작해 볼까요?'}</p>
    <div className="home-grid"><section className="paper home-profile">
      <span className="icon-tile"><Icon name="chart"/></span><h2>평소 성향 프로필</h2>
      <p>{latest ? displayDate(latest.completed_at) + '에 저장한 검사 결과가 있어요.' : '36개 문항에 답하면 나의 12각형 프로필이 완성돼요.'}</p>
      <div className="action-row">{latest && <a className="btn primary" href={'#result/' + latest.id}>성향 프로필 보기<Icon name="arrow" size={16}/></a>}
        {(draft || !latest) && <button className={'btn ' + (latest ? 'secondary' : 'primary')} onClick={startSurvey} disabled={busy}>{draft ? '검사 이어가기' : '검사 시작'}<Icon name="arrow" size={16}/></button>}</div>
    </section><section className="paper home-mood"><span className="icon-tile gold"><Icon name="leaf"/></span><h2>오늘의 마음</h2><p>지금의 기분, 하고 싶은 일, 피하고 싶은 일을 미호와 함께 정리해 보세요.</p><div className="action-row"><a className="btn primary" href="#mind">마음 입력하기<Icon name="arrow" size={16}/></a></div></section>
      <section className="paper home-tourism home-course">
        <span className="icon-tile"><Icon name="map"/></span><div><h2>나의 서울 코스</h2><p>가고 싶은 곳을 이어 보고, 내 속도에 맞는 안내로 여행을 시작해요.</p></div>
        <div className="action-row"><a className="btn primary" href="#courses">여행 코스 찾기<Icon name="arrow" size={16}/></a><a className="text-button" href="#plans">저장한 여행</a></div>
      </section><section className="paper home-tourism">
        <span className="icon-tile"><Icon name="compass"/></span><div><h2>나를 위한 서울 여행</h2><p>오늘 하고 싶은 일과 평소 성향에 어울리는 경험을 골라보세요.</p></div>
        <a className="btn primary" href="#recommend">개인화 추천받기<Icon name="arrow" size={16}/></a>
      </section><section className="paper home-tourism">
        <span className="icon-tile mint"><Icon name="pin"/></span><div><h2>서울 관광 후보</h2><p>가 보고 싶은 지역의 장소와 행사, 운영 정보와 출처를 살펴보세요.</p></div>
        <a className="btn secondary" href="#tourism">관광 후보 찾기<Icon name="arrow" size={16}/></a>
      </section></div>
  </main>
}

export default function App() {
  const route = useSyncExternalStore(watchRoute, readRoute)
  const [session, setSession] = useState(null)
  const [questionnaire, setQuestionnaire] = useState(null)
  const [loading, setLoading] = useState(true)
  const [fatal, setFatal] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let active = true
    async function bootstrap() {
      setLoading(true)
      setFatal('')
      try {
        const [config, account] = await Promise.all([api('/questionnaire'), api('/me').catch(problem => {
          if (problem.status === 401) return null
          throw problem
        })])
        if (active) { setQuestionnaire(config); setSession(account) }
      } catch (problem) { if (active) setFatal(problem.message) }
      finally { if (active) setLoading(false) }
    }
    bootstrap()
    return () => { active = false }
  }, [retry])

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [route])

  useEffect(() => {
    function reloadAccount() {
      setLoading(true)
      setSession(null)
      setNotice('')
      window.location.hash = 'start'
      setRetry(value => value + 1)
    }
    function restored(event) { if (event.persisted) reloadAccount() }
    function expired() {
      setSession(null)
      setNotice('세션이 만료되었어요. 로그인 후 저장한 기록을 이어가세요.')
      window.location.hash = 'login'
    }
    accountChanges?.addEventListener('message', reloadAccount)
    window.addEventListener('pageshow', restored)
    window.addEventListener('pnj-session-ended', expired)
    return () => {
      accountChanges?.removeEventListener('message', reloadAccount)
      window.removeEventListener('pageshow', restored)
      window.removeEventListener('pnj-session-ended', expired)
    }
  }, [])

  function signedIn(state) {
    accountChanges?.postMessage('changed')
    setSession(state)
    setNotice('')
    window.location.hash = state.user.onboarding_complete ? 'home' : 'survey'
  }

  async function startSurvey() {
    if (busy) return
    setBusy(true)
    setNotice('')
    try {
      const draft = await api('/assessments', 'POST')
      setSession(current => ({ ...current, draft }))
      window.location.hash = 'survey'
    } catch (problem) { setNotice(problem.message) }
    finally { setBusy(false) }
  }

  async function signOut() {
    setBusy(true)
    try {
      await api('/logout', 'POST')
      accountChanges?.postMessage('changed')
      setSession(null)
      setNotice('')
      window.location.hash = 'start'
    } catch (problem) { setNotice(problem.message) }
    finally { setBusy(false) }
  }

  function completed(result) {
    setSession(current => ({ ...current, draft: null, latest: result, user: { ...current.user, onboarding_complete: true } }))
    window.location.hash = 'result/' + result.id
  }

  // 같은 회원 화면에만 직전 해석을 둔다. 새 로그인·세션 만료·다른 탭 계정 변경 시 session 전체가 교체된다.
  function rememberMind(state) {
    const owner = session.user.id
    setSession(current => current?.user.id === owner ? { ...current, mind: state } : current)
  }

  let content
  if (loading) content = <main className="main-pad"><p role="status">수첩을 불러오는 중…</p></main>
  else if (fatal) content = <main className="main-pad"><p role="alert" className="error">{fatal}</p><button className="btn secondary" onClick={() => setRetry(value => value + 1)}>다시 불러오기</button></main>
  else if (!session) {
    content = route === 'start' ? <Landing/> : <Auth key={route} register={route === 'register'} onSuccess={signedIn}/>
  } else if (route === 'me') content = <MyPage session={session} startSurvey={startSurvey} logout={signOut} busy={busy}/>
  else if (route === 'mind') content = <Mind key={session.user.id} previous={session.mind} onRemember={rememberMind}/>
  else if (route === 'courses' || route === 'courses-mind') content = <CourseFinder key={session.user.id + route} previous={session.mind} reuseInitially={route === 'courses-mind'}/>
  else if (route === 'plans') content = <SavedPlans key={session.user.id}/>
  else if (route.startsWith('plan/')) content = <TripGuide key={session.user.id + route} id={route.slice(5)}/>
  else if (route === 'recommend' || route === 'recommend-mind') content = <Recommendations key={session.user.id + route}
    previous={route === 'recommend-mind' ? session.mind : null}
    previousSummary={session.mind && <PreviousMind state={session.mind}/>}/>
  else if (route === 'tourism' || route === 'tourism-mind') content = <Tourism key={session.user.id + route} previous={session.mind} useMind={route === 'tourism-mind'}/>
  else if (route.startsWith('result/')) content = <ResultPage key={route} id={route.slice(7)} latest={session.latest} traits={questionnaire.traits}/>
  else if (route === 'survey' && session.draft) content = <Survey draft={session.draft} questionnaire={questionnaire}
    onSaved={draft => setSession(current => ({ ...current, draft }))}
    onComplete={completed} onConflict={async () => setSession(await api('/me'))}/>
  else content = <Home session={session} startSurvey={startSurvey} busy={busy}/>

  return <div className="site"><header className="masthead"><div className="wrap masthead-inner">
    <a className="brand" href={session ? '#home' : '#start'} aria-label="PnJ 첫 화면"><span className="brand-mark"><Icon name="map" size={21}/></span>PnJ</a>
    <nav aria-label="주 메뉴">{session
      ? <><a href="#home" aria-current={route === 'home' ? 'page' : undefined}>홈</a><a href="#me" aria-current={route === 'me' ? 'page' : undefined}><Icon name="user" size={16}/>마이페이지</a></>
      : <a className="login-link" href="#login"><Icon name="user" size={16}/>로그인</a>}</nav>
  </div></header>
    <div className="wrap body-wrap">{notice && <div className="notice" role="alert">{notice}<button onClick={() => setNotice('')} aria-label="알림 닫기">×</button></div>}{content}</div>
    <footer className="wrap footer"><span className="footer-brand">PnJ</span><span>서울 여행 수첩</span></footer>
  </div>
}
