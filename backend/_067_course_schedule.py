"""061 핵심 장소, MCP 인근 장소·066 확인 자료, 여행 조건 → 세 안내 화면이 공유할 하루 코스.

[수업 기반] 01_Python/01_basic.py 56~105행의 사전·함수·정렬, 02_module.py의 datetime,
08 LangGraph AI Agent/02 langgraph_conditional_edge.py 95~127행의 일반 함수 분기.
[PnJ 적용] 회원 DB나 외부 서비스 없이 장소 순서·구간·비용과 미확인 이유를 계산한다.
"""

import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from ._053_tourism_mcp import Place, separation_km
from ._061_personalization import (ADMISSION_QUALIFICATION, calendar_conflict, evidence, features,
                                   geographic_match, request_context, site_text)


FREE_MINUTES = 15
BUFFER_MINUTES = 10
NEARBY_KM = 1.2
TRAVEL_MODES = {"walk": "walking", "transit": "transit", "drive": "driving"}
STAY_ALLOWANCE = {"meal": (40, 60), "cafe": (20, 40), "rest": (20, 40),
                  "activity": (40, 70), "anchor": (40, 70)}


def minutes(clock):
    if clock is None:
        return None
    hour, minute = map(int, clock.split(":"))
    return hour * 60 + minute


def clock_text(value):
    if value is None:
        return None
    return f"{value // 60:02}:{value % 60:02}" if value < 1440 else f"다음 날 {(value % 1440) // 60:02}:{value % 60:02}"


def map_query(place):
    return f"{place.lat},{place.lon}" if place.lat is not None and place.lon is not None else "서울 " + place.name_ko


def make_leg(from_id, to_place, mode, facts, places):
    """같은 방향·수단의 경로 응답만 사용한다. 반대 방향이나 다른 수단은 자동 대체하지 않는다."""
    segment = next((leg for leg in facts["legs"] if (leg["from_id"], leg["to_id"], leg["mode"])
                    == (from_id, to_place.id, mode)), None)
    result = {"from_id": from_id, "to_id": to_place.id, "mode": mode, "status": "unknown",
              "min_minutes": None, "max_minutes": None, "basis": "이 방향·이동수단의 경로 소요시간 미확인",
              "source_url": None, "checked_at": None, "directions_url": None}
    if segment:
        result.update(segment)
    origin = places.get(from_id)
    if origin is None and facts.get("origin_place") and facts["origin_place"]["id"] == from_id:
        origin = Place.model_validate(facts["origin_place"])
    if origin is not None:
        params = {"api": "1", "origin": map_query(origin), "destination": map_query(to_place),
                  "travelmode": TRAVEL_MODES[mode]}
        result["directions_url"] = "https://www.google.com/maps/dir/?" + urlencode(params)
    return result


def stay_for(place, detail, role):
    """자료가 있으면 근거와 함께 전달하고, 체류 안내가 없으면 용도별 편성 여유임을 표시한다."""
    if detail.get("stay"):
        return detail["stay"].copy()
    if place.duration_minutes and place.duration_basis:
        return {"min_minutes": place.duration_minutes, "max_minutes": place.duration_minutes,
                "status": "published", "basis": place.duration_basis}
    typ = stop_role(place) if role == "anchor" else role
    low, high = STAY_ALLOWANCE[typ]
    return {"min_minutes": low, "max_minutes": high, "status": "planning_estimate",
            "basis": "공급자 체류 자료 미확인. 방문 성격에 따라 PnJ가 편성한 시간 범위"}


def stop_role(place):
    tags = features(place)
    if "카페" in tags:
        return "cafe"
    if "식사" in tags:
        return "meal"
    if "휴식" in tags:
        return "rest"
    return "activity"


def fee_for(place, detail):
    """원화 1인 기본 이용료만 합산한다. 식음료 주문, 별도 유료 체험과 모르는 요금은 분리한다."""
    if detail.get("fee_won") is not None:
        return detail["fee_won"], detail.get("fee_basis") or "공식 기본 이용료"
    cost = (place.cost or "").replace(",", "").strip()
    if place.cost_verified:
        if cost in {"무료", "무료입장", "0원"}:
            return 0, place.cost
        if re.fullmatch(r"\d+원", cost):
            return int(cost[:-1]), place.cost
    return None, detail.get("fee_basis") or place.cost


