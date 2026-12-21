"""공개 장소·합성 요청 → 조건별 근거·계획 보존·동점 검증.

[수업 기반] 01_Python/01_basic.py 56~90행의 리스트·딕셔너리, 09/01 35~54행의 도구 조회.
"""
import asyncio
import sqlite3
from copy import deepcopy

import pytest

from backend import _003_assessments as survey
from backend import _053_tourism_mcp as catalog
from backend import _061_personalization as scoring
from backend import _062_recommendation_graph as rank
from backend import _067_course_schedule as schedule
from backend import _068_course_graph as graph
from backend import _069_travel_plans as plans
from backend import _073_travel_chat as chat
from backend import _171_stay as stay
from backend import _207_course_evidence as proof
from backend._015_intent import MindState


def stop(key, tags, **fields):
    """모의 장소는 상품명이나 홍보 문구와 분리해 활동 태그·필드의 증명 범위만 검사한다."""
    data = {"id": key, "name_ko": key, "source":"합성 자료", "source_url":"https://example.org/" + key,
            "retrieved_at":"2026-11-11T00:00:00+09:00", "kind":"place", "indoor":True,
            "activities":tags, "activity_basis":"모의 활동 근거"}
    return {"place": {**data, **fields}}


def make_rows(mind, *visits, **fields):
    course = {"days":[{"day_index":1, "stops":list(visits), **fields}], "stop_ids":[p["place"]["id"] for p in visits]}
    proof.attach({"mind":mind, "options":[course]})
    return {r["label"]: r for r in course["request_evidence"]}


def test_activity_link_is_kept_through_second_parse():
    # 앞 절이 마침표로 끝나지 않는 예시. 일반 의도 재해석 뒤에도 일정 검증과 희망이 일치해야 한다.
    text = "실내 전시를 보고, 많이 걷지 않고, 카페에서 쉬고 싶어요."
    merged = chat.merge_turns({"turn":chat.StyleTurn(text=text)})
    state = {"request":graph.CourseRequest(text=merged["text"], previous=merged["previous"]),
             "earlier_turn":merged["earlier_turn"]}
    assert set(rank.prepare_request(state)["mind"].desired) >= {"전시","카페"}
    assert graph.read_request(state)["settings"]["activity_order"] == ["전시","카페"]


@pytest.mark.parametrize("field,keep", [("required",False),("avoided",False),("preferences",True)])
def test_single_place_api_requires_proof_only_for_hard_conditions(field, keep):
    # 같은 자료가 없는 경우라도 희망과 반드시 지킬 조건의 판정은 달라야 한다.
    state = rank.prepare_request({"request":rank.tourism.TourismRequest(text="전시 보고 싶어요")})
    state.update(profile=None, mode="current", strict=True,
                 mind=MindState(desired=["전시"], **{field:["조용한 환경"]}),
                 places=[catalog.Place.model_validate(stop("gallery",["전시"])["place"])])
    ranked = asyncio.run(rank.rank_results(state))["ranked"]
    assert len(ranked["recommendations"]) == ranked["eligible_count"] == int(keep)
    if not keep:
        assert ranked["excluded_counts"]["필수·회피 조건 충족 미확인"] == 1


def test_cafe_anchor_does_not_change_explicit_order():
    places = {p.id:p.model_dump() for p in catalog.read_places(catalog.RECOMMENDATION_CATALOG)}
    museum, cafe = "kto:130924", "kto:2733965"
    settings = {"linked_activities":["전시","카페"], "activity_order":["전시","카페"]}
    course, why = schedule.build_course({"place":places[cafe]}, [places[museum]], catalog.course_facts(),
                                        settings, MindState(desired=["전시","카페"]), catalog.SearchFilter())
    assert not why and course["stop_ids"] == [museum,cafe]
    assert course["days"][0]["legs"][0]["from_id"] == museum


