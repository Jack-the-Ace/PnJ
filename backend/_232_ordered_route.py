"""명시한 이동 순서 → 공개 근거로 연결한 방문지와 아직 정하지 못한 단계.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08/02 langgraph_conditional_edge.py
94~116행의 분기, 09/01 github_mcp_client.py 84~98행의 구조화 결과 확인.
[PnJ 적용] 073의 같은 그래프·조회 세션에서 062의 후보와 171의 숙소를 연결한다.
"""
import re
from collections import Counter
from datetime import date

from . import _053_tourism_mcp as catalog
from . import _061_personalization as scoring
from . import _062_recommendation_graph as ranking
from . import _067_course_schedule as schedule
from . import _121_refinement as edits
from ._144_request_scope import cancelled_places
from . import _171_stay as stay
from ._015_intent import MindState


# 발화 일부를 잘라 저장하지 않는다. 메뉴와 각 동작은 서버에서 허용한 표준 명칭만 넘긴다.
MENUS = {"대패삼겹살": r"대패\s*삼겹(?:살)?", "냉동삼겹살": r"냉동\s*삼겹(?:살)?|냉삼",
         "삼겹살": r"삼겹살", "목살": r"목살", "갈비": r"갈비",
         "한정식": r"한정식|한식\s*코스", "한식": r"한식", "비빔밥": r"비빔밥", "냉면": r"냉면",
         "초밥": r"초밥|스시|sushi", "떡볶이": r"떡볶이", "칼국수": r"칼국수", "불고기": r"불고기",
         "브런치": r"브런치|brunch", "비건": r"비건|vegan", "채식": r"채식|vegetarian",
         "김치찌개": r"김치\s*찌개", "김치찜": r"김치찜", "삼계탕": r"삼계탕", "국밥": r"국밥",
         "간장게장": r"간장\s*게장", "메밀막국수": r"메밀\s*막국수"}
MEALS = {name + " 식사": pattern for name, pattern in MENUS.items()}
UNKNOWN_MEAL = "메뉴 확인 후 식사"
LABELS = {"산책":"walk", "짧은 산책":"walk", "식사":"meal", UNKNOWN_MEAL:"meal", "편의점 방문":"store", "호텔 체크인":"hotel",
          **dict.fromkeys(MEALS, "meal")}
ACTIVITY = {"walk":"산책", "meal":"식사", "store":"편의점"}
TOKEN = re.compile(r"(?P<walk>산책|걷고|걷기|걷다가|걸은?\s*후)|(?P<store>편의점)|"
                   r"(?P<hotel>호텔|숙박|숙소|체크\s*인)|(?P<meal>" + "|".join(MENUS.values())
                   + r"|맛집|식당|식사|밥\s*먹|음식점|저녁\s*먹|점심\s*먹)", re.I)
NEXT = re.compile(r"→|->|이후|다음|그\s*뒤|먼저|순서|마지막|전에|(?<!오)후(?:에|\s|,)|고\s*나서|"
                  r"들렀?다?가|들러|들리?고|들른|갔다|하고|한\s*뒤|먹고|먹은|걷고|가서|거쳐")
REMOVE = re.compile(r"^\s*(?:은|는|을|를|에|도|만|방문|일정|코스|\s)*(?:빼|제외|취소|말고|대신|싫|없이|"
                    r"안\s*(?:갈|가|먹|해|들)|(?:가|먹|들르|하)지\s*않|(?:가|먹|하)고\s*싶지)")
ONLY_ROOM = re.compile(r"\s*(?:이제는?|이번에(?:는)?|그냥)?\s*(?:호텔|숙소|호캉스)만\s*"
                       r"(?:(?:추천|찾아|골라|할래|하자|하고\s*싶|남겨)(?:해|어|요|줘|주세|주세요|\s)*)?[!?.\s]*")


