// 역할: 로컬 검수 자료와 별도 저장된 사람의 결정을 비교·편집한다.
// 수업 외 React 화면. 입력은 036의 JSON, 출력은 버전이 붙은 검수 결정·커서다.
import {useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import './038_Review.css'

const QUEUES = {train:'학습', validation:'검증', candidate:'추가 후보', regression:'공개 회귀', final:'독립 평가'}
const STATES = {pending:'미검수', draft:'임시 저장', approved:'승인', excluded:'제외', deferred:'판단 보류', stale:'원본 변경'}
const EXPERIMENT = {human_reviewed:'사람 검수 완료',ai_reviewed:'AI 검수 완료',needs_review:'추가 확인 필요',excluded:'제외'}
const ADVICE = {agree:'당시 사람 정답과 일치',recommend_change:'당시 사람 정답에 수정 권고',needs_review:'당시 사람 정답 재확인 권고'}
const SLOTS = {emotions:'현재 감정·상태', desired:'희망 활동', avoided:'회피 대상', required:'필수 조건', preferences:'일반 선호'}
const CONTEXT = {time:'시간', place:'장소', budget:'예산', transport:'이동수단'}
const SUBJECT = {self:'본인', companion:'동행인', third_party:'제3자', unknown:'미확인'}
const TIME = {past:'과거', present:'현재', future:'미래', unknown:'미확인'}
const KINDS = {emotion:'감정', activity:'활동'}
const CHANGES = {add:'추가', withdraw:'철회', replace:'대체'}
const UNCERTAIN = {none:'불확실한 표현 없음', ambiguous:'뜻이 불분명함', possible_irony:'반어 가능성'}
const TABS = ['요청 상태', '주체·시점', '정정·불확실성']
const EMPTY = {state:{emotions:[],desired:[],avoided:[],required:[],preferences:[],context:{time:[],place:[],budget:[],transport:[]}},mentions:[],changes:[],uncertainty:'none'}
// 독립 정답 담당자는 마지막 일반 검수 위치를 거치지 않고 자신의 원문 목록부터 연다.
const finalOnly = window.location.hash==='#final'

async function api(path='', method='GET', body) {
  const response = await fetch('/api/review' + path, {method, cache:'no-store',
    headers:body ? {'Content-Type':'application/json'} : undefined, body:body ? JSON.stringify(body) : undefined})
  const value = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = value.detail || value.message
    const message = Array.isArray(detail) ? detail.map(x => x.msg).join(' · ') : detail
    throw new Error(typeof message === 'string' ? message : '검수 서버 요청 실패 (' + response.status + ')')
  }
  return value
}

// 전체 정답을 문자열로 비교하는 대신 사람이 화면에서 읽는 순서로 표현한다.
function Summary({gold, stateOnly=false}) {
  if (!gold) return <p className="quiet">없음</p>
  const state = stateOnly ? gold : gold.state
  const fields = [...Object.entries(SLOTS).map(([k,v]) => [v,state[k]]),
    ...Object.entries(CONTEXT).map(([k,v]) => [v,state.context?.[k]])].filter(([,v]) => v?.length)
  return <div className="summary">
    {fields.length ? <dl>{fields.map(([k,v]) => <div key={k}><dt>{k}</dt><dd>{v.join(', ')}</dd></div>)}</dl>
      : <p className="quiet">명시된 상태 없음</p>}
    {!stateOnly && <>
      {gold.mentions.length > 0 && <div className="summary-detail"><b>언급</b><ul>{gold.mentions.map((m,i) =>
        <li key={i}>{m.label} · {SUBJECT[m.subject]} · {TIME[m.time]} · {m.negated ? '부정' : '긍정'}
          {m.intensity && <> · {m.intensity.value}/10 “{m.intensity.evidence}”</>}</li>)}</ul></div>}
      {gold.changes.length > 0 && <div className="summary-detail"><b>정정</b><ul>{gold.changes.map((c,i) =>
        <li key={i}>{CHANGES[c.operation]} · {[c.from_value,c.to_value].filter(Boolean).join(' → ')}</li>)}</ul></div>}
      <p className="summary-detail">{UNCERTAIN[gold.uncertainty]}</p>
    </>}
  </div>
}

