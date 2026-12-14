"""11-V. 합성 발화 → 활동·조건 병합과 최종 조회 검증.
08/02 langgraph_conditional_edge.py 21~48·94~103행의 상태와 경로 분리를 참고한다.
"""
import pytest
from pydantic import ValidationError

from backend import _073_travel_chat as chat
from backend import _062_recommendation_graph as graph
from backend._015_intent import analyze
from backend._081_experience_intent import extract_experience


def replay(mood, style, *more):
    """앱과 같이 공감 문구 대신 직전 상태만 스타일에 보내고, 062의 실제 검색 직전까지 검사한다."""
    turn = chat.StyleTurn(mood=chat.mood_turn(mood)["state"], text=style, refinements=list(more))
    snapshot = turn.model_dump()
    state = chat.merge_turns({"turn": turn})
    assert turn.model_dump() == snapshot
    if state["status"] == "ready":
        request = graph.tourism.TourismRequest(text=state["text"], previous=state["previous"])
        state["search"] = graph.prepare_request({"request": request, "earlier_turn": state["earlier_turn"]})
    return state


@pytest.mark.parametrize("turns", [
    ("", "친구는 술을 마시고 싶지만 저는 안 마실래요. 춤을 추고 싶어요."),
    ("친구는 맥주를 마시고 싶어 해요.", "저는 오늘 안 마시고 싶어요. 춤추고 싶어요."),
    ("", "동생은 와인을 마시고 싶대요. 저는 춤추고 싶어요.", "나는 안 마셔요."),
    ("", "친구는 소주를 마시고 싶대요.", "저는 별로 안 당겨요.", "춤은 추고 싶어요."),
    ("친구는 술을 마시고 싶대요.", "춤추고 싶어요.", "나는 오늘 안 마시고 싶어요."),
])
def test_personal_refusal_survives_secondary_extraction(turns):
    state = replay(*turns)
    assert any("희망" in n and "음주" in n for n in state["notes"])
    assert state["mind"]["desired"] == ["춤"]
    assert state["mind"]["avoided"] == ["음주"]
    search = state["search"]
    assert "음주" not in search["filters"].activities + search["core_activities"]
    assert "음주" in search["filters"].avoided
    assert "금주 장소" not in search["filters"].required


def test_clarify_when_only_a_companions_activity_remains():
    before = chat.mood_turn("친구는 술을 마시고 싶어 해요.")["state"]
    assert not before.desired and not before.experience.primary
    assert before.companions[0].label == "음주" and before.companions[0].person == "친구"
    result = replay("친구는 술을 마시고 싶어 해요.", "나는 오늘 안 마시고 싶어요.")
    assert result["status"] == "clarify" and not result["calls"]
    assert result["mind"]["avoided"] == ["음주"]


def test_companion_is_not_a_free_text_channel():
    with pytest.raises(ValidationError):
        chat.ChatMood(companions=[{"person":"친구", "role":"desired", "label":"임의의 원문"}])


def test_own_drink_survives_someone_elses_refusal():
    state = replay("저는 맥주를 마시고 싶어요.", "친구는 술을 마시지 않아요.")
    assert state["mind"]["desired"] == ["음주"] and not state["mind"]["avoided"]
    assert any("친구" in n and "회피" in n for n in state["notes"])
    assert "음주" in state["search"]["filters"].activities


@pytest.mark.parametrize("words", [
    "저는 오늘 술을 마시고 싶지 않아요.", "술은 마시지 않지만 춤은 추고 싶어요.",
    "친구는 술을 마셔도 되는데 저는 안 마실래요.", "전 맥주는 마시지는 않아요.",
])
def test_individual_abstinence_is_not_a_venue_ban(words):
    assert analyze(words).state.avoided == ["음주"]
    intent = extract_experience(words)
    assert intent.avoided == ["음주"] and "금주 장소" not in intent.required


def test_recover_object_without_rewriting_refusal_as_dislike():
    from backend._144_request_scope import personal_words
    assert personal_words("저는 안 마셔요.", alcohol=True) == "저는 술을 안 마셔요."
    assert personal_words("저는 커피를 안 마셔요.", alcohol=True) == "저는 커피를 안 마셔요."
    assert personal_words("안 마셔요.") == "안 마셔요."


def test_no_automatic_alcohol_from_unrelated_drink():
    result = replay("친구는 술을 마시고 싶대요.", "저는 커피를 안 마셔요. 전시를 보고 싶어요.")
    # 커피 거절은 기존 식단 확인 단계에서 멈춘다. 술 거절로 변환하거나 검사를 우회하면 안 된다.
    assert result["status"] == "empty" and "식단" in result["message"]
    other = analyze("친구는 술을 마시고 싶대요. 저는 커피를 안 마셔요. 전시를 보고 싶어요.")
    assert not other.state.avoided and other.state.desired == ["전시"]


@pytest.mark.parametrize("turns", [
    ("술을 마실 수 있는 장소는 전부 피하고 싶어요.", "춤을 추고 싶어요."),
    ("", "춤을 추고 싶어요.", "주류를 판매하는 곳은 모두 제외해 주세요."),
])
def test_venue_prohibition_is_mandatory(turns):
    filters = replay(*turns)["search"]["filters"]
    assert "금주 장소" in filters.required and "금주 장소" not in filters.activities


@pytest.mark.parametrize("turns", [
    ("", "친구는 조용히 쉬고 싶지만 저는 신나게 놀고 싶어요."),
    ("동생은 조용히 쉬고 싶어 해요.", "저는 신나게 놀고 싶어요."),
])
def test_separate_different_preferences(turns):
    state = replay(*turns)
    assert "휴식" not in state["search"]["filters"].activities
    assert "체험" in state["search"]["soft_conditions"]
    assert "조용한 환경" not in state["mind"]["preferences"]
    assert any("휴식" in n for n in state["notes"])


def test_cancel_wish_not_whole_activity():
    s = replay("", "술과 춤을 원해요.", "음주 희망을 철회해 주세요.")
    assert s["mind"]["desired"] == ["춤"] and not s["mind"]["avoided"]
    assert "음주" not in s["search"]["filters"].activities
    other = replay("", "전시를 보고 싶어요.", "국립중앙박물관만 취소해 주세요.")
    assert other["mind"]["desired"] == ["전시"] and not other["mind"]["avoided"]
    assert "국립중앙박물관" in other["search"]["filters"].excluded_terms


def test_companion_access_and_own_preference_survive_addition():
    s = replay("엄마는 계단을 이용할 수 없어요.", "저는 가능하면 실내가 좋아요. 전시 보고 싶어요.", "카페를 추가해 주세요.")
    assert "계단" in s["search"]["filters"].avoided
    assert "실내" in s["mind"]["preferences"] and "실내" not in s["search"]["filters"].required
    assert any("엄마" in n and "계단" in n for n in s["notes"])


def test_only_explicit_release_changes_required_and_avoided():
    turns = ("술은 싫어요.", "반드시 실내여야 해요. 전시 보고 싶어요.", "카페를 추가해 주세요.")
    assert replay(*turns)["mind"]["required"] == ["실내"]
    after = replay(*turns, "실내 필수 조건을 철회할게요.")
    assert not after["mind"]["required"] and after["mind"]["avoided"] == ["음주"]
    released = replay(*turns, "음주 회피 조건은 해제할게요.")
    assert released["mind"]["required"] == ["실내"] and not released["search"]["filters"].avoided
    assert replay(*turns, "음주는 취소해 주세요.")["status"] == "clarify"
