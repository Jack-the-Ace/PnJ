"""여행 조건·회원 성향 → 062 핵심 장소 → 자체 MCP 주변 장소 → 확인 가능한 당일 코스 최대 세 개.

[수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 경로 함수·엣지 등록과
09/01 github_mcp_client.py 38~98행의 도구 발견·스키마·호출을 054와 함께 사용한다.
"""
import re
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import Field

from . import _053_tourism_mcp as catalog
from . import _054_tourism_graph as tourism
from . import _062_recommendation_graph as anchors
from . import _067_course_schedule as scheduling
from ._015_intent import Contract


Clock = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]
PlaceId = Annotated[str, Field(min_length=1, max_length=120)]


class FixedVisit(Contract):
    place_id: PlaceId
    time: Clock


class CourseRequest(tourism.TourismRequest):
    start_time: Clock | None = None
    origin_id: PlaceId | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)
    days: int | None = Field(default=None, ge=1, le=366)
    budget_won: int | None = Field(default=None, ge=0, le=100000000)
    fixed: FixedVisit | None = None
    mode: Literal["walk", "transit", "drive"] = "walk"
    single_stop: bool = False


class CourseState(TypedDict, total=False):
    request: CourseRequest
    profile: dict | None
    settings: dict
    status: str
    message: str
    ranking: dict
    areas: dict
    calls: list
    proposals: list
    rejected: list
    named_places: dict
    candidate_limit: int
    daily_segment: bool
    public_names: dict
    earlier_turn: dict


MULTIDAY = re.compile(r"(?:[1-9]\d*|하룻|하루|한|두|세)\s*박|(?:[2-9]|\d{2,})\s*일(?:간|짜리|동안|여행)|이틀|사흘|며칠간|overnight|multi.day|(?:[2-9]|\d{2,}|two|three|four)\s*[- ]?\s*days?\b", re.I)
ONLY = re.compile(r"한\s*(?:곳|군데|장소)만|(?:춤|산책|전시|관람|체험|수업|휴식|카페|공연)(?:만|만을)|just one (?:place|stop)|only (?:want to )?(?:dance|rest|walk)|single stop", re.I)


def trip_span(text):
    """원문을 버린 뒤에도 재사용할 수 있도록 여행 기간의 종류만 남긴다."""
    duration_text = re.sub(r"\d{1,2}월\s*\d{1,2}일", "", text)
    if re.search(r"(?:말고|대신|아니라)\s*당일|당일(?:치기)?로\s*(?:바꿔|변경)", text):
        return "당일 여행"
    if MULTIDAY.search(duration_text):
        return "다일 여행"
    if re.search(r"당일(?:치기|여행)?|day trip", text, re.I):
        return "당일 여행"
    return None


def read_request(state):
    """명시된 제약을 보존한다. 다일 요청은 일정을 생성하기 전에 지원 범위를 알린다."""
    request = state["request"]
    base = {"calls": [], "proposals": [], "rejected": [], "message": ""}
    span = trip_span(request.text)
    previous_multiday = request.previous and "다일 여행" in request.previous.context.time
    if not state.get("daily_segment") and ((request.days or 1) > 1 or span == "다일 여행" or (previous_multiday and not request.days and span is None)):
        return {**base, "status": "unsupported", "message": "지금은 당일 코스만 구성할 수 있어요. 여러 날의 여행은 날짜별 계획 지원 후 이용해 주세요."}
    fixed = request.fixed
    try:
        records = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
    except (OSError, ValueError, KeyError):
        return {**base, "status": "unavailable", "message": "서울 장소 자료를 읽을 수 없어요. 관광 자료 설치 상태를 확인해 주세요."}
    if fixed or request.origin_id:
        ids = {p.id for p in records}
        if (fixed and fixed.place_id not in ids) or (request.origin_id and request.origin_id not in ids):
            return {**base, "status": "empty", "message": "출발 또는 고정 약속 장소를 현재 서울 장소 목록에서 확인해 주세요."}
    duration = request.duration_minutes
    if duration is None:
        match = re.search(r"(?<!\d)(\d{1,3})\s*(시간|분|hours?|minutes?)\s*(?:동안|이내|짜리|코스|여행|available|only)", request.text, re.I)
        if match:
            duration = int(match[1]) * (60 if match[2].lower().startswith(("시간", "hour")) else 1)
    public_terms, _ = tourism.public_terms(request.text, lambda: records)
    named = {p.id: [name for name in (p.name_ko, p.name_en) if name in public_terms
                    and not tourism.excludes_term(request.text, name)] for p in records}
    named = {ident: names for ident, names in named.items() if names}
    if state.get("public_names"):
        # 073이 확인한 음식 자료가 있는 핵심 후보만 조회한다. 사용자가 직접 지목한 곳은 아래에 별도로 남긴다.
        eligible_names = {k: v for k, v in state["public_names"].items() if not named or k in named}
        if not eligible_names:
            return {**base, "status": "empty", "message": "지정한 장소에서 원하는 음식을 확인할 수 없어요."}
    else:
        eligible_names = named
    mentioned_ids = sorted(named, key=lambda ident: min(request.text.casefold().find(n.casefold()) for n in named[ident]))
    alternatives = re.search(r"또는|아니면|혹은|중\s*(?:하나|한\s*곳)|\bor\b", request.text, re.I)
    start = request.start_time
    departure = re.search(r"(오전|오후)?\s*(\d{1,2})시(?:\s*(\d{1,2})분)?\s*(?:에\s*)?출발", request.text)
    if not start and departure:
        hour, minute = int(departure[2]), int(departure[3] or 0)
        if departure[1] and 1 <= hour <= 12:
            hour = hour % 12 + (12 if departure[1] == "오후" else 0)
        if hour < 24 and minute < 60:
            start = f"{hour:02}:{minute:02}"
    settings = {"date": request.date, "start_time": start, "origin_id": request.origin_id,
                "mode": request.mode, "budget_won": request.budget_won, "duration_minutes": duration,
                "requested_stop_ids": [] if alternatives else mentioned_ids,
                "ordered_stops": bool(re.search(r"다음|차례로|순서로|먼저|이어서|\bthen\b", request.text, re.I)),
                "single_stop": request.single_stop or bool(ONLY.search(request.text)),
                "fixed_place_id": fixed.place_id if fixed else None, "fixed_time": fixed.time if fixed else None}
    return {**base, "status": "ready", "settings": settings, "named_places": eligible_names}


