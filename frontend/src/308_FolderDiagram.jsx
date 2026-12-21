// 역할: 301 탐색기와 동일한 공개 경로에서 대표 폴더를 골라 화살촉 없는 포함 관계로 그린다.
// [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합·목록 순회.
// [PnJ 적용] 화면 위치와 역할만 정의한다. 폴더·자식 이름, 파일 예와 확장자는 실존 항목만 쓴다.
import { Canvas, DiagramView, SymbolMark } from './300_Architecture.jsx'

const blue='#215bb2', green='#086653', purple='#67489a', slate='#405875'
function families(items,en) {
  const t=(a,b)=>en?b:a
  const nodes=[]
  const add=(path,x,y,w,h,color,role,subtitle,extra='')=>{
    const node=items.get(path)
    if(!node?.children) return
    nodes.push({path,name:node.name,x,y,w,h,color,role,subtitle,extra})
  }
  const kinds=(path,exts)=>{
    const kids=items.get(path)?.children??[]
    return exts.filter(ext=>kids.some(f=>f.kind==='file'&&f.name.endsWith('.'+ext))).map(ext=>'.'+ext).join(' · ')
  }
  const src='frontend/src', tests='frontend/tests', images=src+'/images', people=images+'/Avatar'
  const friends=items.get(people)?.children.filter(n=>n.children).map(n=>n.name).sort().join(' · ')
  const sample=(dir,name)=>items.has(dir+'/'+name)?name:''
  add('',36,442,173,174,'#0d594a',t('프로젝트 루트','Project root'))
  add('frontend',288,178,310,186,blue,t('여행자 화면','Travel app'),t('입력부터 약도까지','Chat and routes'),kinds('frontend',['html','js']))
  add(src,682,140,345,188,blue,t('화면과 버튼 동작','Views and actions'),
    [kinds(src,['jsx'])&&t('JSX 화면','JSX views'),kinds(src,['css'])&&t('CSS 디자인','CSS style')].filter(Boolean).join(' · '),
    kinds(src,['js'])&&t('JS 서버 요청','JS requests'))
  add(tests,682,381,345,151,blue,t('화면과 약도 검사','Browser checks'),kinds(tests,['mjs','py']))
  add(images,1111,158,302,152,blue,t('앱의 그림 자료','App artwork'),t('사진과 일러스트','Photos and art'))
  add(people,1485,121,393,151,blue,t('여행 친구 사진','Companion photos'),friends)
  // 같은 공개 트리에서 실제로 확인된 배경의 용도만 설명한다.
  const seoul=images+'/Seoul'
  const mood=items.has(seoul+'/Seoul-mood-day.webp')
  const roof=items.get(seoul)?.children.some(item=>/^Seoul-(day|night)/.test(item.name))
  add(seoul,1485,289,393,113,blue,mood
    ? roof ? t('기분 입력과 루프톱','Mood and rooftop') : t('기분 입력 배경','Mood backdrop')
    : t('루프톱의 낮과 밤','Day and night scenes'))
  add(images+'/장소_기본_이미지',1485,419,393,113,blue,t('장소별 대표 그림','Place illustrations'))
  const rows=[
    ['backend',green,t('서버와 관광 자료 조회','Server and place lookup'),t('조건 해석 · 일정 계산 · 저장과 복원','Trip planning, edits and storage'),
      sample('backend','_305_visit_target.py'),t('대화에서 날짜와 방문 장소 찾기','Find days and stops in chat')],
    ['tests',purple,t('서버 기능 검사','Server tests'),t('일정과 변경 결과가 맞는지 검사','Verify schedules and changes'),
      sample('tests','_306_test_visit_target.py'),t('제외하거나 지킬 방문 확인','Check removals and protected stops')],
    ['research',purple,t('오프라인 연구','Offline research'),t('실험과 평가를 앱 실행과 분리','Experiments outside the live app'),
      kinds('research',['py']),t('연구 결과 비교와 재현','Compare and reproduce results')],
    ['MD모음_PHASE',slate,t('개발 기록','Development history'),t('차수별 결정과 검증 결과 정리','Decisions and checks by phase'),
      sample('MD모음_PHASE','PHASE12.md'),t('구현 범위와 남은 한계','Features and remaining limits')],
  ]
  rows.filter(([path])=>items.has(path)).forEach(([path,c,role,desc,file,work],i)=>{
    add(path,288,563+124*i,1590,105,c,role,desc,file&&[file,work])
  })
  return nodes
}

