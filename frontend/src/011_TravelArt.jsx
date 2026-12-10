// 역할: 화면 안내 아이콘과 첫 화면의 서울 위치 개념도를 SVG로 표시한다.
// 수업 외 추가: viewBox 좌표를 사용해 작은 화면에서도 선과 글자가 함께 축소된다.

const lines = {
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
