"""편집 범위와 공개 장소를 대조해 기존 방문 사이에 한 곳을 제안한다. 저장 권한은 260이 확인한다.

[수업 기반] 01_Python/01_basic.py 69~83행 목록·사전, 08 LangGraph AI Agent/
02 langgraph_conditional_edge.py 94~110행 결과 분기, 09 MCP 연동/01 github_mcp_client.py 38~74행.
[PnJ 적용] 053의 공개 조회 결과와 067·245의 날짜·경로·편성 근거를 재사용한다.
"""
import re
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

from . import _053_tourism_mcp as catalog
from . import _067_course_schedule as schedule
from . import _237_route_places as public
from . import _245_style_schedule as modes
from . import _260_trip_edit as edit


PERIODS = {"아침": (360,660), "오전": (0,720), "점심": (660,900),
           "오후": (720,1080), "저녁": (1020,1320), "밤": (1200,1800)}
MEAT = re.compile(r"삼겹살|목살|생갈비|갈비살|돼지갈비|소갈비(?!탕|찜)|양갈비|소금구이|꽃등심|한우(?:구이|등심|안심)|고기구이|숯불구이")
SPECIFIC = {"삼겹살":"삼겹살","목살":"목살","소고기":"소고기|쇠고기|한우|소갈비",
            "돼지고기":"돼지고기|돼지갈비|돼지삼겹살|돼지목살","한우":"한우"}
MEALS = {"고깃집","국밥집","식사","카페","빵집","편의점","와인바","주점","디저트","치킨집"}
CLOCK = r"((?:[01]?\d|2[0-3]):[0-5]\d|24:00)"
SPAN = CLOCK + r"\s*[~–-]\s*(?:익일\s*)?" + CLOCK


def chicken_item(basis):
    """표시 근거가 되는 메뉴 이름만 꺼낸다. 치킨 샌드위치나 치킨까스는 별도 메뉴다."""
    for row in re.split(r"[,/·]", (basis or "").partition("메뉴")[2]):
        if re.search(r"중단|품절|종료|판매\s*안|미확인|대체육|비건|채식|메뉴\s*없", row):
            continue
        item = re.search(r"[\w가-힣]*(?:치킨|통닭)(?=\s*(?:$|등|세트|한\s*마리|반\s*마리|\(|\d|·))", row)
        if item:
            return item[0]
    return ""


def matches(p, kind, dish=""):
    """상호의 고기·카페 글자만으로 판단하지 않고 공개 메뉴·업종을 대조한다."""
    tags = set(p.activities)
    menu = p.activity_basis or ""
    meal = "식사" in tags and p.category in ("음식점","식사","일반음식점","고깃집","국밥집","치킨집")
    if kind == "치킨집":
        return meal and bool(chicken_item(menu))
    if kind in ("수영","체험","쇼핑","디저트"):
        return bool(tags & {"수영":{"수영","수영장"},"체험":{"체험","체험 프로그램"},
                            "쇼핑":{"쇼핑","쇼핑몰"},"디저트":{"디저트"}}[kind])
    if kind == "주점":
        return bool(tags & {"주점","호프","펍"} or p.category in {"주점","펍","호프"})
    if kind == "와인바":
        return "와인바" in tags or p.category=="와인바" or "와인바" in menu
    if kind == "고깃집":
        # 고기 식사에는 돈가스·보쌈도 포함된다. 품절·중단·대체육은 메뉴별로 237에서 먼저 거른다.
        dishes = re.split(r"[,/·]",menu.partition("메뉴")[2])
        grills = [d for d in dishes if MEAT.search(d) and public.meat_menu("메뉴 "+d)
                  and not re.search(r"찜|백반|전골|탕|비빔밥|덮밥|볶음밥|김밥|라면",d)]
        if dish:
            return meal and any(re.search(SPECIFIC[dish],d) for d in grills)
        return meal and ("고깃집" in tags or bool(grills))
    if kind == "국밥집":
        return meal and ("국밥" in tags or "국밥" in menu)
    if kind == "식사":
        return meal
    if kind == "빵집":
        return bool(tags & {"제과점","빵집","베이커리"} or
                    (p.category in ("음식점","카페") and re.search(r"베이커리|식빵|크루아상|소금빵|바게트",menu)))
    return bool(tags & {"카페":{"카페"},"편의점":{"편의점"},
                        "산책":{"산책"},"전시":{"전시","박물관","미술관"}}.get(kind,set()))


