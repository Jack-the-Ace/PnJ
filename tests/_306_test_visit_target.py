"""합성 일정에서 방문 지칭·제외·선행 방문과 보호 조건을 확인한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합과 목록.
[PnJ 적용] 262의 합성 장소·일차 → 264 대화 응답과 후보 불변성 검사.
"""
from copy import deepcopy

import pytest

from backend import _069_travel_plans as plans, _260_trip_edit as edit, _266_add_visit as insert
from tests._262_test_trip_edit import day, itinerary, place
from tests._265_test_edit_dialog import db, saved, turn
from tests._270_test_add_visit import fixed_clock


EXAMPLES = ("그냥 클럽은 안갈래... 대신 치킨 맛집을 제일 먼저 가고, 나머지 일정들은 그 뒤로 해줘",
            "클럽을 삭제해달라고", "홍대 NB2를 안갈꺼라고!")


def sample(key, offset, name, tag, **fields):
    return place(key,offset,tag).model_copy(update=dict(name_ko=name,**fields))


def fried():
    return sample("c",4,"검증용 통닭집","식사",category="음식점",activity_basis="메뉴 후라이드치킨",
                  duration_minutes=55,duration_basis="합성 고정 체류")


@pytest.fixture
def course(monkeypatch):
    monkeypatch.setattr(edit.catalog,"course_facts",lambda:{"places":{},"legs":[]})
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[fried()])
    club = sample("n",3,"홍대 클럽 NB2","댄스클럽",activities=["춤","음주","클럽"])
    base = itinerary([
        day(1,[(sample("a",1,"우리 갤러리","전시",category="미술관"),"11:00","12:00","오전"),
               (sample("b",2,"느티 찻집","카페"),"13:00","14:00","휴식"),
               (club,"22:00","01:00","밤")]),
        day(2,[(sample("d",5,"청춘식당","식사",category="음식점",activity_basis="메뉴 냉동삼겹살"),"11:30","12:30","점심"),
               (sample("e",6,"언덕 전망대","산책"),"17:30","18:30","오후")]),
        day(3,[(sample("f",7,"강변 산책로","산책"),"10:00","11:00","오전"),
               (sample("g",8,"두리 식당","식사"),"12:00","13:00","점심")])])
    for i,one in enumerate(base["days"]):
        one.update(date=f"2026-12-{22+i}",checks=[])
        one["_edit_scope"]["ids"]=["c"]
    base.update(date=base["days"][0]["date"],mode="walk",checks=[],reasons=[],kind="multi_stop")
    return base


@pytest.mark.parametrize("text",EXAMPLES)
def test_one_turn(db, course, text):
    plan=saved(db,course)
    _,view=turn(db,plan,text,day=3)
    assert view["day"]==1 and view["before"]=="홍대 클럽 NB2"
    assert view["course"]["stop_ids"]==(["c"] if text==EXAMPLES[0] else [])+["a","b","d","e","f","g"]


def test_removed_theme(db,course):
    course.update(concept="음악과 춤",daily_story="홍대 클럽 NB2에서 춤을 추는 일정이에요.")
    _,view=turn(db,saved(db,course),"엔비투 안 갈래",day=3)
    assert view["course"]["concept"]=="우리 갤러리 · 두리 식당"
    assert "NB2" not in view["course"]["daily_story"]


def test_sequence_and_retract(db, course):
    plan=saved(db,course)
    prior=None
    replies=set()
    for text in EXAMPLES:
        _,prior=turn(db,plan,text,prior,day=3)
        replies.add(prior["message"])
        assert prior["context"]["priority_kind"]=="치킨집"
        assert prior["course"]["stop_ids"]==["c","a","b","d","e","f","g"]
    assert len(replies)==3
    _,only=turn(db,plan,"아니, 클럽만 빼. 치킨은 됐어",prior,day=3)
    assert only["action"]=="remove" and only["course"]["stop_ids"]==["a","b","d","e","f","g"]
    assert plans.owned(db,1,plan["id"])==plan


def test_boundaries(db,course):
    plan=saved(db,course)
    for text in ("3일차 클럽만 빼 줘","이날 클럽 안 갈래","오늘은 클럽 안 갈래","NB9 클럽은 빼줘",
                 "12월 24일 클럽은 안 갈게","2026-12-21 클럽은 제외할래"):
        _,answer=turn(db,plan,text,day=3)
        assert "token" not in answer and answer["ask"] in ("absent","day")
        assert not answer.get("choices")


