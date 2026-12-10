// 역할: 가입 또는 로그인 값을 받아 서버가 확인한 회원 상태를 상위 화면으로 돌려준다.
// 수업 외 추가: HTML 입력 검증, React 폼, 서버의 세션 응답.
import { useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'

export default function Auth({ register, onSuccess }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // 화면에서 오타를 먼저 알려 주고 최종 검증과 중복 확인은 서버에 맡긴다.
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(form)
    if (register && values.password !== values.password_confirm) {
      setError('비밀번호 확인이 일치하지 않아요.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const state = await api(register ? '/register' : '/login', 'POST', values)
      onSuccess(state)
    } catch (problem) {
      setError(problem.message)
    } finally {
      setBusy(false)
    }
  }

  return <main className="narrow main-pad">
    <a className="back-link" href="#start"><Icon name="back" size={17}/>첫 화면</a>
    <section className="paper auth-card">
      <span className="icon-tile"><Icon name={register ? 'book' : 'compass'}/></span>
      <h1>{register ? '회원가입' : '로그인'}</h1>
      <p className="subtle">{register ? '서울 여행 수첩에 나만의 성향 프로필을 만들어 보세요.' : '내 여행 수첩을 열고 지난 기록을 이어가세요.'}</p>
      <form onSubmit={submit}>
        {register && <label className="field">닉네임<input name="nickname" autoComplete="nickname" required maxLength={30} placeholder="수첩에 표시할 이름"/></label>}
        <label className="field">이메일<input name="email" type="email" autoComplete="email" required maxLength={254} placeholder="me@example.com"/></label>
        <label className="field">비밀번호<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} required minLength={register ? 8 : undefined} maxLength={128} placeholder={register ? '8~128자' : '비밀번호 입력'}/></label>
        {register && <label className="field">비밀번호 확인<input name="password_confirm" type="password" autoComplete="new-password" required minLength={8} maxLength={128} placeholder="비밀번호를 한 번 더 입력"/></label>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn primary full" disabled={busy}>{busy ? '확인 중…' : register ? '회원가입' : '로그인'}<Icon name="arrow" size={17}/></button>
      </form>
      <p className="form-switch">{register ? '이미 수첩이 있나요?' : 'PnJ가 처음인가요?'} <a href={register ? '#login' : '#register'}>{register ? '로그인' : '회원가입'}</a></p>
    </section>
  </main>
}
