"""미호의 대화에서 받은 현재 상태·기간·활동 → 날짜별 개인화 코스와 설명.

[수업 기반] 08/01 langgraph_basic.py 29~66행과 08/02 langgraph_conditional_edge.py
95~127행의 TypedDict, 일반 노드, 조건부 엣지. 관광 조회는 054·062·068에 맡긴다.
사용자가 답변을 작성하는 동안 서버 그래프나 DB 연결을 열어 두지 않는다.
"""
import itertools
import re
from datetime import date, datetime, timedelta, timezone
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import Field, field_validator, model_validator

from . import _016_baseline as rules
from . import _053_tourism_mcp as catalog
from . import _062_recommendation_graph as ranking
from . import _068_course_graph as courses
from ._015_intent import Contract, MindState, analyze


class ChatMood(MindState):
    # 062에서 이미 해석하는 활기와 공개 자치구만 턴 사이에 전달한다. 숙소명·주소 원문은 담지 않는다.
    energetic: bool = False
    district: str | None = None
    avoided_districts: list[str] = Field(default_factory=list, max_length=25)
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
    start_date: str | None = None
    end_date: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date is None and self.end_date is None:
            return self
        if not self.start_date or not self.end_date:
            raise ValueError("시작일과 종료일을 함께 고르거나 ‘아직 미정’을 선택해 줘.")
        for value in (self.start_date, self.end_date):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError("날짜를 연-월-일 형식으로 확인해 줘.")
            date.fromisoformat(value)
        if self.end_date < self.start_date:
            raise ValueError("종료일은 시작일과 같거나 늦어야 해.")
        return self


EMPATHY = {"피로": "많이 지쳤구나. 오늘은 네 속도에 맞춰 보자.", "기쁨": "기분 좋은 하루구나! 그 기분을 여행에도 담아 보자.",
           "슬픔": "마음이 가라앉았구나. 서두르지 않아도 괜찮아.", "불안": "마음이 바쁜 날이구나. 하나씩 같이 골라 보자.",
           "짜증": "마음처럼 풀리지 않았나 봐. 편하게 골라 보자.", "외로움": "외로운 마음을 이야기해 줘서 고마워.",
           "평온": "편안한 기분이구나. 그 여유를 함께 이어 가보자.", "스트레스": "신경 쓸 일이 많았구나. 잠깐 숨을 돌려 보자.",
           "지루함": "조금 색다른 하루가 그리웠구나.", "설렘": "기대되는 마음이 느껴져. 같이 골라 보자!"}


def mood_turn(text):
    """검증한 규칙 해석의 감정에 짧게 응답한다. 공감 문장에 활동 선택이나 감정 강도를 넣지 않는다."""
    state = analyze(text).state
    mentioned = [area for area in catalog.DISTRICTS if area in text]
    avoided = [area for area in mentioned if ranking.tourism.excludes_term(text, area)]
    districts = [area for area in mentioned if area not in avoided]
    energy = any(ranking.positive_mention(text, m) for m in ranking.ENERGY.finditer(text))
    if len(state.emotions) > 1:
        empathy = "여러 마음이 함께 드는 날이구나. 들려줘서 고마워."
    elif state.emotions:
        empathy = EMPATHY[state.emotions[0]]
    elif energy:
        empathy = "오늘은 활기가 느껴지는구나! 그 에너지를 담아 보자."
    else:
        empathy = "들려줘서 고마워. 네가 원하는 여행을 같이 찾아보자." if text.strip() else "괜찮아. 기분은 비워 두고 같이 골라 보자."
    spans = list(SPAN.finditer(text))
    duration = mentioned_days(spans[-1]) if spans else None
    return {"state": ChatMood(**state.model_dump(), energetic=energy, district=districts[0] if len(districts) == 1 else None,
                              avoided_districts=avoided,
                              requested_days=duration if duration and 1 <= duration <= 366 else None),
            "empathy": empathy, "method": "rules-v1"}


