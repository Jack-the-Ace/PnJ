"""여행 대화 한 턴의 맥락, 표정, 모델 경계와 저장된 여행 보호를 검증한다.
[수업 기반] 01_Python/01_basic.py 69~83행의 목록과 사전. 274의 가상 일정을 사용한다.
"""
import multiprocessing
import os
import sqlite3
from copy import deepcopy
from contextlib import closing

import pytest
from fastapi import HTTPException

from backend import _069_travel_plans as plans
from backend import _260_trip_edit as edit
from backend import _278_topic_model as wos
from tests._013_test_api import client,enroll
from tests._262_test_trip_edit import case,day,place,request
from tests._265_test_edit_dialog import db,saved,turn,stay,PHOTO
from tests._270_test_add_visit import fixed_clock,setup
from tests._274_test_companion_intent import ORIGINAL,dialogue


def weekend(source,facts,pool):
    """첫날의 다른 방문, 둘째 날의 산책과 저녁 약속, 실제 합성 후보의 시간 단서를 분리한다."""
    d=source["days"][0]
    d.update(day_index=2,date="2026-12-27")
    first=day(1,[(place("p",4,"전시"),"10:00","11:00","전시")])
    first.update(date="2026-12-26")
    source["days"].insert(0,first)
    source["stop_ids"].insert(0,"p")
    source["date"]=first["date"]


def test_d01_talk_has_no_trip_lookup():
    for text,face in [("버스 기다리는 중","chat"),("그냥 얘기하자","chat"),("웃어봐","bright")]:
        result=edit.handle(None,1,request(text,chat=True))
        assert result["expression"]==face and "token" not in result
        assert "게임" not in result["message"]


def test_d02_mixed_gesture_does_not_hide_add(monkeypatch):
    def coffee(source,facts,pool):
        weekend(source,facts,pool)
        pool[0].activities=["카페"]
        pool[0].name_ko="테스트 커피"
    v,=dialogue(monkeypatch,"웃어봐. 근데 둘째 날 산책은 그대로 두고 카페 하나 더 갈 수 있어?",change=coffee)
    assert v["action"]=="add" and v["day"]==2 and v["course"]["stop_ids"]==["p","a","m","b"]


def test_d03_five_turns(monkeypatch,db):
    _,source,_,_=setup(monkeypatch,change=weekend)
    plan=saved(db,source,"P&J")
    views=[]
    for text in (ORIGINAL,"둘째 날에만","저녁 예약은 그대로야","다른 시간은?","아까 첫 번째 시간으로"):
        _,v=turn(db,plan,text,views[-1] if views else None,day=2)
        views.append(v)
        assert v["action"]=="add" and v["day"]==2 and v["course"]["stop_ids"]==["p","a","m","b"]
    assert len({v["message"] for v in views})==5
    assert views[2]["message"].count("저녁")==1 and views[2]["context"]["dinner"]
    assert views[1]["context"]["only_day"] and "둘째" not in views[0]["message"]
    assert views[0]["when"]!=views[3]["when"] and views[-1]["course"]==views[0]["course"]
    assert plans.owned(db,1,plan["id"])==plan


def test_d04_shortage_and_rejection(monkeypatch):
    def short(source,facts,pool):
        pool[0].duration_minutes+=12
    a,b=dialogue(monkeypatch,"한 군데도 빼기 싫어. 고기 먹을 시간은 없을까?","다른 날은 싫어",variant="F_SHORT",change=short)
    assert a["ask"]=="time" and "13분 부족" in a["message"]
    assert b["context"]["only_day"] and b["context"]["day"]==1 and "action" not in b


def test_d05_correct_number_and_day(monkeypatch,db):
    _,source,_,_=setup(monkeypatch,change=weekend)
    plan=saved(db,source)
    _,v=turn(db,plan,ORIGINAL,day=2)
    _,w=turn(db,plan,"다른 시간 보여줘",v,day=2)
    _,a=turn(db,plan,"두 번째 말고 첫 번째로",w,day=2)
    _,b=turn(db,plan,"아니 첫날 말고 둘째 날만",a,day=2)
    _,c=turn(db,plan,"저녁은 그대로야",b,day=2)
    assert w["when"]!=a["when"] and a["when"]==v["when"]
    assert c["context"]["dinner"] and b["day"]==c["day"]==2 and b["context"]["only_day"]


