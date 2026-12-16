"""[수업 기반] 01_basic.py 56~90, 08/02 조건 분기 94~116행.
합성 대비쌍 → 화면의 주체·시점, 실제 여행 상태와 부수 효과 검증. DB·실사용 발화는 필요 없다.
"""
import asyncio

import pytest

from backend import _073_travel_chat as chat
from backend import _170_dialog as dialog
from backend import _176_talk as talk


def make_turn(mood, style="전시", extra=(), question=""):
    return chat.StyleTurn(mood=chat.mood_turn(mood)["state"], text=style,
                          refinements=list(extra), question=question)


@pytest.mark.parametrize("text", [
    "게임에서 포켓몬 방전 기술을 썼어", "스마트폰 배터리가 완전 방전됐어",
    "차가 방전됐어요. 보험을 불렀어요", "충전기가 없어서 태블릿이 방전됐어요",
])
def test_not_a_feeling(text):
    row = chat.mood_turn(text)
    assert "피로" not in row["state"].emotions + row["state"].talk_cues
    assert "피곤" not in row["empathy"]


@pytest.mark.parametrize("text", ["공부하느라 완전 방전됐어요", "휴대폰 방전. 난 정말 피곤해요."])
def test_direct_fatigue(text):
    state = chat.mood_turn(text)["state"]
    assert "피로" in state.emotions and "피로" in state.talk_cues


@pytest.mark.parametrize("text", ["선배가 멘붕이라고 했어요", "어제는 멘붕이었지만 오늘은 괜찮아요"])
def test_subject_and_time(text):
    assert "당황" not in talk.mood_cues(text)
    assert "당황하셨" not in talk.companion_reply(text)


@pytest.mark.parametrize("text", ["아니 그냥 됐어", "그거 말고요", "ㅇㅇ", "됐어, 그냥 안 갈래",
                                 "카페는 그대로 두고", "세 번째 일정에서 맛집만 빼 줘",
                                 "예약한 곳은 유지하고 나머지만 바꿔 줘"])
def test_no_recalculation(text):
    turn = make_turn("",extra=["술은 피할래요"]*32,question=text)
    before = turn.model_dump()
    response = asyncio.run(chat.recommend(turn,None))
    assert response["keep_result"] and response["status"] == "conversation"
    assert not response["options"] and not response["retrieval"]
    assert before == turn.model_dump()


@pytest.mark.parametrize("text", ["아니 그게 아니라 호텔에서 쉴 거라고", "카페는 그대로 두고 공원도 넣어줘",
                                 "그거 말고 산책하고 싶어요", "이번엔 놀이공원도 갈래요"])
def test_real_update(text):
    turn, info = dialog.prepare(make_turn("",question=text))
    assert not info["keep"] and turn.refinements == [text]


@pytest.mark.parametrize("text,mark", [
    ("지하철만 이용하고 싶어요. 버스로 환승하는 구간은 넣지 마세요", "이동수단 확인"),
    ("휠체어 동반석이 꼭 있어야 해요", "동반 좌석 확인"),
])
def test_unsupported_stays_unconfirmed(text,mark):
    initial = make_turn(text)
    assert mark in initial.mood.stay_tags
    assert "버스" not in initial.mood.context.transport
    for turn in [initial, make_turn("",text), make_turn("",extra=[text])]:
        result = chat.merge_turns({"turn":turn})
        assert result["status"]=="clarify" and not result.get("options")


def test_access_owner():
    mood = chat.mood_turn("어머니가 무릎이 좋지 않아서 계단 없는 곳이어야 해요.")
    assert "계단" in mood["state"].avoided
    assert any(c.person=="어머니" and c.label=="계단" for c in mood["state"].companions)
    assert "확인" in mood["empathy"]


def test_revoke_only_seat():
    first = make_turn("휠체어 동반석이 꼭 있어야 해요")
    tags = dialog.stay_tags("동반석 조건은 취소",first.mood.stay_tags)
    assert "동반 좌석 확인" not in tags and "접근 확인" in tags


def test_homonym():
    assert "경기" not in talk.companion_reply("갈림길에서 내 직관을 믿었어요")
    assert "경기" in talk.companion_reply("농구 경기 직관 가려고요")
    assert "버스" not in chat.mood_turn("거리에서 버스킹 보고 싶어")["state"].context.transport


@pytest.mark.parametrize("word", ["혼여","혼커","몰캉스","밤나들이","맛집 순례","로스터리 카페"])
def test_reviewed_words(word):
    want, skip = f"{word} 가고 싶어", f"{word} 가고 싶지 않아"
    assert talk.trial_reply(want,"B") != talk.trial_reply(want,"A")
    assert talk.trial_reply(skip,"B") == talk.trial_reply(skip,"A")
    assert talk.trial_reply("동생은 "+want,"B") == talk.trial_reply("동생은 "+want,"A")


def test_previous_only_when_explicit():
    assert not talk.continue_reply([],"이어서 독립서점도 가고 싶어")
    assert "야경" in talk.continue_reply([],"이어서 독립서점도 가고 싶어",["야경 보러 갈래"])
    assert "야경" not in talk.continue_reply([],"이어서 독립서점도 가고 싶어",["야경은 취소"])
