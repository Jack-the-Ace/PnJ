// 역할: 공개용 정적 집계만 받아 구조·역할·검사 이력을 한·영으로 보여 준다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 목록과 사전. [추가 개념] 탭의 초점 이동과 요청 취소.
import { useEffect, useMemo, useRef, useState } from 'react'
import { Icon } from './011_TravelArt.jsx'
import FolderDiagram from './308_FolderDiagram.jsx'
import Architecture, {DiagramView} from './300_Architecture.jsx'
import './302_overview.css'

const tabs = [
  ['map','시스템 아키텍처','System architecture'], ['book','폴더 구조','Folder structure'],
  ['chart','구현·DB·배포 현황','System & release'], ['check','검증 기록·한계','Tests & limits'],
  ['compass','프로그램 구조 상세','Program details'],
]
const technical = [
  ['대화에서 결과 화면으로','From chat to results',
    '파란 화살표는 화면에서 보는 순서예요. 서버 응답을 받은 뒤 추천안이나 변경안을 표시해요. 한 코스를 고르면 P·P&J·J로 방문과 자유시간을 조절하고 SVG 약도로 방문 순서를 봐요. 실제 길찾기는 아니에요. 대화하기와 여행중 수정은 같은 대화로 이어져요.',
    'Blue arrows show what you see. A server reply brings up routes or an edit. Choose a trip to adjust its pace and check visit order on a schematic map. Both chat buttons return to the same conversation.'],
  ['요청과 성향','Input and preferences',
    'React가 기분과 날짜, 요청을 FastAPI로 보내요. 서버는 로그인 상태와 최근 완료한 12축 성향을 확인해요. 여행 친구와 말투는 추천 순위에 영향을 주지 않아요.',
    'React sends mood, dates and preferences to FastAPI. The server checks the session and latest 12-axis profile. Friend and tone do not affect rank.'],
  ['조건 해석과 추천','Interpreting the request',
    'LangGraph가 일반 추천 단계를 연결해요. 날짜별 요청과 정정을 합치고 식사와 객실 조건은 따로 검사해요. 맞는 코스를 먼저 보여 주고 부족하면 실제 서울 장소로 대안을 더해 세 코스를 제안해요. 제외·안전 조건은 유지해요.',
    'LangGraph connects the regular recommendation steps. Corrections and daily wishes are merged, with separate meal and room checks. Matching trips come first. Alternatives based on real places in Seoul round out three routes, respecting exclusions and safety.'],
  ['관광 자료와 자체 MCP','Local tourism search',
    '공공 관광 자료는 미리 수집하고 정제해요. 자체 MCP 서버가 공개 검색 조건으로 장소와 주변 후보를 찾아요. 검색용 벡터는 재사용하며 대화 원문은 관광 조회에 보내지 않아요.',
    'Tourism data is collected and cleaned ahead of time. Our MCP server receives public filters to search places and nearby stops. Search vectors can be reused. Private chat text is excluded.'],
  ['날씨와 일정','Forecasts and schedules',
    '강수 조건이 있으면 후보 날짜를 따로 살펴봐요. 일반 코스의 방문일 예보는 순위를 정한 뒤 확인해요. 날짜 미정, 지원 기간·지역 밖, 연동 해제나 인증 설정 누락 시 단기예보를 요청하지 않아요. 예보가 없으면 미확인으로 남겨요.',
    'Rain constraints can trigger a calendar check. Ordinary visit forecasts follow ranking. No short-term call without supported dates, area and configuration. Missing forecasts remain unknown.'],
  ['일정과 약도','Itineraries and maps',
    '선택한 안에서 P·P&J·J별로 고정 방문을 지키며 이동과 자유시간을 계산해요. React가 방문 순서와 좌표를 SVG로 그려요. 약도의 직선은 실제 도로 경로와 다를 수 있어요.',
    'Modes preserve fixed visits while recalculating travel and free time. React draws the visit order in SVG using coordinates. Straight lines can differ from actual routes.'],
  ['대화로 수정','Chat edits',
    '수정 요청은 여행 전체를 새로 추천하는 경로와 분리해요. 서버가 선택한 코스의 현재 밀도와 방문·예약을 대조하고 변경안을 만들어요. 밀도만 바꿔서는 여행을 저장하지 않아요.',
    'Editing takes a separate route. The server checks the selected trip, pacing, visits and bookings to suggest changes. Switching pace alone does not save the trip.'],
  ['선택 저장과 다시 열기','Saving and reopening',
    '후보는 본인에게 한 시간 동안 유효해요. 선택을 확인하면 FastAPI가 소유권과 유효기간을 검사하고 SQLite에 계획을 저장해요. 다시 열 때도 서버가 본인을 확인해요. 일정 수정은 버전과 진행 상태를 대조해요.',
    'Offers are valid for their owner for an hour. FastAPI validates ownership and expiry on save, and checks ownership again on read. Edits check version and progress.'],
]
const states = {
  pass:['✓','통과','Passed'], fail:['×','실패','Failed'], unknown:['?','미확인','Unknown'],
  stale:['↻','갱신 필요','Refresh needed'],na:['–','해당 없음','N/A'],
}
function Badge({state,en}) {
  const [mark,ko,eng] = states[state] || states.unknown
  return <b className={'project-state '+state}><span aria-hidden="true">{mark}</span>{en?eng:ko}</b>
}
function stamp(date,en) {
  if (!date || !Number.isFinite(Date.parse(date))) return en?'No record':'확인 기록 없음'
  return new Date(date).toLocaleString(en?'en-GB':'ko-KR',{timeZone:'Asia/Seoul',dateStyle:'medium',timeStyle:'short'})+' KST'
}