MAX_DAYS = 3
KST = timezone(timedelta(hours=9))
ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
SPAN = re.compile(r"(?:(\d{1,2})\s*박\s*(?:(\d{1,2})\s*일)?|(\d{1,2})\s*일\s*(?:간|동안|여행|코스)|이틀|사흘|당일(?:치기)?|\b(?:overnight|two[- ]days?|three[- ]days?|day trip)\b)", re.I)
DAY_SPECIFIC = re.compile(r"첫\s*날|둘째\s*날|셋째\s*날|마지막\s*날|[1-9]\s*일\s*차|\bday\s*[1-9]\b", re.I)
OPEN_STYLE = re.compile(r"(?:아직|그냥|여행|스타일[은을]?|잘|모르겠[어어요]*|정하지\s*않았[어어요]*|미정[이야요]*|상관없[어어요]*|아무거나|추천해\s*줘|없[어어요]*|딱히|특별히|원하는\s*(?:건|것은)|\s|[.!?])+", re.I)
LODGING = re.compile(r"(?:숙소|호텔)(?:는|은|가|이|로는)?\s*([^,.!?;\n]{1,40}?)(?:에\s*(?:있고|있어(?:요)?|있는데|잡았고)|(?:이야|이고|이에요|예요|야)(?=[\s,.!?;]|$)|(?=[,.!?;\n]|$))")
FOODS = {"한정식": r"한정식|한식\s*코스", "한식": r"한식", "디저트": r"디저트|dessert", "브런치": r"브런치|brunch",
         "커피": r"커피|coffee", "비빔밥": r"비빔밥", "냉면": r"냉면", "초밥": r"초밥|스시|sushi",
         "떡볶이": r"떡볶이", "비건": r"비건|vegan", "채식": r"채식|vegetarian"}


def mentioned_days(hit):
    if hit[1]:
        return int(hit[2]) if hit[2] else int(hit[1]) + 1
    if hit[3]:
        return int(hit[3])
    if re.search(r"사흘|three", hit[0], re.I):
        return 3
    return 2 if re.search(r"이틀|two|overnight", hit[0], re.I) else 1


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
            return [], text, ["여행 연도를 확인하려면 시작일과 종료일을 달력에서 골라 줘."]
        text = korean_day.sub(lambda m: f"{int(m[1] or supplied_year):04}-{int(m[2]):02}-{int(m[3]):02}", text)
        # '12월 12일부터 14일까지'처럼 두 번째 달을 생략하면 첫 날짜의 달을 이어받는다.
        text = re.sub(r"(\d{4}-\d{2}-)\d{2}부터\s*(\d{1,2})일", lambda m: m[0].split("부터")[0] + "부터 " + m[1] + m[2].zfill(2), text)
        iso = list(ISO.finditer(text))
    if iso:
        try:
            parsed = [date.fromisoformat(m[0]) for m in iso]
        except ValueError:
            return [], text, ["문장에 적은 날짜를 실제 달력 날짜로 고쳐 줘."]
        if len(iso) >= 2 and re.search(r"부터|까지|[~～]|through|\bto\b", text[iso[-2].end():iso[-1].start()], re.I):
            start, end = parsed[-2:]
        elif end and start:
            duration = end - start
            start = parsed[-1]
            if (date.max - start) < duration:
                return [], text, ["여행 기간이 달력 범위를 넘어가. 날짜를 다시 골라 줘."]
            end = start + duration
        else:
            start = end = parsed[-1]
        notes.append("마지막 여행 요청에 적은 날짜를 반영했어.")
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
                return [], text, ["여행 기간이 달력 범위를 넘어가. 날짜를 다시 골라 줘."]
            end = new_start + (end - start) if start and end else new_start
            start = new_start
    match = list(SPAN.finditer(text))
    length = (end - start).days + 1 if start and end else turn.mood.requested_days or 1
    if match:
        hit = match[-1]
        length = mentioned_days(hit)
        if hit[1] and length != int(hit[1]) + 1:
            return [], text, ["말해 준 숙박 수와 여행 일수가 달라. 기간을 다시 확인해 줘."]
        text = SPAN.sub(" ", text)
    elif courses.trip_span(text) == "다일 여행" and not (start and end and length > 1):
        return [], text, ["여러 날 여행이라면 시작일과 종료일 또는 정확한 일수를 알려줘."]
    if length < 1:
        return [], text, ["종료일이 시작일보다 빨라. 기간을 다시 확인해 줘."]
    if length > MAX_DAYS:
        return [], text, [f"요청한 {length}일을 확인했어. 현재는 한 번에 최대 {MAX_DAYS}일의 코스를 구성할 수 있어."]
    if start and (date.max - start).days < length - 1:
        return [], text, ["일정을 구성할 수 있는 날짜 범위를 벗어났어. 달력을 확인해 줘."]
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
        return {}, ["음식 성분·교차 접촉이나 식단 제외 조건을 현재 자료로 검증할 수 없어. 음식 조건을 직접 확인한 뒤 선택해 줘."], True
    if not positive:
        return {}, [], False
    names = {}
    for p in records:
        if set(p.activities).intersection({"식사", "카페"}) and all(
                re.search(FOODS[v], " ".join([p.name_ko, p.description or "", p.activity_basis or ""]), re.I) for v in positive):
            names[p.id] = [p.name_ko]
    label = "·".join(dict.fromkeys(positive))
    note = f"공개 음식점·카페 자료에서 {label} 근거를 확인했어. 당일 메뉴는 운영처 확인이 필요해." if names else f"현재 음식점·카페 자료에서 {label} 근거를 찾지 못했어."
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
    limits: list[str]
    calls: list
    notes: list
    status: str
    message: str
    options: list
    mind: dict