def extract(text, prior=()):
    """명시적 이동 순서가 있으면 각 방문을 분리한다. 수정은 이전 순서의 해당 자리만 건드린다."""
    if ONLY_ROOM.fullmatch(text):
        return []
    tokens = list(TOKEN.finditer(text))
    found, remove = {}, set()
    ordered = False
    for i, token in enumerate(tokens):
        key = token.lastgroup
        left = text[tokens[i - 1].end() if i else 0:token.start()]
        right = text[token.end():tokens[i + 1].start() if i + 1 < len(tokens) else None]
        if key == "meal" and re.search(r"(?:호텔|객실|숙소)에서[^.!?→]{0,8}$", text[:token.start()]):
            # 객실 식사·조식은 객실 일정에 남긴다. 이후 산책한다고 해서 식당에 들른다는 뜻은 아니다.
            continue
        if REMOVE.search(right) and not re.search(r"(?:빼|취소하|제외하)지\s*(?:마|말)", right):
            found.pop(key, None)
            remove.add(key)
            continue
        if key == "meal":
            # ‘냉면 맛집’은 한 식사다. ‘냉면 말고 초밥’에서는 새 메뉴만 남긴다.
            label = next((label for label, pat in MEALS.items() if re.fullmatch(pat, token[0], re.I)), None)
            if not label and key not in found and token[0] in {"맛집","식당","음식점"}:
                # 사전에 없는 구체적 메뉴는 일반 식사로 넓히거나 원문을 DB에 옮기지 않는다.
                prefix = re.split(r"→|->|후에?|하고|갔다가|들러|먹고|먼저|다음에?|[,.\n]", left)[-1].strip()
                if prefix and not re.fullmatch(r"(?:가까운|근처|좋은|유명한|맛있는|그냥|주변|그|다른|새로운|.+구에서)", prefix):
                    label = UNKNOWN_MEAL
            label = label or found.get(key, "식사")
        elif key == "walk":
            short = re.search(r"간단|가볍|가벼운|살짝|짧|잠깐|잠시|조금", left) or re.match(
                r"[은을만 ]*(?:짧게|잠깐|가볍게|간단히)", right)
            label = "짧은 산책" if short else "산책"
        elif key == "store":
            label = "편의점 방문"
        else:
            label = "호텔 체크인"
        if found and key not in found and (NEXT.search(left) or re.search(r"걷고|걸은?\s*후", tokens[i-1][0])):
            ordered = True
        found[key] = label
    ordered = ordered and ("store" in found or "hotel" in found and ("meal" in found or "walk" in found))
    if not ordered and not prior:
        return []
    kept = {LABELS[label]:label for label in prior if LABELS[label] not in remove}
    if ordered:
        if re.search(r"(?:호텔|숙소|체크인)(?:에\s*가(?:기)?|에\s*들어가기|에\s*도착하기|하기)?\s*전에", text) and "hotel" in found:
            found["hotel"] = found.pop("hotel")
        # 순서와 단계의 세부 내용은 따로 다룬다. 호텔과 식당 순서를 바꿔도 메뉴는 식당에 남는다.
        order = iter(found)
        keys = [next(order) if key in found else key for key in kept] + list(order)
    else:
        keys = list(dict.fromkeys([*kept, *found]))
    for key, label in found.items():
        if key in kept and label in {"식사","산책"} and key not in remove:
            continue
        kept[key] = label
    return [kept[key] for key in keys]