// 방문 시 서버 검사를 실행하지 않는다. 이전 요청의 늦은 응답과 열린 탭에서 만료된 증빙도 구분한다.
function useSummary() {
  const [data,setData] = useState(null)
  useEffect(()=>{
    let controller, timer
    async function update() {
      window.clearTimeout(timer)
      controller?.abort()
      controller = new window.AbortController()
      const {signal} = controller
      timer = window.setTimeout(()=>{controller.abort(); setData({})},10000)
      try {
        const response = await fetch('/project-summary.json',{signal, credentials:'omit',cache:'no-store'})
        if (!response.ok) throw Error()
        const next = await response.json()
        if (signal.aborted) return
        window.clearTimeout(timer)
        // 손상되거나 이전 형식의 집계는 합격으로 표시하지 않는다. 설명과 복귀는 그대로 제공한다.
        if (next.state!=='pass' || !Array.isArray(next.folders) || !next.folders.length ||
            next.folders.some(f=>typeof f.description?.ko!=='string' || typeof f.description?.en!=='string' ||
              !Array.isArray(f.children) || [f,...f.children].some(row=>typeof row.ko!=='string' ||
                typeof row.en!=='string' || !Number.isInteger(row.count))) ||
            !Array.isArray(next.tree) || !next.tree.length || !Number.isFinite(Date.parse(next.generatedAt)) ||
            next.tree.some(n=>typeof n?.path!=='string' || !['image','file'].includes(n.kind) ||
              typeof n.ko!=='string' || typeof n.en!=='string' ||
              n.path.split('/').some(part=>!part || part.startsWith('.') || /[\\:]/.test(part))) ||
            !next.checks || !Object.keys(next.checks).length ||
            Object.values(next.checks).some(c=>!Object.hasOwn(states,c?.state))) throw Error()
        // 폴더의 생성 시각과 항목별 검증 시한은 독립적이다. 가장 이른 만료 한 개가 다른 항목을 덮지 않는다.
        const renew=()=>{
          const now=Date.now()
          let delay=2e9
          const checks={}
          for (const [id,c] of Object.entries(next.checks)) {
            const age=now-Date.parse(c.at)
            const remaining=30*86400000-age
            checks[id]=c
            if (c.state==='unknown' || c.state==='stale') continue
            if (!(age>=0 && remaining>0)) checks[id]={...c,state:'stale',reason:age<0?'clock':'age'}
            else delay=Math.min(delay,remaining)
          }
          setData({...next,checks})
          timer=window.setTimeout(renew,delay)
        }
        renew()
      } catch {
        if (!signal.aborted) { window.clearTimeout(timer); setData({}) }
      }
    }
    update()
    window.addEventListener('pnj-summary',update)
    return () => { controller?.abort(); window.clearTimeout(timer); window.removeEventListener('pnj-summary',update) }
  },[])
  return data
}

