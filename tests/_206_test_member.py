"""격리 회원과 이전 DB 구조 → 가입·수정·권한 경계·전환 및 실패 복구 검증.
수업 01_Python/01_basic.py 69~72·121~128행의 딕셔너리와 예외 처리.
"""
import json
import sqlite3
from itertools import product

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import _001_database as db, _002_accounts as accounts
from backend._004_main import app
from tests._013_test_api import ORIGIN, SIGNUP, CREDENTIALS, client, enroll, body, full_answers, submit

PROFILE = "/api/me/profile"
AVATAR = "/api/me/avatar"
REQUIRED = ("gender", "age", "country", "region")
ALL_COLUMNS = ["id", "nickname", "email", "password_hash", *REQUIRED, "mbti", "avatar_id"]


@pytest.mark.parametrize("key", REQUIRED)
def test_new_member_requires_field(client, key):
    # 검증 오류의 위치만 내보내고 비밀번호와 실제 입력값을 오류 메시지로 되비추지 않는다.
    data = {k: v for k, v in SIGNUP.items() if k != key}
    result = client.post("/api/register", json=data)
    assert result.status_code == 422 and result.json()["fields"] == [key]
    assert SIGNUP["email"] not in result.text and SIGNUP["password"] not in result.text
    assert client.get(PROFILE).status_code == 401


def test_invalid_profile_is_atomic(client):
    invalid = {
        "gender": [None, "", 0, "any", " "],
        "age": [None, False, "20", 20.0, 0, 121, 2.5],
        "country": [None, False, "", "   ", "a"*81, "x\ny"],
        "region": [None, [], 4, " ", "가"*81, "a\u200bb"],
        "mbti": [False, {}, "TF", "XXXX", "INFP-A", "E SFJ", "ıSTP"],
    }
    for key, bad_values in invalid.items():
        for value in bad_values:
            error = client.post("/api/register", json={**SIGNUP, key: value})
            assert error.status_code == 422 and error.json()["fields"] == [key]
    state = enroll(client, age=1, region="  Montréal  ", mbti="  eStJ  ")
    assert not set((*REQUIRED, "mbti")).intersection(state["user"])
    initial = client.get(PROFILE).json()
    assert initial["mbti"] == "ESTJ" and initial["region"] == "Montréal"
    assert initial["age"] == 1
    for key, bad_values in invalid.items():
        for value in bad_values:
            patch = {"age": 120, "country": "Canada", key: value}
            error = client.patch(PROFILE, json=patch)
            assert error.status_code == 422 and error.json()["fields"] == [key]
    assert client.get(PROFILE).json() == initial
    updated = client.patch(PROFILE, json={"age": 120, "region": "가"*80}).json()
    assert updated == {**initial, "age": 120, "region": "가"*80}


def test_sixteen_types_and_deletion_independent_of_assessment(client):
    member = enroll(client)
    owner = member["user"]["id"]
    draft = member["draft"]
    scores = submit(client, draft, body(draft, full_answers())).json()
    original = client.get(PROFILE).json()
    assert original == {**{key: SIGNUP[key] for key in REQUIRED}, "mbti": None}
    with db.database() as conn:
        assert accounts.tone(conn, owner) == ""
    for letters in product("EI", "NS", "TF", "JP"):
        code = "".join(letters)
        result = client.patch(PROFILE, json={"mbti": " " + code.lower() + " "})
        assert result.status_code == 200 and result.json() == {**original, "mbti": code}
        assert result.headers["cache-control"] == "no-store"
        with db.database() as conn:
            assert accounts.tone(conn, owner) == code[2]
    assert client.patch(PROFILE, json={"country": "Canada"}).json()["mbti"] == code
    assert client.patch(PROFILE, json={}).json()["country"] == "Canada"
    for blank in ("  ", "", None):
        client.patch(PROFILE, json={"mbti": "INFJ"})
        assert client.patch(PROFILE, json={"mbti": blank}).json()["mbti"] is None
    assert client.post("/api/logout").status_code == 204
    assert client.post("/api/login", json=CREDENTIALS).json()["latest"] == scores
    assert client.get(PROFILE).json() == {**original, "country": "Canada"}
    # 다른 버전에서 손상된 값을 돌려받으면 표현은 기본값을 사용한다.
    with db.database(write=True) as conn:
        conn.execute("UPDATE users SET mbti='??T?' WHERE id=?", (owner,))
        assert accounts.tone(conn, owner) == ""


