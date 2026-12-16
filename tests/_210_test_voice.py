"""[수업 기반] 06/07 BERT 셀 2 문맥 비교, 08/02 94~116행 조건 분기.
[PnJ 적용] 공개 합성 대화로 주체·처리 목적과 표현 차이를 확인한다. 203 재현은 판독 뒤 추가한 회귀다.
"""
import asyncio

import pytest
from pydantic import ValidationError

from backend import _073_travel_chat as chat
from backend import _170_dialog as dialog
from backend import _193_turn as spoken


def merge(first, request, *changes):
    mood = chat.mood_turn(first)["state"]
    turn = chat.StyleTurn(mood=mood, text=request, refinements=list(changes))
    return chat.merge_turns({"turn":turn})


# 이미 판독한 196·203의 오류는 회귀 검증으로만 사용한다. 비슷한 말에서
# 과거 감정 하나를 뺄 때 현재 남은 복합 감정과 다른 사람의 역할까지 비교한다.
@pytest.mark.parametrize("text,feelings,words",[
    ("어제는 우울했는데 오늘은 괜찮아.",[],["괜찮"]),
    ("처음에는 화났는데 지금은 마음이 가라앉았어.",[],["차분"]),
    ("걱정이 많았는데 해결돼서 기뻐.",["기쁨"],["걱정","기쁘"]),
    ("지난주에는 힘들었지만 오늘은 여행이 기대돼.",["설렘"],["여행","기다려"]),
    ("좋을 줄 알았는데 막상 가려니까 불안해.",["불안"],["막상","불안"]),
    ("아까는 괜찮았는데 지금은 다시 속상해.",["슬픔"],["지금","속상"]),
    ("좋은 소식이긴 한데 걱정도 돼.",["불안"],["좋은 소식","걱정"]),
    ("어제는 불안했는데 지금은 기쁘고 걱정도 돼.",["기쁨","불안"],["기쁨","걱정"]),
    ("친구는 우울한데 나는 기분 좋아.",["기쁨"],["친구","우울","기분이 좋"]),
    ("엄마가 속상해하셔서 나도 마음이 안 좋아.",[],["엄마","편치 않"]),
    ("동생이 합격해서 내가 너무 기뻐.",["기쁨"],["동생","합격","기쁘"]),
    ("할머니는 걱정하시지만 나는 독립이 기대돼.",["설렘"],["할머니","걱정","독립","설레"]),
    ("친구가 여행 가고 싶대. 나는 별로야.",[],["친구","내키지 않"]),
    ("친구가 내가 우울해 보인다고 했는데 난 괜찮아.",[],["지금","괜찮"]),
    ("피곤하지는 않은데 자꾸 나보고 피곤하대.",[],["피곤하지 않"]),
    ("나는 안 우울한데 저더러 우울하대요.",[],["우울하지 않"]),
    ("마지막 장면에서 아이들이 통 웃질 않아 속상하네.",["슬픔"],["아이들","웃지 않","속상"]),
    ("아이들이 호응하지 않아서 속상해요.",["슬픔"],["아이들","반응","속상"]),
    ("반려견이 산책만 나가면 신났는데 요즘 제가 먼저 들떠요.",["설렘"],["반려견","요즘","설레"]),
])
def test_current_owner_and_time(text,feelings,words):
    base = chat.mood_turn(text)
    assert base["state"].emotions == feelings
    for tone in ("","T","F"):
        turn = chat.mood_turn(text, tone=tone)
        assert turn["state"] == base["state"]
        assert all(word in turn["empathy"] for word in words),turn["empathy"]


def test_relief_replaces_sadness_but_keeps_active_wishes():
    change = "그 얘길 하고 나니 한결 가벼워졌어요. 강변에 산책하러 갈래요"
    first = "친한 사이가 멀어진 것 같아서 속상했어요"
    assert chat.mood_turn(first)["state"].emotions == ["슬픔"]
    for request in [(change,),("전시 보고 싶어요",change)]:
        mind = merge(first,*request)["mind"]
        assert mind["emotions"] == []
        assert mind["desired"] == (["전시","산책"] if len(request)>1 else ["산책"])
    assert not spoken.changed_now("친구가 한결 가벼워졌대요.")
    assert not spoken.changed_now("이젠 가방이 한결 가벼워졌어요.")
    assert not spoken.changed_now("찾아보니 오늘은 카페도 괜찮아요.")
    assert not spoken.denied_report("나보고 피곤하대. 맞아, 피곤해.")
    assert not spoken.denied_report("어제는 피곤하지 않았는데 나보고 피곤하대.")
    # 기존 카드와 원래 기분은 그대로 두고 다음 요청에만 쓸 정정분을 보낸다.
    for text,expected in [("친구가 내가 우울해 보인다고 했는데 난 괜찮아.",[]),
                          ("좋을 줄 알았는데 막상 가려니까 불안해.",["불안"])]:
        old = chat.mood_turn(first)["state"]
        turn = chat.StyleTurn(mood=old,text="전시 보고 싶어요",refinements=[text])
        result = asyncio.run(chat.recommend(turn,None))
        assert result["keep_result"] and result["mood_update"]["emotions"] == expected
        assert old.emotions == ["슬픔"]


