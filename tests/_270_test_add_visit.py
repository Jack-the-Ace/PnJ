"""합성 지점과 시계로 삽입 경계·방문 보존·저장 불변식을 검증한다.
[수업 기반] 01_Python/01_basic.py 69~83행 목록과 사전, 262의 격리 일정 도우미.
"""
from copy import deepcopy

import pytest

from backend import _260_trip_edit as edit
from backend import _264_edit_dialog as dialog
from backend import _266_add_visit as insert
from tests._262_test_trip_edit import day, itinerary, place, request


def scenario(variant="F_OK"):
    """02_New_QA의 통제 실험. 조회 자료와 합성 코스를 분리해서 반환한다."""
    start = {"F_EXACT":"17:53", "F_SHORT":"17:52"}.get(variant, "18:00")
    end = edit.modes.clock(edit.modes.minute(start) + 60)
    a = place("a", 1, "산책").model_copy(update={"name_ko":"홍대 벽화거리"})
    b = place("b", 2, "식사").model_copy(update={"name_ko":"고정된 저녁 약속"})
    meat = place("m", 1.5, "음식점").model_copy(update={
        "name_ko":"합성 고깃집 M", "activities":["식사","고기 식사"],
        "activity_basis":"합성 메뉴 삼겹살", "duration_minutes":55, "duration_basis":"합성 고정 체류"})
    test = day(1, [(a,"15:30","16:30","산책"),(b,start,end,"저녁")])
    test.update(date="2026-12-21",checks=[], _edit_scope={"ids":["m"],"required":[],"avoided":[]})
    test["stops"][0]["fixed_time"] = "15:30"
    test["stops"][1]["reserved"] = True
    source = itinerary([test])
    source.update(date=test["date"],concept="합성 검증 · 산책과 저녁 약속",mode="walk",kind="multi_stop",
                  reasons=[],checks=[],request_evidence=[],cost=edit.modes.price(test["stops"]))
    facts = {"places":{}, "legs":[
        dict(from_id=x,to_id=y,mode="walk",travel_min=t,distance_m=d)
        for x,y,t,d in [("a","b",12,600),("a","m",8,400),("m","b",10,500)]]}
    return source, edit.modes.build(source,"J",facts=facts), facts, ([] if variant=="F_EMPTY" else [meat])


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    """실험 기준일이 지나도 회귀 검증은 QA의 합성 시계로 진행한다."""
    from datetime import datetime

    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):
            return cls(2026,12,20,14,0,0,tzinfo=tz)
    monkeypatch.setattr(insert,"datetime",Clock)


def setup(monkeypatch, variant="F_OK", style="J", change=None):
    source,course,facts,pool = scenario(variant)
    if change:
        change(source,facts,pool)
    monkeypatch.setattr(edit.catalog,"course_facts",lambda:facts)

    def lookup(**_):
        if variant=="F_ERROR":
            raise TimeoutError
        return pool
    monkeypatch.setattr(edit.catalog,"route_places",lookup)
    current = edit.modes.build(source,style,facts=facts)
    progress = {"revision":0,"visits":dict.fromkeys(current["stop_ids"],"pending")}
    return request("고깃집 추가",day=1),source,current,progress


@pytest.mark.parametrize("style",["J","P","P&J"])
@pytest.mark.parametrize("variant,free",[("F_OK",7),("F_EXACT",0),("F_SHORT",None)])
def test_contiguous_meal(monkeypatch,style,variant,free):
    req,s,c,progress = setup(monkeypatch,variant,style)
    original = deepcopy((s,c,progress))
    answer = insert.add(req,s,c,progress,"고깃집")
    assert (s,c,progress)==original
    if free is None:
        assert answer["ask"]=="time" and "1분" in answer["message"]
        return
    new,view = answer
    before,after = c["mode_summary"],view["course"]["mode_summary"]
    assert insert.preserves(c,view)
    assert (before["travel_min"],after["travel_min"])==(12,18)
    assert (before["travel_m"],after["travel_m"])==(600,900)
    assert (before["free_min"],after["free_min"])==(free+61,free)
    assert (before["buffer_min"],after["buffer_min"])==(10,10)
    assert view["course"]==edit.modes.build(new,style)
    assert view["course"]["stop_ids"]==["a","m","b"]
    assert view["when"]=="16:38–17:33"
    assert view["has_next"]==bool(free)
    assert [(r["from_id"],r["to_id"]) for r in view["course"]["days"][0]["legs"]]==[("a","m"),("m","b")]


