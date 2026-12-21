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

from . import _245_style_schedule as schedule

from ._015_intent import Contract


Style = Literal["P", "P&J", "J"]
# 신규 선택만 균형형으로 시작한다. 진행·복원 요청에는 기존 밀도를 사용한다.
INITIAL_STYLE: Style = "P&J"


class StyleChoice(Contract):
    style: Style


class Selection(StyleChoice):
    style: Style = INITIAL_STYLE
    option_id: str = Field(min_length=1, max_length=64)


class ProgressChange(Contract):
    style: Style | None = None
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
        # 카드는 가장 촘촘한 편성으로 열고, 생략된 후보도 다시 비교할 수 있게 원안을 보관한다.
        result.append({**schedule.build(course, "J"), "option_id": ident})
    return result


def pack(course, source):
    # 여행 후보는 한 시간 뒤 사라져도 모드를 왕복할 수 있어야 한다.
    # 서버가 제안했던 공개 장소와 구조화된 제약만 보관한다. 원문과 요청 객체는 넣지 않는다.
    return json.dumps({"scheduled": course, "source": source}, ensure_ascii=False)


def detail(row):
    """계획의 내용·버전과 화면 스타일·진행 상태는 각각 다른 필드에서 복구한다."""
    data = json.loads(row["course_json"])
    return {"id": row["id"], "owner_id": row["owner_id"], "version": row["version"],
            "style": row["style"], "course": data.get("scheduled", data),
            "progress": json.loads(row["progress_json"]), "created_at": row["created_at"]}


def owned(db, owner, ident):
    row = db.execute("SELECT * FROM travel_plans WHERE owner_id=? AND id=?", (owner, ident)).fetchone()
    if row is None:
        raise HTTPException(404, "저장한 계획을 찾을 수 없어요.")
    return detail(row)


def select(db, owner, choice, headers=None):
    """같은 선택 요청을 다시 보내도 기존 계획과 그 진행 상태를 반환한다."""
    prior = db.execute("SELECT * FROM travel_plans WHERE owner_id=? AND option_id=?",
                       (owner, choice.option_id)).fetchone()
    if prior:
        return detail(prior)
    source = option_source(db, owner, choice.option_id)
    course = schedule.build(source, choice.style)
    validate_schedule(course)
    progress = option_progress(source, course)
    ident = uuid4().hex
    db.execute("INSERT INTO travel_plans VALUES (?, ?, ?, 1, ?, ?, ?, ?)",
               (ident, owner, choice.option_id, pack(course, source), choice.style, json.dumps(progress), int(time.time())))
    db.execute("DELETE FROM travel_options WHERE owner_id=? AND id=?", (owner, choice.option_id))
    if headers is not None:
        headers["X-PnJ-Plan"] = "created"
    return owned(db, owner, ident)


def option_source(db, owner, ident):
    """선택 전에도 ID와 소유권·만료를 대조한다. 열람으로 남은 유효 시간을 늘리지 않는다."""
    now = int(time.time())
    option = db.execute("SELECT course_json FROM travel_options WHERE owner_id=? AND id=? AND expires_at>?",
                        (owner, ident, now)).fetchone()
    if option is None:
        raise HTTPException(404, "선택할 코스를 찾을 수 없어요. 코스를 다시 조회해 주세요.")
    return json.loads(option["course_json"])


def option_density(db, owner, ident, choice):
    source = option_source(db, owner, ident)
    course = schedule.build(source, choice.style)
    option_progress(source, course)
    return {**course, "option_id":ident}


def option_progress(source, course):
    visits = dict.fromkeys(course["stop_ids"], "pending")
    completed = source.get("_completed", [])
    if completed and course["stop_ids"][:len(completed)] != completed:
        raise HTTPException(409, "방문한 곳을 유지하도록 수정한 코스를 다시 열어 주세요.")
    visits.update(dict.fromkeys(completed, "visited"))
    # 임시안에서 마지막 미방문을 뺀 경우 진행할 항목이 더 남아 있지 않다.
    status = "in_progress" if completed else "planned"
    if completed and "pending" not in visits.values():
        status = "finished"
    return {"revision": 0, "status": status, "visits": visits}


