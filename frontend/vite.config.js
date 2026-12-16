// 역할: 개발 중 /api 요청을 FastAPI에 전달한다. 입력은 환경변수, 출력은 Vite 설정이다.
// 수업 외 추가: 같은 출처에서 쿠키를 사용하기 위한 개발 프록시. 배포 시 FastAPI가 정적 파일도 제공한다.
import { setTimeout, clearTimeout } from 'node:timers'
import process from 'node:process'
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { defineConfig } from 'vite'
import { placeNames } from './src/218_place_kind.js'

// [PnJ 적용] 등록한 이름과 바로 아래 실제 파일명을 대조한다. 하위 폴더·과거 사본은 배포하지 않는다.
// [추가 개념] 개발과 빌드에 같은 목록을 쓴다. 내용이 바뀐 파일만 URL의 지문이 바뀐다.
function displayAssets() {
  const approved = new Map()
  const watch = new Set()
  let building
  function register(folder, prefix, entries, exact = new Set()) {
    const names = existsSync(folder) ? readdirSync(folder, {withFileTypes:true}).filter(f=>f.isFile()).map(f=>f.name) : []
    const urls = {}
    for (const [key, requested] of entries) {
      if (!requested || !/^[a-zA-Z가-힣0-9_-]+\.(png|webp)$/.test(requested)) continue
      // 표정은 같은 이름의 다른 확장자에도 미승인 시안이 있을 수 있어 지정본만 읽는다.
      const choices = exact.has(requested) ? [requested] : [requested, requested.replace(/\.[^.]+$/, requested.endsWith('.png') ? '.webp' : '.png')]
      for (const name of choices) watch.add(resolve(folder,name))
      const name = choices.find(n=>names.includes(n))
      if (!name) continue
      const path = prefix+'/'+name
      const data = readFileSync(join(folder,name))
      const version = createHash('sha256').update(data).digest('hex').slice(0,16)
      approved.set(path,data)
      urls[key] = '/'+path+'?v='+version
    }
    return urls
  }
  return {
    name: 'pnj-display-assets',
    config({ root = process.cwd() }, { command }) {
      building = command==='build'
      const file = resolve(root, 'src/211_travel_friends.json')
      const {friends} = JSON.parse(readFileSync(file, 'utf8'))
      watch.add(file)
      const names = new Set(friends.filter(f=>f.active).flatMap(f=>[f.card,f.greeting,f.chat,f.fullBody]).filter(Boolean))
      const expressions = new Set(friends.filter(f=>f.active).flatMap(f=>[f.chat,f.greeting]).filter(Boolean))
      const portraits = register(join(root,'src/images/Avatar'), 'friends', Array.from(names,n=>[n,n]), expressions)
      const places = register(join(root,'src/images/장소_기본_이미지'), 'place-art',
        Object.keys(placeNames).map(kind=>[kind,'PnJ_기본사진_'+kind+'.png']))
      return { define: {
        'import.meta.env.PNJ_FRIEND_URLS': JSON.stringify(portraits),
        'import.meta.env.PNJ_PLACE_ART': JSON.stringify(places),
      } }
    },
    buildStart() {
      if (building) for (const [fileName,source] of approved) this.emitFile({type:'asset',fileName,source})
    },
    configResolved(config) {
      config.server.fs.deny.push('**/images/Avatar/**','**/images/장소_기본_이미지/**','**/public/friends/**')
    },
    configureServer(server) {
      // 개발 중 같은 이름으로 덮어쓸 때도 버전과 파일이 함께 갱신되도록 설정을 다시 읽는다.
      let timer
      server.watcher.on('all', (_,path)=>{
        if (!watch.has(resolve(path))) return
        clearTimeout(timer)
        timer = setTimeout(()=>server.restart(),300)
      })
      server.middlewares.use((req,res,next)=>{
        let path
        try { path=decodeURIComponent(req.url.split('?')[0].slice(1)).replaceAll('\\','/') }
        catch { res.writeHead(400).end(); return }
        // Vite 버전에 따라 fs.deny가 설정 확정 전에 만들어질 수 있어 원본 경로도 직접 막는다.
        if (/(^|\/)(images\/(Avatar|장소_기본_이미지)|public\/friends)\//i.test(path)) {
          res.writeHead(403).end()
          return
        }
        if (!/^(friends|place-art)\//.test(path)) return next()
        if (!approved.has(path)) { res.writeHead(404).end(); return }
        res.writeHead(200, {'Content-Type':path.endsWith('.png')?'image/png':'image/webp','Cache-Control':'no-cache'})
        res.end(approved.get(path))
      })
    },
  }
}

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  publicDir: false,
  plugins: [displayAssets()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: process.env.PNJ_API_TARGET || 'http://127.0.0.1:8000' },
    },
  },
})
