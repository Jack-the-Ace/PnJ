"""실사용 다일 요청 → 날짜·핵심 방문·휴식·숙박 구분, 실제 공개 자료와 대체 경로의 회귀 검사.

[수업 기반] 01_Python/01_basic.py 69~83행 사전과 집합, 08/02 langgraph_conditional_edge.py
94~110행 분기, 09/01 github_mcp_client.py 84~98행의 도구 응답 확인.
[PnJ 적용] 추천 경계에서 날짜만 고정하고 실제 stdio MCP를 쓴다. 날씨·신규 수집은 호출하지 않는다.
"""
import asyncio
from datetime import datetime, date
import pytest
from backend import _073_travel_chat as chat
from backend import _241_daily_itinerary as daily


class ReviewDate(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 18, 12, tzinfo=chat.KST).astimezone(tz)


@pytest.fixture(autouse=True)
def isolated(monkeypatch,tmp_path):
    monkeypatch.setenv("PNJ_DB_PATH",str(tmp_path/"travel.sqlite3"))
    monkeypatch.setenv("PNJ_WEATHER_ENABLED","0")
    monkeypatch.setattr(chat,"datetime",ReviewDate)


def request(text, count=3, *updates, feeling="설레요"):
    return chat.StyleTurn(mood=chat.mood_turn(feeling)["state"], text=text,
                          start_date="2026-12-24", end_date=f"2026-12-{23+count}", refinements=list(updates))


@pytest.mark.parametrize("text,count,free",[
    ("가볍게 산책할래. 둘째 날은 비워 줘",3,[2]),
    ("넷째 날은 자유 일정으로 해줘",4,[4]),
    ("6일차 일정 없이",7,[6]),
    ("둘째 날은 비워 두지 말고 카페로",3,[]),
    ("자유롭게 공원을 걷고 싶어",3,[]),
])
def test_only_explicit_days_are_free(text,count,free):
    assert daily.boundaries(text,count)[1]["free"]==free


@pytest.mark.parametrize("text,arrival,departure",[
    ("첫날 오후 5시 도착. 마지막 날 오후 2시 출발",1020,840),
    ("18:30에 서울에 도착하고 13:05에 귀가",1110,785),
    ("오전 10시 반 도착",630,None),
])
def test_travel_clock(text,arrival,departure):
    assert daily.boundaries(text,3)[1]==dict(free=[],arrive=arrival,leave=departure)


@pytest.mark.parametrize("text",["25시 도착","11:86 출발","19시 도착 11시 출발"])
def test_invalid_clock(text):
    with pytest.raises(chat.refinement.Clarification):
        daily.boundaries(text,1)


def test_overnight_span_does_not_erase_trip():
    turn=request("밤 늦게 술 마시고 춤추고 근처 호텔에서 1박 하고 싶어")
    state=chat.merge_turns({"turn":turn})
    assert state["after_night"] and state["lodging"]=="호텔"
    assert len(state["dates"])==chat.requested_calendar(turn)["days"]==3
    assert set(state["mind"]["desired"]) >= {"춤","음주"}
    assert len(chat.period(request("이번엔 1박 2일로 변경"))[0])==2


def test_edit_free_day_again():
    turn=request("산책하고 싶어",3,"둘째 날을 비워줘","둘째 날은 카페로 바꿔 줘")
    state=chat.merge_turns({"turn":turn})
    assert not state["bounds"]["free"]
    assert "카페" in state["segments"][1]["mind"]["desired"]
    assert "산책" in state["segments"][0]["mind"]["desired"]


@pytest.mark.parametrize("length",[1,2,3,4,7])
def test_day_count_through_real_tools(length):
    reply=asyncio.run(chat.recommend(request("산책하고 싶어",length),None))
    assert reply["status"]=="ok" and reply["options"]
    for option in reply["options"]:
        assert len(option["days"])==length
        assert len(option["stop_ids"])==len(set(option["stop_ids"]))
        for day in option["days"]:
            assert not day.get("free_day")
            if length==1:
                continue
            slots=day["slots"]
            assert day["stops"] or any(slot["status"]=="missing" for slot in slots)
            visits=[s for s in slots if s["status"]=="visit"]
            assert [s["id"] for s in visits]==[s["place"]["id"] for s in day["stops"]]
            assert all((a["end_date"],a["to"]) <= (b["start_date"],b["from"]) for a,b in zip(visits,visits[1:]))


def test_one_day_visit_with_overnight_needs_decision():
    reply=asyncio.run(chat.recommend(request("밤늦게까지 춤추고 근처 호텔 숙박",1),None))
    assert not reply["options"] and "퇴실" in reply["message"]


