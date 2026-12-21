"""[수업 기반] 01_Python/01_basic.py 69~83행. 합성 장소와 수정 대화 → 방문 순서와 미확정 근거 대조."""
import asyncio
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from backend import _053_tourism_mcp as catalog
from backend import _073_travel_chat as chat
from backend import _232_ordered_route as route
from tests._013_test_api import CREDENTIALS, body, client, enroll, full_answers, submit
from tests._214_test_avatar_matrix import api


REQUEST = "간단한 산책 후 대패삼겹살 맛집을 갔다가 편의점 갔다가 호텔 가고 싶어."
ORDER = ["짧은 산책", "대패삼겹살 식사", "편의점 방문", "호텔 체크인"]


@pytest.mark.parametrize("text, expected", [
    (REQUEST, ORDER),
    ("가볍게 걷고 대패 삼겹살 먹은 다음 편의점 들러 숙소에 들어갈래.", ORDER),
    ("호텔에 먼저 체크인하고 편의점에 가고 싶어", ORDER[2:][::-1]),
    ("산책 → 식당 → 편의점, 숙박은 안 해", ["산책", "식사", "편의점 방문"]),
    ("편의점 들른 후 초밥을 먹고 가벼운 산책 후 숙소에 갈래", ["편의점 방문", "초밥 식사", "짧은 산책", "호텔 체크인"]),
    ("호텔만 추천해 줘", []),
    ("호텔에서 식사하고 쉬고 싶어", []),
    ("숙소에서 넷플릭스를 보면서 편의점 간식 먹고 싶어", []),
])
def test_separate_visits(text, expected):
    assert route.extract(text) == expected


@pytest.mark.parametrize("message", ["같은 순서로 다른 데도 있어요?", "기존 조건 그대로, 다른 후보 보여주세요."])
def test_sequence_more(message):
    assert chat.dialog.action(message) == "more"
    assert chat.dialog.action(message + " 산책을 빼줘") != "more"


def test_edit_in_place_and_cancel():
    assert route.extract("대패삼겹살은 빼고", ORDER) == [ORDER[0], *ORDER[2:]]
    assert route.extract("냉면으로 바꿀래", ORDER) == [ORDER[0], "냉면 식사", *ORDER[2:]]
    assert route.extract("호텔만 추천해 줘", ORDER) == []
    assert route.extract("편의점은 빼지 마", ORDER) == ORDER
    changed = route.extract("호텔 체크인하고 식당 가자", ORDER)
    assert sorted(changed) == sorted(ORDER) and changed.index(ORDER[3]) < changed.index(ORDER[1])
    request = chat.StyleTurn(text=REQUEST, refinements=["식사만 바꿔줘"])
    answer = asyncio.run(chat.recommend(request, None))
    assert answer["keep_result"] and not answer["retrieval"] and "메뉴" in answer["message"]


@pytest.mark.parametrize("sequence", [["임의의 주소"], ["산책", "짧은 산책"]])
def test_cannot_save_free_text_or_duplicate_stage(sequence):
    with pytest.raises(ValidationError):
        chat.ChatMood(sequence=sequence)


@pytest.mark.parametrize("constraint", ["휠체어가 필요해", "견과류 알레르기가 있어", "순수 금주 장소 필수", "넷플릭스가 반드시 있어야 해"])
def test_no_downgrade(constraint):
    state = chat.merge_turns({"turn":chat.StyleTurn(text=REQUEST, refinements=[constraint])})
    assert state["status"] in {"clarify","empty"} and not state["options"] and not state["calls"]


def synthetic(key, activity, explanation):
    return catalog.Place(id=key, name_ko="합성 " + key, kind="place", activities=[activity],
                         category=activity, activity_basis=explanation, district="중구",
                         source="합성 검증", source_url="https://example.org/test", retrieved_at="2026-12-17T09:00:00+09:00")


