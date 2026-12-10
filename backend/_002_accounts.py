"""가입 입력과 로그인 쿠키를 서버에서 검증한다. 입력은 가입 양식/쿠키, 출력은 회원 행이다.
수업: 01_Python/01_basic.py 121~128행(예외 처리).
추가 개념: Argon2id, 이메일 정규화, 서버 측 만료 세션, HttpOnly 쿠키.
"""

import hashlib
import os
import secrets
import sqlite3
import time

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


class Registration(Login):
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


def insert_user(db, registration, password_hash):
    """DB의 고유 제약으로 동시에 도착한 동일 이메일 가입도 한 번만 허용한다."""
    try:
        cursor = db.execute(
            "INSERT INTO users(nickname, email, password_hash) VALUES (?, ?, ?)",
            (registration.nickname, registration.email, password_hash),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "이미 가입한 이메일입니다.") from None
    return cursor.lastrowid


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
