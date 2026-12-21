"""입력 문장을 역할별 표준어·변경 지시·확인 사항으로 바꾸는 개발용 기준 해석기.

수업: 06_NLP 자연어 처리/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 셀 3~4·6의
전처리/맞춤 토큰화, 01 토큰화 및 형태소 분석-NLTK.ipynb 셀 4·7~9의 형태 정규화.
추가: 부정과 정정에 필요한 조사·어미를 보존하고 긴 명사구부터 인식한다.
"""

import re
import unicodedata
from decimal import Decimal


# 약속된 표준어만 화면과 다음 단계로 전달한다. 각 패턴은 한국어 활용 또는 영어 단어 형태다.
EMOTIONS = {
    "피로": r"피곤|피로|지쳤|지쳐|지치|지친|녹초|방전|기진맥진|\b(?:tired|exhausted|worn out|drained)\b",
    "기쁨": r"행복|기쁘|기뻐|기쁜|기분이?\s*좋|즐겁|즐거워|신나(?!게)|신났|신난|\b(?:happy|joyful|glad)\b",
    "슬픔": r"슬프|슬퍼|슬펐|슬픈|우울|속상|\b(?:sad|downhearted|blue)\b",
    "불안": r"불안|걱정|긴장|초조|\b(?:anxious|worried|nervous)\b",
    "설렘": r"설레|설렜|설렌|설렘|기대돼|\b(?:excited|thrilled)\b",
    "짜증": r"짜증|킹받|화가\s*나|화났|\b(?:annoyed|irritated|angry)\b",
    "외로움": r"외롭|외로워|외로운|\blonely\b",
    "평온": r"마음이?\s*편안|차분해|차분한\s*기분|\bi (?:am|feel) calm\b",
    "스트레스": r"스트레스|\bstress(?:ed)?\b",
    "지루함": r"심심|지루|\bbored\b",
}
ACTIVITIES = {
    "독서 모임": r"독서\s*(?:모임|클럽|동아리)|북\s*클럽|\b(?:book|reading)\s+clubs?\b",
    "클럽": r"클럽|\b(?:clubbing|nightclubs?|clubs?)\b",
    "춤": r"춤|\bdanc(?:e|es|ing)\b",
    "음주": r"(?<![가-힣])술(?!래|술)|음주|맥주|소주|와인|\b(?:alcohol|beer|wine|booze|alcoholic drinks?)\b",
    "휴식": r"쉬고|쉬기|쉬러|쉴|쉬었|휴식|쉬자|쉬어|쉬는|\b(?:rest(?:ing)?|relax(?:ing)?)\b",
    "카페": r"카페|커피숍|\b(?:caf[eé]s?|coffee shops?)\b",
    "산책": r"산책|걷고|걷기|\b(?:stroll(?:ing)?|(?:take|go for) a walk)\b",
    "전시": r"전시|미술관|\b(?:exhibitions?|art museums?)\b",
    "독서": r"독서|책\s*읽|\bread(?:ing)? (?:a )?books?\b",
    "식사": r"맛집|식사|밥\s*먹|\b(?:dine|dining|eat out)\b",
    "쇼핑": r"쇼핑|\bshopping\b",
    "등산": r"등산|\bhik(?:e|ing)\b",
}
CONDITIONS = {
    "조용한 환경": r"조용|한적|\b(?:quiet|peaceful)\b",
    "실내": r"실내|\bindoors?\b",
    "야외": r"야외|실외|\boutdoors?\b",
    "혼잡": r"사람\s*많|붐비|복잡한\s*곳|혼잡|\bcrowd(?:ed|s)?\b",
    "계단": r"계단|\bstairs?\b",
    "휠체어 접근": r"휠체어|\bwheelchair(?: accessible)?\b",
    "도보 이동": r"오래\s*걷|장시간\s*걷|\blong walks?\b",
}
CONTEXT = {
    "time": {
        "오늘": r"오늘|\btoday\b", "내일": r"내일|\btomorrow\b",
        "주말": r"주말|\bweekend\b", "오전": r"오전|아침|\bmorning\b",
        "오후": r"오후|\bafternoon\b", "저녁": r"저녁|\bevening\b",
    },
    "place": {
        "서울": r"서울|\bseoul\b", "홍대": r"홍대|\bhongdae\b",
        "성수": r"성수|\bseongsu\b", "강남": r"강남|\bgangnam\b",
        "한강": r"한강|\bhan river\b", "종로": r"종로|\bjongno\b",
        "잠실": r"잠실|\bjamsil\b", "북촌": r"북촌|\bbukchon\b",
    },
    "transport": {
        "대중교통": r"대중\s*교통|\bpublic transport(?:ation)?\b",
        "지하철": r"지하철|\b(?:subway|metro)\b", "버스": r"버스|\bbus\b",
        "도보": r"도보|걸어서|\bon foot\b", "택시": r"택시|\btaxi\b",
        "자전거": r"자전거|\b(?:bike|bicycle)\b",
    },
}
MONEY = re.compile(r"(?<![\d.,])(\d{1,8}(?:,\d{3})*(?:\.\d{1,2})?)\s*(만|천)?\s*원(?:\s*(이하|이내|까지|미만|이상|초과|정도))?")
CLOCK = re.compile(r"(?<!\d)(오전|오후)?\s*(\d{1,2})\s*시(?!간)(?:\s*(\d{1,2})\s*분)?")
CLAUSE_BREAK = re.compile(
    r"[!?;。\n]+|(?<!\d)\.|\.(?!\d)|,(?!\d)|지만|으나\s+|\s+반면|\b(?:but|however)\b|\band\s+(?=i\b)|"
    r"(?:그리고|그런데)|(?<=싫)고|(?<=좋)고|(?<=싶)고|(?<=싶어)도"
)
AVOID = re.compile(r"싫|피하|피할|피하고|피해|피했|원치|원하지\s*않|싶지\s*않|하지\s*않|말아|안\s*(?:가|마|하|먹|추|갈|할)|못\s*마|금주|제외|금지|사절|없이|없는|\b(?:not|never|avoid|without|hate|don't|cannot|can't|no)\b")
NEED = re.compile(r"반드시|무조건|필수|꼭|해야|이어야|여야|만\s*(?:가능|가|원|돼)|\b(?:must|essential|need(?:s)? to|required|only)\b")
PREFER = re.compile(r"선호|가능하면|좋겠|좋아|좋은|좋다|면\s*좋|\b(?:prefer|like|ideally)\b")
WANT = re.compile(r"싶|원해|원하|갈래|가자|가고|할래|하자|쉴래|추자|방문|해볼래|\b(?:want|join|go|let's|would love|would like)\b")
WITHDRAW = re.compile(r"철회|취소|빼\s*줘|빼자|빼고|빼\s*주세요|빼$|빼야|삭제|\b(?:remove|cancel|drop)\b")
ADD = re.compile(r"추가|넣어|넣자|더하|\b(?:add|include)\b")
SWITCH = re.compile(r"말고|대신(?:에)?|에서\s+(?=\S+(?:으)?로\s*(?:바꿔|변경))|\binstead of\b")
NEGATED_MOOD = re.compile(r"^\s*(?:하지|하진|지는|지|하지는|지도|하다고)\s*않")
UNCLEAR_NEGATION = re.compile(r"싫(?:지|진|지는)\s*않|안\s*(?:가고|하고|먹고)\s*싶지\s*않|\bnot (?:that i )?(?:dislike|hate)\b")