@pytest.mark.parametrize("basis", ["삼겹살과 갈비를 판매합니다.", "대패삼겹살 메뉴는 없어요.", "근처 대패삼겹살 전문점 안내"])
def test_other_or_negative_evidence_does_not_confirm_menu(basis):
    assert not route.supports_menu(synthetic("meal", "식사", basis), ORDER[1])


def test_all_steps_with_synthetic_evidence(monkeypatch):
    """장소는 테스트 안에서만 만든다. 054의 수신 부분을 모사하고 062·171 검증과 073 조립은 통과시킨다."""
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    places = [synthetic("walk", "산책", "공원 산책로"),
              synthetic("meal", "식사", "대표 메뉴는 대패삼겹살입니다."),
              synthetic("store", "편의점", "독립 편의점")]
    hotel = catalog.read_hotels()[0]

    async def fake_mcp(state, tool):
        assert tool in {"recommendation_candidates", "seoul_hotels"}
        rows = [hotel] if tool == "seoul_hotels" else places
        return {"failure":None, "payload":{"places":[p.model_dump() for p in rows], "total":len(rows)}}

    monkeypatch.setattr(route.ranking.tourism, "request_mcp", fake_mcp)
    monkeypatch.setattr(catalog, "read_hotels", lambda: [hotel])
    result = asyncio.run(chat.recommend(chat.StyleTurn(text=REQUEST), None))
    course = result["options"][0]
    assert course["stop_ids"] == ["walk", "meal", "store", hotel.id]
    assert [s["place_id"] for s in course["days"][0]["route_steps"]] == course["stop_ids"]
    assert [x["status"] for x in course["request_evidence"][:4]] == ["scheduled"] * 4


def test_live_mcp_sequence_and_restoration(client, monkeypatch):
    """서버·관광 MCP·SQLite는 실제 사용한다. 장소·메뉴가 추가되어도 근거와 방문 순서로 검사한다."""
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    member = enroll(client)
    client.headers["X-PnJ-Account"] = str(member["user"]["id"])
    draft = member["draft"]
    assert len(submit(client, draft, body(draft, full_answers())).json()["scores"]) == 12
    start = date.today() + timedelta(days=8)
    mood = api(client,"POST","travel/mood",{"text":REQUEST})["state"]
    assert mood["sequence"] == ORDER
    result = api(client, "POST","travel/recommend",{"mood":mood, "text":"호텔에서 넷플릭스도 보고 싶어.",
                 "start_date":str(start), "end_date":str(start + timedelta(days=1))})
    assert result["status"] == "ok" and 0 < len(result["options"]) <= 3
    assert [c["tool"] for c in result["retrieval"]] == ["recommendation_candidates","seoul_hotels"]
    for course in result["options"]:
        day, leave = course["days"]
        steps = day["route_steps"]
        assert [s["label"] for s in steps] == ORDER
        assert [s["place_id"] for s in steps if s["place_id"]] == course["stop_ids"]
        assert [s["place"]["id"] for s in day["stops"]] == course["stop_ids"]
        assert "산책" in day["stops"][0]["place"]["activities"]
        assert not leave["stops"] and leave["stay"]["id"] == steps[-1]["place_id"]
        assert any("넷플릭스" in x for x in day["stay"]["items"]) and not any("편의점" in x for x in day["stay"]["items"])
        for step in steps:
            if step["status"] == "pending":
                assert step["reason"] and not step["place_id"]
            elif step["kind"] == "meal":
                row = next(s["place"] for s in day["stops"] if s["place"]["id"] == step["place_id"])
                assert route.supports_menu(catalog.Place.model_validate(row), step["label"])
    choice = result["options"][0].copy()
    saved = api(client, "POST", "plans", {"option_id":choice.pop("option_id"), "style":"P"})
    url = "plans/" + saved["id"]
    for style in ("P", "P&J", "J"):
        assert api(client,"POST",url + "/preview",{"style":style})["course"] == {**choice, "style":style}
        assert api(client,"GET",url) == saved
    assert client.post("/api/logout").status_code == 204
    assert client.post("/api/login",json=CREDENTIALS).status_code == 200
    assert api(client,"GET",url)["course"] == {**choice,"style":"P"}
