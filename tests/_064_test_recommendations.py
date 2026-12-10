"""격리 회원·공개 장소 예제를 입력해 추천의 소유권, 조건, 점수와 종료를 검사한다.

08/03 langgraph_loop.py 128~157행의 유효 응답·재시도·종료와 09/01 github_mcp_client.py
81~93행의 도구 오류·구조화 결과 분기를 참고했다. 여기서 주입한 장소는 실제 조회 실측과 분리한다.
"""
import asyncio
import hashlib
import sqlite3
from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend import _053_tourism_mcp as catalog
from backend import _061_personalization as ranking
from backend import _062_recommendation_graph as graph
from backend._003_assessments import QUESTIONS
from backend._004_main import app
from backend._015_intent import MindState


def place(ident, tags=(), **values):
    """활동 태그의 원천 근거를 명시한다. 시설 운영시간·요금 등은 필요한 예제에서만 제공한다."""
    record = {"id": ident, "kind": "place", "name_ko": "테스트 시설 " + ident, "district": "종로구",
              "activities": list(tags), "activity_basis": "격리된 운영자 설명", "source": "검증용 자료",
              "source_url": "https://example.org/places", "retrieved_at": "2026-12-10T06:00:00+09:00"}
    return catalog.Place.model_validate({**record, **values})


def install_transport(monkeypatch, rows, reply=None):
    """실제 그래프와 추천 함수를 실행하되 공급 자료와 예측 가능한 MCP 응답만 대체한다."""
    monkeypatch.setattr(catalog, "read_places", lambda *args: rows)
    calls = []

    async def request(state, tool):
        filters = state["filters"]
        calls.append((tool, filters.model_dump(exclude_defaults=True)))
        if reply is not None:
            return reply(filters, len(calls))
        matching = [p.model_dump() for p in rows if catalog.in_pool(p, filters)]
        return {"failure": None, "payload": {"places": matching, "total": len(matching)}}

    monkeypatch.setattr(graph.tourism, "request_mcp", request)
    return calls


def db_fingerprint(path):
    # DB의 모든 실제 값이 같은지 대조한다. 검증 계정의 세션이나 패스워드 해시는 출력하지 않는다.
    with sqlite3.connect(path) as db:
        return hashlib.sha256("\n".join(db.iterdump()).encode()).hexdigest()


def complete_profile(client, draft, target):
    answers = [{"id": qid, "value": 6 - target if q["reverse"] else target} for qid, q in QUESTIONS.items()]
    payload = {"version": draft["version"], "revision": draft["revision"], "position": 35, "answers": answers}
    response = client.post(f"/api/assessments/{draft['id']}/complete", json=payload)
    assert response.status_code == 200, response.text


def test_authenticated_members_use_own_latest_profile_and_search_is_read_only(tmp_path, monkeypatch):
    """두 세션의 실제 검사 점수가 다르며, 완료 전·후 모두 추천 요청 자체는 DB를 변경하지 않는다."""
    path = tmp_path / "members.sqlite3"
    origin = "http://localhost:5173"
    monkeypatch.setenv("PNJ_DB_PATH", str(path))
    monkeypatch.setenv("PNJ_COOKIE_SECURE", "false")
    monkeypatch.setenv("PNJ_ORIGINS", origin)
    calls = install_transport(monkeypatch, [place("dance", ["춤"])])
    monkeypatch.setattr(graph.embedding, "semantic_scores", lambda query, rows: ({}, "unavailable"))
    with (TestClient(app, headers={"Origin": origin}) as first,
          TestClient(app, headers={"Origin": origin}) as second):
        assert first.post("/api/recommendations", json={"text": "춤추고 싶어"}).status_code == 401
        for i, (client, target) in enumerate(((first, 1), (second, 5))):
            credentials = {"email": f"rec{i}@example.com", "nickname": "검사용",
                           "password": "phase8testpass", "password_confirm": "phase8testpass"}
            registered = client.post("/api/register", json=credentials)
            assert registered.status_code == 201
            before = db_fingerprint(path)
            incomplete = client.post("/api/recommendations", json={"text": ""})
            assert incomplete.status_code == 200 and incomplete.json()["profile_used"] is False
            assert db_fingerprint(path) == before
            complete_profile(client, registered.json()["draft"], target)

        before = db_fingerprint(path)
        for client, expected in ((first, 0), (second, 100)):
            for field, value in (("profile", {"E4": 77}), ("user_id", 2), ("mode", "current")):
                assert client.post("/api/recommendations", json={"text": "", field: value}).status_code == 422
            response = client.post("/api/recommendations", json={"text": "춤추고 싶어."})
            assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
            result = response.json()
            assert result["profile_used"] and result["recommendations"][0]["plan"] == {
                "kind": "single_place", "stop_ids": ["dance"]}
            axes = {item["id"]: item["score"] for item in result["recommendations"][0]["trace"]["traits"]}
            assert axes["E4"] == expected
        assert db_fingerprint(path) == before
        assert all(tool == graph.TOOL and set(args) <= {"kind", "district", "tags"} for tool, args in calls)

        draft = first.post("/api/assessments").json()
        complete_profile(first, draft, 3)
        before = db_fingerprint(path)
        result = first.post("/api/recommendations", json={"text": "춤추고 싶어."}).json()
        assert next(t["score"] for t in result["recommendations"][0]["trace"]["traits"] if t["id"] == "E4") == 50
        assert db_fingerprint(path) == before


