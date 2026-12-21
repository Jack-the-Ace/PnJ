"""역할: 인증 API가 읽은 12축 점수와 현재 요청을 받아 최대 세 가지 경험을 반환한다.

08/01 langgraph_basic.py 30~65행의 상태·노드, 02 langgraph_conditional_edge.py
95~127행과 03 langgraph_loop.py 126~160행의 분기·종료 조건을 사용한다.
09/01 github_mcp_client.py 38~98행의 목록·스키마·실제 호출은 054에서 재사용한다.
"""

import asyncio
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from . import _016_baseline as rules
from . import _053_tourism_mcp as catalog
from . import _054_tourism_graph as tourism
from . import _060_semantic_search as embedding
from . import _061_personalization as ranking
from . import _081_experience_intent as experience
from ._015_intent import MindState, analyze
from ._144_request_scope import personal_words


class RecommendationState(TypedDict, total=False):
    request: tourism.TourismRequest
    profile: dict | None
    mode: str
    mind: MindState
    filters: catalog.SearchFilter
    public_filter: catalog.CandidateFilter
    scope: str
    extras: list[str]
    soft_conditions: list[str]
    semantic_query: str
    independent: bool
    calls: list[dict]
    failure: str | None
    places: list[catalog.Place]
    ranked: dict
    semantic_status: str
    earlier: dict
    named_places: dict
    candidate_limit: int
    earlier_turn: dict
    experience_intent: dict
    core_activities: list[str]
    expanded: bool
    strict: bool


# 015의 감정 계약은 그대로 두고, 관광 원천이 뒷받침하는 활동 어휘만 보충한다.
ACTIVITY_HINTS = {
    "체험": r"체험|직접\s*만들|새로운\s*경험|색다른\s*경험|\b(?:hands.on|workshops?|new experiences?|try something new)\b",
    "사교": r"사교|(?:새로운?\s*)?사람들?과\s*(?:어울|만나)|\b(?:sociali[sz]e|meet (?:new )?people)\b",
    "역사": r"역사|\bhistor(?:y|ic|ical)\b", "전통문화": r"전통문화|전통\s*문화|\btraditional culture\b",
    "자연": r"자연|\bnature\b", "시장": r"시장|\bmarkets?\b",
    "야경": r"야경|\bnight views?\b", "K-POP": r"케이팝|k[ -]?pop",
    "스포츠": r"스포츠|체육\s*활동|\b(?:play|try) sports\b",
    "캠핑": r"캠핑|야영|\bcamping\b", "전망": r"전망을?\s*(?:보고|감상)|전망대|\bobservation deck\b",
    "자전거": r"자전거(?:를)?\s*(?:타고\s*싶|타기|타자|즐기)|\bgo cycling\b",
    "휴식": r"숨(?:을)?\s*돌리|머리(?:를)?\s*식히|\bunwind\b|\btake a breather\b",
}
ASPECTS = {
    "작품의 제작 과정": r"제작\s*과정|창작\s*과정|creative process",
    "작가의 생각": r"작가의?\s*(?:생각|의도)|artist.s (?:ideas?|intentions?)",
    "서울의 도시 변천": r"도시의?\s*(?:변천|변화)|urban history",
    "물가 풍경": r"물가\s*풍경|강변\s*풍경|riverside scenery",
}
ENERGY = re.compile(r"(?:활기차|활기찬|활력이\s*넘치|에너지가\s*넘치|\b(?:i (?:feel|am) energetic|feeling energetic)\b)", re.I)
TOPIC = re.compile(r"([가-힣A-Za-z0-9][가-힣A-Za-z0-9 ·-]{0,36}?)(?:에\s*관한|에\s*대한|을\s*주제로|를\s*주제로)"
                   r"|\b(?:about|focusing on|exploring)\s+([a-z][a-z '-]{1,45}?)(?:[.!?,]|$)", re.I)
