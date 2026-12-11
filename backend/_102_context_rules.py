"""절 단위 화자·시점·극성 → 현재 여행 상태와 연구용 언급. 회원 상태와 원문은 저장하지 않는다.
수업 06/03 영화 리뷰 셀 4·14의 전처리와 예측 분리, 08/02 조건부 분기의 일반 함수를 참고했다.
"""
import re

from . import _016_baseline as base
from ._015_intent import interpret, MindRequest

# 쉼표가 금액·관계절을 잘라 주체가 바뀌는 일을 피한다. 명시적 주어/시점, 대조·문장 경계를 쓴다.
BOUNDARY = re.compile(
    r"[!?;。\n]+|(?<!\d)\.|\.(?!\d)|지만|(?:았|었|했|인)는데(?=\s)|"
    r"\b(?:but|however|whereas)\b|(?:[,，]\s*|\s+)(?=(?:나는|저는|지금은|오늘은|이제는|"
    r"(?:right )?now i\b|i (?:want|feel|am|would)\b))|그리고|(?<=싫)고")
OTHER_SUBJECT = re.compile(
    r"(친구|동행(?:인)?|배우자|팀원|가족|누나|언니|동생|사촌|부모님|엄마|아빠|사람들)(?:들)?(?:은|는|이|가)|"
    r"\b(?:my|our|the)\s+(?:travel(?:ling)?\s+)?(?:friend|partner|companion|roommate|aunt|sister|brother|dad|mom|colleague|family)\b|"
    r"^\s*(?:she|he|they)\b")
GROUP = re.compile(r"동행|같이\s*(?:갈|가|여행)|함께\s*(?:갈|가|여행)|\b(?:partner|companion|with me|with us)\b")
REPORTED = re.compile(r"(?:다|했|싶|간|았|었|좋)[대래](?:요)?(?:\s|$)|다고\s*(?:했|전|쓰)|기사에")
SELF = re.compile(r"(?:^|\s)(?:나는|저는|제가|내가|나는요|제\s*마음)|^\s*(?:i\b|i'm\b|as for me)")
PAST = re.compile(r"어제|예전|저번|지난(?:주|달|번)|그때|작년|었을 때|\b(?:yesterday|last week|used to|i was|i felt|i used)\b")
FUTURE = re.compile(r"내일|다음\s*(?:날|주)|미래|\b(?:tomorrow|next week|will feel|might feel)\b")
WISHED_END = re.compile(r"^(?:아|어|워|해|하)?(?:지고\s*싶|졌으면|었으면|고\s*싶|기를\s*(?:바라|원)|할\s*것\s*같)")
WISHED_START = re.compile(r"\b(?:want|wish|hope|would like)\b[^,.!?]{0,20}\b(?:feel|be|were)\s*$")
MOOD_END_PAST = re.compile(r"^(?:했|았|었|웠|웠었|웠던|었었)|(?:했어요|했는데|했었|웠어요|었어요)\s*$")
AMBIGUOUS = re.compile(r"모르겠|미정|잘\s*모르|정하지|못\s*정|확실하지|\b(?:not sure|undecided|can't tell|cannot tell)\b")
RELIEF = re.compile(r"홀가분|안도감|마음이\s*놓|한시름\s*놓|\brelieved\b")
MOODS = {**base.EMOTIONS, "평온": base.EMOTIONS["평온"] + "|" + RELIEF.pattern}
NONMOOD = re.compile(r"^(?:한|운|로운|나는|되는|스러운|찬|게)\s*(?:춤|활동|음악|영화|공연|책|분위기)|"
                     r"^(?:\s+(?:movie|music|song|film|book|dance|activity))(?![a-z])")
RESET_MOOD = re.compile(r"지금은|이제는|정정(?:할|해)|\b(?:actually now|instead i feel|now i feel)\b")
DIRECT_NEG = re.compile(r"(?:안|못|\bnot|\bnever)\s*(?:really\s+)?$")
META_NEG = re.compile(r"싫어?하(?:지|진|지는)\s*않|싫(?:진|지는|지)\s*않|"
                      r"(?:꼭|반드시).{1,32}(?:다는|단)\s*(?:뜻|건|것)[은이가]?\s*아니|"
                      r"\b(?:wouldn't|would not) say\b.{0,22}\b(?:don't|do not|dislike)\b|"
                      r"\bnot asking for\b|\bnot (?:that i )?(?:dislike|hate)\b")


def frames(text):
    """전언의 주어를 같은 문장 안에서만 이어받고 자기 주어가 다시 나오면 전환한다."""
    for sentence in re.split(r"[!?;。\n]+|(?<!\d)\.|\.(?!\d)", base.normalize(text)):
        subject = "self"
        for piece in BOUNDARY.split(sentence):
            clause = piece.strip(" ,")
            if not clause:
                continue
            if OTHER_SUBJECT.search(clause):
                subject = "companion" if GROUP.search(clause) else "third_party"
            elif SELF.search(clause):
                subject = "self"
            elif REPORTED.search(clause):
                subject = "unknown"
            yield clause, subject


