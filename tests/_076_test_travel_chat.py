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


def future_dates(count=2):
    """과거 날짜 차단을 우회하지 않고 언제 실행해도 다음 주 이후의 목요일부터 비교한다."""
    today = datetime.now(chat.KST).date()
    first = today + timedelta(days=7 + (3 - today.weekday()) % 7)
    return [(first + timedelta(days=i)).isoformat() for i in range(count)]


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
    assert chat.period(chat.StyleTurn(text="4일 동안"))[0] == [None]*4
    assert chat.period(chat.StyleTurn(text="8일 동안"))[0] == []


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
    first, last = future_dates()
    result = chat.merge_turns({"turn": chat.StyleTurn(start_date=first,end_date=last,
                        text="첫날은 춤추고 둘째 날은 전시를 보고 싶어")})
    assert result["status"] == "ready"
    assert [s["mind"]["desired"] for s in result["segments"]] == [["춤"], ["전시"]]
    outside = chat.merge_turns({"turn":chat.StyleTurn(text="둘째 날은 춤추고 싶어")})
    assert outside["status"] == "clarify"


def test_unscoped_mixed_wishes_share_constraints_without_making_every_day_a_club():
    mood = chat.mood_turn("피곤해. 계단은 피해줘.")["state"]
    first, _, last = future_dates(3)
    turn = chat.StyleTurn(mood=mood, start_date=first, end_date=last,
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


@pytest.mark.parametrize("count",[0,1,2,3],ids=["R01","R02","R03","R04"])
def test_three_routes_preserve_available_ranks(monkeypatch,tmp_path,count):
    """실제 서울 장소의 원안 수만 통제한다. 004→069→245를 거쳐 미리보기·선택·재조회까지 확인한다."""
    from tests._242_test_daily_itinerary import ReviewDate
    from tests._013_test_api import SIGNUP, ORIGIN
    monkeypatch.setattr(chat,"datetime",ReviewDate)
    monkeypatch.setenv("PNJ_DB_PATH",str(tmp_path/"rank.sqlite3"))
    monkeypatch.setenv("PNJ_COOKIE_SECURE","false")
    monkeypatch.setenv("PNJ_WEATHER_ENABLED","0")
    stamp = "2026-12-24"
    places = {p.id:p for p in chat.alternatives.reserved_places()}
    ids = ["kto:130525","kto:130416","kto:2706762"][:count]
    async def controlled(request,profile,**kwargs):
        options = []
        for i,ident in enumerate(ids):
            course,problem = chat.courses.scheduling.build_course(
                {"place":places[ident].model_dump()},[],chat.catalog.course_facts(),
                {"date":stamp,"single_stop":True},chat.MindState(),chat.catalog.SearchFilter())
            assert not problem
            course["personalization"] = {"score":0.0,"priority":[0,0,i],"components":{}}
            options.append(course)
        return {"status":"ok" if options else "empty","options":options,"retrieval":[],"message":"통제된 후보 수"}
    monkeypatch.setattr(chat.courses,"propose",controlled)
    with TestClient(app,headers={"Origin":ORIGIN}) as client:
        member = client.post("/api/register",json=SIGNUP)
        assert member.status_code==201
        client.headers["X-PnJ-Account"] = str(member.json()["user"]["id"])
        result = client.post("/api/travel/recommend",json={
            "text":"서울에서 전시를 보고 싶어요.","start_date":stamp,"end_date":stamp}).json()
        options = result["options"]
        assert result["status"]=="ok" and [c["rank"] for c in options]==[1,2,3]
        assert len({c["option_id"] for c in options})==len({frozenset(c["stop_ids"]) for c in options})==3
        assert [c["stop_ids"] for c in options[:count]]==[[ident] for ident in ids]
        assert all(c["personalization"]["score"]==0.0 for c in options[:count])
        assert result["course_coverage"]["supplements"]==3-count
        assert all(c["alternative"] for c in options[count:])
        assert client.get("/api/plans").json()["plans"]==[]
        for option in options:
            assert option["days"][0]["date"]==stamp and option["stop_ids"]
            choice = {"option_id":option["option_id"],"style":"P&J"}
            saved = client.post("/api/plans",json=choice).json()
            assert saved["course"]["rank"]==option["rank"] and saved["style"]=="P&J"
            assert client.get("/api/plans/"+saved["id"]).json()==saved
            assert client.post("/api/plans",json=choice).json()==saved
        assert len(client.get("/api/plans").json()["plans"])==3


@pytest.mark.parametrize("outage",[False,True],ids=["R05","R07"])
def test_zero_activity_score_and_offline_reserve(monkeypatch,outage):
    from tests._242_test_daily_itinerary import ReviewDate, request
    monkeypatch.setattr(chat,"datetime",ReviewDate)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED","0")
    if outage:
        async def down(state,tool):
            return {"failure":"connection","payload":{},"tool":tool,"attempts":state["attempts"]+1}
        monkeypatch.setattr(chat.ranking.tourism,"request_mcp",down)
    response = asyncio.run(chat.recommend(request("서울에서 독립서점에 가고 싶어요.",1),None))
    assert response["status"]=="ok" and len(response["options"])==3
    assert response["course_coverage"]["original"]==0
    assert bool(response["retrieval"][0]["failure"]) is outage
    for option in response["options"]:
        assert option["personalization"]["score"]==0.0 and "독립서점" in option["unmet_activities"]
        assert len(option["stop_ids"])==2 and option["alternative"]
        assert (option["alternative_source"]=="reserve") is outage
        for style in chat.alternatives.density.DENSITY:
            plan = chat.alternatives.density.build(option,style)
            assert plan["mode_summary"]["status"]!="conflict" and plan["stop_ids"]
            assert all(s["place"]["source_url"].startswith("https://") and s["map_url"]
                       for s in plan["days"][0]["stops"])


def test_alias_and_declined_category_R06():
    """같은 두 지점의 자료 ID·이름·순서가 모두 달라도 복제본을 제거한다."""
    from copy import deepcopy
    places = list(chat.alternatives.reserved_places())[:2]
    first = part(places[0].id,None,.5)
    first["days"][0]["stops"] = [{"place":p.model_dump(),"role":"anchor"} for p in places]
    first["stop_ids"] = [p.id for p in places]
    other = deepcopy(first)
    other["days"][0]["stops"].reverse()
    for s in other["days"][0]["stops"]:
        p = s["place"]
        p.update(id="alias:"+p["id"],name_ko=" ".join(p["name_ko"]),name_en=None,provider_id=None)
    other["stop_ids"] = [s["place"]["id"] for s in other["days"][0]["stops"]]
    banned = part("club",None,.3)
    banned["days"][0]["stops"][0]["place"].update(name_ko="홍대 클럽 NB2",activities=["클럽"])
    state = {"options":[first,other,banned],"status":"ok","mind":{"desired":["춤"]},"dates":[None]}
    chat.alternatives.complete(state,["I want to dance in Seoul. Please exclude NB2 and all nightclubs."])
    assert state["course_coverage"]["original"]==1 and state["course_coverage"]["excluded"]["duplicates"]==1
    assert state["options"][0]==first and len(state["options"])==3
    for course in state["options"]:
        assert all("클럽" not in s["place"].get("activities",[]) for s in course["days"][0]["stops"])
    assert len({pid for c in state["options"] for pid in c["stop_ids"]})==sum(len(c["stop_ids"]) for c in state["options"])


def test_unavailable_routes_do_not_claim_success(monkeypatch):
    def broken(*args,**kwargs):
        raise ValueError("격리한 자료 오류")
    monkeypatch.setattr(chat.catalog,"route_places",broken)
    monkeypatch.setattr(chat.alternatives,"reserved_places",broken)
    state = {"status":"empty","options":[],"dates":[None],"mind":{"desired":["전시"]}}
    chat.alternatives.complete(state,["전시를 보고 싶어요"])
    assert state["status"]=="unavailable" and not state["options"] and "복구" in state["message"]
    state = {"status":"empty","options":[],"dates":[None],"mind":{"stay_tags":["접근 확인"]}}
    chat.alternatives.complete(state,["계단이 없는 전시관"])
    assert not state["options"] and "계단" in state["message"]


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
    dates = future_dates()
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
    dates = future_dates()
    mood = chat.mood_turn("매일 전시를 보고 싶어")["state"]
    request = chat.StyleTurn(start_date=dates[0], end_date=dates[1], mood=mood, text="매일 말고 한 번만")
    state = chat.merge_turns({"turn": request})
    assert state["flexible"] and state["mind"]["desired"] == ["전시"]
    assert not chat.merge_turns({"turn": request.model_copy(update={"text":"한 번만 말고 매일"})})["flexible"]
    state["daily"] = [[], [part("B", dates[1], .8)]]
    choice = chat.select_trips(state)["options"][0]
    assert choice["stop_ids"] == ["B"] and [day["date"] for day in choice["days"]] == dates
    assert choice["days"][0]["allocation"]=="incomplete" and not choice["days"][0]["free_day"] and not choice["days"][0]["stops"]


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
            for c in result[name]] == [("related", ["D"], False), ("discovery", ["E"], False)]


