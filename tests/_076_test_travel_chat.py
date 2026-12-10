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
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date="2026-12-17",end_date="2026-12-18",
                        text="첫날은 춤추고 둘째 날은 전시를 보고 싶어"),None))
    assert result["status"] == "clarify" and not result["retrieval"] and not result["options"]
    assert "하루씩" in result["message"]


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
        return {"status":"ok","options":[part("demo",request.date,.5)],"retrieval":[]}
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
        plan=member.post("/api/plans",json=choice).json()
        assert member.patch("/api/plans/"+plan["id"]+"/style",json={"style":"J"}).json()["course"]==plan["course"]
        with database() as conn:
            assert secret not in conn.execute("SELECT course_json FROM travel_plans").fetchone()[0]