def test_calendar_and_hours_are_separate():
    place=chat.catalog.read_places(chat.catalog.RECOMMENDATION_CATALOG)[0].model_copy(
        update={"hours":"22:00~03:00","closed":"공휴일","opening_windows":[]})
    assert daily.opportunity(place,{},date(2026,12,24),1320,150,1620)==(1320,True)
    assert not daily.opportunity(place,{},date(2026,12,25),1320,150,1620)
    assert not daily.opportunity(place,{},date(2026,12,24),1320,150,1440)
    assert daily.opportunity(place.model_copy(update={"hours":None}),{},None,600,60,1200)==(600,False)


def test_missing_and_recovery_are_not_wishes():
    day={"day_index":2,"date":"2026-12-25","stops":[],"allocation":"incomplete"}
    pool=dict(catalog=[],single=False,rest=False,no_rest=False)
    assert daily.plan_day(day,3,pool,([],[],[],[]),None,set(),0,True,dict(arrive=None,leave=None))
    assert not day["free_day"] and not day["stops"]
    assert {"rest","missing"} <= {s["status"] for s in day["slots"]}
    rows=list(chat.evidence.tourism_rows({"days":[day]},{"mind":{}}))
    assert rows and all(x["status"]=="check" for x in rows)


def test_a_single_pause_is_not_permission_to_add_outings():
    assert chat.mood_turn("오늘은 한 곳에서 오래 쉬고 싶어")["state"].purpose.single
    assert not chat.mood_turn("한 곳만 말고 여러 장소에 가고 싶어")["state"].purpose.single


def test_partial_break_never_drops_the_afternoon():
    with pytest.raises(chat.refinement.Clarification):
        daily.boundaries("둘째 날은 오전만 비워 두고 오후엔 전시",3)


def test_tour_with_unknown_end_has_no_made_up_duration():
    tour=chat.catalog.read_places(chat.catalog.RECOMMENDATION_CATALOG)[0].model_copy(
        update={"meeting_start":"20:00","last_join":"20:20","duration_minutes":None})
    assert daily.opportunity(tour,{},None,1200,60,1550) is None
    assert daily.opportunity(tour.model_copy(update={"duration_minutes":60}),{},None,1230,60,1550) is None


def test_personal_no_drink_is_kept_on_supporting_days():
    reply=asyncio.run(chat.recommend(request("술 없이 음악과 춤을 즐기고 싶어",2),None))
    assert reply["options"] and "음주" in reply["state"]["avoided"]
    for option in reply["options"]:
        for day in option["days"]:
            for stop in day["stops"]:
                assert "음주 없는 활동" in stop["place"]["activities"]
            if not day["stops"]:
                assert not day["free_day"] and day["allocation"]=="incomplete"
                assert any("술 없이" in slot.get("reason","") for slot in day["slots"])


# [12차-11] 비공개 원문을 복사하지 않고 검수한 구조와 반대 조건을 합성 문장으로 보존한다.
REQUEST = ("첫째 날 밤에 술 마시고 춤춘 뒤 근처 호텔에서 하루 묵고 싶어. "
           "이튿날에는 오후 1시까지 자고 세 시쯤부터 주변 맛집과 산책. "
           "마지막 날은 아침 조깅, 체크아웃, 점심, 기념품 쇼핑 후 귀가. "
           "둘째 날은 날씨 무관. 셋째 날 비나 눈은 피하고 싶어. 3일차에 비나 눈이 내린다면 알려줘.")


@pytest.mark.parametrize("label",["첫날","첫째날","1일차","24일"])
def test_merge_repeated_date_conditions(label):
    turn = request(REQUEST.replace("첫째 날",label))
    state = chat.merge_turns({"turn":turn})
    days = state["bounds"]["request_days"]
    assert len(days)==3 and days[2]["sleep_until"]=="13:00" and days[2]["start_after"]=="15:00"
    assert days[2]["tasks"]==["식사","산책"]
    assert days[3]["tasks"]==["조깅","체크아웃","점심","기념품","귀가"]
    assert days[2]["weather"]=={"avoid":[],"notify":[]}
    assert set(days[3]["weather"]["avoid"])==set(days[3]["weather"]["notify"])=={"비","눈"}


def test_day_requests_without_nightlife_or_hotel():
    turn = request("첫날엔 전시를 관람하고 싶어. 이튿날에는 오후 네 시부터 카페, 마지막 날엔 점심과 쇼핑. 둘째날에 비 소식 알려줘")
    state = chat.merge_turns({"turn":turn})
    days = state["bounds"]["request_days"]
    assert days[2]["start_after"]=="16:00"
    assert days[2]["weather"]==dict(avoid=[],notify=["비"])
    assert days[2]["tasks"]==["카페"] and not state.get("after_night")


