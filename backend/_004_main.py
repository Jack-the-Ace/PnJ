"""FastAPI 진입점. 화면의 HTTP 요청을 계정·설문 함수로 보내고 JSON 또는 빌드 화면을 돌려준다.
수업: 01_Python/02_module.py 1~24행(import와 HTTP 상태 코드).
추가 개념: 라우팅, 같은 출처 요청 검사, 요청 검증, 정적 파일 제공.
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
import re
from fastapi.staticfiles import StaticFiles

from . import _002_accounts as accounts
from . import _003_assessments as assessments
from ._001_database import PROJECT, database, initialize
from ._015_intent import MindRequest, MindResult, analyze
from ._054_tourism_graph import TourismRequest, run_search
from ._062_recommendation_graph import run_recommendations
from . import _068_course_graph as courses
from . import _069_travel_plans as plans
from . import _260_trip_edit as trip_edit
from . import _320_daily as daily
from . import _073_travel_chat as chat
from . import _224_chat_display as display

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
        if request.scope.get("endpoint") is not public_photo or response.status_code != 200:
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
    result = {"detail": message}
    if request.url.path in ("/api/register", "/api/me/profile", "/api/login"):
        # 오류를 해당 칸에 표시할 수 있도록 필드 이름만 보낸다. 오류 객체의 input에는 비밀번호도 있다.
        result["fields"] = list(dict.fromkeys(
            item["loc"][1] for item in exc.errors()
            if len(item["loc"]) > 1 and item["loc"][1] in accounts.Registration.model_fields
        ))
    return JSONResponse(result, status_code=422)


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


@app.get("/api/me/profile")
def member_profile(request: Request):
    with database() as db:
        return accounts.profile(db, request)


@app.patch("/api/me/profile")
def update_profile(data: accounts.ProfilePatch, request: Request):
    with database(write=True) as db:
        return accounts.profile(db, request, data)


# 여행 친구를 바꿀 때 프로필 전체나 여행 요청을 다시 보내지 않는다.
@app.get("/api/me/avatar")
def member_avatar(request: Request):
    with database() as db:
        return accounts.avatar(db, request)


@app.patch("/api/me/avatar")
def update_avatar(data: accounts.AvatarPatch, request: Request):
    with database(write=True) as db:
        return accounts.avatar(db, request, data)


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
    return await run_recommendations(data, latest["scores"] if latest else None, strict=True)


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
def chat_mood(data: chat.MoodTurn, request: Request, response: Response):
    """기분 입력은 서버에서 해석하고 그 요청에서 마친다. 대화 원문을 DB에 넣지 않는다."""
    with database() as db:
        owner = accounts.current_user(db, request)["id"]
        style = accounts.tone(db, owner)
    answer = chat.mood_turn(data.text, tone=style)
    state = answer["state"]
    # 표시용 힌트는 추천에 재전송할 ChatMood와 분리한다.
    response.headers["X-PnJ-Reply"] = display.reply_kind(data.text, state.emotions, state.talk_cues, answer["empathy"])
    return answer


@app.post("/api/travel/recommend")
async def chat_recommendation(data: chat.StyleTurn, request: Request, response: Response):
    proposal = member_proposal(data, request, chat.recommend)
    if request.headers.get("X-PnJ-Stage") != "observe":
        return await proposal
    result = await display.with_lookup_notice(proposal)
    # 추가 대화에서 공감 답변과 현재 감정 갱신이 모두 확인된 경우만 사용한다.
    if isinstance(result, dict) and result.get("dialog", {}).get("action") == "feeling":
        state = result.get("mood_update")
        if state:
            text = data.question or (data.refinements[-1] if data.refinements else data.text)
            response.headers["X-PnJ-Reply"] = display.reply_kind(
                text, state["emotions"], state["talk_cues"], result["message"])
    return result


async def member_proposal(data, request, build):
    """같은 세션의 최신 완료 프로필로 여행을 구성하고, 확정 가능한 후보 ID만 소유자에게 발행한다."""
    with database() as db:
        owner = accounts.current_user(db, request)["id"]
        latest = assessments.as_result(db.execute(assessments.HISTORY_SQL + " LIMIT 1", (owner,)).fetchone())
        # 말투는 추천 점수·서버 도구의 입력에서 분리한다. 매 요청 본인의 최신 선택만 읽는다.
        options = {"tone":accounts.tone(db,owner)} if build is chat.recommend else {}
    result = await build(data, latest["scores"] if latest else None, **options)
    sections = [name for name in ("options", "related", "discovery") if result.get(name)]
    if sections:
        with database(write=True) as db:
            if accounts.current_user(db, request)["id"] != owner:
                raise HTTPException(401, "회원 세션을 다시 확인해 주세요.")
            # 추가 코스도 같은 트랜잭션에서 소유자와 만료 시각을 묶어 기존 선택·안내 화면으로 보낸다.
            for name in sections:
                # 최초 순위를 제안 당시 붙인다. 이후 순위는 표시용이고 저장·수정은 항상 소유자와 ID로 구분한다.
                ranked = [{**course, "rank":course.get("rank",i)} for i,course in enumerate(result[name],1)]
                result[name] = plans.offer(db, owner, ranked)
    return result


@app.post("/api/daily")
def conversation(data: daily.Message, request: Request):
    # 여행 API나 쓰기 트랜잭션에 들어가지 않는다. 모델 대기 중 DB 연결을 점유하지 않는다.
    with database() as db:
        owner = accounts.settings_owner(db, request)
    answer = daily.respond(data)
    with database() as db:
        if accounts.settings_owner(db, request) != owner:
            raise HTTPException(401, "다시 로그인해 주세요.")
    return answer


@app.post("/api/travel/edit")
def amend_trip(data: trip_edit.Edit, request: Request):
    with database(write=bool(data.confirm)) as db:
        owner = accounts.settings_owner(db, request)
        result = trip_edit.handle(db, owner, data, defer_weather=True)
        # 여행 친구나 MBTI는 후보·토큰을 결정하지 않는다. 피로를 털어놓은 질문의 표현만 맞춘다.
        if data.chat and isinstance(result, dict) and result.get("ask") == "rest":
            trip_edit.rest_tone(result, accounts.tone(db, owner), data.lang)
    # 314의 예보 통신은 읽기 트랜잭션이 끝난 뒤에 실행해 다른 회원의 일정 저장을 막지 않는다.
    return result() if callable(result) else result


@app.post("/api/plans")
def choose_plan(data: plans.Selection, request: Request, response: Response):
    with database(write=True) as db:
        # 응답 본문과 과거 저장 기록은 그대로 두고 새로 만든 요청에만 표식을 보낸다.
        return plans.select(db, accounts.settings_owner(db, request), data, response.headers)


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


@app.post("/api/plans/{ident}/preview")
def preview_style(ident: str, data: plans.StyleChoice, request: Request):
    # 기존 읽기 전용 주소는 계속 지원한다. 실제 변경은 여행중 수정에서만 확정한다.
    with database() as db:
        return plans.preview(db, accounts.settings_owner(db, request), ident, data)


@app.post("/api/travel/options/{ident}/density")
def option_density(ident: str, data: plans.StyleChoice, request: Request):
    """선택하지 않은 코스도 같은 밀도 엔진을 거치며 여행을 만들지 않는다."""
    with database() as db:
        return plans.option_density(db, accounts.settings_owner(db, request), ident, data)


@app.patch("/api/plans/{ident}/progress")
def change_progress(ident: str, data: plans.ProgressChange, request: Request):
    with database(write=True) as db:
        return plans.advance(db, accounts.settings_owner(db, request), ident, data)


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


# [추가 개념] 공개 사진 원본만 별도 제공한다. 입력은 파일 내용의 SHA-256과 확장자다.
# 개인 경로나 URL을 받지 않으며 회원별 API와 달리 같은 사진만 브라우저가 재사용할 수 있다.
@app.get("/api/place-photos/{filename}")
def public_photo(filename: str):
    if not re.fullmatch(r"[0-9a-f]{64}\.(?:jpg|png)", filename):
        raise HTTPException(404, "등록되지 않은 사진이에요.")
    root = PROJECT / "data" / "cache" / "phase11-plus"
    image = root / filename
    if not image.is_file() or image.is_symlink() or image.resolve().parent != root.resolve():
        raise HTTPException(404, "사진을 찾지 못했어요.")
    return FileResponse(image, headers={"Cache-Control":"public, max-age=86400", "X-Content-Type-Options":"nosniff"})


# Vite 개발 중에는 프록시를 쓴다. 빌드가 있으면 같은 서버가 / 와 /assets 를 제공한다.
dist = PROJECT / "frontend" / "dist"
if (dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
