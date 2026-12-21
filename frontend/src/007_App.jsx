// 역할: 로그인 상태와 URL을 읽고 첫 화면·검사·결과·수첩을 연결한다. 회원 상태의 기준은 /me 응답이다.
// 수업 외 추가: React 컴포넌트, 해시 주소, 같은 출처의 인증 요청.
import { PlaceLanguage, PlaceStatus } from './183_PlaceView.jsx'
import { CoverFriend, FriendName, FriendProvider } from './212_TravelFriend.jsx'
import CompanionButton from './268_Companion.jsx'
import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
// 앱이 열린 사이 빌드가 바뀌어 도식 파일을 받지 못해도 수첩의 작성 중인 내용을 지킨다.
// 현재 탭을 강제 새로고침하지 않고 복귀와 새 탭에서의 재시도를 분리한다.
function OverviewUnavailable({ initialLang, canReturn }) {
  const en = initialLang === 'en'
  return <main className="site main-pad" lang={initialLang}>
    <section className="wrap narrow paper auth-card">
      <span className="icon-tile"><Icon name="chart"/></span>
      <h1>{en ? 'Admin page' : '관리자 페이지'}</h1>
      <p role="alert" className="subtle">{en ? 'Could not load the overview. Try opening it in a new tab.' :
        '페이지를 불러오지 못했어요. 새 탭에서 다시 열어 보세요.'}</p>
      <p className="action-row">
        {canReturn ? <button className="btn secondary" onClick={()=>window.history.back()}>{en?'Back':'이전 화면'}</button>
          : <a href="#start" className="btn secondary">{en?'Home':'홈'}</a>}
        <a className="btn primary" href="#admin" target="_blank" rel="noopener noreferrer">{en?'Open in new tab':'새 탭에서 열기'}</a>
      </p>
    </section>
  </main>
}
const Overview = lazy(() => import('./301_ProjectOverview.jsx').catch(() => ({ default: OverviewUnavailable })))
import { api } from './006_api.js'
import Auth from './008_Auth.jsx'
import Survey from './009_Survey.jsx'
import { displayDate, MyPage, ResultPage } from './010_Profile.jsx'
import { Icon, SeoulWalk, TravelMap } from './011_TravelArt.jsx'
import Mind, { PreviousMind } from './017_Mind.jsx'
import Tourism from './055_Tourism.jsx'
import Recommendations from './063_Recommendations.jsx'
import { CourseFinder, SavedPlans } from './070_Courses.jsx'
import TravelChat from './074_TravelChat.jsx'

// 다른 탭에는 상태 변경 신호만 전달한다. 어느 회원인지는 해당 탭이 서버에서 다시 확인한다.
const accountChanges = typeof window.BroadcastChannel === 'function' ? new window.BroadcastChannel('pnj-account') : null

function watchRoute(listener) {
  window.addEventListener('hashchange', listener)
  return () => window.removeEventListener('hashchange', listener)
}
function readRoute() { return window.location.hash.slice(1) || 'start' }

function Landing() {
  function showGuide() { document.getElementById('profile-guide').scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'start' }) }
  return <main>
    <section className="landing-hero">
      <div className="hero-copy"><div className="section-context"><Icon name="leaf" size={18}/> 서울 여행 수첩</div>
        <h1>나의 속도로,<br/><em>서울을 걷다.</em></h1>
        <p><strong>목적지를 정하지 않아도 괜찮아요.</strong><br/>오늘 기분에 맞는 서울 여행을 함께 찾아요.</p>
        <div className="hero-actions"><a className="btn primary" href="#register">나의 성향 알아보기<Icon name="arrow" size={18}/></a>
          <button className="text-button" onClick={showGuide}>검사 안내<span aria-hidden="true">↓</span></button></div>
      </div>
      <div className="cover-scene">
        <SeoulWalk/>
        <CoverFriend/>
        <span className="cover-hello"><Icon name="leaf" size={18}/>오늘은 어떤 기분이에요?</span>
      </div>
    </section>
    <section className="guide" id="profile-guide"><div className="guide-heading"><Icon name="flag" size={23}/><h2>여행을 시작하는 세 단계</h2></div>
      <div className="guide-grid">
        <article><span className="icon-tile"><Icon name="book"/></span><div><h3>여행 수첩 열기</h3><p>가입하면 답하던 문항부터 이어갈 수 있어요.</p></div></article>
        <article><span className="icon-tile gold"><Icon name="compass"/></span><div><h3>36문항에 답하기</h3><p>평소 내 모습에 가까운 답을 골라요.</p></div></article>
        <article><span className="icon-tile mint"><Icon name="chart"/></span><div><h3>내 마음에 맞는 여행 찾기</h3><p>12가지 성향과 기분에 맞춰 코스를 골라요.</p></div></article>
      </div>
      <details className="quiet-details source-note"><summary>검사 문항 출처</summary><p>IPIP 공개 문항을 한국어로 옮기고 간추린 개발용 설문이에요.</p></details>
    </section>
  </main>
}