function Branch({node,parent}) {
  const {x,y,h}=node
  if(!parent)return null
  const right=parent.x+parent.w
  const middle=(right+x)/2
  return <path data-parent={parent.path} data-child={node.path} d={'M'+right+' '+(parent.y+parent.h/2)+'H'+middle+'V'+(y+h/2)+'H'+x}
    stroke="#73899e" strokeWidth="4" fill="none" strokeLinejoin="round"/>
}

function Box({node}) {
  const {path,name,x,y,w,h,color,role,subtitle,extra}=node
  const root=!path
  const wide=w>1000
  const fill=color===green?'#eff9f5':color===blue?'#eff6ff':color===purple?'#f7f4ff':'#f1f5f9'
  return <g transform={'translate('+x+' '+y+')'} data-folder-path={path}>
    <rect width={w} height={h} rx="18" fill={root?color:fill} stroke={color} strokeOpacity=".48" strokeWidth="2"/>
    {root?<g fill="white" textAnchor="middle">
      <SymbolMark name="folder" x={65} y={13} size={42} color="white"/>
      <text x={86} y={106} fontSize="43" fontWeight="bold">{name}</text>
      <text x={86} y={147} fontSize="24">{role}</text>
    </g>:<>
      <SymbolMark name="folder" x={23} y={wide?30:16} size={wide?43:38} color={color}/>
      <text x={wide?86:76} y={wide?65:48} fill={color} fontSize={name.length>10?30:34} fontWeight="bold">{name}</text>
      {wide?<g>
        <path d="M385 18v69M982 18v69" stroke={color} strokeWidth="2" opacity=".3"/>
        <text x={424} y={44} fontSize="29" fontWeight="bold">{role}</text>
        <text x={424} y={81} fontSize="25" fill="#395469">{subtitle}</text>
        {extra && <>
          <SymbolMark name="file" x={1020} y={15} size={32} color={color}/>
          <text x={1066} y={42} fontSize="25" fontWeight="bold" fill={color}>{extra[0]}</text>
          <text x={1023} y={81} fontSize="25">{extra[1]}</text>
        </>}
      </g>:<g>
        <text x={25} y={h<140?92:91} fontSize="27" fontWeight="bold">{role}</text>
        {subtitle && <text x={25} y={130} fontSize="25" fill="#395469">{subtitle}</text>}
        {extra && <text x={25} y={164} fontSize="25" fill="#395469">{extra}</text>}
      </g>}
    </>}
  </g>
}

export default function FolderDiagram({items,en}) {
  const t=(a,b)=>en?b:a
  const list=families(items,en)
  const note=t('대표 폴더를 표시해요. 전체 공개 경로는 프로그램 구조 상세에서 확인하세요.',
    'See Program details for all public paths.')
  return <>
    <DiagramView en={en} id="folder-graphic" caption={note}>
      <Canvas type="folders" en={en} title={t('폴더 구조','Folder structure')} description={note}>
        <path d="M1180 53h45v20h45" stroke="#73899e" strokeWidth="4" fill="none"/>
        <text x={1294} y={74} fontSize="26" fontWeight="bold">{t('폴더 포함 관계','Inside a folder')}</text>
        <SymbolMark name="file" x={1548} y={43} size={37} color={slate}/>
        <text x={1598} y={74} fontSize="26" fontWeight="bold">{t('대표 파일과 역할','Files and roles')}</text>
        {list.map(node=><Branch key={node.path} node={node} parent={list.find(p=>p.path===items.get(node.path).parent)}/>)}
        {list.map(node=><Box key={node.path} node={node}/>)}
      </Canvas>
    </DiagramView>
    <details><summary>{t('폴더별 역할을 글로 읽기','Read folder roles')}</summary>
      <ul>{list.map(n=><li key={n.path}><strong>{n.path||n.name}</strong> · {[n.role,n.subtitle,n.extra].flat().filter(Boolean).join(' · ')}</li>)}</ul>
    </details>
  </>
}