def test_ambiguity(db,course):
    second=course["days"][1]
    second["stops"][-1]["place"]=dict(course["days"][0]["stops"][-1]["place"],id="e")
    plan=saved(db,course)
    _,question=turn(db,plan,"클럽 안 갈래",day=3)
    assert {c["target"] for c in question["choices"]}=={"e","n"}
    assert all("일차" in c["text"] and ":" in c["text"] for c in question["choices"])
    _,chosen=turn(db,plan,"둘째 날 거만 빼 줘",question,day=3)
    assert chosen["day"]==2 and chosen["course"]["stop_ids"]==["a","b","n","d","f","g"]
    chip=question["choices"][0]
    _,chosen=turn(db,plan,chip["text"],question,day=3,target=chip["target"])
    assert chosen["day"]==1 and chosen["course"]["stop_ids"]==["a","b","d","e","f","g"]


def test_missing(db,course):
    course["days"][0]["stops"][-1]["place"]["name_ko"]="다른 클럽"
    plan=saved(db,course)
    _,answer=turn(db,plan,"홍대 NB2 빼 줘",day=3)
    assert answer["ask"]=="absent" and not answer["choices"]


def test_hidden_across_densities(db,course):
    course["days"][0]["stops"][-1]["required"]=False
    plan=saved(db,course)
    assert "n" in plan["course"]["stop_ids"]
    p=plans.rebuild(db,1,plan["id"],"P")[0]["course"]
    assert "n" not in p["stop_ids"]
    req,answer=turn(db,plan,"홍대 NB2는 안 갈래",day=3,style="P")
    assert answer["course"]["stop_ids"]==p["stop_ids"]
    assert "P" in answer["message"] and "다른 밀도" in answer["message"]
    edit.handle(db,1,req.model_copy(update={"confirm":answer["token"]}))
    for mode in ("P","P&J","J"):
        restored,_=plans.rebuild(db,1,plan["id"],mode)
        assert "n" not in restored["course"]["stop_ids"]


def test_existing_gallery(db,course):
    plan=saved(db,course)
    _,view=turn(db,plan,"카페 말고 전시 먼저",day=3)
    assert view["course"]["stop_ids"]==["a","n","d","e","f","g"]


def test_other_day_menu_is_information_only(db,course):
    course["days"][0]["_edit_scope"]["ids"]=[]
    course["days"][1]["stops"][0]["place"]["activity_basis"]="공개 메뉴 탄두리치킨 (음식점)"
    plan=saved(db,course)
    _,view=turn(db,plan,EXAMPLES[0],day=3)
    assert view["ask"]=="shortage" and "token" not in view
    assert "2일차 청춘식당" in view["message"] and "탄두리치킨" in view["message"]
    assert "후라이드" not in view["message"] and plans.owned(db,1,plan["id"])==plan


@pytest.mark.parametrize("menu",["치킨까스","치킨가스","치킨샐러드","치킨 버거","통닭 품절","비건 치킨","치킨샌드위치"])
def test_menu_evidence(menu):
    assert not insert.chicken_item("메뉴 "+menu)


@pytest.mark.parametrize("term",["홍대 클럽 NB2에 안 갈래","홍대 NB2는 안갈래","nb2 안 갈 거야","NB 2 안갈꺼야",
                                  "엔비투도 안 가기로 했어","춤추는 클럽은 빼 줘","클럽 안 가려고","클럽 방문하지 않겠어"])
def test_alias(db,course,term):
    plan=saved(db,course)
    _,answer=turn(db,plan,term,day=3)
    assert answer["before"]=="홍대 클럽 NB2" and answer["day"]==1


@pytest.mark.parametrize("term",["클럽 빼지 마","클럽은 안 뺄게요","클럽 뺄 거 아니야","클럽에 안 갈 생각이 아니야","클럽에 안 간다는 건 아니야",
                                  "안 갈래가 아니라 꼭 가고 싶어","클럽 안 가고 싶은 건 아냐","클럽 안 가기로 한 적 없어",
                                  "골프클럽은 그대로 둬","스포츠 클럽 안 가","팬클럽 취소","클럽 샌드위치는 빼 줘"])
def test_negative(db,course,term):
    plan=saved(db,course)
    _,answer=turn(db,plan,term,day=3)
    assert "token" not in answer