def test_similarity_only_fills_missing_trips_and_keeps_its_real_score():
    day = "2026-12-15"
    direct = [part(key, day, score) for key, score in (("A", .9), ("B", .7), ("C", .6))]
    adjacent = {**part("D", day, .8), "match_kind": "nearby"}
    result = chat.select_trips({"budget": None, "daily": [[adjacent, *direct]]})
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["B"], ["C"]]
    result = chat.select_trips({"budget": None, "daily": [[adjacent, *direct[:2]]]})
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["D"], ["B"]]
    assert [c["personalization"]["score"] for c in result["options"]] == [.9, .8, .7]


def test_tied_three_day_courses_prefer_new_anchors_without_changing_scores():
    dates = future_dates(3)
    daily = [[part(key, day, .5) for key in "IHGFEDCBA"] for day in dates]
    cards = chat.select_trips({"daily": daily, "budget": None})["options"]
    assert [c["stop_ids"] for c in cards] == [list("ABC"), list("DEF"), list("GHI")]
    assert all(c["personalization"]["score"] == .5 for c in cards)
    # 검색 결과 입력 순서를 뒤집어도 앞날이 고정되거나 순서만 바꾼 코스가 나오지 않는다.
    reversed_days = [list(reversed(day)) for day in daily]
    assert chat.select_trips({"daily": reversed_days, "budget": None})["options"] == cards