def dated_windows(place, detail, day, arrival=None):
    """요일·계절·발권 마감을 구조화한 경우만 계산하며 임시 휴관은 별도 안내로 남긴다."""
    windows = detail.get("opening_windows", []) or [w.model_dump() for w in place.opening_windows]
    if windows:
        if day:
            selected = [w for w in windows if day.weekday() in w["weekdays"] and day.month in w["months"]]
            yesterday = day - timedelta(days=1) if day > date.min else None
            prior = [w for w in windows if yesterday and yesterday.weekday() in w["weekdays"]
                     and yesterday.month in w["months"]]
        else:
            # 여행일 미정이면 모든 정규 영업일이 후보이며, 날짜를 정할 때 운영 여부를 다시 확인한다.
            selected = list({(w["open"], w["close"], w.get("last_entry")): w for w in windows}.values())
            prior = selected.copy()
        # 예를 들어 01시 입장은 전날부터 영업 중인 플로어일 수 있으므로 저녁 개장까지 기다리지 않는다.
        if arrival is not None:
            selected.extend({**w, "previous_evening": True} for w in prior
                            if minutes(w["open"]) > minutes(w["close"]) > arrival)
        return selected
    match = re.fullmatch(r"(\d{1,2}:\d{2})\s*[~–-]\s*(\d{1,2}:\d{2})", (place.hours or "").strip())
    if match and minutes(match[1]) != minutes(match[2]):
        window = {"open": match[1], "close": match[2]}
        if arrival is not None and minutes(match[1]) > minutes(match[2]) > arrival and not place.closed:
            return [{**window, "previous_evening": True}, window]
        return [window]
    return []


def listed_closure(closed, day):
    """복합 문구의 신정·주말 휴무만 읽는다. 자료가 없는 날의 실제 개관 여부는 별개다."""
    new_year = (day.month, day.day) == (1, 1)
    weekend = day.weekday() >= 5
    if not closed or not (new_year or weekend):
        return False
    # [PnJ 적용] 01_basic.py 69~95행의 목록 순회와 일반 함수. 경매·판매처럼
    # 운영 단위마다 다른 항목을 시설 전체의 휴관으로 확대하지 않는다.
    text = re.sub(r"\s+", "", closed)
    common = re.sub(r"^\[휴(?:관|무)일?\]", "", text).split("[", 1)[0]
    for item in re.split(r"[/·]", common):
        label = item.split("※", 1)[0]
        # ‘격주 토요일’은 매주로 확대하지 않는다. 예약 시 영업 가능은 실제 예약과 다르다.
        if weekend and re.fullmatch(r"주말|매주토요일[~,]일요일(?:,월요일)?", label):
            return True
        if not new_year:
            continue
        if re.search(r"(?:^|,)(?:매년)?(?:0?1월0?1일|신정)(?:당일)?(?:휴관|휴무)?$", label):
            return True
        # 관공서의 공휴일에 관한 규정 제2조 제3호. '공휴일이면 정상영업'은
        # 휴무 항목이 아니다. 음력 설날이나 다른 해의 대체공휴일도 추산하지 않는다.
        holiday = label.split("(", 1)[0].rsplit(",", 1)[-1]
        if not re.fullmatch(r"(?:일요일및|일요일을제외한)?(?:법정)?공휴일(?:및임시공휴일)?(?:휴관|휴무)?", holiday):
            continue
        if day.weekday() == 6 and ("일요일제외" in label or "일요일을제외한" in label) and "겹칠경우휴관" not in label:
            continue
        if day.weekday() >= 5 and "주말도운영" in label:
            continue
        return True
    return False


def closed_reason(place, detail, day):
    if day and (day.isoformat() in detail.get("closed_dates", [])
                or day.strftime("%m-%d") in detail.get("closed_month_days", [])):
        return f"{place.name_ko}의 공개 휴관일과 여행 날짜가 겹쳐요."
    # 정기휴관일을 열린 날로 편성하려면 그 날짜의 예외 개관 근거가 있어야 한다.
    open_exception = day is not None and day.isoformat() in detail.get("open_dates", [])
    if day and not open_exception and listed_closure(place.closed, day):
        return f"{place.name_ko}의 공개 휴무 안내와 여행 날짜가 겹쳐요."
    if day and day.weekday() in detail.get("closed_weekdays", []) and not open_exception:
        if detail.get("calendar_exceptions"):
            return f"{place.name_ko}의 정규 휴관일이며 그날의 예외 개관을 확인하지 못했어요."
        return f"{place.name_ko}의 정기휴무일이에요."
    today = datetime.now(timezone(timedelta(hours=9))).date()
    if (place.kind == "event" or not open_exception) and calendar_conflict(
            place, day.isoformat() if day else None, today):
        return f"{place.name_ko}의 휴무일 또는 행사 기간이 여행 날짜와 맞지 않아요."
    return None


