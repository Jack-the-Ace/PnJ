"""분리된 DB와 작은 코스 응답으로 대화 입력·기간·공통 계획·권한의 경계를 확인한다.

[수업 기반] 08/02 langgraph_conditional_edge.py 95~127행 경로 분기. 실제 MCP와 브라우저의
검증은 075와 10차 보고서에 별도로 기록한다. 여기서는 시간·예산 조건을 고립해 비교한다.
"""
import asyncio
import json
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend import _073_travel_chat as chat
from backend._001_database import database
from backend._004_main import app


@pytest.mark.parametrize("first,last", [("2026-12-19",None), (None,"2026-12-19"),
                                        ("2026-12-19","2026-12-18"), ("2026-02-30","2026-03-01")])
def test_reject_invalid_calendar(first,last):
    with pytest.raises(ValidationError):
        chat.StyleTurn(start_date=first,end_date=last)


def test_optional_and_corrected_period():
    turn = chat.StyleTurn(start_date="2026-12-12", end_date="2026-12-13")
    assert chat.period(turn)[0] == ["2026-12-12","2026-12-13"]
    assert chat.period(turn.model_copy(update={"text":"2026-12-19부터 2026-12-21까지 전시"}))[0] == [
        "2026-12-19","2026-12-20","2026-12-21"]
    assert chat.period(turn.model_copy(update={"text":"12월 19일부터 20일까지"}))[0] == ["2026-12-19","2026-12-20"]
    assert chat.period(turn.model_copy(update={"text":"당일로 변경"}))[0] == ["2026-12-12"]
    assert chat.period(chat.StyleTurn(text="내일 산책하고 싶어"))[0] == [(datetime.now(chat.KST).date()+timedelta(days=1)).isoformat()]
    assert chat.period(chat.StyleTurn(text="오늘은 피곤하지만 내일 전시를 보고 싶어"))[0] == [(datetime.now(chat.KST).date()+timedelta(days=1)).isoformat()]
    assert chat.period(turn.model_copy(update={"text":"여행 날짜는 아직 미정이야"}))[:2] == ([None], "")
    dates, style, _ = chat.period(chat.StyleTurn(text="오늘은 너무 피곤해서 실내에서 쉬고 싶어"))
    assert dates == [None] and "오늘" not in style and "피곤" in style
    assert chat.period(chat.StyleTurn())[0] == [None]
    assert chat.period(chat.StyleTurn(text="1박 2일"))[0] == [None,None]
    assert chat.period(chat.StyleTurn(mood=chat.mood_turn("이틀 여행 가고 싶어")["state"]))[0] == [None,None]
    assert chat.period(chat.StyleTurn(text="4일 동안"))[0] == []


def test_merge_mood_lodging_budget_and_latest_district():
    mood = chat.mood_turn("오늘 피곤해. 관악구에서 산책하고 싶어. 예산은 2만원 이하.")["state"]
    assert mood.district == "관악구"
    result = chat.merge_turns({"turn": chat.StyleTurn(mood=mood,text="지금은 설레. 숙소는 강남구에 있고 종로구에서 전시를 보고 싶어. 예산은 3만원 이하.")})
    assert result["status"] == "ready" and result["mind"]["emotions"] == ["설렘"]
    assert result["budget"] == 30000 and result["dates"] == [None]
    assert result["district"] is None and "강남구" not in result["text"] and "종로구" in result["text"]
    assert any("숙소 지역은 강남구" in n for n in result["notes"])
    assert result["previous"].context.time == []
    clear = chat.merge_turns({"turn":chat.StyleTurn(mood=mood,text="예산은 아직 미정")})
    assert clear["budget"] is None
    for value in ("0원 미만", "20000만원 이하"):
        assert chat.merge_turns({"turn":chat.StyleTurn(text=f"예산은 {value}로 잡고 싶어")})["status"] == "clarify"
    avoidance = chat.mood_turn("피곤해. 관악구는 피하고 싶어.")["state"]
    assert avoidance.avoided_districts == ["관악구"]
    stage = chat.merge_turns({"turn":chat.StyleTurn(mood=avoidance,text="전시를 보고 싶어")})
    parsed = chat.ranking.prepare_request({"request":chat.courses.CourseRequest(text=stage["text"],previous=stage["previous"]),
                                          "earlier_turn":stage["earlier_turn"]})
    assert "관악구" in parsed["filters"].avoided
    new_area = chat.merge_turns({"turn":chat.StyleTurn(mood=avoidance,text="관악구로 바꿀게. 산책하고 싶어")})
    assert not new_area["earlier_turn"]["avoided_districts"]
    long_style = "긴 " * 495 + "전시를 보고 싶어."
    assert len(long_style) == 1000
    current = chat.merge_turns({"turn":chat.StyleTurn(mood=chat.mood_turn("활기차")["state"],text=long_style)})
    assert current["earlier_turn"]["energetic"] and current["text"] == long_style