def read_clauses(text, previous=None):
    """어휘가 실제로 누구의 어떤 시점에 붙었는지 확인한다. 과거 감정 언급은 현재 상태에 합치지 않는다."""
    facts, issues, mentions = [], [], []
    for clause, subject in frames(text):
        past, future = bool(PAST.search(clause)), bool(FUTURE.search(clause))
        local, doubts = base.extract(clause)
        # '싫어하지 않는다'는 금지도 방문 신청도 아니다. 선호에 대한 진술을 보류하고 다음 절은 계속 읽는다.
        suspended = bool(META_NEG.search(clause))
        if suspended:
            local=[]
            doubts=["겹친 부정에서 실제로 원하는 활동을 확인해 주세요"]
        # 부정이 동사 뒤에 붙는 한국어와 영어의 완곡한 거절은 절 안의 대상에만 적용한다.
        targets = base.mentions(clause, {**base.ACTIVITIES, **base.CONDITIONS})
        if len(targets) == 1 and not suspended:
            start, end, target = targets[0]
            tail = clause[end:]
            refusal = re.search(r"사양|싶은\s*건\s*아니|피해야|은\s*무리|는\s*무리|are out for me", tail)
            refusal = refusal or re.search(r"\bpass on\s*$", clause[:start])
            if refusal and not base.UNCLEAR_NEGATION.search(clause):
                local = [(r,v) for r,v in local if v != target] + [("avoided",target)]
            elif (previous and target in previous.desired and re.search(r"^\s*(?:일정|계획|요청|희망)(?:만|을|은|\s*하나만)?\s*(?:지워|지우|삭제)",tail)):
                local=[("withdraw",(target,None))]
        for role, val in list(local):
            if role == "required" and val in base.ACTIVITIES and base.WANT.search(clause):
                local.append(("desired",val))
        # 활동·조건의 병합은 기존 코드가 담당한다. 화자의 여행 조건으로 볼 수 없는 절은 유보한다.
        applicable = subject == "self" and (not past or base.WANT.search(clause) and not re.search(r"싶었|wanted", clause))
        if applicable:
            facts.extend((role, val) for role, val in local if role not in {"emotions","negated_emotion"})
            issues.extend(doubts)
        elif any(role in {"required","avoided"} for role,_ in local):
            issues.append("누구에게 적용할 조건인지 확인해 주세요")
        if AMBIGUOUS.search(clause):
            issues.append("아직 정하지 않은 내용을 확인해 주세요")
        for kind, vocab in [("emotion", MOODS), ("activity", base.ACTIVITIES)]:
            for start, end, label in base.mentions(clause, vocab):
                left, right = clause[:start], clause[end:]
                time = "past" if past else "future" if future else "present"
                negated = bool(DIRECT_NEG.search(left) or base.NEGATED_MOOD.search(right)
                               or re.match(r"(?:는|은|이|가|하진|하지는|지는)?\s*(?:아니|않)", right))
                if kind == "emotion":
                    if label == "피로" and re.search(r"(?:폰|전화기|노트북|기기|battery|phone|laptop).{0,12}$",left):
                        continue
                    if NONMOOD.search(right):
                        continue
                    if WISHED_END.search(right) or WISHED_START.search(left):
                        time = "future"
                    elif MOOD_END_PAST.search(right) and not future:
                        time = "past"
                    elif re.search(r"\bi (?:feel|am)\s*$",left) and re.match(r"\s+(?:about|for)\b",right):
                        time = "present"  # 내일 일에 대해 지금 느끼는 감정이다.
                    if subject == "self" and time == "present" and not suspended:
                        if previous and RESET_MOOD.search(clause) and not negated:
                            facts.extend(("negated_emotion", old) for old in previous.emotions if old != label)
                        facts.append(("negated_emotion" if negated else "emotions", label))
                else:
                    negated |= ("avoided", label) in local
                    if not past and (base.WANT.search(clause) or base.PREFER.search(clause)):
                        time = "present"  # 021은 '내일 하고 싶다'의 현재 희망과 활동 일자를 분리한다.
                item = dict(kind=kind, label=label, subject=subject, time=time, negated=negated, intensity=None)
                if item not in mentions:
                    mentions.append(item)
    # 기존에 선택한 한 활동을 철회하고 같은 발화에서 한 가지로 교체할 때만 대체로 묶는다.
    if previous:
        withdrawn = [v[0] for k,v in facts if k == "withdraw" and v[0] in previous.desired]
        additions = {v for k,v in facts if k == "desired" and v not in previous.desired}
        if len(withdrawn) == len(additions) == 1 and not any(k in {"add","replace"} for k,v in facts):
            facts = [("replace",(v[0],next(iter(additions)))) if k == "withdraw" and v[0] == withdrawn[0]
                     else (k,v) for k,v in facts]
    return facts, list(dict.fromkeys(issues)), mentions


def contextual(text, previous=None):
    """015와 같은 입력 계약·이전 상태 병합을 사용하며 별도의 연구용 주체·시점 주석도 반환한다."""
    request = MindRequest(text=text, previous=previous)
    facts, issues, mentions = read_clauses(request.text, request.previous)
    result = interpret(text, previous, lambda _: (facts, issues))
    result.method = "clause-rules-dev1"
    uncertain = bool(AMBIGUOUS.search(base.normalize(text)) or META_NEG.search(base.normalize(text))) or bool(issues and not facts)
    annotation = dict(state=result.state.model_dump(), changes=[x.model_dump() for x in result.changes],
                      mentions=mentions, uncertainty="ambiguous" if uncertain else "none")
    return result, annotation
