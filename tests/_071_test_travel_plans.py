"""격리한 SQLite와 서울 공개 카탈로그를 사용해 코스의 날짜·제약·저장·소유권·진행을 검사한다.

[수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 조건별 분기. MCP 장애는 여기서
대체 응답으로 경계를 검사하고, 072에서는 실제 stdio 서버와 브라우저를 사용한다.
"""
import asyncio
import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend import _001_database as db
from backend import _053_tourism_mcp as catalog
from backend import _061_personalization as scoring
from backend import _062_recommendation_graph as ranking
from backend import _067_course_schedule as schedule
from backend import _068_course_graph as courses
from backend._004_main import app
from backend._015_intent import MindState


PALACE, MUSEUM = "kto:126509", "kto:130071"
ROWS = {p.id: p for p in catalog.read_places(catalog.RECOMMENDATION_CATALOG)}
FACTS = catalog.course_facts()


def example(anchor=MUSEUM, **options):
    """같은 실제 두 장소에서 출발·예산·예약만 바꿔 원인을 비교한다."""
    choice = {"place": ROWS[anchor].model_dump(), "reasons": [], "profile_reasons": []}
    others = [ROWS[ident].model_dump() for ident in [PALACE, MUSEUM] if ident != anchor]
    return schedule.build_course(choice, others, FACTS, options, MindState(), catalog.SearchFilter())


@pytest.mark.parametrize("text", ["1박 2일", "이틀 여행", "an overnight trip", "two-day trip"])
def test_multi_day_stops_before_retrieval(text):
    result = asyncio.run(courses.propose(courses.CourseRequest(text=text), None))
    assert (result["status"], result["options"], result["retrieval"]) == ("unsupported", [], [])


def test_unsupported_wish_and_unspecified_date():
    def prepare(text):
        return ranking.prepare_request({"request": courses.CourseRequest(text=text)})
    assert prepare("클럽은 싫고 스카이다이빙만 하고 싶어.")["filters"].unknown_query
    assert prepare("오늘은 피곤해.")["filters"].day is None
    assert prepare("행사를 보고 싶어.")["filters"].day is None
    assert prepare("내일 행사를 보고 싶어.")["filters"].day
    assert not prepare("전시에 관한 전시를 보고 싶어.")["independent"]
    assert prepare("작품의 제작 과정에 관한 전시를 보고 싶어.")["independent"]
    assert scoring.WEIGHTS == {"activity": .4, "mood": .25, "profile": .2, "semantic": .15}


def test_previous_multiday_and_replacement():
    previous = MindState(context={"time": ["다일 여행"]})
    assert courses.read_request({"request": courses.CourseRequest(text="", previous=previous)})["status"] == "unsupported"
    assert courses.read_request({"request": courses.CourseRequest(text="이틀 말고 당일로 변경", previous=previous)})["status"] == "ready"
    assert courses.trip_span("12월 12일 여행") is None


def test_fatigue_does_not_name_unrequested_dance():
    mind = MindState(emotions=["피로"])
    p = ROWS["kto-guide:8b6e4076"]
    result = scoring.rank_candidates([p], mind, catalog.SearchFilter(), None)["recommendations"][0]
    assert result["concept"] == p.name_ko + " 둘러보기"
    assert not result["trace"]["positive_coverage"]["requested"]


def test_unrelated_activity_cannot_supply_mood_bonus():
    p = ROWS[MUSEUM].model_copy(update={"activities": ["휴식", "춤", "사교"], "activity_basis": "테스트 자료"})
    mind = MindState(emotions=["설렘"], desired=["휴식"])
    filt = catalog.SearchFilter(activities=["휴식", "체험"])
    context = scoring.request_context(mind, filt)
    result, failure = scoring.evaluate(p, mind, filt, context, None, None, "combined", {"설렘"}, False, date(2026,12,10))
    assert not failure and result["trace"]["positive_coverage"]["matched"] == ["휴식"]
    assert result["trace"]["components"]["mood"]["value"] is None


def test_named_venue_and_verified_fixed_schedule():
    state = courses.read_request({"request": courses.CourseRequest(text="서울시립미술관 서소문본관 다음에 덕수궁에 가고 싶어.")})
    assert state["settings"]["requested_stop_ids"] == [MUSEUM, PALACE]
    assert state["settings"]["ordered_stops"]
    assert courses.read_request({"request": courses.CourseRequest(text="덕수궁 또는 경복궁")})["settings"]["requested_stop_ids"] == []
    plan, why = example(date="2026-12-10", start_time="10:00", origin_id=MUSEUM,
                        fixed_place_id=PALACE, fixed_time="11:30", requested_stop_ids=[MUSEUM, PALACE], ordered_stops=True)
    assert not why and plan["kind"] == "multi_stop" and plan["stop_ids"] == [MUSEUM, PALACE]
    d = plan["days"][0]
    assert d["stops"][1]["arrival"]["earliest"] == "11:30" and d["legs"][0]["min_minutes"] == 7
    assert plan["fixed"] == [{"place_id": PALACE, "time": "11:30"}] and plan["cost"]["known_won"] == 1000