def prepare(labels, turn, text, tags, mind, dates):
    """숙박 전용 처리에 들어가기 전에 조건을 검증하고 분리한다. 모호한 필수 조건은 약화하지 않는다."""
    labels = [s for s in labels if not (LABELS[s] == "hotel" and "숙박 제외" in tags)]
    mind["sequence"] = labels
    wants_hotel = "호텔 체크인" in labels
    if not labels or tags & {"객실만", "집에서 휴식"}:
        raise edits.Clarification("외출 일정도 넣을까요? 실내에서만 쉬는 일정과 함께 적용하기 어려워요.")
    if re.search(r"둘째\s*날|셋째\s*날|마지막\s*날|[23]\s*일차|다음\s*날", text):
        raise edits.Clarification("방문 순서는 확인했어요. 이동을 첫날에 묶어도 될까요? 다른 날짜에 임의로 넣지 않았어요.")
    if tags & {"금주 시설", "입장 확인", "접근 확인", "식품 확인"} or mind["context"]["budget"]:
        raise edits.Clarification("모든 방문지에서 입장·접근·음식 또는 예산 조건을 확인할 근거가 부족해요. 조건을 유지할게요.")
    # 015의 일반 희망과 별개인 세부 동선으로 메뉴 취소 등 해당 활동의 표시만 보정한다.
    active = {LABELS[s] for s in labels}
    if "store" not in active:
        tags.discard("편의점")
        mind["stay_tags"] = sorted(tags)
    for kind in ("walk", "meal"):
        name = ACTIVITY[kind]
        if kind not in active and name in mind["desired"]:
            mind["desired"].remove(name)
        if kind in active and name not in mind["desired"] + mind["avoided"] + mind["required"]:
            mind["desired"].append(name)
    blocked = [s for s in catalog.DISTRICTS if ranking.tourism.excludes_term(text, s)]
    args = {"sequence":labels, "status":"ready", "excluded_districts":blocked + turn.mood.avoided_districts}
    if edits.REMOVE.search(text) or "제외" in text:
        try:
            records = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
            _, args["excluded_visits"] = cancelled_places(text.splitlines(), records)
        except (OSError, KeyError, ValueError) as error:
            raise edits.Clarification("제외할 방문지를 확인하지 못했어요. 이번에 남길 장소만 알려 주세요.") from error
    if wants_hotel:
        # 편의점은 객실 안의 희망사항이 아니다. 시설 필수·예약 보호는 171에서 그대로 검사한다.
        args.update(stay.stay_request(turn, text, tags, mind, dates))
        if "stay" in args:
            args["stay"]["outing"] = {}
    return args


def supports_menu(place, label):
    """공개 안내에 해당 메뉴가 있어야 한다. 상호에 들어간 단어나 다른 식당 소개만으로 확정하지 않는다."""
    if label == UNKNOWN_MEAL:
        return False
    if label not in MEALS:
        return True
    for field in (place.activity_basis, place.description):
        for part in re.split(r"[.!?\n]", field or ""):
            if re.search(r"(?:" + MEALS[label] + r")(?:으로|로|을|를)?\s*(?:구성|만든|사용|재료)",part,re.I):
                # 다른 음식의 재료로 쓰인 품목은 독립 메뉴의 근거가 아니다.
                continue
            if (re.search(MEALS[label], part, re.I) and re.search(r"메뉴|판매|제공|취급|전문|주문|먹을|맛볼|선보", part)
                    and not re.search(r"안\s*팔|없|않|아니|중단|종료|품절|미판매|주변|인근|근처", part)):
                return True
    return False


def pool(label, places, state, details):
    """관광 MCP 응답을 단계별로 나눈 뒤 061의 필수·회피·성향과 067의 휴무 검사를 통과시킨다."""
    kind = LABELS[label]
    activity = ACTIVITY[kind]
    day = state["dates"][0]
    selected = []
    rejected = Counter()
    mind = MindState.model_validate({k:state["mind"][k] for k in MindState.model_fields})
    mind.desired = [] if kind == "store" else [activity]
    eligible = [p for p in places if activity in p.activities or kind == "store" and p.category == activity]
    for p in eligible:
        if p.id in state["turn"].omit:
            rejected["직전 장소 제외"] += 1
        elif p.district in state.get("excluded_districts", ()) or p.name_ko in state.get("excluded_visits", ()):
            rejected["제외한 지역·장소"] += 1
        elif kind == "store" and p.category != activity and not p.activity_basis:
            rejected["방문 근거 부족"] += 1
        elif not supports_menu(p, label):
            rejected["메뉴 근거 부족"] += 1
        elif schedule.closed_reason(p, details.get(p.id, {}), date.fromisoformat(day) if day else None):
            rejected["휴무일"] += 1
        elif label == "짧은 산책" and re.search(r"등산|트레킹|둘레길.{0,6}구간", p.name_ko):
            rejected["장거리 코스"] += 1
        else:
            selected.append(p)
    filters = catalog.SearchFilter(day=day)
    ranked = scoring.rank_candidates(selected, mind, filters, state.get("profile"), candidate_limit=len(selected))
    rejected.update(ranked["excluded_counts"])
    by_id = {p.id:p for p in selected}
    candidates = []
    for record in ranked["recommendations"]:
        if record["conditional"]:
            rejected["필수·회피·입장 조건 미확인"] += 1
        else:
            candidates.append((by_id[record["place"]["id"]], record["score"]))
    return candidates, {"category":len(eligible), "eligible":len(candidates), "excluded":dict(rejected)}


