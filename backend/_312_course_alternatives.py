"""서울 추천의 검증된 기존 순위를 보존하고 빈 순위만 실제 공개 장소로 편성한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합·목록 순회.
[PnJ 적용] 073의 조회·날짜 검산 결과를 받아 후보별 장소를 대조하고 대안의 미확인 조건을 돌려준다.
"""
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

from . import _053_tourism_mcp as catalog
from . import _061_personalization as scoring
from . import _067_course_schedule as schedule
from . import _241_daily_itinerary as daily
from . import _245_style_schedule as density
from . import _296_stay_scope as scope


# 079의 한국관광공사 공개 ID. 조회 서버와 통합 목록 없이도 원본 레코드의 출처·좌표를
# 다시 검증한다. 날짜마다 휴무와 이동을 다시 계산하므로 시간표 자체는 저장하지 않는다.
RESERVE = (
    "2706762", "3065938", "948730", "130525", "1059479", "126513", "130416", "1196862",
    "129831", "1054888", "2756578", "2784696", "129818", "3446770", "2733968", "2743742",
    "130920", "3458259", "3056156", "129833", "2743854", "2840190", "2759990", "1196897",
    "130772", "2611568", "1195655", "130174", "3454540", "2763751", "1116132", "3043794",
    "2741626", "2741571", "2839542", "2741605", "2756126", "1105911", "3441464",
)
AREAS = {"홍대":"마포구", "망원":"마포구", "성수":"성동구", "서울숲":"성동구", "이태원":"용산구",
         "여의도":"영등포구", "잠실":"송파구", "인사동":"종로구", "명동":"중구", "신촌":"서대문구"}
# 자치구가 맞닿은 권역은 탐색 우선순위다. 거리나 대중교통 소요시간의 근거로 쓰지 않는다.
BORDERS = (
    "종로 은평 서대문 중 성북 동대문", "중 서대문 마포 용산 성동 동대문", "용산 마포 서초 강남 동작 성동 영등포",
    "성동 동대문 광진 강남", "광진 중랑 동대문 강동 송파 강남", "동대문 중랑 성북", "중랑 노원 성북",
    "성북 노원 강북", "강북 도봉 노원", "도봉 노원", "은평 서대문 마포", "서대문 마포",
    "마포 강서 영등포", "양천 강서 구로 영등포", "강서 영등포", "구로 금천 영등포",
    "금천 관악 영등포", "영등포 동작 관악", "동작 관악 서초", "관악 서초", "서초 강남", "강남 송파", "송파 강동",
)
CATEGORIES = {
    "클럽":r"클럽|클러빙|night\s*clubs?|clubs?", "미술관":r"미술관|art museums?|galleries",
    "박물관":r"박물관|museums?", "산책":r"산책|걷기|walks?", "쇼핑":r"쇼핑|shopping",
    "카페":r"카[페폐]|커피숍|caf[eé]s?", "전시":r"전시|exhibitions?", "야외":r"야외(?:\s*산책)?|outdoor",
}
DECLINE = re.compile(r"^(?:에는|에서|에|은|는|을|를|도|만|\s|방문|일정|절대|전부|모두)*(?:빼|제외|피하|피해|금지|싫|말고|안\s*(?:가|갈|할)|가지\s*않|가기\s*싫|하지\s*않)")
BEFORE = re.compile(r"\b(?:avoid|exclude|except|skip|excluding|without|no|don't visit|not visiting)\s+(?:[\w' -]+\s+and\s+)?(?:(?:the|any|all)\s+)?$",re.I)
DAY = re.compile(r"첫[째날]|이튿|둘째|셋째|마지막\s*날|\d+\s*일차|day\s*\d",re.I)
SAFE = {"접근 확인", "식품 확인", "동반 좌석 확인", "이동수단 확인", "금주 시설", "입장 확인"}
ACTIVITIES = {"전시","휴식","카페","산책","쇼핑","춤","클럽","독서","야경","체험","공연 관람","식사"}
BAD_DATA = (OSError, ValueError, TypeError, KeyError)


def normalized(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value or "").casefold())


