// [수업 기반] 01_Python/01_basic.py 69~83행의 사전과 목록으로 사진 번호와 노출 시간을 짝짓는다.
// [PnJ 적용] 친구, 요청 한 건, 역할 → 해독이 끝난 현재 사진 한 장. 원문과 재생 기록을 저장하지 않는다.
import { useLayoutEffect, useRef, useState } from 'react'

const steps = {
  chat: [[1,350],[2,120],[3,160],[2,100],[4,140],[2,100],[1,700]],
  think: [[1,460],[2,370],[3,560],[4,3600]],
  present: [[1,240],[2,190],[3,200],[4,0]],
  // 211의 실제 배열 순서다. 민의 가이드·손인사는 0번 원고부터 시작한다.
  blink: [[1,70],[2,85],[3,70]],
  nod: [[1,150],[2,220],[3,150]],
  guide: [[1,260],[2,210],[3,0]],
  wave: [[1,220],[2,180],[3,0]],
}

// [추가 개념] 각 답변 객체가 사라지면 기록도 해제된다. 과거 답을 다시 열어도 재생하지 않는다.
const used = new WeakMap()
const finishing = new WeakMap()
function frames(friend, role) {
  const paths = import.meta.env.PNJ_FRIEND_URLS
  const names = friend.motions?.[role]
  const urls = names?.map(file=>paths?.[file])
  const count = Math.max(...(steps[role] || []).map(([n])=>n))
  return steps[role] && urls?.length===count && urls.every(Boolean) ? urls : null
}

export function stillPose(friend, motion) {
  return frames(friend,'present')?.at(motion?.preparing ? 0 : -1)
}

// 화면을 처음 여는 순간부터 먼저 손을 내렸다가 천천히 올린다. 줄이기를 켜거나
// 원고가 빠져 있으면 중간 동작은 건너뛰고 211의 마지막 안내 사진만 읽는다.
export function firstPose(friend, role) {
  if (!role || !window.IntersectionObserver || window.matchMedia('(prefers-reduced-motion: reduce)').matches ||
      document.hidden || window.navigator.connection?.saveData) return null
  return frames(friend,role)?.[0]
}

export function useFriendMotion(friend, role, event, foreground=false) {
  const [shot, setShot] = useState(null)
  const owner = useRef({})
  useLayoutEffect(()=>{
    setShot(null)
    if (!event || typeof event!=='object' || !role) return
    // 결과 소개 도중 창이 열려도 뒷장의 인물이 동시에 움직이지 않는다.
    if (!foreground && document.querySelector('dialog.trip-editor[open]')) return
    const sources = frames(friend,role)
    const history = used.get(event) || {}
    // StrictMode의 같은 마운트만 허용하고, 다른 친구로 전환 후 돌아왔을 때는 정지 컷을 쓴다.
    if (history[role] && history[role]!==owner.current) return
    history[role] = owner.current
    used.set(event,history)
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)')
    if (!sources || reduce.matches || document.hidden || window.navigator.connection?.saveData) {
      history[role] = true
      return
    }

    let live = true, timeout, deadline, paint
    function stop() {
      live = false
      window.cancelAnimationFrame(paint)
      window.clearTimeout(timeout)
      window.clearTimeout(deadline)
    }
    function pause() {
      stop()
      finishing.delete(event)
      setShot(null)
    }
    function show(name, frame, src) {
      if (!live) return
      setShot({friend,event,role,name,frame,src})
    }
    // 묶음을 모두 해독한 경우에만 순서대로 바꾼다. 늦거나 손상된 묶음은 정지 표정 그대로 둔다.
    async function start() {
      history[role] = true
      const images = sources.map(url=>{
        const photo = new window.Image()
        photo.src = url
        return photo
      })
      try {
        await Promise.all(images.map(image=>image.decode()))
        if (!live) return
        window.clearTimeout(deadline)
        function play(index) {
          if (!live) return
          const [frame,duration] = steps[role][index]
          const src = images[frame-1].src
          show(role,frame,src)
          if (index+1<steps[role].length) {
            // 화면을 한 번 그린 뒤 다음 자세를 예약한다. API 완료와는 독립적이다.
            paint=window.requestAnimationFrame(()=>{timeout=window.setTimeout(()=>play(index+1),duration)})
          }
          else if (role==='think') {
            // 실제 계산이 계속되는 동안만 여유를 두고 시선을 다시 움직인다.
            finishing.set(event,{friend,src,at:window.performance.now()})
            timeout=window.setTimeout(()=>{
              finishing.delete(event)
              play(0)
            },duration)
          } else if (['chat','blink','nod'].includes(role)) timeout = window.setTimeout(()=>setShot(null),duration)
        }
        if (hold) timeout = window.setTimeout(()=>play(0),Math.max(0,600-(window.performance.now()-previous.at)))
        else play(0)
      } catch { if (live) pause() }
    }

    // 실제 카드·문구 렌더링은 기다리지 않는다. 4번 생각 컷을 보이는 동안 다음 동작만 준비한다.
    const previous = finishing.get(event)
    const hold = role==='present' && previous?.friend===friend && window.performance.now()-previous.at<600 && previous.src
    // 안내에서 여행 기록까지 빠르게 스크롤해도 한 곳에서만 움직이게 한다.
    document.dispatchEvent(new Event('pnj-motion-start'))
    if (hold) show('think',4,hold)
    else if (['present','guide','wave'].includes(role)) setShot({friend,event,role,preparing:true})
    const delay = role==='think' && foreground ? 170 : 0
    deadline = window.setTimeout(pause,delay+1800)
    timeout = window.setTimeout(start,delay)
    if(!foreground) document.addEventListener('pnj-travel-open',pause)
    document.addEventListener('pnj-motion-start',pause)
    document.addEventListener('visibilitychange',pause)
    reduce.addEventListener('change',pause)
    return ()=>{
      stop()
      document.removeEventListener('pnj-travel-open',pause)
      document.removeEventListener('pnj-motion-start',pause)
      document.removeEventListener('visibilitychange',pause)
      reduce.removeEventListener('change',pause)
    }
  },[event,friend,role,foreground])
  if (!shot || shot.friend!==friend || shot.event!==event || shot.role!==role) return null
  if (shot.preparing) return {preparing:true}
  return {src:shot.src, 'data-motion':shot.name, 'data-frame':shot.frame}
}
