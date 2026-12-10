"""개발자 전용 루프백 HTTP 서버. 035 저장소의 문장·결정을 React 검수 도구와 주고받는다.
기존 004의 FastAPI 요청 모델과 수업 외의 로컬 Host/Origin·정적 파일 허용 목록을 사용한다.
"""
import argparse
from ipaddress import ip_address
from pathlib import Path
import subprocess
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field

from backend._015_intent import Contract
from ._035_review_store import ROOT, ReviewError, ReviewStore
from ._049_ai_experiment import SHARDS, overview, selection


class Decision(Contract):
    revision: int = Field(ge=0)
    source_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: Literal["draft", "approved", "excluded", "deferred"]
    gold: dict | None
    reviewer: str = Field(default="", max_length=100)
    note: str = Field(default="", max_length=3000)


class Cursor(Contract):
    queue: str
    index: int = Field(ge=0)


class Seal(Contract):
    reviewer: str = Field(min_length=1, max_length=100)


def create_app(root=ROOT, db_path=None, static_dir=None, port=8765):
    """회원 앱과 다른 프로세스·전용 DB를 사용한다. 테스트는 임시 원본·DB 경로를 주입한다."""
    store = ReviewStore(root, db_path)
    site = Path(static_dir or ROOT / ".verification/review-ui").resolve()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    local_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.middleware("http")
    async def local_only(request: Request, next_handler):
        host = request.headers.get("host", "").lower()
        try:
            local_peer = request.client is not None and ip_address(request.client.host).is_loopback
        except ValueError:
            local_peer = False
        if not local_peer or host not in local_hosts:
            return JSONResponse({"detail": "이 도구는 이 PC의 로컬 주소에서만 열 수 있습니다."}, status_code=403)
        origin = request.headers.get("origin")
        if (origin is not None or request.method not in {"GET", "HEAD"}) and origin != f"http://{host}":
            return JSONResponse({"detail": "검수 도구와 같은 주소에서 요청하세요."}, status_code=403)
        response = await next_handler(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        return response

    @app.exception_handler(ReviewError)
    async def review_error(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    @app.get("/api/review")
    def summary():
        return store.summary()

    @app.get("/api/review/codex")
    def codex_review():
        """사람 저장소와 Codex 판정의 유효한 조합을 읽는다. 과거 검수 자료만 있으면 빈 목록이다."""
        folder = store.root / "data/pnj"
        if not any((folder / name).is_file() for name in SHARDS):
            return {"counts": {}, "items": {}}
        try:
            return overview(selection(store.root, store.db_path))
        except ReviewError:
            raise
        except (ValueError, KeyError, OSError) as exc:
            raise ReviewError("Codex 검수 파일의 형식과 046–048 판본을 확인하세요.") from exc

    @app.post("/api/review/cursor")
    def cursor(body: Cursor):
        store.cursor(body.queue, body.index)
        return {"queue": body.queue, "index": body.index}

    @app.post("/api/review/seal")
    def seal(body: Seal):
        return store.seal_final(body.reviewer)

    @app.get("/api/review/{queue}/{index}")
    def item(queue: str, index: int):
        return store.get_item(queue, index)

    @app.put("/api/review/{queue}/{index}")
    def save(queue: str, index: int, body: Decision):
        return store.save(queue, index, **body.model_dump())

    @app.get("/")
    def home():
        return asset("index.html")

    @app.get("/{name:path}")
    def asset(name: str):
        if name not in {"index.html", "assets/review.js", "assets/review.css"}:
            raise ReviewError("검수 화면의 파일을 찾을 수 없습니다.", 404)
        path = (site / name).resolve()
        if not path.is_relative_to(site) or not path.is_file():
            raise ReviewError("검수 UI가 빌드되지 않았습니다. 039 빌드 명령을 확인하세요.", 404)
        return FileResponse(path)

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--root", type=Path, default=ROOT, help="검수 원본 프로젝트. 기본은 현재 PnJ")
    parser.add_argument("--db", type=Path, help="별도 검수 SQLite 파일. 테스트 격리용")
    parser.add_argument("--static-dir", type=Path, help="이미 빌드한 검수 UI 폴더 사용")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("포트는 1–65535 중 하나여야 합니다.")
    if args.static_dir is None:
        subprocess.run(["node", str(ROOT / "frontend/review/039_build.mjs")], cwd=ROOT, check=True)
    import uvicorn
    uvicorn.run(create_app(args.root, args.db, args.static_dir, args.port),
                host="127.0.0.1", port=args.port, proxy_headers=False, access_log=False)