def test_priorities_and_times(monkeypatch):
    args = setup(monkeypatch)
    _,first = insert.add(*args,"고깃집",after="a",before="b",period="오후")
    _,second = insert.add(*args,"고깃집",choice=1)
    assert first["when"]!=second["when"] and not second["has_next"]
    for rejected in (dict(after="b"),dict(period="아침"),dict(exclude="m"),dict(choice=9)):
        assert "ask" in insert.add(*args,"고깃집",**rejected)


@pytest.mark.parametrize("connector", ["다녀오고", "다녀온 뒤에", "다녀와서"])
def test_add_after_visit_only(monkeypatch, connector):
    """앞에는 여유가 있어도 지목한 방문 뒤에 시간이 없으면 그 위치를 임의로 바꾸지 않는다."""
    req, source, course, progress = setup(monkeypatch)
    req.chat = True
    req.text = f"고정된 저녁 약속 {connector} 고깃집을 한 곳 추가해 줘"
    answer = dialog.route(req, source, course, progress)
    assert isinstance(answer, dict) and answer["context"]["after"] == "b"
    assert "course" not in answer and not answer["context"]["through"]
    req.text = f"홍대 벽화거리 {connector} 고깃집을 한 곳 추가해 줘"
    _, view = dialog.route(req, source, course, progress)
    assert view["course"]["stop_ids"] == ["a", "m", "b"]


@pytest.mark.parametrize("variant",["F_OK","F_EXACT"])
def test_style_round_trip_keeps_single_transfer_allowance(monkeypatch,variant):
    args = setup(monkeypatch,variant)
    new,_ = insert.add(*args,"고깃집")
    for mode in ("P","P&J","J"):
        after=edit.modes.build(new,mode)
        assert after["mode_summary"]["status"]=="estimated"
        assert after["mode_summary"]["buffer_min"]==10
        assert after["stop_ids"]==["a","m","b"]
        assert edit.visits(after["days"][0])[-1]["from"]==edit.visits(args[2]["days"][0])[-1]["from"]


def test_required_wait(monkeypatch):
    def change(source,facts,pool):
        facts["places"]["m"]={"wait_min":7}
    _,view=insert.add(*setup(monkeypatch,change=change),"고깃집")
    assert view["course"]["mode_summary"]["wait_min"]==7 and view["course"]["mode_summary"]["free_min"]==0
    result=insert.add(*setup(monkeypatch,"F_EXACT",change=change),"고깃집")
    assert "7분" in result["message"]


@pytest.mark.parametrize("basis",["메뉴 삼겹살 판매중단","메뉴 대체육 목살","메뉴 비건 갈비살","메뉴 돈가스"])
def test_no_unavailable_dish(monkeypatch,basis):
    def change(source,facts,pool):
        pool[0].activity_basis=basis
    assert insert.add(*setup(monkeypatch,change=change),"고깃집")["ask"]=="shortage"


def test_lookup_distinct_from_insufficient_time(monkeypatch):
    assert insert.add(*setup(monkeypatch,"F_EMPTY"),"고깃집")["ask"]=="shortage"
    error = insert.add(*setup(monkeypatch,"F_ERROR"),"고깃집")
    assert error["ask"]=="unavailable" and error["retry"]
    assert insert.add(*setup(monkeypatch),"고깃집")[1]["action"]=="add"


def test_do_not_sum_fragmented_time(monkeypatch):
    def build(source,facts,pool):
        test=source["days"][0]
        test["slots"][1].update({"from":"17:42","to":"18:42"})
        test["stops"][1]["fixed_time"]="17:42"
        test["window_end"]="19:32"
    args = setup(monkeypatch,change=build)
    assert args[2]["mode_summary"]["free_min"]==100
    result = insert.add(*args,"고깃집")
    assert result["ask"]=="time" and "연속" in result["message"]


@pytest.mark.parametrize("reason",["break","cutoff","closed","unknown","avoid","budget","food","range","route","clock"])
def test_no_unsupported_add(monkeypatch,reason):
    def change(s,f,ps):
        d=s["days"][0]
        scope=d["_edit_scope"]
        if reason=="break":
            ps[0].hours="10:00~21:00- 준비시간 15:30~17:30"
        if reason=="cutoff":
            ps[0].hours="11:30~22:00- 마지막 주문 16:37"
        if reason=="closed":
            f["places"]["m"]={"closed_dates":[d["date"]]}
        if reason=="unknown":
            ps[0].hours=None
        if reason=="avoid":
            scope["avoided"]=["식사"]
        if reason=="budget":
            scope["total_budget"]=1000
        if reason=="food":
            scope["food_check"]=True
        if reason=="range":
            d["fixed_free"]=[{"from":"16:35","to":"16:50"}]
        if reason=="route":
            f["legs"][1]["unavailable"]=True
        if reason=="clock":
            d["date"]="2026-12-19"
    answer = insert.add(*setup(monkeypatch,change=change),"고깃집")
    assert "ask" in answer and "course" not in answer


