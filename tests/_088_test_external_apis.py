"""공개 예보·개인화 후보 → 키 없이 호출 경계, 자료 확인과 TOP 3 적합도 정책을 검사한다.

[수업 기반] 01_Python/01_basic.py 92~105행 평균·정렬, 02_module.py 19~23행 응답 확인.
"""
import asyncio
from datetime import date, datetime, timedelta
from fractions import Fraction
from itertools import product
from math import nextafter
from random import Random

import pytest

from backend import _052_tourism_data as source
from backend import _061_personalization as ranking
from backend import _073_travel_chat as chat
from backend import _083_seoul_weather as weather
from backend import _090_trip_choices as choices
from backend import _236_trip_weather as trip
from backend import _260_trip_edit as edit
from backend import _314_edit_weather as weather_chat
from research import _087_api_check as audit


def test_rank_close_scores_without_promoting_another_district():
    def entry(code, score, district, matched):
        return {"place": {"id": code, "district": district}, "conditional": False, "score": score,
                "trace": {"rules": {"required": {}, "avoided": {}}, "positive_coverage": {"matched": matched}}}
    rows = [entry("A", .90, "중구", ["산책"]), entry("B", .89, "중구", ["산책"]),
            entry("C", .88, "종로구", ["산책", "체험"]), entry("D", .87, "강남구", ["산책", "체험"]),
            entry("E", None, "마포구", []), entry("F", 0.0, "마포구", [])]
    selected = ranking.select_by_fit(rows)
    assert [(c["rank"], c["place"]["id"]) for c in selected] == [(1, "A"), (2, "B"), (3, "C")]
    assert [c["place"]["id"] for c in ranking.select_by_fit(rows, 6)][-2:] == ["F", "E"]


def test_trip_choices_match_exhaustive_product_order():
    """작은 일정은 전부 조합해 실제 추천이 쓰는 지연 정렬의 순위와 누락·중복을 대조한다."""
    rng = Random(20261211)
    kinds = ("direct", "nearby", "discovery")

    def sample(day, i, random_scores):
        # 세 방문지가 한 공통 접두어로 시작하더라도 1·2·3곳짜리 코스의 동점은 재현돼야 한다.
        ids = [f"공원{day}", f"도서관{day}", f"미술관{day}"][:i + 1]
        return {"stop_ids": ids, "match_kind": rng.choice(kinds) if random_scores else "direct",
                "personalization": {"score": rng.choice([None, 0, .25, .75, .75, 1]) if random_scores else .5,
                                    "priority": [rng.randrange(2) for _ in range(3)] if random_scores else [0, 0, 0]},
                "cost": {"known_won": rng.choice([0, 1000, 2000])}}

    def expected_key(parts):
        info = [p["personalization"] for p in parts if p]
        scores = [Fraction(row["score"]) for row in info if row["score"] is not None]
        priority = tuple(sum(row["priority"][j] for row in info) for j in range(3))
        order = tuple(tuple(p["stop_ids"]) if p else () for p in parts)
        return (not scores, -sum(scores) / len(scores) if scores else 0), priority, tuple(not visit for visit in order), order

    def cost(parts):
        return sum(p["cost"]["known_won"] for p in parts if p)

    for scenario in range(32):
        days = [[sample(day, i, scenario != 0) for i in range(3)] for day in range(3)]
        for candidates in days:
            rng.shuffle(candidates)
        if scenario % 4 == 1:
            days[1] = [None]  # 고정된 자유 일정
        if scenario % 4 == 2:
            days[2] = []      # 그날 이용 가능한 후보가 없는 경우
        for flexible in (False, True):
            if flexible:
                # 희망한 활동을 전체 기간 중 한 날짜에만 배치한다.
                layouts = [[day if index == active else [None] for index, day in enumerate(days)]
                           for active, row in enumerate(days) if any(row)]
            else:
                layouts = [days]
            for allowed in (set(kinds), {"direct"}, {"nearby"}, {"discovery"}):
                budget = None if scenario % 2 == 0 else 2000
                expected = []
                for layout in layouts:
                    for parts in product(*layout):
                        labels = [p["match_kind"] for p in parts if p]
                        if not labels or (budget is not None and cost(parts) > budget):
                            continue
                        kind = max(labels, key=kinds.index)
                        if kind in allowed:
                            expected.append(expected_key(parts))
                # 090은 그룹 전체의 최소 비용만 거르고 개별 조합의 예산은 073에서 한 번 더 검사한다.
                actual = [expected_key(parts) for _, parts in choices.ordered_choices(days, flexible, allowed, budget)
                          if budget is None or cost(parts) <= budget]
                assert actual == sorted(expected), (scenario, flexible, allowed, budget)


