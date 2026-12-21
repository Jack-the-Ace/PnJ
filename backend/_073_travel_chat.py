"""미호의 대화에서 받은 현재 상태·기간·활동 → 날짜별 개인화 코스와 설명.

[수업 기반] 08/01 langgraph_basic.py 29~66행과 08/02 langgraph_conditional_edge.py
95~127행의 TypedDict, 일반 노드, 조건부 엣지. 관광 조회는 054·062·068에 맡긴다.
사용자가 답변을 작성하는 동안 서버 그래프나 DB 연결을 열어 두지 않는다.
"""
import asyncio
import re
from datetime import date, datetime, timedelta, timezone
from itertools import combinations, product
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import Field, field_validator, model_validator

from . import _016_baseline as rules
from . import _176_talk as speech
from ._224_chat_display import lookup_started
from ._052_tourism_data import server_setting
from ._054_tourism_graph import course_lookup_session
from . import _053_tourism_mcp as catalog
from . import _062_recommendation_graph as ranking
from . import _068_course_graph as courses
from ._015_intent import Contract, MindState, analyze
from ._081_experience_intent import ExperienceIntent, core_evidence, extract_experience, merge_experience
from ._083_seoul_weather import forecast_for_day
from ._090_trip_choices import mean_fit, ordered_choices
from . import _121_refinement as refinement
from . import _170_dialog as dialog
from . import _193_turn as spoken
from . import _207_course_evidence as evidence
from . import _171_stay as stay
from . import _232_ordered_route as route
from . import _236_trip_weather as weather
from ._236_trip_weather import SPAN, mentioned_days
from . import _238_meal_stay as dining
from . import _296_stay_scope as scope
from . import _241_daily_itinerary as itinerary
from . import _244_day_requests as daily_requests
from . import _312_course_alternatives as alternatives
from ._144_request_scope import CompanionChoice, personal_words, cancelled_places, ALCOHOL


class ChatMood(MindState):
    # [PnJ 적용] 추천 해석기에는 넘기지 않는 탭 전용 단서다. 원문을 재전송하지 않도록 허용표만 받는다.
    talk_cues: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("talk_cues")
    @classmethod
    def known_cues(cls, values):
        if not set(values) <= speech.TALK_CUES:
            raise ValueError("대화 단서를 확인해 주세요.")
        return values

    # 탭 안에서만 동행인의 선택을 보관한다. 015의 본인 희망·MCP 인자와 분리한다.
    # 015에 없는 업종을 '독서'나 '호텔'로 바꾸지 않는다. 탭에서도 원문 대신 허용한 키만 받는다.
    visit_requests: dict[Literal["독립서점", "서점", "만화방"],
                         Literal["희망", "추가", "필수", "추가 필수"]] = Field(default_factory=dict)
    companions: list[CompanionChoice] = Field(default_factory=list, max_length=64)
    outside: bool = False
    hotels: dict[str, bool] = Field(default_factory=dict, max_length=12)

    @field_validator("hotels")
    @classmethod
    def public_hotels(cls, values):
        if values and not set(values) <= {p.id for p in catalog.read_hotels()}:
            raise ValueError("숙소 선택을 확인해 주세요.")
        return values
    stay_tags: list[str] = Field(default_factory=list, max_length=24)
    sequence: list[str] = Field(default_factory=list, max_length=4)

    @field_validator("sequence")
    @classmethod
    def known_sequence(cls, values):
        # 한 단계당 한 종류, 서버의 표준 명칭만 허용한다. 회원이 쓴 원문은 다음 턴에 필요 없다.
        if (not set(values) <= route.LABELS.keys()
                or len({route.LABELS[v] for v in values}) != len(values)):
            raise ValueError("방문 순서를 확인해 주세요.")
        return values

    @field_validator("stay_tags")
    @classmethod
    def known_stay(cls, values):
        if not set(values) <= dialog.STAY_MARKS:
            raise ValueError("숙박 조건을 확인해 주세요.")
        return list(dict.fromkeys(values))

    purpose: dialog.TripPurpose = Field(default_factory=dialog.TripPurpose)
    active_preference: bool = False
    experience: ExperienceIntent = Field(default_factory=ExperienceIntent)
    repeat_activity: bool = False
    # 062에서 이미 해석하는 활기와 공개 자치구만 턴 사이에 전달한다. 숙소명·주소 원문은 담지 않는다.
    energetic: bool = False
    district: str | None = None
    avoided_districts: list[str] = Field(default_factory=list, max_length=25)
    # 첫 메시지 원문 대신 검증된 조건만 다음 화면으로 넘긴다.
    meal_stay: dining.Request = Field(default_factory=dining.Request)
    rain: Literal["required", "preferred", "withdrawn"] | None = None
    next_week: bool = False
    week_days: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(default=None, max_length=7)
    week_end: int = Field(default=6, ge=0, le=6)
    requested_days: int | None = Field(default=None, ge=1, le=366)

    @field_validator("district")
    @classmethod
    def known_district(cls, value):
        if value is not None and value not in catalog.DISTRICTS:
            raise ValueError("서울 자치구를 확인해 주세요.")
        return value

    @field_validator("avoided_districts")
    @classmethod
    def known_exclusions(cls, values):
        if any(area not in catalog.DISTRICTS for area in values):
            raise ValueError("피하고 싶은 서울 자치구를 확인해 주세요.")
        return list(dict.fromkeys(values))


class MoodTurn(Contract):
    text: str = Field(default="", max_length=1000)


class StyleTurn(MoodTurn):
    mood: ChatMood = Field(default_factory=ChatMood)
    # 32개를 모두 쓴 뒤에도 이유 질문과 마지막 조건 철회는 가능하다. 실제 조건은 33개를 받지 않는다.
    question: str = Field(default="", max_length=1000)
    seoul_offer: bool = False
    empty_result: bool = False
    omit: list[Annotated[str, Field(max_length=128)]] = Field(default_factory=list, max_length=48)
    start_date: str | None = None
    end_date: str | None = None
    # 여행 선택 전까지만 탭이 보낸 추가 입력을 차례로 반영한다. 원문을 DB나 MCP로 넘기지 않는다.
    refinements: list[Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S")]] = Field(
        default_factory=list, max_length=32)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date is None and self.end_date is None:
            return self
        if not self.start_date or not self.end_date:
            raise ValueError("시작일과 종료일을 함께 고르거나 ‘아직 미정’을 선택해 주세요.")
        for value in (self.start_date, self.end_date):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError("날짜를 연-월-일 형식으로 확인해 주세요.")
            date.fromisoformat(value)
        if self.end_date < self.start_date:
            raise ValueError("종료일은 시작일과 같거나 늦어야 해요.")
        return self


# [수업 기반] 01_basic.py 69~72행. 이전 선택을 복사하고 언급된 업종만 변경한다.
VISIT = re.compile(r"독립\s*(?:서점|책방)|동네\s*책방|서점|책방|만화\s*방")
def visit_requests(text, prior=None):
    """현재 본인 절에서 요청한 업종과 강도만 남긴다. 관련 시설명이나 책 읽기는 별개다."""
    requests = dict(prior or {})
    for part in re.split(r"[.?!,;\n]|(?:고|면)\s+나서", text):
        for match in VISIT.finditer(part):
            head, tail = part[:match.start()], part[match.end():]
            label = "만화방" if match[0].startswith("만화") else "독립서점" if match[0].startswith("독립") else "서점"
            if re.search(r"친구|동생|엄마|아빠|일행|동료",head) and not re.search(r"나는|저는|내가|제가|같이|함께",head):
                continue
            # ‘빼지 마’는 삭제 지시가 아니다. 앞에서 확정된 강도도 보존한다.
            if re.search(r"(?:빼|취소하|제외하|지우|철회하)지\s*(?:마|말|않)",tail):
                continue
            if re.search(r"싶대|다는데|다더라|갔었|다녀왔|근처|앞에서",tail):
                continue
            if (re.search(r"^(?:은|는|을|를|도|에|만|방문|다시|이번엔|이제는?|그냥|\s)*(?:말고|취소|빼|제외|철회|대신|안\s*갈|싫|가지\s*않|가고\s*싶지|필요\s*없)",tail)
                    or re.search(r"안\s*갈\s*$",head)):
                # ‘서점은 빼’에는 앞서 특정한 독립서점도 포함된다.
                requests.pop(label,None)
                if label == "서점":
                    requests.pop("독립서점",None)
                continue
            if re.search(r"않|말아|안\s*가|싶었|싶다던|갈까\s*말까",tail):
                continue
            if not (re.search(r"가고|시퍼|싶|갈래|들르|들러|들를|방문|추천|넣|추가|갈까|구경|둘러|꼭|반드시|필수|가자",part)
                    or re.fullmatch(r"\s*(?:에서|에|도|만)?(?:요)?\s*",tail)):
                continue
            # 순서와 필수 여부를 독립적으로 유지한다. ‘그 뒤에 꼭’의 한쪽만 잃지 않는다.
            old = requests.get(label, "")
            after = "추가" in old or re.search(r"그\s*다음|그\s*뒤|이어서|이후에|다음에|추가|(?:서점|책방|방)도",part)
            must = "필수" in old or rules.NEED.search(part) or re.search(r"^만(?:\s|$)",tail)
            requests[label] = ("추가 필수" if after else "필수") if must else ("추가" if after else "희망")
    return requests


def mood_turn(text, *, tone=""):
    """추천은 015 상태로 계산한다. 117·118·125가 만드는 공감 표현은 화면으로만 보낸다."""
    empathy = speech.companion_reply(text, tone=tone)
    cues = speech.mood_cues(text)
    safety = dialog.stay_tags(text).intersection({*spoken.CHECKS, *spoken.DETAILS, "식품 확인", "접근 확인", "동반 좌석 확인", "이동수단 확인"})
    companions = []
    text = dialog.solo_refusal(personal_words(spoken.subject_boundaries(text), choices=companions))
    # 표시에서 걸러 낸 기기·게임의 방전이 015에서 다시 본인의 피로가 되지 않도록
    # 같은 문맥 판정을 사용한다. 장소·필수 조건은 아래에서 원래 문장으로 검사한다.
    state = analyze(speech.intent_text(text)).state
    mentioned = [area for area in catalog.DISTRICTS if area in text]
    avoided = [area for area in mentioned if ranking.tourism.excludes_term(text, area)]
    districts = [area for area in mentioned if area not in avoided]
    energy = any(ranking.positive_mention(text, m) for m in ranking.ENERGY.finditer(text))
    spans = list(SPAN.finditer(text))
    duration = mentioned_days(spans[-1]) if spans else None
    active = any(ranking.positive_mention(text, m) for m in refinement.ENERGETIC.finditer(text))
    calendar = weather.parse([text], None, None, datetime.now(KST).date())
    purpose = dialog.trip_purpose(text)
    if purpose.pace:
        active = purpose.pace == "active"
    return {"state": ChatMood(purpose=purpose, meal_stay=dining.extract(text), rain=calendar["rain"], next_week=calendar["flexible"],
                              week_days=calendar["week_days"], week_end=calendar["week_end"],
                              **state.model_dump(), talk_cues=cues, companions=companions, active_preference=active,
                              visit_requests=visit_requests(text), sequence=route.extract(text),
                              outside=dialog.region(text), hotels=dialog.hotel_choices(text), stay_tags=sorted(dialog.stay_tags(text) | safety),
                              energetic=energy, experience=extract_experience(text),
                              repeat_activity=frequency(text)[0],
                              district=districts[0] if len(districts) == 1 else None,
                              avoided_districts=avoided,
                              requested_days=duration if duration and 1 <= duration <= 366 else None),
            "empathy": empathy, "method": "rules-v1", "empathy_method": "daily-haeyo-v4"}


MAX_DAYS = 7
KST = timezone(timedelta(hours=9))
ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
DAY_SPECIFIC = refinement.DAY_SPECIFIC
REPEAT = re.compile(r"매일|날마다|모든\s*날|each day|every (?:day|night)", re.I)
FREQUENCY = re.compile(r"(?:" + REPEAT.pattern + r"|한\s*번만|한\s*차례만|(?:only\s+)?once)"
                       r"(?:[은는]?\s*(?:말고|아니라|대신))?", re.I)
TOTAL_BUDGET = re.compile(r"(?:여행\s*)?(?:전체|총)\s*(?:여행\s*)?예산(?:은|는|이|을)?\s*"
                          r"(?:" + rules.MONEY.pattern + r"|(?:아직\s*)?미정)")


def frequency(text, previous=False):
    """횟수 정정만 따로 판정한다. '매일 말고'의 철회가 앞의 희망 활동까지 취소하지 않게 한다."""
    repeat = previous
    for hit in FREQUENCY.finditer(text):
        repeat = bool(REPEAT.match(hit[0]))
        if re.search(r"말고|아니라|대신", hit[0]):
            repeat = not repeat
    return repeat, FREQUENCY.sub(" ", text).strip()
