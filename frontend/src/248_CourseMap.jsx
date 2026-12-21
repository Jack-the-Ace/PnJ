// [수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 상태별 분기.
// [PnJ 적용] 날짜별 동선을 설명하는 SVG와 순서 목록. 재생은 화면 표시만 바꾼다.
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { PlaceName } from './183_PlaceView.jsx'
import { layout, meters, routeOf } from './247_route_geometry.js'

// 지명이나 길찾기 의미가 없는 배경 그림이다. 멀리 있는 블록은 옅게, 방문할 장소만 짙게 그린다.
function Landscape({ w, h }) {
  const id=useId()
  const tree=id+'-tree',block=id+'-block'
  return <g aria-hidden="true">
    <defs>
      <g id={tree}>
        <ellipse cy="5" rx="7.5" ry="3.5" fill="#7c9e66" opacity=".32"/>
        <path d="M0 6V-4" stroke="#806641" strokeWidth="2.5"/>
        <ellipse cy="-4" rx="6.8" ry="8.5" fill="#79a974"/>
        <ellipse cx="-1.7" cy="-6" rx="5.5" ry="6.7" fill="#a7c989"/>
      </g>
      <pattern id={block} width="208" height="153" patternUnits="userSpaceOnUse" patternTransform="rotate(-27)">
        <rect width="208" height="153" fill="#fbf9ef"/>
        <g fill="#efeddf">
          <rect x="4" y="4" width="118" height="87" rx="8"/><rect x="130" y="4" width="74" height="87" rx="8"/>
          <rect x="4" y="99" width="75" height="50" rx="8"/><rect x="87" y="99" width="117" height="50" rx="8"/>
        </g>
        <path fill="#e7e5d5" fillRule="evenodd" d="M14 15h44v64H14z M24 27v33h22V27z M65 15h45v24H65z M66 46h24v33H66z M96 46h14v33H96z M141 14h52v37h-19V31h-33z M141 37h25v42h-25z M174 58h19v21h-19z M15 110h23v28H15z M45 110h22v28H45z M99 110h53v28H99z M159 110h34v28h-34z"/>
      </pattern>
    </defs>
    <rect width={w} height={h} fill={'url(#'+block+')'}/>
    <g fill="#dbe9cc">
      <path d={`M-5 ${h*.36}q50 10 63 55t-17 54l-46 12z`}/>
      <path d={`M${w*.35} -3q30 55 85 38l79-38z M${w+3} ${h*.47}q-74-39-85-5t85 74z`}/>
      <path d={`M${w*.26} ${h}q60-53 103-30l80 36z`}/>
    </g>
    <g strokeLinejoin="round" fill="none">
      {[['#f3eedb',17],['#fffef9',13],['#f3e6bd',2]].map(([stroke,size])=>
        <path key={stroke} stroke={stroke} strokeWidth={size} d={`M-8 ${h*.72}L${w*.35} ${h*.53}L${w*.72} -9 M${w*.19} ${h+8}L${w*.48} ${h*.69}L${w+8} ${h*.22} M${w*.8} -8L${w*.91} ${h*.3}L${w+8} ${h*.34}`}/>)}
      <path stroke="#fffdf6" strokeWidth="7" d={`M${w*.06} -5L${w*.16} ${h*.34}L${w*.45} ${h+8} M${w*.63} ${h+8}L${w*.58} ${h*.62}`}/>
    </g>
    <g opacity=".74">{[[.035,.51],[.078,.55],[.046,.59],[.49,.047],[.54,.068],[.34,.976],[.4,.95],[.965,.5],[.92,.47],[.977,.58],[.83,.091],[.077,.9]].map(([x,y],i)=>
      <use key={i} href={'#'+tree} transform={`translate(${x*w} ${y*h}) scale(${.62+i%3*.17})`}/>)}</g>
    <rect width={w} height={h} fill="#fffef7" opacity=".17"/>
    <g transform="translate(19 26)" fill="#4f6859"><text y="-4" fontSize="11" fontWeight="750" textAnchor="middle">N</text>
      <path d="M0 0l-5 15 5-3 5 3z"/><path d="M0 0v12l5 3z" fill="#8fac91"/></g>
  </g>
}

