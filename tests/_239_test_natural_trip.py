"""사용자가 제공한 20개 회귀의 입력 → 실제 그래프, 모사한 일별 강수와 장소 → 응답·저장 조건 확인.

[수업 기반] 01_Python/01_basic.py 69~83행 목록과 사전, 08/02 94~110행의 분기.
[PnJ 적용] 테스트 한정 서울 시각을 사용한다. 앱의 달력이나 관광 목록은 수정하지 않는다.
"""
import asyncio
import json
from pathlib import Path

import pytest

from backend import _073_travel_chat as chat
from backend import _237_route_places as source
from tests._233_test_ordered_route import synthetic

DATA = Path(__file__).resolve().parents[1] / "PnJ_12_9" / "pnj_natural_language_cases.json"
SPEC = json.loads(DATA.read_text(encoding="utf-8-sig"))
INPUTS = SPEC["recorded_inputs"]


class Clock(chat.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls.fromisoformat(SPEC["test_now"]).astimezone(tz)


def prepare(monkeypatch, case):
    monkeypatch.setattr(chat, "datetime", Clock)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    mode = case["places"]
    fixture = {"weather":case["weather"]}

    def day(iso, district):
        index = SPEC["weather_fixture_dates"].index(iso)
        value = SPEC["weather_fixture_values"][fixture["weather"]][index]
        if value in ("unknown", "error"):
            return {"status":"network_error" if value == "error" else "outside_forecast"}
        return {"status":"ok", "precipitation_hours":24, "precipitation_types":["비"] if value == "rain" else []}

    monkeypatch.setattr(chat.weather, "forecast_for_day", day)
    # 17의 일반 미술관은 기존 서울 관광 MCP로 조회한다. 검색 결과와 무관하게 이전 여행과의 분리를 검사한다.
    if mode == "museum":
        monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
        return fixture
    if mode in ("ordered_route_complete", "park_and_hotel_only"):
        rows = [synthetic("park", "산책", "산책로")]
        if mode == "ordered_route_complete":
            rows += [synthetic("dinner", "식사", "대표 메뉴는 대패삼겹살입니다."), synthetic("store", "편의점", "편의점")]
    else:
        room = "호텔" if mode.startswith("hotel") else "모텔"
        rows = [synthetic("meal", "식사", "고기와 주류 제공").model_copy(
                    update={"category":"음식점", "activities":["식사","고기 식사","음주"]}),
                synthetic("room", "숙박", "숙박").model_copy(update={
                    "category":room, "activities":["숙박"] + ([] if mode == "motel_tv_unverified" else ["객실 TV"])})]

    async def fake(state, tool):
        assert tool in {"recommendation_candidates", "seoul_hotels"}
        data = chat.catalog.read_hotels() if tool == "seoul_hotels" else rows
        return {"failure":None, "payload":{"places":[p.model_dump() for p in data], "total":len(data)}}

    monkeypatch.setattr(chat.ranking.tourism, "request_mcp", fake)
    return fixture


def play(case, fixture):
    # 074와 같이 전송한 조건만 재사용한다. 명령이나 전송 전 초안을 새 조건에 포함하지 않는다.
    actions = [INPUTS[k] for k in SPEC["start_from"][case["start_from"]]]
    dates = SPEC["initial_state"]["date_range"]
    history, replies = [], []
    for step in actions + case["steps"]:
        if isinstance(step, dict):
            if step.get("new_trip"):
                dates, history = SPEC["initial_state"]["date_range"], []
            elif "replace_weather_fixture" in step:
                fixture["weather"] = step["replace_weather_fixture"]
            else:
                assert "draft" in step
            continue
        request = chat.StyleTurn(text=history[0] if history else step, refinements=history[1:] + [step] if history else [],
                                 start_date=dates[0], end_date=dates[1])
        response = asyncio.run(chat.recommend(request, None))
        assert "활동이나 지역" not in response["message"]
        replies.append(response)
        if not response.get("keep_result"):
            if response["dialog"]["action"] not in {"resume","more"}:
                history.append(step)
            dates = [response["start_date"],response["end_date"]]
    return replies


@pytest.mark.parametrize("case", SPEC["cases"], ids=lambda c:c["id"])
def test_natural_trip(case, monkeypatch):
    i = int(case["id"][-2:])
    replies = play(case, prepare(monkeypatch, case))
    result = replies[-1]
    if i == 18:
        assert result["status"] == "conversation" and not result["options"] and "목적지" in result["message"]
        return
    if i == 17:
        assert not result["trip_needs"] and result["weather_plan"] is None
        assert result["start_date"] == result["end_date"] and "음주" not in result["state"]["desired"]
        assert result["retrieval"] and result["options"]
        return
    if i >= 19:
        steps = result["options"][0]["days"][0]["route_steps"]
        assert [s["kind"] for s in steps] == ["walk","meal","store","hotel"]
        assert "대패삼겹살" in steps[1]["label"]
        assert [bool(s["place_id"]) for s in steps] == ([True]*4 if i == 19 else [True,False,False,True])
        assert all(s["reason"] for s in steps if not s["place_id"])
        return
    needs, forecast = result["trip_needs"], result["weather_plan"]
    assert needs["lodging"] == ("호텔" if i == 12 else "모텔")
    assert needs["tv_required"] == (i == 12)
    assert needs["drink"] == (i not in (9,11,13))
    assert needs["tv"] == (i != 9)
    if i != 9:
        assert needs["meal"] == "고기 식사"
    if i == 13:  # 비 조건이 없는 새 여행
        assert forecast is None
    else:
        assert forecast["rain"] == {8:"withdrawn",9:"preferred"}.get(i,"required")
    assert len(result["retrieval"]) == 1
    if i == 1:
        assert len(replies) == 1 and [result["start_date"], result["end_date"]] == SPEC["initial_state"]["date_range"]
    elif i != 13:
        assert forecast["windows"] == SPEC["expected_date_windows"]
        assert forecast["days"] == 2
    if i in (2,3,7,10,14,15):
        assert forecast["valid_windows"] == [["2026-12-24","2026-12-25"]]
        assert [result["start_date"],result["end_date"]] == forecast["valid_windows"][0]
    if i in (2,3):
        assert not replies[0]["options"] and replies[0]["reason_code"] == "no_dry_dates"
    if i == 4:
        assert not result["options"] and result["reason_code"] == "no_dry_dates"
        assert "기간" in result["message"]
        return
    if i in (5,6,16):
        assert forecast["status"] == "unknown" and "미확인" in forecast["message"]
        assert result["start_date"] is None and result["end_date"] is None
        assert result["options"][0]["weather_pending"]
    if i == 5:
        assert [w["status"] for w in forecast["candidates"]] == ["rain","unknown"]+["rain"]*4
    if i == 7:
        assert replies[-2]["reason_code"] == "forecast_error" and forecast["status"] == "dry"
    if i == 8:
        assert forecast["status"] == "unchecked" and not forecast["checks"]
    if i == 9:
        assert forecast["status"] == "no_match" and "비 예보" in forecast["message"]
    if i == 15:
        assert "모텔" in result["message"] and "다른 숙소" in result["message"]
        assert all("room" not in c["stop_ids"] for c in result["options"])
        return
    # 238에서 조건을 충족한 원안은 여전히 한 건이어야 한다. 나머지는 공개 방문지 대안이다.
    assert result["status"] == "ok" and len(result["options"]) == 3
    assert result["course_coverage"]["original"] == 1
    for option in result["options"][1:]:
        assert option["alternative"] and option["stay_unconfirmed"] and "room" not in option["stop_ids"]
        assert not any(s.get("stay") for s in option["days"])
    course = result["options"][0]
    assert course["stop_ids"] == (["room"] if i == 9 else ["meal","room"])
    if i != 9:
        assert course["room_tv"]["status"] == ("check" if i == 14 else "verified")
        assert ("음주" in course["days"][0]["route_steps"][0]["label"]) == needs["drink"]
        assert "넷플릭스" not in str(course["request_evidence"])


@pytest.mark.parametrize("command", ["응","그렇게 해줘","추천해 줘","그대로 진행해 줘","장소부터 보여 줘","여행코스 짜줘","다른 곳으로"])
def test_continue_from_empty_and_mood(monkeypatch, command):
    """기분 첫 턴에서 말했던 활동도 0건 안내에서 재시도할 때 지우지 않는다."""
    fixture = prepare(monkeypatch, {"places":"supported","weather":"alternating"})
    mood = chat.mood_turn(INPUTS["activity_input"])["state"]
    previous = [INPUTS["follow_up_1"]]
    result = asyncio.run(chat.recommend(chat.StyleTurn(text="", mood=mood, refinements=previous), None))
    assert not result["options"] and result["reason_code"] == "no_dry_dates"
    fixture["weather"] = "one_pair"
    next_turn = chat.StyleTurn(text="", mood=mood, refinements=previous+[command], empty_result=True)
    fresh = asyncio.run(chat.recommend(next_turn, None))
    assert fresh["dialog"]["action"] == "resume" and fresh["options"][0]["stop_ids"] == ["meal","room"]
    assert fresh["trip_needs"] == result["trip_needs"]


def test_day_conflict_and_weekday_from_mood(monkeypatch):
    prepare(monkeypatch, {"places":"supported","weather":"all_dry"})
    mood = chat.mood_turn("다음 주 금요일부터 비 없는 날 1박 2일로 모텔에서 자고 싶어")["state"]
    first = chat.StyleTurn(text="", mood=mood)
    result = asyncio.run(chat.recommend(first,None))
    assert result["weather_plan"]["windows"] == [["2026-12-25","2026-12-26"]]
    conflict = first.model_copy(update={"refinements":["다음 주말에 2박 3일로 바꿔줘"]})
    answer = asyncio.run(chat.recommend(conflict,None))
    assert answer["reason_code"] == "date_conflict" and not answer["retrieval"]


@pytest.mark.parametrize("status", ["ok", "network_error"])
def test_weather_after_replanning(monkeypatch, status):
    """공개 휴무일 때문에 편성 지역이 바뀌면 교체한 지역의 예보만 유효하다."""
    monkeypatch.setenv("PNJ_WEATHER_ENABLED","1")

    def course(area):
        return {"days":[{"stops":[{"place":{"district":area}}]}]}

    def forecast(day, area):
        return {"status":status if area=="강서구" else "ok","precipitation_hours":24,"precipitation_types":[]}

    def replan(state, old, dates):
        return {"options":[course("강서구")],"status":"ok"}

    monkeypatch.setattr(chat.weather,"forecast_for_day",forecast)
    monkeypatch.setattr(chat.dining,"replan",replan)
    plan = chat.weather.parse(["다음주 비 안 오는 날만 1박2일"],None,None,Clock.now().date())
    result = {"options":[course("마포구")],"dining":{"meal":"식사"},"status":"ok","dates":[None,None]}
    report = asyncio.run(chat.align_visits(result,plan))
    assert {r["district"] for r in report["checks"]} == {"강서구"}
    assert report["status"] == ("dry" if status=="ok" else "error")
    assert result["options"][0]["weather_pending"] == (status != "ok")
    assert bool(result["dates"][0]) == (status=="ok")


def test_location_failure_is_not_empty(monkeypatch):
    async def down(state, tool):
        return {"failure":"invalid_result"}

    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    monkeypatch.setattr(chat.ranking.tourism, "request_mcp", down)
    result = asyncio.run(chat.recommend(chat.StyleTurn(text=INPUTS["activity_input"]), None))
    assert result["status"] == "ok" and result["reason_code"] == "partial"
    assert any(call["failure"]=="invalid_result" for call in result["retrieval"])
    assert len(result["options"]) == 3 and all(c["alternative_source"]=="reserve" for c in result["options"])
    assert result["trip_needs"]["tv"] and result["trip_needs"]["drink"]


def test_menu_evidence_and_no_optional_cache(tmp_path):
    assert not source.meat_menu("상호 삼겹살")
    assert not source.meat_menu("공개 메뉴 비건 불고기")
    assert source.meat_menu("공개 메뉴 한우 / 차돌박이")
    row = synthetic("meal","식사","공개 메뉴 돼지갈비").model_dump()
    assert "고기 식사" in source.enrich([row], path=tmp_path/"missing.json")[0]["activities"]


# [수업 기반] 01_Python/01_basic.py 69~83행. 임시 자료에만 출처와 중복 조건을 바꿔 넣는다.
def daily_file(tmp_path, locations=(), coordinates=None):
    path = tmp_path / "daily.json"
    path.write_text(json.dumps(dict(places=locations, coordinates=coordinates or {},
                                    retrieved_at="2026-12-18T08:00:00Z", source="https://example.org/source")),
                    encoding="utf-8")
    return path


def daily_shop(number="1", name="검증 식당"):
    return dict(id="kto:" + number, provider_id=number, name_ko=name, address="서울특별시 중구 가상로 1",
                category="음식점", activities=["식사"], activity_basis="공개 메뉴 불고기",
                source="한국관광공사 TourAPI", source_url="https://example.org/source")


def test_daily_places_preserve_ids_and_other_shops(tmp_path):
    original = daily_shop()
    assert source.daily_places([original], tmp_path / "missing.json") == [original]
    path = daily_file(tmp_path, [daily_shop("1", "번호 충돌"), daily_shop("2"), daily_shop("3","옆집")])
    rows = source.daily_places([original], path)
    assert [p["id"] for p in rows] == ["kto:1", "kto:3"]
    assert rows[0]["name_ko"] == "검증 식당" and rows[0]["activities"] == ["식사"]
    assert rows[1]["activities"] == ["식사", "고기 식사"]


def test_daily_check_source_and_actual_goods(tmp_path):
    hidden = dict(daily_shop(), category="쇼핑", activities=["쇼핑"], activity_basis="판매 품목 기타 서비스")
    assert not source.daily_places([], daily_file(tmp_path, [hidden]))
    with pytest.raises(ValueError, match="공공 자료 근거"):
        source.daily_places([], daily_file(tmp_path, [dict(hidden, source="미상")]))


def test_daily_coordinates_require_same_venue(tmp_path):
    venue = dict(id="sample", name_ko="공개 지점", address="서울특별시 중구 시험로 1",
                 source="서울관광재단 Visit Seoul", source_url="https://english.visitseoul.net/a/b/ENP1234")
    point = dict(name_ko=venue["name_ko"], address=venue["address"], lat=37.58, lon=126.98,
                 source_url="https://korean.visitseoul.net/a/b/KOP1234")
    path = daily_file(tmp_path, coordinates={"sample":point})
    for changes in (dict(address="다른 번지"), dict(name_ko="이전 점포"), dict(source_url="https://example.org/ENP1")):
        assert "lat" not in source.daily_places([{**venue, **changes}], path)[0]
    assert source.daily_places([dict(venue)], path)[0]["lat"] == point["lat"]
    assert source.daily_places([dict(venue, lat=37.52, lon=127.0)], path)[0]["lat"] == 37.52


def test_daily_hours_preserve_overnight_last_order():
    hours, = source.daily_windows("19:00~02:00 (마지막 주문 01:30)")
    assert (hours["open"], hours["close"], hours["last_entry"]) == ("19:00","02:00","01:30")
    for text in ("공휴일 11:30~22:00", "11:30~22:00 (준비시간 15:00~17:00)", "19:00~02:00 (마지막 주문 03:00)"):
        assert not source.daily_windows(text)


def test_daily_catalog_only_by_opt_in(monkeypatch):
    ordinary = chat.catalog.route_places()
    assert "daily" not in chat.catalog.CandidateFilter().model_dump(exclude_defaults=True)
    monkeypatch.setattr(source, "daily_places", lambda records: records[:1])
    assert chat.catalog.route_places(daily=True) == ordinary[:1]
    assert chat.catalog.route_places() == ordinary
