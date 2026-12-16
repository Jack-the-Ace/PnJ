"""가입 입력과 로그인 쿠키를 서버에서 검증한다. 입력은 가입 양식/쿠키, 출력은 회원 행이다.
수업: 01_Python/01_basic.py 121~128행(예외 처리).
추가 개념: Argon2id, 이메일 정규화, 서버 측 만료 세션, HttpOnly 쿠키.
"""

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HASHER = PasswordHasher()
# 없는 이메일에도 같은 해시 검증을 거쳐 로그인 응답의 시간 차이를 줄인다.
UNKNOWN_PASSWORD_HASH = HASHER.hash(secrets.token_urlsafe(32))
COOKIE = "pnj_session"
SESSION_SECONDS = 60 * 60 * 24 * 7


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        """가입과 로그인에서 같은 비교 키를 만든다. 이메일 발송이나 DNS 조회는 하지 않는다."""
        try:
            address = validate_email(value.strip(), check_deliverability=False)
        except EmailNotValidError:
            raise ValueError("이메일 형식을 확인해 주세요.") from None
        return address.normalized.casefold()


# [수업 기반] 08 LangGraph AI Agent/04 multi-agent.py 86~90행의 Literal과 Field.
# [PnJ 적용] 회원 화면의 다섯 값만 받는다. 나이는 생년월일 없이 적는 현재 만 나이다.
Gender = Literal["female", "male", "other"]
Age = Annotated[int, Field(ge=1, le=120)]
Residence = Annotated[str, Field(min_length=1, max_length=80)]
TYPE = re.compile(r"[EI][NS][TF][JP]")


def normalized_type(value):
    # 소문자와 외부 공백만 허용한다. 비슷하게 보이는 비아스키 문자가 섞이면 거절한다.
    if value is None:
        return None
    if isinstance(value, str):
        code = value.strip()
        if not code:
            return None
        if code.isascii() and TYPE.fullmatch(code.upper()):
            return code.upper()
    raise ValueError("목록에 있는 MBTI를 선택하거나 비워 주세요.")


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    gender: Gender
    age: Age
    country: Residence
    region: Residence
    mbti: str | None = None

    @field_validator("country", "region", mode="before")
    @classmethod
    def residence(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value.isprintable():
                raise ValueError("거주지에 줄바꿈이나 보이지 않는 문자를 넣지 마세요.")
        return value

    @field_validator("mbti", mode="before")
    @classmethod
    def mbti_type(cls, value):
        return normalized_type(value)


class ProfilePatch(Profile):
    """이전 회원도 원하는 항목만 채울 수 있다. 기존 필수 항목을 지우는 요청은 막는다."""
    gender: Gender | None = None
    age: Age | None = None
    country: Residence | None = None
    region: Residence | None = None

    @field_validator("gender", "age", "country", "region")
    @classmethod
    def keep_required(cls, value):
        # 생략한 필드에는 이 검사가 실행되지 않는다. 명시적 null만 여기서 거절한다.
        if value is None:
            raise ValueError("필수 항목을 비울 수 없어요.")
        return value


class Registration(Login, Profile):
    nickname: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)

    @field_validator("nickname")
    @classmethod
    def clean_nickname(cls, value):
        if not value.strip():
            raise ValueError("닉네임을 입력해 주세요.")
        return value.strip()

    @model_validator(mode="after")
    def confirm(self):
        if self.password != self.password_confirm:
            raise ValueError("비밀번호 확인이 일치하지 않습니다.")
        return self


# [수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합과 08 LangGraph AI Agent/04 multi-agent.py 86~90행의 입력 제한.
# [변경 이유] 고정 Literal과 화면 목록을 따로 갱신하면 허용 ID가 어긋날 수 있다.
# 211에서 활성 ID만 읽는다. 이미지 연결 여부나 표시 순서는 회원 선택값을 바꾸지 않는다.
def active_avatar_ids(friends):
    ids = set()
    active = set()
    for friend in friends:
        key = friend.get("id")
        if (not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", key)
                or key in ids or not isinstance(friend.get("active"), bool)):
            raise ValueError("여행 친구의 식별자와 활성 여부를 확인해 주세요.")
        ids.add(key)
        if friend["active"]:
            active.add(key)
    return frozenset(active)


AVATAR_CATALOG = Path(__file__).resolve().parents[1] / "frontend" / "src" / "211_travel_friends.json"
ACTIVE_AVATARS = active_avatar_ids(json.loads(AVATAR_CATALOG.read_text(encoding="utf-8"))["friends"])


class AvatarPatch(BaseModel):
    """이미지 경로나 회원 번호를 받지 않고 여행 친구의 선택값만 허용한다."""
    model_config = ConfigDict(extra="forbid", strict=True)
    avatar_id: str | None = None

    @field_validator("avatar_id")
    @classmethod
    def check_avatar(cls, value):
        if value is not None and value not in ACTIVE_AVATARS:
            raise ValueError("선택할 수 있는 여행 친구를 확인해 주세요.")
        return value


