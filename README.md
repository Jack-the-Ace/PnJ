# PnJ · 서울 여행 수첩

## [2차 04 · 연구 결과와 서비스 적용](MD모음_PHASE/PHASE_SECOND.md)

기존 실행은 `.\start.ps1`이다. 320의 분류·정정 처리만 개선했고 추천과 일상대화의 모델은 유지했다. 웹앱은 04차 학습 폴더나 GPU 연구 환경 없이도 실행할 수 있다. 로컬 생성은 기존 Ollama의 `qwen3.5:4b`를 쓴다. 이번 4B 어댑터와 추천용 분류 계수는 격리 시험 전용이다.

[검증 결과](.verification/second-04/결과보고서.md) · [새 PC에서 재현](.verification/second-04/재현.md) · [보존할 파일](.verification/second-04/백업파일.csv). 복습은 320·356 → 352 → 347·348·354 → 355·362·363 → 351·353·358 순으로 권한다.

## 2차 개발 · 일상대화

03차는 같은 탭 안의 유효 사건을 최대 32개까지 사용한다. Ollama 요청은 4,096토큰, 응답은 최대 96토큰이다. 설정을 이전 범위로 돌리려면 시작 전 PowerShell에서 각각 `$env:PNJ_DAILY_ACTS='legacy'`, `$env:PNJ_DAILY_WINDOW='8'`, `$env:PNJ_DAILY_CONTEXT='1536'`을 지정한다. 새 분류기 파일이 없으면 318로 돌아간다. 1.7B·4B 학습 어댑터는 연구 전용이다. [실험 재현과 다른 PC로 옮기는 법](.verification/second-03/재현.md)을 참조한다.

프로젝트 루트 PowerShell에서 기존 `.\start.ps1`로 실행한다. 로그인하고 추천 결과 또는 저장한 여행을 열면 **여행중 수정 → 일상대화** 순으로 버튼이 보인다. 여행과 개인 설정은 이 대화에서 바뀌지 않는다. 여행 편집 요청을 작성했다면 별도 버튼으로 복사하고, 편집창에서 직접 전송하고 변경을 확인한다. 대화창을 닫아도 같은 탭에서 이어진다. 새 대화로 지울 수 있다. 새로고침과 로그아웃 때는 초기화한다.

- 기본 경로는 프로젝트의 Python 가상환경과 319·320이다. 설치된 패키지 외에 앱을 실행하기 위한 별도의 훈련 도구는 없다. 기본 329의 `data/models/daily/acts-03.json`, 대체 318의 `data/models/daily/acts.json`과 기존 278의 `data/models/companion_followup/topic.json`은 로컬 선택 자료다. Git에 포함되지 않는 파일은 PC 이동 시 따로 확인한다.
- 이 PC의 Ollama 0.40.25가 127.0.0.1 포트 11434에서 실행 중이고 `qwen3.5:4b`의 등록 지문이 d8b0f5e9760c로 시작하면 일반 대화에 한해 이용한다. 로컬에 이미 있는 모델만 사용한다. 호출이 느리거나 실패하면 짧은 답과 다시 시도가 나온다. GPU, 모델, 엔진이 없으면 규칙과 가용 분류기로 진행한다. 모델이나 원본 대화는 공개 파일 목록과 프런트 빌드에 넣지 않는다.
- 실행 전에 PowerShell에서 `$env:PNJ_DAILY_MODEL='off'`로 로컬 생성을, `$env:PNJ_DAILY_ACTS='off'`로 새 분류기를 끌 수 있다. 기존 주제 분류기는 `$env:PNJ_TOPIC_MODEL='off'`로 끈다. 환경변수를 바꾼 뒤 내 서버를 다시 시작한다. 다른 앱과 사용 중인 서버는 유지한다.
- [조사·모델·재현 절차](MD모음_PHASE/PHASE_SECOND.md)

## [프로젝트 마무리 09](MD모음_PHASE/PHASE12.md#프로젝트-마무리-09)

PnJ는 08차 기능과 디자인으로 개발을 마감했다. 실행 방법은 기존 `./start.ps1` 그대로다. 09차에는 별도 사본에서 `PNJ_DB_PATH`를 전용 경로로 지정하고 `./start.ps1 -BackendPort 8191 -FrontendPort 5191 -NoBrowser`로 두 번 기동했다. 해당 사본에서만 `./stop.ps1`로 종료했다. [검증 범위](IMPLEMENTATION_STATUS.md)와 [.verification/finish-09의 검토표](.verification/finish-09/파일별검토.csv)를 참조한다.

## [프로젝트 마무리 08](MD모음_PHASE/PHASE12.md#프로젝트-마무리-08)

어느 날을 보고 있어도 ‘여행중 수정’이나 ‘대화하기’에서 기존 호텔 이름을 말할 수 있다. ‘이 호텔로 수정하기’로 제안을 확인하고 ‘여행코스 수정하기’로 반영한다. 선택 전 코스는 미리보기에만 적용된다. 예약은 별도로 확인한다.

복습은 264의 대상 구분 → 263의 시간 검산 → 260의 확정 → 261·070의 복귀 순이다. 로컬 회귀는 frontend에서 PowerShell로 `$env:PNJ_CHECK_APP='finish-08'` 설정 후 `node tests/014_flow.mjs --finish07 --finish08 --cache-check`를 실행한다. 이번 검증의 원문 자료와 사진 캐시가 필요하다. 제품 빌드는 빌드 후 `--built`를 더한다. 실사용 계정·DB를 쓰지 않는다.

## [프로젝트 마무리 07](MD모음_PHASE/PHASE12.md#프로젝트-마무리-07)

서울 코스는 조건이 맞는 안부터 보여 주고 부족한 순위에 실제 장소로 구성한 대안을 표시한다. 첫 상세와 새 코스 선택은 P&J다. 기존 여행은 확정했던 상태로 열린다. 추천 이유에서 활동 근거와 미확인 조건을 확인할 수 있다.

`frontend`에서 `npm run lint`, `npm run build` 후 PowerShell에서 `$env:PNJ_CHECK_APP='finish-07'`을 지정하고 `node tests/014_flow.mjs --finish07 --cache-check`를 실행한다. 제품 검사는 `--built`를 더한다. 한 번에 하나씩 `--stay07`, `--zero07`, `--reserve07`(MCP 장애 모사), `--legacy07`, `--replace07`, `--group07`, `--network07`을 선택할 수 있다. 여섯 방향은 `node tests/014_flow.mjs --course-fix --matrix --cache-check`로 검사한다. 02차의 격리 입력 JSON이 필요하다. 검사 후 `Remove-Item Env:PNJ_CHECK_APP`으로 현재 터미널의 검사 경로만 해제한다.

## [프로젝트 마무리 06](MD모음_PHASE/PHASE12.md#프로젝트-마무리-06)

민의 기분 입력은 지정한 기본 사진으로 시작한다. 전송하면 해당 답변과 실제 추천 진행에 맞추어 친구가 반응한다. 동작 줄이기를 켜면 해당 상태의 정지 컷을 본다. 저장한 여행의 날짜를 고르면 그날의 안내로 전환한다.

`frontend`에서 `npm run lint`, `npm run build` 후 PowerShell에서 `$env:PNJ_CHECK_APP='finish-06'`을 설정한다. `node tests/014_flow.mjs --motion06 --cache-check`로 격리 검증하며 제품 빌드는 `--built`를 추가한다. 별도 실행으로 `node tests/014_flow.mjs --finish --mood-day --survey-recovery --cache-check`와 `node tests/014_flow.mjs --overview`도 확인한다. 수정 전 빌드가 같은 검증 폴더의 initial-build에 있는 경우에만 제품 기분 검사에 `--mood-pair --portrait-pair`를 더한다. 211의 장면과 212·279의 표시 순서를 읽고 311의 motions.json에서 실제 시각을 대조한다.

## [프로젝트 마무리 05](MD모음_PHASE/PHASE12.md#프로젝트-마무리-05)

성향 결과에서 특성 이름을 누르면 개별 설명을, **검사 정보**에서는 채점판을 확인할 수 있다. 저장한 여행의 **방문 순서**를 펼치면 요약을 볼 수 있다. 관리자 화면을 열 수 없을 때 **이전 화면**으로 돌아오면 작성 중인 입력이 유지된다.

`frontend`에서 `npm run lint`, `npm run build` 후 PowerShell의 `$env:PNJ_CHECK_APP='finish-05'`를 설정한다. `node tests/014_flow.mjs --finish --cache-check --mood-day`와 `node tests/014_flow.mjs --overview`로 개발판을 검사한다. 각각 `--built`를 더하면 제품 빌드다. `--finish --built --survey-recovery --cache-check`는 설문 장애도 재현한다. 보존한 이전 빌드가 있을 때만 `--finish --built --day-before --cache-check`로 비교한다. [화면 비교](.verification/finish-05/화면비교.html)

## [프로젝트 마무리 04](MD모음_PHASE/PHASE12.md#프로젝트-마무리-04)

**나를 위한 서울 여행 → 기분**에서 여행 친구 뒤의 서울 수채화를 볼 수 있다. 폴더 구조와 프로그램 구조 상세에서 Seoul 배경의 용도를 확인한다.

프런트엔드 폴더에서 `$env:PNJ_CHECK_APP='mood-04'` 설정 후 `node tests/014_flow.mjs --mood-day --cache-check`로 개발판, 같은 명령에 `--built`를 붙여 최신 빌드를 검사한다. 수정 전 제품 사본인 `.verification/mood-04/app/initial-build`가 있을 때만 제품 검사에 `--mood-pair`를 더해 동일 계정의 전후 화면을 비교한다. 관리자 검사는 `node tests/014_flow.mjs --overview`와 `--overview --built`를 사용한다. [실측 비교](.verification/mood-04/화면비교.html)