def merge_turns(state):
    """기분·달력·마지막 요청을 합친다. 숙소 주소를 방문 지역이나 예약으로 취급하지 않는다."""
    turn = state["turn"]
    dates, text, notes = period(turn)
    base = {"dates": dates, "notes": notes, "options": [], "calls": [], "mind": turn.mood.model_dump()}
    if not dates:
        return {**base, "status": "unsupported", "message": notes[-1]}
    if DAY_SPECIFIC.search(text):
        # 현재 날짜별 운영 검사는 가능하지만 날짜마다 다른 희망을 지정하는 계약은 없다.
        # 첫날과 둘째 날의 조건을 합쳐 두 날짜 모두에 적용하는 오류를 막는다.
        return {**base, "status": "clarify", "message": "현재는 여행 전체에 공통인 희망으로 날짜별 코스를 구성해. 날짜마다 다른 활동을 원하면 하루씩 나눠 조회해 줘."}
    lodging = LODGING.search(text)
    if lodging:
        locality = next((v for v in catalog.DISTRICTS if v in lodging[1]), None)
        notes.append((f"숙소 지역은 {locality}로 들었어. " if locality else "숙소 위치는 별도 확인이 필요해. ") +
                     "숙소와 첫 장소 사이 이동시간은 미확인이야.")
        if re.search(r"숙소\s*(?:바로\s*)?(?:근처|주변|도보\s*\d+분)", turn.text):
            return {**base, "status": "empty", "message": "숙소 기준 거리를 확인할 경로 자료가 부족해. 방문할 자치구로 다시 알려줘."}
        text = text[:lodging.start()] + " " + text[lodging.end():]
    try:
        records = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
    except (ValueError, KeyError, OSError):
        return {**base, "status": "unavailable", "message": "서울 관광 자료를 읽을 수 없었어. 잠시 후 다시 시도해 줘."}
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
    changed_feeling = analyze(text).state.emotions or ranking.ENERGY.search(text)
    corrected = bool(changed_feeling and re.search(r"지금은|이제는?|이젠|정정|기분이\s*바뀌", text))
    if corrected:
        previous.emotions = []
    if OPEN_STYLE.fullmatch(text.strip()):
        text = ""
    # 첫 답변의 명시 지역은 스타일 답변에서 방문 지역을 새로 말하기 전까지만 사용한다.
    district = turn.mood.district if not any(area in text for area in catalog.DISTRICTS) else None
    # 새 발화에서 다시 지목한 지역은 054가 최신 희망/회피로 해석한다. 앞서 피한 나머지 지역은 유지한다.
    avoided_districts = [area for area in turn.mood.avoided_districts if area not in text]
    # 1,000자 희망에도 첫 턴의 단서가 그대로 전달되도록 원문 앞에 단어를 붙이지 않는다.
    earlier_turn = {"energetic": turn.mood.energetic and not corrected, "avoided_districts": avoided_districts}
    mind = analyze(text, previous).state
    caps = [int(m[1]) - int(m[2] == "미만") for v in mind.context.budget if (m := re.fullmatch(r"(\d+)원 (이하|미만)", v))]
    if "예산" in text and not caps:
        caps = [int(v[:-1]) for v in mind.context.budget if re.fullmatch(r"\d+원", v)]
    if "무료" in mind.required:
        caps.append(0)
    budget = min(caps) if caps else None
    if budget is not None and not 0 <= budget <= 100_000_000:
        return {**base, "status": "clarify", "message": "코스에 적용할 예산 상한을 0원 이상 1억 원 이하로 다시 알려줘."}
    return {**base, "status": "ready", "previous": previous, "text": text, "names": names,
            "budget": budget, "district": district, "earlier_turn": earlier_turn, "mind": mind.model_dump()}