def test_place_fact_day_and_unmeasured_noise_walking_are_distinct():
    mind = {"desired":["전시","카페"], "preferences":["실내","조용한 환경"], "stay_tags":["보행 최소"]}
    rows = make_rows(mind, stop("art",["전시"]), stop("coffee",["카페"]))
    assert rows["전시"]["status"] == "confirmed" and "실내" in rows["전시"]["detail"]
    assert rows["전시"]["source_url"].endswith("/art")
    assert rows["카페"]["status"] == "scheduled" and rows["카페"]["place_id"] == "coffee"
    assert rows["카페"]["day"] == 1
    assert rows["선호 · 조용한 환경"]["status"] == rows["선호 · 보행 최소"]["status"] == "check"
    assert all(r["label_en"] and r["detail_en"] for r in rows.values())


def test_match_must_be_at_the_same_stop_and_have_an_activity_source():
    mind = {"desired":["전시", "카페"], "preferences":["실내"]}
    rows = make_rows(mind, stop("garden",["전시"],indoor=False), stop("hall",["카페"],activity_basis=None),
                     options=[stop("nearby",["카페"])["place"]])
    assert "실내" not in rows["전시"]["detail"]
    assert rows["카페"]["status"] == "check" and rows["카페"]["place_id"] is None
    assert rows["선호 · 실내"]["place_id"] == "hall"


def test_second_visit_explains_only_supported_items_and_preserves_checks():
    coffee = {**stop("카페공간",["카페"]), "role":"cafe", "stay":{"min_minutes":20}}
    art = {**stop("전시장",["전시"]),"role":"anchor"}
    fit = {"score":0.5, "positive_coverage":{"requested":["전시","카페","휴식","산책"],"matched":["전시"]}}
    old = "원한 ‘카페, 휴식, 산책’ 활동은 이곳에서 확인되지 않았어요."
    course = {"days":[{"stops":[art,coffee]}], "personalization":deepcopy(fit), "match_kind":"nearby",
              "match_reason":old, "reasons":[old, "전시 자료"],
              "checks":["함께 원한 카페, 휴식, 산책 활동은 이 장소 자료에서 확인되지 않았어요.", "예약 필요"]}
    proof.explain_combination(course)
    assert course["match_kind"] == "nearby" and course["personalization"] == fit
    assert "카페공간에서 카페·휴식" in course["match_reason"] and "‘산책’ 활동은 아직 확인되지" in course["match_reason"]
    assert course["checks"] == ["예약 필요"] and course["reasons"] == [course["match_reason"], "전시 자료"]


def test_unrelated_visit_cannot_fix_a_missing_goal():
    fit = {"positive_coverage":{"requested":["전시","카페"],"matched":["전시"]}}
    stops = [{**stop("전시관",["전시"]),"role":"anchor"}, stop("공원",["산책"])]
    course = {"days":[{"stops":stops}], "personalization":fit,"match_kind":"nearby","match_reason":"카페 미확인"}
    proof.explain_combination(course)
    assert course["match_reason"] == "카페 미확인"


def test_avoidance_is_not_the_companions_wish_or_a_ban_on_sales():
    mind = {"companions":[{"person":"친구","label":"음주","role":"desired"}], "avoided":["음주"]}
    rows = make_rows(mind, stop("dance",["음주 없는 활동","춤"]))
    assert rows["피하기 · 음주"]["status"] == "confirmed" and "별개" in rows["피하기 · 음주"]["detail"]
    assert rows["친구 · 음주"]["status"] == "check"
    assert make_rows({"required":["금주 장소"]}, stop("dance",["음주 없는 활동"]))["필수 · 금주 장소"]["status"] == "check"


def test_companion_requirement_is_not_credited_to_the_traveler():
    mind = {"companions":[{"person":"어머니","label":"휠체어 접근","role":"required"}], "required":["휠체어 접근"]}
    rows = make_rows(mind, stop("museum",["전시"]))
    assert list(rows) == ["어머니 · 필수 · 휠체어 접근"]
    assert all(r["priority"] and r["status"] == "check" for r in rows.values())