def test_higher_fit_still_beats_less_overlap_and_fixed_day_is_preserved():
    dates = future_dates(3)
    fixed = part("F", dates[0], .9)
    fixed["fixed"] = [{"place_id": "F", "time": "13:00"}]
    daily = [[fixed], [part("A", dates[1], .9), part("B", dates[1], .2)],
             [part(c, dates[2], s) for c, s in zip("XYZ", [.8, .7, .6])]]
    cards = chat.select_trips({"daily": daily, "budget": None})["options"]
    assert [c["stop_ids"] for c in cards] == [list("FAX"), list("FAY"), list("FAZ")]
    assert all(c["fixed"] == fixed["fixed"] for c in cards)


def test_discovery_from_an_already_checked_anchor_stays_available_outside_top_three():
    day = future_dates()[0]
    main = [part(key, day, .5) for key in "ABCDE"]
    ranked = {"discovery": [{"place": {"id": key}, "discovery_basis": "평소 활동성과 연결돼요."}
                            for key in "ABCED"]}
    discoveries = chat.courses.discovery_options(main, ranked, [])
    result = chat.select_trips({"budget": None, "daily": [main], "daily_extras": [{"discovery": discoveries}]})
    assert [c["stop_ids"] for c in result["options"]] == [["A"], ["B"], ["C"]]
    assert [c["stop_ids"] for c in result["discovery"]] == [["D"], ["E"]]
    assert all(c["match_kind"] == "discovery" and c["match_reason"] for c in result["discovery"])
    assert all("match_kind" not in c for c in main)


