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