def test_no_wish_and_meals():
    intro = chat.mood_turn("조금 설레면서도 피곤해")
    assert set(intro["state"].emotions) == {"피로","설렘"} and intro["method"] == "rules-v1"
    assert chat.merge_turns({"turn":chat.StyleTurn(text="아직 여행 스타일은 잘 모르겠어")})["text"] == ""
    request = chat.merge_turns({"turn":chat.StyleTurn(text="강남구에서 한정식을 먹고 싶어")})
    assert request["names"] and "식사" in request["previous"].desired
    assert chat.merge_turns({"turn":chat.StyleTurn(text="음주 없이 한정식을 먹고 싶어")})["names"]
    assert chat.merge_turns({"turn":chat.StyleTurn(text="알레르기가 있어서 음식을 확인해야 해")})["status"] == "empty"


def test_day_specific_wishes_are_not_silently_reassigned():
    result = chat.merge_turns({"turn": chat.StyleTurn(start_date="2026-12-17",end_date="2026-12-18",
                        text="첫날은 춤추고 둘째 날은 전시를 보고 싶어")})
    assert result["status"] == "ready"
    assert [s["mind"]["desired"] for s in result["segments"]] == [["춤"], ["전시"]]
    outside = chat.merge_turns({"turn":chat.StyleTurn(text="둘째 날은 춤추고 싶어")})
    assert outside["status"] == "clarify"


def test_unscoped_mixed_wishes_share_constraints_without_making_every_day_a_club():
    mood = chat.mood_turn("피곤해. 계단은 피해줘.")["state"]
    turn = chat.StyleTurn(mood=mood, start_date="2026-12-17", end_date="2026-12-19",
                          text="클럽에서 춤추고 싶어. 그리고 박물관에서 전시도 보고 싶어. "
                               "용산구에서 여행할 거야. 미성년자도 입장 가능해야 해. 전체 예산은 3만원 이하.")
    result = chat.merge_turns({"turn": turn})
    assert result["status"] == "ready" and result["budget"] == 30000
    club, museum, free = result["segments"]
    assert free is None
    for segment in (club, museum):
        ranked = chat.ranking.prepare_request({
            "request": chat.courses.CourseRequest(text=segment["text"], previous=segment["previous"]),
            "earlier_turn": segment["earlier_turn"],
        })
        assert ranked["filters"].district == "용산구" and "미성년 입장" in ranked["filters"].required
        assert "계단" in ranked["filters"].avoided and "피로" in ranked["mind"].emotions
        assert segment["budget"] == 30000
        if segment is club:
            assert "클럽" in ranked["core_activities"] and "전시" not in ranked["mind"].desired
        else:
            assert not ranked["core_activities"] and "전시" in ranked["mind"].desired
    for text in ("술을 마시며 춤추고 사람들과 어울리고 싶어.", "술을 마시고 싶어. 그리고 춤추고 싶어."):
        combined = chat.merge_turns({"turn": turn.model_copy(update={"text": text})})
        assert combined["flexible"] and "segments" not in combined
    for text in ("클럽에서 춤추고 싶어. 같은 날 박물관에서 전시도 보고 싶어.",
                 "클럽에서 춤추고 싶어. 스카이다이빙도 하고 싶어.",
                 "클럽에서 춤추고 싶어. 박물관에서 전시도 보고 싶어. 스카이다이빙도 하고 싶어."):
        assert chat.merge_turns({"turn": turn.model_copy(update={"text": text})})["status"] == "clarify"
    repeated = chat.merge_turns({"turn": turn.model_copy(update={"text": "매일 " + turn.text})})
    assert not repeated["flexible"] and "segments" not in repeated


def part(ident, day, score, price=1000):
    """의미 점수와 확인된 기본료를 따로 입력해 집계가 서로 간섭하지 않는지 본다."""
    place = {"id":ident, "name_ko":"검증 시설 "+ident}
    one = {"day_index":1,"date":day,"stops":[{"place":place,"role":"anchor"}],"cost":{"known_won":price,"unknown_count":0}}
    return {"kind":"single_place","stop_ids":[ident],"date":day,"days":[one],"concept":place["name_ko"],
            "fixed":[],"checks":[],"reasons":[],"cost":one["cost"],"personalization":{
                "priority":[0,0,-1],"score":score,"components":{"activity":{"contribution":score}},
                "profile_reason":"격리 프로필","mood_reason":"격리 기분"}}