def candidates(source, index, facts, kind, exclude, target, dish):
    day = source["days"][index]
    scope = day["_edit_scope"]
    allowed = set(scope["ids"]) - set(source["stop_ids"]) - {exclude}
    # 공급처가 달라도 같은 상호와 주소로 올라온 지점은 두 번 제안하지 않는다.
    used = {(s["place"].get("name_ko"),s["place"].get("address")) for d in source["days"]
            for s in d["stops"] if s["place"].get("address")}
    if kind in MEALS and scope.get("food_check"):
        return
    limits = []
    for cap, days in ((scope.get("budget"), [day]), (scope.get("total_budget"), source["days"])):
        if cap is not None:
            limits.append(cap-sum(s.get("fee_won") or 0 for d in days for s in d["stops"]
                                  if edit.place_id(s) != target))
    for p in catalog.route_places(daily=True):
        if p.id not in allowed or p.kind!="place" or p.meeting_start or p.reservation:
            continue
        if (p.name_ko,p.address) in used:
            continue
        tags = set(p.activities)
        if tags & {"숙박","음주"} or not matches(p,kind,dish):
            continue
        if scope.get("crowd") == "avoid_sparse" and tags & {"한산","한적","고요한 곳"}:
            continue
        if scope.get("crowd") == "avoid_crowds" and tags & {"혼잡","붐비는 곳"}:
            continue
        info = facts["places"].get(p.id,{})
        fee = schedule.fee_for(p,info)[0]
        if limits and (kind in MEALS or fee is None or fee>min(limits)):
            continue
        role = "meal" if kind in {"고깃집","국밥집","식사","치킨집"} else schedule.stop_role(p)
        stop = schedule.make_stop(p,role,info,None)
        stop["required"] = True
        yield p, stop, info


def window(day, p, info, low, high, stay):
    """구조화 영업 근거를 우선한다. 준비시간은 제외하고 주문 종료를 입장 상한으로 쓴다."""
    raw = (p.hours or "").strip(" -")
    raw = re.sub(r"\s*\((마지막 주문|라스트오더)\s*([0-9:]+)\)$",r"- \1 \2",raw)
    special = re.fullmatch(SPAN + r"(?:\s*-\s*준비시간\s*" + SPAN +
                           r")?(?:\s*-\s*(?:마지막 주문|라스트오더)\s*" + CLOCK + r")?",raw)
    data = p.model_dump()
    if not (data.get("opening_windows") or info.get("opening_windows")):
        if special:
            a,b,c,d,cut = special.groups()
            if a==b or c and not modes.minute(a)<modes.minute(c)<modes.minute(d)<modes.minute(b):
                return None
            hours = [(a,c),(d,b)] if c and d else [(a,b)]
            data["opening_windows"] = [dict(open=x,close=y,last_entry=cut) for x,y in hours]
        elif raw in ("상시 개방","상시개방","24시간","24시간 영업","상시","상시 이용"):
            return [(low,high-stay)] if low+stay<=high else []
        else:
            # 요일에 따라 시간이 다른 경우 해당 요일의 근거만 사용한다.
            days = "월화수목금토일"
            ranges = re.findall(r"([월화수목금토일])요일~([월화수목금토일])요일\s*"+SPAN,raw)
            if not ranges or re.search(r"휴게|휴식|준비|브레이크|주문|라스트|마감",raw):
                return None
            data["opening_windows"] = [
                dict(open=a,close=b,weekdays=[i for i in range(7) if
                     (i-days.index(first))%7 <= (days.index(last)-days.index(first))%7])
                for first,last,a,b in ranges]
    return modes.bounds(day,data,info,stay,low,high,None)[0]


def gaps(day, target):
    """기존 이동은 대체한다. 대기·휴식·퇴실처럼 쓰면 안 되는 시간은 경계로 쪼갠다."""
    rows = day["slots"]
    pos = left = 0
    while left < len(rows):
        right = left
        found = False
        while right < len(rows):
            row = rows[right]
            if row["status"]=="visit" and target and row["id"]==target:
                found = True
            elif row["status"] not in {"free","travel","buffer"}:
                break
            right += 1
        if left < right and bool(target)==found:
            block = rows[left:right]
            legs = [r["leg"] for r in block if r["status"]=="travel"]
            start = modes.interval(block[0])[0]
            end = modes.interval(block[-1])[1]
            # 경로 미정과 귀환 구간은 남는 시간으로 보지 않는다.
            if (None not in (start,end) and start<end and
                    not any(r.get("minutes") is None or r.get("fixed") and not day.get("fixed_free")
                            for r in block) and
                    sum(r["minutes"] for r in block)==end-start and
                    not any(l.get("return") or l.get("travel_min") is None for l in legs)):
                yield pos,left,right,start,end,legs
        pos += int(found)
        if right < len(rows):
            pos += int(rows[right]["status"]=="visit")
        left = right+1


