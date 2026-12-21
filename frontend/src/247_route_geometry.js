// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 집합.
// [PnJ 적용] 날짜별 방문 순서와 이동 근거를 대조하고, 실제 좌표를 동일 축척으로 투영한다.

const rad = Math.PI / 180
const earth = 6371000
const known = p => Number.isFinite(p?.lat) && Math.abs(p.lat) <= 90 &&
  Number.isFinite(p.lon) && Math.abs(p.lon) <= 180 && (p.lat !== 0 || p.lon !== 0)
const positive = n => Number.isFinite(n) && n > 0

// 053과 같은 지구 반경. 아주 가까운 점도 계산할 수 있게 하버사인 공식을 쓴다.
function distance(a, b) {
  const d = Math.sin((a.lat-b.lat)*rad/2)**2 +
    Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lon-b.lon)*rad/2)**2
  return 2*earth*Math.asin(Math.min(1,Math.sqrt(d)))
}

export function meters(n, en) {
  if (!positive(n)) return en?'Unknown':'미확인'
  if (n<1) return en?'<1 m':'1m 미만'
  return n >= 1000 ? +(n/1000).toFixed(2)+'km' : Math.round(n)+'m'
}

function kind(stop, label) {
  const p = stop.place
  const type = [p.category,...(p.tags || []),label].join(' ')
  if (/벽화|예술/.test(p.name_ko) && /거리|관광지/.test(type)) return 'art'
  if (/숙박|호텔|모텔|체크인|숙소/.test(type)) return 'stay'
  if (/클럽|음악과 춤|자유 댄스|공연/.test(type)) return 'music'
  if (/카페|커피|제과/.test(type)) return 'cafe'
  if (stop.role==='meal'||/식사|식당|음식점|한식|맛집/.test(type)) return 'food'
  if (/시장|쇼핑|기념품|상점/.test(type)) return 'shop'
  if (/미술|문화|전시|박물|체험/.test(type)) return 'art'
  if (/산책|공원|조깅|자연|거리/.test(type)) return 'park'
  return 'place'
}

function segment(a,b,leg={},extra) {
  const direct = known(a.place) && known(b.place) ? distance(a.place,b.place) : null
  // 짧은 구간을 반올림한 0m, 보행 가정으로 만든 수치, 차단된 구간을 경로 실측으로 오해하지 않는다.
  const straight = direct===0 ? null : positive(leg.straight_m) ? leg.straight_m : direct
  const path = positive(leg.distance_m) && !['planning_estimate','unknown'].includes(leg.status) ? leg.distance_m : null
  return {a,b,extra,straight,path,leg,minutes:leg.travel_min ?? leg.max_minutes ?? null}
}

// 방문지에 없는 숙소 출발·퇴실·복귀는 별도 구간이다. 호텔로 되돌아가도 새 번호를 만들지 않는다.
export function routeOf(day,course,en=false) {
  const name = p => (en && p?.name_en) || p?.name_ko
  const stops = day.stops || []
  const places = new Map((course?.days || [day]).flatMap(d=>(d.stops||[]).map(s=>[s.place.id,s.place])))
  let step=0
  const visits = stops.map((stop,i)=>{
    const place=stop.place
    const row=day.route_steps?.findIndex((s,index)=>index>=step && s.place_id===place.id)
    if (row>=0) step=row+1
    const slot=day.slots?.find(s=>s.status==='visit' && s.id===place.id)
    return {id:place.id,place,num:row>=0?row+1:i+1,label:name(place),kind:kind(stop,slot?.label),located:known(place)}
  })
  const legs=day.legs || [], edges=[], extras=new Map()
  const via = (id,role)=>{
    const place=places.get(id)
    const label=name(place) || (role==='start' ? en?'Starting point':'출발지' : en?'Checkout location':'퇴실할 숙소')
    const point={id,place,label,located:known(place),kind:'stay'}
    if (point.located && !visits.some(s=>s.id===id)) extras.set(id,point)
    return point
  }
  let cursor=0
  // 현재 순번에 해당하는 구간만 소비한다. 동일 ID가 복수 등장해도 앞의 이동을 재사용하지 않는다.
  for (const [index,b] of visits.entries()) {
    const a=visits[index-1]
    const slots=day.slots || []
    const k=slots.findIndex(s=>s.id===a?.id)
    const h=slots.findIndex(s=>s.id===b.id)
    const gap=a && (b.num!==a.num+1 || (k>=0 && h>k && slots.slice(k+1,h).some(s=>s.status==='missing')))
    const j=legs.findIndex((l,i)=>i>=cursor && l.to_id===b.id && !l.return)
    if (j>=0) {
      const chain=legs.slice(cursor,j+1)
      cursor=j+1
      const linked=!gap && (a ? chain[0].from_id===a.id :
        !visits.some(v=>v.id===chain[0].from_id)) &&
        chain.every((l,i)=>!i || chain[i-1].to_id===l.from_id)
      if (linked && (a || chain[0].from_id!==b.id)) {
        let previous=a || via(chain[0].from_id,'start')
        for(const [i,leg] of chain.entries()){
          const next=i===chain.length-1?b:via(leg.to_id,'checkout')
          edges.push(segment(previous,next,leg,!a?'start':chain.length>1?'checkout':undefined))
          previous=next
        }
        continue
      }
    }
    // 232의 미정 단계나 일정 중간의 누락을 건너뛰어 직통 이동으로 만들지 않는다.
    if (a && !gap) edges.push(segment(a,b))
  }
  const last=visits.at(-1)
  for (const leg of legs.slice(cursor)) {
    if (last && leg.return && leg.from_id===last.id) {
      edges.push(segment(last,visits.find(v=>v.id===leg.to_id)||via(leg.to_id,'return'),leg,'return'))
    }
  }
  const main=edges.filter(e=>!e.extra)
  const sum=key=>main.length && main.length===visits.length-1 && main.every(e=>positive(e[key])) ?
    main.reduce((n,e)=>n+e[key],0) : null
  return {visits,edges,extras:[...extras.values()],straight:sum('straight'),path:sum('path'),
    frame:(day.optional_stops || []).map(s=>s.place).filter(known),
    gaps:visits.length>1 && main.length<visits.length-1}
}