@pytest.mark.parametrize("text, role, label", [
    ("계단이 없어야 해요", "avoided", "계단"),
    ("계단을 못 올라요", "avoided", "계단"),
    ("엄마가 계단이 없어야 한다고 하세요.", "avoided", "계단"),
    ("I need step-free access.", "avoided", "계단"),
    ("휠체어가 필요해요", "required", "휠체어 접근"),
    ("조카는 휠체어를 타요.", "required", "휠체어 접근"),
    ("I use a wheelchair and want to see an exhibition.", "required", "휠체어 접근"),
])
def test_access_is_not_a_soft_preference_and_survives_followup(text,role,label):
    mood = chat.mood_turn(text)["state"]
    assert label in getattr(mood, role) and label not in mood.preferences
    assert "전시" not in mood.required
    if text.startswith(("엄마","조카")):
        assert any(c.label == label and c.role == role for c in mood.companions)
    state = chat.merge_turns({"turn":chat.StyleTurn(mood=mood,text="전시를 보고 싶어요")})
    assert state["status"] in {"clarify","ready","empty"}
    if state["status"] == "ready":
        assert label in state["mind"][role]


def test_no_unwanted_wheelchair_preference_or_persistent_condition():
    for text in ("I do not need wheelchair access.", "휠체어가 필요한지 잘 모르겠어요."):
        mood = chat.mood_turn(text)["state"]
        assert "휠체어 접근" not in mood.required + mood.avoided
    previous = MindState(avoided=["계단"])
    assert not rank.analyze("계단 회피 조건 철회할게요",previous).state.avoided
    assert not rank.analyze("I no longer need step-free access.",previous).state.avoided


def test_meal_evidence_is_for_the_public_anchor_only():
    food = {**stop("restaurant",["식사"]),"role":"anchor"}
    cafe = {**stop("coffee",["카페"]),"role":"cafe"}
    course = {"personalization":{"food_labels":["한정식"]},"days":[{"stops":[food,cafe]}]}
    proof.attach({"options":[course],"mind":{"desired":["식사"]}})
    rows = {r["label"]:r for r in course["request_evidence"]}
    assert rows["한정식"]["place_id"] == "restaurant" and "당일 메뉴" in rows["한정식"]["detail"]
    assert rows["식사"]["status"] == "scheduled"


def test_all_required_stops_checked_and_preference_conflict_visible():
    rows = make_rows({"required":["실내"],"preferences":["야외"]}, stop("a",[],outdoor=False),
                     stop("b",[],indoor=None,outdoor=False))
    assert rows["필수 · 실내"]["status"] == "check"
    assert rows["선호 · 야외"]["status"] == "conflict" and rows["선호 · 야외"]["priority"]


def test_day_scopes_do_not_restore_dropped_goals_or_assume_lodging():
    course = {"days":[{"stops":[stop("book",["독서"])],"day_index":1,"lodging_request":{"status":"unverified"}},
                      {"day_index":2, "stops":[], "free_day":True},
                      {"day_index":3, "stops":[stop("park",["산책"])]}]}
    decisions = [{"day_index":1,"state":{"desired":["독서"]}},{"day_index":3,"state":{"desired":["산책"]}}]
    state = {"mind":{"desired":["식사"]}, "day_decisions":decisions}
    groups = ("options","related","discovery")
    for key in groups:
        state[key] = [deepcopy(course)]
    proof.attach(state)
    for key in groups:
        rows = state[key][0]["request_evidence"]
        assert {r["label"]:r["day"] for r in rows} == {"독서":1,"근처 숙박":1,"자유 시간":2,"산책":3}
        assert next(r for r in rows if r["label"] == "근처 숙박")["status"] == "check"


def test_walk_leg_is_not_a_confirmed_bus_route():
    rows = make_rows({"context":{"transport":["도보","버스"]}}, stop("a",[]),stop("b",[]),legs=[{"mode":"walk"}])
    assert rows["도보"]["status"] == "scheduled" and rows["버스"]["status"] == "check"


