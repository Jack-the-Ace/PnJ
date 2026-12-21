"""[수업 기반] 01_Python/01_basic.py 69~83행, 08/02 langgraph_conditional_edge.py 94~116행,
09/01 github_mcp_client.py 35~54행의 상태 분기·도구 확인.
[PnJ 적용] 목적지 없는 휴식 여행과 추가 실내 희망 → 실제 추천 및 저장 전 근거 대조.
"""
from datetime import datetime, timedelta

import pytest

from backend import _062_recommendation_graph as anchors
from backend import _073_travel_chat as chat
from backend import _170_dialog as dialog
from tests._013_test_api import body, client, enroll, full_answers, submit
from tests._214_test_avatar_matrix import api


@pytest.mark.parametrize("text,prior,solo", [
    ("혼자서 푹 쉬고 싶어요.", False, True),
    ("혼자 산책하고 싶어.", False, True),
    ("친구가 혼자 쉬고 싶대요.", False, False),
    ("지난번에는 혼자 갔는데 이번엔 미정이에요.", False, False),
    ("혼자 고민 중이에요.", False, False),
    ("실내에서 편히 쉬고 싶어요.", True, True),
    ("혼자 쉬고 싶지 않아요.", True, False),
    ("이번에는 동생이랑 같이 갈래요.", True, False),
])
def test_party_scope(text, prior, solo):
    tags = dialog.stay_tags(text, {"혼자 여행"} if prior else ())
    assert ("혼자 여행" in tags) is solo


@pytest.mark.parametrize("text,label,strict", [
    ("가능하면 실내에서 책을 읽을래요.", "실내", False),
    ("야외에서 산책할 곳 위주로 찾아줘.", "야외", False),
    ("실내에서만 쉴 거예요.", "실내", True),
    ("반드시 야외에서 산책하고 싶어요.", "야외", True),
    ("실내에서 쉴 곳 위주로 찾아줘. 실내는 필수야.", "실내", True),
])
def test_soft_and_strict_places(text, label, strict):
    request = anchors.tourism.TourismRequest(text=text)
    state = anchors.prepare_request({"request":request, "profile":None})
    assert (label in state["filters"].required) is strict
    if not strict:
        assert label in state["mind"].preferences


@pytest.mark.parametrize("text,goal,skip,preferred", [
    ("연인과 실내 전시 위주로 보되 야외 산책은 빼주세요.", "전시", "산책", "실내"),
    ("실외 걷기는 빼고 실내 쇼핑 중심으로.", "쇼핑", "산책", "실내"),
    ("야외 산책 위주로, 실내 카페는 제외해 줘.", "산책", "카페", "야외"),
])
def test_skipped_activity_setting_does_not_turn_into_a_preference(text, goal, skip, preferred):
    turn = chat.StyleTurn(text=text)
    state = chat.merge_turns({"turn":turn, "profile":None})
    assert turn.text == text and state["status"] == "ready"
    assert state["mind"]["desired"] == [goal]
    assert state["mind"]["preferences"] == [preferred]
    assert state["mind"]["avoided"] == [skip]
    assert not state["mind"]["required"]


def test_allowing_an_activity_only_relaxes_that_restriction():
    turn = chat.StyleTurn(text="실내 전시 위주로, 야외 산책은 빼줘.",
                          refinements=["야외 산책도 괜찮아졌어. 전시는 유지해 줘."])
    state = chat.merge_turns({"turn":turn, "profile":None})
    assert state["status"] == "ready"
    assert state["mind"]["desired"] == ["전시"]
    assert state["mind"]["preferences"] == ["실내"]
    assert not state["mind"]["avoided"]


@pytest.mark.parametrize("text", ["야외 산책은 빼지 마세요.", "실내 카페는 제외하지 않을래요.",
                                  "실내 전시 위주로 말고", "실내에서만 쉴 거예요."])
def test_do_not_rewrite_double_negative_or_required_activity(text):
    assert chat.scoped_activities(text) == text


def test_indoor_rejection_does_not_exclude_same_outdoor_activity():
    turn = chat.StyleTurn(text="실내 전시 빼고 야외 전시 위주로 볼래요.")
    state = chat.merge_turns({"turn":turn, "profile":None})
    assert "전시" not in state["mind"]["avoided"]
    assert "전시" in state["mind"]["desired"]


@pytest.mark.parametrize("text", ["대중교통은 안 탈래요.", "대중 교통 없이 여행하고 싶어요."])
def test_transit_refusal_is_not_a_preference(text):
    state = chat.mood_turn(text)["state"]
    assert "이동수단 확인" in state.stay_tags
    assert "대중교통" not in state.context.transport


