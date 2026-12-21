"""NEXT-01~19의 대화 의도 → 264의 연속 턴 → 266의 합성 삽입 검증.
[수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행 분기.
[PnJ 적용] 각 메시지는 직전 턴의 단서만 돌려준다. 검증 문장은 제품의 응답 분기에 전달하지 않는다.
"""
from copy import deepcopy

import pytest

from backend import _260_trip_edit as edit, _264_edit_dialog as chat
from tests._262_test_trip_edit import day, place
from tests._270_test_add_visit import fixed_clock, setup


def dialogue(monkeypatch,*messages,variant="F_OK",change=None):
    """서로 다른 회차 사이에 선택·의도·진행 기록을 공유하지 않는다."""
    req,source,course,progress = setup(monkeypatch,variant,change=change)
    before = deepcopy((source,course,progress))
    results = []
    for text in messages:
        turn = chat.route(req.model_copy(update={"text":text,"chat":True}),source,course,progress)
        view = turn if isinstance(turn,dict) else turn[1]
        results.append(view)
        req = req.model_copy(update={"context":edit.Conversation.model_validate(view["context"])})
    assert (source,course,progress)==before
    return results


def can_change_wall(source,facts,pool):
    source["days"][0]["stops"][0]["fixed_time"]=None


def added(view):
    assert view.get("action")=="add",view.get("message")
    assert view["course"]["stop_ids"]==["a","m","b"]
    assert view["after"]=="합성 고깃집 M" and not view.get("before")


ORIGINAL="제외하는 장소 없이 고깃집 추가는 불가능한가?"


def test_next01_after_omit(monkeypatch):
    previous,current=dialogue(monkeypatch,"홍대 벽화거리만 빼 줘.",ORIGINAL,change=can_change_wall)
    assert previous["action"]=="remove"
    added(current)


def test_next02_first(monkeypatch):
    added(dialogue(monkeypatch,ORIGINAL)[0])


def test_next03_missing_kind(monkeypatch):
    first,last=dialogue(monkeypatch,"제외하는 곳 없이 장소 추가 가능할까?","고깃집이면 좋겠어.")
    assert first["ask"]=="kind" and "action" not in first
    added(last)


@pytest.mark.parametrize("text",["한군데도안빼고고기집하나더갈수없어?","원래 코스 그대로 고깃집도 껴 줘 ㅎㅎ"])
def test_next04_spacing(monkeypatch,text):
    added(dialogue(monkeypatch,text)[0])


def test_next05_authorized_remove(monkeypatch):
    view,=dialogue(monkeypatch,"첫날 홍대 벽화거리만 빼 줘. 다른 데는 안 넣어도 돼.",change=can_change_wall)
    assert view["action"]=="remove" and view["course"]["stop_ids"]==["b"]


def test_next06_authorized_replace(monkeypatch):
    view,=dialogue(monkeypatch,"벽화거리 대신 근처 고깃집으로 바꿔 줘.",change=can_change_wall)
    assert view["action"]=="replace" and view["course"]["stop_ids"]==["m","b"]


def test_next07_hypothetical(monkeypatch):
    added(dialogue(monkeypatch,"벽화거리를 빼야만 고깃집에 갈 수 있는 거야?")[0])


def meal_first(source,facts,pool):
    source["days"][0]["stops"][0]["place"].update(
        name_ko="기존 식당",category="음식점",activities=["식사","고기 식사"],activity_basis="메뉴 삼겹살")


def test_next08_exclude_new_kind_only(monkeypatch):
    def soup(source,facts,pool):
        meal_first(source,facts,pool)
        source["days"][0]["_edit_scope"]["ids"].append("soup")
        pool.append(pool[0].model_copy(update={"id":"soup","name_ko":"합성 국밥집","activity_basis":"메뉴 순대국밥"}))
    view,=dialogue(monkeypatch,"다른 덴 그대로 두고 고깃집 말고 국밥집 하나 더 넣어 줘.",change=soup)
    assert view["action"]=="add" and view["course"]["stop_ids"]==["a","soup","b"]