// SVG 도형은 각 업종의 표식이며 실제 시설 외관을 나타내지 않는다.
function Landmark({kind}) {
  const music=kind==='music', cafe=kind==='cafe'
  return <g aria-hidden="true" strokeLinejoin="round">
    <ellipse cx="32" cy="53" rx="29" ry="5" fill="#516644" opacity=".2"/>
    {kind==='stay'?<>
      <path fill="#c68055" d="M10 14h45v38H10z"/><path fill="#f3c486" d="M10 15h39v37H10z"/>
      <path fill="#28594e" d="M6 12h52v5H6zM24 39h13v13H24z"/>
      <path d="M13 39h34" stroke="#fff9de" strokeWidth="3"/>
      {[16,27,38].map(x=><path key={x} fill="#437774" stroke="#fff4d4" strokeWidth="1.7" d={`M${x} 21h6v6h-6z m0 9h6v6h-6z`}/>)}
      <rect x="20" y="1" width="20" height="14" rx="3" fill="#27634c" stroke="#fff6dc" strokeWidth="2"/>
      <path d="M26 4v8m8-8v8m-8-4h8" stroke="#fffce7" strokeWidth="2.6"/>
    </>:music?<>
      <path fill="#3e385a" d="M7 22l42-7 8 5v32H7z"/><path fill="#665075" d="M7 22l42-7v37H7z"/>
      <path fill="#ffd495" d="M10 26l36-6v15H10z"/><path fill="#514469" d="M12 27l32-5v11H12z"/>
      <path d="M18 41v9M40 41v9" stroke="#ec8c7f" strokeWidth="8"/>
      <path d="M29 41v11" stroke="#ffc684" strokeWidth="8"/>
      <path d="M26 27V11l12-3v16M26 15l12-3" stroke="#a6434b" fill="none" strokeWidth="3"/>
      <g fill="#a6434b"><circle cx="23" cy="27" r="4"/><circle cx="35" cy="24" r="4"/></g>
      <path d="M8 11l5 4M16 4l2 6M49 11l5-5" stroke="#e48358" strokeWidth="2.6" strokeLinecap="round"/>
    </>:kind==='park'?<>
      <path d="M4 51q16-19 29-9 17-16 28 10z" fill="#86b46a"/>
      {[15,45].map((x,i)=><g key={x} transform={`translate(${x} ${i*6})`}>
        <path d="M0 42V25" stroke="#8e623c" strokeWidth="4"/><ellipse cy="22" rx="12" ry="17" fill="#478568"/><ellipse cx="-3" cy="19" rx="9" ry="13" fill="#89b962"/>
      </g>)}
      <path d="M20 45h16m-13 0v7m11-7v7M20 41h16" stroke="#ad6744" strokeWidth="3"/>
    </>:kind==='art'?<>
      <path d="M5 20l49-9 5 4v30l-48 9-6-3z" fill="#346861"/>
      <path d="M8 22l44-8v28L8 49z" fill="#ffce86"/><circle cx="22" cy="29" r="6" fill="#d96044"/>
      <path d="M8 44l11-7 7 3 13-15 13 7v10L8 49z" fill="#6caaa3"/>
      <path d="M8 49l13-8 15 2 16-9v8z" fill="#337d74"/>
    </>:<>
      <path d="M9 24h46v28H9z" fill="#bc7f4a"/><path d="M9 24h40v28H9z" fill="#efbe7c"/>
      <path d="M14 34h13v12H14zM34 34h10v18H34z" fill="#46645d"/>
      {[0,1,2,3,4,5,6].map(i=><path key={i} fill={i%2?'#fff1cf':cafe?'#487e71':kind==='food'?'#cf593d':'#6385a1'} d={`M${14+5*i} 16h5l${-7+2*i+2} 11q-3.5 9-7 0z`}/>)}
      <ellipse cx="31" cy="14" rx="14" ry="9" fill="#ffefd0" stroke="#b47a43" strokeWidth="1.4"/>
      {cafe?<path d="M25 11h10v5q-5 7-10 0zm10 1q7 2 0 5" fill="#985438"/>:
        kind==='food'?<path d="M22 13h18q-8 14-18 0" fill="#b84c30"/>:<path fill="#42705b" d="M31 6l3 5 5 1-4 4 1 5-5-3-5 3 1-5-4-4 5-1z"/>}
    </>}
  </g>
}

