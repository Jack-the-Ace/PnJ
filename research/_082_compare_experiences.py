"""공개 합성 요청과 격리 회원 → 실제 대화 API·MCP 응답의 날짜별 활동 근거 비교.

[수업 기반] 08/02 langgraph_conditional_edge.py 95~127행 분기, 09/01 github_mcp_client.py
73~98행 도구 반환 확인. 기존 065의 가입·검사 함수를 사용하고 실회원의 대화나 DB는 열지 않는다.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend._004_main import app
from backend._053_tourism_mcp import Place
from backend._061_personalization import features
from ._065_compare_recommendations import ORIGIN, ROOT, enroll


REQUEST = "술을 마시며 춤추고 사람들과 어울리고 싶어."
CASES = [
    ("원요청·날짜 미정", "설레.", REQUEST, None, None),
    ("원요청·이틀", "설레.", REQUEST, "2026-12-11", "2026-12-12"),
    ("안무 수업", "", "K-POP 안무를 배우고 싶어.", None, None),
    ("클럽", "", "클럽에서 신나게 춤추고 싶어.", None, None),
    ("음주 회피", "", "술 없이 춤추고 싶어.", None, None),
    ("교류", "", "사람들과 어울리고 새로운 친구를 만나고 싶어.", None, None),
    ("음악 감상", "", "조용하게 음악을 감상하고 싶어.", None, None),
    ("피로·밤", "", "피곤하지만 밤에는 신나게 놀고 싶어.", None, None),
    ("날짜별 희망", "설레.", "첫날은 클럽에서 춤추고 싶어. 둘째 날은 박물관에서 전시를 보고 싶어.", "2026-12-11", "2026-12-12"),
    ("서로 다른 두 경험", "", "클럽에서 춤추고 싶어. 그리고 박물관에서 전시도 보고 싶어.", "2026-12-11", "2026-12-12"),
    ("첫 턴의 활동", REQUEST, "", "2026-12-11", "2026-12-12"),
]

# 이름과 순위를 고정하면 자료 갱신 때마다 오류가 난다. 방문에서 실제로 가능한 활동을 검사한다.
EXPECTED = {
    "원요청·날짜 미정": {"음주", "자유 댄스"}, "원요청·이틀": {"음주", "자유 댄스"},
    "첫 턴의 활동": {"음주", "자유 댄스"}, "안무 수업": {"K-POP", "댄스 수업"},
    "클럽": {"클럽", "자유 댄스"}, "음주 회피": {"춤", "음주 없는 활동"},
    "교류": {"교류 프로그램"}, "음악 감상": {"조용한 음악 감상"}, "피로·밤": {"야간 활동"},
}


def inspect_course(label, course):
    """날짜마다 핵심 장소의 실제 활동을 확인하고, 비교에 필요한 공개 장소 정보만 보관한다."""
    assert len(set(course["stop_ids"])) == len(course["stop_ids"])
    days = []
    anchor_features = []
    for day in course["days"]:
        visits = []
        for stop in day["stops"]:
            place = Place.model_validate(stop["place"])
            if stop["role"] == "anchor":
                facts = features(place)
                assert place.source_url and place.activity_basis, place.name_ko
                anchor_features.append(facts)
                if day.get("match_kind") == "nearby":
                    assert day["match_reason"] and course["personalization"]["score"] is not None
                elif label == "날짜별 희망":
                    expected = {"클럽", "자유 댄스"} if day["day_index"] == 1 else {"전시"}
                    assert expected <= facts, (label, place.name_ko)
                elif label in EXPECTED:
                    assert EXPECTED[label] <= facts, (label, place.name_ko)
                if label in {"음주 회피", "필수 춤·금주"}:
                    assert "음주 없는 활동" in facts, (label, place.name_ko)
                if label == "필수 춤·금주":
                    assert "춤" in facts and day["match_kind"] == "direct"
            visits.append({
                "id": place.id, "name": place.name_ko, "role": stop["role"], "activities": place.activities,
                "hours": stop["hours"], "reservation": place.reservation, "source": place.source_url,
            })
        days.append({"day_index": day["day_index"], "date": day["date"],
                     "free_day": bool(day.get("free_day")), "visits": visits})
    assert anchor_features
    if label in {"원요청·이틀", "첫 턴의 활동"}:
        assert sum(day["free_day"] for day in days) == 1
    if label in {"날짜별 희망", "서로 다른 두 경험"} and course.get("match_kind") != "nearby":
        # 날짜를 언급하지 않은 두 희망은 방문 순서를 고정하지 않고 서로 다른 날에 충족하는지 본다.
        assert len(anchor_features) == 2
        assert any({"클럽", "자유 댄스"} <= facts for facts in anchor_features)
        assert any("전시" in facts for facts in anchor_features)
    return days


def compare():
    """같은 회원에게 모든 예문을 보내고 장소·회피 검사·탈락 수·도구 호출을 대조한다."""
    output = ROOT / ".verification/final10"
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    with TemporaryDirectory(dir=output) as temp, patch.dict(os.environ, {
        "PNJ_DB_PATH": str(Path(temp) / "comparison.sqlite3"),
        "PNJ_ORIGINS": ORIGIN, "PNJ_COOKIE_SECURE": "false", "PNJ_WEATHER_ENABLED": "0",
    }), TestClient(app, headers={"Origin": ORIGIN}) as member:
        scores = enroll(member, "diagnosis", {})
        samples = [*CASES, ("필수 춤·금주", "", "반드시 직접 춤추고 싶어. 술 없이.", None, None),
                   ("불가능한 음식 조건", "", "식사하고 싶어. 땅콩 알레르기가 있어.", None, None)]
        for label, mood, style, start, end in samples:
            feeling = member.post("/api/travel/mood", json={"text": mood})
            feeling.raise_for_status()
            response = member.post("/api/travel/recommend", json={
                "mood": feeling.json()["state"], "text": style, "start_date": start, "end_date": end,
            })
            response.raise_for_status()
            data = response.json()
            if label == "불가능한 음식 조건":
                assert data["status"] == "empty" and not any(data[k] for k in ("options", "related", "discovery"))
            else:
                assert data["status"] == "ok", (label, data["message"])
                assert 1 <= len(data["options"]) <= 3
                assert data["retrieval"] and all(not call["failure"] for call in data["retrieval"])
            fit = [c["personalization"]["score"] for c in data["options"]]
            assert fit == sorted(fit, key=lambda s: (s is None, -(s or 0)))
            occupied = {p for c in data["options"] for p in c["stop_ids"]}
            for group in ("related", "discovery"):
                assert len(data[group]) <= 2
                for course in data[group]:
                    assert course["option_id"] and not occupied.intersection(course["stop_ids"])
                    occupied.update(course["stop_ids"])
            if label == "피로·밤":
                assert "피로" in data["day_decisions"][0]["state"]["emotions"]
            options = [inspect_course(label, course) for course in data["options"]]
            rows.append({
                "case": label, "mood": mood, "style": style, "status": data["status"],
                "decisions": data["day_decisions"], "message": data["message"],
                "calls": data["retrieval"], "options": options, "fit": fit,
                "match": [c.get("match_kind") for c in data["options"]],
                "reasons": [c.get("match_reason") for c in data["options"]],
                "related": [c["stop_ids"] for c in data["related"]], "discovery": [c["stop_ids"] for c in data["discovery"]],
            })
            print(label, [[[v["name"] for v in d["visits"]] for d in trip] for trip in options], flush=True)
        assert member.get("/api/me").json()["latest"]["scores"] == scores
    (output / "verified.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    compare()
