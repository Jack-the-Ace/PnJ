// 역할: 개발 중 /api 요청을 FastAPI에 전달한다. 입력은 환경변수, 출력은 Vite 설정이다.
// 수업 외 추가: 같은 출처에서 쿠키를 사용하기 위한 개발 프록시. 배포 시 FastAPI가 정적 파일도 제공한다.
import { setTimeout, clearTimeout } from 'node:timers'
import process from 'node:process'
import { readFileSync, readdirSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { defineConfig } from 'vite'
import { placeFile, placeNames } from './src/218_place_kind.js'
import { publicSummary, inspect } from './299_public_summary.mjs'

// [PnJ 적용] 211의 친구별 승인 경로만 배포한다. 제작 원본·비교 사진·같은 이름의 다른 확장자는 비공개다.
// [추가 개념] 개발과 빌드에 같은 목록을 쓴다. 내용이 바뀐 파일만 URL의 지문이 바뀐다.
function displayAssets() {
  const approved = new Map()
  const watch = new Set()
  let building, base
  function register(folder, prefix, entries, exact = new Set()) {
    // 공개 요약과 실제 제품 모두 중간 폴더의 링크와 여러 경로로 연결된 파일을 제외한다.
    const names = inspect(base,folder.slice(base.length+1).replaceAll('\\','/'))?.isDirectory() ? readdirSync(folder, {withFileTypes:true}).filter(f=>f.isFile()).map(f=>f.name) : []
    const urls = {}
    for (const [key, requested] of entries) {
      if (!requested || !/^[a-zA-Z가-힣0-9_-]+\.(png|webp)$/.test(requested)) continue
      // 표정은 같은 이름의 다른 확장자에도 미승인 시안이 있을 수 있어 지정본만 읽는다.
      const choices = exact.has(requested) ? [requested] : [requested, requested.replace(/\.[^.]+$/, requested.endsWith('.png') ? '.webp' : '.png')]
      for (const name of choices) watch.add(resolve(folder,name))
      const name = choices.find(n=>names.includes(n))
      if (!name) continue
      const path = prefix+'/'+name
      const info=inspect(folder,name)
      if (!info?.isFile() || info.nlink!==1) continue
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
      base = resolve(root)
      const file = resolve(root, 'src/211_travel_friends.json')
      const {friends,group} = JSON.parse(readFileSync(file, 'utf8'))
      watch.add(file)
      const portraits = {}
      for (const f of friends.filter(friend=>friend.active)) {
        // 회원의 영문 표시 이름이 달라져도 폴더는 고정 ID를 따른다.
        if (!/^[a-z]+$/.test(f.id)) continue
        const owner = f.id[0].toUpperCase()+f.id.slice(1)
        const folder = join(root,'src/images/Avatar',owner)
        const found = new Set(inspect(base,'src/images/Avatar/'+owner)?.isDirectory() ? readdirSync(folder,{withFileTypes:true}).filter(file=>file.isFile()).map(file=>file.name) : [])
        const approvedPath = path=>typeof path==='string' && path.startsWith(owner+'/'+owner+'_') &&
          /^[A-Za-z]+\/[a-zA-Z가-힣0-9_-]+\.(png|webp)$/.test(path) && !/comparison|preview/i.test(path)
        const basename = path=>path.slice(owner.length+1)
        const names = new Set([f.card, f.fullBody, f.fullBodyFallback, f.chat, f.greeting, f.present, f.success, f.guide, f.letsgo,
          ...Object.values(f.expressions ?? {}).filter(item=>!item.previewOnly).map(item=>item.file)].filter(approvedPath))
        // 동작은 전 프레임이 있는 묶음만 허용한다. 정지용으로도 지정한 첫 장·마지막 장은 독립적이다.
        for (const frames of Object.values(f.motions ?? {})) {
          if (!frames.every(approvedPath)) continue
          for (const frame of frames) watch.add(resolve(folder,basename(frame)))
          if (frames.every(frame=>found.has(basename(frame)))) for (const frame of frames) names.add(frame)
        }
        const entries = Array.from(names,path=>[path,basename(path)])
        Object.assign(portraits, register(folder,'friends/'+owner,entries,new Set(entries.map(([,name])=>name))))
      }
      // 단체 원고는 회원 사진과 분리하고 허용한 한 파일만 제공한다.
      const shared = group==='단체사진2.webp'
        ? register(join(root,'src/images/Avatar'), 'friends', [['group',group]], new Set([group]))
        : {}
      const places = register(join(root,'src/images/장소_기본_이미지'), 'place-art',
        Object.keys(placeNames).map(kind=>[kind,placeFile(kind)]),new Set([placeFile('클럽나이트')]))
      return { define: {
        'import.meta.env.PNJ_FRIEND_URLS': JSON.stringify(portraits),
        'import.meta.env.PNJ_GROUP_PHOTO': JSON.stringify(shared.group || ''),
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
        res.writeHead(200, {'Content-Type':path.endsWith('.png')?'image/png':'image/webp','Cache-Control':path==='friends/단체사진2.webp' && req.url.endsWith('?v='+createHash('sha256').update(approved.get(path)).digest('hex').slice(0,16)) ? 'private, max-age=3600' : 'no-cache'})
        res.end(approved.get(path))
      })
    },
  }
}

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  publicDir: false,
  // 공통 런타임과 자주 바뀌는 여행 화면을 분리해 다음 빌드에서도 런타임 캐시를 재사용한다.
  build: { sourcemap:false, rollupOptions: { output: { manualChunks: { react: ['react','react-dom/client'] } } } },
  plugins: [displayAssets(), publicSummary()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: process.env.PNJ_API_TARGET || 'http://127.0.0.1:8000' },
    },
  },
})