def test_select_only_complete_distinct_courses_within_total_budget():
    first = [part("A","2026-12-12",.9),part("B","2026-12-12",.7)]
    second = [part("A","2026-12-13",.9),part("C","2026-12-13",.8),part("D","2026-12-13",.6,4000)]
    chosen = chat.select_trips({"daily":[first,second],"budget":2000})["options"]
    assert len(chosen)==3 and chosen[0]["stop_ids"]==["A","C"] and chosen[0]["rank"]==1
    assert chosen[0]["personalization"]["score"] == pytest.approx(.85)
    assert all(c["cost"]["known_won"]==2000 and len(set(c["stop_ids"]))==2 for c in chosen)
    assert [d["day_index"] for d in chosen[0]["days"]]==[1,2]
    assert not chat.select_trips({"daily":[first,second],"budget":1500})["options"]
    assert not chat.select_trips({"daily":[[first[0]],[second[0]]],"budget":None})["options"]


def test_trip_budget_at_end_applies_to_all_days_and_total():
    dates = ["2026-12-17", "2026-12-18"]
    request = chat.StyleTurn(start_date=dates[0], end_date=dates[1],
                             text="첫날은 춤추고 둘째 날은 전시를 보고 싶어. 전체 예산은 3만원 이하")
    state = chat.merge_turns({"turn": request})
    assert state["budget"] == 30000 and [s["budget"] for s in state["segments"]] == [30000, 30000]
    state["daily"] = [[part("A", dates[0], .8, 20000)], [part("B", dates[1], .8, 15000)]]
    assert not chat.select_trips(state)["options"]
    state["daily"][1] = [part("B", dates[1], .8, 10000)]
    assert chat.select_trips(state)["options"][0]["cost"]["known_won"] == 30000
    local = chat.merge_turns({"turn":request.model_copy(update={"text":"첫날은 춤추고 둘째 날은 예산 3만원 이하로 전시를 보고 싶어"})})
    assert local["budget"] is None and [s["budget"] for s in local["segments"]] == [None,30000]


def test_all_course_ranks_follow_fit_and_missing_days_have_no_score_penalty():
    first = [part("A", "2026-12-12", .90), part("B", "2026-12-12", .89), part("C", "2026-12-12", .88)]
    first[2]["personalization"]["priority"] = [0, 0, -3]
    unknown = part("X", "2026-12-13", 0)
    unknown["personalization"]["score"] = None
    chosen = chat.select_trips({"daily": [first, [unknown]], "budget": None})["options"]
    assert [p["stop_ids"][0] for p in chosen] == ["A", "B", "C"]
    assert [p["personalization"]["score"] for p in chosen] == [.90, .89, .88]


def test_latest_frequency_and_free_day_keep_requested_period():
    dates = ["2026-12-17", "2026-12-18"]
    mood = chat.mood_turn("매일 전시를 보고 싶어")["state"]
    request = chat.StyleTurn(start_date=dates[0], end_date=dates[1], mood=mood, text="매일 말고 한 번만")
    state = chat.merge_turns({"turn": request})
    assert state["flexible"] and state["mind"]["desired"] == ["전시"]
    assert not chat.merge_turns({"turn": request.model_copy(update={"text":"한 번만 말고 매일"})})["flexible"]
    state["daily"] = [[], [part("B", dates[1], .8)]]
    choice = chat.select_trips(state)["options"][0]
    assert choice["stop_ids"] == ["B"] and [day["date"] for day in choice["days"]] == dates
    assert choice["days"][0]["free_day"] and not choice["days"][0]["stops"]


def test_extra_trips_preserve_budget_period_and_keep_all_stops_separate():
    dates = ["2026-12-11", "2026-12-12"]
    main = [part(x, dates[0], .95) for x in "ABC"]
    other = {**part("D", dates[0], .56), "match_kind": "nearby", "match_reason": "음악을 들을 수 있어요."}
    discover = {**part("E", dates[0], .4), "match_kind": "discovery", "match_reason": "예술 관심을 반영했어요."}
    expensive = {**part("F", dates[0], 1, 30000), "match_kind": "discovery"}
    state = {"daily": [main[::-1], [None]], "dates": dates, "budget": 10000,
             "daily_extras": [{"related": [main[0], other], "discovery": [other, discover, expensive]}, {}]}
    result = chat.select_trips(state)
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["B"], ["C"]]
    assert [(name, c["stop_ids"], c["days"][1]["free_day"]) for name in ("related","discovery")
            for c in result[name]] == [("related", ["D"], True), ("discovery", ["E"], True)]


def test_similarity_only_fills_missing_trips_and_keeps_its_real_score():
    day = "2026-12-15"
    direct = [part(key, day, score) for key, score in (("A", .9), ("B", .7), ("C", .6))]
    adjacent = {**part("D", day, .8), "match_kind": "nearby"}
    result = chat.select_trips({"budget": None, "daily": [[adjacent, *direct]]})
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["B"], ["C"]]
    result = chat.select_trips({"budget": None, "daily": [[adjacent, *direct[:2]]]})
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["D"], ["B"]]
    assert [c["personalization"]["score"] for c in result["options"]] == [.9, .8, .7]