def test_scored_days_keep_raw_precision_until_display():
    def option(ident, score):
        return {"stop_ids": [ident], "personalization": {"score": score, "priority": [0, 0, 0]},
                "cost": {"known_won": 0}}

    # 0.5보다 바로 다음 큰 실수는 두 날의 1.0과 더하는 과정에서 일반 float로는 차이가 사라진다.
    days = [[option("A", .5), option("Z", nextafter(.5, 1))], [option("B", 1.)], [option("C", 1.)]]
    ordered = list(choices.ordered_choices(days, False, {"direct"}, None))
    assert [parts[0]["stop_ids"][0] for _, parts in ordered] == ["Z", "A"]
    assert ordered[0][0][0] < ordered[1][0][0]


def test_forecast_uses_public_district_once_per_booked_day(monkeypatch, tmp_path):
    calls = []
    def fake(day, area):
        calls.append((day, area))
        return {"date": day, "status": "network_error"}
    monkeypatch.setattr(source, "ROOT", tmp_path)
    (tmp_path / ".env").write_text("PNJ_WEATHER_ENABLED=0\n", encoding="utf-8")
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    monkeypatch.setattr(chat, "forecast_for_day", fake)
    def course(area):
        return {"days": [{"date": "2026-12-12", "stops": [{"place": {"district": area}}]},
                         {"date": "2026-12-13", "stops": [], "free_day": True}]}
    result = asyncio.run(chat.trip_forecasts([course("마포구"), course("중구")]))
    assert calls == [("2026-12-12", None)] and result[0]["status"] == "network_error"
    calls.clear()
    assert asyncio.run(chat.trip_forecasts([{"days": [{"date": None, "stops": []}]}])) == []
    monkeypatch.delenv("PNJ_WEATHER_ENABLED")
    assert asyncio.run(chat.trip_forecasts([course("종로구")])) == [] and not calls


def test_empty_dates_and_cache_do_not_spend_quota(monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "_cache", {})
    def download(grid, issued, key):
        calls.append(grid)
        return "quota_exceeded", []
    monkeypatch.setattr(weather, "_download", download)
    monkeypatch.setattr(weather, "configured_key", lambda name: "test-only")
    assert weather.forecast_for_day(None)["status"] == "undated"
    today = datetime.now(weather.KST).date()
    assert weather.forecast_for_day((today + timedelta(days=14)).isoformat())["status"] == "outside_forecast"
    assert weather.forecast_for_day(today.isoformat(), "미확인")["status"] == "unsupported_area"
    assert not calls
    for area in ("마포구", "서대문구"):
        assert weather.forecast_for_day(today.isoformat(), area)["status"] == "quota_exceeded"
    assert len(calls) == 1


def test_local_key_presence_never_reports_authentication(monkeypatch):
    for value, expected in [(None, "미설정"), ("YOUR_example", "예시 또는 참조"), ("test-only", "설정됨")]:
        monkeypatch.setattr(audit, "configured_key", lambda name: value)
        assert audit.present("NAVER_CLIENT_ID") == expected
    monkeypatch.setattr(audit, "configured_key", lambda name: None)
    assert audit.check_hub("trend") == {"status": "not_configured"}