## [프로젝트 마무리 03](MD모음_PHASE/PHASE12.md#프로젝트-마무리-03)

푸터 **관리자 페이지** 또는 `/#admin`에서 시스템 아키텍처 → 폴더 구조 → 구현·DB·배포 현황 → 검증 기록·한계 → 프로그램 구조 상세를 연다. 첫 두 탭은 전체 그림을 먼저 보여 준다. **구조도 확대** 후 터치나 방향키로 이동하고 Esc 또는 **원래 크기**로 돌아간다. 5번은 파일 선택과 키보드 탐색을 지원한다. 공개 경로의 역할을 알려주며 파일 내용은 열지 않는다.

검사 명령은 아래 자료 갱신 절차를 따른다. 014의 `PNJ_CHECK_APP=admin-overview`는 관리자 결과를 이번 폴더의 app으로, `admin-03`은 일정 회귀를 regression/app으로 보낸다. 307은 regression/input에 검증용 01_stay_cases.json 사본을 준비하고 02차의 세 옵션을 각각 사용한다. 매번 새 결과명을 쓰고 실제 검사 시점과 소스가 일치할 때만 등록한다. 과거 증빙은 재사용하지 않는다.


## [프로젝트 마무리 02](MD모음_PHASE/PHASE12.md#프로젝트-마무리-02)

추천 비교에서 **일정 보기 · 수정**을 열고 원하는 일차와 P / P&J / J를 고른다. **여행중 수정**과 **대화하기**는 같은 여행의 대화다. 추천안에 반영한 임시 변경은 **이 여행 저장**에서 처음 저장된다. 저장 여행은 제안을 보고 **변경 저장**을 눌러야 바뀐다. 화면에서 밀도만 바꿨다면 재접속할 때 마지막 명시적 저장 또는 진행 기록 기준으로 열린다.

아래 자료 갱신 절차에 이어 `frontend`에서 `$env:PNJ_CHECK_APP='course-fix'`, `node tests/014_flow.mjs --modes --course-fix --built`를 실행한다. 추가 옵션 `--matrix`, `--amend`, `--confirm`은 각각 따로 실행한다. 307에는 이번 검증 폴더의 `input/01_stay_cases.json`이 필요하다. `--course-before`는 보존한 격리 사본이 있을 때만 사용한다. 원본 DB를 시험 경로로 지정하지 않는다.

## [프로젝트 마무리](MD모음_PHASE/PHASE12.md#프로젝트-마무리)

### 실행과 확인

평소처럼 `.\start.ps1`로 연 앱에서 푸터 오른쪽 **관리자 페이지**를 누른다. 기본 주소는 `http://127.0.0.1:5173/#admin`이다. 별도로 실행하는 빌드본은 현재 PnJ 주소에 `/#admin`을 붙인다. 로그인 없이도 같은 요약을 보며, 공개 파일 계층과 역할, 검사 상태를 읽는다. 새로고침하면 공개 화면만 다시 열고 수첩의 원문은 복원하지 않는다. 진행 중인 작업으로 돌아갈 때는 ‘이전 화면’을 쓴다.

### 자료 갱신

1. 개발 서버는 299가 허용한 모듈과 증빙의 변경을 감시해 메모리의 요약을 교체한다. `node frontend/299_public_summary.mjs review`로 검토 대상 경로를 **내부에서만** 다시 모은다. 새 경로는 역할과 민감 여부를 검토한 뒤에만 허용 규칙에 넣는다. `node frontend/299_public_summary.mjs status`로 현재 판정을 확인한다.
2. 검증 후 결과를 `.verification/admin-03/`의 새 이름으로 남긴다. 예를 들어 프로젝트 루트에서 다음과 같이 실행한다. 두 pytest는 PnJ 전용 환경, 연구 환경의 순서다. 014는 임시 포트와 새 DB를 사용한다. 303의 Windows 접합점 시험은 생성 권한이 필요하다.

```powershell
$dir = '.verification/admin-03'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
.\.venv\Scripts\python.exe -B -X utf8 -m pytest tests -q *> "$dir/server-next.txt"
python -B -X utf8 -m pytest research -q *> "$dir/research-next.txt"
$env:PNJ_CHECK_APP = 'admin-overview'
Push-Location frontend
npm.cmd run lint *> "../$dir/lint-next.txt"
npm.cmd run build *> "../$dir/bundle-next.txt"
node tests/303_public_summary.mjs
node tests/014_flow.mjs --overview
node tests/014_flow.mjs --overview --built
Pop-Location
node frontend/299_public_summary.mjs record tests=server-next.txt research=research-next.txt lint=lint-next.txt build=bundle-next.txt
```

3. 014의 성공 로그 끝에서 이번 실행 폴더를 찾는다. 아래 `browser-RUN`을 실제 값으로 바꾼다. 나머지 검사는 별도 근거 JSON의 `checks`에 일치하는 검사명과 판정이 있어야 한다. 실제 실행·대조한 기록만 등록한다. 결과가 없는 항목은 등록하지 않는다.

```powershell
node frontend/299_public_summary.mjs record frontend=app/browser-RUN/overview.json browser=app/browser-RUN/overview.json
node frontend/299_public_summary.mjs status
npm.cmd --prefix frontend run build
```

4. 결과 시각이 관련 소스 변경보다 앞서면 등록되지 않는다. 등록 후 다른 빌드에서 증빙이나 소스가 달라지거나 30일이 지나면 갱신을 요청한다. 검사 실패 로그도 해당 검사에 등록하고 실패 표시를 확인한다. 원본 증빙 위에 새 로그를 쓰지 않는다. 배포용 정적 요약은 새 빌드 반영 전에는 바뀌지 않는다.
5. 현재 로컬 빌드는 FastAPI가 React 정적 파일과 API를 한 출처에서 제공한다. 컨테이너 정의는 별도로 있다. 웹 빌드 단계에는 프런트만 있으므로 이때는 해당 역할만 집계한다. 서버와 DB, 관광 조회, 화면, 자동 검사, 공개 경계, 대상 설정·비밀 분리, 패키징 재기동, 영속 저장소 복구까지 13개 근거를 모두 확인해야 배포 준비를 통과한다. 대상이 정해지기 전에는 보류한다. 실제 배포 여부는 별도 증빙이 필요하다.

## [아바타와 다일 숙박](MD모음_PHASE/PHASE12.md#아바타와-다일-숙박)

두세 날 여행은 숙소 이름을 비워도 주변 숙소를 함께 찾아요. 둘째 밤이 모호하면 우선 코스를 보면서 같은 호텔·다른 호텔·장소 먼저 중 하나를 선택할 수 있어요. ‘메뉴 확인 필요’는 그 식당의 메뉴를 확인하지 못했다는 뜻이에요. 객실 예약은 별도로 확인해 주세요.

개발자는 211 → 296·073 → 241 → 074·070 순으로 확인한다. 루트에서 `.\.venv\Scripts\python.exe -B -m pytest tests/_297_test_stay_scope.py -q`를 실행한다. 298은 로컬 검증 폴더의 입력이 있어야 한다. `frontend`에서 `$env:PNJ_CHECK_APP='avatar-stay'` 설정 후 `npm.cmd run build`, `node tests/014_flow.mjs --modes --built --avatar-stay`로 확인한다. 표정 검사는 마지막 명령에 `--portraits`를 추가한다.

## [서울 루프톱의 낮](MD모음_PHASE/PHASE12.md#서울-루프톱의-낮)

**친구 변경**을 열고 오른쪽 위에서 **낮** 또는 **밤**을 누르세요. 친구를 바꿔도 배경은 유지되고 창을 다시 열면 낮으로 시작해요. 야경을 불러오지 못하면 같은 창에서 **밤**을 다시 눌러 주세요. 배경을 바꿔도 회원 정보는 바뀌지 않아요.

새 낮 원경을 읽지 못하면 이전 수채화로 한 번 복구한다. [같은 좌석의 전후 비교](.verification/seoul-rooftop-day/화면비교.html)에서 무대, 전체 화면, 남산타워, 바닥을 볼 수 있다.

격리 브라우저 검사 예시

```powershell
Set-Location frontend
$env:PNJ_CHECK_APP='seoul-rooftop-day'
npm.cmd run lint
npm.cmd run build
node tests/014_flow.mjs --modes --day-scene --roof-check
node tests/014_flow.mjs --modes --built --day-scene --roof-check
node tests/014_flow.mjs --modes --built --roof-grid
node tests/014_flow.mjs --modes --built --roof-grid --roof-seats
node tests/014_flow.mjs --modes --built --day-zoom
Remove-Item Env:PNJ_CHECK_APP
Set-Location ..
```

014는 매번 격리 DB와 새 검증 폴더를 만든다. 이전 빌드가 `.verification/seoul-rooftop-day/initial-build`에 준비된 경우에만 위 두 `--roof-grid` 명령에 `--day-before`를 추가해 기준을 얻는다. 294·295는 Windows PowerShell 7, WPF의 WebP 코덱, System.Drawing과 PnJ 가상환경의 NumPy를 사용한다. 루트에서 이번 결과를 다시 계산하는 예다. 새 자료는 경로를 바꾸고, 좌석 순회는 양쪽 모두 seats.json을 쓴다.

```powershell
$work = '.verification/seoul-rooftop-day'
$previous = "$work/browser-mPv3fm/grid.json"
$current = "$work/browser-yod9ie/grid.json"
$tag = 'repeat-' + (Get-Date -Format yyyyMMdd-HHmmss)
.\.venv\Scripts\python.exe -B -X utf8 frontend/tests/_294_rooftop_review.py $current --baseline $previous --tag $tag
.\.venv\Scripts\python.exe -B -X utf8 frontend/tests/_295_rooftop_diff.py $previous $current $tag
```

