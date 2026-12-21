"""격리한 SQLite와 서울 공개 카탈로그를 사용해 코스의 날짜·제약·저장·소유권·진행을 검사한다.

[수업 기반] 08/02 langgraph_conditional_edge.py 95~127행의 조건별 분기. MCP 장애는 여기서
대체 응답으로 경계를 검사하고, 072에서는 실제 stdio 서버와 브라우저를 사용한다.
"""
import asyncio
import sqlite3
import json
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


def test_expanded_course_checks_admission_and_avoidance_at_every_stop():
    public = ROWS[MUSEUM]
    member = public.model_copy(update={"reservation": "이용 자격 확인 필요"})
    ctx = ([], [], ["음주"], [])
    assert not schedule.neighbor_allowed(member, {}, ([], [], [], []), catalog.SearchFilter(),
                                         None, False, strict=True)
    assert not schedule.neighbor_allowed(public, {}, ctx, catalog.SearchFilter(),
                                         None, True, strict=True)
    sober = public.model_copy(update={"activities": ["음주 없는 활동"], "activity_basis": "격리 예시"})
    assert schedule.neighbor_allowed(sober, {}, ctx, catalog.SearchFilter(), None, True, strict=True)


def test_daily_pools_keep_direct_slots_and_resume_after_schedule_rejection():
    def anchor(ident, kind):
        return {"place": {"id": ident}, "match_kind": kind, "discovery_basis": "활동성 응답"}
    high_near = anchor("높은 근접", "nearby")
    first_direct = anchor("첫 직접", "direct")
    next_direct = anchor("다음 직접", "direct")
    surprise = anchor("발견", "discovery")
    state = {"ranking": {"ranked": {"recommendations": [high_near, first_direct, next_direct],
                                    "discovery": [surprise]}}, "daily_segment": True,
             "candidate_limit": 1, "proposals": [], "discovery": [], "checked_ids": []}
    batch = courses.pending_anchors(state)
    assert [r["place"]["id"] for r in batch] == ["첫 직접", "높은 근접"]
    # 첫 직접 후보가 약속·휴무에 걸렸다면 다음 직접 후보를 먼저 검사한다.
    state.update(checked_ids=["첫 직접", "높은 근접"], proposals=[high_near])
    assert courses.pending_anchors(state) == [next_direct]
    state["checked_ids"].append("다음 직접")
    state["proposals"].append(next_direct)
    assert [r["place"]["id"] for r in courses.pending_anchors(state)] == ["발견"]


def test_extra_lookup_failure_keeps_completed_main_courses(monkeypatch):
    async def unavailable(state, ids):
        return {"calls": [{"tool": "course_neighborhoods", "failure": "connection"}],
                "areas": {}, "status": "unavailable", "message": "조회 실패"}
    monkeypatch.setattr(courses, "neighborhood_batch", unavailable)
    complete, _ = example()
    complete.update(match_kind="direct", personalization={"score": .7, "priority": [0, 0, -1]})
    discovery = {"place": {"id": "발견"}, "match_kind": "discovery", "discovery_basis": "성향 근거"}
    state = {"daily_segment": True, "ranking": {"ranked": {"recommendations": [], "discovery": [discovery]}},
             "calls": [], "settings": {"fixed_place_id": None, "requested_stop_ids": []},
             "proposals": [complete], "discovery": [], "rejected": []}
    partial = asyncio.run(courses.fetch_neighbors(state))
    assert partial["lookup_stopped"] and not partial["batch"]
    result = courses.check_courses({**state, **partial})
    assert result["status"] == "ok" and result["proposals"] == [complete]
    assert "조회하지 못해" in result["message"]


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


@pytest.mark.parametrize("ident", [
    "kto:129703", "kto:2706762", "kto:130525", "kto:1105911", "kto:1116975",
])
def test_new_year_closure_from_public_catalog(ident):
    """같은 공개 자료로 일반안 핵심 방문과 보충안 후보에서 신정 휴관을 함께 거른다."""
    place = ROWS[ident]
    day = date(2027, 1, 1)
    assert schedule.closed_reason(place, {}, day)
    assert not schedule.neighbor_allowed(place, {}, ([], [], [], []), catalog.SearchFilter(),
                                         day, False, strict=True)
    plan, reason = example(ident, date=day.isoformat(), single_stop=True)
    assert plan is None and "휴" in reason
    assert not schedule.closed_reason(place, {"open_dates": [day.isoformat()]}, day)
    assert not schedule.closed_reason(place, {}, None)
    assert not schedule.closed_reason(place, {}, date(2027, 1, 5))


