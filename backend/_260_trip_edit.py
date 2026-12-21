"""기존 여행과 수정 한 문장 → 해당 일차의 대안, 명시적 확인 후 버전 갱신.

[수업 기반] 01_Python/01_basic.py 69~83행, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py
94~110행의 사전과 조건 분기. [PnJ 적용] 053 공개 후보와 067·241·245의 운영·이동·시간 검사를 재사용한다.
"""
import hashlib
import json
import re
import time
from collections import OrderedDict
from threading import Lock
from copy import deepcopy
from datetime import date, timedelta
from functools import partial
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from . import _053_tourism_mcp as catalog
from . import _067_course_schedule as schedule
from . import _069_travel_plans as plans
from . import _241_daily_itinerary as daily
from . import _245_style_schedule as modes
from . import _314_edit_weather as weather
from ._015_intent import Contract


class Conversation(Contract):
    """탭 안에서만 이어 갈 단서. 버전·권한·예약·사진 근거는 이 값으로 판정하지 않는다."""
    topic: Literal["", "stay", "rest", "visit", "add"] = ""
    pending: Literal["", "place", "through", "alternative", "rest", "destination", "stay", "widen", "kind", "slot", "ask_day", "retry_add", "change_kind", "add_offer"] = ""
    day: int = Field(default=0, ge=0, le=7)
    target: str = Field(default="", max_length=120)
    through: str = Field(default="", max_length=120)
    request: str = Field(default="", max_length=600)
    hotel_ids: list[str] = Field(default_factory=list, max_length=30)
    # 열람 중인 일차, 숙박일, 사진 카드의 교체 지점을 따로 둔다. 저장 시에는 서버의 원안으로 다시 대조한다.
    stay_id: str = Field(default="", max_length=120)
    stay_night: int = Field(default=0, ge=0, le=7)
    luxury: bool = False
    higher_cost: bool = False
    no_photos: bool = False
    replacing_stay: bool = False
    selected: str = Field(default="", max_length=120)
    wide: bool = False
    closer: bool = False
    locked: bool = False
    dinner: bool = False
    all_nights: bool = False
    activity: str = Field(default="", max_length=20)
    after: str = Field(default="", max_length=120)
    before: str = Field(default="", max_length=120)
    period: str = Field(default="", max_length=10)
    inferred_period: bool = False
    choice: int = Field(default=0, ge=0, le=100)
    inquiry: bool = False
    only_day: bool = False
    require_indoor: bool = False
    free_only: bool = False
    latest_end: int = Field(default=0, ge=0, le=1440)
    avoid_alcohol: bool = False
    no_questions: bool = False
    avoid_meat: bool = False
    asked_meal: bool = False
    reference: str = Field(default="",max_length=120)
    last_query: Literal["","stay","distance","next","address","meal","time"] = ""
    access: bool = False
    # 제외와 첫 방문 요청은 별개다. 생략된 정정 발화를 탭 안에서만 이어 간다.
    omit_category: str = Field(default="", max_length=30)
    priority_kind: str = Field(default="", max_length=30)
    omit_day: int = Field(default=0, ge=0, le=7)
    omit_phase: str = Field(default="", max_length=12)
    omit_target: str = Field(default="", max_length=120)
    # 동행·접근과 직전 방문 조건을 서로 독립적으로 이어간다. 진행 기록이나 예약 근거가 아니다.
    companion: bool = False
    walking_ok: bool = False
    seat: bool = False
    protected: list[str] = Field(default_factory=list, max_length=200)
    meal_anchor: Literal["", "아침", "점심", "저녁", "식사"] = ""
    meal_side: Literal["", "before", "after"] = ""
    delay: int = Field(default=0, ge=0, le=6040)
    nearby: str = Field(default="", max_length=120)
    offer: str = Field(default="", max_length=200)
    restroom: bool = False
    start_minute: int = Field(default=0,ge=0,le=1439)
    budget: int = Field(default=0, ge=0, le=1000000000)
    art: Literal["", "회화", "사진", "조각"] = ""
    minutes: int = Field(default=0, ge=0, le=6040)
    # 화면에 보인 순서와 후보의 실제 순위를 분리한다. 재조회 때 지문으로 같은 후보인지 확인한다.
    shown: list[str] = Field(default_factory=list, max_length=101)
    focus_kind: Literal["", "time", "hotel", "uncertain"] = ""


class Edit(Contract):
    chat: bool = False
    dialog: str = Field(default="", max_length=48)
    turn: int = Field(default=0, ge=0)
    context: Conversation = Field(default_factory=Conversation)
    hotel_id: str = Field(default="", max_length=120)
    stay_id: str = Field(default="", max_length=120)
    stay_night: int = Field(default=0, ge=0, le=7)
    stay_all: bool = False
    style: plans.Style | None = None
    kind: Literal["option", "plan"]
    id: str = Field(min_length=1, max_length=64)
    version: int = Field(default=0, ge=0)
    revision: int = Field(default=0, ge=0)
    day: int = Field(ge=1, le=7)
    text: str = Field(min_length=1, max_length=600)
    through: str = Field(default="", max_length=120)
    target: str = Field(default="", max_length=120)
    confirm: str = Field(default="", max_length=64)
    lang: Literal["ko", "en"] = "ko"


def message(req, code, ko, en):
    return {"ask": code, "message": en if req.lang == "en" else ko}