function project(points,frame,w,h) {
  if (!points.length) return new Map()
  // 같은 원안의 선택 방문도 축척 계산에만 포함해 모드를 바꿀 때 공통 지점이 뛰지 않게 한다.
  const all=[...points.map(v=>v.place),...frame]
  const mid=(min,max)=>(min+max)/2
  const lon=all.map(p=>p.lon),lat=all.map(p=>p.lat)
  const west=Math.min(...lon),east=Math.max(...lon),north=Math.max(...lat),south=Math.min(...lat)
  const cos=Math.cos(mid(north,south)*rad)
  const scale=Math.min((w-2*Math.min(w*.202,86))/Math.max(.0003,(east-west)*cos),
    (h-2*(w<430?56:52))/Math.max(.0003,north-south))
  return new Map(points.map(v=>[v,{x:w/2+(v.place.lon-mid(west,east))*cos*scale,
    y:h/2+(mid(north,south)-v.place.lat)*scale}]))
}

const apart=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
const dot=(v,u)=>v.x*u.x+v.y*u.y
const dir=(a,b)=>({x:b.x-a.x,y:b.y-a.y})
const at=(a,v,t)=>({x:a.x+v.x*t,y:a.y+v.y*t})
function arc(a,b,bend) {
  const d=dir(a,b),len=apart(a,b),normal={x:-d.y/len,y:d.x/len}
  const ctrl=at(at(a,d,.5),normal,2*bend)
  const pos=t=>at(at(a,d,t),normal,4*t*(1-t)*bend)
  const angle=t=>Math.atan2(d.y+normal.y*4*bend*(1-2*t),d.x+normal.x*4*bend*(1-2*t))*180/Math.PI
  return {d:'M'+a.x+' '+a.y+' Q'+ctrl.x+' '+ctrl.y+' '+b.x+' '+b.y,pos,angle,normal}
}

// 2→3 사이에 후속 지점이 있으면 굽힘 방향과 여백을 후보별로 비교한다.
// 핀 중심과 거리 수치는 변하지 않는다. 역행/복귀는 앞 구간과 선을 나눈다.
function curves(edges,points,w,h) {
  const result=[], all=[...points.values()]
  for (const [i,edge] of edges.entries()) {
    const a=points.get(edge.a), b=points.get(edge.b)
    if (!a || !b || apart(a,b)<2) continue
    const len=apart(a,b), vector=dir(a,b)
    const prev=result.at(-1)
    const reverse=prev && dot(prev.vector,vector)<-.65*prev.len*len
    const lift=Math.min(len*.26,Math.max(28,Math.min(w,h)*.16))
    const candidates=edge.extra==='return' || reverse ? [-.5,.5,-1,1] : [0,-.95,.95,-1.55,1.55]
    let best
    for(const m of candidates){
      const path=arc(a,b,m*lift)
      const trace=Array.from({length:25},(_,j)=>path.pos((j+1)/26))
      let cost=Math.abs(m)*5
      for(const p of trace){
        if (p.x<8 || p.x>w-8 || p.y<8 || p.y>h-8) cost+=300
        if(all.some(c=>apart(c,a)>4 && apart(c,b)>4 && apart(c,p)<23)) cost+=18
        if(result.some(line=>line.trace.some(q=>apart(q,p)<10))) cost+=6
      }
      if (!best || cost<best.cost) best={...path,cost,trace}
    }
    result.push({...best,i,vector,len,edge,reverse})
  }
  // 숙소 복귀선이 주 동선을 가로지르는 경우 교차점에서 조금 떨어진 곳에 방향을 표시한다.
  for (const line of result) {
    const choices=[.52,.42,.62,.33,.7].filter(t=>all.every(p=>apart(p,line.pos(t))>20))
    line.arrowT=choices.find(t=>result.every(other=>line===other ||
      other.trace.every(p=>apart(line.pos(t),p)>14))) || choices[0]
    if (!line.arrowT && line.len>=17 && line.len<27) {
      line.arrowT=.5
      line.smallArrow=true
    }
  }
  return result
}