@pytest.mark.parametrize("text,wishes", [
    ("첫날은 전시 관람, 둘째 날은 쇼핑, 마지막엔 산책하고 싶어요.", ["전시", "쇼핑", "산책"]),
    ("첫째 날에는 독서하고 이튿날엔 걸을래요. 마지막에는 카페를 가고 싶어.", ["독서", "산책", "카페"]),
    ("1일차 산책, 2일차 전시 관람, 3일차 카페, 마지막엔 등산하고 싶어.", ["산책", "전시", "카페", "등산"]),
])
def test_last_clause_after_consecutive_days(text, wishes):
    # 날짜별 희망이 한 날에 합쳐지거나 생략된 서술어 때문에 사라지지 않아야 한다.
    state = chat.merge_turns({"turn": request(text, len(wishes))})
    assert [segment["mind"]["desired"] for segment in state["segments"]] == [[v] for v in wishes]


@pytest.mark.parametrize("length,words,day", [
    (1, "아침은 카페, 마지막엔 산책할래", 0),
    (2, "첫날 점심은 식사, 마지막엔 산책할래", 1),
    (4, "첫날 전시, 둘째 날 점심은 식사, 마지막엔 산책할래", 2),
    (3, "첫날 전시, 둘째 날 점심 먹고 마지막엔 산책할래", 2),
])
def test_last_activity_is_not_necessarily_last_day(length, words, day):
    parts = chat.refinement.day_parts(words, length)
    assert length not in parts and "마지막엔 산책" in parts[day]


def test_negative_last_activity_stays_negative():
    state = chat.merge_turns({"turn": request("첫날 독서, 이튿날 카페, 마지막엔 쇼핑은 싫어요.")})
    last = state["segments"][2]["mind"]
    assert "쇼핑" in last["avoided"] and "쇼핑" not in last["desired"]


def test_day_exclusion_scope():
    turn = request(REQUEST,3,"2일차 산책은 빼고 카페는 절대 제외해 줘","마지막 날 비가 와도 돼. 눈 소식만 알려줘")
    state = chat.merge_turns({"turn":turn})
    days = state["bounds"]["request_days"]
    assert days[2]["tasks"]==["식사"] and "카페" in days[2]["avoid"]
    assert not days[2].get("only") and days[2]["removed"]==["산책"]
    assert days[3]["weather"]==dict(avoid=["눈"],notify=["눈"])
    assert "카페" not in days[3]["avoid"] and "조깅" in days[3]["tasks"]


@pytest.mark.parametrize("update,expected",[("같은 곳","same"),("다른 곳","other"),("일단 장소부터","later"),
                                      ("둘째 밤은 첫날과 같은 호텔에서 잘래","same")])
def test_room_choice_is_not_another_day(update,expected):
    turn = request(REQUEST,3,update)
    prepared,_ = chat.dialog.prepare(turn)
    state = chat.merge_turns({"turn":prepared})
    assert state["bounds"]["stay_choice"]==expected
    assert state["bounds"]["request_days"][2]["start_after"]=="15:00"


def test_late_day_conflict_asks_only_about_out_of_range():
    reply = asyncio.run(chat.recommend(request(REQUEST+" 넷째 날은 전시를 볼래"),None))
    assert not reply["options"] and "4일차" in reply["message"] and "3일" in reply["message"]
    assert reply["end_date"]=="2026-12-26"


@pytest.mark.parametrize("status,types,expected",[
    ("network_error",None,"error"),("outside_forecast",None,"unknown"),
    ("ok",["눈"],"risk"),("ok",["소나기"],"risk"),("ok",[],"checked")])
def test_forecast_applies_on_requested_day_only(status,types,expected):
    state = chat.merge_turns({"turn":request(REQUEST)})
    trial = {"days":[{}, {}, {}]}
    state["options"] = [trial]
    days = trial["days"]
    chat.daily_requests.weather_report(state,[
        {"date":"2026-12-25","status":"ok","precipitation_types":["비"]},
        {"date":"2026-12-26","status":status,"precipitation_types":types}])
    assert "weather" not in days[0] and days[1]["weather"]["status"]=="irrelevant"
    assert days[2]["weather"]["status"]==expected and "2026-12-26" in trial["weather_notice"]
    if expected=="risk":
        assert "실내" in trial["weather_notice"]
    if expected=="checked":
        assert "나머지 시간" in trial["weather_notice"]
        chat.daily_requests.weather_report(state,[dict(date="2026-12-26",status="ok",
                                                      precipitation_types=[],precipitation_hours=24)])
        assert "나머지 시간" not in trial["weather_notice"] and "예보" in trial["weather_notice"]


