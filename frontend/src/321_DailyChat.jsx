// 321. 212의 로그인 단위 메모리와 서버 320의 한 턴을 연결한다. 저장소·여행 API는 쓰지 않는다.
// [수업 기반] 01/01_basic.py 69~83. 친구·여행 키마다 초안, 대화, 진행 중 놀이를 분리한다.
import { useLayoutEffect, useRef, useState } from 'react'
import { api } from './006_api.js'
import { EditPortrait, FriendName } from './212_TravelFriend.jsx'
import './322_daily.css'

const start = () => ({ draft:'', rows:[], context:{} })

export default function DailyChat({ visible, owner, en, cache, scope, close, transfer }) {
  const [chat,setChat]=useState(()=>cache.get(scope) || start())
  const [pending,setPending]=useState(null)
  const [confirm,setConfirm]=useState(false)
  const modal=useRef(null), body=useRef(null), input=useRef(null), request=useRef(null)
  const tr=(ko,english)=>en?english:ko
  const last=chat.rows.at(-1)
  useLayoutEffect(()=>{
    cache.set(scope,chat)
  },[cache,scope,chat])
  useLayoutEffect(()=>{
    if(visible && body.current)body.current.scrollTop=body.current.scrollHeight
  },[visible,pending,last])
  useLayoutEffect(()=>()=>{
    request.current?.abort()
    request.current=null
  },[])
  useLayoutEffect(()=>{
    if(!visible)return
    const el=modal.current
    const vv=window.visualViewport
    function fit(){
      el.style.setProperty('--space',(vv?.height || window.innerHeight)+'px')
      el.style.setProperty('--offset',(vv?.offsetTop || 0)+'px')
    }
    fit()
    vv?.addEventListener('resize',fit)
    vv?.addEventListener('scroll',fit)
    el.showModal()
    if(window.matchMedia('(pointer:fine)').matches)input.current?.focus()
    return ()=>{
      vv?.removeEventListener('resize',fit)
      vv?.removeEventListener('scroll',fit)
      el.close()
    }
  },[visible])
  function cancel(reset=false){
    request.current?.abort()
    request.current=null
    setPending(null)
    if(reset){
      cache.delete(scope)
      setChat(start())
      setConfirm(false)
    }
  }
  async function send(selected,repeat=false){
    const text=(selected || chat.draft).trim()
    if(!text || request.current)return
    const controller=new window.AbortController()
    request.current=controller
    const timeout=window.setTimeout(()=>controller.abort(),12000)
    setPending({text,repeat})
    const context=repeat?last.before:chat.context
    const draft=chat.draft
    try {
      const result=await api('/daily','POST',{text,context,lang:en?'en':'ko'},controller.signal,owner)
      if(controller!==request.current)return
      if(!result?.message || !result.context)throw Error()
      setChat(prev=>({
        draft:(!selected || repeat && draft.trim()===text) && prev.draft===draft?'':prev.draft,
        context:result.context,
        rows:[...(repeat?prev.rows.slice(0,-1):prev.rows),{...result,context:undefined,text,before:context}].slice(-70),
      }))
    }catch{
      if(controller===request.current)setChat(prev=>({...prev,rows:[...(repeat?prev.rows.slice(0,-1):prev.rows),{
        text,before:context,retry:true,error:true,message:tr('연결이 끊겼어요. 다시 보내 볼까요?','Connection lost. Try again?'),
      }].slice(-70)}))
    }finally{
      window.clearTimeout(timeout)
      if(controller===request.current){request.current=null;setPending(null)}
    }
  }
  const starters=tr(['밸런스게임','신조어 맞히기','아재개그'],['Balance game','Slang quiz','Dad joke'])
  const chips=last?.choices?.length?last.choices:last?[]:starters
  return <dialog className="daily-popup" aria-label={tr('일상대화','Chat')} ref={modal}
    onCancel={event=>{event.preventDefault();close()}}>
    {visible && <>
      <header>
        <div className="talk-portrait"><EditPortrait upper expression={pending?'thinking':last?.expression || 'welcome'}
          action={pending?'think':last && !last.error && last.expression==='listening'?'chat':null} event={pending||last}/></div>
        <div><strong><FriendName/></strong><span>{tr('일상대화','Chat')}</span></div>
        <button type="button" onClick={()=>setConfirm(!confirm)}>{tr('새 대화','New chat')}</button>
        <button type="button" aria-label={tr('닫기','Close')} onClick={close}>×</button>
      </header>
      {confirm && <div className="daily-reset">
        <span>{tr('이 대화와 초안, 놀이 기록을 지울까요?','Clear these messages, draft and games?')}</span>
        <button onClick={()=>cancel(true)}>{tr('지우기','Clear')}</button>
        <button onClick={()=>setConfirm(false)}>{tr('취소','Cancel')}</button></div>}
      <div className="daily-stream" ref={body} role="log" aria-live="polite">
        {!chat.rows.length && <p>{tr('오늘은 어떤 하루였어요? 그냥 수다를 떨어도 좋아요.','How’s your day going? I’m all ears.')}</p>}
        {(pending?.repeat?chat.rows.slice(0,-1):chat.rows).map((row,i)=><div key={i}>
          <p className="daily-own">{row.text}</p>
          <p>{row.message}</p>
          {row===last && !pending && <>
            {row.draft && <button onClick={()=>transfer(row.draft)}>{tr('여행중 수정으로 이동','Copy to Edit trip')}</button>}
            {row.retry && <div className="daily-hint">
              {!row.error && tr('로컬 모델을 기다리지 않고 짧게 답했어요.','Used a quick reply while the model was unavailable.')}
              <button onClick={()=>send(row.text,true)}>{tr('다시 시도','Retry')}</button></div>}
          </>}
        </div>)}
        {pending && <><p className="daily-own">{pending.text}</p><p role="status">{tr('생각하고 있어요…','Thinking…')}
          <button onClick={()=>cancel()}>{tr('취소','Cancel')}</button></p></>}
      </div>
      <footer>
        {chips.length>0 && <div className="daily-picks">{chips.map(x=><button type="button" key={x} disabled={!!pending} onClick={()=>send(x)}>{x}</button>)}</div>}
        <form onSubmit={e=>{e.preventDefault();send()}}>
          <textarea maxLength={600} ref={input} rows={2} aria-label={tr('친구에게 보낼 말','Message your friend')}
            placeholder={tr('편하게 이야기해 주세요','Say anything…')} value={chat.draft}
            onChange={e=>{const value=e.target.value;setChat(prev=>({...prev,draft:value}))}}
            onKeyDown={e=>{
              if(e.key==='Enter' && !e.shiftKey && !e.nativeEvent.isComposing && e.keyCode!==229){
                e.preventDefault()
                if(!e.repeat)send()
              }
            }}/>
          <button className="primary" disabled={!!pending || !chat.draft.trim()}>{tr('전송','Send')}</button>
        </form>
      </footer>
    </>}
  </dialog>
}