function Select({label, value, items, onChange, blank}) {
  return <label className="control"><span>{label}</span><select aria-label={label} value={value ?? ''} onChange={e => onChange(e.target.value)}>
    {blank && <option value="">선택</option>}
    {Object.entries(items).map(([code,title]) => <option key={code} value={code}>{title}</option>)}
  </select></label>
}

function names(values) {
  return Object.fromEntries(values.map(v => [v,v]))
}

// 자유 입력은 015의 시간·금액 표현까지 지원한다. 입력 순간부터 초안에 반영한다.
function SlotField({label, value, choices, onChange, hint}) {
  const [input,setInput] = useState(value.join(', '))
  function change(text) {
    setInput(text)
    onChange(text.split(',').map(x => x.trim()).filter(Boolean))
  }
  return <div className="slot"><label><span>{label}</span>
    <input value={input} onChange={e => change(e.target.value)} placeholder={hint || '미정'} autoComplete="off" /></label>
    {choices.length > 0 && <select className="slot-picker" value="" aria-label={label+' 항목 추가'} onChange={e => {
      if (e.target.value && !value.includes(e.target.value)) change([...value,e.target.value].join(', '))
    }}><option value="">선택</option>{choices.filter(x => !value.includes(x)).map(x => <option key={x}>{x}</option>)}</select>}
  </div>
}

function StateEditor({gold,update,vocab}) {
  const state = gold.state
  const activities = [...vocab.activities,...vocab.conditions]
  const terms = [...new Set([...activities,...Object.values(vocab.context).flat()])]
  const choices = {emotions:vocab.emotions, desired:activities, avoided:terms, required:terms, preferences:terms}
  return <>
    <p className="field-help">여러 값은 쉼표로 구분합니다. 언급되지 않은 항목은 비워 두세요.</p>
    <div className="slots">{Object.entries(SLOTS).map(([k,label]) => <SlotField key={k} label={label}
      value={state[k]} choices={choices[k]} onChange={v => update({...gold,state:{...state,[k]:v}})} />)}</div>
    <h3 className="subhead">여행 상황</h3>
    <div className="slots">{Object.entries(CONTEXT).map(([k,label]) => <SlotField key={k} label={label}
      hint={k==='budget' ? '예: 20000원 이하' : undefined} value={state.context[k]} choices={vocab.context[k] || []}
      onChange={v => update({...gold,state:{...state,context:{...state.context,[k]:v}}})} />)}</div>
  </>
}

function Mentions({gold,update,vocab}) {
  const rows = gold.mentions
  const write = (i, props) => update({...gold,mentions:rows.map((m,n) => n===i ? {...m,...props} : m)})
  return <>
    <p className="field-help">누가 언제 느끼거나 원했는지 언급별로 기록합니다. 강도는 본인이 밝힌 10점 척도만 입력하세요.</p>
    {rows.map((m,i) => <fieldset className="record" key={i}><legend>언급 {i+1}</legend>
      <div className="controls"><Select label="종류" value={m.kind} items={KINDS}
        onChange={v => write(i,{kind:v,label:'',intensity:null})} />
      <Select label="표제어" value={m.label} blank items={names(m.kind==='emotion' ? vocab.emotions : vocab.activities)}
        onChange={v => write(i,{label:v})} />
      <Select label="주체" value={m.subject} items={SUBJECT} onChange={v => write(i,{subject:v,intensity:v==='self' ? m.intensity : null})} />
      <Select label="시점" value={m.time} items={TIME} onChange={v => write(i,{time:v})} /></div>
      <div className="checks"><label><input type="checkbox" checked={m.negated} onChange={e => write(i,{negated:e.target.checked})} />부정된 언급</label>
      {m.kind==='emotion' && m.subject==='self' && <label><input type="checkbox" checked={m.intensity!==null}
        onChange={e => write(i,{intensity:e.target.checked ? {value:null,evidence:''} : null})} />명시한 감정 강도</label>}</div>
      {m.intensity && <div className="controls"><label className="control"><span>강도 (0–10)</span><input type="number" min="0" max="10"
        value={m.intensity.value ?? ''} onChange={e => write(i,{intensity:{...m.intensity,value:e.target.value==='' ? null : Number(e.target.value)}})} /></label>
        <label className="control"><span>척도 원문 인용</span><input value={m.intensity.evidence}
          onChange={e => write(i,{intensity:{...m.intensity,evidence:e.target.value}})} /></label></div>}
      <button type="button" className="text-btn" onClick={() => update({...gold,mentions:rows.filter((_,n) => n!==i)})}>언급 삭제</button>
    </fieldset>)}
    <button className="add" onClick={() => update({...gold,mentions:[...rows,{kind:'emotion',label:'',subject:'unknown',time:'unknown',negated:false,intensity:null}]})}>＋ 언급 추가</button>
  </>
}

