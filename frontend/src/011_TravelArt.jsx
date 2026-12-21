// 역할: 화면 안내 아이콘과 첫 화면의 서울 위치 개념도를 SVG로 표시한다.
// 수업 외 추가: viewBox 좌표를 사용해 작은 화면에서도 선과 글자가 함께 축소된다.

const lines = {
  info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.5"/></>,
  weather: <path d="M7 19a5 5 0 0 1-1-10 6 6 0 0 1 11.8 1A4.5 4.5 0 0 1 18 19Z"/>,
  stay: <><path d="M3 5v15m18 0v-8a3 3 0 0 0-3-3h-6v6M3 15h18"/><circle cx="7.5" cy="11" r="2"/></>,
  caution: <><path d="M12 3 2 20h20Z M12 10v4m0 3v.3"/></>,
  edit: <path d="M4 16 16 4a3 3 0 0 1 4 4L8 20l-5 1ZM14 6l4 4M13 20h8"/>,
  days: <path d="M4 6h16v15H4ZM4 10h16M8 3v5m8-5v5M8 14h2m4 0h2m-8 3h2"/>,
  more: <path strokeWidth="3" strokeLinecap="round" d="M5 12h.1M12 12h.1M19 12h.1"/>,
  pause: <path strokeWidth="3" d="M9 6v12m6-12v12"/>,
  play: <path d="M6 4v16l13-8z"/>,
  map: <><path d="m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16m6-14v16" /></>,
  arrow: <><path d="M4 12h15m-6-6 6 6-6 6" /></>,
  back: <><path d="m14 6-6 6 6 6" /></>,
  compass: <><circle cx="12" cy="12" r="9" /><path d="m16 8-2.7 5.3L8 16l2.7-5.3z" /></>,
  book: <><path d="M12 6c-3-2-6-2-9-1v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1Zm0 0v14" /></>,
  chart: <><path d="m12 2 9 6v9l-9 5-9-5V8zM12 2v20M3 8l18 9M21 8 3 17" /><path d="m12 7 5 3-1 6-4 2-5-3 1-5z" /></>,
  flag: <><path d="M5 21V4c4-4 8 4 14 0v10c-6 4-10-4-14 0" /></>,
  check: <path d="m5 12 4 4L19 6" />,
  user: <><circle cx="12" cy="8" r="3.5" /><path d="M5 21v-2a7 7 0 0 1 14 0v2" /></>,
  pin: <><path d="M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Z" /><circle cx="12" cy="10" r="2" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 6v6l4 2" /></>,
  leaf: <><path d="M4 20c0-9 5-15 16-16 0 10-5 16-13 14m-3 2L15 9" /></>,
}

