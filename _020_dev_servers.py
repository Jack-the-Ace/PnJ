"""개발 서버 실행·종료. 입력은 포트와 명령, 출력은 접속 주소·로그·소유 프로세스 상태다.
수업 외 Windows 개발 도구. Job Object에 감독 프로세스를 먼저 넣어 모든 자식의 소유권을 보장한다.
[수업 기반] 01_Python/02_module.py 1~20행처럼 001의 경로 함수를 가져와 안내에도 사용한다.
"""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
RUN = ROOT / ".dev-run"
STATE = RUN / "owner.json"
JOB = "Local\\PnJ-dev-" + hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()
kernel = ct.WinDLL("kernel32", use_last_error=True)


def win(name, result, *args):
    function = getattr(kernel, name)
    function.argtypes, function.restype = args, result
    return function


H, DWORD = wt.HANDLE, wt.DWORD
create_job = win("CreateJobObjectW", H, H, wt.LPCWSTR)
open_job = win("OpenJobObjectW", H, DWORD, wt.BOOL, wt.LPCWSTR)
assign = win("AssignProcessToJobObject", wt.BOOL, H, H)
set_job = win("SetInformationJobObject", wt.BOOL, H, ct.c_int, H, DWORD)
open_process = win("OpenProcess", H, DWORD, wt.BOOL, DWORD)
in_job = win("IsProcessInJob", wt.BOOL, H, H, ct.POINTER(wt.BOOL))
terminate = win("TerminateJobObject", wt.BOOL, H, wt.UINT)
close = win("CloseHandle", wt.BOOL, H)


class BasicLimits(ct.Structure):
    _fields_ = [("times", ct.c_longlong * 2), ("flags", DWORD),
                ("working_set", ct.c_size_t * 2), ("active", DWORD),
                ("affinity", ct.c_size_t), ("priority", DWORD), ("scheduling", DWORD)]


class ExtendedLimits(ct.Structure):
    _fields_ = [("basic", BasicLimits), ("io", ct.c_ulonglong * 6), ("memory", ct.c_size_t * 4)]


def check(value):
    if not value:
        raise ct.WinError(ct.get_last_error())
    return value


def stop():
    """PID를 열린 프로세스 핸들로 고정한 뒤 실제 프로젝트 Job 소속일 때만 그룹 전체를 종료한다."""
    job = open_job(0x0004 | 0x0008, False, JOB)  # QUERY | TERMINATE
    if not job:
        if ct.get_last_error() == 2:
            print("실행 중인 PnJ 개발 서버가 없습니다.")
            return
        raise ct.WinError(ct.get_last_error())
    try:
        owner = json.loads(STATE.read_text(encoding="utf-8"))
        process = check(open_process(0x1000, False, owner["pid"]))
        try:
            member = wt.BOOL()
            check(in_job(process, job, ct.byref(member)))
            if not member.value:
                raise RuntimeError("PID가 이 프로젝트 Job에 속하지 않아 종료를 중단했습니다.")
            check(terminate(job, 0))
        finally:
            close(process)
    finally:
        close(job)
    print("PnJ 개발 서버와 자식 프로세스를 종료했습니다.")