def links(day, gap, places, stop, facts, replacing):
    pos,left,right,start,end,legs = gap
    stops = day["stops"]
    following = pos+int(replacing)
    a = stops[pos-1]["place"] if pos else None
    b = stops[following]["place"] if following<len(stops) else None
    # 실제 이동의 양 끝을 사용한다. 숙소 출발이나 퇴실로 중간에 위치가 바뀔 수 있다.
    p = stop["place"]
    if legs:
        if replacing:
            key = edit.place_id(stops[pos])
            # 대기·예약 등으로 구간이 끊기면 지운 장소로 가는 기존 이동이 남을 수 있다.
            if any(key in (r.get("leg",{}).get("from_id"),r.get("leg",{}).get("to_id"))
                   for r in day["slots"][:left]+day["slots"][right:] if r["status"]=="travel"):
                return
        if not replacing or legs[0]["from_id"]!=stops[pos]["place"]["id"]:
            a = places.get(legs[0]["from_id"])
            if not a:
                return
        if not replacing or legs[-1]["to_id"]!=stops[pos]["place"]["id"]:
            b = places.get(legs[-1]["to_id"])
            if not b:
                return
    elif a and b and a["id"]!=b["id"]:
        return
    near = (a,b,stops[pos]["place"] if replacing else None)
    if not any(x and catalog.separation_km(modes.point(p),modes.point(x))<=2 for x in near):
        return
    mode = legs[0]["mode"] if legs else day.get("mode") or (day.get("legs") or [{}])[0].get("mode","walk")
    if mode not in schedule.TRAVEL_MODES:
        return
    incoming = modes.route(a,p,mode,facts) if a else None
    outgoing = modes.route(p,b,legs[-1]["mode"] if legs else mode,facts) if b else None
    return a,b,incoming,outgoing