def identity(p):
    """자료 ID와 표시명·영문명 어느 쪽이 겹쳐도 복제 방문으로 센다."""
    keys = {"id:" + normalized(p["id"])}
    for field in ("name_ko", "name_en"):
        name = p.get(field) or ""
        for alias in (name, re.sub(r"\([^()]+\)$", "", name)):
            if len(normalized(alias)) >= 2:
                keys.add("name:" + normalized(alias))
    if p.get("provider_id") and p.get("source"):
        keys.add("provider:" + normalized(p["source"]) + ":" + normalized(p["provider_id"]))
    return keys


def declined(text, pattern):
    """대상 바로 앞뒤의 거절만 적용한다. ‘다시 가도 좋아’ 등 명시적 철회는 뒤에서 적용한다."""
    state = False
    for hit in re.finditer(pattern, text, re.I):
        tail = text[hit.end():]
        if DECLINE.match(tail) or BEFORE.search(text[:hit.start()]):
            state = True
        elif re.match(r"[은는을를도 ]*(?:다시\s*)?(?:괜찮|가도\s*좋|넣어|포함)",tail):
            state = False
    return state


def refused(p, words, omitted):
    if p["id"] in omitted:
        return True
    for value in [p.get("name_ko"), p.get("name_en")]:
        if not value:
            continue
        # 부호·공백만 다른 표기와 NB2 같은 영숫자 상호를 별칭으로 비교한다.
        aliases = [value, *re.findall(r"\b(?=[a-zA-Z0-9]*\d)[a-zA-Z][a-zA-Z0-9]{2,}\b", value)]
        for alias in aliases:
            if normalized(alias) in words[1] and declined(words[0], r"[\W_]*".join(normalized(alias))):
                return True
    return False


def forbidden(p, avoid):
    tags = set(p.get("activities", []))
    if tags & (avoid - {"음주"}) or p.get("district") in avoid:
        return True
    if ("야외" in avoid and p.get("outdoor")) or ("실내" in avoid and p.get("indoor")):
        return True
    title = " ".join(str(p.get(k) or "") for k in ("name_ko", "name_en", "category"))
    return any(re.search(pattern, title, re.I) for tag,pattern in CATEGORIES.items() if tag in avoid)


def reserved_places():
    path = Path(__file__).with_name("079_seoul_places.json")
    if not path.exists():
        path = catalog.CATALOG.with_name(path.name)
    rows = json.loads(path.read_text(encoding="utf-8-sig"))["places"]
    ids = {"kto:" + ident for ident in RESERVE}
    for row in rows:
        if row.get("id") in ids:
            try:
                yield catalog.Place.model_validate(row)
            except ValueError:
                continue


def district(text, state):
    area = state.get("district")
    for word in state.get("mind",{}).get("context",{}).get("place",[]):
        area = next((d for d in catalog.DISTRICTS if word in (d,d[:-1])), AREAS.get(word,area))
    names = {d:d for d in catalog.DISTRICTS} | {d[:-1]:d for d in catalog.DISTRICTS if d!="중구"} | AREAS
    hits = [(text.rfind(k), d) for k,d in names.items() if k in text and not declined(text,k)]
    return max(hits)[1] if hits else area


def next_to(a, b):
    for row in BORDERS:
        head, *others = row.split()
        if (a[:-1]==head and b[:-1] in others) or (b[:-1]==head and a[:-1] in others):
            return True
    return False