@pytest.mark.parametrize("term,removed",[("냉삼 먹는 곳만 빼 줘","d"),("고깃집 제외해 줘","d"),
                                      ("미술관 안가고 싶어","a"),("차 마시러 카페는 안 갈래","b"),
                                      ("강변 산책로 이번엔 건너뛰자","f"),("첫째 날 느티 찻집은 뺄게요","b"),
                                      ("미술관은 뺄래","a")])
def test_generalization(db,course,term,removed):
    plan=saved(db,course)
    _,answer=turn(db,plan,term,day=3)
    assert answer["course"]["stop_ids"]==[k for k in course["stop_ids"] if k!=removed]


def test_midnight(db,course):
    one=course["days"][0]
    one["window_start"]="13:00"
    one["window_end"]="02:30"
    plan=saved(db,course)
    slot=edit.visits(plan["course"]["days"][0])[-1]
    assert slot["next_day"]
    for term in ("첫날 밤 클럽은 빼 줘","새벽에 가는 NB2 빼 줘","12월 23일 새벽 클럽 빼 줘","둘째 날 새벽 NB2 안 갈래"):
        _,answer=turn(db,plan,term,day=3)
        assert answer["day"]==1 and answer["before"]=="홍대 클럽 NB2" and "익일" in answer["message"]


def test_protect_scope(db,course):
    plan=saved(db,course)
    _,view=turn(db,plan,"클럽은 유지하고 카페만 빼줘",day=3)
    assert view["course"]["stop_ids"]==["a","n","d","e","f","g"]
    assert "n" in view["context"]["protected"]


def test_day_prompt(db,course):
    first,second=course["days"][:2]
    first["stops"][-1]["place"],second["stops"][-1]["place"]=(
        dict(second["stops"][-1]["place"],id="n"),dict(first["stops"][-1]["place"],id="e"))
    plan=saved(db,course)
    _,ask=turn(db,plan,EXAMPLES[0],day=3)
    assert ask["ask"]=="day" and "2일차" in ask["message"]
    _,same=turn(db,plan,"그날 먼저",ask,day=3)
    assert same["day"]==2 and same["course"]["stop_ids"]==["a","b","n","c","d","f","g"]
    _,diff=turn(db,plan,"첫날 먼저",ask,day=3)
    assert diff["ask"]=="day" and "token" not in diff


@pytest.mark.parametrize("style",["P","P&J","J"])
@pytest.mark.parametrize("existing",[False,True])
def test_combined(db,course,style,existing):
    one=course["days"][0]
    one["stops"][1].update(fixed_time="14:00",reserved=True)
    if existing:
        one["stops"].insert(1,dict(place=fried().model_dump(),required=True,role="meal"))
        one["slots"].insert(1,dict(one["slots"][1],id="c",label="점심"))
        course["stop_ids"].insert(1,"c")
    plan=saved(db,course)
    req,v=turn(db,plan,"그날 클럽 빼고 치킨을 맨 먼저, 나머지는 그대로.",day=3,style=style)
    assert v["course"]["stop_ids"]==["c","a","b","d","e","f","g"]
    changed=v["course"]["days"][0]
    assert edit.visits(changed)[-1]["from"]=="14:00"
    assert [(l["from_id"],l["to_id"]) for l in changed["legs"]]==[("c","a"),("a","b")]
    edit.handle(db,1,req.model_copy(update={"confirm":v["token"]}))
    restored=plans.owned(db,1,plan["id"])
    assert restored["version"]==plan["version"]+1
    assert restored["course"]==v["course"]
    for mode in ("P","P&J","J"):
        alternate,_=plans.rebuild(db,1,plan["id"],mode)
        assert alternate["course"]["stop_ids"]==v["course"]["stop_ids"]


@pytest.mark.parametrize("reason",["reserved","visited","time","shortage"])
def test_conflicts(db,course,monkeypatch,reason):
    if reason=="reserved":
        course["days"][0]["stops"][-1]["reserved"]=True
    if reason=="time":
        monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[fried().model_copy(update={"hours":"07:00-08:00"})])
    if reason=="shortage":
        course["days"][0]["_edit_scope"]["ids"]=[]
    plan=saved(db,course)
    if reason=="visited":
        plan=deepcopy(plan)
        plan["progress"]["visits"]["n"]="visited"
        original=plans.rebuild
        monkeypatch.setattr(plans,"rebuild",lambda *args:(plan,original(*args)[1]))
    previous=None
    for text in EXAMPLES:
        _,previous=turn(db,plan,text,previous,day=3)
        assert "token" not in previous and previous["ask"]==("protected" if reason in ("reserved","visited") else reason)
        assert previous["context"]["priority_kind"]=="치킨집"
    if reason=="shortage":
        chip=previous["choices"][0]
        _,only=turn(db,plan,chip["text"],previous,day=3,target=chip["target"])
        assert only["action"]=="remove" and only["course"]["stop_ids"]==["a","b","d","e","f","g"]