FACILITY = {
    "금주 장소": r"(?:술|음주)\s*없는\s*(?:곳|장소)|금주\s*(?:시설|장소)|alcohol.free (?:venue|place)",
    "반려동물 동반": r"(?:반려견|반려동물|강아지)\s*동반|pet.friendly",
    "주차": r"주차(?:장|\s*공간)?|\bparking\b",
    "수어 통역": r"수어\s*통역|sign language interpretation",
}
TOOL = "recommendation_candidates"
# '잘 모르겠어' 자체는 조건 생략이다. 같은 문장에 실제 활동·지역이 붙어 있으면 원래 해석 흐름을 따른다.
UNDECIDED = re.compile(
    r"(?:아직\s*|딱히\s*|그냥\s*)*(?:(?:원하는\s*)?(?:여행\s*)?(?:스타일|계획|일정|활동|선호|조건)"
    r"(?:은|는|이|가|을|를)?\s*)?(?:(?:잘\s*)?모르(?:겠)?(?:어(?:요)?|습니다)?|"
    r"(?:정해진\s*(?:게|건|것이)?\s*)?없(?:어(?:요)?|습니다)|미정(?:이야|이에요)?|"
    r"아무(?:거나|데나)(?:\s*추천(?:해\s*)?(?:줘|주세요))?|(?:i(?:'m| am) )?not sure(?: yet)?|no preference)[.!?\s]*", re.I)


def positive_mention(clause, match):
    """해당 표현 앞뒤의 부정을 확인해 회피한 대상이 긍정 의미 검색에 들어가지 않게 한다."""
    before, after = clause[:match.start()], clause[match.end():]
    return not (re.search(r"(?:안\s*|(?:avoid|no|not|without|hate)\s+(?:an? |the )?)$", before, re.I)
                or re.match(r"^(?:은|는|이|가|을|를|도|고)?\s*(?:보기?\s*)?(?:말고|빼고|제외|싫|피하|원하지|않)", after))


def clarify_conditions(text, mind):
    """관광 조건에서 '필수는 아니다'와 '싫다'를 분리한다. 재사용 마음에는 015가 허용한 값만 남긴다."""
    required, avoided, desired = list(mind.required), list(mind.avoided), list(mind.desired)
    preferences = list(mind.preferences)
    optional, soft, rejected = [], [], []
    for label in ("실내", "야외", "무료"):
        if re.search(label + r"(?:이|가|는|여야)?\s*필수(?:는|가)?\s*아니|"
                     + label + r"(?:가|는)?\s*아니어도", text):
            optional.append(label)
        if re.search(label + r"(?:였으면|이면|면|가)?\s*(?:좋겠|좋아|선호)", text):
            optional.append(label)
            soft.append(label)
    if re.search(r"(?:무료든?\s*유료든?|유료든?\s*무료든?).{0,8}상관없", text):
        optional.append("무료")
    if re.search(r"무료(?:\s*전시|\s*장소)?(?:은|는|가)?\s*(?:싫|말고|빼고)|"
                 r"\b(?:not|avoid)\s+(?:a\s+)?free\b", text, re.I):
        rejected.append("무료")
    if re.search(r"\b(?:do not|don't|never|cannot|can't)\s+(?:want to\s+)?drink\b|\bwithout alcohol\b", text, re.I):
        avoided.append("음주")
        desired = [a for a in desired if a != "음주"]
        action = re.search(r"\b(?:want to|like to|love to)\s+dance\b", text, re.I)
        if action and positive_mention(text, action) and not re.search(r"(?:don't|do not)\s*$", text[:action.start()], re.I):
            desired.append("춤")
            avoided = [label for label in avoided if label != "춤"]
    if re.search(r"wheelchair.accessible|휠체어.{0,8}(?:가능|접근|갈 수)", text, re.I):
        if not re.search(r"접근.{0,6}필수.{0,4}아니|(?:do not|don't) need wheelchair", text, re.I):
            required.append("휠체어 접근")
    if re.search(r"계단.{0,12}(?:쓸|이용할|오를|걸을)\s*수\s*없|(?:can't|cannot) (?:use|climb) stairs", text, re.I):
        avoided.append("계단")
    if re.search(r"오래\s*(?:걷기|걸을 수).{0,5}(?:힘들|어렵|없)|(?:cannot|can't) walk far", text, re.I):
        avoided.append("도보 이동")
    if re.search(r"\b(?:want to|like to) dance,?\s*(?:but )?not watch\b", text, re.I):
        desired.append("춤")
        avoided = [label for label in avoided if label != "춤"]
    return mind.model_copy(update={
        "required": list(dict.fromkeys(v for v in required if v not in optional)),
        "desired": list(dict.fromkeys(desired)), "avoided": list(dict.fromkeys(avoided)),
        "preferences": [v for v in preferences if v not in optional],
    }), optional, soft, rejected


