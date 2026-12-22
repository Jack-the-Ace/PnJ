// 역할: Vite에서 지정된 소스 구성과 검사 증거를 공개용 논리 분류와 상태로 변환한다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합으로 이름과 상태를 허용 목록에 대조한다.
// [PnJ 적용] 허용된 상대경로·유형·설명과 판정만 전달한다. 페이지 방문 시에는 이미 만든 문자열만 읽는다.
import { createHash } from 'node:crypto'
import { lstatSync, mkdirSync, readFileSync, readdirSync, watch, writeFileSync } from 'node:fs'
import { basename, dirname, join, resolve } from 'node:path'
import process from 'node:process'
import { placeFile, placeNames } from './src/218_place_kind.js'
import { pathToFileURL } from 'node:url'

export const privateDir = '.verification/finish-09'
const receipt = privateDir + '/summary/checks.json'
const expiresIn = 30 * 86400000
const publicName = 'project-summary.json'

// 역할 합계의 허용 규칙을 유지한다. 트리는 이 중 공개 가능한 이름과 승인 그림만 따로 고른다.
const roles = {
  frontend: ['프런트엔드','Frontend','화면과 사용자 동작을 연결해요.','Connects screens and user actions.'],
  backend: ['백엔드','Backend','여행 조건을 해석하고 코스와 일정을 계산해요.','Interprets requests and plans trips.'],
  db: ['DB 접근 코드','Database access','회원별 접근을 확인하고 선택한 내용을 저장해요.','Checks ownership and saves choices.'],
  data: ['데이터 처리','Data processing','공개 관광 자료를 정리하고 후보를 조회해요.','Prepares and queries public tourism data.'],
  research: ['연구','Research','학습과 비교 실험을 서비스와 분리해요.','Keeps training and experiments separate.'],
  tests: ['테스트','Tests','격리 환경에서 주요 동작을 확인해요.','Checks key flows in isolation.'],
  docs: ['문서','Documentation','실행 방법과 변경 기록을 정리해요.','Documents setup and development history.'],
  deploy: ['배포 구성','Packaging','실행에 필요한 구성과 의존성을 정의해요.','Defines runtime requirements and packaging.'],
}
const rules = [
  // 지정 폴더, 파일명 규칙, 공개 분류, 하위 역할, 검사 대상 범위
  ['frontend/src', /^\d{3}_\w+\.jsx$/, 'frontend','화면과 컴포넌트','Views and components','web'],
  ['frontend/src', /^\d{3}_\w+\.css$/, 'frontend','반응형 디자인','Responsive styles','web'],
  ['frontend/src', /^\d{3}_\w+\.js$/, 'frontend','요청과 화면 상태','Requests and display state','web'],
  ['frontend/src', /^(180_place_photos|211_travel_friends)\.json$/, 'frontend','사진과 친구 등록부','Photo and avatar catalogues','shared'],
  ['frontend', /^(vite\.config\.js|299_public_summary\.mjs|index\.html)$/, 'frontend','빌드와 공개 요약','Build and public summary','web'],
  ['backend', /^_001_database\.py$/, 'db','저장소 초기 구성','Storage setup','server'],
  ['backend', /^_(002_accounts|003_assessments|069_travel_plans)\.py$/, 'db','회원 · 성향 · 여행 저장','Account, profile and trip storage','server'],
  ['backend', /^_(052|053|054|059|060|083|236|237)_\w+\.py$/, 'data','관광 자료 검색과 예보','Place lookup and weather','server'],
  ['backend', /^(000_questionnaire|066_course_facts|077_gwanak_places|079_seoul_places|080_nightlife_places|084_tourism_update|169_seoul_hotels|175_daily_words)\.json$/, 'data','설문 · 공개 장소 · 표현 자료','Survey, places and language resources','server'],
  ['backend', /^_004_main\.py$/, 'backend','요청 접수와 응답','API requests and responses','server'],
  ['backend', /^_(06[1278]|090|241|245|260|263|266)_\w+\.py$/, 'backend','추천 · 시간표 · 변경','Ranking, schedules and edits','server'],
  ['backend', /^_(278|319|320)_\w+\.py$/, 'backend','일상대화와 놀이','Everyday conversation and games','server'],
  ['backend', /^_(267|283)_\w+\.py$/, 'research','이전 대화 실험 보존','Archived dialogue experiments','server'],
  ['backend', /^_\d{3}_\w+\.py$/, 'backend','대화 해석과 조건 확인','Dialogue and constraint checks','server'],
  ['research', /^_\d{3}_test_\w+\.py$/, 'tests','연구 재현 검사','Research tests','lab'],
  ['research', /^_\d{3}_\w+\.py$/, 'research','오프라인 실험과 평가','Offline experiments and evaluation','lab'],
  ['tests', /^_\d{3}_test_\w+\.py$/, 'tests','서버와 데이터 검증','Server and data tests','unit'],
  ['frontend/tests', /^_(294_rooftop_review|295_rooftop_diff)\.py$/, 'tests','신발 접지와 야경 비교','Foot placement and skyline checks','uiTest'],
  ['frontend/tests', /^\d{3}_\w+\.mjs$/, 'tests','브라우저와 빌드 검사','Browser and build checks','uiTest'],
  ['', /^(README|STUDY_GUIDE|IMPLEMENTATION_STATUS|FILE_ORDER)\.md$/, 'docs','실행과 복습 안내','Setup and study guides'],
  ['MD모음_PHASE', /^PHASE\w+\.md$/, 'docs','차수별 개발 기록','Phase reports'],
  ['', /^(Dockerfile|compose\.yaml|\.dockerignore)$/, 'deploy','컨테이너 구성','Container configuration','package'],
  ['', /^requirements\.txt$/, 'deploy','서버 의존성','Server dependencies','server'],
  ['frontend', /^package(-lock)?\.json$/, 'deploy','화면 의존성','Web dependencies','web'],
  ['frontend', /^eslint\.config\.js$/, 'tests','코드 검사 설정','Lint configuration','lint'],
  ['', /^(pyproject\.toml|requirements-dev\.txt)$/, 'tests','파이썬 검사 설정','Python test configuration','python'],
]

