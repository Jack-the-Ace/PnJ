"""기존 해석의 감정·활동과 이번 발화 → 동반자의 짧은 응답. 내용은 저장하지 않는다.

[수업 기반] 06 문장 RNN - 다음 문장 예측 셀 3·8의 대화쌍과 응답 선택(첫 셀이 1번).
[PnJ 적용] 첫 시연은 검증할 수 있는 문장을 선택한다. 아바타 식별자나 회원 성향은 받지 않는다.
"""
import re

from ._015_intent import analyze


# 언어마다 자연스러운 한 문장으로 감정을 되짚는다. 수치나 원인을 덧붙이지 않는다.
FEELINGS = {
    "피로": ("오늘은 피곤하시군요.", "It sounds like you're tired today."),
    "기쁨": ("기분이 좋으시군요!", "It's lovely to hear you're feeling good!"),
    "슬픔": ("마음이 가라앉으셨군요.", "It sounds like you're feeling down."),
    "불안": ("마음이 불안하시군요.", "Feeling uneasy can be uncomfortable."),
    "짜증": ("짜증이 나셨군요.", "That sounds frustrating."),
    "외로움": ("외로움을 느끼고 계시는군요.", "Feeling lonely can be hard."),
    "평온": ("마음이 편안하시군요.", "It's good to hear you're feeling calm."),
    "스트레스": ("스트레스를 느끼고 계시는군요.", "It sounds like you're under stress."),
    "지루함": ("지루하게 느껴지셨군요.", "It sounds like you're feeling bored."),
    "설렘": ("설레는 마음이 드셨군요.", "It sounds like you're looking forward to something."),
}

# [변경 이유] 과거·전언·부정이 있는 문장에서 키워드 하나를 현재 본인의 감정으로 되돌려 주면
# 오해가 커진다. 이 표시는 응답의 단정만 줄이고 해석 결과·장소 순위에는 전달하지 않는다.
SCOPE = re.compile(
    r"친구|동행|가족|동생|언니|형은|그분|[대래]요|어제|예전|그때|지난|작년|였는데|했었|았던|"
    r"아니|않|안\s+|모르겠|없지|싶지|싫|싶었|했으면|었으면|"
    r"\b(friend|partner|sister|brother|she|he|they|yesterday|used to|was|were|hope|wish|not|never|"
    r"don't|didn't|isn't|wasn't|unsure)\b", re.I)
CURRENT_SELF = re.compile(r"(?:(?:[.?!,]|는데|지만|고요|대요)\s*|^)(오늘은|지금은|저는|나는|전 지금)\s*|"
                          r"(?:[.?!,]\s*|\bbut\s+)(today I|now I|I feel|I want|I'm)\b", re.I)
RELIEF = re.compile(r"홀가분|안도감|마음이 놓|\b(?:i feel|i'm|i am) relieved\b", re.I)
PRIDE = re.compile(r"스스로.{0,7}(?:뿌듯|대견)|뿌듯해|성취감을 느|\bproud of myself\b", re.I)


def companion_reply(text, emotions, desired, energetic=False, style=None):
    """공통 말투로 답한다. style은 오프라인 표현 실험에서만 T/F를 명시적으로 주며 기본은 균형형이다."""
    en = bool(re.search("[A-Za-z]", text)) and not re.search("[가-힣]", text)
    def say(ko, english):
        return english if en else ko

    if not text.strip():
        return "기분은 비워 두셔도 괜찮아요. 여행 이야기를 이어 가 볼까요?"
    # 이전 시점·다른 주체 뒤에 본인 현재 절을 명시한 경우 그 절만 공감에 사용한다.
    # 여행 요청 전체와 기존 해석 객체는 건드리지 않는다.
    if SCOPE.search(text):
        for mark in reversed(list(CURRENT_SELF.finditer(text))):
            start = mark.start(1) if mark.group(1) else mark.start(2)
            if start > 0 and not SCOPE.search(text[start:]):
                text = text[start:]
                focus = analyze(text).state
                emotions, desired, energetic = focus.emotions, focus.desired, False
                break
    uncertain = bool(SCOPE.search(text))
    if uncertain:
        opening = say("들려주셔서 고마워요.", "Thank you for telling me.")
    elif len(emotions) > 1:
        opening = say("여러 마음이 함께 드시는군요.", "It sounds like you're feeling more than one thing at once.")
    elif RELIEF.search(text):
        opening = say("한숨 돌리는 기분이시군요.", "It sounds like you're feeling some relief.")
    elif PRIDE.search(text):
        opening = say("스스로 뿌듯하게 느끼신 순간이군요.", "It sounds like this is a moment of pride for you.")
    elif emotions and emotions[0] in FEELINGS:
        opening = FEELINGS[emotions[0]][int(en)]
    elif energetic:
        opening = say("오늘은 활기찬 기분이시군요.", "It sounds like you have some energy today.")
    elif desired:
        opening = say("해 보고 싶은 일을 들려주셨네요.", "Thank you for sharing what you'd like to do.")
    else:
        opening = say("이야기해 주셔서 고마워요.", "Thank you for sharing that.")

    if not uncertain and "피로" in emotions and "춤" in desired:
        opening += say(" 춤추고 싶은 마음도 함께 고려할게요.", " I'll keep your wish to dance in mind, too.")
    if style == "T" and uncertain:
        ending = say("지금 가장 먼저 이야기하고 싶은 부분이 있을까요?", "Which part would you like to talk about first?")
    elif style == "T":
        ending = say("먼저 어떤 일정이 편할지 하나씩 살펴볼까요?", "Shall we start with what would fit your day?")
    elif style == "F":
        ending = say("더 들려주고 싶으시면 천천히 말씀해 주세요.", "If you'd like to tell me more, please take your time.")
    else:
        return opening
    return f"{opening} {ending}"