def route_step(state):
    return "continue" if state["status"] == "ready" else "stop"


async def get_days(state):
    """해당 날짜별로 068의 운영·활동·회피 검사를 수행한다. 날짜 미정이면 같은 조회 결과를 재사용한다."""
    seen, daily, calls, limits = {}, [], [], []
    for index, day in enumerate(state["dates"], 1):
        if day not in seen:
            req = courses.CourseRequest(text=state["text"], previous=state["previous"], date=day,
                                        district=state["district"], budget_won=state["budget"])
            seen[day] = await courses.propose(req, state["profile"], candidate_limit=9,
                                              daily_segment=True, public_names=state["names"],
                                              earlier_turn=state["earlier_turn"])
            calls.extend({**call, "day_index": index} for call in seen[day]["retrieval"])
        result = seen[day]
        if not result["options"]:
            label = f"{index}일차에 " if len(state["dates"]) > 1 else ""
            return {"status": result["status"], "message": label + result["message"], "calls": calls}
        if len(result["options"]) < 3:
            # 실제 일정/활동 검사에서 남은 수와 탈락 근거를 안내해 자료 부족과 서버 오류를 구분한다.
            prefix = f"{index}일차에 " if len(state["dates"]) > 1 else ""
            excluded = result.get("exclusions", {})
            if excluded:
                reason = max(excluded, key=excluded.get)
                limits.append(f"{prefix}‘{reason}’ 때문에 관광 후보 {excluded[reason]}곳을 제외했어.")
            elif result.get("schedule_reasons"):
                limits.extend(result["schedule_reasons"])
            else:
                limits.append(f"{prefix}현재 관광 자료와 일정 조건으로 연결되는 핵심 장소가 {len(result['options'])}곳이야.")
        daily.append(result["options"])
    return {"daily": daily, "limits": limits, "calls": calls, "mind": result.get("state", state["mind"])}


