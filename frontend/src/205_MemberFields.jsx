// 회원가입과 마이페이지 공통 항목. 서버와 같은 이름으로 다섯 값을 검증한다.
// [수업 기반] 01_Python/01_basic.py 69~72행의 딕셔너리를 JSX의 옵션과 오류 안내에 적용한다.
import { useEffect, useState } from 'react'
import { api } from './006_api.js'

const types = ['ENFJ', 'ENFP', 'ENTJ', 'ENTP', 'ESFJ', 'ESFP', 'ESTJ', 'ESTP',
  'INFJ', 'INFP', 'INTJ', 'INTP', 'ISFJ', 'ISFP', 'ISTJ', 'ISTP']
const required = ['gender', 'age', 'country', 'region']
const messages = {
  gender: ['성별을 선택해 주세요.', 'Choose a gender.'],
  age: ['만 나이를 1~120 사이의 정수로 적어 주세요.', 'Enter your age in whole years, from 1 to 120.'],
  country: ['현재 사는 국가를 1~80자로 적어 주세요.', 'Enter your country of residence in 1–80 characters.'],
  region: ['도시나 지역을 1~80자로 적어 주세요.', 'Enter your city or region in 1–80 characters.'],
  mbti: ['목록에서 선택하거나 비워 주세요.', 'Choose an option or leave MBTI blank.'],
  nickname: ['닉네임을 1~30자로 적어 주세요.', 'Enter a nickname in 1–30 characters.'],
  email: ['이메일 형식을 확인해 주세요.', 'Enter a valid email address.'],
  duplicate: ['이미 가입한 이메일이에요.', 'This email is already registered.'],
  password: ['비밀번호는 8~128자로 적어 주세요.', 'Use 8–128 characters for your password.'],
  password_confirm: ['비밀번호 확인이 일치하지 않아요.', 'The passwords do not match.'],
  missing: ['이 칸을 입력해 주세요.', 'Fill in this field.'],
}

export function FieldError({ name, errors, en }) {
  const code = errors[name]
  if (!code) return null
  return <span id={name + '-issue'} className="member-issue" role="alert">{messages[code][en ? 1 : 0]}</span>
}

// 신규 가입은 모두 확인한다. 기존 회원은 실제로 변경된 값만 보낸다.
// 비어 있던 국가나 지역 때문에 MBTI만 수정하는 것도 막히지 않아야 한다.
export function profileInput(raw, initial) {
  const values = {}
  const errors = {}
  for (const key of [...required, 'mbti']) {
    if (typeof raw[key] !== 'string') {
      errors[key] = key
      continue
    }
    const text = raw[key].trim()
    if (initial && String(initial[key] ?? '') === text) continue
    if (key === 'age') {
      if (!/^[1-9]\d{0,2}$/.test(text) || Number(text) > 120) errors[key] = key
      else values[key] = Number(text)
    } else if (key === 'gender') {
      if (!['female', 'male', 'other'].includes(text)) errors[key] = key
      else values[key] = text
    } else if (key === 'mbti') {
      if (text && (!/^[a-zA-Z]{4}$/.test(text) || !types.includes(text.toUpperCase()))) errors[key] = key
      else values[key] = text.toUpperCase() || null
    } else {
      // 한글·다국어 지명을 허용한다. 숨은 제어문자나 줄바꿈은 지역명으로 받지 않는다.
      if (!text || [...text].length > 80 || /[\p{C}\p{Zl}\p{Zp}]/u.test(text)) errors[key] = key
      else values[key] = text
    }
  }
  return { values, errors }
}

