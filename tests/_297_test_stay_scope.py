"""여행 조건의 식사·객실 필수 범위와 날짜별 숙소 선택을 대조한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합과 08/02 94~116행의 조건 분기.
[PnJ 적용] 사용자 원문을 저장하지 않고 합성 발화로 일차·메뉴·숙박 상태와 다음 경로를 검사한다.
"""

import asyncio

import pytest
from pydantic import ValidationError

from backend import _073_travel_chat as chat
from backend import _296_stay_scope as scope
from tests._013_test_api import CREDENTIALS, client, enroll
from tests._242_test_daily_itinerary import REQUEST, ReviewDate, request


@pytest.fixture(autouse=True)
def same_clock(monkeypatch):
    # 달력과 조회 여건은 242에 맞추고 DB는 013의 회원별 임시 경로에서만 연다.
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    monkeypatch.setattr(chat, "datetime", ReviewDate)


@pytest.mark.parametrize("words", [
    ["숙소는 호텔로 해줘. 여행 중 한 끼는 무조건 냉면을 먹을래."],
    ["한 번은 초밥을 꼭 먹어 보고 싶어요.", "다음으로 호텔도 찾아 주세요."],
    ["첫날 근처 호텔에서 묵을래", "하루는 꼭 한식당에서 비빔밥을 먹고 싶어"],
    ["여행 중엔 떡볶이 맛집이 필수! 호텔은 알아서 추천해줘."],
    ["숙소는 호텔을 원해요", "미술관은 반드시 들르고 싶어요"],
])
def test_mandatory_words_outside_room(words):
    tags = set()
    for text in words:
        tags = chat.dialog.stay_tags(text, tags)
    assert "숙박 희망" in tags
    assert not any(t == "호텔 필수 미확인" or t.startswith("필수:") for t in tags)


@pytest.mark.parametrize("expression,required,names", [
    ("여행 중 한 끼는 대패삼겹살 식당에서 냉삼을 꼭 먹고 싶어요.", True, {"대패삼겹살", "냉동삼겹살"}),
    ("여행 중 하루는 냉동 삼겹살 맛집에 가 보고 싶어.", False, {"냉동삼겹살"}),
    ("저녁 한 번은 무조건 초밥을 먹을래.", True, {"초밥"}),
])
@pytest.mark.parametrize("position", ["first", "last", "followup"])
def test_one_meal_has_no_hotel_or_date_side_effect(expression, required, names, position):
    if position == "followup":
        turn = request(REQUEST, 3, expression)
    else:
        turn = request(expression + "\n" + REQUEST if position == "first" else REQUEST + "\n" + expression)
    prepared, _ = chat.dialog.prepare(turn)
    state = chat.merge_turns({"turn": prepared})
    assert state["status"] == "ready" and len(state["dates"]) == 3
    assert state["bounds"]["stay_choice"] == "ask" and state["lodging"] == "호텔"
    days = state["bounds"]["request_days"]
    assert days[2]["sleep_until"] == "13:00" and days[2]["start_after"] == "15:00"
    assert days[3]["tasks"] == ["조깅", "체크아웃", "점심", "기념품", "귀가"]
    assert set(days[3]["weather"]["notify"]) == {"비", "눈"}
    meal = state["meal_request"]
    assert meal["times"] == 1 and meal["required"] is required and set(meal["menus"]) == names


@pytest.mark.parametrize("update,expected", [
    ("둘째 밤 숙소는 일단 정하지 말고 장소부터 보여줘", "later"),
    ("둘째 밤도 같은 호텔에서 묵을게.", "same"),
    ("둘째 밤은 다른 숙소로 할게", "other"),
])
def test_second_night_does_not_remove_meal_or_extend_trip(update, expected):
    turn = request(REQUEST, 3, "한 끼는 냉삼을 꼭 먹고 싶어.", update)
    prepared, _ = chat.dialog.prepare(turn)
    state = chat.merge_turns({"turn": prepared})
    assert state["bounds"]["stay_choice"] == expected
    assert state["meal_request"]["menus"] == ["냉동삼겹살"]
    assert len(state["dates"]) == 3


@pytest.mark.parametrize("word,expected", [
    ("먼저 외출하고 자정이 지난 후에 호텔에 처음 입실할래", "late_first"),
    ("낮에 체크인 후 공연 보다가 새벽에 복귀할게요", "return"),
    ("숙소로 심야에 다시 들어갈 거야", "return"),
    ("오후 두 시까지 늦잠 자고 싶어요", ""),
])
def test_arrival_or_reentry(word, expected):
    assert scope.arrival_type([word]) == expected


