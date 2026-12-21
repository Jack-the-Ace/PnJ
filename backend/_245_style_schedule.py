"""선택한 여행 후보와 여행 스타일 → 실제 방문·구간별 이동·잔여 시간의 새로운 일정.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합·목록, 08 LangGraph AI Agent의
02 langgraph_conditional_edge.py 94~110행 분기, 09 MCP 연동/01 github_mcp_client.py 84~98행의 도구 결과 확인.
[PnJ 적용] 회원 DB와 외부 서비스 호출 없이 067·241이 조회한 공개 근거와 예약을 다시 대조한다.
"""

from copy import deepcopy
from datetime import date, timedelta
from itertools import combinations
from math import ceil, isfinite
from types import SimpleNamespace

from . import _053_tourism_mcp as catalog
from . import _067_course_schedule as schedule

# 선택 방문의 체류시간 예산 비율. 짧아도 고정한 활동은 예산 차감 전에 먼저 확보한다.
# 개수 제한 없이 P는 긴 공백, 균형형은 보조 식사·체험과 여백, J는 실행 가능한 방문을 우선한다.
DENSITY = {"P": 0, "P&J": .5, "J": 1}
IMPORTANCE = {"meal": 4, "activity": 3, "rest": 2, "cafe": 1}
DAY = 1440
SUM_KEYS = ("places", "visit_min", "travel_min", "travel_m", "straight_m", "wait_min", "buffer_min",
            "rest_min", "free_min", "window_min", "known_travel_min", "known_travel_m", "known_free_min")


def minute(value):
    if value is None or isinstance(value, int):
        return value
    return schedule.minutes(value.removeprefix("다음 날 ")) + DAY * value.startswith("다음 날 ")


def clock(t):
    return schedule.clock_text(t % DAY) if t is not None else None


def interval(slot):
    start, end = minute(slot.get("from")), minute(slot.get("to"))
    if start is not None and end is not None:
        if slot.get("next_day") and slot.get("start_date") == slot.get("end_date") and start < end and start < 360:
            start += DAY
        if end < start:
            end += DAY
    return start, end


