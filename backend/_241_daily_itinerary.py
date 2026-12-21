"""여행 전체의 핵심 방문과 당일 보조 장소를 구분해 날짜별 편성·미확인 근거를 반환한다.

[수업 기반] 01_Python/01_basic.py 69~83행 사전과 집합, 08/02 langgraph_conditional_edge.py
94~110행의 상태 분기, 09/01 github_mcp_client.py 84~98행 도구 결과 확인.
[PnJ 적용] 073이 확정한 핵심 활동의 점수는 그대로 둔다. 공개 후보를 한 번 조회하고
실제로 방문하는 날짜에 067의 휴무·요금·필수·회피 조건을 다시 검사한다.
"""
import re
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from math import isfinite

from . import _053_tourism_mcp as catalog
from . import _061_personalization as scoring
from . import _062_recommendation_graph as ranking
from . import _067_course_schedule as schedule
from . import _121_refinement as edits
from . import _244_day_requests as requests
from . import _232_ordered_route as route
from . import _296_stay_scope as scope


FREE = re.compile(r"(?:자유\s*(?:일정|시간|여행)(?:으로|으로만)?|비워\s*(?:줘|주|두|둘|놓)|"
                  r"일정\s*없이|아무\s*일정도?\s*잡지|leave (?:it )?free|keep (?:it )?open)", re.I)
BOUND = re.compile(r"(?:(첫\s*날|마지막\s*날|서울)\s*[에는은]*\s*)?"
                   r"(?P<ampm>오전|오후|저녁|밤|아침)?\s*(?P<h>\d{1,2})(?:시\s*(?:(?P<m>\d{1,2})분|(?P<half>반))?|:(?P<mm>\d{2}))"
                   r"\s*(?:에|쯤|경|까지)?\s*(?:서울에?\s*)?(?P<type>도착|출발|떠나|귀가|복귀|귀향|돌아가)")
CLOCK = schedule.minutes


def boundaries(text, length):
    """교통 시각과 자유일은 방문 희망과 분리한다. 날짜가 모호하면 재질문한다."""
    limits = {"free": [], "arrive":None, "leave":None}
    for m in BOUND.finditer(text):
        h, minute = int(m['h']), int(m['m'] or m['mm'] or (30 if m['half'] else 0))
        if h > 23 or minute >= 60 or (m['ampm'] and not 1 <= h <= 12):
            raise edits.Clarification("도착·출발 시각을 24시간제로 알려 주실래요?")
        if m['ampm']:
            h = h % 12 + (12 if m['ampm'] in {"오후", "저녁", "밤"} else 0)
        arriving = m['type'] == "도착" or m['type'] == "출발" and m[1] and m[1].startswith("첫")
        limits["arrive" if arriving else "leave"] = h * 60 + minute
    text = BOUND.sub(" ", text)
    if length == 1 and (limits["arrive"] or 0) >= (limits["leave"] if limits["leave"] is not None else 1440):
        raise edits.Clarification("당일 도착 시간이 출발보다 늦어요. 어느 쪽을 바꿀까요?")
    if FREE.search(text) and edits.DAY_SPECIFIC.search(text):
        parts = edits.day_parts(text, length)
        for key, clause in list(parts.items()):
            if key and FREE.search(clause) and not re.search(r"말고|않|비우지|취소", clause):
                # 오전만 비우거나 같은 날 다른 활동이 있다면 하루 전체를 지우지 않는다.
                if re.search(r"오전|오후|아침|저녁|점심|잠깐|시간만|\d+\s*시", clause) or edits.active(FREE.sub(" ",clause)):
                    raise edits.Clarification(f"{key}일차 전체를 비울까요? 일부만 비운다면 남길 방문과 시간을 알려 주세요.")
                limits["free"].append(key)
                del parts[key]
        if limits["free"]:
            text = edits.join([parts[0], *(f"{k}일차 {s}" for k,s in parts.items() if k)])
    return text, limits


def opportunity(place, info, when, target, duration, latest):
    """제안 시각과 공개 개방 시간을 대조한다. 미확인은 '영업 중'이 아니다."""
    if when and when.strftime("%m-%d") == "12-25" and (
            re.search("공휴일|성탄절|크리스마스",place.closed or "")
            or "평일" in (place.hours or "") and "공휴일" not in place.hours):
        return None
    if schedule.closed_reason(place, info, when):
        return None
    # 입실 시작 시각은 종일 영업 구간이 아니다. 심야 입실과 빈방은 별도 확인으로 남긴다.
    if place.category == "호텔" and (entry := re.search(r"(?:입실|체크인)\s*(\d{1,2}:\d{2})", place.hours or "")):
        target = max(target, CLOCK(entry[1]))
        close = re.match(r"\s*[~∼–-]\s*(\d{1,2}:\d{2})",place.hours[entry.end():])
        if close and target > CLOCK(close[1]) + 1440 * (CLOCK(close[1]) < CLOCK(entry[1])):
            return None
    if place.meeting_start:
        # 합류 마감은 프로그램 종료가 아니다. 종료 근거가 없는 회차에 뒷일정을 붙이지 않는다.
        cutoff = CLOCK(place.last_join)
        target = max(target, CLOCK(place.meeting_start))
        if cutoff is None or target > cutoff or place.duration_minutes is None or duration != place.duration_minutes:
            return None
    windows = schedule.dated_windows(place, info, when)
    if not windows:
        if when and (info.get("opening_windows") or place.opening_windows):
            return None
        if target + duration > latest:
            return None
        return target, place.hours == "상시 개방" and place.closed == "연중무휴"
    for w in windows:
        a, b = CLOCK(w["open"]), CLOCK(w["close"])
        if b <= a:
            b += 1440
        start = max(a, target)
        entry = CLOCK(w.get("last_entry"))
        if entry is not None and entry < a:
            entry += 1440
        if start + duration <= min(latest,b) and (entry is None or start <= entry):
            return start, bool(when)
    return None