# 다음 검사는 날씨 발표·응답을 모사한다. 실서비스 날씨와 회원 DB를 읽지 않는다.
@pytest.mark.parametrize("words, expected", [
    (["여행 중 비가 내리지 않는 날만 골라요", "기존 조건 유지"], "required"),
    (["비 온다고? 진짜 아쉽다."], None),
    (["다음 주는 가급적 비 예보 없는 날로"], "preferred"),
    (["비 오면 안 돼", "비가 오더라도 상관없어요"], "withdrawn"),
    (["비는 안 오는 날", "비 조건은 빼지 말아 주세요"], "required"),
    (["비가 안 올 때만", "티비는 상관없어요", "술은 빼 주세요"], "required"),
    (["무조건 비가 오지 않는 날", "가능하면 비를 피해 주세요"], "preferred"),
    (["가능하면 비가 안 왔으면 좋겠어요", "비와도 괜찮아", "비 없는 날만"], "required"),
    # 12차-9 추가 표현의 첫 실행 이후 보완한 회귀 항목이다.
    (["비만 안 왔으면 좋겠어"], "preferred"),
    (["비 없는 날만", "비 오는 날도 상관없어"], "withdrawn"),
    (["비가 내리는 날이라도 괜찮아요"], "withdrawn"),
    (["비가 안 와야 해", "비가 오는 날도 괜찮지는 않아"], "required"),
])
def test_rain_revisions_apply_only_to_weather(words, expected):
    assert trip.parse(words, None, None)["rain"] == expected


def test_next_week_windows_and_reset():
    today = date(2026, 12, 17)
    first = trip.parse(["비 오는 날은 제외해 줘"], "2026-12-22", "2026-12-24", today)
    assert first["windows"] == [["2026-12-22", "2026-12-24"]]
    plan = trip.parse(["담주 중 이틀로", "여행 코스 짜줘"], first["start"], first["end"],
                      today, rain=first["rain"])
    assert plan["windows"] == [[f"2026-12-{day}", f"2026-12-{day+1}"] for day in range(21, 27)]
    assert plan["start"] is None and plan["end"] is None and plan["rain"] == "required"
    new_trip = trip.parse(["당일치기로"], None, None, today)
    assert new_trip["days"] == 1 and new_trip["rain"] is None and not new_trip["flexible"]
    plan = trip.parse(["다음 주말에 1박"], None, None, date(2026, 12, 27))
    assert plan["windows"] == [["2027-01-02", "2027-01-03"]]


@pytest.mark.parametrize("words, expected", [
    (["다음 주 금요일 1박 2일"], [(25, 26)]),
    (["담주 월요일이나 수요일 중 하루 당일치기"], [(21, 21), (23, 23)]),
    (["다음 주 평일만 이틀 일정"], [(21, 22), (22, 23), (23, 24), (24, 25)]),
    (["다음 주 수요일부터 금요일까지 중 이틀"], [(23, 24), (24, 25)]),
    (["다음주 아무 때나 1박", "주말로 부탁해요"], [(26, 27)]),
    (["다음 주말 2박3일"], []),
    (["다음주 금요일 1박", "금요일 말고 화요일로"], [(22, 23)]),
])
def test_next_week_subsets_and_followup(words, expected):
    today = date(2026, 12, 17)
    result = trip.parse(words, "2026-12-22", "2026-12-24", today)
    assert result["flexible"] and result["start"] is None and result["end"] is None
    assert result["windows"] == [[f"2026-12-{a}", f"2026-12-{b}"] for a, b in expected]
    # 첫 감정 입력에서 나온 구조화된 요일만 있어도 원문 없이 같은 후보가 나와야 한다.
    follow = trip.parse(["같은 조건으로"], None, None, today, flexible=True, days=result["days"],
                        week_days=result["week_days"], week_end=result["week_end"])
    assert follow["windows"] == result["windows"]