def make_stop(place, role, detail, fixed_time):
    stay = stay_for(place, detail, role)
    fee, cost = fee_for(place, detail)
    checks = []
    if detail.get("hours_caveat"):
        checks.append(detail["hours_caveat"])
    if place.reservation:
        checks.append(place.reservation)
    # 공식 좌표가 있으면 키를 보내지 않는 카카오맵 위치 링크를 만든다. 방문자가 누를 때 열린다.
    if place.lat is not None and place.lon is not None:
        map_url = f"https://map.kakao.com/link/map/{place.lat},{place.lon}"
    else:
        map_url = "https://www.google.com/maps/search/?" + urlencode({"api": "1", "query": map_query(place)})
    return {"place": place.model_dump(), "role": role, "stay": stay, "fixed_time": fixed_time,
            "hours": detail.get("hours_text") or place.hours, "cost": cost, "fee_won": fee, "checks": checks,
            "on_site_options": detail.get("on_site_options", []),
            "detail_source_url": detail.get("source_url") or place.operator_url or place.source_url,
            "fee_source_url": detail.get("fee_source_url") or detail.get("source_url") or place.source_url,
            "checked_at": detail.get("checked_at") or place.retrieved_at,
            "map_url": map_url}


def constrain_visit(windows, stay, fixed, earliest, latest):
    """시간 범위의 일부만 들어맞으면 확인사항을 남기고, 최소 체류조차 불가능하면 제외한다."""
    if fixed is not None and earliest is not None and earliest > fixed:
        return None, None, None, [], "가장 일찍 도착해도 고정 시각에 늦어요."
    checks = []
    if fixed is not None:
        if earliest is None or latest is None or latest > fixed:
            checks.append("고정 시각까지 도착 가능한지 이동·대기 시간을 확인해 주세요.")
        earliest = latest = fixed
    if not windows:
        checks.append("해당 날짜의 개방·입장 마감 시각을 일정과 대조할 수 없어요.")
        return earliest, latest, None, checks, None
    for window in sorted(windows, key=lambda w: (not w.get("previous_evening"), minutes(w["open"]))):
        opens, closes = minutes(window["open"]), minutes(window["close"])
        if closes < opens:
            closes += 1440
        admission = minutes(window.get("last_entry")) if window.get("last_entry") else closes
        if admission < opens and closes >= 1440:
            admission += 1440
        if window.get("previous_evening"):
            opens, closes, admission = opens - 1440, closes - 1440, admission - 1440
        if admission < opens or closes <= opens:
            continue
        last_start = min(admission, closes - stay["min_minutes"])
        if fixed is not None and fixed < opens:
            continue
        first = max(earliest, opens) if earliest is not None else None
        if opens > last_start or (first is not None and first > last_start):
            continue
        if first is None:
            checks.append("도착 시각이 정해지면 입장 마감과 체류시간을 다시 확인해 주세요.")
            return first, latest, closes, checks, None
        if first != earliest:
            checks.append("개방 시각까지 기다리는 시간을 반영했어요.")
        last = max(latest, opens) if latest is not None else None
        if last is None or last > last_start or last + stay["max_minutes"] > closes:
            checks.append("예상 범위의 늦은 쪽은 입장 마감 또는 폐장과 겹칠 수 있어요.")
        return first, min(last, last_start) if last is not None else None, closes, checks, None
    return None, None, None, [], "확인한 일반 운영·입장 마감 시간 안에 고정 일정 또는 최소 체류를 넣을 수 없어요."