OPEN_STYLE = re.compile(r"(?:아직|그냥|여행|스타일[은을]?|잘|모르겠[어어요]*|정하지\s*않았[어어요]*|미정[이야요]*|상관없[어어요]*|아무거나|추천해\s*줘|없[어어요]*|딱히|특별히|원하는\s*(?:건|것은)|\s|[.!?])+", re.I)
LODGING = re.compile(r"(?:숙소|호텔)(?:는|은|가|이|로는)?\s*([^,.!?;\n]{1,40}?)(?:에\s*(?:있고|있어(?:요)?|있는데|잡았고)|(?:이야|이고|이에요|예요|야)(?=[\s,.!?;]|$)|(?=[,.!?;\n]|$))")
FOODS = {"한정식": r"한정식|한식\s*코스", "한식": r"한식", "디저트": r"디저트|dessert", "브런치": r"브런치|brunch",
         "커피": r"커피|coffee", "비빔밥": r"비빔밥", "냉면": r"냉면", "초밥": r"초밥|스시|sushi",
         "떡볶이": r"떡볶이", "비건": r"비건|vegan", "채식": r"채식|vegetarian"}


def period(turn):
    """달력은 양끝 포함이다. 문장으로 분명하게 고친 날짜·기간은 달력보다 최신 값으로 본다."""
    text = turn.text
    # '오늘은 피곤해서 내일 전시를 보고 싶어'의 첫 시간은 감정 시점이다.
    # 생략한 여행일을 062가 오늘로 재해석하지 않도록 감정 바로 앞의 시간만 분리한다.
    feeling = "|".join(rules.EMOTIONS.values())
    text = re.sub(r"(?:오늘)(?:은|는)?\s*(?=(?:(?:너무|많이|좀|조금|정말|약간|기분이?)\s*)*(?:" + feeling + "))", "", text)
    start = date.fromisoformat(turn.start_date) if turn.start_date else None
    end = date.fromisoformat(turn.end_date) if turn.end_date else None
    iso = list(ISO.finditer(text))
    notes = []
    korean_day = re.compile(r"(?:(\d{4})년\s*)?(\d{1,2})월\s*(\d{1,2})일")
    if korean_day.search(text):
        supplied_year = start.year if start else None
        if any(not m[1] and not supplied_year for m in korean_day.finditer(text)):
            return [], text, ["여행 연도를 확인하려면 시작일과 종료일을 달력에서 골라 주세요."]
        text = korean_day.sub(lambda m: f"{int(m[1] or supplied_year):04}-{int(m[2]):02}-{int(m[3]):02}", text)
        # '12월 12일부터 14일까지'처럼 두 번째 달을 생략하면 첫 날짜의 달을 이어받는다.
        text = re.sub(r"(\d{4}-\d{2}-)\d{2}부터\s*(\d{1,2})일", lambda m: m[0].split("부터")[0] + "부터 " + m[1] + m[2].zfill(2), text)
        iso = list(ISO.finditer(text))
    if iso:
        try:
            parsed = [date.fromisoformat(m[0]) for m in iso]
        except ValueError:
            return [], text, ["문장에 적은 날짜를 실제 달력 날짜로 고쳐 주세요."]
        if len(iso) >= 2 and re.search(r"부터|까지|[~～]|through|\bto\b", text[iso[-2].end():iso[-1].start()], re.I):
            start, end = parsed[-2:]
        elif end and start:
            duration = end - start
            start = parsed[-1]
            if (date.max - start) < duration:
                return [], text, ["여행 기간이 달력 범위를 넘어가요. 날짜를 다시 골라 주세요."]
            end = start + duration
        else:
            start = end = parsed[-1]
        notes.append("마지막 여행 요청에 적은 날짜를 반영했어요.")
        text = re.sub(ISO.pattern + r"(?:부터|까지|에|로)?", " ", text)
    elif (unspecified := re.search(r"(?:여행\s*날짜|날짜|일정)(?:는|은|를|을)?\s*(?:아직\s*)?미정(?:이야|으로|이에요|이구)?", text)):
        start = end = None
        text = text[:unspecified.start()] + " " + text[unspecified.end():]
    else:
        relative = re.search(r"(오늘|내일|모레)(?:로\s*(?:바꿔|변경)|부터|(?:\s*당일)?\s*(?:여행|출발))", text)
        if not relative:
            relative = re.search(r"(오늘|내일|모레)(?=(?:(?!오늘|내일|모레)[^\n.!?]){0,35}(?:산책|관람|춤|전시|가고\s*싶|방문|걷고|쉬고))", text)
        if relative:
            new_start = datetime.now(KST).date() + timedelta(days=("오늘","내일","모레").index(relative[1]))
            if start and end and end - start > date.max - new_start:
                return [], text, ["여행 기간이 달력 범위를 넘어가요. 날짜를 다시 골라 주세요."]
            end = new_start + (end - start) if start and end else new_start
            start = new_start
    match = list(SPAN.finditer(text))
    length = (end - start).days + 1 if start and end else turn.mood.requested_days or 1
    if match:
        hit = match[-1]
        room_only = weather.room_nights(hit) and length > 1
        if not room_only:
            length = mentioned_days(hit)
        if not room_only and hit[1] and length != int(hit[1]) + 1:
            return [], text, ["말씀하신 숙박 수와 여행 일수가 달라요. 기간을 다시 확인해 주세요."]
        text = SPAN.sub(" ", text)
    elif courses.trip_span(text) == "다일 여행" and not (start and end and length > 1):
        return [], text, ["여러 날 여행이라면 시작일과 종료일 또는 정확한 일수를 알려 주세요."]
    if length < 1:
        return [], text, ["종료일이 시작일보다 빨라요. 기간을 다시 확인해 주세요."]
    if length > MAX_DAYS:
        return [], text, [f"요청한 {length}일을 확인했어요. 현재는 한 번에 최대 {MAX_DAYS}일의 코스를 구성할 수 있어요."]
    if start and (date.max - start).days < length - 1:
        return [], text, ["일정을 구성할 수 있는 날짜 범위를 벗어났어요. 달력을 확인해 주세요."]
    return [(start + timedelta(days=i)).isoformat() if start else None for i in range(length)], text.strip(), notes


def food_filter(text, records):
    """음식의 공개 근거를 음식점·카페에서만 찾는다. 공급자 설명에서 확인할 수 없는 음식은 보류한다."""
    positive, avoided = [], []
    for clause in rules.CLAUSE_BREAK.split(rules.normalize(text)):
        for label, pattern in FOODS.items():
            for hit in re.finditer(pattern, clause, re.I):
                # '술 없이 한정식'의 부정은 술에 붙는다. 음식 자체 앞뒤에 붙은 거절만 식단 제약으로 본다.
                suffix = clause[hit.end():]
                negative = (not ranking.positive_mention(clause, hit)
                            or re.match(r"^(?:은|는|이|가|을|를|도)?\s*(?:없이|없는|안\s*(?:먹|마)|(?:먹|마시)고\s*싶지)", suffix))
                (avoided if negative else positive).append(label)
    if avoided or re.search(r"알레르기|allerg(?:ic|y)|글루텐\s*프리", text, re.I):
        return {}, ["음식 성분·교차 접촉이나 식단 제외 조건을 현재 자료로 확인하기 어려워요. 음식 조건을 직접 확인한 뒤 선택해 주세요."], True
    if not positive:
        return {}, [], False
    names = {}
    for p in records:
        if set(p.activities).intersection({"식사", "카페"}) and all(
                re.search(FOODS[v], " ".join([p.name_ko, p.description or "", p.activity_basis or ""]), re.I) for v in positive):
            names[p.id] = [p.name_ko]
    label = "·".join(dict.fromkeys(positive))
    note = f"공개 음식점·카페 자료에서 {label} 근거를 확인했어요. 당일 메뉴는 운영처 확인이 필요해요." if names else f"현재 음식점·카페 자료에서 {label} 근거를 찾지 못했어요."
    return names, [note], not names


class TravelState(TypedDict, total=False):
    turn: StyleTurn
    profile: dict | None
    text: str
    previous: MindState
    dates: list
    budget: int | None
    district: str | None
    earlier_turn: dict
    names: dict
    daily: list
    daily_extras: list
    remaining: list
    candidate_limit: int
    limits: list[str]
    calls: list
    notes: list
    status: str
    message: str
    options: list
    related: list
    discovery: list
    mind: dict
    segments: list
    purpose: dict
    bounds: dict
    flexible: bool
    day_decisions: list
    lodging: str | None
    after_night: bool
    stay_notes: list[str]
    stay: dict
    sequence: list[str]
    dining: dict
    meal_request: dict
    _pool: dict
    excluded_visits: list[str]
    excluded_districts: list[str]
    day_conflict: bool


def scoped_activities(text):
    """실내·야외는 바로 뒤 활동의 수식어다. 거절한 활동의 장소 유형까지 선호로 만들지 않는다."""
    # 016은 '빼기'를 이전 희망의 철회로 읽는다. 이번 일정에서 제외할 활동은 별도 절로
    # 전달해 062의 핵심 검색과 312의 마지막 검산에 같은 기준을 적용한다. 원문은 보존한다.
    declined = set()
    noun = r"(실내|야외|실외)\s*(산책|걷기|쇼핑|전시|카페|등산|휴식)"
    permission = r"[은는도 ]*(?:다시\s*)?(?:괜찮|가도\s*좋)(?!지\s*않)"

    def avoid(match):
        activity = match[2]
        # 같은 활동을 실내와 야외로 나눠 말한 경우 활동 전체를 회피로 넓히지 않는다.
        other = "실내" if match[1] != "실내" else "(?:야외|실외)"
        if re.search(other + r"\s*" + activity, text):
            return match[0]
        # 뒤에서 다시 허용한 경우 철회만 하고, 허용을 새 희망으로 올리지 않는다.
        if re.search(activity + r"(?:" + permission + r"|[은는을를도 ]*(?:다시\s*)?(?:넣어|포함))",
                     text[match.end():]):
            declined.add((match[1], activity))
            return " "
        return ". " + activity + " 제외. "

    text = re.sub(noun + r"[은는을를만도 ]*(?:빼\s*(?:주세요|줘|고|자)|제외(?!\s*하지)|피해|피하(?!지))",
                  avoid, text)
    for label, activity in declined:
        text = re.sub(label + r"\s*" + activity + "(?=" + permission + ")", activity, text)
    # ‘활동 위주’는 여행 목적이지만 해당 장소 유형을 모든 방문의 필수 조건으로 격상하지 않는다.
    return re.sub(noun + r"\s*(?:위주|중심)(?:로|으로)?(?![로으]|\s*(?:말고|아니|싫|제외|하지|빼))",
                  r"\1 \2 원해요", text)