@pytest.mark.parametrize("settings", [
    {"fixed_time": "09:00"}, {"budget_won": 0}, {"start_time": "20:30"}, {"duration_minutes": 15},
    {"single_stop": True}, {"fixed_place_id": "place-outside-region"},
])
def test_impossible_fixed_stop_not_dropped(settings):
    options = {"date": "2026-12-10", "start_time": "10:00", "origin_id": MUSEUM, "fixed_place_id": PALACE,
               "fixed_time": "11:30", "requested_stop_ids": [MUSEUM, PALACE], "ordered_stops": True}
    plan, why = example(**{**options, **settings})
    assert plan is None and why


def test_unknown_time_and_free_time_are_separate():
    plan, why = example(mode="transit", requested_stop_ids=[MUSEUM, PALACE], ordered_stops=True)
    assert not why and plan["date"] is None
    day = plan["days"][0]
    assert day["legs"][0]["status"] == "unknown" and day["legs"][0]["max_minutes"] is None
    assert day["stops"][1]["arrival"]["earliest"] is None and day["elapsed_max_minutes"] is None
    assert day["free_minutes"] > 0 and day["buffer_minutes"] > 0


def test_neighborhood_validates_public_results_and_stops(monkeypatch):
    state = {"ranking": {"ranked": {"recommendations": [{"place": {"id": PALACE}}]}},
             "settings": {"origin_id": None, "fixed_place_id": None}, "calls": []}
    async def wrong(state, name):
        return {"failure": None, "payload": {"by_anchor": {"wrong": {}}}}
    monkeypatch.setattr(courses.tourism, "request_mcp", wrong)
    result = asyncio.run(courses.fetch_neighbors(state))
    assert result["status"] == "unavailable" and len(result["calls"]) == 2
    assert all(c["failure"] == "invalid_result" for c in result["calls"])


def test_additive_schema():
    with sqlite3.connect(":memory:") as old:
        old.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)")
        old.execute("INSERT INTO users VALUES(17)")
        old.execute("CREATE TABLE assessments(id INTEGER PRIMARY KEY)")
        old.execute("INSERT INTO assessments VALUES (21)")
        db.plans.create_tables(old)
        db.plans.create_tables(old)
        assert old.execute("SELECT * FROM users").fetchall() == [(17,)]
        assert old.execute("SELECT * FROM assessments").fetchall() == [(21,)]


def test_proposal_expiry_ownership_style_progress_and_relogin(tmp_path, monkeypatch):
    origin = "http://localhost:5173"
    monkeypatch.setenv("PNJ_DB_PATH", str(tmp_path/"travel.sqlite3"))
    monkeypatch.setenv("PNJ_COOKIE_SECURE", "false")
    sample, why = example(origin_id=MUSEUM, fixed_place_id=PALACE, fixed_time="11:30",
                          requested_stop_ids=[MUSEUM, PALACE], ordered_stops=True)
    assert not why
    async def propose(request, profile):
        return {"status": "ok", "message": "", "options": [sample], "retrieval": []}
    monkeypatch.setattr(courses, "propose", propose)
    with (TestClient(app, headers={"Origin": origin}) as first, TestClient(app, headers={"Origin": origin}) as other):
        assert first.get("/api/plans").status_code == 401
        for i, client in enumerate([first, other]):
            auth = {"nickname": "격리", "email": f"phase9-{i}@example.com", "password": "course-test-only"}
            assert client.post("/api/register", json={**auth, "password_confirm": auth["password"]}).status_code == 201
        def offer():
            return first.post("/api/courses/propose", json={"text": "저장하지 않을 문장"}).json()["options"][0]["option_id"]
        payload = {"option_id": offer(), "style": "P&J"}
        assert other.post("/api/plans", json=payload).status_code == 404
        assert first.post("/api/plans", json={**payload, "course": {"stop_ids": []}}).status_code == 422
        plan = first.post("/api/plans", json=payload).json()
        url = "/api/plans/" + plan["id"]
        assert first.post("/api/plans", json=payload).json() == plan
        assert other.get(url).status_code == 404 and other.get("/api/plans").json()["plans"] == []
        assert other.patch(url+"/style", json={"style":"J"}).status_code == 404
        assert other.patch(url+"/progress", json={"action":"finish","revision":0}).status_code == 404
        for style in ("J", "P", "P&J"):
            changed = first.patch(url+"/style", json={"style":style}).json()
            assert changed == {**plan, "style":style}
        assert first.patch(url+"/progress", json={"action":"next","revision":0}).json()["progress"]["visits"][MUSEUM] == "visited"
        assert first.patch(url+"/progress", json={"action":"next","revision":0}).status_code == 409
        assert first.patch(url+"/progress", json={"action":"skip","revision":1}).status_code == 409
        changed = first.patch(url+"/style", json={"style":"J"}).json()
        assert changed["version"] == 1 and changed["progress"]["revision"] == 1
        assert first.post("/api/logout").status_code == 204 and first.get(url).status_code == 401
        assert first.post("/api/login", json={"email":"phase9-0@example.com", "password":"course-test-only"}).status_code == 200
        assert first.get(url).json() == changed
        expired = offer()
        with db.database(write=True) as conn:
            conn.execute("UPDATE travel_options SET expires_at=0 WHERE id=?", (expired,))
            assert "저장하지 않을" not in conn.execute("SELECT course_json FROM travel_options WHERE id=?", (expired,)).fetchone()[0]
        assert first.post("/api/plans", json={"style":"P","option_id":expired}).status_code == 404
