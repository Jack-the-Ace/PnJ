// [수업 기반] 01_Python/01_basic.py 69~83행 사전과 목록. [PnJ 적용] 한 여행의 두 입구에 같은 창을 연결한다.
import { useState } from 'react'
import { EditPortrait, FriendName, SocialSession } from './212_TravelFriend.jsx'
import { TripEdit } from './261_TripEdit.jsx'
import './272_companion.css'
import DailyChat from './321_DailyChat.jsx'

// 열림 상태와 수명을 구분한다. 닫아도 대화는 유지하고 여행·회원·친구를 바꾸면 요청까지 폐기한다.
export default function CompanionButton({ scope, en, open, onOpen, close, disabled, success, expression='profile', ...trip }) {
  const [home,setHome]=useState(null)
  const start=()=>setHome({})
  return <SocialSession>{(owner,friend,status,cache)=><>
    <div className="companion-launch">
      <button type="button" className="trip-social" aria-haspopup="dialog"
        disabled={disabled || status==='loading'} onClick={()=>onOpen?onOpen():start()}>
        <svg aria-hidden="true" width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 17a9 9 0 1 1 4 3l-6 1z"/><path d="M8 11.8h.2m3.7 0h.2m3.7 0h.2"/>
        </svg>
        <span aria-hidden="true">{en?'Talk':'대화하기'}</span>
        <span className="sr-only"><FriendName social/></span>
      </button>
      <span className="companion-face" aria-hidden="true">
        <EditPortrait event={success && trip.plan} expression={success?'success':expression} upper/>
        <span><FriendName/></span>
      </span>
    </div>
    {onOpen && <DailyChat key={'daily'+JSON.stringify([owner,friend,scope])} cache={cache}
      scope={JSON.stringify([owner,friend,scope])} owner={owner} en={en} visible={!!open?.daily}
      close={close} transfer={onOpen}/>}
    <TripEdit key={JSON.stringify([owner,friend,scope])} owner={owner} en={en} open={onOpen?(open?.daily?null:open):home}
      close={close || (()=>setHome(null))} {...trip}/>
  </>}</SocialSession>
}
