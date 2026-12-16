"""SQLite 연결과 스키마. 입력은 PNJ_DB_PATH, 출력은 트랜잭션에 묶인 연결이다.
수업: 01_Python/01_basic.py 121~128행(예외 처리).
추가 개념: sqlite3, 트랜잭션, 외래 키와 부분 고유 인덱스.
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from . import _069_travel_plans as plans

PROJECT = Path(__file__).resolve().parent.parent


def database_path():
    return Path(os.environ.get("PNJ_DB_PATH", PROJECT / "data" / "pnj.sqlite3"))


@contextmanager
def database(write=False):
    """한 요청의 변경은 함께 확정하거나 되돌린다. 쓰기 요청은 읽기 전에 잠금을 받는다."""
    connection = sqlite3.connect(database_path(), timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def add_member_columns(db):
    """기존 users 행에 임의 기본값을 넣지 않는다. 같은 연결에서 전체 전환을 확정한다."""
    # [추가 개념] PRAGMA로 실제 열을 먼저 읽는다. 서버를 다시 켜도 누락된 열만 추가한다.
    # 아래 SQL 이름은 고정한 목록뿐이다. ALTER도 바깥 BEGIN IMMEDIATE 안에서 실행해야
    # 중간 오류가 났을 때 신규 열과 이후 표 작업이 함께 취소된다.
    # 여행 친구를 고르지 않은 회원은 NULL이다. 새 친구를 추가할 때 표를 다시 만들지 않도록
    # 허용 ID는 002에서 확인하고 DB에는 사진 경로나 회원의 외모 관련 정보가 들어가지 않는다.
    existing = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
    for name, kind in (("gender", "TEXT"), ("age", "INTEGER"), ("country", "TEXT"),
                       ("region", "TEXT"), ("mbti", "TEXT"), ("avatar_id", "TEXT")):
        if name not in existing:
            db.execute(f"ALTER TABLE users ADD COLUMN {name} {kind}")


def initialize():
    """최초 실행에서 저장 공간을 준비한다. 재시작할 때 기존 행을 그대로 사용한다."""
    database_path().parent.mkdir(parents=True, exist_ok=True)
    with database(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            nickname TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )""")
        add_member_columns(db)
        db.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at INTEGER NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            version TEXT NOT NULL,
            position INTEGER NOT NULL DEFAULT 0 CHECK (position BETWEEN 0 AND 35),
            revision INTEGER NOT NULL DEFAULT 0,
            answers_json TEXT NOT NULL DEFAULT '{}',
            scoring_version TEXT,
            scores_json TEXT,
            completed_at TEXT
        )""")
        db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_draft_per_user
                      ON assessments(user_id) WHERE completed_at IS NULL""")
        db.execute("""CREATE INDEX IF NOT EXISTS result_history
                      ON assessments(user_id, completed_at DESC, id DESC)""")
        plans.create_tables(db)
