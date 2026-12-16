"""11-PLUS. 공개 시설·합성 문장·격리 테스트 회원 환경 → 근거와 표시 경계 확인.
[수업 기반] 01/01_basic.py 56~105행 목록과 집합, 08/02 94~119행의 조건 분기.
[추가 개념] 076처럼 pytest가 각 시험에 독립 경로를 준다. 실제 회원·비공개 후기·외부 API를 쓰지 않는다.
"""
import hashlib
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend import _004_main as web
from backend import _073_travel_chat as chat
from backend import _171_stay as stay
from backend import _181_amenities as hotel


@pytest.mark.parametrize("words, meaning", [
    ("넷플릭스 잘 봤어요.", "experience"),
    ("넷플릭스가 안 돼서 아쉬웠어요.", "negative"),
    ("넷플릭스를 개인 아이디로 로그인해서 봤어요.", "personal"),
    ("넷플릭스 되는 줄 알고 갔는데 안 됐어요.", "negative"),
    ("넷플릭스 되는 객실로 업그레이드했어요.", "room_only"),
    ("넷플릭스 되나요?", "question"),
    ("넷플릭스 대신 유튜브만 봤어요.", "unused"),
    ("넷플릭스 기대해요.", "unconfirmed"),
    ("OTT가 많아요", "unrelated"),
])
def test_review_is_not_a_promise(words, meaning):
    assert hotel.review_signal(words) == meaning


def test_review_scope_and_conflict():
    base = {"permitted": True, "hotel":"demo", "room":"A",
            "date":"2025-01-25", "text":"넷플릭스 봤어요"}
    def status(rows, official=None):
        return hotel.review_status(rows, "demo", "A", date(2025, 1, 1), official)
    for change in [{"permitted":False}, {"room":""}, {"hotel":"other"}, {"room":"B"},
                   {"date":"2023-01-02"}, {"date":"203x"}, {"date":"2999-12-01"}]:
        assert status([{**base, **change}]) == "unknown"
    assert status([base]) == "experience"
    assert status([base], "unavailable") == "conflict"
    refused = {**base,"text":"넷플릭스 안 됐어요"}
    assert status([refused, base]) == status([refused], "conditional") == "conflict"
    assert status([refused]) == "unknown"


def test_ott_does_not_mean_netflix_and_food_grouping():
    hotels = stay.catalog.read_hotels()
    tags = {"넷플릭스", "배달", "치킨"}
    scores = {}
    for place in hotels:
        _, fit = stay.details(place, tags)
        evidence = fit["positive_coverage"]
        assert fit["netflix"]["status"] in {"conditional","unknown"}
        if fit["netflix"]["status"] == "unknown":
            assert "넷플릭스" not in evidence["matched"]
            assert "문의" in fit["netflix"]["description"]
        else:
            assert fit["netflix"]["account"] and fit["netflix"]["url"].startswith("https://")
        # 배달·취식·치킨을 한 묶음으로 세는 가상 값은 비교만 하고 서비스 점수로 쓰지 않는다.
        marked = set(evidence["matched"])
        food = len(marked & {"배달 수령", "객실 취식", "치킨"}) / 3
        grouped = (1 + ("넷플릭스" in marked) + food) / 3
        scores[place.id] = (fit["score"], grouped)
    assert sorted(a for a,b in scores.values()) == [.2]*4 + [.8]*2
    assert sorted(scores, key=lambda k:scores[k][0]) == sorted(scores, key=lambda k:scores[k][1])
    assert hotel.facility(hotels[0].model_copy(update={"ott":"넷플릭스 서비스 종료"}))["status"] == "unknown"


def test_requirement_vs_preference():
    def check(text):
        return chat.merge_turns({"turn":chat.StyleTurn(text=text)})
    wanted = check("넷플릭스 보면서 호캉스 하고 싶어.")
    required = check("넷플릭스가 반드시 되는 호텔만 추천해줘.")
    assert wanted["status"] == "ready" and "넷플릭스" in wanted["stay"]["tags"]
    assert required["status"] == "clarify" and not required["options"]
    assert "객실" in required["message"]