def test_d06_weekday_minutes_medium(monkeypatch):
    a,b,c=dialogue(monkeypatch,"토요일에 한 시간쯤 전시 보고 싶어","아 일요일이었어","사진전 말고 그림 전시로",change=weekend)
    assert a["context"]["day"]==1 and b["context"]["day"]==c["context"]["day"]==2
    assert all(v["context"]["activity"]=="전시" and v["context"]["minutes"]==60 for v in (a,b,c))
    assert c["context"]["art"]=="회화" and "회화" in c["message"] and "action" not in c


def test_d07_tired_near_rest(monkeypatch):
    a,b,c=dialogue(monkeypatch,"나 너무 지쳐","근처에서 좀 쉴까","그 산책은 빼지 마")
    assert a["expression"]=="empathyA" and b["ask"]=="destination"
    assert c["ask"]=="hold" and all("action" not in v for v in (a,b,c))


def test_d08_photos_no_booking(db,stay):
    plan=saved(db,stay)
    _,a=turn(db,plan,PHOTO)
    _,b=turn(db,plan,"범위 넓히기",a)
    _,c=turn(db,plan,"두 번째 호텔 사진만",b)
    _,d=turn(db,plan,"심야에 다시 들어갈 수 있어?",c)
    # 08차에는 넓혀도 추가 후보가 없는 경우 직전 카드를 다시 보내지 않는다. 직전 순번은 유효하다.
    assert b["context"]["wide"] and b["ask"]=="empty" and not b["hotels"]
    assert b["context"]["hotel_ids"]==[item["id"] for item in a["hotels"]]
    assert c["context"]["selected"]==a["hotels"][1]["id"]
    assert "재입실" in d["message"] and all("token" not in v for v in (a,b,c,d))


def test_d09_product_then_venue(monkeypatch):
    a,b,c=dialogue(monkeypatch,"와인에 대해 알아?","둘째 날 저녁에 와인바 들를 수 있어?","아니 그냥 물어본 거야",change=weekend)
    assert a["ask"]=="chat" and b["context"]["activity"]=="와인바" and b["context"]["period"]=="저녁"
    assert b["context"]["day"]==2 and c["ask"]=="cancel" and "action" not in c


def test_d10_reached_lunch_only_if_explicit(db,case):
    plan=saved(db,case)
    _,a=turn(db,plan,"점심 먹을 예정이야",day=2)
    _,b=turn(db,plan,"점심까지 먹었다면?",a,day=2)
    _,c=turn(db,plan,"점심까지 다녀왔어",b,day=2)
    assert not a["context"]["through"] and not b["context"]["through"] and c["context"]["through"]=="b"
    assert plans.owned(db,1,plan["id"])==plan


def test_d11_no_questions(monkeypatch):
    a,b=dialogue(monkeypatch,"질문 더 하지 말고 지금 조건에서만 알려줘","방금 말한 그대로야")
    assert a["message"]!=b["message"] and all("?" not in v["message"] and "action" not in v for v in (a,b))


def test_d12_ambiguous_reference(db,stay):
    plan=saved(db,stay)
    _,photos=turn(db,plan,PHOTO)
    _,a=turn(db,plan,"첫 번째 호텔 사진 보여줘",photos)
    _,b=turn(db,plan,"다른 시간은?",a)
    _,c=turn(db,plan,"아까 두 번째 걸로",b)
    assert c["ask"]=="clarify" and c["message"].count("?")==1
    assert all("token" not in v for v in (a,b,c))


def test_old_companion_closed_and_daily_separate(client):
    enroll(client)
    assert client.post("/api/daily",json={"text":"호텔 바꿔","local":False}).json()["draft"]
    assert client.post("/api/companion",json={"text":"게임"}).status_code in (404,405)
    assert client.post("/api/travel/edit",headers={"X-PnJ-Account":"0"},
                       json=request("웃어봐",chat=True).model_dump()).status_code==401


