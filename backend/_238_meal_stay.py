"""식사·음주와 객실 희망을 구분해 서울 방문지 후보와 미확인 조건으로 돌려준다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·목록, 08/02 langgraph_conditional_edge.py
94~116행의 분기, 09/01 github_mcp_client.py 84~98행의 구조화 결과 확인.
[PnJ 적용] 073의 정정 순서대로 요청을 병합하고 062의 공개 조회와 061의 개인화 검사를 거친다.
"""
import re
from collections import Counter
from datetime import date
from typing import Literal

from pydantic import model_validator

from . import _053_tourism_mcp as catalog
from . import _061_personalization as scoring
from . import _062_recommendation_graph as ranking
from . import _067_course_schedule as schedule
from . import _121_refinement as edits
from . import _170_dialog as dialog
from . import _193_turn as spoken
from . import _232_ordered_route as route
from . import _296_stay_scope as scope
from ._015_intent import Contract, MindState
from ._144_request_scope import cancelled_places, personal_words


class Request(Contract):
    """다음 턴으로 넘겨도 되는 표준 조건. 자유 문구·장소명·동행인의 희망은 넣지 않는다."""
    meal: str = ""
    drink: bool = False
    lodging: Literal["", "모텔", "호텔", "숙소"] = ""
    nearby_stay: bool = False
    tv: bool = False
    tv_required: bool = False

    @model_validator(mode="after")
    def validate_request(self):
        if self.meal not in {"", "식사", "고기 식사", "구이 식사", *route.MEALS} or self.tv_required and not self.tv:
            raise ValueError("식사·객실 조건을 다시 확인해 주세요.")
        return self


# 메뉴 사전은 232와 공유한다. '술'은 '미술관'과 다르고 '티비'는 숙박할 방의 조건이다.
TOKEN = re.compile(
    r"(?P<meal>" + "|".join(route.MENUS.values()) +
    r"|구이집|고깃집|고기집|(?<!물)고기|육류|바비큐|바베큐|식사|저녁\s*먹|점심\s*먹|밥\s*먹|식당|음식점)"
    r"|(?P<drink>(?:(?<![가-힣])|(?<=고)|(?<=며)|(?<=혼))술(?!래|술|집)|음주|주류|맥주|소주|와인|한\s*잔)"
    r"|(?P<lodging>모\s*텔|호\s*텔|숙소|숙박|motel|hotel)"
    r"|(?P<tv>텔레비[전젼]|티\s*비|티\s*브이|(?<![a-z])tv(?![a-z]))", re.I)
# 다음 대상 앞까지만 부정한다. '비가 안 와야'의 '안'과 'TV 없이도 돼'의 '없이'는 따로 본다.
NEGATIVE = re.compile(
    r"^[은는이가을를만도에선서 ]*(?:이번엔?\s*)?(?:없(?:이|어도|는\s*걸로)|안\s*(?:마|먹|가|갈|자|보|볼|하|할|해|묵)|"
    r"(?:마시|먹|가|자|보|하|묵)(?:고\s*싶)?(?:지[는도]?|진)\s*않|필요\s*없|말고|말구|대신|싫|빼|제외|취소|철회|피해|됐어|됐고)")
NEED_TV = re.compile(r"^[은는이가을를도만 ]*(?:반드시|꼭|필수|있어야|돼야|되어야|되는\s*(?:곳|방)만)")
NEAR_STAY = re.compile(
    r"(?:근처|인근|주변|가까운|근방|\bnearby)\s*(?:의\s*)?(?:호텔|모텔|숙소|숙박|hotel|motel)"
    r"|(?:호텔|모텔|숙소|숙박|hotel|motel)[은는을를도만 ]*(?:근처|인근|주변|가까운|가깝게|근방|nearby)", re.I)


