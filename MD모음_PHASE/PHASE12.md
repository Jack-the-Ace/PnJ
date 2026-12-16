# PnJ 12차 · 여행 친구

## 12차-1 회원별 여행 친구 선택

**선택·저장·복원 준비 완료. 최종 초상화 적용은 0/4명이다.** 유리 → 민 → 미아 → 준 순서로 표시한다. 이름과 표식으로 먼저 쓸 수 있다. 등록된 친구가 없으면 ‘PnJ 여행 친구’로 시작한다. 친구의 외형만 고르며 공감 표현과 여행 조건은 기존 대화 흐름에서 결정한다.

[11차 인계](PHASE11_FINAL_PLUS2.md#12차-인계) · [마지막 점검](PHASE11_FINAL_PLUS2.md#11차-최종-점검-및-12차-진입-준비) · [인계 보충](PHASE11_FINAL_PLUS2.md#12차-인계-보충)

### 사용 방법과 화면

마이페이지의 **나의 여행 친구** 또는 첫 대화·추천 아래의 **친구 변경**을 누른다. 네 이름 중 하나를 누르면 현재 친구와 미리보기를 비교할 수 있다. **저장**하면 바로 바뀐다. **취소**나 Esc는 원래 친구를 유지한다. **기본으로 돌아가기**를 누른 뒤 저장하면 미선택으로 돌아간다. 다음 로그인에도 같은 친구가 나온다. 가입 때 묻지 않고 대화 원문이나 입력 초안을 계정에 저장하지 않는다.

아래는 실제 Chromium에서 개인 정보 영역을 제외하고 찍은 화면이다. 왼쪽은 키보드로 유리를 고른 상태, 오른쪽은 준이 적용된 상태에서 미아를 미리 보는 모습이다. 캡처와 JSON은 프로젝트의 Git 제외 폴더 `.verification/phase12/`에 있다. 이 폴더가 없는 별도 체크아웃에서는 검증 명령으로 새 증거를 생성한다.

| PC 1366×920 | 모바일 모사 390×844 |
|---|---|
| ![한국어 PC 선택 창](../.verification/phase12/browser/handoff-vW3AGM/pick-pc-ko.png) | ![한국어 모바일 선택 창](../.verification/phase12/browser/handoff-vW3AGM/pick-mobile-ko.png) |
| ![PC에서 유리와 첫 대화](../.verification/phase12/browser/handoff-vW3AGM/chat-pc-ko.png) | ![모바일에서 민과 추가 대화](../.verification/phase12/browser/handoff-vW3AGM/refine-mobile-ko.png) |

| 확인 위치 | PC | 모바일 모사 |
|---|---|---|
| 영어 선택 | [네 카드](../.verification/phase12/browser/handoff-vW3AGM/pick-pc-en.png) | [2×2](../.verification/phase12/browser/handoff-vW3AGM/pick-mobile-en.png) · [저장 실패와 재시도](../.verification/phase12/browser/handoff-vW3AGM/retry-mobile-en.png) |
| 마이페이지 | [한](../.verification/phase12/browser/handoff-vW3AGM/me-pc-ko.png) · [영](../.verification/phase12/browser/handoff-vW3AGM/me-pc-en.png) | [한](../.verification/phase12/browser/handoff-vW3AGM/me-mobile-ko.png) · [영](../.verification/phase12/browser/handoff-vW3AGM/me-mobile-en.png) |
| 첫 대화 | [영](../.verification/phase12/browser/handoff-vW3AGM/chat-pc-en.png) | [한](../.verification/phase12/browser/handoff-vW3AGM/chat-mobile-ko.png) · [영](../.verification/phase12/browser/handoff-vW3AGM/chat-mobile-en.png) |
| 추가 대화 | [한](../.verification/phase12/browser/handoff-vW3AGM/refine-pc-ko.png) · [영](../.verification/phase12/browser/handoff-vW3AGM/refine-pc-en.png) | [영](../.verification/phase12/browser/handoff-vW3AGM/refine-mobile-en.png) |
| 기존 여행 복원 | [저장 근거](../.verification/phase12/browser/handoff-vW3AGM/restored-pc.png) | [저장 근거](../.verification/phase12/browser/handoff-vW3AGM/restored-mobile.png) |

### 회원 저장과 데이터 보호

- 001 `initialize`가 004의 정상 기동 때 회원 표에 없는 열만 추가한다. 추가하는 열 전체를 한 트랜잭션으로 묶어 중간 오류가 나면 취소한다. 회원 식별자와 기존 값은 그대로 둔다. 11차 열이 있으면 선택형 `avatar_id TEXT`만 더한다. 기존 행의 기본값은 NULL이다.
- 004의 `GET /api/me/avatar`, `PATCH /api/me/avatar`는 002에서 로그인한 본인만 처리한다. 서버가 읽은 세션과 탭이 예상한 회원 번호를 대조한다. 번호는 조회 대상을 정하는 수단으로 쓰지 않는다. 응답은 `avatar_id` 하나이며 캐시하지 않는다. 프로필 다섯 항목을 전송하지 않는다.
- `{}`는 유지, `{"avatar_id":"mia"}`는 선택, `{"avatar_id":null}`은 초기화다. 211의 활성 ID만 허용한다. 임의 값·과거 비활성 ID·URL·경로·여분 필드·회원 지정은 거절한다. DB에 남아 있는 알 수 없는 값은 화면에 공통 표식으로 보여 주고 자동 정리하지 않는다.
- 007에서 로그인 회원 ID별로 212의 공유 상태를 구분한다. 저장 확인 전에는 미리보기만 바뀐다. 저장 중 중복 요청을 막고, 탭끼리는 변경 사실만 알린 후 서버를 다시 읽는다. 로그아웃·계정 교체 때는 요청을 취소하고 늦게 온 결과를 무시한다. 006에서 취소된 요청과 이전 회원의 지연된 401이 새 세션을 닫지 않게 했다. 시간 제한은 12초다. 통신이 끊긴 경우 마지막 확인값을 표시하며 같은 값을 다시 저장할 수 있다. 클라이언트의 취소가 서버 커밋까지 되돌린다는 보장은 없다.

| DB 구분 | 실제 확인 결과 |
|---|---|
| 실사용 `data/pnj.sqlite3` | 작업 전후 회원 표 4열. 11차 5열과 12차 1열 모두 적용 전이다. 기동 시험은 여기서 하지 않았다. |
| 검수 `data/review/phase5/reviews.sqlite3` | 두 원본을 읽기 전용으로 열어 SQLite 백업을 별도로 확보했다. 회원·검수 원본과 백업의 무결성 정상, 외래 키 문제 0건. 두 원본의 작업 전후 SHA-256 일치. |
| [회원 백업의 격리 복사본](../.verification/phase12/migration.json) | 4→10열 전환 후 두 번 초기화했다. 회원·세션·검사·여행 후보·저장 계획 5개 표의 기존 열과 모든 행을 메모리에서 대조했다. 기존 행의 추가 열은 모두 NULL이었다. |
| [중단 재현용 별도 복사본](../.verification/phase12/interruption.json) | 10열 생성 직후 예외를 일으켰다. 4열과 전체 원래 행으로 돌아온 뒤 초기화 2회 성공. |
| 합성 DB와 계정 | 206에서 구버전 4열·11차 9열·새 DB·적용 후 10열의 중단과 재실행, 로그인, 타인 접근 거절, MBTI 삭제·기존 계획 보존, 커밋 직전 고의 실패와 재시도를 점검했다. |

실사용 전에는 현재 DB의 일관된 백업을 다시 확보하고 운영자가 기존 방식으로 정상 서버를 시작한다. 자동 전환 뒤 10열, 무결성과 외래 키를 확인한다. 초기화 실패 시 서버를 멈추고 기존 열과 백업부터 대조한다. 원본에 시험용 값을 넣지 않는다. 검증용 회원 DB 복사본도 개인정보이므로 공유·커밋하지 않는다.

### 15가지 조합과 기존 기능

[214 실행 기록](../.verification/phase12/matrix-bcbed59d3848497280891bfe8a6bc7de.json)은 같은 합성 계정의 36개 응답·12축, 같은 여행 요청과 후보 자료를 사용했다. 한영 첫 공감, 환영 문구, 후속 감정 발화, 조건과 추천, P&J 저장 및 재조회까지 대조했다. 임시 후보 ID, 새 계획 ID와 생성 시각만 가변값으로 분리했다. 장소 ID와 순서, 점수, 일정, 근거, 저장 내용은 그대로 비교했다.

| 말투 | 미선택 | 유리 | 민 | 미아 | 준 | 대화 묶음 SHA-256 앞 9자리 |
|---|---|---|---|---|---|---|
| 기본 | 일치 | 일치 | 일치 | 일치 | 일치 | `65e3809f4` |
| T | 일치 | 일치 | 일치 | 일치 | 일치 | `cc2a0a281` |
| F | 일치 | 일치 | 일치 | 일치 | 일치 | `280807a75` |

같은 말투에서 친구를 바꿨을 때 대화 차이 0/15, 모든 조합에서 여행 결과 차이 0/15였다. 여행 결과 지문은 `cd466512f` 한 종류였다. 저장 직후와 모든 변경을 마친 뒤 15개 계획을 재조회해 원래 값과 대조했다. 말투별 표현 차이는 기존 002 `tone`과 209 `render`에서 온다. 감정 추론과 40/25/20/15 가중치를 변경하지 않았다.

실제 FastAPI TestClient → 073 LangGraph → 068·062 → 054·053 자체 MCP를 거쳤다. 후보 30회, 주변 135회, 총 165회다. 이 입력은 메인 3개, 추가 2개, 뜻밖의 발견 0개였다. 메인은 `129833 → 3416133`, `130924 → 2733965`, `2764323 → 3442723` 순서였다(모두 `kto:` 접두사). 세 적합도는 각각 44.52%였다. 이 시나리오에서의 동일성 검사이며 모든 대화에 대한 공감 품질 평가는 아니다.

### 최종 이미지 제작과 연결

승인된 **정사각형 4장**이면 시작할 수 있다. 현재 선택 창과 작은 표식 모두 원형으로 보인다. 선택 카드 안에서 PC 약 96px, 모바일 약 66px, 대화에서는 약 52px와 43px이므로 전신보다 얼굴과 어깨가 잘 보이는 구도를 권한다. 아래 크기와 여백은 제작 제안이며 사진에서 성격이나 여행 취향을 추정하지 않는다.

| 순서·영구 ID | 승인본 저장 폴더(프로젝트 기준) | 권장 파일명 | 크기·비율 | 배경·안전 여백 | 211 등록 위치 |
|---|---|---|---|---|---|
| 1 유리 Yuri · `yuri` | `frontend/public/friends/` | `yuri-v1.webp` | 1024×1024, 1:1 | 투명 또는 피치, 사방 15% 안쪽에 볼의 별 포함 | `yuri`의 `card` |
| 2 민 Min · `min` | `frontend/public/friends/` | `min-v1.webp` | 1024×1024, 1:1 | 투명 또는 하늘색, 사방 15% | `min`의 `card` |
| 3 미아 Mia · `mia` | `frontend/public/friends/` | `mia-v1.webp` | 1024×1024, 1:1 | 투명 또는 라벤더, 사방 15% | `mia`의 `card` |
| 4 준 Jun · `jun` | `frontend/public/friends/` | `jun-v1.webp` | 1024×1024, 1:1 | 투명 또는 딥그린, 사방 15% | `jun`의 `card` |

- PNG도 같은 방식으로 등록한다. 중요한 눈·입·머리 윤곽은 가운데 지름 70%의 원 안에 두고, 이름·테두리는 화면에서 표시한다. 작은 표식에서만 별도 구도가 필요하면 `yuri-chat-v1.png`처럼 512×512 이미지를 추가한다. 표정별 파일은 이번에 필요 없다.
- **공개 폴더에는 승인된 파일만** 넣는다. Vite는 `public` 안의 파일을 정적 배포물로 복사하므로 실험본은 그곳에 두지 않는다. 빈 폴더가 없는 체크아웃에서는 위 폴더를 만든다. [211 목록](../frontend/src/211_travel_friends.json)의 해당 ID에서 예를 들어 `"card": "yuri-v1.webp", "chat": null`로 바꾼다. 대화용이 비면 선택용을 재사용한다. 다른 구도가 필요할 때만 `"chat": "yuri-chat-v1.png", "chatPosition": "50% 40%"`를 사용한다. 선택용 위치 키는 `cardPosition`이다. 실제 파일명 대소문자까지 일치시킨다. 영문·숫자·밑줄·하이픈과 소문자 확장자 png/webp를 쓴다.
- 교체할 때는 같은 ID를 유지하고 `yuri-v2.webp`처럼 파일 참조만 갱신한다. 새 캐릭터를 추가한다면 새 ID·한영 이름·순서·활성 여부·색·두 표식·이미지 키 한 행을 추가한다. 206의 운영 인원 검사와 215의 배치 기대값도 그 시점에 갱신한다. 회원 표는 바꾸지 않는다.
- `frontend`에서 `npm run lint`, `npm run build`를 실행한다. 수동 배포에도 211 파일과 `frontend/dist`를 함께 포함한다. 서버는 기동 때 활성 ID를 읽으므로 목록을 바꾼 뒤 API를 재기동한다. `node tests/014_flow.mjs --friends --final-handoff --voice`로 새 회원과 그림 파일 디코딩을 검사하고 아래 표의 화면에서 잘림·표정·대비·크기를 직접 다시 본다. 실제 얼굴의 품질과 잘림은 이번에 확인할 수 없었다.

**원본 점검.** [11차의 다섯 PNG 기록](PHASE11_FINAL_PLUS2.md#12차-인계-보충)은 그대로 보존했다. 착수 시 `frontend/src/images/Avatar/`에는 당시의 다섯 파일이 보이지 않았고 `Mia1.png` 한 장이 있었다. 작업 중 같은 SHA-256(`a4791e2e1707…`)의 `Mia_1.png`와 다른 지문의 `Yuri_1.png`가 확인됐다. 이름 변화의 주체는 추정하지 않는다. 어느 파일도 직접 이동·개명·생성·삭제하거나 캐릭터에 배정하지 않았다. Vite 개발 서버에서 두 초안의 직접 경로가 허용되지 않음을 확인했다. 빌드에도 초상화가 포함되지 않았다.

### 검증 결과

| 실행 | 기존 통과 | 신규 통과 | 실패 | 건너뜀 |
|---|---:|---:|---:|---:|
| [백엔드](../.verification/phase12/b1.txt) | 562 | 10 | 0 | 0 |
| [연구](../.verification/phase12/r1.txt) | 145 | 0 | 0 | 0 |
| 합계 | 707 | 10 | 0 | 0 |

백엔드 572건에 206의 신규 9건과 214의 조합 시험 1건을 포함했다. 조합 15개를 별도 15건으로 더하지 않았다. 백엔드 의존성 경고 3건(Starlette/AnyIO, Authlib, LangChain의 Python 3.14 호환 안내)이 남았다. [ESLint](../.verification/phase12/lint3.txt) 오류·경고 0, [빌드](../.verification/phase12/build3.txt) 성공. Docker 구성은 반영했고 컨테이너를 별도로 빌드하거나 배포하지 않았다.

PowerShell에서 프로젝트 루트 기준으로 실행했다. 테스트 전용 DB와 오프라인 설정을 사용했다. 브라우저 검증의 014는 다시 매 실행별 임시 폴더를 만들어 서버 포트와 DB를 분리하고 종료 시 서버가 닫혔는지 확인한다.

```powershell
$env:PNJ_DB_PATH = "$PWD\.verification\phase12\isolated.sqlite3"
$env:PNJ_WEATHER_ENABLED = "0"
$env:LANGSMITH_TRACING = "false"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:USE_TF = "0"
$env:PNJ_AVATAR_MATRIX_REPORT = "1"
.\.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short
Set-Location frontend
npm run lint
npm run build
node tests/014_flow.mjs --friends --final-handoff --voice
node tests/014_flow.mjs --friends --chat
```

| 경로 | 확인 결과 |
|---|---|
| [인계·말투](../.verification/phase12/browser4.txt) · [여행 대화](../.verification/phase12/browser5.txt) | Chromium 159.0.8154.107, 실제 로컬 FastAPI와 자체 MCP·LangGraph. 한영 가입·프로필 수정·로그인, 36문항 이어하기와 12축, 추천·재추천·다일, P/P&J/J 전환, 선택한 여행 저장과 재로그인 복원, 타인 접근 거절. 외부 날씨는 비활성화했다. |
| [선택 흐름](../.verification/phase12/browser/handoff-vW3AGM/friends.json) | 미선택 → 유리 저장 → 새로고침·재로그인 → 민 → 미아 미리보기 후 취소 → 준 → 초기화 → 미아 저장. 5상태 새로고침 복원, 홈·저장 여행·마음 화면 이름 반영, 취소와 저장 후 포커스, 방향키·Space·Enter·Esc, 터치, 두 계정·두 탭 확인. 별도 탭에서 A의 조회를 지연한 채 B로 전환해 A의 선택이 섞이지 않았다. |
| [대화 보존](../.verification/phase12/browser/browser-EBcrBa/friends.json) | 첫 입력과 추가 입력을 작성하던 중 변경했다. 추가 대화 변경 전후 대화 기록·카드 ID와 문구·페이지 스크롤이 같았다. 추천 호출은 처음 1회, 사용자가 추가 입력을 보낸 뒤 1회로 친구 변경에 따른 호출 0회였다. |
| 화면 | 각 실행에서 두 언어·두 화면 크기의 선택 창, 마이페이지, 첫 대화, 추가 대화 16개와 재시도·320×600 글자 125% 총 18개 측정. 페이지와 대상 요소 가로 넘침 최댓값 0px. PC 4열, 390px 2×2, 아주 좁은 화면은 1열과 내부 스크롤. 색만으로 구분하지 않고 이름·체크·초점 테두리를 병기했다. CSS 색값으로 계산한 표식 글자 대비는 6.61:1 이상이다. 실물 스마트폰이나 화면낭독기 사용성 시험은 하지 않았다. |
| 장애·모의 | 설정 조회와 저장에 각각 모의 503을 주고 재시도했다. 저장 실패 때 이전 값과 미리보기가 남았다. 늦게 도착한 저장을 더블클릭해도 PATCH는 1회였다. 206의 DB 커밋 실패는 별도 시험이다. |
| 이미지·확장 | 운영 설정의 친구 이미지 요청은 0회였다. 215의 메모리 빌드에서만 시험용 PNG, 404 WebP, 임시 다섯 번째 항목과 모의 설정 API를 썼다. 실패한 각 표시부가 그림을 내려놓고 이름과 표식으로 복귀했다. 미리보기와 마이페이지·대화의 별도 표시까지 실패 요청은 총 6회였다. 같은 표시부의 무한 재시도는 없었다. 친구 전환 후 성공한 그림을 다시 표시했고 마이페이지 약 57.6px, PC 대화 52px의 원형 영역 위치와 크기가 같았다. 206도 메모리에서만 다섯 번째 ID의 API 저장과 비활성화를 시험했다. |

**발견한 문제와 재확인.** 초기 빌드에서 React 효과의 요청 함수 의존성 경고가 나와 회원별 함수를 안정화했다. 첫 캡처에서 마이페이지의 제목·버튼 여백이 선택 창에 상속돼 안내가 너무 크고 두 버튼이 멀어졌다. 적용 범위를 카드 바로 아래로 제한했다. 프로필 등 이전 회원 설정 요청의 늦은 오류가 새 세션을 닫을 가능성도 줄였다. 수정 후 두 브라우저 명령과 린트·빌드를 다시 확인했다.

### 원본과 데이터셋 후속 기록

작업 전 Git 상태와 차이, 파일 지문을 보관했다. 11차 때부터 미추적 상태였던 소스도 시작 지문에 있으면 수정으로 센다. [보호 대조 결과](../.verification/phase12/checked.json)에서 11차 지문 목록 중 모델·어댑터 95개, 캐시 718개, 관광 외부 자료 789개, 관광 처리·사람 검수 관련 16개, 자체 자료 11개, 백엔드 자료 7개, 비공개 연습본 2개 등 1,638개가 일치했다. 작업 전과 대조한 장소 그림 10개도 그대로다. 대용량 외부 말뭉치는 다시 전수 처리하지 않았다. human-v1·v2, H27 보류, 발표 자료와 학습 결과는 수정하지 않았다.

186의 `PNJ_DATASETS_ROOT`는 확인한 실행 환경에서 미설정이었다. 기본 경로 `C:\Users\mbc\Desktop\PnJ_DataSets`에서 아래 네 폴더를 읽기 전용으로 확인했다. AI Hub 수치는 [11차 최종보강 1](PHASE11_FINAL_PLUS1.md)의 기존 분석 결과다.

| 자료와 실제 폴더 | 확보·확인 범위 | 서비스 활용 | 이번 학습 |
|---|---|---|---|
| 114 · `AI_Hub_한국어 SNS 데이터` | 확보. 1,799,996대화, 15,036,588말차례, 28,998,962발화 분석 | 짧은 정정·유지 문맥의 193·170 처리에 참고. 원문 응답을 복사하지 않는다. | 없음 |
| 71614 · `AI_Hub_문화 게임 용어 말뭉치` | 확보. 용어 90,433건, 실제 용례 385,452건 | 175에 자체 작성한 표현 18개 포함 총 119개, 조건부 62개. 용어집 정의를 배포하지 않는다. | 없음 |
| 71678 · `AI_Hub_일상대화 한국어 멀티세션` | 확보. 55,355쌍 중 720쌍·2,160세션의 연결을 표본 연구. 별도 시험 구획 미확인 | 연구 보관. 영구 대화 기억에 연결하지 않았다. | 없음 |
| 국립국어원 · `모두의말뭉치_메신저말뭉치` | 사용자 승인·다운로드 완료. 로컬 v2.0 폴더와 표본 확인 | 서비스 미반영. 중복·출처를 구분해 이후 연구에 활용한다. | 없음 |

국립국어원 폴더에는 **CSV 1개 386,918,937바이트, JSON 3,836개 223,035,636바이트, PDF 3개 391,291바이트**가 있다. 총 3,840개, 610,345,864바이트다.

- CSV는 `NIKL_MESSENGER_CSV/NIKL_MESSENGER_CSV_메신저 말뭉치/NIKL_MESSENGER_v2.0.csv`다. 이름 없는 인덱스를 포함해 14열이고 화자 정보가 사전 모양의 문자열로 들어 있다.
- JSON은 `NIKL_MESSENGER_v2.0_JSON/NIKL_MESSENGER_v2.0/국립국어원 메신저 말뭉치(버전 2.0)/`에 있다. 파일과 문서의 ID·메타데이터, `document[]` 안의 `utterance[]`에 발화 ID, 화자 ID, 시각, 원표기와 정리 표기가 있다.
- CSV 앞 2,048행을 파일·문서·발화 ID로 JSON 9개 파일의 9개 문서에 연결했다. 해당 발화 ID는 서로 달랐고 화자·시각·원표기·정리 표기가 2,048/2,048 일치했다. 두 형식에서 같은 발화를 저장한 표본이다. 전체 중복 여부나 별도 독립 자료 여부를 이 표본으로 확정하지 않는다. 추후 같은 원 대화와 두 형식을 한 묶음으로 유지하고 이용 범위부터 확인한다. 원문을 보고서나 서비스에 옮기지 않았다. 신규 학습 및 가중치 업데이트 0회다.

### 실제 변경 파일과 복습

프로젝트 작업 파일 기준 **추가 6, 수정 21, 삭제 0**이다. 사용자 작업 중 보인 초안 경로 변화와 자동 빌드·검증 산출물은 제외했다. 마지막 215, 다음 216이다.

| 구분 | 경로 및 역할 |
|---|---|
| 추가 3 | `frontend/src/211_travel_friends.json` 이름·순서·표식·허용 목록, `212_TravelFriend.jsx` 설정·미리보기·공통 표시, `213_friend.css` 반응형 카드와 표식 |
| 추가 3 | `tests/_214_test_avatar_matrix.py` 15조합, `frontend/tests/215_travel_friend.mjs` 격리 화면·이미지 시험, `MD모음_PHASE/PHASE12.md` 이 보고서 |
| 수정 4 | `backend/_001_database.py` 추가 열, `_002_accounts.py` 본인 확인과 선택 검증, `_004_main.py` 전용 API, `tests/_206_test_member.py` 회원·DB 회귀 |
| 수정 7 | `frontend/src/006_api.js` 지연 오류, `007_App.jsx` 회원별 공유·홈, `010_Profile.jsx` 설정 입구, `012_styles.css` 이전 고정 표식 정리, `017_Mind.jsx` 마음·해석, `070_Courses.jsx` 저장 여행의 대화 링크, `074_TravelChat.jsx` 첫 대화와 추가 대화 |
| 수정 5 | `frontend/tests/014_flow.mjs` 두 계정·실행 경로, `075_travel_chat.mjs` 기본 이름 반영, `frontend/vite.config.js` 초안 경로 차단, `Dockerfile` 서버용 211 포함, `.dockerignore` 원본 제외·승인 이미지 경로 |
| 수정 5 | [AGENTS](../AGENTS.md) 서비스 원칙, [README](../README.md) 사용과 실행, [FILE_ORDER](../FILE_ORDER.md) 생성 순서, [STUDY_GUIDE](../STUDY_GUIDE.md#12차-여행-친구-복습) 수업 연결, [IMPLEMENTATION_STATUS](../IMPLEMENTATION_STATUS.md) 검증 범위 |

수업 원본은 읽기만 했다. 00_Remind에서 이름에 NOTE·zz가 들어가는 파일을 대소문자 무관하게 제외했다. 아래 순서로 자료와 적용부를 대조하면 된다.

1. `01_Python/01_basic.py` 56~95행의 목록·사전·집합과 121~128행 예외 처리 → 211·002의 목록, 206의 중단 시험, 214·215의 비교.
2. `08 LangGraph AI Agent/04 multi-agent.py` 86~90행의 입력 제한 → 002의 `AvatarPatch`. 211과 중복되는 고정 ID 목록을 만들지 않았다.
3. 같은 수업 `02 langgraph_conditional_edge.py` 94~116행의 조건 분기 → 073·074의 후속 상태와 214의 검증. 212의 회원별 공유 상태, 탭 통신, 모달과 213의 반응형 배치는 이 화면에 필요한 브라우저 기능이다.
4. `09 MCP 연동/01 github_mcp_client.py` 35~54행의 세션과 도구 조회 → 054·053을 통과한 214의 대조. `03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb` 14·21·23셀(1부터)은 표본 열과 형식 확인에 참고했다.

### 12차-2 인계

- [211](../frontend/src/211_travel_friends.json)에서 고른 ID를 [212](../frontend/src/212_TravelFriend.jsx)의 `FriendProvider`가 관리한다. `FriendSetting`은 설정 입구, `Picker`는 임시 선택, `Mark`와 `Portrait`는 크기가 고정된 표시부다. 선택 결과로 [074](../frontend/src/074_TravelChat.jsx)의 `TravelChat`을 다시 마운트하지 않는다. `Messages`의 원래 문구, 추천 상태와 계획은 그대로 둔다.
- 이후 표정을 검토할 때는 `step`(기분·날짜·여행 스타일·결과), `busy`(대기 중인 요청), `result.status`(완료·보류·오류), 후속 응답의 `dialog.action`, `keep_result`를 먼저 확인한다. 이전 카드를 유지한 턴의 `dialog.action`은 응답 처리 시점에만 있을 수 있다. 이를 과거 결과 카드에서 역추정하지 않는다.
- 현재 탭의 `mood.state.emotions`, `talk_cues`, 최신 `mood_update`는 일부 단서다. 117·193의 당사자·시점과 명시·추론 구분이 화면에 전부 전달되지는 않는다. 본인의 현재 감정이 분명하지 않거나 타인·인용·과거·희망·추론뿐이면 중립을 기본으로 한다. 신뢰도 수치를 생성하지 않는다. 친구와 말투는 계속 분리한다.
- 실제 이미지가 승인되면 211 등록 → 빌드·기동 → 작은 표식과 선택 카드의 두 언어·두 크기 확인 → 206·214·215 재실행 순서로 진행한다. 표정·동작·애니메이션·음성·관계 설정·관리자 업로드는 구현하지 않았다.

## 12차-2A

### 여행 친구가 앞으로 나오는 선택 화면

**선택 화면과 회원별 복원 검증을 마쳤다. 서비스에 연결된 사진은 유리·미아의 정면 2장이고, 전신 실사진은 0장이다.** 민과 준도 이름과 고유 색상 표식으로 똑같이 선택할 수 있다. 12차-1의 결과는 당시 기록으로 남긴다.

PC에서는 왼쪽 명단을 유리·민·미아·준 순으로 고정했다. 이름이나 뒤쪽 친구를 누르면 방금 고른 친구가 앞으로 오고 이전 친구는 그 자리로 물러난다. 앞자리를 화면 폭의 43%에 두고 왼쪽 한 명, 오른쪽 두 명의 공간을 확보했다. 서울 산과 강, 다리와 탑을 선과 면으로 그렸다. 다른 게임의 이미지·아이콘은 포함하지 않았다. 모바일에서는 미리보기를 크게 보여 주고 아래에 네 명의 선택지를 고정된 순서로 둔다.

| 단계 | PC 1366×920 | 모바일 모사 390×844 |
|---|---|---|
| 변경 전 | [같은 작업에서 다시 찍은 네 카드](../.verification/phase12/browser/browser-ZXbHdH/pick-pc-ko.png) | [두 줄의 카드](../.verification/phase12/browser/browser-ZXbHdH/pick-mobile-ko.png) |
| 변경 후 | ![미아가 앞으로 나온 선택 창](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-mia.png) | ![유리와 네 개의 썸네일](../.verification/phase12/browser/handoff-2cQmH9/lineup-mobile-yuri.png) |
| 전신 모의 | ![투명 도형 네 개 중 준을 선택한 시험](../.verification/phase12/browser/handoff-2cQmH9/body-pc-jun.png) | ![시험 도형으로 본 미아 자리](../.verification/phase12/browser/handoff-2cQmH9/body-mobile-mia.png) |

- **선택**은 미리보기만 바꾼다. 처음 보는 유리를 그대로 저장하지 않는다. 위의 미리보기와 아래의 현재 여행 친구를 대조하고 **이 친구와 함께하기**를 눌러야 서버에 저장된다. **기본으로 돌아가기 → 기본으로 저장**은 `null`을 보낸다. 취소·닫기·Esc는 임시 변경을 버리고 열기 버튼으로 초점을 되돌린다. 저장 중 중복 제출을 막고 [실패 시 재시도](../.verification/phase12/browser/handoff-2cQmH9/retry-mobile-en.png)를 제공한다.
- 212의 `FriendProvider`와 기존 004의 본인 전용 `/api/me/avatar`를 그대로 이용했다. 010 [마이페이지](../.verification/phase12/browser/handoff-2cQmH9/me-pc-ko.png), 074 [첫 대화](../.verification/phase12/browser/handoff-2cQmH9/chat-mobile-ko.png)와 [추가 대화](../.verification/phase12/browser/handoff-2cQmH9/refine-pc-ko.png)에서 같은 `FriendSetting`을 연다. 일반 대화에서는 유리의 환한 미소를 작은 원 안에만 표시한다. 새 감정 판정이나 사연별 표정, 음성, 성격은 추가하지 않았다.
- [PC 영어](../.verification/phase12/browser/handoff-2cQmH9/pick-pc-en.png) · [모바일 영어](../.verification/phase12/browser/handoff-2cQmH9/pick-mobile-en.png) · [300ms 전환의 시간상 중간 화면](../.verification/phase12/browser/handoff-2cQmH9/switch-half.png). 좌우 위치·크기·발 위치가 함께 바뀐다. 3개 후면 초상의 크기는 앞의 74%, 77%, 71%이고 채도는 기본의 68%다. 모바일은 280ms로 크기를 바꾼다. 동작 줄이기를 켜면 즉시 전환한다. 자동 순환은 없다.

### 공개 사진과 교체 절차

`frontend/src/images/Avatar/`는 원고 보관 위치다. **공개가 승인된 파일만** `frontend/public/friends/`에 둔다. 이 폴더는 Vite가 그대로 빌드에 복사하므로 시안과 시험 파일을 두지 않는다. 표시 설정은 [211 목록](../frontend/src/211_travel_friends.json)의 `card`, `chat`, `fullBody`다. 파일명 대소문자까지 맞춘다. 서버에 저장하는 값은 계속 고정 ID 한 개다.

작업 공간에서 열어 본 정면 원본은 두 장 모두 배경이 있는 RGB PNG 1254×1254다. 유리의 핑크 리본·볼의 별·코랄 가디건, 미아의 긴 흑발·아이스블루 원숄더 드레스와 크기를 대조했다. 12차-1에서 확인한 미아의 이전 원고와 현재 파일의 지문이 다르다. 공개 사본은 현재 PNG와 바이트 단위로 일치한다. 별도의 `Yuri_1.webp`와 `Mia_1.webp` 첨부 원본은 작업 환경에서 찾지 못해 WebP와 픽셀 단위 동일성은 확인하지 못했다.

| 친구와 ID | 실제 공개 경로 또는 준비할 정면 | 초상 / 원형 프로필 (x%, y%, 배율) | 선택적 대화용 제안 | 전신 제안 · 현재 모두 미등록 |
|---|---|---|---|---|
| 유리 `yuri` | `frontend/public/friends/Yuri_1.png` · 2,387,021바이트 | 50, 2.3, 1 / 50, 1.5, 1.32 | `Yuri_chat.webp` 차분한 정면 우선 | `Yuri_full.webp` |
| 민 `min` | 하늘색 표식 · 준비할 파일 `frontend/public/friends/Min_1.png` | 50, 0, 1 / 50, 0, 1 임시 | `Min_chat.webp` | `Min_full.webp` |
| 미아 `mia` | `frontend/public/friends/Mia_1.png` · 1,989,101바이트 | 50, 1.5, 1 / 51, 7.4, 1.47 | `Mia_chat.webp` | `Mia_full.webp` |
| 준 `jun` | 딥그린 표식 · 준비할 파일 `frontend/public/friends/Jun_1.png` | 50, 0, 1 / 50, 0, 1 임시 | `Jun_chat.webp` | `Jun_full.webp` |

1. **정면과 대화용**은 같은 공개 폴더에 1:1 PNG 또는 WebP로 둔다. 정면은 1254×1254 권장, 상단 5~8%와 양옆 약 10%를 여유로 두고 원형에서 눈이 위에서 약 42%에 오도록 확인한다. 표의 `portrait`와 `profile`은 각각 아치와 원 안에서 가로 중심·위쪽 이동량·확대율을 조절한다. 현재 두 원고는 머리 위가 좁아 아치에서 위쪽 여백을 조금 늘렸다. `chat`을 비우면 원형에는 `card`를 사용한다. 예를 들어 민 정면이 승인되면 `min` 항목의 `card`를 `"Min_1.png"`로 바꾼다.
2. **전신**은 2:3, 예를 들어 1024×1536의 투명 PNG/WebP를 권장한다. 위 5~8%, 양옆 8~10%, 발 아래 약 4%를 투명하게 남기고 신발 끝의 높이를 위에서 96% 근처에 맞춘다. 네 명 모두 `bodyScale: 1`, `footOffset: 0`부터 시작한다. 크기는 0.70~1.06배, 발 위치는 -4~5% 범위로 제한하며 양수면 위로 이동한다. 손끝·신발이 잘리지 않게 전체를 틀에 맞추고 그림자는 화면에서 그린다. 좌우 반전 없이 앞뒤에 같은 사진 한 장을 쓴다.
3. 네 장을 모두 승인한 다음 각 `fullBody`에 파일명을 적고 211의 `fullBodyMode`를 `true`로 바꾼다. 212 `readyBody`는 열리는지 확인하고 48×48 표본에서 거의 투명한 픽셀과 충분히 불투명한 픽셀이 각각 48개를 넘는지 확인한다. 이는 빈 그림·불투명 배경을 거르는 보조 검사다. 실제 누끼 경계, 손과 발, 시선과 비율은 실사진으로 다시 확인해야 한다. 한 명이라도 미등록·실패하면 전원이 아치 화면을 쓴다.
4. **같은 이름으로 교체**할 때도 원고를 보존하고 승인한 공개 사본만 교체한다. `frontend`에서 `npm run lint`와 `npm run build`를 실행하고 새 `dist` 전체를 함께 배포한 뒤 새로고침한다. 개발 서버도 다시 시작한다. Vite가 파일 내용 지문인 SHA-256 앞 16자를 사진 주소의 `?v=` 뒤에 넣는다. 파일명과 회원 ID는 유지한다. [216 캐시 기록](../.verification/phase12-2a/cache-RZTgAl/cache.json)에서 같은 탭·같은 파일명·모의 회원의 `yuri` 선택은 한 번만 저장됐다. 두 번의 빌드에서 시험 PNG 폭이 64→96px, 버전이 `44b3a364ada2517c` → `0ea0965b94bb95a9`로 바뀌었다.

### 실제 검증과 격리 시험

[선택·복원 기록](../.verification/phase12/browser/handoff-2cQmH9/friends.json) · [자리별 측정값](../.verification/phase12/browser/handoff-2cQmH9/lineup.json) · [여행 대화 실행 기록](../.verification/phase12-2a/browser3.txt) · [두 계정과 말투 실행 기록](../.verification/phase12-2a/browser4.txt)

| 구분 | 확인한 결과 |
|---|---|
| 실제 앱, 합성 계정 | Chromium 159.0.8154.107에서 2계정·2탭, 한영, 키보드·터치, 저장·취소·닫기·Esc·초점 복귀, 회원 전환, 새로고침·재로그인을 확인했다. 유리·민·준·기본·미아를 각각 저장하고 복원했다. 지연 응답과 중복 클릭, 모의 저장·조회 실패 후 재시도를 점검했다. |
| 실제 배치 | PC [유리](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-yuri.png) · [민](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-min.png) · [미아](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-mia.png) · [준](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-jun.png), 모바일 [유리](../.verification/phase12/browser/handoff-2cQmH9/lineup-mobile-yuri.png) · [민](../.verification/phase12/browser/handoff-2cQmH9/lineup-mobile-min.png) · [미아](../.verification/phase12/browser/handoff-2cQmH9/lineup-mobile-mia.png) · [준](../.verification/phase12/browser/handoff-2cQmH9/lineup-mobile-jun.png). PC 앞 아치는 약 261×326px, 모바일 173×216px이다. 각 자리에서 명단·이름·선택값 일치와 얼굴 위치의 가림을 점검했다. 미리보기 중 서버 변경 요청은 0회였다. 빠른 6회 선택의 마지막은 준, 동작 줄이기 설정에서 전환 애니메이션은 0개였다. |
| 가로 넘침·조작 | 최종 215 한영 화면 18개에서 가로 넘침 0px. 217의 정면 2장 8개, 전신 도형 8개, 나머지 다섯 조건 각 2개로 총 26개 배치에서 가로 넘침 0px, 조작 버튼 잘림 0건. 자리 이동을 마친 뒤 얼굴 중심 주변 세 지점의 가림과 이름표의 영역 이탈을 검사했다. 첫 확인 때 세로 화면에서 해가 타원으로 늘어나 CSS로 비율을 고정한 뒤 다시 확인했다. 실물 휴대전화 시험과 사람 만족도 조사는 하지 않았다. |
| 모의 자산 | 정면 [0장](../.verification/phase12/browser/handoff-2cQmH9/fixture-zero.png)·[도형 4장](../.verification/phase12/browser/handoff-2cQmH9/fixture-four.png), [전신 일부](../.verification/phase12/browser/handoff-2cQmH9/fixture-partial.png)·[404](../.verification/phase12/browser/handoff-2cQmH9/fixture-missing.png)·[불투명](../.verification/phase12/browser/handoff-2cQmH9/fixture-mobile-opaque.png)·[투명 도형 네 장](../.verification/phase12/browser/handoff-2cQmH9/body-pc-yuri.png)으로 확인했다. 일부만 등록했을 때 전신 요청 0회, 오류·불투명일 때 각 4회 요청 뒤 전신 표시 0명, 모바일로 바꾸고 다시 선택해도 요청이 늘지 않았다. 네 장 성공 시 앞뒤 교대와 전체 맞춤을 확인했다. 별도 시험에서 정면·대화 이미지 실패 후 표식 복귀와 다섯 번째 시험 항목도 확인했다. |
| 대화·저장 보호 | 첫 입력 중 미아→유리, 추천을 받은 뒤 추가 입력 중 유리→민 변경을 확인했다. 초안·대화·스크롤·추천 카드가 유지됐다. 추천 요청은 첫 추천 1회, 추가 요청을 직접 보낸 뒤 총 2회다. 36문항·12축, 기존 TOP 3와 추가 후보, P/P&J/J, [저장 여행 복원](../.verification/phase12/browser/handoff-2cQmH9/restored-mobile.png), 모의 장애 뒤 실제 추천도 통과했다. |
| 214의 [15조합](../.verification/phase12/matrix-1db782dc4c504522927ffb62664312af.json) | 미선택과 네 명 각각에서 기본·T·F를 대조했다. 같은 말투의 본문은 각 5/5 일치했다. 본문 지문 앞 9자는 기본 `65e3809f4`, T `cc2a0a281`, F `280807a75`다. 세 말투를 합쳐 조건·장소 ID·순서·점수·일정·저장 비교 15/15 일치, 여행 지문 `cd466512f` 한 종류다. 12차-1 비교 JSON과도 일치했다. 실제 FastAPI·LangGraph·자체 MCP의 후보 30회와 주변 조회 135회를 거쳤다. 외부 예보는 껐다. |

**재실행**은 프로젝트 루트에서 격리 DB를 지정하고 12차-1의 환경을 사용한다. 014가 매번 새 검증 디렉터리 안에 자체 회원 DB를 만든다. 캡처와 출력은 Git 제외 경로에 두었다.

- [백엔드](../.verification/phase12-2a/b1.txt) `.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short`와 `PNJ_AVATAR_MATRIX_REPORT=1`. 기존 572 통과, 실패·건너뜀 0, 의존성 경고 3건.
- [연구](../.verification/phase12-2a/r1.txt) `python -X utf8 -m pytest`로 research의 099·111·126·140·153·165·194 일곱 모듈을 지정했다. 기존 145 통과, 실패·건너뜀 0. **pytest 합계 717건**이며 Python 신규 시험은 0건이다.
- `frontend`에서 `npm run lint`, `npm run build`, `node tests/014_flow.mjs --friends --chat`, `node tests/014_flow.mjs --friends --final-handoff --voice`, `node tests/216_friend_cache.mjs`를 실행했다. 모두 통과했다. 215에서 217을 부른다. 새 브라우저 시험 두 파일은 717건에 더하지 않았다. 서비스 빌드의 `dist/friends`에는 승인 PNG 두 장만 있다.

### 보존 범위와 다음 작업

- 회원·검수 DB는 SQLite 백업을 별도로 확보하고 원본을 읽기 전용으로 확인했다. 무결성 검사 정상, 외래 키 위반 0, 작업 전후 파일 지문 일치다. 실회원 DB는 기존 회원 표 4열을 유지하며 실사용 서버를 기동하지 않았다. 이번 사진 작업은 별도 DB 변경을 요구하지 않는다. 12차-1의 정상 기동 시 누락 열 추가 절차는 그대로다. [기존 보호 목록과 비교](../.verification/phase12-2a/checked.json)한 관광 자료·캐시·모델·검수 등 1,638개 지문에서 차이 0건이다. 학습·다운로드·유료 호출·Git 이력 변경은 수행하지 않았다.
- 작업 시작 시 `Mia_전신.png`는 1024×1536 불투명 원고였다. 작업 중 같은 위치의 파일 지문이 `26cb68256979…`에서 `15fdaee65be6…`로 바뀌었다. 217은 처음 확인한 판본만 격리 응답에 허용하고 다르면 불투명 도형으로 시험한다. 최종 실행 기록은 `synthetic`이다. 새 원고와 `Yuri_전신.png`를 앱에 넣지 않았다. 작업 중 별도로 나타난 `PnJ_기본사진_쇼핑몰.png`도 건드리지 않았다. 사용자 원본의 변화는 아래 개발 변경 수에서 제외했다.
- **추가 4개**는 `frontend/public/friends/`의 정면 사본 두 개와 `frontend/tests/216_friend_cache.mjs`, `217_friend_lineup.mjs`다. **수정 11개**는 `frontend/src/211_travel_friends.json`(등록·구도), `212_TravelFriend.jsx`(공통 표시·자리 교환·전체 복구), `213_friend.css`(배치·움직임), `frontend/vite.config.js`(내용 지문), `frontend/tests/215_travel_friend.mjs`(기존 검증과 연결), AGENTS·README·FILE_ORDER·STUDY_GUIDE·IMPLEMENTATION_STATUS 및 이 문서다. 삭제 0개. 자동 산출물은 제외한다. 마지막 **217**, 다음 **218**이다.
- **복습**은 `00_Remind/01_Python/01_basic.py` 56~83행의 목록·사전 → 211과 212 `Picker.select` → `08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행의 조건 분기 → 212 `readyBody`·`Scene` 순서로 한다. 수업 밖의 브라우저 기능은 213의 위치 전환, 217의 중간 시점 고정과 좌표 검사, Vite·216의 캐시 검증 순으로 확인한다. 원본 수업은 읽기만 했다.
- **다음 자산**은 민·준 정면, 네 명의 승인된 투명 전신, 선택적으로 유리의 차분한 대화용 정면이다. 실전신 4인 화면의 손끝·머리·발·피사체 사이 겹침과 배포 환경 캐시는 실제 파일 도착 후 다시 검증한다. 사용자 본인의 현재 감정이 명확하지 않거나 타인·과거의 감정뿐이면 향후 표정은 중립을 기본으로 한다.

## 12차-2B

### 네 명이 같은 서울 배경에 서는 선택창

**선택창 구현과 전신 배치 시험을 마쳤다. 공개 정면 사진은 기존 2장, 공개 전신은 0장이다.** 유리·민·미아·준 네 명 모두 고유색 실루엣으로 선택·저장할 수 있다. 원고 폴더에 있던 유리·미아의 투명 전신 2장은 격리된 브라우저에서만 배치를 확인했다. 2A의 아치형 표시와 전원 일괄 전환 규칙은 이 절에서 바뀌었다.

| 구분 | PC 1366×920 | 모바일 모사 390×844 |
|---|---|---|
| 실제 앱 · 전신 미등록 | [고유색 실루엣 네 명](../.verification/phase12/browser/handoff-DnOCBi/lineup-pc-yuri.png) | [미아 선택](../.verification/phase12/browser/handoff-DnOCBi/lineup-mobile-mia.png) |
| 격리 시안 · 유리 앞 | ![유리 앞 PC](../.verification/phase12/browser/handoff-DnOCBi/draft-pc-yuri.png) | ![유리 앞 모바일](../.verification/phase12/browser/handoff-DnOCBi/draft-mobile-yuri.png) |
| 격리 시안 · 미아 앞 | ![미아 앞 PC](../.verification/phase12/browser/handoff-DnOCBi/draft-pc-mia.png) | ![미아 앞 모바일](../.verification/phase12/browser/handoff-DnOCBi/draft-mobile-mia.png) |
| 격리 시안 · 교대 | [전환 200ms](../.verification/phase12/browser/handoff-DnOCBi/draft-pc-half.png) · [완료](../.verification/phase12/browser/handoff-DnOCBi/draft-pc-half-end.png) | [전환 200ms](../.verification/phase12/browser/handoff-DnOCBi/draft-mobile-half.png) · [완료](../.verification/phase12/browser/handoff-DnOCBi/draft-mobile-half-end.png) |
| 모의 전신 4장 | [도형으로 민 선택](../.verification/phase12/browser/handoff-DnOCBi/four-pc-min.png) | [도형으로 준 선택](../.verification/phase12/browser/handoff-DnOCBi/four-mobile-jun.png) |

[320px 유리](../.verification/phase12/browser/handoff-DnOCBi/draft-narrow-yuri.png) · [320px 미아](../.verification/phase12/browser/handoff-DnOCBi/draft-narrow-mia.png) · [320px 전환 중](../.verification/phase12/browser/handoff-DnOCBi/draft-narrow-half.png) · [영문 선택](../.verification/phase12/browser/handoff-DnOCBi/pick-mobile-en.png) · [영문 재시도](../.verification/phase12/browser/handoff-DnOCBi/retry-mobile-en.png) · [2A 당시 PC 화면](../.verification/phase12/browser/handoff-2cQmH9/lineup-pc-yuri.png)

기존 대화상자·선택 버튼·라디오 목록을 유지했다. 하나의 서울 풍경 위에 네 버튼을 따로 배치했다. 미리보는 친구는 앞쪽 중앙 부근에 두고, 뒤 세 명은 왼쪽 한 명과 오른쪽 두 명으로 배치했다. 손가락이나 치맛자락을 개별 틀로 자르지 않는다. 뒤쪽에는 신발 아래 접지 그림자와 이름표가 있다. 명단의 순서는 그대로이고 자리만 400ms 동안 교환한다. 이동 중에는 인물이 서로 지나가며 일시적으로 겹칠 수 있다. 동작 줄이기에서는 즉시 전환된다.

**미리보기와 회원 선택**은 계속 별개다. [마이페이지](../.verification/phase12/browser/handoff-DnOCBi/me-pc-ko.png), [첫 대화](../.verification/phase12/browser/handoff-DnOCBi/chat-mobile-ko.png), [추가 대화](../.verification/phase12/browser/handoff-DnOCBi/refine-pc-ko.png)는 같은 212의 `FriendSetting`과 `Picker`를 쓴다. 미리보기만 진행한 217 시험에서 회원 변경 요청 0회였다. 확정 버튼으로 저장하고, 취소·닫기·Esc는 이전 설정을 유지한다. 초기화는 ‘기본으로 돌아가기’ 후 ‘기본으로 저장’에서만 확정한다. 미선택은 `null`이다.

### 치수와 수정 후 재검증

| Chromium 화면 | 선택창 높이 | 배경과 인물 영역 너비 × 높이 | 앞쪽 머리 기준선 위 여백 | 직접 선택 |
|---|---:|---:|---:|---|
| PC 1366×920 | 866px | 931.4 × 627.6px | 40.8px | 4/4 |
| 모바일 모사 390×844 | 731.5px | 349.6 × 303.4px | 19.7px | 4/4 |
| 좁은 화면 모사 320×740 | 670.1px | 279.6 × 243.2px | 15.8px | 4/4 |

- 실제 앱과 전신 2장 격리 화면을 기준으로 쟀다. PC 인물 영역은 2A의 약 429px에서 약 628px로 커졌다. 4장 시험에서는 안내가 한 줄 줄어든 만큼 최대 650px까지 사용한다.
- 첫 화면에서 좁은 기기의 이름 표시가 리본에 가까웠고, 하단에 빈 공간이 남았으며 뒤 인물의 발이 강 위에 떠 보였다. 미리보기와 이름을 두 줄로 배치하고 바닥을 높였다. 모바일 창은 내용에 맞춰 높이를 줄였고 320px 확정 버튼도 한 줄로 다듬었다. 320×480에서는 창 내부를 203px 스크롤해 버튼이 인물을 덮지 않고 모두 보이는지 확인했다.
- [217 측정 JSON](../.verification/phase12/browser/handoff-DnOCBi/lineup.json)의 **42개 배치**에서 가로 넘침 0px, 조작 버튼 잘림 0건이었다. 실제 앱·시안 2장·시험 도형 4장 각각 3개 화면 × 4인으로 36개, 추가로 전신과 정면 모두 없음·전신 404·불투명 이미지의 PC와 모바일 6개다. 정지 후 인물 상단·몸통과 뒤쪽 발끝·이름표 중앙을 눌렀을 때 해당 인물이 잡히는지, 앞 무릎 기준선과 뒤 발 기준선이 목표에서 1px 이내인지 확인했다. 실제 PC 클릭과 모바일 터치 모사로 각각 앞자리를 교대했다. 빠른 6회 선택은 마지막 준으로 끝났고, 동작 줄이기에서는 전환 효과가 0개였다.
- [전신 404](../.verification/phase12/browser/handoff-DnOCBi/fixture-mobile-missing.png)와 [불투명 배경](../.verification/phase12/browser/handoff-DnOCBi/fixture-opaque.png) 모두 미아만 실루엣으로 돌아갔다. 나머지 도형 세 개는 유지됐다. 등록된 네 주소를 한 번씩 요청했고 화면 크기와 앞자리를 바꿔도 실패 파일을 다시 요청하지 않았다. [전신과 정면 모두 없음](../.verification/phase12/browser/handoff-DnOCBi/fixture-zero.png)에서 전신 요청 0회였다.
- [215 한영 화면 18개와 복원 기록](../.verification/phase12/browser/handoff-DnOCBi/friends.json)에서 네 ID와 초기화 값을 새로고침 후 복원했다. 두 계정·두 탭, 재로그인, 지연 응답, 연속 저장 방지, 실패 후 재시도, 키보드와 초점 복귀를 시험했다. 기존 글·대화·스크롤·추천 카드는 친구 변경 전후 동일했다. 추천은 처음 1회, 사용자가 추가 요청을 보내고 총 2회였다. 친구 변경으로 추가된 호출은 0회다.

### 사진 등록과 교체

등록 위치는 [211 목록](../frontend/src/211_travel_friends.json)이다. `card`는 작은 명단 정면, `chat`은 선택적인 대화용 정면이며 비어 있으면 `card`를 쓴다. **`fullBody`는 지금 네 명 모두 `null`**이다. 전신 한 장을 앞뒤에 그대로 쓰며, `frame`은 원본 전체의 왼쪽·위쪽을 0으로 한 백분율 좌표다. 빈 여백을 뺀 실제 인물 가로 중심 `center`, 머리 위 `head`, 무릎 바로 아래 `knee`, 신발 끝 `foot` 순서다.

| ID | 공개 정면 · `frontend/public/friends/` | 격리 시험에만 쓴 원고 · `frontend/src/images/Avatar/` | 중심 / 머리 / 무릎 아래 / 발끝 (%) | 승인 후 권장 전신 파일명 |
|---|---|---|---|---|
| yuri | `Yuri_1.png` | `Yuri_전신.png` 1536×2304 | 48.83 / 5.6 / 72.5 / 94.15 | `Yuri_full.webp` |
| min | 하늘색 표식 | 없음 | 50 / 5 / 70 / 96 임시 | `Min_full.webp` |
| mia | `Mia_1.png` | `Mia_전신.png` 1024×1536 | 48.3 / 1.17 / 70 / 99.03 | `Mia_full.webp` |
| jun | 딥그린 표식 | 없음 | 50 / 5 / 70 / 96 임시 | `Jun_full.webp` |

1. 원고 폴더는 자동으로 공개하지 않는다. 현재 `Yuri_1.png`와 `Mia_1.png` 원고가 배포 중인 정면과 달라 기존 승인 사본을 유지했다. 이번 채팅에서 별도 배치 시안 첨부는 확인되지 않아 프로젝트의 두 투명 전신과 요청서의 수치를 사용했다. 217은 두 원고의 지문까지 일치할 때만 격리 탭에 응답한다. 다른 판본이 들어오면 해당 시험은 `drafts: false`로 남긴다.
2. 사용 승인을 받은 뒤에만 투명 PNG 또는 WebP 사본을 `frontend/public/friends/`에 둔다. 예를 들어 `yuri`의 `fullBody`에 `"Yuri_full.webp"`를 적고 사진에 맞게 `frame`을 조정한다. 나머지 친구는 비워도 된다. `head < knee < foot`이어야 한다. 212 `Figure`는 앞의 머리부터 무릎 아래까지가 영역 높이의 93.5%가 되도록 확대하고 뒤에서는 머리부터 신발까지 표시한다. 원본 비율과 좌우 방향은 유지한다. 유리는 긴 치마로 무릎이 가려져 옷 위에서 추정한 선이다. 두 원고의 최종 구도와 민·준 좌표는 확정본으로 다시 확인해야 한다.
3. `frontend`에서 `npm run lint`와 `npm run build` 후 새 `dist` 전체를 배포하고 새로고침한다. 개발 서버도 재시작한다. 같은 이름으로 바꿔도 Vite가 내용 지문에 따라 주소를 갱신한다. [216 재빌드 시험](../.verification/phase12-2b/cache-jfQFvB/cache.json)에서 정면 폭 64→96px, 전신 64×128→96×192px, 전신 버전 `0a1744d4d3579134` → `59987db32e3499f7`을 확인했다. 같은 탭의 유리는 앞자리를 유지했고 모의 회원 저장은 1회였다. 실제 배포망 캐시는 시험하지 않았다.

### 회귀와 보호 결과

| 실제 실행 | 결과 |
|---|---|
| [기존 백엔드](../.verification/phase12-2b/b1.txt) | 572 통과, 실패 0, 건너뜀 0. 외부 패키지 경고 3건 |
| [기존 연구](../.verification/phase12-2b/r1.txt) | 145 통과, 실패 0, 건너뜀 0. 합계 717건으로 직전과 같다. Python 신규 시험은 0건이다. |
| [프런트 린트](../.verification/phase12-2b/lint3.txt) · [Vite 빌드](../.verification/phase12-2b/build3.txt) | 모두 통과. 새 검증은 기존 215~217의 브라우저 시나리오에 추가했다. 717건에는 포함하지 않았다. |
| [회원·말투·선택](../.verification/phase12-2b/browser2.txt) · [대화와 일정](../.verification/phase12-2b/browser3.txt) | 격리 DB와 합성 계정으로 두 실행 모두 통과. 실제 FastAPI·자체 MCP·LangGraph, 36문항·12축·TOP 3·재추천·P/P&J/J 및 [재로그인 후 저장 계획](../.verification/phase12/browser/handoff-DnOCBi/restored-mobile.png) 확인. 실패 응답과 시험 자산은 모의다. |
| [214 실제 15조합](../.verification/phase12/matrix-a09eb5840ecb4bb8b89fa8c0ea91fb04.json) | 기본·T·F마다 미선택과 네 명의 대화 본문 5/5 일치. 말투별 표현 차이는 유지했다. 조건·장소 ID·점수·순서·일정·저장 비교 15/15 동일. 후보·주변 MCP 호출 165회. 비교 JSON 지문은 2A와 같았다. |

재실행은 위 2A의 pytest 명령과 연구 모듈 7개를 사용했다. `frontend`에서 `npm run lint` → `npm run build` → `node tests/014_flow.mjs --friends --chat`과 `node tests/014_flow.mjs --friends --final-handoff --voice`를 실행한다. 217은 215에서 호출한다. `node tests/216_friend_cache.mjs`는 별도 실행한다. 브라우저는 Chromium 159.0.8154.107이다. 초기 개발용 단독 실행에서 별도 탭 생성과 모의 응답 전달이 실패해 독립 브라우저 컨텍스트와 다음 요청 처리기로 넘기는 방식을 적용했다. 최종 두 통합 실행에서는 재현되지 않았다.

회원·검수 DB 원본은 읽기 전용으로 열어 별도 백업을 확보했다. 원본과 백업의 무결성 검사 정상, 외래 키 오류 0건, 원본의 전후 지문 동일. 실사용 서버를 기동하거나 DB 구조를 수정하지 않았다. [기존 보호 목록](../.verification/phase12-2b/checked.json) 1,638개와 대조한 지문 차이는 0건이다. 2A 정면 사본 두 장 외에 공개 폴더와 배포 결과의 `friends`에 추가된 파일은 없다. 새로 확인된 정면 원고와 박물관 기본 그림은 변경 내역에 포함하지 않았다. 원본·검수 봉인·발표 자료를 수정하거나 외부에 전송하지 않았다.

### 변경 내역과 인계

- **기존 파일 12개 수정, 프로젝트 파일 추가·삭제 0개**다. 별도 검증용 캡처·측정 JSON·로그·백업은 자동 산출물이다. 새 번호를 사용하지 않아 마지막 **217**, 다음 **218**이다.
- `frontend/src/211_travel_friends.json`의 개인별 구도, `212_TravelFriend.jsx`의 실루엣·전신 검증과 자리 전환, `213_friend.css`의 크기·배치·모션을 수정했다. `frontend/tests/215_travel_friend.mjs`는 명단 정면을 검사하고 `216_friend_cache.mjs`는 정면·전신 교체를 함께 확인한다. `217_friend_lineup.mjs`는 격리 원고·도형과 세 화면 크기에서 개별 복구와 전환을 검사한다. 관리 문서 5개와 이 보고서에 현재 기준을 기록했다. API·모델·추천·DB 코드는 변경하지 않았다.
- 수업 복습은 `00_Remind/01_Python/01_basic.py` 56~83행의 목록과 사전 → 211의 `frame`과 212 `Picker.select`, `08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행의 분기 → 212 `Figure`의 개별 성공·실패 처리 순서다. 수업 밖의 원본 좌표 환산과 브라우저의 투명도 표본 검사, 213의 위치 전환과 217의 클릭 위치 검사는 코드 가까이에 설명을 남겼다.
- 실물 스마트폰, 최종 전신 사진 네 장의 동시 배치와 실제 배포망은 미검증이다. 민·준은 임시 좌표를 그대로 확정하지 않는다. 승인 원고가 바뀌면 217의 격리 시험용 지문과 구도를 재확인한다. 승인 전까지 앱에서 시안을 자동으로 읽지 않는다.

## 12차-2C

### 이번에 이용자가 보게 되는 변화

여행 친구를 누르면 같은 서울 배경 안에서 유리·민·미아가 실제 승인 전신으로 한 걸음 앞으로 나와요. 준도 지금 실루엣으로 선택하고 다시 만날 수 있어요. 여행 카드에는 대표 방문지와 같은 장소의 사진이 먼저 나와요. 사진을 구할 수 없을 때는 실제 사진과 구별되도록 그림 아래에 설명을 붙였어요.

기존 12차-2B의 선택창과 12차-1의 회원 설정을 이어 썼다. 이번에 승인된 장소 그림 15장과 아바타 6장을 앱에 연결해 **21장 모두 Chromium에서 표시**했다. 이전 2A·2B의 보류 목록과 복사 경로는 당시 이력으로 유지한다. 현재 교체 방법은 이 절을 따른다. 로컬 빌드와 격리 서버에서 확인했고 외부 배포는 하지 않았다.

### 장소에 맞는 사진을 고르는 순서

1. 코스 대표는 실제 방문 중 `anchor` 역할을 맡은 장소다. 없으면 첫 방문을 쓴다. 같은 장소 ID의 180 로컬 사진을 먼저 열고, 실패하면 그 지점에 출처와 이용 조건이 명시된 관광공사 URL이 있는지 본다. 두 경로에서 같은 화상을 제공할 수도 있다. 사진 중복을 피하려고 다른 방문지를 대표로 바꾸지 않는다.
2. 실사진이 없거나 모두 실패하면 218이 **표시용**으로 분류한다. 이름만으로 업종이나 판매 메뉴를 결정하지 않는다. 182가 정한 해당 유형의 그림이 없거나 깨졌으면 공통 그림을 쓴다. 그림에는 한영 구분 문구만 표시하고 실사진에만 원본 링크·제공자·이용 조건을 붙인다.
3. 183은 로딩 중 공통 그림을 보여 주면서 다음 후보 한 장을 불러온다. 디코딩은 브라우저가 실제로 그릴 수 있는 화상으로 읽는 과정이다. 이 과정이 끝나야 출처도 전환한다. 장소 ID나 후보 주소가 달라지면 이전 화면의 대기·오류 기록을 분리한다. 공통 그림도 실패하면 같은 크기의 로컬 그림과 안내를 남긴다. 링크와 재시도 버튼은 별도다.
4. 첫 대화·수정 후 추천, TOP 3·추가 후보, 관광 조회와 개인화 실습, 기존 코스 찾기, 숙박·연박과 P/P&J/J 상세, 마이페이지에서 여는 저장 목록과 재조회에 공유한다. 저장 목록 사진은 장소 안내로, 제목은 저장 계획으로 연결했다. 장소 조회·추천·계획 대기와 오류, 앱의 초기 API 오류에도 공통 그림을 표시한다. 자바스크립트나 HTML 자체가 열리지 않는 장애는 처리할 수 없다.

### 어떤 장소에 어떤 그림이 나오는가

`frontend/src/images/장소_기본_이미지/PnJ_기본사진_유형.png`에서 ‘유형’ 자리에 아래 첫 열이 들어간다. 파일명과 대소문자, 실제 PNG 형식, 전체 디코딩을 15/15 확인했다. 15장 합계 32,597,885바이트다. 분류가 정확히 일치하면 그대로 사용한다. 행사 자체는 행사장에서 하는 활동과 구분한다. 다음 표는 추천용 자체 MCP 361개 ID에 169의 호텔 6개 ID를 더한 결과다. ‘분류 수’에는 그 유형으로 분류할 수 있는 실사진 보유 장소도 포함한다.

| 유형 | 대응 근거와 구별 기준 | 분류 수 | 실사진 우선 | 그림 대상 |
|---|---|---:|---:|---:|
| 공원 | 공원·근린공원·도시공원·국립공원. 관광지 중 공원 명칭과 자연 활동 근거 또는 VE030100~VE030500 하위 코드 | 60 | 58 | 2 |
| 관광명소 | 명시 분류 또는 전망대·궁궐·한옥마을 등 활동 근거. 관광지 대분류만으로 선택하지 않음 | 11 | 11 | 0 |
| 모텔 | 모텔 | 0 | 0 | 0 |
| 민박 | 민박·농어촌민박 | 0 | 0 | 0 |
| 일반음식점 | 해당 업종 또는 음식점의 식사 활동과 업종·메뉴 근거, 식당 소개 교차 확인. 카페·주점 혼동 시 보류 | 30 | 15 | 15 |
| 주류판매음식점 | 명시 업종. 단순 음주 태그나 펍 투어 제외 | 0 | 0 | 0 |
| 카페 | 카페·커피전문점, FD050100 또는 카페·휴식의 활동 근거 | 35 | 21 | 14 |
| 펍 | 펍 업종. 라운지와 클럽 행사를 포함하지 않음 | 0 | 0 | 0 |
| 펜션 | 펜션·관광펜션 | 0 | 0 | 0 |
| 풀빌라 | 풀빌라·풀빌라펜션 | 0 | 0 | 0 |
| 호텔 | 호텔·관광호텔. 일반 숙박시설은 제외 | 6 | 4 | 2 |
| 쇼핑몰 | 쇼핑몰·복합쇼핑몰, 쇼핑 중 SH020100 또는 활동·명칭·소개가 일치하는 곳 | 2 | 2 | 0 |
| 박물관 | 박물관, VE070100 또는 전시·박물관 근거·명칭이 일치하는 곳 | 29 | 29 | 0 |
| 테마파크 | 테마파크 또는 관광지 중 VE020100과 테마파크·테마공원·놀이공원 명칭 | 0 | 0 | 0 |
| 디폴트 | 유형 미지원·근거 부족·행사 등. 유형이 불분명해도 실사진이 우선 | 194 | 165 | 29 |
| **합계** | **중복 없는 후보 ID** | **367** | **305** | **62** |

따라서 정상 캐시 기준으로 **실사진 305건, 유형별 그림 33건, 공통 그림 29건**이다. 305개 파일의 지문·크기·디코딩과 출처·이용 조건 필드를 확인했다. 허용된 외부 URL 140건도 이 305개 ID 안에 있고, 원천 주소가 로컬 등록과 다른 것은 한 건이다. 외부 서버의 현재 응답과 305장 각각의 피사체를 전수 육안 대조한 수치는 아니다. 공통 그림 29건은 행사 17, 프로그램 2, 고정 장소 10이다. 공연·공연장, 춤과 음악 공간, 독서와 청음 공간용 그림을 다음에 검토할 만하다. 펍과 주류판매음식점처럼 이번 후보에 직접 등장하지 않는 유형은 모의 장소로 표시를 검사했다.

| 집계 범위 | ID 수 | 실사진 | 유형별 그림 | 공통 그림 |
|---|---:|---:|---:|---:|
| 추천 MCP 전체 | 361 | 301 | 31 | 29 |
| 그중 상세 추천 가능 | 353 | 294 | 30 | 29 |
| MCP 전체 중 고정 장소 | 331 | 290 | 31 | 10 |
| 별도 호텔 | 6 | 4 | 2 | 0 |
| 고정 장소와 호텔 | 337 | 294 | 33 | 10 |
| 기본 관광 목록의 원래 ID와 필드만 사용 | 3,306 | 288 | 300 | 2,718 |
| 기본 목록에 기존 고정 장소 대응 정보를 사용한 추산 | 3,306 | 290 | 315 | 2,701 |
| 대응 정보를 사용한 기본 목록과 별도 호텔 | 3,312 | 294 | 317 | 2,701 |

행끼리 더하지 않는다. 089 기본 목록에만 있는 분류 코드와 실제 추천·저장 응답 속 근거는 다르다. 기존 `place-links.csv`로 낙산공원과 뮤직 라이브러리의 다른 ID까지 연결한 비교는 분석용이다. 원천 자료와 서비스의 ID는 그대로 두었다. [13개 구획·항목별 ID·지문과 분류 반례 33건](../.verification/phase12-2c/categories.json)에서 분모를 확인할 수 있다.

### 실제 화면과 합성 시험의 구분

| 확인한 화면 | PC | 모바일 크기 모사 |
|---|---|---|
| 실제 전시 추천과 사진 출처 | [TOP 3](../.verification/phase11-plus/browser/plus-UgVkle/art-desktop-cards.png) | [국립중앙박물관](../.verification/phase11-plus/browser/plus-UgVkle/art-mobile-cards.png) |
| 실제 호캉스 추천. 마곡·인피니는 호텔 그림, 개봉은 실사진 | [호텔 세 곳](../.verification/phase11-plus/browser/plus-UgVkle/stay-desktop-cards.png) | [호텔 카드](../.verification/phase11-plus/browser/plus-UgVkle/stay-mobile-cards.png) |
| 실제 추가 후보. 유형 미확정인 glam·yna는 하단 공통 그림 | [결과 전체](../.verification/phase11-plus/browser/plus-UgVkle/art-desktop.png) | [결과 전체](../.verification/phase11-plus/browser/plus-UgVkle/art-mobile.png) |
| 실제 카페와 식당 | [동작구름카페](../.verification/phase12/browser/handoff-wN1FOx/cafe-pc.png) | [동심 한정식](../.verification/phase12/browser/handoff-wN1FOx/restaurant-mobile.png) |
| 실제 계획 재로그인 | [목록](../.verification/phase12/browser/handoff-wN1FOx/saved-list-pc.png) | [복원](../.verification/phase12/browser/handoff-wN1FOx/restored-mobile.png) |
| 모의 장소 15종에 실제 사용자 그림 사용 | [한국어](../.verification/phase12-2c/places-cJZhRD/gallery-1366.png) | [영어](../.verification/phase12-2c/places-cJZhRD/gallery-390.png) |

[로딩 중](../.verification/phase12-2c/places-cJZhRD/delay.png) → [호텔 그림](../.verification/phase12-2c/places-cJZhRD/hotel.png), [미분류](../.verification/phase12-2c/places-cJZhRD/unknown.png), [최종 안전 표시](../.verification/phase12-2c/places-cJZhRD/icon.png), [초기 API 장애](../.verification/phase12-2c/places-cJZhRD/page-failure.png)는 격리 시험이다. 실제 전시·호텔 결과에서 한 화면 크기당 12건 중 실사진 8건, 유형별 그림 2건, 공통 그림 2건을 확인했다. 두 크기에 같은 코스를 보여 주었으므로 장소 수를 두 배로 세지 않았다.

### 아바타 원본 검사와 실제 선택창

`frontend/src/images/Avatar/` 바로 아래의 여섯 장을 썼다. PNG 서명과 확장자가 일치하고 모두 투명도 채널이 있는 RGBA다. 6장 합계 8,271,210바이트다. 완전 투명은 알파값 0인 픽셀의 비율이다. 인물 범위는 흐린 잔여 픽셀을 구별하기 위해 알파값 10 이상인 첫 좌표와 마지막 좌표를 양쪽 모두 포함한다. 화면이나 원본에서 픽셀을 지우는 기준으로 사용하지 않았다.

| 적용 파일 | 해상도와 비율 | 바이트 | 완전 투명 | 인물 범위 x / y | 실앱 적용·관찰 |
|---|---|---:|---:|---|---|
| Yuri_1.png | 1254×1254 · 1:1 | 1,669,518 | 48.87% | 133–1040 / 0–1253 | 정면. 위쪽 끝에 69픽셀이 닿음 |
| Min_1.png | 1254×1254 · 1:1 | 1,197,966 | 52.01% | 104–1154 / 63–1253 | 정면. 머리 위 여백 있음 |
| Mia_1.png | 1254×1254 · 1:1 | 976,145 | 52.11% | 223–1035 / 12–1253 | 정면. 위쪽 밝은 잔머리 확인 |
| Yuri_전신.png | 1536×2304 · 2:3 | 1,518,616 | 74.80% | 399–1100 / 131–2166 | 앞뒤 배치. 리본·손끝·신발 확인 |
| Min_전신.png | 1536×2304 · 2:3 | 1,383,534 | 76.46% | 430–1103 / 141–2169 | 앞뒤 배치. 머리·어깨·신발 확인 |
| Mia_전신.png | 1024×1536 · 2:3 | 1,525,431 | 70.66% | 266–722 / 18–1520 | 앞뒤 배치. 머리·드레스·구두 확인 |

[흰색](../.verification/phase12-2c/current/avatar-white.png) · [검은색](../.verification/phase12-2c/current/avatar-black.png) · [크림색](../.verification/phase12-2c/current/avatar-cream.png) · [딥그린](../.verification/phase12-2c/current/avatar-dark.png) · [첫 판본 가장자리 확대](../.verification/phase12-2c/avatar-details.png) · [원본 수치와 지문](../.verification/phase12-2c/current/metrics.json)

전신 3장의 최외곽 픽셀은 모두 완전히 투명했다. 미아 전신에 기준 영역 밖 알파값 1~4의 옅은 픽셀 344개가 있었다. 검은 바탕에서 유리 왼쪽 잔머리와 미아 정면 상단의 밝은 가닥이 보인다. 잔여 배경이라고 단정할 근거는 부족하다. 눈에 띄는 단색 사각형·심한 후광·손가락이나 신발 손실은 관찰되지 않았다. 다음에 유리 정면을 새로 만들 때는 머리 위에 투명 여백을 조금 더 남기는 편이 좋다. 위치 계산과 화면 배치만 적용했고 신체 비율·의상·피부·방향·색상 원본을 바꾸지 않았다.

| 앞쪽 친구 | PC 1366×920 | 모바일 390×844 | 320×740 | 1920×1080 |
|---|---|---|---|---|
| 유리 | [PC](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-yuri.png) | [모바일](../.verification/phase12/browser/browser-AxiC1E/lineup-mobile-yuri.png) | [좁은 폭](../.verification/phase12/browser/browser-AxiC1E/lineup-narrow-yuri.png) | [넓은 화면](../.verification/phase12/browser/browser-AxiC1E/lineup-wide-yuri.png) |
| 민 | [PC](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-min.png) | [모바일](../.verification/phase12/browser/browser-AxiC1E/lineup-mobile-min.png) | [좁은 폭](../.verification/phase12/browser/browser-AxiC1E/lineup-narrow-min.png) | [넓은 화면](../.verification/phase12/browser/browser-AxiC1E/lineup-wide-min.png) |
| 미아 | [PC](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-mia.png) | [모바일](../.verification/phase12/browser/browser-AxiC1E/lineup-mobile-mia.png) | [좁은 폭](../.verification/phase12/browser/browser-AxiC1E/lineup-narrow-mia.png) | [넓은 화면](../.verification/phase12/browser/browser-AxiC1E/lineup-wide-mia.png) |
| 준 | [PC](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-jun.png) | [모바일](../.verification/phase12/browser/browser-AxiC1E/lineup-mobile-jun.png) | [좁은 폭](../.verification/phase12/browser/browser-AxiC1E/lineup-narrow-jun.png) | [넓은 화면](../.verification/phase12/browser/browser-AxiC1E/lineup-wide-jun.png) |

![서울 배경의 인물 배치](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-yuri.png)

![모바일 미아 선택](../.verification/phase12/browser/browser-AxiC1E/lineup-mobile-mia.png)

[전환 중간](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-half.png) · [전환 완료](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-half-end.png) · [한글 대화](../.verification/phase12/browser/browser-AxiC1E/chat-mobile-ko.png) · [영어 추가 대화](../.verification/phase12/browser/browser-AxiC1E/refine-pc-en.png) · [저장 실패와 재시도](../.verification/phase12/browser/browser-AxiC1E/retry-mobile-en.png)

1366×920과 1920×1080에서 창 높이는 866px, 인물 배경은 약 931.4×627.6px이었다. 390×844에서는 창 731.5px과 배경 349.6×303.4px, 320×740에서는 창 670.1px과 배경 279.6×243.2px이었다. 선택창 4크기 × 앞자리 4명에서 가로 넘침과 버튼 잘림이 없었다. 원본 비율 대비 표시 폭 오차는 1px 미만이었다. 전신 실사진 세 장의 불투명 영역을 정지 상태 좌표에 대조한 16개 배치에서 사진 사이 최소 가로 간격은 약 9.3px, 바깥쪽 최소 여백은 약 8.4px이었다. 실루엣과 전환 중 순간 간격은 이 계산에 넣지 않았다. [배치 및 파일 일치](../.verification/phase12-2c/current/dist-and-bounds.json) · [클릭·이름·발 위치](../.verification/phase12/browser/browser-AxiC1E/lineup.json)

명단 순서는 고정이다. 배경의 친구를 누르면 두 자리의 위치와 크기만 400ms 동안 바뀐다. 화면에서 앞쪽은 인물 위 여백 6.5%와 무릎 아래 기준, 뒤쪽은 화면의 발 기준선에 맞췄다. 320×480의 낮은 화면도 창 내부를 세로로 내려 확정할 수 있었다. 빠른 연속 선택, 동작 줄이기, 직접 클릭·터치, 키보드 이동·Esc·포커스 복귀, 미리보기 중 저장 요청 0건을 검사했다. 정면은 명단·마이페이지·첫 대화·추가 대화에만 쓴다. 준은 이름과 실루엣으로 그대로 선택할 수 있다.

### 같은 이름으로 교체하는 방법

1. 승인본을 `frontend/src/images/Avatar/` 또는 `frontend/src/images/장소_기본_이미지/`에 **기존 이름과 대소문자 그대로** 덮어쓴다. 화면에서 다시 선택하거나 DB를 수정할 필요가 없다. 과거 `public/friends/`에 이중으로 복사하지 않는다. `원본 및 기타/`와 `ETC/`는 등록 대상에서 빠진다.
2. Vite가 211의 활성 등록명과 218의 그림 이름을 실제 파일과 대조한다. 지정한 확장자가 있으면 우선하고, 없을 때만 같은 이름의 다른 PNG 또는 WebP를 찾는다. 예컨대 두 형식이 함께 있을 때 장소는 PNG가 우선이다. 두 판본을 함께 보존하고 아바타의 WebP를 우선할 때는 211에서 해당 확장자를 지정한다. 원본 변환은 하지 않는다.
3. 파일 내용의 지문인 SHA-256 앞 16자만 주소의 `?v=` 뒤에 붙인다. 사진만 달라져도 주소가 바뀌고 같은 내용에는 같은 주소를 쓴다. 배포 파일을 처음 열 때 전부 내려받지 않는다. 미선택 계정에서 선택창을 열기 전 친구·장소 그림 요청은 0건이었다. 전신은 선택창을 열 때, 장소는 대표 이미지와 대기 그림부터 요청하고 나머지는 지연 로딩한다.

| 환경 | 필요한 조치와 확인한 동작 |
|---|---|
| 개발 서버가 실행 중 | 승인 경로의 변경을 감지하면 Vite가 설정을 다시 읽는다. 합성 시험에서 새 지문 확인까지 441ms가 걸렸다. 일반 새로고침 후 폭 72→80px을 확인했다. 저장하지 않은 입력을 마친 뒤 새로고침한다. |
| 개발 서버 중지 상태에서 교체 | `frontend`에서 `npm run dev`로 다시 시작하고 새로고침해 88px을 확인했다. 파일 감지가 안 되는 환경에서도 이 방법을 쓴다. |
| 일반 새로고침 | 개발 설정 갱신이나 새 빌드 배포 후 사용한다. 과거 빌드만 서비스하는 서버에 원본만 바꾸면 그 서버에는 반영되지 않는다. |
| 프로덕션 빌드 | `frontend`에서 `npm run build`를 실행하고 `dist` 전체를 함께 반영한다. 격리한 두 빌드에서 같은 탭의 보통 새로고침으로 64→96px을 확인했다. |
| 향후 외부 배포 | 새 HTML·JS·그림을 한 판본으로 배포하고 HTML 재검증과 이미지 쿼리까지 구분하는 캐시 설정을 확인한다. 프록시가 쿼리를 무시하면 해당 경로 캐시를 갱신해야 한다. 실제 외부망·Docker 빌드는 미실행이다. |

[216 교체 기록](../.verification/phase12-2c/cache-S0sPsM/cache.json)은 시험용 정면·전신·호텔 그림 각각 5단계, 총 15건이다. 유리 선택 저장 1회 이후 선택 ID를 유지했다. 두 빌드의 이미지 6개 URL을 다시 열 때 추가 HTTP 요청 없이 지문이 일치했다. [무손실 VP8L 시험](../.verification/phase12-2c/webp-VqNAqi/result.json)은 별도 투명 도형을 두 경로에서 48×96으로 읽은 결과다. 실사용 PNG를 WebP로 변환하지 않았다.

### 구도 조정과 준 등록

211의 `frame` 값은 원본 크기에 대한 백분율이다. 중심·머리·무릎 아래·발은 `center/head/knee/foot`, 앞뒤 배율은 `frontScale/backScale`이다. 정면의 `profile`은 가로 기준 `x`, 원본 눈높이 `eye`, 추가 세로 이동 `y`, 균일 배율 `zoom`을 둔다. 현재 눈높이를 원 안의 약 43%에 맞췄다.

| 친구 | 전신 중심 / 머리 / 무릎 아래 / 발 | 정면 x / 눈높이 / y / 배율 |
|---|---|---|
| 유리 | 48.83 / 5.69 / 72.5 / 94.05 | 50 / 31 / 0 / 1.32 |
| 민 | 49.93 / 5.99 / 73.7 / 94.18 | 50 / 28 / 0 / 1.48 |
| 미아 | 48.29 / 1.17 / 70.2 / 99.02 | 51 / 24 / 0 / 1.47 |
| 준 | 사진 미등록. 기존 실루엣 사용 | 이름 표식 |

전신은 128×128 투명도 표본으로 공백과 불투명 바탕을 거른다. 머리·발·중심이 4%p 넘게 바뀌면 실제 보이는 범위를 다시 잡고 기존 무릎 상대 위치를 옮긴다. 표본 기준은 선명한 픽셀의 알파값 180 초과다. 무릎은 긴 옷에 가려질 수 있는 구도 추정값이다. 자세가 달라지면 211을 직접 조정하고 수동값만 쓰려면 해당 `frame.autoFit`을 `false`로 둔다. 217에서 투명 여백과 중심을 바꾼 모의 전신으로 보정을 검사했다.

준 원고가 승인되면 같은 Avatar 폴더에 `Jun_1.png`와 `Jun_전신.png`를 넣고 211의 `jun` 항목에 각각 `card`와 `fullBody`를 지정한다. `chat`을 null로 두면 정면을 재사용한다. 1:1 정면, 2:3 투명 전신을 권장한다. 머리와 신발·손끝 바깥에 여백을 두고 211의 좌표와 눈높이를 다시 맞춘다. 컨테이너로 배포한다면 `.dockerignore`에도 승인한 두 이름을 예외로 추가한다. 재빌드 후 네 자리·모바일·저장 복원과 216·217을 다시 검증한다. ID와 DB는 유지한다.

### 실행 결과와 자료 보호

기존 pytest와 신규 화면 검증의 단위가 다르므로 합산하지 않았다. 테스트는 프로젝트 루트 기준으로 서버 네트워크 예보와 학습·외부 추적을 끄고 임시 DB·합성 회원을 사용했다. 브라우저는 Chromium 159.0.8154.107이다.

| 실행 | 확인한 결과 |
|---|---|
| `.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short` | [기존 백엔드 572 통과](../.verification/phase12-2c/b2.txt), 실패·건너뜀 0. Starlette, Authlib 사용 중단 예고와 Python 3.14에서 Pydantic V1 관련 기존 경고 3건 |
| `python -X utf8 -m pytest`에 research의 099·111·126·140·153·165·194 테스트 파일을 지정하고 `-q --tb=short` 적용 | [기존 연구 145 통과](../.verification/phase12-2c/r2.txt), 실패·건너뜀 0. 기존 합계 717 통과, 신규 Python 시험 0건 |
| `frontend`에서 `npm run lint`, `npm run build` | [ESLint](../.verification/phase12-2c/lint6.txt)와 [빌드](../.verification/phase12-2c/build6.txt) 통과. 원본과 빌드의 PNG 21개 SHA-256 일치 |
| `node tests/014_flow.mjs --friends --voice` | [두 계정·두 탭·언어와 회원별 복원](../.verification/phase12-2c/browser9.txt), [215 기록](../.verification/phase12/browser/browser-AxiC1E/friends.json). 미선택 → 유리 → 민 → 미아 미리보기 취소 → 준 → 초기화 → 미아 저장, 닫기·지연 응답·재시도 확인 |
| `node tests/014_flow.mjs --friends --final-handoff --voice`와 `--final-handoff` 별도 재검사 | [통합 실행](../.verification/phase12-2c/browser4.txt), [네 폭의 카드·대화·일정 93개 관찰](../.verification/phase11-final-plus2/browser/handoff-KMgwUP/handoff.json)에서 가로 넘침 최대 0px. [320px 식당](../.verification/phase11-final-plus2/browser/handoff-KMgwUP/restaurant-narrow.png) · [영어 1920px](../.verification/phase11-final-plus2/browser/handoff-KMgwUP/english-wide.png) |
| `node tests/014_flow.mjs --tourism --recommendations --courses --chat` | [실제 FastAPI·LangGraph·자체 MCP](../.verification/phase12-2c/browser8.txt), 36문항·12축·재검사, 최초 추천과 재추천·저장·P/P&J/J·회원 격리, [모의 503](../.verification/browser-pHkpGq/21-image-retry.png) 후 [실제 성공](../.verification/browser-pHkpGq/23-top3-desktop.png) |
| `node tests/014_flow.mjs --final-plus` | [관광·연박 22회 관찰](../.verification/phase11-plus/browser/plus-UgVkle/visual.json)에서 PC·모바일 가로 넘침·검사 대상 겹침·문구 잘림 0건 |
| `node tests/216_friend_cache.mjs` 및 215 안의 217 | 동일 이름 교체, 미등록 파일, 0·2·4인 모의 배치, 개별 404와 불투명·미등록 전신, 손상 정면, 여백 변경을 포함한 격리 8종 통과. 실제 3명과 준 실루엣은 별도 측정 |
| `node tests/219_place_images.mjs` | [신규 검사 12묶음 통과](../.verification/phase12-2c/places-cJZhRD/checks.json). 그림 15종 × 4폭 각각 한영 교차, 모호한 업종, 정상 사진 우선, 첫 주소 404 후 같은 지점 보조 주소, 지연·순서 역전, 누락, 디코딩 실패와 최종 아이콘, 페이지 오류 후 재시도. 외부 사진 요청은 같은 장소의 로컬 바이트로 모의했다. |

214의 [15조합 원기록](../.verification/phase12/matrix-986ff62f04064f82af25d4690c24cfa4.json)은 미선택 포함 5상태 × 기본/T/F 3종이다. 말투 안의 본문 차이 0/15, 추천·저장 비교 차이 0/15였다. 본문 지문은 말투별로 3개, 여행 결과 지문은 1개다. 조합별 후보 조회 2회와 주변 조회 9회, 합계 165회다. 자동 ID와 시각을 분리한 결과 파일은 직전 `matrix-a09eb5840ecb4bb8b89fa8c0ea91fb04.json`과 동일했다. 추천 카드·계획은 40/25/20/15와 기존 정책을 유지한다. 첫 대화와 추가 대화에서 친구만 바꿀 때 입력·대화·스크롤·추천 내용이 유지됐고 추가 추천 요청은 0회였다.

**발견 후 고친 문제**도 기록한다. 기존 업종 세 가지와 한 장의 그림만 가정한 검사를 최종 그림·실제 출처·아이콘까지 구분하게 바꿨다. 디코딩 직전 문구를 읽어 사진 권리가 빠진 것으로 판정한 실패는 최종 표시를 기다린 뒤 같은 권리와 ID를 대조해 해소했다. 브라우저가 이미 해독한 시험 이미지를 재사용해 404 요청이 생략된 경우는 각 장애 시험에서 문서를 새로 열었다. 저장 목록 검증의 중복 변수 선언도 수정하고 다시 검사했다. 개발 서버가 임시 브라우저 폴더까지 감시하던 문제는 경로 분리로 해결했다. 가상 초안의 직접 경로가 200을 반환했던 문제는 원본 경로 차단을 추가해 수정했다. 격리 재시험에서 원본 6개 경로는 403, 미등록 공개 주소 3개는 404였다.

작업 시작 시 [Git 상태](../.verification/phase12-2c/status.txt)와 차이 통계, 대상 지문을 보관했다. 회원·검수 SQLite 두 원본은 읽기 전용으로 열어 각각 일관된 백업을 만들었다. 원본과 백업의 무결성 정상, 외래키 위반 0건, 원본 DB 전후 지문 일치다. 실사용 DB 기동·마이그레이션·회원 수정은 하지 않았다. [기존 보호 장부와 재대조](../.verification/phase12-2c/checked.json)한 관광·캐시·모델·검수 등 1,638개에 불일치가 없었다. 두 이미지 폴더와 이전 공개 사본의 최초 27개 지문을 모두 다시 확인했다. 민 전신은 아래의 이전 파일에서 동일 지문을 찾았다. 대형 외부 원본과 발표 자료는 작업 대상에서 제외했다. 모델 학습·다운로드, 외부 유료 호출, Git 이력·인덱스 변경은 없었다.

### 변경 파일과 인계

작업 시작 지문 기준 직접 관리 파일 **추가 2, 수정 24, 삭제 0**이다. 자동 생성 빌드와 로컬 검증 기록은 별도다. 이번에 전달받은 그림은 이미 폴더에 있던 원본이다.

| 위치 | 파일과 역할 |
|---|---|
| 신규 | `frontend/src/218_place_kind.js` 장소 분류와 영문 명칭, `frontend/tests/219_place_images.mjs` 격리 이미지 회귀 |
| 구성 | `frontend/vite.config.js` 승인 목록과 지문·개발 갱신·원본 차단, `.dockerignore` 이전 사본·초안 제외 및 승인 경로 전달 |
| frontend/src | `007_App.jsx` 표시 언어와 초기 실패, `055_Tourism.jsx` 관광 조회, `063_Recommendations.jsx` 추천 대기·장애, `070_Courses.jsx` 코스·저장 목록·계획, `074_TravelChat.jsx` 대표 방문 및 대화 대기·재시도 |
| frontend/src | `182_trip_story.js` 같은 방문지 후보 순서, `183_PlaceView.jsx` 디코딩과 출처·공통 그림·최종 표시, `184_trip.css` 비율·고정 영역과 저장 목록 반응형 배치 |
| frontend/src | `211_travel_friends.json` 승인 파일과 구도, `212_TravelFriend.jsx` 표시와 여백 보정, `213_friend.css` 앞뒤 비율과 발 기준 |
| frontend/tests | `058_tourism.mjs` 실제 사진과 업종, `075_travel_chat.mjs` 카드·저장·오류, `215_travel_friend.mjs` 원본과 요청, `216_friend_cache.mjs` 교체·공개 경계, `217_friend_lineup.mjs` 비율·배치·오류 검증 |
| 문서 | `AGENTS.md` 적용 원칙, `README.md` 교체와 실행, `FILE_ORDER.md` 번호, `STUDY_GUIDE.md` 복습, `IMPLEMENTATION_STATUS.md` 현황, 기존 `MD모음_PHASE/PHASE12.md`에 이 절 추가 |

복습할 때는 `00_Remind/01_Python/01_basic.py` 56~83행의 목록·사전 → 218 `placeKind`, 211 등록 정보 → `08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행의 조건 분기 → 182 `imagesFor`, 183 `Frame`, 212 `Figure` 순서가 좋다. 두 수업은 Python 파일이라 셀 번호는 없다. 수업 외 내용은 Vite의 내용 지문, React의 장소별 상태 교체, 투명 여백과 배치 계산, 브라우저 요청 제어다. 수업 원본은 읽기만 했다.

**다음 작업**은 승인된 준 정면·전신을 등록한 뒤 네 실사진의 가장자리와 간격을 실물 스마트폰에서도 확인하는 것이다. 실기기, 외부 배포 캐시, 모든 원격 주소, 모든 미래 원고의 자세와 미세한 가장자리 품질은 이번 시험으로 보장할 수 없다. 아바타 성격·감정 추론·음성·신체 동작은 추가하지 않았다. 마지막 번호는 **219**, 다음은 **220**이다.

**실제 파일 교체 후 다시 확인한 내용**도 구분해 남긴다. 작업 도중 `Min_전신.png`가 검은 바지에서 청바지 판본으로 바뀌었다. 첫 검사 때 1,202,739바이트였고 이전 파일과 같은 지문은 `원본 및 기타/(이전)Min_전신.png`에 있다. 현재판은 1,383,534바이트다. 211이나 DB를 손대지 않고 [다시 빌드](../.verification/phase12-2c/build6.txt)하자 민 전신의 버전이 `b84d9a70a425b99a`에서 `137badce6096245a`로 바뀌었다. 다른 20개의 사진 지문은 그대로였다. [처음 확인한 민](../.verification/phase12/browser/browser-Jqr3oW/lineup-pc-min.png)과 [교체 후 민](../.verification/phase12/browser/browser-AxiC1E/lineup-pc-min.png)을 비교할 수 있다. 새 민의 머리 상단 실측은 6.12%로 기존 5.99% 기준과 약 0.13%p 차이다. 실제 배치에 잘림이 없어 등록값을 유지했다. 표의 파일 수치와 선택창은 교체 후 기준이며, [확대 부분 검사](../.verification/phase12-2c/avatar-details.png)와 말투 포함 통합 기록은 교체 전 기준이다. [교체 후 회원별 화면 재검증](../.verification/phase12-2c/browser10.txt)에서도 선택과 복원이 유지됐다.

미아의 별도 원고는 첫 관찰 때 `PnJ_Mia_전신1.png`, 이후 `Mia_전신1.png`라는 이름으로 확인했다. 추가된 원고는 등록하지 않았다. 공개 대상은 승인된 `Mia_전신.png`다. 이 작업 중의 외부 이미지 변경은 개발 파일 개수에서 제외했다. 두 파일 모두 직접 편집·이동·삭제하지 않았다.

## 12차-3

### 선택한 친구와 대화하기

이번 작업에서 **민과 미아의 전신 사진 두 장을 교체하고, 첫 인사를 건네는 친구와 대화 중의 친구를 같은 회원 설정으로 연결했다.** 처음엔 정면 사진을 크게 보이고, 전송을 시작하는 순간부터는 작은 프로필과 이름만 남긴다. 힘든 이야기를 나누는 동안 크게 웃는 사진을 반복하거나 감정에 따라 표정을 추측하지 않는다.

이전에는 마이페이지와 대화창에 모두 작은 표식이 보였다. 이제 첫 질문 옆에 212의 기존 서울 풍경과 투명한 상반신을 배치한다. 인사말은 074의 원래 한 문장 묶음을 그대로 쓴다. 미선택은 PnJ, 준은 실루엣과 이름이다. 기본값에서 처음 보이는 유리는 선택을 확정할 때만 저장된다.

| 화면 | 1366×920 | 390×844 모바일 모사 |
|---|---|---|
| 민 전신과 손 인사 | [민 선택](../.verification/phase12-3/browser-kqL3u6/lineup-pc-min.png) | [민 선택](../.verification/phase12-3/browser-kqL3u6/lineup-mobile-min.png) |
| 미아 전신과 재킷 | [미아 선택](../.verification/phase12-3/browser-kqL3u6/lineup-pc-mia.png) | [미아 선택](../.verification/phase12-3/browser-kqL3u6/lineup-mobile-mia.png) |
| 유리 첫 인사 | [PC 인사](../.verification/phase12-3/browser-kqL3u6/hello-pc-yuri.png) | [모바일 인사](../.verification/phase12-3/browser-kqL3u6/hello-mobile-yuri.png) |
| 민·미아 첫 인사 | [민](../.verification/phase12-3/browser-kqL3u6/hello-pc-min.png) · [미아](../.verification/phase12-3/browser-kqL3u6/hello-pc-mia.png) | [민](../.verification/phase12-3/browser-kqL3u6/hello-mobile-min.png) · [미아](../.verification/phase12-3/browser-kqL3u6/hello-mobile-mia.png) |
| 사진 없는 상태 | [준](../.verification/phase12-3/browser-kqL3u6/hello-pc-jun.png) · [미선택](../.verification/phase12-3/browser-kqL3u6/hello-pc-default.png) | [준](../.verification/phase12-3/browser-kqL3u6/hello-mobile-jun.png) · [미선택](../.verification/phase12-3/browser-kqL3u6/hello-mobile-default.png) |
| 첫 공감과 날짜 안내 | [대화 중 미아](../.verification/phase12-3/browser-kqL3u6/talk-pc.png) | [대화 중 미아](../.verification/phase12-3/browser-kqL3u6/talk-mobile.png) |
| 친구 변경 | [미아에서 민으로 변경한 뒤](../.verification/phase12-3/browser-kqL3u6/changed-pc.png) | [준과 기존 추천 유지](../.verification/phase12-3/browser-kqL3u6/kept-mobile.png) · [미아로 변경하고 긴 초안 유지, 320px](../.verification/phase12-3/browser-kqL3u6/short-viewport.png) |
| 추천과 추가 대화 | [실제 TOP 3](../.verification/phase12-3/browser-kqL3u6/results-pc.png) · [이어 쓰기](../.verification/phase12-3/browser-kqL3u6/followup-pc.png) | [재추천 결과](../.verification/phase12-3/browser-kqL3u6/results-mobile.png) · [추가 대화](../.verification/phase12-3/browser-kqL3u6/updated-mobile.png) · [영문](../.verification/phase12-3/browser-kqL3u6/updated-en.png) |

캡처는 로컬 검증 자료다. 회귀용 합성 계정과 합성 발화만 썼다. 화면 안의 사진과 연결, 조작 여부는 Chromium에서 확인했으며 실제 사용자 만족도 평가는 하지 않았다.

### 사진 등록과 화질

정면과 전신을 읽는 폴더는 `frontend/src/images/Avatar/`다. 원본을 변환하거나 다시 저장하지 않았다. 파일 내용의 SHA-256 지문 앞 16자리를 URL의 버전으로 사용한다. 지문은 내용이 같은지 비교하는 값이다.

| 친구 | 유지한 정면 | 전신 등록 변경 | 배포용 버전 | 211에서 사용한 가로 중심 / 머리 / 무릎 아래 / 발끝 (%) |
|---|---|---|---|---|
| 유리 | `Yuri_1.png` | `Yuri_전신.png` 유지 | `1bfae61a01e899c9` | 47.73 / 8.64 / 72.5 / 93.46 |
| 민 | `Min_1.png` | `Min_전신.png` → `Min_전신1.webp` | `034cc73311a6640b` | 50.99 / 6.15 / 73.7 / 94.19 |
| 미아 | `Mia_1.png` | `Mia_전신.png` → `Mia_전신1.png` | `186c1086da27176c` | 49.27 / 1.17 / 71 / 99.02 |
| 준 | 미등록 | 미등록 | 요청 없음 | 기존 공통 실루엣 |

파일명을 대조하고 Pillow로 구조 검사 후 다시 열어 전체를 디코딩했다. Chromium에서도 원본을 읽었다. 알파는 픽셀의 불투명도를 0~255로 표시한 값이다. 알파 0은 완전 투명, 인물 범위는 희미한 점의 영향을 줄이려고 10 이상으로 정했다. 좌표는 좌측 상단을 0으로 세고 끝 픽셀을 포함한다.

| 항목 | 민 | 미아 |
|---|---|---|
| 실제 형식과 크기 | WebP 무손실 VP8L, 1365×2048, 가로/세로 0.66650 | PNG, 1024×1536, 2:3 |
| 바이트 | 544,920 | 901,329 |
| 알파 0 | 2,158,264픽셀, 77.2044% | 1,050,304픽셀, 66.7765% |
| 인물 범위 | x 366~1025, y 126~1928 | x 220~788, y 18~1520 |
| 여백 좌·상·우·하 | 366·126·339·119px | 220·18·235·15px |
| 육안 확인 | 머리, 어깨와 들고 있는 손가락, 뒤쪽 운동화가 보인다. | 머리와 어깨에 걸친 재킷, 드레스와 구두를 확인했다. |

두 파일 모두 확장자와 내부 형식이 같고 네 가장자리의 불투명 픽셀은 0개다. 미아는 최대 알파 254, 인물 영역 중앙값 253이고 범위 밖에 알파 5 이하인 점이 222개 있다. 화면에서 사각 배경이나 뚜렷한 띠, 손가락 손실은 보이지 않았다. 무릎 위치는 의상과 자세를 보고 정한 배치 기준이다. [원본 검사](../.verification/phase12-3/measure/metrics.json) · [밝은 배경](../.verification/phase12-3/measure/avatar-white.png) · [어두운 배경](../.verification/phase12-3/measure/avatar-dark.png) · [외곽 확대](../.verification/phase12-3/measure/details-dark.png)

**유리의 등록 경로는 그대로 유지했다.** 처음에는 등록명과 별도로 `Yuri_전신1.png`가 있었고, 이후 그 내용이 원래 등록명 `Yuri_전신.png`에서 확인됐다. 등록 경로는 유지하고 현재 1365×2048 파일의 여백에 맞춰 기준점만 조정했다. `Yuri_1.png`도 첫 검사와 개발 서버 확인 당시에는 리본이 있는 1,669,518바이트였고 최종 시점에는 올림머리와 분홍 블라우스의 1,117,035바이트였다. 두 정면 모두 1254×1254다. [첫 판본](../.verification/phase12-3/browser-wNzpyS/hello-pc-yuri.png)과 [마지막 판본](../.verification/phase12-3/browser-kqL3u6/hello-pc-yuri.png)의 지문은 `aaf8de1765367560` → `98a87667268b34fe`로 바뀌었다. 원래 리본과 최종 올림머리 모두 화면 위쪽이 잘리지 않았다. 작업자가 파일을 옮기거나 다른 이름을 유리로 지정하지 않았다. 이전 정면과 전신의 지문은 보관 폴더에서 확인했고 앱에서 그 폴더를 읽지 않는다.

### 대화가 바뀔 때 처리하는 일

007의 로그인 회원 단위로 212 `FriendProvider`가 열린다. 본인 전용 `GET /api/me/avatar`와 저장에 성공한 `PATCH` 결과만 화면에 반영한다. 074의 대화 상태와 API 요청은 선택창 밖에서 계속 유지된다. 선택창의 미리보기나 이름은 추천·공감의 입력에 들어가지 않는다.

| 단계 | 실제 화면과 동작 |
|---|---|
| 첫 화면·작성 중 | 원래 질문 한 번과 정면 사진을 배치한다. 첫 인사를 위해 대화 API를 호출하지 않는다. 아직 전송하지 않은 상태에서 친구를 바꿔도 초안은 남는다. |
| 첫 전송·생략 | 바로 작은 프로필로 줄인다. 입력을 보냈을 때는 사용자 말풍선을 보여준다. `busy`는 실제 요청이 진행 중이라는 표시다. [응답 대기](../.verification/phase12-3/browser-kqL3u6/waiting-pc.png) 중 이름 옆 프로필 테두리와 한 번 움직이는 모래시계가 나타난다. |
| 공감·날짜·스타일 | 073의 응답 본문을 그대로 보여준다. 날짜는 화면에서 처리하므로 대기 표시가 없다. 이전 단계로 돌아가도 큰 인사가 반복되지 않는다. |
| 추천·결과 | [실제 코스 조회](../.verification/phase12-3/browser-kqL3u6/looking-pc.png) 중에만 여행을 찾는다고 알린다. `result.status`에 따라 기존 안내와 카드를 표시하고, 상단 조건 확인과 하단 이어 쓰기에 같은 회원의 작은 프로필을 붙인다. |
| 유지·추가·재추천 | 결과를 받기 전에는 단순 유지일 수도 있으므로 ‘말씀하신 내용을 확인하고 있어요…’로 안내한다. 응답의 `keep_result`와 `dialog.action`이 기존 조건을 남길지 바꿀지 결정한다. |
| 오류·취소 | [오류와 재시도](../.verification/phase12-3/browser-kqL3u6/retry-pc.png) 때 입력을 남기고 대기를 끝낸다. 중복 요청은 이미 처리 중인 요청이 있으면 막는다. 취소·120초 제한·페이지 이탈 후에는 늦게 도착한 응답을 버린다. 브라우저 취소만으로 서버 작업까지 멈춘다고 보장하지 않는다. |

**대기 중 변경을 검증한 순서**

1. 민으로 보낸 첫 요청은 격리 서버가 실제로 처리했다. 브라우저에서 응답 전달만 잠시 보류하고 같은 폼을 연속 전송했다. 미아로 바꾼 후에도 전송은 한 번이었고 미아와 함께 원래 공감과 날짜 질문이 나타났다. 503·취소·시간 초과의 세 시험 요청과 정상 한 건을 구별했다.
2. 여행 스타일 초안을 쓰고 미아에서 민으로 바꿨다. 초안과 이전 말풍선을 비교했다. 추천 요청을 보낸 뒤 유리를 미리 보는 동안 결과를 도착시켰다. 선택창의 포커스가 유지됐고 확정 후 프로필만 유리로 바뀌었다.
3. ‘그대로 진행해줘’의 응답을 기다리며 준으로 바꿨다. 기존 TOP 3의 선택 ID·제목·점수가 같았다. 320×460에서 긴 추가 요청을 작성하고 버튼이 화면에 보이는 위치에서 미아로 변경해 스크롤과 입력값을 대조했다. 이후 카페 요청을 한 번 보냈을 때 새 조건 한 개만 서버로 전달됐다.
4. 마이페이지·첫 대화·추가 대화에서 같은 선택창을 쓴다. 저장 실패 시 적용 중인 친구를 유지하고 재시도한다. 다른 탭과 회원 전환은 기존 007·212의 요청 취소와 서버 재조회 경계를 유지한다. 070의 저장 목록에는 현재 친구와 여행을 시작하는 링크가 있고, 저장된 일정 자체에는 채팅 기록이나 아바타가 없다.

현재 여행 방문 기록에 `pnjCompact`라는 참·거짓 표시만 남긴다. 같은 방문에서 새로고침하면 큰 인사를 다시 띄우지 않는다. 회원의 친구 설정과 선택한 여행은 서버에서 다시 읽을 수 있다. 이전 발화·기분·초안·미저장 추천은 화면을 떠나면 사라지는 기존 정책을 유지한다. 대화 내용 복원이나 장기 기억을 추가하지 않았다. 홈에서 새 여행을 시작하면 큰 인사가 다시 나온다.

### 구현 중 확인해 고친 부분

- 추천 응답이 빨라도 대기를 최소 1초 유지하던 처리를 제거했다. 기존 중복 방지와 요청 구분은 그대로 두었다. 응답 때문에 결과 제목으로 스크롤하는 처리는 친구 선택창이 열려 있으면 생략한다.
- 첫 진입에서 입력 영역 전체가 갈색 사각선으로 강조돼 자동 포커스를 생략했다. 키보드로 선택한 버튼과 입력란의 포커스 표시, 닫은 뒤 원래 버튼으로 돌아오는 동작은 남겼다. 준은 작은 표식의 밝은 글자색을 큰 실루엣이 물려받아 배경에 묻혀 짙은 녹색으로 바로잡았다.
- 215의 모의 회원은 대화 사진만 실패하도록 만들어져 마이페이지의 정면 사진 실패를 더는 재현하지 못했다. 정면 자체 실패와 인사·대화 전용 사진에서 정면으로 돌아오는 시험을 분리했다. 장소 사진이 늦게 열리면서 출처 문구가 바뀌던 비교는 모든 사진이 준비된 뒤 전체 카드와 스크롤을 대조하도록 고쳤다.
- 320×460에서 화면 밖 변경 버튼으로 브라우저가 먼저 스크롤해 267px 차이가 났다. 변경 버튼이 보인 시점부터 저장과 닫기를 비교해 같은 위치인지 재검증했다. 219가 사용 중인 5173 포트와 충돌해 시험 서버에만 다음 빈 포트를 허용했다. 기존 서버를 끄거나 앱의 포트 정책을 바꾸지 않았다.

### 실제 검증 기록

모든 회원 시험은 격리된 SQLite와 합성 계정으로 실행했다. Python의 테스트 수와 브라우저의 시나리오 묶음은 합산하지 않는다. 실패 원인을 확인한 중간 실행은 별도 파일에 남기고 아래에는 재검증한 결과를 적었다.

| 구분 | 명령과 결과 |
|---|---|
| 기존 백엔드 | 프로젝트 루트에서 `.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short`를 실행했다. [572 통과, 실패·건너뜀 0](../.verification/phase12-3/b1.txt). 기존 의존성 경고 3건이 있다. |
| 기존 연구 | `python -X utf8 -m pytest`에 research의 099·111·126·140·153·165·194 테스트 파일과 `-q --tb=short`를 지정했다. [145 통과, 실패·건너뜀 0](../.verification/phase12-3/r1.txt). 기존 합계 717건이며 Python 시험을 새로 추가하지 않았다. |
| 실제 추천 불변성 | 214와 `PNJ_AVATAR_MATRIX_REPORT=1`로 [5상태 × 기본/T/F](../.verification/phase12/matrix-77d2bf0d92504f568ff8ebc44a625034.json)를 다시 실행했다. 서로 다른 결과 0/15. 대화 본문 지문은 말투별로 1개씩 총 3개, 추천·저장 지문은 전체 1개였다. 2C의 조합 결과 JSON과 파일 지문까지 일치했다. |
| 프런트엔드 | `frontend`에서 [npm run lint](../.verification/phase12-3/lint5.txt), [npm run build](../.verification/phase12-3/build5.txt) 통과. 승인된 6장만 dist/friends에 있으며 원본과 바이트 지문이 같다. |
| 최종 이미지 통합 | [node tests/014_flow.mjs --friend-chat --friends](../.verification/phase12-3/browser9.txt). 220 신규 **8묶음, 37화면**과 기존 215·217이 통과했다. [대화 측정](../.verification/phase12-3/browser-kqL3u6/friend-chat.json) · [회원·자산](../.verification/phase12-3/browser-kqL3u6/friends.json) · [배치·움직임](../.verification/phase12-3/browser-kqL3u6/lineup.json) |
| 계정·말투·저장 | [014 --friends --final-handoff --voice](../.verification/phase12-3/browser7.txt). 한영 가입·로그인, 회원 A/B와 두 탭, MBTI 변경·삭제, 36문항·12축·재검사, 초기화·재로그인, 84.52% 동점, 근거·저장 복원, 모의 이미지 실패와 재시도를 확인했다. 유리의 정면 교체 전 실행이며 교체 후 친구·회원 경로를 위 통합 시험으로 재확인했다. |
| 관광·코스 | [014 --tourism --recommendations --courses --chat](../.verification/phase12-3/browser5.txt). 실제 FastAPI·LangGraph·자체 MCP, 관광과 행사 조회, 음주 회피와 춤, 개인화 추천, 운영 충돌, P/P&J/J, 재로그인과 타인 접근 거절을 확인했다. |
| 대화 경계 | [014 --chat --final-limits](../.verification/phase12-3/browser8.txt). 1,001자를 넣어 1,000자 제한 확인, [32개 후 질문과 33번째 입력 보존, 취소 후 31개](../.verification/phase11-final/browser/limits-e98Fm6/turn-counts.json), 다일·야간 숙박 희망, 취소된 응답과 재시도까지 통과했다. |
| 기존 이미지 시험 | [219 장소 그림 12묶음](../.verification/phase12-2c/places-UVLDZV/checks.json)과 [216 같은 파일명 교체 5단계](../.verification/phase12-2c/cache-Y55VXy/cache.json)가 통과했다. 전자는 합성 장소와 로컬 실제 사진 바이트, 후자는 시험용 사진과 모의 회원 설정을 사용했다. 기존 검사기의 출력 폴더에 고유한 새 디렉터리를 사용했다. |

214에서 호출한 관광 도구는 `recommendation_candidates` 30회와 `course_neighborhoods` 135회로 총 165회다. 코스의 일회성 선택 ID와 저장 시각·자동 생성 ID를 제외하고 방문지 ID·순서·적합도·일정·근거·계획을 비교하고 저장 15건도 다시 읽었다. 실제 문의를 대신한 합성 문장과 동일한 성향으로 검증했다. 추천 가중치 40/25/20/15, 기본·T·F 말투, 공감과 조건 처리는 수정하지 않았다.

아래 크기는 Chromium 159.0.8154.107에서 CSS 픽셀로 측정했다. 화면 4종 × 4명에서 선택창 가로 넘침 0px, 대화 37화면에서도 문서와 패널 가로 넘침 0px였다. 실제 인물 이미지의 표시 높이에 원본 비율을 곱한 폭과 실제 표시 폭의 차이는 최대 0.014px 미만이었다. 선택 인물의 머리 위 여백은 약 6.5%다. 투명 영역은 옆 친구의 선택을 가리지 않았고 앞뒤 이동은 400ms, 빠른 연속 선택과 동작 줄이기를 확인했다.

| 브라우저 | 선택창 높이 / 인물 영역 높이 | 첫 정면 표시 칸 | 작은 원형 프로필 |
|---|---|---|---|
| 1366×920 | 866 / 627.6 | 409.7×398 | 52 |
| [1920×1080](../.verification/phase12-3/browser-kqL3u6/hello-wide-mia.png) | 866 / 627.6 | 409.7×399.8 | 52 |
| 390×844 | 731.5 / 303.4 | 128.7×138.7 | 42.9 |
| [320×740](../.verification/phase12-3/browser-kqL3u6/lineup-narrow-min.png) | 670.1 / 243.2 | 105.6×115.6 | 42.9 |

[개발 서버](../.verification/phase12-3/dev/dev-HJleVO/dev-check.json)는 개발용 회원 조회만 모의했다. PC와 모바일 각각 5상태에서 대화 첫 진입 시 전신 요청 0건이었다. 민·미아 새 전신의 내용 지문과 URL 버전이 개발판과 빌드판에서 일치했다. 구 전신 공개 주소는 404, 원본 직접 접근은 403이었다. 프로덕션 빌드는 실제 로컬 FastAPI의 격리 회원으로 시험했다. 시간 초과는 브라우저의 가상 시계를 진행했고, 일부 저장 실패·503과 네트워크 지연은 시험 경로에서 만들었다. 실제 서비스의 지연 시간을 뜻하지 않는다.

### 변경 파일과 자료 보호

직접 작성·변경한 파일은 **추가 1개, 수정 15개, 삭제 0개**다. 사용자 이미지의 작업 중 변경과 자동 생성한 dist·검증 결과는 이 집계에서 분리했다.

| 구분 | 파일과 역할 |
|---|---|
| 추가 | `frontend/tests/220_friend_chat.mjs`에서 실제 회원의 역할을 하는 합성 계정으로 첫 인사, 요청 보류, 실패·취소, 갑작스러운 전환과 복원을 검증한다. |
| 회원 표시 | `frontend/src/211_travel_friends.json` 승인 전신과 표시 좌표, `212_TravelFriend.jsx` 용도별 정면과 실패 복귀, `213_friend.css` 첫 화면 구도·대기·동작 줄이기 |
| 대화 | `frontend/src/074_TravelChat.jsx` 최초 전송과 작은 표시, 사용자 말풍선·대기·취소, 실제 응답 뒤 포커스, 한영 조작 문구 |
| 정적 자산 | `frontend/vite.config.js` 선택적 인사 전용 사진 허용, `.dockerignore` 민·미아 전신 등록명과 확장자 일치 |
| 검증 | `frontend/tests/014_flow.mjs`의 격리 서버와 220 연결, `215_travel_friend.mjs` 사진 준비·복구 검사, `219_place_images.mjs` 사용 중인 개발 포트 회피 |
| 관리 | `AGENTS.md` 표시 원칙, `FILE_ORDER.md` 번호, `README.md` 실행, `STUDY_GUIDE.md` 수업 연결, `IMPLEMENTATION_STATUS.md` 현황, 기존 `MD모음_PHASE/PHASE12.md`에 이 절 추가 |

수업 원본은 읽기 전용으로 확인했다. `00_Remind/01_Python/01_basic.py` 56~83행의 목록·사전·집합을 211의 등록 순서와 212의 사진 후보 중복 제거에 활용했다. `00_Remind/08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행의 상태에 따른 경로 선택을 074 표시 분기에 적용했다. 웹 화면에서 방문 기록의 참·거짓 값과 요청 식별자를 쓰는 이유, 220에서 실제 응답을 보류하는 이유를 코드 옆에 설명했다. 복습 순서는 211 → 212 → 074 → 213 → 220 → 214다.

[착수 당시 Git 상태](../.verification/phase12-3/status.txt)를 기준으로 기존 변경을 보존했다. 회원과 검수 SQLite는 읽기 전용으로 열어 백업했다. 두 원본과 백업 모두 무결성 검사 정상, 외래키 위반 0건, 원본 두 개의 전후 지문 일치다. [기존 보호 장부](../.verification/phase12-3/checked.json) 1,638개 대조에서 불일치 0개였다. [이번 전후 비교](../.verification/phase12-3/verified.json)에서 아바타·장소 원본과 이전 공개 사본의 착수 지문 31개 모두를 확인했다. 경로가 바뀐 유리 파일은 내용으로 대조했다. 작업 중 새로 나타난 `Jun_전신.png`와 `Jun_1.png`는 제작 중인 자료로 보고 등록·배포·품질 평가에서 제외했다. 실사용 DB 기동·마이그레이션, 대형 데이터 재처리, 신규 학습·모델 다운로드, 유료 호출, 발표 자료 변경과 Git 이력 변경은 없었다.

### 12차-4 이미지 제작 가이드

**가장 작은 다음 실험은 유리의 정면 한 장 추가다.** 지금의 반가운 정면은 첫 인사에 쓰고, 말할 때만 편안하게 경청하는 표정을 써 본다. 처음부터 여덟 종류를 그릴 필요가 없다. 아래 수치는 화면 실측에 맞춘 제작 권장값이다.

| 용도와 우선순위 | 표정·제스처와 구도 | 권장 원본과 여백 | 파일명과 211 등록 위치 |
|---|---|---|---|
| 기본 정면·첫 인사 | 현재의 자연스러운 미소. 정면 가슴 위, 양어깨가 보이게 한다. 손동작은 없어도 된다. | 투명 1:1, 1254×1254 유지 또는 1200~1536px. 머리 위 4~7%, 좌우 10~15%, 눈은 위에서 28~33% 부근 | 기존 `Yuri_1.png`, `Min_1.png`, `Mia_1.png`를 `card`에서 재사용. 준 승인 시 `Jun_1.png` |
| **첫 추가 후보** | 입을 다문 잔잔한 표정, 카메라를 보는 눈, 힘을 뺀 어깨. 경청·생각·위로·오류 재시도가 공유한다. 작은 원에서 손은 거의 보이지 않는다. | 투명 1:1, 1024~1254px. 정면과 눈 위치·크기를 맞추고 머리 위 5~8%, 좌우 12~15% | `Yuri_chat.png`부터 `chat`에 등록. 확장 시 `Min_chat.png`, `Mia_chat.png`, `Jun_chat.png` |
| 선택창 전신 | 현재 전신 재사용. 준은 힘을 뺀 자세나 가벼운 한 손 인사. 손끝·신발을 모두 넣는다. | 투명 2:3, 1365×2048 또는 1024×1536 이상 권장. 머리와 발 각각 4~7%, 가장 바깥 손끝부터 좌우 8~12% | 기존 3장 유지. 향후 준의 `Jun_전신.png` 승인 후 `fullBody`와 `frame` 확인 |
| 선택 사항인 환영 | 기존 정면을 유지하거나 작은 고개 인사, 어깨 옆 손 인사. 손은 위쪽에 두고 얼굴과 분리한다. 허리 위 구도는 손을 꼭 보여줄 때만 쓴다. | 투명 1:1, 1254~1536px. 머리 위 5~8%, 손까지 좌우 10% 이상. 모바일 하단은 옅게 사라져 중요한 부분을 두지 않는다. | `Yuri_greeting.webp` → 선택적 `greeting`. 다른 친구도 같은 방식이다. |
| 나중에 검토 | 추천 결과는 정면 미소, 오류·고민은 경청 사진을 먼저 재활용한다. 더 필요할 때만 작은 미소 또는 걱정 어린 눈매를 별도 제작한다. | 동일한 눈높이의 1:1 상반신. 피부색과 조명, 크기, 좌우 방향을 기존 정면과 맞춘다. | 예비 이름 `Yuri_joy.png`, `Yuri_care.png`. 아직 자동 분기나 등록 항목은 만들지 않았다. |

- **지금 기능을 쓰는 데 추가로 필요한 원본은 0장이다.** 모두를 실사진으로 보이려면 정면과 전신 2장씩 8장으로 충분하다. 지금 연결된 6장을 빼면 준 2장의 승인·연결이 남는다. 현재 폴더의 `Jun_1.png`와 `Jun_전신.png`를 모두 승인하고 화질·투명도 검사도 통과하면 준을 위해 더 제작할 필요는 없다. 경청을 분리할 때만 1명당 1장 추가해 3장씩 총 12장이다. 환영도 따로 원하면 1명당 1장 더해 16장이다. 감정별 세트를 먼저 만드는 것은 권하지 않는다.
- 사진을 승인한 뒤 `frontend/src/images/Avatar/` 바로 아래에 파일을 두고 211에서 해당 ID 항목만 바꾼다. 예를 들어 유리의 `"chat": null`만 `"chat": "Yuri_chat.png"`로 바꾸면 첫 화면에는 원래 정면이 남고 대화에서는 새 사진을 시도한다. 파일이 없거나 열리지 않으면 같은 사람의 정면, 그다음 표식으로 돌아간다. 다른 친구들의 파일을 기다릴 필요가 없다. 신규 파일명으로 컨테이너를 빌드할 때는 `.dockerignore`에 해당 파일만 예외로 추가한다.
- 같은 이름·구도로 교체할 때는 승인한 파일 내용만 교체한다. 개발 서버가 변경을 감지한 뒤 일반 새로고침하고 배포본은 `frontend`에서 `npm run build` 후 새 dist 전체를 배포한다. PNG·WebP를 그대로 쓰고 둘 다 있으면 등록된 확장자를 우선한다. 새 구도에서는 `profile.eye`와 작은 원형용 `zoom`, 전신 `frame`의 중심·머리·무릎·발 좌표만 점검한다. 현재는 인사와 작은 프로필이 기준 눈높이를 공유한다. 같은 이름으로 바꿔도 회원의 ID나 저장 계획은 바뀌지 않는다.
- 등록 후에는 220의 5상태·4폭, 215·217의 실패·복귀, 214의 15조합을 다시 실행한다. 경청과 안내는 실제 요청 단계에 맞추고 본인 감정이 명시되지 않거나 타인·과거의 이야기면 중립을 기본으로 둔다. 외형으로 말투나 감정을 판단하지 않는다.

**12차-3은 로컬 검증 범위에서 완료했다.** 모바일은 Chromium 화면과 터치 모사다. 320×460은 키보드가 차지한 공간을 가정한 시험으로 실기기 키보드, 실제 배포망 캐시와 컨테이너 배포는 확인하지 않았다. 준 실사진과 표정별 새 원고의 품질도 미검증이다. 이미지 생성·신체 변형·표정 자동 추론·음성·립싱크는 진행하지 않았다. 마지막 신규 번호는 **220**, 다음 번호는 **221**이다.

## 12차-4

### 유리가 말을 듣기 시작하는 순간과 준의 합류

**로컬 서비스에 네 명의 정면·전신 8장과 유리의 경청 사진 1장을 연결했다.** 첫 인사를 읽거나 글을 쓰는 동안 유리는 웃고 있다. 보내면 작은 경청 사진으로 바뀌고, 추천 코스 아래에서 이야기를 이어 갈 때도 같은 표정으로 듣는다. 준을 골랐던 회원은 이전과 같은 `jun` 값으로 새 사진을 본다. 회원 DB 전환은 필요 없다.

**승인본 변경** 12차-4 요청에 적힌 `Yuri_chat_1.webp` 107,098바이트와 해당 SHA-256 지문은 개발 폴더에서 확인되지 않았다. 파일 형식과 지문 차이를 사용자에게 알렸고, 이번 대화에서 현재 폴더의 **`Yuri_chat_1.png` 사용을 별도로 승인**받았다. 실제 적용 지문은 `431fe97af0f0d203577ca50fe6b02dbf14aa0a7653d0ee9d09637a2f6f991075`다. 두 파일의 동일성은 미확인이다. 준의 전신은 PNG가 없어서 요청에서 허용한 같은 이름의 WebP를 썼다.

![확대 및 52px에서 비교한 환영과 경청](../.verification/phase12-4/measure/welcome-listen.png)

위 비교는 배포 파일을 같은 좌표로 놓은 Chromium 확인용 화면이다. 위쪽은 312px, 아래쪽은 실제 대화 크기인 52px다. 아래 표에서 서비스와 연결한 별도 화면을 볼 수 있다.

|확인할 순간|브라우저 화면|
|---|---|
|처음과 새 대화|[PC 환영](../.verification/phase12-4/browser-NaCK8f/yuri-welcome.png) · [모바일 환영](../.verification/phase12-4/browser-pN3u0i/hello-mobile-yuri.png) · [새 대화](../.verification/phase12-4/browser-NaCK8f/yuri-new-mobile.png)|
|한 번의 전송을 순서대로 캡처|[① 작성](../.verification/phase12-4/browser-NaCK8f/01-writing.png) → [② 전송 직후](../.verification/phase12-4/browser-NaCK8f/02-sent.png) → [③ 응답 대기](../.verification/phase12-4/browser-NaCK8f/03-wait.png) → [④ 첫 답변](../.verification/phase12-4/browser-NaCK8f/04-answer.png)|
|일반 대화|[1366](../.verification/phase12-4/browser-NaCK8f/listening-pc.png) · [1920](../.verification/phase12-4/browser-NaCK8f/listening-wide.png) · [390](../.verification/phase12-4/browser-NaCK8f/listening-mobile.png) · [320](../.verification/phase12-4/browser-NaCK8f/listening-narrow.png) · [영문 UI](../.verification/phase12-4/browser-NaCK8f/listening-en.png)|
|추천과 추가 대화|[오류 후 재시도](../.verification/phase12-4/browser-NaCK8f/yuri-retry.png) · [조회](../.verification/phase12-4/browser-NaCK8f/yuri-search.png) · [추천 카드](../.verification/phase12-4/browser-NaCK8f/yuri-results.png) · [추가 입력](../.verification/phase12-4/browser-NaCK8f/yuri-followup.png) · [유지](../.verification/phase12-4/browser-NaCK8f/yuri-kept.png) · [재추천](../.verification/phase12-4/browser-NaCK8f/yuri-updated.png)|
|준 및 대화 중 변경|[마이페이지](../.verification/phase12-4/browser-pN3u0i/me-mobile-ko.png) · [준의 인사](../.verification/phase12-4/browser-NaCK8f/jun-first.png) · [준과 대화](../.verification/phase12-4/browser-NaCK8f/jun-chat.png) → [같은 초안에서 유리로 복귀](../.verification/phase12-4/browser-NaCK8f/back-to-yuri.png)|

### 전환을 결정하는 정보

|현재 상황|074의 판단과 212의 표시|
|---|---|
|새 여행을 열거나 입력란에 글 작성|환영 정면과 기존 안내를 한 번 보여 준다. 포커스·삭제·한글 조합 중 Enter는 전송이 아니다. 공백과 1,000자 초과 입력은 전송을 막는다.|
|첫 유효 요청이 나가는 순간|실제 요청 중 표시인 `busy`와 입력 유무로 즉시 경청을 표시한다. 정상 응답을 받으면 `markStarted`가 이 방문의 작은 표시를 고정한다.|
|첫 요청 거절 또는 실패|서버 거절은 응답이 도착한 때에 알 수 있다. 기다리는 동안 잠시 경청을 보이고 첫 요청이 거절되면 환영과 입력을 복구한다. 422·503·취소·시간 초과를 구분해 검사했다.|
|기분 생략을 직접 누른 경우|날짜와 스타일 입력 때 작은 기본 정면을 보인다. 이 경로에서는 첫 추천 전송이 경청의 시작이다.|
|첫 접수 이후|기분 수정, 날짜, 추천·유지·재추천, 오류와 재시도에도 작은 경청을 유지한다. 32회 이후의 질문·철회·초과 처리 정책은 073의 기존 검사를 따른다.|
|친구 변경|서버 저장이 완료된 친구를 현재 단계에 맞춰 표시한다. 미리보기·취소·저장 실패는 기존 친구를 유지한다. 대화 요청과 회원 설정 요청은 독립적이다.|
|새로고침과 새 여행|같은 방문은 기존 `history.state.pnjCompact` 참·거짓 값만 사용한다. 원문과 입력은 되살리지 않는다. 홈에서 새 여행을 열면 환영한다. 회원 ID나 원문을 방문 기록에 추가하지 않았다.|

기존에는 첫 요청의 성공 여부를 알기 전에 인사 축소를 고정했고, 용도가 바뀔 때마다 사진 컴포넌트를 다시 만들었다. 이제 전송 중 표시와 성공 기록을 구분한다. 212는 친구 ID가 같으면 사진을 유지한다. 해당 친구의 인사 화면에서만 경청을 미리 준비하며, 브라우저가 사진을 그릴 수 있도록 푸는 `decode()`가 끝난 뒤 한 장만 표시한다. 얼굴 두 장을 겹쳐 서서히 바꾸는 대신 준비된 사진으로 즉시 바꾼다. 기존 220ms 표식 등장과 선택창의 400ms 이동은 동작 줄이기에서 생략한다.

같은 사람의 전용 사진 → 정면 → 고유 표식 또는 실루엣 순으로 복구한다. 미선택·알 수 없는 ID에는 ‘PnJ 여행 친구’를 표시한다. 친구가 바뀌면 이전 사진의 완료 신호와 상태가 섞이지 않는다. 명단·마이페이지는 정면만 쓴다. 유리를 선택하지 않은 첫 대화나 전체 명단을 열었다는 이유로 유리 경청 사진을 받지 않는다. 전신은 선택창에서만 쓴다. 감정 추정, 응답 문구, 추천 입력과 저장 계획은 바꾸지 않았다.

### 승인 이미지와 배치

원본은 `frontend/src/images/Avatar/` 바로 아래에 있다. 확장자와 실제 형식이 일치하고 세 파일 모두 RGBA로 열렸다. 알파는 픽셀의 불투명도를 0~255로 나타낸 값이다. 투명 비율은 0인 픽셀만 세었고, 인물 범위는 10 이상인 좌표의 최솟값과 최댓값이다. 좌표는 0부터 세고 양 끝을 포함한다.

|활용|원본 형식과 크기|바이트|완전 투명|인물 x / y|여백 좌·상·우·하 px|
|---|---|---:|---:|---|---|
|[유리 경청](../frontend/src/images/Avatar/Yuri_chat_1.png)|PNG 1254×1254 · 1대1|1,187,766|848,552개 · 53.96%|167~1091 / 15~1253|167·15·162·0|
|[준 정면](../frontend/src/images/Avatar/Jun_1.png)|PNG 1254×1254 · 1대1|1,259,832|785,384개 · 49.94%|71~1215 / 61~1253|71·61·38·0|
|[준 전신](../frontend/src/images/Avatar/Jun_전신.webp)|무손실 WebP 1365×2048 · 약 2대3|403,680|2,176,425개 · 77.85%|374~995 / 120~1928|374·120·369·119|

[기존 유리 정면](../frontend/src/images/Avatar/Yuri_1.png)도 함께 비교했다. [파일별 측정값](../.verification/phase12-4/measure/metrics.json) · [흰색](../.verification/phase12-4/measure/avatar-white.png) · [검정](../.verification/phase12-4/measure/avatar-black.png) · [크림색](../.verification/phase12-4/measure/avatar-cream.png) · [흰 배경 확대](../.verification/phase12-4/measure/details-white.png) · [검정 배경 확대](../.verification/phase12-4/measure/details-black.png) · [얼굴 비교](../.verification/phase12-4/measure/portraits.png)

- 유리의 두 눈 중점 추정치는 정면 (50.260%, 30.736%), 경청 (50.261%, 30.789%)이다. 같은 1.32배에서 눈높이 차이는 52px 원으로 환산하면 약 0.04px다. 소수점은 원본 좌표를 환산한 추정치다. 실제 화면에서는 머리와 어깨의 방향이 유사하고, 입을 다물면서 턱이 약간 올라와 보인다. 확대하면 옆머리 가닥이 더 굵고 귀 주변 색이 따뜻해 보인다. 경청 사진의 인물 범위 밖에 알파 1~6인 픽셀 4,981개가 있으나 세 배경에서 뚜렷한 적·황·백 테두리나 사각 배경은 보이지 않았다. 이 판단은 추가 승인한 PNG에만 해당한다.
- 준 정면은 눈높이 28%, 균일 확대 1.48배로 설정했다. 전신 중심 50.18%, 머리 5.86%, 발 94.19%는 투명 여백 측정값이다. 무릎 아래 73.7%는 바지 주름을 참고한 배치 기준이다. 앞에 서면 머리 위 6.5%를 남기고 무릎 부근까지 보인다. 뒤로 가면 구두와 손끝이 보인다. 검정 배경에서는 검정 바지·구두 대비가 낮지만 선택창 배경에서는 형태를 구분할 수 있다. 정면 두 장의 아래쪽은 상반신 원고 끝에 닿는다. 원본 보정이나 가로·세로 개별 확대는 하지 않았다.

|친구|명단·환영 / 전신 / 경청|앞쪽 PC|앞쪽 모바일|
|---|---|---|---|
|유리|`Yuri_1.png` / `Yuri_전신.png` / `Yuri_chat_1.png`|[1366](../.verification/phase12-4/browser-pN3u0i/lineup-pc-yuri.png) · [1920](../.verification/phase12-4/browser-pN3u0i/lineup-wide-yuri.png)|[390](../.verification/phase12-4/browser-pN3u0i/lineup-mobile-yuri.png) · [320](../.verification/phase12-4/browser-pN3u0i/lineup-narrow-yuri.png)|
|민|`Min_1.png` / `Min_전신1.webp` / 정면 공유|[1366](../.verification/phase12-4/browser-pN3u0i/lineup-pc-min.png) · [1920](../.verification/phase12-4/browser-pN3u0i/lineup-wide-min.png)|[390](../.verification/phase12-4/browser-pN3u0i/lineup-mobile-min.png) · [320](../.verification/phase12-4/browser-pN3u0i/lineup-narrow-min.png)|
|미아|`Mia_1.png` / `Mia_전신1.png` / 정면 공유|[1366](../.verification/phase12-4/browser-pN3u0i/lineup-pc-mia.png) · [1920](../.verification/phase12-4/browser-pN3u0i/lineup-wide-mia.png)|[390](../.verification/phase12-4/browser-pN3u0i/lineup-mobile-mia.png) · [320](../.verification/phase12-4/browser-pN3u0i/lineup-narrow-mia.png)|
|준|`Jun_1.png` / `Jun_전신.webp` / 정면 공유|[1366](../.verification/phase12-4/browser-pN3u0i/lineup-pc-jun.png) · [1920](../.verification/phase12-4/browser-pN3u0i/lineup-wide-jun.png)|[390](../.verification/phase12-4/browser-pN3u0i/lineup-mobile-jun.png) · [320](../.verification/phase12-4/browser-pN3u0i/lineup-narrow-jun.png)|

[배치 측정](../.verification/phase12-4/browser-pN3u0i/lineup.json)에서 Chromium 1366×920과 1920×1080은 선택창 866px, 인물 영역 650px다. 390×844는 약 703px와 303px, 320×740은 약 643px와 243px다. 16조합 가로 넘침 최대 0px, 앞뒤 사진 64개에서 원본 비율로 계산한 너비와 렌더링 너비 차이 최대 0.016px 미만이었다. 이름·선택·발끝의 클릭 영역과 네 사람의 직접 선택, 빠른 교대와 모션 감소를 확인했다. 이름과 저장 상태를 정하는 기존 로직은 유지했다.

### 실행 결과와 시험 범위

기준은 12차-3의 572+145건이다. 이번에는 기존 서버·연구 시험을 그대로 다시 실행하고 브라우저 검사 221을 추가했다. 같은 시나리오의 재실행, 그 안의 15조합과 캡처 수를 시험 총계에 중복 합산하지 않았다.

|검사와 실행 방법|이번 결과|
|---|---|
|[백엔드](../.verification/phase12-4/b1.txt) · 루트 전용 가상환경에서 `PNJ_AVATAR_MATRIX_REPORT=1` 설정 후 `python -X utf8 -m pytest tests -q --tb=short`|572 통과, 실패·건너뜀 0. Starlette·Authlib의 지원 종료 예정 안내와 Pydantic v1의 Python 3.14 호환 경고 총 3건|
|[연구](../.verification/phase12-4/r1.txt) · 시스템 Python의 `python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short`|145 통과, 실패·건너뜀 0. 기존 합계 **717/717**|
|프런트엔드 · 이하 `frontend`에서 [npm run lint](../.verification/phase12-4/lint2.txt)와 [npm run build](../.verification/phase12-4/build2.txt)|둘 다 성공. 등록된 친구 사진 9장과 장소 그림 15장 포함|
|[014 + 220·215·217](../.verification/phase12-4/browser6.txt) · `node tests/014_flow.mjs --friend-chat --friends`|[기존 대화 8묶음·37화면](../.verification/phase12-4/browser-pN3u0i/friend-chat.json), [회원별 선택·다른 탭·저장 실패](../.verification/phase12-4/browser-pN3u0i/friends.json), 앞자리 16조합과 격리 자산 시험 통과. 준은 실제 사진을 요구하고 숨겨 둔 사진은 표시 판독에서 제외하도록 고쳤다.|
|[신규 221](../.verification/phase12-4/browser5.txt) · `node tests/014_flow.mjs --expressions`|[10묶음·20화면](../.verification/phase12-4/browser-NaCK8f/expressions.json) 모두 통과. 실제 여행 요청과 장애 주입을 포함한 12회 전송. 기존 37화면과 신규 20화면 모두 가로 넘침 최대 0px|
|[관광과 저장](../.verification/phase12-4/browser2.txt) · `node tests/014_flow.mjs --tourism --recommendations --courses --chat`|별도 FastAPI, 073 LangGraph와 자체 MCP 053·054로 장소 3건·행사 1건·빈 결과, 추천 후보와 일정·제약, 다른 회원의 접근 거절, P/P&J/J 및 저장 복원 확인|
|[대화 제한](../.verification/phase12-4/browser8.txt) · `node tests/014_flow.mjs --chat --final-limits`|1,000자, 조건 32개 이후 질문 허용·33번째 조건 거절과 초안 유지·철회 후 31개 복귀, 당일·다일·날짜 미정, 503 뒤 실제 재시도 통과|
|[한영·말투와 근거](../.verification/phase12-4/browser7.txt) · `node tests/014_flow.mjs --final-handoff --voice`|가입·로그인, 회원 전환, 프로필·MBTI 수정과 삭제, 36문항·12축·재검사, 기본/T/F, 동점과 근거 저장, 재로그인 복원 확인|
|[장소 12묶음](../.verification/phase12-2c/places-3pBxlt/checks.json) · `node tests/219_place_images.mjs`|별도 시험 자료에서 한영 4폭, 실사진 우선, 다른 실사진, 유형 그림·공통 그림·아이콘, 지연·잘못된 응답과 재시도 통과. 실제 관광 원본은 유지|
|[캐시와 단독 확장](../.verification/phase12-4/cache/cache-9mbYq3/cache.json) · `node tests/216_friend_cache.mjs`|격리 도형·모의 회원 및 기분 API. 같은 파일명의 경청 도형이 재빌드 후 66→98→100px, 개발 서버 실행 중 74→82px, 재시작 후 90px로 변경됐다. 경청만 교체하면 그 URL 지문만 바뀌고 회원 선택 저장은 1회 그대로였다.|

**실제 요청과 모의 구간** 014에서 격리된 새 SQLite와 합성 회원으로 실제 빌드 화면을 열었다. 사용자 원문을 사용하지 않았다. 화면을 관찰하는 동안 실제 서버가 계산한 답을 브라우저 시험에서만 잠시 보류했다. 서비스 코드에 대기 시간을 추가하지 않았다. 422·503, 시간 초과와 이미지 404·손상·지연은 제어한 장애다. [개발 서버 확인](../.verification/phase12-4/cache/dev-4hvFob/dev-check.json)은 실제 사진과 모의 회원·기분 응답을 조합했다. 첫 진입의 5상태×2폭에서 전신 요청 0건, 환영에서 응답 대기·날짜로 바뀔 때 추가 사진 요청 0건이었다.

**표시와 상태 유지** 유효한 첫 전송 전후를 브라우저가 다시 그리는 주기에 맞춰 13회 관찰했다. 그중 보이는 사진이 0장이거나 2장 이상인 경우는 각각 0회였다. 파일이 늦게 도착하는 별도 시험에서 표시 전후 사진·말풍선·날짜 칸의 좌표와 크기가 같았다. 최초 인사에서 대화로 바뀔 때는 의도적으로 큰 구도에서 작은 프로필로 바뀐다. 이 수치는 모든 기기와 네트워크에서 깜빡임이 없다는 보증으로 쓸 수 없다.

준을 저장하고 다시 로그인한 뒤 준의 정면을 확인했다. 유리와 대화하다 준을 미리 보고 취소하거나 저장 실패를 일으켜도 유리와 초안이 유지됐다. 재시도로 준을 확정한 뒤 다시 유리를 선택하면 경청이 돌아왔다. 한 번의 추천 대기 중 준을 거쳐 유리로 돌아온 경우에도 요청은 한 번이었고 받은 방문 후보 ID가 카드와 일치했다. 추가 대화의 입력·스크롤·기존 카드, 빠른 연속 선택과 늦은 사진 완료, 기본값 복귀, 다른 계정과 탭의 소유권도 점검했다. 경청 파일의 404와 디코딩 실패에서는 유리 정면, 준 사진 둘의 404에서는 준 표식과 전신 실루엣이 표시됐다.

**추천·말투 불변성** [214의 이번 15조합](../.verification/phase12/matrix-5b91c5e7d64d43c3a17f0c92e7655186.json)은 [직전 실행](../.verification/phase12/matrix-77d2bf0d92504f568ff8ebc44a625034.json)과 행별로 같았다. 미선택과 4명 × 기본·T·F에서 각 말투 안의 한국어·영어 본문 차이 0/15, 전체 조합에서 추천·저장 차이 0/15였다. 일회용 후보 ID와 생성 계획 ID·시각을 구별했고, 회원별 소유권 및 서로 다른 계획 15개를 별도로 검사했다. 같은 합성 조건에서 매번 `recommendation_candidates` 2회와 `course_neighborhoods` 9회, 합계 165회가 기록됐다. TOP 3 순서는 129833→3416133, 130924→2733965, 2764323→3442723으로 모두 같았고 세 점수는 각각 44.52%였다. 공감 품질이나 감정 판독 성능을 올렸다는 의미로 해석하지 않는다.

### 변경 파일과 보호 확인

**신규 코드 1개, 기존 파일 수정 16개, 삭제 0개**다. 사용자 제공 원본과 `.verification` 아래 실행 산출물, 자동 빌드 결과는 개발 파일 수에서 제외했다.

|경로|역할|
|---|---|
|`frontend/src/074_TravelChat.jsx`|전송 검증, 진행·접수·생략 구분과 방문 표시|
|`frontend/src/211_travel_friends.json`|승인 경청 사진, 준의 두 원본과 배치 좌표|
|`frontend/src/212_TravelFriend.jsx`|친구별 디코딩, 사전 준비와 같은 사람의 대체 표시|
|`frontend/src/213_friend.css`|한 번에 한 장 표시, 모바일 대화 원을 기존 42.875px에서 52px로 조정|
|`frontend/vite.config.js` · `.dockerignore`|표정의 정확한 파일명만 허용, 승인한 세 파일을 컨테이너 빌드 후보에 포함|
|`frontend/tests/014_flow.mjs` · `215_travel_friend.mjs`|새 검증 실행 경로와 현재 등록본의 내용 지문 대조|
|`frontend/tests/216_friend_cache.mjs` · `220_friend_chat.mjs`|경청 단독 교체·확장과 실제 표시 사진, 준·첫 요청 실패 기준 검사|
|신규 `frontend/tests/221_friend_expressions.mjs`|실제 전송 전후 사진·단계·프레임, 장애·회원 변경과 복원 검증|
|`AGENTS.md` · `README.md` · `FILE_ORDER.md` · `STUDY_GUIDE.md` · `IMPLEMENTATION_STATUS.md` · `MD모음_PHASE/PHASE12.md`|승인 원칙, 실행 절차, 번호, 수업 연결, 검증 현황과 이 보고서|

수업 원본은 읽기만 했다. `00_Remind/01_Python/01_basic.py` 56~83행의 목록·사전·집합을 211과 212의 사진 준비 여부와 중복 제거에, `00_Remind/08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행의 상태별 분기를 074의 전송과 접수 구분에 응용했다. 복습은 211 → 074 `enterMood`·`markStarted` → 212 `Portrait` → 213 → 220 `hold` → 221 `observe`·`delayPortrait` → 216 순서를 권한다.

[작업 전 Git 상태](../.verification/phase12-4/status.txt)와 [차이 요약](../.verification/phase12-4/stat.txt)을 남겼다. 실제 회원·검수 DB를 읽기 전용으로 열어 SQLite의 일관된 백업을 확보했다. [보호 장부](../.verification/phase12-4/checked.json)의 비교 대상 1,638개 불일치 0개, [작업 전후 비교](../.verification/phase12-4/verified.json)에서 원본과 이전 공개 사본을 포함한 이미지 35개와 두 DB 지문이 일치했다. 원본·백업 4개 모두 무결성 정상, 외래키 위반 0건이다. 외부 대형 말뭉치 전체를 다시 읽거나 학습하지 않았다. 원본 재저장·변환, 실사용 DB 기동·스키마 변경, 모델 추가, 유료 호출, Git 이력 변경은 없었다.

### 다음 작업에서 필요한 이미지

**지금 필수 추가 제작은 0장이다.** 아래는 실제 화면을 본 Codex의 시각적 판단이다. 사용자 만족도와 실제 사람의 인지도는 측정하지 않았다.

1. 큰 환영에서는 환한 미소가 분명하고 52px에서도 입을 다문 모습과 구별된다. 모바일의 작은 원에서는 눈썹이나 턱선의 미세한 차이가 약했다. 52px로 맞춘 뒤 네 폭에서 말풍선이나 버튼을 가리지 않았다. 얼굴 높이를 다시 바꿀 근거는 찾지 못했다.
2. 지금의 원은 경청을 나타내기에 적당하다. 눈동자의 미세한 움직임이나 손짓은 알아보기 어렵다. 유리의 옆머리 굵기, 귀와 어깨 경계는 다음 원고를 만들 때 검은색과 크림색에서 다시 비교할 만하다. 현재 유리 원본을 다시 제작할 필요는 작아 보인다.
3. 민·미아·준은 기존 정면이 비교적 차분하다. 세 장을 한꺼번에 만들기 전에 밝은 인사가 진지한 대화와 어울리지 않는 한 사람부터 경청 1장을 시험하는 편이 효율적이다. 모두 제작하면 3장 추가, 전체 12장이다. [민 단독 등록 시험](../.verification/phase12-4/cache/cache-9mbYq3/cache.json)에서 유리나 다른 사람의 등록을 고치지 않고 정면과 경청을 분리했다. 이 시험의 민 경청은 합성 도형이었다.
4. 다음으로 실제 추천 요청 중의 생각·고민 → 결과 도착 시 여행 안내 순서로 유리 한 명에게 먼저 시험할 수 있다. 공감·위로와 기쁨은 본인의 현재 감정과 상황을 충분히 확인할 수 있을 때로 미룬다. 불명확하거나 타인·과거의 감정에는 경청을 유지한다. 이번 구현에는 감정별 선택 기능이 없다.

|제작 우선도|권장 파일 및 구도|
|---|---|
|필요한 친구부터 1장씩|예시 `Min_chat_1.webp`, `Mia_chat_1.webp`, `Jun_chat_1.webp`. 정면과 같은 고개 방향·눈높이·상반신으로 입을 편하게 다문 모습|
|유리로 먼저 검토할 선택 자료|생각 `Yuri_thinking_1.webp`, 안내 `Yuri_guide_1.webp`. 생각은 시선 위주, 안내는 먼저 정면을 재사용하고 넓은 표시가 필요해지면 가슴 높이의 손짓까지 검토|
|상황 판정 기준이 준비된 이후|위로 `Yuri_comfort_1.webp`, 기쁨 `Yuri_joy_1.webp`. 강한 웃음이 필요한 경우에는 기존 환영을 우선 비교|

같은 캐릭터에서는 이전 정면과 1대1 캔버스·머리 위치·어깨선을 맞춘다. 현재 1254×1254 유지가 편하고 새로 만들 때는 1024×1024 이상을 권한다. 유리의 눈 중심은 가로 50%, 세로 31% 부근이다. 다른 친구는 각자의 211 `profile.eye`를 따른다. 머리 위 여백은 기존 판본과 맞추되 새 구도라면 3~6%, 좌우 가장자리에는 최소 5% 정도의 투명 여유를 권한다. 확대율은 동일 축으로 적용하고 실제 52px 원에서 확인한다. PNG 또는 투명 무손실 WebP를 쓸 수 있다.

**등록과 교체** 승인한 사진만 `frontend/src/images/Avatar/`에 두고 해당 ID의 211 `chat`에 확장자까지 적는다. 예를 들어 민이면 `"chat": "Min_chat_1.webp"`만 넣는다. 컨테이너를 쓸 때는 `.dockerignore`에도 그 파일만 허용한다. 전용 사진이 빠져도 다른 확장자의 시안을 임의로 쓰지 않는다. 같은 이름이라면 사진 교체 후 개발 서버가 변경을 감지하면 일반 새로고침하고, 배포할 때는 `npm run build`로 새 `dist` 전체를 반영한다. 내용 지문이 URL을 바꾸므로 ID·DB·저장 계획 변경은 없다. 정면 구도가 크게 달라지면 211의 `profile`, 전신이면 `frame`을 다시 측정한다.

**검증 한계** 모바일은 Chromium 159.0.8154.107의 화면·터치 모사다. 실물 스마트폰·실제 한글 키보드, 공개 배포망 캐시, Docker 배포는 확인하지 않았다. 화면을 계속 녹화하지 않고 전송 전후 연속 캡처와 프레임 관찰값을 남겼다. 12차-4의 로컬 구현과 검증은 완료했다. 마지막 신규 번호는 **221**, 다음 번호는 **222**다.