function Changes({gold,update,vocab}) {
  const rows = gold.changes
  const labels = names([...vocab.activities,...vocab.conditions])
  const write = (i,props) => update({...gold,changes:rows.map((r,n) => n===i ? {...r,...props} : r)})
  return <>
    <p className="field-help">이전 요청을 바꾼 경우에만 연산을 입력합니다. 여러 연산은 문장에서 나온 순서대로 추가하세요.</p>
    {rows.map((c,i) => <fieldset className="record" key={i}><legend>정정 {i+1}</legend>
      <div className="controls"><Select label="연산" items={CHANGES} value={c.operation}
        onChange={v => write(i,{operation:v,from_value:v==='add' ? null : c.from_value,to_value:v==='withdraw' ? null : c.to_value})} />
      {c.operation!=='add' && <Select label="이전 값" blank value={c.from_value} items={labels} onChange={v => write(i,{from_value:v || null})} />}
      {c.operation!=='withdraw' && <Select label="새 값" blank value={c.to_value} items={labels} onChange={v => write(i,{to_value:v || null})} />}</div>
      <button className="text-btn" onClick={() => update({...gold,changes:rows.filter((_,n) => n!==i)})}>정정 삭제</button>
    </fieldset>)}
    <button className="add" onClick={() => update({...gold,changes:[...rows,{operation:'add',from_value:null,to_value:null}]})}>＋ 정정 추가</button>
    <div className="uncertainty"><Select label="미확인 · 해석 불확실성" value={gold.uncertainty} items={UNCERTAIN}
      onChange={v => update({...gold,uncertainty:v})} /></div>
  </>
}

function Attention({report,navigate,busy}) {
  const entries = Object.entries(report.items)
  if (!entries.length) return null
  const pending = entries.filter(([,item]) => item.status==='needs_review')
  return <section className="experiment panel" aria-label="실험용 학습 자료 검수 현황">
    <h2>실험용 학습 자료</h2>
    <div className="status-strip">{Object.entries(EXPERIMENT).map(([status,label]) =>
      <span key={status}>{label} <b>{report.counts[status] || 0}</b></span>)}</div>
    <details><summary>사람에게 남은 확인 질문 {pending.length}건</summary>
      {pending.length ? <ul>{pending.map(([id,item]) => <li key={id}>
        <button type="button" disabled={busy} onClick={() => navigate(item.queue,item.index)}>
          {QUEUES[item.queue]} {item.index+1}번 열기</button>
        <div><b>{item.text}</b><p>{item.question}</p></div>
      </li>)}</ul> : <p className="quiet">현재 추가 확인할 문장이 없습니다.</p>}</details>
  </section>
}

function CodexDecision({item,copy,busy}) {
  return <details open className="codex-decision"><summary>Codex 검수 결과 · {EXPERIMENT[item.ai_status]}</summary>
    <p><b>현재 실험 자료 상태 · {EXPERIMENT[item.status]}</b></p>
    <p>{item.reason}</p>
    {item.advice && <p><b>{ADVICE[item.advice.decision]} · 검수 이력 {item.advice.revision}회차</b><br/>{item.advice.reason}</p>}
    {item.question && item.question!==item.advice?.reason && <p><b>확인 질문</b><br/>{item.question}</p>}
    {item.ai_gold && <><Summary gold={item.ai_gold}/>
      <button type="button" className="add" disabled={busy} onClick={() => copy(item.ai_gold)}>AI 제안을 편집기에 복사</button></>}
  </details>
}