def travel_day(order, core, options, facts, places):
    """도착·체류·이동의 최소/최대 분을 누적한다. 미확인 구간 뒤에는 확정 시계를 표시하지 않는다."""
    day = date.fromisoformat(options["date"]) if options.get("date") else None
    start = minutes(options.get("start_time"))
    origin = options.get("origin_id")
    mode = options.get("mode") or "walk"
    clock_low = start
    clock_high = start if origin else None
    elapsed_low, elapsed_high = 0, 0
    # 출발지가 없으면 경과 분은 첫 장소부터 센다. 주어진 출발 시각은 도착의 하한으로만 쓸 수 있다.
    absolute_reliable = bool(origin and start is not None)
    stops, legs, checks = [], [], []
    if start is not None and not origin:
        checks.append("출발지가 미정이라 첫 도착 시각과 전체 문전 이동시간을 확인할 수 없어요.")
    if start is None:
        checks.append("출발 시각이 미정이에요. 상대 소요시간에는 개방 전 대기와 실제 대기열이 포함되지 않아요.")
    unknown_origin = not origin and start is not None
    previous_id = origin
    minimum_cost, unknown_costs = 0, 0
    for index, place in enumerate(order):
        detail = facts["places"].get(place.id, {})
        problem = closed_reason(place, detail, day)
        if problem:
            return None, problem
        role = "anchor" if place.id == core.id else stop_role(place)
        fixed_time = options.get("fixed_time") if place.id == options.get("fixed_place_id") else None
        stop = make_stop(place, role, detail, fixed_time)
        if options.get("late_night") and role == "anchor" and features(place) & {"클럽", "자유 댄스", "야간 활동"}:
            # [PnJ 적용] '밤늦게까지'라는 희망에는 일반 체험 두 구간을 잡아 입장·폐장과 다음 날 충돌을
            # 검사한다. 공급자 안내가 있는 경우 그대로 두고 집결만 있는 투어는 종료 시각을 추정하지 않는다.
            if stop["stay"]["status"] == "planning_estimate" and not place.meeting_start:
                low, high = STAY_ALLOWANCE["activity"]
                stop["stay"] = {"min_minutes": 2*low, "max_minutes": 2*high, "status":"planning_estimate",
                                "basis":"오래 즐기고 싶다는 요청에 일반 체험 두 구간을 편성한 예상치예요."}
                stop["checks"].append("밤늦게까지 머물기를 원하셨어요. 실제 입장 가능 시각·마감·체류 제한을 확인해 주세요.")
            if not place.opening_windows and not detail.get("opening_windows"):
                stop["checks"].append("이 날짜의 야간 운영·종료 시각은 회차별로 다시 확인해 주세요.")
        if index:
            allowance = BUFFER_MINUTES + FREE_MINUTES
            elapsed_low += allowance
            elapsed_high = None if elapsed_high is None else elapsed_high + allowance
            clock_low = None if clock_low is None else clock_low + allowance
            clock_high = None if clock_high is None else clock_high + allowance
        if previous_id and previous_id != place.id:
            leg = make_leg(previous_id, place, mode, facts, places)
            legs.append(leg)
            if leg["min_minutes"] is None:
                elapsed_high = clock_high = None
                absolute_reliable = False
                checks.append("이동시간 미확인 구간이 있어 도착·총소요 범위를 확정할 수 없어요.")
            else:
                elapsed_low += leg["min_minutes"]
                elapsed_high = None if elapsed_high is None else elapsed_high + leg["max_minutes"]
                clock_low = None if clock_low is None else clock_low + leg["min_minutes"]
                clock_high = None if clock_high is None else clock_high + leg["max_minutes"]
            if mode != "walk":
                unknown_costs += 1
        windows = dated_windows(place, detail, day, minutes(fixed_time) if fixed_time else clock_low)
        if day and place.opening_windows and not windows:
            return None, f"{place.name_ko}의 확인된 주간 운영표에 해당 방문 시간대가 없어요."
        if day and day.isoformat() in detail.get("open_dates", []):
            stop["checks"].append("이 날짜의 예외 개관을 반영했어요. 특별 운영시간과 입장 마감을 확인해 주세요.")
        old_low, old_high = clock_low, clock_high
        unknown_program_end = bool(place.meeting_start and place.duration_minutes is None)
        if place.meeting_start:
            # 집결 종료는 투어 종료가 아니다. 늦어도 합류할 수 있는지만 검사한다.
            begins, cutoff = minutes(place.meeting_start), minutes(place.last_join)
            if ((clock_low is not None and clock_low > cutoff)
                    or (fixed_time and not begins <= minutes(fixed_time) <= cutoff)):
                return None, f"{place.name_ko}의 공식 집결 가능 시간과 맞지 않아요."
            if clock_low is not None:
                clock_low = max(begins, clock_low)
            if clock_high is not None:
                if clock_high > cutoff:
                    stop["checks"].append("늦게 도착하면 마지막 합류 시각을 넘길 수 있어요.")
                clock_high = max(begins, min(cutoff, clock_high))
            stop["checks"].append(f"공식 집결 {place.meeting_start} · 마지막 합류 {place.last_join}.")
            if unknown_program_end and index + 1 < len(order):
                return None, "프로그램 종료 시각이 미확인이어서 바로 뒤 방문을 연결할 수 없어요."
        clock_low, clock_high, closes, warnings, problem = constrain_visit(
            windows, stop["stay"], minutes(fixed_time), clock_low, clock_high)
        if problem:
            return None, f"{place.name_ko} · {problem}"
        stop["checks"].extend(warnings)
        if windows:
            stop["hours"] = " / ".join(("전날 " if w.get("previous_evening") else "") + w["open"] + "~" +
                                     ("다음 날 " if minutes(w["close"]) < minutes(w["open"]) and not w.get("previous_evening") else "") + w["close"] +
                                     (f" (입장 마감 {w['last_entry']})" if w.get("last_entry") else "")
                                     for w in windows)
            if not day and (detail.get("opening_windows") or place.opening_windows or any(w.get("previous_evening") for w in windows)):
                stop["hours"] = "요일·계절별 구간 · " + stop["hours"]
                stop["checks"].append("날짜 미정으로 여러 정규 운영 구간 중 가능한 시간만 검사했어요. 방문일을 확인해 주세요.")
        if start is not None and origin and old_low is not None:
            elapsed_low = max(elapsed_low, clock_low - start)
            if clock_high is not None and elapsed_high is not None:
                elapsed_high = clock_high - start
        elif fixed_time and old_low is None and (index or origin):
            elapsed_high = None  # 고정 시각은 다음 절대시각만 복구한다. 알 수 없는 대기시간은 추정하지 않는다.
        elif old_low is not None and old_high is not None:
            elapsed_low += clock_low - old_low
            elapsed_high = None if elapsed_high is None else elapsed_high + clock_high - old_high
        if fixed_time:
            absolute_reliable = True
        overnight = closes is not None and closes > 1440
        if absolute_reliable and clock_low is not None and clock_low >= 1440 and not overnight:
            return None, "일정이 다음 날로 넘어가 당일 코스로 편성할 수 없어요."
        low, high = stop["stay"]["min_minutes"], stop["stay"]["max_minutes"]
        if unknown_program_end:
            stop["stay"] = {"min_minutes":None, "max_minutes":None, "status":"unknown",
                            "basis":"운영처가 해당 회차의 종료·체류시간을 공개하지 않았어요."}
            low = high = 0
            stop["checks"].append("투어 종료·귀가 시각은 미확인이에요.")
        stop["arrival"] = {"earliest": clock_text(clock_low) if absolute_reliable else None,
                           "latest": clock_text(clock_high) if absolute_reliable else None,
                           "offset_min": elapsed_low if elapsed_high is not None else None, "offset_max": elapsed_high}
        elapsed_low += low
        elapsed_high = None if elapsed_high is None else elapsed_high + high
        clock_low = None if clock_low is None else clock_low + low
        clock_high = None if clock_high is None else clock_high + high
        if unknown_program_end:
            clock_low = clock_high = elapsed_high = None
            absolute_reliable = False
        if closes is not None and clock_high is not None and clock_high > closes:
            # 늦게 도착하면 체류 여유가 줄어든다. 폐장 후 시각을 정상 출발 시각으로 넘기지 않는다.
            if elapsed_high is not None:
                elapsed_high -= clock_high - closes
            clock_high = closes
        if clock_low is not None and clock_low > 1440 and not overnight:
            return None, "최소 소요시간도 자정을 넘어 당일 방문이 어려워요."
        if clock_high is not None and clock_high > 1440:
            stop["checks"].append("예상 범위의 늦은 쪽은 자정을 넘길 수 있어요.")
        if clock_low is not None and clock_low >= 1440:
            # 다음 일차의 첫 약속과 겹치는지 확인하는 하한이다. 표시용 시각 문자열을 다시 파싱하지 않는다.
            stop["next_day_departure_minute"] = clock_low - 1440
        stop["departure"] = {"earliest": clock_text(clock_low) if absolute_reliable else None,
                             "latest": clock_text(clock_high) if absolute_reliable else None,
                             "offset_min": elapsed_low if elapsed_high is not None else None, "offset_max": elapsed_high}
        if stop["fee_won"] is None:
            unknown_costs += 1
        else:
            minimum_cost += stop["fee_won"]
        if stop_role(place) in {"meal", "cafe"} and stop["fee_won"] is not None:
            unknown_costs += 1  # 입장료가 무료여도 주문 금액이 0원인 것은 아니다.
        stops.append(stop)
        previous_id = place.id
    budget = options.get("budget_won")
    if budget is not None:
        if minimum_cost > budget:
            return None, "일반 방문객 1인의 확인된 기본 이용료 합계가 전체 예산을 초과해요."
        if unknown_costs:
            checks.append("미확인 금액이 있어 전체 예산 이내인지 방문 전에 확인해야 해요.")
    duration = options.get("duration_minutes")
    if duration is not None:
        if elapsed_low > duration:
            return None, "최소 체류·이동·여유 시간을 합해도 사용 가능한 여행 시간을 넘어요."
        if elapsed_high is None or elapsed_high > duration or unknown_origin:
            checks.append("미확인 이동이나 예상 범위의 상한 때문에 희망 여행 시간을 넘길 수 있어요.")
    return {"day_index": 1, "date": options.get("date"), "stops": stops, "legs": legs, "options": [],
            "free_minutes": FREE_MINUTES * (len(stops) - 1), "buffer_minutes": BUFFER_MINUTES * (len(stops) - 1),
            "offset_basis": "출발" if origin else "첫 장소 방문 시작", "elapsed_min_minutes": elapsed_low,
            "elapsed_max_minutes": elapsed_high, "checks": list(dict.fromkeys(checks)),
            "cost": {"known_won": minimum_cost, "unknown_count": unknown_costs}}, None