// [PnJ 적용] 공개 파일의 상대경로로만 부모 노드를 만든다. 경로를 링크나 파일 요청에 사용하지 않는다.
function indexTree(files) {
  const root={name:'PnJ',path:'',kind:'folder',children:[],level:1}
  const items=new Map([['',root]])
  for (const file of files) {
    let parent=root
    for (const name of file.path.split('/')) {
      const path=parent.path ? parent.path+'/'+name : name
      if (!items.has(path)) {
        const node={...(path===file.path ? file : {kind:'folder',children:[]}),name,path,parent:parent.path,level:parent.level+1}
        items.set(path,node)
        parent.children.push(node)
      }
      parent=items.get(path)
    }
  }
  // 폴더 우선. 대표 이미지 가지를 노출하고 서버 소스도 바로 찾아볼 수 있게 둔다.
  const order=node=>node.kind!=='folder'?3:node.path==='frontend'?0:node.name==='Min'?1:2
  for (const node of items.values()) {
    node.children?.sort((a,b)=>order(a)-order(b)||a.name.localeCompare(b.name,'en',{numeric:true}))
  }
  return items
}

function TreeIcon({folder,open,picture}) {
  return <svg width="23" height="23" viewBox="0 0 24 24" aria-hidden="true" strokeWidth="1.6" strokeLinejoin="round">
    {folder?<g stroke="#956315" fill="#ffdb8c">
      <path d="M2 5h7l2 2h11v13H2z"/>
      {open && <path d="M2 20l2-10h19l-2 10Z" fill="#ffedbc"/>}
    </g>:picture?<g stroke="#7961ab" fill="#f0e9ff"><rect x="2" y="3" width="20" height="18" rx="3"/>
      <circle cx="8" cy="9" r="2"/><path d="m3 18 5-4 3 2 5-6 6 7" fill="none"/></g>
      :<path d="M5 2h9l5 5v15H5ZM14 2v6h5M8 12h8m-8 4h6" fill="#eef6ff" stroke="#346588"/>}
  </svg>
}