def test_budget_shortage_searches_beyond_first_nine_anchors_and_past_dates_stop(monkeypatch):
    calls = []
    async def daily(request, profile, *, candidate_limit, **kwargs):
        calls.append(candidate_limit)
        places = [part(f"{request.date}_{i}", request.date, .90, 9000) for i in range(9)]
        if candidate_limit > 9:
            places += [part(f"{request.date}_9", request.date, .7, 1000)]
        return {"status": "ok", "options": places, "retrieval": [],
                "remaining_by_kind": {"direct": int(candidate_limit == 9)}, "remaining_best_fit": {"direct": .7}}
    monkeypatch.setattr(chat.courses, "propose", daily)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    future = (datetime.now(chat.KST).date() + timedelta(days=10))
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date=future.isoformat(), end_date=(future+timedelta(days=1)).isoformat(),
                                                       text="매일 전시를 보고 싶어. 전체 예산은 1만원 이하."), {}))
    assert calls == [9, 9, 10, 10] and len(result["options"]) == 3
    assert all(course["cost"]["known_won"] <= 10000 for course in result["options"])
    past = asyncio.run(chat.recommend(chat.StyleTurn(start_date="2000-01-01", end_date="2000-01-01"), {}))
    assert past["status"] == "unsupported" and len(calls) == 4


def test_unsupported_and_failed_mcp_never_return_partial_trip(monkeypatch):
    calls=[]
    async def daily(request, profile, **kwargs):
        calls.append(request.date)
        if len(calls)==2:
            return {"options":[],"status":"unavailable","message":"MCP 연결 실패","retrieval":[]}
        return {"options":[part("A", request.date,.8)],"status":"ok","retrieval":[]}
    monkeypatch.setattr(chat.courses,"propose",daily)
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date="2026-12-12",end_date="2026-12-13"),None))
    assert result["status"]=="unavailable" and result["options"]==[] and "2일차" in result["message"]
    calls.clear()
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date="2026-12-12",end_date="2026-12-16"),None))
    assert result["status"]=="unsupported" and not calls


def test_conversation_server_ownership_and_raw_boundaries(tmp_path,monkeypatch):
    monkeypatch.setenv("PNJ_DB_PATH",str(tmp_path/"trial.sqlite3"))
    monkeypatch.setenv("PNJ_COOKIE_SECURE","false")
    received=[]
    async def daily(request, profile, **kwargs):
        received.append((request.text,profile))
        extra = {**part("extra", request.date, .2), "match_kind": "discovery"}
        return {"status":"ok","options":[part("demo",request.date,.5)],"discovery":[extra],"retrieval":[]}
    monkeypatch.setattr(chat.courses,"propose",daily)
    origin = {"Origin":"http://localhost:5173"}
    with TestClient(app,headers=origin) as member, TestClient(app,headers=origin) as stranger:
        assert member.post("/api/travel/recommend",json={}).status_code==401
        for i,client in enumerate((member,stranger)):
            password="phase10-test-only"
            assert client.post("/api/register",json={"email":f"travel-{i}@example.com","nickname":"격리",
                               "password":password,"password_confirm":password}).status_code==201
        secret="원문표식-테스트전용"
        m=member.post("/api/travel/mood",json={"text":secret+" 피곤해"}).json()
        assert "피로" in m["state"]["emotions"] and secret not in json.dumps(m,ensure_ascii=False)
        for site in ("https://example.org","null"):
            assert member.post("/api/travel/recommend",json={},headers={"Origin":site}).status_code==403
        for field in ("profile","owner_id"):
            assert member.post("/api/travel/recommend",json={field:1}).status_code==422
        r=member.post("/api/travel/recommend",json={"mood":m["state"],"text":secret+" 전시를 보고 싶어"}).json()
        assert len(received)==1 and received[0][1] is None and secret not in json.dumps(r,ensure_ascii=False)
        choice={"option_id":r["options"][0]["option_id"],"style":"P&J"}
        assert stranger.post("/api/plans",json=choice).status_code==404
        addition = {"option_id": r["discovery"][0]["option_id"], "style": "P"}
        assert stranger.post("/api/plans", json=addition).status_code == 404
        assert member.post("/api/plans", json=addition).json()["course"]["stop_ids"] == ["extra"]
        plan=member.post("/api/plans",json=choice).json()
        assert member.patch("/api/plans/"+plan["id"]+"/style",json={"style":"J"}).json()["course"]==plan["course"]
        with database() as conn:
            assert secret not in conn.execute("SELECT course_json FROM travel_plans").fetchone()[0]
