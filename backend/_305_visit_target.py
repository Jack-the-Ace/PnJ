"""같은 여행의 방문 지칭과 제외·선행 방문을 일차별 검증된 제안으로 바꾼다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합·목록,
08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 분기.
[PnJ 적용] 화면에서 보고 있던 날과 실제로 요청한 날짜를 분리한다.
방문 검색에는 현재 추천안만 쓰고, 새 방문이 필요할 때만 266의 공개 근거를 조회한다.
"""
import re
from copy import deepcopy

from . import _245_style_schedule as modes
from . import _260_trip_edit as edit
from . import _266_add_visit as insert
from . import _273_visit_intent as intent
from . import _285_travel_reply as travel


# ‘안 갔어’는 방문 기록에 관한 말이다. 앞으로 안 가겠다는 표현과 섞지 않는다.
DECLINE = (r"안(?:갈(?:래|게|거|꺼|것|려고|건데|테니|까봐)|가(?:기로|고싶|려고|겠|는걸로|요|자|야|$)|들를래)"
           r"|뺄(?:게|래|거|꺼|예정)|(?:가지|방문하지|들르지)않(?:을래|겠|기로)|안들릴래")
OMIT = re.compile(intent.REMOVE + "|" + DECLINE)
FIRST = re.compile(r"먼저|첫(?:번째)?(?:코스|방문|일정)|맨앞|우선(?:으로)?|first")
NON_DANCE = re.compile(r"(?:스포츠|골프|팬|축구|야구|헬스|피트니스|독서|테니스)클럽|클럽샌드위치")
ROOM = r"숙소|숙박|호텔|모텔|hotel|lodging"
CLUB = r"나이트클럽|댄스클럽|클럽|(?:dance|night)?club"
# 등록명의 영문·숫자 약칭을 발음대로 적은 경우만 같은 지점으로 인정한다.
LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz",
                   "에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 지".split()))
LETTERS.update(zip("0123456789", "제로 원 투 쓰리 포 파이브 식스 세븐 에잇 나인".split()))


def category(text):
    if NON_DANCE.search(text):
        return "기타"
    if re.search(CLUB, text):
        return "클럽"
    if re.search(ROOM, text):
        return "숙소"
    if re.search(r"냉삼|냉동삼겹", text):
        return "냉삼"
    return intent.kind_of(text)


def in_category(place, kind):
    tags = set(place.get("activities") or [])
    group = re.sub(r"\s+", "", place.get("category", "")).casefold()
    if kind == "클럽":
        # 218의 업종 범위와 일치시킨다. 펍크롤, 상호에 클럽이 들어간 식당은 제외한다.
        return place.get("kind") != "event" and group in {
            "댄스클럽", "나이트클럽", "힙합댄스클럽", "언더그라운드댄스클럽", "danceclub", "nightclub", "클럽"}
    if kind == "숙소":
        return "숙박" in tags or group in {"숙소","호텔","모텔","숙박"}
    if kind == "냉삼":
        menu = (place.get("activity_basis") or "").partition("메뉴")[2]
        return "식사" in tags and any(re.search("냉삼|냉동삼겹", s) and not re.search(
            "중단|품절|종료|미확인|없음|볶음밥", s) for s in re.split("[,·/]", menu))
    if kind == "전시":
        return bool((tags | {group}) & {"미술관","박물관","전시","갤러리"})
    if kind in intent.TYPES:
        # 저장본에는 새 자료의 필드가 없을 수 있다. 예전 이름만으로 메뉴를 추정하지 않는다.
        from types import SimpleNamespace
        item = SimpleNamespace(**{"activities":[],"activity_basis":"","category":"", **place})
        return insert.matches(item, kind)
    return False


def norm(text):
    return re.sub(r"[\s·,.'’_()/\-]", "", text.casefold())


def name_score(place, text):
    """다른 지점명을 업종으로 넓히지 않는다. 지점 전체 이름이 줄임말보다 우선이다."""
    name = place["name_ko"]
    full = norm(name)
    en = norm(place.get("name_en") or "")
    if len(full) >= 2 and full in text or len(en) >= 3 and en in text:
        return 3
    simplified = re.sub(CLUB, "", full) if in_category(place, "클럽") else full
    if len(simplified) >= 3 and simplified in text:
        return 2
    for word in re.findall(r"[a-z]+\d+", full):
        spoken = "".join(LETTERS[c] for c in word)
        if re.search(r"(?<![a-z0-9])"+word+r"(?![a-z0-9])",text) or spoken in text:
            return 2
    # 같은 업체의 여러 지점이 일치하면 아래에서 한 번만 되묻는다.
    words = re.split(r"\s+", (name+" "+(place.get("name_en") or "")).casefold())
    return int(any(len(w)>=3 and not w.endswith(("지점","점")) and
                   not category(w) and w in text for w in words))


