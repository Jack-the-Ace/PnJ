"""[수업 기반] 01/01_basic.py 69~83행, 08/02 langgraph_conditional_edge.py 94~116행.
[PnJ 적용] 합성 발화·조회 단계 → 기존 응답과 화면 전용 신호의 분리 및 오류 복구 검사.
"""
import asyncio
import json

import pytest
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

from backend import _073_travel_chat as chat
from backend import _224_chat_display as display
from tests._013_test_api import client, enroll


MOOD = "/api/travel/mood"
RECOMMEND = "/api/travel/recommend"
OBSERVE = {"X-PnJ-Stage": "observe"}
TRIP = {"text": "전시를 보고 싶어요."}


@pytest.mark.parametrize("text, expected", [
    ("요즘 너무 지쳐요.", "support"),
    ("지금 너무 설레요.", "bright"),
    ("친구는 설레요.", "listen"),
    ("전혀 설레지 않아요.", "listen"),
    ("오늘 회사 때문에 스트레스를 많이 받아요.", "support"),
    ("오늘은 슬퍼요.", "support"),
    ("아무것도 하고 싶지 않아요.", "support"),
    ("어제는 아무것도 하고 싶지 않았어요.", "listen"),
    ("스트레스를 받지 않아요.", "listen"),
    ("저는 전혀 스트레스 안 받아요.", "listen"),
    ("지금은 해결책보다 위로가 필요해요.", "listen"),
    ("오늘은 위로받고 싶어요.", "listen"),
    ("친구가 ‘요즘 너무 지쳐요’라고 말했어요.", "listen"),
    ("요즘 지쳤는데 조용히 쉴 곳이 있을까요?", "support"),
    ("감기 때문에 우울해요.", "support"),
    ("전시를 보고 싶어요.", "ask"),
    ("오늘은 기분이 좋아요.", "ask"),
    ("친구가 힘들어해요.", "listen"),
    ("제가 어제 너무 지쳤어요.", "listen"),
    ("예전에는 힘들었지만 지금은 괜찮아요.", "listen"),
    ("저는 지금 안 힘들어요.", "listen"),
    ("요즘 마음이 좀 복잡해요.", "listen"),
    ("위로는 됐고 여행지만 추천해 주세요.", "listen"),
    # 진짜 위로 응답·긍정적인 놀람을 확인할 단서가 없다. 요청만으로 표정을 고르지 않는다.
    ("그냥 누가 좀 위로해 줬으면 좋겠어요.", "listen"),
    ("우와 깜짝 놀랐어요.", "listen"),
])
def test_reply_header_preserves_original_answer(client, text, expected):
    enroll(client)
    result = client.post(MOOD, json={"text": text})
    assert result.status_code == 200
    assert result.headers["X-PnJ-Reply"] == expected
    # 표정 단서가 추천에 재전송될 state나 공감 문구에 섞이지 않는지 비교한다.
    assert result.json() == jsonable_encoder(chat.mood_turn(text))


async def empty_courses(*args, **kwargs):
    # 실제 073 그래프와 조회 분기를 통과하되 068의 외부 조회 결과만 고정한다.
    await asyncio.sleep(0)
    return {"status": "empty", "options": [], "retrieval": [], "message": "후보가 없어요."}


def alternative_body(response):
    # 일반 조회 0건 뒤 실제 자료를 보완한다. 매 호출 새로 발행하는 후보 ID만 비교에서 분리한다.
    body = response.json()
    assert body["status"] == "ok"
    assert body["course_coverage"]["original"] == 0
    assert body["course_coverage"]["supplements"] == 3
    assert [c["rank"] for c in body["options"]] == [1, 2, 3]
    assert all(c["alternative"] and c["stop_ids"] for c in body["options"])
    assert len({c.pop("option_id") for c in body["options"]}) == 3
    return body


def test_only_observed_lookup_has_stage_and_same_json(client, monkeypatch):
    monkeypatch.setattr(chat.courses, "propose", empty_courses)
    enroll(client)
    normal = client.post(RECOMMEND, json=TRIP)
    observed = client.post(RECOMMEND, json=TRIP, headers=OBSERVE)
    assert normal.status_code == observed.status_code == 200
    original = alternative_body(normal)
    assert "X-PnJ-Stage" not in normal.headers
    assert observed.headers["X-PnJ-Stage"] == "lookup"
    assert observed.headers["cache-control"] == "no-store"
    assert alternative_body(observed) == original