def prepare_segment(turn, dates, text, notes):
    """기분·달력·해당 날짜의 요청을 합친다. 숙소 주소를 방문 지역이나 예약으로 취급하지 않는다."""
    base = {"dates": dates, "notes": notes, "options": [], "calls": [], "mind": turn.mood.model_dump()}
    if not dates:
        return {**base, "status": "unsupported", "message": notes[-1]}
    if re.search(r"(?:숙소|호텔)\s*(?:바로\s*)?(?:근처|주변|도보\s*\d+분)", text):
        return {**base, "status": "empty", "message": "숙소 기준 거리를 확인할 경로 자료가 부족해요. 방문할 자치구로 다시 알려 주세요."}
    lodging = LODGING.search(text)
    if lodging:
        locality = next((v for v in catalog.DISTRICTS if v in lodging[1]), None)
        notes.append((f"숙소 지역은 {locality}로 말씀하셨네요. " if locality else "숙소 위치는 별도 확인이 필요해요. ") +
                     "숙소와 첫 장소 사이 이동시간은 아직 확인되지 않았어요.")
        text = text[:lodging.start()] + " " + text[lodging.end():]
    try:
        records = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
    except (ValueError, KeyError, OSError):
        return {**base, "status": "unavailable", "message": "서울 관광 자료를 읽을 수 없었어요. 잠시 후 다시 시도해 주세요."}
    names, food_notes, blocked = food_filter(text, records)
    notes.extend(food_notes)
    if blocked:
        return {**base, "status": "empty", "message": notes[-1]}
    if names and not any(tag in {"카페", "식사"} for _, _, tag in rules.mentions(text, rules.ACTIVITIES)):
        # 근거로 확인된 매장 ID는 별도 한정하고 기존 해석기에 일반 방문 활동을 전달한다.
        # 1000자의 사용자 원문 한도는 보존하고 정규화한 활동은 별도 구조값으로 전달한다.
        food_activity = "카페" if all("카페" in p.activities for p in records if p.id in names) else "식사"
    else:
        food_activity = None
    previous = MindState.model_validate(turn.mood.model_dump(include=set(MindState.model_fields)))
    if food_activity and food_activity not in previous.desired:
        previous.desired.append(food_activity)
    if any(area in text for area in catalog.DISTRICTS):
        previous.context.place = []
    if re.search(r"예산(?:은|을|이)?\s*(?:아직\s*)?(?:미정|취소|상관없)", text):
        previous.required = [v for v in previous.required if v not in previous.context.budget]
        previous.context.budget = []
    previous.context.time = [v for v in previous.context.time if v not in {"오늘","내일","당일 여행","다일 여행"}]
    # '신나는 곳'은 희망 분위기다. '신나'가 현재의 감정으로 중복 반영되지 않도록 분리한다.
    active_preference = any(ranking.positive_mention(text, m) for m in refinement.ENERGETIC.finditer(text))
    text = refinement.ENERGETIC.sub("참여할 곳", text)
    if active_preference and re.fullmatch(r"\s*(?:밖에서|밖에|외출해서)?\s*참여할 곳[ ]*(?:싶어|싶어요)?[. !]*", text):
        text = "참여할 곳"
    changed_feeling = analyze(speech.intent_text(text)).state.emotions or ranking.ENERGY.search(text)
    # 감정이 해소되어 새 레이블이 없어도 예전 감정을 재사용하지 않는다.
    corrected = bool((changed_feeling and re.search(r"지금은|이제는?|이젠|정정|기분이\s*바뀌", text))
                     or spoken.changed_now(text))
    text = spoken.mood_scope(text)
    if corrected:
        previous.emotions = []
    text = re.sub(r"보여\s*주(?:세요|실래요)|보여\s*줘", "보고 싶어", text)
    text = re.sub(r"전시[를 ]*볼\s*거예요", "전시 보고 싶어요", text)
    text = re.sub(r"찾아\s*(?:줘|주세요)", "가고 싶어", text)
    text = scoped_activities(text)
    text = re.sub(r"혼술(?=하고|을|하러|할래|하자|$)", "음주", text)
    text = re.sub(r"(?<!art )\bmuseums?\b", "art museum", text, flags=re.I)
    if len(text) > 1000:
        return {**base, "status":"clarify", "message":"해석한 조건이 1,000자를 넘었어요. 원하는 조건을 조금 줄여 주세요."}
    # 별도 활동이 없는 '외출'은 그날만 열린 탐색으로 남긴다. 공통 조건이 있다면 삭제하지 않는다.
    text = re.sub(r"^(?:에?만\s*)?(?:외출할래|나갈래|관광하고\s*싶어)(?:요)?[.! ]*$", "", text.strip())
    if weather.NEXT_WEEK.search(text) or weather.rain_rule(text):
        # 날짜·기상만 말한 경우에도 목적지를 강요하지 않는다. 알 수 없는 활동은 지우지 않는다.
        residual = weather.RAIN_CHANGE.sub(" ", weather.NEXT_WEEK.sub(" ", text))
        if re.fullmatch(r"(?:[\s,.!?]|중|에|은|는|로|으로|아무|언제|때|이나|나|여행|동안|가능하면|제발|좋겠어|좋아요|싶어|날|만|하고|가는|할|줘|요)*", residual):
            text = ""
    if (re.fullmatch(r"서울\s*(?:여행|관광)(?:\s*코스)?(?:\s*추천해\s*줘)?[.! ]*", text) or OPEN_STYLE.fullmatch(text.strip()) or dialog.action(text) in {"go", "keep", "yes", "chat","resume"}
            or re.fullmatch(r"(?:아무\s*데나|어디든)\s*(?:추천해\s*(?:줘|주세요)|괜찮[아어요]*|좋[아아요]*)[.?!]*", text.strip())):
        text = ""
    # 첫 답변의 명시 지역은 스타일 답변에서 방문 지역을 새로 말하기 전까지만 사용한다.
    district = turn.mood.district if not any(area in text for area in catalog.DISTRICTS) else None
    # 새 발화에서 다시 지목한 지역은 054가 최신 희망/회피로 해석한다. 앞서 피한 나머지 지역은 유지한다.
    avoided_districts = [area for area in turn.mood.avoided_districts if area not in text]
    # 1,000자 희망에도 첫 턴의 단서가 그대로 전달되도록 원문 앞에 단어를 붙이지 않는다.
    earlier_turn = {"energetic": turn.mood.energetic and not corrected, "avoided_districts": avoided_districts,
                    "experience": turn.mood.experience.model_dump(),
                    "active_preference": active_preference or (turn.mood.active_preference and not refinement.CHANGE.search(text)),
                    "late_night": bool(refinement.LATE.search(text))}
    if names:
        earlier_turn["food_labels"] = [k for k, pat in FOODS.items() if re.search(pat, rules.normalize(text), re.I)]
    mind = analyze(speech.intent_text(text), previous).state
    # 전시 후 카페에서 쉬려는 경우 두 희망을 다른 방문으로 확인할 수 있다.
    if {"전시","카페"} <= set(mind.desired) and re.search(r"전시.{0,20}(?:보고|다음|후).{0,32}카페|exhibit(?:ion)?.{0,28}(?:then|before|followed by).{0,20}caf[eé]",text,re.I):
        earlier_turn["linked_activities"] = ["전시","카페"]
    # ‘그대로 두고 추가’한 경우 장소 하나가 양쪽 활동을 다 할 필요는 없지만, 완성 코스는 둘 다 충족해야 한다.
    for phrase in reversed(turn.refinements):
        if (keep := refinement.PRESERVE.search(phrase)) and rules.ADD.search(phrase):
            terms = rules.mentions(phrase, rules.ACTIVITIES)
            linked = {tag for _, _, tag in terms} & set(mind.desired + mind.required)
            retained = {tag for _, end, tag in terms if end <= keep.start()} & linked
            if len(linked) >= 2:
                earlier_turn["linked_activities"] = sorted(linked)
            if retained and linked - retained and not rules.NEED.search(phrase) and not linked.intersection(mind.required):
                earlier_turn["retained_activities"] = sorted(retained)
            break
    caps = [int(m[1]) - int(m[2] == "미만") for v in mind.context.budget if (m := re.fullmatch(r"(\d+)원 (이하|미만)", v))]
    if "예산" in text and not caps:
        caps = [int(v[:-1]) for v in mind.context.budget if re.fullmatch(r"\d+원", v)]
    if "무료" in mind.required:
        caps.append(0)
    budget = min(caps) if caps else None
    if budget is not None and not 0 <= budget <= 100_000_000:
        return {**base, "status": "clarify", "message": "코스에 적용할 예산 상한을 0원 이상 1억 원 이하로 다시 알려 주세요."}
    return {**base, "status": "ready", "previous": previous, "text": text, "names": names,
            "budget": budget, "district": district, "earlier_turn": earlier_turn, "mind": mind.model_dump()}


def route_step(state):
    return "continue" if state["status"] == "ready" else "stop"


def spread_independent_wishes(turn, dates, text, whole):
    """날짜를 정하지 않은 독립 희망만 발화 순서로 나눈다. 조건절은 매일 보존한다."""
    clauses = [s.strip() for s in re.split(
        r"(?<!\d)\.|\.(?!\d)|[!?;。\n]+|(?:^|\s)그리고\s+|\band\s+(?=i\s+(?:also\s+)?want\b)",
        text, flags=re.I) if s.strip()]
    groups, shared = [], []
    unassigned_wish = False
    # 음주·춤·사교가 하나의 방문 경험일 수 있다. 완결된 다른 활동과 함께 말한 경우만 날짜를 나눈다.
    nightlife = {"클럽", "음주", "춤", "사교", "교류 프로그램", "자유 댄스", "야간 활동"}
    for clause in clauses:
        mind = analyze(speech.intent_text(clause)).state
        experience = extract_experience(clause)
        labels = set(mind.desired + experience.primary)
        if not rules.WANT.search(clause) or not labels:
            shared.append(clause)
            if ((labels or rules.WANT.search(clause))
                    and not (rules.AVOID.search(clause) or rules.NEED.search(clause) or rules.MONEY.search(clause))):
                unassigned_wish = True
            continue
        if groups and labels <= nightlife and groups[-1][1] <= nightlife:
            groups[-1][0].append(clause)
            groups[-1][1].update(labels)
        else:
            groups.append(([clause], labels))
    clarify = {**whole, "status": "clarify", "message": "함께할 활동과 나눠 할 활동을 ‘첫날은 …, 둘째 날은 …’처럼 알려 주세요."}
    if groups and unassigned_wish:
        return clarify
    if len(groups) < 2:
        return whole
    # 같은 날·양자택일·정정, 또는 일차별 경계를 결정하기 어려운 이전 희망은 임의 배분하지 않는다.
    labels = set().union(*(values for _, values in groups))
    prior = set(turn.mood.desired + turn.mood.experience.primary)
    if (len(groups) > len(dates) or not prior <= labels
            or any(a & b for (_, a), (_, b) in combinations(groups, 2))
            or re.search(r"같은\s*(?:날|밤|저녁)|하루에|한날|한꺼번에|연달아|이어서|한\s*장소에서|또는|아니면|대신|말고|(?:same|one) day|instead|either|\bor\b", text, re.I)):
        return clarify
    # 한 희망 속에 필수·회피·지역이 붙으면 적용 범위가 모호하다. 별도 문장에 적은 공통 조건은 그대로 전달한다.
    for phrases, _ in groups:
        for phrase in phrases:
            if (rules.AVOID.search(phrase) or rules.NEED.search(phrase) or rules.MONEY.search(phrase)
                    or extract_experience(phrase).required or any(d in phrase for d in catalog.DISTRICTS)
                    or analyze(phrase).state.context.transport):
                return {**whole, "status": "clarify", "message": "해당 지역이나 조건을 모든 날에 적용할지, 어느 활동에만 적용할지 알려 주세요."}
    # 공통 기분과 이전 필수·회피는 유지하고 이번에 날짜별로 나눈 활동만 이전 상태에서 뺀다.
    mood = turn.mood.model_copy(update={"desired": [], "emotions": whole["mind"]["emotions"],
        "experience": turn.mood.experience.model_copy(update={"primary": []})})
    segments = []
    for phrases, _ in groups:
        segment = prepare_segment(turn.model_copy(update={"mood": mood}), dates, "\n".join(shared + phrases), [])
        if segment["status"] != "ready":
            return segment
        segments.append(segment)
    whole["notes"].append("별도로 말한 활동을 이야기한 순서대로 하루에 한 경험씩 나눴어요. 날짜를 지정하면 그 순서에 맞춰 드릴게요.")
    return {**whole, "segments": segments + [None] * (len(dates) - len(segments)), "flexible": False}