def test_hotel_account_pickup_dining_and_chicken_are_independent():
    state = {"stay":{"tags":["넷플릭스","배달","치킨"],"outing":{}}, "dates":[None,None], "notes":[]}
    hotels = catalog.read_hotels()
    courses = [stay.draft(hotel, state) for hotel in hotels]
    proof.attach({**state,"options":courses})
    assert len(courses) == 6
    for c in courses:
        rows = {r["label"]:r for r in c["request_evidence"]}
        assert rows["넷플릭스"]["status"] == rows["치킨"]["status"] == "check"
        assert rows["넷플릭스"]["priority"] and "객실별" in rows["넷플릭스"]["detail"]
        assert rows["개인 계정"]["status"] == ("confirmed" if c["stop_ids"] == ["stay:infini"] else "check")
        food = "confirmed" if c["stop_ids"][0] in {"stay:infini","stay:mercure-magok"} else "check"
        assert rows["배달 수령"]["status"] == rows["객실 취식"]["status"] == food
        if c["stop_ids"] == ["stay:infini"]:
            assert "nol.yanolja.com" in rows["객실 취식"]["source_url"]
        assert len(c["days"]) == 2 and len(c["stop_ids"]) == 1


def test_hotel_environment_with_no_evidence_cannot_be_assumed():
    result = chat.merge_turns({"turn":chat.StyleTurn(text="호캉스 할래요. 혼잡한 곳은 피하고 싶어요.")})
    assert result["status"] == "clarify" and not result["options"]


def test_amenities_do_not_use_a_smart_tv_or_negative_food_evidence():
    hotel = catalog.read_hotels()[0].model_copy(update={"ott":"스마트 TV", "delivery":"배달 불가", "dining":"객실 취식 금지"})
    _, fit = stay.details(hotel, {"넷플릭스","배달","치킨"})
    assert fit["positive_coverage"]["matched"] == ["호텔"]


@pytest.mark.parametrize("text", ["넷플릭스가 반드시 되는 호텔만 추천해줘", "Netflix is a must for my hotel stay."])
def test_specific_room_cannot_be_guaranteed(text):
    result = chat.merge_turns({"turn":chat.StyleTurn(text=text)})
    assert result["status"] == "clarify" and not result["options"]


def test_tie_is_explained_by_valid_components_not_rounding():
    answers = dict.fromkeys(survey.QUESTIONS,3)
    qid,q = next((i,q) for i,q in survey.QUESTIONS.items() if q["trait_id"] == "O5")
    answers[qid] = 2 if q["reverse"] else 4
    profile = survey.score_answers(answers)
    selected = {"kto:129703","kto:129792","kto:129798"}
    places = [p for p in catalog.read_places(catalog.RECOMMENDATION_CATALOG) if p.id in selected]
    ranked = scoring.rank_candidates(places,MindState(desired=["전시"]),catalog.SearchFilter(),profile,expanded=True)
    found = ranked["recommendations"]
    assert len(found) == 3 and len({r["score"] for r in found}) == 1
    for r in found:
        assert r["score"] == pytest.approx(71/84) and f"{r['score']*100:.2f}" == "84.52"
        parts = r["trace"]["components"]
        assert parts["mood"]["value"] is None and parts["semantic"]["value"] is None
        assert parts["activity"]["effective_weight"] == pytest.approx(2/3)
        assert parts["profile"]["effective_weight"] == pytest.approx(1/3)


def test_database_snapshot_is_not_recomputed_or_injected_in_old_plans():
    # 원본 회원 DB를 연결하지 않는 메모리 전용 SQLite. 069 저장·복원 함수를 그대로 사용한다.
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO users VALUES(1)")
        plans.create_tables(db)
        old = {"stop_ids":["x"], "days":[{"stops":[stop("x",["식사"])]}]}
        fresh = deepcopy(old)
        proof.attach({"options":[fresh], "mind":{"desired":["식사"]}})
        for c in plans.offer(db,1,[old,fresh]):
            saved = plans.select(db,1,plans.Selection(style="P",option_id=c["option_id"]))
            before = saved["course"]
            proof.attach({"options":[c], "mind":{"desired":["독서"]}})
            for style in ("J","P&J","P"):
                viewed = plans.preview(db,1,saved["id"],plans.StyleChoice(style=style))
                assert viewed["course"] == {**before, "style":style}
                assert plans.owned(db,1,saved["id"]) == saved
            assert {k:v for k,v in before.items() if k not in ("style","mode_summary","days")} in [
                {k:v for k,v in course.items() if k != "days"} for course in (old,fresh)]
            assert before["days"][0]["stops"] == old["days"][0]["stops"]