def test_flexible_related_card_needs_an_actual_related_visit():
    dates = future_dates()
    day1 = [part(key, dates[0], .9) for key in "ABC"]
    day2 = [part("D", dates[1], .8)]
    state = {"daily": [day1, day2], "dates": dates, "budget": None, "flexible": True,
             "daily_extras": [{"related": day1}, {}]}
    assert not chat.select_trips(state)["related"]


@pytest.mark.parametrize("failed", [True, False])
def test_three_day_extra_search_expands_once_and_preserves_first_result_on_failure(monkeypatch, failed):
    dates = future_dates(3)
    calls = []
    partial = False

    async def daily(request, profile, *, candidate_limit, **kwargs):
        calls.append(candidate_limit)
        if failed and candidate_limit > 9:
            if partial:
                return {"status": "ok", "retrieval": [], "options": [part("X", request.date, .9)],
                        "lookup_complete": False, "message": "일부 조회"}
            return {"status": "unavailable", "retrieval": [], "options": [], "message": "조회 중단"}
        main = [part(f"P{i:02d}", request.date, .9) for i in range(candidate_limit)]
        return {"status": "ok", "options": main, "related": main, "retrieval": [],
                "remaining_by_kind": {"direct": 40}, "remaining_best_fit": {"direct": .9}}

    monkeypatch.setattr(chat.courses, "propose", daily)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    request = chat.StyleTurn(start_date=dates[0], end_date=dates[-1], text="매일 전시를 보고 싶어요.")
    result = asyncio.run(chat.recommend(request, {}))
    assert calls == [9] * 3 + [21] * (1 if failed else 3)
    assert result["status"] == "ok" and len(result["options"]) == 3
    assert len(result["related"]) == (0 if failed else 2)
    assert ("추가 조회" in result["message"]) == failed
    if failed:
        # 일부만 조회한 결과가 오더라도 처음 확인한 여행을 줄이지 않는다.
        partial = True
        retry = asyncio.run(chat.recommend(request, {}))
        assert retry["options"] == result["options"] and "추가 조회" in retry["message"]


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
    dates = future_dates(chat.MAX_DAYS+1)
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date=dates[0],end_date=dates[1]),None))
    assert result["status"]=="ok" and result["course_coverage"]["original"]==0
    assert len(result["options"])==3 and "조회" in result["message"]
    for alt in result["options"]:
        assert alt["alternative_source"]=="reserve" and "A" not in alt["stop_ids"]
        assert [day["date"] for day in alt["days"]]==dates[:2] and all(day["stops"] for day in alt["days"])
    calls.clear()
    result = asyncio.run(chat.recommend(chat.StyleTurn(start_date=dates[0],end_date=dates[-1]),None))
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
                               "gender":"other","age":30,"country":"KR","region":"서울",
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
        update = member.post("/api/travel/recommend", json={"mood":m["state"], "text":"전시를 보고 싶어",
                                                  "refinements":[secret+" 카페도 추가해 주세요."]})
        assert update.status_code == 200 and secret not in update.text
        assert "카페" in received[-1][0]
        assert member.post("/api/plans/"+plan["id"]+"/preview",json={"style":"J"}).json()["course"]["stop_ids"]==plan["course"]["stop_ids"]
        assert member.get("/api/plans/"+plan["id"]).json() == plan
        with database() as conn:
            rows = conn.execute("SELECT course_json FROM travel_plans").fetchall()
            assert len(rows) == 2 and all(secret not in row[0] for row in rows)


def merged(text, *more, days=1):
    dates = future_dates(days)
    turn = chat.StyleTurn(mood=chat.mood_turn("프로젝트가 끝나 피곤해요.")["state"], text=text,
                          start_date=dates[0], end_date=dates[-1], refinements=list(more))
    original = turn.model_dump()
    result = chat.merge_turns({"turn": turn})
    assert turn.model_dump() == original
    return result