def prepare_request(state):
    """현재 문장 → 공개 조회 조건과 로컬 검색 표현. 회원 ID·점수·원문은 MCP 인자에서 제외한다."""
    request = state["request"]
    # 015 밖에서 다시 읽는 관광·활동 힌트에도 같은 주체 범위를 사용한다.
    request = request.model_copy(update={"text": personal_words(request.text, request.previous)})
    mind, optional, soft, rejected = clarify_conditions(request.text, tourism.analyze_request({**state, "request": request})["mind"])
    clauses = rules.CLAUSE_BREAK.split(rules.normalize(request.text))
    wanted, avoided, aspects, mandatory_topics = [], list(rejected), [], []
    for clause in clauses:
        performance = re.search(r"(?:춤|무용|댄스)\s*공연|(?:watch|see)\s+(?:a\s+)?dance performance", clause, re.I)
        if performance:
            if positive_mention(clause, performance) and not rules.AVOID.search(clause):
                wanted.append("공연 관람")
                if not re.search(r"직접\s*(?:춤|추)|want to dance\b", request.text, re.I):
                    mind = mind.model_copy(update={"desired": [v for v in mind.desired if v != "춤"]})
            else:
                avoided.append("공연 관람")
        for tag, pattern in ACTIVITY_HINTS.items():
            match = re.search(pattern, clause, re.I)
            if match:
                (wanted if positive_mention(clause, match) else avoided).append(tag)
        for label, pattern in ASPECTS.items():
            match = re.search(pattern, clause, re.I)
            if match and positive_mention(clause, match):
                aspects.append(label)
        # 사전에 없는 주제도 '도자기에 관한 전시', 'an exhibition about ceramics'처럼
        # 활동과 구분할 수 있을 때만 별도의 문맥으로 인코딩한다. 원문 조각은 로컬 메모리에만 둔다.
        topic = TOPIC.search(clause)
        if topic and not rules.AVOID.search(clause) and positive_mention(clause, topic):
            detail = (topic[1] or topic[2]).strip()
            if rules.NEED.search(clause):
                mandatory_topics.append(detail)
            else:
                aspects.append(detail)
        # '카페 말고 시장'에서 이번 선택에서 제외된 쪽도 후보 검증에 전달한다.
        if "말고" in clause:
            before, _, replacement = clause.partition("말고")
            previous_words = rules.mentions(before, rules.ACTIVITIES)
            if previous_words:
                avoided.append(previous_words[-1][2])
            elif replacement and any(re.search(pattern, before, re.I) for pattern in ACTIVITY_HINTS.values()):
                mind = analyze(replacement, mind).state
    earlier_turn = state.get("earlier_turn", {})
    # 073에서 함께 방문하기로 해석한 희망은 067이 두 장소에 나눠 확인한다.
    # 015를 다시 통과하며 '전시를 보고, …' 같은 앞 절이 사라져도 같은 조건으로 채점한다.
    # 철회·회피·필수로 분류된 대상은 새 희망으로 되살리거나 중복 가산하지 않는다.
    linked = [v for v in earlier_turn.get("linked_activities", []) if v in rules.ACTIVITIES
              and v not in mind.required + mind.avoided + avoided + mind.preferences]
    if linked:
        mind = mind.model_copy(update={"desired": list(dict.fromkeys([*linked, *mind.desired]))})
    # 신나는 곳을 '지금 기쁘다'는 기분으로 덮어쓰지 않는다. 추론한 선호는 점수의 기존 선호 칸만 쓴다.
    if earlier_turn.get("active_preference") and "체험" not in mind.avoided + avoided:
        soft.append("체험")
    latest = experience.extract_experience(request.text)
    replacing = bool(latest.primary and re.search(r"말고|대신|정정|바꿔|instead", request.text, re.I))
    intent = experience.merge_experience(earlier_turn.get("experience"), latest, replacing=replacing)
    # 일반 춤과 음주의 부정 범위는 기존 015도 확인한다. 공연 관람의 '춤'을 직접 추는 희망으로 더하지 않는다.
    for label in {"춤", "음주", "클럽"} & set(mind.avoided):
        if label in intent.primary:
            intent.primary.remove(label)
        if label not in intent.avoided:
            intent.avoided.append(label)
    core = experience.core_evidence(intent)
    if latest.required:
        # '술은 꼭 마시고 춤추고 싶어'에서 '꼭'을 016이 두 명사 모두에 적용한 경우,
        # 관광 해석에서는 바로 붙은 요구만 필수로 남기고 춤은 희망으로 처리한다.
        local_wishes = set(latest.primary + latest.preferred)
        mind = mind.model_copy(update={"required": [v for v in mind.required if v not in local_wishes]})
    # 016의 일반 활동과 관광 자료의 세부 활동을 정리해 같은 '사교'에 점수를 두 번 주지 않는다.
    if "교류 프로그램" in intent.primary + intent.preferred + intent.required + intent.avoided:
        wanted = [label for label in wanted if label != "사교"]
    if intent.preferred or intent.avoided:
        # '가능하면 술도'는 없으면 탈락하는 주활동이 아니다. 세부 해석과 중복된 기존 희망을 정리한다.
        secondary = set(intent.preferred + intent.avoided)
        mind = mind.model_copy(update={"desired": [v for v in mind.desired if v not in secondary]})
        wanted = [v for v in wanted if v not in secondary]
    # 동행자의 입장 자격은 지역 관광 검색 태그가 아니다. 회원 요청 안에서 필수 조건만 검사한다.
    wanted.extend(v for v in intent.primary + intent.required if v not in {"미성년 입장", "금주 장소"})
    avoided.extend(intent.avoided)
    soft.extend("사교" if label == "교류 프로그램" and set(core) & {"클럽", "자유 댄스"} else label
                for label in intent.preferred)
    energy = earlier_turn.get("energetic", False) or any(
        positive_mention(clause, m) for clause in clauses for m in ENERGY.finditer(clause))
    extras = ["활기"] if energy else []
    # 기분만 쓴 경우와 희망을 해석하지 못한 경우를 구분한다. 낯선 활동을 일반 탐색으로 바꾸지 않는다.
    has_unresolved_wish = rules.WANT.search(request.text) and not (wanted or mind.desired or mind.preferences)
    browse = re.fullmatch(r"(?:그냥\s*)?어디든(?:지)?(?:\s*가고\s*싶[어다]요?)?[.!\s]*", request.text)
    recognized = bool(browse or intent.required or earlier_turn.get("active_preference") or UNDECIDED.fullmatch(request.text.strip()) or
                      (not has_unresolved_wish and (mind.emotions or extras)) or not request.text.strip())
    parsed = tourism.classify_filters(
        {"request": request, "mind": mind}, activities_hint=wanted, avoided_hint=avoided,
        recognized=recognized, places_loader=lambda: catalog.read_places(catalog.RECOMMENDATION_CATALOG),
    )
    filters = parsed["filters"]
    if earlier_turn.get("excluded_places"):
        # 기존 핵심·주변 장소 양쪽이 검사하는 공개 이름 필터를 그대로 사용한다.
        filters = filters.model_copy(update={"excluded_terms": list(dict.fromkeys(
            [*filters.excluded_terms, *earlier_turn["excluded_places"]]))})
    if earlier_turn.get("avoided_districts"):
        # 대화 첫 턴에서 피한 지역도 핵심 장소와 주변 방문 양쪽의 기존 회피 검사에 넣는다.
        filters = filters.model_copy(update={"avoided": list(dict.fromkeys([*filters.avoided, *earlier_turn["avoided_districts"]]))})
    if has_unresolved_wish and not browse and not filters.terms and not state.get("named_places"):
        # 앞 절의 회피만 인식했을 때, 별도 절의 미지원 희망을 지운 채 엉뚱한 시설을 추천하지 않는다.
        unsupported = any(rules.WANT.search(c) and not rules.AVOID.search(c) and
                          not rules.mentions(c, {**rules.ACTIVITIES, **rules.CONDITIONS}) and
                          not tourism.EVENT_WORDS.search(c) and not any(d in c for d in catalog.DISTRICTS)
                          and not any(re.search(p, c, re.I) for p in FACILITY.values()) for c in clauses)
        if filters.avoided and unsupported:
            filters = filters.model_copy(update={"unknown_query": True})
    if state.get("named_places"):
        # 두 장소를 차례로 방문할 때 한 건물의 설명에 두 이름이 모두 있을 필요는 없다.
        # 후보의 정확한 ID는 rank_results에서 검사하며 다른 주제·회피 조건은 유지한다.
        names = {name for values in state["named_places"].values() for name in values}
        filters = filters.model_copy(update={"terms": [term for term in filters.terms if term not in names]})
    # 관광 행사 검색의 기본값은 오늘이지만 여행 계획의 날짜는 사용자가 선택할 때까지 비워 둔다.
    relative = {"오늘", "내일"}.intersection(mind.context.time)
    if (relative == {"오늘"} and mind.emotions and
            not (filters.activities or filters.terms or tourism.EVENT_WORDS.search(request.text) or rules.WANT.search(request.text))):
        relative = set()  # '오늘은 피곤해'에서 오늘은 발화의 감정 시점이다.
    if not request.date and not tourism.ISO_DAY.search(request.text) and not relative:
        filters = filters.model_copy(update={"day": None})
    required = [label for label in filters.required if label not in optional + avoided]
    required.extend(intent.required)
    # '춤만', '전시만'은 그 활동을 직접 할 수 있어야 한다. 일반 희망은 가까운 대안 탐색에 열어 둔다.
    for tag in filters.activities:
        if re.search(re.escape(tag) + r"(?:에서|으로)?만(?:을|은|\s|$)", request.text):
            required.append(tag)
    for label, pattern in (("실내", r"실내에서|indoors? only"), ("야외", r"야외에서|outdoors? only")):
        # '실내에서 … 위주로'는 희망이다. 같은 절의 '반드시'·'에서만' 및 앞서 정한 필수는 유지한다.
        strict = any(re.search(pattern, clause, re.I) and
                     (rules.NEED.search(clause) or label + "에서만" in clause
                      or not re.search(r"위주|가급적|가능하면|선호", clause)) for clause in clauses)
        if strict and label not in filters.avoided + optional and label not in required:
            required.append(label)
    for clause in clauses:
        matched_facility = False
        for label, pattern in FACILITY.items():
            match = re.search(pattern, clause, re.I)
            if not match or not positive_mention(clause, match):
                continue
            matched_facility = True
            if label == "금주 장소" or rules.NEED.search(clause) or "있어야" in clause:
                required.append(label)
            else:
                soft.append(label)
        # 알 수 없는 필수 조건만 있는 절은 일반 여행 요청으로 삼키지 않는다.
        if (not matched_facility and not optional and not experience.MINOR_ADMISSION.search(clause)
                and re.search(r"필수|반드시|\bmust\b|\brequired\b", clause)
                and not rules.mentions(clause, {**rules.ACTIVITIES, **rules.CONDITIONS})
                and not any(label in clause for label in required + wanted) and not rules.MONEY.search(clause)):
            required.append("추가 필수 조건")
    filters = filters.model_copy(update={"required": list(dict.fromkeys(required)), "terms": [*filters.terms, *mandatory_topics],
                                        "activities": [v for v in filters.activities if v not in avoided]})
    kind = request.kind if request.kind != "auto" else ("event" if parsed["kind"] == "event" else None)
    tags = list(dict.fromkeys(filters.activities))
    # '전시에 관한 전시'처럼 이미 활동으로 채점한 주제는 별도의 의미 신호가 아니다.
    aspects = [a for a in aspects if a not in tags and
               not any(re.fullmatch(rules.ACTIVITIES.get(tag, r"(?!)"), a, re.I) for tag in tags)]
    public_filter = catalog.CandidateFilter(district=filters.district, kind=kind, tags=tags)
    # 활동 명칭을 점수에 두 번 더하지 않는다. 독립적인 관심 주제가 있을 때만 코사인 점수를 더한다.
    query = " · ".join(dict.fromkeys(aspects or tags or filters.terms))
    return {"mind": mind, "filters": filters, "public_filter": public_filter, "extras": extras, "soft_conditions": soft,
            "experience_intent": intent.model_dump(), "core_activities": core,
            "scope": "tagged" if tags else "full", "semantic_query": query, "independent": bool(aspects),
            "calls": [], "places": [], "failure": None, "semantic_status": "unused"}