@pytest.mark.parametrize("follow,expected", [
    ("이후에 독립 책방도 들를래", {"독립서점":"추가"}),
    ("만화방은 꼭 가야 해요", {"만화방":"필수"}),
    ("동생은 독립서점에 가고 싶대", {}),
    ("서점 근처에서 만나자", {}),
    ("어제 책방에 가고 싶었어", {}),
])
def test_visit_request_is_not_a_confirmed_activity(follow, expected):
    turn = chat.StyleTurn(text="밤에는 야경을 볼래요", refinements=[follow])
    merged = chat.merge_turns({"turn":chat.dialog.prepare(turn)[0]})
    assert merged["mind"].get("visit_requests", {}) == expected


def test_withdrawing_one_request_preserves_the_others():
    start = {"독립서점":"추가", "만화방":"희망"}
    assert chat.visit_requests("독립서점은 빼지 마", start) == start
    assert chat.visit_requests("서점은 다시 빼줘", start) == {"만화방":"희망"}
    assert chat.visit_requests("이어서 독립서점은 꼭 가야 해") == {"독립서점":"추가 필수"}
    assert chat.visit_requests("책방은 취소할래요", start) == {"만화방":"희망"}
    assert chat.visit_requests("만화방 말고", start) == {"독립서점":"추가"}
    assert start == {"독립서점":"추가", "만화방":"희망"}


@pytest.mark.parametrize("mode", ["순서", "누락", "역순", "필수", "역순 필수", "장애"])
def test_public_lookup_alone_does_not_prove_a_visit(monkeypatch, mode):
    # 현재 자료에 없는 업종의 조회 성공·잘못된 순서·장애는 합성 후보로 별도 검증한다.
    night, book = stop("night",["야경"]), stop("book",["독립서점"])
    async def lookup(state):
        assert state["public_filter"].tags == ["독립서점"]
        return {"calls":[], "failure":mode=="장애", "places":[catalog.Place.model_validate(book["place"])]}
    monkeypatch.setattr(rank, "fetch_candidates", lookup)
    stops = [night, book] if mode=="순서" else [book, night] if mode=="역순" else [night]
    if mode == "역순 필수":
        stops = [stop("coffee",["카페"]), book, night]
    course = {"days":[{"day_index":1, "stops":stops}], "stop_ids":[s["place"]["id"] for s in stops],
              "personalization":{"positive_coverage":{"requested":["야경"]}}}
    role = {"필수":"필수", "역순 필수":"추가 필수"}.get(mode,"추가")
    result = {"status":"ok", "calls":[], "mind":{"desired":["야경"],"visit_requests":{"독립서점":role}},
              "options":[course], "related":[deepcopy(course)], "discovery":[deepcopy(course)]}
    asyncio.run(chat.verify_visits(result))
    proof.attach(result)
    if mode in {"필수","역순 필수","장애"}:
        assert result["status"] == ("unavailable" if mode=="장애" else "empty")
        assert not any(result[key] for key in ("options","related","discovery"))
        return
    for key in ("options","related","discovery"):
        entry = next(r for r in result[key][0]["request_evidence"] if r["label"]=="독립서점")
        if mode=="순서":
            assert (entry["status"],entry["day"],entry["place_id"]) == ("scheduled",1,"book")
        else:
            assert entry["status"]=="check" and entry["priority"]
            assert not entry["place_id"] and not entry["day"] and not entry["source_url"]