@pytest.mark.parametrize("failure", ["network_error", "authorization_error", "quota_exceeded", "provider_error"])
def test_only_transient_connection_failures_expire_early(monkeypatch, failure):
    now = datetime(2026, 12, 17, 19, tzinfo=weather.KST)
    monkeypatch.setattr(weather, "_cache", {})
    monkeypatch.setattr(weather, "_medium_cache", {})
    monkeypatch.setattr(weather, "configured_key", lambda _: "test-only")
    calls = []
    elapsed = 0

    def simulate(endpoint, params):
        calls.append(endpoint)
        if calls.count(endpoint) == 1:
            return failure, []
        return "ok", [{"regId": "11B00000", "wf5Am": "흐림"}]

    def check():
        first = weather._records_for((60, 127), weather.latest_issue(now), "test-only")[0]
        second = weather.medium_forecast("2026-12-22", now)["status"]
        assert first == second
        return first

    monkeypatch.setattr(weather, "monotonic", lambda: elapsed)
    monkeypatch.setattr(weather, "_request", simulate)
    assert check() == failure
    elapsed = 4
    assert check() == failure and len(calls) == 2
    elapsed = 5
    if failure == "network_error":
        assert check() == "ok"
    else:
        assert check() == failure and len(calls) == 2
        elapsed = 299
        assert check() == failure and len(calls) == 2
    elapsed = 300
    assert check() == "ok" and len(calls) == 4


def test_daily_coverage_uses_distinct_valid_pty_only():
    now = datetime(2026, 12, 17, 12, tzinfo=weather.KST)
    issued = weather.latest_issue(now)
    sample = {"fcstDate": "20261218", "baseDate": "20261217", "baseTime": "1100", "nx": 60, "ny": 127}

    def decision(rows):
        summary = weather._summary(rows, (60, 127), issued, date(2026, 12, 18), now)
        return trip.day_status({"status": "ok", **summary})

    pty = [{**sample, "fcstTime": f"{hour:02}00", "category": "PTY", "fcstValue": "0"} for hour in range(24)]
    pop = [{**row, "category": "POP", "fcstValue": "20"} for row in pty]
    assert decision(pty + pop) == "dry"
    assert decision(pop) == "unknown"
    assert decision(pty[:23] + [pty[0], {**pty[23], "nx": 61}] + pop) == "unknown"
    assert decision(pty[::3]) == "unknown"
    assert decision(pty + [{**pty[0], "fcstValue": "1"}]) != "dry"
    for code in ("1", "2", "4"):
        assert decision([{**pty[0], "fcstValue": code}]) == "rain"
    assert decision([{**pty[0], "fcstValue": "3"}]) == "unknown"


def test_all_visited_grids_every_day_and_retry(monkeypatch):
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    plan = trip.parse(["다음 주 비가 안 오는 날만 이틀 일정"], None, None, date(2026, 12, 17))
    areas = ["중구", "중구", "서초구"]
    calls = []
    blocked = {"21", "22", "23", "26", "27"}

    def fake(day, district):
        calls.append((day, district))
        rain = district == "서초구" and day[-2:] in blocked
        return {"status": "ok", "precipitation_types": ["비"] if rain else [], "precipitation_hours": 24}

    monkeypatch.setattr(trip, "forecast_for_day", lambda *_: {"status": "network_error"})
    failed = trip.evaluate(plan, areas)
    assert failed["status"] == "error" and not failed["start"]
    monkeypatch.setattr(trip, "forecast_for_day", fake)
    result = trip.evaluate(plan, areas)
    assert len(calls) == len(set(calls)) == 14
    assert result["valid_windows"] == [["2026-12-24", "2026-12-25"]]
    assert result["status"] == "dry"
    blocked.add("25")
    assert trip.evaluate(plan, areas)["status"] == "no_match"
    soft = trip.evaluate({**plan, "rain": "preferred"}, areas)
    assert soft["status"] == "no_match" and soft["start"] and "비 예보" in soft["message"]
    calls.clear()
    assert trip.evaluate({**plan, "rain": "withdrawn"}, areas)["status"] == "unchecked"
    assert not calls
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    assert trip.evaluate(plan, areas)["status"] == "unknown" and not calls