def test_s03_retry_before_commit(db,monkeypatch):
    _,source,_,_=setup(monkeypatch)
    plan=saved(db,source)
    req,v=turn(db,plan,ORIGINAL,dialog="same",turn=1)
    save=req.model_copy(update={"confirm":v["token"]})
    changes=db.total_changes
    with monkeypatch.context() as m:
        m.setattr(edit.catalog,"route_places",lambda **kw: [])
        with pytest.raises(HTTPException):
            edit.handle(db,1,save)
        assert db.total_changes==changes and plans.owned(db,1,plan["id"])==plan
    updated=edit.handle(db,1,save)["plan"]
    assert updated["course"]==v["course"] and db.total_changes==changes+1


def test_changed_candidate_cannot_use_stale_index(db,monkeypatch):
    _,source,_,_=setup(monkeypatch)
    plan=saved(db,source)
    _,a=turn(db,plan,ORIGINAL)
    altered=deepcopy(a)
    altered["context"]["shown"][0]="different-time"
    _,b=turn(db,plan,"아까 첫 번째 시간으로",altered)
    assert "token" not in b and b["ask"]=="expired"


@pytest.mark.parametrize("mode",["on","off","missing","broken"])
def test_r01_wos_is_advisory(monkeypatch,tmp_path,mode):
    monkeypatch.setenv("PNJ_TOPIC_MODEL","off" if mode=="off" else "on")
    if mode in ("missing","broken"):
        path=tmp_path/"local.json"
        if mode=="broken":
            path.write_text("invalid",encoding="utf8")
        monkeypatch.setattr(wos,"MODEL_PATH",path)
    info,stay,add=dialogue(monkeypatch,"지하철 막차는 어떻게 확인해?","산책 빼지 마","고깃집 하나 추가할까?")
    assert info["ask"]=="info" and stay["ask"]=="hold"
    assert add["action"]=="add" and add["course"]["stop_ids"]==["a","m","b"]


def _confirm_race(path,plan_id,barrier,results):
    """두 작업자가 별도 메모리·같은 테스트 SQLite에서 각자 제안 후 쓰기 트랜잭션에 진입한다."""
    os.environ["PNJ_DB_PATH"]=str(path)
    with pytest.MonkeyPatch.context() as patch, closing(sqlite3.connect(path,timeout=20)) as conn:
        conn.row_factory=sqlite3.Row
        setup(patch)
        plan=plans.owned(conn,1,plan_id)
        req,v=turn(conn,plan,ORIGINAL,dialog=str(os.getpid()),turn=1)
        barrier.wait(timeout=45)
        conn.execute("BEGIN IMMEDIATE")
        try:
            result=edit.handle(conn,1,req.model_copy(update={"confirm":v["token"]}))
        except HTTPException as error:
            conn.rollback()
            results.put((error.status_code,conn.total_changes))
        else:
            conn.commit()
            results.put((200 if result["plan"]["version"]==plan["version"]+1 else 500,conn.total_changes))


def test_s04_two_processes_one_version(tmp_path,monkeypatch):
    """화면의 클릭 잠금과 무관하게 001과 같은 SQLite 쓰기 잠금에서 버전을 다시 확인한다."""
    path=tmp_path/"isolated.sqlite3"
    monkeypatch.setenv("PNJ_DB_PATH",str(path))
    _,source,_,_=setup(monkeypatch)
    source["date"]=source["days"][0]["date"]="2099-01-05"
    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory=sqlite3.Row
        plans.create_tables(conn)
        plan=saved(conn,source)
        conn.commit()
        group=multiprocessing.get_context("spawn")
        barrier=group.Barrier(2)
        results=group.Queue()
        processes=[group.Process(target=_confirm_race,args=(path,plan["id"],barrier,results)) for _ in range(2)]
        for p in processes:
            p.start()
        try:
            for p in processes:
                p.join(80)
                assert p.exitcode==0
            assert sorted(results.get(timeout=5) for _ in processes)==[(200,1),(409,0)]
            actual=plans.owned(conn,1,plan["id"])
            assert actual["version"]==plan["version"]+1 and actual["course"]["stop_ids"]==["a","m","b"]
        finally:
            for p in processes:
                if p.is_alive():
                    p.terminate()
                    p.join()


@pytest.mark.parametrize("refusal",[
    "건너뛰자는 건 절대 아냐","생략하긴 좀 그런데","빼잔 얘긴 아님","빼라는 거 취소해",
    "빼자는 말은 철회할게","건너뛰면 곤란해","취소 안 할 거야","삭제하라는 건 아닌데",
])
def test_preserve_visit_despite_ambiguous_negative(monkeypatch,refusal):
    def flexible(source,facts,pool):
        source["days"][0]["stops"][0]["fixed_time"]=None
    a,=dialogue(monkeypatch,"벽화거리 "+refusal,change=flexible)
    assert "action" not in a


