"""로그인 API가 전달한 한 요청을 기존 015로 해석하고 실제 stdio MCP 자료 조회 결과를 설명한다.

08/01 langgraph_basic.py 30~65행, 02 langgraph_conditional_edge.py 95~127행,
03 langgraph_loop.py 112~173행의 상태·조건 분기·종료 조건, 09/01 github_mcp_client.py
38~98행의 도구 목록·입력 스키마·호출 결과 확인을 적용했다. 원문은 요청 밖에 저장하지 않는다.
"""

import os
import re
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from contextvars import ContextVar
from datetime import date as Date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, TypedDict

from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from jsonschema import Draft202012Validator
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import Field, field_validator

from . import _053_tourism_mcp as catalog
from ._015_intent import MindRequest, MindState, analyze
from ._016_baseline import ACTIVITIES, CLAUSE_BREAK, CONDITIONS, mentions


class TourismRequest(MindRequest):
    kind: Literal["auto", "place", "event"] = "auto"
    district: str | None = None
    date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("district")
    @classmethod
    def known_district(cls, value):
        if value is not None and value not in catalog.DISTRICTS:
            raise ValueError("서울 자치구를 선택해 주세요.")
        return value

    @field_validator("date")
    @classmethod
    def calendar_day(cls, value):
        if value is not None:
            try:
                Date.fromisoformat(value)
            except ValueError:
                raise ValueError("실제 달력 날짜를 입력해 주세요.") from None
        return value


class TourState(TypedDict, total=False):
    request: TourismRequest
    mind: MindState
    kind: str
    filters: catalog.SearchFilter
    attempts: int
    tool: str
    payload: dict
    failure: str | None
    places: list[dict]
    result: dict


EVENT_WORDS = re.compile(r"공연|축제|행사|페스티벌|콘서트|\b(?:festival|event|concert)s?\b", re.I)
EXCLUDE_SUFFIX = re.compile(r"^(?:은|는|이|가|을|를)?\s*(?:말고|빼고|제외|싫|피하|사절|원하지)")
OPTIONAL_FREE = re.compile(r"(?:꼭\s*)?무료(?:가|는|일|여야|면|를)?\s*(?:필수[는가]?\s*아[니냐닌닐님닙][가-힣]*|"
                           r"아니어도\s*[가-힣]*|아니라도\s*[가-힣]*|필요[가는]?\s*없[가-힣]*|"
                           r"상관없[가-힣]*|좋겠[가-힣]*|선호[가-힣]*|싫지\s*않[가-힣]*)")
ISO_DAY = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
PUBLIC_NOUNS = ("박물관", "미술관", "도서관", "궁궐", "궁전", "한옥", "공원", "시장", "전망대",
                "수족관", "놀이공원", "콘서트", "국악", "클래식", "오페라", "발레")
# 지역·활동·날짜로 해석되지 않은 주제를 일반 관광 요청으로 바꾸지 않는다.
BROWSE_WORDS = re.compile(
    r"(?:서울(?:시)?|관광지|관광|명소|여행지|장소|구경|조회|검색|목록|추천|근처|열리는|진행\s*중인|"
    r"어떤|있나요|있어|알려\s*(?:줘|주세요)|보여\s*(?:줘|주세요)|찾아\s*(?:줘|주세요)|"
    r"하나|한\s*건|이번|오늘|내일|좀|에서|에는|에|은|는|을|를|의|\s|[.!?,]|"
    r"\b(?:in|on|at|seoul|find|show|please|me|tourist|places?|attractions?|today|tomorrow)\b)+", re.I)
MAX_ATTEMPTS = 2
TOOLS = {"place": "search_places", "event": "search_events"}


def analyze_request(state: TourState):
    request = state["request"]
    return {"mind": analyze(request.text, request.previous).state, "attempts": 0}


def public_terms(text, places_loader=None):
    """장소명과 공개 검색 명사만 MCP로 전달한다. 마음 원문·임의 문자열은 도구 인자로 보내지 않는다."""
    folded = text.casefold()
    matches = [word for word in PUBLIC_NOUNS if word in folded]
    event_names = set()
    try:
        for place in (places_loader or catalog.read_places)():
            for name in (place.name_ko, place.name_en):
                if name and len(name.strip()) >= 2 and name.casefold() in folded:
                    matches.append(name)
                    if place.kind == "event":
                        event_names.add(name)
    except (OSError, ValueError, KeyError):
        # 실제 도구가 파일을 읽고 오류 여부를 반환한다. 지역 조회를 임의로 성공 처리하지 않는다.
        pass
    terms = [word for word in dict.fromkeys(matches) if not any(word != other and word in other for other in matches)]
    return terms, event_names