def timed(day, status, label, start, end, **other):
    row = dict(status=status, label=label, **other)
    row.update({"from": clock(start), "to": clock(end), "minutes": end-start if None not in (start, end) else None,
                "next_day": end is not None and end >= DAY})
    if day.get("date"):
        for field, t in (("start_date", start), ("end_date", end)):
            if t is not None:
                row[field] = (date.fromisoformat(day["date"]) + timedelta(days=t//DAY)).isoformat()
    return row


def point(p):
    return SimpleNamespace(id=p["id"], lat=p.get("lat"), lon=p.get("lon"), name_ko=p.get("name_ko", p["id"]))


def check_place(row, places):
    """추천과 편집이 모두 퇴실 수속을 경유한다. 숙소 미정이면 두 이동 시간도 미정이다."""
    place = places.get(row.get("place_id"))
    if place is None and row.get("label") == "호텔 체크아웃":
        return {"id":None,"name_ko":"퇴실할 숙소"}
    return place


def route(a, b, mode, facts):
    """066과 067의 단방향 근거를 먼저 찾는다. 직선거리는 경로 거리로 표시하지 않는다."""
    if a["id"] is None or b["id"] is None:
        # 퇴실할 방이 미정인 경우 조깅 → 식당을 직통으로 계산하면 숙소 복귀가 사라진다.
        return dict(from_id=a["id"],to_id=b["id"],mode=mode,status="unknown",distance_m=None,
                    straight_m=None,travel_min=None,min_minutes=None,max_minutes=None,
                    basis="숙소가 정해져야 체크아웃 전후의 이동을 계산할 수 있어요.",directions_url=None)
    src, dst = point(a), point(b)
    result = schedule.make_leg(src.id, dst, mode, facts, {src.id: src})
    km = catalog.separation_km(src, dst)
    distance = round(km * 1000) if isfinite(km) else None
    result.update(straight_m=distance, travel_min=result.get("travel_min") or result.get("max_minutes"))
    result.setdefault("distance_m", None)
    if result["travel_min"] is not None:
        if result["status"] == "unknown":
            result.update(status="route_estimate", basis="제공된 같은 방향·수단의 경로 자료")
    elif mode == "walk" and distance is not None and distance > 0 and not result.get("unavailable"):
        # 공급자 관측치가 아닌 보행 편성 가정. 도로·횡단 우회 여유 35%와 분당 65m를 공개한다.
        # 대중교통 배차·심야 운행·차량 정체를 직선거리로 짐작하지 않는다.
        result.update(status="planning_estimate", travel_min=ceil(distance * 1.35 / 65),
                      basis="보행 편성 추정 · 직선거리 × 1.35 ÷ 분당 65m. 실제 경로·통행 여부는 확인해 주세요.")
    return result


def bounds(day, p, detail, duration, start, end, fixed):
    """입장 마감과 종료 한계를 구별한다. 분리 영업의 두 구간 사이를 관통하지 않는다."""
    chosen = date.fromisoformat(day["date"]) if day.get("date") else None
    windows = detail.get("opening_windows") or p.get("opening_windows") or []
    record = SimpleNamespace(hours=p.get("hours"), closed=p.get("closed"), opening_windows=[])
    if chosen:
        if chosen.isoformat() in detail.get("closed_dates", []) or chosen.strftime("%m-%d") in detail.get("closed_month_days", []):
            return [], True
        if chosen.weekday() in detail.get("closed_weekdays", []) and chosen.isoformat() not in detail.get("open_dates", []):
            return [], True
    structured = [{**{"weekdays":range(7), "months":range(1,13)}, **w} for w in windows]
    items = schedule.dated_windows(record, {"opening_windows":structured}, chosen, start)
    if structured and not items:
        return [], True
    intervals = []
    for w in items or [{}]:
        lo = minute(w.get("open")) if w else start
        hi = minute(w.get("close")) if w else end
        cutoff = minute(w.get("last_entry"))
        if hi < lo:
            hi += DAY
            if cutoff is not None and cutoff < lo:
                cutoff += DAY
        if w.get("previous_evening"):
            lo, hi = lo-DAY, hi-DAY
            if cutoff is not None:
                cutoff -= DAY
        a = max(lo, start)
        b = min(end-duration, hi-duration, cutoff if cutoff is not None else hi)
        if p.get("meeting_start"):
            a = max(a, minute(p["meeting_start"]))
            b = min(b, minute(p.get("last_join") or p["meeting_start"]))
        if fixed is not None:
            a, b = max(a, fixed), min(b, fixed)
        if a <= b:
            intervals.append((a,b))
    return sorted(intervals), bool(items and chosen)


def as_node(stop, slot, fixed, detail, hotel_id):
    p, stay = stop["place"], stop.get("stay") or {}
    a, b = interval(slot)
    exact = minute(stop.get("fixed_time") or fixed.get(p["id"]))
    if slot.get("fixed"):
        exact = a
    elif exact is None and slot.get("edit_minute") is not None:
        # 266이 준비시간·주문 마감까지 대조한 시각을 다른 스타일에서도 지킨다.
        # 실제 예약으로 표시하지 않으므로 나중에 다시 수정할 수 있다.
        exact = slot["edit_minute"]
    # 241의 시간은 편성 제안이며, 고정한 시간과 공급자의 체류 정보가 있으면 먼저 사용한다.
    explicit = stop.get("duration_min") or slot.get("duration_min")
    published = p.get("duration_minutes") if p.get("duration_basis") else None
    for s in (detail.get("stay") or {}, stay):
        if s.get("max_minutes") and s.get("status") not in ("planning_estimate", "unknown"):
            published = s["max_minutes"]
            break
    duration = explicit or published or (b-a if a is not None and b is not None else None) or stay.get("max_minutes")
    basis = ("지정한 체류시간" if explicit else
             ((detail.get("stay") or {}).get("basis") or p.get("duration_basis") or stay.get("basis")) if published else
             "편성을 위한 제안 시간 · 평균 이용시간 미확인" if a is not None else stay.get("basis"))
    role = stop.get("role", "activity")
    required = (slot.get("required") or stop.get("required") or stop.get("reserved") or role == "anchor" or
                exact is not None or hotel_id == p["id"] or slot.get("label") == "호텔 체크인")
    priority = slot.get("priority",stop.get("priority"))
    importance = (10 / max(1,priority)) if priority else IMPORTANCE.get(role, 2)
    return dict(place=p, stop=stop, slot=slot, duration=duration, basis=basis, exact=exact,
                preferred=a, required=bool(required), importance=importance,
                label=slot.get("label") or p.get("name_ko", p["id"]), detail=detail)


def price(stops):
    return {"known_won":sum(s.get("fee_won") or 0 for s in stops),
            "unknown_count":sum(s.get("fee_won") is None or s.get("role") in ("meal","cafe") for s in stops)}


def spans(day, start, end):
    """고정한 자유시간도 이동으로 침범하지 않도록 편성 단계에서 보호한다."""
    blocked = []
    for item in day.get("fixed_free", []):
        a,b = interval(item)
        if a is not None and b is not None and a < end and start < b:
            blocked.append((max(start,a), min(end,b)))
    return sorted(blocked)


def subtract(ranges, blocks, before, duration):
    """방문 전 이동+완충+필수 대기부터 방문 종료까지 고정 자유시간을 침범하지 않는다."""
    for a,b in blocks:
        ranges = [(x,y) for lo,hi in ranges
                  for x,y in ((lo,min(hi,a-duration)),(max(lo,b+before),hi)) if x <= y]
    return ranges


def allocate(day, nodes, start, end, origin, mode, facts, buffer, style):
    """역방향으로 다음 약속까지의 최종 출발 한계를 구하고, 정방향으로 무리 없는 시각을 고른다."""
    blocks = spans(day,start,end)
    prev, cursor = origin, start
    for index,item in enumerate(nodes):
        p = item["place"]
        leg = route(prev, p, mode, facts) if p and prev and p["id"] != prev["id"] else None
        item["leg"] = leg
        item["buffer"] = buffer if leg else 0
        # 266에서 한 이동 구간에 방문을 끼우면 원래 완충은 뒤 구간에 남는다.
        # 스타일 전환으로 앞뒤 장소가 달라지면 일반 이동과 똑같이 다시 계산한다.
        shared = item["slot"].get("shared_transfer")
        if leg and shared and index+1<len(nodes):
            following = nodes[index+1]["place"]
            if (following and p["id"]!=following["id"] and
                    shared==[prev["id"],following["id"]]):
                item["buffer"] = 0
        item["wait"] = item["slot"].get("wait_min") or 0
        # 미확인 구간은 여기서 도착 가능한 '하한'만 검사하고 잔여분은 자유시간으로 내보내지 않는다.
        minimum = leg["travel_min"] if leg and leg["travel_min"] is not None else 0
        item["before"] = minimum + item["buffer"] + item["wait"]
        duration = item["duration"]
        candidates, checked = bounds(day, p or {}, item["detail"], duration, start, end, item["exact"])
        item["checked"] = checked
        item["ranges"] = subtract(candidates, blocks, item["before"], duration)
        shortest = cursor+item["before"]
        earliest = next((max(a,shortest) for a,b in item["ranges"] if b >= shortest), None)
        if earliest is None:
            source = prev.get("name_ko", prev["id"]) if prev else "일정 시작"
            target = p.get("name_ko", p["id"]) if p else item["label"]
            at = item["exact"] if item["exact"] is not None else item["preferred"]
            info = f" {clock(at)}" if at is not None else ""
            return (f"{source} {clock(cursor)} 이후 {target}{info} 방문에 이동·체류와 입장시간을 맞추기 어려워요. "
                    "출발·방문 시각이나 고정 휴식 구간을 조정해 주세요.")
        cursor = earliest+duration
        if p:
            prev = p
    deadline = end
    for item in reversed(nodes):
        last = deadline-item["duration"]
        item["latest"] = next(min(b,last) for a,b in reversed(item["ranges"]) if a <= last)
        deadline = item["latest"]-item["before"]
    cursor = start
    for item in nodes:
        earliest = cursor+item["before"]
        choices = [(max(earliest,a),min(b,item["latest"])) for a,b in item["ranges"]
                   if b >= earliest and a <= item["latest"]]
        target = item["preferred"]
        if target is None:
            target = earliest
        # 시간대 의미가 없는 이동·보조 방문은 P에서 앞쪽에 붙여 자투리 시간을 모은다.
        # 시간대를 요청한 식사·숙박과 대표 체험, 예약은 옮기지 않는다.
        if (style == "P" and item["slot"].get("flexible_time") and
                not item["slot"].get("fixed") and item["exact"] is None):
            target = earliest
        # 제안 시각을 가능한 한 존중한다. J는 큰 공백을 전후 이동 가능 시간 안에서 나눈다.
        if style == "J" and item["exact"] is None and item["preferred"] is not None and item is not nodes[0]:
            target = round((target + (choices[0][0]+item["latest"])/2)/2)
        item["begin"] = min((max(a,min(target,b)) for a,b in choices),key=lambda t:abs(target-t))
        cursor = item["begin"]+item["duration"]
    return None


def summary(rows, keys=SUM_KEYS):
    result = {}
    for key in (*keys, "longest_free_min", "known_longest_free_min"):
        values = [r.get(key) for r in rows]
        result[key] = None if None in values else (max(values,default=0) if "longest" in key else sum(values))
    result["notes"] = list(dict.fromkeys(s for r in rows for s in r["notes"]))
    result["status"] = next((s for s in ("conflict","unknown","estimated","confirmed")
                             if any(r["status"] == s for r in rows)), "unknown")
    return result


def measures(slots, legs, places, window, notes):
    """미확인 경로나 체류는 '0분'이 아니다. 알려진 구간의 부분합은 별도 필드로 남긴다."""
    def minutes(kind):
        return sum(s["minutes"] for s in slots if s["status"] == kind and s.get("minutes") is not None)

    def total(field):
        vals = [leg.get(field) for leg in legs]
        return None if None in vals else sum(vals)

    travel = total("travel_min")
    if travel is None:
        notes.append("이동시간 미확인 구간이 있어 남는 시간을 확정하지 않았어요. 출발 전에 경로를 확인해 주세요.")
    if any(s["status"] == "visit" and not s.get("hours_checked") for s in slots):
        notes.append("운영·입장 시각이 미확인인 방문지가 있어요. 실제 방문 전 확인해 주세요.")
    if any(leg["status"] == "planning_estimate" for leg in legs):
        notes.append("보행 시간은 직선거리의 1.35배를 분당 65m로 걷는다고 가정했어요. 실측 경로가 아니에요.")
    free = minutes("free")
    longest = max((s["minutes"] for s in slots if s["status"] == "free"),default=0)
    return dict(places=places, visit_min=minutes("visit"), window_min=window, travel_m=total("distance_m"),
                travel_min=travel, straight_m=total("straight_m"), buffer_min=minutes("buffer"),
                wait_min=minutes("wait"), rest_min=minutes("rest"), known_free_min=free,
                known_longest_free_min=longest, known_travel_min=minutes("travel"),
                known_travel_m=sum(leg["distance_m"] for leg in legs if leg.get("distance_m") is not None),
                free_min=free if travel is not None else None,
                longest_free_min=longest if travel is not None else None,
                status="estimated" if travel is not None else "unknown", notes=list(dict.fromkeys(notes)))


def timeline(day, nodes, start, end, hotel, mode, facts, buffer, notes, return_limit):
    slots, legs, stops = [], [], []
    cursor = start

    def gap(until, target="", uncertain=False):
        if until <= cursor:
            return
        if uncertain:
            slots.append(timed(day, "check", "이동 가능 시간 확인", cursor, until, label_en="Check travel time",
                               reason="경로 소요시간 미확인 · 이 간격은 자유시간에 넣지 않았어요.",
                               reason_en="The journey time is unknown. This gap is not counted as free time."))
        else:
            reason = f"이 근처에서 자유롭게 보내다가 {clock(until)}까지 출발해 주세요. 다음 일정은 {target} 방문이에요." if target else "남은 시간을 편하게 보내세요."
            locked = [(a,b) for a,b in spans(day,start,end) if cursor <= a < b <= until]
            en = f"Stay nearby until {clock(until)}."
            if locked:
                held = ", ".join(f"{clock(a)}–{clock(b)}" for a,b in locked)
                reason += f" 요청하신 {held}도 비워 두었어요."
                en += f" Includes your reserved free time at {held}."
            slots.append(timed(day, "free", "자유시간", cursor, until, label_en="Free time",
                               reason=reason, reason_en=en, fixed=bool(locked)))

    def transfer(leg, allowance, target):
        nonlocal cursor
        if not leg:
            return
        legs.append(leg)
        amount = leg["travel_min"]
        finish = cursor + amount if amount is not None else None
        slots.append(timed(day, "travel", target + " 이동", cursor if finish is not None else None, finish,
                           label_en="Travel to " + target, leg=leg, reason=leg["basis"]))
        if finish is not None:
            cursor = finish
        if allowance:
            slots.append(timed(day, "buffer", "이동 완충", cursor, cursor+allowance, label_en="Transfer buffer"))
            cursor += allowance

    for item in nodes:
        slot, p, begin = item["slot"], item["place"], item["begin"]
        target = p.get("name_ko", p["id"]) if p else item["label"]
        leg = item["leg"]
        depart = begin-item["before"]
        gap(depart, target, leg and leg["travel_min"] is None)
        cursor = depart
        transfer(leg,item["buffer"],target)
        if item["wait"]:
            slots.append(timed(day, "wait", "필수 대기", cursor, begin, label_en="Required wait"))
        cursor = begin+item["duration"]
        kind = slot.get("status","visit")
        out = {**slot, **timed(day,kind,item["label"],begin,cursor)}
        if kind == "visit":
            stop = item["stop"]
            for field in ("arrival","departure","next_day_departure_minute","start_offset","end_offset"):
                stop.pop(field,None)
            stops.append(stop)
            out.update(id=p["id"], required=item["required"], basis=item["basis"], hours_checked=item["checked"],
                       km=round(leg["straight_m"]/1000,2) if leg and leg.get("straight_m") is not None else None)
        elif kind == "check":
            # 퇴실은 숙소 재방문으로 중복 집계하지 않고 필수 수속 시간으로 센다.
            out.update(status="wait", fixed=True)
        slots.append(out)
    finish = end
    back = None
    if hotel and stops and stops[-1]["place"]["id"] != hotel["id"]:
        # 야간 방문일의 마지막 귀환은 다음 날 방문으로 중복 계산하지 않는다.
        back = route(stops[-1]["place"],hotel,mode,facts)
        back["return"] = True
        if return_limit is not None and back["travel_min"] is not None:
            finish = return_limit-back["travel_min"]-buffer
            if cursor > finish:
                return "마지막 방문 후 숙소로 돌아갈 시간이 부족해요. 종료 시각을 조정해 주세요."
            # 마지막 숙소 복귀도 하나의 이동이다. 방문 사이만 검사하면 고정한 여유를
            # 심야 이동으로 덮을 수 있으므로 이 조합을 제외하고 다음 조합을 비교한다.
            if spans(day, finish, return_limit):
                return "숙소로 돌아가는 이동과 비워 둔 시간이 겹쳐요. 귀환 시각이나 자유시간을 조정해 주세요."
    elif return_limit is not None and hotel:
        finish = return_limit
    gap(finish)
    cursor = finish
    if back:
        transfer(back,buffer,hotel["name_ko"])
        notes.append("마지막 숙소 복귀까지 포함해요. 심야 통행·교통편과 재입실 가능 여부는 확인해 주세요.")
    cost = day.get("cost") if len(day.get("stops",[])) == len(stops) else None
    extras = dict(optional_stops=[], slots=slots, stops=stops, legs=legs, cost=cost or price(stops))
    metrics = measures(slots, legs, len({s["place"]["id"] for s in stops}), cursor-start, notes)
    metrics.update(start=clock(start), end=clock(cursor), activity_window_min=finish-start,
                   return_min=cursor-finish if not back or back["travel_min"] is not None else None)
    if back and back["travel_min"] is None:
        metrics.update(end=None, window_min=None)
    extras.update(mode_summary=metrics, free_minutes=metrics["free_min"], buffer_minutes=metrics["buffer_min"],
                  elapsed_min_minutes=cursor-start if metrics["travel_min"] is not None else None,
                  elapsed_max_minutes=cursor-start if metrics["travel_min"] is not None else None)
    return extras


def unchanged(day, message, status="unknown"):
    # 전용 코스와 기존 저장본은 근거가 없으면 방문을 임의로 제거하지 않는다.
    day["mode_summary"] = {**dict.fromkeys(SUM_KEYS), "status":status, "notes":[message],
                           "places":len(day.get("stops",[])), "longest_free_min":None,
                           "known_longest_free_min":None}
    day["optional_stops"] = []


def proposal(day, visits, start, origin, mode, facts, buffer):
    """067 당일 여행의 시각 미정 요청. 영업·이동 자료로 같은 원안의 공통 제안 범위만 구한다."""
    if not day.get("date") or len(visits) < 2 or all(v["required"] for v in visits):
        return None
    test = [dict(v) for v in visits]
    if allocate(day,test,start or 0,DAY,origin,mode,facts,buffer,"J"):
        return None
    if not all(v["checked"] for v in test) or any(v["leg"] and v["leg"]["travel_min"] is None for v in test):
        return None
    a = start if start is not None else test[0]["begin"] - test[0]["before"]
    b = test[-1]["begin"] + test[-1]["duration"]
    if day.get("duration_minutes"):
        b = min(DAY, a + day["duration_minutes"])
    return a,b


def day_plan(day, course, style, facts, places, buffer, previous):
    stops = day.get("stops",[])
    if day.get("free_day") and day.get("allocation") == "requested":
        unchanged(day,"직접 비워 둔 날이에요. 사용 가능한 시간 범위는 정해지지 않았어요.")
        return
    if day.get("route_steps") or day.get("stay") or not stops:
        unchanged(day,"순서가 정해졌거나 방문 근거가 부족해 기존 일정을 유지해요. 여유 시간은 미산정이에요.")
        return
    hotel_id = (day.get("lodging_request") or {}).get("place_id")
    fixed = {r["place_id"]:r["time"] for r in course.get("fixed",[]) if r.get("time")}
    rows = day.get("slots") or []
    if not rows and any("required" not in s for s in stops):
        unchanged(day, "이전 일정의 필수·선택 구분이 없어 방문을 그대로 유지해요.")
        return
    # 같은 지점에 다시 들러도 앞 방문의 시간·예약·방문 ID를 뒷 방문으로 덮지 않는다.
    by_id = {}
    for stop in stops:
        by_id.setdefault(stop["place"]["id"],[]).append(stop)
    nodes, extra = [], []
    for s in rows or [{"status":"visit", "id":stop["place"]["id"]} for stop in stops]:
        key = s.get("id")
        if s["status"] == "visit" and by_id.get(key):
            node = as_node(by_id[key].pop(0),s,fixed,facts.get("places",{}).get(key,{}),hotel_id)
            if not node["duration"]:
                unchanged(day,"체류시간을 확인할 수 없어 임의로 줄이거나 다른 방문을 더하지 않았어요.")
                return
            nodes.append(node)
        elif s["status"] in ("wait","rest","check") and (s.get("from") and s.get("to") or s.get("label") == "쉬어 가기"):
            at, until = interval(s)
            p = check_place(s, places)
            nodes.append(dict(slot=s,place=p,stop=None,detail={},label=s["label"],required=True,importance=0,
                              exact=at if s.get("fixed") else None,preferred=at,basis=None,
                              duration=until-at if until is not None else 30))
        else:
            extra.append(s)
    visits = [n for n in nodes if n["stop"]]
    if len(visits) != len(stops):
        unchanged(day,"원래 장소와 시간표의 연결을 확인해 주세요. 필수 방문을 그대로 유지했어요.")
        return
    # 입력한 활동이 없는 보조 날짜에도 여행의 중심 한 곳은 남긴다.
    if not any(n["required"] for n in visits):
        max(visits,key=lambda n:(n["label"]=="오후 한 곳",n["importance"],n["duration"]))["required"] = True
    first_day = day.get("day_index",1)==1
    a = minute(day.get("window_start") or day.get("start_time") or (course.get("start_time") if first_day else None))
    last = minute(day.get("window_end") or day.get("end_time"))
    if a is None:
        a = nodes[0]["preferred"] if nodes[0]["preferred"] is not None else nodes[0]["exact"]
    if last is None and nodes[-1]["preferred"] is not None:
        last = nodes[-1]["preferred"] + nodes[-1]["duration"]
    if last is None and a is not None:
        length = day.get("duration_minutes") or day.get("elapsed_max_minutes")
        if length is not None:
            last = a + length
    mode = day.get("mode") or course.get("mode") or course.get("transport")
    if mode not in schedule.TRAVEL_MODES:
        mode = (day.get("legs") or [{}])[0].get("mode") or "walk"
    if mode not in schedule.TRAVEL_MODES:
        unchanged(day,"선택한 교통수단의 이동시간을 확인할 수 없어요.")
        return
    origin_id = day.get("origin_id") or (course.get("origin_id") if first_day else None)
    origin = places.get(origin_id,{"id":origin_id}) if origin_id else None
    # 첫 방문 시각과 숙소에서 나서는 시각을 구별한다. 직접 지정한 외출 시각보다
    # 일찍 출발하지 않는다. 고정 출발이 없으면 첫 방문에 맞춘 호텔 출발 시각을 제안한다.
    if day.get("from_lodging") and origin and rows and nodes[0]["place"] and a is not None:
        outbound = route(origin,nodes[0]["place"],mode,facts)
        if outbound["travel_min"] is not None and not day.get("window_start") and not day.get("start_time"):
            a = max(0, a-outbound["travel_min"]-buffer)
    assumed = None
    if None in (a,last) and not rows:
        assumed = proposal(day, visits, a, origin, mode, facts, buffer)
        if assumed:
            a,last = assumed
    if None in (a,last):
        unchanged(day,"출발·종료 범위가 없어 기존 방문을 유지해요. 시작과 종료 시각을 정하면 자유시간을 계산할 수 있어요.")
        return
    if last < a:
        last += DAY
    start = max(a,minute(day.get("sleep_until")) or 0,minute(day.get("start_after")) or 0,previous)
    if start >= last:
        unchanged(day,"전날 귀환 또는 늦은 시작과 종료 시각이 겹쳐요. 출발이나 종료 시각을 조정해 주세요.","conflict")
        return
    hotel = places.get(day.get("stay_over"))
    if hotel_id and any(n["place"] and n["place"]["id"]==hotel_id for n in visits):
        hotel = places.get(hotel_id) or hotel
    if hotel and mode == "drive" and any(s.get("label") == "야간 이동" for s in rows):
        unchanged(day,"음주 후 운전 일정은 제안할 수 없어요. 숙소로 돌아갈 교통수단을 바꿔 주세요.","conflict")
        return
    # 원안의 숙소 귀환 시각을 공통 상한으로 둔다. 방문을 뺐는데 다른 날까지 늘려 비교하지 않는다.
    return_limit = None
    if hotel:
        final = visits[-1]["place"]
        if final["id"] == hotel["id"]:
            return_limit = last
        elif (back := route(final,hotel,mode,facts))["travel_min"] is not None:
            return_limit = last+back["travel_min"]+buffer
    # [PnJ 적용] 같은 여행의 방문 기록·사용자 보호는 밀도 목표보다 우선한다.
    # 숨은 선택 방문을 이미 지난 기록 앞에 새로 끼우지 않는다. 원안에서는 지우지 않는다.
    locks = course.get("_protected", {})
    past = course.get("_past_optional", set())
    # 밀도 안내는 추천 원안의 선택 방문 수를 설명한다. 방문 완료 후 다른 일차를 수정할 때도
    # 기존에 표시한 안내가 달라지지 않도록 실제 재편성 대상 수와 분리한다.
    original_optional = sum(not n["required"] for n in visits)
    optional = []
    for i, node in enumerate(nodes):
        if node["stop"] is None:
            continue
        key = node["place"]["id"]
        if key in locks:
            at, duration = locks[key]
            if at is not None:
                node.update(exact=at, duration=duration or node["duration"])
        elif not node["required"] and key not in past:
            optional.append(i)
    target = sum(nodes[i]["duration"] for i in optional) * DENSITY[style]
    failure = None
    best = winner = None
    # 067·241의 하루 후보에서만 조합한다. 선택지가 많으면 중요도 상위 여덟 곳까지 비교한다.
    eligible = sorted(optional,key=lambda i:-nodes[i]["importance"])[:8]
    for size in range(len(eligible)+1):
        for chosen in combinations(eligible,size):
            selection = [dict(n) for i,n in enumerate(nodes) if n["required"] or i in chosen or
                         (n["stop"] is not None and n["place"]["id"] in locks)]
            problem = allocate(day,selection,start,last,origin,mode,facts,buffer,style)
            if problem:
                failure = failure or problem
                continue
            notes = []
            if day.get("from_lodging"):
                notes.append(f"{day['from_lodging']}에서 첫 방문지로 이동하는 시간을 포함했어요.")
            if assumed:
                notes.append("출발·종료 시각이 미정이라 공개 영업시간과 이동·체류 예상으로 편성한 제안이에요.")
            if original_optional <= 1:
                notes.append("필수 일정과 선택 가능한 장소 수에 따라 스타일별 방문 수가 같을 수 있어요.")
            result = timeline(day,selection,start,last,hotel,mode,facts,buffer,notes,return_limit)
            if isinstance(result, str):
                failure = failure or result
                continue
            total = result["mode_summary"]
            dwell = sum(nodes[i]["duration"] for i in chosen)
            utility = sum(nodes[i]["importance"] for i in chosen)
            # 같은 목표에 가까워도 도착 자체를 판단할 수 없는 구간을 더 짧은 길로 오인하지 않는다.
            quality = (total["travel_min"] is not None,-abs(target-dwell),utility,
                       total["known_longest_free_min"],-total["known_travel_min"])
            if best is None or quality > best:
                best, winner = quality, result
        if winner and style == "P" and winner["mode_summary"]["travel_min"] is not None:
            break
    if not winner:
        unchanged(day, failure or "고정한 일정이 겹쳐요. 희망 시각을 조정해 주세요.", "conflict")
        return
    winner["optional_stops"] = [s for s in stops if s not in winner["stops"]]
    winner["slots"].extend(extra)
    if failure and winner["optional_stops"]:
        winner["mode_summary"]["notes"].append("이동·체류·운영 제약 때문에 일부 선택 방문은 함께 넣기 어려워요.")
    day.update(winner)


def build(course, style, *, facts=None, buffer_min=schedule.BUFFER_MINUTES):
    """같은 원본에서 매번 계산한다. 미리보기·취소만으로 저장된 방문을 바꾸지 않는다."""
    if style not in DENSITY:
        raise ValueError("지원하지 않는 일정 스타일")
    result = deepcopy(course)
    result["style"] = style
    reached = result.pop("_completed", [])
    locks = result.get("_protected", {})
    order = result.get("stop_ids", [])
    last = max((i for i,k in enumerate(order) if k in reached), default=-1)
    past = set(order[:last+1]).difference(reached)
    result["_past_optional"] = past
    days = result.get("days",[])
    facts = catalog.course_facts() if facts is None else facts
    places = {s["place"]["id"]:s["place"] for d in days for s in d.get("stops",[])}
    if facts.get("origin_place"):
        places[facts["origin_place"]["id"]] = facts["origin_place"]
    previous = 0
    for index, day in enumerate(days):
        day.pop("_edit_scope", None)
        # 수정 당시 스타일은 검산한 해당 일차만 정확히 복구한다. 다른 스타일은 바뀐 원안으로 계산한다.
        frozen = day.pop("_edited", None)
        if frozen and frozen["style"] == style and (locks or past):
            # 이전 밀도에서 고정한 구간과 충돌하면 오래된 일차 사본 대신 원안으로 다시 계산한다.
            held = {s["place"]["id"] for s in day["stops"]}.intersection(locks)
            rows = {v["id"]:v for v in frozen["day"].get("slots",[]) if v["status"]=="visit"}
            if past.intersection(rows) or any(k not in rows or locks[k][0] is not None and
                    interval(rows[k])[0] != locks[k][0] for k in held):
                frozen = None
        if frozen and frozen["style"] == style:
            day.clear()
            day.update(frozen["day"])
            data = day["mode_summary"]
            previous = max(0,(minute(data.get("start")) or 0)+(data.get("window_min") or 0)-DAY)
            continue
        if index and not day.get("origin_id") and (day.get("sleep_until") or
                any(s.get("label")=="호텔 체크아웃" for s in day.get("slots",[]))):
            prior = days[index-1]
            room = prior.get("stay_over") or (prior.get("lodging_request") or {}).get("place_id")
            if room in places:
                day.update(origin_id=room,from_lodging=places[room].get("name_ko"))
        current = [leg for leg in day.get("legs",[]) if leg.get("max_minutes") or leg.get("travel_min")]
        day_plan(day,result,style,{**facts,"legs":current+facts.get("legs",[])},places,buffer_min,previous)
        data = day["mode_summary"]
        previous = max(0,(minute(data.get("start")) or 0)+(data.get("window_min") or 0)-DAY)
    result.pop("_protected", None)
    result.pop("_past_optional", None)
    result["mode_summary"] = summary([d["mode_summary"] for d in days])
    dropped = [s for d in days for s in d.get("optional_stops",[])]
    if dropped:
        result["stop_ids"] = [s["place"]["id"] for d in days for s in d["stops"]]
        result["cost"] = {k:sum(d.get("cost",{}).get(k,0) for d in days) for k in ("known_won","unknown_count")}
        result["kind"] = "single_place" if len(result["stop_ids"]) == 1 else result.get("kind","multi_stop")
        names = [s["place"].get("name_ko") for s in dropped if s["place"].get("name_ko")]
        selected = [places[i].get("name_ko",i) for i in result["stop_ids"]]
        def stale(text):
            return any(n in str(text) for n in names)
        if stale(result.get("concept","")):
            result["concept"] = selected[0] if len(selected)==1 else selected[0]+" · "+selected[-1]
        if stale(result.get("daily_story","")):
            result["daily_story"] = " → ".join(selected)
        for key in ("reasons","checks"):
            if key in result:
                result[key] = [r for r in result[key] if not stale(r) and not (len(selected)==1 and "두 장소" in str(r))]
        if "request_evidence" in result:
            result["request_evidence"] = [r for r in result["request_evidence"] if
                (not r.get("place_id") or r["place_id"] in result["stop_ids"]) and not stale(r.get("detail",""))]
    return result