def extract(text, previous=None):
    """대상의 최신 동작만 갱신한다. 식사와 음주를 분리해 한쪽을 취소해도 나머지를 지킨다."""
    result = previous.model_copy() if previous else Request()
    text = personal_words(spoken.subject_boundaries(text), alcohol=result.drink)
    own = spoken.attributed(text)
    if own:
        text = own[0]
    # 과거 완료한 외출을 나열한 뒤 새 계획을 말할 때 앞부분을 이번 희망으로 다시 잡지 않는다.
    text = re.sub(r"(?:어제|지난\s*주|지난번|저번)[^.!?\n]*?(?:마셨|먹었|묵었|잤|봤|갔)(?:지만|는데|어|어요|고|다)"
                  r"[,. ]*(?=지금|이번|오늘|내일|다음|이제)", " ", text)
    if route.ONLY_ROOM.fullmatch(re.sub(r"모\s*텔", "호텔", text)):
        result.meal, result.drink = "", False
    # 가까운 숙소라는 선호만 기억한다. 식당·숙소 각각의 근거는 두 지점의 실제 접근성을 증명하지 않는다.
    for hit in NEAR_STAY.finditer(text):
        result.nearby_stay = ranking.positive_mention(text, hit) and not re.match(
            r"[가이일여 ]*(?:아니|필요\s*없|상관\s*없)", text[hit.end():])
    if re.search(r"(?:숙소|호텔|모텔)[은는이가 ]*멀어도|거리[는가 ]*(?:상관\s*없|무관)", text):
        result.nearby_stay = False
    tokens = list(TOKEN.finditer(text))
    removed_room = False
    for i, hit in enumerate(tokens):
        key, word = hit.lastgroup, re.sub(r"\s", "", hit[0]).lower()
        left = text[tokens[i-1].end() if i else 0:hit.start()]
        right = text[hit.end():tokens[i+1].start() if i+1 < len(tokens) else None]
        if re.match(r"^[은는이가을를도에선서 ]*(?:이미\s*)?(?:마셨|먹었|갔었|갔는데|묵었|잤|봤|했었)", right):
            continue
        if re.match(r"^[은는이가을를도 ]*(?:그대로|유지|(?:빼|제외하|취소하)지\s*(?:마|말))", right):
            continue
        remove = bool(NEGATIVE.search(right))
        # '식사와 음주는 빼고'의 취소만 공유하고, '식사하고 술은 빼고'는 직전 항목만 지운다.
        if i+1 < len(tokens) and re.fullmatch(r"\s*(?:와|과|랑|이랑)\s*", right):
            tail = text[tokens[i+1].end():tokens[i+2].start() if i+2 < len(tokens) else None]
            remove = bool(NEGATIVE.search(tail))
        if key == "meal":
            if remove:
                result.meal = ""
                continue
            menu = next((k for k, pattern in route.MEALS.items() if re.fullmatch(pattern, hit[0], re.I)), "")
            if menu:
                result.meal = menu
            elif word == "구이집":
                result.meal = "구이 식사"
            elif word in {"고기", "고기집", "고깃집", "육류", "바비큐", "바베큐"}:
                result.meal = "고기 식사"
            elif not result.meal:
                result.meal = "식사"
        elif key == "drink":
            if word == "한잔" and re.search(r"커피|라떼|차|음료|주스|물", left[-10:]):
                continue
            result.drink = not remove
        elif key == "lodging":
            kind = {"모텔":"모텔", "motel":"모텔", "호텔":"호텔", "hotel":"호텔"}.get(word, "숙소")
            if remove:
                if kind in {"숙소", result.lodging}:
                    removed_room = True
                    result.lodging = ""
            elif kind != "숙소" or not result.lodging:
                result.lodging = kind
        else:
            result.tv = not remove
            result.tv_required = result.tv and bool(result.tv_required or NEED_TV.search(right)
                                                   or re.search(r"(?:반드시|꼭|필수)\s*$", left))
    if removed_room and not result.lodging:
        # 같은 발화에서 방 종류만 바꿨다면 TV를 남긴다. 숙박 자체를 취소하면 객실 희망도 닫는다.
        result.tv = result.tv_required = False
    elif result.tv and not result.lodging and re.search(r"[12]\s*박|객실|방에서|잠들|잘래|묵고", text):
        # 객실과 숙박 단서는 있지만 종류는 정하지 않은 요청이다. TV 단독으로는 숙소를 고르지 않는다.
        result.lodging = "숙소"
    if not result.lodging or dialog.HOME_SLEEP.search(text):
        result.nearby_stay = False
    return result