function Folders({data,items,en}) {
  const t=(ko,eng)=>en?eng:ko
  const key=en?'en':'ko'

  const first=Array.from(items.values()).find(n=>n.kind==='image' && n.parent.endsWith('/Min')) || items.get('')
  const [path,setPath]=useState(first.path)
  const [open,setOpen]=useState(()=>new Set(['','backend',...first.path.split('/').map((_,i,parts)=>parts.slice(0,i).join('/'))]))
  // 목록만 스크롤한 경우 선택을 남긴다. 삭제된 경로가 재생성돼도 예전 선택과 펼침을 되살리지 않는다.
  const [indexed,setIndexed]=useState(items)
  if (indexed!==items) {
    setIndexed(items)
    if (!items.has(path)) setPath('')
    setOpen(new Set([...open].filter(key=>items.get(key)?.children)))
  }
  const tree=useRef(null)
  const nodes=[]
  function visit(node) {
    nodes.push(node)
    if (open.has(node.path)) node.children?.forEach(visit)
  }
  visit(items.get(''))
  const active=nodes.find(n=>n.path===path) || nodes[0]
  const isDir=active.kind==='folder'
  const label=isDir?t('폴더','Folder'):t('파일','File')
  const info=active[key] ?? t('공개된 하위 항목','Public entries')+' · '+active.children.length
  function activate(item) {
    setPath(item.path)
    if (item.children) setOpen(previous=>{
      const next=new Set(previous)
      if (next.has(item.path)) next.delete(item.path)
      else next.add(item.path)
      return next
    })
  }
  function navigate(event) {
    const index=nodes.indexOf(active)
    const expanded=open.has(active.path)
    const next={ArrowUp:index-1,ArrowDown:index+1,Home:0,End:nodes.length-1,
      ArrowRight:isDir && expanded?index+1:index,
      ArrowLeft:isDir && expanded?index:nodes.findIndex(n=>n.path===active.parent)}[event.key]
    if (!Number.isInteger(next)) return
    event.preventDefault()
    if (isDir && (event.key==='ArrowRight'&&!expanded || event.key==='ArrowLeft'&&expanded)) activate(active)
    else if (nodes[next]) {
      setPath(nodes[next].path)
      tree.current.querySelectorAll('[role=treeitem]')[next].focus()
    }
  }
  function expand(all) {
    setOpen(new Set(all?Array.from(items.keys()).filter(k=>items.get(k).children):['']))
    setPath('')
    tree.current.scrollTop=0
  }
  return <>
    <div className="project-explorer">
      <div className="project-tree-heading">
        <div><h2>{t('프로젝트 탐색기','Project explorer')}</h2>
          <p>{t('공개 파일','Public files')} {data.tree.length} · {t('생성','Generated')} {stamp(data.generatedAt,en)}</p></div>
        <button type="button" onClick={()=>expand(true)}>{t('모두 펼치기','Expand all')}</button>
        <button type="button" onClick={()=>expand(false)}>{t('모두 접기','Collapse all')}</button>
      </div>
      <div ref={tree} role="tree" aria-label={t('공개 파일 구조','Public files')} onKeyDown={navigate}>
        {nodes.map((n,i)=>{
          const dir=n.kind==='folder'
          const selected=n===active
          const expanded=dir?open.has(n.path):undefined
          return <button key={n.path} type="button" role="treeitem" aria-level={n.level}
            data-path={n.path} aria-expanded={expanded} aria-selected={selected} tabIndex={selected?0:-1}
            style={{'--depth':n.level-1}} onClick={()=>activate(n)}>
            {!i?null:<span className="project-tree-lines" aria-hidden="true"/>}
            {dir && <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <path d={expanded?'M2 5l6 6 6-6':'M5 2l6 6-6 6'} fill="none" stroke="currentColor" strokeWidth="2"/>
            </svg>}
            <TreeIcon folder={dir} open={expanded} picture={n.kind==='image'}/>
            <span>{n.name}</span>
          </button>
        })}
      </div>
      <div className="project-file" aria-live="polite" aria-atomic="true">
        <b><TreeIcon folder={isDir} open={open.has(active.path)} picture={active.kind==='image'}/>{label}</b>
        <h3>{active.name}</h3><p>{info}</p>
        <h4>{t('프로젝트 안의 위치','Relative path')}</h4>
        <p className="project-crumbs">PnJ{active.path && ' › '+active.path.split('/').join(' › ')}</p>
        <p>{t('공개한 이름과 역할만 표시해요. 배포본은 새 빌드를 반영해야 바뀌어요.','Only approved names and roles are shown. Deployed pages change after a new build is released.')}</p>
      </div>
    </div>
    <details><summary>{t('역할별 집계 기준','Role counts')}</summary>
      <p>{t('역할별로 분류한 코드와 문서 수예요. 그림은 제외하며 공개 파일 수와 집계 범위가 달라요.','Counts of classified code and documents exclude pictures and differ from the explorer scope.')}</p>
      <ul>{data.folders.map(folder=><li key={folder.id}>{folder[key]} · {folder.count} — {folder.description[key]}</li>)}</ul>
    </details>
  </>
}

