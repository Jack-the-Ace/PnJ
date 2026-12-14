"""공개 서울 활동 의도: 발화 → 주요 희망·선호·필수·회피, 장소 근거 → 핵심 경험 충족 여부.

[수업 기반] 01_Python/01_basic.py 83~105행의 함수·사전·정렬, 08/02 langgraph_conditional_edge.py
95~118행의 명시적 분기. 대화 턴 사이에는 허용된 태그만 전달하고 원문은 저장하지 않는다.
"""
import re
from typing import Literal

from pydantic import Field

from ._015_intent import Contract
from . import _016_baseline as rules
from ._144_request_scope import personal_words


Tag = Literal["클럽", "춤", "음주", "댄스 수업", "K-POP", "음악 감상", "조용한 음악 감상",
              "교류 프로그램", "야간 활동", "자유 댄스", "미성년 입장", "금주 장소"]


class ExperienceIntent(Contract):
    primary: list[Tag] = Field(default_factory=list, max_length=10)
    preferred: list[Tag] = Field(default_factory=list, max_length=10)
    required: list[Tag] = Field(default_factory=list, max_length=10)
    avoided: list[Tag] = Field(default_factory=list, max_length=10)


PATTERNS = {
    "클럽": r"나이트클럽|클러빙|클럽|\b(?:nightclubs?|clubbing|clubs?)\b",
    "댄스 수업": (r"(?:안무|춤|댄스)(?:를|을)?\s*(?:배우|배워|익히|수업|레슨|클래스)|"
               r"dance\s+(?:class(?:es)?|lessons?)|learn\s+(?:to dance|(?=(?:k[- ]?pop\s+)?choreography))"),
    "춤": r"춤|댄스|\bdanc(?:e|ing)\b", "K-POP": r"k[- ]?pop|케이팝",
    "음주": rules.ACTIVITIES["음주"],
    "음악 감상": (r"음악(?=\s*(?:을|이|은|도)?\s*(?:듣|들으|들으러|들으며|감상|말고|싫))|음감|"
              r"(?:listen(?:ing)? to |hear )music|music listening|listening\s+(?:bar|room)|리스닝\s*(?:바|룸)"),
    "교류 프로그램": (r"사교|교류|(?:사람들?|친구들?)(?:과|와|하고|이랑)?\s*(?:함께\s*)?(?:어울|교류)|"
                   r"새(?:로운)?\s*(?:사람|친구)(?:들)?(?:을|를|와|과)?\s*(?:만나|만들|사귀|사귈)|"
                   r"친구(?:를)?\s*(?:사귀|사귈)|\b(?:sociali[sz]e|meet (?:new )?(?:people|friends)|make (?:new )?friends)\b"),
    "야간 활동": r"밤\s*문화|야간\s*(?:관광|활동)|밤(?:에(?:는)?|에는|늦게)?\s*(?:신나게\s*)?(?:놀|즐기|돌아다니)|nightlife|night\s*out",
    "자유 댄스": r"댄스\s*플로어|댄스\s*플로워|dance\s*floor|자유롭게\s*춤",
}
NEGATIVE = re.compile(r"^\s*(?:은|는|이|가|을|를|도|에|에서)?\s*(?:없이|없는|말고|빼고|제외|싫|피하|피해|원치|원하지|안\s*(?:마시|가|하)|(?:마시|가|추|배우|듣)(?:기|고\s*싶)?\s*(?:싫|지\s*않))")
SOFT = re.compile(r"가능하면|되도록|되면|기회가\s*(?:되|있)|선호|곁들이|ideally|prefer")
# 이용자가 직접 밝힌 동행·입장 요건만 조건으로 전달한다. 계정이나 외모로 나이를 추정하지 않는다.
MINOR_ADMISSION = re.compile(
    r"(?:미성년(?:자)?|(?:만\s*)?19\s*세\s*미만)(?:인(?:데|\s*우리)|(?:이?야|예요|이에요|입니다)|"
    r"도?\s*(?:입장|출입|이용|관람|참가)\s*(?:할\s*수\s*있|가능|허용)|"
    r"(?:가|도)?\s*(?:동행|일행|함께|같이|있어))|"
    r"\b(?:i(?:'m| am)|we(?:'re| are)) (?:a minor|under (?:age |the age of )?19|minors)\b|"
    r"\bminors (?:must be (?:allowed|admitted)|can (?:enter|attend))\b|"
    r"(?<!\d)(?:만\s*)?(?:[1-9]|1[0-8])\s*(?:살|세)(?:인데|이야|이에요|입니다|인\s*(?:동생|아이|일행))|"
    r"(?:중학생|고등학생)(?:인데|이야|이에요|입니다|인\s*(?:동생|일행))|"
    r"\b(?:i(?:'m| am)|we(?:'re| are)) (?:[1-9]|1[0-8])(?: years? old|[- ]year[- ]olds?)\b|"
    r"\bi(?:'m| am) (?:[1-9]|1[0-8])(?=\s*(?:[,!.?]|$|and (?:I|want to)\b))", re.I)