def course_budget(labels, explicit):
    """입장료 한 건이 아니라 방문 구간의 확인된 합계에도 사용자가 말한 상한을 적용한다."""
    bounds = [] if explicit is None else [explicit]
    for label in labels:
        match = re.fullmatch(r"(\d+)원 (이하|미만)", label)
        if match:
            bounds.append(int(match[1]) - int(match[2] == "미만"))
        if label == "무료":
            bounds.append(0)
    return min(bounds) if bounds else None


def neighbor_allowed(place, detail, ctx, filters, day, fixed, strict=False):
    """같은 권역이더라도 휴무·지역·필수·회피를 검사한다. 검증되지 않은 곁가지는 덧붙이지 않는다."""
    _, required, avoided, _ = ctx
    if closed_reason(place, detail, day) or not geographic_match(place, filters):
        return False
    if strict and ADMISSION_QUALIFICATION.search(place.reservation or ""):
        return False
    if any(term.casefold() in site_text(place) for term in filters.excluded_terms):
        return False
    tags = features(place)
    for label in required:
        if re.fullmatch(r"\d+원 (이하|미만)", label):
            continue  # 전체 코스 예산은 travel_day에서 검사한다.
        state = evidence(place, tags, label, day=day.isoformat() if day else None)
        if label == "무료" and detail.get("fee_won") is not None:
            state = detail["fee_won"] == 0
        if state is False or (state is None and (strict or not fixed)):
            return False
    for label in avoided:
        state = evidence(place, tags, label, avoidance=True)
        if state is True or (state is None and (strict or not fixed)):
            return False
    return True


