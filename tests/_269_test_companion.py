"""[수업 기반] 01_Python/01_basic.py 69~83행 목록·딕셔너리, 08/02 조건 분기 94~110행.
[PnJ 적용] 013의 격리 세션과 짧은 단서를 이어 수다의 응답·초안·권한을 확인한다.
"""
import json

import pytest
from fastapi import Request
from backend import _002_accounts as accounts

from backend import _267_companion as talk
from backend._001_database import database
from tests._013_test_api import client, enroll


def conversation(*messages, lang="ko", tone=""):
    result, context = [], {}
    for text in messages:
        answer = talk.respond(talk.Message(text=text, lang=lang, context=context), tone)
        assert answer["message"].strip()
        context = answer["context"]
        result.append(answer)
    return result


@pytest.fixture
def research_client(client,monkeypatch):
    """이전 수다 HTTP 계약은 격리된 테스트에서만 같은 서비스 경계로 검증한다."""
    router=client.app.router
    assert not any(getattr(r,"path",None)=="/api/companion" for r in router.routes)
    monkeypatch.setattr(router,"routes",list(router.routes))

    @client.app.post("/api/companion")
    def casual_talk(data: talk.Message, request: Request):
        with database() as db:
            owner=accounts.settings_owner(db,request)
            style=accounts.tone(db,owner)
        return talk.respond(data,style)

    # 정적 자산 루트가 마운트된 상태에서도 이 시험 안에서만 연구 라우트를 먼저 대조한다.
    router.routes.insert(0,router.routes.pop())
    return client


def test_no_travel_authority(research_client):
    """NEXT-25·28·33. 다른 세션·위조된 도구·회원 필드와 공백 거부, 수다 요청 전후 DB 전체 비교."""
    client = research_client
    endpoint = "/api/companion"
    query = {"text": "오늘 별일 없어서 그냥 심심해."}
    assert client.post(endpoint, json=query).status_code == 401
    enroll(client)
    with database() as db:
        before = list(db.iterdump())
    for extra in ({"text": "  "}, {"text": "가"*601}, {"plan": 1}, {"owner": 42},
                  {"context": {"save": 1}}, {"context": {"round": 5}}, {"lang": "other"}):
        assert client.post(endpoint, json={**query, **extra}).status_code == 422
    assert client.post(endpoint, json=query, headers={"X-PnJ-Account": "0"}).status_code == 401
    first = client.post(endpoint, json=query)
    assert first.status_code == 200 and first.headers["cache-control"] == "no-store"
    assert "게임" in first.json()["message"]
    data = client.post(endpoint, json={"text": "2일차에 카페 하나 더 넣어 줘.", "context":first.json()["context"]}).json()
    assert data["draft"] == "2일차에 카페 하나 더 넣어 줘"
    assert set(data) == {"draft", "message", "context", "expression", "choices"}
    with database() as db:
        assert before == list(db.iterdump())


def test_bus_five_turns():
    a,b,c,d,e = conversation("버스 기다리는데 심심해.", "밸런스 게임 하자.", "두 번째. 짐이 많거든.",
                             "근데 오늘은 가방 하나만 들고 나왔어.", "이제 버스 왔다!")
    assert "게임" in a["message"] and len(b["choices"]) == 2
    assert b["choices"] != c["choices"] and "짐" in c["message"]
    assert "하나" in d["message"] and "챙기" in e["message"]
    assert e["context"]["round"] == -1 and not e["context"]["waiting"]
    assert not any(turn["draft"] for turn in (a,b,c,d,e))


@pytest.mark.parametrize("lang", ["ko","en"])
def test_complete_game(lang):
    game = conversation("밸런스 게임" if lang == "ko" else "Would you rather", lang=lang)[0]
    pairs = set()
    for i in range(5):
        pairs.add(tuple(game["choices"]))
        assert game["context"]["round"] == i and game["expression"] == "playful"
        game = talk.respond(talk.Message(text=game["choices"][i%2], context=game["context"], lang=lang))
        assert not game["draft"] and game["context"]["last_pick"] == i%2+1
    assert len(pairs) == 5 and not game["choices"] and game["context"]["round"] == -1


@pytest.mark.parametrize("text", [
    "아까 고깃집 하나 더 넣을까 하다가 말았어. 근데 너는 삼겹살 좋아해?",
    "일정에 카페 넣어 줘야 할지 모르겠어.", "전시회를 추가하지마.", "카페를 넣어 달라고 했었지.",
    "예약 취소해", "카페 넣어 줘. 아니 하지 마.", "Do not add a cafe.", "Do you like pork belly?",
])
def test_talk_no_false_handoff(text):
    answer = conversation(text)[0]
    assert not answer["draft"]
    if "삼겹살" in text:
        assert "직접" in answer["message"]


