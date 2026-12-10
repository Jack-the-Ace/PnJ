"""고정 설문을 읽고 문항 ID별 원응답에서 12개 점수를 저장한다.
수업: 01_Python/01_basic.py 56~95행의 딕셔너리·리스트·집합과 합산,
01_Python/02_module.py 1~24행의 모듈과 datetime. 추가 개념: 초안 revision과 소유권.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

QUESTIONNAIRE = json.loads(
    Path(__file__).with_name("000_questionnaire.json").read_text(encoding="utf-8")
)
QUESTIONS = {item["id"]: item for item in QUESTIONNAIRE["questions"]}


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=32)
    value: int = Field(ge=1, le=5)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str = Field(min_length=1, max_length=80)
    position: int = Field(ge=0, lt=36)
    revision: int = Field(ge=0)
    answers: list[Answer] = Field(max_length=36)


def validate_answers(submission, version, complete):
    """목록을 사전으로 바꾸기 전에 중복·미등록 문항을 확인해 데이터 손실을 막는다."""
    # 번역만 바뀐 회차는 같은 ID·채점표를 쓴다. 초안에 기록된 버전과 제출 버전은 반드시 같아야 한다.
    translations = QUESTIONNAIRE["metadata"]["previous_ko_by_version"]
    if version != submission.version or (version != QUESTIONNAIRE["version"] and version not in translations):
        raise HTTPException(409, "설문 버전이 일치하지 않습니다. 다시 열어 주세요.")
    answers = {}
    for answer in submission.answers:
        if answer.id not in QUESTIONS or answer.id in answers:
            raise HTTPException(422, "알 수 없거나 중복된 문항이 있습니다.")
        answers[answer.id] = answer.value
    if complete and answers.keys() != QUESTIONS.keys():
        raise HTTPException(422, "36개 문항에 모두 응답해 주세요.")
    return answers


def score_answers(answers):
    """역문항만 방향을 뒤집고 축별 합을 환산한다. 표시를 위한 반올림은 UI에서 한다."""
    totals = {trait["id"]: 0 for trait in QUESTIONNAIRE["traits"]}
    for question_id, value in answers.items():
        question = QUESTIONS[question_id]
        totals[question["trait_id"]] += 6 - value if question["reverse"] else value
    return {trait: (total - 3) / 12 * 100 for trait, total in totals.items()}


def as_draft(row):
    if row is None:
        return None
    answers = json.loads(row["answers_json"])
    return {
        "id": row["id"], "version": row["version"], "revision": row["revision"],
        "position": row["position"],
        "answers": [{"id": key, "value": value} for key, value in answers.items()],
    }


def as_result(row):
    if row is None:
        return None
    return {
        "id": row["id"], "version": row["version"], "scoring_version": row["scoring_version"],
        "completed_at": row["completed_at"], "scores": json.loads(row["scores_json"]),
    }


def draft_for_user(db, user_id):
    return as_draft(db.execute(
        "SELECT * FROM assessments WHERE user_id = ? AND completed_at IS NULL", (user_id,)
    ).fetchone())


def open_draft(db, user_id):
    """새 검사만 만들거나 진행 중인 검사로 돌아간다. 과거 완료 행은 계속 보존한다."""
    draft = draft_for_user(db, user_id)
    if draft is None:
        db.execute(
            "INSERT INTO assessments(user_id, version) VALUES (?, ?)",
            (user_id, QUESTIONNAIRE["version"]),
        )
        draft = draft_for_user(db, user_id)
    return draft


def owned_assessment(db, user_id, assessment_id):
    row = db.execute(
        "SELECT * FROM assessments WHERE id = ? AND user_id = ?", (assessment_id, user_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "검사 기록을 찾을 수 없습니다.")
    return row


def save_assessment(db, user_id, assessment_id, submission, complete):
    """소유자와 수정 번호를 확인한다. 제출할 때 원응답·점수·버전·시각을 함께 확정한다."""
    row = owned_assessment(db, user_id, assessment_id)
    answers = validate_answers(submission, row["version"], complete)
    if row["completed_at"]:
        # 완료 응답을 받기 전에 연결이 끊어져 재전송한 경우 같은 결과를 돌려준다.
        if complete and answers == json.loads(row["answers_json"]):
            return as_result(row)
        raise HTTPException(409, "이미 완료한 검사입니다.")
    if submission.revision != row["revision"]:
        raise HTTPException(409, "다른 화면에서 검사가 변경되었습니다. 최신 상태를 불러와 주세요.")
    db.execute(
        """UPDATE assessments SET answers_json = ?, position = ?, revision = revision + 1
           WHERE id = ?""", (json.dumps(answers), submission.position, assessment_id),
    )
    if complete:
        db.execute(
            """UPDATE assessments SET scores_json = ?, scoring_version = ?, completed_at = ?
               WHERE id = ?""",
            (json.dumps(score_answers(answers)), QUESTIONNAIRE["scoring_version"],
             datetime.now(UTC).isoformat(), assessment_id),
        )
    updated = owned_assessment(db, user_id, assessment_id)
    return as_result(updated) if complete else as_draft(updated)


HISTORY_SQL = """SELECT * FROM assessments WHERE user_id = ? AND completed_at IS NOT NULL
                 ORDER BY completed_at DESC, id DESC"""


def member_state(db, user_id):
    """가입 직후와 재로그인에 똑같은 화면 정보를 제공한다. 완료 여부는 결과로 판단한다."""
    user = dict(db.execute(
        "SELECT id, nickname, email FROM users WHERE id = ?", (user_id,)
    ).fetchone())
    latest = as_result(db.execute(HISTORY_SQL + " LIMIT 1", (user_id,)).fetchone())
    user["onboarding_complete"] = latest is not None
    return {"user": user, "draft": draft_for_user(db, user_id), "latest": latest}