def test_capital_area_outlook_is_context_not_local_confirmation(monkeypatch):
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    now = datetime(2026, 12, 17, 19, tzinfo=weather.KST)
    monkeypatch.setattr(weather, "configured_key", lambda _: "test-only")
    monkeypatch.setattr(weather, "_medium_cache", {})
    calls = []

    def request(endpoint, params):
        calls.append((endpoint, params["tmFc"], params["regId"]))
        return "ok", [{"regId": "11B00000", "wf5Am": "맑음", "wf5Pm": "흐림", "wf6Am": "맑음", "wf6Pm": "흐림"}]

    monkeypatch.setattr(weather, "_request", request)
    monkeypatch.setattr(trip, "medium_forecast", lambda day: weather.medium_forecast(day, now))
    monkeypatch.setattr(trip, "forecast_for_day", lambda *_: {"status": "outside_forecast", "source_url": weather.SOURCE})
    plan = trip.parse(["비 안 오는 날만"], "2026-12-22", "2026-12-23", now.date())
    result = trip.evaluate(plan, ["동작구", "마포구"])
    assert calls == [(weather.MEDIUM_ENDPOINT, "202612171800", "11B00000")]
    assert len(result["outlooks"]) == 2 and not result["valid_windows"] and result["status"] == "unknown"
    assert "수도권" in result["message"]


def test_route_districts_can_disagree(monkeypatch):
    """둘째 날 숙소 주변의 비 예보를 다른 코스의 식사 장소 예보로 대체하지 않는다."""
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    plan = trip.parse(["비 안 오는 날만"], "2026-12-22", "2026-12-23", date(2026, 12, 17))

    def option(*areas):
        return {"days": [{"stops": [{"place": {"district": area}} for area in areas]}]}

    options = [option("서초구", "강북구"), option("서초구"), option("관악구")]
    day_two = {"강북구": ["소나기"], "서초구": [], "관악구": None}

    def local(day, district):
        types = [] if day.endswith("22") else day_two[district]
        return {"status": "ok", "precipitation_types": types, "precipitation_hours": 24}

    monkeypatch.setattr(trip, "forecast_for_day", local)
    result = trip.evaluate_routes(plan, options)
    assert result["status"] == "dry" and result["eligible"] == [1]
    assert result["candidates"][0]["routes"] == ["rain", "dry", "unknown"]
    assert "강북구" not in result["message"] and len(result["checks"]) == 6
    day_two["서초구"] = ["비"]
    partial = trip.evaluate_routes(plan, options)
    assert partial["status"] == "unknown" and partial["eligible"] == [2]
    day_two["관악구"] = ["비/눈"]
    blocked = trip.evaluate_routes(plan, options)
    assert blocked["status"] == "no_match" and blocked["eligible"] == []
    assert trip.evaluate_routes({**plan, "rain": "preferred"}, options)["eligible"] == [0, 1, 2]
    assert trip.evaluate_routes(plan, [], "관악구")["eligible"] == []


def test_week_winner_uses_same_two_days_for_all_eligible_routes(monkeypatch):
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    plan = trip.parse(["다음 주 비 안 내리는 날만 1박"], None, None, date(2026, 12, 17))
    options = [{"days": [{"stops": [{"place": {"district": area}}]}]} for area in ["마포구", "강남구"]]

    def local(day, district):
        possible = {"마포구": ("21", "22", "23"), "강남구": ("22", "23", "24")}
        return {"status": "ok", "precipitation_types": [] if day[-2:] in possible[district] else ["비"],
                "precipitation_hours": 24}

    monkeypatch.setattr(trip, "forecast_for_day", local)
    result = trip.evaluate_routes(plan, options)
    assert len(result["valid_windows"]) == 3
    assert result["start"] == "2026-12-22" and result["end"] == "2026-12-23"
    assert result["eligible"] == [0, 1]


