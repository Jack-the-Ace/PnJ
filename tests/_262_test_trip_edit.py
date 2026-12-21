"""공개 장소와 구분한 합성 입력으로 260의 부분 변경과 저장 경계를 확인한다.
[수업 기반] 01_Python/01_basic.py 69~83행 사전·집합. 외부 요청과 실사용 DB는 쓰지 않는다.
"""
import json
import sqlite3
from contextlib import closing

import pytest
from fastapi import HTTPException

from backend import _260_trip_edit as edit
from backend import _069_travel_plans as plans
from backend import _263_edit_hotels as hotels

EXAMPLE = "둘째 날 점심까지 다녀왔어. 비가 와서 오늘 오후 산책만 실내로 바꿔 줘. 저녁 예약은 그대로야."


def place(key, offset, tag, indoor=False):
    return edit.catalog.Place(id=key, name_ko="시험 "+key, kind="place", category=tag, activities=[tag],
                              indoor=indoor, lat=37.55, lon=126.92+offset*.001, hours="상시 개방",
                              closed="연중무휴", source="합성 검증", source_url="https://example.invalid/",
                              retrieved_at="2026-01-01T00:00:00+09:00")


def day(index, rows):
    stops,slots=[],[]
    for p,start,end,label in rows:
        stops.append(dict(place=p.model_dump(),required=True,role="activity",fixed_time=start if label=="저녁" else None))
        slots.append(dict(status="visit",id=p.id,label=label,**{"from":start,"to":end},next_day=end<start))
    return dict(stops=stops,slots=slots,day_index=index,mode="walk",date=f"2030-05-{index+10}",
                _edit_scope={"ids":["inside","store"],"required":[],"avoided":[]})


def itinerary(days):
    return dict(days=days,stop_ids=[s["place"]["id"] for d in days for s in d["stops"]],fixed=[])


@pytest.fixture
def case(monkeypatch):
    monkeypatch.setattr(edit.catalog,"course_facts",lambda:{"places":{},"legs":[]})
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[place("inside",5,"카페",True),place("store",3,"편의점",True)])
    return itinerary([day(1,[(place("a",1,"전시"),"10:00","11:00","오전")]),
                      day(2,[(place("b",1,"식사"),"12:00","13:00","점심"),
                             (place("c",2,"산책"),"14:00","15:00","산책"),
                             (place("d",3,"식사"),"18:00","19:00","저녁")]),
                      day(3,[(place("e",1,"전시"),"10:00","11:00","오전")])])


def request(text=EXAMPLE,**kw):
    return edit.Edit(**{"kind":"plan","id":"trip","day":3,"text":text,**kw})


def proposal(case, req, style="J", visited=()):
    course=edit.modes.build(case,style)
    return edit.propose(req,case,course,{"revision":2,"visits":{
        k:"visited" if k in visited else "pending" for k in course["stop_ids"]}})


@pytest.mark.parametrize("style",["P","P&J","J"])
def test_edit_time_and_protection(case,style):
    before=edit.modes.build(case,style)
    raw,view=proposal(case,request(),style)
    after=view["course"]
    assert after==edit.modes.build(raw,style)
    assert after["stop_ids"]==["a","b","inside","d","e"]
    assert list(view["progress"]["visits"].values())==["visited"]*2+["pending"]*3
    assert all(after["days"][i]==before["days"][i] for i in [0,2])
    old,new=before["days"][1],after["days"][1]
    assert [(s["from"],s["to"]) for s in edit.visits(new)[::2]]==[("12:00","13:00"),("18:00","19:00")]
    assert [(s["from_id"],s["to_id"]) for s in new["legs"]]==[("b","inside"),("inside","d")]
    assert all(new["mode_summary"][k]!=old["mode_summary"][k] for k in ("travel_min","free_min","visit_min","straight_m"))
    assert "_edit_scope" not in str(after) and "_edited" not in str(after)
    assert after["mode_summary"]["window_min"]==sum(after["mode_summary"][k] for k in
        ("travel_min","visit_min","buffer_min","wait_min","free_min","rest_min"))


@pytest.mark.parametrize("text,expected",[
    ("지금부터는 걷기 싫어. 가까운 데서 쉴래.","through"),
    ("다음은 실내만 가고 싶어.","through"),
    ("예약은 그대로 두고 그 시간에 멀리 있는 전시도 넣어 줘.","conflict"),
    ("둘째 날 저녁은 제외해 줘.","target"),
    ("둘째 날 산책만 빼지마","scope"),
    ("8일차 산책을 카페로 바꿔줘","scope"),
    ("둘째 날 산책만 빼지 말아 줘","scope"),
    ("둘째 날 오전 산책만 카페로","target"),
    ("1일차와 2일차의 산책은 빼줘","scope"),
    ("다시 짜 줘","target")])