def excludes_term(text, term):
    """키워드 자체의 거절·철회를 검색 희망과 구분한다. 다른 절의 부정을 옮기지 않는다."""
    for match in re.finditer(re.escape(term), text, re.I):
        if EXCLUDE_SUFFIX.match(text[match.end():]) or re.search(
                r"\b(?:avoid|except|excluding|not)\s+$", text[:match.start()], re.I):
            return True
    return False


def classify_request(state: TourState):
    """[수업 기반] classify_question처럼 분기키와 명시적 조건을 만든다. 날짜 없이 행사 조회 시 서울의 오늘을 쓴다."""
    return classify_filters(state)


def classify_filters(state, *, places_loader=None, activities_hint=(), avoided_hint=(), recognized=False):
    """[PnJ 적용] 관광 조회와 개인화 추천이 날짜·위치·부정의 범위를 같은 방식으로 해석한다."""
    request, mind = state["request"], state["mind"]
    text = request.text.strip()
    terms, event_names = public_terms(text, places_loader)
    excluded_terms = [term for term in terms if excludes_term(text, term)]
    terms = [term for term in terms if term not in excluded_terms]
    kind = request.kind
    if kind == "auto":
        # 여행일은 장소 요청에도 쓰인다. 달력 값 하나로 전시·경복궁 등 장소 희망을 행사로 바꾸지 않는다.
        event_requested = any(not excludes_term(text, m.group()) for m in EVENT_WORDS.finditer(text))
        kind = "event" if event_requested or event_names.intersection(terms) else "place"
    excluded_districts = [d for d in catalog.DISTRICTS if d in text and excludes_term(text, d)]
    districts = [d for d in catalog.DISTRICTS if d in text and d not in excluded_districts]
    if not districts and "종로" in mind.context.place:
        districts = ["종로구"]
    district = request.district or next(iter(districts), None)
    areas = [p for p in mind.context.place if p != "서울" and not (district and p in district)]
    if not request.district and not district and "강남" in areas:
        district = "강남구"
        areas.remove("강남")

    today = datetime.now(timezone(timedelta(hours=9))).date()
    day = request.date
    unknown = len(districts) > 1 and not request.district
    # "부산에서 전시"처럼 명시된 위치를 서울 전체로 넓히지 않는다. 원문 위치를 MCP에 보내지 않는다.
    known_locations = {*catalog.DISTRICTS, *mind.context.place, *terms, *excluded_terms, *ACTIVITIES, *CONDITIONS,
                       *activities_hint, *avoided_hint,
                       "곳", "장소", "관광지", "거기", "여기"}
    for location in re.findall(r"([가-힣]+)(?:에서|\s+근처에서)", text):
        if location not in known_locations and not any(term.endswith(location) for term in terms):
            unknown = True
    if not day:
        match = ISO_DAY.search(text)
        if match:
            try:
                day = Date.fromisoformat(match.group()).isoformat()
            except ValueError:
                unknown = True
        elif "내일" in mind.context.time:
            day = (today + timedelta(days=1)).isoformat()
        elif "오늘" in mind.context.time:
            day = today.isoformat()
    if not day and kind == "event":
        if "주말" in mind.context.time:
            unknown = True  # 하루 필터에서는 주말 중 어느 날인지 확인이 필요하다.
        day = today.isoformat()

    activities = list(dict.fromkeys([*mind.desired, *(v for v in mind.preferences if v in ACTIVITIES), *activities_hint]))
    required = [v for v in mind.required if v not in mind.context.place and v not in {"오늘", "내일"}]
    avoided = list(dict.fromkeys([*mind.avoided, *excluded_districts, *avoided_hint]))
    if re.search(r"사람이?\s*많.{0,10}피하", text) and "혼잡" not in avoided:
        avoided.append("혼잡")
    # 가격을 말한 부분만 검사한다. "무료가 필수는 아니야"를 무료 필터로 바꾸면 유료 후보가 사라진다.
    priced_text = OPTIONAL_FREE.sub(" ", text)
    if "무료" in priced_text:
        (avoided if excludes_term(priced_text, "무료") else required).append("무료")
    for clause in CLAUSE_BREAK.split(text):
        if re.search(r"(?:수\s*)?있어야|여야\s*(?:해|돼)", clause):
            for _, _, condition in mentions(clause, CONDITIONS):
                if condition not in avoided and condition not in required:
                    required.append(condition)
    # "종로 행사"와 "종로 우주비행 행사"를 구분한다. 후자의 미지원 주제를 버리면 무관한 행사가 나온다.
    named_region = bool(district or areas)
    if text and not (activities or terms or excluded_terms or required or avoided or recognized):
        remaining = EVENT_WORDS.sub(" ", ISO_DAY.sub(" ", priced_text))
        for name in [district, *mind.context.place]:
            if name:
                remaining = remaining.replace(name, "")
        unknown = unknown or bool(remaining.strip() and not BROWSE_WORDS.fullmatch(remaining))
    if not text and request.previous and not (activities or required or avoided or named_region or recognized):
        unknown = True
    filters = catalog.SearchFilter(district=district, day=day, areas=areas, terms=terms, excluded_terms=excluded_terms,
                                   activities=activities, required=required, avoided=avoided,
                                   unknown_query=bool(unknown))
    return {"kind": kind, "filters": filters}