def only_position(head):
    """상호가 함께 나오면 '마지막'만으로 현재의 다른 방문을 지목하지 않는다."""
    head = re.sub(r"(?:오늘|이날|마지막날|첫날|[가-힣]{1,3}째날|\d+일차)(?:에|의)?|(?:on)?day\d+|today", "", head)
    return bool(re.fullmatch(
        r"(?:그냥)?(?:맨)?(?:마지막|유일한|하나뿐인)(?:방문지?|장소|일정|곳|한곳)(?:만|을|를)?"
        r"|(?:the)?(?:last|final|only)(?:stop|visit|place)", head))


def cafe_target(req, ctx, source, course, text, days):
    """‘A 대신 카페’의 A는 확정 일정에서 찾는다. 직전 제안의 장소로 대신하지 않는다."""
    from . import _264_edit_dialog as chat

    # 교체와 첫 방문 우선 요청은 다른 동작이다. 업종·점심 완료 등의 해석은 기존 264가 이어받는다.
    head, marker, _ = text.partition("대신")
    if not marker:
        split = re.split(r"빼고|말고|with|foranearby",text,maxsplit=1)
        head = split[0]
        marker = len(split)>1
    head = re.sub(r"^(?:please)?(?:replace|swap|change)","",head)
    head = re.sub(r"(?:는|을|를)?빼고(?:거기|그곳)?$","",head)
    scoped = days[0] if days else selected_date(head,course)
    if not 0<=scoped<=len(course["days"]) or len(days)>1:
        return chat.reply(req,ctx,"day","여행 기간 안의 일차를 하나만 골라 주세요.",
                          "Choose one day within this trip.")
    rows = [r for r in candidates(source,course) if not r[4] and (not scoped or r[0]==scoped)]
    scores = [name_score(r[2]["place"],norm(head)) for r in rows]
    best = max(scores,default=0)
    if best:
        hits = [r for r, score in zip(rows,scores) if score==best]
    elif only_position(head):
        number = scoped or req.day
        hits = [r for r in rows if r[0]==number][-1:]
        if re.search("유일한|하나뿐인|only", head) and len(course["days"][number-1]["stops"])!=1:
            hits = []
    elif marker and category(head) and re.search(r"마지막(?!날)|last(?!day)|final",head):
        hits = [r for r in rows if in_category(r[2]["place"],category(head))]
        if scoped:
            hits = hits[-1:]
    elif marker and head and not category(head) and not re.search(
            "거기|그곳|그거|그걸|그방문|다음|이곳|그대신|산책|점심|저녁|오전|오후|실내|추가|대안|it$|that|next",head):
        # 이미 빼거나 바꾼 지점은 다시 삭제하지 않는다. 추가는 별도의 명시적인 요청부터 시작한다.
        hits = []
    else:
        return
    if len(hits)==1:
        return hits[0][0],hits[0][1]
    ctx.topic="visit"
    ctx.target=ctx.pending=ctx.request=""
    if not hits:
        number=scoped or req.day
        ctx.day=number
        return chat.reply(req,ctx,"absent","현재 일정에 교체할 방문을 찾지 못했어요. 남은 방문을 유지하고 카페 추가를 검토할까요?",
                          "I couldn’t find that stop in this itinerary. Check adding a café while keeping all visits?",
                          choices=[chat.chip(req,f"{number}일차 카페 추가",f"Add a café on day {number}"),
                                   chat.chip(req,"원안 유지","Keep original")])
    ctx.pending="place"
    ctx.request=req.text
    return chat.reply(req,ctx,"target","같은 이름의 방문이 여러 곳이에요. 어느 방문을 카페로 바꿀까요?",
                      "Which matching visit should I replace with a café?",
                      choices=[chat.chip(req,label(r,False),label(r,True),target=r[1]) for r in hits])


def candidates(source, course):
    """방문이 숨겨져도 원안에서만 대조한다. 공개 후보 목록이나 다른 여행은 검색하지 않는다."""
    for idx, original in enumerate(source["days"],1):
        showing = course["days"][idx-1]
        active = {v["id"]:v for v in edit.visits(showing)}
        visible = {edit.place_id(s) for s in showing["stops"]}
        slots = {v["id"]:v for v in edit.visits(original)}
        for stop in original["stops"]:
            key = edit.place_id(stop)
            yield idx, key, stop, active.get(key,slots.get(key,{})), key not in visible


def hours_fit(slot, text):
    start,end = modes.interval(slot)
    if start is None:
        return not re.search("오전|오후|밤|새벽|자정",text)
    if re.search("새벽|자정",text):
        return start%1440<360 or end is not None and end>1440
    if re.search("밤|심야",text):
        return start>=1080 or start<360
    if "오전" in text:
        return 360<=start<720
    if "오후" in text:
        return 720<=start<1080
    return True


