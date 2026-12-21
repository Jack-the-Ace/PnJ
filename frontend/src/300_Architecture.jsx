// 역할: 관리자 화면과 발표용 내보내기가 같은 16:9 SVG를 사용한다.
// [수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~116행의 분기와 합류.
// [PnJ 적용] 일반 추천은 073 그래프, 기존 여행은 260의 별도 검산이다. 선은 처리 관계를 나타낸다.
import { useRef, useState } from 'react'

const pens = {
  screen:'#215bb2', server:'#08705c', data:'#69499e', ink:'#354e67', weather:'#9a5509',
}
const glyphs={
  monitor:'M4 4h24v18H4z M4 17h24 M16 22v6 M10 28h12',
  server:'M4 3h24v10H4z M4 19h24v10H4z M9 8h1 M9 24h1 M17 8h6 M17 24h6',
  data:'M2 10 16 3l14 7-14 7z M3 16l13 7 13-7 M3 22l13 7 13-7',
  message:'M4 4h24v19H15l-8 6v-6H4z M10 13h.1 M16 13h.1 M22 13h.1',
  result:'M6 3h20v26H6z M11 10l2 2 3-4 M20 10h2 M11 17h11 M11 23h7',
  map:'M2 7l9-4 10 4 9-4v22l-9 4-10-4-9 4z M11 3v22 M21 7v22',
  route:'M4 16h7q5 0 5-5t5-5h7m-4-4 4 4-4 4 M10 16q6 0 6 5t5 5h7m-4-4 4 4-4 4',
  edit:'M24 18v10H4V8h11 M12 20l1-5L25 3l4 4-12 12z M22 6l4 4',
  search:'M22 13a9 9 0 1 1-18 0 9 9 0 1 1 18 0z M20 20l9 9',
  calendar:'M4 7h24v21H4z M4 13h24 M10 3v7 M22 3v7 M11 20l3 3 7-6',
  save:'M4 4h19l5 5v19H4z M10 4v9h11V4 M10 28V18h12v10',
  user:'M22 9a6 6 0 1 1-12 0 6 6 0 1 1 12 0z M5 28c0-13 22-13 22 0',
  cloud:'M9 25a6.5 6.5 0 0 1-1-13 9 9 0 0 1 17 2 5.6 5.6 0 0 1 0 11z',
  db:'M4 8a12 5 0 1 0 24 0 12 5 0 1 0-24 0v16a12 5 0 0 0 24 0V8 M4 16a12 5 0 0 0 24 0',
  folder:'M2 8q0-3 3-3h8l3 4h11q3 0 3 3v13q0 3-3 3H5q-3 0-3-3z M3 14h26',
  file:'M6 3h13l7 7v19H6z M18 4v8h7 M11 17h10 M11 23h8',
}
export function SymbolMark({name,x,y,size=44,color}) {
  return <path transform={'translate('+x+' '+y+') scale('+size/32+')'} d={glyphs[name]}
    stroke={color} fill="none" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round"/>
}

// SVG에 크기·색·글꼴을 직접 기록해 앱 CSS가 없는 파일에서도 같은 구도로 읽는다.
export function Canvas({type,title,description,en,children}) {
  return <svg className="project-chart" data-diagram={type} role="img" aria-labelledby={type+'-title '+type+'-desc'}
    xmlns="http://www.w3.org/2000/svg" lang={en?'en':'ko'} viewBox="0 0 1920 1080" width="1920" height="1080"
    fontFamily="Malgun Gothic, Apple SD Gothic Neo, sans-serif" fill="#172f42">
    <title id={type+'-title'}>{title}</title>
    <desc id={type+'-desc'}>{description}</desc>
    <rect width="1920" height="1080" fill="#fff"/>
    <rect x="42" y="31" width="115" height="64" rx="17" fill="#0d594a"/>
    <text x="99" y="74" textAnchor="middle" fontSize="36" fontWeight="bold" fill="white">PnJ</text>
    <text x="184" y="79" fontWeight="bold" fontSize="48">{title}</text>
    {children}
  </svg>
}