// 링크와 접합점을 경로의 각 단계에서 거른다. 특수 파일·비허용 확장자도 열지 않는다.
export function inspect(root, relative) {
  let file = root
  let info
  for (const part of relative ? relative.split('/') : []) {
    if (!part || part === '..' || part === '.' || /[\\:]/.test(part)) return
    file = join(file, part)
    info = lstatSync(file, {throwIfNoEntry:false})
    if (!info || info.isSymbolicLink()) return
  }
  return info ?? lstatSync(root)
}

const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const sources = [...new Set(rules.map(rule=>rule[0]))]
// 개발 중 매번 무거운 원본을 읽지 않도록 변경 징후가 없는 지문만 잠시 재사용한다. 빌드·등록은 새로 읽는다.
function sourceFile(root,path,scope,info,cache) {
  const stamp = [info.ino,info.ctimeMs,info.mtimeMs,info.size].join(':')
  const known = cache?.get(path)
  if (known?.stamp===stamp) return known.file
  const file = {scope,path,mtime:info.mtimeMs,digest:hash(readFileSync(join(root,path)))}
  cache?.set(path,{stamp,file})
  return file
}
// 211이 참조하는 서비스 이미지와 배포용 배경·장소 그림을 지문에 반영한다. 검수 시안 폴더는 열지 않는다.
function addPictures(root,files,cache) {
  const names = new Set(['Seoul/Seoul-mood-day.webp','Seoul/Seoul-day.webp','Seoul/Seoul-day-rooftop.webp','Seoul/Seoul-night.webp'])
  const catalogue='frontend/src/211_travel_friends.json'
  if (files.some(file=>file.path===catalogue)) {
    const {friends,group}=JSON.parse(readFileSync(join(root,catalogue),'utf8'))
    if(group==='단체사진2.webp') names.add('Avatar/'+group)
    for (const friend of friends.filter(item=>item.active)) {
      const paths = [friend.card,friend.greeting,friend.chat,friend.fullBody,friend.fullBodyFallback,
        friend.present,friend.success,friend.guide,friend.letsgo,
        ...Object.values(friend.expressions ?? {}).filter(x=>!x.previewOnly).map(x=>x.file),
        ...Object.values(friend.motions ?? {}).flat()]
      for (const name of paths) if (!/comparison|preview/i.test(name) && /^(Jun|Mia|Min|Yuri)\/\1_[\w가-힣-]+\.(webp|png)$/.test(name)) names.add('Avatar/'+name)
    }
  }
  // 218에 실제 등록한 그림만 허용한다. 폴더 속 같은 접두어의 시안은 집계하지 않는다.
  for (const kind of Object.keys(placeNames)) {
    const name = placeFile(kind)
    const fallback = name.replace(/\.png$/,'.webp')
    const picked = [name, fallback].find(item=>inspect(root,'frontend/src/images/장소_기본_이미지/'+item)?.isFile())
    if (picked) names.add('장소_기본_이미지/'+picked)
  }
  for (const name of names) {
    const path='frontend/src/images/'+name
    const info=inspect(root,path)
    if (info?.isFile() && info.nlink===1) files.push(sourceFile(root,path,'images',info,cache))
  }
}
// [PnJ 적용] 허용 루트·파일 형식과 번호 규칙을 통과한 모듈만 내보낸다.
// 소스 지문용 경로와 공개 파일 목록을 구분해 숨김 설정, 원천 데이터, 로그 등은 이름도 남기지 않는다.
function publicFile(path,ko,en) {
  const name=path.split('/').at(-1)
  if (name.startsWith('.') || path.startsWith('backend/') && name.endsWith('.json') ||
      /secret|private|credential|password|token|backup|api_?key|(?:^|_)(?:key|logs?|raw|env|secret|credentials|secrets|tmp|dump|fixture)(?:_|\.)/i.test(name)) return []
  return [{path,kind:/\.(webp|png)$/.test(name)?'image':'file',ko,en}]
}
function scan(root,partial=false,cache) {
  const tree = []
  const folders = new Map()
  const review = []
  const files = []
  for (const dir of sources) {
    // 컨테이너 빌드와 별도 시험 앱에는 프런트만 있을 수 있다. 상위 경로를 임의로 탐색하지 않는다.
    if (partial && !dir.startsWith('frontend')) continue
    const base = partial ? dir.split('/').slice(1).join('/') : dir
    if (!inspect(root,base)?.isDirectory()) continue
    const entries = readdirSync(join(root,base), {withFileTypes:true})
    for (const entry of entries) {
      const name = entry.name
      const path = base ? base+'/'+name : name
      if (entry.isDirectory() && (sources.includes(dir ? dir+'/'+name : name) || ['images','node_modules','dist','__pycache__'].includes(name))) continue
      const rule = entry.isFile() && !/secret|private|credential|password|token|backup|api_?key|(?:^|_)(?:env|key|dump|tmp|logs?|raw|fixture)(?:_|\.)|\.env|note|zz/i.test(name) &&
        rules.find(([folder,pattern])=>dir===folder && pattern.test(name))
      if (!rule) {
        if (!name.startsWith('.')) review.push(path)
        continue
      }
      const [,,id,ko,en,scope] = rule
      const info = inspect(root,path)
      if (!info?.isFile() || info.nlink!==1) { review.push(path); continue }
      const [title,label,description,english] = roles[id]
      if (!folders.has(id)) folders.set(id, {id,ko:title,en:label,description:{ko:description,en:english},count:0,children:[]})
      const folder = folders.get(id)
      folder.count++
      let child = folder.children.find(item=>item.ko===ko)
      if (!child) folder.children.push(child = {ko,en,count:0})
      child.count++
      tree.push(...publicFile(partial?'frontend/'+path:path,ko,en))
      if (scope) files.push(sourceFile(root,path,scope,info,cache))
    }
  }
  if (!partial) addPictures(root,files,cache)
  const ordered = Object.keys(roles).flatMap(id=>folders.get(id) ?? [])
  for (const {path,scope} of files) {
    if (scope!=='images') continue
    const [ko,en]=path.includes('/Avatar/')?['여행 친구 사진과 동작','Travel companion portraits and gestures']
      :path.endsWith('/Seoul/Seoul-mood-day.webp')?['첫 기분 입력 카드의 서울 배경','Seoul backdrop for mood entry']
      :path.includes('/Seoul/')?['서울 루프톱 배경','Seoul rooftop backdrop']:['장소 유형별 일러스트','Illustration by place type']
    tree.push(...publicFile(path,ko,en))
  }
  return {folders:ordered, tree, review, files}
}