def test_weights_normalize_missing_values_and_omit_duplicate_semantic_signal():
    mind = MindState(desired=["춤"])
    filters = catalog.SearchFilter(activities=["춤"])
    row = place("dance", ["춤"])
    profile = {"E4": 100, "C6": 100}

    def run(mode, independent):
        return ranking.rank_candidates([row], mind, filters, profile, {"dance": -0.4},
                                       mode, independent_semantic=independent)["recommendations"][0]

    current = run("current", False)
    assert current["score"] == pytest.approx(1)
    combined = run("combined", True)
    trace = combined["trace"]["components"]
    assert trace["semantic"]["value"] == pytest.approx(0.3)
    assert trace["mood"]["effective_weight"] == 0
    assert trace["profile"]["value"] == pytest.approx(0.75)
    assert sum(t["effective_weight"] for t in trace.values()) == pytest.approx(1)
    assert combined["score"] == pytest.approx((0.4 + 0.2 * 0.75 + 0.15 * 0.3) / 0.75)
    assert [trait["id"] for trait in combined["trace"]["traits"]] == ["E4"]
    assert run("combined", False)["trace"]["components"]["semantic"]["effective_weight"] == 0
    assert run("profile", True)["trace"]["components"]["semantic"]["effective_weight"] == 0


def test_wishes_dates_conditions_and_distinct_sites_precede_similarity():
    rows = [place("dance", ["춤", "음주 없는 활동"], indoor=True, address="동일 주소"),
            place("copy", ["춤", "음주 없는 활동"], name_ko="테스트 시설 dance", indoor=True, address="동일 주소"),
            place("bar", ["춤", "음주 필수"], indoor=True), place("out", ["춤"], indoor=False),
            place("expired", ["춤"], kind="event", event_start="2020-01-01", event_end="2020-01-31"),
            place("maybe", ["춤"], indoor=None), place("not_dance", ["전시"], indoor=True)]
    mind = MindState(desired=["춤"], avoided=["음주"], required=["실내"])
    result = ranking.rank_candidates(rows, mind, catalog.SearchFilter(day="2026-12-20"), {"E4": 0},
                                     {p.id: 1 for p in rows}, today=date(2026, 12, 10), independent_semantic=True)
    assert result["eligible_count"] == 1
    assert result["recommendations"][0]["place"]["id"] == "dance"
    assert result["recommendations"][0]["conditional"] is False
    assert sum(result["excluded_counts"].values()) == 6
    remaining = ranking.rank_candidates([rows[5]], mind, catalog.SearchFilter(), None)["recommendations"][0]
    assert remaining["conditional"] and remaining["trace"]["rules"]["required"]["실내"] == "unknown"
    assert remaining["trace"]["rules"]["avoided"]["음주"] == "unknown" and remaining["checks"]