def active(request, sequence=()):
    """기존 산책·편의점 순서와 일반 숙박·일반 활동은 원래의 232·171·073에서 계속 처리한다."""
    if any(route.LABELS[label] in {"walk", "store"} for label in sequence):
        return False
    return bool(request.lodging == "모텔" or request.lodging and request.tv
                or request.meal in {"고기 식사", "구이 식사"} or request.meal and request.drink)


def prepare(turn, text, tags, mind, dates):
    """073에서 주체·날짜·지역을 확인한 뒤 식사와 숙박에 적용할 공통 안전 조건을 남긴다."""
    req = turn.mood.meal_stay
    if (tags & {"예약 유지", "숙소 지정"} or turn.mood.hotels
            or re.search(r"예약한\s*모텔|모텔.{0,9}(?:예약했|예약해\s*뒀|예약한|잡았)", text)):
        raise edits.Clarification("정해 둔 숙소를 다른 곳으로 바꾸지 않을게요. 식사 장소만 따로 찾아볼까요?")
    if "금주 시설" in tags or "금주 장소" in mind["required"]:
        raise edits.Clarification("주류 판매 장소를 피하고 싶으시군요. 시설 전체의 금주 여부를 확인하지 못해 후보를 확정하지 않았어요.")
    if tags & {"입장 확인", "접근 확인", "식품 확인"} or mind["context"]["budget"]:
        raise edits.Clarification("입장·접근·음식·비용 조건을 모두 확인할 자료가 부족해요. 해당 조건은 그대로 둘게요.")
    if tags & {"집에서 휴식", "숙박 제외"} and req.lodging:
        raise edits.Clarification("숙박하지 않는 조건과 숙소 요청이 함께 있어요. 이번에 숙소도 찾을까요?")
    if any(t.startswith("필수:") for t in tags) or ("호텔 필수 미확인" in tags and not req.tv_required):
        raise edits.Clarification("객실의 필수 조건을 확인할 수 없어요. 숙소에 확인한 뒤 진행해 주세요.")
    if req.lodging and re.search(r"둘째\s*날|셋째\s*날|마지막\s*날|[23]\s*일차|다음\s*날", text):
        raise edits.Clarification("숙박과 방문 순서를 확인했어요. 외출을 첫날에 묶어도 될까요?")
    if req.meal and req.lodging and re.search(r"(?:모텔|호텔|숙소|객실)에서[^.!?\n]{0,10}(?:고기|식사|밥\s*먹)", text):
        raise edits.Clarification("숙소 내 식사 가능 여부를 확인하지 못했어요. 입실 전 식당을 따로 찾아볼까요?")
    # 015의 일반 희망은 유지하되 이 경로가 재해석한 항목은 마지막 정정에 맞춘다.
    if req.drink and "음주" in mind["avoided"]:
        req = req.model_copy(update={"drink":False})
    mind["meal_stay"] = req.model_dump()
    for label, wanted in (("식사", req.meal), ("음주", req.drink)):
        if not wanted and label in mind["desired"]:
            mind["desired"].remove(label)
        if wanted and label not in mind["desired"] + mind["required"] + mind["avoided"]:
            mind["desired"].append(label)
    areas = [s for s in catalog.DISTRICTS if s in text and not ranking.tourism.excludes_term(text, s)]
    if len(areas) > 1:
        raise edits.Clarification("식사와 숙박을 같이 찾을 서울 자치구 하나를 알려 주세요.")
    blocked = [s for s in catalog.DISTRICTS if ranking.tourism.excludes_term(text, s)]
    return {"status":"ready", "dining":req.model_dump(), "district":areas[0] if areas else turn.mood.district,
            "excluded_districts":blocked + turn.mood.avoided_districts}