def test_ask_before_writing(case,text,expected):
    assert proposal(case,request(text))["ask"]==expected


def test_english_edit_prompt(case):
    _, result = proposal(case, request("Replace the afternoon walk with a café", lang="en", day=2))
    assert result["action"] == "cafe" and result["day"] == 2
    assert result["course"]["stop_ids"] == ["a", "b", "inside", "d", "e"]


def test_visited_protected(case):
    result=proposal(case,request("2일차 산책만 카페로"),visited=["a","b","c"])
    assert result["ask"]=="target"


@pytest.mark.parametrize("limit",[{"ids":[]},{"budget":0},{"avoided":["카페"]},{"food_check":True}])
def test_real_constraints(case,limit):
    case["days"][1]["_edit_scope"].update(limit)
    assert proposal(case,request())["ask"]=="shortage"


def night(cafe):
    d=day(1,[(place("hotel",0,"호텔"),"16:00","16:30","호텔 체크인"),
             (place("dinner",1,"식사"),"18:00","19:00","식사"),
             (place("last",2,"카페" if cafe else "클럽"),"22:00","00:20","야간 방문")])
    d["lodging_request"]={"place_id":"hotel"}
    return itinerary([d,day(2,[(place("rest",2,"휴식"),"11:00","12:00","늦은 시작")])])


def test_return_and_midnight(case):
    source=night(False)
    old=edit.modes.build(source,"J")
    _,result=proposal(source,request("첫날 클럽 다음에 편의점만 들렀다가 숙소 갈래."))
    d=result["course"]["days"][0]
    assert d["legs"][-1]["return"] and d["legs"][-1]["to_id"]=="hotel"
    assert edit.visits(d)[-1]["start_date"]=="2030-05-12"
    assert result["course"]["days"][1]==old["days"][1]


def test_remove_cafe(case):
    source=night(True)
    _,result=proposal(source,request("너무 피곤해. 다음 카페는 빼고 바로 숙소로 갈래.",day=1),visited=["hotel","dinner"])
    d=result["course"]["days"][0]
    assert d["legs"][-1]["return"] and d["legs"][-1]["from_id"]=="dinner"
    assert result["course"]["stop_ids"]==["hotel","dinner","rest"]
    assert d["mode_summary"]["end"]<"20:00"


def test_owner_draft_revision_and_commit(case):
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory=sqlite3.Row
        plans.create_tables(db)
        opt=plans.offer(db,1,[case])[0]
        req=request("둘째 날 산책만 실내로",kind="option",id=opt["option_id"])
        with pytest.raises(HTTPException):
            edit.handle(db,2,req)
        total=db.total_changes
        preview=edit.handle(db,1,req)
        assert db.total_changes==total
        temp=edit.handle(db,1,req.model_copy(update={"confirm":preview["token"]}))["option"]
        assert db.execute("SELECT count(*) FROM travel_plans").fetchone()[0]==0
        assert temp["stop_ids"]==["a","b","inside","d","e"]
        saved=plans.select(db,1,plans.Selection(option_id=temp["option_id"],style="J"))
        req=request("2일차 카페만 빼줘",id=saved["id"],version=1)
        total=db.total_changes
        with pytest.raises(HTTPException):
            edit.handle(db,2,req)
        draft=edit.handle(db,1,req)
        assert db.total_changes==total
        with pytest.raises(HTTPException):
            edit.handle(db,1,req.model_copy(update={"confirm":"stale"}))
        assert plans.owned(db,1,saved["id"])==saved
        apply=req.model_copy(update={"confirm":draft["token"]})
        final=edit.handle(db,1,apply)["plan"]
        assert final["version"]==2 and final["course"]["stop_ids"]==["a","b","d","e"]
        assert plans.owned(db,1,final["id"])==final
        assert req.text not in json.dumps(final,ensure_ascii=False)
        with pytest.raises(HTTPException):
            edit.handle(db,1,apply)


