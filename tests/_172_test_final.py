"""168의 한영 개발 사례와 사용자 공개 회귀 사례 → 대화 분기·조건·숙소 일정 검증.
[수업 기반] 01/01_basic.py 56~95행, 08/02 langgraph_conditional_edge.py 94~119행.
[추가 개념] pytest 매개변수로 문장 가족마다 별도 실패를 남긴다. 개인 원문과 DB를 사용하지 않는다.
"""
import asyncio
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend import _053_tourism_mcp as catalog
from backend import _073_travel_chat as chat
from backend import _170_dialog as dialog
from backend import _171_stay as stay

FAMILIES = json.loads(Path(__file__).with_name("168_final_cases.json").read_text(encoding="utf-8"))["rows"]


def request(text, *extra, mood="", **kw):
    return chat.StyleTurn(text=text, mood=chat.mood_turn(mood)["state"], refinements=list(extra),
                          start_date="2030-05-03", end_date="2030-05-04", **kw)


def merged(*args, **kwargs):
    return chat.merge_turns({"turn":request(*args, **kwargs)})


@pytest.mark.parametrize("row", FAMILIES, ids=[r["family"] for r in FAMILIES])
def test_written_before_service_changes(row):
    key, text = row["family"], row["text"]
    actions = {"meta":"go","explain":"explain","complaint":"complaint","mixed":"add","undo":"undo",
               "partial":"partial","en_cancel":"undo","en_info":"explain"}
    if key in actions:
        assert dialog.action(text) == actions[key]
        if key == "mixed":
            assert "전시" in merged("카페 가고 싶어", text)["mind"]["desired"]
        return
    state = merged(text)
    mind = state["mind"]
    tags = {"stay":"숙박 중심","undecided":"숙박 중심","room":"독서","takeout":"포장","delivery":"배달",
            "inside":"객실만","sleep":"숙박 중심","en_room":"객실 식사","en_only":"넷플릭스","en_food":"배달"}
    if key in tags:
        assert state["status"] == "ready" and tags[key] in state["stay"]["tags"]
        if key in {"takeout","delivery","en_food"}:
            checks, _ = stay.details(next(h for h in catalog.read_hotels() if not h.dining), set(state["stay"]["tags"]))
            assert any("객실 취식" in msg and "미확인" in msg for msg in checks)
    elif key in {"near", "range", "en_city"}:
        assert state["status"] == "outside" and not state["calls"]
    elif key in {"base","en_fixed","standard","no_place"}:
        assert "전시" in mind["desired"] and not state.get("stay")
        if key == "en_fixed":
            assert any("예약" in n for n in state["notes"])
    elif key in {"camp","bound","safety","stream","double","access"}:
        assert state["status"] in {"empty","clarify"} and not state["options"]
        expected = {"camp":"캠핑", "bound":"예약", "safety":"음식", "stream":"필수", "double":"피하", "access":"접근"}
        assert expected[key] in state["message"]
    elif key == "free":
        assert state["status"] == "ready" and not state["text"]
    elif key == "rest":
        assert state["status"] == "rest" and not state["options"]
    elif key == "departure":
        assert state["status"] == "ready" and "종로구" in state["text"]
    elif key == "multi":
        assert state["segments"][0] is None and state["segments"][1] is not None
    elif key == "party":
        assert "음주" not in mind["desired"] and "음주" in mind["avoided"]
        assert "동생" in str(state["notes"]) and "음주" in str(state["notes"])
    elif key == "energy":
        assert "피로" in mind["emotions"] and "춤" in mind["desired"]
    elif key == "negative":
        assert "음주" in mind["avoided"] and "춤" in mind["desired"]
    elif key == "emotion":
        assert "슬픔" in mind["emotions"] and "울적" in chat.mood_turn(text)["empathy"]
    elif key == "calm":
        assert "차분" in chat.mood_turn(text)["empathy"]
    else:
        pytest.fail("기대 의미를 대조하지 않은 문장 가족")


@pytest.mark.parametrize("text", [
    "그대로 진행해줘", "응", "알겠어", "일단 추천해줘", "그냥 해줘", "아까 말했잖아", "무슨 뜻이야?",
    "뭘 더 말해야 돼?", "도대체 무슨 말을 원하는거야?", "왜 추천이 안 돼?", "다른 거 없어?", "네가 알아서 해줘",
    "3일차만 다시 추천해줘", "두 번째 코스에서 마지막 장소만 바꿔줘", "왜 이 장소를 추천하는 거야?",
    "인천도 지원하나요?", "다른 코스도 보여줘",
])
def test_dialog_does_not_spend_condition_budget(text):
    turn, info = dialog.prepare(request("전시", "실내 필수", text))
    assert turn.refinements == ["실내 필수"]
    assert info["keep"] or info["action"] == "more"