def extract_experience(text):
    """같은 절 안에서도 부정·필수 단서가 붙은 대상을 찾아 인접한 다른 활동에 옮기지 않는다."""
    text = personal_words(text)
    roles = {"미성년 입장": "required"} if MINOR_ADMISSION.search(rules.normalize(text)) else {}
    if re.search(r"금주\s*(?:장소|시설)", text):
        roles["금주 장소"] = "required"
    for clause in rules.CLAUSE_BREAK.split(rules.normalize(text)):
        # 책 모임·스포츠 동아리의 '클럽'은 나이트클럽 근거로 쓰지 않는다.
        clause = re.sub(r"(?:북|독서|스포츠|테니스|골프|축구)\s*클럽|\b(?:book|reading|sports?|tennis|golf)\s+clubs?\b", " ", clause)
        matches = [(m.start(), m.end(), tag) for tag, pattern in PATTERNS.items()
                   for m in re.finditer(pattern, clause, re.I)]
        for start, end, tag in sorted(matches):
            # '춤 수업'은 하나의 활동이다. 내부의 '춤'을 중복 해석하지 않는다.
            if any(a <= start and end <= b and b-a > end-start for a,b,_ in matches):
                continue
            before = clause[max((b for _,b,_ in matches if b <= start), default=0):start]
            after = clause[end:min((a for a,_,_ in matches if a >= end), default=len(clause))]
            if tag == "춤" and re.match(r"\s*(?:공연|performance|show)", after):
                continue
            if tag == "음악 감상" and re.search(r"조용|차분|quiet|peaceful", before, re.I):
                tag = "조용한 음악 감상"
            negated = NEGATIVE.search(after) or re.search(r"(?:\b(?:avoid|no|without|not|hate)|don't\s+(?:want\s+to\s+)?(?:drink|hear)|안)\s*$", before, re.I)
            if negated or (tag == "음주" and (rules.NO_DRINK.search(after) or re.search(r"안\s*당겨", after))):
                roles[tag] = "avoided"
            elif (re.search(r"(?:꼭|반드시|무조건|필수로|must(?: have| include)?|only)\s*$", before)
                  or re.match(r"^(?:은|는|이|가|도)?\s*(?:꼭|필수|반드시|must|required|가능해야|있어야)", after)):
                roles[tag] = "required"
            elif SOFT.search(before) or re.match(r"^(?:도|가|이|을|를)?\s*(?:가능하면|있으면\s*좋|면\s*좋|선호)", after):
                roles[tag] = "preferred"
            else:
                roles[tag] = "primary"
    return ExperienceIntent(**{field: [tag for tag, role in roles.items() if role == field]
                               for field in ExperienceIntent.model_fields})


def merge_experience(previous, current, *, replacing=False):
    """같은 태그를 다시 말하면 최신 역할을 사용한다. 수업·클럽 등 서로 다른 유형은 구분해 둔다."""
    previous = ExperienceIntent.model_validate(previous or {})
    changed = {label for values in current.model_dump().values() for label in values}
    merged = {}
    for role in ExperienceIntent.model_fields:
        carried = [] if replacing and role in {"primary", "preferred"} else getattr(previous, role)
        merged[role] = [x for x in carried if x not in changed] + getattr(current, role)
    # 춤·술과 함께 말한 '어울리고 싶어'는 사교적 분위기 희망이다. 실제 교류를 필수로
    # 지정한 경우와 교류 자체가 방문 목적인 경우에만 교류 프로그램의 존재를 요구한다.
    main_goals = set(merged["primary"] + merged["required"])
    if ("교류 프로그램" in merged["primary"] and
            ({"클럽", "자유 댄스"} & main_goals or {"춤", "음주"} <= main_goals)):
        merged["primary"].remove("교류 프로그램")
        merged["preferred"].append("교류 프로그램")
    return ExperienceIntent(**merged)


def core_evidence(intent):
    """핵심 장소가 같은 방문에서 제공해야 하는 활동 증거를 고른다. 선호는 충족 필터에 넣지 않는다."""
    requested = set(intent.primary + intent.required)
    core = set()
    if "댄스 수업" in requested:
        core.add("댄스 수업")
        if "K-POP" in requested:
            core.add("K-POP")
    if "클럽" in requested:
        core.add("클럽")
    if "자유 댄스" in requested or ("춤" in requested and requested & {"음주","클럽"} and "댄스 수업" not in requested):
        core.add("자유 댄스")
        if "음주" in requested:
            core.add("음주")
    if "교류 프로그램" in requested:
        core.add("교류 프로그램")
        if "춤" in requested:
            core.add("춤")
    core.update(requested & {"야간 활동", "음악 감상", "조용한 음악 감상"})
    return sorted(core)