@pytest.mark.parametrize("code", ["".join(parts) for parts in product("EI", "NS", "TF", "JP")])
def test_new_account_type_normalization(client, code):
    # 변경 화면과 가입 화면의 검증 규칙이 달라지는 실수를 막기 위해 가입도 별도로 확인한다.
    state = enroll(client, mbti=" " + code.lower() + " ")
    assert client.get(PROFILE).json()["mbti"] == code
    assert not any(key in state["user"] for key in (*REQUIRED, "mbti"))
    with db.database() as conn:
        assert accounts.tone(conn, state["user"]["id"]) == code[2]


def test_no_member_selection_or_stale_tab(client):
    assert client.get(PROFILE).status_code == client.patch(PROFILE, json={}).status_code == 401
    owner = enroll(client, mbti="INFJ")["user"]["id"]
    only_first = client.get(PROFILE).json()
    second = enroll(client, email="second@example.com", region="Åland", country="Finland")
    other = client.get(PROFILE)
    assert other.headers["cache-control"] == "no-store"
    assert other.json()["region"] == "Åland" and other.json()["mbti"] is None
    assert second["user"]["id"] != owner
    for key in ("id", "user_id", "owner_id"):
        assert client.patch(PROFILE, json={key: owner, "mbti": "ESTP"}).status_code == 422
        assert client.get(PROFILE, params={key: owner}).status_code == 422
        assert client.patch(PROFILE, params={key: owner}, json={"age": 27}).status_code == 422
    stale = {"X-PnJ-Account": str(owner)}
    assert client.get(PROFILE, headers=stale).status_code == 401
    assert client.patch(PROFILE, headers=stale, json={"mbti": "ESTP"}).status_code == 401
    assert client.get(PROFILE).json() == other.json()
    client.post("/api/login", json=CREDENTIALS)
    assert client.get(PROFILE).json() == only_first
    assert client.patch(PROFILE, json={"mbti": "ISTJ"}, headers={"Origin": "https://example.org"}).status_code == 403
    assert client.get(PROFILE).json() == only_first


