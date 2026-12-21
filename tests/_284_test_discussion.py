"""[수업 기반] 01_Python/01_basic.py 69~83행 사전·목록. [PnJ 적용] 한 탭의 연속 단서와 읽기 전용 경계."""
import pytest
from backend import _267_companion as chat, _278_topic_model as model, _176_talk as talk


def turns(*messages):
    memory = {}
    for text in messages:
        answer = chat.respond(chat.Message(text=text, context=memory))
        assert not answer["draft"]
        memory = answer["context"]
        yield answer


@pytest.mark.parametrize("key,topic", [("원두", "원두"), ("사진 찍는 법", "사진"), ("와인", "와인"),
                                        ("음악", "음악"), ("키보드", "키보드"), ("자전거", "자전거")])
def test_stop_and_switch(key,topic):
    a,b = turns("밸런스 게임",f"이거 말고... 혹시 {key}도 알아?")
    assert a["choices"] and not b["choices"]
    assert b["context"]["round"] == -1 and b["context"]["question"]["subject"] == topic
    assert topic in b["message"]


def test_stop_only():
    a,b = turns("밸런스 게임","이제 그만하자")
    assert not b["choices"] and b["context"]["round"] == -1
    assert not b["context"]["question"]["subject"]


def test_correction_and_memory():
    results=list(turns("와인에 대해 좀 아냐고...", "달고 저렴한 걸로. 자세한 건 몰라", "1만원 정도면 돼",
                       "아니, 2만원까지 가능해. 단 건 여전히 좋아", "그 조건으로","질문 더 하지 말고 있는 조건에서 추천해줘"))
    for item in results[-3:]:
        assert "2만원" in item["message"] and "달콤" in item["message"] and "?" not in item["message"]
    assert results[1]["context"]["question"]["declined"]
    assert "재고" in results[-1]["message"]


def test_new_subject():
    a,b,c,d=turns("선물용으로 가볍고 저렴한 기념품이 좋아","방금 말한 그대로야..",
                  "그거 말고 사진 얘기하자","밤에 찍으면 왜 흔들리지?")
    assert all(x in b["message"] for x in ["선물","가볍","저렴","기념품"])
    assert "셔터" in d["message"] and not d["context"]["question"]["traits"]
    assert "?" not in b["message"]


@pytest.mark.parametrize("text",["오늘은 무난한 하루였어","오늘은 평범한 하루였어요.","별일 없는 하루야"])
def test_neutral(text):
    assert "평소처럼" in talk.trial_reply(text,"D")


@pytest.mark.parametrize("text",["게임을 끝내고 사진 찍는 법을 알려 줄래?", "펜션 고를 때 확인할 것 추천해줘"])
def test_not_pen(monkeypatch,text):
    monkeypatch.setenv("PNJ_TOPIC_MODEL","off")
    r=next(turns(text))
    assert not r["context"]["model_used"] and "펜 얘기" not in r["message"]


@pytest.mark.parametrize("fault",["missing","off","broken"])
def test_fallback(monkeypatch,tmp_path,fault):
    path=tmp_path/"bad.json"
    if fault=="broken":
        path.write_text("{",encoding="utf8")
    if fault=="off":
        monkeypatch.setenv("PNJ_TOPIC_MODEL","off")
    else:
        monkeypatch.setattr(model,"MODEL_PATH",path)
    a=next(turns("가까운 박물관을 고르는 방법은?"))
    assert a["message"] and not a["context"]["model_used"]