def route_lookup(state: TourState):
    return state["kind"]


def tourism_transport():
    """[변경 이유] GitHub 원격 인증 대신 별도 Python 프로세스의 stdio로 세션을 연다.

    셸과 .env 로더를 사용하지 않으며 시스템 실행에 필요한 변수만 넘긴다.
    실회원 경로·토큰·사용자 입력은 자식 명령줄과 환경에 들어가지 않는다.
    """
    script = Path(catalog.__file__).resolve()
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH") if key in os.environ}
    env.update(PYTHONUTF8="1", FASTMCP_ENV_FILE=os.devnull, FASTMCP_LOG_LEVEL="ERROR",
               FASTMCP_ENABLE_RICH_TRACEBACKS="false")
    return StdioTransport(command=sys.executable, args=["-X", "utf8", str(script)],
                          cwd=str(script.parent), env=env, keep_alive=False)


_request_session = ContextVar("tourism_request_session", default=None)


@asynccontextmanager
async def course_lookup_session():
    """[추가 개념] 한 여행 요청의 그래프 노드들이 같은 stdio 서버를 쓰고 요청 종료 시 함께 닫는다.

    ContextVar는 동시 회원 요청의 연결을 나누며 회원 정보는 담지 않는다. 첫 실제 조회 때만 서버를 띄운다.
    """
    async with AsyncExitStack() as cleanup:
        token = _request_session.set({"cleanup": cleanup, "client": None})
        try:
            yield
        finally:
            _request_session.reset(token)


@asynccontextmanager
async def lookup_client():
    scope = _request_session.get()
    if scope is None:
        async with Client(tourism_transport(), timeout=15, init_timeout=20) as client:
            yield client
        return
    if scope["client"] is None:
        client = Client(tourism_transport(), timeout=15, init_timeout=20)
        scope["client"] = await scope["cleanup"].enter_async_context(client)
    try:
        yield scope["client"]
    except Exception:
        # 다음 재시도는 새 연결에서 한다. 이전 연결 정리는 이 요청의 AsyncExitStack이 맡는다.
        scope["client"] = None
        raise


async def request_mcp(state, tool_name):
    """수업의 list_tools → 스키마 → call_tool → 구조화 결과 순서. 장애 메시지는 비밀이나 원문을 노출하지 않는다."""
    updates = {"attempts": state["attempts"] + 1, "tool": tool_name, "payload": {}, "failure": None}
    stage = "connection"
    try:
        async with lookup_client() as client:
            tools = await client.list_tools()
            tool = next((item for item in tools if item.name == tool_name), None)
            if tool is None:
                return {**updates, "failure": "schema"}
            stage = "schema"
            # 배포판의 속성 이름 차이와 관계없이 MCP wire 이름 inputSchema로 읽는다.
            schema = tool.model_dump(by_alias=True)["inputSchema"]
            # 호텔 목록은 인자 없이 조회하고 요청 조건과의 비교는 서버에서만 수행한다.
            arguments = {} if tool_name == "seoul_hotels" else {"filters": state["filters"].model_dump()}
            Draft202012Validator(schema).validate(arguments)
            stage = "tool"
            result = await client.call_tool(tool.name, arguments, raise_on_error=False)
            if result.is_error:
                return {**updates, "failure": "tool"}
            updates["payload"] = result.structured_content
    except Exception:
        return {**updates, "failure": stage}
    return updates


async def lookup_places(state: TourState):
    return await request_mcp(state, TOOLS["place"])


async def lookup_events(state: TourState):
    return await request_mcp(state, TOOLS["event"])