def candidates(state, req, places, facts, dates, room):
    """업종·메뉴 근거 → 방문일 검사 → 061의 필수·회피·선호 및 동일 가중치 검사."""
    mind = MindState.model_validate({k:state["mind"][k] for k in MindState.model_fields})
    goal = "숙박" if room else "식사" if req.meal else "음주"
    day = dates[0]
    chosen, rejected = {}, Counter()
    turn = state["turn"]
    cancelled = state["_pool"]["cancelled"]
    for place in places:
        tags = scoring.features(place)
        if goal not in tags:
            continue
        if place.id in turn.omit:
            rejected["직전 장소 제외"] += 1
        elif place.district in state.get("excluded_districts", ()) or place.name_ko in cancelled:
            rejected["제외한 지역·장소"] += 1
        elif room and req.lodging != "숙소" and place.category != req.lodging:
            rejected["숙소 종류 불일치"] += 1
        elif not room and "숙박" in tags:
            rejected["독립 방문 식당 근거 부족"] += 1
        elif room and req.tv_required and "객실 TV" not in tags:
            rejected["객실 TV 필수 근거 부족"] += 1
        # 구이집은 생선 등도 포함하므로 고기로 단정하거나 술집을 대신 고르지 않는다.
        elif not room and ((req.meal == "구이 식사" and not re.search(r"메뉴[^.]*구이", place.activity_basis or ""))
                           or (req.meal == "고기 식사" and req.meal not in tags)
                           or not route.supports_menu(place, req.meal)
                           or any(not route.supports_menu(place, label+" 식사")
                                  for label in state.get("meal_request",{}).get("menus",[]))):
            rejected["메뉴 근거 부족"] += 1
        elif not req.drink and ("음주 필수" in tags or place.category == "주점"):
            rejected["음주 목적 장소 제외"] += 1
        elif any(schedule.closed_reason(place, facts.get(place.id, {}), date.fromisoformat(d) if d else None)
                 for d in (dates if room else dates[:1])):
            rejected["휴무일"] += 1
        else:
            chosen[place.id] = place
    # 비음주는 개인 선택이다. 주류도 파는 일반 식당을 금주 시설로 간주하거나 제외하지 않는다.
    if not req.drink and "음주" in mind.avoided:
        mind.avoided.remove("음주")
    # 객실에 음주를 요구하거나 식당에 숙박을 요구하지 않는다.
    mind.desired = []
    if room:
        mind.required = [k for k in mind.required if k not in {"식사", "음주"}]
    extra = ["객실 TV"] if room and req.tv else ["음주"] if not room and req.drink and req.meal else []
    filters = catalog.SearchFilter(day=day, district=state.get("district"), activities=[goal, *extra])
    ranked = scoring.rank_candidates(chosen.values(), mind, filters, state.get("profile"), candidate_limit=len(chosen))
    rejected.update(ranked["excluded_counts"])
    rows = []
    for row in ranked["recommendations"]:
        if row["conditional"]:
            rejected["필수·회피·입장 조건 미확인"] += 1
        else:
            rows.append((chosen[row["place"]["id"]], row["score"]))
    stats = {"category":sum(rejected.values()) + len(rows), "eligible":len(rows), "excluded":dict(rejected)}
    # 같은 식당에서 음주도 가능하거나 객실 TV가 있는 동종 숙소를 먼저 제안한다.
    combined = [pair for pair in rows if set(extra) <= set(pair[0].activities)]
    stats["full"] = len(combined)
    return combined or rows, stats