@pytest.fixture
def weather_trip(monkeypatch):
    """강수 원자료와 한국 시각만 통제한다. 실제 API 인증이나 회원 자료는 사용하지 않는다."""
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 22, 0, 12, tzinfo=weather.KST).astimezone(tz)

    monkeypatch.setattr(weather_chat, "datetime", Clock)
    monkeypatch.setattr(weather, "datetime", Clock)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    monkeypatch.setattr(weather, "configured_key", lambda _: "test-only")
    monkeypatch.setattr(weather, "_cache", {})
    def unexpected(*args):
        pytest.fail("조회 불필요한 경로에서 외부 기상 요청 발생")
    monkeypatch.setattr(weather, "_download", unexpected)
    return {"days": [
        {"day_index": i, "date": f"2026-12-{21+i}", "stops": [
            {"place": {"id": str(i), "district": "마포구"}}]}
        for i in range(1, 4)
    ]}


def ask_weather(plan, text, lang="ko", **kwargs):
    req = edit.Edit(kind="plan", id="trial", chat=True, text=text, day=3, lang=lang, **kwargs)
    question = weather_chat.question(req)
    assert question
    result = weather_chat.answer(req, plan, question)
    assert result["ask"] == "weather" and not result.get("token")
    return result


@pytest.mark.parametrize("text,days", [
    ("내가 여행하는 동안 비가 오려나?", [1, 2, 3]),
    ("여행하는 기간동안 비가 오는지 안오는지 알려줘", [1, 2, 3]),
    ("여행 당일 날씨 어때?", [1, 2, 3]),
    ("비 올 확률은?", [1, 2, 3]),
    ("셋째 날 눈 와?", [3]),
    ("첫날 말고 둘째 날에 눈 소식 있을까?", [2]),
    ("12/23 강수확률은?", [2]),
    ("오늘과 내일 기온", [1, 2]),
    ("2026-12-24 서울에 비 안 올까?", [3]),
    ("Will it rain during my trip?", [1, 2, 3]),
    ("Snow on the third day?", [3]),
    ("What’s the weather like on day 2?", [2]),
])
def test_forecast_uses_trip_dates_not_open_tab(weather_trip, text, days):
    en = text.isascii() or "weather" in text
    result = ask_weather(weather_trip, text, "en" if en else "ko")
    assert [n for n in range(1,4) if f"12/{n+21}" in result["message"]] == days
    assert ("disabled" if en else "꺼져") in result["message"]
    assert "마포구" in result["message"] and result["preserve_proposal"]


@pytest.mark.parametrize("text", [
    "오늘 점심까지 다녀왔어. 비가 와서 산책만 실내로 바꿔 줘.",
    "갈비가 오는 식당", "숙박비가 올라?", "Which train goes there?",
    "사진 있는 숙소로 교체해 줘", "비 맞지 않게 실내로 부탁해",
    "비 오면 근처에서 잠깐 쉬고 싶어",
])
def test_weather_does_not_intercept_actual_edit_or_other_topics(text):
    req = edit.Edit(kind="plan", id="trial", chat=True, text=text, day=2)
    assert weather_chat.question(req) is None


def test_planning_weather_is_not_the_current_forecast(weather_trip, monkeypatch):
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    text = "이 여행코스들은 비가 안온다는 가정하에 짜여진건가?"
    message = ask_weather(weather_trip, text)["message"]
    assert message == "이 코스를 만들 때 비 예보를 반영했는지는 확인할 수 없어요."
    weather_trip["days"][1]["weather"] = dict(status="irrelevant", avoid=[], notify=[])
    weather_trip["days"][2]["weather"] = dict(status="unknown", avoid=["눈", "비"], notify=["눈", "비"])
    message = ask_weather(weather_trip, text)["message"]
    assert "2일차 · 날씨 제한이 없었어요" in message
    assert "3일차 · 눈·비 피하기 선호" in message and "미확인" in message
    assert "완료" not in message
    assert "no weather restriction" in ask_weather(weather_trip, "Did you assume no rain on day 2?", "en")["message"]
    weather_trip["days"][2]["weather"]["status"] = "risk"
    assert "강수 예보가 있었어요" in ask_weather(weather_trip, text)["message"]