def build_course(anchor, nearby, facts, options, mind, filters):
    """개인화 핵심을 보존하면서 검증 가능한 보완 방문만 연결한다. 최대 두 곳의 경로를 차례로 검사한다."""
    core = Place.model_validate(anchor["place"])
    places = {p.id: p for p in (Place.model_validate(row) for row in nearby)}
    places[core.id] = core
    options = dict(options)
    options["date"] = options.get("date") or filters.day
    day = date.fromisoformat(options["date"]) if options["date"] else None
    ctx = request_context(mind, filters)
    desired, required, _, preferences = ctx
    options["budget_won"] = course_budget(required, options.get("budget_won"))
    fixed_id = options.get("fixed_place_id")
    requested_ids = list(dict.fromkeys(options.get("requested_stop_ids") or []))
    if requested_ids and core.id not in requested_ids:
        return None, "명시한 장소를 핵심에 포함하는 코스가 필요해요."
    mandatory = set(requested_ids) | {core.id}
    if fixed_id:
        mandatory.add(fixed_id)
    if len(mandatory) > 2:
        return None, "지금은 한 코스에 최대 두 곳을 연결해요. 지정 장소와 고정 약속을 모두 담으려면 방문 수를 조정해 주세요."
    other_id = next(iter(mandatory - {core.id}), None)
    if other_id and options.get("single_stop"):
        return None, "한 곳만 방문하는 조건과 서로 다른 지정 장소 또는 고정 약속이 겹쳐요."
    distances = {}
    adjacent = []
    for place in places.values():
        if place.id == core.id:
            continue
        distance = separation_km(core, place)
        distance_confirmed = distance <= NEARBY_KM
        linked = any({leg["from_id"], leg["to_id"]} == {core.id, place.id} and leg["mode"] == "walk"
                     and leg["max_minutes"] <= 25 for leg in facts["legs"])
        if not distance_confirmed and not linked:
            continue
        detail = facts["places"].get(place.id, {})
        if neighbor_allowed(place, detail, ctx, filters, day, place.id == other_id,
                            strict=options.get("strict_conditions", False)):
            distances[place.id] = distance
            adjacent.append(place)
    if other_id and other_id not in distances:
        return None, "지정·고정 장소가 핵심과 인접하며 여행 조건에 맞는지 확인할 수 없어 이 코스를 구성하지 않았어요."
    criteria = set(desired) | set(preferences)
    missing = {goal for goal in criteria if evidence(core, features(core), goal) is not True}

    def sort_key(place):
        tags = features(place)
        extra = sum(evidence(place, tags, goal) is True for goal in missing)
        leg = make_leg(core.id, place, options.get("mode") or "walk", facts, places)
        return (-extra, leg["status"] == "unknown", stop_role(place) not in {"cafe", "meal", "rest"},
                distances[place.id], place.id)

    adjacent.sort(key=sort_key)
    # 직접 지정한 단일 체험, 짧은 여행은 핵심 하나로 유지한다. 여러 희망이면 아직 충족 못 한 활동을 연결한다.
    brief = options.get("duration_minutes") is not None and options["duration_minutes"] <= 60
    single = options.get("single_stop") or brief or (len(desired) == 1 and not missing and
                                                     desired[0] in {"춤", "클럽", "등산", "독서 모임", "공연 관람"})
    surroundings = []
    if not single and not other_id:
        leisure = {"산책", "휴식", "독서", "전시", "역사", "박물관 탐방", "전통문화", "미술 감상", "카페", "식사"}
        core_tags = features(core)
        for place in adjacent:
            tags = features(place)
            meets_goal = any(evidence(place, tags, goal) is True for goal in missing)
            public_pair = any(leg["from_id"] == core.id and leg["to_id"] == place.id and leg["mode"] == "walk"
                              for leg in facts["legs"])
            complementary = bool(core_tags & leisure and tags & leisure and (tags & leisure) - core_tags)
            # 같은 건물의 무관한 체험, 유사도만 높은 장소, 목표와 관계없는 문화시설을 붙이지 않는다.
            if meets_goal or (complementary and (public_pair or stop_role(place) in {"meal", "cafe", "rest"})):
                surroundings.append(place)
    if other_id:
        if options.get("ordered_stops") and len(requested_ids) == 2:
            orders = [[places[ident] for ident in requested_ids]]
        else:
            orders = [[core, places[other_id]], [places[other_id], core]]
    else:
        orders = []
        orders.extend([core, p] for p in surroundings)
        orders.append([core])
        if options.get("activity_order"):
            # 순서가 필요한 경우 역방향도 후보로 넣되 이동 정보는 travel_day에서 새 방향으로 다시 확인한다.
            orders.extend([p, core] for p in surroundings)
    problems = []
    for order in orders:
        if sequence := options.get("activity_order"):
            if len(order) != len(sequence) or any(
                    evidence(p, features(p), label, day=options["date"]) is not True
                    for p, label in zip(order, sequence)):
                problems.append("말씀하신 순서대로 방문할 수 있는 코스를 찾지 못했어요.")
                continue
        # ‘유지하고 추가’한 두 희망은 전체 경로에 실제 근거가 있어야 한다. 단일 희망의 근접 대안은 유지한다.
        linked = options.get("linked_activities", [])
        if linked and any(
                not any(evidence(p, features(p), label, day=options["date"]) is True for p in order)
                for label in linked):
            problems.append("유지할 활동과 추가한 활동을 함께 할 수 있는 경로를 확인하지 못했어요.")
            continue
        trip, problem = travel_day(order, core, options, facts, places)
        if problem:
            problems.append(problem)
            continue
        extra_visit = len(order) > 1 and not other_id
        if (options.get("strict_conditions") or extra_visit) and options["budget_won"] is not None and trip["cost"]["unknown_count"]:
            problems.append("전체 비용을 확인할 수 없어 예산 상한에 맞는 코스로 제안하기 어려워요.")
            continue
        # 자동으로 추가한 장소 때문에 명시적 예산/시간을 지킬지 모르게 되는 경우 더 짧은 코스를 먼저 검토한다.
        if extra_visit:
            limit = options.get("duration_minutes")
            if limit is not None and (trip["elapsed_max_minutes"] is None or trip["elapsed_max_minutes"] > limit):
                problems.append("주변 방문까지 포함한 전체 소요시간이 희망 시간 내에 들어오는지 확인할 수 없어요.")
                continue
        break
    else:
        return None, problems[0] if problems else "사용자의 조건을 만족하는 일정이 없어요."

    stop_ids = [p.id for p in order]
    # [PnJ 적용] 245가 사용자가 정한 방문·시간·이동수단과 자동으로 붙인 보조 방문을 구분한다.
    # 부분 수정 시에도 같은 권역·제약을 통과한 후보만 사용한다. 원문과 좌표 검색어는 저장하지 않는다.
    trip["_edit_scope"] = {"ids":sorted(p.id for p in adjacent), "required":sorted(required),
                           "avoided":sorted(ctx[2]), "budget":options["budget_won"],
                           "fixed_ids":sorted(mandatory), "food_check":"식품 확인" in getattr(mind, "stay_tags", [])}
    trip["mode"] = options.get("mode") or "walk"
    trip["duration_minutes"] = options.get("duration_minutes")
    for stop, place in zip(trip["stops"], order):
        stop["required"] = bool(place.id in mandatory or linked or options.get("activity_order")
                                or any(evidence(place, features(place), goal) is True for goal in missing))
    multi = len(order) > 1
    if other_id:
        # 명시적으로 지정한 약속은 생략하지 않는다. 미확인 조건도 해당 방문에 표시한다.
        selected = places[other_id]
        tags = features(selected)
        if any(evidence(selected, tags, label, day=options["date"]) is None for label in required) or any(
                evidence(selected, tags, label, avoidance=True) is None for label in ctx[2]):
            trip["checks"].append("지정·고정 장소에서 필수·회피 조건을 충족하는지 별도 확인이 필요해요.")
    for p in adjacent:
        if p.id in stop_ids or stop_role(p) not in {"meal", "cafe", "rest"}:
            continue
        if options["budget_won"] is not None:
            fee, _ = fee_for(p, facts["places"].get(p.id, {}))
            if (fee is None or stop_role(p) in {"meal", "cafe"}
                    or trip["cost"]["known_won"] + fee > options["budget_won"]):
                continue
        trip["options"].append(p.model_dump())
        if len(trip["options"]) == 3:
            break
    if required or ctx[2] or options["budget_won"] is not None:
        # 부속 카페 등의 존재는 확인했지만 시설 안의 개별 활동까지 동일한 회피·필수 조건으로 보증할 수 없다.
        for stop in trip["stops"]:
            stop["on_site_options"] = []
    reasons = [s for s in anchor.get("reasons", []) if not (filters.terms and s.startswith("요청한 "))]
    reasons.extend(anchor.get("profile_reasons", []))
    if multi:
        reasons.append("두 장소의 활동 근거와 위치를 확인해 같은 권역의 방문으로 묶었어요.")
    elif problems:
        reasons.append("주변 방문을 덧붙이면 조건을 맞추기 어려워 핵심 장소에 머물도록 구성했어요.")
    # 066 보완 자료에서 해결된 항목은 이전 단일 후보의 미확인 안내와 함께 표시하지 않는다.
    core_stop = next(s for s in trip["stops"] if s["role"] == "anchor")
    anchor_checks = [c for c in anchor.get("checks", []) if not (
        (c == "이용요금이 확인되지 않았어요." and core_stop["fee_won"] is not None)
        or (c == "운영시간이 확인되지 않았어요." and core_stop["hours"]))]
    checks = list(dict.fromkeys([*trip["checks"], *anchor_checks]))
    for stop in trip["stops"]:
        admission = stop["place"].get("reservation")
        if admission and admission not in checks:
            checks.append(admission)
    if fixed_id:
        checks.append("고정 시각은 이용자가 입력한 약속이에요. 예약 성립·입장 자격은 운영처에서 확인해 주세요.")
    kind = "multi_stop" if multi else "single_place"
    concept = anchor.get("concept") or core.name_ko
    if multi:
        route_name = order[0].name_ko + "에서 " + order[1].name_ko + "까지"
        concept = (concept.removesuffix(" 중심의 한 장소 방문") + " · " + route_name
                   if concept.endswith(" 중심의 한 장소 방문") else route_name)
    return {"kind": kind, "concept": concept, "reasons": reasons, "stop_ids": stop_ids,
            "date": options["date"], "start_time": options.get("start_time"), "origin_id": options.get("origin_id"),
            "days": [trip], "checks": checks, "timing_status": "conditional" if (
                any(stop["checks"] for stop in trip["stops"]) or trip["checks"] or anchor.get("conditional")
                or not day or trip["elapsed_max_minutes"] is None) else "estimated",
            "cost": trip["cost"], "fixed": [{"place_id": fixed_id, "time": options["fixed_time"]}] if fixed_id else []}, None
