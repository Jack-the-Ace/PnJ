// 역할: 개발 중 /api 요청을 FastAPI에 전달한다. 입력은 환경변수, 출력은 Vite 설정이다.
// 수업 외 추가: 같은 출처에서 쿠키를 사용하기 위한 개발 프록시. 배포 시 FastAPI가 정적 파일도 제공한다.
import process from 'node:process'
import { defineConfig } from 'vite'

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: process.env.PNJ_API_TARGET || 'http://127.0.0.1:8000' },
    },
  },
})
