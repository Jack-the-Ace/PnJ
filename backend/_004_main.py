"""FastAPI 진입점. 화면의 HTTP 요청을 계정·설문 함수로 보내고 JSON 또는 빌드 화면을 돌려준다.
수업: 01_Python/02_module.py 1~24행(import와 HTTP 상태 코드).
추가 개념: 라우팅, 같은 출처 요청 검사, 요청 검증, 정적 파일 제공.
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import _002_accounts as accounts
from . import _003_assessments as assessments
from ._001_database import PROJECT, database, initialize
from ._015_intent import MindRequest, MindResult, analyze
from ._054_tourism_graph import TourismRequest, run_search
from ._062_recommendation_graph import run_recommendations
from . import _068_course_graph as courses
from . import _069_travel_plans as plans
from . import _073_travel_chat as chat

DEFAULT_ORIGINS = ",".join(
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 8000)
)


@asynccontextmanager
async def lifespan(app):
    initialize()
    accounts.secure_cookie()
    yield


app = FastAPI(title="PnJ", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def browser_boundary(request: Request, call_next):
    """쓰기 요청은 허용한 Origin에서만 받는다. 회원 응답의 브라우저 캐싱도 막는다."""
    if request.url.path.startswith("/api/"):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origins = {
                value.strip() for value in os.getenv("PNJ_ORIGINS", DEFAULT_ORIGINS).split(",")
                if value.strip()
            }
            if request.headers.get("origin") not in origins:
                return JSONResponse(
                    {"detail": "허용되지 않은 요청 출처입니다."}, status_code=403,
                    headers={"Cache-Control": "no-store"},
                )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    """알아볼 수 있는 오류를 돌려주되 원래 요청 본문(비밀번호 등)을 되비추지 않는다."""
    error = exc.errors()[0]
    if error["type"] == "value_error":
        message = error["msg"].removeprefix("Value error, ")
    else:
        names = {"email": "이메일", "nickname": "닉네임(1~30자)", "password": "비밀번호",
                 "password_confirm": "비밀번호 확인", "answers": "문항 응답(1~5의 정수)"}
        field = next((names[key] for key in error["loc"] if key in names), "입력값")
        message = f"{field} 형식을 확인해 주세요."
    return JSONResponse({"detail": message}, status_code=422)


@app.post("/api/register", status_code=201)
def register(data: accounts.Registration, request: Request, response: Response):
    """가입, 첫 초안, 세션을 한 트랜잭션으로 만들고 검사 화면에 필요한 상태를 돌려준다."""
    encoded = accounts.HASHER.hash(data.password)
    with database(write=True) as db:
        user_id = accounts.insert_user(db, data, encoded)
        assessments.open_draft(db, user_id)
        accounts.issue_session(db, user_id, request, response)
        return assessments.member_state(db, user_id)


@app.post("/api/login")
def login(data: accounts.Login, request: Request, response: Response):
    with database() as db:
        user_id = accounts.verify_password(db, data)
    with database(write=True) as db:
        accounts.issue_session(db, user_id, request, response)
        return assessments.member_state(db, user_id)


@app.post("/api/logout", status_code=204)
def logout(request: Request):
    with database(write=True) as db:
        accounts.revoke_session(db, request)
    response = Response(status_code=204)
    response.delete_cookie(accounts.COOKIE, path="/", httponly=True,
                           samesite="lax", secure=accounts.secure_cookie())
    return response


@app.get("/api/me")
def me(request: Request):
    with database() as db:
        return assessments.member_state(db, accounts.current_user(db, request)["id"])


@app.get("/api/questionnaire")
def questionnaire():
    return assessments.QUESTIONNAIRE


@app.post("/api/mind/analyze", response_model=MindResult)
def analyze_mind(data: MindRequest, request: Request):
    """로그인만 확인한 뒤 DB 연결을 닫는다. 현재 문장과 해석 결과는 요청 안에서만 처리한다."""
    with database() as db:
        accounts.current_user(db, request)
    result = analyze(data.text, data.previous)
    # 직전 해석 재사용에서도 숙박 요청이 당일로 축소되지 않게 기간 종류만 탭 메모리로 전달한다.
    span = courses.trip_span(data.text)
    if span is None and data.previous:
        span = next((v for v in data.previous.context.time if v in {"당일 여행", "다일 여행"}), None)
    if span:
        result.state.context.time = [v for v in result.state.context.time if v not in {"당일 여행", "다일 여행"}] + [span]
    return result


@app.post("/api/tourism/search")
async def search_tourism(data: TourismRequest, request: Request):
    """회원 세션을 확인하고 DB를 닫은 뒤, 공개 자료만 읽는 관광 그래프를 실행한다."""
    with database() as db:
        accounts.current_user(db, request)
    return await run_search(data)


@app.post("/api/recommendations")
async def recommendations(data: TourismRequest, request: Request):
    """세션 소유자의 최근 완료 회차만 읽고 DB 연결을 닫는다. 검사 전에도 현재 요청으로 시작한다."""
    with database() as db:
        owner = accounts.current_user(db, request)["id"]
        latest = assessments.as_result(db.execute(assessments.HISTORY_SQL + " LIMIT 1", (owner,)).fetchone())
    return await run_recommendations(data, latest["scores"] if latest else None)


@app.get("/api/courses/places")
def course_places(request: Request):
    with database() as db:
        accounts.current_user(db, request)
    try:
        rows = courses.catalog.read_places(courses.catalog.RECOMMENDATION_CATALOG)
    except (OSError, ValueError, KeyError):
        raise HTTPException(503, "서울 장소 자료를 확인할 수 없어요.") from None
    return {"places": [{"id": p.id, "name_ko": p.name_ko, "district": p.district} for p in rows]}


@app.post("/api/courses/propose")
async def propose_courses(data: courses.CourseRequest, request: Request):
    """MCP를 기다리는 동안 DB 잠금을 해제하고, 저장 직전에 같은 세션 소유자를 다시 확인한다."""
    return await member_proposal(data, request, courses.propose)


@app.post("/api/travel/mood")
def chat_mood(data: chat.MoodTurn, request: Request):
    """기분 입력은 서버에서 해석하고 그 요청에서 마친다. 대화 원문을 DB에 넣지 않는다."""
    with database() as db:
        accounts.current_user(db, request)
    return chat.mood_turn(data.text)


@app.post("/api/travel/recommend")
async def chat_recommendation(data: chat.StyleTurn, request: Request):
    return await member_proposal(data, request, chat.recommend)


async def member_proposal(data, request, build):
    """같은 세션의 최신 완료 프로필로 여행을 구성하고, 확정 가능한 후보 ID만 소유자에게 발행한다."""
    with database() as db:
        owner = accounts.current_user(db, request)["id"]
        latest = assessments.as_result(db.execute(assessments.HISTORY_SQL + " LIMIT 1", (owner,)).fetchone())
    result = await build(data, latest["scores"] if latest else None)
    sections = [name for name in ("options", "related", "discovery") if result.get(name)]
    if sections:
        with database(write=True) as db:
            if accounts.current_user(db, request)["id"] != owner:
                raise HTTPException(401, "회원 세션을 다시 확인해 주세요.")
            # 추가 코스도 같은 트랜잭션에서 소유자와 만료 시각을 묶어 기존 선택·안내 화면으로 보낸다.
            for name in sections:
                result[name] = plans.offer(db, owner, result[name])
    return result


@app.post("/api/plans")
def choose_plan(data: plans.Selection, request: Request):
    with database(write=True) as db:
        return plans.select(db, accounts.current_user(db, request)["id"], data)


@app.get("/api/plans")
def my_plans(request: Request):
    with database() as db:
        owner = accounts.current_user(db, request)["id"]
        rows = db.execute("SELECT * FROM travel_plans WHERE owner_id=? ORDER BY created_at DESC,rowid DESC", (owner,))
        return {"plans": [plans.detail(row) for row in rows]}


@app.get("/api/plans/{ident}")
def read_plan(ident: str, request: Request):
    with database() as db:
        return plans.owned(db, accounts.current_user(db, request)["id"], ident)


@app.patch("/api/plans/{ident}/style")
def change_style(ident: str, data: plans.StyleChoice, request: Request):
    with database(write=True) as db:
        return plans.set_style(db, accounts.current_user(db, request)["id"], ident, data)


@app.patch("/api/plans/{ident}/progress")
def change_progress(ident: str, data: plans.ProgressChange, request: Request):
    with database(write=True) as db:
        return plans.advance(db, accounts.current_user(db, request)["id"], ident, data)


@app.post("/api/assessments")
def start_assessment(request: Request):
    with database(write=True) as db:
        return assessments.open_draft(db, accounts.current_user(db, request)["id"])


@app.put("/api/assessments/{assessment_id}/draft")
def save_draft(assessment_id: int, data: assessments.Submission, request: Request):
    with database(write=True) as db:
        user_id = accounts.current_user(db, request)["id"]
        return assessments.save_assessment(db, user_id, assessment_id, data, complete=False)


@app.post("/api/assessments/{assessment_id}/complete")
def complete_assessment(assessment_id: int, data: assessments.Submission, request: Request):
    with database(write=True) as db:
        user_id = accounts.current_user(db, request)["id"]
        return assessments.save_assessment(db, user_id, assessment_id, data, complete=True)


@app.get("/api/results")
def results(request: Request):
    with database() as db:
        user_id = accounts.current_user(db, request)["id"]
        rows = db.execute(assessments.HISTORY_SQL, (user_id,))
        return {"results": [assessments.as_result(row) for row in rows]}


@app.get("/api/results/{assessment_id}")
def result(assessment_id: int, request: Request):
    with database() as db:
        user_id = accounts.current_user(db, request)["id"]
        row = assessments.owned_assessment(db, user_id, assessment_id)
        if not row["completed_at"]:
            raise HTTPException(404, "완료한 결과가 없습니다.")
        return assessments.as_result(row)


# Vite 개발 중에는 프록시를 쓴다. 빌드가 있으면 같은 서버가 / 와 /assets 를 제공한다.
dist = PROJECT / "frontend" / "dist"
if (dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