def day_rules(state, i, words, avoid):
    """일차별 희망과 회피를 분리한다. 날짜를 정해 둔 뒤의 거절은 그날의 조건으로만 읽는다."""
    segment = (state.get("segments") or [state]*len(state["dates"]))[i-1] or {}
    spec = state.get("bounds",{}).get("request_days",{}).get(i,{})
    mind = next((r["state"] for r in state.get("day_decisions",[]) if r["day_index"]==i),segment.get("mind",{}))
    _, required, avoided, _ = daily.day_context(state,i)
    avoided = set(avoided) | avoid | set(mind.get("avoided",[]))
    required = set(required) | set(mind.get("required",[]))
    goals = set(mind.get("desired",[])) | (required & ACTIVITIES) | set(mind.get("visit_requests",{}))
    goals.update(state.get("mind",{}).get("visit_requests",{}))
    text = segment.get("text") or (words if not state.get("segments") else "")
    for tag,pattern in CATEGORIES.items():
        if declined(text, pattern):
            avoided.add(tag)
        elif tag != "야외" and re.search(pattern,text,re.I):
            goals.add({"박물관":"박물관 탐방","미술관":"미술 감상"}.get(tag,tag))
    if re.search(r"고궁|궁궐|palace",text,re.I):
        goals.add("역사")
    goals.update({"조깅":"산책","기념품":"쇼핑","점심":"식사","저녁":"식사"}.get(t,t)
                 for t in spec.get("tasks",[]) if t not in {"체크아웃","귀가"})
    goals -= avoided
    area = spec.get("district") or district(text,segment) or district(words,state)
    ceilings = [n for n in (spec.get("budget"), segment.get("budget"), state.get("budget")) if n is not None]
    return dict(goals=goals, required=required-ACTIVITIES-{"오후","오전","오늘","내일"}, avoided=avoided,
                budget=min(ceilings,default=None), area=area, spec=spec,
                afternoon="오후" in required, morning="오전" in required)


def candidates(rows, rule, facts, when, reserve, counts):
    goals, area = rule["goals"],rule["area"]
    related = {label for goal in goals for label in scoring.RELATED_ACTIVITIES.get(goal,())}
    if goals & {"독립서점","서점","만화방"}:
        related.add("독서")
    if goals & {"박물관 탐방","미술 감상"}:
        related.add("전시")
    # 업종제외는 실제 방문의 업종/활동으로 걸러 낸다. 금주·접근성은 미확인도 탈락시킨다.
    hard = rule["avoided"] - set(CATEGORIES) - (ACTIVITIES - {"음주"}) - set(catalog.DISTRICTS)
    ctx = [],sorted(rule["required"]),sorted(hard),[]
    filters = catalog.SearchFilter()
    pool = []
    for p, data, keys, tags in rows:
        if forbidden(data,rule["avoided"]):
            counts["excluded"] += 1
            continue
        detail = facts["places"].get(p.id,{})
        if not schedule.neighbor_allowed(p,detail,ctx,filters,when,False,strict=True):
            counts["conditions_or_date"] += 1
            continue
        if rule["budget"] is not None:
            fee,_ = schedule.fee_for(p,detail)
            if fee is None or fee>rule["budget"] or schedule.stop_role(p) in {"meal","cafe"}:
                counts["budget"] += 1
                continue
        matched = len(goals & tags)
        similar = bool(matched or related & tags)
        index = RESERVE.index(p.id[4:]) if p.id.startswith("kto:") and p.id[4:] in RESERVE else len(RESERVE)
        if reserve or not similar and (index<len(RESERVE) or "음주 없는 활동" in tags and "음주" in rule["avoided"]):
            band = 3
        elif not similar:
            # 보조 방문과 추후 카페·전시 교체가 가능한 지점. 핵심 방문으로 승격하지 않는다.
            band = 4
        else:
            band = 2 if not area else 0 if p.district==area else 1 if next_to(p.district,area) else 2
        priority = (band, -matched, p.district!=area, None in (p.lat,p.lon), index, p.id)
        pool.append((priority,p,data,keys,tags))
    return sorted(pool,key=lambda row:row[0])