def merge_turns(state):
    """사용자 정정 → 숙박·일자 확인 → 기존 여행 엔진. 자유 발화는 이 요청의 메모리에만 둔다."""
    # [추가 개념] 탭이 보낸 발화 순서대로 별도 상태를 만들어 원래 요청 객체를 변경하지 않는다.
    # 수정 대화에서 생략된 목적어만 복구하고, 동행인의 개인 희망을 내 점수로 합산하지 않는다.
    turn = state["turn"].model_copy(deep=True)
    notes = []
    try:
        words = []
        sequence = turn.mood.sequence
        # 날짜·개인 조건을 해석하기 전에 서비스 지역을 검사한다. 원문은 요청 안에서만 비교한다.
        tags = set(turn.mood.stay_tags)
        started_in_room = "숙박 중심" in tags
        originally_outside = turn.mood.outside
        outside = turn.mood.outside
        alcohol = False
        for original in [turn.text, *turn.refinements]:
            scoped = personal_words(spoken.subject_boundaries(original), turn.mood, turn.mood.companions, alcohol=alcohol)
            scoped = dialog.solo_refusal(scoped, tags)
            turn.mood.purpose = dialog.trip_purpose(scoped, turn.mood.purpose)
            if turn.mood.purpose.pace:
                turn.mood.active_preference = turn.mood.purpose.pace == "active"
            sequence = route.extract(scoped, sequence)
            turn.mood.meal_stay = dining.extract(scoped, turn.mood.meal_stay)
            turn.mood.visit_requests = visit_requests(scoped, turn.mood.visit_requests)
            was_outside = outside
            outside = dialog.region(scoped, outside)
            turn.mood.hotels = dialog.hotel_choices(scoped, turn.mood.hotels)
            tags = dialog.stay_tags(scoped, tags)
            tags = spoken.constraints(original,tags)
            if dialog.limited_transport(original):
                tags.add("이동수단 확인")
            if dialog.needs_seat_check(original):
                tags.add("동반 좌석 확인")
            if (any(turn.mood.hotels.values()) and not dialog.OUT.search(scoped)
                    and tags.isdisjoint({"집에서 휴식","숙박 제외"})):
                tags.add("숙박 중심")
            if (tags & {"숙박 중심", "숙박 희망"} and re.search(r"금주\s*장소|주류\s*판매|알레르기|알러지|휠체어|단차|계단", original)):
                tags.add("호텔 필수 미확인")
            if dialog.HOTEL.search(original) and re.search(r"휠체어|계단|단차|접근성", original) and not dialog.OUT.search(original):
                tags.update({"숙박 중심", "호텔 필수 미확인"})
            if was_outside and not outside:
                if "예약 유지" in tags:
                    raise refinement.Clarification("서울 밖 기존 예약은 바꾸지 않았어요. 숙소와 별도로 서울에서 할 활동을 여행 스타일에 적어 주세요.")
                tags.discard("숙소 지정")
                words = [dialog.OUTSIDE.sub("", w) for w in words]
            alcohol |= bool(ALCOHOL.search(scoped))
            words.append(refinement.ensure_short(scoped))
        turn.mood.stay_tags = sorted(tags)
        dates, _, notices = period(turn)
        initial = {"dates":dates, "notes":notices, "options":[], "calls":[], "mind":turn.mood.model_dump()}
        if outside:
            location = next((m[0] for m in dialog.OUTSIDE.finditer(" ".join(words))), "서울 이외 지역")
            wants = " · ".join(k for k in [*dialog.PLANS, "숙소 지정", "숙박 중심"] if k in tags)
            return {**initial, "status":"outside", "message":f"{location} 쪽을 원하시는군요. "
                    + (f"{wants} 요청을 확인했어요. " if wants else "")
                    + "현재 PnJ는 서울만 안내해요. 인천 등 서울 밖의 숙소와 주변 장소는 조회할 수 없어요. 서울에서 비슷한 여행을 찾아드릴까요?"}
        if tags & spoken.PENDING:
            raise refinement.Clarification(spoken.pending_message(tags))
        # 첫 턴의 식품 안전 요청은 뒤에서 메뉴를 지정해도 사라지지 않는다.
        if "식품 확인" in tags and "숙박 중심" not in tags and (
                {"카페","식사"} & set(turn.mood.desired)
                or any(re.search(r"음식|맛집|식사|식당|먹고|카페|디저트|café|cafe|dining|restaurant|meal",w,re.I)
                       or any(re.search(pattern,w,re.I) for pattern in FOODS.values()) for w in words)):
            return {**initial, "status":"empty",
                    "message":"알레르기 성분과 교차 접촉을 확인할 수 없어 음식점이나 카페를 확정하지 않았어요. 방문 전 운영처에 확인해 주세요."}
        if "이동수단 확인" in tags:
            raise refinement.Clarification("이동수단 제한이 있군요. 구간별 교통편과 환승을 확인할 수 없어 조건에 맞는 코스를 확정하지 않았어요.")
        if "동반 좌석 확인" in tags:
            raise refinement.Clarification("휠체어 이용 시 동반 좌석 배치는 확인되지 않았어요. 해당 시설에서 확인하기 전에는 조건이 맞는다고 안내하기 어려워요.")
        if originally_outside and not outside:
            turn.mood.outside = False
        if any(dialog.action(w) == "ambiguous" for w in words):
            raise refinement.Clarification("원하시는 활동인지, 피하고 싶은 활동인지 한 번만 확인해 주세요.")
        revised = scope.released_room(words,tags,dialog.OUT)
        if revised!=words:
            words = revised
            if not any(dialog.ROOM.search(w) for w in words):
                tags.discard("숙박 중심")
        # 여행 전체의 한 끼는 객실 조건도 마지막으로 말한 날짜의 추가 방문도 아니다.
        # 안전·지역·날짜 확인 뒤 메뉴와 횟수만 따로 보낸다. 첫 발화와 후속 요청이 같은 경로를 쓴다.
        if len(dates)>1:
            words, meal = scope.split_menu(words, route.MENUS)
            if meal:
                initial["meal_request"] = meal
                sequence = turn.mood.sequence
                turn.mood.meal_stay = state["turn"].mood.meal_stay
                for word in words:
                    sequence = route.extract(word, sequence)
                    turn.mood.meal_stay = dining.extract(word, turn.mood.meal_stay)
        only_room = route.ONLY_ROOM.fullmatch(words[-1])
        if only_room:
            # 이미 산책·식사 코스를 봤어도 이후 ‘호텔만’이라고 정정했다면 외부 방문을 되살리지 않는다.
            tags.update({"숙박 중심","숙박 희망","객실만"})
            tags.discard("편의점")
        elif "숙박 중심" in tags and not any(dialog.ROOM.search(w) for w in words) and any(dialog.OUT.search(w) for w in words) and not started_in_room:
            # "전시 → 숙소도 추천"은 분리된 요청이며 전시를 지우지 않는다.
            if not tags.intersection({"배달", "넷플릭스", "객실만", "객실 식사", "OTT", "포장"}):
                tags.discard("숙박 중심")
        if tags.intersection({"예약 유지","숙박 제외"}) and any(dialog.OUT.search(w) for w in words):
            # 예약한 숙소는 새 방문지가 아니다. '산책도 하고 싶어. 숙소는 예약했어'를 232의 순서 요청으로 오인하지 않는다.
            if sequence and "편의점 방문" not in sequence:
                sequence = []
        # 숙소가 부가 희망으로 분류돼도 객실 필수 조건이 있으면 관광 코스로 대체할 수 없다.
        if "숙박 희망" in tags and ("호텔 필수 미확인" in tags or any(t.startswith("필수:") for t in tags)):
            tags.add("숙박 중심")
        # 서로 다른 날의 식사와 숙박은 한 장소의 식당·객실 요구가 아니다.
        # 기간 변경과 ‘셋째 날 추가’가 같은 턴이면 옛 이틀짜리 달력에서 셋째 날을 거절하지 않는다.
        # 121.replay가 기간부터 순서대로 정정하도록 날짜를 바꾼 대화의 처리를 맡긴다.
        calendar_edit = bool(dates and any(
            period(turn.model_copy(update={"text":w,"start_date":dates[0],"end_date":dates[-1],
                                           "mood":turn.mood.model_copy(update={"requested_days":len(dates)})}))[0]!=dates
            for w in words[1:] if SPAN.search(w) or ISO.search(w) or re.search(r"날짜|\d+월",w)))
        cleaned, edits = (words,{}) if calendar_edit else daily_requests.place_changes(words,dates)
        if edits:
            words = cleaned
        daily_plan = daily_requests.requests(words, dates) if not calendar_edit and not tags.intersection({
            "호텔 필수 미확인","숙박 제외","객실만","예약 유지","숙소 지정","식품 확인"
        }) and not any(tag.startswith("필수:") for tag in tags) else None
        if daily_plan:
            words = [daily_plan["core"]]
            tags.discard("숙박 중심")
            sequence = []
            turn.text, turn.refinements = words[0], []
        linked = not daily_plan and dining.active(turn.mood.meal_stay, sequence)
        if (not daily_plan and initial.get("meal_request") and turn.mood.meal_stay.lodging
                and tags.isdisjoint({"예약 유지","숙박 제외","숙소 지정","객실만","호텔 필수 미확인"})
                and not any(tag.startswith("필수:") for tag in tags)
                and not any(dialog.OUT.search(word) or DAY_SPECIFIC.search(word) for word in words)):
            # 외출 요청이 한 끼뿐이면 238의 식사·숙소 독립 검색으로 지점별 판매 근거도 조회한다.
            turn.mood.meal_stay.meal = initial["meal_request"]["menus"][0] + " 식사"
            linked = True
        if "숙박 중심" in tags or sequence or linked:
            # 일차 기간은 기존 달력 계산을 거친다. 객실에서 할 일을 관광지 이름 검색으로 흘려보내지 않는다.
            merged = refinement.ensure_short("\n".join(w for w in words if w))
            dates, text, notices = period(turn.model_copy(update={"text":merged}))
            if not dates or dates[0] and dates[0] < datetime.now(KST).date().isoformat():
                return {**initial, "status":"unsupported", "message":notices[-1] if not dates else "이미 지난 여행일이 포함되어 있어요."}
            prior = MindState.model_validate(turn.mood.model_dump(include=set(MindState.model_fields)))
            if spoken.changed_now(merged):
                prior.emotions = []
            mind = analyze(speech.intent_text(merged), prior).state.model_dump()
            mind["visit_requests"] = turn.mood.visit_requests
            mind["stay_tags"] = sorted(tags)
            mind["companions"] = [v.model_dump() for v in turn.mood.companions]
            if only_room:
                mind["desired"] = [v for v in mind["desired"] if v not in {"산책","식사"}]
            if linked:
                # 모텔은 지역명이 아니다. 식사·주류는 함께 확인하고 TV는 숙소의 객실 근거만 본다.
                args = dining.prepare(turn, text, tags, mind, dates)
                return {**initial, "mind":mind, "notes":notices, "dates":dates, **args}
            if sequence:
                # 같은 절에도 여러 방문이 있을 수 있다. 171이 마지막 외출 하나로 요약하기 전에 나눈다.
                areas = [a for a in catalog.DISTRICTS if a in text and not ranking.tourism.excludes_term(text, a)]
                if len(areas) > 1 and "호텔 체크인" not in sequence:
                    raise refinement.Clarification("첫날 방문지를 찾을 서울 자치구 하나를 알려 주세요.")
                args = route.prepare(sequence, turn, text, tags, mind, dates)
                return {**initial, "mind":mind, "notes":notices, "dates":dates,
                        "district":areas[0] if areas else turn.mood.district, **args}
            return {**initial, "mind":mind, "notes":notices, "dates":dates,
                    **stay.stay_request(turn, text, tags, mind, dates)}
        if pause := dialog.rest_notice(words, tags, turn.mood.desired):
            return {**initial, **pause}
        if "숙박 제외" in tags:
            # 집에서 잔다는 조건을 보존한 뒤, 관광지 검색에는 낮 활동만 보낸다.
            words = [dialog.HOME_SLEEP.sub(" ", scope.DECLINE_HOTEL.sub(" ",word)) for word in words]
        if "예약 유지" in tags:
            nearby = any(re.search(r"근처|주변|도보|nearby", w, re.I) for w in words)
            if nearby and not any(a in w for w in words for a in catalog.DISTRICTS):
                return {**initial, "status":"empty", "message":"예약 숙소는 그대로예요. 숙소에서 가까운 곳인지 확인하려면 위치가 필요해요. 방문할 서울 자치구를 알려 주세요."}
            if not any(dialog.OUT.search(w) for w in words) and not turn.mood.desired:
                raise refinement.Clarification("예약한 숙소는 바꾸지 않을게요. 주변에서 하고 싶은 활동이 있으세요?")
            if nearby:
                words = [re.sub(r"근처|주변|nearby", "", w, flags=re.I) for w in words]
            words = [re.sub(r"(?:호텔|숙소)[은는을를 ]*(?:이미\s*)?예약(?:했|해|은|을)\S*|(?:I (?:already )?)?booked (?:a |the |my )?hotel", " ", w, flags=re.I) for w in words]
        if any(re.search(r"캠핑(?:장)?", w) and not re.search(r"캠핑(?:장)?[은는이가을를 ]*(?:싫|말고|빼|제외)", w) for w in words):
            if not any(re.search(r"강동그린웨이|노을캠핑장", w) for w in words):
                return {**initial, "status":"empty","message":"캠핑장 숙박 가능일과 예약을 확인할 수 없어요. 호텔로 대신하지 않을게요. 방문할 캠핑장 이름을 알려 주세요."}
        words = [re.sub(r"다음\s*날", "둘째 날", w) if re.search(r"첫\s*날", w) else w for w in words]
        cancelled = []
        if any(refinement.REMOVE.search(v) or "제외" in v for v in words):
            try:
                records = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
            except (ValueError, KeyError, OSError):
                raise refinement.Clarification("서울 장소 목록을 확인할 수 없어요. 잠시 후 다시 시도해 주세요.")
            try:
                words, cancelled = cancelled_places(words, records)
            except ValueError as error:
                raise refinement.Clarification(str(error)) from error
            if cancelled and any(DAY_SPECIFIC.search(v) for v in [turn.text, *turn.refinements]):
                raise refinement.Clarification("장소를 제외할 날짜와 남길 일정을 여행 스타일에서 확인해 주세요.")
            if len(cancelled) > 32:
                raise refinement.Clarification("제외할 장소가 많아요. 여행 스타일에서 방문할 장소를 알려 주세요.")
        turn.text = words[0]
        turn.refinements = [v for v in words[1:] if v.strip(" .,!?")]
        if turn.refinements:
            turn, notes = refinement.replay(turn, period, catalog.DISTRICTS)
        if "예약 유지" in tags:
            notes.append("기존 숙소 예약은 그대로 두고 외출 일정만 찾아요. 숙소와의 거리와 이동은 미확인이에요.")
        if turn.omit:
            cancelled.extend(p.name_ko for p in catalog.read_places(catalog.RECOMMENDATION_CATALOG) if p.id in turn.omit)
    except refinement.Clarification as error:
        return {"status":"clarify", "message":str(error), "day_conflict":isinstance(error,refinement.DayConflict),
                "notes":[], "dates":period(turn)[0],
                "options":[], "calls":[], "mind":turn.mood.model_dump()}
    roles = {"desired":"희망", "preferences":"선호", "required":"필수", "avoided":"회피"}
    for choice in turn.mood.companions:
        notes.append(f"{choice.person}의 {roles[choice.role]} 사항인 ‘{choice.label}’ 항목은 본인의 희망과 구분했어요.")
    if "금주 장소" in turn.mood.experience.required or "금주 장소" in turn.text:
        notes.append("개인이 술을 마시지 않는 것과 장소 전체의 금주 조건은 달라요. 시설 전체 금주 여부가 미확인인 곳은 제외했어요.")
    # '숙소에서는 잠만'을 숙소 주소로 읽으면 뒤에 있는 전시 희망까지 사라진다.
    if re.search(r"잠만", turn.text):
        turn.text = re.sub(r"(?:숙소|호텔)[에서는은 ]*(?:그냥\s*)?잠만\s*(?:자고|잘\s*거고|잘래요?|자)", " ", turn.text)
        notes.append("숙박은 잠만 자는 용도로 두고 외출 일정을 찾아요. 숙소와 이동은 미확인이에요.")
    # "호캉스는 싫고"의 부정이 뒤의 외부 활동에 붙지 않도록 거절한 숙박 절만 걷어 낸다.
    if dialog.NEG_STAY.search(turn.text) and (refinement.ENERGETIC.search(turn.text) or dialog.OUT.search(turn.text)):
        turn.text = re.sub(r"(?:호캉스|호텔|숙소)[는은 ]*(?:싫고|말고|대신)", "", turn.text)
    lodging, text = refinement.accommodation(turn.text)
    if tags.intersection({"숙박 제외","예약 유지","숙소 지정"}):
        # 과거 '호텔 희망'이 남아 있어도 정정·기예약 이후에는 새 후보를 배정하지 않는다.
        lodging = None
    if re.fullmatch(r"(?:하루\s*종일\s*)?(?:외부\s*)?관광(?:하고\s*싶어|할래|할\s*거예요)[요.! ]*", text.strip()):
        text = ""
        notes.append("관광을 원하셔서 여러 주제의 서울 방문지를 살펴봤어요.")
    after_night = bool(lodging and (refinement.NIGHT.search(text) or
                           {"음주","춤"} <= refinement.active(text)) and refinement.active(text) & refinement.NIGHT_ACTIVITIES)
    if lodging:
        notes.append(f"방문지 근처 {lodging}에서 묵고 싶다고 하셨어요. 숙소 영업·빈방·가격·예약과 실제 이동시간은 확인되지 않았어요.")
        if after_night and not (daily_plan and daily_plan.get("arrival_type") in {"return","late_first"}):
            notes.append("밤 일정이 자정을 넘기면 방문일 기준 숙박과 심야 출입 가능 여부, 다음 날 휴식 시간을 확인해 주세요.")
    if turn.mood.purpose.crowd == "avoid_sparse" or (refinement.QUIET_AREA.search(text)
            and not re.search(r"피하고\s*싶지\s*않|싫지\s*않",text)):
        notes.append("한산한 동네를 피하고 싶다는 조건은 남겼어요. 시간대별 동네 유동 인구는 확인되지 않았어요.")
    # 첫날의 활기와 둘째 날의 조용한 휴식은 양립한다. 각 표현 바로 뒤의 거절 범위만 검사한다.
    def quiet_preference(hit):
        tail = hit.string[hit.end():]
        if dialog.AVOID_AREA.match(tail) or re.match(r"\s*(?:동네|곳|장소)?[은를이을는 ]*(?:피하|싫)",tail):
            return hit[0]
        notes.append("사람이 적은 곳을 원하셨어요. 조용한 환경을 선호로 참고하고, 실제 방문 시간의 혼잡도는 별도 확인이 필요해요.")
        return "조용한"
    text = refinement.FEWER.sub(quiet_preference, text)
    if any(ranking.positive_mention(text, m) for m in refinement.ENERGETIC.finditer(text)):
        notes.append("신나는 분위기는 참여형 체험이 있는 곳을 선호하는 것으로 참고했어요. 실제 분위기는 다를 수 있어요.")
    try:
        text, bounds = itinerary.boundaries(text, len(period(turn)[0]))
        if any(ranking.positive_mention(w,hit) for w in [state["turn"].text,*state["turn"].refinements]
               for hit in re.finditer("대중교통|지하철|버스",w)):
            bounds["mode"] = "transit"
        if len(dates)>1 and tags.isdisjoint({"숙박 제외","숙소 지정","예약 유지","집에서 휴식","객실만"}) and not turn.mood.hotels:
            # 새로 숙소를 골라야 할 때만 241의 실제 주변 후보 검색을 허용한다.
            bounds["auto_hotel"] = not lodging and not any(re.search(r"모텔|게스트하우스|펜션|민박|캠핑|숙소.{0,12}(?:있어|잡았|정해)",w) for w in words)
        if daily_plan:
            bounds.update(request_days=daily_plan["days"], stay_choice=daily_plan["stay"])
            if daily_plan.get("arrival_type"):
                bounds["arrival_type"] = daily_plan["arrival_type"]
            after_night = bool(lodging and daily_requests.NIGHT.search(text))
        if edits:
            bounds["place_changes"] = edits
    except refinement.Clarification as error:
        return {**initial, "status":"clarify", "message":str(error)}
    # 244에서 이미 첫날과 퇴실 일차를 구분했다. 첫날의 '먼저'를 별도 일차 분산 요청으로 다시 분해하지 않는다.
    listed = turn.model_copy(update={"text":text})
    result = organize_days(listed, first_day=bool(daily_plan))
    if daily_plan and result["status"] == "ready":
        # 핵심 활동의 배정일은 고정한다. 나머지 일차는 같은 핵심 활동을 매일 검색하지 않는다.
        if (daily_plan.get("arrival_type") and "춤" in result["mind"]["desired"]
                and not re.search("수업|공연|배우|안무|관람",text)):
            # 심야까지 직접 춤추고 싶다는 요청을 낮에 끝나는 체험·공연으로 대신하지 않는다.
            intent = result["earlier_turn"]["experience"]
            intent["primary"] = list(dict.fromkeys([*intent["primary"],"자유 댄스"]))
        result.update(segments=[dict(result)] + [None]*(len(dates)-1), flexible=False)
        for i,clauses in daily_plan["clauses"].items():
            if i==1:
                continue
            # 2일차의 필수·회피·지역·예산은 그 날짜의 067 근거 검사에만 전달한다.
            try:
                clause = refinement.ensure_short(refinement.join(clauses))
            except refinement.Clarification as error:
                return {**initial, "status":"clarify", "message":f"{i}일차 · {error}"}
            scoped = prepare_segment(turn,dates,clause,[])
            if scoped["status"]!="ready" and scoped["status"]!="empty":
                return {**initial,"status":scoped["status"],"message":f"{i}일차 · {scoped['message']}"}
            spec = daily_plan["days"][i]
            spec["required"] = scoped["mind"].get("required",[])
            spec["avoid"] = sorted(set(spec.get("avoid",[])) | set(scoped["mind"].get("avoided",[])))
            spec["district"] = scoped.get("district")
            spec["budget"] = scoped.get("budget")
            if scoped["status"]=="empty":
                spec["unverified"] = scoped["message"]
    if cancelled and result["status"] == "ready":
        result["earlier_turn"]["excluded_places"] = cancelled
        for segment in result.get("segments", []):
            if segment:
                segment["earlier_turn"]["excluded_places"] = cancelled
        notes.append(f"이번 일정에서 {', '.join(cancelled)} 방문을 제외했어요.")
    mind = result["mind"]
    mind["purpose"] = turn.mood.purpose.model_dump()
    if turn.mood.visit_requests:
        mind["visit_requests"] = turn.mood.visit_requests
    mind["stay_tags"] = sorted(tags)
    mind["companions"] = [v.model_dump() for v in turn.mood.companions]
    if (result["status"] == "ready" and "음주" in mind["avoided"] and not mind["desired"]
            and not mind["required"] and not mind["preferences"]
            and any(v.label == "음주" and v.role == "desired" for v in turn.mood.companions)):
        result.update(status="clarify", message="본인은 술을 마시지 않고 동행인만 마실 수 있는 곳을 찾으세요? 함께 하고 싶은 활동이 있으면 알려 주세요.")
    result["notes"] = list(dict.fromkeys([*result["notes"], *notes]))
    return {**result, "meal_request":initial.get("meal_request",{}),
            "lodging":lodging, "after_night":after_night, "stay_notes":notes,
            "purpose":turn.mood.purpose.model_dump(), "bounds":bounds}


