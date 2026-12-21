"""추가안 검증과 저장 경계. [수업 기반] 01_Python/01_basic.py 69~83행. 메모리 DB와 통제 시간표 전용."""
from copy import deepcopy
import pytest
from fastapi import HTTPException

from backend import _069_travel_plans as plans, _260_trip_edit as edit, _264_edit_dialog as dialog
from tests._262_test_trip_edit import case, night, request, place
from tests._265_test_edit_dialog import db, saved, turn
from tests._270_test_add_visit import fixed_clock, setup

ORIGINAL = "제외하는 장소 없이 고깃집 추가는 불가능한가?"


@pytest.mark.parametrize("style",["P","P&J","J"])
def test_options_then_choose(db,monkeypatch,style):
    _,source,_,_=setup(monkeypatch)
    first,second=plans.offer(db,1,[source,source])
    sql="SELECT course_json FROM travel_options WHERE id=?"
    a=db.execute(sql,(first["option_id"],)).fetchone()[0]
    ask=request("추천 2에서만 고깃집 하나를 더 갈 수 있을까?",chat=True,day=1,
                kind="option",id=second["option_id"])
    original=db.total_changes
    preview=edit.handle(db,1,ask)
    assert preview["action"]=="add" and db.total_changes==original
    result=edit.handle(db,1,ask.model_copy(update={"confirm":preview["token"]}))["option"]
    assert db.execute(sql,(first["option_id"],)).fetchone()[0]==a
    assert db.execute("select count(*) from travel_plans").fetchone()[0]==0
    assert result["stop_ids"]==["a","m","b"]
    plan=plans.select(db,1,plans.Selection(option_id=result["option_id"],style=style))
    assert plan["course"]["stop_ids"]==result["stop_ids"]


def test_preview_revoked_by_later_turn_and_tampering(db,monkeypatch):
    _,source,_,_=setup(monkeypatch)
    plan=saved(db,source)
    a,view=turn(db,plan,ORIGINAL,dialog="one",turn=1)
    confirm=a.model_copy(update={"confirm":view["token"]})
    turn(db,plan,"아냐 원래대로 하자",view,dialog="one",turn=2)
    with pytest.raises(HTTPException):
        edit.handle(db,1,confirm)
    b,view=turn(db,plan,ORIGINAL,dialog="two",turn=1)
    forged=deepcopy(view)
    forged["course"]["days"][0]["stops"].pop()
    monkeypatch.setattr(dialog,"route",lambda *args:(source,forged))
    for token in ("",view["token"]):
        with pytest.raises(HTTPException):
            edit.handle(db,1,b.model_copy(update={"confirm":token}))
    assert plans.owned(db,1,plan["id"])==plan


@pytest.mark.parametrize("repeat",[True,False])
def test_lost_reply_or_second_window_does_not_duplicate(db,monkeypatch,repeat):
    def change(s,f,ps):
        if repeat:
            d=s["days"][0]
            first=deepcopy(d["stops"][0])
            first.update(visit_id="morning",fixed_time="12:00")
            d["stops"][0]["visit_id"]="afternoon"
            d["stops"].insert(0,first)
            d["slots"][0].update(fixed=True,visit_id="afternoon")
            d["slots"].insert(0,dict(d["slots"][0],visit_id="morning",**{"from":"12:00","to":"13:00"}))
            s["stop_ids"].insert(0,"a")
    _,source,_,_=setup(monkeypatch,change=change)
    plan=saved(db,source)
    a,v=turn(db,plan,ORIGINAL,dialog="other",turn=1)
    b,w=turn(db,plan,"고기집 하나 추가해 줘",dialog="active",turn=1)
    changes=db.total_changes
    with pytest.raises(HTTPException):
        edit.handle(db,2,a.model_copy(update={"confirm":v["token"]}))
    edit.handle(db,1,b.model_copy(update={"confirm":w["token"]}))
    for req,view in ((a,v),(b,w)):
        with pytest.raises(HTTPException):
            edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))
    assert db.total_changes==changes+1
    result=plans.owned(db,1,plan["id"])
    assert result["version"]==plan["version"]+1
    assert [k for k in result["course"]["stop_ids"] if k!="m"]==plan["course"]["stop_ids"]
    assert result["course"]==w["course"]