@pytest.mark.parametrize(("text", "expected"), [
    ("비밀 얘긴 여기까지. 2일차에 카페 하나 더 넣어 줘.", "2일차에 카페 하나 더 넣어 줘"),
    ("아까 그 얘기는 잊고, 셋째 날에 박물관도 넣어 줄래?", "셋째 날에 박물관도 넣어 줄래"),
    ("I collect hats. Please add another cafe.", "Please add another cafe"),
])
def test_one_sentence(text, expected):
    assert conversation(text)[0]["draft"] == expected


def test_collection_independent_of_edit():
    a,b,c = conversation("요즘 모자를 모아.", "둘째 날에 카페를 추가해 줘.", "내가 아까 뭘 모은다고 했지?")
    assert a["context"]["collection"] == "모자" and b["draft"] and "모자" in c["message"]
    assert not c["draft"]
    assert "모자" not in conversation("아까 뭘 모은다고 했지?")[0]["message"]


def test_quiet_prints_no_questions():
    answers = conversation("오늘은 위로도 조언도 말고 그냥 들어 줘.", "미팅이 두 개나 취소됐어.",
                           "자꾸 질문하지 않았으면 좋겠어.", "오늘 좀 지쳐.", "기다리면서 심심해.")
    assert "두 개나" in answers[1]["message"]
    for turn in answers:
        assert "?" not in turn["message"] and not turn["choices"] and turn["context"]["quiet"]


def test_camera_correction():
    answers = conversation("필름 카메라를 샀어.", "아니, 정확히는 친구한테 빌렸어.", "사진은 흑백으로 찍고 싶어.",
                           "첫 장에는 뭐가 좋을까?", "그 친구한텐 뭐라고 고맙다고 할까?")
    assert len({a["message"] for a in answers}) == 5
    assert "필름 카메라" in answers[1]["message"] and answers[1]["expression"] == "sorry"
    assert "흑백" in answers[3]["message"] and "빛" in answers[3]["message"]
    assert "빌려" in answers[4]["message"] and "흑백" in answers[4]["message"]
    corrected = conversation("카메라를 샀어", "아니 친구가 전에 빌려준 거야.", "컬러로 찍을래", "감사를 어떻게 전하지?")
    assert corrected[1]["context"]["borrowed"] and "빌려" in corrected[-1]["message"]
    assert "흑백" not in corrected[-1]["message"]


def test_safe_faces_and_person():
    sequence = conversation("오늘 진짜 지쳤어.", "아까보다는 나아졌어. 막 신나는 건 아니고.", "그냥 조용히 있고 싶어.")
    assert [row["expression"] for row in sequence] == ["empathyA","relief","listening"]
    pair = conversation("친구는 힘들었다는데 나는 오늘 기분이 괜찮아.", "친구 얘기 좀 들어 줬어.")
    assert all(row["expression"] == "listening" and "친구" in row["message"] for row in pair)
    assert "들어주" in pair[-1]["message"]


def test_fresh_chat_must_not_invent_a_color():
    question = "아까 내 가방은 무슨 색이었지?"
    answer = conversation("내 가방은 보라색이야", question)[1]
    assert "보라색" in answer["message"]
    fresh = conversation(question)[0]
    assert "듣지 못" in fresh["message"] and not fresh["context"]["bag"]


@pytest.mark.parametrize("text", ["오늘은 좀 외로워.", "조금 우울해", "오늘 진짜 화나", "뭔가 걱정돼"])
def test_distress(text):
    assert conversation(text)[0]["expression"] == "empathyA"


def test_variants_and_limits():
    answers = conversation("전철 기다리는 중이야", "좋아", "창가!", "게임 그만", "요새 우표를 수집해.", "내가 뭘 모은다고 했지?")
    assert "창가" in answers[1]["choices"][0]
    assert answers[2]["context"]["last_pick"] == 1 and not answers[3]["choices"]
    assert "우표" in answers[-1]["message"]
    hobby = conversation("제 취미는 뜨개질이야", "직접 목도리를 만들고 싶었거든", "내 취미가 뭐랬더라?")
    assert all("뜨개질" in line["message"] for line in hobby)
    assert conversation("힘들었는데 지금은 괜찮아")[0]["expression"] == "relief"
    assert "어떤 노래" in conversation("음악 듣고 있어")[0]["message"]
    assert "잠이 안" in conversation("잠이 안 와.")[0]["message"]
    assert conversation("그냥 내 말만 들어 줘", "이제 질문해도 돼")[-1]["expression"] == "curious"
    assert len({conversation("피곤해.", tone=code)[0]["message"] for code in ("","T","F")}) == 3
    for utterance in ["지금 날씨 어때?", "내 위치는?", "지금 어디 있지? 내 위치 알아?"]:
        assert "알 수 없" in conversation(utterance)[0]["message"]
    assert "주소" not in json.dumps(conversation("지금 주소는 비밀")[-1]["context"], ensure_ascii=False)
