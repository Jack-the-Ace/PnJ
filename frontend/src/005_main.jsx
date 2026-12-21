// 역할: HTML의 root에 PnJ를 연결한다. 입력은 브라우저 문서, 출력은 React 화면이다.
// 수업 외 추가: React의 단일 진입점과 CSS 모듈 로드.
import { createRoot } from 'react-dom/client'
import App from './007_App.jsx'
import './012_styles.css'
import './184_trip.css'
import './251_cozy.css'
import './252_cozy_forms.css'
import './257_compare.css'
import './291_seoul_day.css'

createRoot(document.getElementById('root')).render(<App />)