@pytest.mark.parametrize("known",[True,False])
def test_store_with_return_in_chat(db,case,monkeypatch,known):
    if not known:
        monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[place("store",3,"편의점").model_copy(update={"hours":None})])
    plan=saved(db,night(False))
    _,view=turn(db,plan,"클럽 갔다가 숙소 가기 전에 편의점만 더 들를래.")
    if known:
        assert view["action"]=="store"
        d,n=view["course"]["days"]
        assert n==plan["course"]["days"][1]
        assert edit.visits(d)[-1]["start_date"]==n["date"]
        assert d["legs"][-1]["return"] and d["legs"][-1]["to_id"]=="hotel"
        assert "재입실" in view["message"]
    else:
        assert "token" not in view

def test_choice_then_recheck_and_source_corruption(db,monkeypatch):
    _,source,_,_=setup(monkeypatch)
    plan=saved(db,source)
    _,initial=turn(db,plan,"하나도 빼지 말고 더 갈 수 있어?")
    assert initial["ask"]=="kind"
    _,a=turn(db,plan,"고깃집이면 좋겠어.",initial)
    _,b=turn(db,plan,"다른 제안",a)
    assert a["when"]!=b["when"]
    req,first=turn(db,plan,"아까 첫 번째 제안으로",b)
    assert first["course"]==a["course"]
    _,closer=turn(db,plan,"좀 더 가까운 데는?",first)
    assert closer["ask"]=="distance" and "token" not in closer
    _,info=turn(db,plan,"아니 그냥 가능하냐고 물어본 거야",first)
    assert info["ask"]=="info" and "token" not in info
    # 화면은 정상이라도, 다른 모드에 쓰는 원본의 이전 방문을 잃으면 저장 불가.
    original=dialog.route
    def broken(*args):
        source,view=original(*args)
        source["days"][0]["stops"].pop()
        return source,view
    monkeypatch.setattr(dialog,"route",broken)
    with pytest.raises(HTTPException):
        edit.handle(db,1,req.model_copy(update={"confirm":first["token"]}))
    assert plans.owned(db,1,plan["id"])==plan


@pytest.mark.parametrize("text",["제외하는 장소 없이 고깃집 추가는 불가능한가?",
    "전시를 제외하는 일 없이 카페를 추가할까?", "아무것도 빼지 말고 식당도 넣어줘"])
def test_legacy_focus_never_removes_on_an_add(case,text):
    course=edit.modes.build(case,"J")
    result=edit.focus(request(text,day=2,target="c"),course,
                      {"visits":dict.fromkeys(course["stop_ids"],"pending")})
    assert isinstance(result,dict) and "token" not in result

def varied_density(source, facts, pool):
    """같은 원안에 이른 선택 방문 두 곳과 고정된 저녁 약속을 다르게 배치한다."""
    from tests._262_test_trip_edit import day
    d = source["days"][0]
    early = day(1,[(place("x",3,"산책"),"10:00","10:40","산책"),
                   (place("y",4,"카페"),"11:00","11:40","카페")])
    for stop in early["stops"]:
        stop["required"] = False
    d["stops"][:0] = early["stops"]
    d["slots"][:0] = early["slots"]
    d["window_start"] = "09:00"
    source["stop_ids"][:0] = ["x","y"]