def test_old_account_upgrade_interrupt_repeat_and_login(tmp_path, monkeypatch):
    # 합성 복사본을 먼저 구버전으로 만들고 스키마 변경 도중 고의 오류를 일으킨다.
    path = tmp_path/"legacy.sqlite3"
    monkeypatch.setenv("PNJ_DB_PATH", str(path))
    monkeypatch.setenv("PNJ_COOKIE_SECURE", "false")
    monkeypatch.setenv("PNJ_ORIGINS", ORIGIN)
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE users (id INTEGER PRIMARY KEY, nickname TEXT NOT NULL,
                     email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL)""")
        conn.execute("INSERT INTO users VALUES (17,?,?,?)",
                     ("기존", SIGNUP["email"], accounts.HASHER.hash(SIGNUP["password"])))

    def interrupted(conn):
        # 11차 9열과 12차 선택 열을 이름까지 확인한다.
        assert [r["name"] for r in conn.execute("PRAGMA table_info(users)")] == ALL_COLUMNS
        raise RuntimeError("의도한 중단")

    with monkeypatch.context() as patch:
        patch.setattr(db.plans, "create_tables", interrupted)
        with pytest.raises(RuntimeError, match="의도한 중단"):
            db.initialize()
    with db.database() as conn:
        assert len(conn.execute("PRAGMA table_info(users)").fetchall()) == 4
    db.initialize()
    db.initialize()
    with TestClient(app, headers={"Origin": ORIGIN}) as client:
        assert client.post("/api/login", json=CREDENTIALS).json()["user"]["id"] == 17
        assert client.get(AVATAR).json() == {"avatar_id": None}
        assert client.patch(AVATAR, json={"avatar_id": "yuri"}).status_code == 200
        fields = dict.fromkeys((*REQUIRED, "mbti"))
        assert client.get(PROFILE).json() == fields
        assert client.patch(PROFILE, json={"region": "서울"}).json() == {**fields, "region": "서울"}
        assert client.patch(PROFILE, json={"mbti": "ENFP"}).json()["age"] is None
        assert client.get(AVATAR).json() == {"avatar_id": "yuri"}
        assert client.post("/api/assessments").status_code == 200
        with db.database() as conn:
            assert conn.execute("pragma integrity_check").fetchone()[0] == "ok"
            assert conn.execute("pragma foreign_key_check").fetchall() == []


@pytest.mark.parametrize("key", ["yuri", "min", "mia", "jun"])
def test_avatar_roundtrip_independent_from_profile_assessment_and_plan(client, monkeypatch, key):
    member = enroll(client, mbti="ISTJ")
    owner = member["user"]["id"]
    draft = member["draft"]
    result = submit(client, draft, body(draft, full_answers())).json()
    with db.database(write=True) as conn:
        option = db.plans.offer(conn, owner, [{"stop_ids": ["sample"]}])[0]
    saved = client.post("/api/plans", json={"option_id": option["option_id"], "style": "P&J"}).json()
    profile = client.get(PROFILE).json()
    assert client.get(AVATAR).json() == {"avatar_id": None}
    assert "avatar_id" not in member["user"]
    choice = {"avatar_id": key}
    for changes in (choice, choice, {}):
        update = client.patch(AVATAR, json=changes, headers={"X-PnJ-Account": str(owner)})
        assert update.status_code == 200 and update.json() == choice
        assert update.headers["cache-control"] == "no-store"
    assert client.get(PROFILE).json() == profile
    client.post("/api/logout")
    assert client.post("/api/login", json=CREDENTIALS).json()["latest"] == result
    assert client.get(AVATAR).json() == choice
    assert client.patch(PROFILE, json={"country": "Canada", "mbti": None}).json()["mbti"] is None
    assert client.get(AVATAR).json() == choice
    # SQL 실행 뒤 응답 전 오류를 흉내 낸다. 001이 이전 선택으로 되돌려야 재시도해도 안전하다.
    update_avatar = accounts.avatar

    def fail_before_commit(conn, request, changes):
        assert update_avatar(conn, request, changes) == {"avatar_id": None}
        raise HTTPException(503, "저장 중단 시험")

    with monkeypatch.context() as patch:
        patch.setattr(accounts, "avatar", fail_before_commit)
        assert client.patch(AVATAR, json={"avatar_id": None}).status_code == 503
    assert client.get(AVATAR).json() == choice
    assert client.patch(AVATAR, json={"avatar_id": None}).json() == {"avatar_id": None}
    assert client.get(AVATAR).json() == {"avatar_id": None}
    assert client.get(PROFILE).json() == {**profile, "country": "Canada", "mbti": None}
    assert client.get("/api/plans/" + saved["id"]).json() == saved


def test_avatar_owner_tab_and_invalid_ids(client):
    assert client.get(AVATAR).status_code == client.patch(AVATAR, json={"avatar_id": "jun"}).status_code == 401
    owner = enroll(client)["user"]["id"]
    assert client.patch(AVATAR, json={"avatar_id": "min"}).status_code == 200
    enroll(client, email="second@example.com")
    stale = {"X-PnJ-Account": str(owner)}
    assert client.get(AVATAR, headers=stale).status_code == 401
    assert client.patch(AVATAR, json={"avatar_id": "jun"}, headers=stale).status_code == 401
    assert client.patch(AVATAR, json={"avatar_id": "jun"}, headers={"Origin": "https://example.org"}).status_code == 403
    for field in ("id", "user_id", "owner_id"):
        assert client.get(AVATAR, params={field: owner}).status_code == 422
        assert client.patch(AVATAR, params={field: owner}, json={"avatar_id": "mia"}).status_code == 422
        assert client.patch(AVATAR, json={field: owner, "avatar_id": "mia"}).status_code == 422
    for value in ("retired", "MIN", " min ", "민", "", "/", "../min.png", "https://example.org/face",
                  "min.webp", "min\n", "mi\u200bn", 0, False, [], {}):
        error = client.patch(AVATAR, json={"avatar_id": value})
        assert error.status_code == 422 and "example.org" not in error.text
    assert client.patch(PROFILE, json={"avatar_id": "mia"}).status_code == 422
    assert client.patch(AVATAR, json={"avatar_id": "mia", "mbti": None}).status_code == 422
    assert client.get(AVATAR).json() == {"avatar_id": None}
    client.post("/api/login", json=CREDENTIALS)
    assert client.get(AVATAR).json() == {"avatar_id": "min"}
    assert client.get(AVATAR).headers["cache-control"] == "no-store"


def test_avatar_active_list_and_retired_values_are_independent_of_assets(client, monkeypatch):
    # 브라우저와 서버가 같은 211 목록을 읽는다. 운영 파일은 건드리지 않고 메모리에서만 교체한다.
    friends = json.loads(accounts.AVATAR_CATALOG.read_text(encoding="utf8"))["friends"]
    assert [f["id"] for f in sorted(friends, key=lambda f: f["order"]) if f["active"]] == [
        "yuri", "min", "mia", "jun"]
    assert {f["id"] for f in friends if f["active"]} == accounts.ACTIVE_AVATARS
    owner = enroll(client)["user"]["id"]
    assert client.patch(AVATAR, json={"avatar_id": "mia"}).status_code == 200
    with monkeypatch.context() as patch:
        # 같은 친구의 그림 교체, 비활성화, 다섯 번째 친구 추가를 DB 구조 변경 없이 확인한다.
        replaced = [dict(f, card="sample.webp") for f in friends]
        patch.setattr(accounts, "ACTIVE_AVATARS", accounts.active_avatar_ids(replaced))
        assert client.get(AVATAR).json() == {"avatar_id": "mia"}
        changed = [dict(f, active=False) if f["id"] == "mia" else f for f in replaced]
        changed.append({"id": "fifth", "active": True})
        patch.setattr(accounts, "ACTIVE_AVATARS", accounts.active_avatar_ids(changed))
        assert client.get(AVATAR).json() == {"avatar_id": None}
        assert client.patch(AVATAR, json={}).json() == {"avatar_id": None}
        assert client.patch(AVATAR, json={"avatar_id": "mia"}).status_code == 422
        with db.database() as conn:
            assert conn.execute("SELECT avatar_id FROM users WHERE id=?", (owner,)).fetchone()[0] == "mia"
        assert client.patch(AVATAR, json={"avatar_id": "fifth"}).json() == {"avatar_id": "fifth"}
    db.initialize()
    assert client.get(AVATAR).json() == {"avatar_id": None}
    assert client.patch(AVATAR, json={"avatar_id": "fifth"}).status_code == 422
    with db.database() as conn:
        assert conn.execute("SELECT avatar_id FROM users WHERE id=?", (owner,)).fetchone()[0] == "fifth"
    assert client.patch(AVATAR, json={"avatar_id": None}).status_code == 200
    with db.database() as conn:
        assert conn.execute("SELECT avatar_id FROM users WHERE id=?", (owner,)).fetchone()[0] is None


@pytest.mark.parametrize("stage", ["new", "phase11", "phase12"])
def test_avatar_migration_interrupt_and_restart(tmp_path, monkeypatch, stage):
    # 중단 직전과 직후를 비교한다. 실사용 파일을 연결하지 않고 각 버전을 합성한다.
    monkeypatch.setenv("PNJ_DB_PATH", str(tmp_path / "isolated.sqlite3"))
    if stage == "phase11":
        with db.database(write=True) as conn:
            conn.execute("""CREATE TABLE users (id INTEGER PRIMARY KEY, nickname TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, gender TEXT, age INTEGER,
                country TEXT, region TEXT, mbti TEXT)""")
            conn.execute("INSERT INTO users VALUES (17,'test','a@example.com','test',NULL,NULL,NULL,NULL,'ISTJ')")
    if stage == "phase12":
        db.initialize()
        with db.database(write=True) as conn:
            conn.execute("""INSERT INTO users (id,nickname,email,password_hash,mbti,avatar_id)
                            VALUES (17,'test','a@example.com','test','ISTJ','jun')""")

    def columns(conn):
        return [row["name"] for row in conn.execute("PRAGMA table_info(users)")]

    def interrupt(conn):
        assert columns(conn) == ALL_COLUMNS
        raise RuntimeError("중단 시험")

    with db.database() as conn:
        before = columns(conn)
    with monkeypatch.context() as patch:
        patch.setattr(db.plans, "create_tables", interrupt)
        with pytest.raises(RuntimeError, match="중단 시험"):
            db.initialize()
    with db.database() as conn:
        assert columns(conn) == before
    for _ in range(2):
        db.initialize()
        with db.database() as conn:
            assert columns(conn) == ALL_COLUMNS
            rows = conn.execute("SELECT id, mbti, avatar_id FROM users").fetchall()
            if stage == "new":
                assert not rows
            else:
                assert [tuple(row) for row in rows] == [(17, "ISTJ", "jun" if stage == "phase12" else None)]
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