def selected_date(text,course):
    """일차와 실제 달력 날짜를 구별한다. 요청에 적힌 날짜가 여행 밖이면 -1로 반환한다."""
    match = re.search(r"(?:(\d{4})[-년])?(\d{1,2})[-월/](\d{1,2})일?(?!\d|시|분)",text)
    if not match:
        return 0
    y,m,d = match.groups()
    suffix = f"-{int(m):02d}-{int(d):02d}"
    return next((i for i,day in enumerate(course["days"],1)
                 if (day.get("date") or "").endswith(suffix) and (not y or day["date"].startswith(y+"-"))),-1)


def forget(ctx):
    ctx.omit_target = ctx.omit_category = ctx.priority_kind = ctx.omit_phase = ""
    ctx.omit_day = 0


def label(row, en):
    day,_,stop,v,_ = row
    time = v.get("from") or ("Time unknown" if en else "시각 미정")
    if v.get("next_day"):
        time += ("–next day " if en else "–익일 ")+(v.get("to") or "")
    return f"{'Day '+str(day) if en else str(day)+'일차'} · {time} · {stop['place']['name_ko']}"


def drop(req,ctx,source,course,progress,row):
    """현재 모드에서 안 보이는 방문과 보이는 방문 모두 원안의 한 건만 제거한다."""
    day,key,stop,slot,hidden = row
    if (key in ctx.protected or progress["visits"].get(key,"pending")!="pending"
            or ctx.dinner and "저녁" in slot.get("label","") or in_category(stop["place"],"숙소")
            or key in source.get("_protected",{})
            or sum(edit.place_id(s)==key for s in source["days"][day-1]["stops"])!=1):
        return None
    if hidden:
        candidate = edit.drop_hidden(source,day-1,key)
        if not candidate:
            return None
        # 맨 앞·맨 뒤에서 숨은 방문을 빼도 해당 시각에 세운 하루의 가용 범위를 줄이면 안 된다.
        original = candidate["days"][day-1]
        current = deepcopy(course["days"][day-1])
        bounds = current["mode_summary"]
        if bounds.get("start") and bounds.get("activity_window_min"):
            original.setdefault("window_start",bounds["start"])
            original.setdefault("window_end",modes.clock(modes.minute(bounds["start"])+bounds["activity_window_min"]))
        current["optional_stops"]=[s for s in current.get("optional_stops",[]) if edit.place_id(s)!=key]
        original["_edited"]={"style":course["style"],"day":current}
        revised = modes.build(candidate, course["style"])
        if revised["stop_ids"]!=course["stop_ids"] or any(
                a.get("slots")!=b.get("slots") or a.get("legs")!=b.get("legs")
                for a,b in zip(course["days"],revised["days"])):
            return None
        return candidate,dict(action="remove",course=revised,day=day,before=stop["place"]["name_ko"],
                               after=None,last=None,progress={**progress,"revision":progress["revision"]+1})
    # 확정된 대상 ID만 전달한다. ‘첫 방문’에 관한 식사 단서가 삭제 범위에 섞이지 않는다.
    work = req.model_copy(update=dict(day=day,target=key,text="제외",through=req.through or ctx.through))
    return edit.propose(work,source,course,progress,allow_selected=True)


def locked(stop, row, fixed):
    return bool(stop.get("fixed_time") or stop.get("reserved") or row.get("fixed") or
                edit.place_id(stop) in fixed or in_category(stop["place"],"숙소"))