def test_specific_rest_and_streaming_wish_are_not_room_guarantees():
    for tone in ("", "T", "F"):
        stay = chat.mood_turn("호캉스하면서 넷플릭스 보고 싶어.", tone=tone)
        assert {"넷플릭스", "숙박 희망"} <= set(stay["state"].stay_tags)
        assert "넷플릭스" in stay["empathy"] and "확인" in stay["empathy"]
        for venue in ("카페", "숙소", "호텔"):
            reply = chat.mood_turn(venue+"에서 푹 쉬고 싶어요.", tone=tone)["empathy"]
            assert venue+"에서" in reply
        for no in ("친구는 호캉스하면서 넷플릭스 보고 싶대요.", "호캉스는 싫어. 넷플릭스는 집에서 볼래."):
            assert "숙소에서 넷플릭스" not in chat.mood_turn(no, tone=tone)["empathy"]


def test_taste_and_denial_are_not_emotional_labels():
    food = chat.mood_turn("이 카레 심심하다더니 딱 내 입맛인데? 간이 세지 않아서 좋아요")
    assert "입맛" in food["empathy"] and "지루함" not in food["state"].emotions
    assert "무료함" not in food["state"].talk_cues
    assert "지루함" in chat.mood_turn("오늘 혼자 있으니까 심심해요.")["state"].emotions
    denied = chat.mood_turn("토스트 다 태웠어. 탄 냄새 난다고 내가 번아웃 온 건 아냐.")
    assert "지치" not in denied["empathy"] and "피로" not in denied["state"].talk_cues
    assert "피로" in chat.mood_turn("일 때문에 번아웃이 온 것 같아요.")["state"].talk_cues
    assert not chat.mood_turn("아이들이 웃지 않아 속상하대요.")["state"].emotions


@pytest.mark.parametrize("text,meaning,action",[
    ("비 온다고? 아 진짜 최악이야.","비 소식","feeling"),
    ("ㅋㅋ 진짜 어이가 없네.","어이없","feeling"),
    ("ㅋㅋ 진짜 너무 좋다.","좋으","feeling"),
    ("아니, 카페는 그대로 두고.","카페","keep"),
    ("왜 계속 같은 걸 물어봐?","다시","complaint"),
    ("도대체 뭘 더 말해달라는 거야?","다시","complaint"),
])
def test_recognized_short_turn_needs_no_generic_question(text,meaning,action):
    reply = chat.mood_turn(text)["empathy"]
    assert meaning in reply and "?" not in reply
    assert dialog.action(text) == action
    assert not spoken.DELIGHT.fullmatch("ㅋㅋ")
    assert not spoken.DELIGHT.fullmatch("ㅋㅋ 좋긴 뭐가 좋아")


@pytest.mark.parametrize("message,expected",[
    ("감기 때문에 프로젝트를 못 해서 우울해요. 오늘은 조용히 쉬고 싶어요",["감기","프로젝트","우울","조용"]),
    ("몸살로 공부를 못 했더니 답답해요",["몸살","공부","답답"]),
    ("첫 독립이라 전 들떠요. 할머니는 걱정이 많으세요",["독립","설레","할머니","걱정"]),
    ("예약이 또 취소됐네 ㅋㅋ 진짜 짜증 나",["예약","또","짜증"]),
    ("공연이 취소돼서 오히려 늦잠 잘 수 있어 좋아요",["공연","늦잠","아침"]),
    ("차가 방전됐는데 지금은 해결돼서 안심이에요",["차량","한시름"]),
    ("오늘은 내가 완전 방전됐어",["기운"]),
    ("친구는 술 마시고 싶대요. 저는 안 마시고 춤만 추고 싶어요",["동행","한잔","춤"]),
    ("이모는 자막이 필요하고 저는 맨 앞줄만 피하면 돼요",["이모","자막","본인","앞줄","피하"]),
    ("조카는 휠체어를 타고 저는 옆자리에 앉아야 해요. 환승은 한 번까지만요",["조카","동반 좌석","한 번","확인"]),
])
def test_meaning_before_tone(message,expected):
    state = chat.mood_turn(message)["state"]
    for mode in ["","T","F","unknown"]:
        response=chat.mood_turn(message,tone=mode)
        assert response["state"] == state
        assert all(word in response["empathy"] for word in expected),response["empathy"]
    assert chat.mood_turn(message,tone="unknown")==chat.mood_turn(message)