async def fetch_candidates(state):
    """공개 조건 → 자체 MCP 목록. 실제 반환 레코드의 출처·건수·조건을 서버 쪽에서도 검사한다."""
    filters = state["public_filter"]
    response = await tourism.request_mcp({"filters": filters, "attempts": 0}, TOOL)
    failure, places = response["failure"], []
    if not failure:
        try:
            payload = response["payload"]
            rows = payload["places"]
            if not isinstance(rows, list) or type(payload["total"]) is not int or len(rows) != payload["total"]:
                raise ValueError("관광 자료 건수 불일치")
            places = [catalog.Place.model_validate(row) for row in rows]
            if len({p.id for p in places}) != len(places) or not all(catalog.in_pool(p, filters) for p in places):
                raise ValueError("관광 조회 조건 또는 ID 불일치")
        except (ValueError, TypeError, KeyError):
            failure, places = "invalid_result", []
    call = {"tool": TOOL, "scope": state["scope"], "filters": filters.model_dump(exclude_defaults=True),
            "count": len(places), "failure": failure}
    return {"places": places, "failure": failure, "calls": [*state["calls"], call]}


async def rank_results(state):
    """관광 후보 → 근거 검사·개인화 점수·일정 표현. 로컬 인코딩이 HTTP 이벤트 루프를 막지 않게 한다."""
    if state["failure"] or state["filters"].unknown_query:
        return {"ranked": {"recommendations": [], "eligible_count": 0, "excluded_counts": {},
                           "message": "관광 자료를 조회할 수 없어요." if state["failure"] else
                           "요청한 활동이나 지역을 확인하기 어려워요. 원하는 활동이나 서울의 지역을 다시 적어 주세요."}}
    places = state["places"]
    if state.get("named_places"):
        places = [p for p in places if p.id in state["named_places"]]
    similarities, status = {}, "unused"
    if state["mode"] == "combined" and state["semantic_query"] and places:
        similarities, status = await asyncio.to_thread(
            embedding.semantic_scores, state["semantic_query"], [p.model_dump() for p in places])
    mind = state["mind"]
    if state["soft_conditions"]:
        mind = mind.model_copy(update={"preferences": list(dict.fromkeys([*mind.preferences, *state["soft_conditions"]]))})
    # 단일 장소 API에서도 필수·회피가 미확인인 곳을 순위에 넣지 않는다.
    # 061의 판정 결과를 재사용하고, 선호나 요금 정보만 비어 있는 곳은 남긴다.
    # 먼저 3개로 자르면 4위 아래에서 조건이 확인된 후보를 놓칠 수 있다.
    limit = state.get("candidate_limit", 3)
    strict = state.get("strict") and not state.get("expanded")
    result = ranking.rank_candidates(places, mind, state["filters"], state["profile"], similarities,
                                     mode=state["mode"], context_emotions=state["extras"],
                                     core_activities=state.get("core_activities", []),
                                     independent_semantic=state["independent"], candidate_limit=len(places) if strict else limit,
                                     expanded=state.get("expanded", False))
    if strict and result["recommendations"]:
        rows = result["recommendations"]
        valid = [item for item in rows if all("unknown" not in item["trace"]["rules"][k].values()
                                               for k in ("required", "avoided"))]
        if len(rows) > len(valid):
            result["excluded_counts"]["필수·회피 조건 충족 미확인"] = len(rows) - len(valid)
        result["eligible_count"] = len(valid)
        result["recommendations"] = ranking.select_by_fit(valid, limit)
        count = len(result["recommendations"])
        if count:
            result["message"] = f"조회한 자료에서 현재 희망과 조건에 맞는 후보 {count}곳을 찾았어요."
        else:
            result["message"] = "필수·회피 조건을 확인할 근거가 부족해요. 조건은 유지한 채 다른 활동도 찾아볼까요?"
    if not places and state["scope"] == "full" and state["public_filter"].district and not state.get("named_places"):
        kind_label = {"event": "행사", "place": "장소", None: "관광 후보"}[state["public_filter"].kind]
        result["message"] = f"현재 자료에 {state['public_filter'].district}의 {kind_label}가 아직 없어요."
    return {"ranked": result, "semantic_status": status}