def validate_results(state: TourState):
    """[PnJ 적용] 도구의 성공 표시 외에도 출처·자료형·컨텍스트·일치 조건을 다시 검사한다."""
    if state["failure"]:
        return {"places": []}
    data, filters = state["payload"], state["filters"]
    try:
        rows, count = data["places"], data["total"]
        if type(count) is not int or count < 0 or not isinstance(rows, list) or len(rows) != min(3, count):
            raise ValueError("객수 불일치")
        if "region_count" in data and (type(data["region_count"]) is not int or data["region_count"] < count):
            raise ValueError("자치구 원천 수와 조건 검색 수가 일치하지 않습니다.")
        places = [catalog.Place.model_validate(row) for row in rows]
        if len({p.id for p in places}) != len(places):
            raise ValueError("중복 장소 ID")
        result = []
        for p in places:
            if not catalog.matches(p, filters, state["kind"]):
                raise ValueError("조회 조건 불일치")
            reasons = [v for v in (filters.district, *filters.areas, *filters.terms, *filters.activities, *filters.required) if v]
            if state["kind"] == "event" and filters.day:
                reasons.append(filters.day + " 행사 기간")
            reason = " · ".join(reasons) + " 조건과 일치합니다." if reasons else "공식 자료에 수록된 서울 관광 장소입니다."
            result.append({**p.model_dump(), "reason": reason})
    except (TypeError, ValueError, KeyError):
        return {"places": [], "failure": "invalid_result"}
    return {"places": result}


def route_after_check(state: TourState):
    """빈 목록은 유효한 응답이다. 일시적 연결·응답 오류만 같은 조건으로 한 번 더 조회한다."""
    if state["failure"] in {"connection", "invalid_result"} and state["attempts"] < MAX_ATTEMPTS:
        return state["kind"]
    return "finish"


def explain(state: TourState):
    filters, places, failure = state["filters"], state["places"], state["failure"]
    scope = " · ".join(v for v in (filters.district or "서울", filters.day if state["kind"] == "event" else None) if v)
    if failure:
        status = "unavailable"
        message = {"connection": "관광 MCP 서버에 연결할 수 없습니다.", "schema": "관광 MCP 도구 명세를 확인할 수 없습니다.",
                   "tool": "관광 MCP 도구가 자료를 조회하지 못했습니다.",
                   "invalid_result": "반환 자료의 출처 또는 조건을 확인할 수 없습니다."}[failure]
    elif not places:
        status = "empty"
        message = f"{scope}에서 요청에 맞는 후보를 확보 자료에서 확인하지 못했습니다."
        if filters.unknown_query:
            message = "방문할 지역이나 활동을 한 가지 더 알려 주세요. 해석한 조건으로 후보를 정하기 어려워요."
        elif filters.district and state["payload"].get("region_count") == 0:
            kind_label = "행사" if state["kind"] == "event" else "장소"
            message = f"현재 자료에 {filters.district}의 {kind_label}가 아직 없어요."
        if filters.avoided or filters.required:
            message += " 필수 조건 충족과 회피 여부는 확인된 자료만 사용합니다."
    else:
        status = "ok"
        message = f"{scope}의 확보 자료에서 조건에 맞는 후보 {len(places)}건을 표시합니다."
        if state["mind"].preferences:
            message += " 일반 선호 조건의 충족 여부는 현장에서 달라질 수 있습니다."
        if state["kind"] == "place" and filters.day:
            message += " 지정일의 실제 운영 여부는 출처에서 확인해 주세요."
    return {"result": {"status": status, "kind": state["kind"], "tool": state["tool"], "message": message,
                       "places": places, "district": filters.district, "date": filters.day,
                       "attempts": state["attempts"], "failure": failure}}


# [수업 기반] 01·02·03처럼 노드 등록 후 엣지를 작성한다. 실패 후에도 동일한 종류의 조회만 다시 시도한다.
builder = StateGraph(TourState)
builder.add_node("analyze_request", analyze_request)
builder.add_node("classify_request", classify_request)
builder.add_node("lookup_places", lookup_places)
builder.add_node("lookup_events", lookup_events)
builder.add_node("validate_results", validate_results)
builder.add_node("explain", explain)
builder.add_edge(START, "analyze_request")
builder.add_edge("analyze_request", "classify_request")
branches = {"place": "lookup_places", "event": "lookup_events"}
builder.add_conditional_edges("classify_request", route_lookup, branches)
builder.add_edge("lookup_places", "validate_results")
builder.add_edge("lookup_events", "validate_results")
builder.add_conditional_edges("validate_results", route_after_check, {**branches, "finish": "explain"})
builder.add_edge("explain", END)
TOURISM_GRAPH = builder.compile()


async def run_search(request: TourismRequest):
    """체크포인트·외부 추적 없이 한 요청의 메모리에서 그래프를 실행한다."""
    with tracing_context(enabled=False):
        state = await TOURISM_GRAPH.ainvoke({"request": request}, config={"recursion_limit": 12})
    return state["result"]