// [추가 개념] 검사 범위별 소스 지문. 화면 변경만으로 서버 단위 검사의 결과를 무효로 만들지 않는다.
const runtime = ['web','shared','server','images']
const release = [...runtime,'package']
const coverage = {
  frontend:['web','shared','images'], backend:['server','shared'], db:['server','shared'], integration:runtime,
  packaging:release, target:release, recovery:release, security:release,
  tests:['server','shared','python','unit'], research:['server','shared','python','lab'],
  lint:['web','lint'], build:['web','shared','images'], browser:[...runtime,'uiTest'],
}
const ids = Object.keys(coverage)
const date = t=>new Date(t).toISOString()
function signature(files,id) {
  const subset = files.filter(file=>coverage[id].includes(file.scope))
  const digest = hash(JSON.stringify(subset.map(file=>[file.path,file.digest]).sort()))
  return {digest,latest:Math.floor(Math.max(0,...subset.map(file=>file.mtime)))}
}

// 로그와 증거 파일을 지정할 수 있는 곳은 개발자 명령뿐이다. 외부 요청에서 경로나 상태를 받지 않는다.
function readProof(root,id,relative) {
  if (!/^[\w/-]+\.(txt|log|json)$/.test(relative)) return
  const path = privateDir+'/'+relative
  const info = inspect(root,path)
  if (!info?.isFile() || info.nlink!==1 || info.size>8*1024*1024) return
  const bytes = readFileSync(join(root,path))
  const text = bytes.toString('utf8').replace(/^\uFEFF/,'').trim()
  const result = {at:date(info.mtimeMs),proof:hash(bytes),state:'unknown'}
  if (id==='tests' || id==='research') {
    const end = text.split('\n').at(-1)
    const passed = end.match(/^(?:=+\s*)?(\d+) passed(?:, \d+ warnings?)? in /)
    if (/\d+ (failed|errors?)/i.test(end)) result.state='fail'
    else if (passed && Number(passed[1])>0) {
      result.count=Number(passed[1])
      result.state='pass'
    }
  } else if (id==='build') {
    if (/build failed|error during build/i.test(text)) result.state='fail'
    else if (/built in [\d.]+m?s\s*$/.test(text)) result.state='pass'
  } else if (id==='lint') {
    if (/\berror\b|\b[1-9]\d* problems?\b/i.test(text)) result.state='fail'
    else if (/> eslint \.$/m.test(text) && text.endsWith('eslint .')) result.state='pass'
  } else if (relative.endsWith('.json')) {
    const state = JSON.parse(text).checks?.[id]
    if (['pass','fail','unknown','na'].includes(state)) result.state=state
  }
  return result
}
function readReceipt(root) {
  const info = inspect(root,receipt)
  if (!info) return {}
  if (!info.isFile() || info.nlink!==1 || info.size>65536) throw Error('검사 기록을 다시 확인하세요.')
  return JSON.parse(readFileSync(join(root,receipt),'utf8'))
}
function writeLocal(root,path,data) {
  let dir=''
  for (const part of path.split('/').slice(0,-1)) {
    dir = dir ? dir+'/'+part : part
    if (!lstatSync(join(root,dir), {throwIfNoEntry:false})) mkdirSync(join(root,dir))
    if (!inspect(root,dir)?.isDirectory()) throw Error('검증 폴더를 확인하세요.')
  }
  const saved = lstatSync(join(root,path), {throwIfNoEntry:false})
  if (saved && (!saved.isFile() || saved.nlink!==1)) throw Error('검사 기록을 다시 확인하세요.')
  writeFileSync(join(root,path),JSON.stringify(data,null,2)+'\n')
}
export function record(root,pairs) {
  const {files} = scan(root)
  const saved = readReceipt(root)
  for (const pair of pairs) {
    const [id,path] = pair.replaceAll('\\','/').split('=')
    if (!ids.includes(id)) throw Error('등록되지 않은 검사예요.')
    const proof = readProof(root,id,path)
    if (!proof) throw Error(id+' 검사 근거 파일을 확인하세요.')
    const {digest,latest} = signature(files,id)
    if (Date.parse(proof.at)<latest) throw Error(id+' 검사 후 관련 소스가 변경됐어요. 다시 검사하세요.')
    saved[id] = {path,at:proof.at,proof:proof.proof,digest}
  }
  writeLocal(root,receipt,saved)
}