function App() {
  const [overview,setOverview] = useState(null)
  const [codex,setCodex] = useState(null)
  const [codexError,setCodexError] = useState('')
  const [codexVersion,setCodexVersion] = useState(0)
  const [queue,setQueue] = useState('train')
  const [row,setRow] = useState(null)
  const [gold,setGold] = useState(EMPTY)
  const [note,setNote] = useState('')
  const [reviewer,setReviewer] = useState(() => window.sessionStorage.getItem('pnj-reviewer') || '')
  const [dirty,setDirty] = useState(false)
  const [busy,setBusy] = useState(true)
  const [tab,setTab] = useState(0)
  const [editKey,setEditKey] = useState(0)
  const [jump,setJump] = useState('')
  const [message,setMessage] = useState('')
  const [error,setError] = useState('')
  const sealed = queue==='final' && overview?.final_sealed
  const info = overview?.queues[queue]
  const counts = info?.counts || {}
  const showCodex = Boolean(overview) && !finalOnly && queue!=='final'
  const verdict = showCodex && codex?.items[row?.id]
  function apply(item) {
    setRow(item); setGold(item?.gold || item?.original_gold || EMPTY); setNote(item?.note || '')
    setDirty(false); setEditKey(n => n+1); setJump(item ? String(item.index+1) : '')
  }
  useEffect(() => {
    let active = true
    async function init() {
      try {
        const data = await api()
        const q = finalOnly ? 'final' : data.active_queue || 'train'
        const item = data.queues[q].total ? await api('/'+q+'/'+data.queues[q].cursor) : null
        if (active) {setOverview(data);setQueue(q);apply(item)}
      } catch (e) {if (active) setError(e.message)}
      finally {if (active) setBusy(false)}
    }
    init()
    return () => {active = false}
  },[])
  useEffect(() => {
    if (!showCodex) return
    let active = true
    api('/codex').then(data => {if (active) {setCodex(data);setCodexError('')}})
      .catch(e => {if (active) {setCodex(null);setCodexError(e.message)}})
    return () => {active=false}
  },[showCodex,codexVersion])
  useEffect(() => {
    if (!dirty) return
    const prevent = e => {e.preventDefault(); e.returnValue=''}
    window.addEventListener('beforeunload',prevent)
    return () => window.removeEventListener('beforeunload',prevent)
  },[dirty])
  function update(next) {setGold(next);setDirty(true);setMessage('')}
  function copySuggestion(proposal) {
    if (dirty && !window.confirm('편집 중인 정답을 AI 제안으로 교체할까요?')) return
    update(window.structuredClone(proposal));setEditKey(n => n+1);setTab(0)
    setMessage('AI 제안을 편집기에 복사했습니다. 검토 후 직접 저장하세요.')
  }
  function alias(name) {setReviewer(name);window.sessionStorage.setItem('pnj-reviewer',name)}
  async function navigate(q,index) {
    if (busy || (dirty && !window.confirm('저장하지 않은 수정을 버리고 이동할까요?'))) return
    setBusy(true);setError('');setMessage('')
    try {
      const data = await api()
      const item = data.queues[q].total ? await api('/'+q+'/'+index) : null
      if (item) await api('/cursor','POST',{queue:q,index})
      if (item) data.queues[q] = {...data.queues[q],cursor:index}
      setOverview(data);setQueue(q);apply(item);setTab(0)
      setCodexVersion(n => n+1)
    } catch(e) {setError(e.message)}
    finally {setBusy(false)}
  }
  async function save(status) {
    if (busy || !row || sealed) return
    if (status==='approved' && !reviewer.trim()) {setError('승인할 검수자 별칭을 입력하세요.');return}
    setBusy(true);setError('');setMessage('')
    try {
      await api('/'+queue+'/'+row.index,'PUT',{revision:row.revision,source_hash:row.source_hash,status,
        gold:!row.gold && !dirty && !row.original_gold && status!=='approved' ? null : gold,
        reviewer:reviewer.trim(),note})
      const item = await api('/'+queue+'/'+row.index)
      setOverview(await api());apply(item);setMessage(STATES[status]+' 상태로 저장했습니다.')
      setCodexVersion(n => n+1)
    } catch(e) {setError(e.message)}
    finally {setBusy(false)}
  }
  async function seal() {
    if (dirty || !reviewer.trim()) {setError('현재 수정을 저장하고 검수자 별칭을 입력하세요.');return}
    if (!window.confirm('독립 평가 정답을 봉인하면 이 자료의 검수 결정을 수정할 수 없습니다. 봉인할까요?')) return
    setBusy(true);setError('')
    try {await api('/seal','POST',{reviewer:reviewer.trim()});setOverview(await api());setMessage('독립 평가 정답을 봉인했습니다.')}
    catch(e) {setError(e.message)} finally {setBusy(false)}
  }
  const study = overview ? [overview.queues.train,overview.queues.validation] : []
  const completed = study.reduce((n,q) => n+q.counts.approved+q.counts.excluded,0)
  const total = study.reduce((n,q) => n+q.total,0)
  return <div className="app"><header className="top"><strong className="wordmark">PnJ</strong><i></i><span>데이터 검수실</span>
    <span className="local"><b></b> 로컬 전용</span></header>
    <div className="layout"><aside><h2>자료함</h2><nav aria-label="검수 자료">{Object.entries(QUEUES).filter(([k]) => !finalOnly || k==='final').map(([k,title]) =>
      <button key={k} aria-current={k===queue ? 'page' : undefined} disabled={!overview || busy}
        onClick={() => navigate(k,overview.queues[k].cursor)}>{title}<span>{overview?.queues[k]?.total ?? '·'}</span></button>)}</nav>
      {overview && !finalOnly && <section className="progress-card"><h2>학습·검증 진행률</h2><strong>{Math.round(100*completed/(total || 1))}<small>%</small></strong>
        <progress aria-label="학습·검증 진행률" max={total || 1} value={completed}></progress><span>승인·제외 {completed} / {total}</span></section>}
    </aside>
    <main><div className="heading"><div><div className="crumb">검수 자료 / {QUEUES[queue]}</div><h1>{QUEUES[queue]} 문장 검수</h1></div>
      {info && <div className="steps" aria-label="문장 이동"><button aria-label="이전 문장" disabled={busy || !row || row.index===0}
        onClick={() => navigate(queue,row.index-1)}>‹</button><form onSubmit={e => {e.preventDefault(); const n=Number(jump);
          if (Number.isInteger(n) && n>=1 && n<=info.total) navigate(queue,n-1)}}>
        <input aria-label="이동할 문장 번호" type="number" min="1" max={info.total} value={jump} disabled={busy || !row} onChange={e => setJump(e.target.value)} />
        <button className="jump" disabled={busy || !row}>이동</button></form><span>/ {info.total}</span>
        <button aria-label="다음 문장" disabled={busy || !row || row.index+1>=info.total} onClick={() => navigate(queue,row.index+1)}>›</button>
      </div>}</div>
      {error && <div className="alert" role="alert">{error} <button onClick={() => overview && row ? navigate(queue,row.index) : window.location.reload()}>다시 불러오기</button></div>}
      {message && <p className="notice" role="status">{message}</p>}
      {showCodex && codexError && <p className="scope">Codex 자료를 열 수 없습니다. {codexError}</p>}
      {showCodex && codex && <Attention report={codex} navigate={navigate} busy={busy}/>}
      {!overview && !error && <p>자료를 불러오는 중입니다.</p>}
      {info && <div className="status-strip">{Object.entries(STATES).filter(([k]) => k!=='stale' || counts.stale).map(([k,t]) =>
        <span key={k}>{t} <b>{counts[k] || 0}</b></span>)}</div>}
      {queue==='final' && <div className="scope"><span>{sealed ? '봉인된 독립 평가 정답입니다.' : '독립 평가 정답은 이 원문과 이전 요청만 보고 직접 작성합니다.'}</span>
        {!finalOnly && <> <a href="/#final" target="_blank" rel="noreferrer">독립 평가 전용 창</a></>}</div>}
      {queue==='regression' && <p className="scope">4차에 정답이 공개된 회귀 자료입니다. 이 자료는 새 학습과 독립 평가에서 제외됩니다.</p>}
      {overview && !row && <p className="panel">이 자료함에 등록된 문장이 없습니다.</p>}
      {row && <div className="workspace"><section className="source panel"><div className="source-head"><h2>사용자 원문</h2>
        <span className="lang">{row.language==='ko' ? '한국어' : row.language==='en' ? '영어' : row.language}</span></div>
        <blockquote>{row.text}</blockquote>
        <div className="identifier">{row.id}</div>
        {row.previous_dialogue && <details open key={'history-'+row.id}><summary>이전 대화</summary>
          <div className="history">{[row.previous_dialogue].flat().map((turn,i) =>
            <p key={i}>{typeof turn==='string' ? turn : [turn.role || turn.speaker,turn.content || turn.text].filter(Boolean).join(' · ') || JSON.stringify(turn)}</p>)}</div></details>}
        <details open={Boolean(row.previous)} key={'prev-'+row.id}><summary>이전 요청 상태</summary><Summary gold={row.previous} stateOnly /></details>
        {row.original_gold && queue!=='final' && <details open key={'ai-'+row.id}><summary>AI 생성 원안</summary><Summary gold={row.original_gold} /></details>}
        {verdict && <CodexDecision key={'codex-'+row.id} item={verdict} copy={copySuggestion} busy={busy}/>}
      </section>
      <section className="panel editor"><div className="editor-head"><h2>사람 검수 정답</h2><span className={'badge '+row.status}>{STATES[row.status]}</span></div>
        {row.reviewer && <p className="quiet reviewer">마지막 검수자 · {row.reviewer}</p>}
        <div className="tabs" aria-label="정답 편집 영역">{TABS.map((t,i) => <button key={t} aria-pressed={tab===i} onClick={() => setTab(i)}>{t}</button>)}</div>
        <fieldset className="form-area" key={editKey} disabled={busy || sealed}>
          {tab===0 && <StateEditor gold={gold} update={update} vocab={overview.vocab} />}
          {tab===1 && <Mentions gold={gold} update={update} vocab={overview.vocab} />}
          {tab===2 && <Changes gold={gold} update={update} vocab={overview.vocab} />}
        </fieldset>
        <div className="decision"><label className="control"><span>검수 메모</span><textarea aria-label="검수 메모" value={note} rows="2" disabled={busy || sealed}
          onChange={e => {setNote(e.target.value);setDirty(true)}} placeholder="보류 이유나 해석 근거를 남겨 주세요." /></label>
          <label className="control"><span>검수자 별칭</span><input value={reviewer} onChange={e => alias(e.target.value)} maxLength="80" autoComplete="off" /></label>
          {dirty && <p className="dirty">저장되지 않은 수정이 있습니다.</p>}
          <div className="buttons"><button disabled={busy || sealed} onClick={() => save('draft')}>임시 저장</button>
            <button disabled={busy || sealed} onClick={() => save('deferred')}>판단 보류</button><button disabled={busy || sealed} onClick={() => save('excluded')}>제외</button>
            <button className="primary" disabled={busy || sealed} onClick={() => save('approved')}>승인</button></div>
        </div>
      </section></div>}
      {queue==='final' && info && info.total>0 && !sealed && <div className="seal"><span>모든 문장을 승인 또는 제외한 뒤 정답을 봉인합니다.</span>
        <button disabled={busy || counts.approved+counts.excluded!==info.total || !counts.approved} onClick={seal}>평가 정답 봉인</button></div>}
    </main></div>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