def validate_schedule(course):
    summary = course.get("mode_summary", {})
    if summary.get("status") == "conflict":
        raise HTTPException(409, " ".join(summary.get("notes", [])) or "확정한 시간에 맞지 않아요. 일정을 조정해 주세요.")


def pin_visits(source, course, progress, protected=()):
    """[수업 기반] 01_basic.py 69~83행 · 원안의 장소 ID와 사용자가 확정한 방문만 연결한다.

    [PnJ 적용] 기록한 방문 앞에 다른 밀도의 숨은 방문을 끼우지 않는다. 예약, 방문 기록,
    대화로 지킨 시각은 다른 밀도에도 공통이다. 대화 원문이나 임의의 클라이언트 시각은 저장하지 않는다.
    """
    reached = [k for k in course["stop_ids"] if progress["visits"].get(k, "pending") != "pending"]
    keep = set(reached).union(protected)
    if reached:
        source["_completed"] = reached
    if not keep:
        return
    for day in course["days"]:
        rows = {v["id"]:v for v in day.get("slots",[]) if v.get("status")=="visit"}
        for stop in day.get("stops",[]):
            key = stop["place"]["id"]
            if key in keep:
                row = rows.get(key,{})
                source.setdefault("_protected",{})[key] = [schedule.interval(row)[0], row.get("minutes")]


def rebuild(db, owner, ident, style=None):
    """서버 소유 원안을 읽어 현재 밀도를 계산한다. 기록·여행 버전·저장한 밀도에는 쓰지 않는다."""
    plan = owned(db, owner, ident)
    progress = plan["progress"]
    row = db.execute("SELECT course_json FROM travel_plans WHERE owner_id=? AND id=?", (owner, ident)).fetchone()
    data = json.loads(row["course_json"])
    source = data.get("source") if "scheduled" in data else None
    if not source:
        # 예전 저장본에서 선택/필수 근거 없는 방문은 자동 생략하지 않는다.
        source = data.get("scheduled", data)
        for day in source.get("days", []):
            for stop in day.get("stops", []):
                stop["required"] = True
    pin_visits(source, plan["course"], progress)
    style = style or plan["style"]
    if style == plan["style"] and plan["course"].get("style") == style and plan["course"].get("mode_summary"):
        return plan, source
    course = schedule.build(source, style)
    done = source.get("_completed", [])
    if course["stop_ids"][:len(done)] != done:
        raise HTTPException(409,"방문한 일정의 순서를 지키기 어려워요. 현재 일정을 유지해 주세요.")
    visits = {key:progress["visits"].get(key,"pending") for key in course["stop_ids"]}
    return {**plan, "style": style, "course": course, "progress": {**progress, "visits": visits}}, source


def preview(db, owner, ident, choice):
    return rebuild(db, owner, ident, choice.style)[0]


def advance(db, owner, ident, change):
    """진행을 한 번씩 기록한다. 건너뛴 장소도 원래의 방문 순서와 예약 기록에 남는다."""
    plan, source = rebuild(db, owner, ident, change.style)
    progress = plan["progress"]
    validate_schedule(plan["course"])
    if progress["revision"] != change.revision or progress["status"] == "finished":
        raise HTTPException(409, "진행 상태가 바뀌었어요. 계획을 다시 열어 주세요.")
    visits = progress["visits"]
    pending = [i for i in plan["course"]["stop_ids"] if visits[i] == "pending"]
    if change.action != "finish":
        if not pending:
            raise HTTPException(409, "진행할 방문이 남지 않았어요.")
        ident_next = pending[0]
        if change.action == "skip" and any(f["place_id"] == ident_next for f in plan["course"].get("fixed",[])):
            raise HTTPException(409, "고정 약속이 있는 장소예요. 예약을 확인해 주세요.")
        visits[ident_next] = "visited" if change.action == "next" else "skipped"
    progress["status"] = "finished" if change.action == "finish" or "pending" not in visits.values() else "in_progress"
    progress["revision"] += 1
    # 방문자가 실제로 선택한 진행 동작에 한해 보고 있던 순서와 기록을 함께 남긴다.
    pin_visits(source, plan["course"], progress)
    db.execute("""UPDATE travel_plans SET progress_json=?,style=?,course_json=?
                  WHERE owner_id=? AND id=?""",
               (json.dumps(progress), plan["style"], pack(plan["course"], source), owner, ident))
    return owned(db, owner, ident)