export function summarize(root,partial=false,now=Date.now(),cache) {
  const checks = Object.fromEntries(ids.map(id=>[id,{state:'unknown',at:null}]))
  const output = {
    generatedAt:date(now), expiresAt:date(now+expiresIn), state:'unknown', folders:[],
    checks, readiness:'unknown', deployed:'unknown',
  }
  try {
    const {folders,tree,files}=scan(root,partial,cache)
    output.tree=tree
    output.folders=folders
    // 폴더 생성 성공과 증빙 파일 손상을 분리한다.
    if (folders.length) output.state='pass'
    const saved = partial ? {} : readReceipt(root)
    for (const id of ids) {
      const entry = saved[id]
      if (!entry) continue
      const proof = readProof(root,id,entry.path)
      const {digest,latest} = signature(files,id)
      if (!proof || entry.proof!==proof.proof || entry.at!==proof.at) {
        checks[id] = {state:'stale',reason:'proof',at:entry.at}
        continue
      }
      const time = Date.parse(proof.at)
      const reason = time>now ? 'clock' : now-time>=expiresIn ? 'age'
        : digest!==entry.digest || latest>time ? 'source' : undefined
      checks[id] = {at:proof.at,state:reason?'stale':proof.state,count:proof.count,reason}
      if (!reason && time+expiresIn<Date.parse(output.expiresAt)) output.expiresAt=date(time+expiresIn)
    }
    const states = Object.values(checks).map(check=>check.state)
    if (states.includes('fail')) output.readiness='fail'
    else if (states.includes('stale')) output.readiness='stale'
    else if (output.state==='pass' && states.every(state=>state==='pass')) output.readiness='pass'
  } catch {
    // 폴더 또는 증빙을 읽지 못하면 이전 준비 완료 표시를 재사용하지 않는다.
    for (const id of ids) checks[id]={state:'unknown',at:null,reason:'proof'}
  }
  return output
}

