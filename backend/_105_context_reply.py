"""현재 발화 → 동반자 공감 한두 문장. 02/02_langchain.py 19~22행의 입력·표현 분리와 097을 참고했다.
추천 계산에 반환하지 않는 표시용 함수다. T/F는 명시적 오프라인 비교에서만 전달한다.
"""
import re

from ._097_companion_reply import FEELINGS, PRIDE, RELIEF, SCOPE
from ._102_context_rules import contextual, frames, PAST, FUTURE

# 한국어 조사를 붙인 짧은 구로 관리한다. 영어와 한국어 모두 사용자에게 없는 동기·원인은 덧붙이지 않는다.
WISH = {"춤":("춤추고 싶은 마음","dancing"), "휴식":("쉬고 싶은 마음","resting"),
        "전시":("전시를 보고 싶은 마음","seeing an exhibition"), "산책":("걷고 싶은 마음","going for a walk"),
        "카페":("카페에 가고 싶은 마음","visiting a café"), "독서":("책을 읽고 싶은 마음","reading"),
        "쇼핑":("쇼핑하고 싶은 마음","shopping"), "등산":("산에 가고 싶은 마음","hiking"),
        "식사":("식사를 즐기고 싶은 마음","going out for a meal"), "독서 모임":("독서 모임에 가고 싶은 마음","joining a book club")}
# [추가 개념] 사실을 말하는 첫 문장과 응답을 이어가는 방식을 분리한다. 외형과 회원 프로필은 입력에 없다.
FOLLOW = {
    "mixed":(("어느 쪽을 먼저 고려하면 좋을까요?","Which would you like to make room for first?"),
             ("두 마음 중 하나만 고르실 필요는 없어요.","There's room for both here.")),
    "tired":(("어느 정도의 활동이 편하실까요?","How much activity would feel comfortable?"),
             ("중간에 쉬어 가셔도 괜찮아요.","It's okay to take a break along the way.")),
    "uneasy":(("지금 가장 신경 쓰이는 것부터 이야기해 볼까요?","Would you like to start with what's on your mind?"),
              ("마음이 가는 만큼만 들려주세요.","You're welcome to share as much or as little as you like.")),
    "bright":(("그 기분을 어떻게 이어 가고 싶으세요?","How would you like to spend this moment?"),
              ("조금 더 누리고 싶은 순간이 있다면 들려주세요.","I'd be glad to hear what you'd like to linger over.")),
    "activity":(("그중 가장 기대하는 부분이 있을까요?","What part are you looking forward to most?"),
                ("어떤 점에 마음이 가는지 궁금해요.","I'd love to hear what draws you to it.")),
    "open":(("먼저 정하고 싶은 게 생기면 알려주세요.","Let me know if there's something you'd like to decide first."),
            ("지금은 말로 다 정리하지 않으셔도 괜찮아요.","You don't have to put it all into words right now.")),
}

def companion_reply(text, *, style=None):
    """추천용 상태는 건드리지 않고 이번 발화의 자기·현재 근거로만 답한다. skip·전언에서는 확인을 열어 둔다."""
    if not text.strip():
        return "기분은 비워 두셔도 괜찮아요. 여행 이야기를 이어 가 볼까요?"
    en = int(not re.search("[가-힣]",text) and bool(re.search("[A-Za-z]",text)))
    state, annotation = contextual(text)
    current = state.state.emotions
    wishes = [k for k in state.state.desired if k in WISH]
    self_now = [c for c,s in frames(text) if s=="self" and not (PAST.search(c) or FUTURE.search(c) or SCOPE.search(c))]
    tag="open"
    if len(current)>1:
        tag="mixed"
        labels={"피로":("피곤함","tiredness"),"기쁨":("기쁨","happiness"),"설렘":("설렘","excitement"),
                "불안":("걱정","worry"),"짜증":("짜증","frustration"),"슬픔":("슬픔","sadness"),
                "평온":("편안함","calm"),"외로움":("외로움","loneliness"),"지루함":("지루함","boredom"),"스트레스":("스트레스","stress")}
        a,b=(labels[k][en] for k in current[:2])
        opening=(f"한편으로는 {a}, 또 한편으로는 {b}도 느끼시는군요.",f"It sounds like there's both {a} and {b} in this moment.")[en]
    elif "피로" in current and wishes:
        tag="tired"; wish=WISH[wishes[0]]
        opening=(f"피곤한 중에도 {wish[0]}은 있으시군요. 편한 속도로 즐길 방법을 함께 살펴봐요.",
                 f"Even with that tiredness, {wish[1]} still appeals to you. We can look for a way to enjoy it at your pace.")[en]
    elif any(RELIEF.search(c) for c in self_now) and "평온" in current:
        tag="bright";opening=("한숨 돌리는 기분이시군요. 그 여유를 어떻게 보내고 싶으세요?","It sounds like a weight has lifted. How would you like to spend this moment?")[en]
    elif any(PRIDE.search(c) for c in self_now):
        tag="bright";opening=("스스로 뿌듯하게 느끼시는군요. 어떤 점이 특히 마음에 남았어요?","That sounds like a moment you feel proud of. What stands out to you?")[en]
    elif current:
        label=current[0];tag="tired" if label=="피로" else "bright" if label in {"기쁨","설렘","평온"} else "uneasy"
        opening=(("오늘은 피곤하시군요. 천천히 이야기 나눠도 좋아요.","It sounds like you're tired. We can take this at your pace.")[en]
                 if label=="피로" and not wishes else FEELINGS[label][en])
        if wishes:
            activity=WISH[wishes[0]]
            opening+=(" "+activity[0]+"도 소중히 두고 이야기해 봐요.",f" We can make room for {activity[1]}, too.")[en]
    elif wishes:
        tag="activity"; activity=WISH[wishes[0]]
        opening=(activity[0]+"이 있으시군요. 어떤 분위기면 더 좋을까요?",f"Let's start with {activity[1]}. What kind of atmosphere would you enjoy?")[en]
    elif annotation["uncertainty"]!="none":
        opening=("지금 딱 맞는 말을 찾지 못하셔도 괜찮아요.","It's okay if the right words haven't come to you yet.")[en]
    else:
        opening=("들려주셔서 고마워요. 지금 마음에 걸리는 부분부터 이야기해도 좋아요.","Thank you for telling me. We can start wherever feels right to you.")[en]
    if style in {"T","F"}:
        # 이미 있는 후속 질문과 연달아 묻지 않고 같은 사실 뒤의 한 문장만 바꾼다.
        first=opening if current and wishes and tag not in {"tired","mixed"} else re.split(r"(?<=[.!?])\s+",opening,maxsplit=1)[0]
        return first+" "+FOLLOW[tag][int(style=="F")][en]
    return opening