def rest_tone(reply, tone, lang):
    """기존 002의 회원 입력 한 글자에만 반응하며 확인 질문과 그 다음 행동을 유지한다."""
    if lang == "en":
        words = {"F":"That sounds exhausting. Take your time.",
                 "T":"Let’s reduce the walking and make time to rest."}
    else:
        words = {"F":"많이 힘드셨겠어요. 잠시 숨을 돌려도 좋아요.",
                 "T":"지치셨군요. 이동을 줄이고 쉴 방법을 찾아볼게요."}
    if tone in words:
        reply["message"] = words[tone] + " " + reply["message"].split(". ", 1)[-1]


def place_id(stop):
    return stop["place"]["id"]


def visits(day):
    return [s for s in day.get("slots", []) if s["status"] == "visit"]


def reached_visit(text, *, lunch=False):
    """과거에 마친 방문만 진행으로 본다. ‘먹을 예정’, ‘다녀오진 않았어’는 진행 기록이 아니다."""
    if re.search(r"다녀오(?:진|지는|지)?않|다녀온.{0,4}(?:아니|아냐|아님)|아직(?:안|못)|가정|예정",text):
        return False
    prefix = r"점심(?:까지)?(?:는|을)?" if lunch else r"까지(?:는)?"
    done = r"(?:다녀왔|먹었|마쳤|갔|방문했|끝났|왔|봤|먹고왔|다녀온)"
    if lunch:
        done += r"|먹은곳"
    completed = re.search(prefix+r"(?:"+done+r")(?!다면|으면|을때|을경우|더라면|다고(?:치|가정|하면|생각)|다는?건아니|던건아니|을뿐이라면)",text)
    if completed:
        return True
    english = r"finishedlunch" if lunch else r"finished|visited"
    return bool(re.search(english,text) and not re.search("not|never|haven't|hasn't|haven’t|unvisited|unfinished",text))