@pytest.mark.parametrize("saved_first", [True,False])
def test_shared_density_rank_and_edit(db,monkeypatch,saved_first):
    """T01·04·05. 임시 변경과 실제 저장, 서로 다른 세 순위와 밀도 여섯 방향을 분리한다."""
    from itertools import permutations
    _,source,_,_=setup(monkeypatch,change=varied_density)
    options=plans.offer(db,1,[dict(source,rank=i) for i in (1,2,3)])
    originals=[plans.select(db,1,plans.Selection(option_id=x["option_id"],style="J")) if saved_first
               else x for x in options]
    expected={"P":["a","b"],"P&J":["x","a","b"],"J":["x","y","a","b"]}
    def current(item,style):
        choice=plans.StyleChoice(style=style)
        if saved_first:
            snapshot=plans.preview(db,1,item["id"],choice)
            assert snapshot["id"]==item["id"] and snapshot["version"]==1
            return snapshot["course"]
        result=plans.option_density(db,1,item["option_id"],choice)
        assert result["option_id"]==item["option_id"]
        return result

    writes=db.total_changes
    for rank,item in enumerate(originals,1):
        for before,after in permutations(expected,2):
            current(item,before)
            course=current(item,after)
            assert course["rank"]==rank and course["style"]==after
            assert course["stop_ids"]==expected[after]
            assert [(leg["from_id"],leg["to_id"]) for leg in course["days"][0]["legs"]]==list(
                zip(expected[after],expected[after][1:]))
        assert db.total_changes==writes
    # 저장본 J의 요청에도 현재 보는 P·P&J에 있는 방문만 보존한다.
    item=originals[2]
    for style in ("J","P&J","P"):
        req=request(ORIGINAL,chat=True,day=1,style=style,kind="plan" if saved_first else "option",
                    version=1 if saved_first else 0,id=item.get("id") or item.get("option_id"))
        proposal=edit.handle(db,1,req)
        assert proposal["action"]=="add" and proposal["course"]["style"]==style
        assert [k for k in proposal["course"]["stop_ids"] if k!="m"]==expected[style]
        assert db.total_changes==writes
    commit=req.model_copy(update={"confirm":proposal["token"]})
    with pytest.raises(HTTPException) as mismatch:
        edit.handle(db,1,commit.model_copy(update={"style":"J"}))
    assert mismatch.value.status_code==409 and db.total_changes==writes
    active=edit.handle(db,1,commit)
    if saved_first:
        plan=active["plan"]
        assert plan["id"]==item["id"] and plan["version"]==2 and plan["style"]=="P"
    else:
        assert db.execute("SELECT count(*) FROM travel_plans").fetchone()[0]==0
        choice=plans.Selection(option_id=active["option"]["option_id"],style="P")
        plan=plans.select(db,1,choice)
        assert plans.select(db,1,choice)==plan
        assert db.execute("SELECT count(*) FROM travel_plans").fetchone()[0]==1
    for style in expected:
        viewed=plans.preview(db,1,plan["id"],plans.StyleChoice(style=style))
        course=viewed["course"]
        assert course["rank"]==3 and course["stop_ids"]==expected[style][:-1]+["m","b"]
        assert edit.visits(course["days"][0])[-1]["from"]=="18:00"
        assert course["mode_summary"]["status"]!="conflict"
        assert plans.owned(db,1,plan["id"])==plan
    for other in originals[:2]:
        if saved_first:
            assert plans.owned(db,1,other["id"])==other
        else:
            assert current(other,"J")==other


def test_nonresurrection_and_stale_request(db,monkeypatch):
    """T06·07·09. 제외한 곳과 현재 밀도에 잠시 보이지 않는 곳은 다르다."""
    _,source,_,_=setup(monkeypatch,change=varied_density)
    initial=saved(db,source)
    a,v=turn(db,initial,"카페는 빼 줘",style="J",dialog="same",turn=1)
    b,w=turn(db,initial,"카페는 빼 줘",style="P",dialog="same",turn=2)
    assert w["token"]!=v["token"] and w["course"]["stop_ids"]==["a","b"]
    for req in (a.model_copy(update={"confirm":v["token"]}),b.model_copy(update={"confirm":v["token"]})):
        with pytest.raises(HTTPException) as conflict:
            edit.handle(db,1,req)
        assert conflict.value.status_code==409
    assert plans.owned(db,1,initial["id"])==initial
    saved_once=edit.handle(db,1,b.model_copy(update={"confirm":w["token"]}))["plan"]
    assert saved_once["style"]=="P" and saved_once["id"]==initial["id"]
    for style in ("P","P&J","J"):
        view=plans.preview(db,1,initial["id"],plans.StyleChoice(style=style))
        ids=view["course"]["stop_ids"]
        assert "y" not in ids and ("x" in ids)==(style!="P")
        assert view["version"]==2 and view["progress"]["revision"]==1


def test_progress_and_locked_optional_visit_follow_view(db,monkeypatch):
    """T03. 현재 P에서 다녀온 방문보다 앞에 J의 숨은 방문을 끼우지 않는다."""
    _,source,_,_=setup(monkeypatch,change=varied_density)
    initial=saved(db,source)
    current=plans.advance(db,1,initial["id"],plans.ProgressChange(action="next",revision=0,style="P"))
    assert current["progress"]["visits"]==dict(a="visited",b="pending")
    for style in ("J","P","P&J"):
        view=plans.preview(db,1,current["id"],plans.StyleChoice(style=style))
        assert view["progress"]==current["progress"]
        assert view["course"]["stop_ids"]==["a","b"]
        assert plans.owned(db,1,current["id"])==current
    # J에서 방금 마친 선택 방문이 P에서도 같은 시각에 남는다.
    initial=saved(db,source)
    current=plans.advance(db,1,initial["id"],plans.ProgressChange(action="next",revision=0,style="J"))
    p=plans.preview(db,1,current["id"],plans.StyleChoice(style="P"))
    assert p["course"]["stop_ids"]==["x","a","b"] and p["progress"]["visits"]["x"]=="visited"
    assert edit.visits(current["course"]["days"][0])[0]["from"]==edit.visits(p["course"]["days"][0])[0]["from"]