def test_never_infer_barbecue_from_restaurant_or_name(monkeypatch):
    def change(s,f,ps):
        ps[0].activity_basis="공개 메뉴 순댓국밥"
        ps[0].activities=["식사","고기 식사"]
    args = setup(monkeypatch,change=change)
    assert insert.add(*args,"고깃집")["ask"]=="shortage"
    assert insert.add(*args,"국밥집")[1]["new_id"]=="m"
    assert insert.add(*args,"식사")[1]["new_id"]=="m"


def test_replacement_changes_exactly_one_unprotected_visit(monkeypatch):
    def change(s,f,ps):
        s["days"][0]["stops"][0]["fixed_time"]=None
    args = setup(monkeypatch,change=change)
    _,view = insert.replace(*args,"고깃집","a")
    assert view["before"]=="홍대 벽화거리"
    assert view["action"]=="replace" and view["course"]["stop_ids"]==["m","b"]
    args[-1]["visits"]["a"]="visited"
    for key in ("a","b"):
        assert insert.replace(*args,"고깃집",key)["ask"]=="target"


def test_preserve_visit_occurrence_not_just_place(monkeypatch):
    def change(s,f,ps):
        # 같은 공개 장소를 두 번 방문해도 인스턴스의 순서를 확인한다.
        d=s["days"][0]
        first=deepcopy(d["stops"][0])
        first.update(visit_id="morning",fixed_time="12:00")
        d["stops"][0]["visit_id"]="afternoon"
        d["stops"].insert(0,first)
        d["slots"][0].update(fixed=True,visit_id="afternoon")
        d["slots"].insert(0,dict(d["slots"][0],visit_id="morning",**{"from":"12:00","to":"13:00"}))
        s["stop_ids"].insert(0,"a")
    args = setup(monkeypatch,change=change)
    course = args[2]
    _,view = insert.add(*args,"고깃집",before="b")
    assert view["course"]["stop_ids"]==["a","a","m","b"]
    assert insert.preserves(course,view)
    assert [s["visit_id"] for s in view["course"]["days"][0]["stops"][:2]]==["morning","afternoon"]
    rows = edit.visits(view["course"]["days"][0])
    rows[0]["visit_id"],rows[1]["visit_id"]=rows[1]["visit_id"],rows[0]["visit_id"]
    assert not insert.preserves(course,view)


@pytest.mark.parametrize("where",["before","after"])
def test_edge_of_day_and_cafe_time(monkeypatch,where):
    def change(s,f,ps):
        s["days"][0].update(window_start="14:00",window_end="21:00")
        ps[0].activities=["카페"]
        ps[0].duration_minutes=None
        ps[0].duration_basis=None
    args=setup(monkeypatch,change=change)
    _,view=insert.add(*args,"카페",**({"before":"a"} if where=="before" else {"after":"b"}))
    d=view["course"]["days"][0]
    expected=["m","a","b"] if where=="before" else ["a","b","m"]
    assert [s["id"] for s in edit.visits(d)]==expected
    assert [(s["from_id"],s["to_id"]) for s in d["legs"]]==list(zip(expected,expected[1:]))
    assert next(r for r in d["slots"] if r.get("id")=="m")["minutes"]==40
    assert d["mode_summary"]["buffer_min"]==20


def test_evening_cutoff_and_midnight(monkeypatch):
    def change(s,f,ps):
        d=s["days"][0]
        d["window_end"]="다음 날 02:30"
        ps[0].hours="23:00~02:00"
        ps[0].activities=["카페"]
    args=setup(monkeypatch,change=change)
    _,view=insert.add(*args,"카페",after="b",choice=1)
    added=edit.visits(view["course"]["days"][0])[-1]
    assert added["start_date"]=="2026-12-22" and added["to"]=="02:00"
    assert "2026-12-22" in view["when"]


