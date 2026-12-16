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


def test_no_profile_vs_neutral_profile_and_no_activity_evidence():
    rows = [place("exhibition", ["전시"]), place("walk", ["산책"])]
    filters = catalog.SearchFilter()
    mind = MindState(emotions=["슬픔"])
    unscored = ranking.rank_candidates(rows, mind, filters, None, expanded=True)
    assert all(c["score"] is None for c in unscored["recommendations"])
    neutral = ranking.rank_candidates(rows, mind, filters, dict.fromkeys(ranking.TRAITS, 50), expanded=True)
    for c in neutral["recommendations"]:
        components = c["trace"]["components"]
        assert c["score"] == .5
        assert components["profile"]["effective_weight"] == 1
        assert all(components[key]["value"] is None for key in ["activity", "mood", "semantic"])
        assert c["trace"]["positive_coverage"] == {"matched": [], "requested": []}


def test_same_name_and_address_spacing_does_not_duplicate_facilities():
    rows = [place(key, ["전시"], name_ko=name, address=address)
            for key, name, address in [("A", "시험 전시관", "서울 종로구 1"),
                                       ("B", "시험전시관", "서울 종로구  1"),
                                       ("C", "두번째 전시관", "서울 종로구 1")]]
    result = ranking.rank_candidates(rows, MindState(desired=["전시"]), catalog.SearchFilter(), None)
    assert [c["place"]["id"] for c in result["recommendations"]] == ["A", "C"]
    assert result["excluded_counts"]["같은 장소"] == 1


def test_expanded_pool_preserves_constraints_and_compares_one_activity_scale(monkeypatch):
    """금주 춤 희망에서 직접 참여·청음 대안·무관한 장소의 구분과 사용한 가중치를 검증한다."""
    rows = [place("lesson", ["춤", "음주 없는 활동"]), place("listen", ["음악 감상", "음주 없는 활동"]),
            place("bar", ["음악 감상", "음주"]), place("shop", ["쇼핑", "음주 없는 활동"]),
            place("members", ["춤", "음주 없는 활동"], reservation="이용 자격 확인 필요")]
    calls = install_transport(monkeypatch, rows)
    monkeypatch.setattr(graph.embedding, "semantic_scores", lambda *_: ({}, "unused"))
    def select(text):
        req = graph.tourism.TourismRequest(text=text)
        result = asyncio.run(graph.recommendation_state(req, {"E4": 50}, expanded=True))
        return result["ranked"]
    regular = select("술 없이 춤추고 싶어")
    main = regular["recommendations"]
    assert [c["place"]["id"] for c in main] == ["lesson", "listen"]
    assert [c["match_kind"] for c in main] == ["direct", "nearby"]
    assert main[0]["trace"]["components"]["activity"]["value"] == 1
    assert main[1]["trace"]["components"]["activity"]["value"] == 0
    assert main[0]["score"] == pytest.approx((.4 + .2 * .5) / .6)
    assert main[1]["score"] == pytest.approx(.2 * .5 / .6)
    assert "춤" in main[1]["match_reason"] and "음악 감상" in main[1]["match_reason"]
    assert all(c["trace"]["rules"]["avoided"]["음주"] == "clear" for c in main)
    assert not regular["discovery"]
    assert [c["place"]["id"] for c in select("술 없이 꼭 춤을 추고 싶어")["recommendations"]] == ["lesson"]
    assert [c["place"]["id"] for c in select("술 없이 춤만 추고 싶어")["recommendations"]] == ["lesson"]
    assert any(args.get("tags") for _, args in calls) and any(not args.get("tags") for _, args in calls)


def test_discovery_needs_a_verified_trait_or_current_state():
    rows = [place("gallery", ["전시"]), place("dance", ["춤"]), place("shop", ["쇼핑"])]
    def run(profile, emotions=()):
        return ranking.rank_candidates(rows, MindState(desired=["전시"], emotions=list(emotions)),
                                       catalog.SearchFilter(), profile, expanded=True)
    assert not run({"E4": 50})["discovery"]
    result = run({"E4": 80})
    assert [c["place"]["id"] for c in result["recommendations"]] == ["gallery"]
    first, = result["discovery"]
    assert first["place"]["id"] == "dance" and first["match_kind"] == "discovery"
    assert "활동성" in first["match_reason"] and "춤" in first["match_reason"]
    assert [c["place"]["id"] for c in run(None, ["설렘"])["discovery"]] == ["dance"]


def test_self_reported_minor_admission_requires_evidence():
    for text in ("만 17세인데 음악 듣고 싶어", "고등학생인데 춤추고 싶어", "I'm 16, I want to dance."):
        assert "미성년 입장" in graph.experience.extract_experience(text).required
    for text in ("만 19세인데", "I'm 2 days into my trip", "we are 8 friends"):
        assert "미성년 입장" not in graph.experience.extract_experience(text).required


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
                           "gender": "other", "age": 30, "country": "KR", "region": "서울",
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


