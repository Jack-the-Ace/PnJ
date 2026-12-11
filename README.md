# PnJ · 서울 여행 수첩

11차 추가개발의 [사람 검수지](data/processed/phase11-extra/human-v1/review.html)는 브라우저에서 바로 열린다. 자리를 비우기 전 **초안 저장**을 누른다. 규칙·Qwen 비교 재현과 검수 봉인 명령은 [추가 실험 보고서](PHASE11_EXTRA.md)에 있다.

11차 감정·의도·공감 실험은 로컬 연구용 Python에서 진행했다. 개발 서버는 기존 `start.ps1`로 시작한다. 한국어 대화는 공통 해요체를 쓰며, 모델을 재학습하지 않아도 이용할 수 있다. 복습은 **091 데이터 → 092 감정 → 095·096/093 의도 → 094·100 공감 → 097 서비스 응답** 순서다. [실험 결과 및 재현](PHASE11_RESULTS.md) · [코드별 복습](STUDY_GUIDE.md)

## 미호와 서울 여행을 고르기

프로젝트 루트에서 `.\start.ps1`을 실행한다. 처음 가입하면 36문항에 답해 평소 성향 프로필을 만든다. 로그인한 홈에는 **평소 성향 프로필**과 **나를 위한 서울 여행** 두 카드가 보인다. [개발 화면](http://127.0.0.1:5173/)

1. **나를 위한 서울 여행 → 미호와 여행 찾기**를 누르고 기분을 이야기한다. 적고 싶지 않으면 **기분 생략**을 선택한다.
2. 시작일과 종료일을 고르거나 **아직 미정**을 누른다. 당일부터 3일까지 코스를 구성한다. 숙박과 날짜 사이의 이동은 별도 확인이 필요하다.
3. 여행 스타일에 원하는 활동·지역·피할 조건을 한 문장으로 답하고 **전송**한다. **스타일 생략**도 가능하다. 예를 들어 “관악구에서 산책하고 싶어”라고 입력하면 관악구 안에서 산책 근거를 찾는다.
4. 추천 카드에서 날짜별 장소 순서와 현재 마음·평소 성향을 반영한 이유를 읽는다. 최대 3개를 제시하며 조건을 지키는 후보가 부족하면 가능한 수와 이유를 보여 준다.
5. **이 코스 선택**을 누르면 저장된 계획이 P&J로 열린다. P 또는 J로 바꿔 같은 장소와 순서를 다른 방식으로 볼 수 있다. 다음 로그인에서는 **마이페이지 → 저장한 여행**으로 돌아온다.

Enter로 전송하고 Shift+Enter로 줄을 바꾼다. 대화 중 입력을 고치거나 연결 오류 후 같은 입력으로 다시 시도할 수 있다. 종료 명령은 `.\stop.ps1`이다. [실제 화면과 대화 사용법](PHASE10_UI.md) · [회원별 추천과 실패 사례](PHASE10_DIAGNOSIS.md)

“술을 마시며 춤추고 사람들과 어울리고 싶어”라고 말하면 음주와 자유 댄스의 근거가 한 장소에 있는지 검사한다. “술 없이 춤추고 싶어”와 “K-POP 안무를 배우고 싶어”도 각각 비교해 볼 수 있다. 여러 날 중 한 번만 원하는 활동은 가능한 날에 배치한다. “첫날은 클럽에서 춤추고 둘째 날은 전시를 보고 싶어”처럼 날짜별로 지정할 수도 있다. [실행 결과와 복습 순서](PHASE10_EXPERIENCES.md)

현재 추천은 필수·회피 조건을 통과한 여행을 **세 코스 모두 적합도순**으로 보여 준다. 날짜가 있는 코스에서는 **여행 날짜별 기상청 예보**를 펼쳐 방문지 대표 격자의 기온·강수확률과 발표시각을 확인할 수 있다. 로컬 서버는 루트 `.env`의 `KMA_WEATHER_KEY`를 사용한다. 예보 조회를 끄려면 같은 파일이나 서버 환경에 `PNJ_WEATHER_ENABLED=0`을 설정한다. 서버 환경에 설정한 값이 우선한다. 오프라인 키 설정 점검은 `.\.venv\Scripts\python.exe -X utf8 -m research._087_api_check`로 실행한다. [API별 인증·비용과 결과](PHASE10_API_READINESS.md)

직접 맞는 코스가 세 개보다 적으면 같은 필수·회피 조건을 통과한 가까운 경험이 메인에 들어간다. 각 카드에서 추천 적합도와 대안으로 제시한 이유를 확인한다. 메인 아래 **또 다른 선택**과 **뜻밖의 발견**도 **이 코스 선택**을 누르면 같은 P/P&J/J 안내로 이어진다. [실제 화면 및 추천 정책](PHASE10_FINAL.md) · [3,306개 기본 장소와 추천 후보 갱신 방법](PHASE10_BULK.md)

## 9차 코스 안내 복습

기존 [9차 코스 실습 화면](http://127.0.0.1:5173/#courses)도 로그인한 뒤 열 수 있다. 두 장소의 시간 계산을 복습하려면 “서울시립미술관 서소문본관 다음 덕수궁”을 입력하고, 미술관을 출발 장소로 고른다. 관람·이동·여유·예약과 날짜별 휴관 조건을 J에서 확인한다. 프런트 빌드 후 `npm.cmd --prefix frontend run test:courses`로 이 화면을 검사한다. [9차 사용법](PHASE9_UI.md) · [근거 자료](PHASE9_DATA.md) · [계산과 복습 순서](STUDY_GUIDE.md#9차-복습--저장한-코스-한-개를-세-화면으로-읽기)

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

Docker를 사용할 때는 7차와 같은 데이터 볼륨의 `/app/data/processed/tourism/`에 `recommendations.json`도 복사한다. 의미 검색에 필요한 공용 모델 파일은 컨테이너에서 `docker compose exec -T web python -m backend._060_semantic_search download`로 받아 같은 볼륨에 저장하고 `prepare`로 장소 벡터를 만든다. Docker 런타임은 이번 PC에서 미검증이다. [8차 실측](PHASE8_RESULTS.md) · [수집 재현](PHASE8_DATA.md) · [임베딩 준비](PHASE8_SEARCH.md) · [성향 가중치](PHASE8_SCORING.md)

### 서울 관광 후보 조회

프로젝트 루트에서 앱 가상환경의 의존성을 갱신하고 기존 개발 스크립트를 실행한다. 로그인 후 [7차 관광 후보 실습 화면](http://127.0.0.1:5173/#tourism)을 열거나 예전 ‘오늘의 마음’에서 해석 결과를 선택해 넘긴다. 장소·행사·자치구·날짜를 선택할 수 있다. 예를 들어 종로구의 2026-12-15 행사를 조회하면 해당 날짜를 포함하는 공식 표본이 나온다. 화면은 확보 시점의 자료를 사용한다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\start.ps1
```

종료는 `.\stop.ps1`이다. stdio MCP 서버는 요청을 처리하는 클라이언트가 시작하고 세션 종료 시 닫는다. 별도 포트나 AI 서버가 필요하지 않다. 분리된 테스트 DB로 브라우저 검증을 실행하려면 `npm.cmd --prefix frontend run build` 후 `npm.cmd --prefix frontend run test:tourism`을 사용한다. [수집·정제 재현](PHASE7_DATA.md) · [MCP·검색 실측과 그래프](PHASE7_RESULTS.md)

Docker에서는 기존 `/app/data` 영속 볼륨 안에 **정제한 공개 파일 한 개**를 공급한다. 기존 Compose로 서비스를 올린 뒤 아래 명령을 실행하면 다음 관광 조회부터 읽는다. 이미지에는 인증키·회원 DB·외부 원본을 포함하지 않는다. 이 PC에서 Docker 엔진 구동은 미검증이다.

```powershell
docker compose exec -T web mkdir -p /app/data/processed/tourism
docker compose cp ./data/processed/tourism/places.json web:/app/data/processed/tourism/places.json
```

6차 재개 실험은 Codex가 검수한 226건과 사람 승인 6건을 대조해 선정한 170/44건으로 진행한다. 사람 승인 전용 041과 AI 실험용 049는 별도 명령이다. 검수실에서는 **추가 확인 필요**인 문장만 골라 다시 볼 수 있다. 복습은 046의 사람 승인 권고 → 049의 `resolve`와 `experiment_bundle` → 041의 `train_adapter` → 042의 `score` → 051의 손실 그래프 순서다. [검수 결정과 질문](CODEX_REVIEW.md) · [실제 학습·평가와 사용 명령](PHASE6_QLORA.md) · [최초 기준 모델 비교](PHASE6_RESULTS.md)

### 개발자용 여행 발화 검수실

프로젝트 루트에서 아래 명령을 실행하고 같은 PC에서 [검수 화면](http://127.0.0.1:8765/)을 연다. 종료는 해당 터미널의 `Ctrl+C`다. 기존 앱은 종전대로 `.\start.ps1`과 `.\stop.ps1`로 실행·종료한다.

```powershell
.\.venv\Scripts\python.exe -m research._036_review_api
```

검수 서버는 시작할 때 설치된 프런트 의존성으로 화면을 빌드한다. 새 PC에서는 아래의 프로젝트 설치를 먼저 완료한다. 기본 포트가 사용 중이면 `--port 8766`을 붙이고 같은 번호로 접속한다. 학습·검증 220건은 일반 검수실에서 검토한다. 독립 평가 담당자는 [독립 평가 전용 창](http://127.0.0.1:8765/#final)을 열어 원문과 이전 요청으로 정답을 작성한다. [검수·승인 후 학습 명령과 복습 순서](PHASE5_REVIEW.md) · [4차 자료 재집계](PHASE5_AUDIT.md)

**4차 로컬 학습**에서는 AI Hub 한국어 두 자료와 영어 GoEmotions로 감정 분류기를 훈련했다. 연구용 발화와 가중치는 이 PC의 `data/` 아래에만 두며 웹앱을 시작할 때 로드하지 않는다. [실측 결과와 재현 명령](PHASE4_RESULTS.md) · [원본·전처리 통계](PHASE4_DATA.md) · [분류기 학습·평가](PHASE4_CLASSIFIERS.md)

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

백엔드 테스트는 `pyproject.toml`의 번호 규칙에 맞는 `tests/_NNN_test_*.py` 파일을 수집하고 격리 DB를 쓴다. `test:travel-chat`은 Chrome 또는 Edge에서 가입·36문항·재로그인·미호와의 대화·추천·코스 선택·안내 스타일을 검사한다. 격리 계정의 실제 MCP 호출과 모바일·데스크톱 캡처는 `.verification` 아래에 남긴다.

## 처음 읽을 코드 5개

| 순서 | 파일 | 따라갈 질문 |
|---|---|---|
| 1 | [가입·로그인 화면](frontend/src/008_Auth.jsx) | 입력한 네 값은 어떤 HTTP 요청이 되는가? |
| 2 | [서버 진입점](backend/_004_main.py) | 가입 한 번으로 회원·세션·첫 초안을 어떻게 함께 만드는가? |
| 3 | [계정과 세션](backend/_002_accounts.py) | 비밀번호·쿠키·DB에 남는 값은 각각 어떻게 다른가? |
| 4 | [검증·채점·저장](backend/_003_assessments.py) | 문항 ID가 어떻게 단 하나의 회차와 12개 점수가 되는가? |
| 5 | [성향 프로필](frontend/src/010_Profile.jsx) | 저장된 66.666…점이 어떻게 도형의 꼭짓점과 화면의 67점이 되는가? |

검사 화면의 버튼부터 따라가려면 [응답과 위치 저장](frontend/src/009_Survey.jsx)을 열면 된다. [복습 가이드](STUDY_GUIDE.md)는 같은 데이터를 HTTP·DB·화면에서 대조한다. [파일 생성 순서](FILE_ORDER.md)는 전체 모듈과 수업 출처를, [작업 지침](AGENTS.md)은 다음 작업의 번호·범위를 정한다.