export function Icon({ name, size = 20 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{lines[name]}</svg>
}

// 실제 추천 경로와 혼동하지 않도록 지명과 지형만 담은 표지 지도를 그린다.
export function TravelMap() {
  return <figure className="map-sheet">
    <div className="map-heading"><span>SEOUL</span><span>37°33′ N &nbsp; 126°59′ E</span></div>
    <svg className="cover-map" viewBox="0 0 490 298" role="img" aria-label="북촌과 남산, 한강의 위치를 그린 서울 개념도">
      <defs>
        <pattern id="blocks" width="47" height="36" patternUnits="userSpaceOnUse" patternTransform="rotate(-24)">
          <rect x="2" y="2" width="27" height="13" rx="2" fill="#e3e3cb"/><rect x="32" y="2" width="13" height="13" rx="2" fill="#e6e7d4"/>
          <rect x="2" y="18" width="17" height="16" rx="2" fill="#dedfc8"/><rect x="22" y="18" width="23" height="16" rx="2" fill="#e7e6d3"/>
        </pattern>
        <pattern id="trees" width="12" height="12" patternUnits="userSpaceOnUse"><path d="m2 7 2-3 2 3" fill="none" stroke="#82916c" strokeWidth="1" /></pattern>
      </defs>
      <rect width="490" height="298" fill="#f3efdd"/><rect width="490" height="298" fill="url(#blocks)"/>
      <g fill="none" stroke="#fbf8e9" strokeWidth="7">
        <path d="M-10 147Q80 108 152 116T295 75 500 73M-8 209Q84 165 178 180T325 145 500 120"/>
        <path d="M43-20Q93 82 157 158T250 317M268-13Q282 50 270 107T330 314M372-8Q368 65 413 139T473 310"/>
      </g>
      <path d="M-5-5H157Q155 19 128 31T89 67 41 91 0 86Z" fill="#b9c79d"/>
      <path d="M-5-5H157Q155 19 128 31T89 67 41 91 0 86Z" fill="url(#trees)"/>
      <path d="M322 39Q347 23 350 3L490-2V62Q452 47 430 63T380 65 322 50Z" fill="#c2cba4"/>
      <path d="M260 141Q259 126 278 122T306 103 344 106 363 128 391 148 376 177 346 183 318 174 286 165 260 141Z" fill="#b6c49c"/>
      <path d="M260 141Q259 126 278 122T306 103 344 106 363 128 391 148 376 177 346 183 318 174 286 165 260 141Z" fill="url(#trees)"/>
      <path d="M-22 218Q38 173 101 190T209 233 327 229 516 172" fill="none" stroke="#e6ead6" strokeWidth="37"/>
      <path d="M-22 218Q38 173 101 190T209 233 327 229 516 172" fill="none" stroke="#a6c9c4" strokeWidth="26"/>
      <g stroke="#fbf9e9" strokeWidth="5"><path d="m81 170-4 39m95-4-11 37m169-36 13 31m76-68 16 35"/></g>
      <g fill="#345f48" fontFamily="sans-serif" fontSize="13" fontWeight="700">
        <circle cx="177" cy="70" r="7" fill="#496d4e" stroke="#fffbed" strokeWidth="3"/><text x="192" y="74">북촌</text>
        <path d="m321 144 5-13 5 13m-7-13h4l-2-8z" stroke="#345f48" strokeWidth="1.8"/><text x="338" y="145">남산</text>
        <text x="218" y="240" fill="#446c70" fontSize="12" letterSpacing="5" transform="rotate(6 218 240)">한강</text>
      </g>
      <g transform="translate(455 32)" fill="#3e5947"><text textAnchor="middle" y="-6" fontFamily="serif" fontSize="10">N</text><path d="m0 0 5 20-5-4z"/><path d="m0 0-5 20 5-4z" fill="#f7f4e2" stroke="#3e5947" strokeWidth=".6"/></g>
    </svg>
    <figcaption><span><Icon name="pin" size={16}/>서울 산책 지도</span><small>위치 개념도</small></figcaption>
  </figure>
}

// 첫 화면의 서울 풍경은 장식으로만 쓴다. 실제 회원 여행의 좌표와 구간은 248이 그린다.
export function SeoulWalk() {
  return <svg aria-hidden="true" viewBox="0 0 680 500" className="seoul-walk">
    <circle cx="548" cy="135" r="82" fill="#fff8d7" opacity=".55"/>
    <circle cx="548" cy="135" r="64" fill="#ffdfa1"/>
    <g fill="white" opacity=".87">
      <path d="M400 81a18 18 0 0 1 21-17 26 26 0 0 1 49 6q23-3 25 11Z"/>
      <path d="M87 202q0-16 22-16a23 23 0 0 1 43 6q15-4 20 10Z"/>
    </g>
    <path d="M301 57q9-6 16 4 3-10 14-11m-257 62q7-4 13 2 3-8 13-8m-43 21q5-3 10 2 2-6 8-6"
      fill="none" stroke="#60948a" strokeWidth="2.5" strokeLinecap="round"/>
    <path fill="#b5dacd" d="M0 354Q142 160 242 237T470 256Q624 141 680 201V415H0Z"/>
    <path fill="#8bc4ad" d="M0 365Q145 278 200 312T416 270Q537 124 682 274V409H0Z"/>
    <g transform="translate(534 75)" strokeLinejoin="round">
      <path d="M0 5V75m-4-46h8m-10 7H6" stroke="#557e78" strokeWidth="3"/>
      <circle cy="6" r="4" fill="#f29983"/>
      <path d="M-10 138L-4 66H4L10 138Z" fill="#ffffee" stroke="#709386" strokeWidth="2"/>
      <path fill="#428374" d="M-12 52H12L9 76H-9Z"/><path fill="#fffbea" d="M-14 55H14V67H-14Z"/>
      <path d="M-10 55V66M-4 55V66M3 55V66M10 55V66" stroke="#80b4a9" strokeWidth="3"/>
      <rect x="-16" y="49" width="32" height="7" fill="#ed977f" rx="3"/>
      <rect x="-17" y="65" width="34" height="5" fill="#f4b489" rx="2"/>
    </g>
    {[64,29,49,77,42,60,37,72,64,77,42,56,87,66,44,74,35,54].map((h,i)=>
      <g key={i} transform={`translate(${66+35*i} ${339-h})`}>
        <rect rx="4" width="33" height={h} fill={['#f9d7be','#fdf7dd','#d4e9e2','#ffefe4'][i%4]}/>
        <path d="M9 9v7m8-7v7m8-7v7M9 22v6m8-6v6m8-6v6" stroke="#87b6ae" strokeWidth="4"/>
      </g>)}
    <path d="M0 328H680V500H0Z" fill="#a3dad6"/>
    <g fill="none" stroke="#fff9e8" strokeWidth="5" strokeLinecap="round">
      <path d="M10 327H680M10 364q44-62 88 0 44-62 88 0m265 0q44-62 88 0 44-62 88 0 44-62 88 0M538 327v40m88-40v40"/>
      <path d="M62 389h71m24 0h14m343-5h39m47 14h70m-120 9h35" strokeWidth="3"/>
    </g>
    <path d="M0 360Q214 521 680 387V500H0Z" fill="#a5ce8f"/>
    <path d="M0 410Q280 542 680 421V500H0Z" fill="#79b48c"/>
    {[[67,474,1.1],[138,456,.7],[641,437,1.3],[576,461,.67]].map(([x,y,s],i)=>
      <g key={x} transform={`translate(${x} ${y}) scale(${s})`}>
        <path d="M0-136c-24 0-43 53-43 86C-43-5 43-5 43-52c0-26-18-84-43-84Z" fill={['#66ac88','#a9cf83','#63a883','#fdc0aa'][i]}/>
        <path d="M0-92V0m0-57 16-17M0-38l-14-16" fill="none" stroke="#416f54" strokeWidth="4" strokeLinecap="round"/>
      </g>)}
    <path fill="#548e73" d="M0 459Q90 394 128 477Q179 445 201 500H0ZM506 500Q526 449 573 480Q607 420 680 450V500Z"/>
    {[[114,448],[137,485],[72,466],[610,477],[654,455],[568,485]].map(([x,y],i)=>
      <g key={x} transform={`translate(${x} ${y}) rotate(${i*15})`}>
        {[0,72,144,216,288].map(deg=><circle key={deg} cy="-6" r="4.7" transform={`rotate(${deg})`} fill={i%2?'#ffdbc9':'white'}/>)}
        <circle r="4" fill="#ffbe62"/>
      </g>)}
  </svg>
}