const translate = ({x,y})=>'translate('+x+' '+y+')'
const describe = v => (v.num ? v.num+' · ' : '')+v.label
const isMain = path => !path.edge.extra

function Pin({entry, r, active, choose, last}) {
  const {pin,point,badge,caption:c,cluster}=entry
  const offset=badge?{x:badge.x-point.x,y:badge.y-point.y}:{x:0,y:0}
  const fill=last?'#b74923':'#20553f'
  const onClick=()=>choose(pin.num)
  const onKeyDown=e=>{
    if(e.key==='Enter'||e.key===' '){ e.preventDefault(); onClick() }
  }
  const events=pin.num ? {role:'button', tabIndex:0, 'aria-pressed':active,onClick,onKeyDown} : {}
  return <g className={(pin.num?'route-pin':'route-origin')+(active?' is-active':'')}
    transform={translate(point)} data-id={pin.id} data-number={pin.num} aria-label={describe(pin)} {...events}>
    <title>{describe(pin)}</title>
    {cluster && <><path stroke={fill} strokeWidth="1.7" d={'M0 0L'+offset.x+' '+offset.y}/><circle r="4" fill={fill}/></>}
    {(!cluster||badge) && <g transform={translate(offset)}>
      <circle className="route-ring" r={r+4} fill="transparent"/>
      <circle r={r} fill={fill} stroke="white" strokeWidth="2.2"/>
      <text fill="white" textAnchor="middle" y="0.35em" fontWeight="760" fontSize={r+1}>{pin.num||'H'}</text>
    </g>}
    {c && <g className="route-label" transform={translate({x:c.x-point.x,y:c.y-point.y})}>
      {c.size>0 && <g transform={'translate('+(-c.size/2)+' '+(-c.h/2)+') scale('+c.size/64+')'}><Landmark kind={pin.kind}/></g>}
      <text textAnchor="middle" y={c.h/2-4} fontSize={c.font} fill={active?'#943904':'#203d30'}
        fontWeight="730" stroke="#fffef5" strokeLinejoin="round" strokeWidth="4" paintOrder="stroke">{c.text}</text>
    </g>}
  </g>
}

function Diagram({diagram, w, h, active, choose, last, en}) {
  const {paths,labels,r}=diagram
  return <svg className="route-scene" viewBox={'0 0 '+w+' '+h} role="group"
    aria-label={en?'Visit order, north up':'북쪽이 위인 방문 순서 약도'}>
    <Landscape w={w} h={h}/>
    {paths.map(({i,d,edge,reverse,arrowT:t,pos,angle,smallArrow})=>{
      const extra=edge.extra
      const color=extra?'#79654b':reverse?'#c45425':'#236449'
      const selected=active && (edge.b.num===active || active===1 && edge.a.num===1) && !extra
      const data={'data-from':edge.a.id,'data-to':edge.b.id,'data-extra':extra}
      return <g key={i} fill="none" strokeLinecap="round">
        <path d={d} stroke="#fffdf5" strokeWidth={extra?5:8}/>
        <path className={extra==='return'?'route-return':extra?'route-transfer':'route-leg'} {...data}
          d={d} stroke={color} strokeWidth={extra?2.5:selected?6:4} strokeDasharray={extra?'5 6':undefined}/>
        {t && <path className="route-arrow" {...data} fill={color} stroke="#fffcf4" strokeWidth="1.5"
          strokeLinejoin="round" transform={translate(pos(t))+' rotate('+angle(t)+')'+(smallArrow?' scale(.5)':'')}
          d={extra?'M6 0L-5 -6V6Z':'M10 0L-8 -8L-5 0L-8 8Z'}/>}
      </g>
    })}
    {paths.map(({i,pill:p,reverse})=>p && <g key={i} transform={translate(p)}>
      <rect x={-p.w/2} y={-p.h/2} width={p.w} height={p.h} rx="10" fill="#fffef9" stroke={reverse?'#dca789':'#a8c2a8'}/>
      <text textAnchor="middle" y="4" fontSize={w<500?11:12} fontWeight="700" fill={reverse?'#973f14':'#234f38'}>{p.text}</text>
    </g>)}
    {labels.map((entry,i)=><Pin key={i} entry={entry} active={!!active && active===entry.pin.num}
      choose={choose} last={last>1 && last===entry.pin.num} r={r}/>)}
    <g className="route-traveler" visibility="hidden" pointerEvents="none">
      <circle r="12" fill="#ffab4d" opacity=".36"/><circle r="7" stroke="white" strokeWidth="2.5" fill="#de5c1e"/>
    </g>
  </svg>
}