@pytest.mark.parametrize("message",[
    "감기 때문에 과제를 못 해서 속상해요. 조용히 쉬고 싶어요.",
    "I am exhausted after work. I would like to rest somewhere quiet.",
])
def test_styles_separate(message):
    replies = [chat.mood_turn(message,tone=mode)["empathy"] for mode in ("","T","F")]
    assert len(set(replies))==3
    assert all("MBTI" not in v for v in replies)


@pytest.mark.parametrize("phrase,action",[
    ("다른 데 없어요?","more"),("전시는 그대로, 카페만 바꿔 줘","partial"),
    ("아니, 그건 그냥 둘게","keep"),("왜 여길 추천했어?","explain"),
    ("그대로 진행","keep"),("예약이 취소돼서 짜증나요","feeling"),
    ("stop searching please","chat"),("검색은 그만해 줘","chat"),
    ("다시 찾아보는 일은 잠시 중단해 주세요","chat"),
    ("please don't suggest more trips","chat"),
])
def test_retained_action(phrase,action):
    turn = chat.StyleTurn(text="전시 보고 싶어요",refinements=["카페도 추가해줘",phrase])
    result,info=dialog.prepare(turn)
    assert info["action"]==action
    assert result.refinements==["카페도 추가해줘"]
    if action != "more":
        reply=asyncio.run(chat.recommend(turn,None))
        assert reply["keep_result"] and not reply["retrieval"] and reply["message"]
        if action=="feeling":
            assert "짜증" in reply["message"]


def test_targeted_release():
    first = "이모는 자막이 필요하고 저는 앞줄을 피하고 싶어요."
    held = merge(first,"전시","환승 한 번까지만요")
    assert "자막 확인/이모" in held["mind"]["stay_tags"]
    assert "앞줄 제외/본인" in held["mind"]["stay_tags"]
    release = merge(first,"전시","환승 한 번까지만요","자막 조건은 철회해요")
    assert "자막" not in release["message"] and "앞줄" in release["message"] and "환승 1회 이하" in release["message"]
    assert release["options"]==[]
    assert not spoken.constraints("환승 제한은 취소",{"환승 제한","환승 1회 이하"})
    with pytest.raises(ValidationError):
        chat.ChatMood(stay_tags=["임의 문구"])


def test_separate_safety_and_emotion():
    assert merge("갑각류 알레르기가 있어요","한정식 먹고 싶어요")["status"]=="empty"
    assert "피로" not in chat.mood_turn("차량 배터리가 방전됐어요")["state"].emotions
    assert "슬픔" not in chat.mood_turn("어제는 우울했는데 지금은 괜찮아요")["state"].emotions
    assert "한시름" not in chat.mood_turn("차가 방전됐는데 해결되지 않아 안심할 수 없어요")["empathy"]
    assert "늦잠" not in chat.mood_turn("예약이 취소됐는데 늦잠을 못 자요")["empathy"]
    assert dialog.action("그만두지 말고 다시 찾아 줘")!="chat"
    assert not spoken.stop_search("추천해 주세요. 술은 마시지 말고 춤만요")
    assert not spoken.stop_search("Don't stop looking.")


def test_new_feeling_only_changes_next_turn():
    first = chat.mood_turn("피곤해요. 술은 피하고 싶어요.")["state"]
    turn = chat.StyleTurn(mood=first,text="전시",refinements=["지금은 기분이 좋아요"])
    answer = asyncio.run(chat.recommend(turn,None))
    assert answer["keep_result"] and answer["retrieval"]==[]
    assert set(answer["mood_update"])=={"emotions","talk_cues"}
    assert "피로" not in answer["mood_update"]["emotions"]
    assert "피로" in turn.mood.emotions and "음주" in turn.mood.avoided
    turn.refinements = ["친구가 지금 우울하대요"]
    assert "mood_update" not in asyncio.run(chat.recommend(turn,None))
    assert dialog.action("피곤하지만 카페에서 쉴래요")!="feeling"


def test_limit_keeps_draft():
    turn=chat.StyleTurn(text="전시",refinements=["카페에서 쉬고 싶어요"]*32,question="산책도 추가")
    answer=asyncio.run(chat.recommend(turn,None))
    assert answer["keep_result"] and answer["keep_draft"] and not answer["retrieval"]


def test_unknown_hotel_requirement_cannot_turn_into_sightseeing():
    request = "역 근처 호텔에 주차장이 꼭 있어야 해요."
    assert merge("",request)["status"]=="clarify"
    assert merge(request,"그대로 진행")["status"]=="clarify"
    for q in ["그 조건 없어도 돼요. 위치는 유지해 주세요.", "Remove that condition."]:
        turn = chat.StyleTurn(text=request,refinements=[q])
        result = asyncio.run(chat.recommend(turn,None))
        assert result["keep_result"] and not result["retrieval"]
        assert result["dialog"]["action"]=="clarify_target"
        assert result["message"].count("?")==1
    assert dialog.action("카페 조건만 철회해 줘")!="clarify_target"
    assert dialog.action("이곳을 고른 근거를 알려주세요")=="explain"
