# [수업 기반] 01_Python/01_basic.py 121~128행의 try/finally, 02_module.py 1~20행의 모듈 사용.
# [PnJ 적용] .\229_present.ps1 로 기존 빌드를 실행한다. 소스를 고친 뒤에는 .\229_present.ps1 -Build 사용.
# -Demo 를 붙이면 매번 새 DB에 유리를 고른 합성 회원을 준비한다. 서버를 끄기 전까지 재로그인할 수 있다.
# 가입부터 직접 시연하고 저장한 여행을 다음 실행에도 보려면 -Demo 없이 실행한다.
# 전용 브라우저 창에서 http://127.0.0.1:8764/ 를 연다. Ctrl+C로 종료하고 같은 명령으로 다시 연다.
[CmdletBinding()]
param([switch]$Build, [switch]$Demo)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'PnJ 전용 Python을 찾을 수 없습니다.' }
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Build) {
        & npm.cmd --offline --prefix frontend run build
        if ($LASTEXITCODE -ne 0) { throw '화면 빌드에 실패했습니다. 실행을 중단합니다.' }
    }
    if (!(Test-Path -LiteralPath 'frontend\dist\index.html' -PathType Leaf)) {
        throw '화면 빌드가 없습니다. -Build 옵션으로 다시 실행하세요.'
    }
    # [추가 개념] 자식 Python 안에서만 시연 환경을 지정한다. 서버를 불러오기 전에 경로와 포트를 확인한다.
    $mode = if ($Demo) { 'demo' } else { 'normal' }
    $server = @'
from pathlib import Path
import os, secrets, socket, sys

root = Path.cwd().resolve()
demo = sys.argv[1] == 'demo'
name = 'rehearsal-' + secrets.token_hex(8) + '.sqlite3' if demo else 'presentation.sqlite3'
db = root / '.verification/phase12-6/deploy' / name
if db.resolve() != db or (db.exists() and (not db.is_file() or db.stat().st_nlink != 1)):
    raise SystemExit('시연 DB 경로나 연결을 확인하세요. 기존 DB로 전환하지 않습니다.')
with socket.socket() as probe:
    try:
        probe.bind(('127.0.0.1', 8764))
    except OSError:
        raise SystemExit('8764 포트를 열 수 없습니다. 기존 시연 창이 실행 중인지 확인하세요.')
db.parent.mkdir(parents=True, exist_ok=True)
os.environ.update(PNJ_DB_PATH=str(db), PNJ_ORIGINS='http://127.0.0.1:8764',
                  PNJ_COOKIE_SECURE='false', PNJ_WEATHER_ENABLED='0',
                  HF_HUB_OFFLINE='1', FASTMCP_ENV_FILE=os.devnull,
                  LANGSMITH_TRACING='false', LANGCHAIN_TRACING_V2='false')
from backend._001_database import database_path
if database_path() != db:
    raise SystemExit('시연 DB 격리를 확인하지 못했습니다.')

# 계정이 사라진 것으로 오해하지 않게, 실제 서버가 사용할 경로를 확인한 뒤 표시한다.
origin = os.environ['PNJ_ORIGINS']
mode = '매번 새 시연' if demo else '고정 발표'
print(f'[PnJ {mode}] 접속  {origin}/  |  API  {origin}/api')
print(f'회원·여행 계획 DB  {db}')
if demo:
    print('유리를 선택한 임시 회원이 자동 생성돼요. 이전 파일은 남지만 다음 실행 때는 새 DB를 사용해요.')
else:
    print('이 모드에서 직접 가입한 회원과 계획은 다음에도 -Demo 없이 실행하면 유지돼요.')
print('개발용 기본 DB와 분리돼요. 개발 창과 로그인 쿠키가 겹치지 않도록 별도 시크릿 창을 사용하세요.', flush=True)

def prepare_demo():
    # 013처럼 같은 프로세스에서 실제 가입·인증·검사 API를 호출한다. DB에 결과를 직접 넣지 않는다.
    from fastapi.testclient import TestClient
    from backend._004_main import app
    login = dict(email='demo-' + secrets.token_hex(3) + '@example.com', password=secrets.token_urlsafe(12))
    with TestClient(app, base_url=origin, headers={'Origin': origin}) as client:
        member = client.post('/api/register', json=dict(**login, password_confirm=login['password'],
            nickname='여행자', gender='other', age=30, country='KR', region='서울')).raise_for_status().json()
        client.headers['X-PnJ-Account'] = str(member['user']['id'])
        draft = member['draft']
        # 01_basic.py 69~83행의 딕셔너리와 리스트 컴프리헨션으로 014와 같은 순서의 응답을 만든다.
        items = client.get('/api/questionnaire').raise_for_status().json()['questions']
        answers = [dict(id=q['id'], value=(i * 3) % 5 + 1) for i, q in enumerate(items)]
        client.post('/api/assessments/{}/complete'.format(draft['id']), json=dict(
            version=draft['version'], revision=draft['revision'], position=35, answers=answers)).raise_for_status()
        client.patch('/api/me/avatar', json={'avatar_id': 'yuri'}).raise_for_status()
        client.post('/api/logout').raise_for_status()
    # 표준 출력이 파일로 연결돼도 비밀번호는 현재 콘솔 장치에만 표시한다.
    with open('CONOUT$', 'w', encoding='utf-8') as terminal:
        if not terminal.isatty():
            raise RuntimeError()
        print('이번 시연 이메일', login['email'], file=terminal)
        print('이번 시연 비밀번호', login['password'], file=terminal)

if demo:
    db.touch(exist_ok=False)
    try:
        prepare_demo()
    except Exception:
        raise SystemExit('시연 계정을 준비하지 못했습니다. PowerShell 콘솔과 테스트 의존성을 확인하세요.') from None

import uvicorn
uvicorn.run('backend._004_main:app', host='127.0.0.1', port=8764, access_log=False)
'@
    & $python -B -E -X utf8 -c $server $mode
    if ($LASTEXITCODE -ne 0) { throw '시연 서버가 종료됐습니다. 위 안내를 확인하세요.' }
}
finally {
    Pop-Location
}