def test_next09_meal_info(monkeypatch):
    view,=dialogue(monkeypatch,"고깃집은 더 넣지 마. 지금 일정에서 밥 먹는 데가 어디야?",change=meal_first)
    assert view["ask"]=="info" and "기존 식당" in view["message"] and "action" not in view


def test_next10_corrected_replace(monkeypatch):
    def dinner(source,facts,pool):
        source["days"][0]["stops"][1].update(reserved=False,fixed_time=None)
    view,=dialogue(monkeypatch,"고깃집 하나 더 넣어 줘. 아 아니, 추가 말고 저녁 식당만 고깃집으로 바꿔 줘.",change=dinner)
    assert view["action"]=="replace" and view["course"]["stop_ids"]==["a","m"]


def test_next11_retract(monkeypatch):
    before,second,third=dialogue(monkeypatch,"홍대 벽화거리만 빼 줘.","아니, 거긴 꼭 가야 돼. 밥은 그다음에 먹으면 안 돼?",
                               "고기 먹자.",change=can_change_wall)
    assert before["action"]=="remove" and second["action"]=="add"
    assert second["insert_after"]=="홍대 벽화거리"
    added(third)


def test_next12_protect_lunch_and_dinner(monkeypatch):
    def cafe(source,facts,pool):
        d = source["days"][0]
        d.update(day_index=2,date="2026-12-22")
        d["slots"][0]["label"]="점심"
        d["stops"][0]["place"].update(name_ko="둘째 날 점심",category="음식점",activities=["식사"])
        morning=day(1,[(place("previous",5,"산책"),"10:00","11:00","산책")])
        morning.update(date="2026-12-21")
        source["days"].insert(0,morning)
        source["stop_ids"].insert(0,"previous")
        pool[0].activities=["카페"]
        pool[0].name_ko="합성 카페"
    first,last=dialogue(monkeypatch,"둘째 날 점심까지 다녀왔어. 그 뒤에 카페 더 들를 수 있어?","저녁 예약은 그대로야.",change=cafe)
    for view in (first,last):
        assert view.get("action")=="add",view["message"]
        assert view["day"]==2 and view["course"]["stop_ids"]==["previous","a","m","b"]
        assert view["progress"]["visits"]==dict(previous="visited",a="visited",m="pending",b="pending")
        assert edit.visits(view["course"]["days"][1])[-1]["from"]=="18:00"
    assert last["context"]["dinner"]


def test_next13_information_only(monkeypatch):
    view,=dialogue(monkeypatch,"고깃집 하나 더 들어갈 수 있는지만 알려 줘. 일정은 건드리지 마.")
    assert view["ask"]=="info" and "16:38" in view["message"] and "action" not in view


def test_next14_cancel_then_affirm(monkeypatch):
    first,second,third=dialogue(monkeypatch,"고깃집 추가해 줘.","아냐 그냥 원래대로 하자.","응")
    added(first)
    assert second["ask"]=="cancel" and all("action" not in view for view in (second,third))


def test_next15_booking_first(monkeypatch):
    view,=dialogue(monkeypatch,"저녁 약속 안 늦으면 고깃집도 들를까? 안 되면 그냥 놔둬.",variant="F_SHORT")
    assert "1분" in view["message"] and "action" not in view


def test_next16_ambiguous(monkeypatch):
    view,=dialogue(monkeypatch,"그거는 빼지 말고 다른 걸로 바꿀까?",change=meal_first)
    assert view["ask"]=="clarify" and "action" not in view