def worker(api_port, web_port, token):
    """한 checkout에 한 감독자만 존재한다. 감독자가 비정상 종료돼도 자식은 함께 종료된다."""
    job = check(create_job(None, JOB))
    if ct.get_last_error() == 183:
        raise RuntimeError("이 프로젝트의 개발 서버가 이미 실행 중입니다. 먼저 .\\stop.ps1을 실행하세요.")
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    check(set_job(job, 9, ct.byref(limits), ct.sizeof(limits)))
    check(assign(job, H(-1)))
    state = {"pid": os.getpid(), "token": token, "ready": False}

    def publish():
        tmp = RUN / (token + ".tmp")
        tmp.write_text(json.dumps(state), encoding="utf-8")
        os.replace(tmp, STATE)

    publish()
    if api_port == web_port:
        raise ValueError("두 서버의 포트는 달라야 합니다.")
    for port in (api_port, web_port):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise RuntimeError(f"포트 {port} 사용 불가. -BackendPort / -FrontendPort로 변경하세요.") from error

    api = f"http://127.0.0.1:{api_port}"
    web = f"http://127.0.0.1:{web_port}"
    origins = os.environ.get("PNJ_ORIGINS", "")
    env = dict(os.environ, PNJ_API_TARGET=api, PNJ_ORIGINS=",".join(filter(None, (origins, web))))
    npm = shutil.which("npm.cmd")
    if not npm or not (ROOT / "frontend/node_modules/.bin/vite.cmd").is_file():
        raise RuntimeError("Node/npm 및 frontend 의존성을 README에 따라 설치하세요.")
    services = [
        ("backend", ROOT, [sys.executable, __file__, "uvicorn", "backend._004_main:app", "--reload",
                           "--reload-dir", "backend", "--host", "127.0.0.1", "--port", str(api_port)]),
        ("frontend", ROOT / "frontend", [npm, "run", "dev", "--", "--host", "127.0.0.1",
                                          "--port", str(web_port), "--strictPort"]),
    ]
    processes = []
    for name, cwd, command in services:
        with (RUN / (name + ".log")).open("wb") as log:
            processes.append(subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=log,
                                               creationflags=subprocess.CREATE_NO_WINDOW))

    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 45
    while all(p.poll() is None for p in processes):
        if not state["ready"]:
            try:
                def read(url):
                    with opener.open(url, timeout=1) as response:
                        return response.read()
                direct = json.loads(read(api + "/api/questionnaire"))
                if (len(direct["questions"]) == 36 and direct == json.loads(read(web + "/api/questionnaire"))
                        and b"/@vite/client" in read(web + "/")):
                    state.update(ready=True, api=api, web=web)
                    publish()
            except (OSError, ValueError):
                pass
            if time.monotonic() > deadline and not state["ready"]:
                raise RuntimeError("서버 준비 시간 초과. backend.log 및 frontend.log를 확인하세요.")
        time.sleep(0.3 if not state["ready"] else 1)
    raise RuntimeError("서버가 종료되었습니다. backend.log 및 frontend.log를 확인하세요.")


def start(api_port, web_port):
    from backend._001_database import database_path

    # 서버는 프로젝트 루트에서 기동한다. PNJ_DB_PATH가 상대경로여도 같은 기준으로 표시한다.
    db = (ROOT / database_path()).resolve()
    print(f"[PnJ 개발] 회원·여행 계획 DB  {db}")
    print("직접 가입한 회원과 계획은 같은 DB로 다시 시작하면 유지돼요. 기본 설정에서는 발표용 DB와 분리돼요.")
    print("발표도 함께 실행한다면 로그인 쿠키가 겹치지 않도록 별도 시크릿 창을 사용하세요.")
    RUN.mkdir(exist_ok=True)
    token = uuid4().hex
    log_path = RUN / ("launch-" + token + ".log")
    with log_path.open("wb") as log:
        task = subprocess.Popen([sys.executable, __file__, "worker", str(api_port), str(web_port), token],
                                cwd=ROOT, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW,
                                env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    while task.poll() is None:
        if STATE.exists():
            state = json.loads(STATE.read_text(encoding="utf-8"))
            if state["token"] == token and state["ready"]:
                print(f"접속  {state['web']}/  |  API  {state['web']}/api -> {state['api']}/api")
                print(f"Logs: {RUN / 'frontend.log'}  |  {RUN / 'backend.log'}")
                return
        time.sleep(0.2)
    raise RuntimeError(log_path.read_text(encoding="utf-8").strip())


def run_uvicorn():
    """Uvicorn 0.38의 Windows 콘솔 신호 대신 자신이 생성한 작업자 핸들만 교체한다."""
    from uvicorn._subprocess import get_subprocess
    from uvicorn.main import main
    from uvicorn.supervisors.basereload import BaseReload

    def restart(reloader):
        reloader.process.terminate()
        reloader.process.join()
        reloader.process = get_subprocess(config=reloader.config, target=reloader.target,
                                          sockets=reloader.sockets)
        reloader.process.start()

    # 이 개발 프로세스에만 적용한다. 파일 감지와 리슨 소켓 관리는 Uvicorn이 그대로 맡는다.
    BaseReload.restart = restart
    main(args=sys.argv[2:], prog_name="uvicorn")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "uvicorn":
            run_uvicorn()
        elif sys.argv[1] == "stop":
            stop()
        elif sys.argv[1] == "worker":
            worker(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
        else:
            start(int(sys.argv[2]), int(sys.argv[3]))
    except Exception as error:
        sys.exit(str(error))