def with_priority(req,ctx,source,course,progress,row,kind):
    """제외와 우선 방문을 함께 검산한다. 한 부분이라도 실패하면 중간 결과를 반환하지 않는다."""
    index,key,old,_,hidden = row
    day = course["days"][index-1]
    original = source["days"][index-1]
    rows = edit.visits(day)
    ids = [r["id"] for r in rows]
    scope = original.get("_edit_scope",{})
    fixed = {s.get("place_id") for s in source.get("fixed",[])} | set(scope.get("fixed_ids",[]))
    fixed.update(ctx.protected)
    fixed.update(source.get("_protected",{}))
    fixed.update(source.get("_completed",[]))
    done = max((i for i,k in enumerate(course["stop_ids"])
                if progress["visits"].get(k,"pending")!="pending"),default=-1)
    done_ids = course["stop_ids"][:done+1]
    fixed.update(done_ids)
    if ctx.dinner:
        fixed.update(s["id"] for s in rows if "저녁" in s["label"])
    if (key in fixed or locked(old,row[3],fixed) or source["stop_ids"].count(key)!=1 or
            day.get("route_steps") or day.get("stay") or not ids or
            ids!=[edit.place_id(s) for s in day["stops"]] or ctx.through not in ("","start") or
            req.through not in ("","start") or ctx.access):
        return None,"protected"
    m = day.get("mode_summary",{})
    if not (m.get("start") and m.get("activity_window_min") and m.get("window_min") and day.get("date")):
        return None,"time"
    start = modes.minute(m["start"])
    end = start + m["activity_window_min"]
    now = insert.datetime.now(insert.timezone(insert.timedelta(hours=9)))
    elapsed = (now.date()-insert.date.fromisoformat(day["date"])).days*1440+now.hour*60+now.minute+bool(now.second)
    if elapsed>=end:
        return None,"time"
    present = [(s,v) for s,v in zip(day["stops"],rows) if v["id"]!=key]
    previous = [(s,v) for s,v in present if in_category(s['place'],kind)]
    if len(previous)>1:
        return None,"multiple"
    if previous and locked(*previous[0],fixed):
        return None,"protected"
    facts = edit.catalog.course_facts()
    if previous:
        s,v = previous[0]
        p = edit.catalog.Place.model_validate(s["place"])
        options = [(p,deepcopy(s),facts["places"].get(p.id,{}))]
    elif any(in_category(s["place"],kind) for s in original["stops"] if edit.place_id(s)!=key):
        return None,"hidden"
    elif "ids" in scope:
        options = list(insert.candidates(source,index-1,facts,kind,key,"",""))
    else:
        options = []
    if not options:
        return None,"shortage"
    for p,stop,info in options:
        if (ctx.require_indoor and p.indoor is not True or ctx.avoid_meat and kind in insert.MEALS or
                ctx.free_only and kind in insert.MEALS or ctx.budget or ctx.restroom):
            continue
        # 이 날 사용자가 원하는 ‘맨 먼저’는 지켜야 하는 예약·숙박·완료 이후의 첫 변경 가능 위치다.
        ordered = [(s,v) for s,v in present if v["id"]!=p.id]
        pos = next((i for i,(s,v) in enumerate(zip(day["stops"],rows)) if not locked(s,v,fixed)),len(ordered))
        near = ordered[pos:pos+1]+ordered[max(pos-1,0):pos]
        if not near:
            near=[(old,row[3])]
        if not any(s['place'].get("lat") and s['place'].get("lon") and p.lat and p.lon and
                   edit.catalog.separation_km(modes.point(s["place"]),modes.point(stop["place"]))<=2 for s,_ in near):
            continue
        result = reorder(req,ctx,source,course,progress,row,kind,previous,ordered,pos,p,stop,info,
                         facts,fixed,start,end,elapsed)
        if result:
            return result,""
    return None,"time"

