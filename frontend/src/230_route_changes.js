// [수업 기반] 01_Python/01_basic.py 69~83행. 사전·집합으로 같은 조건과 방문지를 구별한다.
// [PnJ 적용] 074의 직전·현재 추천 응답 → 표시 전용 조건과 방문 순서 차이. 점수와 저장 데이터는 바꾸지 않는다.

function conditions(result, en) {
  // 207이 카드에 실어 보낸 근거와 현재 요청의 조건이 겹치는 것만 표시한다.
  // '필수'와 '선호'는 다른 조건이다. 확인 필요를 충족으로 올리거나 감정을 조건으로 쓰지 않는다.
  const {state, start_date:start, end_date:end} = result
  const rows = result.options.flatMap(c=>c.request_evidence || [])
  const labels = new Map(rows.map(r=>[r.label, en && r.label_en || r.label]))
  const request = new Map()
  if (start && end) {
    const date = start === end ? start : start+' – '+end
    request.set(date, date)
  }
  if (!state) return request
  function add(label) {
    // 호텔과 관광 코스가 제공하는 근거 행은 달라질 수 있다. 행 누락만으로 해제·추가를 추정하지 않는다.
    request.set(label, labels.get(label))
  }
  if (state.stay_tags?.includes('혼자 여행')) add('혼자 여행')
  for (const mode of state.context?.transport || []) add(mode)
  for (const [role,prefix] of [['required','필수 · '], ['avoided','피하기 · '], ['desired',''], ['preferences','선호 · ']]) {
    for (const label of state[role] || []) add(prefix+label)
  }
  return request
}

function placeChange(before, after, en) {
  // 유사한 이름은 같은 지점의 근거가 아니다. 서로 남지 않은 방문 ID로 바뀐 지점을 찾는다.
  const minus = (a,b)=>a.stop_ids.filter(id=>!b.stop_ids.includes(id))
  const lost = minus(before,after)
  const found = minus(after,before)
  const names = new Map()
  for (const course of [before,after]) {
    for (const day of course.days || []) {
      for (const {place} of day.stops || []) names.set(place.id, en && place.name_en || place.name_ko)
    }
  }
  const old = names.get(lost[0]), next = names.get(found[0])
  if (lost.length===1 && found.length===1 && old && next && old!==next) return old+' → '+next
  if (!lost.length && found.length===1 && next) return en ? 'Added '+next : next+' 추가'
  if (!found.length && lost.length===1 && old) return en ? 'Removed '+old : old+' 제외'
  return en ? 'Different stops' : '방문지 구성 변경'
}

export function compareRoutes(previous, response, en=false) {
  const before = previous?.options, after = response?.options
  if (!before?.length || !after?.length || [...before,...after].some(c=>!c.stop_ids?.length)) return null
  const changes = []
  const kept = [], extra = [], removed = []
  if (previous.state && response.state) {
    const older = conditions(previous,en), current = conditions(response,en)
    for (const [key,label] of current) {
      if (!label) continue
      if (!older.has(key)) extra.push(label)
      else if (older.get(key)) kept.push(label)
    }
    for (const [key,label] of older) if (label && !current.has(key)) removed.push(label)
  }

  // [추가 개념] 순서가 같은 동선을 먼저 짝짓고, 남은 코스에서만 같은 장소의 순서 변경을 찾는다.
  // 후보 번호 재발급·점수 변화와 순위 이동만으로는 새 동선 수를 늘리지 않는다.
  const key = c=>JSON.stringify(c.stop_ids)
  const unordered = c=>JSON.stringify([...c.stop_ids].sort())
  const unused = new Set(before.keys())
  function match(course, identify) {
    for (const index of unused) {
      if (identify(before[index])===identify(course)) {
        unused.delete(index)
        return index
      }
    }
    return -1
  }
  const same = after.map(c=>match(c,key))
  const added = same.filter(i=>i<0).length
  if (before.length!==after.length) changes.push((en?'Routes · ':'추천 수 · ')+before.length+' → '+after.length)
  if (same.some((i,j)=>i>=0 && i!==j)) changes.push(en?'Ranking changed':'추천 순위 변경')
  const reordered = after.map((c,i)=>same[i]===-1 && match(c,unordered)>=0)
  after.forEach((course,i)=>{
    if (same[i]!==-1) return
    const title = en ? 'Route '+(i+1)+' · ' : (i+1)+'번 코스 · '
    if (reordered[i]) changes.push(title+(en?'Visit order changed':'방문 순서 변경'))
    else if (unused.has(i)) changes.push(title+placeChange(before[i],course,en))
    else changes.push(title+(en?'New route':'새 동선'))
  })
  return {added,changes,kept,extra,removed}
}