def organize_days(turn, *, first_day=False):
    """일차 앞의 공통 조건은 모든 날에 적용하고, 일차 뒤의 희망은 해당 날에만 보낸다."""
    dates, text, notes = period(turn)
    if dates and dates[0] and dates[0] < datetime.now(KST).date().isoformat():
        return {"dates": dates, "notes": notes, "options": [], "calls": [], "mind": turn.mood.model_dump(),
                "status": "unsupported", "message": "이미 지난 여행일이 포함되어 있어요. 오늘 이후의 날짜나 ‘아직 미정’을 선택해 주세요."}
    if first_day:
        return prepare_segment(turn,dates,text,notes)
    markers = list(DAY_SPECIFIC.finditer(text))
    if not markers or not dates:
        repeat, text = frequency(text, turn.mood.repeat_activity)
        result = prepare_segment(turn, dates, text, notes)
        intent = merge_experience(turn.mood.experience.model_dump(), extract_experience(text))
        # 한 번만 할 경험은 핵심 방문으로 두고 다른 날은 241에서 별도로 편성한다.
        # 여러 희망 또는 매일 반복한다는 표현에는 각 날의 편성을 적용한다.
        desired = set(result.get("mind", {}).get("desired", []))
        other_goals = desired - {"음주", "춤", "클럽", "사교", "음악 감상"}
        specific = core_evidence(intent)
        one_experience = (bool(specific) and not other_goals) or (not specific and len(desired) == 1)
        result["flexible"] = len(dates) > 1 and not repeat and (one_experience or
                (not desired and (turn.mood.active_preference or len(dates)>3)))
        if result["status"] == "ready" and len(dates) > 1 and not repeat:
            if result["earlier_turn"].get("linked_activities"):
                return {**result, "flexible": True}
            return spread_independent_wishes(turn, dates, text, result)
        return result
    # 전체라고 명시한 예산은 문장 어디에 있어도 모든 날과 마지막 합계 검사에 쓴다.
    # '둘째 날 예산'처럼 전체 표시가 없는 부분은 해당 날짜에 남긴다.
    totals = list(TOTAL_BUDGET.finditer(text))
    if totals:
        total_phrase = totals[-1][0]
        text = TOTAL_BUDGET.sub(" ", text)
        markers = list(DAY_SPECIFIC.finditer(text))
    common = text[:markers[0].start()].strip(" ,.")
    shared_text = ". ".join(v for v in [common, total_phrase if totals else ""] if v)
    shared = prepare_segment(turn, dates, shared_text, notes)
    if shared["status"] != "ready":
        return shared
    try:
        phrases = refinement.day_parts(text, len(dates))
    except refinement.Clarification as error:
        return {**shared, "status":"clarify", "message":str(error)}
    segments = []
    for index in range(1, len(dates)+1):
        if index not in phrases:
            # 공통 예산·분위기 조건은 241의 보조 방문에도 적용하되 매일 같은 핵심 활동으로 검색하지 않는다.
            segments.append(shared if common and (refinement.active(common) or shared.get("mind",{}).get("desired")) else None)
            continue
        # 일차를 지정한 새 활동은 이전 턴의 일반 희망을 대체한다. 회피·필수·감정·예산은 이어받는다.
        mood = turn.mood
        # 특정 날만 외출한다면 다른 날은 외부 휴식 시설을 강제로 방문하지 않는다.
        if (re.search(r"(?:날|일차)에?만\s*(?:외출|나갈|나가)", text + " " + " ".join(turn.refinements))
                and re.search(r"쉬|휴식", phrases[index]) and not dialog.OUT.search(phrases[index])):
            segments.append(None)
            continue
        if rules.mentions(phrases[index], rules.ACTIVITIES) or extract_experience(phrases[index]).primary:
            mood = mood.model_copy(update={"desired": [], "experience": ExperienceIntent(
                required=mood.experience.required, avoided=mood.experience.avoided)})
        segment = prepare_segment(turn.model_copy(update={"mood":mood}), dates,
                                  (shared_text + ". " if shared_text else "") + phrases[index], [])
        if segment["status"] != "ready":
            return {**segment, "message":f"{index}일차 · {segment['message']}"}
        segments.append(segment)
    return {**shared, "segments":segments}


