"""가상 발화로 구획 오염과 표현이 추천에 역류하는 오류를 검사한다.

091 구획 재검증·097 표현 함수의 입력과 출력이 대상이다. 수업의 분할/평가를 격리 파일에서 재현한다.
"""
import json

import pytest

from backend._015_intent import analyze
from backend._073_travel_chat import mood_turn
from backend._105_context_reply import companion_reply
from research import _091_phase11_data as data


def test_serialized_situation_cannot_be_a_training_utterance(tmp_path, monkeypatch):
    """대화 ID가 달라도 상황이 다른 구획의 응답으로 등장하면 학습을 막는다."""
    rows = [
        {"id":"a", "split":"train", "situation":"상황 A", "turns":[{"role":"listener","text":" 겹치는   문장 "}]},
        {"id":"b", "split":"validation", "situation":"겹치는 문장", "turns":[{"role":"speaker","text":"상황 B"}]},
    ]
    monkeypatch.setattr(data, "SOURCES", ["fixture"])
    (tmp_path / "fixture.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf8")
    (tmp_path / "fixture.audit.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="누출"):
        data.verify_saved(tmp_path)


@pytest.mark.parametrize("text,phrase", [
    ("피곤하지만 신나게 춤추고 싶어.", "춤추고 싶은"),
    ("친구가 우울하대요.", "들려주셔서"),
    ("어제는 우울했는데 오늘은 기분이 좋아.", "기분이 좋으시군요"),
    ("끝나서 홀가분해요.", "한숨 돌리는"),
    ("", "비워 두셔도"),
    ("My sister is sad.", "Thank you for telling me."),
])
def test_public_mood_response(text, phrase):
    turn = mood_turn(text)
    assert phrase in turn["empathy"]
    assert turn["empathy_method"] == "context-haeyo-v3"
    assert turn["empathy"] not in turn["state"].model_dump_json()
    base = analyze(text).state
    assert all(getattr(base, k) == getattr(turn["state"], k) for k in type(base).model_fields)


def test_style_only_changes_an_explicitly_requested_reply():
    state = analyze("오늘 좀 외로워요.").state
    before = state.model_dump_json()
    text = "오늘 좀 외로워요."
    replies = [companion_reply(text, style=s) for s in [None,"T","F"]]
    assert len(set(replies)) == 3
    assert len({reply.split("군요.")[0] for reply in replies}) == 1
    assert replies[0] == mood_turn(text)["empathy"]
    assert state.model_dump_json() == before


@pytest.mark.parametrize("style", [None, "T", "F"])
def test_style_keeps_both_fatigue_and_the_requested_activity(style):
    reply = companion_reply("피곤하지만 신나게 춤추고 싶어요.", style=style)
    assert "피곤" in reply and "춤" in reply
