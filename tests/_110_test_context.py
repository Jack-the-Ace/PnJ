"""가상 발화 → 현재 자기 상태·표시 응답 검증. 06/03 셀 14의 분류 결과 대조와 098을 참고했다."""
import pytest

from backend._015_intent import MindState, analyze
from backend._073_travel_chat import mood_turn
from backend._102_context_rules import contextual
from backend._105_context_reply import companion_reply
from backend._117_daily_context import describe
from backend._118_daily_reply import companion_reply as daily_reply
from backend._125_display_guard import companion_reply as display_reply, supported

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


@pytest.mark.parametrize("text,role", [
    ("제가 어떤 감정인지 모르겠어요. 잠깐 걷고 싶어요.", "uncertain"),
    ("기차를 놓쳤어요.", "situation"),
    ("연두색 상자 안에 종이가 세 장 있어요.", "unparsed"),
    ("섭섭하기도 하고 홀가분하기도 해요.", "feeling"),
    ("I'm not sure where to go. I want to dance.", "request"),
    ("", "skip"),
])
def test_daily_routes_distinguish_uncertainty_from_missing_evidence(text, role):
    data = describe(text)
    assert data["role"] == role
    assert data["user_uncertain"] == (role == "uncertain")
    assert data["parse_failed"] == (role == "unparsed")
    if role == "unparsed":
        assert "제가 뜻을" in daily_reply(text)
    if role == "uncertain":
        assert "걷고" in daily_reply(text)


def test_nonliteral_proof_is_separate_from_named_feeling():
    data = describe("자꾸 눈이 감겨요.")
    assert data["inferred"] == ["졸림"]
    assert not data["emotions"] and not data["wishes"]
    assert daily_reply("자꾸 눈이 감겨요.").endswith("?")
    assert describe("졸려요.")["emotions"] == ["졸림"]
    assert describe("기분이 좋았으면 좋겠어요.")["wanted_moods"] == ["기쁨"]
    assert describe("차분해지고 싶어요.")["emotions"] == []


@pytest.mark.parametrize("text", [
    "My friend was nervous. I'd like to read a book.",
    "I don't feel happy.",
    "‘지금 지쳤어’라는 가사가 자꾸 들려요.",
    "안심이 됐으면 좋겠어요.",
    "휴대폰이 방전됐어요.",
    "기분이 좋은 건 아니에요.",
])
def test_no_assumed_current_emotion(text):
    data = describe(text)
    assert not data["emotions"] and not data["inferred"]


def test_time_and_speaker_do_not_spill_into_self():
    data = describe("친구가 불안해요. 어제는 긴장했는데 지금은 속이 후련해요.")
    assert data["others"][0]["emotions"] == ["불안"]
    assert data["past_emotions"] == ["불안"]
    assert data["emotions"] == ["홀가분함"]
    data = describe("친구는 맥주를 마시고 싶대요. 저는 별로 안 당겨요.")
    assert data["others"][0]["wishes"] == ["음주"]
    assert not data["wishes"] and "거절 대상" in data["unknown"]
    assert describe("기쁘면서 긴장돼요.")["emotions"] == ["기쁨", "불안"]


def test_conditional_scope_and_negative_objects():
    data = describe("눈이 내리면 실내여야 해요. 독서하고 싶어요.")
    assert not data["required"] and data["wishes"] == ["독서"]
    assert data["conditional"] == [{"when":"눈","role":"required","value":"실내"}]
    data = describe("I'd like to visit an exhibition without crowds.")
    assert data["avoided"] == ["혼잡"] and data["wishes"] == ["전시"]
    assert "음주" not in describe("I don't want to drink tea.")["avoided"]


def test_explicit_revision_and_style_do_not_modify_trip_state():
    previous = MindState(desired=["전시"], avoided=["혼잡"])
    before = previous.model_dump()
    data = describe("전시 대신 독서하고 싶어요.", previous)
    assert data["changes"] == [{"operation":"replace","from_value":"전시","to_value":"독서"}]
    assert data["wishes"] == ["독서"] and not data["avoided"]
    assert describe("전시는 취소할게요.", previous)["changes"][0]["operation"] == "withdraw"
    for style in (None,"T","F"):
        reply = daily_reply("술은 피하고 춤추고 싶어요.", style=style, previous=previous)
        assert "술" in reply and "춤" in reply
    assert previous.model_dump() == before