// [PnJ 적용] Vite는 시작·파일 변경·빌드 때만 재집계한다. 개발 서버도 준비된 JSON만 전달한다.
export function publicSummary() {
  let root, partial, building, snapshot, timer
  const listeners = []
  function stop() {
    clearTimeout(timer)
    for (const observer of listeners.splice(0)) observer.close()
  }
  return {
    name:'pnj-public-summary',
    configResolved(config) {
      partial=basename(config.root)!=='frontend'
      root=partial ? config.root : dirname(config.root)
      building=config.command==='build'
    },
    buildStart() {
      if (building) this.emitFile({type:'asset',fileName:publicName,source:JSON.stringify(summarize(root,partial))})
    },
    transformIndexHtml:{
      order:'pre',
      handler() {
        if (!building && !partial) return [{tag:'script',attrs:{type:'module'},children:
          "if(import.meta.hot) import.meta.hot.on('pnj-summary',()=>window.dispatchEvent(new Event('pnj-summary')))"}]
      },
    },
    configureServer(server) {
      const cache = new Map()
      function changed() {
        clearTimeout(timer)
        timer=setTimeout(()=>{
          refresh()
          server.ws.send({type:'custom',event:'pnj-summary',data:null})
        },150)
      }
      function refresh() {
        stop()
        snapshot=JSON.stringify(summarize(root,partial,Date.now(),cache))
        if (partial) return
        const paths = new Set(['.verification',privateDir,privateDir+'/summary',receipt])
        try {
          for (const item of Object.values(readReceipt(root))) {
            if (/^[\w/-]+\.(txt|log|json)$/.test(item.path)) paths.add(privateDir+'/'+item.path)
          }
        } catch { /* 손상된 기록은 미확인으로 두고 다음 변경 때 다시 읽는다. */ }
        const dirs = new Set([...sources,...[...paths].map(path=>dirname(path).replaceAll('\\','/'))])
        // 승인 폴더가 비었을 때도 첫 파일 추가와 폴더 재생성을 놓치지 않는다.
        for (const part of ['', '/Seoul','/장소_기본_이미지','/Avatar','/Avatar/Jun','/Avatar/Mia','/Avatar/Min','/Avatar/Yuri']) {
          dirs.add('frontend/src/images'+part)
        }
        for (const {file} of cache.values()) if (file.scope==='images') dirs.add(dirname(file.path).replaceAll('\\','/'))
        for (const dir of dirs) {
          try {
            if (!inspect(root,dir)?.isDirectory()) continue
            const observer=watch(join(root,dir), {persistent:false}, (_kind,name)=>{
              if (dir.startsWith('.verification') && name && !paths.has(dir+'/'+name)) return
              if (name && /node_modules|__pycache__|^dist$|^\.git|^\.vite/.test(name)) return
              changed()
            })
            observer.on('error',changed)
            listeners.push(observer)
          } catch {
            // 감시 권한이 끊기면 최신 확인으로 보이지 않게 한다. 다시 시작하면 재집계한다.
            snapshot=JSON.stringify({state:'stale'})
          }
        }
      }
      refresh()
      server.httpServer?.once('close',stop)
      server.middlewares.use((req,res,next)=>{
        let path
        try { path=decodeURIComponent(req.url.split('?')[0]).replaceAll('\\','/') }
        catch { res.writeHead(400).end(); return }
        if (/(^|\/)(299_public_summary\.mjs|\.verification|vite\.config\.js)(\/|$)/i.test(path)) {
          res.writeHead(403).end()
          return
        }
        if (path!=='/'+publicName) return next()
        if (!['GET','HEAD'].includes(req.method)) { res.writeHead(405).end(); return }
        res.writeHead(200,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'})
        res.end(snapshot)
      })
    },
    closeBundle:stop,
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const root = resolve(dirname(process.argv[1]),'..')
  const [action,...args] = process.argv.slice(2)
  if (action==='record' && args.length) record(root,args)
  else if (action==='review') writeLocal(root,privateDir+'/summary/review.json',scan(root).review)
  else if (action!=='status') throw Error('record 항목=증빙 | review | status')
  console.log(JSON.stringify(summarize(root),null,2))
}