def test_heavy_mood_does_not_show_playful_lookup(client, monkeypatch):
    monkeypatch.setattr(chat.courses, "propose", empty_courses)
    enroll(client)
    mood = client.post(MOOD, json={"text": "오늘은 피곤해요."}).json()["state"]
    result = client.post(RECOMMEND, json={**TRIP, "mood": mood}, headers=OBSERVE)
    alternative_body(result)
    assert "X-PnJ-Stage" not in result.headers


@pytest.mark.parametrize("tone", ["", "T", "F"])
def test_fatigue_and_celebration_reach_planning_as_separate_facts(tone):
    result = chat.mood_turn("큰 프로젝트를 드디어 끝냈어. 피곤하지만 힘들더라도 활동적인 체험을 하고 싶어.", tone=tone)
    mood = result["state"]
    assert mood.emotions == ["피로"] and mood.active_preference
    assert mood.purpose.model_dump(exclude_defaults=True) == {"event": "프로젝트", "tired": True, "pace": "active"}
    assert all(word in result["empathy"] for word in ("프로젝트", "지치", "즐기"))
    assert not any(word in result["empathy"] for word in ("성취감", "해방감", "힘든 마음"))
    # 활동·예산·분위기만 새로 지정할 때 기존 사건과 피로는 유지하되 방문객을 보장하지 않는다.
    later = chat.dialog.trip_purpose("사람들과 춤추고 싶어. 사람이 너무 적은 동네는 피하고, 예산은 상관없어.", mood.purpose)
    assert later.event == "프로젝트" and later.tired and later.social and later.cost == "open"
    assert not mood.purpose.crowd and later.crowd == "avoid_sparse"
    changed = chat.dialog.trip_purpose("이제는 괜찮아. 지금은 쉬고 싶어. 비용을 최소화해줘.", later)
    assert not changed.tired and changed.pace == "rest" and changed.cost == "save"


def test_lookup_with_explicit_active_plan_is_not_a_fatigue_only_request(client, monkeypatch):
    monkeypatch.setattr(chat.courses, "propose", empty_courses)
    enroll(client)
    mood = client.post(MOOD, json={"text": "피곤하지만 지금은 신나게 놀고 싶어요."}).json()["state"]
    result = client.post(RECOMMEND, json={**TRIP, "mood": mood}, headers=OBSERVE)
    assert result.headers["X-PnJ-Stage"] == "lookup"
    alternative_body(result)


@pytest.mark.parametrize("text, pace, tired, expected", [
    ("지쳤지만 놀고 싶어.", "active", True, "즐기"),
    ("힘들더라도 활동적인 체험을 하고 싶어.", "active", False, "움직"),
    ("스트레스를 받았으니 신나게 즐기고 싶다.", "active", False, "스트레스"),
    ("피곤하지만 오늘은 쉬고 싶지 않다.", "no_rest", True, "원하지 않"),
    ("피곤해서 조용히 쉬고 싶어.", "rest", True, "조용"),
    ("신나게 놀고 싶지만 지금은 쉬고 싶어.", "rest", False, "쉬고"),
    ("평소에는 조용한 곳을 좋아하지만 오늘은 신나게 놀고 싶어.", "active", False, "이번엔"),
    ("친구는 클럽을 원하지만 본인은 휴식을 원해.", "rest", False, "쉬고"),
    ("야근을 끝내고 피곤하지만 음주 없이 춤추고 싶어.", "active", True, "술 없이"),
])
def test_current_intent_and_cause_do_not_replace_each_other(text, pace, tired, expected):
    result = chat.mood_turn(text)
    mood = result["state"]
    assert mood.purpose.pace == pace and mood.purpose.tired is tired
    assert expected in result["empathy"]
    if pace == "active":
        assert "조용한 환경" not in mood.preferences and mood.active_preference
    if "음주 없이" in text:
        assert "춤" in mood.desired and "음주" in mood.avoided
    if "친구는" in text:
        assert "휴식" in mood.desired and "클럽" not in mood.desired