def unresolved(label, stats):
    """검색이 끝난 뒤 실제 누락 이유를 설명한다. 후보 부족과 검색 장애를 구별한다."""
    if label == UNKNOWN_MEAL:
        return "원하신 메뉴를 확인하지 못해 다른 식당으로 대신하지 않았어요."
    if not stats["category"]:
        return f"{ACTIVITY[LABELS[label]]} 방문지로 등록된 곳을 찾지 못했어요."
    if stats["excluded"].get("메뉴 근거 부족") == stats["category"]:
        return f"{label.removesuffix(' 식사')} 판매를 확인한 식당이 없어요."
    return "날짜·지역·방문 조건을 함께 확인한 곳이 없어요."


def assemble(state, hotel, candidates, stats, index):
    """한 번 들를 곳은 한 번만 저장한다. 미확정 단계는 방문 기록용 ID를 만들지 않는다."""
    dates = state["dates"]
    hotel_stop = hotel["days"][0]["stops"][0] if hotel else None
    focus = catalog.Hotel.model_validate(hotel_stop["place"]) if hotel else None
    stops, steps, taken = [], [], set()
    for label in state["sequence"]:
        kind = LABELS[label]
        record = hotel_stop if kind == "hotel" else None
        if kind != "hotel":
            available = [pair for pair in candidates[label] if pair[0].id not in taken]
            if available:
                if focus:
                    # 기존 개인화 점수가 같을 때만 직선거리로 묶는다. 실제 이동 시간으로 쓰지 않는다.
                    place, _ = min(available, key=lambda pair: (scoring.fit_order(pair[1]), catalog.separation_km(pair[0], focus)))
                else:
                    place, _ = available[index % len(available)]
                focus = place
                record = {"place":place.model_dump(), "role":"visit" if hotel or stops else "anchor",
                          "map_url":f"https://map.kakao.com/link/map/{place.lat},{place.lon}"
                                    if place.lat is not None and place.lon is not None else None}
        english = {"walk":"Short walk" if label == "짧은 산책" else "Walk", "meal":"Meal",
                   "store":"Convenience store", "hotel":"Hotel check-in"}
        stage = {"kind":kind, "label":label, "label_en":english[kind], "status":"planned" if record else "pending",
                 "place_id":record["place"]["id"] if record else None, "reason":""}
        if record:
            stops.append(record)
            taken.add(stage["place_id"])
        else:
            stage["reason"] = unresolved(label, stats[label])
            stage["reason_en"] = "No matching venue or menu was verified."
        steps.append(stage)
    if not stops:
        return None
    days = hotel["days"] if hotel else [
        {"day_index":i, "date":d, "stops":[], "free_day":False, "allocation":"incomplete" if i > 1 else "visits", "checks":[]} for i,d in enumerate(dates, 1)]
    days[0].update(stops=stops, route_steps=steps, checks=[])
    if hotel:
        # 체크인은 순서표에만 둔다. 객실 이용·다음 날 퇴실 안내는 171의 기존 내용을 사용한다.
        days[0]["stay"]["items"] = days[0]["stay"]["items"][1:]
    goal = " → ".join(state["sequence"])
    pending = [s for s in steps if not s["place_id"]]
    summary = f"요청 {len(steps)}단계 중 {len(stops)}곳을 찾았어요."
    if pending:
        summary += " " + " · ".join(s["label"] for s in pending) + " 단계는 미정이에요."
    checks = ["운영 여부·이동 시간과 비용은 방문 전에 확인해 주세요."]
    if "짧은 산책" in state["sequence"]:
        checks.append("가벼운 산책을 원하셨어요. 실제 걷는 거리와 시간은 확인되지 않았어요.")
    # 일부 단계가 비어 있더라도 특정 호텔의 시설 일치율을 전체 동선의 적합도로 표시하지 않는다.
    return {"kind":"sequence", "concept":goal, "date":dates[0], "days":days, "rank":index + 1,
            "stop_ids":[s["place"]["id"] for s in stops], "fixed":[], "timing_status":"conditional",
            "match_kind":"nearby" if pending else "direct", "match_reason":summary, "reasons":[summary],
            "checks":checks + (hotel["checks"] if hotel else []),
            "personalization":{"score":None, "components":[], "profile_reason":"", "mood_reason":summary,
                               "positive_coverage":{"requested":state["sequence"],
                                                    "matched":[s["label"] for s in steps if s["place_id"]]}},
            "hotel_fit":hotel["personalization"] if hotel else None}