@pytest.mark.parametrize(("words","expected"),[
    ("오늘 좋은 일이 생겼어","bright"),("뜻밖의 좋은 소식을 받았어요","surprised"),
    ("이제 여행 출발하자","letsgo"),("미소 지어 줘","bright"),
])
def test_social_trip_reply_without_db(words,expected):
    assert edit.handle(None,1,request(words,chat=True))["expression"]==expected


def test_weekday_shift_and_dwell_correction(monkeypatch):
    a,b,c=dialogue(monkeypatch,"토요일 미술관에서 삼십 분만 볼까 해","아, 그다음 날이야","삼십 분은 짧아 한 시간 반으로",change=weekend)
    assert [(v["context"]["day"],v["context"]["minutes"]) for v in [a,b,c]]==[(1,30),(2,30),(2,90)]
    assert all("action" not in v for v in (a,b,c))


# 독립 시험 이후 공개한 사례는 개발 회귀로 분리한다.
def test_widen_then_inquire_booking(db,stay):
    plan=saved(db,stay)
    _,a=turn(db,plan,PHOTO)
    _,b=turn(db,plan,"서울 안이면 조금 멀어도 괜찮아",a)
    _,c=turn(db,plan,"처음 나온 호텔은 예약할 수 있어?",b)
    assert b["context"]["wide"] and not b["hotels"] and b["choices"]
    assert b["context"]["hotel_ids"]==[item["id"] for item in a["hotels"]]
    assert c["context"]["selected"]==a["hotels"][0]["id"]
    assert "예약" in c["message"] and "token" not in c


def test_rest_without_dropping_stops(monkeypatch):
    a,b,c=dialogue(monkeypatch,"다리가 좀 뻐근해. 걷는 게 부담스러워","일정을 없애진 말고 의자 있는 데서 잠깐 쉴까?","커피도 마실 수 있으면 좋고")
    assert a["expression"]=="empathyA" and "의자" in b["message"]
    assert c["context"]["topic"]=="add" and c["context"]["activity"]=="카페"
    assert "대신" not in c["message"] and c.get("action") in ("add",None)


def test_price_negation_preserves_activity(monkeypatch):
    a,b,c=dialogue(monkeypatch,"미술관을 하나 추가해 줘. 2만원보다 비싼 데는 말고","정정할게요 5천 원까지예요","그래도 첫날이 좋겠어",change=weekend)
    assert [r["context"]["budget"] for r in (a,b,c)]==[20000,5000,5000]
    assert all(r["context"]["activity"]=="전시" for r in (a,b,c))
    assert c["context"]["day"]==1


def test_preserve_restaurant_and_relax_time_only(monkeypatch):
    def coffee(source,facts,pool):
        pool[0].activities=["카페"]
        pool[0].name_ko="시험 커피"
    a,b,c=dialogue(monkeypatch,"첫날 저녁 먹기 전에 커피 한 잔 추가해 보자","식당은 그대로 가야 돼",
                   "저녁 전이어야 한다는 조건은 뺄게",change=coffee)
    assert all(r["context"]["activity"]=="카페" for r in (a,b,c))
    assert all(r["action"]=="add" and r["course"]["stop_ids"]==["a","m","b"] for r in (a,b,c))
    assert [r["context"]["period"] for r in (a,b,c)]==["오후","오후",""]


def test_address_reference_is_bound_to_current_day(monkeypatch):
    def known(source,facts,pool):
        weekend(source,facts,pool)
        source["days"][1]["stops"][0]["place"]["address"]="검증 주소만"
    a,b,c=dialogue(monkeypatch,"둘째 날 첫 방문은 어디야?","거기 위치 지도에서 찾으려는데 주소가 뭐야?",
                   "첫날 거기 주소는?",change=known)
    assert "검증 주소만" in b["message"] and "검증 주소만" not in c["message"]
    assert all("action" not in r for r in (a,b,c))