def test_keep_real_room_requirement_across_meal():
    tags = chat.dialog.stay_tags("객실에 주방과 욕조가 반드시 있는 호텔을 찾아 주세요.")
    tags = chat.dialog.stay_tags("식사는 냉면을 꼭 먹어야 해요.", tags)
    assert set(scope.room_conditions(tags)) == {"주방", "욕조"}
    # 욕조 철회가 주방까지 해제하지 않아야 한다.
    tags = chat.dialog.stay_tags("욕조 조건은 철회할게요.", tags)
    assert scope.room_conditions(tags) == ["주방"]


@pytest.mark.parametrize("scenario", ["none", "split", "same", "disconnect"])
def test_room_needs_same_room_type_not_public_facilities(monkeypatch, scenario):
    """통제된 숙소 응답에서 공용 시설, 서로 다른 방, 같은 방, 장애를 구분한다."""
    room = {"attribute": "욕조", "room": "표본 A", "source": "https://example.org/room", "checked_on": "2026-12-01"}
    evidence = [] if scenario == "none" else [
        room, {**room, "attribute": "주방", "room": "표본 B" if scenario == "split" else "표본 A"}]
    hotel = chat.catalog.Hotel(id="stay:control", name_ko="통제 표본", kind="place", category="호텔", district="중구",
                               facilities=["욕조", "주방"], source="통제 자료", source_url="https://example.org/lab",
                               retrieved_at="2026-12-01T00:00:00+09:00", room_evidence=evidence)
    calls = []

    async def controlled(state, tool):
        calls.append(tool)
        failed = scenario == "disconnect"
        return {"tool": tool, "attempts": state["attempts"] + 1,
                "payload": {} if failed else {"places": [hotel.model_dump()]},
                "failure": "connection" if failed else None}

    monkeypatch.setattr(chat.catalog, "read_hotels", lambda: [hotel])
    monkeypatch.setattr(chat.stay.tourism, "request_mcp", controlled)
    turn = request("서울에서 2박 3일. 객실에 욕조와 주방이 반드시 있는 호텔에서 묵고 싶어요.")
    result = asyncio.run(chat.recommend(turn, None))
    assert calls == ["seoul_hotels"]
    assert result["status"]=="ok" and len(result["options"])==3
    verified = [c for c in result["options"] if not c.get("alternative")]
    for c in result["options"][len(verified):]:
        assert c["alternative"] and c["stay_unconfirmed"]
        assert not any("숙박" in s["place"]["activities"] for d in c["days"] for s in d["stops"])
        assert any("욕조" in text and "주방" in text for text in c["checks"])
    if scenario == "disconnect":
        assert not verified and result["retrieval"][0]["failure"]=="connection"
        assert all(c["alternative_source"]=="reserve" for c in result["options"])
    elif scenario == "same":
        assert len(verified) == 1 and verified[0]==result["options"][0]
        course = result["options"][0]
        assert course["personalization"]["rules"]["booking"] == "unverified"
        assert any("표본 A" in c and "욕조" in c and "주방" in c for c in course["checks"])
    else:
        assert not verified and result["reason_code"] == "partial"
        assert "욕조" in result["message"] and "주방" in result["message"]


@pytest.mark.parametrize("change", [
    {"room": " "}, {"checked_on": "2026-02-30"}, {"source": "근거 없음"},
])
def test_missing_room_basis_is_not_evidence(change):
    fields = dict(room="표본", attribute="욕조", source="https://example.org/room", checked_on="2026-11-13")
    with pytest.raises(ValidationError):
        chat.catalog.RoomEvidence.model_validate({**fields, **change})


def test_meal_stay_saved_and_previewed_without_auto_save(client):
    """실제 stdio MCP → 회원 전용 임시 후보 → P/P&J/J 재편성 → 재로그인 복원."""
    member = enroll(client)
    client.headers["X-PnJ-Account"] = str(member["user"]["id"])
    turn = request(REQUEST + "\n여행 중 한 끼는 대패삼겹살 식당에서 냉동삼겹살을 꼭 먹고 싶어요.")
    data = turn.model_dump(mode="json")
    response = client.post("/api/travel/recommend", json=data)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "ok" and result["options"] and result["stay_question"]
    assert result["retrieval"] and all(not c["failure"] for c in result["retrieval"])
    assert client.get("/api/plans").json()["plans"] == []
    option = result["options"][0]
    meal = option["meal_request"]
    assert meal["required"] and set(meal["menus"]) == {"대패삼겹살", "냉동삼겹살"}
    assert meal["status"] == "unverified" and "메뉴" in meal["reason"]
    lodging = option["days"][0]["lodging_request"]
    assert lodging["place_id"] in option["stop_ids"]
    choice = {"option_id": option["option_id"], "style": "P&J"}
    saved = client.post("/api/plans", json=choice).json()
    url = "/api/plans/" + saved["id"]
    for style in ["P", "P&J", "J"]:
        plan = client.post(url + "/preview", json={"style": style}).json()["course"]
        assert plan["meal_request"] == meal and plan["days"][0]["lodging_request"] == lodging
        assert lodging["place_id"] in plan["stop_ids"]
        assert [d["date"] for d in plan["days"]] == ["2026-12-24", "2026-12-25", "2026-12-26"]
    assert client.post("/api/logout").status_code == 204
    assert client.post("/api/login", json=CREDENTIALS).status_code == 200
    assert client.get(url).json() == saved