def reorder(req, ctx, source, course, progress, row, kind, previous, ordered, pos, p, stop, info,
            facts, fixed, start, end, elapsed):
    """첫 방문을 넣은 임시 원안을 245로 검산한다. 다른 방문 순서와 사용자가 지킨 시각을 비교한다."""
    number, key, old, _, _ = row
    index = number-1
    day = course["days"][index]
    original = deepcopy(source["days"][index])
    original.pop("_edited", None)
    original.update(window_start=modes.clock(start),window_end=modes.clock(end))
    raw = original["stops"]
    slots = original.get("slots") or [dict(status="visit",id=edit.place_id(s)) for s in raw]
    if [r["id"] for r in slots if r["status"]=="visit"] != [edit.place_id(s) for s in raw]:
        return
    present_ids = [v["id"] for s,v in ordered]
    priority = deepcopy(previous[0][1]) if previous else dict(
        label=kind,label_en="Chicken restaurant" if kind=="치킨집" else "First visit",
        id=p.id,status="visit",wait_min=info.get("wait_min") or 0)
    priority.update(required=True)
    if previous:
        priority.pop("edit_minute",None)
    # 삭제와 이동을 동시에 적용한다. 검산할 때만 현재 보이는 장소를 모두 필수로 지정한다.
    stop["required"] = True
    drops = {key,p.id}
    original["stops"] = [s for s in raw if edit.place_id(s) not in drops]
    slots = [r for r in slots if r["status"]!="visit" or r["id"] not in drops]
    if pos:
        at = next(i for i,s in enumerate(slots) if s.get("id")==present_ids[pos-1] and s["status"]=="visit")+1
    else:
        at = next((i for i,s in enumerate(slots) if s["status"]=="visit"),len(slots))
    original["stops"].insert(sum(s["status"]=="visit" for s in slots[:at]),stop)
    slots.insert(at,priority)
    original["slots"] = slots
    original["cost"] = modes.price(original["stops"])
    candidate = edit.project(source,index,original,old["place"],None if previous else p,"replace")
    temp = deepcopy(candidate)
    plan = temp["days"][index]
    order = present_ids[:pos]+[p.id]+present_ids[pos:]
    visible = set(order)
    plan["stops"] = [s for s in plan["stops"] if edit.place_id(s) in visible]
    plan["slots"] = [s for s in plan["slots"] if s["status"]!="visit" or s["id"] in visible]
    times = {s["id"]:s for s in edit.visits(day)}
    for s,r in zip(plan["stops"],edit.visits(plan)):
        r["required"]=True
        if r["id"] in times and locked(s,r,fixed):
            r["edit_minute"]=modes.interval(times[r["id"]])[0]
    revised = modes.build(temp,course["style"],facts=facts)
    calc = revised["days"][index]
    metrics = calc["mode_summary"]
    if (metrics.get("travel_min") is None or metrics.get("window_min") is None or
            metrics["window_min"]>day["mode_summary"]["window_min"] or
            [r["id"] for r in edit.visits(calc)]!=order or [edit.place_id(s) for s in calc["stops"]]!=order):
        return
    for s,r in zip(calc["stops"],edit.visits(calc)):
        a,b = modes.interval(r)
        if None in (a,b):
            return
        if r["id"]!=p.id:
            earlier = modes.interval(times[r["id"]])
            if (a,b)==earlier:
                continue
            if locked(s,r,fixed) or a<elapsed or not r.get("hours_checked") and s["place"].get("hours") not in (
                    "상시 개방","상시개방","24시간","24시간 영업","상시","상시 이용"):
                return
            continue
        if (a<elapsed or ctx.start_minute and a!=ctx.start_minute or ctx.latest_end and b>ctx.latest_end or
                ctx.minutes and b-a!=ctx.minutes or not insert.window(day,p,info,a,b,b-a)):
            return
        need = original.get("_edit_scope",{})
        conditions = [],need.get("required",[]),need.get("avoided",[]),[]
        if not insert.schedule.neighbor_allowed(p,info,conditions,insert.catalog.SearchFilter(),
                                                 insert.date.fromisoformat(day["date"]),False,strict=True):
            return
        priority.update(modes.timed(day,"visit",priority["label"],a,b),edit_minute=a)
        r.update(edit_minute=a,hours_checked=True)
    # 보이지 않는 선택 방문은 다른 밀도에 남긴다. 첫 순서와 계산 시각은 공통 조건이다.
    calc["optional_stops"] = [s for s in original["stops"] if edit.place_id(s) not in visible]
    calc["cost"] = modes.price(calc["stops"])
    original["legs"] = calc["legs"]
    original["_edited"] = {"style":course["style"],"day":calc}
    candidate["days"][index] = original
    view = modes.build(candidate,course["style"],facts=facts)
    if (view["mode_summary"]["status"]=="conflict" or
            any(before!=after for i,(before,after) in enumerate(zip(course["days"],view["days"])) if i!=index) or
            view["stop_ids"]!=[edit.place_id(s) for d in view["days"] for s in d["stops"]] or
            [v["id"] for v in edit.visits(view["days"][index])]!=order):
        return
    states={k:progress["visits"].get(k,"pending") for k in view["stop_ids"]}
    updated={**progress,"visits":states,"revision":progress["revision"]+1}
    return candidate,dict(action="replace",course=view,progress=updated,day=number,before=old["place"]["name_ko"],
                          after=p.name_ko,new_id=p.id,last=None,when=priority["from"]+"–"+priority["to"])