# 독립 수다를 없앤 뒤에도 안부와 제3자의 이야기가 일정 변경으로 오인되면 안 된다.
def test_listening_without_assuming_the_companions_mood(monkeypatch):
    turns=dialogue(monkeypatch,"친구가 지쳤다는데 난 괜찮아","친구 고민을 들어 줬어",
                   "조언 말고 그냥 들어 줘","회의가 취소됐어요")
    assert all(not r.get("action") and "?" not in r["message"] and r["expression"]=="listening" for r in turns)


def test_budget_correction_does_not_turn_into_travel_time(monkeypatch):
    a,b,c=dialogue(monkeypatch,"둘째 날 전시 한 시간 보고 싶어 1만 원까지",
                   "아니, 2만원까지 가능해. 시간은 그대로","그 조건으로",change=weekend)
    assert "10,000원" in a["message"] and "20,000원" in b["message"]
    assert c["message"]!=b["message"]
    assert all(v["context"]["day"]==2 and v["context"]["minutes"]==60 for v in (a,b,c))


def test_product_question_does_not_start_a_trip_edit(monkeypatch):
    a,b=dialogue(monkeypatch,"향수를 사고 싶은데 저가 제품 추천돼?","그럼 저녁에 와인바에 갈 수 있어?")
    assert not a.get("action") and "제품" in a["message"]
    assert "와인바" in b["message"]


# [PnJ 적용] 서울의 낮 공개 회귀. 270의 두 고정 방문과 검증용 이동 시간은 보존한다.
def lunch_cafe(source,facts,pool):
    weekend(source,facts,pool)
    d=source["days"][1]
    d["slots"][0].update(label="점심",**{"from":"12:00","to":"13:00"})
    d["stops"][0].update(fixed_time="12:00")
    d["stops"][0]["place"].update(name_ko="검증용 점심",activities=["식사"],category="음식점")
    pool[0].activities=["카페"]
    pool[0].name_ko="검증용 카페"


def test_lunch_anchor_delay_and_preview_are_not_dwell_or_cancel(db,monkeypatch):
    _,source,_,_=setup(monkeypatch,change=lunch_cafe)
    plan=saved(db,source)
    old,first=turn(db,plan,"둘째 날 점심 먹고 카페 하나 더 넣어 줘",dialog="delayed",turn=1)
    _,second=turn(db,plan,"저녁 예약은 그대로",first,dialog="delayed",turn=2)
    _,third=turn(db,plan,"점심 직후 말고 30분쯤 지나서",second,dialog="delayed",turn=3)
    _,fourth=turn(db,plan,"제안만 볼게. 저장은 하지 마",third,dialog="delayed",turn=4)
    for v in [first,second,third,fourth]:
        assert v["action"]=="add" and v["context"]["activity"]=="카페"
        assert v["context"]["after"]=="a" and v["context"]["minutes"]==0
        assert v["course"]["stop_ids"]==["p","a","m","b"] and not v["context"]["through"]
    assert first["when"]==second["when"]=="13:08–14:03"
    assert third["when"]==fourth["when"]=="13:30–14:25"
    assert fourth["context"]["delay"]==30 and fourth["context"]["dinner"]
    assert third["course"]==fourth["course"] and fourth["token"]
    _,cancel=turn(db,plan,"이번 제안은 취소해 줘",fourth,dialog="delayed",turn=5)
    assert cancel["ask"]=="cancel" and not cancel["context"]["offer"]
    with pytest.raises(HTTPException) as error:
        edit.handle(db,1,old.model_copy(update={"confirm":first["token"]}))
    assert error.value.status_code==409 and plans.owned(db,1,plan["id"])==plan


def test_actual_lunch_is_a_new_meal_not_an_anchor(monkeypatch):
    def morning(source,facts,pool):
        d=source["days"][0]
        d["slots"][0].update(**{"from":"10:30","to":"11:30"})
        d["stops"][0].update(fixed_time="10:30")
    meal,=dialogue(monkeypatch,"점심도 하나 넣어 줘",change=morning)
    assert meal["action"]=="add" and meal["context"]["activity"]=="식사"
    assert meal["context"]["period"]=="점심" and not meal["context"]["after"]


