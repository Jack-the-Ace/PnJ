"""같은 합성 회원의 여행 친구와 말투만 바꿔 대화·추천·저장 내용을 대조한다.
[수업 기반] 01_Python/01_basic.py 56~95행의 목록·집합·딕셔너리와 함수,
08/02 langgraph_conditional_edge.py 94~116행 분기, 09/01 github_mcp_client.py 35~54행 세션·도구.
[PnJ 적용] 013의 격리 DB에서 004 → 073 → 068·062 → 054·053을 실제로 거친다.
"""
import json
import os
from collections import Counter
from hashlib import sha256
from uuid import uuid4

from backend._001_database import PROJECT
from tests._013_test_api import AXES, body, client, enroll, full_answers, submit


def api(client, method, path, data=None):
    response = client.request(method, "/api/" + path, json=data)
    assert response.status_code == 200, (method, path.split("/")[0], response.status_code)
    return response.json()


def trip(client):
    """014의 한영 합성 대화와 36문항 조건을 고정하고 실제 상세 코스를 첫 순위로 저장한다."""
    ko = api(client, "POST", "travel/mood", {"text":"감기 때문에 프로젝트를 못 해서 우울해요. 오늘은 조용히 쉬고 싶어요."})
    en = api(client, "POST", "travel/mood", {"text":"I am exhausted after work. I would like to rest somewhere quiet."})
    request = {"mood":ko["state"], "text":"실내 전시를 보고 카페에서 쉬고 싶어요."}
    result = api(client, "POST", "travel/recommend", request)
    assert result["status"] == "ok" and len(result["options"]) == 3
    assert all(not call["failure"] for call in result["retrieval"])
    assert {"recommendation_candidates", "course_neighborhoods"} <= {c["tool"] for c in result["retrieval"]}
    # 추가 대화로 마음을 이야기하면 새 관광 조회를 하지 않고 기존 제안을 유지해야 한다.
    follow = api(client, "POST", "travel/recommend", {**request, "refinements":["예약이 또 취소돼서 짜증 나요."]})
    assert follow["keep_result"] and follow["dialog"]["action"] == "feeling" and not follow["retrieval"]
    choice = {"option_id":result["options"][0]["option_id"], "style":"P&J"}
    saved = api(client, "POST", "plans", choice)
    assert api(client, "GET", "plans/" + saved["id"]) == saved
    # 매 요청 발급하는 일회용 ID만 제거한다. 장소 ID·순서·운영시각·근거는 비교 대상이다.
    for key in ("options", "related", "discovery"):
        for option in result[key]:
            option.pop("option_id")
    assert saved["course"] == {**result["options"][0], "style":"P&J"} and saved["style"] == "P&J"
    # 말투 차이가 허용되는 문장도 같은 말투에서 다섯 상태가 모두 같아야 한다.
    replies = {"ko":ko.pop("empathy"), "en":en.pop("empathy"), "welcome":result.pop("welcome"),
               "follow":follow.pop("message")}
    assert follow["dialog"].pop("message") == replies["follow"]
    assert all(replies[k].strip() for k in ("ko","en","follow"))
    stable = {"ko":ko, "en":en, "follow":follow, "recommend":result,
              "plan":{k:v for k,v in saved.items() if k not in ("id", "created_at")}}
    return stable, replies, saved


def fingerprint(value):
    # [추가 개념] 전체 딕셔너리 비교는 메모리에서 한다. 기록에는 정렬된 JSON의
    # 지문만 남겨 대화·회원 데이터 없이도 조합 간 일치 여부를 확인할 수 있다.
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf8")).hexdigest()


def test_avatar_tone_matrix(client, monkeypatch):
    monkeypatch.setenv("PNJ_WEATHER_ENABLED", "0")
    member = enroll(client)
    client.headers["X-PnJ-Account"] = str(member["user"]["id"])
    answers = full_answers()
    answers[24]["value"] = 4  # 014 인계 화면과 같은 비중립 성향으로 검사한다.
    draft = member["draft"]
    traits = submit(client, draft, body(draft, answers)).json()
    assert len(answers) == 36 and set(traits["scores"]) == set(AXES)
    profile = api(client, "GET", "me/profile")
    assert api(client, "GET", "me/avatar") == {"avatar_id":None}
    baseline, expected, plans, rows = None, {}, [], []
    for tone, code in (("기본", None), ("T","ENTJ"), ("F","ENFP")):
        api(client, "PATCH", "me/profile", {"mbti":code})
        for avatar in (None, "yuri", "min", "mia", "jun"):
            setting = {"avatar_id":avatar}
            assert api(client, "PATCH", "me/avatar", setting) == setting
            assert api(client, "GET", "me/avatar") == setting
            assert api(client, "GET", "me/profile") == {**profile, "mbti":code}
            assert api(client, "GET", "me")["latest"] == traits
            current, replies, saved = trip(client)
            assert saved["owner_id"] == member["user"]["id"]
            plans.append(saved)
            if baseline is None:
                baseline = current
            expected.setdefault(tone, replies)
            changes = [key for key in current if current[key] != baseline[key]]
            changes += [key for key in replies if replies[key] != expected[tone][key]]
            result = current["recommend"]
            rows.append({"avatar":avatar, "tone":tone, "differences":changes,
                         "calls":Counter(c["tool"] for c in result["retrieval"]),
                         "counts":[len(result[k]) for k in ("options","related","discovery")],
                         "places":[c["stop_ids"] for c in result["options"]],
                         "scores":[c["personalization"]["score"] for c in result["options"]],
                         "text_sha256":fingerprint(replies), "trip_sha256":fingerprint(current)})
    assert len({p["id"] for p in plans}) == 15
    assert api(client, "GET", "plans")["plans"] == plans[::-1]
    assert len({reply["ko"] for reply in expected.values()}) == 3
    if os.getenv("PNJ_AVATAR_MATRIX_REPORT") == "1":
        folder = PROJECT / ".verification" / "phase12"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f"matrix-{uuid4().hex}.json").open("x", encoding="utf8") as fp:
            json.dump(rows, fp, ensure_ascii=False, indent=2)
    assert not any(row["differences"] for row in rows)