def day_context(result, index):
    mind = next((d["state"] for d in result.get("day_decisions", []) if d["day_index"] == index), result["mind"])
    # 춤·공연 같은 핵심 활동은 이미 061이 검사했다. 계단·금주 시설 등은 보조 장소도 지켜야 한다.
    required = set(mind.get("required", [])) | set(result["mind"].get("required", []))
    required -= {"춤","클럽","야간 활동","자유 댄스","음주","식사","전시","산책","공연 관람","카페","체험"}
    avoided = set(mind.get("avoided", [])) | set(result["mind"].get("avoided", []))
    requested = result.get("bounds",{}).get("request_days",{}).get(index,{})
    required.update(set(requested.get("required",[])) - set(requests.TASKS))
    avoided.update(requested.get("avoid",[]))
    return [], list(required), list(avoided), []


def add_reason(day, status, label, reason):
    day["slots"].append({"status":status, "label":label, "reason":reason})


def choose(pool, kind, goals, start, duration, latest, base, previous, ctx, used, when, variant):
    """같은 동네 → 인접 지점, 직접 활동 → 유사 활동. 이동 거리는 직선으로만 비교한다."""
    rows = []
    for place, tags, info, affinity in pool["catalog"]:
        pid = place.id
        if pid in used or not goals.intersection(tags):
            continue
        if pool.get("food_check") and tags.intersection({"카페","식사"}):
            continue
        if kind == "hotel" and place.category != "호텔":
            continue
        if kind != "hotel" and ("숙박" in tags or "야간 활동" in tags or place.category == "주점"):
            continue
        if kind == "meal" and "식사" not in tags:
            continue
        if pool["crowd"] == "avoid_sparse" and tags.intersection({"한적","한산","고요한 곳"}):
            continue
        if pool["crowd"] == "avoid_crowds" and tags.intersection({"혼잡","붐비는 곳"}):
            continue
        if not schedule.neighbor_allowed(place, info, ctx, pool["filters"], when, False, strict=True):
            pool["excluded"]["달력·지역·필수·회피·입장"] += 1
            continue
        # 공지된 고정 소요시간을 짧은 빈칸에 맞춰 줄이지 않는다.
        if place.duration_minutes and duration < place.duration_minutes:
            continue
        available = opportunity(place, info, when, start, duration, latest)
        if not available or available[0]-start > 40:
            pool["excluded"]["시간대 충돌"] += 1
            continue
        if kind=="activity" and start >= 1080 and "산책" in tags and (
                not available[1] or "레포츠" in place.category or "자연" in tags):
            # 한낮에 걷는 야외 코스를 야간 산책으로 제안하려면 개방·조명 등 별도 근거가 필요하다.
            continue
        origin = base if kind == "hotel" and not pool.get("auto_hotel") else previous or base
        distance = catalog.separation_km(place, origin)
        radius = 3 if pool["gentle"] else 5
        if kind=="hotel":
            # 야간·근처 요청은 반경을 고정한다. 별도 요청이 없는 낮 이동에만 인접 지역 후보를 허용한다.
            radius = (5 if pool["gentle"] else 10) if pool.get("auto_hotel") else 2
        if kind=="activity" and start>=1080 and pool["gentle"]:
            radius = 1.5
        if (not isfinite(distance) and (kind == "hotel" or place.district != origin.district)
                or isfinite(distance) and distance > radius):
            pool["excluded"]["이동 범위"] += 1
            continue
        fee = schedule.fee_for(place, info)[0]
        if pool["budget"] is not None and (fee is None or fee > pool["budget"]):
            pool["excluded"]["예산 미확인·초과"] += 1
            continue
        # [PnJ 적용] 다른 안을 만들더라도 절대 조건을 풀지 않는다. 가까운 곳의 같은 활동끼리만 분산한다.
        zone = 0 if origin.district == place.district else 1
        cost = 0 if not pool["saving"] or fee == 0 else 1 if fee is not None else 2
        # 피곤할 때에는 다양화를 위해 2km 이상 우회하기보다 가까운 후보를 우선한다.
        band = (int(distance / (0.65 if pool["gentle"] else 1.25)) if isfinite(distance) else 99)
        order = (zone, cost, fee if cost==1 else 0, not available[1], band, pool["seen"][pid] if variant else 0,
                 -affinity, round(distance,2) if isfinite(distance) else 99, pid)
        rows.append((order,place,available))
    if not rows:
        return None
    return min(rows,key=lambda r:r[0])[1:]


def clock(value):
    return f"{value // 60 % 24:02d}:{value % 60:02d}"


def visit_reason(slot, place, day, pool):
    """추천 이유는 실제로 정한 역할과 공개 활동 범위까지만 쓴다. 선호·이동시간을 새로 단정하지 않는다."""
    label = slot["label"]
    if label == "호텔 체크인":
        return "늦은 밤에 처음 입실하는 부담을 줄이도록 외출 전에 들르는 안이에요."
    if label == "음악과 춤":
        return ("춤과 음주를 한 곳에서 즐길 수 있는 곳이에요." if pool.get("drink") and "음주" in place.activities
                else "공연을 보기만 하는 곳보다 직접 춤출 수 있는 곳을 골랐어요.")
    if label == "늦은 아침 겸 점심":
        return "전날 늦게까지 즐긴 만큼 아침을 서두르지 않아도 되도록 짰어요."
    if label == "저녁 식사":
        if any(d["label"]=="호텔 체크인" and d.get("id") for d in day["slots"]):
            return "숙소에 들른 뒤 밤 활동을 시작하기 전에 식사할 수 있도록 넣었어요."
        if slot["km"] is not None and slot["km"] <= 1:
            return "앞서 들른 곳에서 멀리 벗어나지 않고 저녁을 먹는 안이에요."
    if label in {"오후 한 곳","오후 둘러보기"}:
        tags = scoring.features(place)
        for key, why in (("체험","직접 해보는 활동으로 낮에도 즐길 거리를 넣었어요."),
                         ("쇼핑","오후에는 매장을 둘러보며 좋아하는 물건을 찾아볼 수 있어요."),
                         ("카페","오후에는 앉아서 쉬어 가도록 카페에 시간을 뒀어요."),
                         ("전시","오후에는 전시를 둘러보는 시간을 넣었어요.")):
            if key in tags:
                return why
    if label == "저녁 산책 또는 차 한 잔":
        if "산책" in place.activities:
            return "저녁에 가볍게 걸을 수 있게 짧은 산책을 제안해요."
        if "카페" in place.activities:
            return "저녁에는 카페에서 잠시 쉬어 가는 안이에요."
    if label == "가벼운 마무리":
        return "마지막 날에는 짧게 들를 수 있도록 시간을 적게 잡았어요."
    if label == "점심":
        return "떠나기 전에 식사할 시간을 따로 남겼어요."
    return ""


