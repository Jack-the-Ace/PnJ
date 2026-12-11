"""가상 발화 → 현재 자기 상태·표시 응답 검증. 06/03 셀 14의 분류 결과 대조와 098을 참고했다."""
import pytest

from backend._015_intent import MindState, analyze
from backend._073_travel_chat import mood_turn
from backend._102_context_rules import contextual
from backend._105_context_reply import companion_reply

@pytest.mark.parametrize("text,feel,wants",[
    ("지금 피곤해서 쉬고 싶어요.",["피로"],["휴식"]),
    ("문자가 오면 마음이 좀 편안해지고 싶어요.",[],[]),
    ("휴대폰이 방전됐어요.",[],[]),
    ("친구가 설렌대요. 저는 전시를 보고 싶어요.",[],["전시"]),
    ("어제는 긴장했는데 지금은 마음이 편안해요.",["평온"],[]),
    ("I feel anxious about tomorrow.",["불안"],[]),
    ("I hope to feel happy.",[],[]),
    ("My brother was sad. I want to go shopping.",[],["쇼핑"]),
    ("표지에 sad film이라고 적혀 있어요.",[],[]),
    ("불안하지 않아요. 춤추고 싶어요.",[],["춤"]),
])
def test_separate_scope(text,feel,wants):
    res,_=contextual(text)
    assert set(res.state.emotions)==set(feel)
    assert set(res.state.desired)==set(wants)
    assert res.metrics.intensity is None

def test_replacing_keeps_other_constraints_and_previous_object():
    previous=MindState(desired=["전시","식사"],avoided=["계단"])
    result,_=contextual("전시는 취소하고 산책하고 싶어요.",previous)
    assert result.state.avoided==["계단"]
    assert set(result.state.desired)=={"산책","식사"}
    assert result.changes[0].operation=="replace"
    assert previous.desired==["전시","식사"]

def test_styling_never_changes_user_state():
    text="피곤하지만 춤추고 싶어요."
    state=analyze(text).state
    before=state.model_dump()
    for style in (None,"T","F"):
        reply=companion_reply(text,style=style)
        assert "피곤" in reply and "춤" in reply
    result=mood_turn(text)
    assert all(getattr(result["state"],field)==getattr(state,field) for field in type(state).model_fields)
    assert state.model_dump()==before

def test_unclear_reply_does_not_name_an_emotion():
    text="어떤 기분인지는 잘 모르겠어요."
    assert "찾지 못하셔도" in mood_turn(text)["empathy"]

def test_not_disliking_an_activity_does_not_make_it_a_ban_or_request():
    result,ann=contextual("등산을 싫어하지는 않아요. 오늘은 카페에 가고 싶어요.")
    assert result.state.desired==["카페"] and not result.state.avoided
    assert ann["uncertainty"]=="ambiguous"

def test_deleting_a_photo_is_not_withdrawing_a_visit():
    result,_=contextual("카페 사진은 지워 주세요.",MindState(desired=["카페"]))
    assert result.state.desired==["카페"] and not result.changes