def next_lookup(state):
    """같은 조회의 일시 오류는 한 번만 재시도한다. 지역·필수 조건은 유지하고 활동 검색 범위만 한 번 넓힌다."""
    same_scope = sum(call["scope"] == state["scope"] for call in state["calls"])
    if state["failure"] in {"connection", "invalid_result"} and same_scope < 2:
        return "retry"
    if (not state["failure"] and not state["filters"].unknown_query and state["scope"] == "tagged"
            and (state.get("expanded") or state["ranked"]["eligible_count"] < state.get("candidate_limit", 3))):
        return "expand"
    return "finish"


def expand_lookup(state):
    """태그가 없는 원천도 검토하되 최종 채택 시 같은 활동·회피 조건과 근거를 다시 검사한다."""
    return {"scope": "full", "earlier": state["ranked"],
            "public_filter": state["public_filter"].model_copy(update={"tags": []})}


builder = StateGraph(RecommendationState)
builder.add_node("prepare_request", prepare_request)
builder.add_node("fetch_candidates", fetch_candidates)
builder.add_node("rank_results", rank_results)
builder.add_node("expand_lookup", expand_lookup)
builder.add_edge(START, "prepare_request")
builder.add_edge("prepare_request", "fetch_candidates")
builder.add_edge("fetch_candidates", "rank_results")
builder.add_conditional_edges("rank_results", next_lookup,
                             {"retry": "fetch_candidates", "expand": "expand_lookup", "finish": END})
