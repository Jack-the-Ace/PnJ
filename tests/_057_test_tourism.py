"""관광 요청의 인증·조회 계약과 실패 시 그래프의 종료를 검증한다.
08/03 langgraph_loop.py의 route_after_check, 09/01 github_mcp_client.py의 오류 처리에 대응한다.
입력은 격리한 예제와 테스트 DB다. 실제 관광 자료·서버로 확인한 결과는 별도로 기록한다.
"""
import asyncio

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from backend import _053_tourism_mcp as catalog
from backend import _054_tourism_graph as graph
from backend._004_main import app


def place(**overrides):
    fields = dict(id="sample", name_ko="검사용 전시장", kind="place", district="중구",
                  source="격리 자료", source_url="https://example.org/test",
                  retrieved_at="2026-12-09T10:00:00+09:00", activities=["전시"])
    return catalog.Place.model_validate({**fields, **overrides})


def test_condition_needs_evidence_and_day_is_inclusive():
    row = place()
    assert catalog.matches(row, catalog.SearchFilter(activities=["전시"]), "place")
    assert not catalog.matches(row, catalog.SearchFilter(required=["무료"]), "place")
    assert not catalog.matches(row, catalog.SearchFilter(avoided=["혼잡"]), "place")
    event = place(kind="event", event_start="2027-01-01", event_end="2027-01-02")
    assert catalog.matches(event, catalog.SearchFilter(day="2027-01-02", district="중구"), "event")
    assert not catalog.matches(event, catalog.SearchFilter(day="2027-01-03"), "event")
    assert not catalog.matches(event, catalog.SearchFilter(district="종로구"), "event")


@pytest.mark.parametrize("fields", [
    {"event_start": "2027-03-02", "event_end": "2027-01-01"},
    {"image_url": "https://example.org/p.jpg"}, {"duration_minutes": 30}, {"cost_verified": True},
])
def test_incomplete_or_contradictory_facts_rejected(fields):
    with pytest.raises(ValidationError):
        place(**fields)


def test_graph_rejects_wrong_returned_district_and_retries_once(monkeypatch):
    calls = []

    async def wrong_district(state, tool_name):
        calls.append(tool_name)
        return {"attempts": state["attempts"] + 1, "failure": None, "tool": tool_name,
                "payload": {"places": [place(district="강남구").model_dump()], "total": 1}}

    monkeypatch.setattr(graph, "request_mcp", wrong_district)
    result = asyncio.run(graph.run_search(graph.TourismRequest(text="서울 관광지", district="종로구")))
    assert result["status"] == "unavailable" and result["places"] == []
    assert result["failure"] == "invalid_result" and calls == ["search_places"] * 2


def test_zero_candidates_finish_without_retry():
    assert graph.route_after_check({"failure": None, "attempts": 1, "kind": "event"}) == "finish"


def test_day_preserves_place_or_previous_activity_and_recognizes_event_title(monkeypatch):
    previous = graph.analyze("전시를 보고 싶어.", None).state
    event = place(id="market", name_ko="검사용 마켓", kind="event")
    monkeypatch.setattr(catalog, "read_places", lambda: [place(), event])
    for text, prior, expected in [("검사용 전시장", None, "place"), ("", previous, "place"),
                                  ("검사용 마켓", None, "event")]:
        state = {"request": graph.TourismRequest(text=text, previous=prior, date="2026-12-15")}
        state.update(graph.analyze_request(state))
        assert graph.classify_request(state)["kind"] == expected


def test_negated_fees_names_locations_and_accessibility(monkeypatch):
    row = place(cost="무료", cost_verified=True)
    monkeypatch.setattr(catalog, "read_places", lambda: [row])

    def allowed(text):
        state = {"request": graph.TourismRequest(text=text)}
        state.update(graph.analyze_request(state))
        state.update(graph.classify_request(state))
        return catalog.matches(row, state["filters"], state["kind"])

    assert not allowed("무료는 싫어. 전시를 보고 싶어.")
    assert allowed("무료가 필수는 아니야. 전시를 보고 싶어.")
    assert not allowed("검사용 전시장 말고 관광지 알려줘.")
    assert not allowed("부산에서 전시를 보고 싶어.")
    assert not allowed("휠체어로 접근할 수 있어야 해. 전시를 보고 싶어.")


def test_tourism_login_and_real_calendar_required(tmp_path, monkeypatch):
    monkeypatch.setenv("PNJ_DB_PATH", str(tmp_path / "accounts.sqlite3"))
    origin = "http://localhost:5173"
    monkeypatch.setenv("PNJ_ORIGINS", origin)
    with TestClient(app, headers={"Origin": origin}) as client:
        assert client.post("/api/tourism/search", json={"text": "서울 관광지"}).status_code == 401
        assert client.post("/api/tourism/search", json={"text": "", "date": "2026-02-30"}).status_code == 422
