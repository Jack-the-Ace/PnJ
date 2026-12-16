// 역할: 가입 또는 로그인 값을 받아 서버가 확인한 회원 상태를 상위 화면으로 돌려준다.
// 수업 외 추가: HTML 입력 검증, React 폼, 서버의 세션 응답.
import { useState } from 'react'
import { api } from './006_api.js'
import { Icon } from './011_TravelArt.jsx'
import { FieldError, MemberFields, profileInput } from './205_MemberFields.jsx'

export default function Auth({ register, onSuccess, lang, onLanguage }) {
  const [error, setError] = useState('')
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const en = lang === 'en'
  const title = register ? (en ? 'Sign up' : '회원가입') : (en ? 'Sign in' : '로그인')

  // 화면에서 오타를 먼저 알려 주고 최종 검증과 중복 확인은 서버에 맡긴다.
  async function submit(event) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form))
    const issues = {}
    if (!values.email.trim() || !form.elements.email.validity.valid) issues.email = 'email'
    if (!values.password) issues.password = 'missing'
    if (register) {
      if (!values.nickname.trim() || [...values.nickname].length > 30) issues.nickname = 'nickname'
      if (values.password.length < 8 || values.password.length > 128) issues.password = 'password'
      if (values.password !== values.password_confirm) issues.password_confirm = 'password_confirm'
      const profile = profileInput(values)
      Object.assign(issues, profile.errors)
      Object.assign(values, profile.values)
    }
    setErrors(issues)
    setError('')
    if (Object.keys(issues).length) {
      form.elements.namedItem(Object.keys(issues)[0]).focus()
      return
    }
    setBusy(true)
    try {
      const state = await api(register ? '/register' : '/login', 'POST', values)
      onSuccess(state)
    } catch (problem) {
      if (problem.status === 409 && register) setErrors({ email: 'duplicate' })
      else if (problem.fields?.length) {
        setErrors(Object.fromEntries(problem.fields.map(key => [key, key])))
      } else setError(problem.status === 401 ? 'login' : 'failed')
    } finally {
      setBusy(false)
    }
  }

  function input(name, label, autoComplete, maxLength, type = 'text', placeholder = '') {
    return <div className="field">
      <label htmlFor={'auth-' + name}>{label}</label>
      <input id={'auth-' + name} name={name} type={type} autoComplete={autoComplete} required
        minLength={register && type === 'password' ? 8 : undefined} maxLength={maxLength} placeholder={placeholder}
        aria-invalid={errors[name] ? true : undefined} aria-describedby={errors[name] ? name + '-issue' : undefined}/>
      <FieldError name={name} errors={errors} en={en}/>
    </div>
  }

  return <main className={(register ? 'member-register' : 'narrow') + ' main-pad'} lang={lang}>
    <div className="member-title">
      <a className="back-link" href="#start"><Icon name="back" size={17}/>{en ? 'Start' : '첫 화면'}</a>
      <button type="button" className="text-button" onClick={() => onLanguage(en ? 'ko' : 'en')}>{en ? '한국어' : 'English'}</button>
    </div>
    <section className="paper auth-card">
      <span className="icon-tile"><Icon name={register ? 'book' : 'compass'}/></span>
      <h1>{title}</h1>
      <p className="subtle">{register
        ? (en ? 'All fields except MBTI are required.' : 'MBTI를 제외한 모든 항목을 입력해 주세요.')
        : (en ? 'Open your travel journal to pick up where you left off.' : '내 여행 수첩을 열고 지난 기록을 이어가세요.')}</p>
      <form onSubmit={submit} noValidate onChange={event => {
        setErrors({ ...errors, [event.target.name]: undefined })
        setError('')
      }}>
        <div className={register ? 'member-fields' : undefined}>
          {register && input('nickname', en ? 'Nickname' : '닉네임', 'nickname', 30)}
          {input('email', en ? 'Email' : '이메일', 'email', 254, 'email', 'me@example.com')}
          {input('password', en ? 'Password' : '비밀번호', register ? 'new-password' : 'current-password', 128,
            'password', register ? (en ? '8–128 characters' : '8~128자') : '')}
          {register && input('password_confirm', en ? 'Confirm password' : '비밀번호 확인', 'new-password', 128, 'password')}
        </div>
        {register && <MemberFields en={en} errors={errors}/>}
        {error && <p className="error" role="alert">{error === 'login'
          ? (en ? 'Check your email and password.' : '이메일 또는 비밀번호를 확인해 주세요.')
          : (en ? 'Please check your connection and try again.' : '연결 상태를 확인한 뒤 다시 시도해 주세요.')}</p>}
        <button className="btn primary full" disabled={busy}>{busy ? (en ? 'Checking…' : '확인 중…') : title}<Icon name="arrow" size={17}/></button>
      </form>
      <p className="form-switch">{register ? (en ? 'Already registered?' : '이미 수첩이 있나요?') : (en ? 'New to PnJ?' : 'PnJ가 처음인가요?')}{' '}
        <a href={register ? '#login' : '#register'}>{register ? (en ? 'Sign in' : '로그인') : (en ? 'Sign up' : '회원가입')}</a></p>
    </section>
  </main>
}