# [PnJ 적용] 07차의 첨부 일정과 같은 구조로 합성한다. 실제 지점·발화와 다른 이름을 사용한다.
CHANGES = ("마지막에 은하수는 빼고 거기 대신 카페로 대체해줘",
           "아니, 그냥 맨 마지막 장소인 은하수를 빼달라고 그냥",
           "은하수상점 성수 방문 대신 근처 카페로 변경")


@pytest.fixture
def booking_unknown(course,monkeypatch):
    last=day(3,[(sample("p",1,"강변 조깅길","산책"),"08:45","09:30","조깅"),
                (sample("s",2,"나무 식당","식사"),"12:15","13:15","점심"),
                (sample("shop",7,"은하수 상점 성수","쇼핑",name_en="Milky Way Store"),"13:50","14:45","쇼핑")])
    last.update(date="2026-12-24",checks=[])
    last["slots"].insert(1,{"status":"check","label":"호텔 체크아웃","fixed":True,"from":"11:00","to":"11:30"})
    last["slots"][-1].update(unverified="선물 판매",reason="판매 여부를 확인해 주세요.")
    last["slots"].append({"status":"check","label":"귀가"})
    last["stops"][-1]["role"]="anchor"
    last["_edit_scope"]["ids"]=["near","closed","far"]
    course["days"][-1]=last
    course["stop_ids"]=itinerary(course["days"])["stop_ids"]
    course["request_evidence"]=[dict(day=3,label="선물 판매",detail="판매 여부를 확인해 주세요.")]
    # 식당 옆과 매장 옆을 다르게 두고, 가장 가까운 지점이 일찍 닫힐 때 다음 지점을 선택하는지 본다.
    pool=[sample("far",3,"식당 옆 찻집","카페"),
          sample("closed",7,"아침 찻집","카페",hours="06:00~09:00"),
          sample("near",8,"매장 옆 찻집","카페")]
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:pool)
    return course


@pytest.mark.parametrize("style",["P","P&J","J"])
@pytest.mark.parametrize("chosen",[1,2])
def test_unresolved_checkout_preserves_only_unchanged_legs(db,booking_unknown,style,chosen):
    plan=saved(db,booking_unknown,"P&J")
    base=plans.rebuild(db,1,plan["id"],style)[0]["course"]
    day3=base["days"][2]
    previous=None
    for i,text in enumerate(CHANGES):
        req,view=turn(db,plan,text,previous,day=1,style=style)
        _,independent=turn(db,plan,text,day=1,style=style)
        assert independent["course"]==view["course"]
        assert view["action"]==("remove" if i==1 else "cafe")
        assert view["context"]["target"]=="shop" and view["day"]==3
        after=view["course"]
        assert after["days"][:2]==base["days"][:2]
        current=after["days"][2]
        assert edit.visits(current)[:2]==edit.visits(day3)[:2]
        assert day3["legs"][:2]==current["legs"][:2]
        assert list(edit.unknown_transfers(current))==list(edit.unknown_transfers(day3))
        assert current["mode_summary"]["travel_min"] is None and current["mode_summary"]["free_min"] is None
        assert "은하수" not in str(after) and "선물 판매" not in str(after)
        if i==1:
            assert after["stop_ids"]==base["stop_ids"][:-1]
            assert len(current["legs"])==2 and current["mode_summary"]["known_travel_min"]==0
            assert current["mode_summary"]["visit_min"]==105 and current["mode_summary"]["buffer_min"]==20
            assert current["slots"][-2]["status"]=="free" and "출발" not in current["slots"][-2]["reason"]
            assert not view["context"]["request"] and not view["context"]["priority_kind"]
        else:
            assert after["stop_ids"]==base["stop_ids"][:-1]+["near"]
            assert current["legs"][-1]["from_id"]=="s" and current["legs"][-1]["to_id"]=="near"
            assert edit.visits(current)[-1]["hours_checked"]
        assert plans.owned(db,1,plan["id"])==plan
        previous=view
    _,cancelled=turn(db,plan,"제안 취소",previous,day=1,style=style)
    assert cancelled["ask"]=="cancel" and plans.owned(db,1,plan["id"])==plan
    req,proposal=turn(db,plan,CHANGES[chosen],cancelled,day=1,style=style)
    saved_plan=edit.handle(db,1,req.model_copy(update={"confirm":proposal["token"]}))["plan"]
    assert saved_plan["id"]==plan["id"] and saved_plan["version"]==2
    assert saved_plan["course"]==proposal["course"]
    for mode in ("P","P&J","J"):
        rebuilt=plans.rebuild(db,1,plan["id"],mode)[0]["course"]
        assert rebuilt["stop_ids"]==proposal["course"]["stop_ids"]
        assert rebuilt["mode_summary"]["status"]=="unknown"
    _,absent=turn(db,saved_plan,CHANGES[2],day=3)
    assert absent["ask"]=="absent" and "추가" in absent["message"] and "token" not in absent