def assemble(req, meal, room, dates, index):
    """한 장소에 방문 ID 하나만 쓴다. 객실 TV는 장소가 아니라 방에 딸린 확인 항목이다."""
    stops, steps, requested, matched = [], [], [], []

    def add(kind, label, en, place, reason):
        steps.append({"kind":kind, "label":label, "label_en":en,
                      "status":"planned" if place else "pending", "place_id":place.id if place else None,
                      "reason":place.activity_basis if place else reason,
                      "reason_en":"See the venue's public information." if place else "No matching venue was verified."})
        if place:
            stops.append({"place":place.model_dump(), "role":"visit" if stops else "anchor",
                          "map_url":f"https://map.kakao.com/link/map/{place.lat},{place.lon}"
                                    if place.lat is not None and place.lon is not None else None})

    together = bool(req.drink and meal and "음주" in meal.activities)
    if req.meal:
        requested.append(req.meal)
        if meal:
            matched.append(req.meal)
        en = "Meat meal" if req.meal == "고기 식사" else "Meal"
        add("meal", req.meal + ("와 음주" if together else ""), en + (" and drinks" if together else ""),
            meal, "희망 메뉴와 방문 조건을 함께 확인한 식당을 찾지 못했어요.")
    if req.drink:
        requested.append("음주")
        if together:
            matched.append("음주")
        if not req.meal or not together:
            add("drink", "음주", "Drinks", meal if not req.meal else None,
                "주류 제공 여부를 확인하지 못해 별도 술집을 임의로 넣지 않았어요.")
    if req.lodging:
        requested.append(req.lodging)
        if room:
            matched.append(req.lodging)
        add("hotel", req.lodging + " 숙박", {"모텔":"Motel", "호텔":"Hotel", "숙소":"Lodging"}[req.lodging],
            room, f"방문 조건에 맞는 {req.lodging} 후보를 찾지 못했어요.")
    days = [{"day_index":i, "date":d, "stops":[], "free_day":False, "allocation":"incomplete" if i > 1 else "visits", "checks":[]}
            for i, d in enumerate(dates, 1)]
    days[0].update(stops=stops, route_steps=steps)
    checks = ["공개 자료에 나온 활동 기준이에요. 방문일 영업·주문 가능 여부, 이동 시간과 비용은 확인해 주세요."]
    room_tv = None
    if req.tv and req.lodging:
        requested.append("객실 TV")
        verified = bool(room and "객실 TV" in room.activities)
        if verified:
            matched.append("객실 TV")
        room_tv = {"status":"verified" if verified else "check", "place_id":room.id if room else None,
                   "required":req.tv_required}
    if room:
        checks.append("숙박 요금·빈방·입퇴실 시각을 예약 전에 확인해 주세요.")
        if room_tv:
            checks.append("TV는 객실마다 다를 수 있어요. 예약할 방의 비치 여부를 숙소에 확인해 주세요.")
        for i, day in enumerate(days):
            if i == 0:
                items = ["숙박·수면"]
                if room_tv:
                    items.insert(0, "TV 시청 희망 (해당 객실 재확인)" if room_tv["status"] == "verified"
                                 else "객실 TV 여부 확인 필요")
            else:
                items = ["퇴실"] if i == len(days)-1 else ["다음 밤 숙소 · 연박 여부 확인"]
            day.update(stay={"id":room.id, "items":items}, free_day=False, allocation="stay")
    pending = [v for v in requested if v not in matched]
    summary = f"희망 {len(requested)}개 중 {len(matched)}개의 근거가 있어요."
    if pending:
        summary += " 확인 필요 · " + ", ".join(pending)
    concept = " → ".join(x["label"] for x in steps)
    # 공통 232 양식. 점수는 061의 장소별 비교에만 쓰며 미확인 활동까지 합산한 적합도를 만들지 않는다.
    return {"kind":"sequence", "concept":concept, "date":dates[0], "days":days, "rank":index + 1,
            "stop_ids":[s["place"]["id"] for s in stops], "fixed":[], "timing_status":"conditional",
            "match_kind":"nearby" if pending else "direct", "match_reason":summary, "reasons":[summary],
            "checks":checks, "room_tv":room_tv, "hotel_fit":None,
            "personalization":{"score":None, "components":[], "profile_reason":"", "mood_reason":summary,
                               "positive_coverage":{"requested":requested, "matched":matched}}}