def test_second_add_disallows_same_branch_and_keeps_previous_visit(monkeypatch):
    def change(s,f,ps):
        s["days"][0].update(window_end="21:00")
        s["days"][0]["_edit_scope"]["ids"]+=["c","m2"]
        ps[0].address="합성 도로 1"
        ps.append(ps[0].model_copy(update={"id":"m2"}))
        ps.append(place("c",4,"카페",True))
    req,s,c,pr=setup(monkeypatch,change=change)
    updated,v=insert.add(req,s,c,pr,"고깃집",after="a")
    newer=(req,updated,v["course"],v["progress"])
    assert insert.add(*newer,"고깃집")["ask"]=="shortage"
    _,next_view=insert.add(*newer,"카페",after="b")
    day2=next_view["course"]["days"][0]
    assert [s["id"] for s in edit.visits(day2)]==["a","m","b","c"]
    assert [(z["from_id"],z["to_id"]) for z in day2["legs"]]==[("a","m"),("m","b"),("b","c")]
    assert edit.visits(day2)[1]["from"]=="16:38"


def test_inbound_wait_before_appointment_preserved(monkeypatch):
    def change(s,f,ps):
        s["days"][0]["slots"][1]["wait_min"]=5
    args=setup(monkeypatch,change=change)
    _,view=insert.add(*args,"고깃집")
    day_after=view["course"]["days"][0]
    assert day_after["mode_summary"]["wait_min"]==5
    assert day_after["mode_summary"]["free_min"]==2
    for d in (args[2]["days"][0],day_after):
        assert [(r["from"],r["to"]) for r in d["slots"] if r["status"]=="wait"]==[("17:55","18:00")]


@pytest.mark.parametrize("mutation",["delete","replace","reverse","time","reorder","forged"])
def test_reject_modified_preview(monkeypatch,mutation):
    args = setup(monkeypatch)
    _,view = insert.add(*args,"고깃집")
    course = view["course"]
    day = course["days"][0]
    if mutation=="delete":
        day["stops"].pop()
    if mutation=="replace":
        day["stops"][0]["place"]["name_ko"]="잘못된 장소"
    if mutation=="reverse":
        day["stops"].reverse()
    if mutation=="time":
        edit.visits(day)[-1]["from"]="18:01"
    if mutation=="reorder":
        course["stop_ids"].reverse()
    if mutation=="forged":
        view["new_id"]="a"
    assert not insert.preserves(args[2],view)


def fixture_server():
    """014의 별도 F_OK 프로세스 전용. 기존 회원·검수·격리 DB에서의 호출도 거절한다."""
    from datetime import datetime
    import json
    import os
    from pathlib import Path
    from types import SimpleNamespace
    from backend import _001_database as database, _069_travel_plans as plans

    suite = os.getenv("PNJ_CHECK_APP", "")
    if suite not in {"cozy-companion", "cozy-companion-followup", "travel-chat-unified", "seoul-day"}:
        raise RuntimeError("014의 전용 검증 모드가 필요합니다.")
    root = (Path(__file__).resolve().parents[1]/".verification"/suite).resolve()
    path = database.database_path().resolve()
    if (path.parent.parent!=root or not path.parent.name.startswith("browser-") or
            path.name!="browser-test.sqlite3" or path.exists()):
        raise RuntimeError("014의 빈 Cozy Companion 검증 폴더에서만 F_OK를 켤 수 있습니다.")

    source,_,facts,pool = scenario()
    select = plans.select

    def controlled(db,owner,choice,headers=None):
        if Path(db.execute("PRAGMA database_list").fetchone()["file"]).resolve()!=path:
            raise RuntimeError("격리 DB 경로가 일치하지 않습니다.")
        prior = db.execute("SELECT id FROM travel_plans WHERE owner_id=? AND option_id=?",
                           (owner,choice.option_id)).fetchone()
        plan = select(db,owner,choice,headers)
        if prior:
            return plan
        course = edit.modes.build(source,choice.style,facts=facts)
        progress = {"revision":0,"status":"planned","visits":dict.fromkeys(course["stop_ids"],"pending")}
        db.execute("UPDATE travel_plans SET course_json=?,progress_json=? WHERE id=? AND owner_id=? AND version=1",
                   (plans.pack(course,source),json.dumps(progress),plan["id"],owner))
        return plans.owned(db,owner,plan["id"])

    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):
            return cls(2026,12,20,14,0,0,tzinfo=tz)

    # 266의 조회만 바꾼다. 053·073의 원본 추천 조회 경로를 가로채지 않는다.
    insert.catalog = SimpleNamespace(route_places=lambda **kw:pool,course_facts=lambda:facts,
                                     SearchFilter=edit.catalog.SearchFilter,separation_km=edit.catalog.separation_km)
    insert.datetime = Clock
    plans.select = controlled