export function MemberFields({ initial, errors, en }) {
  function field(name, label, hint) {
    const problem = errors[name]
    const ids = [hint && name + '-hint', problem && name + '-issue'].filter(Boolean)
    const props = {
      id: 'member-' + name, name, defaultValue: initial?.[name] ?? '',
      required: name !== 'mbti' && (!initial || initial[name] != null),
      'aria-invalid': problem ? true : undefined,
      'aria-describedby': ids.join(' ') || undefined,
    }
    let control
    if (name === 'gender') control = <select {...props}>
      <option value="">{en ? 'Select' : '선택해 주세요'}</option>
      <option value="female">{en ? 'Female' : '여성'}</option>
      <option value="male">{en ? 'Male' : '남성'}</option>
      <option value="other">{en ? 'Other' : '그 외'}</option>
    </select>
    else if (name === 'mbti') control = <select {...props}>
      <option value="">{en ? 'Not selected' : '미선택'}</option>
      {types.map(code => <option key={code} value={code}>{code}</option>)}
    </select>
    else if (name === 'age') control = <input {...props} inputMode="numeric" placeholder={en ? '1–120' : '1~120'}/>
    else control = <input {...props} autoComplete={name === 'country' ? 'country-name' : 'address-level1'}
      placeholder={name === 'country' ? (en ? 'e.g. Canada' : '예) 대한민국') : (en ? 'e.g. Montréal' : '예) 경기도, Montréal')}/>
    return <div className={'field member-' + name}>
      <label htmlFor={props.id}>{label}</label>
      {control}
      {hint && <small id={name + '-hint'}>{hint}</small>}
      <FieldError name={name} errors={errors} en={en}/>
    </div>
  }
  return <div className="member-fields">
    {field('gender', en ? 'Gender' : '성별')}
    {field('age', en ? 'Age in years' : '만 나이', en ? 'Whole years, 1–120' : '만 1~120세, 정수')}
    {field('country', en ? 'Country of residence' : '거주 국가', en ? 'Where you live now' : '현재 살고 있는 나라')}
    {field('region', en ? 'City or region' : '거주 지역', en ? 'No street address needed' : '도시나 지역까지만 입력해요')}
    {field('mbti', 'MBTI', en ? 'MBTI is optional. You can leave it blank.' : 'MBTI는 선택 사항이에요. 비워 두셔도 돼요.')}
  </div>
}

// 마이페이지를 열었을 때만 조회한다. 화면을 떠나면 늦게 도착한 응답과 입력값을 버린다.
export function MemberEditor({ owner, lang, onLanguage }) {
  const en = lang === 'en'
  const [initial, setInitial] = useState(null)
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new window.AbortController()
    api('/me/profile', 'GET', undefined, controller.signal, owner)
      .then(data => { if (!controller.signal.aborted) setInitial(data) })
      .catch(() => { if (!controller.signal.aborted) setStatus('failed') })
    return () => controller.abort()
  }, [owner, attempt])

  async function save(event) {
    event.preventDefault()
    if (status === 'saving') return
    const form = event.currentTarget
    const { values, errors: issues } = profileInput(Object.fromEntries(new FormData(form)), initial)
    setErrors(issues)
    if (Object.keys(issues).length) {
      form.elements.namedItem(Object.keys(issues)[0]).focus()
      return
    }
    setStatus('saving')
    try {
      const saved = await api('/me/profile', 'PATCH', values, undefined, owner)
      setInitial(saved)
      setStatus('saved')
    } catch (error) {
      setErrors(Object.fromEntries((error.fields || []).map(key => [key, key])))
      setStatus('failed')
    }
  }

  return <section className="paper member-editor" lang={lang}>
    <div className="member-title"><h2>{en ? 'Personal details' : '회원정보'}</h2>
      <button type="button" className="text-button" onClick={() => onLanguage(en ? 'ko' : 'en')}>{en ? '한국어' : 'English'}</button>
    </div>
    {initial && required.some(key => initial[key] == null) && <p className="subtle">
      {en ? 'You can fill in missing details whenever you like.' : '예전에 비워 둔 항목은 편할 때 채워 주세요. 지금은 필요한 항목만 바꿀 수 있어요.'}
    </p>}
    {initial && <form noValidate autoComplete="off" onSubmit={save}
      onChange={event => {
        setStatus('')
        setErrors({ ...errors, [event.target.name]: undefined })
      }}>
      <fieldset disabled={status === 'saving'}><MemberFields en={en} initial={initial} errors={errors}/></fieldset>
      <div className="action-row">
        <button className="btn primary" disabled={status === 'saving'}>{en ? 'Save changes' : '회원정보 저장'}</button>
        {status === 'saved' && <span role="status">{en ? 'Changes saved.' : '회원정보를 저장했어요.'}</span>}
      </div>
    </form>}
    {status === 'failed' && <p role="alert" className="error">{en ? 'Check your details or connection and try again.' : '입력값과 연결 상태를 확인한 뒤 다시 시도해 주세요.'}
      {!initial && <button className="text-button" onClick={() => { setStatus(''); setAttempt(attempt + 1) }}>{en ? 'Retry' : '다시 불러오기'}</button>}</p>}
  </section>
}