async def get_days(state):
    """해당 날짜별로 068의 운영·활동·회피 검사를 수행한다. 날짜 미정이면 같은 조회 결과를 재사용한다."""
    # 004에서 요청한 경우에만 현재 조회 단계임을 알린다. 조건·검색·점수는 그대로 둔다.
    lookup_started(state)
    if state.get("dining"):
        return await dining.lookup(state)
    if state.get("sequence"):
        return await route.lookup(state)
    if state.get("stay"):
        return await stay.lookup(state)
    seen, daily, calls, limits = {}, [], list(state.get("calls", [])), []
    decisions, daily_extras, remaining = [], [], []
    notes = list(state.get("notes", []))
    candidate_limit = state.get("candidate_limit", 9)
    for index, day in enumerate(state["dates"], 1):
        segment = state["segments"][index-1] if "segments" in state else state
        # 야간 활동 뒤 묵으려면 기간 안에 숙박할 밤이 남아야 한다. 직접 고른 일차는 옮기지 않는다.
        if index in state.get("bounds",{}).get("free",[]):
            segment = None
        if state.get("flexible") and state.get("after_night") and index == len(state["dates"]):
            segment = None
            # 남은 날짜의 식사·방문은 241이 조건에 맞춰 별도로 검토한다.
        # 일회성 야간 활동은 가능한 첫날을 우선한다. 같은 장소를 뒤로 미루거나 매일 반복하지 않는다.
        if state.get("after_night") and state.get("flexible") and any(any(day) for day in daily):
            segment = None
        if segment is None:
            daily.append([None])
            daily_extras.append({})
            remaining.append({})
            continue
        cache_key = (day, segment["text"])
        if cache_key not in seen:
            req = courses.CourseRequest(text=segment["text"], previous=segment["previous"], date=day,
                                        district=segment["district"], budget_won=segment["budget"])
            earlier = segment["earlier_turn"]
            params = dict(candidate_limit=candidate_limit, daily_segment=True, public_names=segment["names"])
            result = await courses.propose(req, state["profile"], earlier_turn=earlier, **params)
            calls.extend({**call, "day_index": index} for call in result["retrieval"])
            retained = earlier.get("retained_activities")
            # 1차에서 두 희망을 모두 담을 수 없을 때만 1회 더 조회한다. 유지 요청은 고정하고
            # 015의 원래 희망·금액·필수·회피를 포함해 같은 입력으로 채점한다. MCP 장애면 재시도하지 않는다.
            if retained and result["status"] == "empty" and result.get("lookup_complete", True):
                partial = {**earlier, "linked_activities": retained}
                result = await courses.propose(req, state["profile"], earlier_turn=partial, **params)
                calls.extend({**call, "day_index": index} for call in result["retrieval"])
                if result["options"]:
                    pending = "·".join(v for v in earlier["linked_activities"] if v not in retained)
                    note = (f"{'·'.join(retained)} 일정은 유지했어요. 기존 조건을 지키면서 {pending}까지 연결할 "
                            "경로를 확인하지 못해 추가 방문은 보류했어요.")
                    notes.append(note)
                    for course in result["options"] + result.get("discovery", []):
                        course["checks"] = list(dict.fromkeys([note, *course["checks"]]))
            seen[cache_key] = result
        result = seen[cache_key]
        complete = result.get("lookup_complete", True)
        if state.get("options") and (not complete or result["status"] == "unavailable"):
            # 보조 조회가 일부만 성공해도 최초의 온전한 여행을 축소된 결과로 교체하지 않는다.
            return {"status": "ok", "calls": calls,
                    "message": state["message"] + " 추가 조회가 어려워 먼저 확인한 코스만 보여 드려요."}
        if not complete:
            warning = result.get("lookup_warning") or result["message"]
            if warning not in notes:
                notes.append(warning)
        remaining.append({kind: (count, result.get("remaining_best_fit", {}).get(kind))
                          for kind, count in result.get("remaining_by_kind", {}).items() if count and complete})
        daily_extras.append({name: result.get(name, []) for name in ("related", "discovery")})
        decisions.append({"day_index":index, "state":result.get("state", segment["mind"]),
                          "experience":result.get("experience_intent", {}), "core":result.get("core_activities", []),
                          "excluded":result.get("exclusions", {})})
        if not result["options"]:
            if state.get("flexible") and result["status"] == "empty":
                daily.append([])
                if not limits:
                    limits.append(result["message"])
                continue
            if result["status"] == "empty" and len(state["dates"])>1 and "segments" in state:
                # 날짜를 직접 지정한 활동이 불가능하면 다른 날짜의 성공분과 실패 이유를 함께 보존한다.
                daily.append([None])
                limits.append(f"{index}일차 · " + result["message"])
                state["bounds"].setdefault("gaps",{})[str(index)] = result["message"]
                continue
            label = f"{index}일차에 " if len(state["dates"]) > 1 else ""
            return {"status": result["status"], "message": label + result["message"], "calls": calls, "day_decisions":decisions}
        if len(result["options"]) < 3:
            # 실제 일정/활동 검사에서 남은 수와 탈락 근거를 안내해 자료 부족과 서버 오류를 구분한다.
            prefix = f"{index}일차에 " if len(state["dates"]) > 1 else ""
            excluded = result.get("exclusions", {})
            if excluded:
                reason = max(excluded, key=excluded.get)
                limits.append(f"{prefix}‘{reason}’ 때문에 관광 후보 {excluded[reason]}곳을 제외했어요.")
            elif result.get("schedule_reasons"):
                limits.extend(result["schedule_reasons"])
            else:
                limits.append(f"{prefix}현재 관광 자료와 일정 조건으로 연결되는 핵심 장소가 {len(result['options'])}곳이에요.")
        daily.append(result["options"])
    if daily and not any(any(day) for day in daily) and not decisions:
        return {"status":"clarify","message":"방문할 수 있는 날이 없어요. 일정을 넣을 날을 하나 알려 주세요.", "calls":calls}
    if state.get("flexible") and state.get("after_night") and not any(any(day) for day in daily):
        return {"status":"clarify", "message":"숙박할 밤이 남는 날짜에 가능한 활동을 찾지 못했어요. 방문할 날을 지정해 주세요.",
                "calls":calls, "day_decisions":decisions}
    return {"daily": daily, "daily_extras": daily_extras, "remaining": remaining,
            "limits": limits, "calls": calls, "day_decisions":decisions, "notes": notes, "bounds":state.get("bounds",{}),
            "mind": state["mind"] if "segments" in state else {**result.get("state", state["mind"]),
                      # 062는 015의 어휘만 돌려준다. 그 밖의 요청은 207 대조 전까지 유실시키지 않는다.
                      "purpose":state.get("purpose", {}), "visit_requests":state["mind"].get("visit_requests",{}),
                      "companions":state["mind"].get("companions",[]), "stay_tags":state["mind"].get("stay_tags",[])}}


def combined_course(parts, budget, day_indices=None):
    """요청한 모든 날짜의 검증된 방문을 합친다. 방문 중복과 전체 예산 상한을 조합마다 검사한다."""
    ids = [ident for part in parts for ident in part["stop_ids"]]
    if len(set(ids)) != len(ids):
        return None
    for i, (earlier, following) in enumerate(zip(parts, parts[1:])):
        if day_indices and day_indices[i+1] > day_indices[i] + 1:
            continue
        after_midnight = earlier["days"][0]["stops"][-1].get("next_day_departure_minute")
        first_start = following.get("start_time") or following["days"][0]["stops"][0].get("fixed_time")
        if after_midnight is not None and first_start and courses.scheduling.minutes(first_start) < after_midnight:
            return None
    cost = {k: sum(part["cost"][k] for part in parts) for k in ("known_won","unknown_count")}
    if budget is not None and cost["known_won"] > budget:
        return None
    first = parts[0]
    if len(parts) == 1:
        return {**first, "end_date": first["date"]}
    days = [{**p["days"][0], "day_index": i} for i, p in enumerate(parts, 1)]
    core_names = [next(s["place"]["name_ko"] for s in day["stops"] if s["role"] == "anchor") for day in days]
    notes = ["숙박·야간 이동과 다음 날 출발지는 별도예요. 날짜별 첫 방문부터 안내해 드릴게요."]
    if budget is not None and cost["unknown_count"]:
        notes.append("미확인 비용과 숙박비가 있어 여행 전체가 예산 안에 드는지는 확인이 필요해요.")
    reasons = list(dict.fromkeys(v for p in parts for v in p["reasons"]))
    checks = list(dict.fromkeys(v for p in parts for v in p["checks"]))
    info = [p["personalization"] for p in parts]
    # 원래 코스 응답 형식을 지키되 새로 기록하는 날짜별 조건·유사도는 daily에서만 읽는다.
    # 첫날의 단일 검사 결과를 전체 여행의 근거로 복제하지 않는다.
    single_day_fields = {"positive_coverage", "rules", "cosine", "experience_features"}
    summary = {key: value for key, value in info[0].items() if key not in single_day_fields}
    # 점수를 계산할 근거가 없는 날을 0점으로 나누면 정보가 적다는 이유로 순위가 내려간다.
    scored_days = [p for p in info if p["score"] is not None]
    averages = {k: sum(p["components"][k]["contribution"] for p in scored_days) / len(scored_days)
                if scored_days else 0 for k in info[0]["components"]}
    kinds = {p.get("match_kind", "direct") for p in parts}
    match_kind = next((kind for kind in ("discovery", "nearby") if kind in kinds), "direct")
    match_reason = " ".join(dict.fromkeys(p["match_reason"] for p in parts if p.get("match_reason") and p.get("match_kind") == match_kind))
    return {**first, "kind": "multi_day", "concept": " · ".join(core_names), "end_date": days[-1]["date"],
            "match_kind": match_kind, "match_reason": match_reason, "fixed": [f for part in parts for f in part["fixed"]],
            "days": days, "stop_ids": ids, "checks": checks + notes, "reasons": reasons,
            "cost": cost, "timing_status": "conditional", "personalization": {
                **summary, "score": float(mean_fit([p["score"] for p in scored_days])) if scored_days else None,
                "components": {k: {"contribution":v} for k,v in averages.items()},
                "daily": info, "profile_reason": " / ".join(dict.fromkeys(p["profile_reason"] for p in info)),
                "mood_reason": " / ".join(dict.fromkeys(p["mood_reason"] for p in info))}}


def sorted_trips(state, daily, kinds, selected=()):
    """각 일차의 후보를 다시 합쳐 예산·중복 방문·자정 경계를 검사하고 실제 코스 적합도로 정렬한다."""
    choices = ordered_choices(daily, state.get("flexible"), kinds, state["budget"], selected)
    # 4일 이상은 날짜별 곱집합 폭증을 막는다. 일부만 대조하면 그 범위를 명시한다.
    for attempt, (order, parts) in enumerate(choices):
        if len(daily) > 3 and attempt >= 6000:
            notice = "장기 일정은 상위 조합부터 제한된 범위에서 검토했어요."
            if notice not in state.get("notes", []):
                state.setdefault("notes", []).append(notice)
            break
        visits = [part for part in parts if part is not None]
        course = combined_course(visits, state["budget"], [i for i, part in enumerate(parts) if part is not None])
        if course:
            if len(visits) < len(parts):
                # 자유 일정에도 날짜를 남긴다. 장소·요금·체류시간은 이용자가 정하기 전까지 미정이다.
                days = []
                for i, part in enumerate(parts):
                    if part is None:
                        requested = i+1 in state.get("bounds",{}).get("free",[])
                        days.append({"day_index":i+1, "date":state["dates"][i], "free_day":requested,
                                     "allocation":"requested" if requested else "incomplete","stops":[]})
                    else:
                        days.append({**part["days"][0], "day_index": i+1})
                course = {**course, "kind": "multi_day", "days": days, "date": state["dates"][0],
                          "end_date": state["dates"][-1], "checks": [*course["checks"], "숙박과 날짜 사이 이동 비용은 별도예요."]}
            course["days"] = [{**day, "match_kind": part.get("match_kind", "direct"),
                               "match_reason": part.get("match_reason", "")} if part else day
                              for day, part in zip(course["days"], parts)]
            yield order, refinement.link_stay(course, state.get("lodging"), state.get("after_night"), state.get("stay_notes", []))


def extra_trips(state, section, used):
    """메인에서 고른 방문지를 먼저 빼고 추가 코스의 모든 날에 같은 비용·시간·회피 검사를 적용한다."""
    daily = []
    for main, extras in zip(state["daily"], state["daily_extras"]):
        if main == [None]:
            daily.append(main)
            continue
        # 명시한 날짜별 희망은 보존한다. 한 날짜에서 다른 경험을 고르면 나머지 날은 원래 희망을 유지할 수 있다.
        candidates = extras.get(section, [])
        # 한 날짜만 고르는 여행에서는 다른 날의 무관한 메인 후보가 '또 다른 선택'을 채우면 안 된다.
        # 여러 날을 연결할 때만 나머지 일정을 채울 메인 후보가 필요하다.
        if not state.get("flexible") and len(state["daily"]) > 1:
            candidates = candidates + main
        available = {}
        for course in candidates:
            ids = tuple(course["stop_ids"])
            if not used.intersection(ids):
                available.setdefault(ids, course)
        daily.append(list(available.values()))
    kinds = {"discovery"} if section == "discovery" else {"direct", "nearby"}
    result = []
    related = {(day, tuple(part["stop_ids"])) for day, extras in enumerate(state["daily_extras"])
               for part in extras.get("related", [])}
    for order, course in sorted_trips(state, daily, kinds):
        if section == "related" and not any((day, ids) in related for day, ids in enumerate(order[-1])):
            continue
        if not used.intersection(course["stop_ids"]):
            used.update(course["stop_ids"])
            result.append({**course, "rank": len(result) + 1})
            if len(result) == 2:
                break
    return result