async def recommend_anchors(state):
    """062의 같은 실행에서 핵심 장소와 회원의 현재 조건을 얻는다. 원문은 보관하지 않는다."""
    kwargs = {"candidate_limit": state["candidate_limit"]} if state.get("candidate_limit", 3) != 3 else {}
    if state.get("earlier_turn"):
        kwargs["earlier_turn"] = state["earlier_turn"]
    ranked = await anchors.recommendation_state(state["request"], state["profile"], named_places=state["named_places"], **kwargs)
    result = ranked["ranked"]
    settings = dict(state["settings"])
    settings["date"] = settings["date"] or ranked["filters"].day
    if "mode" not in state["request"].model_fields_set:
        modes = ranked["mind"].context.transport
        if {"지하철", "버스"}.intersection(modes) or re.search(r"대중교통|public transport", state["request"].text, re.I):
            settings["mode"] = "transit"
        elif "택시" in modes or re.search(r"자동차|자가용|\bby car\b", state["request"].text, re.I):
            settings["mode"] = "drive"
    return {"ranking": ranked, "settings": settings, "calls": ranked["calls"],
            "status": "ready" if result["recommendations"] else ("unavailable" if ranked["failure"] else "empty"),
            "message": result["message"]}


def route_ready(state):
    return "go" if state["status"] == "ready" else "end"


async def neighborhood_batch(state, ids):
    """도구 계약의 최대 세 ID를 보낸다. 연결·형식 장애만 한 번 재시도한다."""
    query = catalog.NeighborhoodFilter(anchor_ids=ids, origin_id=state["settings"]["origin_id"],
                                       fixed_place_id=state["settings"]["fixed_place_id"])
    calls = []
    for attempt in range(2):
        response = await tourism.request_mcp({"filters": query, "attempts": attempt}, "course_neighborhoods")
        failure = response["failure"]
        areas = {}
        if not failure:
            try:
                areas = response["payload"]["by_anchor"]
                if set(areas) != set(ids):
                    raise ValueError("핵심 장소 불일치")
                for ident, section in areas.items():
                    rows = [catalog.Place.model_validate(row).model_dump() for row in section["places"]]
                    keys = {row["id"] for row in rows}
                    if ident in keys or len(keys) != len(rows):
                        raise ValueError("주변 장소 ID 중복")
                    section["places"] = rows
                    if not isinstance(section["facts"]["places"], dict) or not isinstance(section["facts"]["legs"], list):
                        raise ValueError("운영·이동 자료 형식")
            except (ValueError, TypeError, KeyError, AttributeError):
                failure, areas = "invalid_result", {}
        calls.append({"tool": "course_neighborhoods", "filters": query.model_dump(exclude_none=True),
                      "count": sum(len(a["places"]) for a in areas.values()), "failure": failure})
        if not failure:
            return {"calls": calls, "areas": areas}
        if failure not in {"connection", "invalid_result"}:
            break
    return {"calls": calls, "areas": {}, "status": "unavailable", "message": "주변 장소와 운영 정보를 확인할 수 없어요. 잠시 후 다시 조회해 주세요."}


