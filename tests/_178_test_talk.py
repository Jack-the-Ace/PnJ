"""합성 문장·직전 상태 → 표현 사전, 공감 분기와 이전 단서 보호 검증.
[수업 기반] 08/02 94~119행의 조건 분기, 06/07 셀 2의 서로 다른 문맥.
[변경 이유] 추천 결과가 같아도 화면에서 부정이나 당사자를 뒤집을 수 있어 표시 단계를 따로 확인한다.
"""
import json
from pathlib import Path

import pytest

from backend import _176_talk as talk


def test_dictionary():
    entries = json.loads(Path(talk.__file__).with_name("175_daily_words.json").read_text(encoding="utf-8"))["entries"]
    assert len({entry["word"] for entry in entries})==len(entries)
    for entry in entries:
        assert entry["meaning"] and entry["except"] and entry["example"] and entry["confidence"]
        if entry["service"]:
            assert entry["emotion"] or entry["activity"]
            assert entry["confidence"]=="조건부"
    assert not any(entry["service"] for entry in entries if entry["word"] in ("ㅋㅋ","ㅎㅎ","ㅠㅠ","감다살"))


@pytest.mark.parametrize("text,expect",[
    ("발표가 드디어 끝났어. 신나게 놀고 싶어",("발표","고생","즐길")),
    ("친구는 클럽 가자는데 난 그냥 호텔에 있고 싶어",("친구","클럽","숙소")),
    ("과제 해야 하는데 감기에 걸려서 우울해",("감기","과제","우울")),
    ("일정이 취소됐는데 오히려 좋아. 늦잠이나 자야지",("예정","아침")),
    ("넷플릭스 보면서 치킨시켜먹으며 호캉스",("호텔","넷플릭스","치킨")),
    ("기 빨리긴 했는데 클럽 가고 싶어",("기운","클럽")),
    ("엄마가 맥주 마시자는데 저는 안 마실래요",("마시지 않",)),
    ("온종일 준비한 시험에 합격했어요!",("합격","축하")),
    ("가격이 미쳤어. 절대 안 가",("가격","비용")),
    ("영화 끝나고 혼코노 갈래",("혼자","노래")),
    ("친구는 혼코노 가고 싶다는데 나는 쉬고 싶어",("친구","노래방","쉬는")),
    ("비라니 오히려 좋네",("비 소식",)),
    ("오늘 텐션 미쳤다. 춤추러 가자",("흥","춤")),
])
def test_explicit(text,expect):
    answer = talk.companion_reply(text)
    assert all(fragment in answer for fragment in expect)
    assert answer.rstrip(".?!").endswith(("요","죠"))


@pytest.mark.parametrize("text,avoid",[
    ("호캉스는 별로야","호캉스"),("번아웃은 아니야","피로"),
    ("기운이 빠지면 혼영하고 싶어","혼영"),("보조 배터리가 완전 방전이야","피로"),
    ("언니가 기빨린대요. 난 괜찮아","피로"),("혼술하려고 했는데 그냥 안 마실래","혼술"),
    ("어제 멘탈 나갔어. 오늘은 괜찮다","충격"),("간이 심심해","무료함"),
    ("형은 기 빨려서 쉰대","피로"),("무슨 멘붕이라는 뜻이야?","당황"),
    ("킹받는 표정이 귀여워","분노"),("친구가 '혼코노 갈래'라고 했어","혼코노"),
    ("넷플릭스는 안 볼래","넷플릭스"),("우리 독서 클럽 가자","클럽"),
])
def test_negative_cases(text,avoid):
    assert avoid not in talk.signals(text)[0]


@pytest.mark.parametrize("text",["ㅋㅋ","ㅎㅎ","ㅜㅜ","ㅠㅠ","ㄱㄱ","ㄴㄴ","ㅇㅋ","ㅊㅊ","ㄹㅇ"])
def test_abbreviations(text):
    assert talk.mood_cues(text)==[]
    assert "기분이 좋" not in talk.companion_reply(text)


def test_only_short_lived():
    cues = talk.mood_cues("프로젝트 때문에 피곤해요")
    assert set(cues) <= talk.TALK_CUES
    assert "프로젝트" in talk.continue_reply(cues,"호캉스 가고 싶어")
    assert "프로젝트" not in talk.continue_reply([], "호캉스 가고 싶어")
    assert "프로젝트" not in talk.continue_reply(cues,"이제 괜찮아. 호캉스 가자")
    assert "프로젝트" not in talk.continue_reply(cues,"호캉스 가자",["카페 가자"])
    assert "친구" not in talk.continue_reply(["친구"],"호캉스 가자")


def test_followup():
    old = ["전시 보고 싶어"]
    assert "전시" in talk.continue_reply([],"카페도 가고 싶어",old)
    assert not talk.continue_reply([],"카페도 가고 싶어",old+["전시 취소"])
    assert not talk.continue_reply([],"빵지순례 하러 가자",old*33)
    assert not talk.continue_reply([],"계단은 피해야 해. 호캉스 가자",old)
    assert old==["전시 보고 싶어"]


def test_still_mixed():
    text = "회사 일이 드디어 끝났어. 몸은 힘든데 기분은 홀가분하네."
    assert talk.companion_reply(text)==talk.compare_reply(text,"A")
    assert "가벼워" in talk.companion_reply(text)


def test_general_pattern_not_current_state():
    assert "피로" not in talk.mood_cues("다 같이 우르르 돌아다니면 금방 기 빨리거든요")
    assert "마음이 가는" in talk.companion_reply("피곤해요")


def test_english():
    assert "Netflix" in talk.companion_reply("I'd like a staycation with Netflix.")
    assert "Netflix" not in talk.companion_reply("I'd like a staycation without Netflix.")