builder.add_edge("expand_lookup", "fetch_candidates")
GRAPH = builder.compile()


async def recommendation_state(request, profile, mode="combined", named_places=None, *, candidate_limit=3,
                               earlier_turn=None, expanded=False, strict=False):
    """062 결과와 검사 조건을 같은 실행에서 얻어 9차 주변 장소에 동일한 제약을 적용한다."""
    if candidate_limit < 1 or (not expanded and candidate_limit > 9):
        raise ValueError("핵심 후보 수의 범위를 확인해 주세요.")
    with tracing_context(enabled=False):
        state = await GRAPH.ainvoke({"request": request, "profile": profile, "mode": mode, "named_places": named_places or {},
                                     "candidate_limit": candidate_limit, "earlier_turn": earlier_turn or {},
                                     "expanded": expanded, "strict": strict},
                                    config={"recursion_limit": 16})
    result = state["ranked"]
    if state["failure"] and state.get("earlier", {}).get("recommendations"):
        result = {**state["earlier"], "message": "조회 범위를 넓히지 못해 처음 확인한 후보만 표시해요."}
    return {**state, "ranked": result}


async def run_recommendations(request, profile, mode="combined", *, strict=False):
    """인증된 회원의 최신 점수만 받아 실행한다. 비교 모드는 연구 코드에서만 변경한다."""
    state = await recommendation_state(request, profile, mode, strict=strict)
    result = state["ranked"]
    return {**result, "status": "ok" if result["recommendations"] else ("unavailable" if state["failure"] else "empty"),
            "experience_intent": state["experience_intent"], "core_activities": state["core_activities"],
            "mind": state["mind"].model_dump(), "profile_used": bool(profile) and mode != "current",
            "retrieval": state["calls"], "failure": state["failure"], "semantic_status": state["semantic_status"]}
