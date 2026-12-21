// [수업 기반] 01/01_basic.py 56~105행의 목록·집합, 08/02 조건부 분기 94~119행.
// [PnJ 적용] 확정된 방문과 근거 → 화면용 사진, 제목과 짧은 안내. 회원 점수와 저장 계획은 그대로 둔다.
import library from './180_place_photos.json'

import { placeKind, placeLabel, placeNames } from './218_place_kind.js'

// [PnJ 적용] 등록 파일이 빠진 경우에도 빌드는 계속한다. 공통 그림은 로딩과 최종 대체용이다.
export function illustrationFor(kind) {
  const src = import.meta.env.PNJ_PLACE_ART?.[kind]
  if (!src) return null
  const name = placeLabel(kind)
  return {src, kind, alt:name+' 대표 일러스트', altEn:placeNames[kind]+' illustration'}
}

export function imagesFor(place) {
  const local = library.photos[place.id]
  const images = local ? [{ ...local, src:'/api/place-photos/'+local.file }] : []
  // 공개 출처와 허용 조건이 있는 같은 지점의 주소만 사용한다. 같은 URL은 한 번만 시도한다.
  if (place.image_license && place.image_credit && typeof place.image_url==='string' &&
      place.image_url.startsWith('https://tong.visitkorea.or.kr/')) {
    images.push({ src:place.image_url, url:place.image_url, credit:place.image_credit, license:place.image_license })
  }
  const kind = placeKind(place)
  const art = kind !== '디폴트' && illustrationFor(kind)
  if (art) images.push(art)
  return images
}

export function photoFor(place) {
  return imagesFor(place).find(item=>item.credit)
}

// 074 제목과 같은 대표 장소만 쓴다. 183에서 사진만 다른 방문지로 대체할 때에는 촬영 장소를 따로 밝힌다.
export function anchorStop(stops) {
  return stops.find(s=>s.role==='anchor') || stops[0]
}

export function theme(place) {
  const text = [place.category, ...(place.activities || [])].join(' ')
  if (place.category === '호텔') return '호텔'
  if (/전시|박물관|미술관|역사|전통/.test(text)) return '문화 산책'
  if (/카페|시장|맛집|미식|음식/.test(text)) return '맛과 향'
  if (/클럽|음악|춤|공연|야경|사교/.test(text)) return '음악과 만남'
  if (/자연|공원|산책|휴식/.test(text)) return '초록 산책'
  return '서울 나들이'
}

// 선택 전과 저장 후 같은 기준으로 보여 줄 주의 문구다. 상세 설명을 접어도 조건은 남긴다.
export function importantChecks(course) {
  const stops = course.days.flatMap(day=>day.stops)
  const source = [...(course.checks || []), ...(course.reasons || []), ...course.days.flatMap(d=>d.checks||[]), ...stops.flatMap(s=>s.checks||[])]
  const caution = /접근|알레르|계단|휠체어|단차|입장 연령|필수|안전|예약 필요|예약 필|고정 예약|사전 예약|신분증|예약 마감|입장 불가|보호자|만 [0-9]+세|사전 신청|입장 제한|미성년|음주 조건/
  return [...new Set([...source.filter(t=>caution.test(t)), ...stops.map(s=>s.place.reservation).filter(Boolean)])]
}

// [수업 기반] 01/01_basic.py 69~90행의 사전과 함수. 예약 안내와 소개의 문장 끝만 다듬는다.
// [PnJ 적용] 화면용 복사본만 바꾼다. 인용·요금·마감·부정 조건이나 낯선 서술은 다시 쓰지 않는다.
const endings = {
  '운영 중이다':'운영 중이에요', '해야 한다':'해야 해요', '한다':'해요', '필수다':'필수예요',
  '있다':'있어요', '없다':'없어요', '된다':'돼요', '하였다':'했어요', '되었다':'됐어요',
  '됐다':'됐어요', '했다':'했어요', '않았다':'않았어요', '입니다':'이에요',
}