@pytest.mark.parametrize("phrase", ["덜 북적이는", "덜 혼잡한", "조금 덜 붐비는"])
def test_prefer_fewer_people_without_guarantee(phrase):
    # 현재 시각의 관람객 수는 알 수 없다. 비교 표현을 혼잡 선호로 뒤집지 않는다.
    turn = chat.StyleTurn(text=f"카페에 가고 싶어요. {phrase} 동네로요.")
    merged = chat.merge_turns({"turn":turn, "profile":None})
    assert "조용한 환경" in merged["mind"]["preferences"]
    assert "혼잡" not in merged["mind"]["preferences"]
    assert "카페" in merged["mind"]["desired"]
    assert any("혼잡도" in note and "확인" in note for note in merged["notes"])


def test_quiet_rest_follow_up(client, monkeypatch):
    """격리 회원과 실제 053 MCP로 검증한다. 장소명을 정답으로 고정하지 않고 채택한 장소 근거를 비교한다."""
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    member = enroll(client)
    client.headers["X-PnJ-Account"] = str(member["user"]["id"])
    answers = full_answers()
    for index, answer in enumerate(answers):
        answer["value"] = (index * 3) % 5 + 1
    draft = member["draft"]
    assert len(submit(client, draft, body(draft, answers)).json()["scores"]) == 12
    api(client, "PATCH", "me/avatar", {"avatar_id":"yuri"})

    # 현재 날짜와 무관하게 다음 주 이후의 토요일 당일로 비교한다.
    today = datetime.now(chat.KST).date()
    day = (today + timedelta(days=7 + (5 - today.weekday()) % 7)).isoformat()
    reply = api(client, "POST", "travel/mood", {
        "text":"요즘 회사 일 때문에 너무 지쳤어요. 혼자 조용히 쉬고 싶은데 어디로 가야 할지 잘 모르겠어요."
    })
    assert "회사 일" in reply["empathy"] and "혼자 조용히" in reply["empathy"]
    mood = reply["state"]
    assert "피로" in mood["emotions"] and not mood["context"]["place"]
    request = {"mood":mood, "text":"대중교통으로 이동하고 싶어요.", "start_date":day, "end_date":day}
    original = api(client, "POST", "travel/recommend", request)
    changed = api(client, "POST", "travel/recommend", {
        **request,
        "refinements":["처음 조건은 그대로 유지하고, 이번에는 실내에서 편하게 쉴 수 있는 장소 위주로 바꿔 주세요."],
        "omit":[s["place"]["id"] for o in original["options"] for s in o["days"][0]["stops"] if s["role"] == "anchor"],
    })
    for result in (original, changed):
        assert result["start_date"] == result["end_date"] == day
        assert result["status"] == "ok" and len(result["options"]) == 3
        assert all(not c["failure"] for c in result["retrieval"])
        assert {"recommendation_candidates", "course_neighborhoods"} <= {c["tool"] for c in result["retrieval"]}
        state = result["state"]
        assert state["context"]["transport"] == ["대중교통"]
        assert "혼자 여행" in state["stay_tags"] and "휴식" in state["desired"]
        assert "조용한 환경" in state["preferences"]
        scores = [o["personalization"]["score"] for o in result["options"]]
        assert scores == sorted(scores, reverse=True)
        for course in result["options"]:
            facts = {e["label"]:e for e in course["request_evidence"]}
            for label in ("혼자 여행", "대중교통", "선호 · 조용한 환경"):
                assert facts[label]["status"] == "check"
            for leg in course["days"][0]["legs"]:
                assert leg["mode"] == "transit"
                if leg["status"] == "unknown":
                    assert leg["min_minutes"] is None and leg["max_minutes"] is None
    assert "실내" in changed["state"]["preferences"] and "실내" not in changed["state"]["required"]
    assert [o["stop_ids"] for o in original["options"]] != [o["stop_ids"] for o in changed["options"]]
    for course in changed["options"]:
        entries = {e["label"]:e for e in course["request_evidence"]}
        assert "필수 · 실내" not in entries
        indoor = entries["선호 · 실내"]
        places = [s["place"] for s in course["days"][0]["stops"]]
        assert indoor["status"] == "confirmed" and indoor["place_id"] in {p["id"] for p in places if p["indoor"]}
        if any(not p["indoor"] for p in places):
            assert "곳 중" in indoor["detail"]

    choice = changed["options"][0].copy()
    saved = api(client, "POST", "plans", {"option_id":choice.pop("option_id"), "style":"P&J"})
    assert api(client, "GET", "plans/" + saved["id"])["course"] == {**choice, "style":"P&J"}