def resolve(req,ctx,source,course,progress,text,days):
    """대상을 특정한 제외만 처리한다. 일반 추가·교체·정보·보호 요청은 기존 264가 이어받는다."""
    from . import _264_edit_dialog as chat

    def ask(code,ko,en,choices=()):
        return chat.reply(req,ctx,code,ko,en,choices=list(choices),expression="asking" if choices else "listening")

    if req.hotel_id or not text:
        return
    before = req.context
    prior = before.omit_phase and before.topic=="visit"
    trigger = OMIT.search(text)
    if not trigger and NON_DANCE.search(text) and re.search("그대로|건드리지|유지|지키|남기",text):
        forget(ctx)
        return ask("hold","네, 다른 방문과 함께 그대로 유지할게요.","I’ll keep your itinerary unchanged.")
    if trigger and re.search(DECLINE,trigger[0]) and re.search("아니|아냐|한적없|말한적없|생각없|않",text[trigger.end():trigger.end()+10]):
        forget(ctx)
        return ask("hold","제외하지 않을게요. 원래 일정은 그대로예요.","I’ll leave the visit as it is.")
    instead = re.search("말고|대신",text)
    tail = text[trigger.end():] if trigger else text[instead.end():] if instead else ""
    first = intent.kind_of(tail) if FIRST.search(tail) else ""
    if not trigger and first and instead:
        trigger = instead
    withdraw = prior and re.search(r"(?:만빼|만제외|만삭제|만지워|제외만검토|reviewremovalonly|(?:추가|먼저|치킨|식사|전시|카페)(?:은|는|도)?(?:됐|빼도돼|필요없|하지마|취소))",text)
    date_reply = prior and before.omit_phase=="date" and re.search("그날먼저|첫날먼저|thatdayfirst|firstdayfirst",text)
    follow = prior and (req.target or withdraw or date_reply or trigger and re.search("그날|거기|거만|그곳|그것|그거|그쪽|그대로빼",text)
                        or days and re.fullmatch(r"(?:아니)?(?:첫|둘째|셋째|넷째|다섯째|여섯째|일곱째|\d+일차)날?(?:로|만|걸|거|에|요)*",text))
    if prior and before.omit_phase=="blocked" and re.fullmatch("응+|네+|예|그래|좋아|맞아|해줘|yes|ok",text):
        return ask("clarify","제외만 검토하려면 아래에서 선택해 주세요. 저장 전에는 일정이 바뀌지 않아요.",
                   "Choose to review only the removal. Nothing changes until you save.",
                   [chat.chip(req,"제외만 검토","Review removal only",target=before.omit_target),chat.chip(req,"원안 유지","Keep original")])
    if not (trigger or follow):
        return
    # 가정·부정, ‘제외 없이 추가’와 ‘A 대신 B로’는 한 부분만 떼어 실행하지 않는다.
    if (re.search(r"빼지|안빼|(?:안|못)뺄|빼야|빼면|뺀다면|안갈수|안가면|안갈까봐|아직안|제외없이|제외하는.{0,6}없이|빼는.{0,6}없이|삭제하지|취소하지|안간다는.{0,6}아니|조건.{0,3}(?:해제|빼|풀어|취소)",text)
            or trigger and intent.veto_removal(text[:trigger.end()+5])
            or re.search(intent.ONLY,text) or re.search(r"추가|넣어|바꿔|교체|대신",tail) and not first and not withdraw):
        return
    if trigger and intent.operation(text)[0] in {"hold","replace","add","info"} and not (first or withdraw or re.search(DECLINE,text)):
        return
    if date_reply and (days or "firstday" in text) and before.omit_day!=1:
        return ask("day","두 날을 한 번에 바꾸기 어려워요. 먼저 제외할 날의 변경만 볼까요?",
                   "I can change one day at a time. Review just the removal?",
                   [chat.chip(req,"제외만 검토","Review removal only",target=before.omit_target)])
    if len(days)>1:
        return ask("day","한 번에 하루씩 바꿀게요. 어느 날부터 살펴볼까요?","Which one day should I check first?")
    head = text[:trigger.start()] if trigger else text
    if trigger and trigger[0].isascii():
        head = tail
    if withdraw and not trigger or date_reply:
        head = ""
    # ‘클럽은 두고 카페만 빼기’에서 앞 절의 보호 대상과 뒤 절의 제외 대상을 구분한다.
    parts = re.split(r"말고|유지하고|유지한채|그대로두고|남겨두고|건드리지말고",head)
    head = parts[-1]
    rows = list(candidates(source,course))
    if len(parts)>1 and re.search(r"유지하고|유지한채|그대로두고|남겨두고|건드리지말고",text):
        for part in parts[:-1]:
            for _,key,stop,_,_ in rows:
                if (in_category(stop["place"],category(part)) or name_score(stop["place"],norm(part))) and key not in ctx.protected:
                    ctx.protected.append(key)
    scores = [name_score(r[2]["place"],norm(head)) for r in rows]
    best = max(scores,default=0)
    key = req.target
    kind = category(head)
    # ‘없는 지점 + 업종’에서 다른 지점으로 대상을 넓히면 안 된다.
    if not best and re.search(r"[a-z]+\d+|[가-힣]{1,3}비(?:원|투|쓰리)",re.sub(r"day\d+", "",head)):
        kind = "지점"
    by_position = not best and only_position(head)
    if not best and not (kind or key or follow or by_position):
        return
    if not best and not kind and follow:
        kind = before.omit_category
        key = key or before.omit_target
    if best:
        hits = [r for r,score in zip(rows,scores) if score==best]
    elif by_position:
        hits = [r for r in rows if not r[4]]
    elif key:
        hits = [r for r in rows if r[1]==key]
    else:
        hits = [r for r in rows if in_category(r[2]["place"],kind)]
    if key:
        hits = [r for r in hits if r[1]==key]
    if not kind and len(hits)==1:
        kind = before.omit_category if prior else ""
    scoped = days[0] if days else 0
    calendar = selected_date(text,course)
    if calendar<0 or calendar and scoped and calendar!=scoped or days and not 1<=scoped<=len(course["days"]):
        return ask("day","여행 기간과 날짜가 맞지 않아요. 며칠째 방문을 볼까요?","That date does not match this trip. Which day should I check?")
    if calendar:
        scoped = calendar
    if not scoped and re.search(r"이날|해당일|보고있는날|thisday",head):
        scoped = req.day
    if not scoped and re.search("오늘|today",head) and "오늘말고" not in head:
        today = insert.datetime.now(insert.timezone(insert.timedelta(hours=9))).date()
        scoped = next((i for i,d in enumerate(course["days"],1) if d.get("date")==today.isoformat()),0)
        if not scoped:
            return ask("day","오늘은 이 여행 기간에 없어요. 어느 날 일정을 볼까요?","Today is outside this trip. Which day did you mean?")
    if not scoped and prior and (date_reply or re.search(r"그날|그때|거기|그곳",head)):
        scoped = before.omit_day
    if not scoped and before.only_day:
        scoped = before.day or req.day
    if not scoped and by_position:
        scoped = req.day
    if scoped:
        if re.search("새벽|자정",head) and not re.search("밤부터|밤에시작",head):
            expected=course["days"][scoped-1].get("date") if 1<=scoped<=len(course["days"]) else None
            hits=[r for r in hits if (r[3].get("end_date")==expected if expected and r[3].get("end_date") else r[0]==scoped)]
        else:
            hits = [r for r in hits if r[0]==scoped]
    hits = [r for r in hits if hours_fit(r[3],head)]
    if by_position and re.search("유일한|하나뿐인|only",head) and len(hits)!=1:
        return ask("target","이날의 방문 수를 확인해 주세요. 어느 한 곳을 뺄까요?",
                   "Please check the number of stops. Which one should I skip?")
    if scoped and re.search("마지막(?!날)|last(?!day)|final",head):
        hits = [r for r in hits if not r[4]][-1:]
    if not hits:
        scope = f"{scoped}일차" if scoped else "이 여행"
        en = f"day {scoped}" if scoped else "this trip"
        return ask("absent",f"{scope}에서 지목하신 방문을 찾지 못했어요. 다른 곳은 그대로 둘게요.",
                   f"No matching visit on {en}. No other stop will be changed.")
    if prior and not first and not withdraw and (
            key or follow or any(r[1]==before.omit_target for r in hits) or kind and kind==before.omit_category):
        first = before.priority_kind
    ctx.topic="visit"
    ctx.target=ctx.request=ctx.pending=ctx.offer=ctx.activity=""
    ctx.before=ctx.after=""
    ctx.shown=[]
    ctx.omit_category=kind
    ctx.priority_kind=first
    ctx.omit_phase="pick"
    ctx.omit_day=scoped
    ctx.omit_target=""
    if len(hits)>1:
        return ask("target","맞는 방문이 여러 곳이에요. 어느 일정을 뺄까요?","Which matching visit should I skip?",
                   [chat.chip(req,label(r,False),label(r,True),target=r[1]) for r in hits])
    row = hits[0]
    day,key,stop,slot,hidden = row
    name=stop["place"]["name_ko"]
    ctx.day = ctx.omit_day = day
    ctx.omit_target = key
    ctx.omit_phase="change"
    ctx.dinner |= bool(re.search("저녁.{0,8}(?:"+travel.PROTECTED+")",text))
    who = label(row,False)
    en = label(row,True)
    work = req.model_copy(update=dict(day=day,target=key,context=ctx))
    if first and first not in intent.TYPES:
        return ask("clarify","먼저 들르고 싶은 곳을 다시 알려 주세요.","Which stop should come first?")
    if first and not scoped and day!=1 and not re.search("그날|당일|해당일",text):
        ctx.omit_phase="date"
        lead=f"{who} 제외 요청을 확인했어요. {first}에 먼저 들를 날은 언제예요?"
        if prior and before.omit_target==key:
            lead=(f"{day}일차 {name} 방문은 확인했어요. {first}부터 갈 날짜만 정하면 돼요."
                  if best else f"제외할 곳은 {day}일차 {name} 맞아요. {first} 방문도 같은 날부터 볼까요?")
        return ask("day",lead,
                   f"I found {en}. On which day should I put the new stop first?",
                   [chat.chip(req,"그날 먼저","That day first"),chat.chip(req,"첫날 먼저","First day first")])
    if first:
        result,reason = with_priority(work,ctx,source,course,progress,row,first)
    else:
        result = drop(work,ctx,source,course,progress,row)
        reason = "protected"
    if not result or isinstance(result,dict):
        if first:
            reason_ko = {
                "protected":"완료한 방문·숙소·고정 약속을 지켜야 해요.",
                "multiple":"먼저 들를 수 있는 방문이 여러 곳이에요.",
                "hidden":"다른 밀도에 이미 같은 종류의 방문이 있어요.",
                "shortage":"이 지역과 조건에서 메뉴가 확인된 후보가 없어요." if first in insert.MEALS else "조건에 맞는 후보가 없어요.",
                "time":"영업시간과 이동·체류 시간을 함께 맞추기 어려워요."}
            why = reason_ko[reason]
            # 다른 날의 메뉴 근거는 대안 안내에만 쓴다. 사용자 동의가 없는 날짜 간 이동과 중복 추가는 막는다.
            alternative = ""
            if reason == "shortage" and first == "치킨집":
                existing = next(((i,s["place"]) for i,_,s,_,masked in rows
                                 if i!=day and not masked and in_category(s["place"],first)),None)
                if existing:
                    other,place = existing
                    item = insert.chicken_item(place["activity_basis"])
                    why = (f"{day}일차에 새로 넣을 후보는 확인되지 않아요. "
                           f"{other}일차 {place['name_ko']}의 공개 메뉴에는 ‘{item}’이 있어요.")
                    alternative = f" Day {other} includes {place['name_ko']}, which lists {item}."
            ctx.omit_phase="blocked"
            choices=[chat.chip(req,"제외만 검토","Review removal only",target=key),chat.chip(req,"원안 유지","Keep original")] if reason!="protected" else []
            lead = f"{who} 제외와 {first} 우선 방문을 함께 검토했어요."
            if prior and before.omit_target==key:
                lead = (f"지목하신 {day}일차 {name} 맞아요. {first}부터 가려는 조건도 유지했어요."
                        if best else f"{day}일차 {name} 방문을 빼고 싶으시군요. {first} 우선 방문도 함께 확인했어요.")
            question = " 제외만 먼저 검토할까요?" if choices else ""
            return ask(reason,f"{lead} {why} 기존 일정은 그대로예요.{question}",
                       f"I checked removing {en} and the first stop together. " + {
                           "protected":"Completed stops, stays and bookings must remain.",
                           "multiple":"Several places match the first stop.",
                           "hidden":"That visit already exists at another density.",
                           "shortage":"No verified candidate fits.",
                           "time":"I couldn’t fit travel, stay and opening hours."}[reason]+alternative+" Nothing changed.",choices)
        if result and result.get("ask")=="scope":
            return ask("scope",f"{who} 방문을 찾았어요. "+result["message"],f"I found {en}. "+result["message"])
        if progress["visits"].get(key,"pending")!="pending":
            return ask("protected",f"{who} 방문은 이미 진행 기록이 있어요. 남아 있는 방문을 골라 주세요.",
                       f"{en} already has a progress record. Choose a pending stop.")
        if stop.get("reserved"):
            return ask("protected",f"{who} 방문은 예약되어 있어요. 예약을 유지하고 다른 방문을 골라 주세요.",
                       f"{en} is reserved. Keep the booking and choose another stop.")
        if (key in ctx.protected or key in source.get("_protected",{}) or slot.get("fixed") or stop.get("fixed_time")
                or key in source["days"][day-1].get("_edit_scope",{}).get("fixed_ids",[])
                or any(f["place_id"]==key for f in source.get("fixed",[]))):
            return ask("protected",f"{who} 방문은 고정되어 있어요. 다른 방문을 골라 주세요.",
                       f"{en} is fixed. Choose another stop.")
        return ask("protected",f"{who} 방문을 찾았어요. 완료·예약·숙박 또는 고정된 방문은 유지해야 해요.",
                   f"I found {en}. Completed, reserved, overnight or fixed stops are protected.")
    _,view=result
    ctx.target = key
    if first:
        msg=f"{who} 대신 {view['after']}에 먼저 들르는 안이에요. 나머지 방문 순서는 그대로예요."
        if prior and before.omit_target==key:
            lead = f"지목하신 {name} 대신" if best else f"{name} 제외 요청을 유지하고"
            msg=f"{lead} {day}일차에 {view['after']}부터 가는 안이에요. 저장 전까지 기존 일정은 그대로예요."
        eng=f"Skip {en} and visit {view['after']} first. Other stops stay in order."
        if first=="치킨집":
            added=next(s["place"] for s in view["course"]["days"][day-1]["stops"] if edit.place_id(s)==view["new_id"])
            item=insert.chicken_item(added["activity_basis"])
            msg += f" 확인한 메뉴는 ‘{item}’이에요."
            eng += f" Listed dish: {item}."
    elif hidden:
        msg=f"{who} 방문은 지금 {course['style']} 일정에는 없어요. 변경을 확정하면 다른 밀도에서도 제외돼요."
        eng=f"{en} is not in the current view. Confirm to exclude it across densities."
    elif not slot.get("next_day") and edit.visits(course["days"][day-1])[-1]["id"]==key:
        names = [s["place"]["name_ko"] for s in view["course"]["days"][day-1]["stops"]]
        kept = " · ".join(names) if len(names)<=3 else "앞선 방문"
        msg=f"{day}일차 마지막 방문인 {name}만 빼는 안이에요. {kept} 일정은 그대로예요."
        eng=f"I propose skipping only {name}, the last stop on day {day}. Earlier visits stay as planned."
    else:
        msg=f"{who} 방문만 빼는 안이에요. 다른 방문은 그대로예요."
        eng=f"I propose skipping only {en}. All other visits stay."
    view["message"]=chat.pick(req,msg,eng)
    return chat.proposal(req,ctx,result)