def test_limit_and_undo():
    turn = request("전시", *(["카페 추가"] * 32), question="무슨 뜻이야?")
    assert asyncio.run(chat.recommend(turn, None))["keep_result"]
    assert "32" in asyncio.run(chat.recommend(turn.model_copy(update={"question":"공원도 추가"}), None))["message"]
    before, _ = dialog.prepare(request("실내 필수", "전시 추가", "카페 추가", "방금 말한 조건은 취소할게"))
    assert before.text == "실내 필수" and before.refinements == ["전시 추가"]
    assert merged("호캉스" + " " * 996, "카페 추가")["status"] == "clarify"


def test_outside_requires_consent():
    original = "인천 계양구청에서 혼술하고 편의점 들러 소울하다호텔에서 넷플릭스 볼래요"
    first = merged(original)
    assert first["status"] == "outside" and not first["calls"]
    assert all(k in first["message"] for k in ["혼술","편의점","넷플릭스","숙소 지정"])
    assert merged(original, "서울로 가면 안 돼")["status"] == "outside"
    yes, info = dialog.prepare(request(original, "네", seoul_offer=True))
    changed = chat.merge_turns({"turn":yes})
    assert info["action"] == "switch" and "숙소 지정" not in changed["stay"]["tags"]
    assert {"혼술","편의점","넷플릭스"} <= set(changed["stay"]["tags"])
    assert merged(original, "마포구로 바꿔줘")["stay"]["districts"] == ["마포구"]


@pytest.mark.parametrize("phrase", ["휠체어 사용자야","무장애 필수", "미성년자예요","땅콩 알레르기가 있어요","반드시 금주 장소로요"])
def test_critical_mood_conditions(phrase):
    assert merged("호캉스", mood=phrase)["status"] == "clarify"


def test_hotel_fields_allowlist_and_booking():
    with pytest.raises(ValidationError):
        chat.ChatMood(hotels={"미등록 숙소":True})
    with pytest.raises(ValidationError):
        chat.ChatMood(stay_tags=["없는 조건"])
    assert merged("넷플릭스와 호캉스","호텔은 예약했으니까 변경하지마")["status"] == "clarify"
    assert merged("호텔은 예약했어요. 호캉스","예약을 취소했으니까 다른 숙소 추천해줘")["status"] == "ready"
    assert merged("호텔 예약했으니까 근처 맛집만 찾아줘", "마포구야")["status"] == "ready"
    assert merged("서울 강남구 호캉스","강서구로 바꿔줘")["stay"]["districts"] == ["강서구"]
    assert merged("호텔에서 넷플릭스 필수", "넷플릭스 조건은 취소해줘")["status"] == "ready"


def test_names_and_continuous_stay(monkeypatch):
    # 이 검사는 응답 경계만 대체한다. 별도 실브라우저 검증은 053 프로세스를 직접 호출한다.
    async def sample(state, tool):
        assert tool == "seoul_hotels" and state == {"attempts":0}
        return {"failure":None,"payload":{"places":[p.model_dump() for p in catalog.read_hotels()]}}
    monkeypatch.setattr(stay.tourism, "request_mcp", sample)
    monkeypatch.setattr(chat, "server_setting", lambda key:"0")
    def result(*args, **kwargs):
        return asyncio.run(chat.recommend(request(*args, **kwargs), None))
    r = result("호캉스", "호텔은 예약했으니까 변경하지마.")
    assert r["status"] == "pending_stay" and not r["options"]
    r = result("호캉스", "호텔은 예약했으니까 변경하지마.", "호텔 인피니", "호텔은 그대로 두고 카페만 추가해줘")
    assert len(r["options"]) == 1 and "커피숍" in str(r["options"][0]["days"][0]["stay"])
    r = result("호캉스", "호텔 인피니는 제외해줘")
    assert all("stay:infini" not in c["stop_ids"] for c in r["options"]+r["related"])
    r = result("호캉스", "호텔 인피니 말고 호텔국도")
    assert [c["stop_ids"] for c in r["options"]] == [["stay:kukdo"]]
    assert result("호캉스",mood="인피니 호텔에서 쉬고 싶어요")["options"][0]["stop_ids"] == ["stay:infini"]
    r = result("넷플릭스 보면서 치킨시켜먹으며 호캉스")
    assert len(r["options"]) == 3 and len(r["related"]) == 2 and not r["discovery"]
    scores = [c["personalization"]["score"] for c in r["options"]]
    assert scores == sorted(scores, reverse=True)
    for c in r["options"]:
        assert len(c["stop_ids"]) == 1 and len(c["days"]) == 2 and not c["days"][1]["stops"]
        assert all(d["stay"]["id"] == c["stop_ids"][0] for d in c["days"])
        assert "체크아웃" in c["days"][-1]["stay"]["items"][-1]
        assert c["timing_status"] == "conditional" and not c["fixed"]