def test_display_cues_cannot_change_recommendation_inputs():
    with pytest.raises(ValidationError):
        chat.ChatMood(talk_cues=["입력 문장 그대로"])
    mood = chat.mood_turn("일 끝나고 피곤해요")["state"]
    turn = chat.StyleTurn(text="술 없이 춤을 추고 싶어요", mood=mood)
    assert "피로" in turn.mood.talk_cues
    original = chat.merge_turns({"turn":turn})
    empty = turn.model_copy(update={"mood":turn.mood.model_copy(update={"talk_cues":[]})})
    alternate = chat.merge_turns({"turn":empty})
    for name in ("text","mind","previous","earlier_turn","dates","status"):
        assert original[name] == alternate[name]


def test_lodging_rejection_is_not_a_hotel_request():
    for refusal in ("호캉스는 별로야.", "호텔은 별로예요.", "숙소는 별로 안 끌려요"):
        assert "숙박 중심" not in chat.mood_turn(refusal)["state"].stay_tags
        turn = chat.StyleTurn(text="호캉스", refinements=[refusal+" 전시를 보자."])
        assert not chat.merge_turns({"turn":turn}).get("stay")
    assert "숙박 중심" in chat.mood_turn("호캉스는 별로 안 싫어요.")["state"].stay_tags
    turn = chat.StyleTurn(text="친구는 클럽에 가자는데 나는 호텔에 있고 싶어")
    assert chat.merge_turns({"turn":turn})["stay"]["outing"] == {}


def test_solo_retraction_and_unrelated_beverage():
    for words in ("혼술은 안 마실래요", "혼술하려고 했는데 그냥 안 마실래."):
        state = chat.mood_turn(words)["state"]
        assert "혼술" not in state.stay_tags and "음주" in state.avoided
    for correction, keep in [("그냥 안 마실래", False), ("커피는 안 마실래", True)]:
        turn = chat.StyleTurn(text="호캉스 하면서 혼술할래", refinements=[correction])
        merged = chat.merge_turns({"turn":turn})
        assert ("혼술" in merged["stay"]["tags"]) == keep
        assert ("음주" in merged["mind"]["avoided"]) != keep


def test_public_photo_boundary(tmp_path, monkeypatch):
    monkeypatch.setenv("PNJ_DB_PATH", str(tmp_path / "trial.sqlite3"))
    # 외부 캐시가 없는 새 설치에서도 실제 API를 검사하도록 임시 경로에 공개 시험 파일을 둔다.
    monkeypatch.setattr(web, "PROJECT", tmp_path)
    folder = tmp_path / "data/cache/phase11-plus"
    folder.mkdir(parents=True)
    content = b"local-fixture"
    name = hashlib.sha256(content).hexdigest()+".jpg"
    (folder / name).write_bytes(content)
    with TestClient(web.app) as client:
        prefix = "/api/place-photos/"
        res = client.get(prefix + name)
        assert res.status_code == 200 and res.content == content
        assert "public" in res.headers["cache-control"] and res.headers["x-content-type-options"] == "nosniff"
        for missing in ("missing", "pnj.sqlite3", "f"*64+".jpg", name+".txt"):
            res = client.get(prefix + missing)
            assert res.status_code == 404 and res.headers["cache-control"] == "no-store"
        assert client.get("/api/me").headers["cache-control"] == "no-store"


def test_licensed_photo_index():
    photos = json.loads(Path("frontend/src/180_place_photos.json").read_text(encoding="utf8"))["photos"]
    assert len({row["file"] for row in photos.values()}) == len(photos)
    for row in photos.values():
        assert row["credit"] and row["license"] in {"공공누리 제1유형", "공공누리 제3유형"}
        assert row["width"] > 0 and row["height"] > 0
        assert row["url"].startswith("https://tong.visitkorea.or.kr/")