function Results({data,en,records}) {
  const t = (ko,eng)=>en?eng:ko
  const groups = records ? [
    ['tests',t('백엔드 자동 검사','Backend tests')], ['research',t('연구 회귀 검사','Research tests')],
    ['lint','ESLint'],['build',t('프런트 프로덕션 빌드','Production build')],['browser',t('브라우저 통합 검사','Browser checks')],
    ['security',t('공개 자료 범위','Public content boundary')],
  ] : [
    ['frontend',t('프런트엔드','Frontend'),t('가입·검사·추천·저장 화면','Sign-up, profile, routes and save'),t('실물 기기 확대 검증','More physical devices')],
    ['backend',t('백엔드','Backend'),t('FastAPI 기동·주요 API·조회 오류 복구','Startup, main APIs and search recovery'),t('운영 부하 점검','Production load testing')],
    ['db',t('데이터베이스','Database'),t('격리 DB 구성·읽기와 쓰기·중복 방지·재시작 후 재로그인 복원','Isolated setup, read/write, deduplication and sign-in after restart'),t('운영 백업·복구 훈련','Operational restore drills')],
    ['integration',t('관광 연동','Integration'),t('자체 MCP와 정제한 관광 자료 조회','MCP with prepared tourism data'),t('실시간 기상 응답 별도 확인','Check live forecasts separately')],
    ['packaging',t('패키징','Packaging'),t('컨테이너 이미지 빌드·재기동','Container build and restart'),t('대상 환경에서 실행 확인','Verify on target')],
    ['target',t('운영 환경','Release target'),t('대상 확정·비밀 설정 분리·접속 검사','Target, secrets isolation and access'),t('운영 환경 검증','Verify environment')],
    ['recovery',t('운영 복구','Disaster recovery'),t('영속 저장소 복구와 핵심 흐름','Persistent storage restore and core flows'),t('복구 후 데이터 대조','Compare restored data')],
  ]
  const check = id => data?.checks?.[id]?.state || 'unknown'
  const reasons={
    proof:t('검사 기록이 없거나 변경됨','Evidence missing or changed'),
    clock:t('검사 시각 확인 필요','Check timestamp'),
    age:t('검사 후 30일 경과','Over 30 days old'),
    source:t('검사 후 관련 파일 변경','Related files changed'),
    unknown:t('검사 결과 미등록','No result recorded'),
    fail:t('검사 실패 · 재검증 필요','Failed · retest required'),
  }
  const ids = ['frontend','backend','db','integration','tests','research','lint','build','security','browser','packaging','target','recovery']
  const ready = data?.readiness==='pass' && ids.every(id=>check(id)==='pass')
  return <>
    {records ? <>
      <h2>{t('최근 검사','Latest checks')}</h2>
      <p>{t('검사별 마지막 확인 시각이에요. 자동 검사와 별도 사례는 합산하지 않아요.','Times refer to individual runs. Separate scenarios are not added to automated tests.')}</p>
    </> : <>
      <h2>{t('로컬 검증과 배포','Local checks and release')}</h2>
      <div className="project-notes">
        <article><h3>{ready?t('배포 준비 완료','Ready for release'):t('배포 준비 보류','Release readiness pending')}</h3>
          <p>{ready?t('필수 검사를 모두 통과했어요.','All required checks passed.'):t('아래 항목과 검증 기록의 필수 검사를 모두 통과해야 해요.','Requires current app, server, storage, disclosure, test and target checks.')}</p></article>
        <article><h3>{t('배포 여부 미확인','Deployment unknown')}</h3><p>{t('운영 주소에서 이 빌드가 실행되는지 확인한 기록이 없어요.','No verified startup and access record for this build on a live target.')}</p></article>
      </div>
    </>}
    <div className="project-rows">{groups.map(([id,label,proof,next])=>{
      const value = data?.checks?.[id]
      return <article key={id}>
        <h3>{label} {Number.isInteger(value?.count) && check(id)==='pass' && value.count.toLocaleString('en-US')}</h3>
        <Badge state={check(id)} en={en}/>
        {proof && <div><div>{check(id)==='pass'?'':t('확인 대상 · ','Scope · ')}{proof}</div><small>{t('남은 일','Next')} · {next}</small></div>}
        <span>{stamp(value?.at,en)}
          {reasons[value?.reason || check(id)] && <strong>{reasons[value?.reason || check(id)]}</strong>}</span>
      </article>
    })}</div>
    {records ? <div className="project-notes">
      <article><h3>{t('이전 기록 · 숙박과 식사','Prior run · hotels and meals')}</h3>
        <p>{t('다섯 줄 요청에서 식사에 붙은 ‘꼭’을 객실 조건과 분리했어요. 숙소를 제안하고 근거가 부족한 메뉴와 두 번째 밤은 확인 대상으로 남겼어요.','In a five-line request, a required menu no longer blocked hotels. The menu and second night still needed confirmation.')}</p>
        <p>{t('당시 자동 검사 1,119 + 연구 145 = 1,264건 · 별도 사례 31 + 18 = 49건','Earlier tests 1,119 + 145 research = 1,264 · separate scenarios 31 + 18 = 49')}</p></article>
      <article><h3>{t('해석의 한계','Limits')}</h3><p>{t('통과 수로 사용자 만족도나 AI 정확도를 판단할 수 없어요. 연구용 생성 모델은 이 추천 흐름과 분리해요.','Pass counts do not measure satisfaction or AI accuracy. Experimental generators stay separate.')}</p>
        <p>{t('예보와 영업시간은 바뀔 수 있어요. 숙소 제안은 빈방이나 예약을 보장하지 않아요.','Weather and opening times can change. A hotel suggestion is not a reservation.')}</p></article>
    </div> : <p>{t('상태는 빌드 기준의 검사 결과예요. 미확인은 근거 부족, 갱신 필요는 변경 또는 30일 경과를 뜻해요.','Checks describe this build. Unknown means missing evidence. Refresh after changes or 30 days.')}</p>}
  </>
}