def test_new_year_does_not_extend_an_expired_event():
    tour = ROWS["kto:3473295"]
    day = date(2027, 1, 1)
    # 날짜 예외로 신정 휴무만 해제해도 이미 끝난 행사를 다시 편성할 수 없다.
    assert schedule.listed_closure(tour.closed, day)
    assert tour.event_end < day.isoformat()
    assert "행사 기간" in schedule.closed_reason(tour, {"open_dates": [day.isoformat()]}, day)


def test_new_year_weekend_exception_is_not_a_second_item():
    # ‘단,’ 다음의 단서는 쉼표 앞 공휴일 조건과 함께 읽는다.
    leisure = "매주 월요일~화요일 / 법정공휴일(단, 법정공휴일이 주말인 경우 주말도 운영)"
    library = "매월 마지막 주 일요일 / 공휴일 (단, 일요일 제외) / 임시휴관일"
    assert schedule.listed_closure(leisure, date(2027, 1, 1))
    assert not schedule.listed_closure(leisure, date(2028, 1, 1))
    assert schedule.listed_closure(library, date(2028, 1, 1))
    assert not schedule.listed_closure(library, date(2034, 1, 1))
    override = "일요일을 제외한 법정공휴일 (법정공휴일과 일요일이 겹칠 경우 휴관)"
    assert schedule.listed_closure(override, date(2034, 1, 1))


def test_published_weekend_item_is_not_an_assumed_booking():
    for closed in ("주말 / 공휴일", "매주 토요일~일요일 / 법정 공휴일 ※ 단, 예약 시 영업 가능",
                   "매주 토요일, 일요일 / 공휴일"):
        place = ROWS[MUSEUM].model_copy(update={"closed": closed})
        assert schedule.closed_reason(place, {}, date(2027, 1, 2))
        assert schedule.closed_reason(place, {}, date(2027, 1, 3))
        assert not schedule.closed_reason(place, {"open_dates": ["2027-01-02"]}, date(2027, 1, 2))
        assert not schedule.closed_reason(place, {}, date(2027, 1, 5))
    assert not schedule.listed_closure("매주 일요일 / 격주 토요일", date(2027, 1, 2))


@pytest.mark.parametrize("closed", [
    "음력 1월 1일", "11월 1일", "1월 11일", "1월 1일 특별 개관", "매주 화요일 (단, 공휴일인 경우 정상영업)",
    "공휴일 제외", "[경매] 매주 일요일 / 1월 1일 / 설·추석 연휴[판매] 연중무휴",
])
def test_new_year_does_not_expand_a_different_closure(closed):
    place = ROWS[MUSEUM].model_copy(update={"closed": closed})
    assert not schedule.closed_reason(place, {}, date(2027, 1, 1))


def test_published_club_hours_span_business_and_calendar_days():
    club = ROWS["seoul-guide:nb2"]
    def visit(day, clock):
        return schedule.travel_day([club], club, {"date":day, "start_time":clock, "origin_id":club.id},
                                   {"places":{}, "legs":[]}, {club.id:club})
    friday, problem = visit("2026-12-11", "23:50")
    assert not problem and friday["stops"][0]["departure"]["earliest"].startswith("다음 날")
    saturday, problem = visit("2026-12-12", "01:00")
    assert not problem and saturday["stops"][0]["arrival"]["earliest"] == "01:00"
    assert "전날" in saturday["stops"][0]["hours"]
    for fixed in ({}, {"fixed_place_id": club.id, "fixed_time": "01:00"}):
        undated, problem = schedule.travel_day([club], club, {"start_time": "01:00", "origin_id": club.id, **fixed},
                                              {"places": {}, "legs": []}, {club.id: club})
        assert not problem and undated["date"] is None
        stop = undated["stops"][0]
        assert stop["arrival"]["earliest"] == "01:00" and stop["arrival"]["offset_min"] == 0
        assert any("방문일을 확인" in check for check in stop["checks"])