def draft_day(i, stamp, rule, pool, facts, occupied, bounds, settings, remaining):
    """067의 실제 출처·체류시간, 241의 운영 창과 245의 이동 구간으로 하루를 다시 짠다."""
    when = date.fromisoformat(stamp) if stamp else None
    spec = rule["spec"]
    mode = bounds.get("mode") or settings.get("mode","walk")
    start = max([0, *(schedule.minutes(v) for v in
                (spec.get("start_after"), spec.get("sleep_until"),settings.get("start_time")) if v)])
    if i==1 and bounds.get("arrive") is not None:
        start = max(start,bounds["arrive"]+45)
    end = bounds.get("limit",1440)
    if rule["afternoon"]:
        start = max(start,780)
    if rule["morning"]:
        end = min(end,720)
    if settings.get("duration_minutes"):
        end = min(end,(start or 600)+settings["duration_minutes"])
    change = bounds.get("place_changes",{}).get(i,{})
    fixed = list(settings.get("requested_stop_ids",[]))
    if settings.get("fixed_place_id") and settings["fixed_place_id"] not in fixed:
        fixed.append(settings["fixed_place_id"])
    # 직접 정한 약속, 출발지, 특정 지점은 067에서 함께 검산한다. 담을 수 없는 경우 생략하지 않는다.
    if fixed or settings.get("origin_id") or settings.get("duration_minutes"):
        from ._015_intent import MindState
        available = [data for _,p,data,keys,_ in pool if p.id in fixed or not keys & occupied]
        for priority,p,data,keys,tags in pool:
            if keys & occupied and p.id not in fixed:
                continue
            local = dict(settings,date=stamp,requested_stop_ids=fixed,budget_won=remaining,strict_conditions=True)
            course,_ = schedule.build_course({"place":data},available,facts,local,MindState(),catalog.SearchFilter())
            if course:
                day = course["days"][0]
                day["day_index"] = i
                day["_edit_scope"].update(fixed_ids=fixed,required=sorted(rule["required"]),avoided=sorted(rule["avoided"]))
                return day,priority[0]
        return None
    day = dict(day_index=i,date=stamp,stops=[],slots=[],legs=[],options=[],checks=[],mode=mode,free_day=False,
               fixed_free=change.get("fixed_free",[]) + spec.get("fixed_free",[]))
    must = set(change.get("include",[]))
    other_day = {pid for n,values in bounds.get("place_changes",{}).items() if i!=n for pid in values.get("include",[])}
    previous = None
    used = set(occupied)
    local = {"facts":facts["places"],"budget":remaining}
    # 같은 지역의 가까운 두 번째 방문을 넣을 때도 앞 장소와의 실제 순서로 다시 계산한다.
    for priority,p,data,keys,tags in sorted(pool,key=lambda entry:entry[1].id not in must):
        if (keys & used and p.id not in must) or p.id in change.get("exclude",[]) or p.id in other_day:
            continue
        if not previous and priority[0]==4 and p.id not in must:
            continue
        if previous and (tags & {"클럽","야간 활동","음주"} or set(previous.activities) & tags & {"식사","카페","독서"}):
            continue
        if previous and catalog.separation_km(previous,p)>schedule.NEARBY_KM:
            continue
        detail = facts["places"].get(p.id,{})
        role = schedule.stop_role(p) if previous else "anchor"
        fee,_ = schedule.fee_for(p,detail)
        if remaining is not None and (fee is None or fee>remaining):
            continue
        duration = schedule.stay_for(p,detail,role).get("max_minutes")
        if not duration:
            continue
        cursor = start
        if previous:
            leg = density.route(previous.model_dump(),data,mode,facts)
            if leg["travel_min"] is None:
                continue
            cursor = start+leg["travel_min"]+schedule.BUFFER_MINUTES+schedule.FREE_MINUTES
        else:
            if "야간 활동" in tags or "클럽" in tags:
                cursor = max(start,1320)
            elif end>=600+duration:
                cursor = max(start,600)
        timing = daily.opportunity(p,detail,when,cursor,duration,end)
        for pause in sorted(day["fixed_free"],key=lambda s:s["from"]):
            if timing and timing[0]<schedule.minutes(pause["to"]) and timing[0]+duration>schedule.minutes(pause["from"]):
                timing = daily.opportunity(p,detail,when,schedule.minutes(pause["to"]),duration,end)
        if not timing:
            continue
        if previous:
            day["legs"].append(leg)
        else:
            source = min(priority[0],3)
        start = daily.visit(day,p,role,"주변 방문" if previous else "대안 방문",timing,duration,previous,local)
        if p.id in must:
            daily.requests.required(day,"직접 지정하신 지점이에요.")
        used.update(keys)
        if remaining is not None:
            remaining -= fee
        if previous or settings.get("single_stop") or "야간 활동" in tags:
            break
        previous = p
    if not day["stops"] or not must.issubset(s["place"]["id"] for s in day["stops"]):
        return None
    if day["fixed_free"]:
        day.update(window_start=min(day["slots"][0]["from"],*(s["from"] for s in day["fixed_free"])),
                   window_end=max(day["slots"][-1]["to"],*(s["to"] for s in day["fixed_free"])))
    daily.finish(day)
    day["_edit_scope"] = dict(ids=[p.id for _,p,*_ in pool if p.id not in change.get("exclude",[])],
                              required=sorted(rule["required"]),avoided=sorted(rule["avoided"]),
                              fixed_ids=sorted(must),budget=rule["budget"],total_budget=bounds.get("total_budget"))
    return day,source


