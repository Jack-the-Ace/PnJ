// [수업 기반] 01_Python/01_basic.py 56~83행의 사전과 목록,
// 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~116행의 분류 결과별 분기.
// [PnJ 적용] 장소의 분류 근거로 182에서 쓸 그림 이름만 고른다. 추천 조건으로 쓰지 않는다.
export const placeNames = {
  공원: 'Park', 관광명소: 'Attraction', 모텔: 'Motel', 민박: 'Homestay',
  일반음식점: 'Restaurant', 주류판매음식점: 'Restaurant serving alcohol',
  카페: 'Café', 펍: 'Pub', 펜션: 'Pension', 풀빌라: 'Pool villa',
  호텔: 'Hotel', 쇼핑몰: 'Shopping mall', 박물관: 'Museum', 테마파크: 'Theme park',
  클럽나이트: 'Dance club', 디폴트: 'PnJ',
}

// 제작 파일의 이름과 화면에서 읽는 업종을 구분한다. 클럽은 지정한 WebP 판본만 사용한다.
export const placeFile = kind => 'PnJ_기본사진_'+kind+(kind==='클럽나이트'?'.webp':'.png')
export const placeLabel = kind => ({디폴트:'PnJ', 클럽나이트:'클럽'})[kind] ?? kind

// 053의 분류와 169 호텔은 장소 단위다. 펍을 방문하는 행사는 펍 자체가 아니다.
// 이름이나 음주 활동만으로 주류 판매를 추측하지 않고 정확한 업종만 연결한다.
const subtypes = {
  근린공원: '공원', 도시공원: '공원', 국립공원: '공원',
  관광호텔: '호텔', 농어촌민박: '민박', 관광펜션: '펜션', 풀빌라펜션: '풀빌라',
  커피전문점: '카페', 복합쇼핑몰: '쇼핑몰',
  댄스클럽: '클럽나이트', 나이트클럽: '클럽나이트',
  힙합댄스클럽: '클럽나이트', 언더그라운드댄스클럽: '클럽나이트',
}

// 052는 음식점 대분류에도 '식사'를 붙인다. 089의 업종과 메뉴 근거 또는
// 실제 설명을 추가 확인한다. 상호는 혼동을 막는 데만 쓰며 업종을 정하지 않는다.
function foodKind(place, tags, basis, code) {
  if (code === 'FD050100') return '카페'
  if (tags.includes('카페') && tags.every(tag => tag === '카페' || tag === '휴식') &&
      /카페 ← (?:카페|TourAPI|관광공사 업종)/.test(basis)) return '카페'
  const clues = [place.name_ko, place.name_en, ...tags].join(' ')
  if (/카페|커피|찻집|디저트|제과|주점|주류|맥주|와인|호텔|숙박|모텔|호프|펍|클럽|음주|술집|이자카야|\b(?:caf[eé]|coffee|hotel|motel|pub|bar)\b/i.test(clues)) return '디폴트'
  // 089와 237의 보관 형식이 달라도 식사 업종과 공개 메뉴가 모두 있어야 한다.
  if (tags.includes('식사') && /(?:식사 ← 관광공사 업종·공개 메뉴 |관광공사 식사 분류 FD0[123]\d{4} · 공개 메뉴 )\S/.test(basis)) return '일반음식점'
  if (tags.includes('식사') && /식사 ← 음식점/.test(basis) &&
      /식당|한정식|요리|대표\s*메뉴|식사\s*메뉴/.test(place.description)) return '일반음식점'
  return '디폴트'
}

export function placeKind(place) {
  if (!place || place.kind === 'event' || typeof place.category !== 'string') return '디폴트'
  const category = place.category.replace(/\s+/g, '')
  // 080의 춤을 출 수 있는 시설 업종만 연결한다. 상호·활동 태그·DJ 바·펍크롤은 근거가 아니다.
  if (/^(?:dance|night)club$/i.test(category)) return '클럽나이트'
  // 외부 입력이 사전에 직접 등록된 키일 때만 읽는다.
  if (Object.hasOwn(placeNames, category)) return category
  if (Object.hasOwn(subtypes, category)) return subtypes[category]
  const code = place.class_code || ''
  const tags = Array.isArray(place.activities) ? place.activities : []
  const basis = place.activity_basis || ''
  const name = place.name_ko || ''
  if (category === '음식점') return foodKind(place, tags, basis, code)

  // 089 기본 목록에만 있는 class_code가 없는 실제 추천·저장본은 활동과 근거를 대조한다.
  // 복합 단지 내 입점 매장이나 공원 옆 시설을 그 단지·공원으로 표시하지 않는다.
  if (category === '쇼핑' && (code === 'SH020100' ||
      (tags.includes('쇼핑') && /쇼핑몰\)?$/.test(name) && /쇼핑몰/.test(place.description)))) return '쇼핑몰'
  if (category !== '관광지' && category !== '문화시설') return '디폴트'
  if (code === 'VE070100' || (tags.includes('전시') && /전시 ← (?:시설명 )?박물관/.test(basis) &&
      /박물관(?:$|[ (])/.test(name))) return '박물관'
  if (category === '관광지') {
    if (code === 'VE020100' && /테마파크|테마공원|놀이공원/.test(name)) return '테마파크'
    if (/공원(?:$|[ (])/.test(name) && (/^VE030[1-5]00$/.test(code) ||
        (tags.includes('자연') && /자연 ← 공원/.test(basis)))) return '공원'
    if ((tags.includes('전망') && /전망 ← 전망대/.test(basis)) ||
        (tags.includes('전통문화') && /전통문화 ← (?:조선 궁궐|한옥마을|한옥거리)/.test(basis)) ||
        (code === 'VE010200' && /전망대/.test(name))) return '관광명소'
  }
  return '디폴트'
}