export default function ProjectOverview({initialLang,canReturn}) {
  const [lang,setLang] = useState(initialLang)
  const en = lang==='en'
  const [tab,setTab] = useState(0)
  const heading = useRef(null)
  const data = useSummary()
  const files=data?.tree
  const items=useMemo(()=>files && indexTree(files),[files])
  useEffect(()=>{heading.current.focus({preventScroll:true})},[])
  function navigate(event) {
    const next = {ArrowRight:(tab+1)%tabs.length,ArrowLeft:(tab+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1}[event.key]
    if (!Number.isInteger(next)) return
    event.preventDefault()
    setTab(next)
    document.getElementById('project-tab-'+next).focus()
  }
  const refresh = data && (data.state!=='pass')
  return <main className="overview" lang={lang}>
    <header>
      <a href="#start" className="brand" aria-label={en?'PnJ home':'PnJ 홈'}><span className="brand-mark"><Icon name="map"/></span>PnJ</a>
      <div className="project-intro">
        <div><h1 ref={heading} tabIndex={-1}>{en?'Admin page':'관리자 페이지'}</h1>
          <p>{en?'PnJ project overview · Public read-only':'PnJ 프로젝트 현황 · 공개 열람용'}</p></div>
        {data && <div className="project-stamp">{refresh?<Badge state="stale" en={en}/>:<Icon name="clock" size={18}/>}
          {stamp(data.generatedAt,en)}</div>}
      </div>
      <button onClick={()=>setLang(en?'ko':'en')}>{en?'한국어':'English'}</button>
      {canReturn?<button onClick={()=>window.history.back()}><Icon name="back"/>{en?'Back':'이전 화면'}</button>
        :<a href="#start"><Icon name="back"/>{en?'Home':'홈'}</a>}
    </header>
    <div role="tablist" aria-label={en?'Project overview':'프로젝트 현황'} onKeyDown={navigate}>
      {tabs.map(([icon,ko,english],i)=><button key={icon} role="tab" tabIndex={i===tab?0:-1} id={'project-tab-'+i}
        aria-controls={'project-panel-'+i} aria-selected={i===tab} onClick={()=>setTab(i)}><Icon name={icon}/>{en?english:ko}</button>)}
    </div>
    {tabs.map(([id],i)=><section role="tabpanel" tabIndex={0} key={id} id={'project-panel-'+i} aria-labelledby={'project-tab-'+i} hidden={i!==tab}>
      {i===0 && <>
        {tab===0 && <DiagramView id="overview-graphic" en={en} caption={en?'Start with the chat. Only saving confirms a trip.':'여행자의 대화부터 따라가세요. 밀도를 바꿔도 같은 여행이에요.'}>
          <Architecture en={en}/>
        </DiagramView>}
        <h2>{en?'Recommendation flow and notes':'추천 처리 과정과 기술 설명'}</h2>
        {technical.map(([ko,english,detail,translation])=><details key={ko}><summary>{en?english:ko}</summary><p>{en?translation:detail}</p></details>)}
      </>}
      {i!==0 && !data && <p role="status">{en?'Loading…':'확인 중…'}</p>}
      {i!==0 && refresh &&
        <p className="project-warning">{en?'Refresh needed · Project summary unavailable.':'갱신 필요 · 프로젝트 요약을 불러오지 못했어요.'}</p>}
      {i===1 && tab===1 && items && <FolderDiagram items={items} en={en}/>}
      {i===4 && items && <Folders data={data} en={en} items={items}/>}
      {(i===2 || i===3) && <Results data={data} en={en} records={i===3}/>}
    </section>)}
  </main>
}