def test_targeted_release_and_no_implicit_widening():
    assert merged("호캉스","넷플릭스는 필수인데 배달도 반드시 필요해요","넷플릭스 조건은 취소해줘")["status"] == "clarify"
    assert "티빙" in merged("티빙 보며 호캉스")["stay"]["tags"]
    assert merged("인천에서 호캉스", "서울로 바꾸지 마세요")["status"] == "outside"
    assert "숙박 중심" not in dialog.stay_tags("호텔 말고 캠핑장에서 쉬고 싶어")
    outside = merged("호캉스는 싫고 밖에서 신나게 놀고 싶어")
    assert not outside.get("stay") and outside["earlier_turn"]["active_preference"]
    assert not merged("호텔에서는 잠만 자고 하루 종일 관광하고 싶어").get("stay")
    assert merged("기분이 꿀꿀해서 오늘은 아무것도 하기 싫어")["status"] == "rest"


def test_outing_changes():
    assert merged("호캉스","호텔은 그대로 두고 카페만 추가해줘")["stay"]["outing"]["label"] == "카페"
    assert merged("호캉스","첫날은 쉬고 둘째 날에만 외출할래")["stay"]["outing"]["day"] == 2
    assert not merged("호캉스와 클럽","호텔은 그대로 두고 클럽만 빼줘")["stay"]["outing"]
    assert not merged("전시 가고 싶어","관광지는 다 빼고 호텔에만 있을래")["stay"]["outing"]
    assert merged("호캉스","넷플릭스는 안 보고 배달은 안 할래요")["stay"]["tags"] == ["숙박 중심","숙박 희망"]
    visits = merged("전시 보고 싶어요","첫날은 쉬고 둘째 날에만 외출할래")["segments"]
    assert visits[0] is None and "전시" in visits[1]["mind"]["desired"]
    assert "슬픔" not in merged("어제는 우울했는데 오늘은 신나게 놀고 싶어")["mind"]["emotions"]


# 203 U27은 이미 실패를 확인한 회귀용이다. 다른 업종과 반대 요청도 같은 경계에서 검사한다.
@pytest.mark.parametrize("text", [
    "혼자 있고 시퍼요. 서울 시내 만화방에서요.", "동네 노래방에서 한 곡 부를래요.",
    "게임방에서 쉬고 싶어요.", "잠깐 조용히 앉아서 쉬고 싶어.", "카페에서 쉬고 싶어.",
])
def test_rest_or_business_is_not_an_overnight_stay(text):
    state = merged(text, mood="사람들 앞에서 일했더니 진이 빠져요")
    assert not state.get("stay")
    assert {"숙박 중심", "숙박 희망"}.isdisjoint(state["mind"].get("stay_tags", ()))
    if "카페" in text:
        assert {"휴식", "카페"} <= set(state["mind"]["desired"])


def test_explicit_stay_survives_rest_but_can_be_withdrawn():
    assert "숙박 희망" in merged("호텔에서 푹 쉬고 싶어.")["stay"]["tags"]
    assert "숙박 희망" in merged("집에서 잘 생각이 없어요. 호텔을 추천해 줘.")["stay"]["tags"]
    assert "넷플릭스" in merged("오늘은 푹 쉴래요.", mood="호캉스하면서 넷플릭스 보고 싶어.")["stay"]["tags"]
    assert merged("피곤하지만 신나게 놀고 싶어.")["earlier_turn"]["active_preference"]
    for change in ("숙소는 빼고", "호캉스는 하지 않을래요.", "호텔에 가고 싶지 않아요."):
        state = merged("호캉스", change + " 카페에서 쉴래요.")
        assert not state.get("stay") and "카페" in state["mind"]["desired"]


def test_no_destination_preserves_booking_and_daytime_intent():
    assert merged("오늘은 아무것도 안 하고 쉬고 싶어.")["status"] == "rest"
    home = merged("호텔 인피니 예약했어요.", "오늘은 집에서 쉬고 싶어.")
    assert home["status"] == "rest" and not home["options"] and not home["calls"]
    assert home["mind"]["hotels"] == {"stay:infini": True} and "예약 유지" in home["mind"]["stay_tags"]
    daytime = merged("잠은 집에서 잘 거고 낮에만 쉬고 싶어.")
    assert daytime["status"] == "rest" and "낮" in daytime["message"]
    assert "집에서 휴식" not in daytime["mind"]["stay_tags"]
    outside = merged("잠은 집에서 자고 낮에만 카페에서 쉬고 싶어.")
    assert "카페" in outside["mind"]["desired"] and not outside.get("stay")
    assert "집에서" not in outside["text"] and "낮에만" in outside["text"]


@pytest.mark.parametrize("text", [
    "침대에서 뒹굴고 싶어.", "야식 배달시키고 방에서 영화 볼래요", "I just want to watch Netflix in my room.",
])
def test_activity_in_room_does_not_trigger_hotel_lookup(text):
    result = asyncio.run(chat.recommend(request(text), None))
    assert result["status"] in {"clarify", "pending_stay"} and not result["retrieval"] and not result["options"]
    assert "숙박 중심" not in result["state"]["stay_tags"]
    assert merged(text, "숙소도 찾아줘").get("stay")
