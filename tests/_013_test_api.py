"""실제 API를 임시 SQLite에 연결해 입력·세션·채점·이력을 검증한다.
수업: 01_Python/01_basic.py 56~95행의 딕셔너리와 집합. 추가 개념: pytest fixture와 TestClient.
입력은 가짜 회원과 응답, 출력은 상태 코드·응답 JSON·저장 행을 대조한 검증 결과다.
"""

import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from fastapi.testclient import TestClient

from backend import _002_accounts as accounts
from backend._001_database import PROJECT, database
from backend._003_assessments import QUESTIONNAIRE, QUESTIONS
from backend._004_main import app

ORIGIN = "http://localhost:5173"
SIGNUP = {"email": "review@example.com", "nickname": "검증회원",
          "gender": "other", "age": 30, "country": "KR", "region": "서울",
          "password": "demoPassword2026", "password_confirm": "demoPassword2026"}
CREDENTIALS = {key: SIGNUP[key] for key in ("email", "password")}
AXES = ["E1", "E2", "E3", "E4", "O1", "O2", "O3", "O4", "O5", "A3", "C5", "C6"]


@pytest.fixture
def client(monkeypatch):
    # 실제 회원 DB와 분리하고 같은 컴퓨터에서 검사 여러 번을 수행할 수 있게 한다.
    directory = PROJECT / ".test-data"
    directory.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        monkeypatch.setenv("PNJ_DB_PATH", str(Path(temp) / "suite.sqlite3"))
        monkeypatch.setenv("PNJ_ORIGINS", ORIGIN)
        monkeypatch.setenv("PNJ_COOKIE_SECURE", "false")
        with TestClient(app, headers={"Origin": ORIGIN}) as session:
            yield session


def enroll(client, **changes):
    response = client.post("/api/register", json={**SIGNUP, **changes})
    assert response.status_code == 201, response.text
    return response.json()


def body(draft, answers, position=0):
    return {"version": draft["version"], "revision": draft["revision"],
            "position": position, "answers": answers}


def full_answers(value=3):
    return [{"id": key, "value": value} for key in QUESTIONS]


def save(client, draft, data):
    return client.put(f"/api/assessments/{draft['id']}/draft", json=data)


def submit(client, draft, data):
    return client.post(f"/api/assessments/{draft['id']}/complete", json=data)


def test_questionnaire_structure(client):
    schema = client.get("/api/questionnaire").json()
    assert [row["id"] for row in schema["traits"]] == AXES
    assert [row["value"] for row in schema["scale"]] == [1, 2, 3, 4, 5]
    assert len({row["id"] for row in schema["questions"]}) == len(schema["questions"]) == 36
    assert Counter(q["trait_id"] for q in schema["questions"]) == {key: 3 for key in AXES}
    assert all(q["ko"] and q["en"] and q["source"] and type(q["reverse"]) is bool
               for q in schema["questions"])


def test_translation_revision_preserves_existing_draft_and_result(client):
    draft = enroll(client)["draft"]
    # 번역 개정 전에 저장된 회원 상태를 격리 DB 안에서 재현한다.
    answers = full_answers()
    with database(write=True) as db:
        db.execute("UPDATE assessments SET version=?, position=?, answers_json=? WHERE id=?",
                   ("pnj-36-v1", 12, json.dumps({answers[0]["id"]: 3}), draft["id"]))
    resumed = client.get("/api/me").json()["draft"]
    assert resumed["position"] == 12 and resumed["answers"] == answers[:1]
    assert resumed["version"] == "pnj-36-v1"
    result = submit(client, resumed, body(resumed, answers)).json()
    assert result["version"] == resumed["version"] and set(result["scores"].values()) == {50}
    latest = client.post("/api/assessments").json()
    assert latest["version"] == "pnj-36-v2"
    assert client.get("/api/me").json()["latest"] == result


def test_signup_cookie_hash_duplicate_and_invalid_login(client):
    registered = enroll(client)
    assert registered["user"]["onboarding_complete"] is False
    assert registered["draft"]["answers"] == [] and registered["latest"] is None
    cookie = client.cookies[accounts.COOKIE]
    with database() as db:
        row = db.execute("SELECT password_hash FROM users").fetchone()
        assert row["password_hash"].startswith("$argon2id$")
        assert accounts.HASHER.verify(row["password_hash"], SIGNUP["password"])
        session = db.execute("SELECT token_hash FROM sessions").fetchone()
        assert session["token_hash"] == accounts.token_hash(cookie)
        assert session["token_hash"] != cookie
    duplicate = client.post("/api/register", json={**SIGNUP, "email": "REVIEW@EXAMPLE.COM"})
    assert duplicate.status_code == 409
    assert client.post("/api/logout").status_code == 204
    assert client.get("/api/me").status_code == 401
    # 로그아웃 직전 복사한 쿠키 역시 서버에서 효력을 잃는다.
    assert client.get("/api/me", headers={"Cookie": f"{accounts.COOKIE}={cookie}"}).status_code == 401
    for credentials in ({**CREDENTIALS, "password": "wrong"}, {**CREDENTIALS, "email": "other@example.com"}):
        assert client.post("/api/login", json=credentials).status_code == 401
    login = client.post("/api/login", json=CREDENTIALS)
    assert login.status_code == 200 and login.json() == registered
    flags = login.headers["set-cookie"].lower()
    assert "httponly" in flags and "samesite=lax" in flags and "secure" not in flags
    assert "no-store" in login.headers["cache-control"]


