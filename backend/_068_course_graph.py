"""여행 조건·회원 성향 → 062 핵심 장소 → 자체 MCP 주변 장소 → 서울 당일 코스 세 안 또는 불가 사유.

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
from . import _207_course_evidence as evidence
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
    checked_ids: list
    checked_main_ids: list
    batch: list
    discovery: list
    lookup_stopped: bool


MULTIDAY = re.compile(r"(?:[1-9]\d*|하룻|하루|한|두|세)\s*박|(?:[2-9]|\d{2,})\s*일(?:간|짜리|동안|여행)|이틀|사흘|며칠간|overnight|multi.day|(?:[2-9]|\d{2,}|two|three|four)\s*[- ]?\s*days?\b", re.I)
ONLY = re.compile(r"한\s*(?:곳|군데|장소)(?:만|에(?:서)?\s*(?:오래|계속))|(?:춤|산책|전시|관람|체험|수업|휴식|카페|공연)(?:만|만을)|just one (?:place|stop)|only (?:want to )?(?:dance|rest|walk)|single stop", re.I)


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
    base = {"calls": [], "proposals": [], "rejected": [], "checked_ids": [], "checked_main_ids": [],
            "discovery": [], "message": ""}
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
    # 저장 가능한 코스는 별도 실습 화면을 거쳐도 미확인 필수·회피 조건을 허용하지 않는다.
    settings["strict_conditions"] = True
    settings["late_night"] = state.get("earlier_turn", {}).get("late_night", False)
    settings["linked_activities"] = state.get("earlier_turn", {}).get("linked_activities", [])
    # 명시적으로 '먼저/보고/다음'을 언급한 경우에만 활동 순서를 제한한다.
    # 기준 장소와 실제 첫 방문지가 다를 수 있어 이동시간 계산 전에 순서를 확정한다.
    if len(settings["linked_activities"]) == 2:
        steps = [v for v in anchors.rules.mentions(request.text.lower(), anchors.rules.ACTIVITIES)
                 if v[2] in settings["linked_activities"]]
        if len(steps) == 2 and steps[0][2] != steps[1][2] and re.search(
                r"보고|다음|이후|먼저|들렀다|갔다가|(?:관람\s*)?후|\b(?:then|before|followed by)\b",
                request.text[steps[0][1]:steps[1][0]], re.I):
            settings["activity_order"] = [v[2] for v in steps]
    return {**base, "status": "ready", "settings": settings, "named_places": eligible_names}


async def recommend_anchors(state):
    """062의 같은 실행에서 핵심 장소와 회원의 현재 조건을 얻는다. 원문은 보관하지 않는다."""
    kwargs = {"candidate_limit": state["candidate_limit"]} if state.get("candidate_limit", 3) != 3 else {}
    if state.get("daily_segment"):
        kwargs["expanded"] = True
    if state.get("earlier_turn"):
        kwargs["earlier_turn"] = state["earlier_turn"]
    ranked = await anchors.recommendation_state(state["request"], state["profile"], named_places=state["named_places"], **kwargs)
    result = ranked["ranked"]
    settings = dict(state["settings"])
    settings["date"] = settings["date"] or ranked["filters"].day
    if "mode" not in state["request"].model_fields_set:
        modes = ranked["mind"].context.transport
        # 016에서 거절·취소 여부까지 판단한 이동수단만 쓴다. 원문 재검색은 철회한 교통편도 살려 낸다.
        if {"지하철", "버스", "대중교통"}.intersection(modes):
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
    """이미 검사한 ID를 건너뛰고 높은 점수부터 공개 운영 정보를 확인한다."""
    anchors_to_check = pending_anchors(state)
    ids = [item["place"]["id"] for item in anchors_to_check]
    areas, calls = {}, list(state["calls"])
    for index in range(0, len(ids), 3):
        batch = await neighborhood_batch(state, ids[index:index + 3])
        calls.extend(batch["calls"])
        if batch.get("status") == "unavailable":
            if not (areas or state.get("proposals")):
                return {**batch, "calls": calls}
            # 보조 후보 조회의 장애가 먼저 확인한 일정까지 무효화하지 않게 한다. 성공한 묶음까지만 편성한다.
            anchors_to_check = [c for c in anchors_to_check if c["place"]["id"] in areas]
            ids = list(areas)
            break
        areas.update(batch["areas"])
    main_ids = [c["place"]["id"] for c in anchors_to_check if c.get("match_kind") != "discovery"]
    return {"areas": areas, "calls": calls, "batch": anchors_to_check, "checked_ids": [*state.get("checked_ids", []), *ids],
            "checked_main_ids": [*state.get("checked_main_ids", []), *main_ids],
            "status": "ready", "lookup_stopped": bool(calls and calls[-1].get("failure"))}


def pending_anchors(state):
    """시간·비용으로 탈락하면 다음 순번을 이어 검사한다. ID당 1회, 해당 구의 실제 목록 끝에서 종료한다."""
    if state.get("lookup_stopped"):
        return []
    ranked = state["ranking"]["ranked"]
    used = set(state.get("checked_ids", []))
    if not state.get("daily_segment"):
        return [c for c in ranked["recommendations"] if c["place"]["id"] not in used]
    # 화면의 메인 3곳 외에 다일 중복 제거와 보조 선택에 쓸 여유 후보를 확보한다.
    remaining = [c for c in ranked["recommendations"] if c["place"]["id"] not in used]
    main = []
    for kind in ("direct", "nearby"):
        # 날짜별 직접·유사 슬롯을 따로 확보해야 높은 점수의 대안이 직접 활동을 미리 밀어내지 않는다.
        available = [c for c in remaining if c["match_kind"] == kind]
        accepted = sum(c["match_kind"] == kind for c in state["proposals"])
        count = max(0, state.get("candidate_limit", 3) - accepted)
        # 실내·야외 선호는 보조 방문에서도 확인할 수 있다. 경계에 걸린 동점 후보까지
        # 운영일을 대조해야 휴관한 보조 장소 대신 실제로 갈 수 있는 코스를 찾는다.
        preferences = getattr(state["ranking"].get("mind"), "preferences", ())
        if 0 < count < len(available) and {"실내", "야외"}.intersection(preferences):
            while count < len(available) and available[count]["score"] == available[count-1]["score"]:
                count += 1
        main.extend(available[:count])
    # 희망 활동을 비운 경우 발견 후보도 메인 점수순에 들 수 있다. 직접·근접 풀의 일정 검사를 먼저 끝낸다.
    if main:
        return main
    if not state["proposals"]:
        return []
    extra = [c for c in ranked.get("discovery", []) if c["place"]["id"] not in used]
    extra = extra[:max(0, 4 - len(state["discovery"]))]
    return [{**c, "match_kind": "discovery", "match_reason": c["discovery_basis"]} for c in extra]


def compose_courses(state):
    """핵심 장소를 우선하고 같은 회피·필수 조건을 주변 후보에도 적용한다."""
    proposals = list(state["proposals"])
    rejected = list(state["rejected"])
    discovery = list(state.get("discovery", []))
    ranking = state["ranking"]
    for anchor in state["batch"]:
        rules = anchor.get("trace", {}).get("rules", {})
        if any("unknown" in rules.get(key, {}).values() for key in ("required", "avoided")):
            rejected.append("필수·회피 조건의 근거를 확인하지 못했어요. 조건을 다시 확인해 주세요.")
            continue
        area = state["areas"][anchor["place"]["id"]]
        course, reason = scheduling.build_course(anchor, area["places"], area["facts"], state["settings"],
                                                 ranking["mind"], ranking["filters"])
        if course:
            course["match_kind"] = anchor.get("match_kind", "direct")
            course["match_reason"] = anchor.get("match_reason", "")
            if state.get("candidate_limit"):
                # 상담 카드와 점검에 필요한 실제 채점 근거만 전달하고 원문·회원 번호는 담지 않는다.
                trace = anchor["trace"]
                components = trace["components"]
                traits = trace["traits"]
                profile_reason = next(iter(anchor["profile_reasons"]), "")
                if not profile_reason:
                    profile_reason = ("이번 활동과 연결되는 검사 응답은 중립에 가까워요." if traits else
                                      "이 활동과 연결할 성향 근거가 적어서 현재 요청을 기준으로 골랐어요.")
                # 활동·기분·주제 근거 없이 성향만 0.5인 경우도 산식은 유지한다.
                # 다른 채널의 실제 일치 결과로 50%가 나올 때는 이 설명을 붙이지 않는다.
                if (components["profile"]["effective_weight"] == 1 and
                        all(axis["direction"] == "neutral" for axis in traits)):
                    profile_reason = "평소 성향의 중립 기준만 반영한 점수예요. 여행 희망과 얼마나 맞는지는 알기 어려워요."
                mood_note = components["mood"]["note"] if components["mood"]["value"] is not None else (
                    "말씀하신 기분과 이 장소를 연결할 단서가 적어서 감정 점수는 더하지 않았어요."
                    if ranking["mind"].emotions or ranking["extras"] else "여행 희망과 장소 자료를 바탕으로 골랐어요.")
                course["personalization"] = {"score": anchor["score"], "components": components, "traits": traits,
                                              "positive_coverage": trace["positive_coverage"], "rules": trace["rules"],
                                              "cosine": trace["cosine"], "experience_features": trace["experience_features"],
                                              "profile_reason": profile_reason, "mood_reason": mood_note,
                                              "priority": list(anchors.ranking.priority(anchor)),
                                              "semantic_status": ranking["semantic_status"]}
                # 개인화 점수는 보존하고, 동점일 때만 실제 방문이 선호 환경을 갖춘 코스를 앞세운다.
                for label, field in (("실내", "indoor"), ("야외", "outdoor")):
                    if label in ranking["mind"].preferences and any(
                            stop["place"].get(field) is True for stop in course["days"][0]["stops"]):
                        course["personalization"]["priority"][-1] -= 1
                # 073이 실제 요리·식음료 단서와 연결한 공개 업장 ID일 때만 요청한 항목명을 보존한다.
                labels = state.get("earlier_turn", {}).get("food_labels")
                if labels and anchor["place"]["id"] in state.get("public_names", {}):
                    course["personalization"]["food_labels"] = labels
                evidence.explain_combination(course, ranking.get("core_activities", []))
            if course["match_kind"] == "discovery":
                discovery.append(course)
            else:
                proposals.append(course)
        elif reason:
            rejected.append(reason)
    return {"proposals": proposals, "discovery": discovery, "rejected": rejected}


def discovery_options(options, ranking, additional):
    """같은 일정 검사를 이미 통과한 발견 후보도 별도 카드에서 선택할 수 있도록 돌려준다."""
    # 희망 활동이 없을 때는 061의 메인·발견 목록에 같은 시설이 들어갈 수 있다.
    # 068은 MCP 중복 조회를 막기 위해 이미 확인한 ID를 건너뛴다. 073에서 최종 TOP 3와
    # 비교하기 전에 이를 모두 지워 버리지 않도록 발견 근거가 있는 코스만 별도로 참조한다.
    by_anchor = {stop["place"]["id"]: course for course in options
                 for stop in course["days"][0]["stops"] if stop["role"] == "anchor"}
    eligible = []
    for candidate in ranking.get("discovery", []):
        course = by_anchor.get(candidate["place"]["id"])
        if course and candidate.get("discovery_basis"):
            eligible.append({**course, "match_kind": "discovery", "match_reason": candidate["discovery_basis"]})
    return eligible + additional


def check_courses(state):
    """예약 포함, 날짜별 순서·중복, 코스 개수를 마지막으로 대조한 후 저장 가능한 형태를 반환한다."""
    accepted, found, seen = [], [], set()
    fixed_id = state["settings"]["fixed_place_id"]
    for course in [*state["proposals"], *state.get("discovery", [])]:
        ids = tuple(row["place"]["id"] for day in course["days"] for row in day["stops"])
        if not ids or list(ids) != course["stop_ids"] or len(ids) != len(set(ids)):
            continue
        if (fixed_id and fixed_id not in ids) or not set(state["settings"]["requested_stop_ids"]).issubset(ids):
            continue
        if ids not in seen:
            if course.get("match_kind") == "discovery":
                found.append(course)
            else:
                accepted.append(course)
            seen.add(ids)
    message = f"현재 조건으로 구성한 코스는 {len(accepted)}개예요." if accepted else "현재 조건에 맞는 코스를 구성할 수 없어요."
    if state["rejected"]:
        message += " " + " ".join(dict.fromkeys(state["rejected"]))
    if state.get("lookup_stopped"):
        message += " 추가 장소의 운영 정보를 조회하지 못해 이미 확인한 코스만 담았어요."
    if state.get("daily_segment"):
        accepted.sort(key=lambda c: (anchors.ranking.fit_order(c["personalization"]["score"]),
                                     c["personalization"]["priority"], c["stop_ids"]))
    status = "ok" if accepted else ("unavailable" if state.get("lookup_stopped") else "empty")
    return {"proposals": accepted, "discovery": found, "status": status, "message": message}


def route_remaining(state):
    """지금까지 검사한 장소로 필요한 개수를 채웠거나 남은 ID가 없으면 끝낸다."""
    return "more" if pending_anchors(state) else "end"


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
builder.add_conditional_edges("check_courses", route_remaining, {"more": "fetch_neighbors", "end": END})
GRAPH = builder.compile()


async def propose(request, profile, *, candidate_limit=None, daily_segment=False, public_names=None, earlier_turn=None):
    """체크포인트·외부 추적 없이 실행하고 저장 단계에는 완성한 코스만 넘긴다."""
    with tracing_context(enabled=False):
        initial = {"request": request, "profile": profile, "daily_segment": daily_segment,
                   "public_names": public_names or {}, "earlier_turn": earlier_turn or {}}
        if daily_segment:
            initial["candidate_limit"] = 3 if candidate_limit is None else candidate_limit
        elif candidate_limit:
            initial["candidate_limit"] = min(candidate_limit, 9)
        # 한 회전에서 새 ID를 한 개 이상 소비한다. 확대된 카탈로그에서 날짜에 맞는 후순위까지 검사한다.
        state = await GRAPH.ainvoke(initial, config={"recursion_limit": 4000})
    options = state["proposals"] if state["status"] == "ok" else []
    related, discoveries = [], []
    if daily_segment and state.get("ranking"):
        ranked = state["ranking"]
        if ranked["filters"].activities or ranked["mind"].desired or ranked["mind"].preferences:
            related = list(options)
        if options:
            discoveries = discovery_options(options, ranked["ranked"], state.get("discovery", []))
    result = {"status": state["status"], "message": state["message"], "options": options,
              "related": related, "discovery": discoveries,
              "retrieval": state["calls"]}
    # 073이 일차를 합칠 때에는 조합이 끝난 뒤 실제 방문일 기준으로 한 번만 붙인다.
    if not daily_segment and state.get("ranking"):
        from . import _312_course_alternatives as alternatives
        from . import _170_dialog as dialog
        # 073에서 일차를 조합하는 동안에는 채우지 않는다. 별도 당일 코스 화면만 여기에서 마친다.
        mind = state["ranking"]["mind"].model_dump()
        mind["stay_tags"] = sorted(dialog.stay_tags(request.text))
        final = {**result,"mind":mind,"dates":[state["settings"]["date"]],"district":request.district,
                 "budget":state["settings"].get("budget_won")}
        if not dialog.region(request.text) and not request.kind=="event":
            alternatives.complete(final,[request.text],settings=state["settings"])
        evidence.attach(final)
        result.update({key:final[key] for key in (*result,"course_coverage") if key in final})
    if candidate_limit and state.get("ranking"):
        if state["ranking"].get("failure") and state["ranking"].get("earlier", {}).get("recommendations"):
            result["lookup_warning"] = "전체 관광 목록으로 넓힌 조회가 실패했어요. 처음 조회에서 확인한 후보만 표시해요."
        # 발견 영역에서만 검사한 장소도 다음 확대 시 메인에 들어갈 수 있다. 실제 메인 검사 ID만 뺀다.
        remaining = {"direct": [], "nearby": []}
        checked = set(state["checked_main_ids"])
        for candidate in state["ranking"]["ranked"]["recommendations"]:
            if candidate["place"]["id"] not in checked:
                remaining[candidate["match_kind"]].append(candidate["score"])
        result["remaining_by_kind"] = {kind: len(scores) for kind, scores in remaining.items()}
        result["remaining_best_fit"] = {
            kind: max((s for s in scores if s is not None), default=None) for kind, scores in remaining.items()}
        result["has_more"] = any(result["remaining_by_kind"].values()) and not state.get("lookup_stopped")
        result["lookup_complete"] = not (state.get("lookup_stopped") or state["ranking"].get("failure"))
        result["state"] = state["ranking"]["mind"].model_dump()
        result["experience_intent"] = state["ranking"].get("experience_intent", {})
        result["core_activities"] = state["ranking"].get("core_activities", [])
        result["exclusions"] = state["ranking"]["ranked"].get("excluded_counts", {})
        result["schedule_reasons"] = list(dict.fromkeys(state.get("rejected", [])))
    return result