async def fetch_neighbors(state):
    """대화에서 검토할 후보는 최대 아홉 곳이다. 각 도구 호출에 같은 지역·제약을 적용한다."""
    ids = [item["place"]["id"] for item in state["ranking"]["ranked"]["recommendations"]]
    areas, calls = {}, list(state["calls"])
    for index in range(0, len(ids), 3):
        batch = await neighborhood_batch(state, ids[index:index + 3])
        calls.extend(batch["calls"])
        if batch.get("status") == "unavailable":
            return {**batch, "calls": calls}
        areas.update(batch["areas"])
    return {"areas": areas, "calls": calls}


def compose_courses(state):
    """핵심 장소를 우선하고 같은 회피·필수 조건을 주변 후보에도 적용한다."""
    proposals, rejected = [], []
    ranking = state["ranking"]
    for anchor in ranking["ranked"]["recommendations"]:
        area = state["areas"][anchor["place"]["id"]]
        course, reason = scheduling.build_course(anchor, area["places"], area["facts"], state["settings"],
                                                 ranking["mind"], ranking["filters"])
        if course:
            if state.get("candidate_limit"):
                # 상담 카드와 점검에 필요한 실제 채점 근거만 전달하고 원문·회원 번호는 담지 않는다.
                trace = anchor["trace"]
                components = trace["components"]
                traits = trace["traits"]
                profile_reason = next(iter(anchor["profile_reasons"]), "")
                if not profile_reason:
                    profile_reason = ("이번 활동과 연결되는 검사 응답은 중립에 가까워요." if traits else
                                      "이 활동에 직접 연결할 성향 근거가 적어 현재 요청을 기준으로 봤어.")
                mood_note = components["mood"]["note"] if components["mood"]["value"] is not None else (
                    "말해 준 기분을 살펴봤어. 이 장소에서 연결할 단서가 부족해 감정 점수는 더하지 않았어."
                    if ranking["mind"].emotions or ranking["extras"] else "기분을 정하지 않아도 여행 희망과 장소 자료로 골랐어.")
                course["personalization"] = {"score": anchor["score"], "components": components, "traits": traits,
                                              "profile_reason": profile_reason, "mood_reason": mood_note,
                                              "priority": list(anchors.ranking.priority(anchor)),
                                              "semantic_status": ranking["semantic_status"]}
            proposals.append(course)
        elif reason:
            rejected.append(reason)
    return {"proposals": proposals, "rejected": rejected}


def check_courses(state):
    """예약 포함, 날짜별 순서·중복, 코스 개수를 마지막으로 대조한 후 저장 가능한 형태를 반환한다."""
    accepted, seen = [], set()
    fixed_id = state["settings"]["fixed_place_id"]
    for course in state["proposals"]:
        ids = tuple(row["place"]["id"] for day in course["days"] for row in day["stops"])
        if not ids or list(ids) != course["stop_ids"] or len(ids) != len(set(ids)):
            continue
        if (fixed_id and fixed_id not in ids) or not set(state["settings"]["requested_stop_ids"]).issubset(ids):
            continue
        if ids not in seen:
            accepted.append(course)
            seen.add(ids)
    message = f"현재 조건으로 구성한 코스는 {len(accepted)}개예요." if accepted else "현재 조건에 맞는 코스를 구성할 수 없어요."
    if state["rejected"]:
        message += " " + " ".join(dict.fromkeys(state["rejected"]))
    return {"proposals": accepted, "status": "ok" if accepted else "empty", "message": message}


builder = StateGraph(CourseState)
builder.add_node("read_request", read_request)
builder.add_node("recommend_anchors", recommend_anchors)
builder.add_node("fetch_neighbors", fetch_neighbors)
builder.add_node("compose_courses", compose_courses)
builder.add_node("check_courses", check_courses)
builder.add_edge(START, "read_request")
builder.add_conditional_edges("read_request", route_ready, {"go": "recommend_anchors", "end": END})
builder.add_conditional_edges("recommend_anchors", route_ready, {"go": "fetch_neighbors", "end": END})
builder.add_conditional_edges("fetch_neighbors", route_ready, {"go": "compose_courses", "end": END})
builder.add_edge("compose_courses", "check_courses")
builder.add_edge("check_courses", END)
GRAPH = builder.compile()


async def propose(request, profile, *, candidate_limit=None, daily_segment=False, public_names=None, earlier_turn=None):
    """체크포인트·외부 추적 없이 실행하고 저장 단계에는 완성한 코스만 넘긴다."""
    with tracing_context(enabled=False):
        initial = {"request": request, "profile": profile, "daily_segment": daily_segment,
                   "public_names": public_names or {}, "earlier_turn": earlier_turn or {}}
        if candidate_limit:
            initial["candidate_limit"] = min(candidate_limit, 9)
        state = await GRAPH.ainvoke(initial)
    result = {"status": state["status"], "message": state["message"], "options": state["proposals"], "retrieval": state["calls"]}
    if candidate_limit and state.get("ranking"):
        result["state"] = state["ranking"]["mind"].model_dump()
        result["exclusions"] = state["ranking"]["ranked"].get("excluded_counts", {})
        result["schedule_reasons"] = list(dict.fromkeys(state.get("rejected", [])))
    return result