@pytest.mark.parametrize("changes", [
    {"nickname": " "}, {"email": "wrong@"}, {"password": "short"},
    {"password_confirm": "different password"}, {"nickname": "가" * 31},
])
def test_bad_registration(client, changes):
    response = client.post("/api/register", json={**SIGNUP, **changes})
    assert response.status_code == 422
    assert SIGNUP["password"] not in response.text
    with database() as db:
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_origin_secure_and_expired_session(client, monkeypatch):
    client.headers.pop("origin")
    assert client.post("/api/register", json=SIGNUP).status_code == 403
    client.headers["origin"] = "https://elsewhere.example"
    assert client.post("/api/register", json=SIGNUP).status_code == 403
    client.headers["origin"] = ORIGIN
    enroll(client)
    with database(write=True) as db:
        db.execute("UPDATE sessions SET expires_at = 0")
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/assessments").status_code == 401
    monkeypatch.setenv("PNJ_COOKIE_SECURE", "true")
    assert "secure" in client.post("/api/login", json=CREDENTIALS).headers["set-cookie"].lower()


def test_draft_restore_ownership_and_stale_save(client):
    draft = enroll(client)["draft"]
    first = [{"id": next(iter(QUESTIONS)), "value": 4}]
    saved = save(client, draft, body(draft, first, position=1)).json()
    assert saved["revision"] == draft["revision"] + 1
    assert save(client, draft, body(draft, [], position=0)).status_code == 409
    assert client.get("/api/me").json()["draft"] == saved
    client.post("/api/logout")
    resumed = client.post("/api/login", json=CREDENTIALS).json()
    assert resumed["draft"] == saved and resumed["user"]["onboarding_complete"] is False
    assert client.post("/api/assessments").json() == saved
    second = enroll(client, email="separate@example.com")
    assert second["draft"]["answers"] == []
    assert save(client, saved, body(saved, [], 0)).status_code == 404
    assert submit(client, saved, body(saved, full_answers())).status_code == 404


@pytest.mark.parametrize("fault", [
    "missing", "duplicate", "unknown", "zero", "six", "bool", "fraction", "string",
    "version", "untrusted_scores", "wrong_position",
])
def test_invalid_completion_preserves_draft(client, fault):
    draft = enroll(client)["draft"]
    data = body(draft, full_answers())
    answer = data["answers"][0]
    if fault == "missing":
        data["answers"].pop()
    elif fault == "duplicate":
        data["answers"][1] = answer
    elif fault == "unknown":
        answer["id"] = "not-a-question"
    elif fault == "version":
        data["version"] += "-old"
    elif fault == "untrusted_scores":
        data["scores"] = {key: 100 for key in AXES}
    elif fault == "wrong_position":
        data["position"] = 36
    else:
        answer["value"] = {"zero": 0, "six": 6, "bool": True, "fraction": 2.5, "string": "3"}[fault]
    response = submit(client, draft, data)
    assert response.status_code == (409 if fault == "version" else 422)
    assert client.get("/api/me").json()["draft"] == draft
    assert client.get("/api/results").json()["results"] == []


@pytest.mark.parametrize(("level", "expected"), [(1, 0), (3, 50), (5, 100)])
def test_direction_and_extremes(client, level, expected):
    draft = enroll(client)["draft"]
    # 같은 채점 수준을 만들려면 역문항의 원응답을 반대로 선택해야 한다.
    answers = [{"id": key, "value": 6 - level if q["reverse"] else level}
               for key, q in QUESTIONS.items()]
    response = submit(client, draft, body(draft, answers))
    assert response.status_code == 200, response.text
    assert response.json()["scores"] == {key: expected for key in AXES}


def test_retest_immutable_history_and_server_precision(client):
    draft = enroll(client)["draft"]
    answers = full_answers()
    first_question = QUESTIONS[answers[0]["id"]]
    answers[0]["value"] = 2 if first_question["reverse"] else 4
    data = body(draft, answers)
    result = submit(client, draft, data).json()
    assert result["scores"][first_question["trait_id"]] == pytest.approx(7 / 12 * 100)
    assert result["scoring_version"] == QUESTIONNAIRE["scoring_version"]
    assert submit(client, draft, data).json() == result
    changed = deepcopy(data)
    changed["answers"][0]["value"] = 1
    assert submit(client, draft, changed).status_code == 409
    assert save(client, draft, changed).status_code == 409
    with database() as db:
        row = db.execute("SELECT * FROM assessments WHERE id = ?", (draft["id"],)).fetchone()
        assert json.loads(row["answers_json"]) == {a["id"]: a["value"] for a in answers}
        assert json.loads(row["scores_json"]) == result["scores"]
        assert row["completed_at"] == result["completed_at"]
    new = client.post("/api/assessments").json()
    assert new["id"] != draft["id"] and new["answers"] == []
    during_retest = client.get("/api/me").json()
    assert during_retest["latest"] == result and during_retest["user"]["onboarding_complete"]
    next_result = submit(client, new, body(new, full_answers())).json()
    assert client.get("/api/results").json()["results"] == [next_result, result]
    assert client.get(f"/api/results/{draft['id']}").json() == result
    client.post("/api/logout")
    after_login = client.post("/api/login", json=CREDENTIALS).json()
    assert after_login["draft"] is None and after_login["latest"] == next_result
    enroll(client, email="separate@example.com")
    assert client.get(f"/api/results/{draft['id']}").status_code == 404
    assert client.get("/api/results").json()["results"] == []