def test_weather_does_not_change_hotel_context_or_request_notifications(weather_trip):
    ctx = edit.Conversation(topic="stay", day=1, hotel_ids=["x", "y"], selected="y", wide=True)
    result = ask_weather(weather_trip, "셋째 날 비나 눈이 오면 알려줘", context=ctx)
    assert result["context"] == ctx.model_dump() and result["preserve_proposal"]
    assert "알림을 보낼 수는 없어요" in result["message"] and "12/22" not in result["message"]
    conditional = ask_weather(weather_trip, "비 오면 실내로 바꿔줘", context=ctx)
    assert not conditional["preserve_proposal"] and "실내 대안" in conditional["message"]
    assert [item["text"] for item in conditional["choices"]] == [f"{i}일차 실내로 바꿔 줘" for i in (1,2,3)]


@pytest.mark.parametrize("status,word", [("network_error", "실패"), ("no_data", "자료가 없"),
                                        ("invalid_result", "실패"), ("authorization_error", "실패")])
def test_weather_failures_past_or_future_do_not_imply_dry(weather_trip, monkeypatch, status, word):
    calls = []
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    monkeypatch.setattr(weather, "_download", lambda grid, *_: (calls.append(grid) or status, []))
    weather_trip["days"][0]["date"] = "2026-12-19"
    weather_trip["days"][2]["date"] = "2027-01-05"
    message = ask_weather(weather_trip, "비가 올지 알려줘")["message"]
    assert word in message and "이미 지난" in message and "기간 밖" in message
    assert "0%" not in message and "맑" not in message and "강수 예보 없음" not in message
    assert calls == [weather.GRIDS["마포구"]]


def test_partial_hour_types_and_probability_are_independent(weather_trip, monkeypatch):
    calls = []
    def download(grid, issued, key):
        calls.append(grid)
        values = [("12", "PTY", "1"), ("13", "PTY", "1"), ("15", "PTY", "1"),
                  ("16", "PTY", "2"), ("17", "PTY", "3"), ("18", "POP", "60"), ("18", "TMP", "2")]
        return "ok", [dict(fcstDate=stamp, baseDate=issued.strftime("%Y%m%d"), baseTime=issued.strftime("%H%M"),
                           fcstTime=hour+"00", nx=grid[0], ny=grid[1], category=cat, fcstValue=code)
                      for stamp in ("20261222", "20261223", "20261224") for hour, cat, code in values
                      if stamp != "20261224" or cat == "POP"]
    monkeypatch.setattr(weather, "_download", download)
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "1")
    # 마포와 서대문은 같은 발표·격자다. 성북은 별도 격자이고 둘째 날에만 방문한다.
    for area in ("서대문구", "성북구"):
        weather_trip["days"][1]["stops"].append({"place": {"id": area, "district": area}})
    message = ask_weather(weather_trip, "여행 중에 비 오겠지?")["message"]
    assert "비 12:00–13:00, 15:00" in message and "비/눈 16:00" in message and "눈 17:00" in message
    assert "기상청 단기예보 · 12/21 23:00 발표" in message and "2℃" in message
    assert "3일차 12/24 마포구 · 강수 형태 미확인" in message and "강수확률 60%" in message
    assert message.count("성북구") == message.count("서대문구") == 1
    assert "강수 예보 없음" not in message
    assert "Rain/snow 16:00" in ask_weather(weather_trip, "Rain forecast?", "en")["message"]
    assert calls == [weather.GRIDS["마포구"], weather.GRIDS["성북구"]]
