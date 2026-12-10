"""서버가 만든 후보를 회원의 여행으로 저장하고 스타일과 진행을 조회·수정한다.

[수업 기반] 01_Python/01_basic.py의 딕셔너리·일반 함수. 001의 SQLite 트랜잭션을 재사용한다.
[추가 개념] 후보의 만료와 소유권, 진행 revision은 다른 회원·다른 탭의 잘못된 변경을 막는다.
"""
import json
import time
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field

from ._015_intent import Contract


Style = Literal["P", "P&J", "J"]


class StyleChoice(Contract):
    style: Style


class Selection(StyleChoice):
    option_id: str = Field(min_length=1, max_length=64)


class ProgressChange(Contract):
    action: Literal["next", "skip", "finish"]
    revision: int = Field(ge=0)


def create_tables(db):
    """회원 테이블에 종속된 새 표만 추가한다. 기존 회원·검사 행은 갱신하지 않는다."""
    db.execute("""CREATE TABLE IF NOT EXISTS travel_options (
        id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at INTEGER NOT NULL, course_json TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS travel_plans (
        id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        option_id TEXT NOT NULL UNIQUE, version INTEGER NOT NULL, course_json TEXT NOT NULL,
        style TEXT NOT NULL, progress_json TEXT NOT NULL, created_at INTEGER NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS travel_owner ON travel_plans(owner_id, created_at DESC)")
    db.execute("CREATE INDEX IF NOT EXISTS travel_expiry ON travel_options(expires_at)")


def offer(db, owner, courses):
    """서버가 확인한 코스를 한 시간 보관한다. 브라우저는 선택할 때 ID만 보낸다."""
    now = int(time.time())
    db.execute("DELETE FROM travel_options WHERE expires_at<=?", (now,))
    result = []
    for course in courses:
        ident = uuid4().hex
        db.execute("INSERT INTO travel_options VALUES (?, ?, ?, ?)",
                   (ident, owner, now + 3600, json.dumps(course, ensure_ascii=False)))
        result.append({**course, "option_id": ident})
    return result


def detail(row):
    """계획의 내용·버전과 화면 스타일·진행 상태는 각각 다른 필드에서 복구한다."""
    return {"id": row["id"], "owner_id": row["owner_id"], "version": row["version"],
            "style": row["style"], "course": json.loads(row["course_json"]),
            "progress": json.loads(row["progress_json"]), "created_at": row["created_at"]}


def owned(db, owner, ident):
    row = db.execute("SELECT * FROM travel_plans WHERE owner_id=? AND id=?", (owner, ident)).fetchone()
    if row is None:
        raise HTTPException(404, "저장한 계획을 찾을 수 없어요.")
    return detail(row)


def select(db, owner, choice):
    """같은 선택 요청을 다시 보내도 기존 계획과 그 진행 상태를 반환한다."""
    prior = db.execute("SELECT * FROM travel_plans WHERE owner_id=? AND option_id=?",
                       (owner, choice.option_id)).fetchone()
    if prior:
        return detail(prior)
    now = int(time.time())
    option = db.execute("SELECT course_json FROM travel_options WHERE owner_id=? AND id=? AND expires_at>?",
                        (owner, choice.option_id, now)).fetchone()
    if option is None:
        raise HTTPException(404, "선택할 코스를 찾을 수 없어요. 코스를 다시 조회해 주세요.")
    visits = dict.fromkeys(json.loads(option["course_json"])["stop_ids"], "pending")
    progress = {"revision": 0, "status": "planned", "visits": visits}
    ident = uuid4().hex
    db.execute("INSERT INTO travel_plans VALUES (?, ?, ?, 1, ?, ?, ?, ?)",
               (ident, owner, choice.option_id, option["course_json"], choice.style, json.dumps(progress), now))
    db.execute("DELETE FROM travel_options WHERE owner_id=? AND id=?", (owner, choice.option_id))
    return owned(db, owner, ident)


def set_style(db, owner, ident, choice):
    """스타일 전환에서는 코스·예약·방문 기록을 수정하거나 추천을 재실행할 필요가 없다."""
    db.execute("UPDATE travel_plans SET style=? WHERE owner_id=? AND id=?", (choice.style, owner, ident))
    return owned(db, owner, ident)


def advance(db, owner, ident, change):
    """진행을 한 번씩 기록한다. 건너뛴 장소도 원래의 방문 순서와 예약 기록에 남는다."""
    plan = owned(db, owner, ident)
    progress = plan["progress"]
    if progress["revision"] != change.revision or progress["status"] == "finished":
        raise HTTPException(409, "진행 상태가 바뀌었어요. 계획을 다시 열어 주세요.")
    visits = progress["visits"]
    pending = [i for i in plan["course"]["stop_ids"] if visits[i] == "pending"]
    if change.action != "finish":
        ident_next = pending[0]
        if change.action == "skip" and any(f["place_id"] == ident_next for f in plan["course"]["fixed"]):
            raise HTTPException(409, "고정 약속이 있는 장소예요. 예약을 확인해 주세요.")
        visits[ident_next] = "visited" if change.action == "next" else "skipped"
    progress["status"] = "finished" if change.action == "finish" or "pending" not in visits.values() else "in_progress"
    progress["revision"] += 1
    db.execute("UPDATE travel_plans SET progress_json=? WHERE owner_id=? AND id=?",
               (json.dumps(progress), owner, ident))
    return owned(db, owner, ident)