def focus(req, course, progress, *, allow_selected=False):
    """기준 일차는 찾을 범위일 뿐 방문 기록이 아니다. 다녀왔다는 명시적 답만 반영한다."""
    text = re.sub(r"\s+", "", req.text.lower()).replace("café", "cafe")
    # 범위를 추측해 엉뚱한 날을 고치지 않는다. 하루치 변경을 확인한 뒤 다음 날을 다룬다.
    days = {int(x) for x in re.findall(r"(\d+)일(?:차|째)", text)}
    days.update(int(x) for x in re.findall(r"day(\d+)", text))
    for n, word in enumerate(("첫", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째"), 1):
        if word + "날" in text:
            days.add(n)
    if "마지막날" in text:
        days.add(len(course["days"]))
    if len(days) > 1:
        return message(req, "scope", "바꾸려는 일차를 하나씩 알려 주세요.", "Choose one day at a time.")
    index = next(iter(days), req.day)
    if re.search("하지마|바꾸지|빼지|제외하지|삭제하지|안바꿔|안바꾸|실내말고|don't|donot", text):
        return message(req, "scope", "원안을 유지했어요. 원하는 변경만 알려 주세요.",
                       "No changes. Specify just the change you want.")
    day = next((d for d in course["days"] if d["day_index"] == index), None)
    if not day or not visits(day) or day.get("route_steps") or day.get("stay"):
        return message(req,"scope","방문 시각이 있는 일차를 선택해 주세요. 순서 고정·숙박 전용 일정은 유지했어요.",
                       "Choose a day with timed visits. Fixed routes and stay-only plans are unchanged.")
    if re.search("그시간|동시에|같은시각|sametime", text) and (course.get("fixed") or re.search("예약|약속|booking",text)):
        return message(req,"conflict","예약과 시간이 겹쳐요. 예약은 유지하고 그 전이나 뒤의 방문을 선택해 주세요.",
                       "That overlaps a booking. Keep it and choose a visit before or after it.")
    order = course["stop_ids"]
    rows = visits(day)
    labels = {s["id"]:s["label"] for s in rows}
    places = {place_id(s):s["place"] for s in day["stops"]}
    # 진행표의 키는 장소 ID다. 다른 날 같은 지점도 모두 미방문이고 당일 한 건이 확실할 때만 분리한다.
    repeated = len(order) != len(set(order))
    if (len(rows)!=len(labels) or any(i not in order or i not in places for i in labels)
            or repeated and (not allow_selected or not req.target or req.through or
                             any(status!="pending" for status in progress["visits"].values()))):
        return message(req,"scope","같은 방문을 구별할 수 없어 원안을 유지했어요.","The visit is ambiguous. Your trip is unchanged.")
    done = max((i for i,k in enumerate(order) if progress["visits"].get(k) != "pending"), default=-1)
    through = req.through
    if not through and reached_visit(text):
        reached = [k for k,t in labels.items() if t+"까지" in text or places[k]["name_ko"].replace(" ","")+"까지" in text]
        if not reached and ("점심" in text or "lunch" in text):
            reached = [k for k,t in labels.items() if t in ("식사","점심","점심 식사","브런치")]
        if len(reached) == 1:
            through = reached[0]
        else:
            return ask_start(req)
    if through and through != "start":
        if through not in order or order.index(through)<done:
            return ask_start(req)
        done = order.index(through)
    remaining = [k for k in labels if order.index(k)>done]
    if not remaining:
        return message(req,"scope","이미 마친 일정이에요. 남은 일차를 선택해 주세요.","Choose a day with remaining visits.")
    indoor = bool(re.search("실내|indoor|inside", text))
    from . import _273_visit_intent as intent
    # 기존 비채팅 호출에서도 부정·가정이 붙은 제외를 단독 삭제로 실행하지 않는다.
    omit = intent.operation(text)[0]=="remove"
    if omit and intent.veto_removal(text):
        return message(req,"hold","제외할 뜻이 분명하지 않아 일정을 유지할게요.","I’ll leave the visits unchanged.")
    if not omit and re.search(intent.REMOVE,text) and not req.chat:
        return message(req,"scope","제외할지 불분명해 원래 일정을 유지했어요.","No visit was removed.")
    store = bool(re.search("편의점|conveniencestore",text)) and not omit
    rest = bool(re.search(r"쉬|쉴|휴식|rest(?!aurant)",text))
    room = bool(re.search("숙소|호텔|hotel|lodging",text))
    if store and re.search("클럽|공연|club|concert",text):
        matches = [k for k,p in places.items() if "클럽" in p["activities"] or "공연 관람" in p["activities"]]
    else:
        matches = [k for k,p in places.items() if p["name_ko"].replace(" ","").lower() in text and k!=through]
        if not matches:
            for expr,tag in (("산책|walk","산책"),("카페|cafe","카페"),("식당|식사|restaurant","식사"),("전시|exhibition","전시")):
                if re.search(expr+r"(?:만|은|는|을|를|대신|빼|말고|에서|취소|삭제|제외|with|$)",text):
                    matches = [k for k,p in places.items() if tag in p["activities"] or tag in labels[k]]
                    break
    # 오전과 오후에 같은 활동이 있어도 지정하지 않은 시간대의 방문을 바꾸지 않는다.
    period = re.search(r"(오전|오후|morning|afternoon)(?:에|의)?(?:있는)?(?:산책|카페|식당|전시|walk|cafe|visit)", text)
    if period:
        afternoon = period[1] in ("오후", "afternoon")
        allowed = {s["id"] for s in rows if s.get("from") and
                   ((modes.minute(s["from"]) >= 720) == afternoon)}
        matches = [k for k in matches if k in allowed]
        if (req.target and req.target not in allowed) or not (matches or req.target):
            return message(req, "target", "해당 시간대의 방문을 확인해 주세요.", "Check the visit in that time period.")
    if req.target:
        if matches and req.target not in matches:
            return message(req,"target","장소와 요청이 달라요. 바꿀 방문을 다시 골라 주세요.","Pick the visit that matches your request.")
        matches=[req.target]
    if not matches and not req.target and re.search("지금|다음|바로|next|now",text) and done<0 and not through:
        return ask_start(req)
    if not matches and (through or done>=0) and re.search("지금|다음|next|now",text):
        if done+1<len(order) and order[done+1] in remaining:
            matches=[order[done+1]]
    if not matches or (len(matches)>1 and not re.search("다음|next",text)):
        return message(req,"target","어느 방문을 바꿀까요? 한 곳만 골라 주세요.","Which visit should change? Choose one.")
    key = next((x for x in matches if x in remaining),matches[0])
    stop = next((s for s in day["stops"] if place_id(s)==key),None)
    # 305에서 원래 요청과 일치하는 실제 방문 하나를 특정했을 때에만 추천 핵심 방문의 제외·교체를 검토한다.
    release = allow_selected and bool(req.target) and req.target == key
    stay = day.get("stay_over") or (day.get("lodging_request") or {}).get("place_id")
    if key not in remaining or not stop or stop.get("fixed_time") or stop.get("reserved") or key==stay or (
            not store and (stop.get("role")=="anchor" and not release or key in [x.get("place_id") for x in course.get("fixed",[])])
            or any(row.get("fixed") and row["id"]==key for row in rows)):
        return message(req,"target","방문 기록·숙소·고정 약속·핵심 장소는 유지해요. 다른 방문을 선택해 주세요.",
                       "Completed visits, stays, bookings and anchors are protected. Choose another stop.")
    # '다음'만으로는 원래 부탁한 필수 방문을 덮지 않는다. 장소 선택이나 활동 지정이 필요하다.
    if not req.target and any(s["id"]==key and s.get("required") for s in rows) and not store and not (
            any(t in text for t in places[key]["activities"]) or places[key]["name_ko"].replace(" ","").lower() in text
            or re.search("walk|cafe|restaurant|museum",text)):
        return message(req,"target","바꾸려는 핵심 방문을 골라 주세요. 나머지는 유지할게요.","Choose the required visit to override.")
    if (store or (omit and room)) and (not stay or stay not in order or list(labels)[-1]!=key):
        return message(req,"target","복귀 숙소나 중간 방문을 먼저 확인해야 해요. 나머지 일정은 그대로 두었어요.",
                       "Confirm the return stay and intervening visits. No other visits were cancelled.")
    action = ("store" if store else "remove" if omit else "indoor" if indoor else
              "cafe" if re.search("카페|cafe",text) else "rest" if rest else "museum" if re.search("전시|박물관|museum",text) else "")
    if not action:
        return message(req,"scope","한 곳을 실내·카페·전시로 교체하거나 제외할 수 있어요. 원하는 변경을 알려 주세요.",
                       "Replace one visit with an indoor stop, café or museum, or skip it.")
    return day, key, action, done


def ask_start(req):
    return message(req,"through","어디까지 다녀오셨어요?","Which visit have you finished?")


def alternatives(day, action, key, course, scope, facts):
    """공개 근거·지역·예산을 통과한 이웃만 쓴다. 카페 분류는 실내 좌석의 증거가 아니다."""
    if action == "remove":
        yield None
        return
    ctx = [], scope.get("required", []), scope.get("avoided", []), []
    allowed = set(scope.get("ids", []))
    used = set(course["stop_ids"])
    i = [place_id(s) for s in day["stops"]].index(key)
    # 교체할 카페의 가까운 순서는 기존 방문지가 기준이다. 직전 장소에서의 이동은 try_day에서 따로 검산한다.
    center = day["stops"][i if action in ("store","cafe") else max(0,i-1)]["place"]
    when = date.fromisoformat(day["date"]) if day.get("date") else None
    if action=="store" and when and visits(day)[i].get("next_day"):
        when += timedelta(days=1)
    pool = []
    # 앞뒤 날의 비용과 바꾸지 않은 방문은 그대로 남는다. 같은 여유분을 두 번 쓸 수 없다.
    replaced = None if action == "store" else key
    def remaining(limit, itinerary):
        spent = sum(s.get("fee_won") or 0 for d in itinerary for s in d["stops"] if place_id(s) != replaced)
        return limit - spent if limit is not None else None

    original = next(d for d in course["days"] if d["day_index"] == day["day_index"])
    day_limit = remaining(scope.get("budget"), [original])
    total_limit = remaining(scope.get("total_budget"), course["days"])
    limits = [limit for limit in (day_limit, total_limit) if limit is not None]
    for p in catalog.route_places(daily=True):
        if p.id in used or p.kind!="place" or p.id not in allowed:
            continue
        tags = set(p.activities)
        cafe = "카페" in tags and p.category in ("음식점","카페")
        if action=="store":
            ok = p.category=="편의점" or "편의점" in tags
        elif action=="museum":
            ok = bool(tags & {"전시","박물관","미술관"})
        elif action=="cafe":
            ok = cafe
        else:
            ok = cafe or (p.indoor and tags.intersection({"독서","휴식","전시","박물관","미술관","청음"}))
        if not ok or p.meeting_start or p.reservation or ("숙박" in tags or "음주" in tags):
            continue
        if scope.get("food_check") and (cafe or action=="store"):
            continue
        if action=="indoor" and p.indoor is not True:
            continue
        info = facts["places"].get(p.id,{})
        if not schedule.neighbor_allowed(p,info,ctx,catalog.SearchFilter(),when,False,strict=True):
            continue
        fee = schedule.fee_for(p,info)[0]
        if scope.get("crowd") == "avoid_sparse" and tags.intersection({"한적","한산","고요한 곳"}):
            continue
        if scope.get("crowd") == "avoid_crowds" and tags.intersection({"혼잡","붐비는 곳"}):
            continue
        if limits and (fee is None or fee > min(limits) or cafe or action == "store"):
            continue
        km = catalog.separation_km(p,modes.point(center))
        if km <= (0.65 if action=="rest" else 2):
            pool.append((km,p.id,p))
    for _,_,p in sorted(pool):
        yield p


def unknown_transfers(day):
    """기존 미확인 이동만 유지하려고 출발·도착지, 수단, 양쪽 일정 시각을 대조한다."""
    slots = day["slots"]
    for i, slot in enumerate(slots):
        leg = slot.get("leg")
        if slot["status"] != "travel" or not leg or leg.get("travel_min") is not None:
            continue
        # 이동 시간 자체는 비어 있다. 앞뒤의 수속·방문 시간을 사용하고 확인용 공백은 더하지 않는다.
        def boundary(items, field):
            return next((s.get(field) for s in items if s["status"] in ("visit","wait","rest")),None)
        yield (leg["from_id"], leg["to_id"], leg["mode"], bool(leg.get("return")),
               boundary(reversed(slots[:i]),"to"), boundary(slots[i+1:],"from"))


def try_day(day, original, course, action, key, new, facts, *, failures=None):
    """현재 모드의 방문만 재편성한다. 바꾸지 않은 방문·대기·약속의 시작과 끝은 움직이지 않는다."""
    metrics = day["mode_summary"]
    if failures is None:
        failures = set()
    start = modes.minute(metrics.get("start"))
    if start is None or not metrics.get("activity_window_min"):
        return
    end = start+metrics["activity_window_min"]
    current = {place_id(s):s for s in day["stops"]}
    by_id = {place_id(s):s["place"] for d in course["days"] for s in d["stops"]}
    room_id = day.get("stay_over") or (day.get("lodging_request") or {}).get("place_id")
    room = by_id.get(room_id)
    origin = day.get("origin_id") or (course.get("origin_id") if day["day_index"]==1 else None)
    if origin and origin not in by_id:
        external = facts.get("origin_place")
        if not external or external["id"] != origin:
            return
        by_id[origin] = external
    mode = day.get("mode") or course.get("mode")
    if mode not in schedule.TRAVEL_MODES:
        return
    modified = deepcopy(original)
    modified.pop("_edited",None)
    nodes = []
    extra = []
    slots = []
    visit_rows = {s["id"]:s for s in visits(day)}
    # 당일 원안에 상대 시간만 있으면 245가 계산한 실제 방문 시각을 기준으로 삼는다.
    source_rows = modified.get("slots") or [
        visit_rows.get(place_id(s),{"status":"visit","id":place_id(s)}) for s in modified["stops"]]
    for row in source_rows:
        pid = row.get("id")
        if row["status"]!="visit":
            slots.append(row)
            if row["status"] in ("check","wait","rest") and (row.get("from") or row["label"]=="쉬어 가기"):
                timing = next((s for s in day["slots"] if s.get("label")==row["label"] and s.get("from")),None)
                if not timing:
                    return
                t,_ = modes.interval(timing)
                p = modes.check_place(row,by_id)
                nodes.append(dict(slot=row,place=p,stop=None,detail={},label=row["label"],required=True,
                                  exact=t,preferred=t,basis=None,duration=timing["minutes"]))
            else:
                extra.append(row)
            continue
        if pid!=key or action=="store":
            slots.append(row)
            if pid in current:
                visit = visit_rows[pid]
                node = modes.as_node(deepcopy(current[pid]),visit,{},facts["places"].get(pid,{}),room_id)
                node.update(exact=node["preferred"],duration=visit["minutes"])
                nodes.append(node)
        if pid!=key or not new:
            continue
        cafe = "카페" in new.activities
        label = "편의점" if action=="store" else "카페" if cafe else "실내 방문" if new.indoor else "전시"
        details = facts["places"].get(new.id,{})
        stop = schedule.make_stop(new,"cafe" if cafe else "activity",details,None)
        stop["required"] = True
        duration = new.duration_minutes or (15 if action=="store" else 45 if cafe else 60)
        a,b = modes.interval(visit_rows[key])
        at = b + schedule.BUFFER_MINUTES if action=="store" else a
        if action=="store":
            end=at+duration+30
        slot = {**modes.timed(day,"visit",label,at,at+duration), "id":new.id, "required":True,
                "label_en":"Convenience store" if action=="store" else "Café" if cafe else "Visit",
                "reason":"바꾸고 싶은 구간과 앞뒤 이동을 고려한 후보예요.",
                "reason_en":"A nearby alternative for the requested part of the day."}
        slots.append(slot)
        node = modes.as_node(stop,slot,{},details,room_id)
        nodes.append(node)
    if not nodes or not any(n["stop"] for n in nodes):
        failures.add("empty")
        return
    if action=="remove" and room and visits(day)[-1]["id"]==key:
        end = nodes[-1]["exact"] + nodes[-1]["duration"]
    if modes.allocate(day,nodes,start,end,by_id.get(origin),mode,facts,schedule.BUFFER_MINUTES,course["style"]):
        failures.add("time")
        return
    if new:
        changed = next(n for n in nodes if n["place"] and n["place"]["id"]==new.id)
        at = changed["begin"]
        when = date.fromisoformat(day["date"]) + timedelta(days=at//1440) if day.get("date") else None
        available = daily.opportunity(new,details,when,at%1440,changed["duration"],at%1440+changed["duration"])
        if not available or (action in ("store","cafe") and not available[1]):
            failures.add("hours")
            return
        changed["checked"] = available[1]
        slot.update(modes.timed(day,"visit",label,at,at+changed["duration"]),hours_checked=available[1])
    if action=="store":
        end=nodes[-1]["begin"]+nodes[-1]["duration"]
    if room and nodes[-1]["place"] and nodes[-1]["place"]["id"]!=room_id:
        back = modes.route(nodes[-1]["place"],room,mode,facts)
        if back["travel_min"] is None or mode=="drive" and action=="store":
            failures.add("return")
            return
        limit = end+back["travel_min"]+schedule.BUFFER_MINUTES
    else:
        limit = end if room else None
    notes = []
    result = modes.timeline({**day,"cost":None},nodes,start,end,room,mode,facts,schedule.BUFFER_MINUTES,notes,limit)
    if isinstance(result,str):
        failures.add("return")
        return
    # [PnJ 적용] 퇴실할 숙소가 미정인 앞 구간은 그대로 두되 새로 생긴 이동을 0분으로 승인하지 않는다.
    if result["mode_summary"]["travel_min"] is None:
        unchanged = list(unknown_transfers(day))
        for leg in unknown_transfers(result):
            if leg not in unchanged:
                failures.add("travel")
                return
            unchanged.remove(leg)
    if metrics.get("window_min") is None:
        failures.add("return")
        return
    finish = start+result["mode_summary"]["window_min"]
    following = next((d for d in course["days"] if d["day_index"]==day["day_index"]+1),None)
    # 자정 뒤의 늦은 출발 조건과 다음 날 예약을 침범하지 않는다.
    if finish >= modes.DAY and following:
        next_start=modes.minute(following.get("mode_summary",{}).get("start"))
        if next_start is None or finish>=modes.DAY+next_start:
            return
    if finish > start+metrics["window_min"] and action!="store":
        return
    if action=="store" and (not room or not following or day.get("window_end") or day.get("end_time")):
        return
    recalculated = {**day,**result,"optional_stops":day.get("optional_stops",[])}
    recalculated["slots"].extend(extra)
    for visit in visits(recalculated):
        if visit["id"] in visit_rows and any(visit.get(k)!=visit_rows[visit["id"]].get(k)
                                             for k in ("from","to","start_date","end_date")):
            return
    available_stops = {place_id(s):s for s in modified["stops"]}
    if new:
        available_stops[new.id]=stop
    modified["slots"]=slots
    modified["stops"]=[available_stops[v["id"]] for v in visits(modified)]
    # 밀도 변경 때 지운 마지막 방문의 구간을 다시 읽거나 하루의 끝을 임의로 앞당기지 않는다.
    if action!="store":
        if "legs" in modified:
            modified["legs"]=[leg for leg in modified["legs"] if key not in (leg.get("from_id"),leg.get("to_id"))]
        if not room and not modified.get("window_end") and not modified.get("end_time"):
            modified["window_end"]=modes.clock(end)
    modified["cost"]=modes.price(modified["stops"])
    modified["_edited"]={"style":course["style"],"day":recalculated}
    return modified


def project(source, index, modified, old, replacement, action):
    candidate = deepcopy(source)
    candidate["days"][index] = modified
    stops = [s for d in candidate["days"] for s in d["stops"]]
    candidate.update(stop_ids=[place_id(s) for s in stops],cost=modes.price(stops))
    if len(stops)==1:
        candidate["kind"]="single_place"
    if action!="store" and old["id"] not in candidate["stop_ids"]:
        # 처음 장소의 근거·사진·문장을 새 장소의 근거로 오인시키지 않는다.
        removed = old["name_ko"]
        for k in ("checks","reasons"):
            candidate[k]=[s for s in candidate.get(k,[]) if removed not in str(s)
                          and not (len(stops)==1 and "두 장소" in str(s))]
        # 활동형 제목은 장소명이 없어도 사라진 핵심 방문을 설명할 수 있다.
        # 그 방문에 기대던 추천 이유를 걷어낼 때 제목도 남은 실제 장소로 맞춘다.
        names = [s["place"]["name_ko"] for s in stops]
        if names and (removed in str(candidate.get("daily_story","")) or removed in str(candidate.get("concept",""))):
            candidate["concept"] = names[0] if len(names)==1 else names[0]+" · "+names[-1]
        for k in ("daily_story","match_reason"):
            if removed in str(candidate.get(k,"")):
                candidate[k]=" → ".join(names)
        candidate["request_evidence"]=[s for s in candidate.get("request_evidence",[])
                                       if s.get("place_id")!=old["id"] and removed not in str(s)
                                       and not any(v["id"]==old["id"] and v.get("unverified")
                                                   and s.get("day")==index+1 and s.get("label")==v["unverified"]
                                                   and s.get("detail")==v.get("reason")
                                                   for v in visits(source["days"][index]))]
    if replacement:
        candidate.setdefault("request_evidence",[]).append({
            "status":"scheduled","label":"여행중 수정","label_en":"Trip edit",
            "detail":replacement.name_ko+" 방문을 제안했어요. 실제 운영 여부를 확인해 주세요.",
            "detail_en":"Proposed stop at "+replacement.name_ko+". Verify opening hours.",
            "place_id":replacement.id,"day":index+1,"source":replacement.source,"source_url":replacement.source_url})
    return candidate


def drop_hidden(source, index, key):
    """[PnJ 적용] 현재 밀도에서 빠진 선택 방문 한 건만 원안과 검산 일차에서 함께 지운다."""
    day = deepcopy(source["days"][index])
    matches = [s for s in day["stops"] if place_id(s)==key]
    if len(matches)!=1 or key in source.get("_completed",[]) or key in source.get("_protected",{}):
        return
    stop = matches[0]
    if (stop.get("role")=="anchor" or stop.get("reserved") or stop.get("fixed_time") or stop.get("required")
            or key in day.get("_edit_scope",{}).get("fixed_ids",[])
            or key==day.get("stay_over") or key==(day.get("lodging_request") or {}).get("place_id")
            or any(f["place_id"]==key for f in source.get("fixed",[]))
            or any(v["id"]==key and (v.get("fixed") or v.get("required") or v.get("edit_minute") is not None)
                   for v in visits(day))):
        return
    day["stops"].remove(stop)
    if "slots" in day:
        day["slots"] = [s for s in day["slots"] if not (s["status"]=="visit" and s.get("id")==key)]
    if day.get("_edited"):
        # 다른 밀도에서 지운 방문이 예전 시각표를 통해 되살아나지 않게 한다.
        frozen = day["_edited"]["day"]
        if any(place_id(s)==key for s in frozen["stops"]):
            day.pop("_edited")
        else:
            frozen["optional_stops"] = [s for s in frozen.get("optional_stops",[]) if place_id(s)!=key]
    day["cost"] = modes.price(day["stops"])
    return project(source,index,day,stop["place"],None,"remove")


def propose(req, source, course, progress, *, allow_selected=False):
    focused = focus(req,course,progress,allow_selected=allow_selected)
    if isinstance(focused,dict):
        return focused
    day,key,action,done = focused
    index = course["days"].index(day)
    original = source["days"][index]
    scope = original.get("_edit_scope",{})
    old = next(s["place"] for s in day["stops"] if place_id(s)==key)
    facts = catalog.course_facts()
    if key in scope.get("fixed_ids",[]) and action!="store":
        return message(req,"target","지정 장소는 유지해요. 다른 곳을 골라 주세요.","Choose a visit that is not fixed.")
    if action!="remove" and not scope:
        return message(req,"scope","이전 저장본에는 필수·회피 조건이 남아 있지 않아 교체하지 않았어요. 방문 제외는 가능해요.",
                       "This older trip lacks its constraint record. You can still skip a stop.")
    # 직전 이동 데이터는 같은 방향·수단에만 재사용한다.
    known = [leg for leg in day.get("legs",[]) if leg.get("max_minutes") or leg.get("travel_min")]
    local_facts = {**facts, "legs": known + facts.get("legs",[])}
    failures = set()
    tried = False
    for new in alternatives(day,action,key,source,scope,facts):
        tried = True
        changed = try_day(day,original,course,action,key,new,local_facts,failures=failures)
        if not changed:
            continue
        candidate = project(source,index,changed,old,new,action)
        revised = modes.build(candidate,course["style"],facts=facts)
        if revised["mode_summary"]["status"]=="conflict" or any(
                d!=course["days"][i] for i,d in enumerate(revised["days"]) if i!=index):
            continue
        reached = course["stop_ids"][:done+1]
        if revised["stop_ids"][:len(reached)]!=reached:
            continue
        candidate["_completed"]=reached
        statuses={k:progress["visits"].get(k,"pending") for k in revised["stop_ids"]}
        for k in reached:
            if statuses[k]=="pending":
                statuses[k]="visited"
        progress={"visits":statuses,"revision":progress["revision"]+1,
                  "status":"finished" if "pending" not in statuses.values() else "in_progress" if reached else "planned"}
        return candidate,{"course":revised,"progress":progress,"day":index+1,"action":action,
                          "before":old["name_ko"],"after":new.name_ko if new else None,
                          "last":next((s["place"]["name_ko"] for d in course["days"] for s in d["stops"]
                                       if done>=0 and place_id(s)==reached[-1]),None)}
    if action=="indoor":
        return message(req,"shortage","실내 이용과 앞뒤 일정을 함께 확인한 후보가 없어요. 실내 좌석을 직접 확인할 카페 후보로 볼까요?",
                       "No verified indoor stop fits. Try a café and check indoor seating separately?")
    if action=="store":
        return message(req,"scope","복귀 전 영업과 이동을 확인할 편의점이 없어요. 숙소 복귀는 유지하고 낮 방문을 선택해 주세요.",
                       "No verified store fits before returning. Keep the return and choose a daytime stop.")
    if "empty" in failures:
        return message(req,"scope","이날의 유일한 방문이에요. 하루를 비우는 변경은 지원하지 않아 원안을 유지했어요. 다른 장소로 바꿔 볼까요?",
                       "This is the only stop that day. I can’t leave the day empty. Replace it instead?")
    if action=="cafe":
        if not tried:
            return message(req,"scope","기존 방문지 근처에서 여행 조건에 맞는 카페를 찾지 못했어요.",
                           "I found no nearby cafés matching your trip requirements.")
        if failures=={"hours"}:
            return message(req,"scope","방문할 시간에 영업이 확인되는 카페가 없어요.",
                           "I couldn’t verify a café open at the proposed time.")
        if failures and failures <= {"time","hours"}:
            return message(req,"scope","주변 카페의 영업시간과 이동·체류 시간을 기존 일정에 맞추기 어려워요.",
                           "No nearby café fits the available time for travel, opening hours and the visit.")
    if failures=={"return"}:
        return message(req,"scope","변경 후 숙소 복귀 시간을 확인하기 어려워요. 복귀 경로나 시각을 확인해 주세요.",
                       "I couldn’t verify the return to your stay. Check the route or return time.")
    if failures=={"travel"}:
        return message(req,"scope","새로 연결되는 구간의 이동시간이 미확인이에요. 이동 경로를 확인하거나 다른 방문을 골라 주세요.",
                       "The new travel time is unknown. Check the route or choose another visit.")
    return message(req,"scope","이 변경이 가능한지 확인하지 못했어요. 원안을 유지하고 다른 방문을 골라 주세요.",
                   "I couldn’t verify this change. The trip is unchanged. Choose another stop.")


# 대화 원문 없이 현재 창의 최신 순번만 잠시 둔다. 다른 탭·회원·계획과 섞지 않는다.
# 재시작·만료 후에는 이전 제안을 저장하지 않고 새 제안을 요청한다.
_turns=OrderedDict()
_turn_lock=Lock()


def active_turn(owner,req,*,start=False):
    if not req.chat or not req.dialog:
        return
    key=(owner,req.kind,req.id,req.dialog)
    now=time.monotonic()
    with _turn_lock:
        while _turns and next(iter(_turns.values()))[1]<now-3600:
            _turns.popitem(last=False)
        last=_turns.get(key,(-1,0))[0]
        if start and not req.confirm and req.turn>=last:
            _turns[key]=(req.turn,now)
            _turns.move_to_end(key)
            if len(_turns)>4096:
                _turns.popitem(last=False)
        elif req.turn!=last:
            raise HTTPException(409,"이전 제안이에요. 지금 대화의 새 제안을 확인해 주세요.")


def handle(db, owner, req, *, defer_weather=False):
    """미리보기에는 쓰지 않는다. 저장은 001의 쓰기 트랜잭션에서 다시 계산해 같은 결과일 때만 반영한다."""
    inquiry = weather.question(req)
    if req.chat and not req.confirm and not inquiry:
        from ._285_travel_reply import outward
        brief = outward(re.sub(r"[\s,.!?…~·，。]+", "", req.text.casefold()), req.text)
        if brief:
            ko,en,face = brief
            return {**message(req,"chat",ko,en), "context":req.context.model_dump(), "expression":face}
    saved = req.kind=="plan"
    if saved:
        # 제안과 실제 변경 저장 모두 현재 보고 있는 밀도를 기준으로 서버에서 계산한다.
        plan,source=plans.rebuild(db,owner,req.id,req.style)
        progress,course=plan["progress"],plan["course"]
        if progress["status"]=="finished" or (plan["version"],progress["revision"])!=(req.version,req.revision):
            raise HTTPException(409,"여행 진행 상태가 바뀌었어요. 저장한 여행을 다시 열어 주세요.")
    else:
        source=plans.option_source(db,owner,req.id)
        course=modes.build(source,req.style or plans.INITIAL_STYLE)
        progress=plans.option_progress(source,course)
    plans.validate_schedule(course)
    # 예보 조회도 소유권·버전은 확인한다. 조회 자체는 앞서 고른 제안의 유효 순번을 바꾸지 않는다.
    if inquiry:
        if req.confirm:
            raise HTTPException(409, "날씨 확인만으로 일정을 변경할 수 없어요.")
        if inquiry == "indoor":
            active_turn(owner,req,start=True)
        lookup = partial(weather.answer, req, course, inquiry)
        return lookup if defer_weather else lookup()
    active_turn(owner,req,start=True)
    if req.chat:
        # 검색은 편집 가능 여부와 별개다. 제안은 확인할 때도 같은 조건으로 다시 계산한다.
        from . import _264_edit_dialog
        proposal = _264_edit_dialog.route(req, source, course, progress)
    else:
        proposal=propose(req,source,course,progress)
    if isinstance(proposal,dict):
        if req.confirm:
            raise HTTPException(409, proposal.get("message") or "변경안을 다시 확인해 주세요.")
        return proposal
    candidate,view=proposal
    active_turn(owner,req)
    if view.get("action")=="add" or view.get("context",{}).get("topic")=="add":
        from . import _266_add_visit as insert
        if not insert.preserves(course,view) or not insert.source_intact(source,candidate,view):
            raise HTTPException(409,"기존 일정이 유지되지 않아 중단했어요. 다시 확인해 주세요.")
    # 원문이나 사용자가 보낸 시각은 저장하지 않는다. 계산된 실제 방문 중 명시한 보호만 공통으로 남긴다.
    context = view.get("context", {})
    protected = set(context.get("protected", []))
    if context.get("dinner"):
        protected.update(v["id"] for v in visits(course["days"][view["day"]-1]) if "저녁" in v["label"])
    # [PnJ 적용] 새 대화에는 이전 대화의 보호 단서가 없을 수 있으므로 저장한 조건도 직접 대조한다.
    held = protected.union(source.get("_protected", {}))
    if held:
        def held_visits(plan):
            return [(d["day_index"], v["id"], modes.interval(v)) for d in plan["days"]
                    for v in visits(d) if v["id"] in held]
        if held_visits(course)!=held_visits(view["course"]):
            warning = message(req,"protected","지켜 달라고 하신 방문과 시각은 유지할게요. 다른 곳을 바꿔 볼까요?",
                              "That would change a protected visit or time. Try another stop?")
            if req.confirm:
                raise HTTPException(409,warning["message"])
            return {**warning,"context":context}
    plans.pin_visits(candidate,view["course"],view["progress"],protected)
    signature=json.dumps([owner,req.id,req.version,req.revision,req.dialog,req.turn,course["style"],view],sort_keys=True,ensure_ascii=False)
    token=hashlib.sha256(signature.encode()).hexdigest()
    # 선택 전에도 응답이 유실될 수 있다. 서버가 같은 제안을 다시 검산하면 같은 임시 ID를 얻는다.
    # 미리보기에는 행이 없고, 확정 성공 후에만 069의 소유자·만료 검사를 거쳐 새 ID로 읽힌다.
    if not saved:
        ident = hashlib.sha256(("option:"+token).encode()).hexdigest()[:32]
    if not req.confirm:
        return {**view,"token":token,**({} if saved else {"next_option_id":ident})}
    if token!=req.confirm:
        raise HTTPException(409,"미리보기와 달라졌어요. 변경 내용을 다시 확인해 주세요.")
    if saved:
        saved_row=db.execute("""UPDATE travel_plans SET version=version+1,style=?,course_json=?,progress_json=?
                      WHERE owner_id=? AND id=? AND version=?""",
                   (course["style"],plans.pack(view["course"],candidate),json.dumps(view["progress"]),owner,req.id,req.version))
        if saved_row.rowcount!=1:
            raise HTTPException(409,"다른 화면에서 변경된 여행이에요. 다시 열어 주세요.")
        result = {"plan":plans.owned(db,owner,req.id)}
        if req.chat:
            index = view["day"]
            label = {"hotel":"숙소", "add":"방문 추가"}.get(view["action"],"방문")
            kept = context.get("dinner") and any(
                "저녁" in s["label"] for s in visits(view["course"]["days"][index-1]))
            result["message"] = (f"Changes saved for day {index}." + (" Dinner stays as planned." if kept else "")
                                 if req.lang == "en" else
                                 f"{index}일차 {label} 변경을 저장했어요." + (" 저녁 일정은 그대로예요." if kept else ""))
        return result
    # 만료를 늘리지 않고 임시 ID만 교체한다. 이전 탭이 지난 후보를 선택하는 것도 막는다.
    updated=db.execute("UPDATE travel_options SET id=?,course_json=? WHERE owner_id=? AND id=?",
               (ident,json.dumps(candidate,ensure_ascii=False),owner,req.id))
    if updated.rowcount!=1:
        raise HTTPException(409,"추천안이 바뀌었어요. 다시 확인해 주세요.")
    return {"option":{**view["course"],"option_id":ident}}