def insert_user(db, registration, password_hash):
    """DB의 고유 제약으로 동시에 도착한 동일 이메일 가입도 한 번만 허용한다."""
    try:
        cursor = db.execute(
            """INSERT INTO users(nickname, email, password_hash, gender, age, country, region, mbti)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (registration.nickname, registration.email, password_hash, registration.gender,
             registration.age, registration.country, registration.region, registration.mbti),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "이미 가입한 이메일입니다.") from None
    return cursor.lastrowid


def settings_owner(db, request):
    """프로필과 여행 친구 설정은 현재 세션이 가리키는 본인에게만 허용한다."""
    owner = current_user(db, request)["id"]
    if request.query_params:
        raise HTTPException(422, "회원 번호 등 조회 조건은 사용할 수 없어요.")
    # [추가 개념] 다른 탭에서 쿠키가 바뀌는 순간에도 예전 화면의 입력이 새 계정에 쓰이지 않게 한다.
    # 이 헤더는 인증이나 소유자 선택에 사용하지 않고, 이미 인증된 회원과 비교만 한다.
    expected = request.headers.get("x-pnj-account")
    if expected is not None and expected != str(owner):
        raise HTTPException(401, "로그인한 회원이 변경됐어요.")
    return owner


def avatar(db, request, changes=None):
    """선택을 별도로 저장해 다른 탭의 프로필·검사·여행 계획을 덮어쓰지 않는다."""
    owner = settings_owner(db, request)
    # [추가 개념] model_fields_set은 요청에 실제로 들어온 필드만 담는다.
    # {}는 유지하고 {"avatar_id": null}만 초기화한다. 알 수 없는 예전 값은 읽을 때만 가린다.
    if changes is not None and "avatar_id" in changes.model_fields_set:
        db.execute("UPDATE users SET avatar_id = ? WHERE id = ?", (changes.avatar_id, owner))
    key = db.execute("SELECT avatar_id FROM users WHERE id = ?", (owner,)).fetchone()["avatar_id"]
    return {"avatar_id": key if key in ACTIVE_AVATARS else None}


def profile(db, request, changes=None):
    """세션이 가리키는 회원 한 명만 읽고 수정한다. 추천이나 다른 응답에 거주 정보는 싣지 않는다."""
    owner = settings_owner(db, request)
    if changes is not None:
        # 명시적인 mbti: null은 삭제, 빠진 키는 유지한다. 허용된 열은 Profile 안에서만 고른다.
        values = changes.model_dump(exclude_unset=True)
        keys = [k for k in Profile.model_fields if k in values]
        if keys:
            assignments = ", ".join(f"{key} = ?" for key in keys)
            db.execute(f"UPDATE users SET {assignments} WHERE id = ?",
                       (*[values[key] for key in keys], owner))
    return dict(db.execute("SELECT gender, age, country, region, mbti FROM users WHERE id = ?",
                           (owner,)).fetchone())


def tone(db, user_id):
    """인증한 회원이 입력한 유효한 유형 중 표현에 쓸 한 글자만 전달한다."""
    row = db.execute("SELECT mbti FROM users WHERE id = ?", (user_id,)).fetchone()
    try:
        code = normalized_type(row["mbti"]) if row else None
    except ValueError:
        return ""
    return code[2] if code else ""


def verify_password(db, credentials):
    """입력한 비밀번호와 보관한 해시를 대조하고 일치하는 회원 번호를 반환한다."""
    row = db.execute(
        "SELECT id, password_hash FROM users WHERE email = ?", (credentials.email,)
    ).fetchone()
    candidate = row["password_hash"] if row else UNKNOWN_PASSWORD_HASH
    try:
        HASHER.verify(candidate, credentials.password)
    except VerifyMismatchError:
        raise HTTPException(401, "이메일 또는 비밀번호를 확인해 주세요.") from None
    if row is None:
        raise HTTPException(401, "이메일 또는 비밀번호를 확인해 주세요.")
    return row["id"]


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def secure_cookie():
    value = os.getenv("PNJ_COOKIE_SECURE", "false").strip().lower()
    if value not in {"true", "false"}:
        raise RuntimeError("PNJ_COOKIE_SECURE는 true 또는 false로 설정하세요.")
    return value == "true"


def revoke_session(db, request):
    current = request.cookies.get(COOKIE)
    if current:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(current),))


def issue_session(db, user_id, request, response):
    """브라우저에 새 난수를 주고 DB에는 지문만 저장한다. 기존 쿠키는 즉시 폐기한다."""
    revoke_session(db, request)
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions(token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_hash(token), user_id, now + SESSION_SECONDS),
    )
    response.set_cookie(
        COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="lax",
        secure=secure_cookie(), path="/",
    )


def current_user(db, request):
    """매 요청에서 쿠키의 세션과 만료를 확인한다. 요청 본문의 회원 번호는 받지 않는다."""
    token = request.cookies.get(COOKIE, "")
    row = db.execute(
        """SELECT u.id, u.email, u.nickname FROM sessions AS s
           JOIN users AS u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.expires_at > ?""",
        (token_hash(token), int(time.time())),
    ).fetchone()
    if row is None:
        raise HTTPException(401, "로그인이 필요합니다.")
    return dict(row)