function Zone({y,h,tone,bg,icon,title,sub}) {
  const color=pens[tone]
  return <g fill={color}>
    <rect x="40" y={y} width="1840" height={h} rx="26" fill={bg} stroke={color} strokeOpacity=".42" strokeWidth="2"/>
    <path d={'M268 '+(y+22)+'v'+(h-44)} stroke={color} strokeOpacity=".28" strokeWidth="2"/>
    <SymbolMark x={126} y={y+h/2-74} name={icon} size={56} color={color}/>
    <g textAnchor="middle">
      <text x="154" y={y+h/2+25} fontSize="33" fontWeight="bold">{title}</text>
      <text x="154" y={y+h/2+64} fontSize="25">{sub}</text>
    </g>
  </g>
}
function Node({x,y,w,h,icon,tone='server',title,sub}) {
  const color=pens[tone]
  const narrow=h>170
  const cx=x+w/2
  const cy=y+h/2
  return <g data-node={icon} textAnchor="middle">
    <rect x={x} y={y} width={w} height={h} rx="19" fill="#fff" stroke={color} strokeOpacity=".58" strokeWidth="2.2"/>
    <SymbolMark x={narrow?cx-25:x+19} y={narrow?cy-83:cy-22} size={narrow?50:44} color={color} name={icon}/>
    <text x={narrow?cx:cx+30} y={narrow?cy+14:cy-4} fill={color} fontWeight="bold" fontSize="31">{title}</text>
    <text x={narrow?cx:cx+30} y={narrow?cy+57:cy+35} fill="#374e63" fontSize="25">{sub}</text>
  </g>
}

// 방향선의 끝은 상자의 바깥 경계에 둔다. 양방향선은 요청과 반환을 묶는다.
function Edge({id,d,type='ink',both,label,x,y}) {
  const marker='url(#tip-'+type+')'
  return <g data-edge={id} fill={pens[type]}>
    <path d={d} stroke={pens[type]} fill="none" strokeWidth="4" strokeLinejoin="round"
      markerStart={both?marker:undefined} markerEnd={marker} strokeDasharray={type==='weather'?'11 9':undefined}/>
    {label && <text x={x} y={y} textAnchor="middle" fontSize="25" fontWeight="bold">{label}</text>}
  </g>
}