function labelSize(text,size) {
  return [...text].reduce((n,c)=>n+size*(c.charCodeAt(0)>255?1.02:c===' ' ? .36 : .65),0)
}

export function layout(model,w,h) {
  const narrow=w<500, r=narrow?12:15
  const pins=[...model.visits,...model.extras].filter(p=>p.located)
  const points=project(pins,model.frame,w,h)
  const paths=curves(model.edges,points,w,h)
  const boxes=[]
  function reserve(p,width,height){
    const box={...p,w:width,h:height}
    boxes.push(box)
    return box
  }
  const collides=(p,width,height)=>boxes.some(b=>Math.abs(b.x-p.x)<(b.w+width)/2+2 &&
    Math.abs(b.y-p.y)<(b.h+height)/2+2)
  const fits=(p,width,height)=>p.x-width/2>3 && p.x+width/2<w-3 && p.y-height/2>3 &&
    p.y+height/2<h-3 && !collides(p,width,height)
  reserve({x:19,y:26},33,48)
  for(const l of paths){
    for(const p of l.trace) reserve(p,8,8)
    if(l.arrowT)reserve(l.pos(l.arrowT),l.smallArrow?10:20,l.smallArrow?10:20)
  }
  for(const p of points.values())reserve(p,r*2+4,r*2+4)
  const labels=pins.map(pin=>({pin,point:points.get(pin)}))
  // 근접한 핀에는 실제 중심을 가리키는 외부 번호표를 둔다.
  for (const entry of labels) {
    const p=entry.point
    if (!labels.some(t=>entry!==t && apart(t.point,p)<2*r+3))continue
    entry.cluster=true
    for(const jump of [36,54,72,90]) {
      const spot=Array.from({length:12},(_,j)=>({x:p.x+jump*Math.cos(j*Math.PI/6),y:p.y+jump*Math.sin(j*Math.PI/6)}))
        .find(a=>fits(a,r*2,r*2))
      if (spot){entry.badge=reserve(spot,2*r,2*r);break}
    }
  }
  // 숫자와 구간 길이를 먼저 보호하고, 여백이 남을 때만 지도 안의 짧은 이름과 그림을 더한다.
  for(const line of paths){
    const {edge}=line
    if(edge.extra || !(edge.path || edge.straight)) continue
    const text=(edge.path?'↝ ':'')+meters(edge.path||edge.straight)
    const width=labelSize(text,narrow?11:12)+(narrow?10:17)
    for(const offset of [20,-20,28,-28,33,-33,36,-36,42,-42,49,-49]){
      for(const t of [.5,.35,.65,.22,.78]){
        const c=at(line.pos(t),line.normal,offset)
        if(fits(c,width,22)){
          line.pill={...reserve(c,width,22),text}
          break
        }
      }
      if(line.pill)break
    }
  }
  for(const entry of labels) {
    if(entry.cluster && !entry.badge) continue
    const a=entry.badge||entry.point, font=narrow?12:14
    const label=entry.pin.label || ''
    const sides=a.x<w/2?[-1,1]:[1,-1]
    const positions=[[sides[0],0],[sides[1],0],[0,1],[0,-1],[sides[0],1],[sides[1],1],[sides[0],-1],[sides[1],-1]]
    const offsets=positions.flatMap(([x,y])=>!x || !y ? [[x,y]] :
      [[x,y],[x*.55,y],[x,y*.55],[x*1.35,y],[x,y*1.35]])
    // 줄인 이름이나 작은 그림을 쓸 때도 전체 이름과 링크는 약도 아래 그대로 남는다.
    const formats=narrow ? [[35,9],[32,6],[29,5],[28,4],[27,3],[26,0],[0,5]] : [[64,14],[48,10],[36,6],[0,8]]
    for(const [size,limit] of formats){
      const text=!limit?'':label.length>limit?label.slice(0,limit-1).trim()+'…':label
      const width=Math.max(size,labelSize(text,font)+7)
      const height=(text?font+5:0)+size
      for(const [dx,dy] of offsets){
        const x=a.x+dx*(width/2+r+6)
        const y=a.y+dy*(height/2+r+6)
        const center={x:Math.min(w-width/2-6,Math.max(width/2+6,x)),y:Math.min(h-height/2-6,Math.max(height/2+6,y))}
        if(fits(center,width,height)){
          entry.caption={...reserve(center,width,height),text,size,font}
          break
        }
      }
      if(entry.caption)break
    }
  }
  return {labels,paths,r}
}