@pytest.mark.parametrize("text,expected", [
    ("업무 때문에 지쳤어요. 편히 쉬고 싶어요.", True),
    ("친구가 야근하느라 지쳤어요. 저는 쉬고 싶어요.", False),
    ("지난주 회사 일 때문에 지쳤어요. 지금은 괜찮고 쉬고 싶어요.", False),
    ("회사 일 때문에 지쳤다는 건 아니고 잠깐 쉬고 싶어요.", False),
    ("야근 때문에 지쳤지만 쉬고 싶지 않아요.", False),
])
def test_work_rest_subject_and_time(text, expected):
    from backend._176_talk import companion_reply

    # 209가 실제로 확인한 원인만 요약하고, 말투는 사건과 희망을 뒤집지 않는다.
    for tone in ("", "T", "F"):
        assert ("에 많이 지치셨군요." in companion_reply(text, tone=tone)) == expected


def test_mood_change_does_not_become_an_exercise_request(client):
    """합성 회원으로 민과 유리, 기본·T·F의 공통 사실과 실제 화면용 표정 지시를 비교한다."""
    from backend._117_daily_context import describe

    member = enroll(client)
    client.headers["X-PnJ-Account"] = str(member["user"]["id"])
    text = "스트레스 받는 일이 있었는데 원영적 사고를 발휘해서 열심히 운동했더니 기분이 한결 나아졌어!"
    detail = describe(text)
    assert detail["past_emotions"] == ["스트레스"] and detail["emotions"] == []
    states = []
    for mbti in (None, "ENTJ", "ENFP"):
        api(client, "PATCH", "me/profile", {"mbti":mbti})
        answers = []
        for avatar in ("min", "yuri"):
            api(client, "PATCH", "me/avatar", {"avatar_id":avatar})
            response = client.post("/api/travel/mood", json={"text":text})
            assert response.status_code == 200 and response.headers["X-PnJ-Reply"] == "listen"
            answer = response.json()
            states.append(answer["state"])
            answers.append(answer["empathy"])
            assert all(word in answer["empathy"] for word in ("있으셨", "원영적 사고", "운동", "기분이 한결 나아"))
            assert not any(word in answer["empathy"] for word in ("계시는군요", "오래", "언제부터"))
        assert answers[0] == answers[1]
    assert all(value == states[0] for value in states)
    state = states[0]
    assert not any(state[k] for k in ("emotions", "desired", "talk_cues", "active_preference", "energetic"))
    assert not state["experience"]["primary"]


@pytest.mark.parametrize("text,expected", [
    ("운동했는데도 하나도 안 나아졌어", "나아지지 않"),
    ("잠깐 나아졌다가 지금은 더 힘들어", "힘드"),
    ("친구가 운동하고 나아졌대", "친구"),
    ("기분이 나아졌으면 좋겠어", "좋겠"),
    ("지금은 기분이 나아졌으면 좋겠어요.", "좋겠"),
    ("스트레스를 받았지만 운동해도 나아지지 않았어", "나아지지 않"),
])
def test_no_false_recovery(text, expected):
    for tone in ("", "T", "F"):
        turn = chat.mood_turn(text, tone=tone)
        assert expected in turn["empathy"]
        assert not any(word in turn["empathy"] for word in ("다행", "마음이 놓여", "나아지셨", "원영적"))
        assert "기쁨" not in turn["state"].emotions


@pytest.mark.parametrize("text,done", [
    ("스트레스가 심했지만 산책했더니 기분이 나아졌어. 카페에 가고 싶어.", "산책"),
    ("산책하고 기분이 한결 나아졌어 카페 가고 싶어", "산책"),
    ("스트레스를 받았는데 운동하고 나니 기분이 훨씬 나아졌어요. 카페 갈래요.", "운동"),
    ("스트레스가 쌓였는데 조깅하니 좀 나아졌어요. 카페에 가고 싶어요.", "조깅"),
])
def test_past_action_keeps_later_travel_wish(text, done):
    turn = chat.mood_turn(text)
    assert turn["state"].desired == ["카페"] and turn["state"].emotions == []
    assert done in turn["empathy"] and "나아졌다니" in turn["empathy"]
    assert "원영적" not in turn["empathy"]


def test_only_reported_self_change_can_update_current_mood(client):
    """최초 발화와 후속 대화를 구분한다. 미호전·희망·전언은 기존 추천과 감정을 덮지 않는다."""
    enroll(client)
    mood = api(client, "POST", "travel/mood", {"text":"스트레스가 심해요. 술은 피하고 싶어요."})["state"]
    assert mood["emotions"] == ["스트레스"] and mood["avoided"] == ["음주"]
    for text, improved in [
        ("운동했는데도 하나도 안 나아졌어", False),
        ("친구가 운동하고 나아졌대", False),
        ("지금은 기분이 나아졌으면 좋겠어", False),
        ("운동했더니 기분이 한결 나아졌어.", True),
    ]:
        answer = api(client, "POST", "travel/recommend", {
            "mood":mood, "text":"전시를 보고 싶어요", "refinements":[text],
        })
        assert answer["keep_result"] and answer["retrieval"] == []
        assert ("mood_update" in answer) == improved
        if improved:
            assert answer["mood_update"] == {"emotions":[], "talk_cues":[]}