def visit(day, place, role, label, timing, duration, previous, pool, original=None):
    """고정 예약이나 실제 이동시간을 꾸며 내지 않고 제안 시각·거리·출처를 분리한다."""
    info = pool["facts"].get(place.id,{})
    stop = schedule.make_stop(place,role,info,None) if not original else {**original, "place":place.model_dump()}
    # 보조 방문을 넣으면 기존 구간의 상대 시각과 연결 거리는 더 이상 같은 동선이 아니다.
    for field in ("arrival", "departure", "next_day_departure_minute", "start_offset", "end_offset"):
        stop.pop(field,None)
    day["stops"].append(stop)
    distance = catalog.separation_km(place,previous) if previous else None
    start, checked = timing
    end = start + duration
    row = {"status":"visit","label":label,"id":place.id,"from":clock(start),"to":clock(end),
           "hours_checked":checked,"next_day":end>=1440,
           "km":round(distance,2) if distance is not None and isfinite(distance) else None}
    if day["date"]:
        current = date.fromisoformat(day["date"])
        row["start_date"] = (current + timedelta(days=start//1440)).isoformat()
        row["end_date"] = (current + timedelta(days=end//1440)).isoformat()
    if reason := visit_reason(row, place, day, pool):
        row["reason"] = reason
    day["slots"].append(row)
    if pool["budget"] is not None and not original:
        pool["budget"] -= stop.get("fee_won") or 0
    return end


def support_pool(result, places, facts):
    purpose = result["purpose"]
    area = result.get("district")
    excluded = set(result.get("earlier_turn",{}).get("avoided_districts",[]))
    removed = set(result.get("earlier_turn",{}).get("excluded_places",[]))
    for k in result.get("mind",{}).get("context",{}).get("place",[]):
        if k in catalog.DISTRICTS and k not in excluded:
            area = k
    items = []
    for p in places:
        if p.kind != "place" or p.district in excluded or p.name_ko in removed or p.id in result["turn"].omit:
            continue
        tags = scoring.features(p)
        affinity = scoring.profile_affinity(tags,result.get("profile"))[0] or 0
        items.append((p,tags,facts.get(p.id,{}),affinity))
    return {"catalog":items,"by_id":{p.id:p for p in places},"facts":facts,"filters":catalog.SearchFilter(district=area,excluded_terms=sorted(removed)),
            "food_check":"식품 확인" in result["mind"].get("stay_tags",[]),
            "drink":"음주" in result["mind"].get("desired",[]),
            "excluded":Counter(),"seen":Counter(),"crowd":purpose["crowd"],"saving":purpose["cost"]=="save",
            "gentle":purpose["tired"] or purpose["pace"]=="rest"}


def plan_day(day, total, pool, ctx, home, used, variant, night_before, bounds):
    """기존 방문 순서에 일정 여유를 둔다. 자정 후 숙소 복귀는 새 장소 방문으로 세지 않는다."""
    when = date.fromisoformat(day["date"]) if day.get("date") else None
    original = day["stops"]
    day.update(slots=[], stops=[], legs=[], free_day=False, checks=list(day.get("checks",[])))
    for key in ("elapsed_min_minutes","elapsed_max_minutes","free_minutes","buffer_minutes","offset_basis"):
        day.pop(key,None)
    first, last = day["day_index"] == 1, day["day_index"] == total
    arrive = bounds["arrive"] if first else None
    leave = bounds["leave"] if last else None
    cursor = arrive + 45 if arrive is not None else 0
    limit = leave - 60 if leave is not None else 1440
    base = next((pool["by_id"].get(s["place"]["id"]) for s in original if s["role"]=="anchor"),None) or home
    previous, room = None, None
    def nightlife(tags):
        return "클럽" in tags or ("야간 활동" in tags and ("자유 댄스" in tags or "음주" in tags))
    night = any(nightlife(s["place"]["activities"]) for s in original if s["role"]=="anchor")
    if pool["single"] and any(s["role"]=="anchor" for s in original) and not night:
        original = [s for s in original if s["role"]=="anchor"]
    lodging = day.get("lodging_request",{}).get("kind")
    late_first = night and first and bounds.get("arrival_type")=="late_first"
    auto = first and not last and bounds.get("auto_hotel") and not pool["booked"]
    if auto and not night:
        pool["auto_hotel"] = True
    if night_before:
        cursor = max(cursor,660)
        add_reason(day,"rest","늦은 시작","전날 밤 일정을 고려해 오전에 여유를 뒀어요. 퇴실 시각은 미리 확인해 주세요.")
    if arrive is not None:
        day["window_start"] = clock(arrive+45)
        add_reason(day,"limit","이동 여유",f"도착 {clock(arrive)} 이후에 시작해요.")
    if leave is not None:
        day["window_end"] = clock(leave-60)
        add_reason(day,"limit","이동 여유",f"출발 {clock(leave)} 전에 이동 여유를 한 시간 뒀어요. 실제 교통편을 확인해 주세요.")

    change = bounds.get("place_changes",{}).get(day["day_index"],{})
    day["fixed_free"] = change.get("fixed_free",[])
    requested = list(change.get("include",[]))
    excluded = set(change.get("exclude",[]))
    locked = {pid for v in bounds.get("place_changes",{}).values() for pid in v.get("include",[])}
    if any(s["place"]["id"] in excluded for s in original):
        return False
    # 내일 조깅할 수 있는 유일한 공원을 오늘의 일반 산책으로 먼저 소비하지 않는다.
    if any(i>day["day_index"] and "조깅" in values["tasks"] for i,values in bounds.get("request_days",{}).items()):
        locked.update(p.id for p,tags,*_ in pool["catalog"] if requests.suitable("조깅",p,tags))
    pool["catalog"] = [item for item in pool["catalog"] if item[0].id not in excluded]
    if excluded:
        day["excluded_ids"] = sorted(excluded)

    def nearby(kind, label, goals, target, duration, optional=False, exact=None):
        nonlocal cursor, previous
        if pool.get("food_check") and kind=="meal":
            add_reason(day,"missing",label,"식품 성분과 교차 접촉을 확인할 수 없어 식당을 배정하지 않았어요.")
            return None
        if pool["single"] and (original or previous) and kind!="hotel":
            return None
        target = max(target, cursor)
        for reserved in sorted(day["fixed_free"],key=lambda s:s["from"]):
            if target < CLOCK(reserved["to"]) and target+duration+35 > CLOCK(reserved["from"]):
                target = CLOCK(reserved["to"])+35
        if target+duration > limit:
            if not optional and leave is None:
                add_reason(day,"missing",label,"앞 일정과의 간격이 부족해요. 앞 방문을 줄이면 다시 볼 수 있어요.")
            return None
        picked = None
        allowed = [item for item in pool["catalog"] if requests.suitable(label,item[0],item[1])]
        menu = pool.get("menu",{})
        if (kind=="meal" and menu and not menu.get("place_id")
                and (not menu.get("period") or menu["period"] in label)):
            # 232의 지점별 메뉴 근거를 먼저 적용하고 시간·거리·회피·예산도 일반 방문과 같이 검사한다.
            possible = [v for v in allowed if v[0].id in pool["menu_ids"] and v[0].id not in locked]
            if possible and not exact:
                picked = choose({**pool,"catalog":possible},kind,{"식사"},target,duration,limit,
                                base,previous,ctx,used,when,variant)
        for goal in goals:
            if picked:
                break
            # 같은 활동의 자동 선택 지점 대신 사용자가 지정한 실제 지점을 먼저 검토한다.
            direct = exact or next((p.id for p,t,_,_ in allowed if p.id in requested and goal.intersection(t)),None)
            selected = {**pool,"catalog":[item for item in allowed if item[0].id==direct or not direct and item[0].id not in locked]}
            picked = choose(selected,kind,goal,target,duration,limit,base,previous,ctx,used,when,variant)
            if picked:
                break
        if not picked:
            if not optional:
                why = "주변에서 방문 조건과 시간대를 맞출 근거가 부족해요. 이동 범위를 넓혀 볼까요?"
                if "음주" in ctx[2]:
                    why = "이 시간과 동선 안에서 술 없이 이용할 수 있다는 근거까지 맞는 곳을 찾지 못했어요. 다른 지역도 살펴볼까요?"
                elif pool.get("budget") is not None:
                    why = "남은 예산 안에서 비용과 이용 조건을 함께 확인한 곳이 부족해요. 다른 시간대도 괜찮으세요?"
                add_reason(day,"missing",label,why)
            return None
        place, timing = picked
        used.add(place.id)
        cursor = visit(day,place,kind if kind!="hotel" else "rest",label,timing,duration,previous,pool)+35
        previous = place
        if place.id in requested:
            requested.remove(place.id)
            requests.required(day,"직접 지정하신 지점이에요.")
        if kind=="hotel":
            requests.required(day,"숙박 후보예요. 빈방과 입실·퇴실 시각은 확인해 주세요.")
            # 245가 여유 시간을 재배치해도 검산한 입실 구간을 벗어나지 않게 한다. 예약 상태와는 별개다.
            if re.search(r"(?:입실|체크인)\s*\d{1,2}:\d{2}",place.hours or ""):
                day["slots"][-1]["fixed"] = True
        if kind=="meal" and menu and not menu.get("place_id") and place.id in pool["menu_ids"] and (
                not menu["period"] or menu["period"] in label):
            menu.update(scope.menu_summary(menu,place.id))
            requests.required(day,menu["reason"])
        return place

    def check_in(target):
        """숙박일과 실제 입실일을 구분한다. 예약과 객실 이용의 가능 여부를 추정하지 않는다."""
        origin = previous if auto and previous else base
        place = nearby("hotel","호텔 체크인",[{"숙박"}],target,30)
        if not place:
            return None
        request = day.setdefault("lodging_request",{"kind":"호텔","near_place_id":origin.id})
        request.update(status="candidate", place_id=place.id, km=round(catalog.separation_km(place,origin),2),
                       night=day["date"],checkout=(when+timedelta(days=1)).isoformat() if when else None)
        if auto:
            request["automatic"] = True
        if night:
            request["arrival_type"] = "late_first" if late_first else "return"
            request["checkin_date"] = day["slots"][-1].get("start_date")
        return place

    def include_places():
        for pid in list(requested):
            row = next((v for v in pool["catalog"] if v[0].id==pid),None)
            if not row or pid in used:
                add_reason(day,"missing","지정 방문","추가 지점의 운영·접근 조건 또는 다른 날짜와의 중복을 확인해 주세요.")
                continue
            p,tags,*_ = row
            duration = p.duration_minutes or 60
            if not nearby("activity","지정 방문", [tags],max(660,cursor),duration,exact=pid):
                day["checks"].append(f"{p.name_ko} 추가 희망은 남겨 뒀지만 방문 시간·거리 확인이 필요해요.")

    def core(at):
        nonlocal cursor, previous
        for stop in original:
            place = pool["by_id"].get(stop["place"]["id"]) or catalog.Place.model_validate(stop["place"])
            club = nightlife(place.activities)
            minimum = stop["stay"]["min_minutes"]
            if minimum is None:
                return False
            duration = (stop["stay"].get("max_minutes") or minimum) if club and not last else minimum
            if pool["single"] and not club:
                duration = max(minimum,stop["stay"].get("max_minutes") or minimum)
            start = max(cursor, at, 1320 if club else 0)
            end_by = 1620 if club and not last else limit
            if club and day["day_index"] == total-1 and bounds["leave"] is not None:
                # 자정 이후에도 실제 출발 시각을 지나서까지 체류하게 할 수 없다.
                end_by = min(end_by, 1440 + bounds["leave"] - 60)
            info = pool["facts"].get(place.id,{})
            timing = opportunity(place,info,when,start,duration,end_by)
            if timing is None and duration > minimum:
                duration = minimum
                timing = opportunity(place,info,when,start,duration,end_by)
            if not timing:
                return False
            label = "음악과 춤" if club and "자유 댄스" in place.activities else "밤 활동" if club else "희망 활동"
            cursor = visit(day,place,stop["role"],label,timing,duration,previous,pool,stop)+35
            previous = place
        return True

    def wait(until=None):
        nonlocal cursor
        if until is not None:
            cursor = max(cursor,until)
        return cursor

    spec = bounds.get("request_days",{}).get(day["day_index"],{})
    day["mode"] = bounds.get("mode","walk")
    if spec.get("fixed_free"):
        day["fixed_free"] = spec["fixed_free"]
    if spec and not original and (spec.get("tasks") or spec.get("start_after")):
        requests.add_tasks(spec,day,nearby,clock,CLOCK,wait,cursor,total,bounds.get("stay_choice"))
        include_places()
        return finish(day)

    meal, easy = [{"식사"}], [{"산책"},{"카페","휴식"}]
    main = [{"체험","스포츠"},{"전시","쇼핑"}]
    if variant % 3 == 1:
        main = [{"전시","쇼핑"},{"체험"}]
    if variant % 3 == 2 or pool["rest"]:
        main = [{"카페"},{"휴식"},{"산책","전시"}]
    if first and not night and original:
        if not core(max(600, cursor)):
            return False
    elif first and ((arrive and arrive < 850) or pool["early"]) and not pool["rest"]:
        nearby("activity","오후 둘러보기",main,max(cursor,660),70,optional=True)
    if first and last and not original:
        nearby("activity","방문 후보",easy,600,35)
    if not first:
        if last:
            if original and not night:
                if not core(max(600,cursor)):
                    return False
            else:
                nearby("activity","가벼운 마무리",easy if not pool["rest"] else main,600,35)
            nearby("meal","점심",meal,750 if night_before else 735,55)
        else:
            nearby("meal","늦은 아침 겸 점심" if night_before else "아침 겸 점심",meal,690 if night_before else 660,60)
            if original and not night:
                if not core(810):
                    return False
            else:
                nearby("activity","오후 한 곳",main,810,85)
            if not pool["no_rest"]:
                add_reason(day,"rest","쉬어 가기","이동 사이 잠시 쉬는 시간을 제안해요. 머무는 시간은 편하게 조절하세요.")
                cursor += 30
    if not day["stops"] and not original and last:
        alternatives = [{"휴식","산책","카페","전시","공원"}]
        if "음주" in ctx[2]:
            alternatives.append({"음주 없는 활동"})
        nearby("activity","대체 방문",alternatives,max(cursor,630),35,optional=True)
    if not last:
        if not late_first and (auto or lodging in {"호텔","숙소"}) and not pool["booked"]:
            room = check_in(960)
        if not any(s["role"]=="meal" for s in original) and not (night and cursor>1200):
            nearby("meal","저녁 식사",meal,1080,60)
        if not pool["rest"] and cursor < 1250:
            nearby("activity","저녁 산책 또는 차 한 잔",easy if variant!=2 else [{"카페"},{"산책"}],1185,45,optional=night)
    include_places()
    if night:
        if not core(1260):
            return False
        if any("음주" in s["place"]["activities"] for s in original) and "음주" not in ctx[2]:
            add_reason(day,"check","야간 이동","술을 마신 뒤에는 운전하지 말고 귀가 교통편과 막차·택시 이용 여부를 미리 확인하세요.")
        if late_first and not pool["booked"]:
            # 다음 날 새벽 첫 입실이다. 24시 이후로 시각을 한 번만 이월하고 명시된 출발 상한을 지킨다.
            limit = min(1740,1440+bounds["leave"]-60) if day["day_index"]==total-1 and bounds["leave"] is not None else 1740
            room = check_in(1440)
            if room:
                day["slots"][-1].update(fixed=True,reason="자정이 지난 심야 첫 입실 안이에요. 전날 밤 기준 예약과 심야 체크인 가능 여부를 숙소에 확인해 주세요.")
            add_reason(day,"check","심야 첫 입실","자정 이후 첫 체크인 가능 여부와 이동 수단은 미확인이에요.")
        elif room:
            add_reason(day,"check","숙소로 돌아가기",f"{room.name_ko}에 먼저 체크인하는 안이에요. 심야 재입실과 돌아갈 교통편을 확인해 주세요.")
    if bounds.get("gaps",{}).get(str(day["day_index"])):
        add_reason(day,"missing","요청한 활동",bounds["gaps"][str(day["day_index"])])
    if not day["stops"] and not original and not last:
        # 늦은 시간대부터 무작정 채우지 않고, 비어 있을 때는 앞서 실패한 시간대를 다시 검토한다.
        cursor = max(arrive+45 if arrive is not None else 0,660 if night_before else 0)
        nearby("activity","대체 방문",[{"카페","휴식","산책","공원","전시"}],1020 if first else 810,60,optional=True)
    if not day["stops"] and not any(s["status"]=="missing" for s in day["slots"]):
        add_reason(day,"missing","방문 미정","시간과 장소 조건을 함께 맞추기 어려워요. 머무를 시간을 알려 주세요.")
    return finish(day)


def finish(day):
    day["cost"] = {"known_won":sum(s.get("fee_won") or 0 for s in day["stops"]),
                   "unknown_count":sum(s.get("fee_won") is None for s in day["stops"])}
    day["allocation"] = "visits" if day["stops"] else "incomplete"
    return True


def available_core(course, state):
    """다른 날짜 한정 회차와 자유 춤 근거가 없는 대안은 야간 핵심으로 안내하지 않는다."""
    wants = set(state["mind"].get("desired",[]))
    for d in course["days"]:
        for s in d["stops"]:
            if s["role"]!="anchor":
                continue
            p = s["place"]
            tags = set(p.get("activities",[]))
            target = wants
            if state.get("segments"):
                target = set((state["segments"][d["day_index"]-1] or {}).get("mind",{}).get("desired",[]))
            if "춤" in target and "음주" in target and not {"자유 댄스","음주"} <= tags:
                return False
            if (state.get("bounds",{}).get("arrival_type") and d["day_index"]==1 and "춤" in target
                    and not {"자유 댄스","야간 활동"} <= tags):
                return False
            dates = re.findall(r"\d{4}-\d{2}-\d{2}",p.get("hours") or "")
            if dates and "회차" in p["hours"] and d.get("date") not in dates:
                return False
    return True


def compose(raw, state, pool, variant):
    course = deepcopy(raw)
    purpose, bounds = state["purpose"], state["bounds"]
    days = course["days"]
    used = set(course["stop_ids"])
    anchor = next(s for d in days for s in d["stops"] if s["role"]=="anchor")
    home = pool["by_id"].get(anchor["place"]["id"]) or catalog.Place.model_validate(anchor["place"])
    if pool.get("food_check") and any({"카페","식사"} & set(s["place"]["activities"]) for d in days for s in d["stops"]):
        return None
    pool["budget"] = state.get("budget")
    if state.get("meal_request"):
        pool["menu"] = dict(state["meal_request"])
    if pool["budget"] is not None:
        pool["budget"] -= course["cost"]["known_won"]
    night_before = False
    for i, day in enumerate(days,1):
        if i in bounds["free"]:
            day.update(free_day=True,allocation="requested",slots=[])
            night_before = False
            continue
        # 그날의 지역·제외·비용 조건도 보조 방문에 적용하고, 이미 있는 방문비는 두 번 빼지 않는다.
        segment = (state.get("segments") or [state]*len(days))[i-1] or state
        local = dict(pool)
        if segment is not state:
            scoped = support_pool({**state,**segment},list(pool["by_id"].values()),pool["facts"])
            local.update(catalog=scoped["catalog"],filters=scoped["filters"])
        if segment is not state and segment.get("budget") is not None:
            allowance = segment["budget"] - day.get("cost",{}).get("known_won",0)
            local["budget"] = min(allowance,pool["budget"]) if pool["budget"] is not None else allowance
        spec = bounds.get("request_days",{}).get(i,{})
        apply_daily_filters(local,spec)
        if spec.get("unverified"):
            day.setdefault("slots",[])
            add_reason(day,"missing","방문 조건",spec["unverified"])
            continue
        # 여행중 수정에서도 같은 공개 후보 범위와 필수·회피 조건을 검사한다.
        # 원문·기호 점수·제외 문구는 담지 않고 통과한 공개 ID와 구조화 조건만 원안에 둔다.
        ctx = day_context(state, i)
        ceilings = [v for v in (segment.get("budget"), spec.get("budget")) if v is not None]
        day["_edit_scope"] = dict(ids=sorted(p.id for p, *_ in local["catalog"]
                                             if schedule.geographic_match(p,local["filters"])
                                             and not any(t.casefold() in schedule.site_text(p)
                                                         for t in local["filters"].excluded_terms)),
                                  required=sorted(ctx[1]), avoided=sorted(ctx[2]),
                                  food_check=local.get("food_check", False), crowd=local["crowd"],
                                  budget=min(ceilings, default=None), total_budget=state.get("budget"))
        before = local["budget"]
        if not plan_day(day,len(days),local,day_context(state,i),home,used,variant,night_before,bounds):
            return None
        if pool["budget"] is not None:
            pool["budget"] -= before - local["budget"]
        night_before = any(s.get("next_day") or s.get("from","") >= "21:00" for s in day["slots"])
    visits = [s for d in days for s in d["stops"]]
    course["stop_ids"] = [s["place"]["id"] for s in visits]
    if len(set(course["stop_ids"])) != len(visits):
        return None
    course["cost"] = {"known_won":sum(s.get("fee_won") or 0 for s in visits),
                      "unknown_count":sum(s.get("fee_won") is None for s in visits)}
    course["checks"] = [s for s in course["checks"] if "자유 일정" not in s and "날짜별 첫 방문" not in s]
    assigned = [d for d in days if d.get("lodging_request",{}).get("status")=="candidate"]
    course["mode"] = bounds.get("mode","walk")
    if pool.get("menu"):
        course["meal_request"] = scope.menu_summary(pool["menu"],pool["menu"].get("place_id"))
    requests.stay_details(days,bounds.get("stay_choice"))
    if assigned and len(days)>2 and not bounds.get("stay_choice"):
        notice = "첫날 숙소 후보예요. 나머지 밤도 이곳에서 묵을까요?" if assigned[0]["lodging_request"].get("automatic") else "요청한 1박만 제안했어요. 나머지 밤은 따로 묵을 곳이 있으세요?"
        add_reason(assigned[0],"check","나머지 숙박",notice)
    if any(d.get("date") and d["date"][5:] in {"12-24","12-25"} for d in days):
        course["checks"].append("크리스마스이브와 성탄절의 특별 운영·혼잡·입장 제한은 별도 확인이 필요해요.")
    # 주제와 짧은 근거는 실제 방문과 명시적인 사용자 조건으로만 만든다.
    dancing = "자유 댄스" in home.activities
    occasion = {"프로젝트":"프로젝트를", "업무":"일을", "시험":"시험을", "학업":"공부를"}.get(purpose["event"])
    headline = f"{occasion} 마치고, " if occasion else ""
    title = "음악과 춤" if dancing else "느긋한 하루" if pool["rest"] else home.name_ko
    more = next((s for d in days for s in d.get("slots",[]) if s["label"]=="오후 한 곳" and s.get("id")),None)
    feature = pool["by_id"][more["id"]].name_ko if more else ""
    lead = (f"{home.name_ko}에서 음악에 맞춰 춤을 출 수 있도록 " if dancing else f"{home.name_ko} 방문을 중심으로 ")
    lead += f"{next(d['day_index'] for d in days if any(s['place']['id']==home.id for s in d['stops']))}일차를 짰어요."
    if purpose["tired"] and any(s["label"]=="늦은 시작" for d in days for s in d.get("slots",[])):
        lead += " 피로를 덜 수 있게 밤 활동 다음 날은 늦게 시작해요."
    if purpose["pace"]=="active" and dancing and not bounds.get("request_days"):
        lead = "신나게 즐기고 싶다고 하셔서 " + lead
    if feature:
        lead += f" 낮에는 {feature}도 들러요."
    if dancing and more:
        # 장소명은 본문에 두고, 코스의 차이를 둘째 날 실제 방문의 성격으로 알려 준다.
        tags = scoring.features(pool["by_id"][more["id"]])
        focus = next((v for k,v in (("체험","참여형 체험"),("쇼핑","쇼핑"),("전시","전시"),
                                   ("카페","카페에서 여유"),("산책","산책")) if k in tags), feature)
        title += " · " + focus
    elif feature:
        title += " · " + feature
    if bounds.get("request_days"):
        # 같은 중심 장소가 있어도 실제 식사·동네 방문이 달라야 대안으로 보인다.
        dining = next((s["place"]["name_ko"] for s in days[1]["stops"] if s["role"]=="meal"),"")
        if dining:
            title += " · " + dining
            lead += f" 둘째 날은 {dining}에서 식사하는 안이에요."
        if any(d.get("start_after") for d in days):
            lead += " 말씀하신 시간보다 이른 방문을 넣지 않았어요."
    if purpose["cost"]=="save":
        lead += " 공개 요금이 낮은 보조 장소를 우선 살폈어요. 식비와 이동비는 따로 확인해 주세요."
    if assigned and assigned[0]["lodging_request"].get("km") is not None:
        base = "밤 활동 장소" if state.get("after_night") else "방문지"
        lead += f" 숙소 후보는 {base}에서 직선 약 {assigned[0]['lodging_request']['km']}km예요."
    course.update(concept=headline + title,
                  daily_story=lead, timing_status="conditional",purpose=purpose)
    return course



def apply_daily_filters(local,spec):
    """핵심 장소를 못 찾은 경우에도 남아 있는 날의 필수 지역·예산을 그대로 적용한다."""
    if spec.get("district"):
        local["filters"] = local["filters"].model_copy(update={"district":spec["district"]})
    if spec.get("budget") is not None:
        local["budget"] = min(spec["budget"],local["budget"]) if local["budget"] is not None else spec["budget"]


def partial_course(state, pool):
    """한 날짜의 핵심 후보가 없더라도 다른 날의 명시한 방문은 같은 조건으로 독립 검사한다."""
    targets = []
    for spec in state["bounds"]["request_days"].values():
        for task in spec["tasks"]:
            if task in requests.TASKS:
                goals = requests.TASKS[task][1]
                targets += [(p,score) for p,tags,_,score in pool["catalog"]
                            if any(g & tags for g in goals) and requests.suitable(task,p,tags)]
    if not targets:
        return None
    # 후보 밀집도와 개인화 점수로 보조 일정을 잡을 동네만 고른다. 별도 적합도를 만들지 않는다.
    counts = Counter(p.district for p,_ in targets)
    origin = max(targets,key=lambda row:(counts[row[0].district],row[1]))[0]
    days,used = [],set()
    pool["budget"] = state.get("budget")
    dates,bounds = state["dates"],state["bounds"]
    for index,when in enumerate(dates,1):
        day = dict(day_index=index,date=when,stops=[],slots=[],checks=[],legs=[],free_day=False)
        days.append(day)
        spec = bounds["request_days"].get(index)
        if spec and spec.get("unverified"):
            add_reason(day,"missing","방문 조건",spec["unverified"])
            finish(day)
        elif index==1 or not spec or not spec["tasks"]:
            add_reason(day,"missing","희망 활동과 숙소" if index==1 else "방문 미정",
                       "요청한 활동과 일정을 함께 확인할 후보가 없어요. 지역이나 시간을 조정할 수 있어요.")
            finish(day)
        else:
            # 다른 날의 장소가 완전히 사라지지 않도록 선택 방문보다 직접 요청을 먼저 배정한다.
            local = dict(pool)
            apply_daily_filters(local,spec)
            before = local["budget"]
            partial = {**bounds,"request_days":{**bounds["request_days"],index:{**spec,"only":True}}}
            plan_day(day,len(dates),local,day_context(state,index),origin,used,0,False,partial)
            if pool["budget"] is not None:
                pool["budget"] -= before - local["budget"]
    stops = [s for day in days for s in day["stops"]]
    if not stops:
        return None
    reason = "첫날의 활동과 숙소를 함께 확인하기 어려워 다른 날의 방문 후보부터 모았어요."
    requests.stay_details(days,bounds.get("stay_choice"))
    return dict(kind="multi_day",concept="확인한 방문 후보",days=days,rank=1,
                reasons=[reason],checks=[reason],stop_ids=[s["place"]["id"] for s in stops],
                date=dates[0],end_date=dates[-1],timing_status="conditional",partial=True,
                start_time=None,origin_id=None,match_kind="nearby",match_reason=reason,fixed=[],
                personalization={"score":None,"components":{}}, mode=bounds.get("mode","walk"),
                cost={"known_won":sum(s.get("fee_won") or 0 for s in stops),
                      "unknown_count":sum(s.get("fee_won") is None for s in stops)})


async def complete(state):
    """핵심 추천 또는 날짜별 부분 요청의 공개 후보를 조회한다. 장애를 입력 오류로 바꾸지 않는다."""
    partial = state.get("status")=="empty" and state.get("bounds",{}).get("request_days")
    if not (state.get("options") or partial) or not state.get("purpose") or not state.get("bounds"):
        return
    purpose, bounds = state["purpose"], state["bounds"]
    total = len(state["dates"])
    if total == 1 and state.get("after_night"):
        state.update(status="clarify",options=[],related=[],discovery=[],
                     message="밤 활동 후 숙소에 머무르려면 다음 날까지 필요해요. 퇴실할 날짜를 알려 주세요.")
        return
    if total == 1 and bounds["arrive"] is None and bounds["leave"] is None:
        return
    if total > 1 and state.get("after_night") and not state.get("flexible"):
        # 날짜를 지정한 야간 요청은 마지막 날 밖으로 임의로 옮기지 않는다.
        if state["options"] and all(d["days"][-1].get("lodging_request") for d in state["options"]):
            state.update(status="clarify", options=[], related=[], discovery=[],
                         message="마지막 날 밤에 묵으려면 하루가 더 필요해요. 출발일을 늦출까요?")
            return
    # 출처나 체류 근거를 받지 못한 간략 응답에는 자동으로 시간을 붙이지 않는다.
    if any(c.get("fixed") or any(not s["place"].get("source") or not s.get("stay")
                                  for d in c["days"] for s in d["stops"]) for c in state["options"]):
        return
    data = await ranking.fetch_candidates({"public_filter":catalog.CandidateFilter(route=True,daily=True,kind="place"),
                                           "scope":"daily","calls":[]})
    state["calls"].extend(data["calls"])
    try:
        facts = catalog.course_facts()["places"]
    except (ValueError, KeyError, OSError):
        data.update(failure="calendar",places=[])
        facts = {}
    pool = support_pool(state,data["places"],facts)
    if menu := state.get("meal_request"):
        pool["menu_ids"] = {p.id for p,tags,*_ in pool["catalog"] if "식사" in tags
                            and all(route.supports_menu(p,name + " 식사") for name in menu["menus"])}
        if data["calls"]:
            state["calls"][-1]["menu_evidence_count"] = len(pool["menu_ids"])
    pool.update(single=purpose.get("single",False), rest=purpose["pace"]=="rest", no_rest=purpose["pace"]=="no_rest",
                early=bool(re.search(r"아침부터|오전부터|점심부터|일찍\s*시작", state["text"])),
                booked="예약 유지" in state["mind"].get("stay_tags",[]))
    if purpose["social"]:
        state["notes"].append("사람들과 어울리고 싶은 마음을 참고했어요. 특정 방문객이나 만남은 보장할 수 없어요.")
    if data["failure"]:
        state["notes"].append("주변 장소를 조회하지 못했어요. 확인된 핵심 방문만 남겼어요.")
    selected = []
    core_candidates = [c for c in state["options"] if available_core(c,state)]
    # 같은 밤 활동 근거가 하나뿐인 경우 다른 날의 실제 체험과 숙소·식사가 달라야 별도 안으로 제안한다.
    variants = (total >= 3 and state.get("after_night") and not pool["rest"] and not bounds["free"])
    for raw in core_candidates + (core_candidates[:1]*2 if variants else []):
        if len(selected)==3:
            break
        course = compose(raw,state,pool,len(selected))
        if not course:
            continue
        ids = set(course["stop_ids"])
        if any(ids == set(c["stop_ids"]) for c in selected):
            continue
        if raw in core_candidates[:1] and selected and (len(ids-set(selected[0]["stop_ids"])) < 2
                or any(course["concept"] == c["concept"] for c in selected)):
            continue
        selected.append(course)
        pool["seen"].update(ids)
    selected.sort(key=lambda c:scoring.fit_order(c["personalization"]["score"]))
    for rank,course in enumerate(selected,1):
        course["rank"] = rank
    state["options"] = selected
    if data["calls"]:
        state["calls"][-1]["support_exclusions"] = dict(pool["excluded"])
    if not selected and bounds.get("request_days"):
        if data["failure"]:
            state.update(status="unavailable",message="공개 장소 정보를 조회할 수 없어요. 조건을 그대로 두고 다시 조회해 주세요.",
                         related=[],discovery=[])
            return
        fallback = partial_course(state,pool)
        if fallback:
            state.update(status="ok",message=fallback["match_reason"],options=[fallback],related=[],discovery=[])
            return
    if not selected:
        state.update(status="empty",message="요청한 활동과 도착·출발 시간, 운영일을 함께 맞추기 어려워요. 날짜나 시간대를 조정해 볼까요?",
                     related=[],discovery=[])
        return
    if variants:
        state["message"] = (f"같은 핵심 장소를 중심으로 식사와 다음 날 경험이 다른 {len(selected)}개 코스를 준비했어요."
                            if len(core_candidates)==1 and len(selected)>1 else f"야간 활동을 담은 코스 {len(selected)}개를 준비했어요.")
    else:
        state["message"] = f"여행 기간에 맞춰 {len(selected)}개 코스를 골랐어요."
    if any(slot["status"]=="missing" for c in selected for d in c["days"] for slot in d["slots"]):
        state["message"] += " 아직 채우지 못한 시간은 날짜별로 이유를 남겼어요."
    # 다른 후보의 장소를 같은 여행의 대안에 반복하지 않는다.
    occupied = set(pool["seen"])
    for name in ("related","discovery"):
        extra = []
        for raw in state.get(name,[]):
            if occupied.intersection(raw["stop_ids"]) or not available_core(raw,state):
                continue
            restricted = {**pool,"catalog":[p for p in pool["catalog"] if p[0].id not in occupied]}
            course = compose(raw,state,restricted,0)
            if course:
                extra.append(course)
                occupied.update(course["stop_ids"])
        state[name] = extra