@pytest.mark.parametrize("no_match",["empty","hours","time"])
def test_replacement_failure_and_removal(db,booking_unknown,monkeypatch,no_match):
    pool=[] if no_match=="empty" else [sample("near",8,"검증 찻집","카페",hours=None if no_match=="hours" else "05:00~07:00")]
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:pool)
    plan=saved(db,booking_unknown)
    _,failed=turn(db,plan,CHANGES[0],day=1)
    assert "token" not in failed and failed["ask"]=="scope"
    assert {"empty":"조건에 맞는 카페","hours":"영업이 확인","time":"이동·체류"}[no_match] in failed["message"]
    keep,only=failed["choices"]
    _,cancelled=turn(db,plan,keep["text"],failed)
    assert cancelled["ask"]=="cancel"
    def unexpected(**kwargs):
        pytest.fail("삭제만 요청할 때는 새 대체 장소를 조회하지 않는다.")
    monkeypatch.setattr(edit.catalog,"route_places",unexpected)
    for text,kw in ((CHANGES[1],{}),("그냥 은하수만 빼줘",{}),(only["text"],{"target":only["target"]})):
        _,view=turn(db,plan,text,failed,day=1,**kw)
        assert view["action"]=="remove" and view["course"]["stop_ids"]==plan["course"]["stop_ids"][:-1]
        assert plans.owned(db,1,plan["id"])==plan


def test_rejects_new_unknown_travel(db,booking_unknown):
    plan=saved(db,booking_unknown)
    _,failed=turn(db,plan,"3일차 나무 식당만 빼줘")
    assert failed["ask"]=="scope" and "이동시간" in failed["message"] and "token" not in failed


@pytest.mark.parametrize("text,action",[
    ("Remove the last stop on day 3","remove"),
    ("Replace the last stop on day 3 with a nearby café","cafe"),
    ("Replace the last shopping stop on day 3 with a nearby cafe","cafe"),
    ("Skip Milky Way Store on day 3","remove"),
    ("3일차 마지막 방문만 빼줘","remove"),
    ("3일차 마지막 쇼핑 방문만 빼줘","remove")])
def test_last_visit_by_order_and_kind(db,booking_unknown,text,action):
    _,answer=turn(db,saved(db,booking_unknown),text,lang="en",day=1)
    assert answer["action"]==action and answer["context"]["target"]=="shop"
    assert answer["day"]==3


@pytest.mark.parametrize("same_id",[True,False])
def test_same_name_on_multiple_days(db,booking_unknown,same_id):
    first=booking_unknown["days"][0]
    p=first["stops"][0]["place"]
    p["name_ko"]="은하수 상점 성수"
    if same_id:
        p["id"]=first["slots"][0]["id"]=booking_unknown["stop_ids"][0]="shop"
    plan=saved(db,booking_unknown)
    _,ask=turn(db,plan,"은하수 빼줘")
    assert ask["ask"]=="target" and len(ask["choices"])==2 and "token" not in ask
    _,only=turn(db,plan,"3일차 맨 마지막 은하수만 빼줘",ask)
    assert only["course"]["stop_ids"]==plan["course"]["stop_ids"][:-1]
    assert only["course"]["days"][0]==plan["course"]["days"][0]