def test_distinguish_social_night_out_from_class_and_drinks(monkeypatch):
    rows = [
        place("lesson", ["춤", "사교", "음주 없는 활동", "댄스 수업", "K-POP"]),
        place("bar", ["음주"]), place("floor", ["클럽", "자유 댄스", "춤", "음주"]),
        place("social", ["클럽", "자유 댄스", "춤", "음주", "사교"]),
        place("meetup", ["교류 프로그램", "사교"]), place("quiet", ["조용한 음악 감상", "음악 감상"]),
    ]
    install_transport(monkeypatch, rows)
    def compare(text):
        result = asyncio.run(graph.run_recommendations(graph.tourism.TourismRequest(text=text), None, "current"))
        return result, [r["place"]["id"] for r in result["recommendations"]]
    combined, found = compare("술을 마시며 춤추고 사람들과 어울리고 싶어.")
    assert found == ["social", "floor"]
    assert combined["experience_intent"]["primary"] == ["음주", "춤"]
    assert combined["experience_intent"]["preferred"] == ["교류 프로그램"]
    assert compare("K-POP 안무를 배우고 싶어.")[1] == ["lesson"]
    assert compare("술 없이 춤추고 싶어.")[1] == ["lesson"]
    assert compare("사람들과 어울리고 새로운 친구를 만나고 싶어.")[1] == ["meetup"]
    assert compare("조용하게 음악을 감상하고 싶어.")[1] == ["quiet"]
    assert compare("피곤하지만 밤에는 신나게 놀고 싶어.")[1] == []


def test_carry_nightlife_context_without_reapplying_withdrawn_wish():
    first = graph.experience.extract_experience("클럽에서 춤추고 싶어")
    second = graph.experience.extract_experience("클럽 말고 조용하게 음악을 감상하고 싶어")
    merged = graph.experience.merge_experience(first.model_dump(), second, replacing=True)
    assert merged.primary == ["조용한 음악 감상"] and merged.avoided == ["클럽"]
    assert graph.experience.core_evidence(merged) == ["조용한 음악 감상"]


def test_local_roles_and_explicit_admission_restrictions(monkeypatch):
    rows = [
        place("all", ["춤", "클럽", "자유 댄스"], reservation="모든 연령 입장 가능."),
        place("adult", ["춤", "클럽", "자유 댄스"], reservation="만 19세 이상, 신분증 필수."),
        place("dj", ["춤", "클럽", "자유 댄스"], reservation="2026-12-11 DJ 회차는 19세 이상이며 입장료는 20,000원."),
    ]
    calls = install_transport(monkeypatch, rows)
    first = graph.prepare_request({"request": graph.tourism.TourismRequest(text="술은 안 마시고 클럽에서 춤추고 싶어")})
    assert first["core_activities"] == ["자유 댄스", "클럽"] and first["filters"].avoided == ["음주"]
    second = graph.prepare_request({"request": graph.tourism.TourismRequest(text="꼭 음악을 듣고 싶고 가능하면 술도")})
    assert second["filters"].required == ["음악 감상"] and second["soft_conditions"] == ["음주"]
    third = graph.prepare_request({"request": graph.tourism.TourismRequest(text="클럽은 싫고 술 없이 춤추고 싶어")})
    assert set(third["filters"].avoided) == {"클럽", "음주"} and "클럽" not in third["public_filter"].tags
    other = graph.experience.extract_experience("술은 꼭 마시고 춤추며 사람들과 어울리고 싶어")
    assert graph.experience.merge_experience({}, other).preferred == ["교류 프로그램"]

    def run(text, day=None):
        req = graph.tourism.TourismRequest(text=text, date=day)
        result = asyncio.run(graph.run_recommendations(req, None, "current"))
        return {c["place"]["id"]: c for c in result["recommendations"]}
    for text in ("미성년자인데 클럽에서 춤추고 싶어", "19세 미만도 입장 가능해야 해. 클럽에서 춤추고 싶어"):
        assert set(run(text, "2026-12-11")) == {"all"}
        assert set(run(text, "2026-12-12")) == {"all"}  # 입장이 확인된 장소가 있으면 우선한다.
    assert set(run("나는 미성년자가 아니야. 클럽에서 춤추고 싶어", "2026-12-11")) == {"adult", "all", "dj"}
    assert all("미성년 입장" not in args.get("tags", []) for _, args in calls)
    install_transport(monkeypatch, rows[1:])
    assert not run("미성년자인데 클럽에서 춤추고 싶어", "2026-12-11")
    later = run("미성년자인데 클럽에서 춤추고 싶어", "2026-12-12")
    assert set(later) == {"dj"} and later["dj"]["conditional"]
    assert later["dj"]["trace"]["rules"]["required"]["미성년 입장"] == "unknown"


@pytest.mark.parametrize("notice", [
    "어린이와 성인 보호자가 함께 입장. 온라인 사전예약·모바일티켓 필요",
    "만 19세 이상, 신분증 필수. 현대카드 회원 동반 또는 DIVE 앱 회원 본인 입장.",
])
def test_source_admission_qualification_is_shown_even_without_age_input(notice):
    restricted = place("restricted", ["전시"], reservation=notice)
    public = place("public", ["전시"])
    result = ranking.rank_candidates([restricted, public], MindState(desired=["전시"]), catalog.SearchFilter(), None)
    first, = result["recommendations"]
    assert first["place"]["id"] == "public" and not first["conditional"]
    backup = ranking.rank_candidates([restricted], MindState(desired=["전시"]), catalog.SearchFilter(), None)
    second, = backup["recommendations"]
    assert second["conditional"] and notice in second["checks"]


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
