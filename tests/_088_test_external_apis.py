"""공개 예보·개인화 후보 → 키 없이 호출 경계, 자료 확인과 TOP 3 적합도 정책을 검사한다.

[수업 기반] 01_Python/01_basic.py 92~105행 평균·정렬, 02_module.py 19~23행 응답 확인.
"""
import asyncio
from datetime import datetime, timedelta
from fractions import Fraction
from itertools import product
from math import nextafter
from random import Random

from backend import _052_tourism_data as source
from backend import _061_personalization as ranking
from backend import _073_travel_chat as chat
from backend import _083_seoul_weather as weather
from backend import _090_trip_choices as choices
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
        return (not scores, -sum(scores) / len(scores) if scores else 0), priority, order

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