def replan(state, result, dates):
    """조회는 한 번으로 끝낸다. 실제 예보로 방문일이 달라지면 그 날짜의 휴무와 적합도를 다시 검사한다."""
    if not result.get("_pool"):
        return result
    places, facts = result["_pool"]["places"], result["_pool"]["facts"]
    state = {**state, "_pool":result["_pool"]}
    req = Request.model_validate(state["dining"])
    stages, meals, rooms = {}, [], []
    if req.meal or req.drink:
        meals, stages[req.meal or "음주"] = candidates(state, req, places, facts, dates, False)
    if req.lodging:
        rooms, stages[req.lodging] = candidates(state, req, places, facts, dates, True)
    calls = [*result["calls"][:-1], {**result["calls"][-1], "stages":stages}]
    options = []
    # 한 장소를 여러 조합으로 재활용해 3개를 채우지 않는다. 적합도가 같을 때만 두 지점의 거리를 본다.
    size = min(len(meals), len(rooms)) if meals and rooms else len(meals or rooms)
    if req.tv_required and req.lodging and not rooms:
        size = 0
    for i in range(min(size, 3)):
        meal = meals[i][0] if meals else None
        room = None
        if rooms:
            pair = min(rooms, key=lambda r:(scoring.fit_order(r[1]), catalog.separation_km(r[0], meal) if meal else 0))
            rooms.remove(pair)
            room = pair[0]
        option = assemble(req, meal, room, dates, i)
        if state.get("meal_request"):
            option["meal_request"] = scope.menu_summary(state["meal_request"],meal.id if meal else None)
            if meal and state["meal_request"].get("period")=="저녁":
                option["checks"].append("저녁 식사 희망이에요. 방문일 저녁 주문 가능 시각과 호텔까지의 이동은 따로 확인해 주세요.")
        options.append(option)
    intro = " → ".join(v for v in (" 및 ".join(filter(None, [req.meal, "음주" if req.drink else ""])),
                         req.lodging + " 숙박" + ("·객실 TV" if req.tv else "") if req.lodging else "") if v)
    message = intro + " 요청을 확인했어요. "
    if req.lodging and not stages[req.lodging]["eligible"]:
        condition = "객실 TV까지 확인된 " if req.tv_required else ""
        message += f"조건에 맞는 {condition}{req.lodging} 후보가 없어요. 다른 숙소 유형도 살펴볼까요?"
    elif not options:
        message += "해당 활동과 방문 조건을 함께 확인한 곳이 없어요. 다른 메뉴도 살펴볼까요?"
    elif any(s["status"] == "pending" for s in options[0]["days"][0]["route_steps"]):
        message += options[0]["match_reason"] + ". 미확인 활동은 후보와 구분해 두었어요."
    elif req.tv and req.lodging and not stages[req.lodging]["full"]:
        message += "이용할 객실의 TV 여부는 숙소에 문의해 주세요."
    elif req.nearby_stay and req.lodging:
        # 기존 순위의 동점 기준은 직선거리다. 근접성이나 실제 이동 조건을 충족했다고 안내하지 않는다.
        message += "숙소 후보를 찾았어요. 원하신 곳에서 숙소까지의 실제 이동 거리와 시간은 확인하지 못했어요."
    else:
        message += "공개 자료에서 식사·숙박 등 요청한 조건의 근거를 확인했어요." if req.lodging and req.meal else "공개 자료에서 요청한 조건의 근거를 확인했어요."
    return {**result, "status":"ok" if options else "empty", "calls":calls, "dates":dates,
            "options":options, "message":message}


async def lookup(state):
    """관광 MCP에는 장소 종류와 서울 자치구만 전달한다. 장애와 검증을 통과한 빈 응답을 구별한다."""
    filters = catalog.CandidateFilter(kind="place", district=state.get("district"), route=True)
    found = await ranking.fetch_candidates({"public_filter":filters, "scope":"meal_stay", "calls":[]})
    result = {"status":"unavailable", "calls":found["calls"], "notes":list(state["notes"]), "options":[]}
    if found["failure"]:
        return {**result, "message":"식사·숙박 자료를 조회하지 못했어요. 잠시 후 다시 시도해 주세요."}
    try:
        facts = catalog.course_facts()["places"]
    except (OSError, KeyError, ValueError):
        return {**result, "message":"공개 휴무 자료를 확인하지 못했어요. 잠시 후 다시 시도해 주세요."}
    # 144의 장소명 제외는 공개 명칭에 직접 붙은 취소만 허용한다. 발화는 저장하지 않는다.
    turn = state["turn"]
    try:
        _, cancelled = cancelled_places([turn.text, *turn.refinements], found["places"])
    except ValueError as error:
        return {**result, "status":"clarify", "message":str(error)}
    result["_pool"] = {"places":found["places"], "facts":facts, "cancelled":cancelled}
    return replan(state, result, state["dates"])