def test_legacy_no_source_is_read_only_until_real_change(db,monkeypatch):
    """T10. 포장 전 여행도 권한·버전을 지키고, 조건 자료가 필요 없는 명시적 제외는 가능하다."""
    import json
    _,source,_,_=setup(monkeypatch,change=varied_density)
    del source["days"][0]["_edit_scope"]
    progress=dict(revision=0,status="planned",visits=dict.fromkeys(source["stop_ids"],"pending"))
    db.execute("INSERT INTO travel_plans VALUES ('legacy',1,'old',1,?,'J',?,0)",
               (json.dumps(source),json.dumps(progress)))
    old=plans.owned(db,1,"legacy")
    for style in ("P","P&J","J"):
        assert plans.preview(db,1,"legacy",plans.StyleChoice(style=style))["course"]["stop_ids"]==source["stop_ids"]
        assert plans.owned(db,1,"legacy")==old
    req,view=turn(db,old,"카페는 빼 줘",style="P")
    assert view["action"]=="remove"
    confirm=req.model_copy(update={"confirm":view["token"]})
    with pytest.raises(HTTPException) as error:
        edit.handle(db,2,confirm)
    assert error.value.status_code==404
    result=edit.handle(db,1,confirm)["plan"]
    assert result["version"]==2 and result["course"]["stop_ids"]==["x","a","b"]
    assert plans.owned(db,1,"legacy")==result


def test_after_first_uses_visible_order(db,monkeypatch):
    """T04. 저장한 J에 있는 첫 방문은 P에서 보이지 않는다. 제안만으로 저장하지 않는다."""
    def short_meal(source,facts,pool):
        varied_density(source,facts,pool)
        pool[0]=pool[0].model_copy(update={"duration_minutes":45})
    _,source,_,_=setup(monkeypatch,change=short_meal)
    initial=saved(db,source)
    writes=db.total_changes
    for style,first,following in (("P","a","b"),("P&J","x","a"),("J","x","y")):
        _,proposal=turn(db,initial,"첫 방문 뒤에 고깃집 하나 더 들르고 싶어",style=style)
        assert proposal["course"]["stop_ids"][:3]==[first,"m",following]
        assert proposal["course"]["style"]==style and db.total_changes==writes
        assert plans.owned(db,1,initial["id"])==initial


def test_pinned_time_survives_new_dialog(db,monkeypatch):
    """T03·06. 이전 대화에 지킨 선택 방문은 새 창에서도 같은 날짜와 시각을 보장한다."""
    _,source,_,_=setup(monkeypatch,change=varied_density)
    initial=saved(db,source)
    req,proposal=turn(db,initial,ORIGINAL,{"context":{"protected":["y"]}})
    active=edit.handle(db,1,req.model_copy(update={"confirm":proposal["token"]}))["plan"]
    for style in ("P","P&J","J"):
        plan=plans.preview(db,1,initial["id"],plans.StyleChoice(style=style))
        assert [(r["from"],r["to"]) for r in edit.visits(plan["course"]["days"][0])
                if r["id"]=="y"]==[("11:52","12:32")]
        _,blocked=turn(db,active,"카페는 빼 줘",style=style)
        assert "token" not in blocked
        assert plans.owned(db,1,initial["id"])==active


@pytest.mark.parametrize("style", ["P","P&J","J"])
def test_committed_removal_and_first_visit_survive_every_density(db,monkeypatch,style):
    """T06. 제외와 선두 삽입을 따로 확정한다. 다른 밀도에 보존된 선택 방문보다 앞서야 한다."""
    def short_meal(source,facts,pool):
        varied_density(source,facts,pool)
        source["rank"]=3
        pool[0]=pool[0].model_copy(update={"duration_minutes":30,"name_ko":"검증용 치킨집",
                                          "activity_basis":"메뉴 후라이드치킨","activities":["식사"]})
    _,source,_,_=setup(monkeypatch,change=short_meal)
    initial=saved(db,source)
    req,view=turn(db,initial,"카페는 빼 줘",style="J")
    second=edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))["plan"]
    req,view=turn(db,second,"제일 먼저 치킨집을 추가해줘",style=style)
    final=edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))["plan"]
    for density in ("P","P&J","J",style):
        restored=plans.preview(db,1,initial["id"],plans.StyleChoice(style=density))
        expected=["m","a","b"] if density=="P" else ["m","x","a","b"]
        assert restored["version"]==3 and restored["course"]["rank"]==3 and restored["course"]["stop_ids"]==expected
        assert edit.visits(restored["course"]["days"][0])[0]["from"]=="09:00"
    assert plans.owned(db,1,initial["id"])==final
