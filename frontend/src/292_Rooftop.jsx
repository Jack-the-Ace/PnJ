// 역할: 212의 선택 무대 한 번에만 유효한 서울 풍경과 전환 버튼. 친구·회원·저장 상태와 분리한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08/02 조건 분기 94~116행.
// [PnJ 적용] 제공 시안의 별도 하늘과 바닥, 디코딩 뒤 전환 원칙을 React 수명에 맞췄다.
/* global URL:readonly */
import { useRef, useState } from 'react'

// 개발 서버에서도 이미지 모듈을 미리 불러오지 않는다. 밤을 누른 뒤에만 번들 경로를 사용한다.
function prepare(image) {
  const nightUrl = new URL('./images/Seoul/Seoul-night.webp', import.meta.url).href
  if (image.decode) {
    image.src = nightUrl
    return image.decode()
  }
  return new Promise((resolve, reject) => {
    image.onload = resolve
    image.onerror = reject
    image.src = nightUrl
  }).finally(() => { image.onload = image.onerror = null })
}

export function useRooftop() {
  const [state, setState] = useState('day')
  const imageRef = useRef(null)
  const cache = useRef(null)
  const turn = useRef(0)

  async function choose(mode) {
    const id = ++turn.current
    if (mode === 'day') {
      setState('day')
      return
    }
    const image = imageRef.current
    if (!image || state === 'night') return
    setState('loading')
    try {
      // 연속 클릭은 같은 디코딩을 기다리고, 닫거나 낮으로 돌아가면 이전 완료 신호는 무시한다.
      if (!cache.current) {
        cache.current = prepare(image).catch(error => {
          image.removeAttribute('src')
          cache.current = null
          throw error
        })
      }
      await cache.current
      if (turn.current === id && imageRef.current === image) setState('night')
    } catch {
      if (turn.current === id && imageRef.current === image) setState('error')
    }
  }
  return { state, imageRef, choose }
}

// [추가 개념] 먼 건물과 창문을 고정된 벡터 경로 몇 개로 묶는다. 렌더링마다 새 점을 찍거나
// 크기 변경을 구독하지 않아도 똑같은 창문이 확대된다. 관광 지도나 실제 위치를 나타내지 않는다.
function cityRow(layer) {
  const windows = ['', '', '']
  let blocks = '', sides = '', lights = ''
  for (let i=0, x=-5; x<1000; i++) {
    const w = 6 + (i*7 + layer*11) % 13
    const peak = x < 305 || (x > 475 && x < 625)
    const h = (16 + (i*19 % 27) + (peak ? i*13 % 47 : 0)) * (1-layer*.22)
    const y = 340 - Math.round(x>680 ? h*.51 : h)
    blocks += 'M'+x+' '+y+'h'+w+'V340H'+x+'Z'
    sides += 'M'+(x+1)+' '+y+'V340'
    if (i%7===1 && layer===0) lights += 'M'+(x+3)+' '+(y-2)+'h1'
    for (let c=2; c<w-1; c+=3) {
      for (let r=y+3; r<340; r+=4) {
        const slot = ((r*x + i*29 + c*11 + r*c) % 17)
        if (slot<6) windows[slot%3] += 'M'+(x+c)+' '+r+'h1.3'
      }
    }
    x+=w
  }
  return <g key={layer}>
    <path d={blocks} fill={['#434868','#313c5b','#1a2740'][layer]}/>
    <path d={sides} stroke="#ffefdd" opacity=".14"/>
    {windows.map((d,i)=><path key={i} d={d} stroke={['#ffd299','#fff0ce','#abd7ff'][i]} strokeWidth="1.25" opacity={.45+layer*.12}/>)}
    <path d={lights} stroke="#ffb482" strokeWidth="2" strokeLinecap="round"/>
  </g>
}

// 원경의 광량과 채도는 인물 레이어에 상속하지 않는다. 벡터 장식은 같은 경로를 재사용한다.
const skyline = <svg className="roof-city" viewBox="0 0 1000 340" preserveAspectRatio="none" aria-hidden="true">
  <path fill="#56506a" opacity=".57" d="M0 286Q46 254 98 282T217 288T352 297T485 273T642 296L772 340H0Z"/>
  <path fill="#393e5d" d="M0 305Q75 284 144 305T290 307T487 302T641 312L690 340H0Z"/>
  {[0,1,2].map(cityRow)}
</svg>

function SkyIcon({night}) {
  return <svg width="22" height="22" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.9"
    strokeLinecap="round" strokeLinejoin="round" fill="none" aria-hidden="true">
    {night ? <>
      <path d="M21.6 14.1A9.7 9.7 0 0 1 9.9 2.4a8.7 8.7 0 0 0 11.7 11.7Z"/>
      <path d="m17 2 .9 2.5 2.5.9-2.5 1L17 9l-1-2.6-2.5-1 2.5-.9Z" strokeWidth="1" fill="currentColor"/>
    </> : <>
      <circle cx="12" cy="12" r="4.3"/>
      <path d="M12 1.5V4m0 16v2.5M1.5 12H4m16 0h2.5M4.5 4.5l1.8 1.8m11.4 11.4 1.8 1.8m0-15-1.8 1.8M6.3 17.7l-1.8 1.8"/>
    </>}
  </svg>
}

// [PnJ 적용] 두 파일은 주소만 등록한다. 먼저 새 원경을 쓰고 오류가 날 때만
// 예전 수채화를 요청한다. 두 번째 실패는 기본 바탕으로 끝내며 같은 창에서 반복하지 않는다.
const dayArt = {
  'seoul-morning': new URL('./images/Seoul/Seoul-day-rooftop.webp', import.meta.url).href,
  legacy: new URL('./images/Seoul/Seoul-day.webp', import.meta.url).href,
}

export function Rooftop({ roof, preview, en, children }) {
  const [art, setArt] = useState('seoul-morning')
  const {state, imageRef, choose} = roof
  const night = state === 'night'
  return <div className="friend-scene" data-preview={preview} data-roof={night?'night':'day'} data-day-art={art}>
    <div className="roof-view" aria-hidden="true">
      <div className="day-sky">
        {dayArt[art] && <img key={art} src={dayArt[art]} alt="" draggable={false}
          onError={()=>setArt(art==='seoul-morning'?'legacy':'plain')}/>}
      </div>
      <div className="night-sky">
        <img ref={imageRef} alt="" draggable={false}/>
        {skyline}
      </div>
    </div>
    <div className="friend-ground" aria-hidden="true">
      <svg viewBox="0 0 960 200" preserveAspectRatio="none" fill="none">
        <path d="M0 44H960M0 114H960M185 0L-220 200M303 0L60 200M421 0L340 200M539 0L620 200M657 0L900 200M775 0L1180 200"/>
      </svg>
    </div>
    {children}
    <div className="roof-switch" role="group" aria-label={en?'Seoul backdrop':'서울 배경'}>
      <button type="button" data-mode="day" aria-pressed={!night} aria-label={en?'Seoul by day':'서울의 낮'}
        onClick={()=>choose('day')}><SkyIcon/>{en?'Day':'낮'}</button>
      <button type="button" data-mode="night" aria-pressed={night} aria-busy={state==='loading'}
        aria-label={en?'Seoul at night':'서울의 밤'} onClick={()=>choose('night')}>
        <SkyIcon night/>{en?'Night':'밤'}
      </button>
    </div>
  </div>
}