async def lookup(state):
    """관광 후보와 숙소 후보를 각각 조회한다. 건수·탈락 사유에 원문과 회원 정보를 넣지 않는다."""
    labels = state["sequence"]
    districts = state.get("stay", {}).get("districts") or [state.get("district")]
    # 세부 메뉴와 독립 편의점은 053의 공개 보강 목록에 있다. 기존 호텔은 171에서만 편성한다.
    result = await ranking.fetch_candidates({"public_filter":catalog.CandidateFilter(kind="place", district=districts[0], route=True),
                                             "scope":"route", "calls":[]})
    calls = result["calls"]
    if result["failure"]:
        return {"status":"unavailable", "message":"방문지 자료를 조회하지 못했어요. 다시 시도해 주세요.", "calls":calls}
    try:
        details = catalog.course_facts()["places"]
    except (KeyError, OSError, ValueError):
        return {"status":"unavailable", "message":"방문일 자료를 확인하지 못했어요. 다시 시도해 주세요.", "calls":calls}
    candidates, stats = {}, {}
    for label in labels:
        if LABELS[label] != "hotel":
            candidates[label], stats[label] = pool(label, result["places"], state, details)
    calls[-1]["stages"] = stats
    hotels = []
    notes = list(state["notes"])
    if state.get("stay"):
        # 원래 요청 태그는 유지하되 숙소의 시설 점수·희망 목록에 독립 경유지를 다시 넣지 않는다.
        info = state["stay"]
        hotel_info = {**info, "tags":[v for v in info["tags"] if v != "편의점"]}
        response = await stay.lookup({**state, "stay":hotel_info})
        calls.extend(response["calls"])
        if response["status"] != "ok":
            return {**response, "calls":calls, "message":" → ".join(labels) + " · " + response["message"]}
        hotels, notes = response["options"], response["notes"]
    else:
        size = next((len(rows) for rows in candidates.values() if rows), 0)
        hotels = [None] * min(size, 3)
    options = []
    for i, hotel in enumerate(hotels):
        course = assemble(state, hotel, candidates, stats, i)
        if course:
            options.append(course)
    if not options:
        return {"status":"empty", "calls":calls, "message":" → ".join(labels) +
                " 순서로 확인했지만 맞는 곳이 없어요. " + " ".join(unresolved(k,v) for k,v in stats.items())}
    first = options[0]
    pending = [s for s in first["days"][0]["route_steps"] if not s["place_id"]]
    message = first["match_reason"]
    if any(s["kind"] == "meal" for s in pending):
        message += " 다른 메뉴도 괜찮다면 원하는 메뉴를 알려 주세요."
    elif pending:
        message += " 미정인 곳은 그대로 두었어요. 제외하려면 그 단계만 알려 주세요."
    return {"status":"ok", "message":message, "calls":calls, "options":options, "notes":notes}