@pytest.mark.parametrize("flag",["reserved","fixed","protected","visited"])
def test_last_stop_protection(db,booking_unknown,flag):
    last=booking_unknown["days"][2]
    if flag=="reserved":
        last["stops"][-1]["reserved"]=True
    elif flag=="fixed":
        last["slots"][-2]["fixed"]=True
    elif flag=="protected":
        last["_edit_scope"]["fixed_ids"]=["shop"]
    plan=saved(db,booking_unknown)
    if flag=="visited":
        plan["progress"]["visits"]["shop"]="visited"
        import json
        db.execute("UPDATE travel_plans SET progress_json=? WHERE id=?",(json.dumps(plan["progress"]),plan["id"]))
    for text in ("은하수 빼줘","3일차 맨 마지막 은하수만 빼줘",CHANGES[2]):
        _,answer=turn(db,plan,text)
        assert "token" not in answer and plans.owned(db,1,plan["id"])==plan
        if text!=CHANGES[2]:
            assert answer["ask"]=="protected"
            assert {"reserved":"예약","fixed":"고정","protected":"고정","visited":"진행 기록"}[flag] in answer["message"]


def test_last_cafe_today_and_only_stop(db,course):
    for i,d in enumerate(course["days"][:2],18):
        d["date"]=f"2026-12-{i}"
    one=day(3,[(sample("m",1,"별관 찻집","카페"),"10:00","11:00","카페"),
               (sample("q",3,"본관 찻집","카페"),"14:00","15:00","카페")])
    one.update(date="2026-12-20")
    course["days"][-1]=one
    course["stop_ids"]=itinerary(course["days"])["stop_ids"]
    plan=saved(db,course)
    req,view=turn(db,plan,"오늘 마지막 카페만 빼줘",day=1)
    assert view["before"]=="본관 찻집" and view["day"]==3
    saved_plan=edit.handle(db,1,req.model_copy(update={"confirm":view["token"]}))["plan"]
    _,answer=turn(db,saved_plan,"3일차 유일한 방문만 빼줘")
    assert "유일한 방문" in answer["message"] and "token" not in answer


def test_completed_day_keeps_its_density_note_during_last_visit_edit(db,booking_unknown):
    # 완료 기록 때문에 원안의 선택 방문이 하나로 줄어든 듯 보이면 무관한 날의 안내까지 바뀐다.
    for stop in booking_unknown["days"][0]["stops"][:2]:
        stop["required"]=False
    plan=saved(db,booking_unknown,"P&J")
    for revision in range(len(plan["course"]["stop_ids"])-1):
        current=plans.advance(db,1,plan["id"],plans.ProgressChange(action="next",revision=revision))
    for text in CHANGES:
        _,view=turn(db,current,text,day=1,style="P&J")
        assert view["course"]["days"][:2]==plan["course"]["days"][:2]
        for key in plan["course"]["stop_ids"][:-1]:
            assert view["progress"]["visits"][key]=="visited"


@pytest.mark.parametrize("text,room",[
    ("둘째 날은 놔 둬요. 강변 산책로에 가는 날 맨 뒤에 카페 하나 더 넣을래요.",False),
    ("첫날 일정은 그대로 두고 강변 산책로를 방문하는 날 맨 끝에 카페 추가해 줘.",True),
    ("2일차는 건드리지 말고 강변 산책로에 들르는 날 마지막에 카페를 추가해 줘.",True)])
def test_append_on_named_visit_day(db,course,monkeypatch,text,room):
    # 지목한 산책로는 3일차 첫 방문이다. 그날 맨 뒤는 같은 날의 두리 식당 다음이다.
    last=course["days"][2]
    if room:
        last["window_end"]="16:00"
    last["_edit_scope"]["ids"]=["extra"]
    monkeypatch.setattr(edit.catalog,"route_places",lambda **kw:[sample("extra",9,"새 찻집","카페")])
    plan=saved(db,course)
    _,view=turn(db,plan,text,day=1)
    assert view["context"]["day"]==3 and view["context"]["after"]=="g"
    assert plans.owned(db,1,plan["id"])==plan
    if room:
        assert view["action"]=="add" and view["course"]["stop_ids"]==plan["course"]["stop_ids"]+["extra"]
        assert view["course"]["days"][:2]==plan["course"]["days"][:2]
    else:
        assert view["ask"]=="time" and "3일차 마지막 방문" in view["message"] and "token" not in view


@pytest.mark.parametrize("prefix",["3일차는 놔둬. ","둘째 날에 ",""])
def test_append_requires_a_unique_unprotected_day(db,course,prefix):
    if not prefix:
        course["days"][0]["stops"][0]["place"]["name_ko"]="강변 산책로"
    plan=saved(db,course)
    _,view=turn(db,plan,prefix+"강변 산책로에 가는 날 맨 뒤에 카페를 추가해줘.")
    assert view["ask"]=="day" and "token" not in view
