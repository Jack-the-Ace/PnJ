// 역할: 서버 초안과 고정 문항을 받아 선택한 응답·진행 위치를 저장하고 완료 결과를 전달한다.
// 수업 외 추가: React 상태와 서버 revision을 이용한 초안 저장, 문항 ID 기반 언어 전환.
import { useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

export default function Survey({ draft, questionnaire, onSaved, onComplete, onConflict }) {
  const [language, setLanguage] = useState('ko')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const { questions, scale } = questionnaire
  const index = draft.position
  const question = questions[index]
  // 이전 버전에서 시작한 검사는 저장한 응답과 그때 읽은 한국어 문구를 함께 복원한다.
  const oldKorean = questionnaire.metadata.previous_ko_by_version?.[draft.version]?.[question.id]
  const title = language === 'ko' ? (oldKorean ?? question.ko) : question.en
  const selected = draft.answers.find(answer => answer.id === question.id)?.value
  const count = draft.answers.length
  const percent = Math.round(100 * count / questions.length)
  const missing = questions.filter(item => !draft.answers.some(answer => answer.id === item.id))

  // 응답과 위치가 함께 저장된 뒤 화면을 바꾼다. 다른 탭에서 먼저 저장했다면 서버 초안을 새로 읽는다.
  async function save(position, answers = draft.answers, complete = false) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const body = { version: draft.version, revision: draft.revision, position, answers }
      if (complete) {
        const result = await api('/assessments/' + draft.id + '/complete', 'POST', body)
        onComplete(result)
      } else {
        const updated = await api('/assessments/' + draft.id + '/draft', 'PUT', body)
        onSaved(updated)
      }
    } catch (problem) {
      if (problem.status === 409) {
        try {
          await onConflict()
          // 같은 화면에서 저장 후 응답만 유실돼도 재시도 시 버전이 다를 수 있다.
          setError('저장 상태가 달라 최신 응답을 불러왔어요. 내용을 확인해 주세요.')
        } catch (refreshError) {
          setError(refreshError.message)
        }
      } else if (problem.status === 0 && !complete) {
        // 문항 응답 저장과 이전·다음 위치 저장은 서로 다른 요청이다.
        const move = position > index ? '다음' : '이전'
        setError(position === index
          ? '응답 저장을 확인하지 못했어요. 연결을 확인한 뒤 원하는 답을 다시 선택해 주세요.'
          : '문항 이동을 확인하지 못했어요. 연결을 확인한 뒤 ‘' + move + '’을 다시 눌러 주세요.')
      } else {
        setError(problem.message)
      }
    } finally {
      setBusy(false)
    }
  }

  function select(value) {
    if (selected === value) return
    const answers = draft.answers.filter(item => item.id !== question.id)
    save(index, [...answers, { id: question.id, value }])
  }

  return <main className="survey-wrap main-pad">
    <div className="section-context"><Icon name="book" size={18}/> 평소 성향 검사</div>
    <section className="paper survey-card" data-question-id={question.id}>
      <div className="survey-meta"><strong>응답 진행률</strong><span aria-live="polite">{count} / {questions.length}개 · {percent}%</span></div>
      <progress aria-label="응답 진행률" value={count} max={questions.length}/>
      <div className="question-tools"><span className="q-index">문항 <b>{String(index + 1).padStart(2, '0')}</b></span>
        <div className="switcher" aria-label="문항 언어">
          <button aria-pressed={language === 'ko'} onClick={() => setLanguage('ko')}>한국어</button>
          <button aria-pressed={language === 'en'} onClick={() => setLanguage('en')}>English</button>
        </div>
      </div>
      <h1 id="question-title" className="question-title" lang={language}>{title}</h1>
      <div className="response-status" role="status">{busy ? '저장 중…' : selected === undefined ? '미응답' : '응답 저장됨'}</div>
      <fieldset className="answers" aria-labelledby="question-title" disabled={busy}>
        <legend className="sr-only">평소 나와 가까운 응답</legend>
        {scale.map(answer => <label className={'answer' + (selected === answer.value ? ' selected' : '')} key={answer.value}>
          <input type="radio" name={question.id} data-value={answer.value} value={answer.value} checked={selected === answer.value} onChange={() => select(answer.value)}/>
          <span className="answer-num">{answer.value}</span><span lang={language}>{answer[language]}</span>
          {selected === answer.value && <Icon name="check" size={18}/>}
        </label>)}
      </fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      {index === questions.length - 1 && missing.length > 0 && <div className="missing">미응답 {missing.length}개 <button className="text-button" disabled={busy} onClick={() => save(questions.indexOf(missing[0]))}>첫 미응답 문항 보기</button></div>}
      <div className="survey-nav">
        <button className="btn secondary" disabled={busy || index === 0} onClick={() => save(index - 1)}><Icon name="back" size={16}/>이전</button>
        {index < questions.length - 1
          ? <button className="btn primary" disabled={busy} onClick={() => save(index + 1)}>다음<Icon name="arrow" size={17}/></button>
          : <button className="btn primary" disabled={busy || missing.length > 0} onClick={() => save(index, draft.answers, true)}>검사 완료<Icon name="check" size={17}/></button>}
      </div>
    </section>
    {/* 저장과 이어하기 안내는 시작할 때 한 번만 보여 준다. 저장 상태와 오류는 매 문항에 남긴다. */}
    {index === 0 && <p className="survey-note"><Icon name="book" size={16}/> 답을 저장하면 나중에 이어갈 수 있어요.</p>}
  </main>
}