def test_nearby_stay_does_not_certify_travel_distance():
    """같은 메뉴·숙소의 근접 희망은 점수나 장소를 바꾸지 않고 이동 미확인만 알린다."""
    near = asyncio.run(chat.recommend(request("호텔은 근처로 잡고, 냉삼은 꼭 먹고 싶어요."), None))
    plain = asyncio.run(chat.recommend(request("호텔을 잡고, 냉삼은 꼭 먹고 싶어요."), None))
    assert near["options"] and near["room_conditions"] == []
    assert [o["stop_ids"] for o in near["options"]] == [o["stop_ids"] for o in plain["options"]]
    assert near["trip_needs"]["nearby_stay"] and "실제 이동 거리와 시간" in near["message"]
    assert not plain["trip_needs"]["nearby_stay"] and "실제 이동 거리와 시간" not in plain["message"]
    pref = chat.dining.extract("식당 근처의 숙소로 찾아줘")
    assert pref.nearby_stay and chat.dining.extract("nearby hotel").nearby_stay
    assert not chat.dining.extract("숙소는 멀어도 괜찮아", pref).nearby_stay
    assert not chat.dining.extract("호텔은 근처가 아니어도 돼").nearby_stay
    assert not chat.dining.extract("호텔 대신 집에서 잘래", pref).nearby_stay


@pytest.mark.parametrize("text,expected", [
    ("냉동 삼겹살로 구성된 두루치기가 주메뉴다.", False),
    ("냉동삼겹살을 사용한 덮밥을 판매한다.", False),
    ("공개 메뉴 냉동삼겹살 / 갈비", True),
])
def test_ingredient_cannot_prove_standalone_dish(text, expected):
    restaurant = chat.catalog.Place(id="sample", kind="place", name_ko="메뉴 표본", category="음식점",
                                    description=text, source="통제 자료", source_url="https://example.org/menu",
                                    retrieved_at="2026-12-01T00:00:00+09:00")
    assert chat.route.supports_menu(restaurant, "냉동삼겹살 식사") is expected


@pytest.mark.parametrize("days,tail,automatic", [
    (1, "", False),
    (3, "", True),
    (3, " 숙소는 이미 예약했어.", False),
    (3, " 숙박은 제외해 줘.", False),
])
def test_automatic_stay_only_for_eligible_trips(days, tail, automatic):
    turn = request("공원에서 산책하고 싶어." + tail, days)
    state = chat.merge_turns({"turn": turn})
    assert state["status"] == "ready"
    assert bool(state["bounds"].get("auto_hotel")) == automatic


@pytest.mark.parametrize("first,kind,check_in", [
    ("춤추고 자정 지나 처음 호텔에 체크인할래.", "late_first", "2026-12-23"),
    ("낮에 체크인하고 나가서 춤추고 자정을 넘겨 돌아올래.", "return", "2026-12-22"),
])
def test_hotel_night_uses_activity_day_even_after_midnight(first, kind, check_in):
    # 심야 첫 입실과 재입실을 앞뒤 장소 순서까지 대조한다.
    turn = request("첫날은 " + first + " 같은 호텔에서 2박할게.").model_copy(
        update={"start_date": "2026-12-22", "end_date": "2026-12-24"})
    result = asyncio.run(chat.recommend(turn, None))
    assert result["options"]
    for course in result["options"]:
        day, second, last = course["days"]
        stay = day["lodging_request"]
        assert (stay["arrival_type"], stay["night"], stay["checkin_date"]) == (kind, day["date"], check_in)
        assert stay["checkout"] == last["date"] and second["stay_over"] == stay["place_id"]
        visits = [p["place"]["id"] for p in day["stops"]]
        assert visits[-1 if kind == "late_first" else 0] == stay["place_id"]


@pytest.mark.parametrize("phrase", [
    "호텔은 알아서 추천해 주고 여행 중 한 끼는 꼭 냉삼 맛집 가고 싶어.",
    "호텔에서 하루 묵고 저녁엔 꼭 냉삼을 먹고 싶어요.",
])
def test_lodging_clause_before_essential_food_without_punctuation(phrase):
    # 숙박과 식사를 쉼표 없이 이어도 숙박 뒤의 식사 강조만 식사에 전달한다.
    state = chat.merge_turns({"turn": request(phrase)})
    assert state["status"] == "ready"
    assert "호텔 필수 미확인" not in state["mind"]["stay_tags"]
    assert state["meal_request"]["menus"] == ["냉동삼겹살"]
    assert state["meal_request"]["required"] is True
