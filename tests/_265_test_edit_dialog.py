"""여행중 대화의 합성 일정·공개 사진 → 질문·검색·부분 제안과 쓰기 횟수를 대조한다.

[수업 기반] 01_Python/01_basic.py 69~83행 사전·집합,
08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행 상태별 분기.
[PnJ 적용] 262의 방문·이동 자료와 메모리 DB를 사용한다. 회원 DB와 외부 서비스는 쓰지 않는다.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi import HTTPException

from backend import _069_travel_plans as plans
from backend import _260_trip_edit as edit
from backend import _263_edit_hotels as hotels
from tests._262_test_trip_edit import case, day, night, place, request

PHOTO = "호텔은인터넷에 사진이 있는 곳들만 추천해줘"


def test_wrong_hotel_under_valid_registry_key():
    """확인한 169·180의 지점 사진을 유지하면서 지점·주소가 바뀐 혼입만 거부한다."""
    registry = hotels._library()
    branches = [p for p in edit.catalog.read_hotels() if p.id in registry]
    assert len(branches) >= 2
    for hotel in branches:
        assert hotels._photos(hotel, registry)
    original, other = branches[:2]
    assert not hotels._photos(original, {original.id: registry[other.id]})
    moved = original.model_copy(update={"address": other.address, "lat": other.lat, "lon": other.lon})
    assert not hotels._photos(moved, registry)


def test_hotel_photo_origin_must_match_tourapi_record():
    """공개 사진을 원천 링크가 없는 지점에 중복 등록하거나 권리만 바꿔도 허용하지 않는다."""
    registry = hotels._library()
    hotels_in_area = [p for p in edit.catalog.route_places(daily=True)
                      if p.category == "호텔" and p.id.startswith("kto:")]
    if not hotels_in_area:
        pytest.skip("선택 자료인 237 일차별 보강 파일이 없는 환경")
    direct = next(p for p in hotels_in_area if p.image_url and p.id in registry)
    assert hotels._photos(direct, registry)
    row = registry[direct.id]
    assert not hotels._photos(direct, {direct.id: {**row, "license": "권리 미확인"}})
    assert not hotels._photos(direct.model_copy(update={"image_url": None}), registry)
    for other in hotels_in_area:
        if other.id != direct.id:
            assert not hotels._photos(other, {**registry, other.id: row})


@pytest.fixture
def db():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.row_factory = sqlite3.Row
        plans.create_tables(conn)
        yield conn


def saved(db, source, style="J"):
    option = plans.offer(db, 1, [source])[0]
    return plans.select(db, 1, plans.Selection(option_id=option["option_id"], style=style))


def turn(db, plan, text, previous=None, *, day=1, **kwargs):
    """직전 서버가 반환한 구조화 상태만 되보낸다. 제안과 일반 대화에서는 행을 쓰지 않는다."""
    req = request(text, chat=True, id=plan["id"], version=plan["version"], day=day,
                  revision=plan["progress"]["revision"], context=previous["context"] if previous else {},
                  **kwargs)
    changes = db.total_changes
    result = edit.handle(db, 1, req)
    assert db.total_changes == changes
    assert result["message"].strip()
    assert "context" in result
    return req, result


def protected_slot(slot):
    # 앞 장소가 달라지면 도착 거리만 바뀐다. 예약 시각과 장소 등 나머지는 동일해야 한다.
    return {k:v for k,v in slot.items() if k != "km"}


@pytest.fixture
def stay(case, monkeypatch):
    """CHAT-03. 사진이 있는 실제 두 지점 근처로 262의 가상 방문들을 배치한다.

    호텔 지점·사진·출처는 169/180의 실제 쌍을 쓰고 검색용 오답 세 건만 주입한다.
    신규 호텔을 운영 자료에 추가하거나 다른 지점 사진을 시험 호텔로 돌려 쓰지 않는다.
    """
    source = night(False)
    first, second = source["days"]
    for d in source["days"]:
        for i, stop in enumerate(d["stops"]):
            stop["place"].update(lat=37.571, lon=126.992 + i * .001)
    second["stops"][0]["place"]["lat"] = 37.573
    first["stops"][0].update(role="hotel")
    first["stops"][1].update(fixed_time="18:00", reserved=True)
    first["lodging_request"].update(status="candidate", kind="호텔", night=first["date"],
                                    checkout=second["date"], near_place_id="last")
    ids = {"stay:anook-anguk-a", "stay:kukdo"}
    pool = [p for p in edit.catalog.read_hotels() if p.id in ids]
    assert len(pool) == 2
    library = json.loads((Path(__file__).parents[1] / "frontend/src/180_place_photos.json")
                         .read_text(encoding="utf-8"))["photos"]
    for key, link in (("illustration", "https://example.invalid/호텔_일러스트.png"),
                      ("broken", "https://tong.visitkorea.or.kr/cms/resource/00/0_image2_1.jpg"),
                      ("link", "https://example.invalid/search")):
        pool.append(place(key, 0, "호텔").model_copy(update={
            "activities":["숙박"], "lat":37.571, "lon":126.994, "district":"중구",
            "hours":"체크인 15:00 · 체크아웃 12:00", "image_url":link,
            "image_license":"시험", "image_credit":"시험"}))
    library["broken"] = dict(file="0"*64 + ".jpg", width=1024, height=768,
                             url=pool[-2].image_url, license="공공누리 제1유형", credit="시험")
    first["_edit_scope"]["ids"] = [p.id for p in pool]
    monkeypatch.setattr(hotels, "_library", lambda: library)
    monkeypatch.setattr(edit.catalog, "route_places", lambda **kw: pool)
    return source


@pytest.mark.parametrize("text", [PHOTO, "호텔은 인터넷에 사진이 있는 곳들만 추천해 줘"])
def test_photo_candidates_then_second_photo(db, stay, text):
    plan = saved(db, stay)
    _, photos = turn(db, plan, text)
    assert "token" not in photos and len(photos["hotels"]) == 2
    assert {h["id"] for h in photos["hotels"]} == {"stay:kukdo", "stay:anook-anguk-a"}
    for h in photos["hotels"]:
        photo = h["photos"][0]
        record = hotels._library()[h["id"]]
        assert photo["source_url"] == record["url"] and photo["license"] == record["license"]
        assert photo["source"] == record["credit"] and photo["url"].endswith(record["file"])
    _, more = turn(db, plan, "두 번째 호텔 사진 좀 더 보여줘", photos)
    assert "token" not in more
    second = photos["hotels"][1]
    assert more["context"]["selected"] == second["id"]
    assert second["name"] in more["message"] and "사진" in more["message"]
    assert "와이파이" not in str(more["context"])
    assert plans.owned(db, 1, plan["id"]) == plan


@pytest.mark.parametrize("lock", ["reserved", "visited", "checked_in", "locked"])
def test_protected_stay_allows_search_only(db, stay, lock):
    if lock != "visited":
        stay["days"][0]["stops"][0][lock] = True
    plan = saved(db, stay)
    if lock == "visited":
        plans.advance(db, 1, plan["id"], plans.ProgressChange(action="next", revision=0))
        plan = plans.owned(db, 1, plan["id"])
    _, photos = turn(db, plan, PHOTO)
    assert len(photos["hotels"]) == 2
    _, protected = turn(db, plan, "첫날은 두 번째 호텔로 바꿔 줘", photos)
    assert "token" not in protected and "course" not in protected
    assert any(word in protected["message"] for word in ("예약", "체크인", "방문", "고정"))
    assert plans.owned(db, 1, plan["id"]) == plan


def test_hotel_preview_cancel(db, stay):
    plan = saved(db, stay)
    _, photos = turn(db, plan, PHOTO)
    _, draft = turn(db, plan, "첫날만 두 번째로 바꿔 줘. 저녁은 그대로야", photos)
    assert draft["token"] and draft["action"] == "hotel"
    assert draft["course"]["stop_ids"] == [photos["hotels"][1]["id"], "dinner", "last", "rest"]
    assert protected_slot(edit.visits(draft["course"]["days"][0])[1]) == protected_slot(
        edit.visits(plan["course"]["days"][0])[1])
    _, cancelled = turn(db, plan, "아니야 원래대로 하자.", draft)
    assert cancelled["ask"] == "cancel" and "token" not in cancelled
    assert plans.owned(db, 1, plan["id"]) == plan


@pytest.mark.parametrize("style", ["P", "P&J", "J"])
def test_hotel_commit_once_after_confirmation(db, stay, style):
    # 245가 이전 호텔에서 둘째 날 첫 방문지로 향하는 출발 구간도 다시 계산한다.
    stay["days"][1]["slots"].insert(0, dict(status="check", label="호텔 체크아웃",
        place_id="hotel", **{"from":"10:00", "to":"10:10"}))
    plan = saved(db, stay, style)
    _, photos = turn(db, plan, PHOTO)
    req, draft = turn(db, plan, "아까 두 번째 호텔로 해줘.", photos)
    key = photos["hotels"][1]["id"]
    assert draft["course"]["stop_ids"] == [key, "dinner", "last", "rest"]
    changed = draft["course"]["days"][0]
    assert changed["lodging_request"]["place_id"] == key
    assert changed["legs"][-1]["return"] and changed["legs"][-1]["to_id"] == key
    assert changed["mode_summary"]["straight_m"] != plan["course"]["days"][0]["mode_summary"]["straight_m"]
    following = draft["course"]["days"][1]
    assert draft["affected_days"] == [1, 2] and following["origin_id"] == key
    assert any(leg["from_id"] == key and leg["to_id"] == "rest" for leg in following["legs"])
    assert following["mode_summary"]["travel_min"] != plan["course"]["days"][1]["mode_summary"]["travel_min"]
    confirm = req.model_copy(update={"confirm":draft["token"]})
    before = db.total_changes
    for owner, attempt in ((2, confirm), (1, req.model_copy(update={"confirm":"stale"}))):
        with pytest.raises(HTTPException):
            edit.handle(db, owner, attempt)
    assert db.total_changes == before and plans.owned(db, 1, plan["id"]) == plan
    final = edit.handle(db, 1, confirm)["plan"]
    assert plans.owned(db, 1, plan["id"]) == final
    assert final["style"] == style and final["version"] == 2 and final["course"] == draft["course"]
    assert "hotel" not in final["progress"]["visits"] and final["progress"]["visits"][key] == "pending"
    with pytest.raises(HTTPException) as repeated:
        edit.handle(db, 1, confirm)
    assert repeated.value.status_code == 409 and db.total_changes == before + 1
    row = db.execute("SELECT course_json FROM travel_plans").fetchone()[0]
    assert req.text not in row and PHOTO not in row


def test_english_current_hotel_then_same_does_not_change(db, stay):
    plan = saved(db, stay)
    _, photos = turn(db, plan, "Show me hotels with photos", lang="en")
    assert len(photos["hotels"]) == 2
    _, closer = turn(db, plan, "좀 더 가까운 데는?", photos)
    options = closer["hotels"]
    assert len(options) == 2 and options[0]["distance_m"] < options[1]["distance_m"]
    req, draft = turn(db, plan, "Choose the first hotel", closer, lang="en")
    assert draft["course"]["stop_ids"][0] == options[0]["id"]
    saved_plan = edit.handle(db, 1, req.model_copy(update={"confirm":draft["token"]}))["plan"]
    _, fresh = turn(db, saved_plan, PHOTO)
    assert [h["id"] for h in fresh["hotels"] if h["current"]] == [options[0]["id"]]
    _, same = turn(db, saved_plan, "이 호텔로 할래", fresh, hotel_id=options[0]["id"])
    assert same["ask"] == "same" and "token" not in same


def test_photo_disappears_between_search_and_confirmation(db, stay):
    plan = saved(db, stay)
    _, photos = turn(db, plan, PHOTO)
    req, draft = turn(db, plan, "두 번째 호텔로 바꿔 줘", photos)
    # 시험용 사전에서만 이미지 근거를 뺀다. 원본 파일이나 앱 등록부를 건드리지 않는다.
    hotels._library().pop(photos["hotels"][1]["id"])
    changes = db.total_changes
    with pytest.raises(HTTPException) as stale:
        edit.handle(db, 1, req.model_copy(update={"confirm":draft["token"]}))
    assert stale.value.status_code == 409 and db.total_changes == changes
    assert plans.owned(db, 1, plan["id"]) == plan


def test_connected_nights_need_specific_consent(db, stay):
    first, second = stay["days"]
    first["stay_over"] = second["stay_over"] = "hotel"
    first["lodging_request"].update(nights=2, checkout="2030-05-13")
    second["_edit_scope"] = first["_edit_scope"]
    second.update(origin_id="hotel", from_lodging="시험 hotel", window_start="10:00", window_end="13:30")
    lunch = place("finish", 1, "식사").model_copy(update={"lat":37.572, "lon":126.995})
    third = day(3, [(lunch, "12:00", "13:00", "점심")])
    third["slots"].insert(0, dict(status="check", label="호텔 체크아웃",
        place_id="hotel", **{"from":"10:00", "to":"10:10"}))
    stay["days"].append(third)
    stay["stop_ids"].append("finish")
    plan = saved(db, stay)
    _, photos = turn(db, plan, PHOTO)
    _, result = turn(db, plan, "첫날은 이 호텔로 바꾸고 둘째 날은 원래 호텔에서 잘래", photos,
                     hotel_id=photos["hotels"][0]["id"])
    assert "token" not in result
    assert any(word in result["message"] for word in ("체크아웃", "재입실", "연박"))
    _, draft = turn(db, plan, "응", result)
    key = photos["hotels"][0]["id"]
    assert draft["affected_days"] == [1, 2, 3]
    d1, d2, d3 = draft["course"]["days"]
    assert d1["stay_over"] == d2["origin_id"] == d2["stay_over"] == d3["origin_id"] == key
    assert any(s.get("place_id") == key and s["label"] == "호텔 체크아웃" for s in d3["slots"])
    _, declined = turn(db, plan, "아니 첫날만 바꿔줘", draft)
    assert "token" not in declined and declined["ask"] == "stay_all"
    assert plans.owned(db, 1, plan["id"]) == plan


def test_late_checkin_cannot_force_replacement(db, stay):
    first = stay["days"][0]
    first["slots"][0].update({"from":"19:00", "to":"19:30"})
    first["slots"][1].update({"from":"20:30", "to":"21:00"})
    first["stops"][1]["fixed_time"] = "20:30"
    plan = saved(db, stay)
    _, photos = turn(db, plan, PHOTO)
    # 안국 A 공개 입실 범위는 16~18시다. 사진을 열람해도 19시 입실을 보장하면 안 된다.
    _, reply = turn(db, plan, "이 호텔로 바꿔 줘", photos, hotel_id="stay:anook-anguk-a")
    assert "token" not in reply and "입퇴실" in reply["message"]
    assert plans.owned(db, 1, plan["id"]) == plan


def test_explicit_day_and_dinner_followup(db, case):
    # CHAT-07. 열람 일차를 변경 대상으로 간주하지 않고 발화가 가리키는 일차만 고친다.
    plan = saved(db, case)
    _, draft = turn(db, plan, "둘째 날 점심까지 다녀왔어. 오후 산책 대신 카페 가고 싶어")
    _, updated = turn(db, plan, "저녁은 그대로야", draft)
    for result in (draft, updated):
        assert result["token"] and result["day"] == 2
        assert result["course"]["stop_ids"] == ["a", "b", "inside", "d", "e"]
        assert result["progress"]["visits"] == {
            "a":"visited", "b":"visited", "inside":"pending", "d":"pending", "e":"pending"}
        before, after = plan["course"]["days"], result["course"]["days"]
        assert before[::2] == after[::2]
        assert [protected_slot(s) for s in edit.visits(before[1])[::2]] == [
            protected_slot(s) for s in edit.visits(after[1])[::2]]
        assert edit.visits(before[1])[-1]["km"] != edit.visits(after[1])[-1]["km"]
        assert [(leg["from_id"], leg["to_id"]) for leg in after[1]["legs"]] == [
            ("b", "inside"), ("inside", "d")]
    assert "저녁" in updated["message"]


def test_rest_near_lunch(db, case):
    plan = saved(db, case)
    _, prompt = turn(db, plan, "나 지금 너무 피곤해")
    assert "token" not in prompt and "숙소" in prompt["message"] and "근처" in prompt["message"]
    _, next_question = turn(db, plan, "숙소 말고 근처에서 쉴래", prompt)
    assert "token" not in next_question
    _, draft = turn(db, plan, "점심 먹은 곳 근처 카페로. 저녁은 그대로", next_question)
    assert draft["token"] and draft["day"] == 2
    assert draft["course"]["stop_ids"] == ["a", "b", "inside", "d", "e"]
    assert plans.owned(db, 1, plan["id"]) == plan


def test_one_word_reply_before_saving(db, case):
    plan = saved(db, case)
    _, tired = turn(db, plan, "나 지금 너무 피곤해.", day=2)
    _, ask = turn(db, plan, "근처 카페에서 커피나 마시고 싶어.", tired, day=2)
    assert ask["choices"] and "token" not in ask
    _, draft = turn(db, plan, "응.", ask, day=2)
    assert draft["token"] and draft["course"]["stop_ids"] == ["a", "b", "inside", "d", "e"]
    assert all(state == "pending" for state in draft["progress"]["visits"].values())
    assert plans.owned(db, 1, plan["id"]) == plan


def test_empty_then_expand_radius_without_relaxing_photo(db, stay):
    # 팔로업은 실제 거리 제한만 바꾼다. 가까운 시험 오답 세 개는 계속 제외한다.
    for stop in stay["days"][0]["stops"]:
        stop["place"]["lon"] -= .05
    plan = saved(db, stay)
    _, local = turn(db, plan, PHOTO)
    assert local["ask"] == "empty" and local["hotels"] == [] and local["choices"]
    _, wide = turn(db, plan, "범위 넓히기", local)
    assert {h["id"] for h in wide["hotels"]} == {"stay:kukdo", "stay:anook-anguk-a"}
    assert not any("token" in turn for turn in (local, wide))


def test_outage_retry_is_not_zero(db, stay, monkeypatch):
    plan = saved(db, stay)
    with monkeypatch.context() as patch:
        def unavailable(*args, **kwargs):
            raise TimeoutError
        patch.setattr(hotels, "search", unavailable)
        _, down = turn(db, plan, PHOTO)
        assert down["retry"] and down["ask"] == "unavailable" and "token" not in down
    _, recovered = turn(db, plan, PHOTO)
    assert len(recovered["hotels"]) == 2 and "token" not in recovered


def test_refresh_after_progress_rejects_old_confirm(db, case):
    plan = saved(db, case)
    req, draft = turn(db, plan, "둘째 날 오후 산책만 카페로 바꿔 줘")
    plans.advance(db, 1, plan["id"], plans.ProgressChange(action="next", revision=0))
    total = db.total_changes
    with pytest.raises(HTTPException) as stale:
        edit.handle(db, 1, req.model_copy(update={"confirm":draft["token"]}))
    assert stale.value.status_code == 409 and db.total_changes == total
    assert plans.owned(db, 1, plan["id"])["course"] == plan["course"]


def test_only_second_temporary_option_changes(db, case):
    # CHAT-13. 두 후보와 이미 저장한 여행을 동시에 두고 대상이 아닌 행을 대조한다.
    plan = saved(db, case)
    first, second = plans.offer(db, 1, [case, case])
    req = request("둘째 날 오후 산책을 카페로 바꿔 주세요", chat=True, day=1, kind="option",
                  id=second["option_id"])
    sql = "SELECT course_json FROM travel_options WHERE id=?"
    before = db.execute(sql, (first["option_id"],)).fetchone()[0]
    changes = db.total_changes
    draft = edit.handle(db, 1, req)
    assert db.total_changes == changes
    confirm = req.model_copy(update={"confirm":draft["token"]})
    result = edit.handle(db, 1, confirm)["option"]
    assert result["stop_ids"] == ["a", "b", "inside", "d", "e"]
    assert db.total_changes == changes + 1
    assert db.execute(sql, (first["option_id"],)).fetchone()[0] == before
    assert db.execute(sql, (second["option_id"],)).fetchone() is None
    assert db.execute("SELECT COUNT(*) FROM travel_plans").fetchone()[0] == 1
    assert plans.owned(db, 1, plan["id"]) == plan


def test_no_withdrawal_of_protection_after_dismissal(db, stay):
    plan = saved(db, stay)
    _, hotels = turn(db, plan, "숙소는 이미 예약했어. 사진이 있는 다른 호텔도 보여 줘")
    assert hotels["hotels"]
    _, cancel = turn(db, plan,"아니야 원래대로 하자",hotels)
    _, retry = turn(db,plan,"그럼 두 번째 호텔로",cancel)
    assert retry["ask"]=="protected" and "token" not in retry
    assert plans.owned(db,1,plan["id"])==plan


def test_replacement_after_earlier_progress_question(db, case):
    # 이전에 물어본 진행 상태를 새 문장 안에서 답한 경우 같은 질문을 반복하지 않는다.
    plan = saved(db,case)
    _, prompt = turn(db,plan,"지금부터 걷기가 힘들어. 가까운 데에서 쉬고 싶어. 다음 방문을 바꿔 줘.")
    assert "token" not in prompt
    _, view = turn(db,plan,"둘째 날 점심까지 다녀왔어. 오후 산책을 카페로 바꿔 줘. 저녁은 그대로야",prompt)
    assert view["day"]==2 and view["last"]=="시험 b"
    assert view["course"]["stop_ids"]==["a","b","inside","d","e"]


def test_yes_only_broadens_the_query(db, stay):
    for stop in stay["days"][0]["stops"]:
        stop["place"]["lon"] -= .05
    plan = saved(db,stay)
    _, empty = turn(db,plan,PHOTO)
    _, expanded = turn(db,plan,"네",empty)
    assert len(expanded["hotels"])==2 and "token" not in expanded
    _, wrong = turn(db,plan,"세 번째 호텔은요?",expanded)
    assert wrong["ask"]=="number" and "token" not in wrong
    assert plans.owned(db,1,plan["id"])==plan


def test_lunch_wish_is_not_a_completed_visit(db,case):
    plan = saved(db,case)
    _, view = turn(db,plan,"둘째 날 점심 먹고 싶어. 오후 산책 대신 카페로 바꿔줘.")
    assert view["action"]=="cafe"
    assert all(v=="pending" for v in view["progress"]["visits"].values())


def test_search_with_day_must_not_replay_change(db,stay):
    plan = saved(db,stay)
    _, cards = turn(db,plan,PHOTO)
    _, change = turn(db,plan,"첫날은 두 번째 호텔로",cards)
    assert change["token"]
    _, query = turn(db,plan,"숙소는 바꾸지 말고 첫 번째 날 사진 있는 호텔만 보여줘",change)
    assert "token" not in query and query["hotels"]==cards["hotels"]
    _, revised = turn(db,plan,"첫 번째 날 두 번째 호텔로 바꿔 줘",query)
    assert revised["after"]==change["after"]


def test_choose_target_then_activity(db,case):
    plan = saved(db,case)
    _, clarify = turn(db,plan,"둘째 날 수정할래")
    assert "choices" in clarify
    _, activity = turn(db,plan,"시험 c",clarify)
    assert "token" not in activity
    _, view = turn(db,plan,"커피 마실래",activity)
    assert view["action"]=="cafe" and view["before"]=="시험 c"


@pytest.mark.parametrize("phrase",["두 번째 호텔 사진", "두번째 호텔 가격은 얼마야?",
                                    "두 번째 호텔 사진만 보여줘", "2번은 어디야?"])
def test_detail_is_not_a_change(db,stay,phrase):
    plan = saved(db,stay)
    _, cards = turn(db,plan,PHOTO)
    _, answer = turn(db,plan,phrase,cards)
    assert "token" not in answer
    assert answer["hotels"] == cards["hotels"][1:]
    assert answer["context"]["hotel_ids"] == cards["context"]["hotel_ids"]


@pytest.mark.parametrize("phrase",["첫 번째 호텔 말고 두 번째로 해줘", "저녁은 이미 예약했으니 두 번째 호텔로 바꿔줘"])
def test_hotel_contrast_and_booking_scope(db,stay,phrase):
    plan = saved(db,stay)
    _, cards = turn(db,plan,PHOTO)
    _, change = turn(db,plan,phrase,cards)
    assert change["token"] and change["after"]==cards["hotels"][1]["name"]
    assert protected_slot(edit.visits(plan["course"]["days"][0])[1])==protected_slot(edit.visits(change["course"]["days"][0])[1])


@pytest.mark.parametrize("phrase",["먹을 예정이야","다녀오진 않았어","방문 예정인데","먹었다면"])
def test_no_progress_from_future_or_negation(db,case,phrase):
    plan=saved(db,case)
    _, answer=turn(db,plan,"둘째 날 점심까지 "+phrase+". 산책 대신 카페로")
    assert answer["token"] and not answer["last"]
    assert set(answer["progress"]["visits"].values())=={"pending"}


def test_tone_does_not_affect_followup(db,case):
    plan=saved(db,case)
    variants=[]
    for style in ("","T","F"):
        _, msg=turn(db,plan,"나 지금 너무 피곤해",day=2)
        edit.rest_tone(msg,style,"ko")
        _, next_step=turn(db,plan,"근처 카페에서 커피나 마시고 싶어",msg,day=2)
        _, proposal=turn(db,plan,"응",next_step,day=2)
        variants.append((msg["message"],proposal["token"]))
    assert len(set(t for t,_ in variants))==3
    assert len(set(token for _,token in variants))==1


def unassigned_second(stay):
    """한 번의 입실, 미정인 둘째 밤, 숙박 없는 출발일로 나눈다."""
    stay["days"].append(day(3, [(place("end", 1, "식사"),"11:30","12:30","점심")]))
    stay["stop_ids"].append("end")
    stay["days"][0]["stops"][0]["place"]["name_ko"] = "검증용 호텔"
    return stay


def test_other_day_keeps_night_and_selects_by_card_id(db,stay,monkeypatch):
    plan = saved(db,unassigned_second(stay))
    args = []
    resolve = hotels._choices
    def count(req,*other):
        args.append(req.day)
        return resolve(req,*other)
    monkeypatch.setattr(hotels,"_choices",count)
    _, first = turn(db,plan,"검증용 호텔 대신 고급 호텔로 바꾸고 싶어요. 더 비싸도 괜찮아요",day=3)
    _, cards = turn(db,plan,"사진 있는 호텔 다시 찾기",first,day=3)
    assert cards["context"]["luxury"] and cards["context"]["higher_cost"]
    assert not cards["context"]["no_photos"]
    selected = cards["hotels"][-1]
    assert (selected["stay_night"],selected["stay_id"]) == (1,"hotel")
    fields = dict(hotel_id=selected["id"],stay_id="hotel",stay_night=1)
    _, proposal = turn(db,plan,"첫 번째로",cards,day=3,**fields)
    assert proposal["action"]=="hotel" and proposal["day"]==1
    assert proposal["course"]["stop_ids"][0]==selected["id"]
    assert args==[1,1,1]  # 한 턴의 조회·교체에서 같은 후보를 다시 읽지 않는다.
    _, typed = turn(db,plan,selected["name"]+"으로 바꿔줘",cards,day=3)
    assert typed["after"]==proposal["after"]
    assert typed["course"]==proposal["course"]
    assert plans.owned(db,1,plan["id"])==plan


@pytest.mark.parametrize("invalid",[{"stay_id":"other"},{"stay_night":2},{"hotel_id":"gone"}])
def test_stale_hotel_card_cannot_point_to_different_night(db,stay,invalid):
    plan = saved(db,unassigned_second(stay))
    _, cards = turn(db,plan,PHOTO,day=3)
    fields = dict(hotel_id=cards["hotels"][1]["id"],stay_id="hotel",stay_night=1)
    _, expired = turn(db,plan,"이 호텔로 바꿔 줘",cards,day=3,**{**fields,**invalid})
    assert expired["ask"]=="expired" and "token" not in expired


@pytest.mark.parametrize("text",["둘째 밤에 숙소를 넣어줘", "5월 12일 숙소를 바꿔줘", "Add a hotel for the second night"])
def test_unassigned_night_is_not_a_replacement(db,stay,text):
    plan = saved(db,unassigned_second(stay))
    _, result = turn(db,plan,text,day=3)
    assert result["ask"]=="empty_night" and result["context"]["stay_night"]==2
    assert "미정" in result["message"] and "token" not in result


def test_night_followup_after_explicit_name_date_conflict(db,stay):
    plan = saved(db,unassigned_second(stay))
    _, result = turn(db,plan,"5/12 검증용 호텔을 고급 숙소로 바꿔줘",day=3)
    assert result["ask"]=="day" and len(result["choices"])==1
    only = result["choices"][0]
    assert only["stay_night"]==1
    _, cards = turn(db,plan,only["text"],result,day=3)
    assert cards["context"]["luxury"] and cards["hotels"]
    assert all(row["stay_id"]=="hotel" for row in cards["hotels"])
    # 날짜를 바로잡을 때 사용자가 이미 지목한 새 호텔명은 재질문하지 않는다.
    selected=next(h for h in cards["hotels"] if h["id"]=="stay:kukdo")
    _, named=turn(db,plan,f"5/12 검증용 호텔을 {selected['name']}로 바꿔줘",day=3)
    assert named["ask"]=="day"
    _, proposal=turn(db,plan,"첫째 밤으로",named,day=3)
    assert proposal["action"]=="hotel" and proposal["after"]==selected["name"]
    _, whole=turn(db,plan,"2박 3일 여행의 숙소를 더 좋은 곳으로 바꿔줘",day=3)
    assert whole["context"]["stay_night"]==1
    _, empty=turn(db,plan,"첫째 밤은 두고 둘째 밤에만 숙소를 넣어줘",day=3)
    assert empty["ask"]=="empty_night" and "token" not in empty


def test_wide_search_does_not_repeat_previous_cards(db,stay):
    plan = saved(db,stay)
    _, cards = turn(db,plan,PHOTO)
    assert len(cards["hotels"])==2
    _, wider = turn(db,plan,"범위 넓히기",cards)
    _, repeated = turn(db,plan,"한 번 더 넓혀줘",wider)
    for result in (wider,repeated):
        assert result["ask"]=="empty" and not result["hotels"]
        assert [c["text"] for c in result["choices"]]==["사진 조건 풀기","기존 일정 유지"]
        assert result["context"]["hotel_ids"]==cards["context"]["hotel_ids"]


@pytest.mark.parametrize(("text","index"),[
    ("둘째 날 일정은 손대지 말고 첫날에만 카페 하나 더 넣을 수 있나요?",1),
    ("첫날 일정은 절대 바꾸지 마. 둘째 날 카페를 한 군데 더 찾아 줘.",2),
    ("마지막 날은 유지하고 둘째 날에 카페 추가해요.",2)])
def test_held_day_is_not_an_alternative_for_an_addition(db,case,text,index):
    plan = saved(db,case)
    _, answer = turn(db,plan,text,day=3)
    assert answer.get("ask")!="day"
    assert answer["context"]["day"]==index and answer["context"]["activity"]=="카페"
    if answer.get("course"):
        assert all(first==second for i,(first,second) in enumerate(zip(
            plan["course"]["days"],answer["course"]["days"]),1) if i!=index)


def test_an_exact_name_precedes_shared_area_and_does_not_become_new_stop_kind(db,case):
    second = case["days"][1]
    second["stops"][0]["place"]["name_ko"] = "가나다 둘레길"
    second["stops"][1]["place"]["name_ko"] = "가나다공원"
    plan = saved(db,case)
    _, answer = turn(db,plan,"2일차 가나다공원을 다녀오고 밥집 한 군데를 더 넣을까요?")
    assert answer["context"]["after"]=="c" and answer["context"]["activity"]=="식사"
    assert answer["context"]["through"]==""


def test_admission_hours_are_not_itinerary_start(db,case):
    case["days"][0]["stops"][0]["place"].update(hours="09:00~17:00",name_ko="검증 갤러리")
    plan = saved(db,case)
    _, answer = turn(db,plan,"첫날 검증 갤러리는 몇 시부터 입장이 가능할까요?")
    assert "09:00~17:00" in answer["message"] and "10:00" not in answer["message"]
    assert "token" not in answer