def test_published_event_last_join_does_not_imply_program_end():
    event = ROWS["seoul-guide:pubcrawl-2469419"]
    # 입장 시간 계산은 행사 종료 후에도 같은 날짜 조건에서 재현하도록 계산 함수로 분리한다.
    from unittest.mock import patch
    def visit(clock):
        with patch.object(schedule, "calendar_conflict", return_value=False):
            return schedule.travel_day([event], event, {"date":event.event_start, "start_time":clock,
                    "origin_id":event.id}, {"places":{}, "legs":[]}, {event.id:event})
    late, reason = visit("21:41")
    assert late is None and "집결" in reason
    joined, reason = visit("20:00")
    stop = joined["stops"][0]
    assert not reason and stop["arrival"]["earliest"] == "20:30"
    assert stop["stay"]["status"] == "unknown" and stop["departure"]["earliest"] is None
    assert joined["elapsed_max_minutes"] is None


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
            assert client.post("/api/register", json={**auth, "password_confirm": auth["password"],
                               "gender": "other", "age": 30, "country": "KR", "region": "서울"}).status_code == 201
        def offer():
            return first.post("/api/courses/propose", json={"text": "저장하지 않을 문장"}).json()["options"][0]["option_id"]
        payload = {"option_id": offer(), "style": "P&J"}
        assert other.post("/api/plans", json=payload).status_code == 404
        assert first.post("/api/plans", json={**payload, "course": {"stop_ids": []}}).status_code == 422
        option_url = f"/api/travel/options/{payload['option_id']}/density"
        assert other.post(option_url, json={"style":"P"}).status_code == 404
        assert first.post(option_url, json={"style":"P","course":sample}).status_code == 422
        option = first.post(option_url, json={"style":"P"}).json()
        assert option["option_id"] == payload["option_id"] and option["style"]=="P"
        assert first.get("/api/plans").json()["plans"] == []
        plan = first.post("/api/plans", json=payload).json()
        assert first.post(option_url, json={"style":"P"}).status_code == 404
        url = "/api/plans/" + plan["id"]
        assert first.post("/api/plans", json=payload).json() == plan
        assert other.get(url).status_code == 404 and other.get("/api/plans").json()["plans"] == []
        assert other.patch(url+"/style", json={"style":"J"}).status_code in (404,405)
        assert other.patch(url+"/progress", json={"action":"finish","revision":0}).status_code == 404
        assert other.post(url+"/preview", json={"style":"P"}).status_code == 404
        assert first.post(url+"/preview", json={"style":"P","course":sample}).status_code == 422
        assert first.patch(url+"/style", json={"style":"J"}).status_code in (404,405)
        for i, style in enumerate(("J", "P", "P&J")):
            preview = first.post(url+"/preview", json={"style":style}).json()
            assert preview["course"]["stop_ids"] == [MUSEUM, PALACE]
            assert preview["course"]["fixed"] == sample["fixed"]
            assert first.get(url).json() == plan  # 열람·미리보기만으로 저장 내용을 바꾸지 않는다.
            assert preview["id"] == plan["id"] and preview["style"] == style
            assert preview["version"] == 1 and preview["progress"]["revision"] == 0
            data = {"style":style, "apply":True, "version":1, "revision":0}
            assert first.patch(url+"/style", json=data).status_code in (404,405)
            assert first.get(url).json() == plan
        assert first.patch(url+"/progress", json={"action":"next","revision":1}).status_code == 409
        changed = first.patch(url+"/progress", json={"action":"next","revision":0,"style":"P"}).json()
        assert changed["progress"]["visits"][MUSEUM] == "visited"
        assert first.patch(url+"/progress", json={"action":"next","revision":0}).status_code == 409
        assert first.patch(url+"/progress", json={"action":"skip","revision":1}).status_code == 409
        assert first.patch(url+"/style", json=dict(data,version=1,revision=1)).status_code in (404,405)
        assert changed["version"] == 1 and changed["progress"]["revision"] == 1
        assert changed["style"] == "P"
        assert first.post(url+"/preview",json={"style":"J"}).json()["progress"] == changed["progress"]
        assert first.post("/api/logout").status_code == 204 and first.get(url).status_code == 401
        assert first.post("/api/login", json={"email":"phase9-0@example.com", "password":"course-test-only"}).status_code == 200
        assert first.get(url).json() == changed
        expired = offer()
        with db.database(write=True) as conn:
            # 12차-10에서 저장한 원래 JSON 형식도 읽기·미리보기 과정에서 재작성하면 안 된다.
            conn.execute("INSERT INTO travel_plans VALUES ('legacy',?,'prior',1,?,'P',?,0)",
                         (plan["owner_id"], json.dumps(sample), json.dumps({"status":"planned","visits":dict.fromkeys(sample["stop_ids"],"pending"),"revision":0})))
            conn.execute("UPDATE travel_options SET expires_at=0 WHERE id=?", (expired,))
            assert "저장하지 않을" not in conn.execute("SELECT course_json FROM travel_options WHERE id=?", (expired,)).fetchone()[0]
        legacy = "/api/plans/legacy"
        assert first.get(legacy).json()["course"] == sample
        assert first.post(legacy+"/preview", json={"style":"J"}).json()["course"]["stop_ids"] == sample["stop_ids"]
        assert first.get(legacy).json()["course"] == sample
        assert first.post("/api/plans", json={"style":"P","option_id":expired}).status_code == 404