def test_add_drop_then_replace_keeps_other_conditions():
    old = "종로구에서 전시를 보고 싶어요. 술은 싫어요. 총 예산은 3만원 이하."
    add = "전시는 그대로 두고 카페만 추가해 주세요."
    drop = "카페는 빼주세요."
    before = merged(old, add)
    assert set(before["earlier_turn"]["linked_activities"]) == {"전시", "카페"}
    assert merged("전시를 보고 싶어요.", add, days=2)["flexible"]
    assert merged("전시를 보고 싶어요.", add, drop, days=2)["status"] == "ready"
    current = merged(old, add, drop, "전시 말고 산책하고 싶어요.")
    assert current["status"] == "ready" and current["mind"]["desired"] == ["산책"]
    assert current["mind"]["avoided"] == ["음주"] and current["budget"] == 30000
    assert "종로구" in current["text"] and current["dates"] == future_dates(1)
    active = merged(old, "좀 더 신나는 곳으로 바꿔 주세요.")
    assert active["mind"]["emotions"] == ["피로"] and active["earlier_turn"]["active_preference"]
    assert active["mind"]["desired"] == ["전시"]


@pytest.mark.parametrize("old, additional", [
    ("전시 보고 싶어요. 술은 싫어요.", "첫날 술 마시고 싶어요."),
    ("계단은 피하고 싶어요. 산책을 원해요.", "첫날 계단은 필수예요."),
    ("계단은 피하고 싶어요. 산책을 원해요.", "계단은 필수예요."),
    ("종로구 전시를 보고 싶어요.", "강남구 호텔을 추천해 주세요."),
    ("총 예산 3만원 이하. 전시 보고 싶어요.", "호텔은 10만원 이하로 추천해 주세요."),
    ("첫날 카페 가고 싶어요. 둘째 날 산책하고 싶어요.", "전시로 바꿔주세요."),
    ("첫날 카페 가고 싶어요. 둘째 날 산책하고 싶어요.", "당일로 바꿔 주세요."),
])
def test_do_not_discard_unrelated_constraints(old, additional):
    result = merged(old, additional, days=2)
    assert result["status"] == "clarify" and not result["calls"]


def test_dated_turn_scope_stay_and_undecided_dates():
    old = "첫날 카페 가고 싶어요. 둘째 날 산책하고 싶어요."
    result = merged(old, "카페는 빼주세요.", days=2)
    assert result["segments"][0] is None and result["segments"][1]["mind"]["desired"] == ["산책"]
    result = merged(old, "둘째 날은 전시로 바꿔 주세요.", days=2)
    assert [s["mind"]["desired"] for s in result["segments"]] == [["카페"], ["전시"]]
    result = merged(old, "2박 3일로 바꿔 주세요. 셋째 날 전시를 보고 싶어요.", days=2)
    assert result["dates"] == future_dates(3) and result["segments"][2]["mind"]["desired"] == ["전시"]
    date = future_dates(4)
    result = merged(old, f"날짜는 {date[2]}부터 {date[3]}까지로 변경", "날짜는 아직 미정이에요.", days=2)
    assert result["dates"] == [None, None]
    assert merged("호텔 근처에서만 전시 보고 싶어요.")["status"] == "empty"
    assert not merged("클럽에 가고 싶어요. 근처 호텔도 추천해 주세요.", "호텔은 이제 필요 없어요.", days=2)["lodging"]