def test_optional_conditions_and_negation_have_distinct_scopes(monkeypatch):
    monkeypatch.setattr(catalog, "read_places", lambda *args: [])
    for text, wanted, avoided in [
        ("전시 말고 야경", "야경", "전시"), ("야경 말고 전시를 보고 싶어", "전시", "야경"),
        ("I want to dance but I do not want to drink.", "춤", "음주"),
        ("I hate clubs but would like to dance without alcohol.", "춤", "클럽"),
        ("I want to dance, not watch a dance performance.", "춤", "공연 관람"),
        ("무료 전시는 싫고 유료 전시를 보고 싶어", "전시", "무료"),
    ]:
        state = graph.prepare_request({"request": graph.tourism.TourismRequest(text=text)})
        assert wanted in state["public_filter"].tags and avoided in state["filters"].avoided, text
        assert avoided not in state["filters"].required and wanted not in state["filters"].avoided, text
    for text, label in [("무료든 유료든 상관없어. 전시를 보고 싶어.", "무료"),
                        ("조용히 쉬고 싶지만 실내가 필수는 아니야", "실내")]:
        state = graph.prepare_request({"request": graph.tourism.TourismRequest(text=text)})
        assert label not in state["filters"].required and label not in state["mind"].required
    prefer = graph.prepare_request({"request": graph.tourism.TourismRequest(text="무료였으면 좋겠어. 전시를 보고 싶어.")})
    assert "무료" in prefer["soft_conditions"] and "무료" not in prefer["filters"].required


@pytest.mark.parametrize(("text", "label"), [
    ("전시를 보고 싶어. 휠체어로 들어갈 수 있어야 해.", "휠체어"),
    ("I want to try a workshop that is wheelchair accessible.", "휠체어"),
    ("전시를 보고 싶어. 계단은 절대 이용할 수 없어.", "계단"),
    ("공예 체험을 하고 싶어. 반려견 동반이 필수야.", "반려"),
    ("금주 장소에서 춤추고 싶어.", "금주"),
])
def test_unverified_mandatory_venue_facts_never_become_unconditional(monkeypatch, text, label):
    row = place("venue", ["전시", "체험", "춤", "음주 없는 활동"])
    install_transport(monkeypatch, [row])
    response = asyncio.run(graph.run_recommendations(graph.tourism.TourismRequest(text=text), None, "current"))
    for candidate in response["recommendations"]:
        assert candidate["conditional"] and any(label in line for line in candidate["checks"])
    if not response["recommendations"]:
        assert response["status"] == "empty"


def test_failed_widening_keeps_previous_evidence_and_limits_attempts(monkeypatch):
    row = place("dance", ["춤"])

    def reply(filters, count):
        if filters.tags:
            return {"failure": None, "payload": {"places": [row.model_dump()], "total": 1}}
        return {"failure": "connection", "payload": None}

    calls = install_transport(monkeypatch, [row], reply)
    req = graph.tourism.TourismRequest(text="춤추고 싶어.", district="종로구")
    result = asyncio.run(graph.run_recommendations(req, None, "current"))
    assert result["status"] == "ok" and result["failure"] == "connection"
    assert [c["scope"] for c in result["retrieval"]] == ["tagged", "full", "full"]
    assert [c["count"] for c in result["retrieval"]] == [1, 0, 0]
    assert all(f["district"] == "종로구" for _, f in calls)
    assert result["recommendations"][0]["place"]["id"] == "dance"


@pytest.mark.parametrize("problem", ["duplicate", "count", "wrong_district"])
def test_bad_mcp_payload_retries_only_once_and_never_exposes_rows(monkeypatch, problem):
    row = place("sample", ["춤"])
    rec = row.model_dump()
    if problem == "wrong_district":
        rec["district"] = "중구"
    rows = [rec, rec] if problem == "duplicate" else [rec]
    calls = install_transport(monkeypatch, [row], lambda *_: {
        "failure": None, "payload": {"places": rows, "total": 3 if problem == "count" else len(rows)}})
    result = asyncio.run(graph.run_recommendations(
        graph.tourism.TourismRequest(text="춤추고 싶어.", district="종로구"), None, "current"))
    assert result["status"] == "unavailable" and result["failure"] == "invalid_result"
    assert result["recommendations"] == [] and len(calls) == 2


def test_unknown_request_does_not_turn_into_default_browsing(monkeypatch):
    row = place("park", ["산책"])
    install_transport(monkeypatch, [row])
    for text in ("고래상어와 수영하고 싶어.", "부산에서 산책하고 싶어."):
        result = asyncio.run(graph.run_recommendations(graph.tourism.TourismRequest(text=text), None, "current"))
        assert result["status"] == "empty" and not result["recommendations"]
    blank = asyncio.run(graph.run_recommendations(graph.tourism.TourismRequest(text=""), None, "current"))
    assert blank["status"] == "ok" and blank["recommendations"][0]["score"] is None