export function guideText(text) {
  if (!text || /[“”"「」]/.test(text)) return text
  return text.replace(/([^.?!]+)(?=[.?!](?:\s|$)|$)/g, sentence=>{
    const line = sentence.replace(/요일에는(?=\s*사전\s*예약제)/, '요일은')
      .replace(/사전\s*예약제로 운영 중이다$/, '사전 예약제로 운영해요')
    // 전시관·공원처럼 받침이 있는 이름과 카페처럼 모음으로 끝나는 이름을 구분한다.
    if (/[가-힣](?:이다|입니다)$/.test(line)) {
      return line.replace(/([가-힣])(?:이다|입니다)$/, (_,last)=>
        last + ((last.charCodeAt(0)-0xac00)%28 ? '이에요' : '예요'))
    }
    for (const [old, end] of Object.entries(endings)) {
      if (line.endsWith(old)) return line.slice(0,-old.length)+end
    }
    return line
  })
}

export function story(course, mood = [], lang = 'ko') {
  const stops = course.days.flatMap(d => d.stops)
  const place = (stops.find(s => s.role === 'anchor') || stops[0]).place
  const fit = course.personalization || {}
  const matched = fit.positive_coverage?.matched || []
  const active = key => stops.some(s => s.place.activities?.includes(key))
  const area = place.district || '서울'
  const resting = mood?.includes('피로')
  const cafe = active('카페')
  const names = stops.map(s => s.place.name_ko).join(' ')
  // 영어 제목도 같은 일정·장소만 참조한다. 번역이 없는 장소는 원래 이름을 그대로 둔다.
  if (lang === 'en') {
    const name = place.name_en || place.name_ko
    if (course.kind === 'stay') return [name, 'Leave time to rest at the hotel. Check the room details before booking.']
    if (active('전시') && !active('클럽')) return cafe ?
      ['An exhibition and a café break', 'Make time to take in the exhibits and pause for a drink.'] :
      ['An exhibition at your own pace', 'Take a little longer with the pieces that catch your eye.']
    if (active('춤') && matched.includes('춤')) return ['Time to dance', 'Enjoy the music at your own pace.']
    if (active('산책')) return ['A stroll in Seoul', 'Take your time and enjoy the sights along the way.']
    if (cafe) return [name, 'Take a break at a café along the way.']
    if (active('식사')) return [name, 'Plan your day around a meal. Check the menu before you go.']
    return [name, stops.length > 1 ? 'Explore the stops on this route at your own pace.' : 'Take your time exploring this spot.']
  }
  // 시설 안내와 실제 가능한 활동을 구분한다. 영상 서비스나 식사를 확정된 제목에 넣지 않는다.
  if (course.kind === 'stay') {
    // 시설 안내 한 가지를 짚되 특정 객실에서의 이용을 미리 약속하지 않는다.
    const requested = fit.positive_coverage?.requested || []
    const facilities = place.facilities || []
    if (requested.includes('넷플릭스') && fit.netflix?.source) {
      if (place.ott?.includes('스마트 TV')) return [place.name_ko, '숙소에서 넷플릭스를 보고 싶다면, 스마트 TV 안내가 있는 이곳을 살펴보세요.']
      if (fit.netflix.account?.includes('필요해요') && matched.includes('배달 수령')) {
        return [place.name_ko, '음식을 받아 와서 편하게 한 편 보고 싶을 때 어울려요. 넷플릭스는 개인 계정으로 보는 조건이에요.']
      }
    }
    if (place.description && facilities.length) return [place.name_ko, place.description]
    return [place.name_ko, resting ? '피곤한 날엔 멀리 움직이지 않고, 숙소에서 내 리듬대로 쉬어 보세요.' :
      course.days.length > 2 ? '짐을 다시 쌀 필요 없이, 하루를 온전히 내 시간으로 쓸 수 있는 일정이에요.' :
      '관광지를 찾아다니지 않아도 좋아요. 객실에서 쉬는 시간을 넉넉히 남겼어요.']
  }
  if ((active('클럽') && matched.includes('클럽')) || active('춤') && matched.includes('춤')) {
    return [active('클럽') ? '음악을 따라 즐기는 밤' : '리듬에 맞춰 한 걸음', resting ?
      '오늘은 몸이 허락하는 만큼만, 좋아하는 리듬에 맞춰 움직여 보세요.' :
      '직접 몸을 움직이며 음악을 즐길 수 있는 곳을 골랐어요.']
  }
  if (place.activities?.includes('식사') && !place.activities.includes('카페')) {
    const nextCafe = stops.slice(stops.findIndex(s=>s.place.id===place.id)+1).some(s=>s.place.activities?.includes('카페'))
    return [area+'에서 즐기는 한 끼',nextCafe ? '식사를 마치고 카페에서 여유를 누리는 일정이에요.' :
      '오늘의 한 끼를 중심으로 짠 코스예요. 방문 전에 메뉴와 예약 여부를 살펴보세요.']
  }
  if (active('전시') && !active('클럽')) {
    const subject = /잡지/.test(names) ? '잡지' : /세종대왕/.test(names) ? '세종대왕' : /한글/.test(names) ? '한글' : /미술|갤러리/.test(names) ? '미술' : ''
    const title = subject ? subject + ' 이야기 속으로' : cafe ? '전시와 커피 한 잔' : '마음에 남는 전시 한 편'
    // 관람 경험과 확정된 다음 방문의 역할을 연결한다. 식당의 특정 메뉴·영업을 보장하지 않는다.
    const after = stops.find(s => s.role === 'meal' || s.place.activities?.includes('식사'))
    if (after && subject && stops.indexOf(after) > 0) {
      const lead = subject === '잡지' ? '잡지에 담긴 시대의 분위기를 느껴 보고' : subject+'에 얽힌 이야기를 만나고'
      return [title, lead + ', ' + after.place.name_ko + '에서 식사하는 코스예요.']
    }
    return [title, resting && stops.length === 1 ? '여러 곳을 오가지 않고, 눈길이 가는 전시 앞에서 여유를 즐겨 보세요.' :
      cafe ? '전시에서 만난 이야기를 차 한 잔과 함께 천천히 되새겨 보세요.' :
      '발길이 멈추는 곳에서 조금 더 머물러도 좋은 전시 나들이예요.']
  }
  if (active('산책')) return [/한강/.test(names) ? '한강 곁으로 산책' : area + ' 한 걸음씩', cafe ?
    '걷는 시간과 카페에서 쉬는 시간을 함께 담았어요.' : '정해진 속도 없이 걸으며 주변 풍경을 천천히 살펴보세요.']
  if (active('독서')) return ['책 한 권과 보내는 시간', resting && stops.length === 1 ? '한 곳에 머물며 책장을 천천히 넘겨 보세요. 이동에 쓸 시간을 쉬는 데 쓸 수 있어요.' : '마음에 드는 책을 고르고 천천히 읽어 보세요.']
  if (cafe) return [area + '에서 잠깐, 커피', stops.length === 1 ?
    '한곳에 느긋하게 머물고 싶을 때, 차 한 잔과 함께 쉬어 가세요.' : '카페에 들러 쉬어 가는 시간을 넣었어요.']
  if (active('야경')) return ['불빛을 따라 만나는 서울', '서울의 밤 풍경을 볼 수 있는 곳을 담았어요.']
  if (active('사교')) return ['함께 어울리는 시간', '여럿이 어울리는 분위기를 원할 때 살펴볼 만한 곳이에요.']
  return [place.name_ko, place.description?.split(/(?<=[.!?])\s/).find(s => s.length < 85 && /요[.!]$/.test(s)) ||
    (stops.length > 1 ? area + '에서 시작해 가까운 곳을 함께 둘러보세요.' : '여러 곳을 오가는 대신 한곳을 천천히 둘러보세요.')]
}