function Home({ session, startSurvey, busy, lang }) {
  const { user, latest, draft } = session
  return <main className="main-pad travel-home">
    <h1>{lang==='en' ? user.nickname + '’s journal' : user.nickname + '님의 수첩'}</h1>
    <div className="home-grid"><section className="paper home-profile">
      <span className="icon-tile"><Icon name="chart"/></span><h2>평소 성향 프로필</h2>
      <p>{latest ? <time dateTime={latest.completed_at}>{displayDate(latest.completed_at)}</time> : '36문항으로 평소 여행 성향을 알아봐요.'}</p>
      <div className="action-row">{latest && <a className="btn secondary" href={'#result/' + latest.id}>성향 프로필 보기<Icon name="arrow" size={16}/></a>}
        {(draft || !latest) && <button className={'btn ' + (latest ? 'secondary' : 'primary')} onClick={startSurvey} disabled={busy}>{draft ? '검사 이어가기' : '검사 시작'}<Icon name="arrow" size={16}/></button>}</div>
    </section><section className="paper home-chat">
      <div className="map-mount" aria-hidden="true"><TravelMap/></div>
      <CompanionButton scope="home" en={lang==='en'}/><h2>{lang==='en'?'Your Seoul trip':'나를 위한 서울 여행'}</h2>
      <p>{lang==='en' ? <>No destination in mind? Tell <FriendName/> how you feel and explore Seoul together.</> :
        <>목적지 없이도, 오늘 기분부터 이야기해 봐요.</>}</p>
      <div className="action-row"><a className="btn primary" href="#travel"><FriendName withTrip/><Icon name="arrow" size={16}/></a></div>
    </section></div>
  </main>
}

// 공개 주소를 직접 열면 회원 초기화를 건너뛴다. 수첩에서 넘어오면 편집 중인 탭만 잠시 숨긴다.
export default function App() {
  const [lang, setLang] = useState('ko')
  const [{route, admin}, setView] = useState(() => {
    const first = readRoute()
    return { route:first==='admin' ? null : first, admin:first==='admin' }
  })
  const origin = useRef(null)
  useLayoutEffect(() => watchRoute(() => {
    const next = readRoute()
    setView(previous => next==='admin' ? {...previous, admin:true} : {route:next, admin:false})
  }), [])
  useLayoutEffect(() => {
    if (admin) window.scrollTo({top:0,behavior:'instant'})
    else if (origin.current) {
      const previous = origin.current
      origin.current = null
      if (previous.route === route) {
        previous.link.focus({preventScroll:true})
        window.scrollTo({top:previous.top,behavior:'instant'})
      }
    }
  }, [admin, route])
  function remember(event) {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      origin.current = {link:event.currentTarget, top:window.scrollY, route}
    }
  }
  return <>
    {route && <Notebook route={route} lang={lang} setLang={setLang} hidden={admin} remember={remember}/>}
    {admin && <Suspense fallback={<p role="status">PnJ …</p>}>
      <Overview initialLang={lang} canReturn={Boolean(route)}/>
    </Suspense>}
  </>
}