def test_relieved_is_not_excited():
    result = chat.mood_turn("일하느라 지쳤어. 스트레스를 받았고 우울했지만 지금은 한결 가벼워진 기분이 들어. 엄청 신나 있는 건 아니야.")
    assert "무거" in result["empathy"] and "가벼" in result["empathy"]
    assert not set(result["state"].emotions).intersection({"기쁨","스트레스"})
    assert not chat.spoken.mood_change("많이 지쳤지만 지금 가방이 한결 가벼워진 느낌이 들어")


@pytest.mark.parametrize("retry",["앞서 말한 조건대로 코스 짜줘","여행 추천 안 하고 뭐해?","가능한 장소부터 보여 줘"])
def test_resume_preserves_only_submitted_constraints(retry):
    turn = request(REQUEST,3,"같은 곳",retry)
    replay, info = chat.dialog.prepare(turn)
    assert info["action"]=="resume" and replay.refinements==["같은 곳"]


def test_only_verified_days_survive_missing_core(monkeypatch):
    # 공개 자료에서 식당과 조깅 후보만 남기는 장애 모사. 희소 후보를 앞날의 산책에 소모하지 않는다.
    rows = [p for p in chat.catalog.route_places(daily=True)
            if p.district=="마포구" and ("식사" in p.activities or ("공원" in p.name_ko and "산책" in p.activities))]
    async def unavailable(*args, **kwargs):
        return {"status":"empty","options":[],"retrieval":[],"message":"핵심 장소 후보 없음"}
    async def limited(state):
        return {"failure":None,"places":rows,"calls":[]}
    monkeypatch.setattr(chat.courses,"propose",unavailable)
    monkeypatch.setattr(chat.ranking,"fetch_candidates",limited)
    reply = asyncio.run(chat.recommend(request(REQUEST),None))
    assert reply["reason_code"]=="partial" and len(reply["options"])==3
    assert reply["course_coverage"]["original"]==1 and not reply["options"][0].get("alternative")
    assert all(o["alternative"] and o["stay_unconfirmed"] for o in reply["options"][1:])
    days = reply["options"][0]["days"]
    assert not days[0]["stops"] and not days[0]["free_day"]
    assert any(s["label"]=="식사" and s.get("id") for s in days[1]["slots"])
    assert any(s["label"]=="조깅" and s.get("id") for s in days[2]["slots"])
    assert not reply["stay_question"]

    # 069 원안 보관 → 245 모드 계산 → 소유권을 확인한 저장·재조회까지 누락 상태를 유지한다.
    import sqlite3
    from backend import _069_travel_plans as plans
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO users VALUES (1)")
        plans.create_tables(db)
        for style in ("P","P&J","J"):
            offered = plans.offer(db,1,reply["options"])[0]
            selected = plans.select(db,1,plans.Selection(option_id=offered["option_id"],style=style))
            saved = plans.owned(db,1,selected["id"])["course"]
            assert saved["partial"] and saved["stop_ids"]==offered["stop_ids"]
            assert not saved["days"][0]["stops"] and saved["days"][0]["allocation"]=="incomplete"


def test_actual_direct_stop_and_free_time_survive_style_change():
    # 같은 동네에서 현재 공개 후보를 읽고, 첫 제안의 식당을 다른 날짜에 명시적으로 지정한다.
    from backend import _245_style_schedule as schedule
    original = asyncio.run(chat.recommend(request(REQUEST),None))["options"][0]
    meal = lambda d: next(s["place"] for s in d["stops"] if s["role"]=="meal")
    first,previous = map(meal,original["days"][:2])
    turn = request(REQUEST,3,f"둘째 날 {first['name_ko']}을 추가해 줘",f"둘째 날 {previous['name_ko']}를 제외해 줘",
                   "둘째 날 17~19시는 비워 줘")
    option = asyncio.run(chat.recommend(turn,None))["options"][0]
    for style in ("P","P&J","J","P"):
        result = schedule.build(option,style)
        day = result["days"][1]
        assert first["id"] in [s["place"]["id"] for s in day["stops"]]
        assert previous["id"] not in [s["place"]["id"] for s in day["stops"]]
        assert day["fixed_free"]==[{"from":"17:00","to":"19:00"}]
        assert any(s["status"]=="free" and s["from"]<="17:00" and "19:00"<=s["to"] for s in day["slots"])
        assert day["mode_summary"]["status"]!="conflict"