def options(day, gap, route, p, stop, info, scope, period, now, failures, minutes=0, preferences=None):
    """한 구간의 완충 총량은 한 번만 센다. 기존 장소는 줄이지 않고 새 방문만 체류 근거 안에서 검토한다."""
    pos,left,right,start,end,legs = gap
    a,b,first,last = route
    if any(l and (not l["travel_min"] or l.get("unavailable")) for l in (first,last)):
        failures.add("route")
        return
    arrive = first["travel_min"] if first else 0
    leave = last["travel_min"] if last else 0
    block = day["slots"][left:right]
    old_buffer = sum(r["minutes"] for r in block if r["status"]=="buffer")
    buffer = old_buffer or (schedule.BUFFER_MINUTES if first or last else 0)
    prep = buffer if first and not last else 0
    wait = info.get("wait_min") or 0
    old = sum(l["travel_min"] for l in legs)
    bounds = PERIODS.get(period,(0,2880))
    if preferences:
        # 적용 가능한 시간 범위를 먼저 좁혀야 중간 시각 요청도 양 끝 계산에 들어간다.
        begin,end_limit=bounds
        if preferences.latest_end:
            end_limit=min(end_limit,preferences.latest_end)
        if preferences.start_minute:
            begin=max(begin,preferences.start_minute)
        bounds=(begin,end_limit)
    duration = stop["stay"]
    longest = duration.get("max_minutes")
    shortest = duration.get("min_minutes") if duration.get("status")=="planning_estimate" else longest
    if not longest or not shortest:
        failures.add("hours")
        return
    if minutes:
        if not shortest <= minutes <= longest:
            failures.add("duration")
            return
        shortest = longest = minutes
    # 비워 둔 구간은 이동도 침범하지 않는다. 서로 떨어진 자유시간은 합산하지 않는다.
    cursor = start
    ranges = []
    for begin,finish in modes.spans(day,start,end)+[(end,end)]:
        if cursor<begin:
            ranges.append((cursor,begin))
        cursor = max(cursor,finish)
    for lo,hi in ranges:
        earliest = max(lo,now)+arrive+prep+wait
        latest = hi-leave-(buffer-prep)
        low,high = max(earliest,bounds[0]), min(latest,bounds[1])
        if low>=high:
            continue
        actual = date.fromisoformat(day["date"]) + timedelta(days=low//1440)
        # 야간 영업은 실제 도착일과 전날 개점 여부까지 대조한다.
        ctx = [],scope.get("required",[]),scope.get("avoided",[]),[]
        if not schedule.neighbor_allowed(p,info,ctx,catalog.SearchFilter(),actual,False,strict=True):
            failures.add("condition")
            continue
        if high-low<shortest:
            failures.add(shortest-(high-low))
            continue
        for stay in dict.fromkeys([longest,shortest]):
            if high-low < stay:
                continue
            delta = low//1440*1440
            windows = window({"date":actual.isoformat()},p,info,low-delta,high-delta,stay)
            if not windows:
                failures.add("hours")
                continue
            for lo_visit,hi_visit in windows:
                for t in dict.fromkeys([lo_visit+delta,hi_visit+delta]):
                    if preferences and preferences.start_minute and t!=preferences.start_minute:
                        failures.add("start")
                        continue
                    # 동일 지점이 다른 ID로 들어와도 직선 기반 보행 추정이 실제 방향별 자료를 밀어내지 않는다.
                    estimated = sum(l["status"]=="planning_estimate" for l in (first,last) if l)
                    rank = (bool(estimated),arrive+leave-old,longest-stay,t,p.id)
                    yield rank,t,stay,buffer,prep,wait
            break


def splice(day, gap, route, stop, kind, option, replacing):
    """새 방문과 직결 구간만 교체하고 날짜별 이동·비용·자유시간을 245로 다시 계산한다."""
    d = deepcopy(day)
    pos,left,right,start,end,_ = gap
    a,b,first,last = route
    _,t,stay,buffer,prep,wait = option
    rows = []
    cursor = start

    def put(status, label, amount, **kw):
        nonlocal cursor
        if amount:
            rows.append(modes.timed(day,status,label,cursor,cursor+amount,**kw))
            cursor += amount

    def free(until):
        put("free","자유시간",until-cursor,label_en="Free time",
            fixed=bool(modes.spans(day,cursor,until)),reason=f"{modes.clock(until)}까지 자유롭게 머물러도 좋아요.",
            reason_en=f"Free until {modes.clock(until)}.")

    def travel(leg, dest):
        if leg:
            name = dest["name_ko"]
            put("travel",name+" 이동",leg["travel_min"],label_en="Travel to "+name,leg=leg,reason=leg["basis"])

    def km(leg):
        return round(leg["straight_m"]/1000,2) if leg and leg["straight_m"] is not None else None

    free(t-prep-wait-(first["travel_min"] if first else 0))
    travel(first,stop["place"])
    put("buffer","이동 완충",prep,label_en="Transfer buffer")
    put("wait","필수 대기",wait,label_en="Required wait")
    labels = {"고깃집":"Barbecue","국밥집":"Gukbap","카페":"Café","식사":"Meal","산책":"Walk","치킨집":"Chicken restaurant",
              "편의점":"Convenience store","빵집":"Bakery","전시":"Exhibition","와인바":"Wine bar","주점":"Pub","수영":"Swimming","체험":"Experience","쇼핑":"Shopping","디저트":"Dessert"}
    put("visit",kind,stay,id=edit.place_id(stop),required=True,basis=stop["stay"]["basis"],
        label_en=labels[kind],hours_checked=True,km=km(first),wait_min=wait,edit_minute=t)
    visit = rows[-1]
    if not replacing and first and last:
        visit["shared_transfer"] = [a["id"],b["id"]]
    travel(last,b)
    put("buffer","이동 완충",buffer-prep,label_en="Transfer buffer")
    free(end)
    d["slots"][left:right] = rows
    d["stops"][pos:pos+int(replacing)] = [stop]
    if last:
        following = edit.visits(d)[pos+1:]
        if following and following[0]["id"]==b["id"]:
            following[0]["km"]=km(last)
    d["legs"] = [r["leg"] for r in d["slots"] if r["status"]=="travel"]
    metrics = d["mode_summary"]
    count = len({edit.place_id(s) for s in d["stops"]})
    metrics.update(modes.measures(d["slots"],d["legs"],count,metrics["window_min"],metrics["notes"]))
    d.update(cost=modes.price(d["stops"]),free_minutes=metrics["free_min"],buffer_minutes=metrics["buffer_min"])
    return d,visit


def project(source,index,course,revised,pos,stop,visit,p,replacing,*,first=False):
    """스타일에서 보이지 않는 선택 방문도 원본에서 지우지 않는다. 같은 장소의 n번째 방문을 구별한다."""
    original = deepcopy(source["days"][index])
    current = course["days"][index]
    order = [edit.place_id(s) for s in current["stops"]]
    old = current["stops"][pos]["place"] if replacing else None
    if not original.get("slots"):
        original["slots"] = [{"status":"visit","id":edit.place_id(s)} for s in original["stops"]]
    # 현재 모드에 없는 보조 방문은 새 방문의 제안 시각 전후를 살펴 원안의 순서를 지킨다.
    stops,rows = original["stops"],original["slots"]
    if [edit.place_id(s) for s in stops]!=[r["id"] for r in edit.visits(original)]:
        return
    visible = 0
    for at,row in enumerate(rows):
        if row["status"]=="visit" and visible<len(order) and row["id"]==order[visible]:
            if visible==pos:
                break
            visible+=1
        elif not replacing and visible==pos:
            # 첫 방문 앞으로 지정한 경우 다른 밀도에서만 보이는 선행 방문도 뒤에 둔다.
            if first and row["status"]=="visit":
                break
            begin = modes.interval(row)[0]
            if begin is not None and begin>visit["edit_minute"]:
                break
    else:
        at=len(rows)
    if visible!=pos or replacing and at==len(rows):
        return
    i=sum(r["status"]=="visit" for r in rows[:at])
    stops[i:i+int(replacing)]=[deepcopy(stop)]
    rows[at:at+int(replacing)]=[deepcopy(visit)]
    original.update(_edited={"day":revised,"style":course["style"]},legs=revised["legs"],
                    cost=modes.price(original["stops"]))
    candidate = edit.project(source,index,original,old,p,"replace" if replacing else "store")
    if len(candidate["stop_ids"])>1 and candidate.get("kind")=="single_place":
        candidate["kind"]="multi_stop"
    return candidate


def source_intact(source,candidate,view):
    """P에 보이지 않는 J의 선택 방문까지, 저장 원안에서 순번별로 비교한다."""
    new_id=view.get("new_id")
    if not new_id or len(source["days"])!=len(candidate["days"]):
        return False
    count=0
    for index,(old,new) in enumerate(zip(source["days"],candidate["days"]),1):
        if index!=view["day"]:
            if old!=new:
                return False
            continue
        keep=[s for s in new["stops"] if edit.place_id(s)!=new_id]
        if old["stops"]!=keep or old.get("date")!=new.get("date"):
            return False
        count+=len(new["stops"])-len(keep)
    return count==1 and candidate["stop_ids"]==[edit.place_id(s) for d in candidate["days"] for s in d["stops"]]


def preserves(course,view):
    """생성과 저장 전 공통 검산. 원래 방문 인스턴스·시각·정렬과 날짜별 불변식을 함께 확인한다."""
    if view.get("action")!="add":
        return False
    revised = view["course"]
    key = view.get("new_id")
    order = revised["stop_ids"]
    if (not key or key in course["stop_ids"] or order.count(key)!=1 or
            [i for i in order if i!=key]!=course["stop_ids"] or
            len(course["days"])!=len(revised["days"]) or
            order!=[edit.place_id(s) for d in revised["days"] for s in d["stops"]]):
        return False
    for i,(old,new) in enumerate(zip(course["days"],revised["days"]),1):
        if i!=view["day"]:
            if old!=new:
                return False
            continue
        if old.get("date")!=new.get("date") or old["stops"]!=[s for s in new["stops"] if edit.place_id(s)!=key]:
            return False
        def visits(d):
            return [{k:v for k,v in row.items() if k!="km"} for row in edit.visits(d) if row["id"]!=key]
        if visits(old)!=visits(new) or [r["id"] for r in edit.visits(new)]!=[edit.place_id(s) for s in new["stops"]]:
            return False
    return True


def add(req,source,course,progress,kind,*,after="",before="",period="",exclude="",choice=0,recall="",other_time=False):
    return propose(req,source,course,progress,kind,after=after,before=before,period=period,
                   exclude=exclude,choice=choice,recall=recall,other_time=other_time)


def replace(req,source,course,progress,kind,target):
    if not target:
        return edit.message(req,"target","바꾸고 싶은 방문이 어디예요?","Which stop should change?")
    return propose(req,source,course,progress,kind,target=target)


def propose(req,source,course,progress,kind,*,after="",before="",period="",exclude="",choice=0,target="",recall="",other_time=False):
    index = req.day-1
    if index>=len(course["days"]):
        return edit.message(req,"scope","여행 기간 안에서 며칠째를 볼까요?","Choose a day in the trip.")
    d = course["days"][index]
    original = source["days"][index]
    scope = original.get("_edit_scope",{})
    order = course["stop_ids"]
    ids = [edit.place_id(s) for s in d["stops"]]
    if ("ids" not in scope or not d.get("date") or not d.get("mode_summary",{}).get("window_min")
            or not d["mode_summary"].get("start") or not d.get("slots")):
        return edit.message(req,"scope","이날은 방문 시간과 조건을 대조하기 어려워요. 다른 날을 볼까요?",
                            "The visit times or conditions are missing. Try another day?")
    if (any(ids.count(t)!=1 for t in (after,before,target) if t)
            or [s["id"] for s in edit.visits(d)]!=ids or period and period not in PERIODS):
        return edit.message(req,"scope","언제 어떤 방문을 기준으로 살펴볼까요?","Which visit and time should I use?")
    done = max((i for i,k in enumerate(order) if progress["visits"].get(k,"pending")!="pending"), default=-1)
    if req.through and req.through!="start":
        if order.count(req.through)!=1 or order.index(req.through)<done:
            return edit.ask_start(req)
        done = order.index(req.through)
    offset = sum(len(day["stops"]) for day in course["days"][:index])
    if target:
        k = ids.index(target)
        item = d["stops"][k]
        stay = d.get("stay_over") or (d.get("lodging_request") or {}).get("place_id")
        if (k+offset<=done or target==stay or target in scope.get("fixed_ids",[]) or
                item.get("reserved") or item.get("fixed_time") or item.get("role")=="anchor" or
                "숙박" in item["place"].get("activities",[]) or edit.visits(d)[k].get("fixed") or
                target in [s.get("place_id") for s in course.get("fixed",[])]):
            return edit.message(req,"target","이 방문은 이미 마쳤거나 고정된 일정이에요. 다른 방문을 볼까요?",
                                "This stop is completed or protected. Choose another visit?")
    now = datetime.now(timezone(timedelta(hours=9)))
    when = date.fromisoformat(d["date"])
    elapsed = (now.date()-when).days*1440+now.hour*60+now.minute+int(bool(now.second))
    if elapsed>=modes.minute(d["mode_summary"]["start"])+d["mode_summary"]["window_min"]:
        return edit.message(req,"time","이날의 일정 시간이 지났어요. 남은 날을 볼까요?","This time has passed. Try another day?")
    dish = next((x for x in SPECIFIC if x in req.text),"") if kind=="고깃집" else ""
    try:
        facts = catalog.course_facts()
        pool = list(candidates(source,index,facts,kind,exclude,target,dish))
        if req.context.budget:
            pool=[item for item in pool if kind not in MEALS and schedule.fee_for(item[0],item[2])[0] is not None
                  and schedule.fee_for(item[0],item[2])[0]<=req.context.budget]
        if req.context.avoid_meat and kind in MEALS:
            # 공개 메뉴만으로 육류가 전혀 없다고 보증할 수 없다.
            pool=[]
        if req.context.require_indoor:
            pool=[item for item in pool if item[0].indoor is True]
        if req.context.nearby:
            # ‘거기 주변’은 지목한 방문과의 근접성도 검사한다. 다른 방문에 가까운 것만으로 대신하지 않는다.
            reference=[s["place"] for s in d["stops"] if edit.place_id(s)==req.context.nearby]
            if len(reference)!=1 or None in (reference[0].get("lat"),reference[0].get("lon")):
                return edit.message(req,"scope","기준 장소의 위치를 확인하기 어려워요.","The reference location is unverified.")
            origin=modes.point(reference[0])
            pool=[item for item in pool if catalog.separation_km(origin,modes.point(item[1]["place"]))<=2]
        if req.context.free_only:
            pool=[item for item in pool if schedule.fee_for(item[0],item[2])[0]==0 and kind not in MEALS]
        if req.context.avoid_alcohol and kind in ("와인바","주점"):
            pool=[]
        if kind=="전시" and req.context.art:
            # 미술관이라는 업종만 보고 해당 날짜의 전시 내용을 추측하지 않는다.
            tag={"회화":"회화전|그림전|회화작품","사진":"사진전|사진작품","조각":"조각전|조각작품"}[req.context.art]
            pool=[item for item in pool if re.search(tag, item[0].activity_basis or "")]
    except (OSError,RuntimeError,ValueError,KeyError):
        return {**edit.message(req,"unavailable","장소 자료를 불러오지 못했어요. 잠시 후 다시 찾아볼까요?",
                               "Place lookup failed. Try again?"),"retry":True}
    if not pool:
        return edit.message(req,"shortage",f"이 지역과 조건에 맞는 {dish or kind} 후보를 확인하지 못했어요. 다른 종류를 볼까요?",
                            "No verified candidates match these conditions. Try another place type?")
    places = {edit.place_id(s):s["place"] for day in source["days"] for s in day["stops"]}
    if facts.get("origin_place"):
        places[facts["origin_place"]["id"]]=facts["origin_place"]
    proposals,failures = [],set()
    intervals=[]
    replacing = bool(target)
    for gap in gaps(d,target):
        pos = gap[0]
        if (offset+pos<=done or after and (pos==0 or ids[pos-1]!=after) or
                before and (pos==len(ids) or ids[pos]!=before)):
            continue
        for p,stop,info in pool:
            route = links(d,gap,places,stop,facts,replacing)
            if route is None:
                failures.add("condition")
                continue
            if after and before and req.context.minutes and all(
                    leg and leg.get("travel_min") and not leg.get("unavailable") for leg in route[2:]):
                # 양쪽 방문이 고정되면 가정한 체류의 시간 합도 따로 보여 줄 수 있다.
                # 운영·체류 근거 확인을 통과시키거나 후보를 제안하는 값으로 쓰지 않는다.
                _,left,right,start,end,_=gap
                buffer=sum(r["minutes"] for r in d["slots"][left:right] if r["status"]=="buffer") or schedule.BUFFER_MINUTES
                incoming,outgoing=[leg["travel_min"] for leg in route[2:]]
                wait=info.get("wait_min") or 0
                intervals.append((incoming+outgoing+buffer+wait+req.context.minutes,start,end,incoming,outgoing,buffer,wait))
            for opt in options(d,gap,route,p,stop,info,scope,period,elapsed,failures,req.context.minutes,req.context):
                if req.context.latest_end and opt[1]+opt[2]>req.context.latest_end:
                    failures.add("deadline")
                    continue
                proposals.append((opt,gap,route,stop,p))
    if not proposals:
        if req.context.minutes and "duration" in failures and not failures-{"duration","condition"}:
            result=edit.message(req,"time",f"요청한 {req.context.minutes}분으로 머물 수 있는 근거를 확인하지 못했어요. 시간을 조정할까요?",
                                f"I couldn’t verify a stay of {req.context.minutes} min. Adjust the duration?")
            if intervals:
                total,start,end,incoming,outgoing,buffer,wait=min(intervals)
                result["estimate"]=dict(begin=modes.clock(start),end=modes.clock(end),incoming=incoming,
                                        outgoing=outgoing,buffer=buffer,wait=wait,stay=req.context.minutes,total=total)
            return result
        if "deadline" in failures:
            limit = modes.clock(req.context.latest_end)
            return edit.message(req,"time",f"{limit}까지 방문을 마치기 어려워요. 기한을 조정할까요?",
                                f"No visit finishes by {limit}. Reconsider the deadline?")
        missing = min((f for f in failures if isinstance(f,int)),default=None)
        if missing and not ({"route","hours"} & failures):
            return edit.message(req,"time",f"기존 방문과 이동 여유를 지키면 연속 시간이 최소 {missing}분 부족해요. 다른 시간대를 볼까요?",
                                f"The shortest continuous time deficit is {missing} min. Try another time?")
        if "hours" in failures:
            return edit.message(req,"time","이동을 포함해 영업시간 안에 들를 수 있는 곳을 확인하지 못했어요. 다른 시간대를 볼까요?",
                                "No confirmed opening hours fit the available time. Try another time?")
        if "route" in failures:
            return edit.message(req,"scope","이동시간을 확인할 수 없어요. 다른 시간이나 지역도 볼까요?",
                                "Travel time is unknown. Try another area or time?")
        if failures:
            return edit.message(req,"shortage","근처에서 조건에 맞는 후보를 확인하지 못했어요. 다른 종류를 볼까요?",
                                "No nearby candidate matches. Try another type?")
        return edit.message(req,"time","기존 일정을 지키면서 쓸 수 있는 연속 시간이 없어요. 다른 시간대를 볼까요?",
                            "No continuous time is available. Try another time?")
    proposals.sort(key=lambda row: row[0][0])
    # 같은 지점·시간은 제안 하나로 센다. 다른 시간 또는 실제로 다른 지점만 후속으로 제시한다.
    unique = {}
    for item in proposals:
        opt,_,_,_,p = item
        branch = (p.name_ko,p.address) if p.address else p.id
        unique.setdefault((branch,opt[1]),item)
    proposals = list(unique.values())
    if req.context.topic=="add" and re.search("더가까|가까운데|closer",req.text.replace(" ","").lower()):
        # 직전 제안보다 실제 양쪽 직선 합계가 짧은 지점만 비교한다. 실측 길찾기와 다르다.
        def meters(item):
            legs=item[2][2:]
            if any(leg and leg.get("straight_m") is None for leg in legs):
                return None
            return sum(leg["straight_m"] for leg in legs if leg)
        prior=req.context.choice
        prior_m=meters(proposals[prior]) if prior<len(proposals) else None
        better=[(meters(item),i) for i,item in enumerate(proposals)
                if prior_m is not None and meters(item) is not None and meters(item)<prior_m]
        if not better:
            return edit.message(req,"distance","앞뒤 직선거리 합이 더 짧은 후보는 확인하지 못했어요. 다른 시간대도 볼까요?",
                                "I couldn’t verify a shorter straight-line detour. Try another time?")
        choice=min(better)[1]
    # 후보의 표시 순서가 달라져도 과거 순번으로 다른 지점이나 시각을 고르지 않는다.
    def identifier(row):
        option, _, _, _, branch = row
        return f"{d['date']}|{branch.id}|{option[1]}|{option[2]}"

    if recall:
        choice = next((i for i, item in enumerate(proposals) if identifier(item)==recall), -1)
        if choice<0:
            return edit.message(req,"expired","그 제안은 지금 조건에서 다시 확인되지 않아요. 새로 살펴볼까요?",
                                "That proposal no longer fits. Check the latest options?")
    if other_time:
        # 원래 시각과 동일한 다른 지점은 ‘다른 시간’으로 세지 않는다.
        selected = req.context.choice
        if selected>=len(proposals) or req.context.shown and identifier(proposals[selected]) not in req.context.shown:
            return edit.message(req,"expired","직전 제안이 달라졌어요. 새로 찾아볼까요?",
                                "The previous proposal changed. Check again?")
        choice = next((i for i, item in enumerate(proposals) if i>selected and
                       item[0][1]!=proposals[selected][0][1]), -1)
    if not 0<=choice<len(proposals) or choice>100:
        return edit.message(req,"time","다른 시간대가 없어요. 다른 날도 볼까요?","No other time fits. Try another day?")
    opt,gap,route,stop,p = proposals[choice]
    changed,visit = splice(d,gap,route,stop,kind,opt,replacing)
    candidate = project(source,index,course,changed,gap[0],stop,visit,p,replacing,first=bool(before and gap[0]==0))
    if not candidate:
        return edit.message(req,"scope","기준 일정이 달라졌어요. 다시 열어 주세요.","Reopen the current trip.")
    revised = modes.build(candidate,course["style"],facts=facts)
    reached = order[:done+1]
    candidate["_completed"] = reached
    statuses = {k:progress["visits"].get(k,"pending") for k in revised["stop_ids"]}
    for key in reached:
        if statuses[key]=="pending":
            statuses[key]="visited"
    updated = {"visits":statuses,"revision":progress["revision"]+1,
               "status":"in_progress" if reached else "planned"}
    a,b = route[:2]
    when = f"{visit['from']}–{visit['to']}"
    if visit["start_date"]!=d["date"]:
        when = visit["start_date"]+" "+when
    elif visit["end_date"]!=d["date"]:
        when = f"{visit['from']}–{visit['end_date']} {visit['to']}"
    verb = "바꿀" if target else "추가할"
    message = (f"{req.day}일차 {when}에 {p.name_ko} 방문을 {verb} 수 있어요. 다른 방문과 약속 시각은 그대로예요."
               if req.lang=="ko" else f"{p.name_ko} fits on day {req.day}, {when}. All other visits keep their times.")
    view = dict(action="replace" if replacing else "add",course=revised,progress=updated,day=req.day,
                before=places[target]["name_ko"] if target else "",after=p.name_ko,new_id=p.id,
                insert_after=a["name_ko"] if a else "",insert_before=b["name_ko"] if b else "",
                when=when,message=message,selection=choice,proposal_ref=identifier(proposals[choice]),has_next=choice+1<len(proposals),
                last=places[reached[-1]]["name_ko"] if reached else None)
    if after or before:
        view["interval"]={"begin":modes.clock(gap[3]),"end":modes.clock(gap[4]),
                          "incoming":route[2]["travel_min"] if route[2] else None,
                          "outgoing":route[3]["travel_min"] if route[3] else None,
                          "stay":opt[2],"buffer":opt[3],"wait":opt[5]}
    if (revised["mode_summary"]["status"]=="conflict" or revised["stop_ids"][:len(reached)]!=reached or
            any(dd!=course["days"][i] for i,dd in enumerate(revised["days"]) if i!=index) or
            not replacing and not preserves(course,view)):
        return edit.message(req,"scope","기존 방문을 그대로 지키기 어려워요. 다른 시간대를 볼까요?",
                            "The existing schedule cannot be preserved. Try another time?")
    return candidate,view