def normalize(text):
    """전각·대소문자와 따옴표를 통일하되 부정어, 어미, 문장 경계를 남긴다."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return re.sub(r"[^\S\n]+", " ", text).strip()


def mentions(text, vocabulary):
    """긴 어구의 범위를 먼저 차지한다. 예를 들어 book club 속 club은 재분류하지 않는다."""
    matches = [(m.start(), m.end(), label) for label, pattern in vocabulary.items()
               for m in re.finditer(pattern, text)]
    ordered = sorted(matches, key=lambda item: (item[0], -(item[1] - item[0])))
    accepted = []
    for match in ordered:
        if not accepted or match[0] >= accepted[-1][1]:
            accepted.append(match)
    return accepted


def situation(clause, has_mood):
    """이름·시각·금액은 지원하는 형식만 반환하며 원문 조각을 결과에 넣지 않는다."""
    found = []
    clock = CLOCK.search(clause)
    clock_value = None
    if clock:
        period, hour, minute = clock.groups()
        if 0 <= int(hour) <= (12 if period else 23) and int(minute or 0) < 60:
            clock_value = f"{period + ' ' if period else ''}{int(hour)}시"
            if minute:
                clock_value += f" {int(minute)}분"
    for field, values in CONTEXT.items():
        for start, end, value in mentions(clause, values):
            # '오늘 지쳤다'는 감정 발생 시점일 수 있어 여행 날짜로 채우지 않는다.
            if field == "time" and ((value == "오늘" and has_mood) or
                                    (value in {"오전", "오후"} and clock_value)):
                continue
            found.append((start, end, field, value))
    if clock_value:
        found.append((*clock.span(), "time", clock_value))
    for match in MONEY.finditer(clause):
        number, unit, bound = match.groups()
        amount = Decimal(number.replace(",", "")) * {"만": 10000, "천": 1000, None: 1}[unit]
        if amount <= 999999999 and amount == amount.to_integral_value():
            bound = {"까지": "이하", "이내": "이하"}.get(bound, bound)
            found.append((*match.span(), "budget", f"{int(amount)}원" + (f" {bound}" if bound else "")))
    return found


def targets(text, has_mood=False):
    """활동과 상황을 같은 위치 기준으로 정렬해 인접한 대상 사이에서만 부정의 범위를 찾는다."""
    words = [(start, end, "activity" if value in ACTIVITIES else "condition", value)
             for start, end, value in mentions(text, {**ACTIVITIES, **CONDITIONS})]
    return sorted(words + situation(text, has_mood))


NO_DRINK = re.compile(r"안\s*마(?:시(?:고\s*싶)?|실래|셔)|마시(?:고\s*싶)?(?:지|진|지는)\s*않|마시기\s*싫")


def extract(text):
    """절에서 확인한 사실과 수정 지시를 분리한다. 일반 희망에는 변경 이력을 꾸며 넣지 않는다."""
    facts, issues = [], []
    for segment in CLAUSE_BREAK.split(normalize(text)):
        clause = segment.strip(" ,")
        if not clause:
            continue
        before = len(facts)
        switch = SWITCH.search(clause)
        replacement = None
        if switch:
            left, right = clause[:switch.start()], clause[switch.end():]
            if switch.group() == "instead of":
                left, right = right, left
            first, second = targets(left), targets(right)
            old = first[-1][3] if first else None
            new = second[0][3] if second else None
            if old and new and old != new:
                facts.append(("replace", (old, new)))
                replacement = new
                clause = right
            elif old and not new:
                facts.append(("withdraw", (old, None)))
                clause = right
            else:
                issues.append("바꿀 대상을 확인해 주세요")
                continue

        mood_matches = mentions(clause, EMOTIONS)
        for start, end, value in mood_matches:
            if re.search(r"(?:안|not|never)\s*$", clause[:start]) or NEGATED_MOOD.search(clause[end:]):
                # 부정된 감정은 현재 감정에 넣지 않는다. 이전 감정이 있으면 병합 단계에서 제거한다.
                facts.append(("negated_emotion", value))
            elif not re.match(r"(?:고|하고|해지고|어지고|지고)\s*싶", clause[end:]):
                facts.append(("emotions", value))
        terms = targets(clause, bool(mood_matches))
        if UNCLEAR_NEGATION.search(clause):
            issues.append("이중 부정의 뜻을 확인해 주세요")
            continue
        for index, (start, end, kind, value) in enumerate(terms):
            # 같은 절 안의 서로 다른 명사를 섞지 않도록 이 명사의 앞뒤에서 극성 단서를 찾는다.
            left = clause[terms[index - 1][1] if index else 0:start]
            right = clause[end:terms[index + 1][0] if index + 1 < len(terms) else len(clause)]
            # '춤과 음주는 싫어'처럼 연결된 명사는 뒤의 공통 술어를 상속한다.
            next_index = index + 1
            while next_index < len(terms) and re.fullmatch(r"\s*(?:과|와|및|하고|and|or)\s*", right):
                next_index += 1
                right = clause[terms[next_index - 1][1]:terms[next_index][0] if next_index < len(terms) else len(clause)]
            english_neg = re.search(r"\b(?:not|don't|never|avoid|without|hate|no|can't|cannot)\b", left)
            korean_prefix = re.search(r"안\s*$", left)
            withdrawn = WITHDRAW.search(right) or re.search(r"\b(?:remove|cancel|drop)\b", left)
            explicit_add = ADD.search(right) or re.search(r"\b(?:add|include)\b", left)
            # '마시지 않지만 춤은'에서 '지 않'은 술에만 붙는다. 뒤 활동에는 전파하지 않는다.
            negative = (AVOID.search(right) or english_neg or korean_prefix
                        or (value == "음주" and (NO_DRINK.search(right) or re.search(r"안\s*당겨", right))))
            if withdrawn:
                facts.append(("withdraw", (value, None)))
            elif negative:
                facts.append(("avoided", value))
            elif kind in {"time", "place", "budget", "transport"}:
                facts.append((kind, value))
                bounded_amount = kind == "budget" and value.endswith((" 이하", " 미만", " 이상", " 초과"))
                if bounded_amount or NEED.search(left + " " + right):
                    facts.append(("required", value))
                if explicit_add and not replacement:
                    facts.append(("add", (None, value)))
            elif NEED.search(left + " " + right):
                facts.append(("required", value))
            elif replacement == value or explicit_add:
                facts.append(("desired" if value in ACTIVITIES else "preferences", value))
                if explicit_add and not replacement:
                    facts.append(("add", (None, value)))
            elif value in CONDITIONS:
                facts.append(("preferences", value))
            elif PREFER.search(clause) and not WANT.search(clause):
                facts.append(("preferences", value))
            elif WANT.search(clause) or clause.strip() == clause[start:end]:
                facts.append(("desired", value))
        if not terms and WITHDRAW.search(clause):
            issues.append("철회할 대상을 확인해 주세요")
        if mood_matches and WANT.search(clause) and not terms:
            issues.append("원하는 활동을 확인해 주세요")
        if len(facts) == before:
            issues.append("이 표현의 뜻을 확인해 주세요")
    return facts, list(dict.fromkeys(issues))
