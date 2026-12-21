"""11-V. 현재 요청에서 인물별 활동·조건 범위를 구분한다.
06/03 Kiwi 셀 4의 전처리, 08/02 langgraph_conditional_edge.py 21~48·94~103행의 분기 방식을 따른다.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from . import _016_baseline as rules


# [PnJ 적용] 같은 활동이어도 누구의 희망인지에 따라 점수에 넣을지가 달라진다.
# 탭에는 허용된 관계명과 활동·조건만 보낸다. 사용자 이름·원문은 담지 않는다.
PEOPLE = r"친구|동행인?|일행|동생|언니|오빠|누나|형|어머니|엄마|아버지|아빠|이모|손님|부모님|할머니|할아버지|아이|조카|배우자|아내|남편|아들|딸"
OTHER = re.compile(r"(?<![가-힣])(" + PEOPLE + r")(?:들)?(?:은|는|이(?=\s)|가|께서|에게는|한테는)")
SELF = re.compile(r"(?<![가-힣])(?:저는|나는|난|전|제가|내가|저만|나만|본인은)(?=\s)")
BOUNDARY = re.compile(r"[.?!。;\n]|,(?!\d)")
ACCESS = re.compile(r"계단.{0,13}(?:(?:쓸|이용할|오를|걸을)\s*수\s*없|못|불가|어려|힘들|피하|피해|없이|없는)")
WHEEL = re.compile(r"휠체어.{0,12}(?:필수|가능|접근|이용|타|쓰|사용|들어|갈\s*수)")
# '없어야'는 계단 회피이고 '필요'는 휠체어 접근의 필수 근거다. 016에서 일반 선호로
# 내려가기 전에 해당 명사와 붙은 서술어만 정리한다. 정정·철회 단서는 별도로 남긴다.
STEP_FREE = re.compile(r"계단(?:이|은|을|도)?\s*(?:절대\s*)?(?:없어야(?:만)?|있으면\s*안\s*(?:돼|되)|"
                       r"(?:이용할|오를|쓸)\s*수\s*없|못\s*(?:써|올라|이용))")
WHEEL_NEEDED = re.compile(r"휠체어(?:가|는|를|로)?\s*(?:(?:접근|출입|이용)(?:이|은)?\s*)?"
                          r"(?:필요(?:해|하|한|합)|가능(?:해|하|한|합)|타(?:고|요|는데|는)|"
                          r"(?:사용|이용)(?:해|하|한|합|중)|쓰(?:고|는|는데)|써요)(?!지|나요|는지)")
ALCOHOL = re.compile(rules.ACTIVITIES["음주"], re.I)
VENUE = re.compile(
    r"(?:주류|술|음주)(?:을|를|가|이)?\s*(?:마실\s*수\s*있는|파는|판매(?:하는)?|가능한|허용하는)\s*"
    r"(?:곳|장소|식당|가게|매장)(?:는|은|을|를)?\s*(?:(?:전부|다|모두|꼭)\s*)?(?:피하(?:고\s*싶)?|피해|싫|제외|금지|안\s*가)(?:어요|요)?")
OTHER_DRINK = re.compile(r"커피|음료|물(?:은|을|이|도)|주스|우유|차(?:는|를|도)|라떼|콜라|에이드|탄산")
# ‘사람이 너무 적은 곳을 피하고’에서 부정 대상은 앞의 식사·춤이 아니라 장소 분위기다.
# 동행인을 분리한 뒤 같은 구간을 015의 기존 ‘혼잡’과 170의 방향 판단에 함께 쓴다.
PEOPLE_COUNT = r"(?:사람|인파)(?:들)?(?:이|은|가|는)?\s*(?:(?:너무|너무나|정말|지나치게|유난히|별로|거의|아예)\s*){0,2}"
CROWDED = re.compile(PEOPLE_COUNT + r"많(?=은|고|으면|아서|다|아|지)")
SPARSE = re.compile(PEOPLE_COUNT + r"(?:적은|적게|없는|없고|적으면|없으면|드문)|한산|한적|인적이?\s*드문")
# ‘평소에는’에서 시작해 ‘이번엔’과 대비한 일반 취향만 제외한다. 알레르기·필수 조건은 이 식에 들어오지 않는다.
HABIT = re.compile(r"(?:평소(?:에)?(?:는|엔)?|원래(?:는)?)\s*(?:조용|한적|활기차|활기찬|시끌벅적|북적이)"
                   r"(?:한|하는|하고|고|는)?\s*(?:곳|분위기|동네|장소)(?:을|를|가|이)?\s*(?:좋아하|선호하|좋아했|선호했)"
                   r"(?:지만|는데|고|어도|더라도)[ .,]*(?:그래도\s*)?(?=오늘|지금|이번|이번만큼|이제)")


def separate_atmosphere(text):
    """[PnJ 적용] ‘춤추고 싶은데 사람이 없는 곳은 싫어’의 '싫어'가 춤에 붙지 않게 나눈다."""
    def boundary(hit):
        prefix = re.split(r"[,.?!;\n]|지만", text[:hit.start()])[-1]
        if rules.WANT.search(prefix) or re.search(r"(?:즐기|마시|추|놀)고\s*$", prefix):
            return ". " + hit[0]
        return hit[0]
    return SPARSE.sub(boundary, text)


class CompanionChoice(BaseModel):
    """동행인의 개인 선택과 동행인 때문에 공통으로 필요한 접근 조건을 구분한다."""
    model_config = ConfigDict(extra="forbid", strict=True)
    person: str
    role: Literal["desired", "avoided", "preferences", "required"]
    label: str

    @model_validator(mode="after")
    def permitted(self):
        if not re.fullmatch(PEOPLE, self.person) or self.label not in rules.ACTIVITIES.keys() | rules.CONDITIONS.keys():
            raise ValueError("동행인의 관계와 활동을 확인해 주세요.")
        return self


def remember(choices, person, role, label):
    """같은 동행인이 같은 활동을 정정할 때만 이전 선택을 대체한다."""
    choices[:] = [v for v in choices if (v.person, v.label) != (person, label)]
    if role:
        choices.append(CompanionChoice(person=person, role=role, label=label))


def personal_words(text, previous=None, choices=None, *, alcohol=False):
    """여행 해석용 절과 별도 동행인 태그로 나눈다. 공감용 원문은 수정하지 않는다."""
    # [PnJ 적용] 여행 의도 분석에 한해서 동사 어미와 현재의 금주를 016에서 인식하는 표현으로 맞춘다.
    # 금주 장소와 본인의 음주 거절을 구분한다. 과거 감정은 분명한 시점 대조에서만 분리한다.
    text = re.sub(r"금주\s*중(?:인데|이지만)?", "술 없이", text)
    # 이 함수는 대화 첫 턴과 062 재해석에서 모두 호출된다. 변환한 표준어가 다시
    # 변환되지 않게 한다. 원문에 없던 제약을 넣지 않도록 '필요 없다'는 먼저 처리한다.
    text = re.sub(r"휠체어(?:가|는)?\s*(?:접근(?:이|은)?)?\s*필요(?:가?\s*없|하?지\s*않|한\s*건\s*아니)", "휠체어 조건 철회", text)
    text = re.sub(r"\b(?:do not|don't|no longer)\s+need\s+(?:a\s+)?step[- ]free(?: access)?\b",
                  "remove stairs", text, flags=re.I)
    text = re.sub(r"\bstep[- ]free(?: access)?\b", "avoid stairs", text, flags=re.I)
    text = re.sub(r"\b(?:do not|don't|no longer)\s+(?:need|require)\s+(?:a\s+)?wheelchair(?: access)?\b",
                  "remove wheelchair", text, flags=re.I)
    text = re.sub(r"\b(?:need|require|use)\s+(?:a\s+)?wheelchair(?: access)?\b",
                  "required wheelchair", text, flags=re.I)
    text = STEP_FREE.sub("계단 피하기", text)
    text = re.sub(r"책을\s*읽", "책 읽", text)
    text = re.sub(r"안\s*마실게", "안 마실래", text)
    text = re.sub(r"(?<=(?:맥주|소주|와인))가\s*당긴대", "를 마시고 싶대", text)
    text = re.sub(r"(?<=술)이\s*당긴대", "을 마시고 싶대", text)
    text = re.sub(r"어제(?:는|엔)?\s*(?:기분[이가]?\s*)?(?:" + "|".join(rules.EMOTIONS.values())
                  + r")(?:했|웠|았|었|했었|났)(?:는데|지만|다가|어도)[,. ]*(?=오늘|지금|이제)", "", text)
    if choices is None:
        choices = []
    if previous:
        alcohol |= "음주" in previous.desired + previous.avoided + previous.required + previous.preferences
    alcohol |= any(v.label == "음주" for v in choices)
    pieces = []
    last = 0
    for hit in OTHER.finditer(text):
        end = min((m.start() for p in (BOUNDARY, SELF, OTHER) if (m := p.search(text, hit.end()))),
                  default=len(text))
        phrase = text[hit.end():end]
        # 동행인의 감정을 사용자의 현재 감정으로 전달하지 않는다. 활동·공통 조건은 기존 검사로 보낸다.
        if rules.mentions(phrase, rules.EMOTIONS) and not rules.targets(phrase) and not re.search(
                r"알레르|알러지|미성년|단차|휠체어|필수|예약|숙소|호텔|서울|구청|금지|필요", phrase):
            pieces.append(text[last:hit.start()])
            last = end
            continue
        # 인물 자체가 목적어인 '친구가 필요해'나 단순 동행 설명에는 적용하지 않는다.
        if not (rules.WANT.search(phrase) or rules.AVOID.search(phrase) or rules.PREFER.search(phrase)
                or rules.WITHDRAW.search(phrase) or rules.NO_DRINK.search(phrase)
                or re.search(r"해도\s*되|마셔도|마신대|마실래|안\s*당겨", phrase)
                or ACCESS.search(phrase) or WHEEL.search(phrase) or WHEEL_NEEDED.search(phrase)):
            continue
        # 연령·식품·예산과 미지원 필수 조건은 공통 검사 경로를 생략하지 않는다.
        if re.search(r"미성년|\d+\s*세|알레르|알러지|예산|원\s*(?:이하|미만)|첫\s*날|둘째\s*날|\d+\s*일차", phrase):
            continue
        safety = []
        if ACCESS.search(phrase):
            remember(choices, hit[1], "avoided", "계단")
            safety.append("계단 피하기")
        if (WHEEL.search(phrase) or WHEEL_NEEDED.search(phrase)) and not re.search(r"필수.{0,4}아니|필요\s*없", phrase):
            remember(choices, hit[1], "required", "휠체어 접근")
            safety.append("휠체어 필수")
        if not safety and (rules.NEED.search(phrase) or VENUE.search(phrase)):
            continue
        alcohol |= bool(ALCOHOL.search(phrase))
        facts, _ = rules.extract(phrase)
        for role, label in facts:
            if role == "withdraw":
                remember(choices, hit[1], None, label[0])
            elif role in {"desired", "avoided", "preferences"} and label in rules.ACTIVITIES.keys() | rules.CONDITIONS.keys():
                if label not in {"계단", "휠체어 접근"}:
                    remember(choices, hit[1], role, label)
        if alcohol and rules.NO_DRINK.search(phrase) and not OTHER_DRINK.search(phrase):
            remember(choices, hit[1], "avoided", "음주")
        pieces.extend([text[last:hit.start()], ". ".join(safety) + ". " if safety else ""])
        last = end
    clean = "".join([*pieces, text[last:]]).strip(" ,.?!") if pieces else text
    # '필수'를 해당 대상 바로 앞에 두어 뒤의 일반 희망으로 필수 조건이 옮겨가지 않게 한다.
    clean = WHEEL_NEEDED.sub("필수 휠체어", clean)
    # 목적어가 빠졌을 때에만 직전 술 문맥을 빌린다. '오늘'은 거절의 대상이 아니다.
    # 여행지에서 술 자체를 팔지 않아야 한다는 조건은 개인 비음주와 따로 검사한다.
    clean = VENUE.sub("금주 장소", clean)
    if alcohol or ALCOHOL.search(clean):
        def fill(match):
            clause = re.split(r"[.,?!;]|지만|는데", clean[:match.start()])[-1]
            if ALCOHOL.search(clause) or OTHER_DRINK.search(clause):
                return match[0]
            # 원래 거절 동사와 어미를 그대로 둔다. '안 마실래요'를 평소 '싫어한다'로 바꾸지 않는다.
            return "술을 " + match[0]
        clean = rules.NO_DRINK.sub(fill, clean)
        # '안 당긴다'는 술 외에도 쓰이므로 단일 동행인 희망이고 본인 절에 목적어가 없을 때만 적용한다.
        if {x.label for x in choices if x.role == "desired"} == {"음주"}:
            clean = re.sub(r"((?:저는|나는|난|전)\s*(?:별로\s*)?)(안\s*당겨)", r"\1술은 \2", clean)
    clean = re.sub(r"((?:조용한|한적한|활기찬)\s*(?:곳|분위기|동네|장소)(?:을|를|가|이)?)\s*(평소(?:에는|엔))(?=\s*(?:좋아|선호))",
                   r"\2 \1", clean)
    clean = HABIT.sub("", clean)
    # ‘혼잡’ 앞의 정도 표현만 정리한다. ‘않은/싫다’는 기존 절 단위 부정 판단에 남긴다.
    return separate_atmosphere(CROWDED.sub("사람 많", clean))


def cancelled_places(words, records):
    """공개 이름과 바로 뒤 취소 동사가 맞을 때만 이번 계획의 제외 장소를 분리한다.

    활동명(예: 미술관)이 포함된 고유명을 121에 남기면 활동 전체의 취소로 커진다.
    날짜별 지정은 다른 날까지 취소하지 않도록 별도 확인한다.
    """
    cancelled = []
    joined = "\n".join(words)
    names = {p.name_ko for p in records if p.name_ko and p.name_ko in joined}
    for name in sorted(names, key=lambda s: (-len(s), s)):
        target = re.compile(re.escape(name) + r"(?:만|은|는|을|를)?\s*(?:방문|일정)?(?:만|은|는|을|를)?\s*"
                            r"(?:취소|제외|빼)(?:해\s*주세요|해|줘|고|하고|주세요)?")
        indices = [i for i, v in enumerate(words) if target.search(v)]
        if indices:
            # 나중에 같은 곳을 다시 넣었다면 이전 제외가 새 요청을 무조건 덮으면 안 된다.
            if any(name in v for v in words[indices[-1] + 1:]):
                raise ValueError("앞서 취소한 장소를 다시 방문하실까요? 여행 스타일에서 최종 방문지만 알려 주세요.")
            cancelled.append(name)
            words = [target.sub("", v).replace(name, "") for v in words]
    return words, cancelled