def test_late_night_before_stay_and_day_specific_priority(monkeypatch):
    selected = []
    async def daily(request, profile, **kwargs):
        selected.append(request.date)
        choice = part("dancing", request.date, .6)
        choice["days"][0]["stops"][0]["place"]["activities"] = ["클럽", "야간 활동"]
        return {"options":[choice], "status":"ok", "retrieval":[]}
    monkeypatch.setattr(chat.courses, "propose", daily)
    overnight = "밤늦게까지 술을 마시며 춤추고 싶어요. 해당 장소 근처 호텔에서 하루 숙박하고 싶어요. 지나치게 한산한 동네는 피하고 싶어요."
    state = merged(overnight, days=2)
    assert state["flexible"] and state["after_night"] and state["lodging"] == "호텔"
    assert "피로" in state["mind"]["emotions"] and set(state["mind"]["desired"]) == {"음주", "춤"}
    assert any("유동 인구" in note for note in state["notes"])
    state.update(asyncio.run(chat.get_days({**state, "profile":{}})))
    result = chat.select_trips(state)["options"][0]
    first, second = result["days"]
    assert first["lodging_request"] == {"kind":"호텔", "status":"unverified", "near_place_id":"dancing"}
    assert not second["free_day"] and second["allocation"]=="incomplete" and selected == [future_dates()[0]]
    other = merged("둘째 날 밤에 클럽 가고 싶어요.", "그 근처에 숙소도 함께 추천해 주세요.", days=2)
    assert other["segments"][0] is None and "클럽" in other["segments"][1]["mind"]["desired"]
    assert other["lodging"] == "숙소"
    changed = merged(overnight, "첫날 밤에 클럽을 가고 둘째 날은 쉬고 싶어요.",
                     "둘째 날에는 사람이 적은 곳에서 쉬고 싶어요.", days=2)
    club, rest = changed["segments"]
    assert club["earlier_turn"]["late_night"] and not rest["earlier_turn"]["late_night"]
    assert {"클럽", "춤", "음주"}.issubset(club["mind"]["desired"])
    assert rest["mind"]["desired"] == ["휴식"] and "조용한 환경" in rest["mind"]["preferences"]


def test_midnight_estimate_does_not_overwrite_opening_hours():
    records = chat.catalog.read_places(chat.catalog.RECOMMENDATION_CATALOG)
    club = next(p for p in records if "NB2" in p.name_ko)
    friday = future_dates()[1]
    day, problem = chat.courses.scheduling.travel_day(
        [club], club, {"date":friday, "start_time":"23:30", "late_night":True},
        {"places":{}, "legs":[]}, {club.id:club})
    assert not problem
    stop = day["stops"][0]
    assert stop["stay"]["status"] == "planning_estimate" and "다음 날" in stop["hours"]
    assert stop["next_day_departure_minute"] == 50
    early = part("club", friday, .75)
    early["days"] = [day]
    following = {**part("next", future_dates(3)[-1], .8), "start_time":"00:40"}
    assert chat.combined_course([early, following], None, [0,1]) is None


def test_refinements_size_and_no_error_echo():
    for values in (["   "], ["전시"] * 33, ["긴" * 1001]):
        with pytest.raises(ValidationError):
            chat.StyleTurn(refinements=values)
    result = merged("검증용표식 " * 130, "전시 " * 130, "카페")
    assert result["status"] == "clarify" and "검증용표식" not in result["message"]


def test_only_optional_addition_may_be_deferred_after_complete_search(monkeypatch):
    """원래 희망과 회피를 유지하고, 추가 희망만 보류하는 2차 조회는 최대 한 번이다."""
    calls = []
    async def available(request, profile, *, earlier_turn, **kwargs):
        mind = chat.analyze(request.text, request.previous).state
        assert mind.avoided == ["음주"]
        assert "전시" in mind.desired and "카페" in mind.desired + mind.required
        required = set(earlier_turn["linked_activities"])
        calls.append(required)
        choices = [part("전시", request.date, .5)] if required == {"전시"} else []
        return {"options":choices, "status":"ok" if choices else "empty", "retrieval":[], "message":"조건 미확인"}
    monkeypatch.setattr(chat.courses, "propose", available)
    previous = "전시를 보고 싶어요. 술은 피하고 싶어요."
    state = merged(previous, "전시는 그대로 두고 카페만 추가해 주세요.")
    result = asyncio.run(chat.get_days({**state, "profile":{}}))
    assert calls == [{"전시", "카페"}, {"전시"}]
    note = next(n for n in result["notes"] if "카페" in n and "보류" in n)
    assert note in result["daily"][0][0]["checks"]
    calls.clear()
    state = merged(previous, "전시는 그대로 두고 카페는 꼭 추가해 주세요.")
    result = asyncio.run(chat.get_days({**state, "profile":{}}))
    assert calls == [{"전시", "카페"}] and result["status"] == "empty"