@pytest.mark.parametrize("variant,slack",[("F_OK",7),("F_EXACT",0),("F_SHORT",None)])
def test_next17_boundaries(monkeypatch,variant,slack):
    view,=dialogue(monkeypatch,"벽화거리 다음에 고깃집 한 곳만 추가해 줘. 다른 곳은 다 그대로.",variant=variant)
    if slack is None:
        assert view["ask"]=="time" and "1분" in view["message"] and "action" not in view
    else:
        added(view)
        assert view["course"]["mode_summary"]["free_min"]==slack
        assert view["course"]["mode_summary"]["travel_min"]==18


def test_next18_continuous_only(monkeypatch):
    def fragment(s,facts,pool):
        d=s["days"][0]
        d["slots"][1].update({"from":"17:42","to":"18:42"})
        d["stops"][1]["fixed_time"]="17:42"
        d["window_end"]="19:32"
    view,=dialogue(monkeypatch,"다른 데는 다 가고 고기 먹을 시간도 내 줘.",change=fragment)
    assert view.get("ask")=="time" and "연속" in view["message"] and "action" not in view


@pytest.mark.parametrize("variant,code",[("F_EMPTY","shortage"),("F_ERROR","unavailable")])
def test_next19_lookup_recovery(monkeypatch,variant,code):
    req,s,c,p=setup(monkeypatch,variant)
    failed=chat.route(req.model_copy(update={"text":ORIGINAL,"chat":True}),s,c,p)
    assert failed["ask"]==code and "action" not in failed
    assert bool(failed.get("retry"))==(code=="unavailable")
    setup(monkeypatch,"F_OK")
    follow=req.model_copy(update={"chat":True,"text":"첫 조건으로 다시 찾아줘.",
                                 "context":edit.Conversation.model_validate(failed["context"])})
    _,view=chat.route(follow,s,c,p)
    added(view)


def test_keep_specific_menu_over_follow_up(monkeypatch):
    first,second=dialogue(monkeypatch,"한우 고깃집을 추가해 줘.","첫 조건으로 다시 찾아줘.")
    for answer in (first,second):
        assert answer.get("ask")=="shortage" and "한우" in answer["message"]
    added(dialogue(monkeypatch,"삼겹살을 먹을 곳도 추가해 줘.")[0])



def test_approval_alone_never_commits_or_repeats_failure(monkeypatch):
    first,second,third=dialogue(monkeypatch,ORIGINAL,"응","카페",variant="F_SHORT")
    assert "1분 부족" in first["message"] and second["ask"]=="kind"
    assert "action" not in second and third["context"]["activity"]=="카페"
    first,second=dialogue(monkeypatch,ORIGINAL,"응")
    added(first)
    added(second)
    assert first["course"]==second["course"]


def test_complaint_keeps_previous_meal(monkeypatch):
    first,second=dialogue(monkeypatch,ORIGINAL,"뺀다는 말 안 했잖아.")
    added(first)
    added(second)
    assert "빼지 않고" in second["message"]


def test_pick_one_day_before_search(monkeypatch):
    def multi(source,facts,pool):
        previous=day(2,[(place("other",5,"산책"),"10:00","11:00","산책")])
        previous.update(date="2026-12-22")
        source["days"].append(previous)
        source["stop_ids"].append("other")
    first,second,last=dialogue(monkeypatch,"첫날이랑 둘째 날에 고깃집 추가해 줘.","응","첫날",change=multi)
    assert first["ask"]==second["ask"]=="day"
    assert last["action"]=="add" and last["course"]["stop_ids"]==["a","m","b","other"]