def alternate(state, rules, pools, facts, occupied, settings, counts):
    dates = state["dates"]
    bounds = dict(state.get("bounds",{}),total_budget=state.get("budget"))
    days, bands, used = [], [], set(occupied)
    remaining = state.get("budget")
    for i,(stamp,rule,pool) in enumerate(zip(dates,rules,pools),1):
        if i in bounds.get("free",[]):
            days.append(dict(day_index=i,date=stamp,stops=[],slots=[],legs=[],free_day=True,allocation="requested"))
            continue
        if i==len(dates) and bounds.get("leave") is not None:
            bounds["limit"] = bounds["leave"]-60
        allowance = min((n for n in (remaining, rule["budget"]) if n is not None),default=None)
        draft = draft_day(i,stamp,rule,pool,facts,used,bounds,settings,allowance)
        if not draft:
            counts["no_day"] += 1
            if bands and not rule["spec"] and not bounds.get("place_changes",{}).get(i):
                # 다른 날짜의 장소를 복제하지 않는다. 한 건이라도 실제 방문이 있는 여행만 보존한다.
                days.append(dict(day_index=i,date=stamp,stops=[],slots=[],legs=[],free_day=False,allocation="incomplete"))
                daily.add_reason(days[-1],"missing","방문 미정","날짜와 방문 조건을 지키는 다른 장소를 확인하지 못했어요.")
                continue
            return None
        day,band = draft
        days.append(day)
        bands.append(band)
        if remaining is not None:
            remaining -= day["cost"]["known_won"]
        for stop in day["stops"]:
            used.update(identity(stop["place"]))
    if not bands:
        return None
    stops = [s for d in days for s in d["stops"]]
    ids = [s["place"]["id"] for s in stops]
    if len(ids)!=len(set(ids)):
        return None
    source = ("same","adjacent","city","reserve")[max(bands)]
    reason = {"same":"같은 지역에서 비슷한 활동을 찾았어요.", "adjacent":"인접 자치구까지 넓혀 찾았어요.",
              "city":"서울 안에서 비슷한 활동을 찾았어요.", "reserve":"공개 자료로 확인한 서울 방문지예요."}[source]
    checks = list(dict.fromkeys(c for s in stops for c in s["checks"]))
    missing = []
    daily_fit = []
    for day,rule in zip(days,rules):
        if not day["stops"]:
            continue
        tags = set().union(*(scoring.features(catalog.Place.model_validate(s["place"])) for s in day["stops"]))
        goals = rule["goals"]
        missing.extend(sorted(goals-tags))
        daily_fit.append(dict(positive_coverage={"requested":sorted(goals),"matched":sorted(goals & tags)}))
        if rule["area"] and day["stops"][0]["place"]["district"]!=rule["area"]:
            checks.append(f"{day['day_index']}일차는 {rule['area']} 밖의 방문지예요.")
    if missing:
        checks.append("확인하지 못한 희망 활동 · " + "·".join(dict.fromkeys(missing)))
    # 개인화 점수를 계산하지 않은 안은 미산정으로 둔다. 확인한 요청 중 일치가 0인 경우만 0을 쓴다.
    score = 0.0 if missing and not any(f["positive_coverage"]["matched"] for f in daily_fit) else None
    if bounds.get("stay_choice") and len(days)>=3:
        daily.requests.stay_details(days,bounds["stay_choice"])
    room = scope.room_conditions(state["mind"].get("stay_tags",[]))
    tags = state["mind"].get("stay_tags",[])
    needs_room = bool(room or state.get("stay") or state.get("lodging") or "숙박 희망" in tags or
                      state.get("dining",{}).get("lodging") or "호텔 체크인" in state.get("sequence",[]))
    if room:
        checks.insert(0,scope.room_message(room))
    elif needs_room:
        checks.insert(0,"숙소와 객실 조건은 미확인이에요. 방문 장소부터 확인해 주세요.")
    if state.get("dining") or state.get("sequence"):
        checks.append("요청하신 식사와 방문 순서는 확인이 필요해요.")
    title = " · ".join(d["stops"][0]["place"]["name_ko"] for d in days if d["stops"])
    fixed = [{"place_id":settings["fixed_place_id"],"time":settings["fixed_time"]}] if settings.get("fixed_place_id") else []
    return dict(kind="multi_day" if len(days)>1 else "multi_stop" if len(stops)>1 else "single_place",
                alternative=True, alternative_source=source, partial=True, days=days, stop_ids=ids, checks=checks,
                unmet_activities=list(dict.fromkeys(missing)), stay_unconfirmed=needs_room,
                concept=title,daily_story=reason,reasons=[reason],match_kind="alternative",match_reason=reason,
                timing_status="conditional", date=dates[0],end_date=dates[-1],fixed=fixed,
                start_time=settings.get("start_time"),origin_id=settings.get("origin_id"),
                personalization={"score":score,"components":{},"daily":daily_fit},
                cost={"known_won":sum(d.get("cost",{}).get("known_won",0) for d in days),
                      "unknown_count":sum(d.get("cost",{}).get("unknown_count",0) for d in days)})