def combined_course(parts, budget):
    """요청한 모든 날짜의 검증된 방문을 합친다. 방문 중복과 전체 예산 상한을 조합마다 검사한다."""
    ids = [ident for part in parts for ident in part["stop_ids"]]
    if len(set(ids)) != len(ids):
        return None
    cost = {k: sum(part["cost"][k] for part in parts) for k in ("known_won","unknown_count")}
    if budget is not None and cost["known_won"] > budget:
        return None
    first = parts[0]
    if len(parts) == 1:
        return {**first, "end_date": first["date"]}
    days = [{**p["days"][0], "day_index": i} for i, p in enumerate(parts, 1)]
    core_names = [next(s["place"]["name_ko"] for s in day["stops"] if s["role"] == "anchor") for day in days]
    notes = ["숙박·야간 이동과 다음 날 출발지는 별도야. 날짜별 첫 방문부터 안내할게."]
    if budget is not None and cost["unknown_count"]:
        notes.append("미확인 비용과 숙박비가 있어 여행 전체가 예산 안에 드는지는 확인이 필요해.")
    reasons = list(dict.fromkeys(v for p in parts for v in p["reasons"]))
    checks = list(dict.fromkeys(v for p in parts for v in p["checks"]))
    info = [p["personalization"] for p in parts]
    averages = {k: sum(p["components"][k]["contribution"] for p in info)/len(info) for k in info[0]["components"]}
    return {**first, "kind": "multi_day", "concept": " · ".join(core_names), "end_date": days[-1]["date"],
            "days": days, "stop_ids": ids, "checks": checks + notes, "reasons": reasons,
            "cost": cost, "timing_status": "conditional", "personalization": {
                **info[0], "score": sum(averages.values()) if any(p["score"] is not None for p in info) else None,
                "components": {k: {"contribution":v} for k,v in averages.items()},
                "daily": info, "profile_reason": " / ".join(dict.fromkeys(p["profile_reason"] for p in info)),
                "mood_reason": " / ".join(dict.fromkeys(p["mood_reason"] for p in info))}}


def select_trips(state):
    """최대 9³개의 조합을 확인한다. 동점일 때는 기존 추천 순서를 보존하며 서로 다른 여행을 제시한다."""
    pool = []
    for parts in itertools.product(*state["daily"]):
        course = combined_course(parts, state["budget"])
        if course:
            # 필수·회피 근거 수준, 희망 활동 일치 개수, 실제 점수 순. 만족 확률은 산출하지 않는다.
            priority = tuple(sum(p["personalization"]["priority"][i] for p in parts) for i in range(3))
            pool.append((priority, -(course["personalization"]["score"] or 0), course))
    pool.sort(key=lambda item: item[:2])
    options, sets = [], set()
    for _, _, course in pool:
        identity = frozenset(course["stop_ids"])
        if identity not in sets:
            sets.add(identity)
            options.append({**course, "rank": len(options) + 1})
            if len(options) == 3:
                break
    if len(options) == 3:
        message = "네가 말해 준 조건으로 세 가지 여행을 골랐어."
    elif options:
        message = f"장소와 방문 조건을 함께 확인한 코스는 {len(options)}개야. "
        message += " ".join(dict.fromkeys(state.get("limits", []))) or "여행 전체에서 중복 방문 없이 기간과 예산 조건을 지킨 조합만 남겼어."
    else:
        message = "요청한 기간 모두에 서로 다른 방문지를 배치하고 예산을 지킬 수 있는 코스를 찾지 못했어."
    return {"status": "ok" if options else "empty", "options": options, "message": message}


builder = StateGraph(TravelState)
builder.add_node("merge_turns", merge_turns)
builder.add_node("get_days", get_days)
builder.add_node("select_trips", select_trips)
builder.add_edge(START, "merge_turns")
builder.add_conditional_edges("merge_turns", route_step, {"continue":"get_days", "stop":END})
builder.add_conditional_edges("get_days", route_step, {"continue":"select_trips", "stop":END})
builder.add_edge("select_trips", END)
GRAPH = builder.compile()


async def recommend(turn, profile):
    """그래프가 끝나면 원문은 버린다. 날짜·구조화 항목·공개 장소·검증한 이유만 반환한다."""
    with tracing_context(enabled=False):
        result = await GRAPH.ainvoke({"turn":turn, "profile":profile})
    dates = result["dates"]
    return {"status": result["status"], "message": result["message"], "options": result["options"],
            "state": result["mind"], "travel_notes": result["notes"], "retrieval": result["calls"],
            "start_date": dates[0] if dates else turn.start_date, "end_date": dates[-1] if dates else turn.end_date}