def test_read_revised_option_after_lost_reply(case):
    """서버 확정 후 응답만 잃은 상황. 소유자만 새 임시안을 조회하고 선택 전에는 수첩이 비어 있다."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        plans.create_tables(db)
        option = plans.offer(db, 1, [case])[0]
        req = request("둘째 날 산책만 실내로", kind="option", id=option["option_id"])
        preview = edit.handle(db, 1, req)
        next_id = preview["next_option_id"]
        assert len(next_id) == 32 and next_id != req.id
        choice = plans.StyleChoice(style="P&J")
        with pytest.raises(HTTPException):
            plans.option_density(db, 1, next_id, choice)
        submit = req.model_copy(update={"confirm":preview["token"]})
        edit.handle(db, 1, submit)
        writes = db.total_changes
        with pytest.raises(HTTPException):
            edit.handle(db, 1, submit)
        with pytest.raises(HTTPException):
            plans.option_density(db, 2, next_id, choice)
        restored = plans.option_density(db, 1, next_id, choice)
        assert restored["days"] == preview["course"]["days"]
        assert db.total_changes == writes and not db.execute("SELECT 1 FROM travel_plans").fetchone()
        selected = plans.select(db, 1, plans.Selection(option_id=next_id))
        assert selected["course"] == preview["course"]


@pytest.fixture
def checkin(case):
    # 241은 자동 입실 시각도 고정한다. 예약·고객의 보호와 구분하고 다음날 지정 출발 이후만 다시 맞춘다.
    first = night(False)["days"][0]
    first["lodging_request"].update(status="candidate", night=first["date"], checkout="2030-05-12",
                                    near_place_id="last", km=0.2)
    first["slots"][0].update(fixed=True)
    first["stops"][0].update(role="rest")
    first["_edit_scope"]["ids"] = ["new"]
    second = day(2,[(place("food",1,"식사"),"15:00","16:00","식사"),
                    (place("pm",2,"휴식"),"17:30","18:00","산책")])
    second.update(start_after="15:00", sleep_until="13:00")
    second["slots"].append(dict(status="rest", label="늦잠"))
    third = day(3,[(place("third",1,"식사"),"12:00","13:00","점심")])
    third["slots"].insert(0, dict(status="check",label="호텔 체크아웃", fixed=True,
                                   **{"from":"11:00", "to":"11:30"}))
    return itinerary([first,second,third])


def switch_hotel(source, style="P&J", *, distance=6):
    current = edit.modes.build(source, style)
    progress = dict(revision=0, visits=dict.fromkeys(current["stop_ids"], "pending"))
    hotel = place("new", distance, "호텔").model_copy(update={"hours":"체크인 15:00 · 체크아웃 12:00",
                                                             "activities":["숙박"]})
    result = hotels.replace(request(day=1), source, current, progress, hotel.id, choices=[(0, hotel, {})])
    return current, result


@pytest.mark.parametrize("style", ["P","P&J","J"])
def test_generated_checkin_is_time_not_booking(checkin, style):
    current, (candidate, view) = switch_hotel(checkin, style)
    assert view["affected_days"] == [1, 2] and view["action"] == "hotel"
    first, second, third = view["course"]["days"]
    assert first["lodging_request"]["place_id"] == "new" and first["lodging_request"]["checkout"] == second["date"]
    assert edit.visits(first)[0]["from"] == "16:00"
    assert first["legs"][-1]["return"] and first["legs"][-1]["to_id"] == "new"
    assert next(v for v in first["slots"] if v.get("leg",{}).get("return"))["start_date"] == second["date"]
    assert second["origin_id"] == "new" and second["legs"][0]["from_id"] == "new"
    assert "12:00" in next(v["reason"] for v in second["slots"] if v["label"] == "늦잠")
    assert edit.visits(second)[0]["from"] > edit.visits(current["days"][1])[0]["from"]
    assert third == current["days"][2] and third["mode_summary"]["travel_min"] is None
    assert checkin["days"][0]["lodging_request"]["place_id"] == "hotel"
    for mode in edit.modes.DENSITY:
        course = edit.modes.build(candidate, mode)
        assert course["stop_ids"][0] == "new" and course["days"][1]["origin_id"] == "new"
        assert course["mode_summary"]["status"] != "conflict"


@pytest.mark.parametrize("flag", ["reserved","booked","checked_in","locked","confirmed","fixed_time"])
def test_real_stay_lock_overrides_candidate(checkin, flag):
    checkin["days"][0]["slots"][0][flag] = True
    assert switch_hotel(checkin)[1]["ask"] == "protected"


def test_do_not_shift_next_morning_booking(checkin):
    checkin["days"][1]["stops"][0]["reserved"] = True
    _, answer = switch_hotel(checkin)
    assert "2일차" in answer["message"] and answer["ask"] == "scope"


def test_link_next_departure_even_without_checkout_slot(checkin):
    second = checkin["days"][1]
    second.pop("sleep_until")
    second["slots"].pop()
    before, (_, view) = switch_hotel(checkin)
    assert not before["days"][1].get("origin_id")
    updated = view["course"]["days"]
    assert updated[1]["origin_id"] == updated[1]["legs"][0]["from_id"] == "new"
    assert updated[2] == before["days"][2]


def test_arrival_conflict_reports_real_segment(checkin):
    _, answer = switch_hotel(checkin, distance=95)
    assert "1일차" in answer["message"] and "dinner" in answer["message"] and "90분" in answer["message"]


@pytest.mark.parametrize("style",["P","P&J","J"])
def test_cancel_then_commit_and_read(case,style):
    # 스타일별로 미리보기 취소 → 진행 후 부분 저장 → 영구본과 변경 범위 밖 날짜 대조
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory=sqlite3.Row
        plans.create_tables(db)
        opt=plans.offer(db,1,[case])[0]
        initial=plans.select(db,1,plans.Selection(option_id=opt["option_id"],style=style))
        req=request(id=initial["id"],version=1)
        view=edit.handle(db,1,req)
        assert plans.owned(db,1,initial["id"])==initial
        plans.advance(db,1,initial["id"],plans.ProgressChange(action="next",revision=0))
        with pytest.raises(HTTPException) as stale:
            edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))
        assert stale.value.status_code==409
        req=req.model_copy(update={"revision":1})
        view=edit.handle(db,1,req)
        data=edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))
        stored=plans.owned(db,1,initial["id"])
        assert stored==data["plan"] and stored["course"]==view["course"]
        assert stored["progress"]["visits"]==dict(a="visited",b="visited",inside="pending",d="pending",e="pending")
        assert stored["style"]==style and stored["version"]==2
        assert initial["course"]["days"][2]==stored["course"]["days"][2]
        for density in ("P","P&J","J"):
            viewed = plans.preview(db,1,stored["id"],plans.StyleChoice(style=density))
            assert viewed["progress"] == stored["progress"]
            assert viewed["course"]["stop_ids"] == stored["course"]["stop_ids"]
            assert plans.owned(db,1,stored["id"]) == stored


def test_next_without_location_needs_answer(case):
    req=request("다음 방문만 실내로 바꿔줘",day=2)
    assert proposal(case,req)["ask"]=="through"
    req=req.model_copy(update={"through":"b"})
    assert proposal(case,req)["ask"]=="target"
    _,out=proposal(case,req.model_copy(update={"target":"c"}))
    assert out["course"]["stop_ids"]==["a","b","inside","d","e"]


def test_old_version_rejects_unverified_change(case):
    del case["days"][1]["_edit_scope"]
    assert proposal(case,request())["ask"]=="scope"
    # 예전 데이터에 동의 없이 새 후보를 넣거나 일차 전체를 지우지 않는다.
    _,out=proposal(case,request("둘째 날 산책은 빼 주세요."))
    assert out["course"]["stop_ids"]==["a","b","d","e"]


def test_unknown_hours_and_absent_store(case,monkeypatch):
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[])
    assert proposal(night(False),request("첫날 클럽 다음에 편의점만 들렀다가 숙소 갈래."))["ask"]=="scope"
    store=place("store",3,"편의점").model_copy(update={"hours":None})
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[store])
    assert proposal(night(False),request("첫날 클럽 다음에 편의점만 들렀다가 숙소 갈래."))["ask"]=="scope"


@pytest.mark.parametrize("field,limit,possible", [
    ("total_budget", 14999, False), ("total_budget", 15000, True),
    ("budget", 9999, False), ("budget", 10000, True),
])
def test_change_respects_remaining_fees(case, monkeypatch, field, limit, possible):
    # 첫날 5천원, 둘째 날 고정 방문 4천원. 교체되는 산책 2천원은 중복 합산하지 않는다.
    case["days"][0]["stops"][0]["fee_won"] = 5000
    second = case["days"][1]
    second["stops"][0]["fee_won"] = 4000
    second["stops"][1]["fee_won"] = 2000
    second["_edit_scope"][field] = limit
    monkeypatch.setattr(edit.catalog, "course_facts", lambda: {"places":{"inside":{"fee_won":6000}}, "legs":[]})
    monkeypatch.setattr(edit.catalog, "route_places", lambda **kw:[place("inside",5,"박물관",True)])
    result = proposal(case, request())
    if possible:
        assert result[1]["course"]["cost"]["known_won"] == 15000
    else:
        assert result["ask"] == "shortage"


def test_option_with_last_pending_visit_removed(case):
    # 이미 다녀온 두 곳만 남은 후보를 선택해도 진행 버튼으로 빈 목록을 읽지 않아야 한다.
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        plans.create_tables(db)
        draft = plans.offer(db, 1, [itinerary(night(True)["days"][:1])])[0]
        req = request("다음 카페는 빼고 바로 숙소로 갈래.", kind="option",
                      day=1, through="dinner", id=draft["option_id"])
        token = edit.handle(db, 1, req)["token"]
        option = edit.handle(db, 1, req.model_copy(update={"confirm":token}))["option"]
        plan = plans.select(db, 1, plans.Selection(option_id=option["option_id"], style="J"))
        assert plan["progress"]["visits"] == {"hotel":"visited", "dinner":"visited"}
        assert plan["progress"]["status"] == "finished"
        with pytest.raises(HTTPException) as conflict:
            plans.advance(db, 1, plan["id"], plans.ProgressChange(action="next", revision=0))
        assert conflict.value.status_code == 409