복습은 212 미리보기 → 292 원경 실패 처리 → 291 광원·줄눈 → 290 조작 → 293~295 실측 순이다. [야경 도입 기록](MD모음_PHASE/PHASE12.md#서울-루프톱)

## [서울의 낮](MD모음_PHASE/PHASE12.md#서울의-낮)

**친구 변경**에서 명단이나 인물을 눌러 미리 보세요. **이 친구와 함께하기**를 눌러야 저장돼요. **기본으로 돌아가기**를 누른 뒤에도 취소할 수 있어요. **대화하기**와 **여행중 수정**은 같은 여행의 대화와 초안을 이어 가요. “첫날 저녁 식사 전에 카페 한 곳 넣어 줘”, “그날 식사 끝나고로 옮길까 해”처럼 바꾸고 싶은 부분만 말해 보세요. **동선과 시간**을 열어 비교하고 **변경 저장**에서 확정해요.

검증은 프로젝트의 기존 가상환경과 프런트 의존성이 설치된 PC에서 실행한다. 014는 매번 새 검증 폴더에 전용 서버와 회원 DB를 만들고 종료한다.

```powershell
Set-Location frontend
$env:PNJ_CHECK_APP='seoul-day'
npm.cmd run lint
npm.cmd run build
node tests/014_flow.mjs --modes --built --day-audit --day-scene
node tests/014_flow.mjs --modes --built --day-audit --companion --unified --day-sweep
node tests/014_flow.mjs --built --day-audit --cozy --compare-nav --survey-recovery
Remove-Item Env:PNJ_CHECK_APP
Set-Location ..
```

이전 화면이 필요할 때만 보존한 `.verification/seoul-day/initial-build/`와 `--day-before`를 함께 쓴다. 이 옵션은 화면만 이전 판본으로 바꾼다. 복습은 212 → 291 → 261 → 264·285 → 288·290 순서다.

## [여행 대화 통합](MD모음_PHASE/PHASE12.md#여행-대화-통합)

친구 옆 **대화하기**와 바로가기의 **여행중 수정**은 한 대화창을 열어요. 홈에서는 **새 코스 짜기**와 **저장 여행 열기**로 시작해요. 저장한 여행에서 원하는 날을 보고 “지금 코스는 다 가고 카페도 한 곳 더 들를 수 있어?”라고 물어보세요. 창을 닫고 다른 버튼을 눌러도 작성 중인 글과 제안이 남아요. **새 대화**는 이 창의 임시 기록을 지워요. 새로고침·화면 이탈·친구 변경 때도 대화 원문은 보관하지 않아요.

제안의 동선과 시간을 펴서 확인하고 **변경 저장**을 눌러야 저장 여행이 바뀝니다. 비교 화면에서 추천안을 지정해 임시 반영해도 실제 코스 선택 전에는 저장되지 않아요. 저장 중 답변을 잃으면 먼저 최신 일정과 대조해요. 다른 탭에서 먼저 저장했다면 **최신 일정 불러오기**로 내용을 확인하고 다시 요청해 주세요. 초안은 남아요. 성향검사는 저장 확인이 안 된 문항만 다시 선택하고, 홈에서 이어가기로 마지막 저장 위치를 확인하세요.

기존 `start.ps1`을 사용합니다. 독립 수다·게임은 종료했습니다. 267·283과 이전 학습 자료는 연구 이력입니다. 285의 선택형 WoS 분류기는 기본 꺼짐이며 로컬 비교 때만 서버 시작 전 `$env:PNJ_TOPIC_MODEL='on'`과 `data/models/companion_followup/topic.json`을 사용합니다. 생성 모델과 외부 데이터셋은 필수 실행 조건이 아닙니다. [이전 자료와 실험](.verification/cozy-companion-followup/ml/자료와실험.md) · [과거 대화 평가](.verification/cozy-companion-followup/eval/비교안내.txt)

격리 회귀에는 프로젝트 전용 의존성을 사용하세요. 014가 매번 별도 포트와 DB를 준비합니다. 날짜를 고정한 비교와 실제 영업 확인은 다릅니다.

```powershell
$env:PNJ_CHECK_APP='travel-chat-unified'
$env:PNJ_DB_PATH=Join-Path (Get-Location) '.verification/travel-chat-unified/pytest-local.sqlite3'
.\.venv\Scripts\python.exe -X utf8 -m pytest tests -q
python -X utf8 -m pytest research -q
Set-Location frontend
npm.cmd run lint
npm.cmd run build
node tests/014_flow.mjs --modes --companion --unified --built
node tests/014_flow.mjs --modes --companion --tabs --built
node tests/014_flow.mjs --modes --companion --options --built
node tests/014_flow.mjs --modes --companion --matrix --built
node tests/014_flow.mjs --modes --companion --saved-matrix --built
node tests/014_flow.mjs --modes --companion --precise --save-only --built
node tests/014_flow.mjs --modes --companion --companion-fixture --built
node tests/014_flow.mjs --modes --edit-chat --built
node tests/014_flow.mjs --survey-recovery --built
node tests/014_flow.mjs --compare-nav
```

이전 [Cozy Companion](MD모음_PHASE/PHASE12.md#cozy-companion)과 [후속](MD모음_PHASE/PHASE12.md#cozy-companion-후속)은 당시의 실험과 운영 기록입니다.

## [Cozy Mode 2차](MD모음_PHASE/PHASE12.md#cozy-mode-2차) · 여행중 수정

비교할 때는 장소 이름을 눌러 사진과 방문 시간을 확인해요. 코스를 고르면 방문 정보와 동선 약도가 펼쳐져요. ‘말씀하신 조건’은 필요할 때 직접 열어 보세요.

## [Cozy Chat](MD모음_PHASE/PHASE12.md#cozy-chat)

PC 왼쪽이나 모바일 하단의 **여행중 수정**을 누르면 지금 선택한 친구와 바로 이야기할 수 있어요. “사진 있는 호텔 보여 줘”라고 말한 뒤 카드의 **이 호텔로 변경안 보기**를 누르거나 “두 번째 호텔로 해줘”라고 해 보세요. “둘째 날 점심까지 다녀왔어. 오후 산책 대신 카페 가고 싶어”처럼 일정을 말해도 돼요. 전후 차이와 날짜별 동선을 확인한 뒤 **변경 저장**을 눌러야 저장한 여행이 바뀌어요. 비교 중에는 **이 추천안에 반영**하고 **이 코스 선택**에서 저장해요. 대화는 창을 닫을 때 사라져요.

[화면과 검증 결과](.verification/cozy-chat/index.html) · [이전 화면 기록](.verification/cozy-v2/index.html)

개발 검사는 `frontend`에서 아래 순서로 실행합니다. 014가 매번 별도 DB와 서버를 만들고 종료합니다. 기존 앱에 연결하지 않습니다.

```powershell
$env:PNJ_CHECK_APP='cozy-chat'
npm.cmd run build
node tests/014_flow.mjs --modes --edit-chat --built
node tests/014_flow.mjs --compare-nav --cozy --built
```

루트에서 `.\.venv\Scripts\python.exe -m pytest tests/_262_test_trip_edit.py tests/_265_test_edit_dialog.py -q`로 서버 회귀를 확인합니다. 로컬 사진의 표시에는 180 등록부와 기존 `data/cache/phase11-plus` 원본 묶음이 필요합니다.

## [첫 화면에서 저장한 여행까지](MD모음_PHASE/PHASE12.md#cozy-mode-코스-비교와-바로가기)

목적지가 없어도 홈에서 여행 친구와 함께 시작할 수 있어요. 기분을 적거나 생략하고 날짜와 원하는 활동을 알려 주세요. 같은 일차의 방문지를 나란히 비교해 보세요. 좁은 화면은 추천 탭을 눌러 바꿔 볼 수 있어요. 장소명을 누르면 사진과 제안 시각, 소개와 지도 링크가 펼쳐져요. ‘바로가기’에서 일차나 입력란으로 이동해도 저장되지 않아요. ‘이 코스 선택’을 누르면 버튼에 표시된 스타일로 저장되고, 이후 다른 여행 스타일을 눌러 날짜별 방문 수와 자유시간, 예상 이동을 비교할 수 있어요. ‘변경 저장’을 눌러야 새 일정이 적용돼요. 마이페이지 → 저장한 여행 → 일정 열기에서 이어 볼 수 있어요.

[코스 비교 전후 화면](.verification/cozy-nav/compare.html)은 이 PC에서 브라우저로 열어 보세요. 화면은 005 → 251·252 → 007 → 074 → 254·256 → 070 순서로 읽습니다.

`frontend`에서 `npm run build` 후 `node tests/014_flow.mjs --compare-nav --cozy --built`를 실행하면 격리 DB와 캡처가 `.verification/cozy-nav/browser-…` 아래 새로 생깁니다. 이 PC에서 이전 화면과 같은 조건인지 비교할 때만 먼저 PowerShell에서 `$env:PNJ_COMPARE_BEFORE='browser-jUwn3R'`로 지정합니다. `node tests/258_compare_cases.mjs`는 회원·서버 없이 합성 코스로 UI만 확인합니다.

Cozy 1차에 사용한 절차도 유지합니다. `frontend`에서 `npm run build` 후 `node tests/014_flow.mjs --cozy --built`로 격리 검사를 실행합니다. 이전 실행 폴더가 있으면 `node tests/250_cozy_check.mjs --compare <전_폴더명> <후_폴더명>`으로 [로컬 비교 화면](.verification/cozy-v1/compare.html)을 만듭니다. 두 폴더는 `.verification/cozy-v1/`에 함께 둡니다. 12차-11의 로컬 입력 사례 파일이 필요합니다.

## [12차-12 · 동선 간의 거리 짐작해보기](MD모음_PHASE/PHASE12.md#12차-12)

여행 상세의 날짜 아래에서 펼쳐진 약도를 볼 수 있어요. 핀이나 목록의 번호를 누르면 관련 구간을 함께 강조해요. 제목으로 접었다 펴고, 재생 중에는 정지 버튼으로 전체 경로를 바로 확인할 수 있어요. 동작 줄이기를 켜면 완성된 약도가 바로 보여요.

구간별 직선거리와 경로 자료를 구별해 읽어 주세요. 숙소 복귀는 점선으로 표시하고 번호 구간 합계에서 뺐어요. 실제 도로와 교통편은 기존 장소별 지도와 길찾기 링크에서 확인하세요.

검증은 `frontend`에서 `node tests/249_route_cases.mjs`로 좌표 예외를, `node tests/014_flow.mjs --routes`로 합성 회원과 실제 API 연결을 확인합니다. 후자는 아래 12차-11 검증 입력 파일이 필요하며 날짜를 2026-12-18로 고정합니다. 실제 서버 시계는 `--live`, `npm run build` 후 빌드 검증은 `--built`를 추가합니다. 고정된 여행 날짜가 지난 뒤에는 회귀용 고정 시계를 사용합니다. 결과는 매번 `.verification/phase12-12/`의 별도 폴더에 남습니다.

## [12차-11 · 날짜별 요청과 여행 스타일](MD모음_PHASE/PHASE12.md#12차-11)

여행 날짜를 고르고 날마다 하고 싶은 일을 한 번에 입력해 보세요. 숙소가 정해지지 않아도 찾은 장소부터 볼 수 있어요. 조회가 끊겼을 때는 같은 대화에서 다시 조회할 수 있어요.

추천 카드에서 한 안을 선택하면 일정 합계가 있는 코스는 J, 그 외에는 P&J로 저장해요. 출발 전 P는 핵심 방문과 긴 자유시간, P&J는 주요 방문과 여유, J는 가능한 선택 방문과 구간별 시간표를 보여 줘요. 날짜를 눌러 방문과 시간을 확인하고 **변경 저장** 또는 **취소**를 선택하세요. 고정 방문이 많으면 세 일정이 비슷할 수 있어요.

검증은 프로젝트 루트에서 `$env:PNJ_CHECK_APP='11'`을 지정하고 `Set-Location frontend` 후 `node tests/014_flow.mjs --modes --live --weather`로 실행합니다. 첨부 검증 자료의 `cases.json`은 프로젝트 루트 기준 `.verification/phase12-11/source/cases.json`에 준비합니다. 일반 앱에는 이 자료가 필요 없습니다. `--multiday`는 별도의 12차-10 입력입니다. 두 검사 모두 새 격리 회원과 DB를 사용합니다.

## 다일 여행에서 확인할 것

[12차-10 실제 화면과 검증](MD모음_PHASE/PHASE12.md#12차-10) · 첫날 늦게 놀고 싶은 마음과 다음 날의 피로를 함께 반영해요. 쉬고 싶은 날은 “둘째 날은 비워 줘”처럼 알려 주세요. 예약 여부, 심야 이동, 공휴일 영업은 따로 확인해 주세요. 경로 자료가 없는 곳은 직선거리와 계획용 예상 시간을 구분해요.

- 로컬 공개 보완 자료는 `data/cache/tourism/daily-places.json`에 있어요. 이 파일이 없으면 원래 자료로 조회하지만 주변 식사·숙소가 줄어요. [수집 근거와 갱신 방법](MD모음_PHASE/PHASE12.md#다일-공개-후보)을 확인하세요.
- 회귀 확인은 루트에서 `.\.venv\Scripts\python.exe -m pytest tests/_242_test_daily_itinerary.py -q`, frontend에서 `node tests/014_flow.mjs --multiday`로 실행해요. 실제 회원과 분리된 DB에 저장하고 녹화 없이 확인해요.

## 일반 앱 실행과 자연어 여행 요청

프로젝트 루트에서 `.\start.ps1`으로 실행해요. 날짜와 활동을 먼저 말하거나 기분을 생략해도 돼요. 실시간으로 확인되지 않은 비 조건은 장소 후보와 구분해요. 새 여행을 시작하면 이전 조건이 이어지지 않아요. [실제 검색 근거와 한계](MD모음_PHASE/PHASE12.md#12차-9)를 확인하세요.

- 같은 개발 환경에서 격리 검증은 `frontend`에서 `node tests/014_flow.mjs --natural`로 실행해요. 기본은 날씨 조회를 끄고 `--weather`를 명시하면 서버의 기상청 설정을 사용해요. 회귀 기준일은 2026-12-17이고 실제 앱은 현재 한국 시간을 써요. 이 검증은 영상 녹화 없이 실행돼요.
- 순차 요청은 `data/cache/tourism/route-places.json`이 있으면 053에서 추가로 읽어요. 다른 PC에서 갱신하려면 관광공사 조회 권한과 호출 한도를 확인하고 루트에서 `.\.venv\Scripts\python.exe -m backend._237_route_places collect`를 실행해요. 공공 자료를 재조회하는 별도 명령이며 앱 시작 시에는 실행되지 않아요. 원본 관광 자료는 그대로 유지돼요.

## 이전 계정으로 다시 접속하기

- `.\start.ps1`에서 가입했다면 같은 명령으로 [개발 화면](http://127.0.0.1:5173/)에 접속하세요. 기본 파일은 `data/pnj.sqlite3`예요. 따로 `PNJ_DB_PATH`를 설정했다면 당시 경로와 실행 안내를 대조하세요.
- `.\229_present.ps1`에서 새로 가입한 계정은 [고정 발표 화면](http://127.0.0.1:8764/)에서 같은 명령으로 이용하세요. `.verification/phase12-6/deploy/presentation.sqlite3`에 남으니 이 폴더를 지우지 마세요. `-Demo`는 같은 포트에서 별도 파일을 매번 만들어요. 두 모드를 동시에 실행하지 마세요.
- 개발과 발표를 같이 열면 같은 주소의 로그인 쿠키가 바뀔 수 있어요. 일반 창과 시크릿 창으로 구분해 주세요. 계정을 찾지 못하면 새로 가입하기 전에 터미널의 모드와 DB 경로를 확인하세요.
- [12차-8 실행·검증 기록](MD모음_PHASE/PHASE12.md#12차-8) · `frontend`에서 `node tests/014_flow.mjs --release`로 두 실사용 사례를 재현할 수 있어요.

## 나의 여행 친구

[12차-5 유리의 다섯 가지 대화 표정과 비교 자료](MD모음_PHASE/PHASE12.md#12차-5) · 인사 후에는 경청을 기본으로 해요. 여행 날짜나 스타일을 물을 때, 실제로 장소를 찾을 때, 힘든 이야기를 받아줄 때 표정이 달라질 수 있어요. 12차-10부터 뜻밖의 기쁜 소식에는 놀란 표정도 쓸 수 있어요. 손을 내미는 위로는 제작자 비교용이에요.

`frontend`에서 `npm run build` 후 `node tests/014_flow.mjs --multi`로 통합 검사를 실행해요. `node tests/223_expression_preview.mjs`는 서비스와 분리된 로컬 비교 화면을 만들어요. 마지막에 출력된 `index.html` 경로를 여세요. 다른 친구는 명령 뒤에 `min`, `mia`, `jun`을 붙여요.

[12차-4 유리의 환영·경청과 네 친구의 사진](MD모음_PHASE/PHASE12.md#12차-4) · 유리는 첫 이야기를 보내면 듣는 표정으로 바뀌어요. 입력만 할 때는 웃는 인사를 유지해요. 민·미아·준은 정면 사진으로 함께해요. `frontend`에서 빌드 후 `node tests/014_flow.mjs --expressions`로 확인할 수 있어요. 경청용 사진은 승인한 정확한 파일명을 211의 `chat`에 등록하고 컨테이너용 `.dockerignore`도 맞춰 주세요.

마이페이지 또는 여행 대화의 **친구 변경**에서 유리·민·미아·준을 고르고 미리보기를 확인한 뒤 **이 친구와 함께하기**를 누르세요. 처음 보이는 유리는 자동으로 저장되지 않아요. **취소**하면 기존 친구가 그대로 남고 **기본으로 돌아가기 → 기본으로 저장**을 누르면 ‘PnJ 여행 친구’로 돌아갑니다. 사진 없이도 선택할 수 있어요. 다음 로그인에서도 친구가 유지됩니다. 대화 원문은 저장하지 않습니다.

[12차-3 실제 화면과 다음 이미지 제작 가이드](MD모음_PHASE/PHASE12.md#12차-3) · 처음에는 정면 사진과 인사말이 함께 보여요. 전송한 뒤에는 작은 프로필을 누르면 답변을 기다리는 중에도 친구를 바꿀 수 있어요. 같은 화면을 새로고침하면 친구 설정은 유지되고 대화 입력은 새로 시작해요. `frontend`에서 빌드 후 `node tests/014_flow.mjs --friend-chat`으로 확인하세요.

[12차-2C 선택 화면과 사진 교체](MD모음_PHASE/PHASE12.md#12차-2c)를 참고하세요. 이제 네 명 모두 정면과 전신을 사용하고 사진이 열리지 않으면 같은 친구의 표식이나 실루엣을 써요. 승인 이미지 교체는 `frontend/src/images/Avatar/` 또는 `frontend/src/images/장소_기본_이미지/`에서 기존 이름을 유지하세요. 개발 서버가 파일을 감지한 뒤 일반 새로고침으로 확인하세요. 배포할 때는 `frontend`에서 `npm run build` 후 새 `dist` 전체를 반영하세요. 사진만 바꾸면 DB 작업은 없어요. 서버도 `frontend/src/211_travel_friends.json`의 활성 ID를 읽으므로 목록을 바꾸면 이 파일을 포함하고 API도 다시 시작하세요. 기존 DB는 백업 후 정상 기동하면 없는 열만 추가됩니다. 격리 검증은 빌드 후 `node tests/014_flow.mjs --friends --final-handoff --voice`, `node tests/216_friend_cache.mjs`, `node tests/219_place_images.mjs`로 실행합니다.

## 이전 변경

[11차 최종보강 2와 12차 인계](MD모음_PHASE/PHASE11_FINAL_PLUS2.md)에서 가입·대화·코스 근거·이미지와 검증 결과를 확인할 수 있습니다. 새 회원은 성별, 만 나이(1~120), 거주 국가와 지역을 입력합니다. MBTI는 선택이며 마이페이지에서 지우면 다음 답변부터 기본형입니다. 기존 회원은 빈 항목을 그대로 두어도 됩니다. 기존 DB에서는 다음 정상 서버 시작 때 빠진 열만 추가됩니다. 시작 전에는 해당 DB의 일관된 백업을 보관하세요.

여행 대화에서 조건을 말씀하신 뒤 카드의 **말씀하신 조건**을 살펴보세요. 변경을 저장한 뒤에는 새로 배정한 일정의 조건을 확인할 수 있습니다. 사진 대신 사용한 그림에는 일러스트 표시가 있습니다. 복습은 205 → 002 → 073·209 → 207 → 074·183 → 070 순서입니다. `frontend`에서 `node tests/014_flow.mjs --final-handoff --voice`로 격리 회원 비교를 실행합니다.

[11차 최종보강 1](MD모음_PHASE/PHASE11_FINAL_PLUS1.md)에 대화 개선 범위와 한계를 기록했습니다. 이전 보고서도 [MD모음_PHASE](MD모음_PHASE/)에 있습니다. PnJ 실행에는 새 AI Hub 원본이 필요하지 않습니다.

연구를 다시 할 때만 `PNJ_DATASETS_ROOT`에 세 AI Hub 폴더를 담은 **상위 폴더**를 지정합니다. 기본 위치는 사용자 바탕화면의 `PnJ_DataSets`입니다. 연구 Python에서 프로젝트 루트를 기준으로 `python -X utf8 -m research._187_sns`, `python -X utf8 -m research._188_terms`를 실행합니다. 원문은 옮기지 않습니다. 연구 패키지·판독 순서는 [복습 가이드](STUDY_GUIDE.md#최종보강-1-복습)를 참고하세요.

## 사용자가 확정한 서비스 방향 · 11차 보완

> 내 마음을 알아주는 여행 친구와 이야기하다 보면, 어느새 여행을 떠나고 싶어지는 서비스.

먼저 사용자가 편하게 꺼낸 이야기에서 실제 사건과 마음을 짚고, 방금 나눈 말을 이어 간다. 다음으로 읽기 편한 화면과 실제 장소 사진으로 여행하는 모습을 그려 볼 수 있게 한다. 그다음이 개인화 추천의 적절성, 상세 일정과 이동의 실용성이다. 이 순서가 과거 개발 기록에 우선한다.

어느 단계에서든 사용자가 밝힌 필수·회피 조건, 안전과 접근성, 개인정보와 저작권을 지킨다. 장소나 사실을 꾸미지 않는다. 시설·운영·가격·예약은 확인한 범위까지만 안내하고 저장한 계획은 동의 없이 변경하지 않는다.

### 지금 확인할 수 있는 변화

기분에 “프로젝트가 길어져 피곤해요”, 스타일에 “주말에 호캉스 할래”를 넣으면 이번 대화에서 꺼낸 피로와 숙소에서의 휴식을 연결한다. 전시 코스에서는 사진과 이름, 추천 이유, 일반 코스별 적합도를 비교한다. 사진은 장소 안내, 이름은 네이버지도 검색으로 이어진다. 호텔은 확인한 시설과 예약 전 확인할 내용을 나눠 보여 준다. 친구를 바꿔도 추천 조건은 유지된다.

[보완 결과와 화면](MD모음_PHASE/PHASE11_PLUS.md) · [대화 비교](MD모음_PHASE/PHASE11_PLUS_DIALOG.md) · [데이터셋](MD모음_PHASE/PHASE11_PLUS_DATA.md) · [사진](MD모음_PHASE/PHASE11_PLUS_PHOTO.md) · [장소 링크](MD모음_PHASE/PHASE11_PLUS_LINKS.md)

복습은 174·175 → 176·073 → 181·171 → 179·180 → 182·183·074·070·184 → 178·185·075 순서로 진행한다. 기존 실행법을 유지한다. 사진 원본은 로컬 `data/cache/phase11-plus/`에 있어야 하며 Git만 받은 환경에서는 누락 시 그림으로 전환한다. 기본 실행에서 사진 API를 다시 호출하지 않는다.

프로젝트 루트에서 `.\.venv\Scripts\python.exe -m research._177_plus_dialog`로 합성 대화 비교를 새 파일에 저장한다. 화면 검사는 `frontend` 폴더에서 `npm run lint`와 `npm run build` 후 `node tests/014_flow.mjs --final-plus`, `--final-after`, `--final-limits`를 각각 실행한다. 매번 별도의 임시 회원 DB를 사용한다. 179는 공개 자료 관리용으로 분리했다. 사진 재수집 전에는 [사진 권리와 호출 범위](MD모음_PHASE/PHASE11_PLUS_PHOTO.md)를 먼저 확인한다.

## 11차 마무리 · 여행 요청을 바꿔 가며 확인하기

기존 `start.ps1`·`stop.ps1`로 실행하고 로그인한 뒤 **나를 위한 서울 여행**에서 기분, 기간, 원하는 여행을 순서대로 입력한다. 예를 들어 2박 3일을 고르고 ‘넷플릭스 보면서 치킨을 시켜 먹는 호캉스’를 말해 본다. 시설 안내가 있는 항목과 예약 전 확인할 사항은 카드에서 확인한다. 코스를 직접 선택하고 P·P&J·J의 방문지와 자유시간을 비교할 수 있다.

하단에서 ‘왜 추천했어요?’는 설명만 보고, ‘다른 코스도 보여줘’는 직전 핵심 장소를 제외해 다시 찾는다. ‘방금 말한 조건은 취소할게’는 마지막으로 추가한 조건을 되돌린다. 서울 밖을 입력하면 지원 범위를 안내한다. 서울 여행으로 바꿀 때만 ‘서울에서 비슷하게’라고 답하면 된다. 객실의 실제 예약이나 기존 예약 변경은 지원하지 않는다.

[실측 결과와 한계](MD모음_PHASE/PHASE11_FINAL.md) · [수업 코드 복습](STUDY_GUIDE.md#11차-마무리-복습) · [검증 화면](MD모음_PHASE/PHASE11_FINAL_BROWSER.md)

격리 검증은 프로젝트 루트의 별도 PowerShell 창에서 실행한다. 아래 분석 명령은 이 PC에서 보관한 수정 전후 실행 기록과 pandas·matplotlib이 필요하다. 기록이 없으면 과거 결과를 새로 만들지 않는다.

```powershell
$env:PNJ_DB_PATH = "$PWD\.verification\phase11-final\isolated.sqlite3"
$env:PNJ_WEATHER_ENABLED = "0"
$env:LANGSMITH_TRACING = "false"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
.\.venv\Scripts\python.exe -m pytest tests -q
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py -q
python -X utf8 research/_173_final_metrics.py
Set-Location frontend
npm run lint
npm run build
node tests/014_flow.mjs --final-after
node tests/014_flow.mjs --final-limits
```

014는 전용 테스트 계정과 새 DB를 만든다. 과거 날짜의 영업일 조건을 그대로 재현할 수 없는 경우 [브라우저 보고서](MD모음_PHASE/PHASE11_FINAL_BROWSER.md)의 실행 기준과 날짜 차이를 먼저 확인한다.

## 11차 추가개발 5 · 공감 답변을 어디까지 고쳐야 할까요?

기존 앱 실행 방법과 015·144·125는 그대로다. Ollama는 로컬 연구에서만 사용했다. [통제 실험과 보류 이유](MD모음_PHASE/PHASE11_AA.md) · [복습 순서](STUDY_GUIDE.md#11-aaae-복습) · [7개 판정 사례](MD모음_PHASE/PHASE11_AA_CASES.md)

저장된 결과를 확인하는 순서는 158의 기준 → 159의 절별 진단 → 160의 재검사 → 161의 동일 답변 비교 → 166의 집계 → 167의 사후 반례다. 프로젝트 루트에서 연구 패키지를 설치한 Python으로 아래 명령을 실행하면 모델을 호출하거나 원본을 쓰지 않고 검산할 수 있다. 로컬에 보관한 기존 VZ와 AA 실험 파일이 필요하다.

```powershell
python -X utf8 -m pytest research/_165_test_aa.py -q
python -X utf8 -c "from research._166_aa_results import collect; print(collect()[0]['checks'])"
```

158·161·166·167의 직접 실행은 결과 파일을 새로 쓴다. 161은 설치된 로컬 4B를 구동하므로 결과 확인만 할 때에는 실행하지 않는다. 기존 결과가 있으면 덮어쓰지 않는다. 새 실험은 새 출력 경로·사전 판본·가림 배정·판독을 별도로 준비한다. 기존 사람 평가와 연습지 답변은 사용하지 않는다.

## 11차 추가개발 4 · 동행인과 내 요청을 어떻게 구분하나요?

앱은 기존 명령으로 실행한다. 동행인과 본인이 서로 다른 활동을 원하는 경우를 보완했다. 기존 125가 공감 문장을 만든다. 앱을 켤 때 Ollama를 실행할 필요가 없다. [추천 전후](MD모음_PHASE/PHASE11_V_SERVICE.md) · [가린 평가 결과](MD모음_PHASE/PHASE11_VZ.md) · [코드 복습](STUDY_GUIDE.md#11-vz-복습)

프로젝트 루트에서 아래 순서로 확인할 수 있다. 백엔드는 전용 가상환경, 연구는 기존 연구 패키지를 설치한 Python을 사용한다. 브라우저 검사는 프런트 빌드 후 별도 DB와 테스트 계정을 만든다.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest tests -q
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py -q
Set-Location frontend
npm run lint
npm run build
node tests/014_flow.mjs --chat --scope-only
node tests/014_flow.mjs --chat --refine-only
Set-Location ..
```

기존 로컬 결과는 [요약](data/processed/phase11-vz/metrics/summary.json)에서 확인한다. 153은 이 파일이 있을 때 판독 지문과 집계를 재검사한다. 147·150·154는 산출물 덮어쓰기를 거부한다. 새 연구는 [재현 절차](MD모음_PHASE/PHASE11_VZ.md#재현과보존)를 먼저 읽는다.

## 11차 추가개발 3 · 일상 대화를 어떻게 읽었나요?

[개정 연습지 129](research/129_practice.html)를 PC의 Chrome이나 Edge로 열면 새 연습 세 문항을 볼 수 있다. 기존 답을 다시 쓸 필요는 없다. 이전 파일은 읽기 전용이며 새 초안과 분리된다. [사용법과 저장 방식](MD모음_PHASE/PHASE11_PRACTICE3.md) · [실험 결과](MD모음_PHASE/PHASE11_QU.md) · [복습 순서](STUDY_GUIDE.md#11-qu-복습)

기존 앱 실행은 그대로다. 연구용 GPU와 외부 말뭉치는 앱 실행에 필요하지 않다. 저장된 연구 자료부터 확인하려면 프로젝트 루트에서 다음을 실행한다. 128은 `--save` 없이 로컬 자료의 필터 통계만 다시 계산한다. 연구 Python은 로컬 과학 계산 패키지가 설치된 환경이며 앱의 가상환경과 구분한다.

```powershell
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py -q
node frontend/tests/112_human_review.mjs --v3
python -X utf8 -m research._128_empathy_pairs
```

새로 실험할 때의 실행 순서와 출력 보호 조건은 [연구 보고서](MD모음_PHASE/PHASE11_QU.md)에 있다. 기존 파일을 삭제하거나 덮어쓰면서 재실행하지 않는다.

## 추가 대화와 검수 연습

기존 방식으로 `.\start.ps1`을 실행한다. 로그인한 뒤 **나를 위한 서울 여행**에서 추천을 받으면 결과 맨 아래에 **다시 추천받기**가 나타난다. 예를 들어 “전시는 그대로 두고 카페만 추가해 주세요”를 보내고 “카페만 취소해 주세요”로 되돌릴 수 있다. **대화 내용과 조건 수정**에서 지난 요청을 확인하고 **여행 스타일 수정**에서 개별 요청을 뺄 수 있다. 탭을 떠나기 전에 원하는 코스를 선택해 저장한다. 화면을 벗어나면 입력 기록은 사라진다.

[이전 한국어 연습지 120](research/120_practice.html)과 [이전 안내](MD모음_PHASE/PHASE11_PRACTICE.md) 및 [당시 결과](MD모음_PHASE/PHASE11_KP.md)는 기존 판본 확인용으로 보존한다.

복습할 때는 117의 근거 분리 → 118의 응답 작성 → 125의 단정 방지 → 073의 기분·추천 분리 → 121의 요청 병합 → 074의 결과 화면 순서가 좋다. 실험은 116의 사전 기준부터 읽고 119의 출력과 122의 판독을 대조한다.

11차 [사람 검수 결과](MD모음_PHASE/PHASE11_HUMAN.md)는 의도 32건과 공감 12건을 봉인한 기록이다. [로컬 대조표](data/processed/phase11-extra/human-v1/analysis-v1/report.html)에서 당시 답변·평점과 의도 대응 제안을 읽을 수 있다. 개인 검수 자료가 보관된 PC에서만 열린다. [기존 검수지](data/processed/phase11-extra/human-v1/review.html)는 보존용이며 열어도 봉인 결과가 자동 입력되지 않는다.

복습은 [108의 검증·봉인](research/_108_human_study.py) → [114의 방식별 집계](research/_114_human_results.py) → [115의 그래프](research/_115_human_report.py) 순서다. 연구용 Python(pandas·matplotlib 및 기존 프로젝트 의존성, Windows 맑은 고딕)에서 `python -X utf8 -m research._115_human_report analysis-recheck`로 새 폴더에 다시 출력할 수 있다. 기존 폴더명은 거부한다. [당시 검수지 준비·봉인 과정](MD모음_PHASE/PHASE11_EXTRA.md)을 반복하지 않는다.

11차 감정·의도·공감 실험은 로컬 연구용 Python에서 진행했다. 개발 서버는 기존 `start.ps1`로 시작한다. 한국어 대화는 공통 해요체를 쓰며, 모델을 재학습하지 않아도 이용할 수 있다. 복습은 **091 데이터 → 092 감정 → 095·096/093 의도 → 094·100 공감 → 097 서비스 응답** 순서다. [실험 결과 및 재현](MD모음_PHASE/PHASE11_RESULTS.md) · [코드별 복습](STUDY_GUIDE.md)

## 여행 친구와 서울 여행을 고르기

프로젝트 루트에서 `.\start.ps1`을 실행한다. 처음 가입하면 36문항에 답해 평소 성향 프로필을 만든다. 로그인한 홈에는 **평소 성향 프로필**과 **나를 위한 서울 여행** 두 카드가 보인다. [개발 화면](http://127.0.0.1:5173/)

1. **나를 위한 서울 여행 → PnJ 여행 친구와 여행 찾기**를 누르고 기분을 이야기한다. 적고 싶지 않으면 **기분 생략**을 선택한다.
2. 시작일과 종료일을 고르거나 **아직 미정**을 누른다. 일반 코스는 당일부터 7일까지 구성한다. 숙박과 날짜 사이의 이동은 별도 확인이 필요하다.
3. 여행 스타일에 원하는 활동·지역·피할 조건을 한 문장으로 답하고 **전송**한다. **스타일 생략**도 가능하다. 예를 들어 “관악구에서 산책하고 싶어”라고 입력하면 관악구 안에서 산책 근거를 찾는다.
4. 추천 카드에서 날짜별 장소 순서와 현재 마음·평소 성향을 반영한 이유를 읽는다. 최대 3개를 제시하며 조건을 지키는 후보가 부족하면 가능한 수와 이유를 보여 준다.
5. **이 코스 선택**으로 저장한 뒤 스타일을 선택해 새 동선과 자유시간을 미리 보고 **변경 저장**을 누른다. 다음 로그인에서는 **마이페이지 → 저장한 여행**으로 돌아온다.

Enter로 전송하고 Shift+Enter로 줄을 바꾼다. 대화 중 입력을 고치거나 연결 오류 후 같은 입력으로 다시 시도할 수 있다. 종료 명령은 `.\stop.ps1`이다. [실제 화면과 대화 사용법](MD모음_PHASE/PHASE10_UI.md) · [회원별 추천과 실패 사례](MD모음_PHASE/PHASE10_DIAGNOSIS.md)

“술을 마시며 춤추고 사람들과 어울리고 싶어”라고 말하면 음주와 자유 댄스의 근거가 한 장소에 있는지 검사한다. “술 없이 춤추고 싶어”와 “K-POP 안무를 배우고 싶어”도 각각 비교해 볼 수 있다. 여러 날 중 한 번만 원하는 활동은 가능한 날에 배치한다. “첫날은 클럽에서 춤추고 둘째 날은 전시를 보고 싶어”처럼 날짜별로 지정할 수도 있다. [실행 결과와 복습 순서](MD모음_PHASE/PHASE10_EXPERIENCES.md)

현재 추천은 필수·회피 조건을 통과한 여행을 **세 코스 모두 적합도순**으로 보여 준다. 날짜가 있는 코스에서는 **여행 날짜별 기상청 예보**를 펼쳐 방문지 대표 격자의 기온·강수확률과 발표시각을 확인할 수 있다. 로컬 서버는 루트 `.env`의 `KMA_WEATHER_KEY`를 사용한다. 예보 조회를 끄려면 같은 파일이나 서버 환경에 `PNJ_WEATHER_ENABLED=0`을 설정한다. 서버 환경에 설정한 값이 우선한다. 오프라인 키 설정 점검은 `.\.venv\Scripts\python.exe -X utf8 -m research._087_api_check`로 실행한다. [API별 인증·비용과 결과](MD모음_PHASE/PHASE10_API_READINESS.md)

직접 맞는 코스가 세 개보다 적으면 같은 필수·회피 조건을 통과한 가까운 경험이 메인에 들어간다. 각 카드에서 추천 적합도와 대안으로 제시한 이유를 확인한다. 메인 아래 **또 다른 선택**과 **뜻밖의 발견**도 **이 코스 선택**을 누르면 같은 P/P&J/J 안내로 이어진다. [실제 화면 및 추천 정책](MD모음_PHASE/PHASE10_FINAL.md) · [3,306개 기본 장소와 추천 후보 갱신 방법](MD모음_PHASE/PHASE10_BULK.md)

## 9차 코스 안내 복습

기존 [9차 코스 실습 화면](http://127.0.0.1:5173/#courses)도 로그인한 뒤 열 수 있다. 두 장소의 시간 계산을 복습하려면 “서울시립미술관 서소문본관 다음 덕수궁”을 입력하고, 미술관을 출발 장소로 고른다. 관람·이동·여유·예약과 날짜별 휴관 조건을 J에서 확인한다. 프런트 빌드 후 `npm.cmd --prefix frontend run test:courses`로 이 화면을 검사한다. [9차 사용법](MD모음_PHASE/PHASE9_UI.md) · [근거 자료](MD모음_PHASE/PHASE9_DATA.md) · [계산과 복습 순서](STUDY_GUIDE.md#9차-복습--저장한-코스-한-개를-세-화면으로-읽기)

Docker에서는 기존 관광 카탈로그 배치 절차와 함께 일정 근거와 보완 자료를 영속 볼륨으로 복사한다. 관광 디렉터리가 준비된 실행 중인 서비스에서 아래 명령을 쓴다. 로컬 개발 서버는 프로젝트 안의 066·077·079·080·084를 직접 읽는다. 실제 10차 검증 환경은 Windows 로컬이다.

```powershell
docker compose cp ./backend/066_course_facts.json web:/app/data/processed/tourism/course_facts.json
docker compose cp ./backend/077_gwanak_places.json web:/app/data/processed/tourism/077_gwanak_places.json
docker compose cp ./backend/079_seoul_places.json web:/app/data/processed/tourism/079_seoul_places.json
docker compose cp ./backend/080_nightlife_places.json web:/app/data/processed/tourism/080_nightlife_places.json
docker compose cp ./backend/084_tourism_update.json web:/app/data/processed/tourism/084_tourism_update.json
docker compose cp ./data/processed/tourism/bulk-recommendations.json web:/app/data/processed/tourism/bulk-recommendations.json
```

평소의 나를 36문항으로 돌아보고, 답변에서 계산한 12각형 성향 프로필을 간직하는 모바일 중심 웹앱이다. 가입하면 첫 검사가 열린다. 중간에 멈추면 다음 로그인에서 이어 쓸 수 있고, 완료 후에는 홈과 마이페이지에서 현재 프로필과 이전 검사를 확인할 수 있다.

이전 [오늘의 마음 실습 화면](http://127.0.0.1:5173/#mind)에서는 해석기가 현재 감정·원하는 활동·피할 것·조건을 어떻게 구분하는지 살펴볼 수 있다. 새로고침하면 탭의 해석 결과가 사라지고 회원의 장기 성향 프로필은 보존된다.

React + Vite + JavaScript가 화면을 그리고 FastAPI가 회원 검증·검사 채점·현재 마음 해석을 맡는다. 회원과 장기 성향은 SQLite에 저장한다. 현재 마음의 규칙 기반 해석기는 로컬에서 실행되며 런타임에 AI 키·외부 API·모델 가중치를 요구하지 않는다.

## 오늘의 마음을 복습하고 검증하기

### 8차 개인화 추천 사용하기

로그인 후 [8차 개인화 추천 실습 화면](http://127.0.0.1:5173/#recommend)에서 활동과 날짜를 비워도 시작할 수 있다. 예전 ‘오늘의 마음’에서 ‘해석하기’ 뒤 **이 항목으로 개인화 추천받기**를 선택하면 화면에서 확인한 구조화 항목만 전달된다. 추가로 반영할 주제는 추천 화면에 적는다. 개발 모드의 카드 하단 **계산 근거 보기**에서 항목별 반영 비율과 기여점을 볼 수 있다.

지금 프로젝트에 있는 정제 자료와 모델로는 API 키·수집·학습 없이 실행된다. 의존성을 새로 설치할 때는 프로젝트 가상환경에서 `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`를 실행한다. 아래 명령은 정제본과 모델을 다시 준비할 때 사용한다. 첫 명령에는 보존한 7차 정제본과 8차 원천 회차가 필요하다. 두 번째 명령은 공개 모델을 내려받는다. 모델을 준비하지 않은 환경에서는 의미 점수의 비중을 제외한다.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend._059_expand_tourism prepare --run recommend-20261210T002440612600Z
.\.venv\Scripts\python.exe -X utf8 -m backend._060_semantic_search download
.\.venv\Scripts\python.exe -X utf8 -m backend._060_semantic_search prepare
.\.venv\Scripts\python.exe -X utf8 -m research._065_compare_recommendations
```

Docker를 사용할 때는 7차와 같은 데이터 볼륨의 `/app/data/processed/tourism/`에 `recommendations.json`도 복사한다. 의미 검색에 필요한 공용 모델 파일은 컨테이너에서 `docker compose exec -T web python -m backend._060_semantic_search download`로 받아 같은 볼륨에 저장하고 `prepare`로 장소 벡터를 만든다. Docker 런타임은 이번 PC에서 미검증이다. [8차 실측](MD모음_PHASE/PHASE8_RESULTS.md) · [수집 재현](MD모음_PHASE/PHASE8_DATA.md) · [임베딩 준비](MD모음_PHASE/PHASE8_SEARCH.md) · [성향 가중치](MD모음_PHASE/PHASE8_SCORING.md)

### 서울 관광 후보 조회

프로젝트 루트에서 앱 가상환경의 의존성을 갱신하고 기존 개발 스크립트를 실행한다. 로그인 후 [7차 관광 후보 실습 화면](http://127.0.0.1:5173/#tourism)을 열거나 예전 ‘오늘의 마음’에서 해석 결과를 선택해 넘긴다. 장소·행사·자치구·날짜를 선택할 수 있다. 예를 들어 종로구의 2026-12-15 행사를 조회하면 해당 날짜를 포함하는 공식 표본이 나온다. 화면은 확보 시점의 자료를 사용한다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\start.ps1
```

종료는 `.\stop.ps1`이다. stdio MCP 서버는 요청을 처리하는 클라이언트가 시작하고 세션 종료 시 닫는다. 별도 포트나 AI 서버가 필요하지 않다. 분리된 테스트 DB로 브라우저 검증을 실행하려면 `npm.cmd --prefix frontend run build` 후 `npm.cmd --prefix frontend run test:tourism`을 사용한다. [수집·정제 재현](MD모음_PHASE/PHASE7_DATA.md) · [MCP·검색 실측과 그래프](MD모음_PHASE/PHASE7_RESULTS.md)

Docker에서는 기존 `/app/data` 영속 볼륨 안에 **정제한 공개 파일 한 개**를 공급한다. 기존 Compose로 서비스를 올린 뒤 아래 명령을 실행하면 다음 관광 조회부터 읽는다. 이미지에는 인증키·회원 DB·외부 원본을 포함하지 않는다. 이 PC에서 Docker 엔진 구동은 미검증이다.

```powershell
docker compose exec -T web mkdir -p /app/data/processed/tourism
docker compose cp ./data/processed/tourism/places.json web:/app/data/processed/tourism/places.json
```

6차 재개 실험은 Codex가 검수한 226건과 사람 승인 6건을 대조해 선정한 170/44건으로 진행한다. 사람 승인 전용 041과 AI 실험용 049는 별도 명령이다. 검수실에서는 **추가 확인 필요**인 문장만 골라 다시 볼 수 있다. 복습은 046의 사람 승인 권고 → 049의 `resolve`와 `experiment_bundle` → 041의 `train_adapter` → 042의 `score` → 051의 손실 그래프 순서다. [검수 결정과 질문](CODEX_REVIEW.md) · [실제 학습·평가와 사용 명령](MD모음_PHASE/PHASE6_QLORA.md) · [최초 기준 모델 비교](MD모음_PHASE/PHASE6_RESULTS.md)

### 개발자용 여행 발화 검수실

프로젝트 루트에서 아래 명령을 실행하고 같은 PC에서 [검수 화면](http://127.0.0.1:8765/)을 연다. 종료는 해당 터미널의 `Ctrl+C`다. 기존 앱은 종전대로 `.\start.ps1`과 `.\stop.ps1`로 실행·종료한다.

```powershell
.\.venv\Scripts\python.exe -m research._036_review_api
```

검수 서버는 시작할 때 설치된 프런트 의존성으로 화면을 빌드한다. 새 PC에서는 아래의 프로젝트 설치를 먼저 완료한다. 기본 포트가 사용 중이면 `--port 8766`을 붙이고 같은 번호로 접속한다. 학습·검증 220건은 일반 검수실에서 검토한다. 독립 평가 담당자는 [독립 평가 전용 창](http://127.0.0.1:8765/#final)을 열어 원문과 이전 요청으로 정답을 작성한다. [검수·승인 후 학습 명령과 복습 순서](MD모음_PHASE/PHASE5_REVIEW.md) · [4차 자료 재집계](MD모음_PHASE/PHASE5_AUDIT.md)

**4차 로컬 학습**에서는 AI Hub 한국어 두 자료와 영어 GoEmotions로 감정 분류기를 훈련했다. 연구용 발화와 가중치는 이 PC의 `data/` 아래에만 두며 웹앱을 시작할 때 로드하지 않는다. [실측 결과와 재현 명령](MD모음_PHASE/PHASE4_RESULTS.md) · [원본·전처리 통계](MD모음_PHASE/PHASE4_DATA.md) · [분류기 학습·평가](MD모음_PHASE/PHASE4_CLASSIFIERS.md)

복습은 026 전처리 → 027 감정 분류 → 028 여행 정답 → 030 모델 비교 → 031 QLoRA 배치 점검 순이다. 예문 편집 후 앱 가상환경에서 `.\.venv\Scripts\python.exe -m research._031_qwen_probe audit`로 분할·정답 복원을 검사할 수 있다.

3차 연구는 [데이터·모델 비교 보고서](MODEL_COMPARISON.md)에 있다. 앱은 평소처럼 `.\start.ps1`과 `.\stop.ps1`로 실행·종료한다. 규칙의 문장별 결과는 프로젝트 루트에서 `.\.venv\Scripts\python.exe -m research._024_compare rules --split validation`으로 볼 수 있다. 모델 실행, SFT JSONL 내보내기 및 실행 환경은 보고서 끝의 ‘재현과 복습’을 따른다.

연구 코드를 처음 볼 때는 [022 검증 예문](research/022_development.json) → [021 주석 계약](research/_021_annotation.py) → [015 서비스 상태](backend/_015_intent.py) → [024 모델 비교](research/_024_compare.py) → [025 검증](tests/_025_test_research.py) 순으로 읽는다.

프로젝트 루트에서 실행한다. 첫 명령은 회원·프로필과 현재 마음의 회귀 검사, 두 번째는 개발 정답과 실제 분석 결과의 문장별 대조다. 브라우저 확인 명령은 아래 '다시 검증하기'에 있다.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests._019_test_mind --split dev
```

가족 단위로 분리한 최종 평가에는 같은 명령에 `--split heldout`을 사용한다. [데이터와 수업 코드](INTENT_DATA.md) · [화면에서 해석 결과까지](STUDY_GUIDE.md#오늘의-마음-한-문장의-흐름) · [실행 결과와 남은 한계](IMPLEMENTATION_STATUS.md)

## 처음 설치하기

아래 PowerShell 명령은 새 PnJ 프로젝트 루트에서 실행한다. 로컬에서 확인한 환경은 Python 3.14.5, Node.js 26.13.1, npm 11.20.0이다. Docker의 프런트 빌드는 Node.js 24 계열을 사용한다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
```

이 작업 공간에는 가상환경과 의존성이 이미 설치되어 있다. 활성화 스크립트를 실행하지 않아도 프로젝트의 Python을 직접 사용할 수 있다.

## 로컬에서 열기

**수정하면서 사용할 때**는 위 설치를 마친 뒤 프로젝트 루트의 Windows PowerShell에서 실행한다.

```powershell
.\start.ps1
# 작업을 마칠 때
.\stop.ps1
```

기본 개발 화면은 [127.0.0.1:5173](http://127.0.0.1:5173/), 백엔드는 [127.0.0.1:8010/api/questionnaire](http://127.0.0.1:8010/api/questionnaire)이다. 기존 8000번 서비스와 함께 사용할 수 있다. 시작 시 실제 설문 API를 직접 조회하고 Vite 프록시를 통한 응답도 확인한 뒤 기본 브라우저를 연다. JSX·JS·CSS는 Vite가 갱신하고 `backend`의 Python 코드는 Uvicorn이 작업자를 재시작한다. 저장 중인 요청을 피해서 서버 코드를 수정한다.

포트 충돌 시 `.\start.ps1 -BackendPort 8011 -FrontendPort 5174`처럼 빈 포트를 지정한다. 프록시와 브라우저 주소도 함께 바뀐다. 브라우저를 열지 않으려면 `-NoBrowser`를 붙인다. 같은 프로젝트에서 중복 실행하면 안내를 출력한다. 로그는 별도 터미널에서 `Get-Content .dev-run\backend.log -Wait` 또는 `Get-Content .dev-run\frontend.log -Wait`로 볼 수 있다. Windows 실행 정책이 로컬 스크립트를 차단하는 경우 `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`처럼 해당 호출에 한해 실행할 수 있다. 종료에도 같은 방식을 쓸 수 있다.

스크립트는 이 checkout의 전용 Windows Job에 넣은 개발 서버만 관리한다. `.env`나 DB 파일을 수정하는 설정 작업은 없다. DB는 기존 경로를 상속하고, 프록시 대상과 허용 Origin은 자식 프로세스 환경에서 설정한다. 아래는 빌드 화면이나 개별 서버를 직접 실행하는 방법이다.

**완성 화면을 보는 방법**은 프런트를 빌드하고 한 서버로 실행하는 것이다.

```powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend._004_main:app --host 127.0.0.1 --port 8000
```

브라우저에서 [PnJ 로컬 앱](http://127.0.0.1:8000/)을 연다. 서버는 시작할 때 `frontend/dist/index.html`의 존재를 확인한다. 처음 빌드한 후 서버를 시작해야 정적 화면도 연결된다. DB는 최초 실행 때 `data/pnj.sqlite3`에 생긴다.

**코드를 수정하며 복습할 때**는 터미널 두 개를 사용한다. 첫 터미널에서 백엔드를 실행한다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend._004_main:app --reload --host 127.0.0.1 --port 8000
```

두 번째 터미널에서 Vite를 실행하고 [개발 화면](http://127.0.0.1:5173/)을 연다. `/api` 요청은 Vite가 백엔드로 전달하므로 브라우저에서 보이는 출처는 하나다. 이미 같은 PnJ 백엔드가 8000번에서 실행 중이면 Vite만 시작해도 된다.

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1
```

포트가 다른 앱에서 사용 중이면 빈 포트를 고른다. 예를 들어 API 8010, Vite 5174를 쓰려면 첫 터미널에서 `$env:PNJ_ORIGINS='http://127.0.0.1:5174'`를 설정한 뒤 Uvicorn의 포트를 8010으로 변경한다. 두 번째 터미널에서는 `$env:PNJ_API_TARGET='http://127.0.0.1:8010'`을 설정하고 Vite 명령 끝에 `--port 5174`를 붙인다. 이때는 브라우저도 `127.0.0.1:5174`로 접속한다.

## Docker로 실행하기

Docker Engine과 Compose가 설치된 환경의 프로젝트 루트에서 실행한다.

```powershell
docker compose up --build -d
docker compose logs web
```

[컨테이너 앱](http://localhost:8080/)에서 가입·검사를 진행한다. 다단계 Dockerfile이 프런트를 빌드해 FastAPI 이미지의 `/app/frontend/dist`로 가져간다. SQLite는 명명된 볼륨 `member_data`의 `/app/data/pnj.sqlite3`에 저장한다. 컨테이너 내부 FastAPI는 8000번, 호스트는 기본 8080번 루프백을 사용한다.

```powershell
docker compose restart web
docker compose logs web
```

같은 주소에서 다시 로그인해 완료 시각과 기록을 확인할 수 있다. 종료 명령은 `docker compose down`이다. `down -v`에는 회원 DB 볼륨을 삭제하는 효과가 있다. 이 PC에서 확인한 Docker 범위는 [구현·검증 현황](IMPLEMENTATION_STATUS.md)에 기록했다.

## 설정과 데이터 위치

| 설정 | 사용처 | 값과 의미 |
|---|---|---|
| `PNJ_DB_PATH` | 서버 | 기본은 프로젝트의 `data/pnj.sqlite3`. 테스트는 별도 경로를 지정한다. |
| `PNJ_ORIGINS` | 서버 | 변경 요청을 보낼 수 있는 브라우저 출처를 쉼표로 구분한다. 로컬 기본값은 localhost·127.0.0.1의 5173·8000번이다. |
| `PNJ_COOKIE_SECURE` | 서버 | HTTP 로컬은 `false`, HTTPS 배포 시 `true`. 쿠키의 HttpOnly와 SameSite=Lax는 항상 적용한다. |
| `PNJ_API_TARGET` | Vite 개발 서버 | API 전달 주소. 기본 `http://127.0.0.1:8000`. |
| `PNJ_PORT` | Compose | 호스트 공개 포트. 기본 8080. 변경 시 허용 출처 포트도 함께 바꾼다. |
| `PNJ_BROWSER_PATH` | 브라우저 테스트 | Chrome·Edge 기본 설치 위치가 다를 때 사용할 실행 파일 경로. |

Compose의 기본 설정은 그대로 실행할 수 있다. 바꾸려면 `.env.example`을 참고해 루트에 `.env`를 만든다. 로컬 Uvicorn은 PowerShell의 `$env:이름='값'`으로 설정한다. 세션은 서버가 매번 만든 난수로 발급하므로 공유 서명 비밀이나 API 키는 필요하지 않다. 환경 예시에 실사용 계정·세션 값은 넣지 않는다.

## 다시 검증하기

```powershell
.\.venv\Scripts\python.exe -m pytest --collect-only -q
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
npm.cmd --prefix frontend run test:recommendations
npm.cmd --prefix frontend run test:travel-chat
```

백엔드 테스트는 `pyproject.toml`의 번호 규칙에 맞는 `tests/_NNN_test_*.py` 파일을 수집하고 격리 DB를 쓴다. `test:travel-chat`은 Chrome 또는 Edge에서 가입·36문항·재로그인·여행 친구와의 대화·추천·코스 선택·안내 스타일을 검사한다. 격리 계정의 실제 MCP 호출과 모바일·데스크톱 캡처는 `.verification` 아래에 남긴다.

## 처음 읽을 코드 5개

| 순서 | 파일 | 따라갈 질문 |
|---|---|---|
| 1 | [가입·로그인 화면](frontend/src/008_Auth.jsx) | 필수값과 선택 정보는 어떻게 검증해 보내는가? |
| 2 | [서버 진입점](backend/_004_main.py) | 가입 한 번으로 회원·세션·첫 초안을 어떻게 함께 만드는가? |
| 3 | [계정과 세션](backend/_002_accounts.py) | 비밀번호·쿠키·DB에 남는 값은 각각 어떻게 다른가? |
| 4 | [검증·채점·저장](backend/_003_assessments.py) | 문항 ID가 어떻게 단 하나의 회차와 12개 점수가 되는가? |
| 5 | [성향 프로필](frontend/src/010_Profile.jsx) | 저장된 66.666…점이 어떻게 도형의 꼭짓점과 화면의 67점이 되는가? |

검사 화면의 버튼부터 따라가려면 [응답과 위치 저장](frontend/src/009_Survey.jsx)을 열면 된다. [복습 가이드](STUDY_GUIDE.md)는 같은 데이터를 HTTP·DB·화면에서 대조한다. [파일 생성 순서](FILE_ORDER.md)는 전체 모듈과 수업 출처를, [작업 지침](AGENTS.md)은 다음 작업의 번호·범위를 정한다.