// 재생은 경로 위의 강조선과 표식만 조절한다. 프레임마다 장소·링크를 다시 그리지 않는다.
function useJourney(panel, diagram, selected) {
  const playback=useRef(null)
  const entered=useRef(false)
  const previous=useRef(selected)
  const [state,setState]=useState('idle')
  const [active,setActive]=useState(null)
  const [reduce,setReduce]=useState(()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  useLayoutEffect(()=>{
    if(selected && !previous.current) panel.current.open=true
    if(!selected && previous.current) playback.current?.stopIfPlaying()
    previous.current=selected
  },[panel,selected])
  useEffect(()=>{
    if(!diagram) return
    const host=panel.current
    const scene=host.querySelector('.route-scene')
    const media=window.matchMedia('(prefers-reduced-motion: reduce)')
    const segments=diagram.paths.filter(isMain)
    const lines=[...host.querySelectorAll('.route-leg')]
    const marker=host.querySelector('.route-traveler')
    let frame,playing=false
    const reset=()=>{
      playing=false
      window.cancelAnimationFrame(frame)
      for (const line of lines) {
        line.style.removeProperty('stroke-dasharray')
        line.style.removeProperty('stroke-dashoffset')
      }
      marker?.setAttribute('visibility','hidden')
    }
    const finish=(num=null)=>{
      entered.current=true
      reset()
      setActive(num)
      setState('done')
    }
    const stopIfPlaying=()=>{ if(playing)finish() }
    // 큰 화면에 여러 날짜가 함께 보일 때에도 한 여행 안에서 표식 하나만 움직인다.
    const schedule=host.closest('.guide-schedule')
    const takeOver=event=>{if(event.target!==host) stopIfPlaying()}
    const play=()=>{
      if (!lines.length || media.matches || !host.open) return finish()
      reset()
      entered.current=true
      host.dispatchEvent(new window.Event('pnj-route-play',{bubbles:true}))
      playing=true
      setState('playing')
      setActive(segments[0].edge.a.num)
      const lengths=lines.map(line=>line.getTotalLength())
      const biggest=Math.max(...lengths)
      lines.forEach((line,i)=>{
        line.style.strokeDasharray=lengths[i]+' '+lengths[i]
        line.style.strokeDashoffset=lengths[i]
      })
      // 누락된 좌표 양쪽의 이동은 건너뛰고, 다음 확인 구간의 출발점에서 다시 시작한다.
      let index=0,start=null,arrived=false
      function tick(now) {
        const line=lines[index],length=lengths[index],edge=segments[index].edge
        if (start===null) start=now
        const duration=410+480*length/biggest
        const t=Math.min(1,(now-start)/duration)
        const point=line.getPointAtLength(length*t)
        line.style.strokeDashoffset=length*(1-t)
        marker.setAttribute('transform',translate(point))
        marker.setAttribute('visibility',t===1?'hidden':'visible')
        if (t===1 && !arrived) {
          arrived=true
          setActive(edge.b.num)
        }
        if (now-start>duration+175) {
          if (++index===lines.length) return finish()
          start=null
          arrived=false
          setActive(segments[index].edge.a.num)
        }
        frame=window.requestAnimationFrame(tick)
      }
      frame=window.requestAnimationFrame(tick)
    }
    playback.current={play,finish,stopIfPlaying}
    const visibility=()=>{ if(document.hidden) stopIfPlaying() }
    const beyond=()=>{ if(!host.closest('dialog')) stopIfPlaying() }
    document.addEventListener('pnj-travel-open',beyond)
    const motion=()=>{setReduce(media.matches); if(media.matches) finish()}
    const toggle=()=>{if(!host.open) finish()}
    const observer=new window.IntersectionObserver(([entry])=>{
      if (!entry.isIntersecting || entry.intersectionRatio<.48) stopIfPlaying()
      else if(!entered.current && host.open && !document.hidden && (!document.querySelector('dialog.trip-editor[open]') || host.closest('dialog'))) play()
    },{threshold:[0,.48]})
    if(!lines.length || media.matches || entered.current) finish()
    if(scene) observer.observe(scene)
    document.addEventListener('visibilitychange',visibility)
    media.addEventListener('change',motion)
    host.addEventListener('toggle',toggle)
    schedule?.addEventListener('pnj-route-play',takeOver)
    return ()=>{
      reset()
      observer.disconnect()
      playback.current=null
      host.removeEventListener('toggle',toggle)
      schedule?.removeEventListener('pnj-route-play',takeOver)
      document.removeEventListener('pnj-travel-open',beyond)
      media.removeEventListener('change',motion)
      document.removeEventListener('visibilitychange',visibility)
    }
  },[diagram,panel])
  return {state,active,reduce,play:()=>playback.current?.play(),choose:num=>playback.current?.finish(num)}
}

function EdgeList({edges,en,active}) {
  const extra=en?{start:'Departure',return:'Return to stay',checkout:'Check-out'}:
    {start:'출발',return:'숙소 복귀',checkout:'퇴실'}
  const modes=en?{walk:'Walk',transit:'Transit',drive:'Drive'}:{walk:'도보',transit:'대중교통',drive:'차량'}
  // 좌표가 없을 때만 같은 근거끼리 막대 길이를 비교한다.
  const basis=edges.every(e=>e.path)?'path':edges.some(e=>e.straight)?'straight':'path'
  const longest=Math.max(0,...edges.map(e=>e[basis]||0))
  const bars=longest>0 && !edges.some(e=>e.a.located && e.b.located)
  return <>
    {bars && <p>{en?'Distance comparison only, no direction shown':'방향을 나타내지 않는 거리 비교'} · {basis==='path'?en?'Route':'경로':en?'Straight line':'직선'}</p>}
    <ol className="route-segments">
      {edges.map(({a,b,leg,straight,path,minutes,extra:kind},i)=>{
        const selected=active && !kind && (b.num===active || active===1 && a.num===1)
        return <li key={i} data-from={a.id} data-to={b.id} data-extra={kind} className={selected?'is-active':''}>
          <span>{kind && <strong>{extra[kind]} · </strong>}
            {describe(a)} → {describe(b)}</span>
          <span>{path ? (en?'Route ≈ ':'경로 약 ')+meters(path,en) :
            straight ? (en?'Direct ≈ ':'직선 약 ')+meters(straight,en) : en?'Distance unknown':'거리 미확인'}
            {modes[leg.mode] && ' · '+modes[leg.mode]}
            {minutes>0 && (en?' est. '+minutes+' min':' 추정 '+minutes+'분')}
            {path && (/^https?:\/\//i.test(leg.source_url) ?
              <> · <a href={leg.source_url} rel="noopener noreferrer" target="_blank">{en?'Source':'경로 출처'} ↗</a></> :
              <small> · {(en && leg.basis_en)||leg.basis||(en?'Source unknown':'출처 미확인')}</small>)}
          </span>
          {bars && edges[i][basis]>0 && <div className="route-track"><i className="route-bar" style={{width:100*edges[i][basis]/longest+'%'}}/></div>}
        </li>
      })}
    </ol>
  </>
}

function MapPanel({day,course,selected,en}) {
  const panel=useRef(null)
  const [w,setWidth]=useState(0)
  useLayoutEffect(()=>{
    const observer=new window.ResizeObserver(([entry])=>{
      const size=Math.floor(entry.contentRect.width)
      if(size>0) setWidth(size)
    })
    observer.observe(panel.current)
    return ()=>observer.disconnect()
  },[])
  const h=w>=500?326:296
  const model=useMemo(()=>routeOf(day,course,en),[day,course,en])
  const {visits,edges,straight,path,gaps}=model
  const diagram=useMemo(()=>w?layout(model,w,h):null,[model,w,h])
  const {state,active,play,choose,reduce}=useJourney(panel,diagram,selected)
  const playing=state==='playing'
  const drawable=visits.some(s=>s.located)
  const back=edges.some(e=>e.extra==='return')
  const last=visits.at(-1)?.num
  return <details open className="mode-map" ref={panel} data-state={state}>
    <summary>{en?'Estimate distances between stops':'동선 간의 거리 짐작해보기'}</summary>
    {!reduce && diagram?.paths.some(isMain) &&
      <button type="button" className={playing?'route-stop':'route-replay'} onClick={playing?()=>choose(null):play}>
        <span aria-hidden="true">{playing?'■':'↻'}</span> {playing?en?'Stop':'정지':en?'Replay':'다시 보기'}
      </button>}
    {visits.length===0 ? <p>{en?'No assigned stops for this day.':'이날은 배정된 방문 장소가 없어요.'}</p> :
    <>
      {drawable && <div className="route-canvas" style={{height:h}}>
        {diagram && <Diagram {...{diagram,w,h,active,choose,last,en}}/>}
      </div>}
      {drawable && <div className="route-key">
        <div><b>{en?'Coordinate sketch':'좌표 기반 약도'}</b>
          {(path || straight) && <span>{path?en?'Route total ≈ ':'경로 합계 약 ':en?'Direct total ≈ ':'직선 합계 약 '}{meters(path||straight,en)}
            {back ? en?' (excl. return)':' (숙소 복귀 제외)' : edges.some(e=>e.extra) && (en?' (numbered stops only)':' (번호 구간만)')}</span>}
          <small>{en?'Lines show order. Actual routes may differ.':'방문 순서 표시용으로 실제 경로와 다를 수 있어요.'}
            {edges.some(e=>e.path) && (en?' ↝ Route distance':' ↝ 경로 거리')}
            {back && (en?' · Dashed return to stay':' · 점선은 숙소 복귀')}</small>
        </div>
      </div>}
      <ol className="route-stop-list" aria-label={en?'Stops in order':'방문 순서'}>
        {visits.map(v=><li key={v.num} data-id={v.id} className={active===v.num?'is-active':''}>
          <button type="button" aria-label={describe(v)} aria-pressed={active===v.num} onClick={()=>choose(v.num)}>{v.num}</button>
          <PlaceName place={v.place} en={en}/>
          {!v.located && <small>{en?'Location unknown':'위치 미확인'}</small>}
        </li>)}
      </ol>
      {gaps && <p>{en?'An intermediate stop needs confirmation. The affected segments are shown separately.':'중간 지점을 확인해야 하는 구간은 직통으로 잇지 않았어요.'}</p>}
      {edges.length>0 && <details className="segment-details" open={!drawable}><summary>{en?'Leg distances':'구간별 거리'}</summary><EdgeList edges={edges} active={active} en={en}/></details>}
    </>}
  </details>
}

export function CourseMap(props) {
  // 실제 일정이 바뀔 때만 새 패널을 연다. 같은 여행에서 언어·진행 표시만 바뀌면 접힘 상태를 보존한다.
  const {day,course,style}=props
  const key=JSON.stringify([props.planId,course.id,style,day.day_index,day.date,day.stops.map(s=>s.place.id)])
  return <MapPanel key={key} {...props}/>
}
