// 역할: 여행 화면의 일차·편집 항목을 화면 내 이동으로 연결한다.
// [수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 상태별 분기.
// [PnJ 적용] 비교와 상세의 현재 일차에 따라 이동만 요청하고 추천과 저장은 호출하지 않는다.
import { useEffect, useId, useRef, useState } from 'react'
import { Icon } from './011_TravelArt.jsx'
import './255_shortcuts.css'

// 브라우저에 남기는 값은 UI 설정뿐이다. 저장소를 차단한 창에서도 이번 설정은 적용한다.
const motionSetting='pnj.shortcut.reduce'
function readReduced() {
  try { return window.localStorage.getItem(motionSetting)==='true' }
  catch { return false }
}

// 같은 일차가 여러 코스에 있고 모바일에서 비교 탭이 바뀔 수 있다.
// 이전 탭의 좌표를 저장하지 않고 매번 실제 보이는 행만 찾는다.
function visibleTargets(main) {
  return [...main.querySelectorAll('[data-jump]')].filter(node => node.getClientRects().length)
}

export function TripShortcuts({ en, days, activeDay, onDay, onEdit, busy, onAmend, onDaily }) {
  const nav = useRef(null)
  const sheet=useRef(null)
  const [reduced,setReduced]=useState(readReduced)
  const [mobile,setMobile]=useState(()=>window.matchMedia('(width < 1280px)').matches)
  const frame = useRef(0)
  const destination = useRef('')
  const id = useId()
  const [expanded, setExpanded] = useState(false)
  const [current, setCurrent] = useState('')
  const title = en ? 'Shortcuts' : '바로가기'
  const edits = onEdit ? [
    ['dates', en ? 'Edit dates' : '날짜 수정'],
    ['style', en ? 'Edit places' : '여행지 수정'],
    ['mood', en ? 'Edit mood' : '기분 수정'],
    ['friend', en ? 'Friend' : '친구 변경'],
    ['refine', en ? 'Refine trip' : '다시 추천'],
  ] : []
  const links = [
    ['courses', en ? 'Courses' : '코스'],
    ...days.map(day => ['day-' + day, en ? 'Day ' + day : day + '일차']),
    ...edits,
  ]

  useEffect(() => {
    const main = nav.current.closest('main')
    let tick = 0
    function readPosition() {
      tick = 0
      const nodes = visibleTargets(main)
      const height = window.innerHeight
      const end = Math.max(0, document.documentElement.scrollHeight - height)
      const top = window.scrollY <= 1
      const bottom = window.scrollY >= end - 1
      const readingLine = Math.max(82, height * .2)
      const target = destination.current
      const focused = document.activeElement.closest('[data-jump]')
      let active = top ? 'top' : bottom ? 'bottom' : 'courses'
      let best = -Infinity
      for (const node of nodes) {
        const key = node.dataset.jump
        const rect = node.getBoundingClientRect()
        // 페이지 끝에서는 마지막 일차가 맨 위에 닿지 못해도 이동한 항목을 표시한다.
        if (key === target && rect.bottom > 0 && rect.top < height &&
            (bottom || Math.abs(rect.top - parseFloat(window.getComputedStyle(node).scrollMarginTop)) < 2)) {
          active = key
          break
        }
        if (node === focused && node.matches(':focus-within') && rect.top < height && rect.bottom > 0 &&
            document.activeElement.matches('input,textarea,select')) {
          active = key
          break
        }
        if (!top && !bottom && rect.top <= readingLine && rect.top > best) {
          best = rect.top
          active = key
        }
      }
      setCurrent(active)
    }
    const observe = () => { if (!tick) tick = window.requestAnimationFrame(readPosition) }
    const resize = new window.ResizeObserver(observe)
    resize.observe(main)
    window.addEventListener('scroll', observe, { passive: true })
    window.addEventListener('resize', observe)
    main.addEventListener('focusin', observe)
    observe()
    return () => {
      window.cancelAnimationFrame(frame.current)
      window.cancelAnimationFrame(tick)
      resize.disconnect()
      window.removeEventListener('scroll', observe)
      window.removeEventListener('resize', observe)
      main.removeEventListener('focusin', observe)
    }
  }, [])

  useEffect(() => {
    const el=nav.current
    const media=window.matchMedia('(width < 1280px)')
    const root=document.documentElement
    function switchLayout(){
      sheet.current?.close()
      setExpanded(false)
      setMobile(media.matches)
    }
    function stopDrag() { delete el.dataset.drag }
    function syncMotion(e) {
      if(e.key===motionSetting || e.key===null) setReduced(readReduced())
    }
    // 실제 메뉴 높이만큼 마지막 버튼과 포커스 이동 공간을 둔다.
    // 공개 설명 화면을 보는 동안 수첩이 숨겨져도 마지막 하단 여백을 유지해 복귀할 때 스크롤이 줄지 않게 한다.
    const size=new window.ResizeObserver(()=>{
      if (el.getClientRects().length) root.style.setProperty('--trip-bar',media.matches?el.offsetHeight+'px':'0px')
    })
    size.observe(el)
    media.addEventListener('change',switchLayout)
    // 포인터가 메뉴를 벗어나도 손을 뗄 때까지 정지한다. 수다와 수정 창은 CSS :has로 같이 다룬다.
    window.addEventListener('pointerup',stopDrag)
    window.addEventListener('pointercancel',stopDrag)
    window.addEventListener('blur',stopDrag)
    window.addEventListener('storage',syncMotion)
    return ()=>{
      size.disconnect()
      root.style.removeProperty('--trip-bar')
      media.removeEventListener('change',switchLayout)
      window.removeEventListener('pointerup',stopDrag)
      window.removeEventListener('pointercancel',stopDrag)
      window.removeEventListener('blur',stopDrag)
      window.removeEventListener('storage',syncMotion)
    }
  }, [])

  function chooseReduced(e) {
    const value=e.target.checked
    setReduced(value)
    try {
      if(value) window.localStorage.setItem(motionSetting,'true')
      else window.localStorage.removeItem(motionSetting)
    }
    catch { /* 설정을 저장할 수 없으면 열린 화면에만 적용한다. */ }
  }

  function openSheet(name){
    setExpanded(name)
    sheet.current.showModal()
  }

  function move(key) {
    sheet.current?.close()
    destination.current = key
    setCurrent(key)
    window.cancelAnimationFrame(frame.current)
    if (edits.some(([name]) => name === key)) {
      // 074가 접힌 대화와 편집기를 먼저 연 뒤 실제 입력에 초점을 맞춘다.
      onEdit(key)
      return
    }
    if (key.startsWith('day-')) onDay?.(Number(key.slice(4)))
    const behavior = reduced || window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
    // 상세 날짜 탭과 모바일 메뉴가 갱신된 후 최종 위치로 이동한다. URL 해시는 앱 라우터가 사용한다.
    frame.current = window.requestAnimationFrame(() => {
      if (key === 'top' || key === 'bottom') {

        window.scrollTo({ top: key === 'top' ? 0 : document.documentElement.scrollHeight, behavior })
        return
      }
      const node = visibleTargets(nav.current.closest('main')).find(item => item.dataset.jump === key)
      node?.focus({ preventScroll: true })
      node?.scrollIntoView({ block: 'start', behavior })
    })
  }

  function link(key, label) {
    const edge = key === 'top' || key === 'bottom'
    const selected = current === key
    const edit = edits.some(([name]) => name === key)
    return <button key={key} type="button" data-go={key} aria-current={selected ? 'location' : undefined}
      disabled={Boolean(busy && edit && key !== 'friend')} onClick={() => move(key)}>
      {edge ? <Icon name="arrow" size={18}/> : key==='courses' && <Icon name="map" size={18}/>}
      {label}
    </button>
  }

  const selected=Number(current.split('-')[1])||activeDay||days[0]
  const edit=<button type="button" className="trip-amend" disabled={busy || !days.length || !onAmend}
    onClick={()=>{sheet.current?.close();onAmend(selected)}}><Icon name="edit" size={18}/><span>{en?'Edit trip':'여행중 수정'}</span></button>
  const chat=<button type="button" className="daily-open" aria-haspopup="dialog" disabled={busy || !onDaily}
    onClick={()=>{sheet.current?.close();onDaily()}}>
    <svg width="19" height="19" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M5 17a9 9 0 1 1 4 3l-6 1z"/><path d="M8 11.8h.2m3.7 0h.2m3.7 0h.2"/>
    </svg><span>{en?'Chat':'일상대화'}</span></button>
  const dayLabel=en?'Days':'일차', more=en?'More':'더보기'
  const isDay=current.startsWith('day-')
  const menu=(key,label,active)=><button type="button" data-menu={key} aria-expanded={expanded===key}
    aria-controls={id} aria-haspopup="dialog" aria-current={active?'location':undefined}
    disabled={key==='days'&&!days.length} onClick={()=>openSheet(key)}>
    <Icon name={key} size={18}/>{label}</button>
  return <nav ref={nav} className="trip-shortcuts" aria-label={title} lang={en?'en':'ko'}
      data-reduced={reduced} onPointerDown={e=>{e.currentTarget.dataset.drag='true'}}
      onPointerEnter={e=>{if(e.pointerType==='mouse') e.currentTarget.dataset.hover='true'}}
      onPointerLeave={e=>{delete e.currentTarget.dataset.hover}}>
    <div className="shortcut-list">
      {!mobile && <strong><Icon name="compass" size={18}/>{title}</strong>}
      {mobile && link('courses',en?'Courses':'코스')}
      {mobile && menu('days',isDay?(en?'Day '+selected:selected+'일차'):dayLabel,isDay)}
      {edit}{chat}
      {!mobile && <>
        {link('top', en ? 'Top' : '맨 위')}
        <div className="shortcut-links">{links.map(([key, label]) => link(key, label))}</div>
        {link('bottom', en ? 'Bottom' : '맨 아래')}
      </>}
      {menu('more',more,mobile&&edits.some(([key])=>key===current))}
    </div>
    <dialog className="shortcut-sheet" id={id} ref={sheet} aria-label={expanded==='days'?dayLabel:more}
      onClose={()=>setExpanded(false)} onClick={e=>{if(e.target===sheet.current) sheet.current.close()}}>
      <div><strong>{expanded==='days'?dayLabel:more}</strong>
        {expanded==='days' && <div className="shortcut-links">
          {days.map(day=>link('day-'+day,en?'Day '+day:day+'일차'))}
        </div>}
        {expanded==='more' && <>
          {mobile && <>{edit}{chat}</>}
          {mobile && edits.length>0 && <div className="shortcut-links">{edits.map(([key,label])=>link(key,label))}</div>}
          <label className="shortcut-reduce">
            <input type="checkbox" checked={reduced} onChange={chooseReduced}/>
            {en?'Reduce shortcut motion':'바로가기 움직임 줄이기'}
          </label>
        </>}
        <button type="button" onClick={()=>sheet.current.close()}>{en?'Close':'닫기'}</button>
      </div>
    </dialog>
  </nav>
}