export default function Architecture({en}) {
  const t=(a,b)=>en?b:a
  return <Canvas en={en} type="architecture" title={t('시스템 아키텍처','System architecture')}
    description={t('여행자의 대화를 한 서버에서 처리해 코스나 변경안을 화면에 보여 줍니다. 선택한 여행은 직접 저장할 때 서버를 통해 SQLite에 남습니다.',
      'One server returns suggestions or edits to the traveller. It saves the chosen trip to SQLite on confirmation.')}>
    <defs>{['ink','screen','weather'].map(k=><marker key={k} id={'tip-'+k} markerUnits="userSpaceOnUse"
      markerWidth="19" markerHeight="18" refX="18" refY="9" orient="auto-start-reverse">
      <path d="M0 0 18 9 0 18Z" fill={pens[k]}/>
    </marker>)}</defs>
    <Edge type="screen" d="M935 63H1007" label={t('화면 흐름','On screen')} x={1100} y={72}/>
    <Edge d="M1245 63H1317" label={t('요청과 응답','Request / reply')} x={1440} y={72}/>
    <Edge type="weather" d="M1595 63H1667" label={t('조건부 조회','If available')} x={1774} y={72}/>

    <Zone y={125} h={254} tone="screen" bg="#eff6ff" icon="monitor" title={t('여행자 화면','Traveller')} sub={t('브라우저 · React','React · Browser')}/>
    <Zone y={480} h={280} tone="server" bg="#edf9f4" icon="server" title={t('하나의 서버','One server')} sub="FastAPI"/>
    <Zone y={862} h={182} tone="data" bg="#f6f3ff" icon="data" title={t('자료와 저장','Data sources')} sub={t('조회 · 기록','Read / write')}/>

    <Node x={306} y={212} w={430} h={134} icon="message" tone="screen" title={t('여행 친구와 대화','Trip chat')} sub={t('기분 · 날짜 · 희망 활동','Mood, dates and activities')}/>
    <Node x={932} y={212} w={435} h={134} icon="result" tone="screen" title={t('추천 결과 · 변경안','Routes or edits')} sub={t('대안 포함 3개 코스','3 routes incl. alternatives')}/>
    <Node x={1500} y={212} w={350} h={134} icon="map" tone="screen" title={t('일정과 SVG 약도','Plan & SVG map')} sub={t('P · P&J · J 밀도 조절','P / P&J / J pace')}/>

    <Node x={306} y={511} w={292} h={218} icon="route" title={t('요청 접수','Request')} sub={t('회원과 요청 확인','Check user and intent')}/>
    <Node x={699} y={500} w={374} h={110} icon="edit" title={t('여행중 수정','Edit a trip')} sub={t('바꿀 방문과 예약 확인','Check visits and bookings')}/>
    <Node x={699} y={632} w={374} h={110} icon="search" title={t('새 코스 추천','New trip')} sub={t('LangGraph로 조건 해석','LangGraph reads needs')}/>
    <Node x={1176} y={511} w={286} h={218} icon="calendar" title={t('추천 · 일정 계산','Plan the route')} sub={t('방문 순서와 시간','Stops and timing')}/>
    <Node x={1500} y={511} w={350} h={218} icon="save" title={t('저장과 복원','Save and restore')} sub={t('회원과 변경 이력 확인','Check owner and version')}/>

    <Node x={306} y={893} w={316} h={120} icon="user" tone="data" title={t('개인화 정보','Preferences')} sub={t('36문항 · 12축 성향','36 items · 12 axes')}/>
    <Node x={699} y={893} w={374} h={120} icon="data" tone="data" title={t('자체 MCP','Local MCP')} sub={t('미리 모은 관광 자료','Collected place data')}/>
    <Node x={1150} y={893} w={312} h={120} icon="cloud" tone="data" title={t('기상 정보','Weather')} sub={t('지원 날짜와 지역','When supported')}/>
    <Node x={1500} y={893} w={350} h={120} icon="db" tone="weather" title="SQLite" sub={t('회원별 여행과 진행 기록','Trips by member')}/>

    <Edge id="UI-01" d="M737 283H930" type="screen" label={t('응답 후 표시','After reply')} x={834} y={263}/>
    <Edge id="13" d="M1368 283H1498" type="screen" label={t('선택','Choose')} x={1433} y={263}/>
    <Edge id="14" d="M1675 211V165H1264M931 165H521V210" type="screen"/>
    <text x="1098" y="174" textAnchor="middle" fontSize="26" fontWeight="bold" fill={pens.screen}>{t('대화로 다시 수정','Edit in chat')}</text>
    <Edge id="02" d="M452 347V509" label={t('요청','Request')} x={535} y={439}/>
    <Edge id="04" d="M599 620H647V555H697"/>
    <Edge id="05" d="M647 620V687H697"/>
    <Edge id="08" d="M1074 555H1174"/>
    <Edge id="09" d="M1074 687H1174"/>
    <Edge id="12" d="M1272 510V348" label={t('서버 응답','Server reply')} x={1164} y={439}/>
    <Edge id="15" d="M1572 347V509" label={t('직접 저장','Save request')} x={1456} y={439}/>
    <Edge id="16" d="M1759 510V348" label={t('복원','Restore')} x={1672} y={439}/>
    <Edge id="03" d="M452 892V731" label={t('최근 성향','Latest profile')} x={565} y={819}/>
    <Edge id="06 07" d="M778 744V891" both label={t('장소 조회 · 후보','Search / results')} x={927} y={819}/>
    <Edge id="10 11" d="M1198 731V891" both type="weather" label={t('예보 요청 · 응답','Forecast / reply')} x={1346} y={819}/>
    <Edge id="17 18" d="M1553 731V891" both label={t('기록 · 조회','Write / read')} x={1675} y={819}/>
  </Canvas>
}

// 모바일에서는 전체를 먼저 보인다. 확대 후 방향키와 터치로 그림 안에서만 이동한다.
export function DiagramView({en,id,caption,children}) {
  const [large,setLarge]=useState(false)
  const view=useRef(null)
  function toggle() {
    view.current.scrollTo({left:0,top:0,behavior:'instant'})
    if (!large) view.current.focus({preventScroll:true})
    setLarge(!large)
  }
  return <div className="project-chart-wrap">
    <div className="project-chart-heading">
      <p>{caption}</p>
      <button type="button" onClick={toggle} aria-pressed={large} aria-controls={id}>
        <span aria-hidden="true">{large?'−':'＋'}</span>
        {large?(en?'Reset size':'원래 크기'):(en?'Enlarge diagram':'구조도 확대')}
      </button>
    </div>
    <div id={id} tabIndex="0" onKeyDown={event=>{
      if (event.key==='Escape' && large) {
        toggle()
        event.currentTarget.previousElementSibling.querySelector('button').focus()
      }
    }} ref={view} role="region"
      aria-label={en?'Diagram viewport':'구조도 탐색 영역'} data-large={large}>
      {children}
    </div>
  </div>
}