def evaluate_unseen(name):
    """독립 담당자가 먼저 고정한 합성 입력. 최초 판독 이후 재실행은 개발 회귀로만 센다.
    pytest에서는 수집하지 않고 명시적으로 실행해 기존 평가 결과를 덮어쓰지 않는다.
    """
    import sqlite3, json, hashlib
    import re
    from datetime import datetime
    from pathlib import Path
    from unittest.mock import patch
    from tests._270_test_add_visit import scenario,insert
    from tests._262_test_trip_edit import request
    from backend import _069_travel_plans as plans

    root=Path(__file__).resolve().parents[1]/".verification"/"cozy-companion"
    if not re.fullmatch(r"unseen-route[\w-]*\.json",name):
        raise ValueError("격리된 평가 JSON 이름만 사용할 수 있습니다.")
    f=root/"unseen.json"
    cases=json.loads(f.read_text(encoding="utf-8-sig"))["cases"]
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):
            return cls(2026,12,20,14,0,tzinfo=tz)
    s,c,facts,pool=scenario()
    can_change_wall(s,facts,pool)
    kinds={"m":"고깃집","c":"카페","s":"국밥집","f":"식사","p":"빵집"}
    for key,tags,dish in [("c",["카페"],"커피"),("s",["식사"],"순대국밥"),("f",["식사"],"된장찌개"),("p",["베이커리"],"소금빵")]:
        pool.append(pool[0].model_copy(update={"id":key,"name_ko":"합성 "+kinds[key],"activities":tags,"activity_basis":"합성 메뉴 "+dish}))
        s["days"][0]["_edit_scope"]["ids"].append(key)
        facts["legs"].extend([{**facts["legs"][1],"to_id":key},{**facts["legs"][2],"from_id":key}])
    report=[]
    with patch.object(insert,"datetime",Clock),patch.object(edit.catalog,"course_facts",lambda:facts),patch.object(edit.catalog,"route_places",lambda **kw:pool):
        for n,row in enumerate(cases):
            db=sqlite3.connect(":memory:")
            db.row_factory=sqlite3.Row
            plans.create_tables(db)
            option=plans.offer(db,1,[s])[0]
            plan=plans.select(db,1,plans.Selection(option_id=option["option_id"],style="J"))
            req=request(row["text"],chat=True,day=1,id=plan["id"],version=1)
            before=db.total_changes
            view=edit.handle(db,1,req)
            writes=db.total_changes-before
            assert plans.owned(db,1,plan["id"])==plan
            db.close()
            action=view.get("action")
            ask=view.get("ask")
            kind=view.get("context",{}).get("activity","")
            ids=view.get("course",plan["course"])["stop_ids"]
            outcome=action or {"kind":"clarify","target":"clarify","place":"clarify","cancel":"hold"}.get(ask,ask)
            if action in ("cafe","museum","indoor") and len(ids)==2 and ids[1]=="b" and ids[0]!="a":
                outcome="replace"
            target=""
            if outcome=="add":
                target=kinds.get(view.get("new_id"),"") if insert.preserves(plan["course"],view) else None
            elif outcome=="replace":
                target=kinds.get(ids[0],"") if len(ids)==2 and ids[1]=="b" and view.get("before")=="홍대 벽화거리" else None
            elif outcome=="remove":
                target=view.get("before") if ids==["b"] else None
            elif outcome=="info":
                target=kind if kind and re.search(r"\d{2}:\d{2}",view["message"]) else None
            kept=ids==["a","b"] or action=="add" and insert.preserves(plan["course"],view)
            ok=outcome==row["expected"] and target==(row.get("target") or "") and writes==row["writes"] and kept==row["preserve_all"]
            report.append(dict(id=row["id"],expected=row["expected"],expected_target=row.get("target"),outcome=outcome,action=action,ask=ask,target=target,ids=ids,kept=kept,writes=writes,ok=ok,reply=view["message"]))
    result=dict(scope="고정 합성 24문장 · 069 메모리 DB에 매회 자체 F_OK 벽화거리 비고정 후 새 대화 · 260.handle → 264.route → 266 또는 260.propose · UI·실자료 아님",sha256=hashlib.sha256(f.read_bytes()).hexdigest(),total=len(report),passed=sum(r["ok"] for r in report),cases=report)
    with (root/name).open("x",encoding="utf-8") as out:
        json.dump(result,out,ensure_ascii=False,indent=2)
    return result["total"],result["passed"],sum(r["writes"] for r in report)