def test_companion_walking_keeps_step_free(monkeypatch):
    replies=dialogue(monkeypatch,"어머니가 계단 이용이 어려우셔","걷는 건 괜찮아","그 조건으로 전시를 보고 싶어")
    assert all(x["context"]["access"] and x["context"]["companion"] and not x.get("action") for x in replies)
    assert replies[-1]["context"]["walking_ok"] and replies[-1]["context"]["activity"]=="전시"
    assert "확인할 수 없" in replies[-1]["message"] and "엘리베이터" in replies[-1]["message"]


@pytest.mark.parametrize(("amount","expected"),[("",0),(" 예산은 2만 원",20000)])
def test_exhibition_media_and_budget(monkeypatch,amount,expected):
    first,second,third=dialogue(monkeypatch,"일요일 오후에 사진전 한 시간 보고 싶어"+amount,
                               "사진전 말고 조각전","시간이랑 예산은 아까대로",change=weekend)
    assert [v["context"]["art"] for v in (first,second,third)]==["사진","조각","조각"]
    for v in (first,second,third):
        ctx=v["context"]
        assert (ctx["day"],ctx["period"],ctx["minutes"],ctx["budget"])==(2,"오후",60,expected)
        assert "action" not in v
    assert ("20,000원" in third["message"])==bool(expected)


def test_interval_with_two_fixed_boundaries(monkeypatch):
    def convenience(source,facts,pool):
        pool[0].activities=["편의점"]
        pool[0].name_ko="검증용 편의점"
        pool[0].duration_minutes=20
    views=dialogue(monkeypatch,"산책이 끝나고 저녁 먹기 전 사이에 편의점 갈 틈이 있니?",
                   "20분쯤이면 돼","다른 날까지 옮길 생각은 없어",change=convenience)
    for view in views:
        assert view["action"]=="add" and view["course"]["stop_ids"]==["a","m","b"]
        assert view["context"]["after"]=="a" and view["context"]["before"]=="b"
        assert view["interval"]==dict(begin="16:30",end="18:00",incoming=8,outgoing=10,stay=20,buffer=10,wait=0)
    assert views[-1]["context"]["only_day"] and views[-1]["context"]["minutes"]==20


def test_missing_lunch_following_day(db,case):
    plan=saved(db,case)
    _,a=turn(db,plan,"둘째 날 식사 장소를 확인하고 싶어")
    _,b=turn(db,plan,"거기 말고 다음 날 점심은?",a)
    _,c=turn(db,plan,"마지막 날 식당은 꼭 지켜 줘",b)
    assert "시험 b" in a["message"] and "시험 d" in a["message"]
    assert b["context"]["day"]==3 and "없어요" in b["message"] and not b["context"]["reference"]
    assert c["context"]["day"]==3 and all(not v.get("token") and not v["context"]["through"] for v in (a,b,c))
    assert plans.owned(db,1,plan["id"])==plan


def test_smile_then_first_visit_and_denial(db,case):
    plan=saved(db,case)
    _,a=turn(db,plan,"잠깐 웃는 모습 볼래")
    _,b=turn(db,plan,"우리 둘째 날엔 어디부터 가는지 알려 줘",a)
    _,c=turn(db,plan,"아직 다녀오진 않았어",b)
    assert a["expression"]=="bright" and b["context"]["reference"]=="b"
    assert c["context"]["reference"]=="b" and not c["context"]["through"]
    assert all(not v.get("token") for v in (a,b,c))
    assert plans.owned(db,1,plan["id"])==plan


def test_preserve_and_add_are_simultaneous(monkeypatch):
    a,b,c=dialogue(monkeypatch,"벽화거리는 남겨 놓고 고깃집 한 곳 더 들를 수 있을까?",
                   "저녁 시간은 바뀌면 안 되거든","그럼 좀 이따 결정할게. 이번 제안은 취소해 줘")
    assert a["action"]==b["action"]=="add" and a["when"]==b["when"]
    assert a["course"]==b["course"] and b["course"]["stop_ids"]==["a","m","b"]
    assert b["context"]["dinner"] and c["ask"]=="cancel" and not c.get("action")


