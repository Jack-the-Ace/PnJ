"""11-T. 가상 발화와 날짜를 073에 넣어 해석 상태·공감 경로·추가 대화 경계를 확인한다.

08 LangGraph AI Agent/02 langgraph_conditional_edge.py 21~48·94~103행처럼
그래프에서 다음으로 전달하는 상태와 분기 결과를 나누어 검증한다.
"""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from langsmith import tracing_context
from pydantic import ValidationError

from backend import _073_travel_chat as chat
from backend import _125_display_guard as guard


def revised(words):
    """첫 두 추가 요청으로 필수와 회피를 남기고 32번째에서 변경을 시도한다."""
    history = ["반드시 실내여야 해요.", "술은 싫어요."] + ["적당히"] * 29
    return chat.StyleTurn(text="전시 보고 싶어요.", mood=chat.mood_turn("피곤해요.")["state"],
                          refinements=history + [words])


def test_mood_only_passes_current_utterance_to_display():
    # [추가 개념] wraps는 원래 함수를 실행하면서 인자·횟수만 관찰한다.
    # 125가 117에 이전 발화까지 전달하는지, 재추천 때 공감을 새로 호출하는지 따로 확인한다.
    text = "친구는 지쳤는데 저는 설레요."
    with patch.object(guard, "describe", wraps=guard.describe) as calls:
        first = chat.mood_turn(text)
        turn = chat.StyleTurn(mood=first["state"], text="전시를 보고 싶어요.",
                              refinements=["카페도 추가해 주세요."])
        assert chat.merge_turns({"turn": turn})["status"] == "ready"
        calls.assert_called_once_with(text)
    display = guard.describe(text)
    assert display["emotions"] == ["설렘"]
    assert display["others"][0]["relation"] == "친구"
    assert display["others"][0]["emotions"] == ["피로"]
    with pytest.raises(ValidationError):
        chat.MoodTurn.model_validate({"text": text, "previous": first["state"].model_dump()})


def test_previous_structured_mood_changes_result_without_previous_text():
    # 현재 입력이 같아도 실제 전송한 기분 상태에 따라서만 앞선 희망을 이용할 수 있다.
    first = chat.mood_turn("몸이 좀 피곤해요. 전시를 보고 싶어요.")["state"]
    for mood, expected in [(first, ["전시"]), (chat.ChatMood(), [])]:
        turn = chat.StyleTurn(mood=mood, refinements=["지금은 설레요."])
        result = chat.merge_turns({"turn": turn})
        assert result["mind"]["emotions"] == ["설렘"]
        assert result["mind"]["desired"] == expected
        assert result["dates"] == [None]
    assert first.emotions == ["피로"]


def test_32nd_change_keeps_first_constraints_and_33rd_is_rejected():
    turn = revised("전시 대신 산책을 원해요.")
    original = turn.model_dump()
    assert len(turn.refinements) == 32
    result = chat.merge_turns({"turn": turn})
    assert result["status"] == "ready"
    assert result["mind"]["desired"] == ["산책"]
    assert result["mind"]["required"] == ["실내"]
    assert result["mind"]["avoided"] == ["음주"]
    original["refinements"].append("카페도 추가해 주세요.")
    with pytest.raises(ValidationError) as error:
        chat.StyleTurn.model_validate(original)
    assert error.value.errors()[0]["loc"] == ("refinements",)
    assert len(turn.refinements) == 32


@pytest.mark.parametrize("conflict", ["실내는 피하고 싶어요.", "술을 마시고 싶어요."])
def test_conflicting_last_request_stops_graph_without_search(conflict):
    turn = revised(conflict)
    original = turn.model_dump()
    # 073의 실제 조건부 분기를 확인한다. 확인 질문에서 끝나므로 관광 조회와 예보는 필요 없다.
    with tracing_context(enabled=False):
        result = asyncio.run(chat.GRAPH.ainvoke({"turn": turn, "profile": None}))
    assert result["status"] == "clarify" and "필수·회피" in result["message"]
    assert result["calls"] == result["options"] == []
    assert turn.model_dump() == original


def test_combined_limit_counts_joiner_and_stops_instead_of_forgetting():
    old = "반드시 실내여야 해요. 술은 싫어요"
    # 121.join이 넣는 마침표와 공백도 센다. 개별 요청은 모두 허용 길이다.
    chunk = "가" * (1000 - len(old) - len(". "))
    turn = chat.StyleTurn(text=old, refinements=[chunk])
    result = chat.merge_turns({"turn": turn})
    assert result["status"] == "ready" and len(result["text"]) == 1000
    assert result["mind"]["required"] == ["실내"]
    assert result["mind"]["avoided"] == ["음주"]
    too_long = chat.StyleTurn(text=old, refinements=[chunk + "나"])
    original = too_long.model_dump()
    result = chat.merge_turns({"turn": too_long})
    assert chat.route_step(result) == "stop" and result["status"] == "clarify"
    assert "전체 조건" in result["message"] and result["calls"] == result["options"] == []
    assert too_long.model_dump() == original


def test_date_correction_preserves_duration_original_request_and_mood():
    start = datetime.now(chat.KST).date() + timedelta(days=10)
    changed = start + timedelta(days=4)
    one_day = timedelta(days=1)
    turn = chat.StyleTurn(
        text="전시 보고 싶어요.", mood=chat.mood_turn("피곤해요.")["state"],
        start_date=start.isoformat(), end_date=(start + one_day).isoformat(),
        refinements=[f"{changed.isoformat()}으로 바꿔 주세요."])
    result = chat.merge_turns({"turn": turn})
    assert result["dates"] == [changed.isoformat(), (changed + one_day).isoformat()]
    assert result["mind"]["emotions"] == ["피로"]
    assert result["mind"]["desired"] == ["전시"]
    assert turn.start_date == start.isoformat()