def wider_limit(state, options):
    """날짜별 후순위로 직접 코스의 빈자리를 채우거나 마지막 순위를 높일 가능성이 있을 때만 전체를 검사한다."""
    remainder = state.get("remaining", [])
    if state.get("candidate_limit", 9) != 9 or not any(remainder):
        return None
    daily = []
    for candidates, unused in zip(state["daily"], remainder):
        bounds = {}
        for part in candidates:
            label = part.get("match_kind", "direct") if part else "free"
            score = part["personalization"]["score"] if part else None
            key = (label, score is None, False)
            if key not in bounds or (score is not None and score > bounds[key]):
                bounds[key] = score
        for kind, (_, best) in unused.items():
            bounds[kind, True, True] = None
            if best is not None:
                bounds[kind, False, True] = best
        daily.append([(k[0], value, k[2]) for k, value in bounds.items()])
    choices = ((p,) for day in daily for p in day) if state.get("flexible") else product(*daily)
    for parts in choices:
        if not any(unseen for _, _, unseen in parts):
            continue
        kind = "nearby" if any(k == "nearby" for k, _, _ in parts) else "direct"
        same = [c for c in options if c.get("match_kind", "direct") == kind]
        if kind == "nearby" and len(options) == 3 and not same:
            continue
        scores = [value for _, value, _ in parts if value is not None]
        lowest = same[-1]["personalization"]["score"] if same else None
        if (len(options) < 3 or (kind == "direct" and len(same) < 3) or
                (scores and (lowest is None or float(mean_fit(scores)) > lowest))):
            # 각 종류별 남은 ID의 실측 수를 더한다. 그래프는 최초 조회 뒤 최대 한 차례만 재탐색한다.
            return 9 + max(count for day in remainder for count, _ in day.values())
    return None


def select_trips(state):
    """메인 세 코스의 순위를 확정한 뒤, 선택된 모든 장소와 겹치지 않는 추가 여행을 따로 고른다."""
    chosen, sets = [], set()
    # 조회 범위를 넓힐지는 모든 여행일을 합친 뒤 결정한다. 직접 코스가 세 개면 연관 경험은 추가 영역에 둔다.
    for kind in ("direct", "nearby"):
        # 앞 카드가 확정될 때마다 090의 동점 비교 기준만 갱신한다. 최대 세 자리, 후보가 없으면 즉시 끝낸다.
        for _ in range(3 - len(chosen)):
            selected = [course for _, course in chosen]
            for order, course in sorted_trips(state, state["daily"], {kind}, selected):
                identity = frozenset(course["stop_ids"])
                if identity not in sets:
                    sets.add(identity)
                    chosen.append((order, course))
                    break
            else:
                break
        if len(chosen) == 3:
            break
    # 대안이 들어왔어도 표시 순위·퍼센트는 직접 코스와 똑같은 원점수 정렬을 따른다.
    options = [{**course, "rank": rank} for rank, (_, course) in
               enumerate(sorted(chosen, key=lambda item: item[0][:2]), 1)]
    more = wider_limit(state, options)
    if more is not None:
        return {"status": "ready", "candidate_limit": more}
    if len(options) == 3:
        message = "말씀하신 조건으로 세 가지 여행을 골랐어요."
    elif options:
        message = f"장소와 방문 조건을 함께 확인한 코스는 {len(options)}개예요. "
        message += " ".join(dict.fromkeys(state.get("limits", []))) or "여행 전체에서 중복 방문 없이 기간과 예산 조건을 지킨 조합만 남겼어요."
    else:
        message = " ".join(dict.fromkeys(state.get("limits", []))) or "요청한 기간 모두에 서로 다른 방문지를 배치하고 예산을 지킬 수 있는 코스를 찾지 못했어요."
    used = {ident for course in options for ident in course["stop_ids"]}
    extras = {}
    for name in ("related", "discovery"):
        if options and any(day.get(name) for day in state.get("daily_extras", [])):
            extras[name] = extra_trips(state, name, used)
    result = {"status": "ok" if options else "empty", "options": options, "message": message,
              "related": [], "discovery": [], **extras}
    # 하루 9개씩으로는 3일 × (메인 3 + 관련 2 + 발견 2)개의 서로 다른 방문을 채우지 못할 수 있다.
    # 점수로 인한 재조회와 합쳐 한 번만, 실제 후순위가 있으면서 동점 중복 또는 보조 후보 부족일 때만 넓힌다.
    remaining = state.get("remaining", [])
    active = sum(any(day) for day in state["daily"])
    if (state.get("candidate_limit", 9) == 9 and not state.get("flexible") and active > 1
            and len(options) == 3 and any(remaining)):
        places = [pid for course in options for pid in course["stop_ids"]]
        tied = len({c["personalization"]["score"] for c in options}) < 3
        if (tied and len(set(places)) < len(places)) or any(len(cards) < 2 for cards in extras.values()):
            available = 9 + max(count for day in remaining for count, _ in day.values())
            return {**result, "status": "ready", "candidate_limit": min(7 * active, available)}
    return result


builder = StateGraph(TravelState)
builder.add_node("merge_turns", merge_turns)
builder.add_node("get_days", get_days)
builder.add_node("select_trips", select_trips)
builder.add_edge(START, "merge_turns")
builder.add_conditional_edges("merge_turns", route_step, {"continue":"get_days", "stop":END})
builder.add_conditional_edges("get_days", route_step, {"continue":"select_trips", "stop":END})
builder.add_conditional_edges("select_trips", route_step, {"continue": "get_days", "stop": END})
GRAPH = builder.compile()


async def verify_visits(result):
    """[수업 기반] 09/01 세션 조회 → 062의 공개 장소 검증 → 실제 방문 ID 대조.

    015의 일반 활동 목록에 없는 업종은 독서·카페 등으로 바꿔 채점하지 않는다.
    기본 관광 목록의 장소명만으로 영업이나 야간 방문을 확인할 수 없으므로
    053에서 활동 근거가 있는 상세 후보만 확인하고 067이 편성한 순서를 지킨다.
    """
    wishes = result.get("mind", {}).get("visit_requests")
    if not wishes or result["status"] not in {"ok", "empty"}:
        return
    lookup = await ranking.fetch_candidates({
        "public_filter":catalog.CandidateFilter(tags=list(wishes)), "scope":"visit", "calls":[]})
    result["calls"].extend(lookup["calls"])
    if lookup["failure"]:
        result.update(status="unavailable", options=[], related=[], discovery=[],
                      message="추가 방문지 정보를 조회하지 못했어요. 잠시 후 다시 시도해 주세요.")
        return
    pending = {}
    for label, role in wishes.items():
        ids = {p.id for p in lookup["places"] if label in p.activities}
        # ‘추가’한 방문은 앞선 방문이 있어야 한다. 희망과 실제 순서가 다르면 편성 완료로 세지 않는다.
        reason = "방문 순서와 운영 조건을 함께 맞추기 어려워요." if ids else "영업시간까지 확인할 수 있는 후보를 찾지 못했어요."
        note = f"{label} 방문은 일정에 넣지 못했어요. {reason}"
        pending[label] = (ids,role,note)
    # 메인·추가·발견에 같은 기준을 적용한다. 필수 미충족을 경고만 붙여 선택하게 하지 않는다.
    missing = set()
    for key in ("options","related","discovery"):
        keep = []
        for course in result.get(key, []):
            unmet = [label for label,(ids,role,_) in pending.items()
                     if not evidence.visit_match(course, ids, role)]
            missing.update(unmet)
            if any("필수" in wishes[label] for label in unmet):
                continue
            # 유일한 요청이 만화방일 때 무관한 관광 후보로 채우지 않는다.
            requested = course["personalization"].get("positive_coverage",{}).get("requested",[])
            if unmet and not requested and not result["mind"].get("desired") and not any("추가" in role for role in wishes.values()):
                continue
            keep.append(course)
        result[key] = keep
    result["visit_checks"] = pending
    if not result["options"]:
        result.update(status="empty", related=[], discovery=[],
                      message=" ".join(note for _,_,note in pending.values()))
    elif missing:
        result["message"] = "일정에 담지 못한 요청이 있어요. 카드에서 그 이유를 확인해 주세요."


async def trip_forecasts(options):
    """순위가 정해진 뒤 방문일별 공공 격자만 조회한다. 여러 구에 걸치면 서울 대표 예보로 표시한다."""
    if (server_setting("PNJ_WEATHER_ENABLED") or "1").lower() in {"0", "false", "off"}:
        return []
    districts = {}
    for course in options:
        for day in course["days"]:
            if day["date"] and day["stops"]:
                areas = districts.setdefault(day["date"], set())
                areas.update(stop["place"].get("district") for stop in day["stops"])
    tasks = [asyncio.to_thread(forecast_for_day, day, next(iter(areas)) if len(areas) == 1 else None)
             for day, areas in sorted(districts.items())]
    return list(await asyncio.gather(*tasks))


def requested_calendar(turn):
    """입력창 초안과 실행 지시를 제외한 전송 내용만, 한국 시간의 달력 단위로 읽는다."""
    return weather.parse([turn.text, *turn.refinements], turn.start_date, turn.end_date,
                         datetime.now(KST).date(), rain=turn.mood.rain,
                         days=turn.mood.requested_days, flexible=turn.mood.next_week,
                         week_days=turn.mood.week_days, week_end=turn.mood.week_end)


async def check_calendar(result, plan):
    # 후보마다 방문 구의 집합이 다르다. 서로 다른 코스의 비 예보를 한곳에 합치지 않는다.
    return await asyncio.to_thread(weather.evaluate_routes, plan, result["options"], result.get("district"))


async def align_visits(result, plan):
    """장소를 찾고 날짜가 정해지면 휴무와 변경된 방문 구의 날씨를 다시 검사한다.

    [수업 기반] 08/02 94~110행의 상태 분기. 날짜가 미정이면 확정할 수 있는 장소 근거만 반환한다.
    """
    if result["status"] not in {"ok", "empty"} or not (plan["rain"] or plan["flexible"]):
        return None
    if not plan["flexible"] and result["dates"]:
        dates = result["dates"]
        plan.update(start=dates[0], end=dates[-1], days=len(dates),
                    windows=[[dates[0], dates[-1]]] if dates[0] else [])
    report = await check_calendar(result, plan)
    if plan["flexible"] and report["start"] and result["options"]:
        # 먼저 가능한 코스가 많은 구간을, 다음으로 남은 유효 구간을 순서대로 대조한다.
        primary = [report["start"], report["end"]]
        allowed = report["valid_windows"] or plan["windows"]
        for start, end in [primary] + [pair for pair in allowed if pair != primary]:
            dates = [(date.fromisoformat(start) + timedelta(days=i)).isoformat() for i in range(plan["days"])]
            if result.get("dining"):
                revised = dining.replan(result, result, dates)
            else:
                fixed = result["turn"].model_copy(update={"start_date":start, "end_date":end})
                revised = await GRAPH.ainvoke({"turn":fixed, "profile":result.get("profile")})
                await itinerary.complete(revised)
                result["calls"].extend(revised["calls"])
                revised["calls"] = result["calls"]
            if revised["status"] == "unavailable":
                result.update(revised)
                return None
            if not revised["options"]:
                continue
            # 날짜에 따라 식당과 숙소가 바뀔 수 있어 후보를 만든 뒤 다시 전 기간을 판정한다.
            # 083은 같은 격자·발표 회차의 응답을 재사용한다.
            current = await check_calendar(revised, plan)
            chosen = next((c for c in current["candidates"] if c["start"] == start), None)
            if chosen and chosen["status"] != "dry" and current["status"] != "no_match":
                if current["status"] in {"unknown", "error"}:
                    # 조회 실패 시 편성 날짜를 확정하지 않고 방문 후보와 미확인 근거를 유지한다.
                    for course in revised["options"]:
                        course["date"] = None
                        for day in course["days"]:
                            day["date"] = None
                    result.update(revised, dates=[None]*plan["days"])
                    report = current
                    break
                continue
            if chosen and chosen["status"] == "rain" and plan["rain"] == "required":
                report = current
                continue
            actual = await check_calendar(revised, {**plan, "start":start, "end":end, "flexible":False,
                                                      "windows":[[start, end]]})
            result.update(revised, dates=dates)
            report = {**current, "start":start, "end":end, "eligible":actual["eligible"],
                      "message":actual["message"], "status":actual["status"]}
            break
        else:
            report.update(start=None, end=None, eligible=[])
            result.update(status="empty", options=[], message="해당 날짜의 운영과 방문 지역 예보를 함께 확인한 코스가 없어요. 날짜를 조정해 볼까요?")
    if plan["rain"] in {"required", "preferred"}:
        # 날씨 검사가 끝나지 않은 추가·발견 코스에는 확정 가능 표시를 하지 않는다.
        result.update(related=[], discovery=[])
        result["options"] = [result["options"][i] for i in report["eligible"] if i < len(result["options"])]
        if report["status"] == "no_match" and plan["rain"] == "required":
            result.update(status="empty", options=[], message=report["message"])
        elif result["options"]:
            for rank, course in enumerate(result["options"], 1):
                course["rank"] = rank
                course["weather_pending"] = report["status"] in {"error", "unknown"}
                summary = "비 없는 날만" if plan["rain"] == "required" else "비 없는 날 선호"
                if plan["flexible"]:
                    summary += f' · {plan["windows"][0][0]} ~ {plan["windows"][-1][1]} 중 {plan["days"]}일'
                course["weather_notice"] = summary + " · " + report["message"]
    return report