@pytest.mark.parametrize("text", [
    "다리 공사 중이라니 자전거 타기 참 좋겠네요.",
    "도서관이 휴관이라니 책 읽기 딱이네요.",
    "I'm pleased to assist the team, but I'm not responsible for the plan.",
    "I'm happy to help organize the food.",
])
def test_display_asks_instead_of_asserting_an_ambiguous_preference(text):
    answer = display_reply(text)
    assert answer.endswith("?")
    assert "feeling good" not in answer and "좋으시군요" not in answer


def test_display_guards_missing_referents_and_unknown_labels():
    for text in ("혼자 영화 보러 가니 설레요. 계단은 피하고 싶어요.",
                 "같이 가는 사람이 실망할까 걱정돼요. 실내면 좋아요."):
        assert not supported(describe(text))
        assert display_reply(text).endswith("?")
    for key, val in [("wishes", "낯선 활동"), ("events", "다른 희망"), ("events", "새 사건"), ("emotions", "새 표현")]:
        data = describe("")
        data[key].append(val)
        assert not supported(data)
    assert display_reply("I'm happy today.") == daily_reply("I'm happy today.")
    assert display_reply("술 없이 춤추고 싶어요.") == daily_reply("술 없이 춤추고 싶어요.")


def test_display_does_not_promote_a_description_to_a_preference():
    assert "대신" in display_reply("오늘은 쇼핑 대신 독서하고 싶어요.")
    assert "피하" not in display_reply("이번에는 산책 대신 카페에 갈래요.")
    assert "부담이 되시는군요" not in display_reply("요금이 부담스럽지 않으면 좋겠어요.")
    assert "부담이 되시는군요" in display_reply("요즘 조금 부담스러워요.")
    assert display_reply("붐비는 버스를 타고 왔어요.").endswith("?")
    assert "사람이 붐비는 곳" in display_reply("사람이 많은 곳에 가고 싶어요.")


# 11-FINAL-C. 표시용으로 확인된 느낌과 추천용 015의 감정 분류를 따로 대조한다.
@pytest.mark.parametrize("text,expected", [
    ("과제를 마저 해야 하는데 감기에 걸려서 울적해요.", ("과제", "감기", "울적")),
    ("프로젝트를 열심히 해야 하는데 감기에 걸려서 기분이 우울해...", ("프로젝트", "감기", "우울")),
    ("오늘 기분이 꿀꿀해. 혼술하고 싶어.", ("울적", "혼자", "한잔")),
    ("기분이 좀 가라앉았어요.", ("기분", "처지")),
    ("걱정했는데 이제 마음이 놓여요.", ("마음이 놓",)),
    ("감기에 걸렸지만 오늘만큼은 춤추고 싶어요.", ("감기", "춤")),
    ("기분은 괜찮은데 그냥 쉬고 싶어요.", ("괜찮", "쉬고")),
    ("오늘은 아무것도 하고 싶지 않아.", ("아무것도", "싶지 않")),
])
def test_empathy_uses_confirmed_situation_and_keeps_recommendation(text,expected):
    initial = analyze(text).state
    result = mood_turn(text)
    reply = result["empathy"]
    assert all(part in reply for part in expected)
    assert "마음이 가라앉으셨군요" not in reply and reply.endswith("요.")
    assert initial.emotions == result["state"].emotions
    assert initial.desired == result["state"].desired


@pytest.mark.parametrize("text", [
    "친구가 감기에 걸려서 울적하대요.", "감기에 걸리면 어쩌죠?",
    "감기에 걸렸었는데 이제 다 나았어요.", "울적한 노래를 듣고 싶어요.",
    "기분이 꿀꿀한 건 아니에요.", "기분이 가라앉으면 얘기할게요.", "기분은 괜찮지 않아요.",
    "마음이 가라앉지 않아요.", "어제는 우울했어요.", "우울증을 다룬 책을 읽고 싶어요.",
])
def test_display_does_not_assert_a_negation_report_or_hypothesis(text):
    data = describe(text)
    assert not data["emotions"] and "감기" not in data["events"]


@pytest.mark.parametrize("before", ["화가 났었는데", "아까는 화가 났는데", "걱정했는데"])
def test_current_calm_is_not_previous_upset(before):
    text = before + " 이제 마음이 가라앉았어요."
    data = describe(text)
    assert data["emotions"] == ["진정"] and data["past_emotions"]
    assert "차분" in display_reply(text)
    assert "차분" not in display_reply("마음이 가라앉았어요.")