@pytest.mark.parametrize("text, key", [
    ("춤추고 싶은데 사람이 너무 없는 곳은 싫어.", "avoid_sparse"),
    ("춤추고 싶은데 사람이 너무 많은 곳은 싫어.", "avoid_crowds"),
    ("춤추고 싶어. 한산한 동네는 피하고 싶지 않아.", ""),
])
def test_atmosphere_rejection_does_not_cross_into_activity(text, key):
    mood = chat.mood_turn(text)["state"]
    assert mood.purpose.crowd == key and "춤" in mood.desired
    assert ("혼잡" in mood.avoided) == (key == "avoid_crowds")


@pytest.mark.parametrize("text, expected", [
    ("뜻밖의 선물을 받아서 너무 행복해요.", "surprise"),
    ("합격해서 진짜 기뻐요!", "bright"),
    ("친구가 합격해서 진짜 기쁘대요.", "listen"),
    ("깜짝 놀랐지만 기쁜 일은 아니야.", "listen"),
])
def test_only_positive_news_with_confirmed_feeling_can_use_cheerful_face(text, expected):
    result = chat.mood_turn(text)
    mood = result["state"]
    assert display.reply_kind(text, mood.emotions, mood.talk_cues, result["empathy"]) == expected


@pytest.mark.parametrize("text, reply", [
    ("그대로 진행", None),
    ("왜 여길 추천했어요?", None),
    ("오늘은 피곤해요.", "support"),
])
def test_retained_result_is_not_new_lookup(client, monkeypatch, text, reply):
    monkeypatch.setattr(chat.courses, "propose", empty_courses)
    enroll(client)
    data = {**TRIP, "refinements": [text]}
    result = client.post(RECOMMEND, json=data, headers=OBSERVE)
    assert result.json()["keep_result"]
    assert "X-PnJ-Stage" not in result.headers
    assert result.headers.get("X-PnJ-Reply") == reply
    assert result.json() == client.post(RECOMMEND, json=data).json()


def test_pre_lookup_auth_failure_stays_http_error(client):
    result = client.post(RECOMMEND, json=TRIP, headers=OBSERVE)
    assert result.status_code == 401
    assert "X-PnJ-Stage" not in result.headers
    assert "detail" in result.json() and "stream_error" not in result.json()


@pytest.mark.parametrize("failure, code", [
    (HTTPException(401, "다시 로그인해 주세요."), 401),
    (RuntimeError("내부 상세"), 500),
])
def test_failure_after_lookup_is_not_a_course(client, monkeypatch, failure, code):
    async def failed_courses(*args, **kwargs):
        await asyncio.sleep(0)
        raise failure

    monkeypatch.setattr(chat.courses, "propose", failed_courses)
    enroll(client)
    result = client.post(RECOMMEND, json=TRIP, headers=OBSERVE)
    assert result.headers["X-PnJ-Stage"] == "lookup"
    assert result.json()["stream_error"] == code
    assert result.json()["detail"] and "내부 상세" not in result.text
    assert "options" not in result.json()


def test_interleaved_requests_do_not_share_lookup():
    async def compare():
        # [추가 개념] Event로 두 요청의 시작과 종료 순서를 고정한다.
        # 한쪽 조회가 시작된 뒤 다른 쪽이 먼저 완료돼도 다른 쪽에 진행 신호가 붙으면 안 된다.
        started, finish = asyncio.Event(), asyncio.Event()

        async def search():
            display.lookup_started({"turn": chat.StyleTurn(**TRIP)})
            started.set()
            await finish.wait()
            return {"result": "search"}

        async def maintain():
            await started.wait()
            return {"result": "keep"}

        response, kept = await asyncio.gather(
            display.with_lookup_notice(search()), display.with_lookup_notice(maintain()))
        assert kept == {"result": "keep"}
        assert response.headers["X-PnJ-Stage"] == "lookup"
        finish.set()
        chunks = [chunk async for chunk in response.body_iterator]
        assert json.loads(b"".join(chunks)) == {"result": "search"}

    asyncio.run(asyncio.wait_for(compare(), timeout=5))
