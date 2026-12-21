// [수업 기반] 01_basic.py 69~83행 사전·집합, 02 langgraph_conditional_edge.py 94~116행 단계 분기.
// [PnJ 적용] 서버의 기존 공감 단서와 현재 화면의 질문·조회 상태 → 현재 대화 프로필 한 장.
// 캐릭터, MBTI, 사용자 원문을 입력으로 받지 않는다. 이전 말풍선이나 여행 조건은 수정하지 않는다.
export function chatExpression({ step, busy, searching, reply, failed, confirming }) {
  if (failed) return 'sorry'
  if (busy) return searching && (busy === 'recommend' || busy === 'refine') ? 'thinking' : 'listening'
  // 해당 응답을 받은 직후만 반응한다. 이후의 날짜 확인·재검색으로 이전 소식을 넘기지 않는다.
  if (step === 'dates' || step === 'result') {
    if (reply === 'support') return 'empathyA'
    // 둘째 밤 선택 등 실제 확인 질문이 남아 있을 때만 질문하는 표정을 쓴다.
    if (step === 'result' && confirming) return 'asking'
    if (reply === 'surprise') return 'surprised'
    if (reply === 'bright') return 'bright'
  }
  // 074에서 날짜나 스타일을 실제로 묻는 두 단계에서만 밝은 질문을 허용한다.
  if (reply === 'ask' && (step === 'dates' || step === 'style')) return 'asking'
  return 'listening'
}

// 손과 머리의 여백이 사진마다 다르다. 원본의 가로세로에 같은 배율을 적용한다.
export function profileStyle(crop) {
  const y = crop?.eye ? 43 - crop.eye * crop.zoom + (crop.y ?? 0) : crop?.y ?? 0
  return {objectPosition:(crop?.x ?? 50)+'% top', top:y+'%',
    transformOrigin:(crop?.x ?? 50)+'% top', transform:'scale('+(crop?.zoom ?? 1)+')'}
}