# 최초 판독을 완료한 뒤 표현을 일반화한 공개 개발 대조군. 미공개 결과와 합산하지 않는다.
def test_relative_meal_ordinal_and_revised_activity(monkeypatch):
    a,b,c=dialogue(monkeypatch,"둘째 날 첫 번째 식사 끝난 뒤 카페를 추가해 줘","커피 말고 쇼핑하자",
                   "비 맞지 않게 실내로 부탁해",change=lunch_cafe)
    assert a["action"]=="add" and a["context"]["after"]=="a"
    assert all(v["context"]["activity"]=="쇼핑" and v["context"]["after"]=="a" for v in [b,c])
    assert c["context"]["require_indoor"] and not c.get("action")


def test_meal_reference_reversed_without_naming_meal(monkeypatch):
    a,b,c=dialogue(monkeypatch,"저녁 먹기 전에 고깃집 추가해 줘","아니 먹고 난 다음이야","밤 9시 반까지")
    assert a["action"]=="add" and a["context"]["before"]=="b"
    for view in [b,c]:
        assert view["context"]["after"]=="b" and not view["context"]["before"]
        assert not view.get("action")
    assert c["context"]["latest_end"]==1290


def test_indoor_seating_for_companion(monkeypatch):
    a,b,c=dialogue(monkeypatch,"동생이 좀 지쳤나 봐","안에 들어가 앉을 곳이 필요해","실내 카페 하나 추가해 줘")
    assert a["context"]["companion"] and "같이 가는 분" in a["message"]
    assert b["context"]["seat"] and c["context"]["seat"] and c["context"]["require_indoor"]
    assert c["context"]["activity"]=="카페" and "좌석" in c["message"]
    assert all(not v.get("action") for v in [a,b,c])


def test_navigation_address_and_not_visited(monkeypatch):
    def address(source,facts,pool):
        weekend(source,facts,pool)
        source["days"][1]["stops"][0]["place"]["address"]="검증 지점 주소"
    a,b,c=dialogue(monkeypatch,"마지막 날 맨 처음 가는 곳이 어디야?","그곳 주소를 내비에 넣고 싶어",
                   "아직 못 갔어",change=address)
    assert a["context"]["reference"]=="a" and "검증 지점 주소" in b["message"]
    assert not c["context"]["through"] and all(not v.get("action") for v in [a,b,c])


def test_first_displayed_hotel_and_late_desk_question(db,stay):
    plan=saved(db,stay)
    _,a=turn(db,plan,PHOTO)
    _,b=turn(db,plan,"동네가 달라도 확인해 주세요",a)
    _,c=turn(db,plan,"맨 위에 뜬 호텔은 빈방이 얼마 남았어요?",b)
    _,d=turn(db,plan,"거기는 밤새 데스크에 사람이 있어요?",c)
    assert b["context"]["wide"] and not b["hotels"]
    assert b["context"]["hotel_ids"]==[item["id"] for item in a["hotels"]]
    assert c["context"]["selected"]==a["hotels"][0]["id"]
    assert "프런트" in d["message"] and not d.get("hotels")
    assert all(not v.get("token") for v in [a,b,c,d])


def test_exclude_one_side_of_a_meal(monkeypatch):
    a,b,c=dialogue(monkeypatch,"고깃집 한 곳 더 넣어 줘","저녁 이후에는 추가하지 마세요","저녁 직후엔 넣지 마")
    assert a.get("action")==b.get("action")=="add" and b["context"]["before"]=="b"
    assert not b["context"]["after"] and b["course"]["stop_ids"]==["a","m","b"]
    assert c["ask"]=="clarify" and not c.get("token")


def test_booking_refusal_after_photo(db,stay):
    plan=saved(db,stay)
    _,a=turn(db,plan,PHOTO)
    _,b=turn(db,plan,"보고 바로 예약하지는 말아 주세요",a)
    assert "예약은 하지 않아요" in b["message"] and b["ask"]=="info"
    assert not b.get("token") and not b["context"]["through"]


def test_one_meal_complete_does_not_finish_other_stops(db,case):
    plan=saved(db,case)
    _,a=turn(db,plan,"둘째 날 첫 번째 식당에 이미 다녀왔어요")
    _,b=turn(db,plan,"산책은 아직 남아 있어요",a)
    assert a["context"]["reference"]=="b" and b["context"]["reference"]=="c"
    assert "시험 b" in a["message"] and "시험 c" in b["message"]
    assert all(v["context"]["protected"]==["b"] and not v["context"]["through"] and not v.get("token") for v in (a,b))
    assert plans.owned(db,1,plan["id"])==plan