def reason_code(result, forecast):
    if result["status"] == "unavailable":
        return "place_error"
    if result["status"] == "pending_stay" and scope.room_conditions(result["mind"].get("stay_tags",[])):
        return "room_unverified"
    if any(c.get("meal_request",{}).get("status")=="unverified" for c in result["options"]):
        return "partial"
    if forecast and forecast["rain"] == "required" and forecast["status"] == "no_match":
        return "no_dry_dates"
    if result["status"] == "empty":
        return "unrecognized" if "활동이나 지역을 확인" in result["message"] else "place_shortage"
    if forecast and forecast["status"] in {"unknown", "error"}:
        return "forecast_error" if forecast["status"] == "error" else "forecast_unavailable"
    if any(c.get("partial") for c in result["options"]):
        return "partial"
    if (any(c.get("room_tv") and c["room_tv"]["status"] == "check" for c in result["options"])
            or any(step["status"] == "pending" for c in result["options"] for d in c["days"] for step in d.get("route_steps", []))):
        return "partial"
    return result["status"]


async def recommend(turn, profile, *, tone=""):
    """그래프가 끝나면 원문은 버린다. 날짜·구조화 항목·공개 장소·검증한 이유만 반환한다."""
    initial = not turn.question and not turn.refinements
    last = turn.question or (turn.refinements[-1] if turn.refinements else turn.text)
    turn, info = dialog.prepare(turn)
    if initial and dialog.action(last) == "resume" and not turn.mood.desired and not turn.mood.meal_stay.lodging:
        info.update(action="clarify_target", keep=True, message="가볍게 둘러볼까요, 편하게 쉬어 갈까요? 목적지는 아직 정하지 않아도 돼요.")
    plan = requested_calendar(turn)
    # 응·진행 요청은 지역 전환 동의와 구별한다. 기존 카드를 그대로 두는 '유지'를 재검색으로 바꾸지 않는다.
    pending = (turn.empty_result or plan["rain"] or plan["flexible"] or turn.mood.meal_stay.lodging
               or any(dining.active(dining.extract(w)) for w in [turn.text, *turn.refinements]))
    if (not info["outside"] and not initial and (pending or not turn.omit)
            and (info["action"] in {"go", "yes", "more"} or
                 (info["action"] == "keep" and re.search(r"진행|추천", last)))):
        if info["action"] != "more" or not turn.omit:
            if pending or dialog.action(last) == "more":
                info.update(action="resume", keep=False, message="")
    def retain(message):
        return {"status":"conversation", "options":[], "related":[], "discovery":[], "retrieval":[],
                "start_date":turn.start_date, "end_date":turn.end_date,
                "keep_result":True, "dialog":{**info, "message":message}, "message":message}
    # ‘추가 요청’뿐 아니라 첫 스타일 칸에서도 명시한 검색 중지는 MCP에 전달하지 않는다.
    if spoken.stop_search(last):
        info["action"] = "chat"
        return retain(spoken.conversation(last)[1] if re.search("[가-힣]",last) else "I’ll stop here. Your plans and preferences are unchanged.")
    if (re.fullmatch(r"\s*(?:식사|메뉴|식당|음식점)(?:만|은|을)?\s*(?:다시\s*)?(?:바꿔|변경|교체).*", last)
            and (turn.mood.sequence or any(route.extract(s) for s in [turn.text, *turn.refinements[:-1]]))):
        info.update(action="clarify_target", keep=True)
        return retain("지금 동선은 그대로 뒀어요. 식사 메뉴를 무엇으로 바꿀까요?")
    if info["action"] == "initial" and dialog.action(last) in {"clarify_target","partial","explain","ambiguous","complaint"}:
        # 스타일 칸에 들어온 질문이나 지시 대상이 빠진 정정도 무작위 검색으로 바꾸지 않는다.
        _, notice = dialog.prepare(turn.model_copy(update={"text":"", "refinements":[last]}))
        info.update(notice)
    if (info["action"] == "initial" and dialog.action(last) == "feeling"
            and not turn.mood.outside and not turn.mood.stay_tags and not turn.mood.desired
            and not rules.mentions(last, rules.ACTIVITIES) and not VISIT.search(last)):
        # 첫 스타일 입력도 감정만 이야기했다면 미정인 관광지를 재질문하지 않는다.
        info.update(action="feeling", keep=True)
    if (info["action"] == "resume" and not initial and turn.omit and not turn.empty_result
            and not info["outside"] and DAY_SPECIFIC.search(turn.text)
            and not re.search(r"가능한|확인된|조회|다시",last)):
        if re.search(r"안\s*(?:하|해|했)|왜|뭐해",last):
            return retain("기다리셨군요. 말씀하신 조건으로 찾은 코스를 확인해 보세요. 바꾸고 싶은 부분만 알려 주셔도 돼요.")
        duration = f"{plan['days']-1}박 {plan['days']}일" if plan["days"]>1 else "당일"
        return retain(f"앞서 나눈 내용을 반영한 {duration} 코스를 그대로 두었어요. 비교할 코스에서 여행 스타일을 선택해 보세요.")
    if info["keep"]:
        if info["action"] == "feeling" and not info["outside"]:
            feeling = mood_turn(last, tone=tone)
            answer = retain(feeling["empathy"])
            # 감정 이야기만으로 새 장소를 찾지 않는다. 명시한 변화는 다음 요청부터 참조한다.
            # 원래의 희망·조건·동행인과 이미 표시한 카드에는 손을 대지 않는다.
            state = feeling["state"]
            own = (spoken.attributed(spoken.subject_boundaries(last)) or (last,))[0]
            current = (not re.search(r"어제|과거|옛날|싶었|아까|친구|yesterday|used to", own, re.I)
                       and re.search(r"지금|이젠|이제|현재|오늘|나는|저는|내가|제가|기분이?|i feel|now", own, re.I))
            if (spoken.changed_now(last) or (initial and state.emotions)
                    or (current and (state.emotions or re.search(r"괜찮아|한시름|안심|feel better", own, re.I)))):
                answer["mood_update"] = {"emotions":state.emotions, "talk_cues":state.talk_cues}
                changed = dialog.trip_purpose(last, turn.mood.purpose)
                if changed.model_dump(exclude={"tired"}) != turn.mood.purpose.model_dump(exclude={"tired"}):
                    answer["mood_update"]["purpose"] = changed.model_dump()
            return answer
        return retain(info["message"])
    if len(turn.refinements) > 32:
        return {**retain("추가 요청은 32개까지 담을 수 있어요. 여행 스타일 수정에서 이전 조건을 정리해 주세요."), "keep_draft":True}
    if info["action"] != "more":
        turn = turn.model_copy(update={"omit":[]})
    if plan["flexible"] and not plan["windows"]:
        return {**retain("요청한 기간을 그 요일 안에 모두 넣을 수 없어요. 7일 이내로 출발일이나 기간을 조정해 주시겠어요?"),
                "reason_code":"date_conflict", "keep_draft":True}
    if plan["flexible"]:
        # 처음에는 날짜를 고정하지 않고 장소를 찾는다. 기상 조건에 맞는 날만 재편성한다.
        mood = turn.mood.model_copy(update={"requested_days":plan["days"]})
        turn = turn.model_copy(update={"start_date":None,"end_date":None,"mood":mood})
    with tracing_context(enabled=False):
        async with course_lookup_session():
            result = await GRAPH.ainvoke({"turn":turn, "profile":profile})
            await itinerary.complete(result)
            scoped = result.get("bounds",{}).get("request_days")
            forecast = None if scoped else await align_visits(result, plan)
            await verify_visits(result)
    # 정식 후보·방문 검사를 먼저 끝낸다. 날씨의 필수 조건은 대안도 같은 날짜·구별로 다시 확인한다.
    if not (forecast and forecast.get("rain")=="required" and forecast.get("status")=="no_match"):
        alternatives.complete(result,[turn.text,*turn.refinements])
        if forecast and plan["rain"] in {"preferred","required"} and result.get("course_coverage",{}).get("supplements"):
            # 선택된 날짜로만 보충안을 검산한다. 앞서 검토한 전체 출발 가능 기간과 원안은 보존한다.
            verified = (await align_visits(result,{**plan,"flexible":False}) if result["dates"][0]
                        else await check_calendar(result,plan))
            if not result["dates"][0]:
                result["options"] = [result["options"][i] for i in verified["eligible"]]
                for rank,course in enumerate(result["options"],1):
                    course.update(rank=rank,weather_pending=True,weather_notice=verified["message"])
            forecast.update({key:verified[key] for key in ("eligible","status","message","checks")})
            if len(result["options"])<3 and result["status"]=="ok":
                result.update(status="empty",message="여행 날짜에 비 예보 조건까지 지키는 세 코스를 찾지 못했어요. 날짜를 조정해 주세요.")
    # 객실의 필수 조건이나 기존 예약 때문에 보류했다면, 이전 카드를 선택하게 두지 않는다.
    # 해당 수정 요청을 현재 탭에서 보존하고 이름·조건 정정이나 마지막 요청 취소를 기다린다.
    if (result["status"] == "clarify" and set(result.get("mind", {}).get("stay_tags", [])) - {"혼자 여행"}
            and not result.get("day_conflict")):
        result["status"] = "pending_stay"
    if result["status"] == "empty" and "음주" in result["mind"].get("avoided", []) and "클럽" in result["mind"].get("desired", []):
        result["message"] = "클럽에 가되 술은 마시지 않으려는 뜻으로 이해했어요. 음주 없이 이용할 수 있다는 근거와 다른 조건을 함께 확인한 클럽이 없어요. 주류 판매 장소 전체를 제외한 것은 아니에요."
    if info["action"] == "more" and result["status"] != "unavailable":
        if not turn.omit or not result["options"]:
            return retain("기존 조건에 맞는 다른 코스를 더 찾지 못했어요. 기존 결과를 유지했어요.")
        info["message"] = "방금 본 주요 장소를 제외하고 같은 조건으로 찾았어요."
    dates = result["dates"]
    if result["status"] == "empty" and not re.search("알려|말씀|선택|다시|주세요",result["message"]):
        result["message"] += " 조건은 그대로 두었어요. 변경을 원하시면 바꿀 부분만 알려 주세요."
    forecasts = [] if forecast else await trip_forecasts(result["options"])
    if scoped:
        daily_requests.weather_report(result, forecasts)
    if not result.get("meal_request") and not result.get("sequence") and not result.get("dining"):
        # 같은 문장의 점심 메뉴와 오후 활동을 서로 다른 대상에 연결한다.
        menus = {**route.MENUS,"생강라테":r"생강\s*라[테떼]","카페라테":r"카페\s*라[테떼]","아메리카노":"아메리카노"}
        result["meal_request"] = scope.pending_menu([turn.text,*turn.refinements],menus)
    if result.get("meal_request") and result["options"]:
        for course in [*result["options"], *result.get("related",[]), *result.get("discovery",[])]:
            menu = course.setdefault("meal_request",scope.menu_summary(result["meal_request"]))
            if menu["reason"] not in course["checks"]:
                course["checks"].append(menu["reason"])
        if all(c["meal_request"]["status"]=="unverified" for c in result["options"]):
            result["notes"].append(result["options"][0]["meal_request"]["reason"])
    evidence.attach(result)
    # 이전 조건 취소 등을 170에서 먼저 적용한 뒤에만, 사용자 발화 순서로 대화 문구를 잇는다.
    # 이 시점에는 후보 선정과 점수 계산이 끝났다. 앞선 AI 답변은 맥락으로 돌려 넣지 않는다.
    welcome = ""
    if result["status"] in {"ok","empty","rest"} and info["action"] not in {"more","undo"}:
        words = [turn.text, *turn.refinements]
        welcome = speech.continue_reply(turn.mood.talk_cues, words[-1], words[:-1], tone=tone)
    # 혼자 가고 싶다는 희망과 편성 결과는 구분한다. 동행·거절·이전 방문까지 확대하지 않는다.
    visits = result["mind"].get("visit_requests", {})
    if (not welcome and len(visits) == 1 and result["status"] == "empty" and VISIT.search(last)
            and re.search(r"혼자",last) and not re.search(r"싫|말고|안\s*가|취소|빼|싶지|친구|동생|일행",last)):
        welcome = f"혼자 {next(iter(visits))}에서 시간을 보내고 싶으시군요."
    return {"status": result["status"], "message": result["message"], "options": result["options"],
            "course_coverage":result.get("course_coverage",{}),
            "stay_question":result.get("stay_question",""),
            "room_conditions":scope.room_conditions(result["mind"].get("stay_tags",[])),
            "related": result.get("related", []), "discovery": result.get("discovery", []),
            "forecasts": forecasts, "dialog":info, "welcome":welcome,
            "weather_plan": forecast, "trip_needs":result.get("dining"),
            "reason_code":reason_code(result, forecast),
            "day_decisions": result.get("day_decisions", []),
            "state": result["mind"], "travel_notes": result["notes"], "retrieval": result["calls"],
            "start_date": dates[0] if dates else turn.start_date, "end_date": dates[-1] if dates else turn.end_date}