function Notebook({route, lang, setLang, hidden, remember}) {
  // 성공 안내는 저장 직후의 화면에만 붙인다. 뒤로 가기·재조회에서는 재생하지 않는다.
  const [savedRoute, setSavedRoute] = useState('')
  function openPlan(plan, created) {
    const next = 'plan/' + plan.id
    window.location.hash = next
    setSavedRoute(created ? next : '')
  }
  useEffect(() => watchRoute(() => {
    if (readRoute()==='admin') return
    setSavedRoute(previous => previous === readRoute() ? previous : '')
  }), [])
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
    // 일정에서 방금 본 결과로 돌아갈 때 074가 맞춘 위치를 다시 맨 위로 보내지 않는다.
    if (route==='travel' && document.querySelector('.chat-results')) return
    window.scrollTo(0, 0)
  }, [route])

  const owner = session?.user.id
  const logoutAttempt = useRef(null)
  useEffect(() => {
    function reloadAccount() {
      logoutAttempt.current = null
      setBusy(false)
      setLoading(true)
      setSession(null)
      setNotice('')
      window.location.hash = 'start'
      setRetry(value => value + 1)
    }
    function restored(event) { if (event.persisted) reloadAccount() }
    function expired(event) {
      // 이전 계정에서 보낸 설정 요청의 늦은 오류로 새 세션을 닫지 않는다.
      if (event.detail != null && event.detail !== owner) return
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
  }, [owner])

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
    if (busy || logoutAttempt.current) return
    const attempt = {}
    logoutAttempt.current = attempt
    setBusy(true)
    try {
      // 서버가 로그아웃을 마치고 응답만 유실한 경우가 있다. 쓰기를 반복하지 않고
      // 한 번 조회하여 세션 종료가 확인된 경우에만 본인 화면과 다른 탭을 정리한다.
      try {
        await api('/logout', 'POST', undefined, undefined, owner)
      } catch (problem) {
        if (problem.status!==0 || logoutAttempt.current!==attempt) throw problem
        const ended=await api('/me','GET',undefined,window.AbortSignal.timeout(4000))
          .then(()=>false,reason=>reason.status===401)
        if (!ended) throw problem
      }
      if (logoutAttempt.current!==attempt) return
      accountChanges?.postMessage('changed')
      setSession(null)
      setNotice('')
      window.location.hash = 'start'
    } catch (problem) {
      if (logoutAttempt.current===attempt) setNotice(problem.message)
    } finally {
      if (logoutAttempt.current===attempt) {
        logoutAttempt.current=null
        setBusy(false)
      }
    }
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
  if (loading) content = <main className={route.startsWith('plan/')?'main-pad trip-loading':'main-pad'}><p role="status">수첩을 불러오는 중…</p></main>
  else if (fatal) content = <main className="main-pad"><PlaceStatus/><p role="alert" className="error">{fatal}</p><button className="btn secondary" onClick={() => setRetry(value => value + 1)}>다시 불러오기</button></main>
  else if (!session) {
    content = route === 'start' ? <Landing/> : <Auth key={route} register={route === 'register'} onSuccess={signedIn} lang={lang} onLanguage={setLang}/>
  } else if (route === 'me') content = <MyPage key={session.user.id} session={session} startSurvey={startSurvey} logout={signOut} busy={busy} lang={lang} onLanguage={setLang}/>
  // 같은 회원의 상세 일정과 추천 사이에만 대화 상태를 유지한다. 주소나 브라우저 저장소에 원문을 남기지 않는다.
  else if (route === 'travel' || route.startsWith('plan/')) content = <TravelChat openPlan={openPlan} created={route===savedRoute} key={session.user.id} planId={route.startsWith('plan/') ? route.slice(5) : null} lang={lang} onLanguage={setLang}/>
  else if (route === 'mind') content = <Mind openPlan={openPlan} key={session.user.id} previous={session.mind} onRemember={rememberMind}/>
  else if (route === 'courses' || route === 'courses-mind') content = <CourseFinder openPlan={openPlan} key={session.user.id + route} previous={session.mind} reuseInitially={route === 'courses-mind'}/>
  else if (route === 'plans') content = <SavedPlans key={session.user.id} lang={lang}/>
  else if (route === 'recommend' || route === 'recommend-mind') content = <Recommendations key={session.user.id + route}
    previous={route === 'recommend-mind' ? session.mind : null}
    previousSummary={session.mind && <PreviousMind state={session.mind}/>}/>
  else if (route === 'tourism' || route === 'tourism-mind') content = <Tourism key={session.user.id + route} previous={session.mind} useMind={route === 'tourism-mind'}/>
  else if (route.startsWith('result/')) content = <ResultPage key={route} id={route.slice(7)} latest={session.latest} traits={questionnaire.traits}/>
  else if (route === 'survey' && session.draft) content = <Survey draft={session.draft} questionnaire={questionnaire}
    onSaved={draft => setSession(current => ({ ...current, draft }))}
    onComplete={completed} onConflict={async () => setSession(await api('/me'))}/>
  else content = <Home lang={lang} session={session} startSurvey={startSurvey} busy={busy}/>

  return <div className="site" hidden={hidden}><header className="masthead"><div className="wrap masthead-inner">
    <a className="brand" href={session ? '#home' : '#start'} aria-label="PnJ 첫 화면"><span className="brand-mark"><Icon name="map" size={21}/></span>PnJ</a>
    <nav aria-label="주 메뉴">{session
      ? <><a href="#home" aria-current={route === 'home' ? 'page' : undefined}>홈</a><a href="#me" aria-current={route === 'me' ? 'page' : undefined}><Icon name="user" size={16}/>마이페이지</a></>
      : <a className="login-link" href="#login"><Icon name="user" size={16}/>로그인</a>}</nav>
  </div></header>
    <div className="wrap body-wrap"><PlaceLanguage lang={lang}>{notice && <div className="notice" role="alert">{notice}<button onClick={() => setNotice('')} aria-label="알림 닫기">×</button></div>}{session ? <FriendProvider key={session.user.id} owner={session.user.id} lang={lang}>{content}</FriendProvider> : content}</PlaceLanguage></div>
    <footer className="wrap footer"><span><span className="footer-brand">PnJ</span> {lang==='en' ? 'Seoul notebook' : '서울 여행 수첩'}</span>
      <a className="overview-link" href="#admin" onClick={remember}><Icon name="chart" size={19}/>{lang==='en'?'Admin page':'관리자 페이지'}</a>
    </footer>
  </div>
}
