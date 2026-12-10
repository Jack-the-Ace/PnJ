// 개발자 검수실의 JSX·CSS를 로컬 라이브러리로 빌드해 036이 제공할 정적 파일을 생성한다.
// 수업 외 도구 esbuild. 네트워크 요청 없이 프로젝트의 frontend 의존성만 사용한다.
import {build} from 'esbuild'
import {mkdir, writeFile} from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const output = path.resolve(here, '../../.verification/review-ui')
await mkdir(path.join(output,'assets'), {recursive:true})
await build({
  entryPoints:[path.join(here,'037_Review.jsx')], bundle:true, outfile:path.join(output,'assets/review.js'),
  jsx:'automatic', minify:true, legalComments:'none', define:{'process.env.NODE_ENV':'"production"'}
})
const html = `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><title>PnJ · 데이터 검수실</title><link rel="icon" href="data:,">
<link rel="stylesheet" href="/assets/review.css"><script defer src="/assets/review.js"></script></head>
<body><div id="root"></div></body></html>`
await writeFile(path.join(output,'index.html'),html,'utf8')
console.log('검수 화면 빌드 완료',output)