def complete(state, words, *, settings=None):
    """유효한 추천 단계에서만 실행한다. 일반 순위와 대안 수, 단계별 탈락 수만 진단용으로 반환한다."""
    if not state.get("dates") or state.get("day_conflict"):
        return
    tags = set(state["mind"].get("stay_tags",[]))
    room_query = scope.room_conditions(tags) or "호텔 필수 미확인" in tags
    if state["status"] not in {"ok","empty","unavailable"} and not (
            state["status"] in {"clarify","pending_stay"} and room_query):
        return
    if tags & {"집에서 휴식","외출 없는 휴식","객실만"}:
        return
    if tags & SAFE:
        if "접근 확인" in tags and not state["options"]:
            state["message"] = "계단·단차 등 접근 조건을 확인한 방문지가 부족해요. 이용 가능한 출입구와 동선을 시설에 확인해 주세요."
        return
    if ("예약 유지" in tags and not state.get("bounds")) or any(state.get("stay",{}).get("hotel_choices",{}).values()):
        return
    if not state["options"] and re.search("식단|교차 접촉|캠핑장 이름|숙소 기준 거리",state.get("message","")):
        return
    text = "\n".join(words)
    # 특정 날짜에만 제외한 지점은 다른 날의 지정 방문을 지우지 않는다.
    scoped_changes = state.get("bounds",{}).get("place_changes",{})
    global_names = "\n".join(w for w in words if not scoped_changes or not DAY.search(w))
    scan = global_names, normalized(global_names)
    avoid = set(state.get("earlier_turn",{}).get("avoided_districts",[])) | set(state.get("excluded_districts",[]))
    global_text = "\n".join(w for w in words if not DAY.search(w))
    avoid.update(k for k,pattern in CATEGORIES.items() if declined(global_text,pattern))
    avoid.update(d for d in catalog.DISTRICTS if declined(global_text,d))
    if re.search(r"(?:입장료|관람료).{0,8}무료.{0,12}만|무료\s*(?:입장|전시|공연)만",text):
        state["budget"] = 0
    rules = [day_rules(state,i, text, avoid) for i in range(1,len(state["dates"])+1)]
    settings = settings or {"single_stop":state.get("purpose",{}).get("single",False)}
    counts = Counter()
    omitted = set(getattr(state.get("turn"),"omit",[]))
    choices, occupied, signatures = [],set(),[]
    def valid(course):
        keys = []
        for day,rule in zip(course["days"],rules):
            skipped = scoped_changes.get(day["day_index"],{}).get("exclude",[])
            for stop in day["stops"]:
                p = stop["place"]
                if p["id"] in skipped or refused(p,scan,omitted) or forbidden(p,rule["avoided"]):
                    counts["excluded"] += 1
                    return False
                keys.append(identity(p))
        if not keys or any(len(prior)==len(keys) and all(any(k & j for j in prior) for k in keys)
                           for prior in signatures):
            counts["duplicates"] += 1
            return False
        signatures.append(keys)
        occupied.update(*keys)
        return True
    for course in state["options"]:
        if len(choices)<3 and valid(course):
            choices.append(course)
    before = len(choices)
    report = dict(candidates=len(state["options"]),original=before,supplements=0)
    state["course_coverage"] = report
    state["options"] = choices
    if before==3:
        return
    unavailable = state["status"]=="unavailable"
    try:
        facts = catalog.course_facts()
        if not isinstance(facts["places"],dict) or not isinstance(facts["legs"],list):
            raise ValueError
    except BAD_DATA:
        state.update(status="unavailable",options=[],message="서울 일정 자료를 읽을 수 없어요. 자료를 복구한 후 다시 추천해 주세요.")
        return
    for reserve in ([True] if unavailable else [False,True]):
        rows = []
        try:
            records = list(reserved_places()) if reserve else catalog.route_places(daily=True)
        except BAD_DATA:
            counts["read_error"] += 1
            continue
        seen = set()
        for p in records:
            if (p.kind!="place" or p.district not in catalog.DISTRICTS or not p.activity_basis
                    or None in (p.lat,p.lon) and (reserve or "음주 없는 활동" not in p.activities)
                    or set(p.activities) & {"숙박","편의점","캠핑"}):
                continue
            data = p.model_dump()
            keys = identity(data)
            if keys & seen or refused(data,scan,omitted):
                counts["duplicate_or_excluded"] += 1
                continue
            seen.update(keys)
            rows.append((p,data,keys,scoring.features(p)))
        pools = [candidates(rows,rule,facts,date.fromisoformat(stamp) if stamp else None,reserve,counts)
                 for rule,stamp in zip(rules,state["dates"])]
        # 일정 검산에서 탈락해도 다른 실제 장소를 탐색한다. 같은 후보를 무한히 되풀이하지 않는다.
        for _ in range(min(len(rows),32)):
            draft = alternate(state,rules,pools,facts,occupied,settings,counts)
            if not draft:
                break
            if not valid(draft):
                counts["not_distinct"] += 1
                break
            if any(density.build(draft,style,facts=facts)["mode_summary"]["status"]=="conflict" for style in density.DENSITY):
                counts["schedule"] += 1
                continue
            choices.append(draft)
            if len(choices)==3:
                break
        if len(choices)==3:
            break
    for rank,course in enumerate(choices,1):
        course["rank"] = rank
    report.update(supplements=len(choices)-before,excluded=dict(counts))
    for group in ("related","discovery"):
        state[group] = [c for c in state.get(group,[]) if not any(identity(s["place"]) & occupied
                        for d in c["days"] for s in d["stops"])]
    if len(choices)<3:
        reason = ("일반·예비 서울 장소 자료를 읽을 수 없어요. 자료를 복구한 뒤 다시 시도해 주세요."
                  if counts["read_error"] else "날짜와 필수·제외 조건을 지키는 서로 다른 세 코스를 확인하지 못했어요. 가능한 날짜나 방문 지역을 조정해 주세요.")
        state.update(status="unavailable" if unavailable or counts["read_error"] else "empty",message=reason)
        return
    message = "대안을 포함해 세 코스를 준비했어요." if before else "확인한 서울 방문지로 대안 코스 세 개를 준비했어요."
    if unavailable:
        message = "관광 조회에 연결되지 않아 저장된 서울 장소 자료로 대안 코스 세 개를 준비했어요."
    if room_query:
        message += " " + (scope.room_message(scope.room_conditions(tags)) if scope.room_conditions(tags)
                         else "객실 조건은 확인이 필요해요.")
    if state.get("dining"):
        message += " " + state["message"]
    state.update(status="ok",message=message)
