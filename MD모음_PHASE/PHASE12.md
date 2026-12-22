# PnJ 12차 · 여행 친구

## 2차 개발 인계

[일상대화와 학습 검증](PHASE_SECOND.md)에서 독립 대화 범위를 새로 정했다. 기존 편집창과 1차 서울 여행의 기능은 유지한다.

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

## 12차-5

### 유리의 말과 표정이 맞는지 확인한 첫 적용

**요청 본문의 6종 중 5종을 자동 연결했다.** 목록에 더 적어 주신 긍정적인 놀람까지 포함하면 총 7장이다. 모두 실제 파일을 열어 비교했다. 환영·경청·생각·되묻기·조용한 공감은 앱에서 바뀐다. 손을 내미는 공감 B와 놀람은 제작자가 직접 골라 비교할 수 있다. [브라우저에서 직접 바꿔 보기](../.verification/phase12-5/preview-NgMWmU/index.html) · [PC 일곱 장 비교](../.verification/phase12-5/preview-NgMWmU/yuri-1366.png) · [390px 비교](../.verification/phase12-5/preview-NgMWmU/yuri-390.png)

**왜 두 장을 보류했나.** “오늘은 위로받고 싶어요.”, “지금은 해결책보다 위로가 필요해요.”, “그냥 누가 좀 위로해 줬으면 좋겠어요.”를 각각 입력했다. 현재 073·176은 세 경우 모두 “제가 뜻을 정확히 짚지 못했어요. 어떤 부분을 먼저 살펴보면 좋을까요?”로 답했다. [실제 위로 요청 화면](../.verification/phase12-5/browser-l3l6P3/face-comfort-unknown.png)에서 위로하는 손을 내밀면 말과 동작이 엇갈린다. 위로를 직접 원한다는 단서와 실제로 위로한 답변을 모두 확인할 수 있어야 B를 열 수 있다. “우와 깜짝 놀랐어요.”도 긍정적인 놀람에 맞춰 반응했다는 신호가 없었다. 두 사진은 `previewOnly`로 관리하며 서비스 사진 묶음과 요청에서 제외했다. 감정의 강도나 단어 하나로 표정을 배정하지 않는다.

### 등록한 사진과 사용 기준

경로는 `frontend/src/images/Avatar/`다. 파일명과 확장자를 직접 대조했다. 7장 모두 실제 PNG이고 가로세로 비율은 1대1이다. 모두 색상과 투명도 채널이 있는 RGBA이며 디코딩에 성공했다. 기존 환영과 12차-4에서 별도 승인받은 경청 PNG를 그대로 썼다. 같은 기본 이름의 대체 WebP는 없었다. 크기는 원본 바이트, 투명 비율은 전체 픽셀 중 완전히 투명한 부분이다.

| 용도 | 파일 | 픽셀 | 바이트 | 투명 비율 | 실제 동작 |
|---|---|---:|---:|---:|---|
| 환영 | `Yuri_1.png` | 1254² | 1,117,035 | 56.51% | 새 대화·첫 작성 중 큰 인사, 명단과 마이페이지 정면 |
| 경청 | `Yuri_chat_1.png` | 1254² | 1,187,766 | 53.96% | 유효한 첫 전송 직후, 일반 대기·결과·오류·불확실할 때 |
| 생각 | `Yuri_think_1.png` | 1312² | 1,113,565 | 59.18% | 실제 장소 조회 신호를 받은 뒤 350ms가 지나도 응답을 기다릴 때 |
| 되묻기 | `Yuri_ask_1.png` | 1312² | 1,127,707 | 58.72% | 확인된 기쁨 또는 구체적인 여행 희망이 있고 앱에서 날짜·스타일을 묻는 동안 |
| 조용한 공감 A | `Yuri_empathy_A_1.png` | 1254² | 642,878 | 55.44% | 현재 본인의 피로·우울 등 일치하는 근거가 있거나 확인된 상황에 대응하는 기존 답을 제공할 때 |
| 적극적인 공감 B | `Yuri_empathy_B_1.png` | 1254² | 1,085,514 | 60.48% | 비교 전용 |
| 긍정적인 놀람 | `Yuri_surprise_1.png` | 1254² | 1,117,525 | 57.09% | 비교 전용 |

[측정값·파일 지문](../.verification/phase12-5/measure/metrics.json) · [흰 배경](../.verification/phase12-5/measure/compare-white.png) · [검은 배경](../.verification/phase12-5/measure/compare-black.png) · [크림 배경](../.verification/phase12-5/measure/compare-cream.png) · [원형 배경](../.verification/phase12-5/measure/compare-peach.png). 인물 경계는 투명도 값 255 중 10 이상인 픽셀을 기준으로 측정했다. 눈 중심 위치는 별도 비교 화면의 추정치다. 서비스의 52px 원 안에서 일곱 장의 눈높이는 위에서 약 22.0~22.5px다. 공감 B를 빼면 눈 중앙의 가로 좌표가 약 26.0~26.2px에 모였다. 공감 B는 손끝을 포함하면서 약 29.9px로 오른쪽에 놓인다.

### 대화가 실제로 진행될 때

1. 074의 첫 입력은 공백·길이·한글 조합·중복 전송 검사를 그대로 거친다. 클릭과 타이핑은 환영이다. 첫 유효 전송 때 작은 경청 사진으로 바꾸며 첫 전송이 거절되면 기존 환영으로 돌아간다. 기분 생략은 종전처럼 작은 정면을 둔다. 새 대화에서는 다시 인사한다. 새로고침 때 방문 기록에는 작게 표시할지 여부만 남고 대화 원문·감정·표정을 복원하지 않는다.
2. 004가 073의 기존 답을 받은 뒤 224가 117의 직접 표현·화자·시점과 015의 감정·176의 단서를 대조한다. 다른 사람, 과거, 인용, 추정, 불확실성, 조건문이 섞이면 보수적으로 경청을 택한다. 현재 피로가 양쪽에서 확인되거나 슬픔과 우울 표현이 맞으면 조용한 공감을 쓴다. 직접 슬픔이나 활동 미희망은 118이 가진 해당 반응이 실제 답에 있는 경우도 확인한다. 활동 미희망을 우울로 바꾸지 않는다. 신호는 `X-PnJ-Reply` 응답 헤더에만 두고 추천에 보내는 `mood.state`와 나눈다.
3. “요즘 지쳤는데 조용히 쉴 곳이 있을까요?”에는 조용한 공감으로 답하고, 날짜를 고른 뒤에는 차분하게 경청한다. 장소를 찾는 동안에도 장난스럽게 보일 수 있는 생각 사진을 피한다. “친구가 힘들어해요.”, 과거 피로·해소, 현재 부정, 위로 거절에는 경청을 썼다. “오늘은 기분이 좋아요.”처럼 확인된 기쁨일 때에는 앱이 날짜와 스타일을 물으므로 되묻기를 쓴다. 사용자가 쓴 물음표와 설명 요청만으로 표정을 바꾸지 않는다.
4. 추천과 조건 수정, 유지·설명은 같은 API로 들어온다. 앱이 기존 POST에 `X-PnJ-Stage: observe`를 붙이면 실제 LangGraph의 073 `get_days`에 들어가고 표시해도 되는 경우에만 `lookup` 신호를 먼저 보낸다. 여기서 그래프는 다음에 어떤 작업을 할지 결정하는 기존 처리 절차다. `ContextVar`는 각 요청 안에서만 이 신호를 공유한다. 응답 첫 부분을 먼저 보내고 나중에 같은 요청의 JSON 결과를 마무리한다. 추가 조회·진행률·인위적인 응답 지연은 없다. 신호가 없는 유지·설명이나 짧은 응답에는 생각 사진을 요청하지 않는다. 프록시가 마지막까지 응답을 모아서 전달하면 생각은 생략될 수 있다.
5. 헤더를 먼저 보낸 뒤에는 HTTP 상태 코드를 바꿀 수 없다. 이 경로의 뒤늦은 실패는 같은 응답의 `stream_error`를 006이 기존 API 오류로 변환한다. 401 세션 만료도 같은 절차로 처리한다. 기존 클라이언트와 시작 전 인증 실패는 원래 방식대로 응답한다. 타이머는 전송 한 건에 묶이고 취소·종료 때 해제된다. 요청과 입력은 074가 관리하고 친구는 212가 관리하므로 친구 교체로 다시 전송되지 않는다.
6. 실제 최근 답변이 감정 대화이고 서버가 현재 마음을 갱신한 경우 추가 대화 프로필에만 해당 반응을 쓴다. 추천 결과 위쪽은 경청으로 두고 지난 말풍선의 본문과 저장 계획은 건드리지 않는다. 212는 현재 친구의 해당 사진 → 같은 친구의 경청 → 정면 → 고유 표식 순서로 준비된 한 장만 보인다. 유리 인사 때에는 경청만 미리 읽고 나머지는 필요할 때 준비한다. 로딩 중·실패·저속 응답과 친구 전환을 구별한다. 별도 얼굴 효과·자동 순환은 넣지 않았다.

### 실제 대화 화면과 제작자 확인

실제 FastAPI와 빌드 화면에 합성 회원으로 접속했다. 아래는 화면 폭에 맞춘 실제 대화 패널 캡처다. 대기 사진은 실제 응답 전달을 시험에서 잠시 보류해 얻었다. 생각 사진은 실제 검색 중에 찍었다. 320·390은 기기 크기 모사다.

| 구간 | PC 1366 | 모바일 390 | 추가 화면 |
|---|---|---|---|
| 최초 환영 | [PC](../.verification/phase12-5/browser-l3l6P3/face-welcome-pc.png) | [모바일](../.verification/phase12-5/browser-l3l6P3/face-welcome-mobile.png) | [320](../.verification/phase12-5/browser-l3l6P3/face-welcome-small.png) |
| 전송 직후 경청 | [PC](../.verification/phase12-5/browser-l3l6P3/face-wait-pc.png) | [모바일](../.verification/phase12-5/browser-l3l6P3/face-wait-mobile.png) | [1920](../.verification/phase12-5/browser-l3l6P3/face-wait-wide.png) |
| 날짜 되묻기 | [PC](../.verification/phase12-5/browser-l3l6P3/face-ask-pc.png) | [모바일](../.verification/phase12-5/browser-l3l6P3/face-ask-mobile.png) | [320](../.verification/phase12-5/browser-l3l6P3/face-ask-small.png) |
| 생각 | [첫 추천](../.verification/phase12-5/browser-l3l6P3/face-search-pc.png) | [재추천](../.verification/phase12-5/browser-l3l6P3/face-refine-mobile.png) | [320](../.verification/phase12-5/browser-l3l6P3/face-refine-small.png) · [1920](../.verification/phase12-5/browser-l3l6P3/face-search-wide.png) |
| 조용한 공감 | [PC](../.verification/phase12-5/browser-l3l6P3/face-support-pc.png) | [모바일](../.verification/phase12-5/browser-l3l6P3/face-support-mobile.png) | [활동 미희망](../.verification/phase12-5/browser-l3l6P3/face-no-activity.png) |
| 결과와 추가 대화 | [추천 카드](../.verification/phase12-5/browser-2KlM8q/yuri-results.png) | [추천 후](../.verification/phase12-5/browser-l3l6P3/face-result-mobile.png) | [친구 변경 후 입력 유지](../.verification/phase12-5/browser-l3l6P3/face-followup-mobile.png) |

[제작자용 320](../.verification/phase12-5/preview-NgMWmU/yuri-320.png) · [1920](../.verification/phase12-5/preview-NgMWmU/yuri-1920.png) · [수동 전환 측정값](../.verification/phase12-5/preview-NgMWmU/yuri.json). 비교 화면은 예시 대화 하나에서 버튼으로 골라 보는 로컬 자료다. 52px는 PC와 모바일의 실제 대화 지름이며, 112px와 상반신은 제작 참고용이다. 파일을 따로 복사하면 원본 상대경로가 끊길 수 있으므로 이 프로젝트 안에서 연다.

### 구현 파일과 복습 위치

직접 관리 파일 **신규 5개, 수정 17개, 삭제 0개**다. 아래의 11개 코드·설정과 관리 문서 5개, 이 보고서 1개를 수정했다. 사용자가 작업 전에 추가한 미추적 PNG 3장인 공감 A·공감 B·놀람과 자동 생성된 빌드·검증 자료는 신규 코드에 포함하지 않았다.

| 구분 | 파일 | 맡은 일 |
|---|---|---|
| 신규 222 | `frontend/src/222_chat_expression.js` | 현재 단계에서 보여 줄 표정과 사진별 균일 배율 계산 |
| 신규 223 | `frontend/tests/223_expression_preview.mjs` | 일반 앱에서 열리지 않는 제작자용 HTML과 비교 캡처 생성 |
| 신규 224 | `backend/_224_chat_display.py` | 기존 답변의 근거 확인, 요청별 조회 시작 알림과 오류 처리 |
| 신규 225 | `tests/_225_test_chat_display.py` | 기존 응답과 대조, 반례·조회 분리·동시 요청·실패 검사 |
| 신규 226 | `frontend/tests/226_multi_expression.mjs` | 실제 추천 이력과 화면의 표정·호출·배치·이미지 장애 대조 |
| 수정 004·073 | `backend/_004_main.py`, `backend/_073_travel_chat.py` | 인증 후 표시 신호를 붙이고 실제 날짜별 조회 진입을 알림 |
| 수정 006·074 | `frontend/src/006_api.js`, `frontend/src/074_TravelChat.jsx` | 응답 헤더·후발 오류 확인, 요청별 타이머와 첫 대화·추가 대화 분리 |
| 수정 211·212 | `frontend/src/211_travel_friends.json`, `frontend/src/212_TravelFriend.jsx` | 사진별 설정·공개 범위, 디코딩된 한 장만 표시하고 같은 친구의 사진으로 복구 |
| 수정 빌드 | `frontend/vite.config.js`, `.dockerignore` | 배포할 표정만 정확한 이름으로 등록, 동일 파일 교체 시 내용 지문 사용 |
| 수정 014·215·221 | `frontend/tests/014_flow.mjs`, `frontend/tests/215_travel_friend.mjs`, `frontend/tests/221_friend_expressions.mjs` | 다중 표정 실행·검증 폴더 연결, 배포 지문 대조, 피로 응답 후 공감 A와 경청 사진 장애를 나누어 확인 |
| 수정 문서 | `AGENTS.md`, `README.md`, `FILE_ORDER.md`, `STUDY_GUIDE.md`, `IMPLEMENTATION_STATUS.md`, `MD모음_PHASE/PHASE12.md` | 승인 경계·실행·번호·복습·검증·인계 |

수업 원본은 읽기 전용으로 확인했다. 이름에 NOTE·zz가 들어간 자료는 대소문자와 관계없이 제외했다. 먼저 `00_Remind/01_Python/01_basic.py` 69~83행의 사전·집합을 보고 211·212의 표정 목록과 224의 단서 교집합을 읽는다. 다음으로 `00_Remind/08 LangGraph AI Agent/02 langgraph_conditional_edge.py` 94~116행에서 현재 상태에 따른 분기를 확인하고 073 → 224 → 006 → 074 → 222를 따라간다. 이후 225·226의 동시 요청과 취소·복구를 살펴본다. 브라우저의 사진 디코딩과 요청별 신호, 헤더를 먼저 보내는 전송은 이 프로젝트에서 추가한 부분이다.

### 회귀 결과와 다시 확인하는 방법

기준은 12차-4의 백엔드 572건·연구 145건이다. 새 자동 시험은 225의 29건이다. 합성 회원과 격리 SQLite에서 검사했다. 브라우저 묶음과 조합은 pytest 건수에 더하지 않았다.

| 검증 | 결과 | 확인 범위 |
|---|---|---|
| [기존 백엔드](../.verification/phase12-5/b1.txt) · [신규만](../.verification/phase12-5/new1.txt) · [최종 전체](../.verification/phase12-5/b2.txt) | 572 + 29 = **601 통과**, 실패·건너뜀 0 | 225는 실제 FastAPI와 073 경로에 합성 발화를 넣었다. 068 후보 반환·늦은 예외는 모의다. 헤더 사용 전후 JSON 동등성, 첫 인증 실패, 조회 시작 후 401·500, 동시 사용자 요청 신호 분리를 확인했다. |
| [연구](../.verification/phase12-5/r2.txt) | **145 통과**, 실패·건너뜀 0 | 기존 7개 연구 검사. 최종 합계 **746건** |
| [아바타와 말투](../.verification/phase12/matrix-917c960491be4b31b7b1824934b16830.json) | **15/15 동일** | 유리·민·미아·준·미선택 × 기본·T·F. 자동 생성 ID 등을 분리한 214의 결과가 [직전 행별 기록](../.verification/phase12/matrix-5b91c5e7d64d43c3a17f0c92e7655186.json)과도 일치했다. 여행 지문 1종, 말투별 답변 지문 3종. 장소·순서·점수·일정·계획 저장 및 읽기 차이 0 |
| [ESLint](../.verification/phase12-5/lintFinal.txt) · [서비스 빌드](../.verification/phase12-5/buildFinal.txt) | 통과 | 4인 정면·전신 8개와 유리 대화 사진 4개, 장소 그림 15개가 원본과 바이트 단위로 일치. 첫 화면 친구 사진 요청 0 |
| [220](../.verification/phase12-5/browser-zwOv7G/friend-chat.json) · [221](../.verification/phase12-5/browser-zwOv7G/expressions.json) | 8묶음·37화면 / 10묶음·20화면 | 한영, 한글 조합·공백·길이·첫 전송 거절, 지연 중 선택, 취소·저장 실패·재시도, 새 대화·새로고침. 221의 피로 입력은 종전과 같고 대기 시 경청, 응답 후 공감 A를 기대하도록 갱신했다. 경청 장애는 별도 중립 발화로 검사했다. |
| [215](../.verification/phase12-5/browser-zwOv7G/friends.json) · [217](../.verification/phase12-5/browser-zwOv7G/lineup.json) | 4명 × 4폭 **16조합** 및 기존 회원 흐름 통과 | 2계정·2탭, 전체 친구·기본 복원, 한영 키보드와 터치, 전신과 실루엣 복구. 가상 다섯 번째 인물은 시험에서만 사용 |
| [216 교체](../.verification/phase12-4/cache/cache-PZfY2J/cache.json) · [219 장소](../.verification/phase12-2c/places-hSAHc6/checks.json) | 동일 이름 교체·단일 친구 추가 / **12묶음** 통과 | 격리 자료에서 개발 중·재시작·재빌드, 실사진 우선·대체·404·지연·오류 회복. 기존 시험의 새 결과 폴더를 썼다. |
| [223 제작자 비교](../.verification/phase12-5/preview-NgMWmU/yuri.json) | 7장 × 4폭 **28조합** | 실제 원본 파일을 로컬 예시 대화에 직접 적용. 수동 선택·크기·디코딩·가로 넘침 확인 |
| [226 신규 브라우저](../.verification/phase12-5/browser-l3l6P3/multi.json) | **8묶음·24화면** | Chromium 159.0.8154.107, 1366×920·1920×1080·390×844·320×740. 대화 지름 52px, 검사한 화면에서 가로 넘침 최대 0px, 프로필 충돌 0. 환영 → 경청 → 질문을 관찰한 100프레임에서 표시가 없거나 두 장인 프레임 0 |

226의 새 전시 추천과 카페 추가는 실제 FastAPI → LangGraph → 자체 MCP `recommendation_candidates`, `course_neighborhoods`를 거쳤다. 두 번 모두 정상 응답과 주 카드 3개를 받았고 반환 순서와 화면의 후보 ID가 일치했다. 조회 중 미아로 바꿨다가 유리로 돌아와도 한 요청이었다. 설명 요청은 실제 결과를 늦게 전달해도 생각 사진이 생기지 않았다. 추가 대화에서 피로에 답한 뒤 준으로 바꾸고 유리로 복귀하자 공감 A와 작성 중인 글이 유지됐다. 짧은 조회·조회 도중 오류·404·지연된 사진은 브라우저에서 모의한 조건이다.

재현은 프로젝트 루트에서 `PNJ_DB_PATH`를 새 검증 DB로 지정하고 날씨와 외부 추적을 끈 뒤 실행한다. 014는 실행마다 별도 폴더와 합성 회원·DB·빈 포트를 만든다.

- 백엔드는 `.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short`를 썼다. `PNJ_AVATAR_MATRIX_REPORT=1`로 214 결과를 별도로 기록했다. 기준선 확인에서는 `--ignore=tests/_225_test_chat_display.py`를 추가했고, 신규만 확인할 때는 `tests/_225_test_chat_display.py`를 지정했다.
- 연구는 `python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short`를 썼다.
- `frontend`에서는 `npm run lint`, `npm run build`, `node tests/014_flow.mjs --expressions --friend-chat --friends`, `node tests/014_flow.mjs --multi`, `node tests/216_friend_cache.mjs`, `node tests/219_place_images.mjs`, `node tests/223_expression_preview.mjs`를 실행했다.

**발견한 문제와 수정** 공감 B의 손이 기존 확대율에서 잘려 사진별 배치를 분리했다. 226 첫 오류 시험은 같은 문서 안의 사진을 Chromium이 그대로 사용했다. 새 문서에서 이미지 요청의 404 상태까지 대조하도록 수정했다. 스크롤 중 52px의 실제 높이가 51.999969px로 측정되기도 했다. CSS 지름은 정확히 52px로 검사하고 화면 좌표와의 차이도 0.01px 이내인지 확인한다. 219 첫 실행은 초기 페이지 로딩의 8초 제한을 넘었다. 제한을 그대로 둔 채 단독으로 재실행해 12묶음이 통과했다. 초기 지연 원인은 특정하지 않았다.

[관광·추천·저장 통합 실행 기록](../.verification/phase12-5/coreFinal.txt)도 확인했다. `node tests/014_flow.mjs --tourism --recommendations --courses --chat`로 실제 관광 MCP 장소·행사·빈 결과, 실내 전시 희망, 비음주와 춤, 고정 일정·운영 충돌·다일, 동일 계획의 P/P&J/J와 재로그인 복원, 비로그인 401·다른 출처 403·다른 회원 계획 404, 모의 503 후 실제 성공을 확인했다. [실제 추천 PC](../.verification/browser-f0fHmC/23-top3-desktop.png) · [모바일](../.verification/browser-f0fHmC/24-top3-mobile.png)

### 보호 결과와 남은 한계

- 프로젝트 시작 시점의 Git 상태와 차이를 기록했다. 두 원본 DB를 읽기 전용으로 열고 SQLite 백업 기능으로 회원·검수 자료의 일관된 사본을 분리했다. 원본과 백업 4개 모두 무결성 검사 정상, 외래 키 위반 0건이다. 회원·검수 원본의 시작·종료 SHA-256이 같다. 서버 기동과 가입·저장은 격리 DB에 한정했다.
- 기존 보호 목록에서 관광·캐시·모델·사람 검수·설문·호텔 등 1,638개 지문을 대조해 차이 0개였다. 별도로 `frontend/src/images`의 42개(Avatar 26개, 장소 그림 경로 16개)도 시작과 종료가 같다. 이 수는 폴더 내 파일 수이며 실제 배포 수와 다르다. 이미지 조정은 CSS상의 위치와 균일 배율만 사용했다. 외부 대형 말뭉치·PPT는 작업 대상에서 제외했으며 별도 전수 재해시는 하지 않았다. 학습·신규 모델·유료 호출·Git 이력 변경은 없었다.
- “회사 때문에 스트레스를 많이 받아요.”는 기존 글 응답이 스트레스를 인정하지만 대화 단서가 비었다. “저는 전혀 스트레스 안 받아요.”도 일부 분석과 기존 글 응답이 스트레스로 잘못 읽었다. 둘 다 경청을 유지한다. “요즘 마음이 좀 복잡해요.”도 명확하지 않다. 이번에는 글 응답·분류 방식에 손대지 않았다. 모두 합성 개발 회귀이며 자연어 전반의 성능 평가로 해석할 수 없다.
- 모바일은 Chromium 터치·크기 모사다. 실물 스마트폰, 실제 한글 키보드, 다른 브라우저, 공개 배포망·프록시, Docker 실행, 사용자 만족도 조사는 수행하지 않았다. 백엔드의 기존 Starlette·Authlib 지원 중단 예고와 Python 3.14 환경의 Pydantic 호환성 경고 3건이 남는다.

### 화면 판독과 다음 제작 권장안

아래는 실제 화면을 본 **Codex의 시각적 판단**이다. 사람의 평가 결과나 만족도 수치는 없다.

- 큰 환영과 작은 경청의 구분은 분명하다. 52px에서도 생각 표정의 턱을 받친 손, 되묻기의 고개 기울기는 읽힌다. 같은 크기에서 경청과 공감 A는 눈썹과 입 모양의 차이가 작다. 되묻기와 놀람도 자세가 비슷해 작은 원 안에서는 혼동할 수 있다. 위로 요청에 밝게 웃는 되묻기를 붙이지 않은 이유다.
- 공감 B는 손끝을 보이게 맞추면 얼굴이 다른 사진보다 작다. 비교 화면의 112px 또는 넓은 상반신에서는 손의 방향이 더 잘 읽힌다. 흰색·검정·크림색 합성 표본과 앱 크기에서 뚜렷한 사각 배경이나 굵은 색 테두리가 눈에 띄지 않았다. 모든 머리카락 픽셀에 잔여물이 없다고 보증하지 않는다.
- 일반 대화는 52px를 유지하는 편이 읽기 좋다. 전용 대형 영역을 항상 둘 필요는 낮다. 손짓이 핵심인 장면에서만 별도 확대안을 먼저 비교하자. 지금 반드시 다시 만들 사진은 없다. 공감 B를 계속 작은 원에서 쓴다면 손을 얼굴 가까이 둔 구도, 놀람을 확장한다면 되묻기와 더 다른 정면·입 모양을 먼저 비교할 만하다.
- 인물당 기존 수준을 유지할 최소치는 정면과 전신 **2장**이다. 먼저 별도 경청 1장을 더한 **3장**으로 민·미아·준을 각각 확인한다. 이후 생각, 되묻기, 공감 A 순으로 필요할 때만 더하면 유리의 현재 자동 5표정과 선택용 전신을 합쳐 **6장**이다. 위로·놀람을 추가한 **8장**은 응답 근거를 확보한 뒤 선택한다. 사진을 늘리기 전에 경청과 공감 차이가 실제 사용자에게 보이는지 확인하는 편이 좋다.
- `frontend/src/images/Avatar/`에 승인한 정사각형 투명 PNG 또는 WebP를 현재와 비슷한 1254~1312px로 준비한다. 머리 위와 손끝에 여백을 두고 가슴 위 구도에서 눈높이를 맞춘다. 예를 들어 민은 211의 `chat`에 `Min_chat_1.webp`를 지정한다. 표정이 준비되면 해당 인물의 `expressions.thinking`에 `{"file":"Min_think_1.webp","x":50,"eye":31,"zoom":1.3,"previewOnly":true}`처럼 등록한다. 예시 좌표는 실제 얼굴에 맞춰 다시 측정한다. `node tests/223_expression_preview.mjs min`으로 확인 후 승인된 파일만 비교 전용 표시를 해제하고 `.dockerignore` 허용 목록에 넣는다. 사용 중인 같은 표정 키는 222를 수정할 필요가 없다. 현재 등록하지 않은 새 동작은 실제 응답 근거와 222의 분기부터 확인한다.
- 같은 파일명으로 교체하면 개발 서버가 변경을 감지한 후 새로고침한다. 배포는 다시 빌드한 `dist` 전체를 사용한다. 파일 내용 지문이 달라진 주소로 갱신되며 회원 ID·친구 ID·저장 계획은 그대로다. 223 비교 자료는 새로 실행하면 독립 폴더에 생성된다.

12차-5 기준 마지막 신규 파일은 **226**, 다음 번호는 **227**이다.

## 12차-6

### 수료 발표용 유리 버전 판정

**이 PC에서 로컬 시연 가능.** 2026년 12월 17일 작업에서 프로덕션 화면과 실제 서버를 연결해 로그인부터 저장한 여행 재조회까지 세 번 연속 완료했다. 발표 때는 [2분 7초 시연 영상](../.verification/phase12-6/browser-OC6XT6/PnJ-Yuri.mp4)을 예비로 준비하면 된다. 소리 없는 실제 화면 녹화다. 공개 배포는 하지 않았다.

- **1차**의 목표는 여행지를 못 정한 사람이 자기 이야기를 꺼내고, 마음에 맞는 서울 여행을 골라 다음 방문에 이어 보는 것이다. 유리는 발표용 합성 회원이 고른 친구다. 실제 회원의 선택은 그대로 두었다.
- **2차**는 수료 후 공모전과 포트폴리오를 위한 작업이다. 캐릭터와 표정 확대, 모델·추천·데이터 고도화, 정식 배포와 실제 사용자 평가를 이때 진행한다.

### 발표 직전 실행과 복구

1. 이 PC의 프로젝트 루트에서 일반 PowerShell 콘솔을 연다. 아래 명령은 빌드해 둔 화면을 사용한다.

```powershell
Set-Location -LiteralPath 'C:\Users\mbc\MBCA\PnJ'
.\229_present.ps1 -Demo
```

2. 콘솔에 나온 이번 실행의 임시 회원으로 [로컬 PnJ](http://127.0.0.1:8764/)에 로그인한다. 창을 공유할 때 콘솔은 제외한다. 실사용 서비스와 쿠키가 섞이지 않게 다른 시연 창을 닫고 별도 시크릿 창을 쓴다. 36개 합성 응답과 12축, MBTI 미입력, 유리 선택까지 기존 API로 준비된다. 추천이나 계획은 미리 만들지 않는다.
3. 서버를 켜 둔 동안 같은 계정으로 로그아웃과 재로그인이 가능하다. 종료는 Ctrl+C다. `-Demo`는 기동할 때마다 별도 DB를 만든다. 이전 시연 파일은 자동 삭제하지 않는다. 서버 재시작 후에도 같은 회원과 계획을 쓸 때는 처음부터 `.\229_present.ps1`로 실행하고 직접 가입한다. 이 방식은 `.verification/phase12-6/deploy/presentation.sqlite3`를 다시 사용한다.
4. 최신 화면이 없으면 종료 후 `.\229_present.ps1 -Build -Demo`로 다시 빌드한다. 이 PC에 설치된 전용 가상환경, 테스트 의존성, 프런트엔드 패키지, 모델과 관광 파일을 사용한다. 8764가 이미 사용 중이면 먼저 자신이 실행한 시연 창을 확인한다. 다른 프로세스나 DB는 건드리지 않는다. 로그인 오류는 주소·창·최근 실행 계정을 확인한다. 추천 실패는 입력을 유지한 채 ‘다시 시도’를 누른다. 현장에서 복구가 길어지면 MP4로 전환한다.
5. **영상 공유는 MP4 파일만** 한다. 검증 폴더에는 격리 DB와 비공개 백업도 있다. 실행 중 새로 받은 로그인 정보는 문서·녹화에 남기지 않았다.

[Windows PowerShell 5.1·PowerShell 7 시연 계정 검사](../.verification/phase12-6/deploy/demo-option.json)에서 각각 첫 화면까지 4.729초와 5.432초였다. 기동당 회원 1명, 응답 36개와 12축, 유리, 로그인 전 활성 세션 0, 중복 기동 차단, 포트 반환을 확인했다. [고정 시연 DB 검사](../.verification/phase12-6/deploy/launcher.json)도 통과했다. 이 실행기 시험과 아래 014가 빈 포트·별도 DB로 수행한 브라우저 시험은 구분한다.

### 실제 시연 순서와 수정 전후

**A.** 로그인 → 성향 프로필 보기 → 홈 → 유리와 여행 찾기. 다음은 시연용으로 제공된 합성 문장이다.

> 요즘 회사 일 때문에 너무 지쳤어요. 혼자 조용히 쉬고 싶은데 어디로 가야 할지 잘 모르겠어요.

기존에는 “피곤해도 쉬고 싶은 마음이 드시는군요. 편한 속도로 즐길 방법을 함께 살펴봐요.”라고 답했다. 피로와 휴식을 대립시키고 원인과 혼자 있고 싶은 마음을 놓쳤다. 지금은 다음과 같이 답한다.

> 회사 일에 많이 지치셨군요. 혼자 조용히 숨을 돌릴 만한 곳을 함께 찾아봐요.
> 여행은 언제부터 언제까지 가능하세요?

현재 본인의 피로와 휴식 희망이 확인되고 직접 밝힌 업무 원인이 있을 때만 연결한다. 타인·과거·부정과 조건 충돌 반례를 별도 검사했다. 발표용 문장 전체나 장소를 코드에 고정하지 않았다. 목적지 없이 서울 범위에서 진행하고, 이미 활동을 알려 줬다면 추가로 필요한 조건만 안내한다. 시작일과 종료일에 같은 미래 토요일을 넣는다. 이번 실측일은 2026-12-26이다. ‘대중교통으로 이동하고 싶어요.’를 전송한다.

**B.** TOP 3 위 ‘조건 더하기’를 눌러 추가 대화로 이동한다.

> 처음 조건은 그대로 유지하고, 이번에는 실내에서 편하게 쉴 수 있는 장소 위주로 바꿔 주세요.

수정 전에는 혼자 여행과 대중교통이 빠지고 카드에 ‘필수 · 실내’가 붙었다. 재추천은 첫 두 코스만 남았다. 수정 후에는 날짜·혼자·휴식·조용한 환경·대중교통을 유지하고 실내를 선호로 더한다. ‘에서만’, ‘반드시’ 같은 필수 단서는 유지한다. 비교 단위는 후보를 발급할 때마다 바뀌는 번호가 아니라 방문 장소 ID의 순서다.

| 순위 | A 첫 추천 | B 재추천 | 실제로 달라진 점 |
|---|---|---|---|
| 1 | 대현산 숲속 책 쉼터 64.71% | 같은 곳 72.55% | 한 곳에 머물 수 있고 실내 근거가 있다. 실사진은 없어 공통 그림을 구분해 썼다. |
| 2 | 하이커 그라운드 50.00% | 같은 곳 61.11% | 실내 조건에 맞지만 소음은 확인되지 않았다. |
| 3 | 여의도한강공원 → 여의도공원 50.00% | 여의도한강공원 → 한국잡지박물관 38.89% | 뒤의 공원이 박물관으로 바뀌었다. 두 곳 중 박물관만 실내로 확인했다. |

세 코스가 전부 바뀐 것처럼 안내하지 않는다. 실내 근거가 있는 방문이 포함된 코스는 2개에서 3개로 늘었다. 첫 두 곳은 직접 희망·기존 점수순을 지켜 다시 나왔다. 40/25/20/15 계산과 동점 정책은 그대로다. 적합도는 사용자 만족도나 정숙 확률이 아니다. [첫 요청의 장소·점수·근거](../.verification/phase12-6/browser-OC6XT6/1366-A.json)와 [추가 요청 결과](../.verification/phase12-6/browser-OC6XT6/1366-B.json)에서 확인할 수 있다.

**C.** 동선까지 시연하려면 바뀐 두 장소 코스의 근거를 확인하고 ‘이 코스 선택’을 누른다. 바로 저장된다는 안내를 카드 위에 추가했다. 한 곳에서 쉬는 것이 더 중요하면 1위를 고른다. 자동 시험의 첫 회는 새 이동 구간이 있는 코스, 나머지는 최고 점수 코스를 선택했다. 실제 앱에서 사용자의 선택을 대신하지 않는다.

- **P**에서는 다음 방문지의 큰 사진과 위치·방문 순서를 본다. 점선은 길찾기 경로가 아니다.
- **P&J**에서는 공원 20~40분, 자유 시간 15분, 박물관 40~70분을 확인했다. 앱이 편성한 체류 범위와 운영처 자료를 구분한다.
- **J**에서는 날짜·예상 범위·이동 여유·요금·방문 조건을 본다. 이 구간의 대중교통 소요 시간이 없어 다음 도착 시각과 총소요 상한을 미확인으로 두었다. 이용료 2건이 미확인이므로 무료로 소개할 수 없다. 실시간 혼잡도도 확인되지 않았다.

**D.** J 상태에서 새로고침 → 저장한 여행 → 같은 계획 열기 → 로그아웃 → 재로그인 → 마이페이지 → 저장한 여행 → 다시 열기. 선택할 때 소비되는 일회용 번호만 제외해 카드와 저장 코스 전체를 비교했다. P·P&J·J 변경 시 코스는 같았고, 재조회한 계획은 마지막 저장 응답 및 목록의 해당 항목과 일치했다. 독립 대화에서 같은 코스를 새로 선택한 기록과 한 요청의 중복 저장은 구분했다.

### 최종 빌드에서 연속 실행한 세 번의 결과

동일한 합성 회원·성향으로 회차마다 로그인해서 새 여행을 시작했다. 각 회차 마지막에 다시 로그인해 저장 내용을 검사했다. 서비스 추천은 실제 FastAPI → LangGraph → 자체 MCP의 `recommendation_candidates`와 `course_neighborhoods`를 거쳤다. 227의 시간은 전송 조작 시작부터 JSON 읽기 완료까지이며 화면을 읽는 시간과 녹화용 클릭 간격은 포함하지 않는다.

| 회차 · Chromium | A 소요 / 수 | B 소요 / 수 | 원조건 유지 · 바뀐 동선 | 선택 및 P·P&J·J 일치 | 재조회 | 실패 |
|---|---|---|---|---|---|---|
| 1 · 1366×768 | 4.550초 / 3 | 3.362초 / 3 | 유지 · 1개 | 3위 · 일치 | 일치 | 0 |
| 2 · 1920×1080 | 3.562초 / 3 | 3.623초 / 3 | 유지 · 1개 | 1위 · 일치 | 일치 | 0 |
| 3 · 390×844 | 3.667초 / 3 | 3.413초 / 3 | 유지 · 1개 | 1위 · 일치 | 일치 | 0 |

[회차별 원측정](../.verification/phase12-6/browser-OC6XT6/graduation.json)에서 매회 추천 POST 2회, 저장 POST 1회, 해당 구간의 실패 POST 0건, 관광 조회 실패 0건이다. 평균 첫 추천 3.926초, 재추천 3.466초다. 3회는 한 PC의 개발 회귀로 동시 접속 성능과 사람 만족도는 측정하지 않았다. 88개 캡처 시점에서 문서 가로 초과 최대 0px, 크기가 있는 로딩 완료 이미지의 디코딩 실패 0건이었다. 모바일은 Chromium 화면 크기와 터치 모사다.

[예비 녹화](../.verification/phase12-6/browser-iVWpsl/pilot.mp4)는 화면 수정 도중 만든 약 26초짜리 빠른 점검본이다. 첫 시도에서 저장 후에도 일회용 번호가 남아야 한다는 잘못된 검증을 바로잡았다. 최종 영상은 로그인 이후 홈부터 성향·대화·추천·변경·세 안내 방식·저장 목록 재조회까지 담았다. 로그인과 재로그인 인증 화면은 의도적으로 녹화하지 않았다. 브라우저 화면을 순차 캡처해 만든 무음 MP4라 움직임이 부드러운 고속 촬영과는 차이가 있다. [재생 검사](../.verification/phase12-6/browser-OC6XT6/movie-check.json)에서 1366×768, 127.246초, 여섯 지점 탐색과 끝까지 재생을 확인했다.

### 12차-7에서 직접 열어 볼 화면

| 화면 | 발표 PC | 큰 PC | 모바일 모사 |
|---|---|---|---|
| 서비스 시작 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-01-start.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-01-start.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-01-start.png) |
| 로그인 후 홈 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-02-home.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-02-home.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-02-home.png) |
| 12축 결과 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-03-profile.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-03-profile.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-03-profile.png) |
| 환영 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-04-welcome.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-04-welcome.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-04-welcome.png) |
| 공감·날짜 질문 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-05-reply.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-05-reply.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-05-reply.png) |
| 당일 여행 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-06-date.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-06-date.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-06-date.png) |
| 추가 조건 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-A-input.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-A-input.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-A-input.png) |
| 실제 추천 처리 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-A-wait.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-A-wait.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-A-wait.png) |
| TOP 3 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-A-top.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-A-top.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-A-top.png) |
| 추가 대화 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-B-input.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-B-input.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-B-input.png) |
| 재추천 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-B-top.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-B-top.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-B-top.png) |
| 조건별 근거 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-B-reasons.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-B-reasons.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-B-reasons.png) |
| 저장 및 안내 방식 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-08-saved.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-08-saved.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-08-saved.png) |
| P | [1366](../.verification/phase12-6/browser-OC6XT6/1366-detail-P.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-detail-P.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-detail-P.png) |
| P&J | [1366](../.verification/phase12-6/browser-OC6XT6/1366-detail-PandJ.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-detail-PandJ.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-detail-PandJ.png) |
| J | [1366](../.verification/phase12-6/browser-OC6XT6/1366-detail-J.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-detail-J.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-detail-J.png) |
| 목록 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-10-plans.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-10-plans.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-10-plans.png) |
| 재로그인 후 복원 | [1366](../.verification/phase12-6/browser-OC6XT6/1366-11-restored.png) | [1920](../.verification/phase12-6/browser-OC6XT6/1920-11-restored.png) | [390](../.verification/phase12-6/browser-OC6XT6/390-11-restored.png) |

[이전 공감](../.verification/phase12-6/browser-iVWpsl/1366-05-reply.png) · [첫 추천 전체](../.verification/phase12-6/browser-OC6XT6/1366-A-full.png) · [새 코스 전체](../.verification/phase12-6/browser-OC6XT6/1366-B-full.png) · [이동 구간](../.verification/phase12-6/browser-OC6XT6/1366-route.png) · [J 전체](../.verification/phase12-6/browser-OC6XT6/1366-09-J-full.png) · [모바일 전체](../.verification/phase12-6/browser-OC6XT6/390-B-full.png) · [오류와 다시 시도](../.verification/browser-oy6ruW/21-image-retry.png)

### 기능별 점검표

‘정상 구현 및 검증 완료’는 이번 입력과 환경에서의 판정이다. 나머지는 어떤 부분을 더 확인해야 하는지 함께 적었다.

| 번호 | 사용 흐름 | 판정 | 근거와 남은 부분 |
|---|---|---|---|
| 1 | 시작과 홈 | 정상 구현 및 검증 완료 | 목적지 미정으로도 시작할 수 있다고 안내한다. |
| 2 | 가입·로그인 | 정상 구현 및 검증 완료 | 한영 입력 오류와 세션·계정 전환을 검사했다. |
| 3 | 회원·성향 | 정상 구현 및 검증 완료 | 프로필 수정, MBTI 삭제, 36문항 이어하기·12축·재검사 이력을 확인했다. |
| 4 | 목적지 없는 대화 | 정상 구현 및 검증 완료 | 장소 공란에서 미래 날짜의 서울 당일 여행까지 진행했다. |
| 5 | 감정·의도 | 구현 완료, 추가 개선 필요 | 현재 피로와 휴식은 보존했다. 복합 감정과 추론 일반화는 후속 과제다. |
| 6 | 희망·회피 | 구현 완료, 추가 개선 필요 | 실내 선호와 필수, 음주 회피·혼자 여부 반례를 검사했다. 약한 이동수단 정정은 한계가 있다. |
| 7 | 유리의 공감 | 구현 완료, 추가 개선 필요 | 업무 원인과 휴식의 연결을 고쳤다. 실제 공감 만족도는 미측정이다. |
| 8 | 추가 질문 | 구현 완료, 추가 개선 필요 | 활동을 말하면 선택 입력만 안내한다. 모든 자연어 날짜·예산을 자동으로 채우지는 않는다. |
| 9 | 조건 수정 | 정상 구현 및 검증 완료 | 날짜 오류 수정, 추가 요청, 조건 취소·유지, 개수 제한을 확인했다. |
| 10 | TOP 3 | 정상 구현 및 검증 완료 | 순위와 후보 번호 대조, 부족 시 실제 수만 표시했다. |
| 11 | 이유·사진 | 구현 완료, 추가 개선 필요 | 전시·공원 실사진과 1위 대체 그림을 구분했다. 실사진 보강이 필요하다. |
| 12 | 상세 정보 | 정상 구현 및 검증 완료 | 근거·일정·출처·지도 연결 요소를 확인했다. 외부 사이트 전수 접속은 제외했다. |
| 13 | 동선·일정 | 구현 완료, 추가 개선 필요 | 방문 순서와 이동 구간은 확인했다. 실제 대중교통 경로는 미확인이다. |
| 14 | 이동시간·비용·혼잡 | 일부 구현 | 확인 자료와 추정·미확인을 구분한다. 이 여행의 실시간 혼잡 제공은 미구현이다. |
| 15 | P·P&J·J | 정상 구현 및 검증 완료 | 저장한 장소와 순서를 바꾸지 않고 상세도만 전환했다. |
| 16 | 재추천 | 구현 완료, 추가 개선 필요 | 세 번째 동선이 바뀌었다. 상위 두 곳의 재선정 이유를 더 쉽게 보여 줄 수 있다. |
| 17 | 선택·저장 | 정상 구현 및 검증 완료 | 각 회차 한 번만 저장했다. 동일 후보 동시 저장도 1건이었다. |
| 18 | 마이페이지 | 정상 구현 및 검증 완료 | 날짜·스타일·방문지로 저장한 여행을 찾아 열었다. |
| 19 | 로그아웃과 복원 | 정상 구현 및 검증 완료 | 세 회차 모두 계획·아바타가 복원됐다. 사적인 대화 원문은 재저장하지 않는다. |
| 20 | 오류와 복구 | 구현 완료, 추가 개선 필요 | 후보 부족, 요청 취소와 재시도, 관광 연결 단절을 확인했다. 실제 외부망 장애는 미검증이다. |

### 검증 범위와 재현 방법

- [백엔드](../.verification/phase12-6/bFinal.txt) 622건은 종전 601건과 신규 228의 21건이다. [연구](../.verification/phase12-6/rFinal.txt) 기존 145건도 통과했다. **합계 767건 통과, 실패 0, 건너뜀 0**이다. Starlette·AnyIO, Authlib, Python 3.14와 Pydantic V1 호환 관련 경고 3건은 남았다. 12차-5의 자동 테스트 746건을 유지했다.
- 루트의 전용 Python에서 `PNJ_AVATAR_MATRIX_REPORT=1`을 지정하고 `python -X utf8 -m pytest tests -q --tb=short`를 실행했다. 연구는 별도 설치된 Python에서 `python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short`로 실행했다. DB를 분리하고 모델은 오프라인으로, 예보·외부 추적은 끄고 실행했다.
- [214의 열다섯 조합](../.verification/phase12/matrix-e518a462606c405b9c445071509b741e.json)은 네 친구와 미선택 × 기본·T·F다. 같은 말투 안의 문장, 전체 조합의 추천 장소·순위·점수·일정·저장 결과 차이 0건이다. 발급 번호와 생성 시각을 분리했다.
- 프런트엔드 폴더에서 [npm run lint](../.verification/phase12-6/lint.txt)와 [npm run build](../.verification/phase12-6/build2.txt)가 통과했다. 229의 빌드 명령인 `npm.cmd --offline --prefix frontend run build`도 루트에서 [재실행](../.verification/phase12-6/rebuild.txt)해 같은 진입 파일 지문과 JS·CSS 파일명을 확인했다.

| 프런트엔드에서 실행한 브라우저 검사 | 결과 |
|---|---|
| [node tests/014_flow.mjs --graduation --film](../.verification/phase12-6/live.txt) | 신규 227의 실제 시연 3/3 성공. 위 표와 영상은 최종 빌드 기준이다. |
| [--tourism --recommendations --courses --chat](../.verification/phase12-6/regchat.txt) | 실제 관광·행사 조회, 개인화 순위·회피·다일·미정·고정 약속과 진행·복원, 합성 503 후 동일 입력으로 실제 성공 |
| [--expressions --friend-chat --friends](../.verification/phase12-6/friends.txt) | 221의 10묶음·20화면, 220의 8묶음·37화면, 4명 선택·복원과 [배치 16조합](../.verification/phase12-5/browser-fctfUM/lineup.json). 두 탭·두 계정·실패·입력 보존 포함 |
| [--multi](../.verification/phase12-6/multi.txt) | 다중 표정 8묶음·24화면. 52px와 자동 5종 유지. 힘든 이야기 뒤에는 생각·되묻기를 억지로 보이지 않는다. 별도 회귀의 [생각](../.verification/phase12-5/browser-ITNteQ/face-search-pc.png)과 [되묻기](../.verification/phase12-5/browser-ITNteQ/face-ask-pc.png)를 확인했다. |
| [--final-limits](../.verification/phase12-6/limits.txt) · [--final-handoff](../.verification/phase12-6/handoff.txt) | 32개 조건·33번째 구분, 84.52% 동점, 부분 변경 보류, 근거 저장·한영·터치 |
| [node tests/219_place_images.mjs](../.verification/phase12-6/place.txt) | 12묶음. 15종·실사진 우선·지연·오류 대체·페이지 재시도 포함. 404·손상 등 예외는 모사했다. |

위 옵션은 014 명령 뒤에 붙인다. 브라우저 묶음 수는 pytest 767에 더하지 않았다. 실제 스마트폰, 실제 발표장 PC, 실제 사용자 만족도, 외부 결제·공개 배포·실시간 예보·외부 사업자의 장애는 시험하지 않았다.

- [실제 후보 부족과 복구](../.verification/browser-oy6ruW/travel-chat-browser.json)에서 관악구 춤·음주 회피 수정은 필수·회피 확인이 어려워 0개였다. 지역을 바꾸지 않고 조정 버튼을 보였다. 4일은 지원 범위를 안내했다. 당일 전시 요청에 브라우저가 HTTP 503을 한 번 반환하도록 한 뒤 글이 남는지 검사하고 실제 서버에 재전송해 3개를 받았다.
- [관광 조회 중단 시험](../.verification/phase12-6/mcp-recovery.json)은 격리 FastAPI에서 054의 전송 대상만 즉시 끝나는 시험 프로세스로 바꿨다. 연결 실패 2건에 `unavailable`과 코스 0개를 받고 같은 입력을 실제 053으로 재시도했다. 조회 6건 모두 성공해 코스 3개를 받았다. 데이터 없음과 장애가 다르게 처리됐다.
- [동시 저장](../.verification/phase12-6/save/save-race.json)은 071의 합성 후보를 069로 발급해 004의 실제 API에 보냈다. 같은 후보 요청 8개가 계획 1개로 모였다. 동시 방문 수정은 하나만 반영되고 한 쪽은 409, 타인 읽기·쓰기는 404, 로그아웃 뒤에는 401이었다. 관광 검색 단계는 이 시험에서 생략했다.

### 로컬 실행과 외부 배포 판단

발표는 이 PC의 Uvicorn 한 개가 FastAPI와 React의 `frontend/dist`를 함께 제공하는 방식이 가장 단순하다. 프런트엔드는 같은 주소의 `/api`를 쓴다. [두 번 기동한 검사](../.verification/phase12-6/deploy/smoke.json)에서 첫 화면과 정적 파일 응답, 별도 SQLite DB로 재로그인과 유리 복원, 비로그인 401과 다른 출처 403을 확인했다. 주소는 127.0.0.1로 통일한다. 세션은 HttpOnly·SameSite=Lax를 사용한다. HTTP에서만 쓰는 시연 설정으로 외부에 열면 안 된다. `/.env`, 회원 DB 경로, 미리보기 전용 사진 두 개는 404였다. 비밀값을 노출하는 전수 보안 감사는 수행하지 않았다.

- 229는 현재 폴더 기준의 `.venv`와 로컬 빌드를 사용한다. Windows 콘솔과 PowerShell에 맞춘 도구다. 054가 같은 Python으로 053을 별도 프로세스로 실행해 표준 입출력으로 통신한다. 이 PC가 꺼지면 서비스도 멈춘다.
- Docker 구성은 이번에 그대로 뒀다. 빌드 허용 목록에 066·077·079·080·084·169 JSON이 빠져 있다. `/app/data`에 새 저장 볼륨을 붙여도 정제 관광 자료·사진과 벡터가 자동으로 생기지 않는다. 060이 참조하는 이 PC의 로컬 모델 캐시에도 의존한다. 점검 시 모델·토크나이저 2개 127,535,388바이트, 벡터 관련 406개 675,584바이트, 사진 관련 폴더 311개 61,886,248바이트였다. 이 숫자는 폴더 단위로 고유 장소 수와 다르다.
- 수료 후에는 Python 하위 프로세스와 영구 디스크를 지원하는 단일 서버가 우선 후보다. 공개 가능한 필수 JSON·정제 자료·사진·모델의 배포 권리를 확인하고 읽기 전용 데이터와 쓰기 가능한 SQLite 경로를 분리한다. HTTPS와 실제 도메인만 허용하는 `PNJ_ORIGINS`, `PNJ_COOKIE_SECURE=true`, 별도 운영 DB·백업·복구, 선택적 API 키의 서버 전용 관리를 준비한다. 대형 원천·실사용 DB·검수 자료는 배포 묶음에서 제외한다. Docker와 공개망은 실행하지 않았다.

### 12차-7 우선순위

**P0 · 발표 전** 이번 시연 경로를 막는 결함은 재현되지 않았다. 실제 발표 장비에서 로컬 모델·관광 자료가 있는 이 PC와 같은 실행 환경인지 확인하고, 시작 전에 229와 MP4를 한 번 열어 둔다. 발표용 화면만 공유하고 임시 계정이 표시된 창은 숨긴다. 1차 마감 중 기능 확장을 멈춘다.

**P1 · 실제 화면을 보고 정한 디자인 순서** 다음 순위는 Codex의 시각적 판단이다.

1. [추천 첫 화면](../.verification/phase12-6/browser-OC6XT6/1366-B-top.png)에서 1위는 지도 핀 그림이고 3위는 새 박물관이 들어가도 대표 사진은 같은 공원이다. 1위의 사용 가능한 실사진을 확보하고 새로 들어간 지점 이름을 알아보기 쉽게 표시하는 작업을 먼저 권한다. 발표용으로 순위를 바꾸지 않는다.
2. [모바일 근거](../.verification/phase12-6/browser-OC6XT6/390-B-reasons.png)에서 같은 안내가 여러 카드에 길게 반복된다. 상단 ‘조건 더하기’로 바로 이동할 수 있게 했고 이번에는 모든 주요 상태를 남겼다. 다음에는 공통 확인 사항을 묶고 코스별 차이는 남기는 안을 비교한다.
3. [J 이동 구간](../.verification/phase12-6/browser-OC6XT6/1366-route.png)은 시간·비용 미확인이 자리마다 이어진다. 미확인 이유와 길찾기 동작을 가까이 묶고, [추천 대기](../.verification/phase12-6/browser-OC6XT6/1366-A-wait.png)의 그림과 문구 사이 여백도 줄여 볼 만하다. 한 장소를 고르면 세 안내 방식의 차이가 작으므로 영상에서는 두 장소 코스를 골랐다.

**P2 · 수료 이후** 약한 이동수단 정정, 실내 휴식 근거와 실시간 이동·혼잡 자료, 정밀 부분 수정, 사람 평가와 배포를 이어간다. ‘대중교통 대신 택시’처럼 교체가 명확할 때와 달리 ‘이번에는 걸어서 이동하고 싶어요’만 더하면 이전 이동수단도 남을 수 있다. 교통편의 필수·배제 조건을 확인하지 못하면 확정 추천을 보류한다. 추가 표정 제작·모델 연구·추천 최적화는 2차로 넘긴다.

### 변경과 보호 기록

이번 작업자가 추가한 코드 **3개**, 수정 **21개**(코드·검증 15, 문서 6), 삭제 **0개**다. 검증 산출물·빌드 파일과 작업 중 들어온 사용자 자산은 제외했다.

| 경로 | 역할 |
|---|---|
| `frontend/tests/227_graduation.mjs` 신규, `frontend/tests/014_flow.mjs` 수정 | 별도 옵션에서 실제 회원 흐름·세 화면과 추천·저장 비교, 녹화 |
| `tests/_228_test_graduation.py` 신규 | 조건의 강도, 주체·시점·부정·이동·실제 조회와 저장 |
| `229_present.ps1` 신규 | 일반 시연 DB와 매회 새 합성 계정 모드, 선택 빌드 |
| `backend/_016_baseline.py`, `_062_recommendation_graph.py`, `_068_course_graph.py` | 대중교통 인식, 명시적 필수와 실내·야외 선호 구분, 실제 이동수단 전달 |
| `backend/_073_travel_chat.py`, `_170_dialog.py`, `_193_turn.py` | 추가 조건 유지, 혼자 여행의 주체·철회와 교통 제약 처리 |
| `backend/_207_course_evidence.py`, `_209_voice.py` | 혼자 방문과 실내 근거 범위, 피로의 원인과 휴식 연결 |
| `frontend/src/007_App.jsx`, `070_Courses.jsx`, `074_TravelChat.jsx` | 시작 문구, 날짜·저장·안내 방식, 선택 입력, 대화 바로가기, 새 동선 수와 오류 위치 |
| `frontend/src/182_trip_story.js`, `183_PlaceView.jsx`, `184_trip.css` | 독서·휴식 제안, 필수·충돌 우선 및 조건 5개 표시, 장소명·카드 높이·간격 |
| `AGENTS.md`, `README.md`, `FILE_ORDER.md`, `IMPLEMENTATION_STATUS.md`, `STUDY_GUIDE.md`, 이 문서 | 1·2차 분리, 운영, 번호, 검증, [수업 파일·행과 복습 순서](../STUDY_GUIDE.md#수료-시연-복습), 인계 |

- 기존 관광·캐시·모델·검수·설문 등 보호 목록 **1,638개**의 SHA-256 지문 차이 0개. 실사용 회원·검수 DB 두 원본의 전후 지문이 동일하다. 원본과 이번 일관 백업의 SQLite 무결성·외래 키 검사 모두 통과했다. 서비스 시험에는 합성 회원과 별도 DB를 사용했다.
- 시작할 때 `frontend/src/images`의 42개(아바타 경로 26, 장소 경로 16)는 모두 그대로다. 진행 도중 추가된 `Yuri_present_1.webp`는 등록하지 않았다. 이번 빌드의 아바타 12개와 장소 그림 15개 모두 승인 원본 지문과 일치했다. 선택창·표정 등록과 DB 구조는 바꾸지 않았다.
- 외부 대형 말뭉치와 발표 파일은 작업에서 제외했고 별도로 전수 재해시하지 않았다. 학습·모델 다운로드·유료 호출·원격 배포·Git 이력 변경은 하지 않았다. 백엔드 조건·저장·배포 점검을 나눠 진행하고 최종 통합 화면과 전체 회귀는 같은 프로젝트에서 확인했다.

마지막 번호는 **229**, 다음 신규 파일은 **230**이다.

## 12차-7

### 수료 발표용 화면 최종 판정

**이 PC에서 로컬 발표 가능.** 2026년 12월 17일, 프로덕션 빌드로 세 화면에서 로그인부터 재추천, 저장과 재로그인 복원까지 3회 연속 성공했다. 유리와 실제로 대화하고 제안을 비교하는 과정이 중심이다. 추천 순위나 대화 내용은 화면 연출을 위해 변경하지 않았다.

**[새 시연 영상 · 2분 10초](../.verification/phase12-7/browser-vmIatC/PnJ-Yuri-12-7.mp4)** · [발표 화면](../.verification/phase12-7/browser-vmIatC/1366-B-top.png) · [실측 기록](../.verification/phase12-7/browser-vmIatC/graduation.json) · [이전 영상](../.verification/phase12-6/browser-OC6XT6/PnJ-Yuri.mp4)

1. 프로젝트 루트에서 `.\229_present.ps1 -Demo`를 실행한다. 화면 공유에서 콘솔을 빼고 별도 시크릿 창으로 [발표용 로컬 화면](http://127.0.0.1:8764/)을 연다. 콘솔에만 표시되는 임시 계정을 사용한다. 기존 실행기는 수정하지 않았다. 상세 실행·종료·복구는 [12차-6](#12차-6)을 따른다.
2. 유리와 여행 찾기 → 업무 피로와 혼자 조용히 쉬고 싶은 마음 → 미래의 당일 날짜 → 대중교통 요청 → 첫 코스 비교 → 조건 더하기 → 실내 휴식 선호 추가 → 변경 동선 확인 → 상세 일정 보기 → 이 코스 선택 → P·P&J·J → 추천 결과로 → 저장한 여행과 재로그인 순으로 보여준다. 다른 날짜·성향에서는 제안이 바뀔 수 있다.
3. 영상은 인증 구간을 제외한 1366×768 실제 브라우저 무음 녹화다. 4,348,264바이트, 130.42초다. [Chromium 재생 검사](../.verification/phase12-7/browser-vmIatC/movie-check.json)에서 여섯 지점으로 이동해 디코딩하고 끝까지 재생했다.

### 새 대화 세 번의 결과

| 화면 | 첫 추천 | 실내 선호 추가 | 코스 수 | 조건과 동선 | 선택·복원 | 오류 |
|---|---:|---:|---|---|---|---:|
| [1366×768](../.verification/phase12-7/browser-vmIatC/1366-report.json) | 4.373초 | 3.210초 | 3 → 3 | 유지·1개 변경 | 3위 일치 | 0 |
| [1920×1080](../.verification/phase12-7/browser-vmIatC/1920-report.json) | 3.172초 | 3.176초 | 3 → 3 | 유지·1개 변경 | 1위 일치 | 0 |
| [390×844 모사](../.verification/phase12-7/browser-vmIatC/390-report.json) | 3.453초 | 3.173초 | 3 → 3 | 유지·1개 변경 | 1위 일치 | 0 |

- 같은 합성 회원으로 매번 새로 로그인해 별도 여행을 시작했다. 시간은 전송 동작부터 응답 본문을 읽기까지다. 호출당 서버 처리와 브라우저 통신을 포함한다. 화면을 읽는 시간은 제외했다. 회차당 추천 요청 2회, 저장 1회, 해당 POST 실패 0회였다. 선택한 제안과 서버에 저장된 코스 전체, 세 스타일의 코스 동일성, 마지막 상태와 새로고침·재로그인 조회 결과를 대조했다.
- 2026-12-26 당일·혼자·조용한 환경·휴식·대중교통을 유지하고 실내를 선호로 더했다. 1번 대현산 숲속 책 쉼터와 2번 하이커 그라운드는 유지했다. 3번은 여의도한강공원을 먼저 방문하고 다음 방문지만 여의도공원 → 한국잡지박물관으로 바뀌었다. 3번 전체가 실내라거나 실제로 조용하다고 보장하지 않는다.
- 227의 단계별 화면은 31+30+30으로 **91장**이다. 최대 가로 넘침 0px, 표시 중 깨진 이미지 0개다. 공통 가입·검사 화면까지 포함한 실행 폴더에는 PNG 106장이 있다. PC 소개 사진은 152px, 모바일은 약 105px 정사각형으로 두 손이 보인다. 1366 기준 첫 카드 상세 버튼 하단은 첫 추천 707.75px, 재추천 708.13px였다. 모바일에서는 각각 807.27px와 935.03px로 변경 설명이 있을 때 세로 스크롤이 필요하다. 버튼이나 입력창 위에 다른 요소가 고정되지 않는다. 실물 스마트폰 시험은 하지 않았다.
- 첫 모바일 캡처에서 세 번째 그림은 화면 밖 지연 로딩 상태였다. 동일한 빌드에서 `--graduation --mobile-covers`로 각 카드를 직접 스크롤해 [첫 추천과 재추천 여섯 표지](../.verification/phase12-7/browser-RMRF3r/390-report.json)의 디코딩과 방문 ID를 추가 대조했다. 둘 다 실사진 2장과 공통 일러스트 1장이었다. 이 보충 실행은 위 세 회에 합산하지 않았다. [모바일 카드 비교](../.verification/phase12-7/mobile-cards.png)

### 무엇을 바꿨나

- **첫인상과 진입**　수첩 표지와 서울 지도, 크림색·딥그린은 유지했다. 목적지가 없어도 마음부터 말할 수 있다는 설명을 앞에 두고 시작 안내를 가입 → 성향 확인 → 대화와 여행 선택으로 이었다. 로그인한 수첩에는 본인이 고른 친구를 띄운다. 가입·로그인·마이페이지·설문은 카드를 맞추고, 넓은 화면에서 12축 그래프를 옆에 둔 채 항목별 설명을 읽게 했다.
- **대화와 소개**　입력·수정·대기·추가 대화의 역할은 그대로 두고 모래시계, 대기 그림, 취소를 같은 축에 정렬했다. `Yuri_present_1.webp`는 1,254×1,254 WebP, 787,380바이트다. 투명 픽셀 865,775개, 인물 범위는 왼쪽 54, 위 8에서 오른쪽 1,205, 아래 1,254 직전까지다. 양손을 포함한 정사각형 전체를 제목 왼쪽, 모바일에서는 오른쪽에 배치했다. 승인 파일을 내용 지문이 붙은 주소로 가져온다. 유리 선택과 실제 추천 성공, 세 코스, 대기·오류 없음이 겹칠 때만 소개한다. 한두 개일 때는 서버의 부족 사유를 먼저 읽게 했다. 이미지가 실패하면 제목과 카드가 남는다. 대화의 다섯 자동 표정과 52px 프로필은 그대로이며 공감 B·놀람은 제작자 전용이다.
- **TOP3**　지역·기간·적합도 → 사진과 출처 → 코스명·추천 이유·방문지 → 소요 시간과 요금 → 상세·선택 순으로 맞췄다. ‘상세 일정 보기’는 서버의 일차별 방문, 체류·이동 범위나 숙박 활동을 열어 보고 닫는 동작이다. 일정이나 DB를 바꾸지 않는다. ‘이 코스 선택’으로만 저장한다. PC에서 세 코스에 동일하게 붙은 비필수 확인 문장은 하단에 모으고, 각 카드에는 확인 필요 상태와 대상을 남겼다. 좁은 화면에서는 각 카드에서 읽게 했다. 장소별 안내, 필수·회피, 출처는 개별 표시한다.
- **재추천**　직전 제안과 새 제안에서 207의 조건 근거와 실제 요청을 비교한다. 조건의 유지·추가·해제와 실제 동선 변화를 나눴다. “추가 요청”은 희망이며 충족 여부는 카드에서 확인한다. 230은 방문 ID의 순서가 같은 코스부터 한 번씩 짝짓고, 같은 장소의 순서 변경, 순위 이동, 방문지 교체, 코스 수 변화를 구분한다. 점수나 제안 키만 바뀌면 새 동선으로 세지 않는다. 이유를 물어 기존 추천이 유지되는 상황에는 새 코스를 소개하지 않는다.
- **P / P&J / J**　현재 스타일을 진한 색·선택 상태·말로 알린다. P는 사진과 방문 순서, P&J는 주요 일정 사이 자유 시간, J는 체류·이동·요금·운영 근거를 먼저 읽게 했다. 일정과 근거를 PC에서는 나란히 두고 작은 화면에는 ‘일정 바로 보기’를 뒀다. 같은 탭에서 선택 직후 ‘추천 결과로’를 누르면 화면 메모리에 있는 제안으로 복귀한다. 다시 추천하지 않는다. 새로고침·로그아웃 후에는 본인이 저장한 계획만 복원한다. 대화 원문과 미선택 코스는 브라우저에 따로 저장하지 않는다.

### 사진이 없는 이유와 개선 범위

첫 코스 **대현산 숲속 책 쉼터**(`seoul-media:2014985`)는 방문지가 한 곳이다. 기존 사진 등록부 305건과 장소의 허용된 사진 주소에 일치하는 실사진이 없고 ‘독서 쉼터’ 전용 그림도 없다. 이 사례에서는 ID 연결·크롭·디코딩 오류가 확인되지 않았다. 사진을 위해 순위를 바꾸거나 다른 장소의 사진을 붙이지 않았다. PnJ 그림과 실제 사진이 아니라는 안내를 유지했다.

이전 표지는 핵심 방문지만 확인했다. 183의 CoursePhoto가 이제 핵심 방문지의 허용된 사진을 먼저 시도하고, 실패하면 같은 코스에 속한 다른 방문지의 실사진, 핵심 장소의 업종별 그림, 공통 그림과 안전 표시를 차례로 쓴다. 디코딩 성공 시 사진·장소명·출처·이용 조건·장소 링크를 함께 갱신한다. 개별 방문 사진은 여전히 그 장소만 쓴다. [한정식 코스에서 실제 두 번째 방문지 사진](../.verification/phase12-7/handoff-GalGry/meal-course-photo.png)과 [저장 목록](../.verification/phase12-7/handoff-GalGry/saved-course-photo.png), [실사진 오류를 유도한 뒤의 음식점 그림](../.verification/phase12-7/handoff-GalGry/restaurant-mobile.png)을 비교할 수 있다.

### 이전판과 최종판 실제 화면

[한 화면에서 비교하기](../.verification/phase12-7/before-after.png) · 왼쪽이 12차-6이고 오른쪽이 12차-7이다. 위부터 첫 추천, 재추천, P&J 순서다.

| 화면 | 12차-6 | 1366×768 | 1920×1080 | 390×844 모사 |
|---|---|---|---|---|
| 메인 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-01-start.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-01-start.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-01-start.png) | [390](../.verification/phase12-7/browser-vmIatC/390-01-start.png) |
| 수첩 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-02-home.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-02-home.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-02-home.png) | [390](../.verification/phase12-7/browser-vmIatC/390-02-home.png) |
| 성향 분석 결과 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-03-profile.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-03-profile.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-03-profile.png) | [390](../.verification/phase12-7/browser-vmIatC/390-03-profile.png) |
| 유리 환영 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-04-welcome.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-04-welcome.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-04-welcome.png) | [390](../.verification/phase12-7/browser-vmIatC/390-04-welcome.png) |
| 감정 기반 대화 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-05-reply.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-05-reply.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-05-reply.png) | [390](../.verification/phase12-7/browser-vmIatC/390-05-reply.png) |
| 날짜 입력 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-06-date.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-06-date.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-06-date.png) | [390](../.verification/phase12-7/browser-vmIatC/390-06-date.png) |
| 대중교통 요청 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-A-input.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-A-input.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-A-input.png) | [390](../.verification/phase12-7/browser-vmIatC/390-A-input.png) |
| 피로를 말한 뒤 추천 대기 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-A-wait.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-A-wait.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-A-wait.png) | [390](../.verification/phase12-7/browser-vmIatC/390-A-wait.png) |
| 유리 소개와 첫 세 코스 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-A-top.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-A-top.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-A-top.png) | [390](../.verification/phase12-7/browser-vmIatC/390-A-top.png) |
| 코스별 근거 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-A-reasons.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-A-reasons.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-A-reasons.png) | [390](../.verification/phase12-7/browser-vmIatC/390-A-reasons.png) |
| 추가 대화 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-07-refine.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-07-refine.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-07-refine.png) | [390](../.verification/phase12-7/browser-vmIatC/390-07-refine.png) |
| 실내 선호와 변경 요약 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-B-top.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-B-top.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-B-top.png) | [390](../.verification/phase12-7/browser-vmIatC/390-B-top.png) |
| 저장 직후 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-08-saved.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-08-saved.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-08-saved.png) | [390](../.verification/phase12-7/browser-vmIatC/390-08-saved.png) |
| P 자유롭게 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-09-P.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-09-P.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-09-P.png) | [390](../.verification/phase12-7/browser-vmIatC/390-09-P.png) |
| P&J 균형 있게 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-09-PandJ.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-09-PandJ.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-09-PandJ.png) | [390](../.verification/phase12-7/browser-vmIatC/390-09-PandJ.png) |
| J 자세하게 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-09-J.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-09-J.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-09-J.png) | [390](../.verification/phase12-7/browser-vmIatC/390-09-J.png) |
| 저장 목록 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-10-plans.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-10-plans.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-10-plans.png) | [390](../.verification/phase12-7/browser-vmIatC/390-10-plans.png) |
| 재로그인 후 복원 | [이전](../.verification/phase12-6/browser-OC6XT6/1366-11-restored.png) | [1366](../.verification/phase12-7/browser-vmIatC/1366-11-restored.png) | [1920](../.verification/phase12-7/browser-vmIatC/1920-11-restored.png) | [390](../.verification/phase12-7/browser-vmIatC/390-11-restored.png) |

- [추천 카드 전체](../.verification/phase12-7/browser-vmIatC/1366-A-full.png) · [저장 전 상세 일정](../.verification/phase12-7/browser-vmIatC/1366-preview.png) · [재추천 전체](../.verification/phase12-7/browser-vmIatC/1366-B-full.png) · [이동 구간](../.verification/phase12-7/browser-vmIatC/1366-route.png). 1366에서는 같은 3번 코스를 세 스타일로 비교했다. 다른 두 크기에서는 1번 코스를 골랐다.
- [가입](../.verification/phase12-7/browser-vmIatC/02-mobile-register.png) · [로그인](../.verification/phase12-7/browser-vmIatC/login.png) · [설문](../.verification/phase12-7/browser-vmIatC/04-desktop-survey.png) · [마이페이지](../.verification/phase12-7/browser-vmIatC/member-desktop-en.png). 입력 정보는 가리고 화면을 기록했다.
- [생각하는 유리](../.verification/phase12-7/browser-BvHm4P/face-search-pc.png) · [넓은 화면](../.verification/phase12-7/browser-BvHm4P/face-search-wide.png) · [모바일 재추천 대기](../.verification/phase12-7/browser-BvHm4P/face-refine-mobile.png). 힘든 마음을 나눈 본 시연은 경청을 유지한다. 생각 표정은 별도 실제 전시 조회에서 캡처했다.

### 회귀와 예외 확인

서버에 실사용 회원을 넣지 않았다. 각 014 실행이 빈 포트와 전용 SQLite 파일을 만들었고, 합성 계정의 36문항과 12축을 실제로 처리했다. 로그인과 본인 계획 조회, 추천·저장은 실제 FastAPI를 썼다. LangGraph가 요청 종류를 나누고 자체 MCP의 `recommendation_candidates`와 `course_neighborhoods`가 후보와 주위 방문지를 조회했다. 외부 예보와 유료 호출은 사용하지 않았다.

| 이번 실행 | 확인한 범위 |
|---|---|
| [백엔드](../.verification/phase12-7/b7.txt) · [연구](../.verification/phase12-7/r7.txt) | 기존 622 + 145 = **767건 통과**. 실패 0, 건너뜀 0. 신규 Python 테스트 없음. 214의 미선택 포함 5상태 × 기본/T/F 15조합도 포함한다. 같은 말투의 대화와 전체 조합의 추천·순위·점수·일정·저장 차이 0건. 별도 214 결과 사본은 생성하지 않았다. 기존 라이브러리 호환 경고 3건이 있다. |
| [ESLint](../.verification/phase12-7/lintlast.txt) · [Vite 빌드](../.verification/phase12-7/build2.txt) | `frontend`의 `npm.cmd run lint`, `npm.cmd run build` 성공. 아래 014는 빌드된 앱과 Chromium 159에서 실행했다. |
| [--graduation --film](../.verification/phase12-7/filmfinal.txt) | 발표용 3회. 기존 흐름에 소개 이미지 디코딩·크기, 변경 문구, 상세 미리보기, 저장 후 복귀 시 제안 키·순서와 추천 호출 수 검사를 보탰다. |
| [--showcase](../.verification/phase12-7/browser-n6zxiM/showcase.json) | 신규 231의 브라우저 8묶음과 동선 비교 10건. 최초 전시 추천 1회 실제, 후속 응답 5회 모사. 미선택·민·준·유리 변경, 소개 404, 지연·503과 재시도, 동일 동선, 후보 1·0개, 표지 404 후 같은 코스 내 주소와 출처를 확인했다. |
| [--tourism --recommendations --courses --chat](../.verification/phase12-7/regfinal.txt) | 관광 장소와 행사, 점수·예산·회피·고정 약속, 여러 날·날짜 미정, P/P&J/J, 다른 회원 404. 503 모사 뒤 같은 입력으로 실제 성공. |
| [--expressions --friend-chat --friends](../.verification/phase12-7/friends.txt) · [--multi](../.verification/phase12-7/multi.txt) | 환영·경청 10묶음 20화면, 대화 8묶음 37화면, [선택창 실제 4인 × 4크기](../.verification/phase12-7/browser-91Q97n/lineup.json), 친구 저장 실패·복원·두 계정과 두 탭, 다중 표정 8묶음 24화면. |
| [--final-limits](../.verification/phase12-7/limits.txt) · [--final-handoff](../.verification/phase12-7/handoff2.txt) | 32회·33번째 요청 보존, 84.52% 동점, 부분 교체 보류, 미확인 조건, 실사진·그림과 계획 복원, 긴 문구·한영·320px·터치 검사. |
| [node tests/219_place_images.mjs](../.verification/phase12-7/place.txt) | 12묶음. 개발 서버의 모의 장소·지연·404·손상·페이지 재시도와 15종 자산을 확인했다. |

브라우저 묶음은 767건과 합산하지 않았다. 실행 위치는 프로젝트 루트의 전용 Python에서 `python -X utf8 -m pytest tests -q --tb=short`, 연구는 12차-6의 별도 Python과 같은 099·111·126·140·153·165·194 일곱 파일이다. 브라우저 검사는 `frontend`에서 `$env:PNJ_SHOWCASE="1"`을 지정한 뒤 `node tests/014_flow.mjs`에 위 옵션을 각각 붙인다. 219만 별도 실행한다. 실제 회원정보, 인증값, 대화 원문을 로그용으로 추가 저장하지 않았다.

**중간 실패와 수정**　한정식 코스의 두 번째 방문지에 실사진이 있어서 예전 그림 전용 검사가 기다리다 멈췄다. 실제 사진과 출처를 먼저 대조하고 그 한 사진에 실패를 유도해 기존 그림 검사까지 유지했다. 새 사진 검사에서 같은 요소의 속성을 자식에서 찾던 선택자도 바로잡았다. 해당 명령을 각각 끝까지 다시 실행했다. 초기 녹화 한 번은 다른 검사와 동시 실행 중 6초 캡처 제한으로 중단됐다. 녹화 캡처의 제한만 30초로 조정하고 실패가 녹화 종료 시 전달되도록 했다. 앱의 응답·저장·제한 시간에는 손대지 않았다. 최종 영상은 다른 브라우저 검사와 분리했다.

### 변경 내역과 보호 범위

이번 작업 시작 시점의 파일과 비교했다. 사용자가 둔 이미지, 격리 검증 결과와 자동 빌드 산출물을 제외하고 **신규 2, 수정 21, 삭제 0**이다.

| 경로 또는 번호 | 역할 |
|---|---|
| 신규 `frontend/src/230_route_changes.js` | 순위·순서·장소·요청 변화 비교 |
| 신규 `frontend/tests/231_showcase.mjs` | 실제 전시 조회, 모사 예외와 비교 반례 |
| `frontend/src/007_App.jsx`, `012_styles.css` | 시작 안내와 회원 수첩, 성향·계획 가독성, 같은 탭 추천 복귀 |
| `070_Courses.jsx`, `074_TravelChat.jsx`, `184_trip.css` | 발표용 추천·비교·코스 상세·계획 화면과 작은 화면 배치 |
| `182_trip_story.js`, `183_PlaceView.jsx` | 대표 방문지와 표지의 구분 주석, 같은 코스 내 사진 대체, 조건 설명 중복 완화 |
| `211_travel_friends.json`, `212_TravelFriend.jsx`, `frontend/vite.config.js` | 승인된 소개 사진 등록, 화면별 로딩과 실패 처리, 파일 지문 |
| `frontend/tests/014_flow.mjs`, `075_travel_chat.mjs`, `215_travel_friend.mjs`, `219_place_images.mjs`, `227_graduation.mjs` | 실행 분리·시연용 합성 닉네임, 촬영지 검증·소개 자산 검사, 출력 위치 및 새 영상 |
| `AGENTS.md`, `README.md`, `FILE_ORDER.md`, `STUDY_GUIDE.md`, `IMPLEMENTATION_STATUS.md`, `MD모음_PHASE/PHASE12.md` | 결정, 실행, 번호, [수업 복습](../STUDY_GUIDE.md#수료-발표-화면-복습), 검증 결과와 인계 |

수업은 00_Remind에서 이름에 NOTE·zz가 든 자료를 제외하고 읽기 전용으로 봤다. 01_Python/01_basic.py 69~83행의 목록·사전·집합을 183·230과 비교 사례에, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~116행의 조건 분기를 070·074·231의 표시·점검에 참고했다. 원본 실행·수정은 하지 않았다. 표지와 안내 화면, 비교 코드의 작업을 나누고 같은 빌드에서 통합 검증했다.

[보호 대조 요약](../.verification/phase12-7/integrity.json)에서 기존 관광·검수·모델 등 1,638개, 12차-6의 캡처 88장·영상·229 실행기와 착수 시 이미지 43개가 모두 일치했다. 실제 회원·검수 DB 두 개의 지문이 동일했고 원본과 이번 일관 백업 네 파일에서 SQLite 무결성·외래 키 검사를 통과했다. 빌드의 친구 이미지 13개와 장소 그림 15개가 해당 원본과 일치했다. 작업 중 등장한 `Yuri_success_1.webp`와 `포즈리스트2.png`는 등록하거나 변경하지 않았다. 외부 대규모 말뭉치·발표 파일은 전수 재해시 대상에 포함하지 않았다.

### 발표 직전과 수료 이후

- **P0**　검증한 흐름을 막는 미해결 결함은 없었다. 발표 PC에서 기존 실행기를 실행하고 프로젝터 화면 배율, 충전, 8764 포트, 예비 영상 재생을 확인한다. 별도 브라우저 검사나 빌드는 녹화와 겹치지 않게 한다.
- **P1**　시연 중 ‘실내 선호’를 더하면 실제로 바뀐 3번 코스를 펼쳐 비교한다. 혼자 방문, 소음, 이동 시간·교통비의 확인 범위와 기본 이용료를 구분해 설명한다. 첫 코스에 사진이 없는 이유도 짚는다.
- **P2**　사용 권리가 분명한 독서 쉼터 등 실사진을 확보하고 현장 모바일과 실제 이용자의 이해도를 확인한다. 캐릭터 추가, 추천·데이터 고도화와 배포는 수료 이후에 진행한다. 이번에는 시각적 사용성을 직접 확인했으며 사용자 만족도를 측정하지 않았다.

마지막 신규 번호는 **231**, 다음 번호는 **232**다.

## 12차-8

2026-12-17 · **로컬 발표 경로 3/3 통과. 복합 요청 4단계는 보존했고, 실제 장소 후보는 2/4다.** 식당 메뉴와 편의점은 미확정이다. 아래 기록은 격리 DB와 합성 회원으로 얻었다.

### 영상과 로그인

[공식 영상 폴더](../발표자료/시연영상/)에 [12차-6 · 127.25초](../발표자료/시연영상/PnJ-Yuri.mp4), [12차-7 · 130.42초](../발표자료/시연영상/PnJ-Yuri-12-7.mp4), [12차-8 · 130.42초](../발표자료/시연영상/PnJ-Yuri-12-8.mp4)를 보관했다. 원본은 각 회차 검증 폴더에 있다. 014의 `--graduation --film`이 전체 검사를 통과하면 227이 재생과 끝 탐색을 검사하고 영상만 복사한다. [같은 내용 건너뛰기·같은 이름 다른 내용 -v2](../.verification/phase12-8/video-check.json)를 별도 폴더에서 확인했다. 세 원본과 보관본의 SHA-256이 각각 같다. [새 보관본](../.verification/phase12-8/movie-check.json)은 1366×768에서 여섯 지점을 탐색하고 끝까지 재생했다. 기존 폴더의 그림들은 그대로 뒀다.

| PowerShell 명령 | 화면과 API | SQLite 회원·계획 파일 | 다시 시작할 때 |
|---|---|---|---|
| `.\start.ps1` | http://127.0.0.1:5173 의 /api를 http://127.0.0.1:8010/api 로 전달 | `C:\Users\mbc\MBCA\PnJ\data\pnj.sqlite3` | 개발용. 직접 가입, 같은 파일 유지. PNJ_DB_PATH를 따로 지정하면 그 경로 우선 |
| `.\229_present.ps1` | http://127.0.0.1:8764 및 같은 주소 /api | `C:\Users\mbc\MBCA\PnJ\.verification\phase12-6\deploy\presentation.sqlite3` | 고정 발표용. 직접 가입, 같은 파일 유지 |
| `.\229_present.ps1 -Demo` | 위와 같은 주소·포트 | `C:\Users\mbc\MBCA\PnJ\.verification\phase12-6\deploy\rehearsal-<임의 16자리>.sqlite3` | 매번 새 파일에 검사 완료·유리 선택 합성 회원 생성. 이전 파일은 남고 자동 로그인은 없음 |

세 방식은 기본적으로 회원을 공유하지 않는다. **기존 가입 때의 명령으로 실행하고 터미널의 DB 경로를 확인한다.** 229의 `-Build`는 화면 재빌드 옵션이다. 개발·발표 파일 모두 회원·검사·계획 행이 있다. 개인 계정이나 당시 브라우저 상태는 확인하지 않았다. 사용자 DB를 병합·복사해 로그인하거나 계정을 바꾸지 않았다. 발표 DB가 든 deploy 폴더를 지우지 않는다.

[각 2회 기동 검사](../.verification/phase12-8/launch/launch-439730.json)에서 기본 개발 포트는 기존 사용 중이어서 48319→48318로 분리했다. 8764는 두 모드를 번갈아 썼다. 개발·고정 각각 재시작 후 세션과 재로그인 200, 서로의 계정은 401이었다. 같은 IP의 쿠키는 포트로 분리되지 않는다. 7일 세션도 해당 DB에서 검증하므로 일반 창과 시크릿 창을 나눈다. Demo 두 번은 다른 파일을 썼다. 020·229에 실행 안내를 추가했고 020을 호출하는 start.ps1은 그대로다.

### 두 실사용 오류

- **감정 변화**　[전](../.verification/phase12-8/mood/before.json)에는 102가 ‘었는데’를 절 경계로 잘라 117·016이 스트레스를 현재로 읽었다. ‘지금’이 없는 호전을 193이 놓쳐 “스트레스를 느끼고 계시는군요.”가 나왔다. [수정 후](../.verification/phase12-8/mood/after.json)에는 원문에서 앞선 사건·끝난 행동·현재 결과를 구분한다. 기본형은 “스트레스를 받는 일이 있으셨군요. 원영적 사고로 생각을 바꿔 보고 운동도 하면서 기분이 한결 나아졌다니 다행이에요.”로 답했다. 운동 희망과 현재 스트레스는 비었고 224는 경청을 유지했다. 날짜는 필요할 때 한 번 묻는다. 미호전·재악화·친구·희망 4가지와 기본/T/F를 대조했다. [민](../.verification/phase12-8/browser-uk2yvD/1366-min-mood.png) · [유리](../.verification/phase12-8/browser-uk2yvD/1366-yuri-mood.png)
- **동선 손실**　[최초 손실](../.verification/phase12-8/routes/trace.json)은 015의 산책·식사 이후 메뉴·순서를 보존하지 못하고 170이 편의점을 숙소 희망으로 처리한 부분이다. [수정 전 분리 재현](../.verification/phase12-8/routes/before.json)에서 스타일 단독은 073이 호텔 뒤 희망 동사까지 지워 361건 조회 후 0안, 첫 발화 단독은 일반 3안이었다. 객실 희망 뒤에는 171이 외출을 맛집 하나로 줄여 호텔 6곳 중 3안을 냈다. 이때 각 안의 첫날 방문은 호텔 하나, 둘째 날 추가 방문은 없었다. 첨부 화면의 이전 발화는 알 수 없다.
- **실제 자료**　[수정 후](../.verification/phase12-8/routes/final.json) 073→232가 첫날 순서와 메뉴를 분리한다. 자체 MCP에서 일반 장소 333곳 중 산책 39곳에서 장거리 표시 9곳을 제외했고, 식사 32곳은 해당 메뉴 근거 0건, 편의점 등록 0건, 호텔 6곳은 모두 후보였다. 12월 23~24일 첫 안은 용왕산근린공원 → 대패삼겹살 식사 미확정 → 편의점 미확정 → 머큐어 앰배서더 서울 마곡이다. 3안 모두 2/4다. 207은 근거를 표시하고 069는 실제 방문 2곳만 진행 기록에 넣었다. [3회 화면 대조](../.verification/phase12-8/browser-uk2yvD/release.json) 중 ‘같은 순서로’가 붙어 다른 후보 요청을 놓치던 170도 수정했다. 재추천에서 앞선 호텔을 제외했고 [P](../.verification/phase12-8/browser-uk2yvD/1366-yuri-P.png) · [P&J](../.verification/phase12-8/browser-uk2yvD/1366-yuri-PandJ.png) · [J](../.verification/phase12-8/browser-uk2yvD/1366-yuri-J.png) · [재로그인](../.verification/phase12-8/browser-uk2yvD/390-yuri-restored.png) 모두 순서와 미확정 사유가 같았다.
- 호텔만·체크인 먼저·숙박 제외·메뉴 철회·식사만 변경할 때의 확인 질문을 검증했다. 실제 냉면 대체 동의 사례는 3/4, **233의 근거를 갖춘 합성 자료에서만 4/4**였다. 전체 동선 적합도, 거리·비용·운영·객실 이용을 꾸며내지 않았다. 지원 범위는 명시적 연결어와 등록한 유형의 첫날 순서다. 여러 날 분배, 같은 유형 반복, 새로운 메뉴와 모호한 시점은 추가 확인이 필요하다.

### 화면과 회귀

[23번](../.verification/phase12-8/browser-uk2yvD/question-23.png)은 000의 O4-2 한국어만 “나는 새로운 일을 해 보기보다 익숙한 일을 계속하는 게 더 좋다.”로 수정했다. 영어·순서·O4 역채점과 버전은 유지했다. [변경 전 완료한 검사와 초안](../.verification/phase12-8/q23-before.json), [이어쓰기와 새 검사](../.verification/phase12-8/q23-after.json)의 같은 답 12축 점수가 일치했다. 014에서도 23번 응답 저장 후 새로고침을 확인했다.

두 사진은 파일만 있던 상태에서 승인 목록에 등록했다. [양손 엄지척](../.verification/phase12-8/browser-uk2yvD/1366-yuri-saved.png)은 004·069가 새 저장에만 보내는 응답 헤더로 제어한다. [전신 안내](../.verification/phase12-8/browser-qk4reb/1366-09-J.png)는 스타일 변경·재열기 때 왼쪽 한 곳에 표시하고 모바일에서는 생략한다. 민·실패·중복·재조회에 성공 연출이 없었다. [안내 사진 404](../.verification/phase12-8/browser-uk2yvD/guide-missing.png)와 저장 실패는 모사했다. 첫 실패 시험은 캐시 때문에 별도 탭에서 404 응답까지 검증하도록 고쳤다. 예비 녹화에서 머리가 잘려 안내 영역 전체로 스크롤을 맞췄다.

- [최종 재실행](../.verification/phase12-8/browser-CcfrLt/graduation.json)에서 Chromium 1366×768은 최초/재추천 5.131/3.571초, 1920×1080은 3.438/3.508초, 390×844 모사는 3.618/3.348초였다. 모두 3안→3안, 기존 조건 유지·실내 선호 추가·동선 하나 변경, 저장 1회와 복원 일치, 오류 0건이었다. [영상 녹화 회차](../.verification/phase12-8/browser-qk4reb/graduation.json)도 3/3이며 별도 복합 동선 재추천 표현을 최종 보완하기 전의 정상 시연 경로다. 신규 복합 사례는 [별도 화면](../.verification/phase12-8/browser-uk2yvD/1366-yuri-route.png)으로 제공한다.
- [백엔드](../.verification/phase12-8/b8r.txt) 기존 622 + 감정 12 + 동선 22 = 656, [연구](../.verification/phase12-8/r8r.txt) 145, 합계 **801 통과 · 실패 0 · 건너뜀 0**. 백엔드 의존성 경고 3건. 이전 767건과 같은 pytest 명령을 이용했다. ESLint·프로덕션 빌드 통과. 브라우저는 별도다. 014의 [--release](../.verification/phase12-8/release4.txt), [관광·추천·계획·대화](../.verification/phase12-8/travel8.txt), [친구와 표정](../.verification/phase12-8/friends.txt), [소개·동선·표정](../.verification/phase12-8/more8.txt), [한도](../.verification/phase12-8/limits8.txt), [인계](../.verification/phase12-8/handoff8.txt), [219 장소 사진 12묶음](../.verification/phase12-8/places.txt)을 확인했다. FastAPI·LangGraph·자체 MCP는 실제 로컬 실행이며 실기기·실시간 영업·사용자 만족도는 검증하지 않았다.
- [보호 대조](../.verification/phase12-8/integrity.json)에서 회원·검수·발표 DB 6개와 착수 시 일관 백업 6개 무결성·외래 키 통과. 원본 DB 6개, 이전 성공 자료 232개, 이미지 44개 지문 일치. 기존 1,638개 기준 중 1,637개 일치, 000은 23번 문구만 되돌려 계산한 지문이 이전과 일치한다. 실제 파일은 되돌리지 않았다.
- [생성 순서](../FILE_ORDER.md)와 [수업 복습](../STUDY_GUIDE.md#실사용-오류-복습) · 신규 232 동선·233 테스트·234 브라우저. 수정 32개는 000, 004·069·073·117·170·193·207·209·224, 006·007·017·070·074·184·211·212와 Vite 설정, 014·215·219·227·228, 020·229, 관리 문서 5개와 이 보고서다. 삭제 0개. 공식 영상 3개와 격리 검증 산출물은 별도다. 다음 번호는 **235**다.

## 12차-9

### 실제 요청을 다시 이어서 추천하기

2026-12-17에 사용자가 제공한 지시서, 첫 요청과 후속 화면 두 장, JSON 20건을 기준으로 확인했다. **세 번 모두 멈췄던 추천에서 매번 실제 식당과 숙소를 잇는 후보 2개가 나왔다.** 다음 주에 이틀 연속 비 예보가 없다는 근거는 아직 없다. 따라서 이 요청의 결과는 **부분 해결**이다. 장소를 먼저 고를 수 있고 날짜는 미정으로 남는다.

이번부터 사용자가 다시 요청하기 전까지는 일반 앱의 대화·검색·일정·안정성을 우선한다. 발표 준비, 전용 실행기와 계정 작업, 녹화·영상 수집·편집은 중단했다. 이전 파일과 계정은 그대로 두었다. 014의 일반 검사와 227의 녹화 시작을 분리했고, 검증은 모두 녹화 없이 실행했다.

### 세 번 모두 0개가 된 이유

일반 개발 앱과 같은 Vite 프록시 → FastAPI → 073 LangGraph → 062·054 → 자체 053 MCP 순서로 재현했다. 포트와 SQLite는 회차별 격리했다. 합성 계정에서 36문항을 완료하고 서울 여행, 기분 생략, 달력 12/22~24 선택을 동일하게 적용했다. ‘다음 주’의 기준은 시험에서만 서울 시각 2026-12-17로 고정했다. 운영 코드는 현재 한국 시간을 쓴다. 예보는 실제 조회 당시 발표 자료를 사용했다.

| 추적 구간 | 고치기 전 확인한 동작 | 이번 변경 |
|---|---|---|
| 1~2 입력·전송 | 최초 문장이 계속 남고 추가 발화가 0→1→2개로 늘었다. 01 화면의 두 번째 문장은 전송 전 초안이었다. | 235에서 입력 중 요청 수가 늘지 않고 전송마다 한 번씩만 요청하는지 확인했다. |
| 3~5 해석·감정·희망 | 기분 생략은 정상이다. 015의 희망은 음주 하나였고 170 숙박 태그와 232 방문 목록은 비었다. 식사·모텔·객실 활동의 연결이 처음 여기서 빠졌다. | 193·144의 주체와 부정 범위를 거쳐 238이 식사/음주, 숙박/객실 TV를 나눠 누적한다. TV를 별도 방문이나 OTT로 해석하지 않는다. |
| 6~8 날짜·날씨·병합 | 073의 기간 계산은 12/22를 그대로 두고 12/23에 끝냈다. 비 회피와 다음 주 범위가 사라졌다. | 236이 고정일, 유연한 기간, 비 필수·선호·철회를 나누고 073에서 실제 전송한 조건만 병합한다. |
| 9~11 분기·검색 | 232의 추출은 호출됐지만 빈 결과라 순차 편성과 숙박 조회에 진입하지 않았다. 일반 검색은 실행됐다. 일별 음주 후보 6개씩 3일, 2일, 2일을 조회했다. 같은 장소를 일수만큼 중복 집계하지 않는다. | 산책·편의점 등 방문 순서는 232, 식당과 객실의 결합은 238에서 처리한다. 후자는 매 발화에 공개 장소 조건으로 `recommendation_candidates`를 1회 호출했다. |
| 12~14 필터·점수·일정 | 054 `classify_filters`에서 ‘모텔에서’의 ‘모텔’을 알 수 없는 지역으로 잡았다. 7회 모두 `unknown_query=True`였고 062 `rank_results`에서 채점 전에 중단했다. | 장소 종류와 지역을 분리한다. 업종·메뉴·휴무·필수·회피를 검사하고 061의 기존 40/25/20/15 가중치와 개인화를 사용한다. 같은 적합도에서만 거리로 숙소를 고른다. 확인할 수 없는 종합 점수는 만들지 않는다. |
| 15~17 응답·화면·후속 | 3회 모두 `empty`였다. 0건에도 다른 코스를 제안했고 마지막 진행 지시를 새 조건 추가로 분류했다. | 응답에 검색 단계, 요청 항목, 날짜 조합, 원인 코드를 담는다. 0건이면 처음부터 다시 묻거나 다른 코스를 권하지 않고 해당 사유와 수정 방법을 표시한다. 170이 진행 지시와 조건 변경을 분리한다. |

[수정 전 실행 추적](../.verification/phase12-9/before.json) · [잘못 추출된 지역과 필터](../.verification/phase12-9/before-unknown.json) · [수정 후 세 번째 응답의 공개 근거](../.verification/phase12-9/browser-wXBEGf/turn-3.json)

| 실제 전송 순서 | 이전 Chromium 화면 | 수정 후 Chromium 화면 | 실제 조건과 결과 |
|---|---|---|---|
| 고기 먹고 술먹고 모텔에서 티비보고 잠들고싶다 근데 비가 안오는 날만으로 해서 | [고정 3일, 0개와 초안](../.verification/phase12-9/browser-uAkxRc/turn-1.png) | [고정 3일, 2개와 초안](../.verification/phase12-9/browser-wXBEGf/turn-1.png) | 지역 미지정, 식당에서 고기와 음주 → 모텔에서 TV 시청·수면. 비 회피 필수. 12/22~24 유지. |
| 다음주 중 아무때나 비 안오는 날로 해서 1박2일 여행하고싶어 | [12/22~23, 0개](../.verification/phase12-9/browser-uAkxRc/turn-2.png) | [유연한 2일, 2개](../.verification/phase12-9/browser-wXBEGf/turn-2.png) | 기존 활동과 비 필수 유지. 월~일 중 연속 2일을 찾는다. 예보 미확인으로 시작·종료일 모두 미정이다. |
| 여행코스 짜줘 | [추가로 오인, 0개](../.verification/phase12-9/browser-uAkxRc/turn-3.png) | [누적 요청 재실행, 2개](../.verification/phase12-9/browser-wXBEGf/turn-3.png) | `resume`으로 같은 6쌍과 두 코스를 다시 확인했다. 활동과 지역을 되묻지 않는다. |

기존 해석 규칙과 상태 그래프를 보완했다. 연구용 생성 모델·임베딩·학습 자료를 운영 판단에 추가하지 않았다. ‘응, 장소부터 보여 줘’에서 비 필수와 날짜 미정을 유지한 후보 2개, ‘다른 곳으로’에서 직전 장소를 뺀 대안 3개가 나왔다. 대안의 음주 근거가 없는 경우에는 일부만 충족한 것으로 표시한다. 이어서 음주를 빼면 식사·모텔·TV는 남고, 비 조건을 철회하면 날씨 제약만 사라졌다. 미확인인 채로 저장한 첫 코스는 이후 정정과 분리되며 P/P&J/J 변경 및 재로그인 후에도 코스 전체와 J 선택이 일치했다.

[모바일 대화](../.verification/phase12-9/browser-wXBEGf/mobile.png) · [철회 후](../.verification/phase12-9/browser-wXBEGf/withdraw.png) · [저장](../.verification/phase12-9/browser-wXBEGf/saved.png) · [복원](../.verification/phase12-9/browser-wXBEGf/restored.png) · [후속 결과](../.verification/phase12-9/browser-wXBEGf/checks.json)

### 장소 검색과 실제 근거

[한국관광공사 국문 관광정보](https://www.data.go.kr/data/15101578/openapi.do)의 기존 수집본과 이번 공개 조회분을 사용했다. 237이 기존 052를 통해 별도 수집한 성공 응답은 지역 목록 2, 키워드 5, 상세 공통 31, 소개 28, 반복 정보 21로 총 87개다. 이는 해당 수집 산출물의 응답 수이며 사전 탐색을 포함한 전체 API 사용량은 아니다. ‘편의점’ 검색만으로는 0건이라 업종과 체인 목록을 대조했다. 모텔은 숙박 세분류 AC04, 주점은 FD04로 조회했다. 비밀키·대화·장소 사진은 이 캐시에 저장하지 않았다.

행사를 뺀 자체 MCP `kind=place` 응답의 장소 ID 기준이다. 일반 목록 333곳은 그대로 두고, 방문 순서가 있는 요청의 `route=true` 목록 385곳에만 기존 숙박 자료와 공개 근거를 합쳤다. 업종과 활동은 겹칠 수 있다. [자료원과 실제 도구별 집계](../.verification/phase12-9/places/scope.json)

| 찾고 싶은 정보 | 조회 범위 | 제한 |
|---|---|---|
| 일반 음식점 | 실제 조회 가능. 음식점 분류 73, 식사 활동 43 | 식사 근거가 있는 후보부터 검색한다. |
| 고깃집·세부 메뉴 | 일부 가능. 고기 메뉴 17, 대패삼겹살 0 | ‘고기’는 보쌈 등도 포함한다. 구이·세부 메뉴를 임의로 확정하지 않는다. |
| 주류 판매·호프 | 일부 가능. 음주 활동 10, 주점 4, 고기 메뉴와 음주를 함께 뒷받침하는 곳 2 | 모든 음식점이 술을 판매한다고 가정하지 않는다. 주종과 당일 재고는 모른다. |
| 편의점·생활시설 | 편의점 17곳 조회. 생활시설 전반은 자료 부족 | 영업 중인 서울 전 매장이나 24시간 영업을 보장하지 않는다. |
| 호텔·모텔 | 호텔 6, 모텔 분류 21 중 기존 호텔 주소와 충돌하는 3곳 제외 후 18 | 숙소 종류를 바꾸지 않는다. 빈방·가격·예약 연동은 없다. |
| 객실 TV·OTT·부대시설 | TV 표기 모텔 9, 호텔 1. 기존 호텔 전용 OTT 안내 4 | 객실별 재확인이 필요하다. TV로 OTT나 개인 계정 사용 가능 여부를 추정하지 않는다. |
| 날짜별 날씨 | 기상청 API를 083에서 직접 조회한다. 관광 MCP와 분리했다. | 시간별 예보 범위 밖은 중기 전망까지 확인해도 조건 충족으로 표시하지 않는다. |

첫 요청의 식사 43곳 중 메뉴 근거 부족 26곳, 휴무 1곳을 뺀 16곳 중 음주까지 함께 확인한 곳이 2곳이었다. 날짜 미정으로 바뀐 후 두 요청에서는 휴무 판정 전 17곳 중 2곳이었다. 세 번 모두 숙박 24곳에서 종류가 다른 호텔 6곳을 빼고 모텔 18곳 중 TV 근거가 있는 9곳을 우선했다. 같은 식당을 반복해 3개로 채우지 않았다.

| 실제 순서와 관광공사 ID | 첫 방문 근거 | 둘째 방문 근거 |
|---|---|---|
| 산울림1992 → 브라운스위트 신촌센트럴 (`3044074 → 3023167`) | 간장보쌈과 주점 분류 | 모텔 분류, 스탠다드 더블 등 일부 객실 TV 명시 |
| 새마을포차 방이본점 → 잠실 상주호텔 (`4161903 → 2541308`) | 한우육회물회 등과 주점 분류 | 상호에 호텔이 있으나 원천 분류는 AC040100 모텔이다. 디럭스 등 일부 객실에 TV가 명시되어 있다. |

각 코스의 장소 관련 희망 4개 중 4개에 공개 근거가 있다. 비 조건까지 하나로 세면 4/5다. 특정 객실 예약, 메뉴 판매 당일 확인, 이동 시간·비용과 모든 영업시간은 별도다. 첫날 식당과 숙소를 방문하고 객실 활동과 다음 날 퇴실은 동일 숙소에 기록한다. 객실에서 잠자거나 TV를 본다는 이유로 별도 장소를 만들지 않는다.

기존 12차-8의 순차 여행은 **2/4 → 3/4**다. 산책(`kto:1116877`) → 대패삼겹살 식사(근거 미확인) → 편의점(`kto:4025538`) → 호텔(`stay:mercure-magok`) 순서를 유지했다. [실제 요청 화면](../.verification/phase12-9/browser-jQsilL/1366-yuri-route.png) · [모바일](../.verification/phase12-9/browser-jQsilL/390-yuri-route.png)

### 비 조건과 날짜를 결정하는 기준

[기상청 단기예보](https://www.data.go.kr/data/15084084/openapi.do) 12/17 17시 발표와 [중기육상예보](https://www.data.go.kr/data/15059468/openapi.do) 18시 발표를 실제로 조회했다. 단기예보에서는 코스별 방문 구 대표 격자의 각 날짜 00~23시 강수형태(PTY)를 본다. 한 시점이라도 비·비/눈·소나기면 그날을 제외한다. 24개 서로 다른 시점이 모두 강수 없음일 때만 종일 비 예보 없음으로 판정한다. 눈만 있거나 일부만 있으면 보수적으로 미확인이다. 강수확률(POP)이나 하늘 상태로 강수형태를 대체하지 않는다.

- 12/21~22, 22~23, 23~24, 24~25, 25~26, 26~27 모두 미확인이다. 마포구와 송파구에서 21일은 각 8시점뿐이고 22~27일은 수도권 중기 전망만 있었다. 확정 가능한 구간 0/6, 비로 탈락이 확인된 구간 0/6, 미확인 6/6이다. [6쌍과 예보 근거 화면](../.verification/phase12-9/browser-wXBEGf/forecasts.png)
- 별도 새 여행의 **12/18~19**는 두 구에서 이틀치 각 24시점, 합계 96시점이 모두 강수 없음이었다. 두 코스 모두 해당 기간에 비 예보가 없다고 안내했다. 실제 날씨 보장은 아니다. [단기예보 적용 화면](../.verification/phase12-9/browser-wXBEGf/short-range.png)
- 기간 내 가능한 구간을 찾으면 날짜별 휴무와 변경된 방문 구를 다시 검사한다. 모두 비 예보인 필수 요청은 0개와 기간 확대 안내, 선호 요청은 비 소식과 함께 대안, 철회 요청은 날씨 제약 해제다. 정보 부족과 조회 장애는 날짜를 임의 지정하지 않고 장소 후보를 남긴다. 초기 네트워크 차단에서도 두 후보를 유지했고, 통신 복구 후 위 실제 출처로 재검사했다.
- 073의 `unrecognized`, `place_shortage`, `partial`, `forecast_unavailable`, `forecast_error`, `no_dry_dates`, `place_error` 등으로 원인을 나눈다. 날짜 충돌·확인 질문과 실행 요청도 구분한다. 날씨를 검사하지 않은 추가 후보에 충족 표시를 하지 않는다.

### 자연어 20건과 별도 표현

[제공 자료](../PnJ_12_9/pnj_natural_language_cases.json)의 행동 기대값은 239에서 실제 그래프와 날짜·후보 대역으로 검증했다. 실제 자료 검사는 같은 사례의 최종 요청에 073 `recommend`와 실제 053·083을 사용했다. 최종 조건이 같은 사례는 응답을 재사용했다. 아래 표의 실제 수는 각 사례별 후보 수이고 같은 장소가 다른 행에 다시 나올 수 있다. 원본 20건과 초기 확장 6건을 합해 중복을 제거한 실제 요청은 21개였다. 이 비교에서는 성향을 비워 두고 실제 로그인·성향 검증은 브라우저에서 따로 했다. [실제 응답별 방문 ID·조건 근거](../.verification/phase12-9/actual-endpoints.json)

| PNJ09 | 대역을 사용한 행동 검증 (20건 모두 통과) | 실제 자료의 최종 결과 |
|---|---|---|
| 01 | 첫 입력만 반영하고 초안 제외 | 2개, 3일 고정, 날씨 미확인 |
| 02 | 고정일 0건에서 다음 주 유효한 이틀 탐색 | 2개, 6쌍 미확인 |
| 03 | 0건 후 코스 진행 지시로 복구 | 2개, 같은 조건 |
| 04 | 하루씩만 비가 없으면 연속 이틀 불성립 | 2개, 실제 예보는 미확인 |
| 05 | 둘째 날 누락을 맑음으로 처리하지 않음 | 2개, 미확인 |
| 06 | 전체 예보 부족에서도 장소 유지 | 2개, 미확인 |
| 07 | 예보 장애와 복구 후 날짜 재결정 | 2개, 실제 기간 자료 부족 |
| 08 | 비 조건만 철회 | 1개, 기존 활동과 2일 유지 |
| 09 | 비 없는 날을 선호한 경우 비가 와도 대안 허용 | 모텔 3개, 선호·미확인 |
| 10 | 바꿔 말한 식사·음주·모텔·TV | 2개, 미확인 |
| 11 | 음주 제외 | 식사·모텔·TV 3개, 미확인 |
| 12 | 모텔을 호텔로 정정하고 TV 필수 유지 | 1개, 호텔과 TV 명시, 날씨 미확인 |
| 13 | 타인과 본인의 희망 분리 | 비음주 3개, 새 비 조건 없음 |
| 14 | 객실 TV 근거가 없을 때 확인 필요 | 실제로는 TV 표기 후보 2개, 날씨 미확인 |
| 15 | 모텔이 없는 자료에서 호텔로 자동 대체 금지 | 실제로는 모텔 후보 2개, 날씨 미확인 |
| 16 | 장소 먼저 보기에 동의해도 비 제약 보존 | 2개, 미확인 |
| 17 | 새 대화의 당일 미술관 요청에 이전 조건 없음 | 3개, 첫 방문 상상톡톡 미술관 |
| 18 | 이전 요청 없이 진행만 지시하면 활동 확인 | 0개, 목적지 입력 없이 한 번 되묻기 |
| 19 | 근거가 있는 대역에서 순서대로 4/4 | 3개, 각 요청 중 첫 코스 3/4 |
| 20 | 제한된 대역에서 2/4와 미확인 두 단계 유지 | 3개, 첫 코스 3/4 |

- **이해와 장소 연결**. 제공 자료에서 최종 의미·진행 방향 20/20(100%). 장소 요청 19/19(100%)에 실제 장소가 한 곳 이상 있다. 이력 없는 18번은 검색 대상에서 뺐다. 첫 코스의 장소·활동 근거 전체 일치는 17/19(89.5%), 부분 일치 2/19다. 활동별 합계는 66/68(97.1%)이다. 17번은 당일 미술관 방문 1건으로 셌다. 비용·개별 객실 재고 등은 분모에 없다.
- **날씨까지 포함한 보수적 집계**. 비 조건이 남은 14건 모두 예보 불충분이다. 이들까지 미충족으로 유보하면 장소 근거가 모두 있고 남은 날씨 문제가 없는 요청은 08·13·17의 3/19(15.8%)다. 이 셋에는 비 필수 조건이 없다. 별도 단기예보 성공을 이 분자에 더하지 않았다.
- **추가 표현**. 먼저 고정한 6건은 [처음](../.verification/phase12-9/holdout-result.json) 3/6이었다. ‘구이집’과 고기의 구별, ‘비만 안…’, ‘비 오는 날도 상관없어’ 범위를 수정해 [회귀](../.verification/phase12-9/holdout-retest.json) 6/6이 됐다. 구이집은 실제 음주 근거가 부족해 2/3이었다. 이후 구현을 바꾸지 않고 [별도 합성 6건](../.verification/phase12-9/fresh.json)을 [실제 MCP로 검사](../.verification/phase12-9/fresh-results.json)했다. 어순, 철자, 술 제외, 숙소 정정, 선호와 철회를 포함해 식사·음주·숙소·TV·비 조건 5항목의 조합이 6/6 일치했다. 첫 코스의 장소 근거도 6/6이다. 이 검사는 예보 호출을 껐고 날짜와 날씨 충족률을 평가하지 않았다. 두 묶음 모두 개발용이며 독립적인 사람 만족도나 모든 자유 발화에 대한 정확도는 아니다.

### 실행 기록과 보호 확인

| 재실행 범위 | 통과 | 실패 | 미실행·건너뜀 | 판정 경계 |
|---|---:|---:|---:|---|
| 기존 백엔드 + 연구 | 656 + 145 | 0 | 0 | 합계 801. 기존 모의·로컬 검사 포함 |
| 088 신규 29 + 239 신규 32 | 61 | 0 | 0 | 제공 20건은 32건 안에 포함. 날짜·통신 오류·메뉴·기간·철회 등 통제된 조건 |
| 실제 앱 원 발화 3단계 | 3 | 0 | 0 | 실제 API·MCP, 조건 유지와 후보 표시 기준. 비 없는 날짜 확정은 별도 |
| 실제 앱 234의 PC·모바일 회귀 | 3 | 0 | 0 | 감정 호전, 순차 요청, 정정, 저장·복원. 오류 주입·누락 사진은 모사 |
| 일반 기능 통합 실행 | 1 | 0 | 0 | 가입·세션·타인 접근 차단·성향·관광·추천·P/P&J/J·저장·재로그인. 503은 모사 |
| ESLint와 프로덕션 빌드 | 2 | 0 | 0 | npm run lint, npm run build |

- [백엔드](../.verification/phase12-9/bfinal.txt) 717건, [연구](../.verification/phase12-9/rfinal.txt) 145건, **총 862건**. 브라우저와 사례별 재집계는 여기에 더하지 않았다. 백엔드에서 Starlette·Authlib 지원 종료 예고와 Python 3.14의 Pydantic v1 호환 경고 3건이 있다. [린트](../.verification/phase12-9/lint3.txt) · [빌드](../.verification/phase12-9/build3.txt)
- Chromium 159, 1366×900 및 390×844 모바일 모사. [실제 예보 포함](../.verification/phase12-9/real-final.txt) · [234](../.verification/phase12-9/existing.txt) · [기존 통합](../.verification/phase12-9/legacy2.txt). 실물 휴대폰·실사용 계정·실제 예약·외부 사진 서버 품질·장기 예보 정확도는 검사하지 않았다.
- 검증 중 모의 입력에 없는 비 조건을 기대한 오류와 기존 호텔 목록을 한 행으로 축소한 대역 문제를 고쳤다. 모바일에서 긴 결과 제목이 한 글자씩 줄바꿈되는 현상을 수정했다. 0건 상태의 날짜·스타일 편집 버튼도 복원했다. 234의 친구 선택 상태가 다음 검사 전제와 충돌해 각 흐름은 독립 DB에서 재실행했다.
- 아래 명령은 프로젝트 루트 기준이다. 실제 통신이 필요한 검사에서만 `--weather`를 명시한다. 외부 호출 자격은 기존 서버 설정을 사용한다.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short
Set-Location frontend
$env:PNJ_CHECK_APP = '1'
node tests/014_flow.mjs --natural --weather
node tests/014_flow.mjs --release
node tests/014_flow.mjs --tourism --recommendations --courses --chat
npm run lint
npm run build
```

### 변경 파일과 다음 작업

- **신규 5개**. 프런트 검사 235는 원 발화와 초안·추가 전송·저장 검증, 서버 236은 달력과 날씨, 237은 공개 장소 자료 보강, 238은 결합 활동과 실제 코스 조립, 테스트 239는 제공 사례와 반례를 맡는다. [파일 목록](../FILE_ORDER.md) · [실제 수업 참고 위치와 복습 순서](../STUDY_GUIDE.md)
- **수정 18개**. 서버 053은 순차 요청의 장소 목록, 073은 턴·날짜·재검사, 083은 기상청 예보, 170은 대화 명령, 207은 조건별 근거, 232는 순서·메뉴·편의점 연결을 처리한다. 화면 070·074·184는 일정·저장 근거, 미확인과 추가 요청, 작은 화면 배치를 담당한다. 검증 014·227·088은 격리 실행·녹화 분리·예보 검사를 담당한다. AGENTS, README, FILE_ORDER, STUDY_GUIDE, IMPLEMENTATION_STATUS와 이 문서를 갱신했다.
- **삭제 0개**. 마지막 번호 239, 다음 **240**. 실행 시 생성되는 공개 근거 캐시, 빌드 결과와 `.verification/phase12-9/`의 격리 DB·화면·검사 로그는 위 소스 집계에서 제외했다.
- [보호 대조](../.verification/phase12-9/integrity.json). 이번 시작 시점의 회원·검수 및 기존 별도 DB 6개가 같은 지문으로 유지됐으며 읽기 전용 SQLite 무결성과 외래키 검사를 통과했다. 원본 이미지 46개와 작업자료 4개도 동일했다. 11차의 보호 목록 1,638개 중 1,637개 일치, 기존 차이 1개는 12차-8에서 23번 문구가 바뀐 000 설문이다. 이 파일도 이번 시작 지문과 같다. 외부 말뭉치 전체를 재검사하거나 원본을 재처리하지 않았다.

**다른 PC에서 재현할 때**는 [일반 앱 실행](../README.md)의 공개 자료 갱신 절차를 확인한다. `data/cache/tourism/route-places.json`은 이 PC에서 실제 사용한 로컬 캐시다. 이 파일이 없어도 기존 서비스는 실행되지만 추가 모텔·편의점과 메뉴 범위는 줄어든다. 다시 수집하려면 기존 관광공사 조회 권한과 잔여 한도가 필요하다. 날씨는 서버의 `KMA_WEATHER_KEY`와 단기·중기 조회 권한, 통신이 필요하다. 예보가 공개되는 시점에 같은 요청을 다시 확인하면 된다.

**남은 한계**. 제안된 상위 후보를 대상으로 방문일과 예보를 다시 검사하므로 서울 전 업소·모든 조합에서 불가능하다는 판정은 할 수 없다. 임의의 복잡한 다일차 순서, 객실 지정·가격·실시간 영업과 동선은 추가 확인이 필요하다. 서울 행사 자료에는 세부 메뉴와 객실 재고가 없다. 생활권 점포는 지역 검색 API의 사용권·저장 조건·무료 한도를 먼저 확인하고, 세부 메뉴는 업소가 제공한 메뉴 자료, 숙박 재고는 시설별 예약 자료를 연결해야 한다. 네이버·카카오 추가 호출이나 신규 가입·결제는 진행하지 않았다. 다음 작업은 조건 단위의 미확인 사유와 사실 근거를 우선 보완한다.


## 12차-10

### 지쳤지만 이번에는 신나게 놀고 싶은 여행

2026-12-18 실사용 검수. **첫 두 날이 비어 있던 원인은 서버의 코스 구성과 근거 표시였다.** 12월 24~26일 재현에서 저장하기 전 API가 이미 0·0·1곳을 보냈다. 수정 후에는 3안 모두 4·4·2곳이며 첫날에 원했던 밤 활동을 하고, 둘째 날은 11시 30분부터, 마지막 날은 점심까지 이어진다. 아래 시간은 가능한 일정의 제안이다. 예약 완료, 특별 영업, 교통편, 혼잡 수준까지 확정된 여행으로 볼 수 없다.

- 사용자가 첨부한 두 화면과 동일 발화·기간·순서를 240으로 재현했다. 격리 가입·검사로 만든 회원이므로 실제 회원과 순위가 다를 수 있다. 수정 전 세 안은 TELLER·NB2·글램 한 곳씩만 마지막 날에 남았다. 첨부 저장본은 NB2, 자체 재현에서 저장한 1위는 TELLER였다. [이전 응답과 복원](../.verification/phase12-10/browser-Dt2wK2/1366-result.json)과 [현재 응답·변경·복원](../.verification/phase12-10/browser-074cW3/1366-result.json)을 비교했다.
- 074가 기분과 날짜, 스타일을 보냈고 073은 음주·춤을 인식했다. 117·193·209는 완료한 일과 지금 원하는 활동을 충분히 연결하지 못해 피로와 힘든 마음만 나열했다. 새 답변은 “큰 프로젝트를 마치셨네요! 고생 많으셨어요. 많이 지치셨지만 신나게 즐기고 싶으시군요. 이동에 힘을 덜 쓰고 즐길 수 있는 코스를 같이 찾아봐요.”였다. 현재 발화의 사실과 희망을 조합한다. 업무 해방감·자기 보상·성취감의 정도, 정신적·육체적 피로의 구분은 본인이 명시하지 않아 단정하지 않는다.
- 170의 여행 목적에 완료한 일, 피로, 지금 원하는 속도, 분위기, 비용, 어울림, 한 곳에 머무를지를 구분해 073이 이어 받는다. 144·117·193에서 과거·평소와 현재, 동행인, 대조와 국소 부정을 분리한다. 이번에 활동을 원하면 피로는 거리와 휴식 제안에 쓴다. 쉬기 싫다는 표현 하나로 클럽을 선택하지 않는다. 명시적 예산 상한과 접근성·회피는 개인화 점수로 상쇄하지 않는다. 외모·성별·만남은 추천 기준으로 저장하지 않는다.
- 종전에는 ‘밤 늦게’의 띄어쓰기와 숙소 희망 문맥을 충분히 묶지 못했다. 073의 단일 경험 배치가 남은 날에 빈 항목을 넣고 090의 동점 비교에서 빈 항목이 앞서는 조합이 살아남았다. 121은 근처 숙소 희망만 남겼고 207은 빈 날도 요청을 반영한 자유 시간으로 취급했다. 과거에 허용한 단일 경험의 빈 날 정책과 야간 경계의 빈틈이 겹쳤다. 069 저장·재조회와 070 화면에서 장소가 사라진 증거는 없었다.
- 073의 LangGraph에서 날짜별 조건을 합친 뒤 068·062·061로 핵심 장소를 선정한다. 090은 동점에서 앞선 날짜를 우선하고 121은 숙박 1박과 여행 길이를 분리한다. 일회성 야간 활동은 숙박이 가능한 이른 날부터 찾는다. 241은 053·054의 공개 후보를 다시 받아 067 휴무·회피·입장·예산 검사를 적용한다. 식당·호텔에는 핵심 방문의 춤과 음주를 요구하지 않는다. 날짜별 잔여 예산, 기간 전체 예산과 이미 담긴 ID를 대조한다.
- 241은 같은 구의 후보, 거리 범위 내 인접지, 다른 적합 활동과 앞 경로에 연결 가능한 대안을 검토한다. 거리는 좌표 기준이며 숙소 2km, 피로·휴식 3km, 일반 5km 범위를 쓴다. 좌표가 없으면 같은 구까지만 검토하고 거리로 소개하지 않는다. 숙소는 좌표가 필요하다. 식사와 체험은 일정 사이 여유를 둔 제안이며 실제 이동 소요시간은 미산출이다. 사용자 지정 도착 이후 45분, 출발 전 60분을 기본 여유로 두고 자정 이후 종료와 다음 날 출발을 대조한다. 자정 이후 운전을 추천하지 않는다.
- 207·070·074는 요청한 자유일, 제안한 휴식, 후보 미편성, 영업·이동 미확인, 결정이 필요한 숙박, 실제 방문을 구분한다. 예전 저장본에서 자유일 요청이 입증되지 않으면 화면에서 미정으로 읽는다. 원본을 고치지 않는다. 하루 중 일부만 비워 달라는 요청은 일차 전체를 지우기 전에 확인한다. 4~7일은 조합 탐색을 회당 상위 6,000개로 제한하므로 전수 최적화는 보장하지 않는다.

### 12월 24~26일 실제 결과

같은 프로필에서 세 안의 핵심 적합도는 모두 56.94%였다. 점수는 40/25/20/15의 기존 핵심 장소 기준이다. 시간과 식당까지 완벽히 맞을 확률로 해석하지 않는다. 세 안 모두 첫날의 핵심은 같고 숙소, 식사, 둘째 날의 경험이 다르다. 사진·아바타·말투는 점수 입력에 넣지 않았다.

|안과 주제|24일 숙소 후보 · NB2 직선거리|첫날 저녁|25일 오후|마지막 점심|
|---|---|---|---|---|
|1 · 프로젝트를 마치고, 음악과 춤 · 참여형 체험|나인브릭호텔 · 0.34km|강강술래 홍대점|내맘대로폰케이스 홍대점|라멘트럭 상수본점|
|2 · 프로젝트를 마치고, 음악과 춤 · 쇼핑|라이즈오토그래프컬렉션 · 0.36km|산띠|아더에러 홍대 스페이스|테이스티버거|
|3 · 프로젝트를 마치고, 음악과 춤 · 카페에서 여유|머큐어 앰배서더 서울 홍대 · 0.44km|산띠|비하인드(B-hind)|강강술래 홍대점|

**1안에서 실제 제안한 순서와 이유**

|날짜|제안 시각|장소|이유|직전 장소와 거리|
|---|---|---|---|---|
|12-24|16:00~16:30|나인브릭호텔|늦은 밤에 처음 입실하는 부담을 줄이도록 외출 전에 들르는 안이에요.|첫 방문|
|12-24|18:00~19:00|강강술래 홍대점|숙소에 들른 뒤 밤 활동을 시작하기 전에 식사할 수 있도록 넣었어요.|0.16km|
|12-24|19:45~20:30|홍대 벽화거리|저녁에 가볍게 걸을 수 있게 짧은 산책을 제안해요.|0.36km|
|12-24|22:00~익일 00:20|홍대 클럽 NB2|춤과 음주를 한 곳에서 즐길 수 있는 곳이에요.|0.12km|
|12-25|11:30~12:30|테이스티버거|전날 늦게까지 즐긴 만큼 아침을 서두르지 않아도 되도록 짰어요.|첫 방문|
|12-25|13:30~14:55|내맘대로폰케이스 홍대점|직접 해보는 활동으로 낮에도 즐길 거리를 넣었어요.|0.35km|
|12-25|18:00~19:00|하하&김종국의 401정육식당|앞서 들른 곳에서 멀리 벗어나지 않고 저녁을 먹는 안이에요.|0.16km|
|12-25|19:45~20:30|상수동 카페거리|저녁에 가볍게 걸을 수 있게 짧은 산책을 제안해요.|0.28km|
|12-26|10:00~10:35|망원한강공원|마지막 날에는 짧게 들를 수 있도록 시간을 적게 잡았어요.|첫 방문|
|12-26|12:15~13:10|라멘트럭 상수본점|떠나기 전에 식사할 시간을 따로 남겼어요.|2km|

- 24일 외출 전 나인브릭호텔 체크인 제안은 공개 입실 15시, 퇴실 12시를 참고했다. NB2에서 직선 약 340m다. 25일 0시 20분에 활동이 끝나도 숙박 기준일은 24일이다. 심야 복귀는 같은 객실이라 방문으로 다시 세지 않는다. 25일 밤은 별도 숙소가 있는지 묻는다. 빈방·요금·예약·재입실은 미확인이다.
- 25일 브런치 뒤 체험과 저녁 사이에는 쉬어 가기를 제안한다. 26일은 가벼운 산책과 점심으로 마친다. 혼잡·한산함과 동행 가능성을 보장하지 않는다. 크리스마스이브·성탄절의 특별 운영, 입장 연령·신분증·복장과 귀가 교통은 방문 전에 확인해야 한다.

### 다일 공개 후보

[원본 집계와 도구 응답](../.verification/phase12-10/catalog/evidence.json) · [한국관광공사 TourAPI](https://www.data.go.kr/data/15101578/openapi.do) · [서울관광재단의 NB2 안내](https://english.visitseoul.net/MapoArea/Club-NB-E/ENP011191)

|자료 범위|전체|일반 장소|행사|기본 목록과 ID 중복|설명|
|---|---:|---:|---:|---:|---|
|기본 목록|3306|—|—|3306|고유 기본 ID|
|기본 검색|305|—|—|—|일반 검색 도구의 목록|
|일반 추천|361|333|28|329|핵심 점수와 직접·관련 활동|
|순차 방문|413|385|28|336|식사·숙박 등 기존 보완|
|다일 공개 자료|442|414|28|353|주변 보조 방문용 추가 근거|

- 기본 목록의 주소 문자열은 2,612개다. 주소 하나에 다른 업소가 있을 수 있어 일괄로 합치지 않았다. 다일 후보의 동일 주소군 24개, 동일 이름과 주소가 모두 같은 군 0개다. 기본 목록의 2,953개 ID는 다일 목록과 일치하지 않는다. 상세 근거 부족이나 분류 차이가 있으므로 전부 실제 방문이 불가능하다는 뜻으로 해석할 수 없다.
- 다일 일반 장소 414개 중 세부정보 390, 활동 근거 414, 좌표 404, 영업 안내 354, 정형 시간표 15, 휴무 안내 305, 비용 근거 68, 24일 시간대 자료 114개다. 업종은 관광지 97, 음식점 83, 문화시설 79, 쇼핑 61, 호텔 11, 모텔 18 등이다. 복수 활동 기준으로 식사 53, 카페 40, 산책 43, 휴식 44, 체험 27, 쇼핑 55, 전시 51, 야간 5, 자유 댄스 2, 음주 10, 음주 없는 활동 6, 숙박 29개다. 태그 또는 영업 안내가 있어도 지정 시간의 방문은 별도로 판단한다.
- 서울 25개 구별 일반 장소 수는 다음과 같다. 각 구별 업종·시간대·활동 분포는 위 JSON의 `후보.daily.구별`에 있다.

종로구 28 · 중구 32 · 용산구 19 · 성동구 13 · 광진구 13 · 동대문구 13 · 중랑구 12 · 성북구 12 · 강북구 12 · 도봉구 12 · 노원구 12 · 은평구 12 · 서대문구 15 · 마포구 48 · 양천구 11 · 강서구 16 · 구로구 14 · 금천구 13 · 영등포구 16 · 동작구 11 · 관악구 16 · 서초구 15 · 강남구 16 · 송파구 18 · 강동구 15

**공개 데이터 보완과 한계**

1. 053·054에서 search_places, search_events, seoul_hotels, recommendation_candidates를 실제로 8회 점검했다. 상세 호출과 별개로 240에서 course_neighborhoods도 실제 호출했다. 기존 주변 조회는 두 묶음 모두 0이었다. 기존 NB2는 위치 대조용 좌표가 없었고 169의 호텔 6곳에는 마포구가 없었다.
2. 서울관광재단 국문·영문 안내의 지점 식별자, 상호, 주소를 대조해 좌표를 연결했다. 237에서 기존 TourAPI 설정으로 공개 장소를 조회했다. 저장한 수집 기록은 위치 기반 5회, 상세 소개 34회, 공통 상세 12회다. 후보 30건 중 29건의 추가 근거를 확보했다. 마포구 일반 장소 19→48개. 수집 중 탐색 호출은 이 51회에 포함하지 않았다. 다른 지역에 같은 밀도로 자료가 있다는 뜻은 아니다.
3. 보완본은 로컬 `data/cache/tourism/daily-places.json` 한 개다. 기존 목록과 별도로 053의 daily 요청에서만 합친다. 서비스는 사용자의 대화·감정·회원 정보를 외부에 보내지 않는다. 이 파일이 없는 환경에서는 기본 자료로 동작하지만 같은 10곳은 보장하지 않는다. 다른 환경에서도 동일 자료를 쓰려면 이 캐시를 유지한다. 다시 수집할 때만 기존 관광공사 키가 있는 로컬에서 아래 명령을 사용한다. 갱신 시각에 따라 후보가 달라질 수 있다.

```powershell
.\.venv\Scripts\python.exe -m backend._237_route_places collect-daily --guide 'https://korean.visitseoul.net/restaurants/%ED%81%B4%EB%9F%BD-NB-K/KOP011191'
```

4. 검수 요청의 첫날 조회는 활동 태그 9개 후보, 전체 361개 후보였다. 응답의 주된 제외 원인은 참여 방식 불일치 337, 날짜·휴무 불일치 17, 활동·성향·현재 상황 연결 근거 부족 2개다. 회차가 다른 날인 TELLER와 자유 춤의 근거가 부족한 대안은 같은 수준으로 인정하지 않았다. NB2는 목요일 정규 운영이 22시부터 익일 6시다. 실제 연말 운영·입장은 별도 확인이다.
5. 보조 조회는 일반 장소 414개를 한 번 받아 안별로 재사용했다. 탈락 내역은 이동 범위 700회, 시간대 충돌 129회, 달력·지역·필수·회피·입장 5회였다. 이 값은 시간대와 역할별 비교 횟수로 고유 장소 수와 다르다. 사용자의 ‘사람이 많은 곳을 피하기’에 혼잡 정보를 입증하지 못한 경우가 많다. 보수적인 필터 때문에 결과가 줄어드는 사례로 남겨 두고, 실제 시간대별 유동인구와 혼잡 이력을 보완할 필요가 있다.

### 여행 친구와 장소 사진

[전수 목록·치수·알파·투명 경계·SHA-256](../.verification/phase12-10/assets/usage.json) · [썸네일 1](../.verification/phase12-10/assets/sheet-1.png) · [2](../.verification/phase12-10/assets/sheet-2.png) · [3](../.verification/phase12-10/assets/sheet-3.png)

- Avatar와 하위 폴더의 29개 이미지를 모두 디코딩하고 그림 모음으로 확인했다. 유리 15장 중 11장, 민 4장 중 2장, 미아 5장 중 2장, 준 2장 모두 서비스에 등록했다. 나머지 3장은 단체·기획 자료다. 29장 중 완전 투명 픽셀이 있는 파일은 25장이다. 전체 등록 17, 제작자 비교 1, 미사용 11이다. 아래 목록에서 ‘사용’은 등록과 역할을 뜻한다. 모든 화면에서 매번 로딩하지 않는다.
- 사용자 첨부 두 장은 대화와 저장 화면이었다. 별도 캐리어 첨부와 바이트 비교할 수 없어 로컬에서 캐리어와 뒤돌아보는 손짓을 확인한 `Yuri_letsgo_1.webp`를 썼다. 출발 전 계획의 여행 기록 옆에 배치했다. 상세 안내는 왼쪽에서 오른쪽 정보를 가리키도록 조정했다. 일정 수정 후보는 새로 저장할 때만 성공으로 표시한다. 스타일 전환과 미리보기만으로 저장 축하를 띄우지 않는다.
- 211의 역할명과 승인 파일, 212의 같은 인물 안에서 대체 처리, 222·224의 실제 응답·조회 단서를 사용한다. 힘든 상황은 차분한 공감·경청, 현재 본인이 명시한 기쁜 소식은 밝은 얼굴, 뜻밖의 기쁨은 놀람이다. 과거·타인·혼합·불명확한 감정과 단순 호전에서는 놀람을 피한다. 추천 준비 때 공통 장소 그림을 제거하고 선택한 친구를 표시한다. 52px 대화 프로필을 유지한다. 전용 자산이 없는 인물은 같은 사람 정면을 쓰거나 장식만 생략한다.
- 기획·과거 원본 폴더는 서비스에 공개하지 않았다. 신규 이미지 제작, 원본 변형과 재압축, 영상·발표 관련 작업은 하지 않았다.

|번호|파일|원본 크기|실제 투명 픽셀|구분|육안 확인과 용도|
|---:|---|---|---|---|---|
|1|`Jun_1.png`|1254×1254|있음|사용|흰 셔츠, 정면 미소 · 프로필·인사·대화·조회 준비·일정 안내·저장 성공|
|2|`Jun_전신.webp`|1365×2048|있음|사용|흰 셔츠, 주머니에 한 손 · 선택창 전신|
|3|`Mia_1.png`|1254×1254|있음|사용|푸른 드레스, 정면 미소 · 프로필·인사·대화·조회 준비·일정 안내·저장 성공|
|4|`Mia_전신.png`|1024×1536|있음|보관|재킷 없는 전신 · 12차-3에서 검은 재킷 전신 선택|
|5|`Mia_전신1.png`|1024×1536|있음|사용|검은 재킷과 푸른 드레스 · 선택창 전신|
|6|`Min_1.png`|1254×1254|있음|사용|검은 재킷, 차분한 정면 · 프로필·인사·대화·조회 준비·일정 안내·저장 성공|
|7|`Min_전신.png`|1536×2304|있음|보관|청바지, 양손을 내린 전신 · 12차-3에서 손인사 전신 선택|
|8|`Min_전신1.webp`|1365×2048|있음|사용|청바지, 한 손 인사 · 선택창 전신|
|9|`Yuri_1.png`|1254×1254|있음|사용|정면 웃음 · 프로필·환영·기쁜 소식|
|10|`Yuri_ask_1.png`|1312×1312|있음|사용|고개를 기울여 웃음 · 차분한 공감 상황 이외의 추가 질문|
|11|`Yuri_chat_1.png`|1254×1254|있음|사용|입을 다문 미소 · 경청과 일반 대기, 전용 표정 실패 시 대체|
|12|`Yuri_empathy_A_1.png`|1254×1254|있음|사용|진지하고 차분한 정면 · 지지 응답|
|13|`Yuri_empathy_B_1.png`|1254×1254|있음|비교|손을 내민 위로 · 직접 위로 요청과 실제 위로 응답을 함께 보장하는 신호가 없어 제작자 비교 전용|
|14|`Yuri_guide_right_1.webp`|1152×2048|있음|사용|왼쪽 전신이 오른쪽에 손을 펼침 · 계획 스타일 버튼과 안내, 휴대폰에서는 설명 쪽|
|15|`Yuri_letsgo_1.webp`|1365×2048|있음|사용|캐리어를 끌며 왼쪽으로 돌아보는 인사 · 여행 예정 계획의 방문 기록 옆|
|16|`Yuri_present_1.webp`|1254×1254|있음|사용|상반신 두 손바닥을 위로 · 정상 TOP3 안내|
|17|`Yuri_success_1.webp`|1254×1254|있음|사용|상반신 양손 엄지 · 저장 성공 확인|
|18|`Yuri_surprise_1.png`|1254×1254|있음|사용|입을 열고 눈을 크게 뜬 미소 · 현재 본인의 예상 밖 긍정 소식|
|19|`Yuri_think_1.png`|1312×1312|있음|사용|시선 위로, 턱에 손 · 실제 장소 조회 중|
|20|`Yuri_전신.png`|1365×2048|있음|사용|정면에서 손을 흔듦 · 선택창 전신|
|21|`단체사진1.webp`|1312×1312|있음|보관|네 명의 단체 사진 · 선택하지 않은 인물까지 함께 등장하므로 개인 대화에 부적합|
|22|`원본 및 기타/(원본)Mia_1.png`|1254×1254|없음|보관|미아 보라색 배경 상반신 · 원본 보관용|
|23|`원본 및 기타/(원본)Mia_전신.png`|1024×1536|없음|보관|미아 보라색 배경 전신 · 원본 보관용|
|24|`원본 및 기타/(이전)Min_전신.png`|1536×2304|있음|보관|민 검은 긴바지 전신 · 예전 판본|
|25|`원본 및 기타/(이전)Yuri_1.png`|1254×1254|있음|보관|유리 긴 머리 리본 상반신 · 예전 판본|
|26|`원본 및 기타/(이전)Yuri_think_1.png`|1254×1254|있음|보관|유리 입을 다문 미소 · 생각 제스처 없는 과거 판본|
|27|`원본 및 기타/(이전)Yuri_전신.png`|1536×2304|있음|보관|유리 긴 머리 리본 전신 · 예전 판본|
|28|`포즈리스트.png`|626×855|없음|보관|포즈 기획표 · 캐릭터 이미지 아님|
|29|`포즈리스트2.png`|686×614|없음|보관|제작 우선순위표 · 캐릭터 이미지 아님|

장소 폴더는 위 전수 목록의 30~45번이다. 공원·관광명소·모텔·민박·일반음식점·주류판매음식점·카페·펍·펜션·풀빌라·호텔·쇼핑몰·박물관·테마파크와 공통 디폴트까지 15종을 사용하고 ETC의 주류판매음식점 이전 판본 한 개는 제외했다. 182·183·218에서 같은 장소의 사용 가능한 실사진, 정확한 업종 그림, 공통 그림, 안전 표시 순서를 지킨다. [기존 사진 캐시 대조](../.verification/phase12-10/assets/photo-cache.json)와 대표사진 등록 305건은 별도 기준이다. NB2는 사용 가능한 실사진도 댄스클럽 전용 그림도 없었다. 펍이나 일반 주점 그림으로 오인시키지 않고 ‘실제 장소 사진이 아닌’ 공통 그림을 유지한다. 실제 일정에서는 망원한강공원 실사진과 출처, 호텔과 식당의 업종 그림을 각각 확인했다.

우선 보완할 자산은 권리 확인된 클럽 실사진 또는 전용 일러스트, 체험 공방과 거리 산책 그림이다. 캐릭터는 민·미아·준의 경청과 추천 준비, 이후 방향 안내·출발 동작 순서를 권한다. 제작 전 211에 역할을 하나씩 연결하고 215·220·226·240으로 확인할 수 있다. 이는 화면을 본 개발 판단이며 만족도 조사는 하지 않았다.

### 실제 브라우저와 독립된 시험 자료

[개발 서버 응답](../.verification/phase12-10/browser-u1CREd/1366-result.json) · [빌드본 응답](../.verification/phase12-10/browser-074cW3/390-result.json) · [차수별 파일](../.verification/phase12-10/)

|장면|이전|현재 PC 1366×900|현재 모바일 390×844|
|---|---|---|---|
|첫 대화와 준비|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-busy.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-busy.png)|[390px](../.verification/phase12-10/browser-074cW3/390-busy.png)|
|추천 카드|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-courses.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-courses.png)|[390px](../.verification/phase12-10/browser-074cW3/390-courses.png)|
|저장 완료|—|[1366px](../.verification/phase12-10/browser-074cW3/1366-saved.png)|[390px](../.verification/phase12-10/browser-074cW3/390-saved.png)|
|P|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-P.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-P.png)|[390px](../.verification/phase12-10/browser-074cW3/390-P.png)|
|P&J|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-P&J.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-P&J.png)|[390px](../.verification/phase12-10/browser-074cW3/390-P&J.png)|
|J|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-J.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-J.png)|[390px](../.verification/phase12-10/browser-074cW3/390-J.png)|
|둘째 날만 비우기|—|[1366px](../.verification/phase12-10/browser-074cW3/1366-revised.png)|[390px](../.verification/phase12-10/browser-074cW3/390-revised.png)|
|재접속|[1366px](../.verification/phase12-10/browser-Dt2wK2/1366-restored.png)|[1366px](../.verification/phase12-10/browser-074cW3/1366-restored.png)|[390px](../.verification/phase12-10/browser-074cW3/390-restored.png)|
|출발 안내|—|[1366px](../.verification/phase12-10/browser-074cW3/1366-departure.png)|[390px](../.verification/phase12-10/browser-074cW3/390-departure.png)|

- [4인 선택 PC](../.verification/phase12-10/browser-kBHXTc/four-pc-jun.png) · [모바일](../.verification/phase12-10/browser-kBHXTc/four-mobile-jun.png) · [현재 본인의 기쁜 소식](../.verification/phase12-10/browser-NEQJG3/face-bright-mobile.png) · [예상 밖의 좋은 소식](../.verification/phase12-10/browser-NEQJG3/face-surprise-mobile.png) · [차분한 공감](../.verification/phase12-10/browser-NEQJG3/face-support-pc.png) · [장소 그림 시험](../.verification/phase12-10/assets/places-wkMDc6/gallery-1366.png)
- 014·240은 격리 회원의 한영 가입, 36문항·12축, 첫 발화와 날짜, 실제 추천, 선택·저장, 세 스타일별 방문 ID, 추가 수정, 로그아웃과 재로그인 후 069의 저장 JSON을 대조했다. 전체 저장 코스가 같고 최종 스타일은 J였다. 두 해상도에서 캡처 시 문서 너비가 뷰포트를 넘지 않음을 확인했다. 달력은 시험 시점에 고정했고 검수 케이스의 실시간 날씨, 외부 사진 의존성은 제외했다. 모바일은 Chromium 모사다.
- [대역으로 5가지 선택 × 4가지 너비](../.verification/phase12-10/assets/layout-RBBqiu/layout.json), [4가지 이미지 오류](../.verification/phase12-10/assets/layout-SgktiM/faults.json), [기존·신규 저장 응답을 재생한 8개 화면](../.verification/phase12-10/assets/layout-1rHgSu/observations.json)은 실제 회원 저장과 분리했다. 좁은 화면 320, 390, PC 1366, 1920 폭에서 이미지와 텍스트의 배치를 대조했다. 실제 다일 전 과정은 위 두 너비에서 확인했다.

### 필수 20상황과 추가 검증

[실제 그래프·자체 MCP 22개 호출별 결과](../.verification/phase12-10/confirmed.jsonl)에서 번호는 0부터 시작한다. 합성 문장과 12월 24일부터의 고정 일정을 사용해 프로필 없이 073의 추천 함수를 직접 호출했다. HTTP·브라우저, 임시 데이터로 검사한 경계값과 구별한다. 총 22건 중 17건에 후보가 있고 빈 결과 2건, 숙박 확인 2건, 되묻기 1건이다. 후보가 있어도 아래 미완성 항목이 있다. 사람의 의미 판정 정확도나 전체 여행의 완성률로 환산하지 않았다.

|번호|상황|판정과 확인 내용|
|---|---|---|
|01|첨부 프로젝트 종료·야간|브라우저에서 완료한 일·현재 활동 희망·피로를 동시에 표시하고 세 안 모두 10곳 저장 후보를 확인했다. 1안만 직접 저장했다.|
|02|피곤하지만 활기찬 여행|0번에서 활동 중심 3안, 첫 안은 하이커 그라운드부터다. 일부 식사 미편성이다.|
|03|피곤해서 조용히 쉬기|1번은 휴식으로 분리했다. 대현산 숲속 책 쉼터를 포함한 3안이다. 저녁·식사 근거가 부족한 부분이 있다.|
|04|한산한 곳 피하기|2번은 3안이다. 한산함과 혼잡을 반대로 구분하며 시간대별 실제 인구는 미확인이다.|
|05|사람이 많은 곳 피하기|3번은 혼잡 회피다. 필수·회피 미입증이 344건이라 0안이다. 혼잡 실측 자료가 필요하다.|
|06|술 없이 음악과 춤|4번은 음주 회피를 유지한 3안이다. 첫 안은 하이커 그라운드다. 둘째 날 반경·시간대와 비음주 근거를 함께 충족하는 보조 장소를 못 찾아 미편성으로 표시한다. 한산하거나 금주 시설이라고 단정하지 않는다.|
|07|친구는 클럽, 본인은 휴식|5번의 본인 희망은 휴식이다. 3안을 반환하며 동행인 취향은 본인의 희망과 분리한다. 동행인의 클럽까지 모두 충족했다고 보장하지 않는다.|
|08|예산 무관|첨부 검수에서 비용 상한을 만들지 않고 open으로 남겼다. 실제 객실·메뉴 가격은 미확인이다.|
|09|저렴하게|6번은 save 선호다. 무료 근거·알려진 낮은 비용을 우선하며 비용의 전역 최솟값은 보장하지 않는다.|
|10|2박 3일 전 기간|9번 및 실제 브라우저에서 저녁·활동·숙박, 늦은 첫 식사·체험·저녁, 가벼운 방문과 점심을 확인했다.|
|11|둘째 날만 비우기|7번 및 240의 추가 발화에서 둘째 날만 요청된 자유일이었다. 다시 카페로 교체하는 조건도 242에서 확인했다.|
|12|도착·출발|8번에서 17시 도착 뒤 17시 45분부터, 14시 출발 전 오전 방문까지 제안했다. 실제 교통 소요시간은 미산출이다.|
|13|자정과 호텔|9번에서 방문일과 종료일, 1박과 퇴실을 분리했다. 12번 당일 숙박, 19번 이른 귀가 충돌은 추가 확인으로 보류했다.|
|14|다양한 기간|242의 1·2·3·4·7일과 10·11·21번 직접 호출로 검증했다. 8일 이상은 지원 범위 안내, 당일은 기존 067에서 구성한다.|
|15|후보 부족|17번의 계단 회피와 무료 등 제약에서 0안, 15번의 클럽 제외와 공방은 1안, 14번 날짜별 야간·휴식은 2안이다.|
|16|산책→식사→편의점→호텔|16번의 첫 안은 용왕산근린공원 → 대패삼겹살 식사 미정 → 세븐일레븐 동교다온점 → 머큐어 앰배서더 서울 마곡이다. 순서와 누락 사유를 유지했다. 메뉴·전 구간 이동은 부분 해결이다.|
|17|수정|18번에서 첫날 전시와 둘째 날 산책을 분리했다. 20번은 오전만 비우라는 요청을 하루 전체로 확대하지 않고 묻는다. 240은 별도 새 후보를 만들며 저장본은 그대로다. 시간 단위 최적 재배치는 미지원이다.|
|18|P / P&J / J|P는 장소·순서, P&J는 제안 시각, J는 날짜·거리·요금·영업 근거를 함께 보여 준다. 첫 안의 10개 ID·날짜·숙소가 같다.|
|19|저장과 재접속|PC·모바일에서 069 저장과 재로그인 후 전체 코스를 대조했다. 별도 이전 기능 검사에서 다른 회원의 계획 접근 거절도 확인했다.|
|20|친구 전환|214의 미선택 포함 5상태 × 기본/T/F 15조합과 215·220에서 진행 중 변경·저장 실패·두 계정을 대조했다. 첨부 여행 자체로 15조합 전부를 반복하지는 않았다.|

추가로 13번 한 곳에 오래 머물기, 집결 마감 후 도착·종료 미확인, 공휴일 휴무, 날짜별 비용·지역 한도 처리, 보조 후보 부족과 휴식 구별을 점검했다. 날짜별 금액과 지역은 코드 경로 점검이며 실시간 결제·교통 검증은 하지 않았다.

### 실행 기록과 변경 목록

|범위|실행과 결과|
|---|---|
|서버|루트에서 `.\.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short` 실행. [767 통과](../.verification/phase12-10/bverified.txt), 실패·건너뜀 0. 이전 717건에 225의 대화 20, 239의 수집·검증 5, 242의 일정 25건 추가. 076·088과 075의 이전 정책 기대값은 요청하지 않은 자유일, 3일 상한 및 로딩 그림 변경에 맞췄다.|
|연구|[145 통과](../.verification/phase12-10/rverified.txt), 실패·건너뜀 0. 아래 일곱 모듈을 기존 연구 환경에서 실행했다. 두 pytest 합계 **912건**이다. 브라우저와 자료 집계를 여기에 더하지 않았다.|
|화면|frontend에서 `npm.cmd run lint` 및 `npm.cmd run build` 성공. Chromium 159, `node tests/014_flow.mjs --multiday` [개발 서버](../.verification/phase12-10/devLast.txt)와 `--multiday --built` [프로덕션 빌드](../.verification/phase12-10/prodLast.txt) 모두 성공했다. 두 너비와 두 실행 방식에서 240이 수집한 세 코스와 1안 복원값이 같았다.|
|이전 대화·추천|같은 실행기의 [--natural](../.verification/phase12-10/verified9.txt), [--tourism --recommendations --courses --chat](../.verification/phase12-10/legacyVerified.txt) 성공. 실제 FastAPI·LangGraph·stdio MCP와 로그인 회원 성향, 대화·추천·재시도·저장·조회가 연결됐다. 503은 시험용 오류다.|
|캐릭터·장소|[4인 선택](../.verification/phase12-10/assets/friends-1.txt), [경청 10묶음과 대화 8묶음](../.verification/phase12-10/assets/profiles-2.txt), [표정 9묶음](../.verification/phase12-10/assets/multi-3.txt), [장소 그림 12묶음](../.verification/phase12-10/assets/place-2.txt) 통과. 4인×4개 너비의 배치와 누락·대체도 점검했다. 화면별 그림 오류와 범주별 시험용 장소는 모사 자료다. 이 보조 검사는 작업 중 실행했고, 마지막 문구 변경 뒤에는 다일과 기존 여행 경로를 재실행했다.|

```powershell
python -X utf8 -m pytest research/_099_test_phase11_research.py research/_111_test_scope_study.py research/_126_test_kp.py research/_140_test_empathy_qu.py research/_153_test_vz.py research/_165_test_aa.py research/_194_test_corpora.py -q --tb=short
```

**재수정한 문제**

초기 전체 검사에서 과거 정책, 일차별 조건과 화면 상태의 충돌을 발견했다. 특히 첫날 한산한 동네를 피하고 둘째 날 조용히 쉬려는 요청을 일괄 처리하던 오류를 구절별로 고쳤다. 이후 일부 시간만 비우는 요청, 다음 날 이른 출발, 종료 미확인 투어, 비음주 근거 부족, 영업 시간과 제안 체류시간의 불일치를 추가로 검사했다. 화면 검사 중 지연 로딩 이미지를 화면 밖에서 기다리던 문제는 실제 스크롤과 디코딩 확인으로 바꿨다. 한 번은 로그아웃 직후 서버 세션 확인과 화면 이동이 엇갈려 모바일 로그인 입력을 못 찾았다. [해당 화면](../.verification/phase12-10/browser-hNbO3e/failure.png)을 대조하고 014가 기존 007의 시작 화면과 로그인 링크까지 기다리도록 했다. 수정 후 개발·빌드 두 방식에서 모두 다시 성공했다.

**파일**

착수 지문 369개 대비 소스·시험·문서 **신규 3, 수정 39, 삭제 0**. 자동 생성 공개 캐시 1개는 별도다. 빌드와 `.verification/phase12-10/`의 합성 DB·시험 결과·화면은 집계에서 뺐다. [실제 파일별 대조](../.verification/phase12-10/integrity.json). 12차-9까지 239번을 사용했으며 마지막 **242**, 다음 **243**이다.

|구분|파일 번호와 역할|
|---|---|
|신규|240 브라우저 전후 비교, 241 일차별 방문과 숙박 연계, 242 다일 회귀. [경로와 수업 대응](../FILE_ORDER.md)|
|대화|117 감정 시점, 144 부정·주체, 170 현재 여행 목적, 193·209 공감과 말투, 224 표정 단서|
|추천|053 공개 조회, 073 대화 그래프와 합성, 090 동점 순서, 121 기간·수정·숙박, 207 조건별 근거, 232·238 순차·식사와 숙박의 빈 날 표시, 236 기간 해석, 237 공개 후보 수집·검증|
|화면|070 일정과 복원, 074 대화·준비·후보, 184 가독성과 배치, 211·212 등록과 표시, 213 크기, 218 그림 대응, 222 표정 판단, frontend/vite.config.js 승인 자산 제공|
|기존 검증|014·075 통합과 예전 여행 흐름, 215·219·226 캐릭터·그림, 076·088 다일·일수, 225·239 대화·장소 근거|
|문서|AGENTS, README, FILE_ORDER, IMPLEMENTATION_STATUS, STUDY_GUIDE와 이 PHASE12 일지|

- 병렬 작업은 의미와 공감, 공개 장소 자료, 이미지 전수 및 배치를 분리했다. 통합 후 실제 대화·세 스타일·저장본·모바일 화면과 회귀를 다시 검사했다. 수업은 [복습 순서](../STUDY_GUIDE.md)에 기록했다.
- [보존 검사](../.verification/phase12-10/integrity.json)에서 회원·검수·별도 환경 6개 DB 모두 시작 지문과 같았고 읽기 전용 SQLite 무결성 검사 정상, 외래키 위반 0건이다. 이미지 45개와 기존 보완 목록·설문도 시작 지문과 같다. 과거 11차의 공개 관광·모델·캐시·검수 등 선별 목록은 [1,674개 대조](../.verification/phase12-10/historic.json)에서 1,673개가 동일했다. 차이 1건은 12차-8에서 바뀐 000 설문으로 이번 작업 전후는 동일하다. 과거 집계와 범위를 달리했다. 대용량 외부 말뭉치, 전체 백업, 실사용 입력, 과거 영상과 발표자료는 작업 대상에서 제외했다. Git 이력·원본·실사용 DB를 변경하지 않았다.
- 서버 경고 3건은 Starlette의 anyio 별칭, FastMCP의 Authlib 사용, Python 3.14와 LangChain의 Pydantic V1 호환성 관련이다. 향후 의존성 정비 대상이다.

### 남은 경계와 인계

1. 검수 사례는 해결했고 일반 여행은 일정마다 가능한 방문과 남은 확인 사항을 함께 보여 준다. 모든 자유 발화의 의미를 보장할 수 없고, 지역별 근거가 부족하면 미편성도 발생한다. 숙소 중심·순서 고정·예약 등 전용 경로는 기존 고유 방문과 퇴실을 우선한다. 241의 보조 여행을 그 안에 무조건 끼워 넣지 않는다. 7일 초과와 특정 시간대만의 정밀 재편성은 별도 범위다.
2. 먼저 시간대별 혼잡·금주 활동·접근성·메뉴 근거를 보강하고 실제 교통 경로와 심야 영업을 대조할 필요가 있다. 이어서 다른 구의 보조 후보 밀도, 공휴일 운영, 미확정 경로의 지역·가격 비교를 보강한다. 새 한영 화면의 제어·상태는 양쪽에서 쓸 수 있지만 장소 원문과 새 한국어 추천 근거 전체의 영문 번역 및 해당 검수 사례의 영어 전 과정은 미검증이다.
3. 저장본과 원문 보호, 회원·발표 환경 분리, 사용자 선택 없는 예약·재작성 금지, 발표·녹화 중단을 유지한다. 새 실사용 문제를 회귀에 추가해도 독립 평가라고 부르지 않는다.

## 12차-11

2026-12-18 KST · [검증 폴더](../.verification/phase12-11/) · [수정 전 진단](../.verification/phase12-11/day11-before.json) · [수정 후 18건](../.verification/phase12-11/t-cases.json) · [PC 기록](../.verification/phase12-11/browser-LjN6Dq/1366-trace.json) · [모바일 기록](../.verification/phase12-11/browser-LjN6Dq/390-trace.json)

### 추천이 시작되지 않은 이유

첨부 지시서 전체와 01~07 화면, 두 JSON의 34개 사례를 대조했다. 12차-10 성공본은 여행 목적만 제시하고 일정 구성을 맡긴 별도 사례였다. 그때 제안한 둘째 날 11시 30분 식사를 이번 13시까지 수면·15시경 외출 요청에 적용할 수 없다. 01은 전송 전 창이고 02·03에는 아직 보내지 않은 후속 글이 있었다. 243에서 네 줄 230자(줄바꿈 3개), 날짜 12/24~26과 실제 POST의 일치를 확인했다. 과거 사진만으로 당시 패킷 전체를 알 수는 없다.

- **최초 차단**. 121 `DAY_SPECIFIC`이 ‘첫째날엔’을 놓쳤다. `day_parts`는 남은 다섯 표지 중 2·3일차 반복을 오류로 보았다. 073 `merge_turns`에서 확인 요청이 된 뒤 숙박 단서 때문에 `recommend`가 `pending_stay`로 돌려보냈다. 장소 검색, 운영 필터, 순위 계산 전에 멈췄다. 화면 0개로 DB에 장소가 없다고 판단할 수 없었다.
- **반복**. 170은 A와 B를 모두 추가 조건으로 보냈고 074가 잘못된 원안에 조건을 누적했다. 같은 배너 외에 답변이 보이지 않았다. 공백만 통일한 T03은 여섯 표지로 중단됐다. 줄바꿈 제거 T04·2박 명시 T05도 중단됐고, 날씨 문장을 뺀 T02와 짧은 T06은 두 표지만 잡고 전처리를 통과했다. 이전 T16은 달력 일자를 인식하지 못했다.
- **수정**. 121·244가 날짜와 일차를 먼저 맞추고 같은 날의 활동·시각·날씨를 모은다. 073·241은 핵심 활동과 날짜별 보조 후보를 대조하며 일부만 찾을 때도 확인한 장소와 부족한 이유를 남긴다. 170·074는 새 조건, 기존 결과 확인, 미완료 검색 재개를 구분한다. 후속 질문의 답을 펼침 영역 밖에 두고 숙소 단추와 기존 조건 재조회도 같은 요청으로 처리한다.
- **기분**. 193·209·073에서 앞선 부담과 현재 완화, 들뜸의 부정을 분리했다. 수정 전 “피곤함도 있고 기쁨도 함께 느끼시는군요.”에서 “일로 마음이 많이 무거우셨군요. 지금은 한결 가벼워진 느낌이 드신다니 다행이에요.”로 바뀌었다. 프로젝트 완료를 단정하지 않고 야간 활동을 유지했다.

| 전송 | 이전 조회 / 카드 | 현재 조회 / 화면 | 현재 응답과 행동 |
|---|---|---|---|
| 최초 | 0 / 0 | 5 / 2안 | 같은 핵심 장소를 두고 식사와 이후 방문이 다른 두 코스를 제안. 둘째 밤만 확인 |
| A 진행 요청 | 0 / 0 | 0 / 2안 유지 | “기다리셨군요. 말씀하신 조건으로 찾은 코스를 확인해 보세요.”와 코스 복귀 단추 |
| B 기존 조건으로 추천 | 0 / 0 | 0 / 2안 유지 | “앞서 나눈 내용을 반영한 2박 3일 코스를 그대로 두었어요.”와 스타일 비교 안내 |
| 보류 후 A, 장애 후 B | 첫 응답만 통제 | 각각 5 / 2안 | 원래 날짜와 스타일을 재전송해 실제 검색. 연속 장애 중에는 답과 초안을 유지하고 복구 후 재개 |

실제 앱은 074 → 004 → 073 LangGraph → 062·054 → 053 stdio MCP를 사용했다. 여행자 원문과 계정 대신 공개 필터를 보냈다. `recommendation_candidates` 음주·춤 9건, 전체 361건, `course_neighborhoods` 두 묶음 각 0건, 날짜별 보조 후보 414건이다. 조회 간 중복이 있어 합산하지 않는다. 241은 숙소를 포함한 실제 보조 자료에서 날짜·거리·운영·예산과 회피 조건을 대조했다. 2안의 공통 야간 장소를 다르게 꾸미거나 세 번째 안을 강제로 채우지 않았다.

[수정 전 초안](../.verification/phase12-11/browser-BgODjy/1366-draft.png) · [최초](../.verification/phase12-11/browser-BgODjy/1366-turn0.png) · [A](../.verification/phase12-11/browser-BgODjy/1366-turn1.png) · [B](../.verification/phase12-11/browser-BgODjy/1366-turn2.png)
[수정 후 최초](../.verification/phase12-11/browser-LjN6Dq/1366-turn0.png) · [A](../.verification/phase12-11/browser-LjN6Dq/1366-turn1.png) · [B](../.verification/phase12-11/browser-LjN6Dq/1366-turn2.png) · [모바일 B](../.verification/phase12-11/browser-LjN6Dq/390-turn2.png) · [연속 오류](../.verification/phase12-11/browser-LjN6Dq/390-continued-outage.png) · [재개](../.verification/phase12-11/browser-LjN6Dq/390-turnresume2.png)

### 같은 1안에서 실제 달라진 일정

05~07 및 12차-10에서는 069가 같은 방문 목록에 표시 스타일만 저장했다. 이제 067·241이 고정 약속과 선택 방문을 구분하고, 245가 원안 안에서 **선택 가능한 체류시간**의 0%·50%·100%를 목표로 조합을 비교한다. P는 연속 여유, P&J는 식사와 체험, J는 이용 가능한 활동을 우선하기 위한 조절값이다. 하루 방문 수에 상한 2·3·4를 씌우지 않는다. 하루 선택 후보는 우선도 상위 8개까지 비교한다. 고정 방문은 이 한도 밖이다. 역순으로 가장 늦은 출발 한계를 확인한 뒤 순방향으로 체류·운영·휴게·입장·늦잠·이동·고정 자유시간을 대조한다. 고정된 순서를 존중하며 빠진 방문의 전후를 다시 연결한다. 가능한 모든 순열의 전역 최단 경로까지 탐색하지 않는다.

**실제 첨부 T01 첫 추천, 둘째 밤 미정**. 1일차 12/24, 2일차 12/25, 3일차 12/26. 거리 m 외 단위는 분이다. ‘—’는 전체 미산정이다. 0은 해당 구간이 없거나 별도 배정하지 않은 경우다. 표의 직선은 구간별 직선거리 합이다. 이동·체류·자유시간은 계획용 추정이며 영업과 실제 방문을 보장하지 않는다.

| 일차 | 모드 | 곳 | 배정 순서 | 체류 | 직선 m | 경로 m | 이동 | 대기 | 완충 | 휴식 | 자유 | 최장 |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | P | 2 | 나인브릭호텔 → 홍대 클럽 NB2 | 170 | 682 | — | 16 | 0 | 20 | 0 | 312 | 312 |
| 1 | P&J | 3 | 나인브릭호텔 → 강강술래 홍대점 → 홍대 클럽 NB2 | 230 | 739 | — | 18 | 0 | 30 | 0 | 240 | 164 |
| 1 | J | 4 | 나인브릭호텔 → 강강술래 홍대점 → 홍대 벽화거리 → 홍대 클럽 NB2 | 275 | 981 | — | 23 | 0 | 40 | 0 | 180 | 83 |
| 2 | P | 2 | 테이스티버거 → 상수동 카페거리 | 105 | 683 | — | 15 | 0 | 20 | 0 | 145 | 145 |
| 2 | P&J | 3 | 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점 | 165 | 829 | — | 19 | 0 | 30 | 0 | 71 | 71 |
| 2 | J | 3 | 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점 | 165 | 829 | — | 19 | 0 | 30 | 0 | 71 | 40 |
| 3 | P | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | — | — | — | 30 | 30 | 0 | — | — |
| 3 | P&J | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | — | — | — | 30 | 30 | 0 | — | — |
| 3 | J | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | — | — | — | 30 | 30 | 0 | — | — |
| 합 | P | 7 | 전체 | 435 | — | — | — | 30 | 70 | 0 | — | — |
| 합 | P&J | 9 | 전체 | 555 | — | — | — | 30 | 90 | 0 | — | — |
| 합 | J | 10 | 전체 | 600 | — | — | — | 30 | 100 | 0 | — | — |

- 첫날은 16시 호텔 체크인 제안부터 22시~익일 00:20 춤·음악, 복귀 18분까지 518분으로 맞췄다. P는 16:30~21:42에 자유롭게 저녁과 주변 탐방을 할 수 있다. J는 18:07 식사, 19:59 벽화거리, 22시 야간 방문이다. 기존 500분 안의 225분 공백에서 이동 15분·완충 30분을 빼면 자유시간 180분이다. 가장 긴 83분은 늦은 활동과 식사 사이의 실제 여유로 남겼다. 방문객 특성이나 만남은 조건으로 삼지 않았다.
- 둘째 날 13시까지 수면과 15시 외출을 보호했다. 준비와 수면은 가용시간 밖이다. 숙소 출발부터 이동 13분과 여유 10분 뒤 15:23 식사를 제안했다. 선택 저녁 한 곳만 더 넣을 수 있어 P&J와 J의 방문 수는 같다. 긴 여유의 배분은 다르다.
- 마지막 날 조깅 후보 → 숙소 퇴실 30분 → 점심 → 쇼핑 후보 → 귀가 순서다. 모두 직접 요청한 활동이다. 체크아웃과 숙소 복귀는 새 방문으로 세지 않았다. 퇴실할 숙소가 미정이라 앞뒤 이동을 0으로 놓거나 공원에서 식당으로 직결하지 않았다. 조깅 적합성과 기념품 판매·재고, 귀가 목적지까지의 경로, 입장·특별 영업·실제 가격·빈방·예약·심야 교통은 추가 확인이 필요하다.

[PC P](../.verification/phase12-11/browser-LjN6Dq/1366-mode-P.png) · [P&J](../.verification/phase12-11/browser-LjN6Dq/1366-mode-P&J.png) · [J](../.verification/phase12-11/browser-LjN6Dq/1366-mode-J.png) · [모바일 P](../.verification/phase12-11/browser-LjN6Dq/390-mode-P.png) · [P&J](../.verification/phase12-11/browser-LjN6Dq/390-mode-P&J.png) · [J](../.verification/phase12-11/browser-LjN6Dq/390-mode-J.png)

**같은 호텔을 둘째 밤 후보로 선택한 뒤**. [격리 DB에 생성된 동일 원안으로 서버에서 세 모드를 재계산](../.verification/phase12-11/same-room.json)했다. J 합계를 실제 브라우저 응답과 대조했다. 이후 산책 삭제 전 기준이다. 호텔로 돌아가는 구간과 3일차 호텔 출발을 포함했다. 같은 호텔 선택은 실제 예약과 별개다. 다른 숙소를 원하거나 일단 장소부터 보는 경우에는 연박을 가정하지 않는다. 늦잠과 통상 퇴실의 관계는 실제 숙소 확인 대상으로 남겼다.

| 일차 | 모드 | 곳 | 배정 순서 | 체류 | 직선 m | 경로 m | 이동 | 대기 | 완충 | 휴식 | 자유 | 최장 |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | P | 2 | 나인브릭호텔 → 홍대 클럽 NB2 | 170 | 682 | — | 16 | 0 | 20 | 0 | 312 | 312 |
| 1 | P&J | 3 | 나인브릭호텔 → 강강술래 홍대점 → 홍대 클럽 NB2 | 230 | 739 | — | 18 | 0 | 30 | 0 | 240 | 164 |
| 1 | J | 4 | 나인브릭호텔 → 강강술래 홍대점 → 홍대 벽화거리 → 홍대 클럽 NB2 | 275 | 981 | — | 23 | 0 | 40 | 0 | 180 | 83 |
| 2 | P | 2 | 테이스티버거 → 상수동 카페거리 | 105 | 1283 | — | 28 | 0 | 30 | 0 | 147 | 147 |
| 2 | P&J | 3 | 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점 | 165 | 1550 | — | 34 | 0 | 40 | 0 | 71 | 71 |
| 2 | J | 3 | 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점 | 165 | 1550 | — | 34 | 0 | 40 | 0 | 71 | 40 |
| 3 | P | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | 4470 | — | 95 | 30 | 40 | 0 | 83 | 42 |
| 3 | P&J | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | 4470 | — | 95 | 30 | 40 | 0 | 83 | 42 |
| 3 | J | 3 | 망원한강공원 → 산띠 → 나이키 스타일 홍대 | 160 | 4470 | — | 95 | 30 | 40 | 0 | 83 | 42 |
| 합 | P | 7 | 전체 | 435 | 6435 | — | 139 | 30 | 90 | 0 | 542 | 312 |
| 합 | P&J | 9 | 전체 | 555 | 6759 | — | 147 | 30 | 110 | 0 | 394 | 164 |
| 합 | J | 10 | 전체 | 600 | 7001 | — | 152 | 30 | 120 | 0 | 334 | 83 |

### 이동·날씨·저장 근거

- 066·067의 공개 경로 자료와 동일 수단·동일 방향 구간을 먼저 대조한다. 보유한 FOSSGIS/OSRM 경로 40건으로 위 동선을 모두 연결할 수 없었다. 이 경우 도보에 한해 각 직선거리의 1.35배를 분당 65m로 나눠 올림한 편성 가정과 구간별 완충 10분을 구분했다. 실측 경로 거리는 미확인이다. 교통편·운행 근거가 없으면 차량이나 대중교통에 보행 가정을 적용하지 않는다. 명시 체류시간 → 공개 장소 이용 정보 → 기존 제안 시간 순으로 확인하고 관측 평균이 없는 곳에 평균이라는 표현을 쓰지 않는다.
- 첫날 날씨 제한 없음, 둘째 날 무관, 셋째 날만 눈·비 회피 선호와 예보 확인을 유지했다. 12/24~26은 단기예보 범위 밖으로 실제 예보값이 없다. 별도 12/19~21은 첫 연결 실패 시에도 2안이 나왔다. 기존 기상청 API로 마포구 격자를 재조회해 [일별 24시간 강수형태를 확인](../.verification/phase12-11/confirmed-forecast.json)했다. 해당 발표 자료의 셋째 날에는 눈·비 예보가 없었다. 종일 자료에 ‘나머지 시간 미확인’이 붙던 문제도 바로잡았다. 실시간 알림 서비스는 없다.
- 004·069가 처음 선택한 J의 원안과 적용 일정을 기존 JSON 열에 분리 보관한다. 070의 미리보기는 POST `/api/plans/{id}/preview`다. **변경 저장**에서만 PATCH `/style`이 회원·버전·진행 번호·충돌을 다시 검사한다. 취소, 만료, 타인 접근, 구버전 열람, 이미 시작된 여행은 무단 교체되지 않는다. 074의 둘째 날 산책만 빼는 수정에서 식사까지 사라지던 오류와 과거 모텔 요청까지 중복 검색으로 보던 오류를 고쳤다. [수정 결과](../.verification/phase12-11/browser-LjN6Dq/1366-turn3.png) · [P 복원](../.verification/phase12-11/browser-LjN6Dq/1366-restored-P.png) · [수정 후 P&J 복원](../.verification/phase12-11/browser-LjN6Dq/390-restored-P&J.png) · [J 복원](../.verification/phase12-11/browser-Mf8c5X/1366-restored.png)

### 검증과 한계

- T01~18 기대 흐름 18개 일치, 실패 0, 미실행 0. 총 29턴 중 장소 반환 20, 앞선 안 유지 3, 통제된 장애 4, 보류 1, 실제 범위 초과로 확인 1이다. 12개는 격리된 073과 실제 공개 장소 경로, 6개는 T08·09 재개, T10·11 눈 예보와 자료 부족, T13 부분 자료, T17 연속 장애를 통제했다. 모두 실제 여행이 확정된 성공으로 세지 않는다. T12는 비 회피만 해제, T14는 4일차만 확인, T15는 다른 날짜의 방문 ID와 둘째 날 식사 유지, T16은 날짜를 반복한 3일과 눈 알림 요청을 구분했다.
- [추가 표현 세 건](../.verification/phase12-11/additional-expressions.json)은 개발 회귀와 구분했다. ‘오후 두 시 반’과 러닝·퇴실 순서로 2안, 날짜를 역순으로 말하고 14:30부터 커피를 원한 경우 3안, 여행 범위를 실제로 넘긴 경우 4일차 확인으로 이어졌다. 두 번째 사례 1안은 주변 및 시간 제약으로 카페와 점심을 채우지 못했다. 누락 사유를 표시했고 다른 두 안에서는 해당 활동을 찾았다. 핵심 장소 점수와 전체 활동의 완성도가 언제나 같지는 않다.
- M01~16 모두 관련 검사 실행, 통제 기준에서 실패 0·미실행 0. M01·12는 [별도 12차-10 입력의 실제 3안 × 3모드](../.verification/phase12-11/browser-Mf8c5X/1366-result.json)를 PC와 모바일에서 대조했다. 1안은 P 2·1·1곳, P&J 3·3·2곳, J 4·4·2곳이었다. 각 안의 첫날에 호텔과 밤 활동을 보존했다. 1안은 화면에서 전환하고 2·3안은 같은 앱의 인증된 미리보기 API로 비교했다. 후보 한 안은 통제 자료에서 확인했다.
- M02~07·09·10은 이름을 바꾼 6개 이상 후보의 자동 선택, 필수 4곳, 시간 충돌, 2시간만 있는 날, 긴 여유와 짧은 여유, 이동 미확인 및 휴게·입장 제한을 검사했다. F1 합성 480분의 P / P&J / J 순서와 수치는 A-D / A-B-D / A-B-C-D, 체류 120 / 240 / 375분, 경로 3500 / 4400 / 5200m, 이동 25 / 45 / 60분, 대기 0분, 완충 5 / 10 / 15분, 자유 및 최장 330 / 185 / 30분으로 일치했다. 지정 조합과 자동 선택 모두 검산했다.
- M08·11·13~16은 KST 자정 경과, P → J → P&J → P 지연·취소, 17~19시 고정 자유와 명시 지점 추가·제외, 퇴실, 당일·2·3·7일 변경, 이전 형식 열람과 미리보기 보호를 대조했다. 고정 자유시간에 숙소 귀환이 겹치는 반례도 회귀에 추가했다. 방문을 시작한 뒤 변경, 과거 버전 저장은 거절한다. 071의 구버전은 격리 합성 행이다. 구버전 전체의 실사용 DB 변환은 하지 않았다.
- FastAPI·LangGraph·자체 MCP 및 Vite 일반 앱, Chromium 159 PC 1366×900·390×844 모바일 모사에서 243의 세 모드 실제 API, 방문 ID 순서, 시각·거리 합계, 저장·재로그인을 비교했다. 014가 매번 새 포트와 격리된 SQLite를 사용했다. 개발과 빌드본에서 두 너비의 요약 기록이 일치했다. 가로 넘침 검사를 통과했다. [빌드본](../.verification/phase12-11/browser-FwW2RD/1366-trace.json) · [세 안의 모바일 검증](../.verification/phase12-11/browser-Mf8c5X/390-result.json) · [영어·좁은 화면 통제 검사](../.verification/phase12-11/ui-check-ahwGPw/320-P-en.png).

| 실행 | 통과 | 실패 / 건너뜀 | 범위 |
|---|---:|---|---|
| [서버](../.verification/phase12-11/bcomplete.txt) `.venv\Scripts\python.exe -X utf8 -m pytest tests -q --tb=short` | 820 | 0 / 0 | 이전 767건과 242 추가 22건, 246 신규 31건. 071 등은 변경 동의·필수 조건·복원으로 종전 표시 전용 기대값 교체. 라이브러리 경고 3건 |
| [연구](../.verification/phase12-11/rcomplete.txt) `python -X utf8 -m pytest`와 research 아래 099·111·126·140·153·165·194 | 145 | 0 / 0 | 자동 합계 965건. 모델·학습·검수 자료 변경 없음 |
| 프런트 `npm.cmd run lint`, `npm.cmd run build` | 2 | 0 / 0 | [빌드 기록](../.verification/phase12-11/buildFinal.txt) |
| `node tests/014_flow.mjs`에 [--modes --live --weather](../.verification/phase12-11/lastLive.txt), [같은 옵션에 --built 추가](../.verification/phase12-11/prodVerified.txt), [--multiday](../.verification/phase12-11/multiFinal.txt) 각각 | 3회 | 0 / 0 | 243은 12/18 실제 시계, 240은 기존 고정 시계. 자료 부족과 지연은 일부 응답 통제. 243의 재실행은 README 참고 |
| 같은 실행기의 [--tourism --recommendations --courses --chat](../.verification/phase12-11/legacy4.txt), [--natural](../.verification/phase12-11/natural2.txt), [--friends --friend-chat --expressions --multi](../.verification/phase12-11/matrix.txt) | 3회 | 0 / 0 | 개발 중 기존 회귀. 36문항·12축·세션, MCP, 503 복구, 친구·말투·프로필 등. 표정 9·10·8묶음 |
| [장소 그림](../.verification/phase12-11/images.txt) `node tests/219_place_images.mjs` | 12묶음 | 0 / 0 | 실사진 우선, 손상·지연·대체 표시 통제 |

회귀 중에는 기간 변경 전 일차 범위를 먼저 검사하던 오류, 같은 날 산책만 빼도 식사가 지워지는 오류, 숙소에서 첫 방문으로 가는 시간 누락, 기존 저장 계약을 전제한 검사 오류를 수정했다. 위의 기능별 묶음과 첨부 사례는 pytest 숫자에 다시 더하지 않았다. 일차별 7일 편집·인위적 장애·옛 저장본까지 모두 실제 외부 현장에서 검증한 것은 아니다. 실물 스마트폰, 실제 대중교통 배차·심야 통행·현장 소요시간·예약은 미검증이다. 일부 공개 장소명·근거 문구는 영어 화면에도 한국어로 남는다. 시간 범위·체류 근거가 없는 원안과 기존 전용 숙박·순차 동선은 방문을 보존하고 자유시간을 미산정으로 둔다. 날짜 정정 때 영향을 검증하지만 전체 추천 재호출을 없애는 증분 계산이나 임의 지점 편집기까지 제공하지 않는다.

### 변경 파일과 보호 범위

- **추가 4개**. `frontend/tests/243_trip_modes.mjs` 브라우저 전송·복구, `backend/_244_day_requests.py` 날짜 및 활동, `backend/_245_style_schedule.py` 실제 일정, `tests/_246_test_style_schedule.py` 수치·제약 검증. 마지막 246, 다음 **247**.
- **수정 34개**. 서버 004·069 저장, 067 근거·고정, 073·121·170·241 대화·일차, 193·209 감정, 207 조건 근거, 236 날씨. 앱 007·070·074·184 요청·저장·대화·화면. 브라우저 014·072·075·219·235·240, 서버 검사 071·076·208·214·228·233·242. AGENTS·README·FILE_ORDER·STUDY_GUIDE·IMPLEMENTATION_STATUS와 본 문서. [파일별 목록과 대조 결과](../.verification/phase12-11/integrity.json). **삭제 0개**. 검증 산출물과 작업 중 관측된 외부 파일 변동은 개발 변경 수에서 제외했다.
- 작업 전 373개 경로를 대조 기준으로 기록했다. PNG·WebP 47개, 관광 캐시 2개, 검수 DB·기존 별도 환경 DB 4개는 지문 일치. 서버 검사는 별도 경로 또는 메모리, 브라우저는 실행별 `browser-test.sqlite3`를 썼다. 최종 격리 DB 3개에서 계획별 실제 방문 배열·진행 ID·스타일을 대조했다. 원본 6개와 이 3개 모두 무결성·외래키 검사 통과.
- **실사용 DB 변동**. `data/pnj.sqlite3`는 시작 지문과 달랐다. 19:41 KST 기준선 뒤 20:00:48 파일 수정 시각과 069의 1시간 만료 규칙으로 역산한 임시 추천 2건의 생성 시각이 일치한다. 작업 중 새로 생성된 영구 계획은 0건이다. 이 사실로 변경 주체나 다른 모든 기존 행의 동일성을 단정할 수 없다. 원본을 읽기 전용으로 점검했으며 복원·초기화·삭제를 하지 않았다. 발표 작업·녹화·캐릭터 추가도 진행하지 않았다.

## 12차-12

### 동선 간의 거리 짐작해보기 · 2026-12-18

**일반 앱의 날짜별 상세 일정에 좌표 기반 SVG 약도를 적용했다.** 070의 기존 그림은 높이가 최대 165px였고, 실제 홍대 코스에서 4번 핀이 2→3 선 위에 놓여 순서가 모호했다. [기존 앱 검사](../.verification/phase12-12/oldrun.txt)에서 P만 처음부터 펼쳐져 있었다. 세 모드 모두 새 여행·날짜·모드·저장본 진입 시 열고, 같은 일정의 수동 접힘은 언어 전환·크기 변경·재렌더 때 보존한다. 다른 내역과 전체 합계 표시 방식은 유지했다.

- **선택 근거**. 183의 장소 링크와 067의 길찾기 링크, 066의 방향별 보행 경로 자료 40건을 확인했다. 066은 OSM 보행망 기반 구간 거리와 소요시간을 제공한다. 도로 모양과 타일은 없고, 현재 웹앱에 인증·도메인·사용 한도까지 확인된 지도 SDK가 없다. [기존 키 점검](PHASE10_API_READINESS.md)과 무료 사용 범위를 고려해 로컬 SVG를 곧바로 표시한다. 앱에서 외부 지도 요청이나 키 전달은 없다.
- **거리와 방향**. 245가 정한 일차·방문 순서와 구간 양끝 ID를 대조한다. 경도에 기준 위도 코사인을 적용해 북쪽을 위로 놓고 두 축을 같은 비율로 그린다. 같은 날 선택 가능한 후보는 축척 기준에만 쓴다. 좌표만 있으면 053과 같은 지구 반경으로 직선거리를 계산한다. 제공 경로는 ↝ 표시와 수단·출처를 함께 보여준다. 합계는 전체 주 구간의 같은 종류 거리만 사용한다. 점선 복귀는 합계와 방문 수에서 제외한다.
- **해석 주의**. 건물·나무·도로는 장식이고 곡선은 순서 표시용이다. 실제 보행 경로나 GPS를 표시하지 않는다. 홍대 사례는 제공 경로가 없어 직선거리와 245의 계획용 보행 추정 시간(직선 m × 1.35 ÷ 65, 올림)을 사용했다. 이 가정으로 도로 거리를 만들지 않았다. 숙소 또는 중간 좌표가 빠지면 해당 구간만 끊고 정보를 남긴다.
- **읽는 방법**. 화면에 들어온 약도에서 한 번 순서대로 선을 그린다. 정지는 완성된 경로를 즉시 보여 준다. 다시 보기, 키보드, 터치, 동작 줄이기를 지원한다. 핀 또는 목록 번호를 누르면 해당 장소와 연결 구간을 강조한다. 작은 화면은 일부 지명을 줄이고 아래에 기존 링크와 전체 이름을 유지한다.

### 동일 추천안의 실제 결과

12월 24일 첫날, 나인브릭호텔 출발과 홍대 클럽 NB2 도착은 세 모드에서 같다. 3일 모두 12차-11과 같은 실제 추천·시간 계산 경로를 썼다. [1366과 1920 측정](../.verification/phase12-12/browser-G0L0ms/1366-routes.json) · [390과 320 측정](../.verification/phase12-12/browser-G0L0ms/390-routes.json)

| 모드 | 첫날 방문 순서 | 핀 / 주 구간 | 기본 | 직선거리와 합계 | 주 구간 도보 추정 | 첫날 자유 / 3일 방문 |
|---|---|---:|---|---|---|---|
| P | 호텔 → 클럽 | 2 / 1 | 열림 | 341m | 8분 | 312분 / 7곳 |
| P&J | 호텔 → 강강술래 홍대점 → 클럽 | 3 / 2 | 열림 | 156 + 242 = 398m | 4 + 6분 | 240분 / 9곳 |
| J | 호텔 → 강강술래 홍대점 → 홍대 벽화거리 → 클럽 | 4 / 3 | 열림 | 156 + 363 + 121 = 640m | 4 + 8 + 3분 | 180분 / 10곳 |

- 모두 마지막에 숙소 복귀 1구간이 별도다. 직선 341m, 도보 추정 8분이다. 1366 화면에서 호텔·클럽 중심은 모드와 무관하게 약도 왼쪽 위 기준 (287.39, 52.00)과 (443.06, 240.40)px이다. J의 2→3은 동남쪽 260.27px, 3→4는 북서쪽 86.95px다. 4번의 위치를 유지하고 두 선을 분리했다.
- [2일차](../.verification/phase12-12/browser-G0L0ms/1366-route-J-day2.png)는 전날 호텔을 별도 출발점으로 두고 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점으로 이어진다. 68m 근접 구간에는 번호표와 지시선을 썼다. [3일차](../.verification/phase12-12/browser-G0L0ms/1366-route-J-day3.png)의 망원한강공원 → 미정 퇴실 숙소 → 산띠는 양쪽 거리 미확인으로 남기고 산띠 → 나이키 스타일 홍대 462m만 잇는다.
- 최초 추천 2개 안을 확인했다. 미리보기 지연 중 P→J→P&J 전환, 변경 취소, 변경 저장, 다른 추천안, 같은 호텔 연박 요청, 둘째 날 산책 제외 후 재추천을 검증했다. 새 안의 첫날·셋째 날 방문 ID는 유지됐다. 양쪽 화면에서 원안 P, 다른 안 J, 수정한 안 P&J 총 6건을 재로그인한 뒤 조회했다. 각 계획의 DB 일정·방문 진행 ID, API, 화면의 세 날짜별 방문 및 구간 ID가 일치했다. 수정한 안의 P&J는 총 8곳이다. 위 표의 동일 원안 비교와 따로 집계했다.

### 화면 비교

[첨부 영역](../.verification/phase12-12/source/01_current.png) · [참고 HTML 실행](../.verification/phase12-12/sample-desktop.png) · [모바일 참고](../.verification/phase12-12/sample-mobile.png) · [GIF 확인](../.verification/phase12-12/sample-gif.png). 로컬 Chromium에서 참고 HTML의 모드·일시정지·이어서 보기·재생을 확인했다. 참고 자료의 예시 상호·수치·좌표를 코드에 옮기지 않았다. 수정 전 P&J와 J는 펼쳐서 찍었다. 아래 모드 비교는 동작 줄이기 설정의 완성본이다.

| Chromium 화면 | 수정 전 | 최종 빌드 | 언어 전환 |
|---|---|---|---|
| 1366×900 | [P](../.verification/phase12-12/browser-4zCu5H/1366-old-P.png) · [P&J](../.verification/phase12-12/browser-4zCu5H/1366-old-P&J.png) · [J](../.verification/phase12-12/browser-4zCu5H/1366-old-J.png) | [P](../.verification/phase12-12/browser-G0L0ms/1366-route-P.png) · [P&J](../.verification/phase12-12/browser-G0L0ms/1366-route-PJ.png) · [J](../.verification/phase12-12/browser-G0L0ms/1366-route-J.png) | [J 영문](../.verification/phase12-12/browser-G0L0ms/1366-route-J-en.png) |
| 1920×1080 | 별도 촬영 안 함 | [P](../.verification/phase12-12/browser-G0L0ms/1920-route-P.png) · [P&J](../.verification/phase12-12/browser-G0L0ms/1920-route-PJ.png) · [J](../.verification/phase12-12/browser-G0L0ms/1920-route-J.png) | [J 영문](../.verification/phase12-12/browser-G0L0ms/1920-route-J-en.png) |
| 390×844 | [P](../.verification/phase12-12/browser-4zCu5H/390-old-P.png) · [P&J](../.verification/phase12-12/browser-4zCu5H/390-old-P&J.png) · [J](../.verification/phase12-12/browser-4zCu5H/390-old-J.png) | [P](../.verification/phase12-12/browser-G0L0ms/390-route-P.png) · [P&J](../.verification/phase12-12/browser-G0L0ms/390-route-PJ.png) · [J](../.verification/phase12-12/browser-G0L0ms/390-route-J.png) | [J 영문](../.verification/phase12-12/browser-G0L0ms/390-route-J-en.png) |
| 320×720 | 별도 촬영 안 함 | [P](../.verification/phase12-12/browser-G0L0ms/320-route-P.png) · [P&J](../.verification/phase12-12/browser-G0L0ms/320-route-PJ.png) · [J](../.verification/phase12-12/browser-G0L0ms/320-route-J.png) | [J 영문](../.verification/phase12-12/browser-G0L0ms/320-route-J-en.png) |

일반 재생은 [PC 이동 중](../.verification/phase12-12/browser-G0L0ms/1366-route-playing.png) → [완료](../.verification/phase12-12/browser-G0L0ms/1366-route-J-done.png) → [3번 선택](../.verification/phase12-12/browser-G0L0ms/1366-route-J-select3.png), [모바일 이동 중](../.verification/phase12-12/browser-G0L0ms/390-route-playing.png) → [완료](../.verification/phase12-12/browser-G0L0ms/390-route-J-done.png) → [3번 선택](../.verification/phase12-12/browser-G0L0ms/390-route-J-select3.png)에서 비교할 수 있다.

### 검증과 남은 한계

[첨부 14개 기준](../.verification/phase12-12/source/checks.json)을 일반 앱과 별도 좌표 검사로 나눴다. [개발 서버 검사](../.verification/phase12-12/browser-M977V5/1366-routes.json) 뒤 재생 버튼을 제목 옆으로 옮기고 [프로덕션 빌드의 일반 앱](../.verification/phase12-12/finalapp.txt)에서 전체 흐름을 다시 검증했다. Chromium 159.0.8154.108에서 1366·390은 직접 입력부터 재로그인까지 각각 진행했다. 1920·320은 해당 여행을 리사이즈했다. 모바일은 터치 모사다.

| 검증 | 결과와 근거 |
|---|---|
| R01·02 | 한영 제목, 모든 날짜·모드 기본 펼침, Enter·Space 접기와 재진입, 이전 상태 유지, 다른 내역 기본 닫힘 확인 |
| R03·04·12 | 4폭 × 3모드에서 첫날 주 구간 24개 양끝 ID·방향·거리표 모두 일치. 12개 화면의 가로 넘침 0px, 우측 패널 침범 0건, 문자·화살표 겹침 0건. 약도 높이 PC 326px, 모바일 296px |
| R05·06 | [합성 시험](../.verification/phase12-12/route-cases-GD2Xac/results.json)에서 중심 간 거리 PC 74.00·222.00·148.00px, 320폭 53.24·159.73·106.49px. [제공 경로 470m](../.verification/phase12-12/route-cases-GD2Xac/supplied.png)와 직선 300m 및 도보 추정 7분을 따로 검증 |
| R07 | 키 없음·지연·거부·빈 타일 응답을 설정한 4개 차단 환경에서 외부 요청 0건. 약도·목록 정상. SDK와 외부 타일을 호출하지 않으므로 실제 장애 응답 수신이나 지도 인증은 미검증 |
| R08·09 | [중간 좌표 누락](../.verification/phase12-12/route-cases-GD2Xac/missing-middle.png), [거리만 있는 막대](../.verification/phase12-12/route-cases-GD2Xac/distances-only.png), 미정 활동, 0·1곳, [중복 위치](../.verification/phase12-12/route-cases-GD2Xac/same.png), 근접 지점, 숙소 재방문 확인. 막대 시작선을 맞춰 120m·360m가 274.16·822.50px |
| R10·11 | 늦은 이전 요청과 이동 중 화면 교체, 접기, 다시 재생, 중지, 정적 모드 확인. 1→2→3→4 재생 PC 2.829초·모바일 2.662초, 이동 표식의 서로 다른 위치 124·125개. 핀·목록·구간 동시 강조 확인 |
| R13 | 수정 전후 첫 추천안의 세 모드 방문·슬롯·시간·이동 구간, 연박과 수정 결과 일치. 6개 계획 저장·복원 일치. [구형 계획](../.verification/phase12-12/route-cases-GD2Xac/legacy-J.png)은 실제 070 화면에 합성 API 응답을 전달해 세 스타일 검사 |
| R14 | [지문과 DB 검사](../.verification/phase12-12/integrity.json). 기본 DB는 프로젝트의 `data/pnj.sqlite3`. 운영 서버에 접속하지 않고 시험마다 PNJ_DB_PATH로 별도 파일 사용. 대조 기준 377개 중 회원·검수·별도 환경 DB 6개, 이미지 47개, 관광 캐시 2개 시작·종료 지문 동일. 원본 6개와 격리 DB 5개 읽기 전용 무결성·외래키 오류 0건 |

- [백엔드 820](../.verification/phase12-12/ball.txt) + [연구 145](../.verification/phase12-12/rall.txt) = **965건 통과**. 실패·건너뜀 0건, 기존 패키지 경고 3개. 별도로 249의 합성 검사 23묶음 통과. [ESLint](../.verification/phase12-12/eslint.txt)와 [빌드](../.verification/phase12-12/finalbuild.txt) 성공. 실제 FastAPI·LangGraph·자체 MCP의 recommendation_candidates와 course_neighborhoods 경로를 확인했다. 날짜 입력은 일반 앱 시계를 썼고 외부 예보는 끈 상태다. 추천 장애와 응답 지연은 모사했다. 실물 모바일, 실제 도로 통행·실시간 길찾기와 모든 기존 회원 여행은 시험하지 않았다.
- 최초 비교 실행은 Vite 작업 위치를 바로잡아 재실행했다. 072가 종전 정적 그림 역할을 찾던 검사는 세 모드의 실제 조작 가능한 핀 ID 검사로 변경했다. 다일 검사에서 선택한 유리와 미선택을 전제한 검사를 한 계정에 이으면 075가 홈 링크를 찾지 못했다. [다일·코스](../.verification/phase12-12/finallegacy.txt)와 [기본 대화](../.verification/phase12-12/chat.txt)를 별도 격리 계정으로 실행해 모두 통과했다. 앞으로도 두 검사는 따로 실행한다. 작은 화면의 이름 생략·화살표와 복귀선 근접·막대 정렬·영어 캡처 시점을 보완했다. 아주 좁거나 밀집한 화면에서는 짧은 표식과 하단 전체 목록으로 보완한다.

### 변경 범위

- 추가 3개. `frontend/src/247_route_geometry.js` 구간 대조와 단일 축척 배치, `frontend/src/248_CourseMap.jsx` 약도·목록·재생, `frontend/tests/249_route_cases.mjs` 합성 브라우저 검사.
- 수정 12개. `frontend/src`의 012·070·184, `frontend/tests`의 014·072·243, AGENTS·README·FILE_ORDER·STUDY_GUIDE·IMPLEMENTATION_STATUS와 본 문서. 삭제 0개. 번호 대상에서 검증 산출물과 빌드는 제외했다. 서버·추천·시간 계산·아바타·원본 이미지는 변경하지 않았다. 마지막 **249**, 다음 **250**.

## Cozy Mode 1차

목적지를 고르기 전에 오늘의 기분부터 꺼낼 수 있도록 첫 화면과 대화 화면을 연결했다. [사용자가 만든 페이지](https://jack.dothome.co.kr/TP2/ex1.html)를 직접 열어 파스텔 조합, 모서리, 가벼운 그림자를 참고했다. 지시서에 적힌 별도 WebP 파일은 전달 경로에서 찾지 못했다. 첫 화면의 서울 풍경은 011에서 그리며 유리 사진은 211의 기존 승인본을 쓴다.

### 화면을 직접 비교하기

**[전후 비교 갤러리 열기](../.verification/cozy-v1/compare.html)** · 22개 화면 × 4폭. 왼쪽은 수정 전, 오른쪽은 수정 후다. 화면을 클릭하면 같은 크기의 캡처 원본이 열린다. 같은 PC의 검증 폴더에서 `browser-Em5Ct7`과 `browser-7nGDjV`를 HTML 옆에 둔다. 비교 화면 88쌍과 [원본 176장의 디코딩 및 목차 연결](../.verification/cozy-v1/gallery-test.json)을 확인했다.

| 화면 | PC 1366×900 | 모바일 모사 390×844 |
|---|---|---|
| 첫 화면 | [PC 전후](../.verification/cozy-v1/compare-1366-landing.png) | [모바일 전후](../.verification/cozy-v1/compare-390-landing.png) |
| 첫인사와 입력창 | [PC 전후](../.verification/cozy-v1/compare-1366-welcome.png) | [모바일 전후](../.verification/cozy-v1/compare-390-welcome.png) |
| 대화와 조건 입력 전체 | [PC 전후](../.verification/cozy-v1/full-chat-1366.png) | [모바일 전후](../.verification/cozy-v1/full-chat-390.png) |
| 여행 추천 | [PC 전후](../.verification/cozy-v1/compare-1366-results.png) | [모바일 전후](../.verification/cozy-v1/compare-390-results.png) |
| 사진과 추천 이유 | [PC 전후](../.verification/cozy-v1/compare-1366-cards.png) | [모바일 전후](../.verification/cozy-v1/compare-390-cards.png) |
| 저장 직후와 날짜별 요약 | [PC 전후](../.verification/cozy-v1/compare-1366-saved-detail.png) | [모바일 전후](../.verification/cozy-v1/compare-390-saved-detail.png) |
| 약도와 상세 일정 | [PC 전후](../.verification/cozy-v1/compare-1366-detail-map.png) | [모바일 전후](../.verification/cozy-v1/compare-390-detail-map.png) |
| P 미리보기 | [PC 전후](../.verification/cozy-v1/compare-1366-preview-P.png) | [모바일 전후](../.verification/cozy-v1/compare-390-preview-P.png) |
| P&J 미리보기 | [PC 전후](../.verification/cozy-v1/compare-1366-preview-PJ.png) | [모바일 전후](../.verification/cozy-v1/compare-390-preview-PJ.png) |
| J 미리보기 | [PC 전후](../.verification/cozy-v1/compare-1366-preview-J.png) | [모바일 전후](../.verification/cozy-v1/compare-390-preview-J.png) |
| 저장한 여행 목록 | [PC 전후](../.verification/cozy-v1/compare-1366-saved.png) | [모바일 전후](../.verification/cozy-v1/compare-390-saved.png) |

### 사용 흐름과 수정 내용

- 첫 화면은 웜 아이보리, 세이지, 민트와 숲색 버튼으로 정리했다. 비회원에게만 유리를 대표로 보여 준다. 로그인 후 회원의 기존 친구 또는 미선택 표식을 유지한다. 기존 서울 표지 지도는 넓은 화면의 회원 홈에 배치했다. 첫인사와 답변 입력창을 연결하고 이후 대화는 기존 52px 프로필과 서로 다른 말풍선을 유지했다.
- 로그인과 가입, 36문항 검사, 12축 성향 결과, 친구 선택과 마이페이지에 같은 초점·선택 표시와 둥근 입력창을 적용했다. 점수 막대는 기존 특성별 점수를 사용한다. 채점과 레이더 차트 좌표는 그대로다.
- 날짜와 희망 입력이 화면 아래로 밀릴 때 해당 단계로 넘어간 순간에만 최소한으로 스크롤한다. 기분 생략과 이전 답 수정은 기존 경로다. 후보가 없으면 대화와 조건 수정을 펼쳐 두고 조회 실패 때 직전 오류 원인과 입력, 재시도를 남긴다. [지속 장애 모사](../.verification/cozy-v1/browser-7nGDjV/1366-continued-outage.png).
- 사진·제목·추천 이유·날짜별 방문 순서를 함께 읽게 했다. [1개](../.verification/cozy-v1/browser-C3xjMs/30-night-mobile.png), [2개](../.verification/cozy-v1/browser-7nGDjV/cozy-1366-results.png), [3개](../.verification/cozy-v1/browser-vArRkH/1366-courses.png) 결과를 확인했다. 제안이 부족하면 차지하던 빈 열을 없애고 실제 코스 아래에서 조건 변경을 안내한다. 공통 주의사항에 옅은 버터색을 적용하고 개별 미확인·예약·날씨 근거를 유지했다. 같은 실제 방문지의 사진이 여러 안에 쓰일 수 있어 사진 출처와 지점명을 유지했다. 일러스트는 실사진과 구분한다.
- 기존 선택 버튼이 일정 합계가 있는 코스는 J, 그 외에는 P&J를 전달하는데 안내는 항상 J였다. 모든 안이 J로 시작할 때만 J 저장을 명시한다. 저장 성공·미리보기·취소·변경 저장을 구별하고, 미리보기의 이동시간 차이는 두 값이 모두 있을 때만 계산한다. 저장 목록에서 스타일, 날짜 범위, 열기를 긴 동선보다 먼저 볼 수 있다.
- 247·248의 좌표, 그림, 열린 상태와 재생·정지·재시작·장소 선택·복귀 점선을 유지했다. 011의 장식 풍경을 실제 경로로 사용하지 않는다. 약도에서 줄인 지명은 아래 방문 목록에서 확인할 수 있다.

### 홍대 첫날 대조

| 스타일 | 첫날 방문 순서 | 방문 수 | 자유시간 | 가장 긴 자유시간 | 예상 이동 |
|---|---|---:|---:|---:|---:|
| P | 나인브릭호텔 → 홍대 클럽 NB2 | 2 | 312분 | 312분 | 16분 |
| P&J | 나인브릭호텔 → 강강술래 홍대점 → 홍대 클럽 NB2 | 3 | 240분 | 164분 | 18분 |
| J | 나인브릭호텔 → 강강술래 홍대점 → 홍대 벽화거리 → 홍대 클럽 NB2 | 4 | 180분 | 83분 | 23분 |

12차-11의 합성 검증 발화와 2026-12-24~26 일정, 대화 서버 기준일 2026-12-18을 재사용했다. [PC 기록](../.verification/cozy-v1/browser-7nGDjV/1366-trace.json)과 [모바일 기록](../.verification/cozy-v1/browser-7nGDjV/390-trace.json)의 세 모드별 날짜·방문·슬롯·구간·합계가 수정 전과 각각 같았다. 위 숫자는 이 사례만의 측정값이다. 실제 교통 소요나 전체 기간 합계를 의미하지 않는다. [둘째 날](../.verification/cozy-v1/browser-7nGDjV/1366-route-J-day2.png)·[셋째 날](../.verification/cozy-v1/browser-7nGDjV/1366-route-J-day3.png)과 변경 취소, 지연 응답, 저장 후 재로그인으로 3개 계획씩 두 번을 대조했다.

### 검증과 한계

- [백엔드 820건](../.verification/cozy-v1/backend.txt), [연구 145건](../.verification/cozy-v1/research.txt), 총 965건 통과, 실패·건너뜀 0. 백엔드 의존성 경고 3건은 남았다. [ESLint](../.verification/cozy-v1/lint3.txt), [프로덕션 빌드](../.verification/cozy-v1/build3.txt) 통과.
- [격리 앱](../.verification/cozy-v1/cozy3.txt)에서 실제 FastAPI·자체 관광 MCP와 기존 추천 경로, 가입·회원 수정·계정 간 분리, 설문과 결과, 대화·재추천·스타일 변경 및 저장을 확인했다. 1366과 390에서 처음부터 재로그인까지 실행했다. 1920×1080·320×720은 같은 앱의 화면 크기 변경과 약도 조작 검증이다. [일반 코스와 대화](../.verification/cozy-v1/chat-final3.txt), [다일 여행](../.verification/cozy-v1/verify-multiday.txt), [친구와 대화 8묶음·37화면](../.verification/cozy-v1/verify-friend-chat.txt)도 통과했다. 외부 예보는 껐고, 조회 장애·503·일부 지연은 모사 후 실제 서버 복구를 확인했다.
- [측정](../.verification/cozy-v1/design-check.json)한 88개 화면의 가로 넘침과 선택창 가로 넘침은 0px. 화면에 보이는 주요 조작 요소 345개를 같은 방식으로 반복 측정했다. 44×44px 미만이 32개에서 0개가 됐다. [영어 추가 검증](../.verification/cozy-v1/browser-7nGDjV/cozy-en.json) 12화면에서 72개 조작·단계 표시의 가로 잘림 0건. [약도 합성 23묶음](../.verification/cozy-v1/route-cases-Ho81TV/results.json)과 [실제 코스](../.verification/cozy-v1/browser-7nGDjV/1366-routes.json)의 키보드·터치·동작 줄이기, 구간과 방향도 확인했다. 선택한 글자·배경 10쌍의 계산 대비는 4.72~12.59 대 1이다.
- 개발 중 249 첫 실행에서 Vite 의존성 캐시 갱신으로 504가 발생해 약도 검사 캐시를 분리했다. 재시도 안내의 JSX 닫기 오류는 빌드 단계에서 수정하고 다시 검사했다. 다일 검사가 선택한 유리와 친구 검사의 최초 미선택 조건이 충돌해 각자 새 격리 DB로 실행했다. 중간 실패와 이전 빌드 결과는 최종 통과 수에 포함하지 않았다.
- 모바일은 Chromium 모사다. 실물 단말·네이티브 키보드·스크린리더·모든 문구의 대비·실제 사용자 만족도와 외부 배포는 검증하지 않았다. 언어별 화면 구성은 확인했지만 원천 장소명 및 서버 설명에 한국어가 남을 수 있다.
- 시작 당시 지문과 대조한 기존 DB 6개 및 이미지 47개는 동일하다. DB는 읽기 전용 무결성·외래키 검사도 통과했다. [작업 범위와 보존 대조](../.verification/cozy-v1/integrity.json). 서버·추천·말투·회원 저장 정책·기존 사진과 영상·실행기는 변경하지 않았다. 기존 사용자 작업도 그대로 두었다.

### 파일과 복습

- 추가 3개. 250 화면 측정과 갤러리 생성, 251 공통·대화·코스·일정 디자인, 252 인증·성향·회원·친구 선택 디자인.
- 수정 16개. 앱 005·007·010·011·070·074·212, 브라우저 검사 014·243·249, 관리 문서 5편과 이 보고서. 삭제 0개. 생성한 검증 자료와 빌드는 집계에서 제외한다. 마지막 **252**, 다음 **253**.
- [수업 위치와 화면별 함수](../STUDY_GUIDE.md#cozy-mode-1차) · [검증 실행과 갤러리 재생성](../README.md#첫-화면에서-저장한-여행까지) · [번호 장부](../FILE_ORDER.md)

## Cozy Mode 코스 비교와 바로가기

**[수정 전후 화면 모음](../.verification/cozy-nav/compare.html)** · [PC 1366](../.verification/cozy-nav/pair-1366.png) · [PC 1920](../.verification/cozy-nav/pair-1920.png) · [모바일 390](../.verification/cozy-nav/pair-390.png) · [모바일 320](../.verification/cozy-nav/pair-320.png)

첨부 지시서 전문과 스크린샷 01·02의 긴 비교 영역, 03·04의 고정 이동과 좁은 창 가림, 05의 선택 후 일정을 대조했다. 비교 첫 화면은 **어느 날 어디에 가는지**에 집중하고 실제 선택 이후에는 기존의 전체 일정을 보인다. 서버의 추천·일정 산출과 저장 형식은 바꾸지 않았다.

### 같은 추천 두 코스로 비교

홍대 2026-12-24~26. 이전과 새 빌드가 각각 별도 계정으로 받은 두 코스의 날짜, 일차별 장소 ID·이름과 순서가 일치하는지 먼저 검사했다. 두 코스 모두 4·3·3곳이고 첫 장소는 나인브릭호텔이다. 첨부 사진의 픽셀이나 미리 만든 답을 측정에 사용하지 않았다.

| Chromium 화면 | 전체 문서 높이 전 → 후 | 높이 감소 | 첫 장소명까지 전 → 후 | 기본 노출 글자 수 전 → 후 |
|---|---:|---:|---:|---:|
| [1366×768](../.verification/cozy-nav/pair-1366.png) | 3,213 → 1,841px | 42.7% | 1,255.0 → 402.5px | 2,095 → 466 |
| [1920×1080](../.verification/cozy-nav/pair-1920.png) | 3,238 → 1,841px | 43.1% | 1,255.9 → 402.5px | 2,095 → 466 |
| [390×844](../.verification/cozy-nav/pair-390.png) | 6,170 → 2,233px | 63.8% | 1,570.1 → 607.0px | 1,986 → 279 |
| [320×720](../.verification/cozy-nav/pair-320.png) | 6,909 → 2,386px | 65.5% | 1,724.6 → 631.8px | 1,986 → 279 |

- [이전 측정](../.verification/cozy-nav/browser-jUwn3R/metrics.json) · [최종 측정](../.verification/cozy-nav/browser-Y80mFl/metrics.json) · [차이](../.verification/cozy-nav/browser-Y80mFl/delta.json). 전체 높이는 접힌 초기 상태의 documentElement.scrollHeight다. 첫 장소까지는 문서 맨 위에서 첫 일차 방문지 이름 상단까지의 CSS 픽셀이다. 사진 캡션은 세지 않았다. 수정 전 0/4, 후 4/4 화면에서 첫 장소명이 완전히 보였다. 가로 넘침은 4폭 모두 0px다.
- 글자 수는 추천 영역의 innerText에서 공백을 제외한 문자 수다. PC는 두 열, 모바일은 선택된 비교 탭 한 열의 기본 노출량이다. 숨은 설명과 다른 탭을 모두 읽을 때의 글자 수나 실제 독서 시간과 구별한다. PC 77.8%, 모바일 86.0% 감소했다. 장소명은 1.04rem으로 두고 코스별 내부 스크롤을 만들지 않았다. 1366에서 두 열의 각 일차 시작 차이는 모두 0px였다.

### 사용 방법과 검증 화면

| 장면 | PC | 모바일 |
|---|---|---|
| 추천 비교 | [2열](../.verification/cozy-nav/browser-Y80mFl/1366-compare.png) · [3열](../.verification/cozy-nav/browser-TSZ0dT/1366-courses.png) | [2개 탭](../.verification/cozy-nav/browser-Y80mFl/390-compare.png) · [3개 탭](../.verification/cozy-nav/browser-TSZ0dT/390-courses.png) |
| 장소 하나 펼치기 | [제안 시각·소개·지도](../.verification/cozy-nav/browser-Y80mFl/1366-opened.png) | [터치로 펼침](../.verification/cozy-nav/browser-Y80mFl/390-opened.png) |
| 바로가기 | [고정 메뉴](../.verification/cozy-nav/browser-Y80mFl/1366-shortcut.png) · [수정](../.verification/cozy-nav/browser-Y80mFl/1366-edit.png) | [접이식 메뉴](../.verification/cozy-nav/browser-Y80mFl/390-shortcut.png) · [수정](../.verification/cozy-nav/browser-Y80mFl/390-edit.png) |
| 선택 후 | [저장 완료](../.verification/cozy-nav/browser-Y80mFl/1366-selected.png) · [약도](../.verification/cozy-nav/browser-Y80mFl/1366-day-detail.png) | [저장 완료](../.verification/cozy-nav/browser-Y80mFl/390-selected.png) · [약도](../.verification/cozy-nav/browser-Y80mFl/390-day-detail.png) |
| 복원과 예외 | [복원](../.verification/cozy-nav/browser-Y80mFl/1366-restored-J.png) · [저장 실패](../.verification/cozy-nav/browser-Y80mFl/1366-save-failed.png) | [복원](../.verification/cozy-nav/browser-Y80mFl/390-restored-J.png) · [조회 장애](../.verification/cozy-nav/browser-Y80mFl/390-continued-outage.png) |

- PC는 추천 수에 따라 1~3열로 표시한다. 같은 일차는 가장 긴 열에 맞추며 장소를 열어도 다음 날짜가 정렬된다. 좁은 화면은 추천 탭에서 보던 일차를 이어 간다. 방문은 코스·일차·순번으로 구분해 한 코스의 열린 장소를 바꿔도 다른 코스는 유지한다. 펼친 장소의 사진과 이용 조건, 대체 그림 표시, 지도, 체류·이동과 운영 확인 범위를 함께 읽을 수 있다.
- 이유·날씨·조건·숙소·주의·출처·시간과 재추천 변경은 해당 정보가 있을 때만 제공한다. 마우스나 포커스로 요약, 클릭·터치·Enter·Space로 본문, 재클릭·닫기·Esc로 접기. 공통 근거는 같은 항목만 합치고 숙소 미정, 입장·안전, 필수 확인과 실패는 짧게 남겼다. 요청한 자유일과 미편성을 구별한다. ‘둘째 밤 숙소 미정’은 선택지로만 이동한다.
- 1280px부터 왼쪽 고정 메뉴, 그보다 좁으면 상단 접이식 메뉴다. 위·아래는 문서 양 끝, 일차는 비교 행 또는 상세의 날짜 탭과 약도 위치로 이동한다. 대화가 있는 화면에만 날짜·여행지·기분 수정, 친구 변경, 다시 추천을 제공한다. 수정은 이전 결과를 유지하는 초안으로 시작한다. ‘수정 이어가기’를 눌러야 원래 입력 단계로 돌아간다.
- ‘이 코스 선택’ 직전 실제 저장 모드를 보인다. 현재 모드 계산이 있는 코스는 J, 해당 계산이 없는 기존 형식은 종전대로 P&J다. 스타일 미리보기와 변경 저장은 별개다. 선택 직후와 재조회 때는 비교의 접힘 상태가 전달되지 않는다. 장소는 기본 펼침이며 약도의 기존 수동 접힘과 애니메이션을 유지한다.

### 검증과 보완

- 처음에는 고정 메뉴가 약도 왼쪽을 덮고 320px에서 첫 장소가 잘렸다. 메뉴 너비와 좌우 여백을 확보하고 긴 대화 내용을 비교 뒤로 옮겼다. 모바일에서 추천으로 돌아올 때 이전 상세가 내려간 뒤 현재 후보 ID를 기다려 탭을 검사하도록 고쳤다. 일차별 날씨만 있는 응답에도 날씨를 연결했다. 같은 입·퇴실 안내는 중복 제거하되 휴일 예외는 보존했다.
- **일반 앱**. [014·243·253 실행](../.verification/cozy-nav/app4.txt) · [PC 조작](../.verification/cozy-nav/browser-Y80mFl/1366-actions.json) · [모바일 조작](../.verification/cozy-nav/browser-Y80mFl/390-actions.json). Chromium 159, 프로덕션 빌드, 격리 SQLite, 합성 회원, 실제 FastAPI·자체 MCP·기존 추천 그래프. 1366과 390에서 대화·숙소 확인·재추천·일차 수정·선택·스타일 변경·취소·재로그인을 수행했다. 1920·320은 같은 앱의 창 크기를 바꿔 확인했다. 코스·장소·이유·날씨·메뉴 탐색과 수정 취소·친구 선택창 Esc 중 쓰기 요청은 두 환경 각각 0건이었다. 입력 초안을 보존했고 빠른 이중 선택 시 실제 저장 POST는 한 번이었다. 새 추천에서 선택한 ID와 실제 저장 요청도 대조했다.
- [PC 약도 기록](../.verification/cozy-nav/browser-Y80mFl/1366-routes.json) · [모바일 기록](../.verification/cozy-nav/browser-Y80mFl/390-routes.json) · [재조회](../.verification/cozy-nav/browser-Y80mFl/390-trace.json). 같은 원안의 일차별 방문 수는 P 2·2·3, P&J 3·3·3, J 4·3·3이었다. 날짜 탭·좌표·방향·숙소 복귀·정지·다시 보기·동작 줄이기와 지연 응답·미리보기 취소를 확인했다. 각 환경에서 3개 저장 계획의 재로그인 후 응답이 저장본과 일치했다.
- [당일·추가 대화](../.verification/cozy-nav/chat4.txt) · [서버 응답 대조](../.verification/cozy-nav/browser-X64Q2Q/travel-chat-browser.json) · [3개 다일 코스와 친구 변경](../.verification/cozy-nav/multi4.txt). 실제 0건(지역·회피 조건), 1건(야간 활동), 2건(홍대), 3건(전시·다일)을 확인했다. 로그인, 36문항·12축, 재검사, 타 회원 접근 차단, 친구 변경, 실제 방문별 이미지와 추천 근거도 검사했다. [Cozy 88화면](../.verification/cozy-nav/browser-Y80mFl/cozy.json)과 [영어 전환 12화면](../.verification/cozy-nav/browser-Y80mFl/cozy-en.json)에서 측정한 가로 넘침·검사 대상 버튼 잘림은 0건이다. 이 묶음의 1366 화면은 기존 900px 높이이며 위 전후 수치와 별도다.
- **모의·합성**. 저장·추천 503과 연속 조회 장애·보류는 브라우저에서 응답을 대체하고 복구 후 실제 서버로 재시도했다. [258 비교 46묶음](../.verification/cozy-nav/compare-cases-5Pzqn5/results.json) 전부 통과. 한영·4폭·1/2/3개·1/3/7일·일수 차이·중복 방문·긴 이름·키보드·터치·공통 행·미정·취소 없는 열람·440px 높이에서 7일차와 양 끝 이동을 확인했다. [249 합성 약도 23묶음](../.verification/cozy-nav/route-cases-RwBzK4/results.json) 통과.
- **회귀**. [백엔드](../.verification/cozy-nav/backend.txt) 820건(의존성 경고 3건) + [연구](../.verification/cozy-nav/research-all.txt) 145건으로 965건 통과, 실패·건너뜀 0건. [ESLint](../.verification/cozy-nav/lint-verify.txt)와 [빌드](../.verification/cozy-nav/build-final.txt) 통과. 브라우저 검사는 965건과 별도다.
- **보호와 한계**. [작업 전후 대조](../.verification/cozy-nav/integrity.json)에서 기존 DB 6개는 읽기 전용 무결성·외래키 검사 정상, 이미지 47개와 함께 SHA-256 동일. 기존 추천·관광·회원·캐릭터 데이터 및 실행기를 수정하지 않았다. 실물 스마트폰과 실제 가상 키보드, Safari·Firefox, 외부 실시간 날씨와 모든 원격 사진의 응답, 실제 사용자 만족도는 미검증이다. 모바일은 Chromium 터치 모사다. 일부 장소 원자료와 서버 설명은 영어 UI에서도 한국어로 남는다.

### 파일과 인계

- 신규 6개. 253 실앱 측정, 254·255 바로가기와 반응형 스타일, 256·257 비교와 일차 정렬, 258 합성 비교. 마지막 **258**, 다음 **259**.
- 수정 16개. 앱 005 스타일 연결, 070 상세·입퇴실·일차 이동, 074 결과·편집·저장 경계, 183 조건 펼침. 검사 014 실행 옵션, 075·240 방문별 사진과 탭, 243 선택·복원, 249·250 새 스타일과 화면 측정. 관리 문서 5편 및 이 보고서. 삭제 0개. 자동 생성 DB·로그·캡처·비교 HTML과 빌드 출력은 제외했다.
- [실행 방법](../README.md#첫-화면에서-저장한-여행까지) · [수업과 적용 함수](../STUDY_GUIDE.md#cozy-mode-코스-비교와-바로가기) · [번호와 경로](../FILE_ORDER.md). 비교 화면과 자료는 이 PC의 `.verification/cozy-nav/`에 있으며 외부로 전송하지 않았다.

## Cozy Mode 2차

[수정 전후 화면과 여행중 수정 과정](../.verification/cozy-v2/index.html) · [32개 검수 항목별 근거](../.verification/cozy-v2/qa-results.json) · [측정 원자료](../.verification/cozy-v2/comparison.json) · [변경 내역과 보호 자료 대조](../.verification/cozy-v2/integrity.json)

### 어떤 점이 달라졌나

- 동봉한 TXT 전문과 01~05 이미지, C01~C32를 확인했다. 이전 비교에서는 비슷한 경고와 이유가 여러 번 나왔고 상세에서는 조건 개수에 따라 오른쪽에 긴 열이 생겼다. 새 비교 화면은 일차·순번·장소명과 선택 동작이 중심이다. 추천 제목에 연한 색 띠, 일차에 날짜, 펼치기 버튼에 원형 번호와 그림자·방향 표시를 쓴다. 각 날짜의 `ol/li`가 1부터 시작한다. 긴 이름은 줄바꿈한다.
- 숙소 선택과 중요한 미확인 사항은 처음부터 짧게 남긴다. 날씨·공통 조건·주의와 코스별 이유·출처는 클릭, 터치, 키보드로 읽는다. 한 곳만 열어도 코스를 선택하거나 다시 추천하지 않는다. 저장 상세에서는 여행을 다시 열 때마다 **말씀하신 조건**을 닫고 같은 여행의 날짜 이동으로는 바꾸지 않는다. 사진·방문 정보·일차 요약과 약도는 펼친다. 중복 구간 설명은 ‘구간별 거리’에서 읽고 약도를 그릴 수 없는 경우 구간 정보를 바로 보여 준다.
- 1280px 이상은 왼쪽 고정, 미만은 하단 고정 한 벌이다. 일차·추가 입력·편집 위치로 이동하고 보고 있는 항목을 표시한다. ‘여행중 수정’은 항상 밖에 두고 하단 메뉴에는 상하 이동을 넣지 않는다. 부유 효과는 버튼 자체를 움직이지 않고 5.2초 왕복으로 그림자와 아이콘만 최대 2px 움직인다. 정지 버튼, 포커스·호버·누름 및 동작 줄이기를 지원한다.
- 실제 일정의 늦은 숙소 복귀는 재입실 안내, 변경 미리보기는 놀람, 예보·이용 확인은 생각, 일반 이동 안내는 소개를 쓴다. 유리의 ‘해야 해요!’는 노란 안내 안에만 적용했다. 나머지는 펼쳐 읽는다. 다른 친구는 본인의 이미지로 유지한다. 실시간 기상 예보나 늦은 입실 가능 여부를 확인한 것으로 표현하지 않는다.

### 여행중 수정의 범위와 저장

기존의 조건 수정과 재추천은 이전 제안을 바탕으로 새 코스를 찾고, 245는 원안의 스타일별 일정을 계산한다. 여행 시작 후 특정 미방문만 바꾸고 진행 기록과 함께 검산하는 경로가 부족했다. 두 입력 화면 모두 261 → 본인 전용 `POST /api/travel/edit` → 260을 거친다.

1. **친구와 대화하기**는 현재 친구·기준일·방문 순서를 보여 주는 수정 전용 대화창이다. **여기서 바로 수정**은 PC 옆 패널, 모바일 하단 입력창이다. 바탕의 대화와 입력을 유지한다. 이전 대화에서 확인하여 원안에 남긴 구조화 조건을 쓴다. 대화 원문을 다시 불러오거나 여행중 수정 문장을 회원 DB에 기록하지 않는다.
2. 화면 일차는 검색 기준으로만 사용한다. 다녀온 곳과 건너뛴 곳, 명시적 방문 완료 답, 고정 약속·숙소·교통, 범위 밖 날짜를 먼저 검사한다. 애매하면 방문 지점 또는 대상을 묻는다. 여러 날짜, 부정 표현, 오전·오후 불일치, 중복된 방문 ID 등 안전하게 구분할 수 없는 입력에서는 덮어쓰지 않는다. GPS는 요청하지 않는다.
3. 신규 원안에 067·241이 남긴 공개 후보 범위와 조건을 260이 다시 검사한다. 최초 추천은 기존 FastAPI·LangGraph·054/053 stdio MCP로 수행한다. 검증 여행에서 공개 후보 조회가 9·361·414건, 주변 조회가 두 번 각 0건이었다. 호출별 개수라 합산하지 않는다. 부분 변경은 053의 같은 로컬 장소·이동 자료를 읽으며 전체 추천을 다시 요청하지 않는다. 비용 한도가 있으면 다른 방문과 다른 날의 지출을 보존한다. 실내 여부, 이용 가능 시간과 복귀를 확인하지 못한 경우의 대안은 따로 동의를 받는다.
4. 245의 이동·시각 배정과 일차 합계를 재사용한다. 바뀌지 않은 방문의 시작·종료 시각, 다른 날의 편성과 방문 진행 순서를 대조한다. 248은 적용한 일정의 실제 장소와 구간을 다시 그린다. 스타일을 바꿀 수 있는 여행은 수정 원안에서 다시 계산한다. 진행을 기록한 뒤에는 원래 정책대로 스타일은 잠긴다. 스타일 미리보기 중에는 동시에 수정할 수 없다.
5. 미리보기는 읽기 전용이다. 저장 시 소유자·계획 버전·진행 revision·재계산한 변경 내용의 지문을 확인한다. 비교 단계는 임시 ID만 교체하며 만료 시간을 연장하지 않는다. 2안을 적용하면 해당 탭에 남고, 1안과 영구 여행은 유지된다. ‘이 코스 선택’에서 기존 069의 저장 정책을 따른다. 저장 여행의 ‘변경 저장’은 같은 여행의 버전과 진행 상태를 함께 갱신한다. 실패하면 문장을 유지하고, 이미 반영됐을 가능성이 있는 버전 충돌은 다시 열어 확인한다.

### 같은 여행에서 확인한 실제 변경

12월 24~26일 서울 여행의 둘째 날에 점심까지 다녀왔고 오후 산책만 실내로 바꾸고 싶다고 두 방식으로 요청했다. 해당 지역·시각·앞뒤 이동을 함께 만족하는 실내 확인 후보가 없어 **원안 유지**로 답했다. ‘카페로 다시 찾기’를 따로 누른 뒤에만 **상수동 카페거리 → 비하인드(B-hind)** 변경안을 받았다. 실내 좌석이나 해당일 영업은 미확인이다. 직접적인 실내 교체 성공은 합성 자료로만 확인했다.

|둘째 날 비교|실제 P · 1366px|실제 J · 390px|
|---|---|---|
|방문 수와 시각|2곳. 산책 16:35~17:20 → 카페 16:36~17:21|3곳. 산책 16:53~17:38 → 카페 16:58~17:43|
|유지한 방문|테이스티버거 15:23~16:23|같은 식사와 라멘트럭 상수본점 18:32~19:32|
|숙소 출발 포함 직선거리 합|683 → 759m|829 → 1,084m|
|계획상 도보 이동|15 → 16분|19 → 23분|
|체류 / 완충 / 대기|105 / 20 / 0분 유지|165 / 30 / 0분 유지|
|자유시간|145 → 144분|71 → 67분|
|진행 및 저장|앞선 3곳 방문 처리, 재로그인 일치|앞선 5곳 방문 처리, 재로그인 일치|

약도의 번호 구간만 합친 J형 469m에 숙소 출발 615m를 더한 수치다. 도로 실측이나 실시간 교통 정보로 볼 수 없다. 실제 J의 저녁은 기존 방문이며 예약 증빙은 없다. 실제 P에는 저녁 방문이 없었다. 두 방식의 같은 원안별 변경안과 지문은 일치했다. 두 폭 모두 취소 후 재로그인까지 원본 동일, 미리보기 단계 영구 변경 0회, 저장 실패를 주입한 뒤 연속 클릭 재시도에서는 확정 요청 1회·버전 +1을 확인했다. 첫날과 셋째 날의 일정을 전체 비교했고 재로그인 후 서버 응답과 둘째 날 약도 ID를 대조했다.

### 같은 내용의 수정 전후 비교

선택 전은 `.chat-results`, 선택 후는 `.trip-guide`의 보이는 텍스트에서 공백을 제외했다. 문서 높이는 전체 `scrollHeight`, 첫 장소는 문서 상단부터 첫 방문 버튼의 이름 또는 상세 방문 본문의 첫 장소명까지의 CSS px다. 날짜 및 방문 ID·순서가 같은 2안 각 10곳과 첫 번째 J 상세로 한정했다. 모바일은 탭 한 개가 보인다. 상세에서는 약도를 펼쳐 두므로 첫 상세 방문명까지는 스크롤이 필요하다.

|화면|크기|노출 글자 수|감소|첫 장소까지 px|문서 높이 px|
|---|---|---|---|---|---|
|비교|1366×768|466 → 356|23.6%|402.5 → 392.5|1841 → 1757|
|비교|1920×1080|466 → 356|23.6%|402.5 → 392.5|1841 → 1757|
|비교|390×844|279 → 212|24.0%|607.0 → 509.2|2233 → 2085|
|비교|320×720|279 → 212|24.0%|631.8 → 509.2|2386 → 2213|
|비교|1279×720|466 → 356|23.6%|460.8 → 390.8|1900 → 1803|
|비교|1280×720|466 → 356|23.6%|400.8 → 390.8|1840 → 1755|
|상세|1366×768|5886 → 3916|33.5%|1797.8 → 1521.4|10981 → 8552|
|상세|1920×1080|5886 → 3916|33.5%|1792.0 → 1515.5|10841 → 8546|
|상세|390×844|5878 → 3908|33.5%|3440.6 → 2080.1|17222 → 13570|
|상세|320×720|5867 → 3897|33.6%|3776.6 → 2223.7|18861 → 14396|
|상세|1279×720|5873 → 3903|33.5%|1851.9 → 1515.5|10901 → 8594|
|상세|1280×720|5886 → 3916|33.5%|1821.6 → 1521.4|11389 → 8575|

장소명은 비교 16.64px, 상세 19.2px 그대로다. 6종 폭의 비교·상세 가로 넘침은 전후 0px, PC 왼쪽 메뉴와 본문의 측정상 교차는 0건이다. 모바일에서는 고정 메뉴 높이와 하단 안전 여백을 반영하고 끝까지 이동 및 버튼 조작을 확인했다. 스크롤 도중 화면 아래로 지나가는 모든 픽셀의 겹침까지 측정한 것은 아니다.

### 검수표와 실행 결과

- [C01~C32 검수표](../.verification/cozy-v2/qa-results.json)에는 확인 방식과 제한을 각각 적었다. 이 검수표와 자동 테스트 개수는 별도다. **앱**은 Chromium 159, 프로덕션 빌드, 격리 FastAPI·SQLite와 일반 추천 경로다. **합성**은 임의 장소·운영 근거, **통제**는 시험 중의 응답 지연·실패·안내 조건이다.
- [서버](../.verification/cozy-v2/backend7.txt) 기존 820 + 신규 33 = 853 통과, [연구](../.verification/cozy-v2/research2.txt) 기존 145 통과. 기존 965·신규 33, 합계 **998 통과, 실패 0, 건너뜀 0**. 연구는 앱 가상환경의 연구 의존성이 없어 기존 연구용 Python으로 재실행했다. 서버 경고 3건은 남는다. [ESLint](../.verification/cozy-v2/lint10.txt) 및 [빌드](../.verification/cozy-v2/build7.txt) 성공. JS 510.13kB 묶음 크기 경고가 있다.
- [C01~C15 화면과 내비게이션](../.verification/cozy-v2/browser-2LinEk/1366-actions.json) · [모바일 조작](../.verification/cozy-v2/browser-2LinEk/390-actions.json) · [합성 비교 49묶음](../.verification/cozy-v2/compare-cases-3PmKGO/results.json). 기존 46과 방문 수 2·1·4, 4~6일, 경계·가로·동작 줄이기 3묶음이다. 1~7일, 7일차까지 메뉴와 터치, 긴 한영 이름과 반복 방문을 확인했다. [약도 23묶음](../.verification/cozy-v2/route-cases-XOua99/results.json)과 실제 스타일별 경로·재생·위치 복원도 통과했다.
- [C16~C18 안내와 실제 통합 실행](../.verification/cozy-v2/app7.txt) · [Cozy 88화면](../.verification/cozy-v2/browser-2LinEk/cozy.json) · [영어 12화면](../.verification/cozy-v2/browser-2LinEk/cozy-en.json). 실제 변경 미리보기의 놀람과 저장한 여행의 생각 표정 외에 늦은 입실·일반·예보 미확인·안내 없음은 화면 입력 자료를 통제했다. 영어와 민을 확인하고 유리로 복원했다.
- [C19~C31 P형 변경](../.verification/cozy-v2/browser-2LinEk/1366-edit.json) · [J형 변경](../.verification/cozy-v2/browser-2LinEk/390-edit.json). 등록·계정 전환, 임시안 취소와 적용, 저장 후 진행, 뒤로가기와 늦은 응답 무시, 실패·재시도, 변경 후 재로그인과 약도를 검사했다. 실제 P&J의 전환·저장·복원과 별도로, **고정 저녁 유지 실내 교체, 다음 카페만 빼고 숙소 복귀, 자정 넘긴 편의점 경유의 가능·불가, 예약 충돌, 세 스타일의 부분 수정 저장, 일·전체 예산 경계**는 262의 통제된 후보로 검증했다.
- [별도 실앱 회귀](../.verification/cozy-v2/other6.txt)는 072·075·240의 실제 0·1·2·3개 결과, 약속과 회피, 다일 밤 일정, 가입·성향·추가 대화·재로그인·타인 계획 404를 확인했다. 이 실행 후 마지막 임시 방문을 제외한 경우의 종료 상태와 짧은 수정창을 추가 보완하고 서버 전체 및 259 포함 통합 검사를 다시 수행했다.
- C32의 [전후 자료](../.verification/cozy-v2/index.html)는 PC·모바일 화면과 원본 링크를 제공한다. 기존에 나온 수치를 가져오지 않고 [수정 전](../.verification/cozy-v2/browser-q2fTDx/compare.json)과 [수정 후](../.verification/cozy-v2/browser-2LinEk/compare.json)를 같은 방법으로 다시 측정했다.

### 중간에 발견해 바로잡은 사항

- 과거 카드·지도 검사에서 접힌 내용까지 항상 화면에 있다고 가정하던 부분은 본문을 열어 실제 거리·근거를 대조하도록 했다. 약도 자동 재생은 첫 노출 시점을 먼저 검사한다. 초기 당일 코스 검사에서 해석 모델과 사전의 자료형이 달라 실패한 3건을 수정했다.
- 240에서 선택한 유리를 같은 계정의 075가 기본 친구로 찾던 검사, 7일차 이동 전에 다음 동작이 시작되던 검사를 고쳤다. 현재 선택한 이름, 이동 후 포커스 및 제목 위치를 확인한다.
- 모바일에서 추천 2를 임시 적용하면 1로 돌아갈 수 있어 수정한 탭을 유지했다. 이전 결과와의 차이는 낡은 정보가 되므로 비웠다. 짧은 화면에서 수정 문장 아래 확인 버튼이 보이지 않아 입력·결과 본문만 스크롤하도록 조정했다. 최종 진행 상태에는 남은 방문이 하나도 없는 경우도 반영했다.

### 변경 파일 및 보존 범위

- 신규 4개. 259 화면 측정·통합 조작, 260 서버 부분 변경, 261 공통 수정창, 262 합성·저장 회귀. [번호·경로·수업 자료](../FILE_ORDER.md) · [코드 읽는 순서](../STUDY_GUIDE.md#cozy-mode-2차--여행-도중-한-곳만-바꾸기).
- 수정 28개. 서버 004 API, 067·241 후보와 조건, 069 선택·진행, 245 변경 일차 재구성. 화면 011 아이콘, 070 상세, 074 비교·임시 변경, 183 근거, 212 친구 안내, 248 구간, 254·255 바로가기와 수정창 스타일, 256·257 일차·장소와 정보. 검사 014 격리 출력, 072·075 상세·친구, 243 모드와 실앱 연동, 249 약도, 253 바로가기, 258 합성 레이아웃. 관리 문서 5개와 이 보고서 1개. **삭제 0개**, 마지막 **262**, 다음 **263**. 첨부 추출본·로그·캡처·빌드·검증 DB와 HTML 등 자동 산출물은 별도다.
- 시작 시 기록한 파일 391개 중 수정 대상 외 363개의 SHA-256이 일치했다. 기존 회원·검수·별도 실행용 DB 6개 모두 읽기 전용 무결성 검사 정상, 외래키 오류 0건. 이미지 48개는 src 46개와 기존 public 사본 2개다. 원본·기존 검증 자료·발표 자료를 편집하지 않았다. 외부 원천 데이터와 모델 전체를 새로 지문 검사한 것은 아니다.

### 남은 범위

- 자유 문장 전체를 이해하는 범용 일정 편집기는 아니다. 한 번에 한 일차의 한 방문을 중심으로 교체·제외하고, 정해진 야간 활동 뒤 숙소 복귀 전 편의점 추가를 제한적으로 처리한다. 순서 고정 전용·숙박 전용·시간 근거가 없는 날, 후보 조건이 남아 있지 않은 구버전 저장본은 임의로 다시 만들지 않는다. 구버전은 시각·원안이 충분하면 방문 제외만 가능하다.
- 실제 후보 부족은 남는다. 방문 가능성을 높이려면 실내 좌석, 심야 운영·귀환 교통 등 별도 근거가 필요하다. 실물 기기·운영체제 가상 키보드·다른 브라우저·실시간 예보·외부 사진 원격 응답·실제 사용자 만족도는 검증하지 않았다. 통신이 끊긴 정확한 순간의 서버 반영 여부는 다시 조회하여 판단해야 한다.

## Cozy Chat

### 여행중 수정으로 친구와 대화하기

**결론** 2026년 12월 21~23일 마포구 J형 ‘음악과 춤 · 강강술래 홍대점’의 1일차 라이즈오토그래프컬렉션을 포함하는 일정을 격리 계정에서 실제 추천으로 얻었다. 같은 원문으로 나인브릭호텔 외관을 확인했고, 변경안을 취소하면 원안이 남았다. 별도 확정 시험에서는 숙소와 연결 구간을 한 번만 저장한 뒤 재로그인해 같은 여행을 확인했다.

[수정 전후 화면 72장](../.verification/cozy-chat/index.html) · [첨부 QA 14건별 관찰과 쓰기 횟수](../.verification/cozy-chat/qa-results.json) · [수정 전 응답 8건](../.verification/cozy-chat/browser-vyzYJR/before.json) · [최종 빌드 응답·날짜별 전후 수치](../.verification/cozy-chat/browser-beySGh/chat.json)

#### 1. 사용자가 본 오류와 최초 실패 위치

1. 첨부 지시서와 오류 사진, 한 대화창의 세 장면을 그린 시안, JSON 14건을 확인했다. 기존 두 진입 방식은 이번 지시로 교체했다. 사용자 DB에 접속해 여행을 조작하지 않고 동일한 여행명·기간·스타일·숙소의 검증 여행을 만들었다. 원 계정의 성향과 모든 다른 방문까지 같다고 가정하지 않았다.
2. 1366px와 390px에서 숙소 선택 여부와 띄어쓰기 여부를 교차했다. 8회 모두 구형 261의 미리보기에서 `POST /api/travel/edit` 요청이 도착했다. 004가 인증 후 260의 일반 방문 변경으로 넘겼다. 숙소 지정을 한 4회는 `focus`의 보호 판단에서 “방문 기록·숙소·고정 약속·핵심 장소는 유지해요. 다른 방문을 선택해 주세요.”가 반환됐다. 미지정 4회는 “어느 방문을 바꿀까요? 한 곳만 골라 주세요.”였다.
3. 호텔 **조회** 의도를 먼저 분리하지 않아 숙소 **교체**의 제한이 적용됐다. HTTP 200 응답 안의 `ask=target`을 같은 폼에 다시 표시했다. 호텔·사진 검색은 실행되기 전이었다. [PC 오류](../.verification/cozy-chat/browser-vyzYJR/1366-v2-before-true-exact.png) · [모바일 오류](../.verification/cozy-chat/browser-vyzYJR/390-v2-before-true-exact.png)
4. 이제 PC 왼쪽과 모바일 하단의 여행중 수정에서 현재 여행을 유지한 채 261의 대화창이 열린다. 현재 친구·여행과 첫 인사, 입력·전송·닫기부터 보인다. 사용자 말, 처리 상태, 질문과 응답이 순서대로 쌓인다. 비교 중 코스가 모호하면 한 번 묻고 원 요청을 이어서 처리한다. 창을 닫으면 대화가 사라진다. 앱의 채팅 내용을 장기 저장하거나 관광 MCP로 보내지 않는다.

#### 2. 사용자의 원문에 대한 실제 답

> 호텔은인터넷에 사진이 있는 곳들만 추천해줘
>
> 공개 사진이 있는 호텔이에요. 빈방과 요금은 호텔에 확인해 주세요.

- [PC 실사진](../.verification/cozy-chat/browser-beySGh/1366-v2-photos.png) · [모바일 실사진](../.verification/cozy-chat/browser-beySGh/390-v2-photos.png) · [처음 열기](../.verification/cozy-chat/browser-beySGh/390-v2-open.png) · [응답 대기](../.verification/cozy-chat/browser-beySGh/1366-v2-sending.png)
- 원문과 “호텔은 인터넷에 사진이 있는 곳들만 추천해 줘”의 결과가 같았다. 와이파이나 촬영 명소 조건은 추가되지 않았다. 1일차 야간 활동인 홍대 클럽 NB2가 거리 기준이다. **2km 안에서 실사진과 조건을 통과한 1곳은 마포구 나인브릭호텔**이다. 직선 약 341m, 도보 추정 8분. 사진과 출처, 지역, 근거는 같은 카드에 표시한다. 객실·가격·공실·예약은 별도로 확인해야 한다.
- 기존 지점 ID `kto:2918636`의 [한국관광공사 TourAPI 원본](https://tong.visitkorea.or.kr/cms/resource/14/4138614_image2_1.jpg)을 확인했다. [원본 확인 기록](../.verification/cozy-chat/photo/ninebrick.json)에 HTTP 200, JPEG 940×627, 172,369바이트, 디코딩과 지문이 있다. 공공누리 제1유형의 건물 외관이다. 원본 그대로 1장 보관하고 180에 별도 등록했다. 시안 사진, 다른 호텔 사진, 객실 사진으로 대체하지 않았다.
- “범위 넓히기”로 반경 10km까지 넓히자 나인브릭호텔, 아늑 호텔 영등포, 아늑 호텔 앤 스파 서울 종로 안국 A, 호텔국도, 아늑 에어 개봉 총 5곳을 확인했다. 이는 공개 사진으로 볼 수 있는 후보 수다. 모두 기존 시간표에 넣을 수 있다는 보장은 없다.
- “두 번째 호텔 사진만 보여줘”는 [아늑 호텔 영등포의 사진만 열었다](../.verification/cozy-chat/browser-beySGh/390-v2-photo-only.png). “두 번째 호텔 사진 좀 더 보여줘”에는 “아늑 호텔 영등포의 다른 공개 사진은 확인되지 않아요. 기존 사진을 참고해 주세요.”라고 답했다. “좀 더 가까운 데는?”은 거리순으로 정리했다. “아까 두 번째 호텔로 해줘”는 입실 기준 21:00이 기존 16:00과 맞지 않아 [다른 후보를 제안했다](../.verification/cozy-chat/browser-beySGh/390-v2-second.png).
- [첫 추천의 실제 MCP 호출](../.verification/cozy-chat/browser-beySGh/1366-trace.json)에서 073 그래프와 054·053의 `recommendation_candidates` 3회가 각각 9·361·414건, `course_neighborhoods` 2회가 각각 0건이다. 중복 가능한 단계별 호출 수치다. 여행중 수정은 서버에서 같은 공개 장소 자료를 053·237을 통해 직접 읽는다. 매 발화마다 외부 인터넷 이미지 검색이나 별도 MCP 세션을 열지 않는다.
- 등록 장소 ID, 원본 주소·출처·허용된 이용 유형, 캐시 파일의 지문과 형식을 대조한다. 261은 브라우저에서 열리는 사진만 순번에 포함한다. 후보 없음, 자료 조회 실패, 개별 사진 오류를 구별한다. 사진 필수 조건은 검색 확대 후에도 유지한다.

#### 3. 제안부터 확정까지

[PC 변경안](../.verification/cozy-chat/browser-beySGh/1366-v2-proposal.png) · [모바일 변경안](../.verification/cozy-chat/browser-beySGh/390-v2-proposal.png) · [첫날 지도](../.verification/cozy-chat/browser-beySGh/1366-v2-route-1.png) · [다음 날 지도](../.verification/cozy-chat/browser-beySGh/1366-v2-route-2.png) · [저장 후](../.verification/cozy-chat/browser-beySGh/390-v2-saved.png) · [재로그인 후 현재 숙소](../.verification/cozy-chat/browser-beySGh/320-v2-current.png)

실제 선택한 호텔은 **라이즈오토그래프컬렉션 → 나인브릭호텔**이다. 1일차 16:00~16:30 입실 제안, 하하&김종국의 401정육식당, 상수동 카페거리, 홍대 클럽 NB2 순서를 유지했다. 심야에 새 숙소로 돌아오고 다음 날 그곳에서 출발하도록 연결했다. “13:00까지 쉬려면 12:00 이후 퇴실이 가능한지 확인해 주세요.”를 표시했다. 늦은 퇴실이나 심야 재입실은 미확인이다.

| 날짜 | 방문 수 | 체류 | 구간 직선 합계 | 예상 이동 | 완충 | 자유시간 | 시작~종료 |
|---|---:|---:|---:|---:|---:|---:|---|
| 12/21 | 4 | 275분 | 1,409 → 1,318m | 31 → 30분 | 40분 | 172 → 173분 | 16:00~익일 00:38 |
| 12/22 | 3 | 165분 | 1,005 → 936m | 22 → 21분 | 30분 | 68 → 68분 | 15:00 → 15:01 출발, 19:45 종료 |
| 12/23 | 3 | 160분 | 미확인 | 미확인 | 30분 | 미확인 | 08:45~14:45 |

2일차 강강술래 홍대점 → 홍대 벽화거리 → 라멘트럭 상수본점과 3일차 망원한강공원 → 테이스티버거 → 아더에러 홍대 스페이스를 지켰다. 3일차 전체 데이터가 동일하다. 거리 수치는 좌표 기준 직선 합계다. 보행 시간은 기존 방식대로 직선의 1.35배를 분당 65m로 걷는 추정치다. 확인하지 못한 경로 거리와 3일차 합계를 0으로 기록하지 않았다.

- 사진 보기·질문·제안·취소·닫기의 영구 계획 변경 **0건**. 확정 시 본인·계획 버전·진행 revision·제안 내용을 서버에서 다시 검사한다. 저장 503을 강제로 만든 직후 원안이 유지됐고, [다시 시도](../.verification/cozy-chat/browser-beySGh/320-v2-save-retry.png)를 두 번 연속 눌러도 전송은 한 번, 버전 증가는 1이었다. 다시 로그인한 뒤 조회한 계획은 저장 직후와 일치했다. 이미 같은 호텔이면 ‘현재 숙소’와 변경이 필요 없는 이유를 표시한다.
- 미저장 비교 단계는 [추천 2만 임시 반영](../.verification/cozy-chat/browser-9Q6M8y/1366-v2-option-preview.png)했다. 1안과 저장 계획 목록을 대조했다. 영구 저장은 기존 ‘이 코스 선택’을 따른다.

#### 4. 한 대화 안에서 바꾸고 지키기

| 입력 또는 동작 | 실제 다음 행동 |
|---|---|
| “나 지금 너무 피곤해” | [유리의 답](../.verification/cozy-chat/browser-beySGh/390-v2-tired.png)은 “많이 지치셨군요. 숙소로 돌아가실래요, 근처에서 잠깐 쉬어 갈까요?”였다. 이때 저장은 없다. |
| “근처 카페에서 커피나 마시고 싶어” → “응” | “상수동 카페거리 대신 카페를 찾고 나머지 일정은 그대로 둘까요?”라고 물었다. ‘응’은 [더블유오앤으로 교체하는 안](../.verification/cozy-chat/browser-beySGh/390-v2-fatigue.png)을 만드는 데만 썼다. |
| “아니야 원래대로 하자” | 제안을 거두고 실제 여행을 그대로 뒀다. 이미 확정한 저장본을 이전 버전으로 되돌리는 말로 해석하지 않는다. |
| 1일차를 보며 “둘째 날 점심까지 다녀왔어. 오후 산책 대신 카페 가고 싶어” → “저녁은 그대로야” | [2일차 홍대 벽화거리 → 더블유오앤](../.verification/cozy-chat/browser-beySGh/390-v2-keep.png)을 16:54~17:39에 제안했다. 강강술래 홍대점까지의 진행과 저녁을 지켰다. 이동 추정 22 → 18분, 직선 합계 1,005 → 797m다. |
| 2일차에서 피곤함 → “숙소 말고 근처에서 쉴래” → “점심 먹은 곳 근처 카페로. 저녁은 그대로” | 위치만 되묻고 [같은 점심 이후 변경안](../.verification/cozy-chat/browser-beySGh/320-v2-lunch.png)을 냈다. 다른 일정으로 바꾸지 않고 닫았다. |
| “첫날만 두 번째로 바꿔 줘. 저녁은 그대로야” | 두 후보를 모두 넣을 수 있는 통제 일정에서 첫날 숙소만 바꾸고 저녁 고정 시간을 지켰다. 연박을 나눌 수 없으면 체크아웃·재입실·다음 날 이동을 설명하고 전체 연박 검토 전 동의를 구했다. |

**추가로 찾아서 고친 부분**

- 번호를 포함해도 “사진만”, “얼마”, “어디”는 우선 정보 질문으로 읽는다. “첫 번째 말고 두 번째”에서는 제외한 쪽을 고르지 않는다. 화면에서 열리지 않은 카드는 후보 순번을 차지하지 않는다.
- “저녁 예약”과 “호텔을 이미 예약”의 보호 범위를 분리했다. 단순 예약 안내와 사용자의 고정 예약, 완료·체크인 기록을 구별한다. “먹을 예정”, “다녀오지 않았어”, “먹었다면” 등을 완료로 잘못 반영하던 경우도 보완했다.
- 기간·일차와 방문 대상, 저녁 보존, 직전 후보 번호와 질문을 분리했다. 보던 날의 첫 장소를 바꿀 대상으로 자동 지정하지 않는다. 원문과 후속 대답은 창을 연 동안만 이어 간다. 단순 선호와 예약 상태는 외부에 전송하지 않는다.
- 요청 중 전송을 잠그고, 입력 조합 중 Enter를 무시한다. 입력·응답의 높이가 달라지면 마지막 결과가 보이도록 조정한다. 창을 닫으면 요청을 중단하고, 여행 A의 응답을 일부러 지연시킨 뒤 B의 다른 제안을 받은 시험에서 두 여행 모두 원안을 지켰다.
- 요청 실패·사진 열기 실패·빈 응답에 입력과 재시도를 남겼다. 영구 저장 요청이 실패하면 성공을 표시하지 않고 제안으로 다시 시도한다. 여행 버전이 바뀌거나 임시안이 만료되면 다시 열도록 안내한다.

#### 5. 검증 범위

| 항목 | 결과와 증거 |
|---|---|
| 기존 자동 회귀 | 백엔드 기존 853 + 연구 145 = 998건 통과 |
| 신규 서버 회귀 | 265의 36건 통과. 재검토로 보강한 11건 포함. [262와 265 집중 69건](../.verification/cozy-chat/focus4.txt)은 아래 합계 안에 있다. |
| 총계 | [백엔드 889](../.verification/cozy-chat/backend3.txt) + [연구 145](../.verification/cozy-chat/research.txt) = **1,034 통과, 실패 0, 건너뜀 0**. 백엔드 경고 3건. |
| 프런트엔드 | [ESLint](../.verification/cozy-chat/lint4.txt)와 [Vite 프로덕션 빌드](../.verification/cozy-chat/build6.txt) 성공. 주 JS 518.09kB, gzip 166.42kB로 500kB 초과 경고가 남았다. |
| 실제 로컬 브라우저 | [최종 빌드](../.verification/cozy-chat/chat7.txt)에서 Chromium 159, 1366×768 19개, 390×844 19개, 320×700 21개 상태. 창·대화 가로 넘침 최댓값 0px, 입력·전송·닫기 화면 내 59/59. 320×415의 [세로 축소](../.verification/cozy-chat/browser-9Q6M8y/320-v2-keyboard-save.png)에서도 확정 버튼을 검사했다. 세 폭은 같은 시나리오를 반복했고 실제 호텔 저장은 공통 1건이다. |
| 앱 회귀 | [Cozy·비교·길찾기](../.verification/cozy-chat/nav4.txt)에서 Cozy 88장과 영어 12장 가로 넘침 0px. [추가 앱 회귀](../.verification/cozy-chat/other.txt)에서 회원가입·로그인, 36문항·12축, 대화와 추천·재추천, 다일, 저장과 복원 등을 확인했다. [비교 49개](../.verification/cozy-chat/compare-cases-gcQdFs/results.json)와 [약도 23개](../.verification/cozy-chat/route-cases-4Rgbmt/results.json)는 합성 시험으로 별도 집계했다. |
| 실제 별도 부분 수정 | 12월 24~26일 여행에서 실내 근거가 부족한 경우 그대로 두고 사용자가 카페 재탐색을 선택한 뒤 제안했다. 2일차 [P형](../.verification/cozy-chat/browser-9Q6M8y/1366-edit.json) 이동 15 → 16분·자유 145 → 144분, [J형](../.verification/cozy-chat/browser-9Q6M8y/390-edit.json) 이동 19 → 23분·자유 71 → 67분. 각각 제안 쓰기 0, 저장 1, 재로그인 후 계획과 약도 일치. |
| 첨부 QA | 14개 모두 각 검증 조건에서 통과. 아래에 실데이터·통제 범위를 나눴다. QA, 브라우저 장면 수는 1,034에 더하지 않았다. |

**검사별 근거** [QA 원문과 관찰 결과](../.verification/cozy-chat/qa-results.json)에 각 입력·응답·영구 계획 쓰기·해당 화면 또는 테스트 함수가 있다.

- CHAT-01·02·07·08·11·13·14는 실제 앱에서 수행했다. 유리와 [영어 준](../.verification/cozy-chat/browser-beySGh/1366-v2-english-jun.png)·[민](../.verification/cozy-chat/browser-beySGh/390-v2-english-min.png)·[미아](../.verification/cozy-chat/browser-beySGh/320-v2-english-mia.png)는 같은 지점을 반환했다. 읽고 있던 일차, 스크롤 복귀 오차 2px 미만, Esc 뒤 포커스, 조합 중 전송 0건을 검사했다.
- CHAT-03·04·05·06의 예약·방문 완료·연박과 두 호텔이 모두 가능한 조건은 265의 통제 일정에서 확인했다. 호텔국도와 아늑 호텔 앤 스파 서울 종로 안국 A의 실제 공개 사진을 썼고, 일러스트·깨진 파일·검색 링크만 있는 후보 3개는 제외했다. P·P&J·J 세 스타일의 숙소 교체·보호·확정 중복 방지도 통제 시험이다. 실제 마포의 두 번째 호텔은 입실 시각이 맞지 않았다.
- CHAT-09·10·12는 0건·지연·503·빈 객체·사진 오류를 의도적으로 만들고 이어서 실제 재시도를 확인했다. [0건](../.verification/cozy-chat/browser-beySGh/390-v2-empty.png) · [사진 실패](../.verification/cozy-chat/browser-beySGh/390-v2-broken.png) · [서버 오류](../.verification/cozy-chat/browser-beySGh/390-v2-failure.png). 11과 12는 같은 호텔 저장 성공을 중복 집계하지 않는다.

**재검토와 재실행** 첨부 원문 외에 가격·사진만 요청, 번호 정정, 저녁 예약, 부정·가정·예정 표현, 확인 이후 진행 상태 변경을 추가 시험했다. 첫 검사에서 조건형 표현 ‘먹었다면’의 오판을 찾아 260에서 완료 판단을 고쳤다. 마지막에는 259에 닫기 버튼으로 미전송 초안을 폐기할 때 추가 전송이 없는지, 재로그인 뒤 세 날짜 약도의 방문 ID 순서가 모두 같은지 확인하는 검사를 더했다.

[개발 서버 중간 실패 화면](../.verification/cozy-chat/browser-HlNHHr/failure.png)에서 위 채팅 검증을 마친 뒤 성향 재검사 28번에서 서버 연결 오류가 한 차례 보였다. 29번 대기에서 시간 초과로 그 실행은 실패했다. 연결이 끊긴 원인은 특정하지 못했다. 기존 검사를 건너뛰거나 대기 시간을 늘리지 않고 새 격리 DB에서 [개발 서버](../.verification/cozy-chat/chat9.txt)와 [프로덕션 빌드](../.verification/cozy-chat/chat10.txt)를 각각 다시 실행해 회원가입부터 성향 재검사까지 통과했다. [개발 기록](../.verification/cozy-chat/browser-zPSDv7/chat.json)과 [빌드 기록](../.verification/cozy-chat/browser-CFJdan/chat.json)은 응답·일정·측정값 모두 위 화면 묶음과 일치했다.

**검증 경계와 남은 일**

- 각 014 실행은 독립 SQLite, 합성 회원, 빈 포트의 FastAPI와 전용 프런트를 사용했다. 예전 검수 날짜를 재현하기 위해 검사 프로세스에서 073 기준 시각만 2026-12-18 정오 한국 시간으로 고정했다. 운영 코드와 기기 날짜는 바꾸지 않았다. 기존 서버를 중단하거나 재사용하지 않았다.
- 일반 여행 변경은 한 번에 하루의 한 방문을 중심으로 처리한다. 숙소는 기존 숙박일과 입실·퇴실·복귀를 연결할 수 있어야 한다. 연박을 임의로 나누지 않고 전체 교체 가능성을 먼저 묻는다. 숙박일이나 원안·보호 정보가 부족한 옛 여행은 보류할 수 있다. 문장 처리는 현재 창의 문맥과 규칙을 사용한다. 임의의 복수 요청을 모두 해결하거나 대화를 다음 접속까지 기억하는 기능은 없다.
- 현재 사진 등록은 지점별 대표 1장이다. 사진 부족 시 더 볼 수 없다고 안내한다. 다른 지역·호텔의 추가 실사진은 출처와 허용 범위를 확인한 뒤 같은 방식으로 등록해야 한다. 실시간 외부 예약·가격·공실, 연장 퇴실과 심야 운영은 미확인이다. 앱 밖 예약을 생성·취소하지 않는다.
- 실물 휴대폰, OS 가상 키보드, 타 브라우저, 실제 사용자 만족도, 외부 배포와 Docker 이미지 실행은 미검증이다. 저장 요청이 이미 도착한 뒤 응답만 유실된 경우에는 다시 열어 실제 버전을 확인해야 한다. 중간에 관찰한 개발 서버의 연결 오류와 JS 크기 경고는 추적 대상으로 남긴다.

#### 6. 변경 파일과 자료 보호

**신규 코드 3개와 공개 사진 캐시 1개, 기존 파일 수정 20개, 삭제 0개.** 번호는 265까지 사용했고 다음은 **266**이다. 자동 빌드 산출물, 테스트 DB, 압축 해제 자료, 캡처와 검증 리포트는 별도다. [시작 시점 대비 지문과 파일 목록](../.verification/cozy-chat/integrity.json)을 남겼다. 기존 git 변경은 작업 전 지문으로 구별했다.

| 구분 | 파일 | 역할 |
|---|---|---|
| 신규 3 | `backend/_263_edit_hotels.py`, `backend/_264_edit_dialog.py`, `tests/_265_test_edit_dialog.py` | 호텔 실사진·교체 검산, 대화 의도와 문맥 분기, 서버 회귀 |
| 신규 캐시 1 | `data/cache/phase11-plus/8c4a4c8bf40baa6e621013bc2a015bd81561a914eb9ea90012f40f5f2456d621.jpg` | 나인브릭호텔 공개 원본. Git 제외 경로여서 다른 설치에도 사진 묶음이 필요하다. |
| 서버 2 | `backend/_004_main.py`, `backend/_260_trip_edit.py` | 인증된 계정의 표시용 말투, 완료 시점 판정, 원안·버전 재검산과 명시적 확정 |
| UI 5 | `frontend/src/070_Courses.jsx`, `074_TravelChat.jsx`, `212_TravelFriend.jsx`, `255_shortcuts.css`, `261_TripEdit.jsx` | 상세·비교에서 같은 대화창 사용, 친구별 이미지, 말풍선·카드·약도와 오류 복구 |
| 사진·구성 2 | `frontend/src/180_place_photos.json`, `Dockerfile` | 표시 가능한 대표 사진 305 → 306개, 앱 이미지 안에 등록부 포함 |
| 브라우저 시험 5 | `frontend/tests/014_flow.mjs`, `243_trip_modes.mjs`, `249_route_cases.mjs`, `258_compare_cases.mjs`, `259_cozy_v2.mjs` | 격리 실행과 실제 사례, 약도·비교 산출물 분리, 새 대화·저장 검사 |
| 문서 6 | `AGENTS.md`, `README.md`, `FILE_ORDER.md`, `STUDY_GUIDE.md`, `IMPLEMENTATION_STATUS.md`, `MD모음_PHASE/PHASE12.md` | [실행 방법](../README.md#cozy-chat), [참고한 수업 위치와 적용 코드](../STUDY_GUIDE.md#cozy-chat), 파일 번호·동작·검증 기록 |

착수 전 추적한 395개 중 변경한 20개를 제외한 375개의 SHA-256이 같다. 회원·검수와 이전 실행 환경의 DB 6개는 읽기 전용 무결성 검사 정상, 외래키 위반 0건이다. 아바타·장소 등 기존 이미지 48개와 별도 공공 사진 캐시 311개가 유지됐다. 연구 데이터·모델 전체나 외부 백업을 전수 재해시하지 않았다. 새 캐릭터, 발표자료, 영상, 외부 배포 작업은 수행하지 않았다.

## Cozy Companion

2026-12-20 검증 · Cozy Chat 265 이후. [한눈에 보는 화면 40장](../.verification/cozy-companion/index.html) · [신규 48건과 기존 14건의 실행표](../.verification/cozy-companion/05_QA_Results.csv) · [재개 기록](../.verification/cozy-companion/RESUME.md) · [실행 방법](../README.md#cozy-companion)

### 판정과 확인 범위

**원문의 비동의 삭제 제안 오류를 재현하고 고쳤다.** 같은 계획에서 시간 부족을 설명한 경우와 실제 장소를 추가할 수 있는 경우를 모두 확인했다. 수다는 여행을 열지 않고도 시작할 수 있다. 사용자에게 먼저 확인하지 않고 수다에서 일정을 수정하는 경로는 없다. 숙소의 심야 재입실 가능 여부는 근거가 부족하다. 상용 운영 적합성이나 사람의 만족도를 인증한 결과는 아니다.

- ZIP의 시작 안내, 지시서 전문, 오류 사진, 48건·14건 JSON, 사진·데이터 안내와 CSV를 확인하고 최종 단계에서 요구사항을 다시 대조했다. 별도 제공한 TXT와 04의 지문도 일치했다. 원본 양식은 input에 보존했다. 이 절의 검증 상대 경로는 `.verification/cozy-companion/` 기준이다.
- Windows 로컬의 실제 React·FastAPI, 로그인과 격리 SQLite, 기존 073 LangGraph 및 054→053 자체 MCP 추천 경로를 사용했다. 편집은 네트워크 재수집 없이 053의 동일 공개 카탈로그 함수를 직접 불렀다. 실제 회원의 여행은 읽어 재생하지 않았다. 일반 앱에 합성 회원을 가입시켰고 014의 재현용 최초 추천 기준 시각은 2026-12-18 정오로 고정했다. 실시간 예보·외부 검색은 켜지 않았다. 날짜가 지난 후에는 당시 편집 결과를 그대로 기대할 수 없다.
- 실제 장소를 쓴 브라우저 실행과 합성 시간표, 오류 주입, 부하·반응형 모사를 구분했다. 1366×768, 1920×1080, 390×844, 320×700은 Chromium 159.0.8154.108의 화면 크기다. 모바일·키보드와 200%에 해당하는 683×384 CSS 화면은 모사다. 실기기·OS 확대·보조공학 기기 시험은 하지 않았다.

### 1. 원문에서 잘못된 제안이 나온 경로

> 제외하는 장소 없이 고깃집 추가는 불가능한가?

[첨부 오류 화면](../.verification/cozy-companion/input/01_Add_Error.webp)은 12월 21~23일 마포구 여행 첫날의 홍대 벽화거리 제외안이다. 이동 23→18분, 직선 합 981→739m가 보인다. 실제 저장 여부는 알 수 없다. 새 계정의 동등한 여행에서는 이 방문이 **둘째 날**에 있었다. 사용자의 여행을 복사하거나 방문 순서를 맞추기 위해 조작하지 않았다.

| 같은 J 여행에 보낸 순서 | 변경 전 | 변경 후 |
|---|---|---|
| 첫 발화로 입력 | “어느 방문을 바꿀까요? 한 곳만 골라 주세요.” | 바로 후보·시간 계산 |
| “방문 장소를 변경하고 싶어” → 홍대 벽화거리 선택 → 원문 | “2일차에 이렇게 바꾸면 어떨까요?”와 방문 제외 카드. 이동 22→17분, 직선 1,005→796m | “기존 방문과 이동 여유를 지키면 연속 시간이 최소 13분 부족해요. 다른 날도 살펴볼까요?” |
| 삭제 제안이 열린 뒤 원문 | 이전 대상에 다시 제외 제안 | 같은 13분 부족 안내. 이전 확인 무효 |
| 이어서 “응” | — | “어느 날을 볼까요?” 날짜를 고르기 전 변경 없음 |

[이전 PC](../.verification/cozy-companion/browser-BjIKCd/1366-context.png) · [현재 PC](../.verification/cozy-companion/browser-3Au8dk/1366-context.png) · [이전 모바일](../.verification/cozy-companion/browser-BjIKCd/390-context.png) · [현재 모바일](../.verification/cozy-companion/browser-3Au8dk/390-context.png) · [시작본 응답](../.verification/cozy-companion/browser-BjIKCd/companion.json) · [최종 응답](../.verification/cozy-companion/browser-3Au8dk/companion.json)

1. 261이 보낸 `POST /api/travel/edit`에 직전 선택의 대상과 대기 문맥이 있었다. 004를 거쳐 264의 visit_turn에서 기존 대상을 이어받았다. 원래 260의 focus는 일부 금지형만 확인하고 “제외하는 장소 없이”의 ‘제외’를 삭제 명령으로 취급했다. 그때는 숙소 복귀 중 편의점 같은 별도 처리 외에 일반 방문을 삽입하는 경로도 없었다.
2. 고기 메뉴나 빈 구간을 보기 전에 제외 연산이 선택됐다. 실제 응답은 `action=remove`, `before=홍대 벽화거리`, `after=null`이었다. 261은 서버에서 계산된 삭제안을 그대로 보여 줬다. 저장·렌더링 중 장소가 유실된 사례로 볼 근거는 없다.
3. 273의 operation은 행동, 보존·부정의 범위, 가정·정정과 새 장소 종류를 먼저 구별한다. 264의 route와 extra_turn은 날짜, 앞뒤 기준, 시간대, 특정 메뉴, 진행 단서, 보여 준 순번을 이어받는다. 불확실한 대상·여러 날·여러 장소는 먼저 하나를 확인한다. 단순 가능성 조회는 결과만 반환한다. “응”이 제안 바로 뒤에 오면 같은 안을 재검산해 표시하고 영구 반영은 하지 않는다.
4. 266은 원안에서 허용된 후보 ID, 기존 방문, 주소·지점 중복, 명시 조건·예산·음식 확인 필요 여부와 활동 근거를 확인한다. 구이 메뉴와 단순 고기 음식, 영업 종료·휴무·주문 마감, 해당 일차의 앞·사이·뒤에 실제로 이어지는 여유를 검사한다. 245의 계산을 사용해 기존 A→B 구간만 A→신규→B로 바꾼다. 이동·대기·완충·체류를 포함하고, 다른 방문을 단축하거나 약속을 늦추지 않는다. 확인 불가·후보 없음·조회 장애·계산된 부족 시간을 구별한다.
5. 264의 제안, 260의 응답 생성과 명시적 저장에서 원안·표시안의 방문 인스턴스, 순서, 시각과 영향 없는 날을 검산한다. 회원·여행·버전·진행 revision·대화창·최신 턴과 제안 내용을 다시 대조한다. 261은 이전 버튼을 비활성화하고 오래된 응답과 손상된 추가안 표시를 차단한다. 저장 응답만 잃었을 때는 최신 여행이 예상한 버전과 코스인지 확인한다. 미선택 추천안은 그 임시 후보만 교체한다.

### 2. 실제 장소 추가와 약도

직접 P&J로 바꾸고 같은 날짜에 원문을 다시 보냈다. 앱이 실패를 피하려고 자동으로 스타일을 바꾸지 않는다. 실제 응답은 “2일차 17:29–18:09에 베이스캠프 방문을 추가할 수 있어요. 다른 방문과 약속 시각은 그대로예요.”였다. 목살 등 공개 구이 메뉴 근거를 사용했다. 메뉴의 당일 판매와 운영·대기는 확인이 필요하다.

| 12월 22일 방문 | ID | 변경 전 | 변경 후 |
|---|---|---|---|
| 강강술래 홍대점 | kto:2839677 | 15:15~16:15 | 유지 |
| 홍대 벽화거리 | kto:2500145 | 16:35~17:20 | 유지 |
| 베이스캠프 | kto:2789499 | — | 17:29~18:09 |
| 라멘트럭 상수본점 | kto:2853819 | 18:45~19:45 | 유지 |

| 둘째 날 편성 | 변경 전 | 변경 후 |
|---|---:|---:|
| 방문 수 / 총 체류 | 3곳 / 165분 | 4곳 / 205분 |
| 직선 구간 합 / 예상 보행 | 1,005m / 22분 | 1,432m / 32분 |
| 필수 대기 / 이동 완충 | 0분 / 30분 | 0분 / 30분 |
| 자유시간 합 / 최장 연속 | 68분 / 66분 | 18분 / 16분 |
| 하루 계산 범위 | 285분 | 285분 |

출발 숙소→첫 방문은 225m·5분이고 다음은 363m·8분이다. 원래 417m·9분을 401m·9분과 443m·10분으로 교체했다. 번호 방문끼리만 그린 약도 합은 780→1,207m다. 하루 합에는 출발 숙소 구간도 있다. 직선거리 × 1.35를 분당 65m로 환산한 계획용 보행 추정이다. 실제 보행 경로 길이는 미확인이다.

[기존 약도](../.verification/cozy-companion/browser-3Au8dk/1366-old-route.png) · [제안 약도](../.verification/cozy-companion/browser-3Au8dk/1366-new-route.png) · [PC 추가](../.verification/cozy-companion/browser-3Au8dk/1366-add.png) · [모바일 추가](../.verification/cozy-companion/browser-3Au8dk/390-add.png) · [호응 후 저장 전](../.verification/cozy-companion/browser-3Au8dk/390-before-confirm.png) · [전송 실패](../.verification/cozy-companion/browser-3Au8dk/390-save-retry.png) · [저장](../.verification/cozy-companion/browser-3Au8dk/390-saved.png) · [재로그인 약도](../.verification/cozy-companion/browser-3Au8dk/390-restored.png)

원문 제안을 취소한 뒤 같은 조건의 추가 요청 → “응” → 전송 중단 통제 → 재시도 연타로 **확정 1회, 버전 2→3**을 확인했다. 호응·실패·취소는 각각 쓰기 0건이다. 다시 로그인해 전체 여행 GET과 2일차 약도 ID 네 개를 화면 순서대로 대조했다. 최종 실자료 검사 39턴·23개 화면 관찰의 최대 가로 넘침은 0px였다.

**합성 경계 검사**에서는 [F_OK](../.verification/cozy-companion/browser-YuebEi/companion.json)의 16:30~18:00 사이에 이동 8+10분, 식사 55분, 완충 10분을 넣었다. 합계 83분, 여유 7분이다. 이동 12→18분, 통제 경로 600→900m, 자유 68→7분이다. 17:53 약속은 정확히 맞고 17:52는 1분 부족했다. 분산 여유·후보 0건·조회 장애·정정 중 늦은 답변과 변조된 제안도 분리했다. 저장 응답만 유실시켜 한 번 확정된 버전 1→2와 [복원 약도](../.verification/cozy-companion/browser-YuebEi/390-restored.png)의 a→m→b를 확인했다. 같은 장소의 서로 다른 방문 ID 두 개는 별도 276에서 확인했다. 합성 식당 M과 이동 수치는 실제 추천에 쓰지 않는다.

### 3. 대화 품질과 실제 발화

아래는 직접 입력해 받은 [일정 수정 6턴](../.verification/cozy-companion/browser-3Au8dk/1366-six-turns.png)이다. “다른 제안”으로 가능한 시각을 더 보고, 이미 본 순번으로 돌아올 수 있다. 다른 상호가 없어도 실제로 시간이 다른 경우를 구별한다. 확인 시점마다 현재 조건으로 재계산한다.

| 사용자 | 여행 친구 |
|---|---|
| 하나도 빼지 말고 더 갈 수 있어? | 이동하고 머물 시간이 이어서 비면 한 곳 더 갈 수 있어요. 어디에 들르고 싶어요? |
| 고깃집이면 좋겠어. | 2일차 17:29–18:09에 베이스캠프 방문을 추가할 수 있어요. 다른 방문과 약속 시각은 그대로예요. |
| 다른 제안 | 2일차 17:45–18:25에 베이스캠프 방문을 추가할 수 있어요. 다른 방문과 약속 시각은 그대로예요. |
| 아까 첫 번째 제안으로 | 2일차 17:29–18:09에 베이스캠프 방문을 추가할 수 있어요. 다른 방문과 약속 시각은 그대로예요. |
| 아니 그냥 가능하냐고 물어본 거야. | 2일차 17:29–18:09에 베이스캠프 방문을 추가할 수 있어요. 다른 방문과 약속 시각은 그대로예요. 이동과 머무는 시간을 포함했어요. 일정은 그대로예요. |
| 원래대로 하자 | 제안을 거뒀어요. 원래 여행은 그대로예요. |

[수다 실제 기록](../.verification/cozy-companion/browser-lm4zFs/social.json) · [PC 게임](../.verification/cozy-companion/browser-lm4zFs/social-1366-game.png) · [모바일 대화](../.verification/cozy-companion/browser-lm4zFs/social-390-bus.png) · [수정 후 수다 복귀](../.verification/cozy-companion/browser-lm4zFs/social-390-return.png)

| 사용자 | 여행 친구 |
|---|---|
| 버스 기다리는데 심심해. | 기다리는 시간은 유독 길게 느껴지죠. 밸런스 게임 한 판 할까요? |
| 밸런스 게임 하자. | 둘 중에 하나만 고른다면요? 〈항상 창가에 앉기 / 옆자리가 늘 비어 있기〉 |
| 두 번째. 짐이 많거든. | 짐이 많으면 무릎에 다 안고 가기 힘들죠. 이번엔 어디서 보낼까요? 〈한 도시에서 한 달 살기 / 매일 다른 도시로 떠나기〉 |
| 근데 오늘은 가방 하나만 들고 나왔어. | 아, 오늘은 가방 하나만 들고 나오셨군요. 그래도 옆이 널찍하면 좋죠. |
| 이제 버스 왔다! | 짐 잘 챙기고, 편하게 다녀오세요! |

- 홈과 두 바로가기에서 한 번에 시작한다. 004에서 로그인 확인 후 `/api/companion`이 267을 호출한다. 일정 DB·후보·검색·저장 도구를 주지 않았다. 268은 회원·친구·여행 범위·언어별로 구분하고 현재 창의 최근 40턴만 표시한다. 닫았다 다시 열면 같은 화면에서 이어간다. 새 대화와 계정 전환은 분리하며 원문을 DB·학습 자료·로컬 저장소에 넣지 않는다. 저장을 누르지 않는 한 일정이 바뀌지 않는다.
- 모자 수집 이야기 중 “둘째 날에 카페를 추가해 줘.”에서 일정으로 이어가기를 눌렀을 때 그 한 문장만 초안이 됐다. 직접 보낸 뒤에만 수정 요청 1회, 17:43~18:03 더블유오앤 제안, 취소 1회, 확정 0회였다. 수다에서 “내가 아까 뭘 모은다고 했지?”에 “모자 모으신다고 했어요.”로 답했다. 수다 자체의 일정 API 호출 0회다.
- 117·125·176의 기존 마음 응답과 159·160 등 연구용 해석·교정은 용도가 다르다. 공개 서비스 수다에 승인된 범용 생성 엔진이 없어 267이 주제, 정정, 거절, 선택지, 게임 순서를 이용하는 제한형 대화로 처리한다. 새 모델을 훈련하거나 외부에 대화를 보내지 않았다. 실시간 날씨·현재 위치와 직접 체험을 꾸미지 않는다. 주제 밖 표현과 일부 안내는 반복될 수 있다. [45턴 관찰](../.verification/cozy-companion/browser-eUTnTH/social-long.json)은 서로 다른 답변 44개, 연속 동일 답변 0회였다. 자연스러움에 대한 사람 평가나 모델 우열 실험은 아니다.

### 4. 표정과 바로가기

- [211의 등록부](../frontend/src/211_travel_friends.json)에서 용도별 이미지와 대체 순서를 분리했다. 유리는 환영·밝은 표정에 Yuri_1.png, 경청에 Yuri_chat_1.png, 생각·질문·공감 A·놀람에 기존 전용 PNG, 소개·실제 성공·일정 안내·출발에 기존 WebP를 쓴다. 공감 B는 제작자 비교에만 남긴다. 제안은 소개 표정, 저장 완료만 성공 표정이다. 미선택은 기본 표시, 다른 세 친구는 각자의 경청·정면·표식 순으로 돌아간다.
- [경청](../.verification/cozy-companion/browser-lm4zFs/social-320-listening.png) · [가벼운 좋은 소식](../.verification/cozy-companion/browser-lm4zFs/social-390-news.png) · [오류 대체](../.verification/cozy-companion/browser-lm4zFs/social-390-pose-broken.png) · [추가 역할 모사](../.verification/cozy-companion/browser-lm4zFs/social-synthetic-role.png). 수다에서 질문 거절과 과거·타인 이야기를 확인하고, 중요한 동작은 상반신으로, 작은 화면에서는 본문과 입력을 우선했다. 캐릭터별 추천 점수와 말투 결정 경로는 바꾸지 않았다.
- 새 사진은 승인 후 `frontend/src/images/Avatar/` 바로 아래에 둔다. 호기심부터 시험할 경우 211의 friends 배열에서 id가 yuri인 항목의 expressions 안에 `"curious":{"file":"Yuri_curious_1.webp","x":50,"eye":32,"zoom":1.3}`을 추가한다. 이는 배치 시작값이다. 실제 눈높이와 손 위치를 확인하고 상반신이 필요하면 reactions.curious.upper를 true로 한다. 개발 서버에서 확인 후 빌드를 다시 한다. 275의 단독 등록은 통제 시험이다. 미등록 파일은 자동 공개하지 않는다.

| 제작 우선순위와 파일명 예 | 현재 대체 | 적합한 상황 |
|---|---|---|
| 1 Yuri_curious_1.webp | asking | 가벼운 후속 질문 |
| 2 Yuri_laugh_1.webp | bright | 가벼운 농담 |
| 3 Yuri_sorry_1.webp | listening | 정정·실패 |
| 4 Yuri_playful_1.webp | present | 밸런스 게임 |
| 5 Yuri_cheer_1.webp | bright | 응원 |
| 6 Yuri_relief_1.webp | listening | 나아졌다는 소식 |
| comfort | empathyA | 차분한 위로 |

**바로가기**에서 제목 옆 제어와 빈 탭 지점을 없앴다. 약도 자체의 재생·정지는 유지했다. 일반 설정에서 3.6초 주기를 넘겨 여러 시점의 좌표·그림자를 비교했다. PC는 내부 패널, 모바일은 버튼 안쪽 아이콘만 움직인다. 감축 설정, 포커스·호버·터치·드래그 중 정지와 복귀를 확인했다.

| 화면 | 바깥 틀 이동 | 버튼 이동 | 아이콘 이동 | 관측 그림자 종류 |
|---|---:|---:|---:|---:|
| [1366](../.verification/cozy-companion/browser-tVJI22/1366-nav.png) | 0 | 5px | 5px | 22 |
| [1920](../.verification/cozy-companion/browser-tVJI22/1920-nav.png) | 0 | 5px | 5px | 19 |
| [390](../.verification/cozy-companion/browser-tVJI22/390-nav.png) | 0 | 0 | 2.493px | 26 |
| [320](../.verification/cozy-companion/browser-tVJI22/320-nav.png) | 0 | 0 | 2.495px | 26 |

[모션 표본](../.verification/cozy-companion/browser-tVJI22/nav-motion.json) · [크기 전환 8회](../.verification/cozy-companion/browser-tVJI22/nav-resize.json). 창 1개, 입력 포커스 유지, 가로 넘침 0px, 한글 조합과 줄바꿈으로 전송 0회, 일반 전송 1회를 확인했다.

### 5. 공개 자료 확인과 사용한 범위

2026-12-20 KST에 공식 서비스 안내·원천 안내와 기존 로컬 자료를 대조했다. [장소별 원본 ID, 주소, 좌표, 출처, 수집일, 근거, 편성 결과](../.verification/cozy-companion/catalog.json)를 별도로 남겼다. 웹 조사에서 운영 데이터로 새로 가져온 장소·이미지·학습 행은 0건이다. 공식 조회 화면을 살펴봤고 외부 사이트를 일괄 수집하지 않았다.

- [Google Maps 복수 경유지](https://support.google.com/maps/answer/144339), [Wanderlog 일차별 경로](https://help.wanderlog.com/hc/en-us/articles/13545624787867-Optimize-route), [TripIt 편집](https://help.tripit.com/en/support/solutions/articles/103000063279-edit-trip-itinerary-in-the-tripit-website)의 조작 구분을 참고했다. PnJ는 방문 추가와 제외를 분리하고 하루 범위 안에서 앞뒤와 시간을 비교한다. 취소는 저장 전 제안에만 사용한다. 타사 문구·사진·UI나 저장 후 되돌리기 기능은 가져오지 않았다.
- [한국관광공사 TourAPI](https://www.data.go.kr/data/15101578/openapi.do)에서 이미 확보한 자료를 사용했다. 일반 목록 3,306건은 교차 대조용이다. 053에서 추천 361건, 동선 413건, 일상 경유지를 포함하면 입력 446건 중 442건이다. 서로 겹치는 모집단이라 합산할 수 없다. 마포구는 51→50건이다. 원천별 수집일은 12월 9~18일이고 실시간 운영 자료가 아니다. 마포구 50건에서 주소 1, 좌표 3, 영업 문구 7, 휴무 문구 23, 구조화한 운영시간 38, 체류시간 48, 실내 여부 47, 사진 등록 일치 41건이 비어 있거나 미확인이다.
- [공공누리 이용 조건](https://www.kogl.or.kr/info/license.do)에 맞춰 지점·URL·출처·이용 유형을 대조했다. 180의 306건은 모두 Chromium에서 디코딩됐다. 1유형 146건, 3유형 160건이다. 원본 변경 없이 출처를 유지했다. 263의 엄격한 일치는 전후 305건으로 동일하다. 북촌한옥마을 감고당길은 공급 URL 판본이 달라 보류했다. 잘못된 지점 키, 중복, 일러스트와 권리 불명 등을 섞은 통제 5건에서 기존에는 서로 다른 지점 2개가 남았고 개선 후 정상 지점 1개만 남았다.
- [조선화로구이](https://korean.visitkorea.or.kr/detail/ms_detail.do?cotid=f50cfe14-2b92-463f-bf52-a7e6ea5f87e6)와 [베이스캠프 보조 자료](https://www.ktriptips.com/kor/food/2789499)를 대조했다. 베이스캠프의 공개 구이 메뉴를 확인했지만 시작 시각은 보조 자료 11시, 기존 자료 17시로 차이가 있어 기존 값을 유지했다. 방문 전 확인해야 한다. 사진이나 메뉴 설명을 재배포하지 않았다.
- [기상청 단기예보](https://www.data.go.kr/data/15084084/openapi.do)와 [중기예보](https://www.data.go.kr/data/15059468/openapi.do)의 범위를 구분했다. 083·236의 기존 격자와 발표 시각 정책을 유지했다. 미정·예보 밖·강수 누락을 서로 구분했으며 실시간 예보 가용률은 측정하지 않았다.
- [AI Hub 대화 자료](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=ty&currMenu=&dataSetSn=71630&topMenu=), [KLUE WoS](https://huggingface.co/datasets/klue/klue/tree/main), [한국어 부정 표현 평가 자료](https://huggingface.co/datasets/thunder-research-group/SNU_Thunder-KoNUBench)는 별도 연구 후보로만 검토했다. 신청·동의·비상업 조건과 제품 재이용 권한 검토가 필요하다. 기존 감정·맥락 자료와 역할이 겹치는 부분이 있어 추가 다운로드·학습을 보류했다.

**별도 지점별 편성 검사**는 12월 21일 **첫날 J** 원안에서 각 지점만 허용하고 프로그램으로 다시 계산했다. 둘째 날 브라우저 결과와 조건이 다르다. 원시·고유 수와 사진은 변경 전후 같다. 기존에 일반 고기 식당 추가가 없어 그 방식의 삽입 가능 수는 0이었다. 나머지 기존 기능의 동일 방식 전후 편성률은 따로 산출하지 않았다.

| 마포구 표본 | 원시 / 고유 | 지점 실사진 일치 | 용도 근거 | 현 일정에 개별 편성 | 주요 제한 |
|---|---:|---:|---:|---:|---|
| 고기 식사·구이 | 4 / 4 | 0 | 3 | 2 | 주점 제외, 401은 이미 방문. 베이스캠프·조선화로구이 각각 가능 |
| 사진 호텔 | 5 / 5 | 1 | 1 | 1 | 나인브릭호텔. 빈방·요금 미확인 |
| 실내 휴식 | 4 / 4 | 0 | 0 | 0 | 카페라는 사실만으로 실내 확정 불가 |
| 심야 편의점 | 3 / 3 | 0 | 2 | 0 | 시간 부족 또는 운영 미확인 |

개선한 데이터 활용은 기존 메뉴·영업 근거를 신규 삽입 계산에 연결하고 잘못된 지점 사진을 배제한 것이다. 고기 반찬만으로 고깃집으로 분류하지 않는다. 실자료에서 국밥집 근거를 확보하지 못해 해당 후보 분리는 통제 시험으로 남겼다.

### 6. 정량 측정과 추가 수정

[계측 요약](../.verification/cozy-companion/performance.json)은 열마다 중앙값, 최소, 최대 순이다. 1366×768에서 동일한 마포구 저장 상세를 다시 열고 첫 방문 표시와 22번의 수정 대화를 측정했다. 시작 시점 프런트 사본과 변경본을 같은 백엔드에서 비교했다. 1회 예열 후 각 3회이며 단위는 ms다. 아래 값은 로컬 자동 조작에 한정한다. 첫 추천 모델의 연산 시간이나 전체 사용자 지표로 확대하지 않는다.

| 환경 | 첫 장소 | 첫 사용자 말풍선 관측 | 첫 답변 대기 종료 | 22번째 종료 | 화면 이동 합 |
|---|---:|---:|---:|---:|---:|
| [개발 전](../.verification/cozy-companion/browser-n1cFjX/companion.json) | 418 (377~504) | 42 (27~44) | 66 (60~77) | 59 (57~67) | 0.827983 (0.767880~0.827983) |
| [개발 후](../.verification/cozy-companion/browser-hRyK7b/companion.json) | 318 (308~318) | 34 (30~50) | 20 (16~34) | 24 (22~27) | 0.060619 (0.000516~0.060619) |
| [빌드 전](../.verification/cozy-companion/browser-HZSNtM/companion.json) | 230 (199~250) | 150 (36~217) | 85 (47~142) | 57 (45~61) | 0.767880 (동일) |
| [빌드 후](../.verification/cozy-companion/browser-oqV8xF/companion.json) | 184 (175~287) | 30 (30~37) | 16 (15~29) | 18 (17~29) | 0.000516 (0.000516~0.060619) |

- 첫 장소 표시는 빌드 중앙값 기준 46ms, 약 20% 단축됐다. 최대값은 250→287ms로 늘었다. 사용자 말풍선은 입력 채우기 전부터 독립적으로 관측하고 답변은 Enter 이후 대기 표시 종료까지 재므로 짧은 요청은 관측 순서가 역전될 수 있다. 서로 빼서 서버 응답시간을 계산할 수 없다. 수다 37회 입력부터 DOM 확인은 중앙 35ms(26~54), 별도 45턴은 28ms(18~81)였다.
- 첫 화면의 너비·높이가 로딩 중과 달라 본문이 이동했다. 007·070·257에서 여백을 미리 잡았다. 표의 이동 합은 최근 입력 제외 LayoutShift 항목의 단순 합이다. 일부 스타일 안내가 늦게 열릴 때 이동이 남았다. 각 실행의 이미지 요청 7~8개, 중복 URL 0, encodedBodySize 합 9,100,887바이트, 대화 하단 간격 0px였다. 전후 이미지 총량은 줄지 않았다. 긴 수다 중 새 공감·질문·소개 파일은 각 1회 요청했다.
- [초기 빌드](../.verification/cozy-companion/perfOB.txt)의 단일 JS 518.09kB(gzip 166.42)에서 [최종](../.verification/cozy-companion/finalBuild.txt) React 191.82와 앱 336.68kB(gzip 합 169.43)로 분리했다. 단일 500kB 초과 경고는 해소됐고 합산 JS는 10.41kB 증가했다. 경고 한도를 바꾸지 않았다.
- 퇴행 수정도 기록했다. 265의 “더 가까운” 호텔과 점심 이후 변경이 새 분기에 들어간 현상, 262의 카페만 빼고 숙소로 가는 요청이 교체로 잘못 해석된 현상을 고쳤다. 245는 같은 지점을 두 번 방문하면 마지막 한 건만 쓰던 경로와 완충 중복을 보완했다. 263의 사진 키 오인과 070의 일부 구형 저장 필드 누락도 방어했다.
- 최초 복원 약도 검사에서 매번 일차 1의 지도를 읽어 실패했다. 271의 선택기를 실제 날짜 section으로 한정한 뒤 저장 전, 제안, 재로그인 지도를 모두 비교했다. 마지막 재검토에서는 하루 전체를 이미 살핀 뒤 같은 시간만 다시 묻는 문제와 제안 뒤 “응”에서 저장 버튼이 없어질 가능성을 고쳤다. 저장 장애를 취소하는 경우와 같은 제안으로 재시도하는 경우를 각각 검사했다.

### 7. 검증 집계

| 구분 | 최종 결과와 근거 |
|---|---|
| [백엔드](../.verification/cozy-companion/releaseTests.txt) | 998 통과, 134.28초. 이전 889 대비 109 증가. 265에 2, 신규 269·270·274·276에 25·43·27·12 |
| [연구](../.verification/cozy-companion/research1.txt) | 145 통과, 18.85초. 연구 경로는 별도 실행 |
| 합계 | 1,143 통과, 실패 0, 건너뜀 0. 이전 1,034는 기준선이다. 중간 실행이나 브라우저 관찰을 더하지 않았다 |
| [ESLint](../.verification/cozy-companion/lintLast.txt)와 프로덕션 빌드 | 둘 다 종료 코드 0. 백엔드에는 Starlette/AnyIO 별칭, FastMCP/Authlib jose 폐기 예정, Python 3.14와 LangChain의 Pydantic V1 호환 경고 3개가 남았다 |
| [신규 QA](../.verification/cozy-companion/05_QA_Results.csv) | 고유 48개 중 47개 통과, NEXT-23 부분 확인 1개. 01~16 의도, 17~24 편성과 저장, 25~34 수다, 35~40 바로가기, 41~44 표정, 45~48 통합. 동일 항목의 환경별 보충 행은 중복 집계하지 않았다 |
| [기존 CHAT](../.verification/cozy-companion/browser-ublFjz/chat.json) | 14개 통과. 259 브라우저와 265 통제 시험을 합한 범위다. “호텔은인터넷에 사진이 있는 곳들만 추천해줘”에서 나인브릭호텔 실사진·출처, 직선 약 341m와 추정 도보 8분. 미리보기 쓰기 0, 확정 1, 복원 일치 |
| [수다](../.verification/cozy-companion/browser-lm4zFs/social.json) | 25~34와 41~43에 해당하는 13묶음. 격리 실제 로그인·수다와 이미지 누락·응답 지연 주입. 계정 및 여행 전환, 한국어·영어, 미선택과 네 친구, 재시도와 새 대화. 별도 수다 모델 학습이나 음성 호출 없음 |
| [비교](../.verification/cozy-companion/browser-NK8myE/cozy.json)·[여행](../.verification/cozy-companion/browser-a4Z7EM/travel-chat-browser.json) | 가입, 새 회원·재검사, 36문항·12축, 목적지 없는 여행, 조건 반복·정정, 후보 0·1·2·3개를 서로 다른 실행에서 확인했다. 28번에서 연결이 끊긴 증상은 재현되지 않아 원인 해결 판정을 유보했다. 비교와 상세 등 88개 관찰, P·P&J·J 첫날 2·3·4곳 예시. [비교 통제 49](../.verification/cozy-companion/compare-cases-imObeb/results.json)·[약도 통제 23](../.verification/cozy-companion/route-cases-5lfL1u/results.json) |
| [고정 추가 발화 24개](../.verification/cozy-companion/unseen.json) | 별도 담당이 먼저 고정했다. [초기 동작·대상 단독 대조](../.verification/cozy-companion/predictions1.json) 10/24에는 대화에서 결정되는 대상도 포함됐다. [통합 첫 대조](../.verification/cozy-companion/unseen-route.json) 22/24에서 카페 행동 분류 기준과 “추가하는 대신”의 대상을 재검토했다. [최종 대조](../.verification/cozy-companion/unseen-route-release.json) 24/24, 쓰기 0. 동일 자료를 보고 수정했으므로 독립 일반화율로 쓰지 않는다 |

**NEXT-23**은 클럽이 자정을 지난 뒤 첫날에 속한 익일 편의점 방문·복귀 숙소 구간과 다음 날 11시 방문을 확인했다. 영업 근거가 없으면 차단한다. 숙소에 심야 재입실을 확정하는 독립 데이터가 없어 야간 통행과 재입실은 확인 요청을 남겼다. 실제 출입 확정 사례 검증은 미실행이다. 나머지 QA의 통과도 각 행에 적은 환경과 관측 범위에 한한다.

### 8. 변경 장부와 다음 작업

신규 11개, 수정 28개(코드·검사·설정 22개와 문서 6개), 삭제 0개다. 마지막 번호 276, 다음 **277**. [실제 파일순서](../FILE_ORDER.md) · [수업 대조](../STUDY_GUIDE.md#cozy-companion) · [무결성 기록](../.verification/cozy-companion/integrity.json)

| 종류 | 파일과 역할 |
|---|---|
| 신규 서버 | backend/_266_add_visit.py 후보·삽입·보존 검산, _267_companion.py 제한형 수다, _273_visit_intent.py 부정·정정과 행동 구분 |
| 신규 화면 | frontend/src/268_Companion.jsx 수다와 편집 초안 전달, 272_companion.css 화면 배치 |
| 신규 검사 | tests/_269_test_companion.py 수다 경계, _270_test_add_visit.py 시간표와 후보, _274_test_companion_intent.py 의도·추가 발화, _276_test_add_commit.py 저장·복귀. frontend/tests/271_companion.mjs 실제 대화·성능, 275_social_checks.mjs 수다·계정·이미지 |
| 변경 서버 | 004 로그인 전용 수다, 245 중복 방문과 구간 계산, 260 응답·승인·저장, 263 지점 사진 판정, 264 후속 대화와 추가안 |
| 변경 화면 | 007 홈·로딩, 070 저장 상세, 074 비교안, 211 역할 등록, 212 이미지, 254·255 바로가기와 편집 UI, 257 로딩 배치, 261 대화와 변경 카드. frontend/vite.config.js React 분리 |
| 변경 검사 | 014 격리 실행, 243 여행 모드 연결, 249·253·258·259 약도·비교·기기·모션, 265 호텔 출처 |
| 문서 | AGENTS.md, FILE_ORDER.md, README.md, STUDY_GUIDE.md, IMPLEMENTATION_STATUS.md, MD모음_PHASE/PHASE12.md |
| 집계 제외 | .verification 아래 해제 자료·자동 기록·격리 DB·검증 화면·로컬 HTML·CSV와 빌드 산출물. 작업 중 별도로 생긴 Avatar/Yuri/Yuri_chat_1_comparison.png와 Yuri_chat_1_f01~f04.webp 5개는 임의로 등록·변경하지 않았다 |

착수 시 추적 대상 1,118개에서 편집한 28개를 제외한 1,090개가 동일하다. 회원·검수 및 이전 실행 환경 DB 6개, 이미지 폴더 기존 48개(그림 46개와 문서 2개), 검증 사진 캐시 312개, 관광 캐시 409개, 정제 관광 파일 6개의 SHA-256이 유지됐다. 이전 보고의 311 대신 실제 시작 목록을 사용했다. 실사용 DB에 검증 계정을 만들거나 원본을 복원하지 않았다. 외부 원시 데이터·대형 모델·모든 백업의 전수 재해시와 실제 사용자 만족도 검사는 하지 않았다.

1. 다음으로 숙소별 출입 조건과 실내·메뉴·주문 마감의 확인일을 보강한다. 시각만 바꾸는 독립 요청, 여러 날을 한꺼번에 편집하는 기능은 현재 확인 질문과 한 번에 한 곳으로 제한한다. 구어체·복잡한 부정 범위는 별도 미공개 사용자 평가가 필요하다.
2. 260의 대화 최신 순번은 프로세스 메모리에 1시간, 최대 4,096개다. 다중 서버에서는 공유 저장소와 만료 정책을 검증한 뒤 확장한다. 디바이스 접근성, 느린 실제 통신, 외부 원천 최신성과 종속성 경고도 후속 확인한다.
3. 문제가 생기면 신규 수다는 007·254의 진입과 004의 전용 경로만 분리한다. 추가는 264에서 안전한 확인 안내로 막고 260의 보존·버전 검사와 저장본 판독은 유지한다. 모션은 255에서만 멈출 수 있고, 번들 설정은 단독으로 이전과 비교할 수 있다. 격리 검사 후 적용하며 사용자 파일 일괄 복구·DB 초기화는 하지 않는다.

[단계별 재개 기록](../.verification/cozy-companion/RESUME.md)에 재현 절차를 남겼다. 발표·영상·외부 배포·유료 호출·새 이미지 제작·예약 변경은 진행하지 않았다.


## Cozy Companion 후속

2026-12-20 · 사용자가 전달한 후속 지시 기준. [요약](../.verification/cozy-companion-followup/PnJ_전체점검_요약보고서.txt) · [전체 대조표](../.verification/cozy-companion-followup/PnJ_전체작업_대조표.csv) · [학습 내역](../.verification/cozy-companion-followup/PnJ_학습_적용내역.csv) · [QA](../.verification/cozy-companion-followup/QA_results.csv) · [재개](../.verification/cozy-companion-followup/RESUME.md). 아래의 상대 경로는 이번 검증 폴더를 기준으로 한다.

### 어떤 동작이 달라졌나

- 007·070·074·268은 홈·비교·상세에서 현재 친구 왼쪽에 수다 말풍선을 한 번만 그린다. 254·255는 PC 왼쪽과 모바일 하단에 여행중 수정을 남긴다. 261은 일정을 대화로 바꾸도록 안내하고 272가 말풍선과 작은 화면의 배치를 맡는다. NEXT-35·36의 옛 버튼 위치 조건은 폐기했다. 1366·1920·390·320px 모두 가로 넘침 0, 말풍선 높이 44px. 683×384는 PC 200% 상당의 재배치 검사다. 실제 확대기와 물리 키보드 조합은 미확인이다.
- 267의 게임 종료 분기가 남은 질문보다 먼저 반환했다. 후속 질문은 일반 공감으로 가거나 단어만 되물었고 “그대로”가 참조할 구매 조건이 없었다. 267·283은 중단과 새 질문을 한 턴에서 처리하고 주제·가격 정정·취향·되묻기 여부를 구분한다. 질문이 없으면 억지로 다음 주제를 꺼내지 않는다. 카메라 대여 감사처럼 앞선 화제가 중요한 경우 기존 대화를 우선한다. 일반 여행 첫 대화의 무난한 하루는 176에서 이해 실패로 보내지 않는다.
- 수정 전 browser-w7v5Gb와 후 browser-aO8sdd, 4폭의 같은 40턴은 [wine.csv](../.verification/cozy-companion-followup/wine.csv)에 쌍으로 남겼다. 3번째 턴에 게임 종료만 하던 화면이 병 뒷면의 당도와 도수를 설명한다. 6번째 턴은 저렴함과 단맛을 기억해 같은 용량끼리 가격 비교를 권하고 재고 한계를 밝힌다. 예산 정정 후 2만원 유지, 사진·기념품도 같은 맥락 절차를 거친다.
- 수다는 세션 내 보조 기능이다. 실제 일정 조회·수정·저장을 자동 실행하지 않는다. 선택한 한 문장만 수정창으로 건네며 직접 전송해야 한다. 260의 순서 보호는 단일 프로세스에서 최대 4,096개와 1시간을 기준으로 정리한다. 다중 프로세스 동시성은 별도 보완이 필요하다.
- 264는 호텔 사진을 본 뒤 들어온 심야 재입실 질문을 처리하고 확인할 사항을 안내한다. 009는 재검사 선택 저장과 위치 이동 실패를 구분하고 응답 유실 뒤 409를 다른 창의 변경으로 단정하지 않는다. question28-rtDr7m에서 통제 5항목과 원안 보존을 확인했다. 사용자 환경의 과거 28번 원인은 미재현이다.

### 유리 동작과 일정

211·212·279·Vite가 선택한 친구와 현재 사건에 맞춰 한 세트만 준비한다. 280의 [마지막 빌드 관찰](../.verification/cozy-companion-followup/browser-Eg7n7A/motion.json)은 실제 14건, 지연·고장·동작 감축 등 통제 7건이다. 대화 1→2→3→2→4→2→1, 생각 1→2→3 대기 후 4, 소개 1→2→3→4 유지. 지시 시간값을 사용했다. 일반 추천에서 생각 첫 컷부터 소개 끝 컷까지 PC 692~5,141ms, 모바일 675~4,691ms로 요청 시점 기준이다. 동시에 움직인 곳은 최대 한 곳이다. 긴 처리 중 PC에서 취소 버튼이 밀리는 문제를 고쳤다.

폴더에는 소개용 Yuri_present_1_f01~04.webp가 있어 이 네 장으로 연결했다. 지시서의 _open_ 명칭 파일은 폴더에 없었다. 다운로드 압축본과 01·02·04는 일치하고 03은 다르다. 폴더판을 사용한 판단은 판본 추가 확인 대상으로 남긴다. 검수 PNG·v2·다운로드 파일은 제외했다. dist의 12장 7,214,490바이트는 원본과 같다. 기존 공감 B는 비교 전용이다.

격리 앱에서 browser-sxajst는 QA 원문, browser-Su9feU는 지시서의 “둘째 날에만”, “저녁 예약은 그대로야”로 각각 실행했다. J는 연속 시간이 최소 13분 부족해 원안 유지. 사용자가 P&J로 바꾼 후 2일차 홍대 벽화거리와 라멘트럭 상수본점 사이에 베이스캠프 17:29~18:09를 제안하고 다른 시각 17:45~18:25를 거쳐 처음으로 돌아왔다. 제안 취소는 쓰기 0회다. 변경 저장은 버전 2→3 한 번, 재로그인 후 약도 일치. 별도 통제 browser-mdAbkz는 저장 후 응답 단절에서 한 번만 반영했다.

|2일차|방문|체류|직선거리 합|예상 이동|자유시간|
|---|---:|---:|---:|---:|---:|
|원안|3|165분|1,005m|22분|68분|
|추가 후|4|205분|1,432m|32분|18분|

실도로 거리는 미확인이다. 별도 3일 스타일 시험 browser-2UFVnX/1366-routes.json에서 편집 전 일차별 방문 수는 P 2·2·3, P&J 3·3·3, J 4·3·3이었다. 저장 취소·일차·복귀 구간과 후보별 수정 경계를 확인했다. browser-8AYtbt에서는 공개 사진의 나인브릭호텔, 확대 후 2번 아늑 호텔 영등포 참조, 숙소 확정 1회와 복원을 확인했다. 263이 보는 장소 442개 중 사진 등록 목록 306개와 현재 지점 일치 305개, 그중 호텔 5개. 감고당길은 URL이 달라 제외한다. 이전 후보 16행과 원천 11종 지문은 일치했다. 실내·마지막 주문·예약·재입실·현지 이동·예보를 새로 확인한 결과는 아니다.

### 학습과 사용 범위

[자료와 실험](../.verification/cozy-companion-followup/ml/자료와실험.md)에 원천과 논문, 도구, 라이선스, 분할과 실행 명령이 있다. 신규 세 폴더 152,008파일과 비교 대상 110,710파일을 목록화했다. 277로 실제 세 분류기를 훈련했다. WoS의 변경 도메인 5종은 32,618/3,690/4,953턴으로 분리하고 공식 검증 Macro F1은 단순 기준 0.458849에서 0.981888이었다. 방문 보존이나 대화 정답률을 나타내지 않는다. 278이 283에서 여행 정보 질문만 보조한다. 합성 질문 20개 중 17개 적용, 비대상 12개 중 0개. 앱에서 3개 질문을 네 화면에 반복해 켬 12/116, 끔 0/116. 모델 미설치·비활성·손상 시 규칙 복귀. 분리한 AI Hub 71630과 71678의 대화 쌍 분류는 각각 0.6813→0.7145, 0.6223→0.7862로 연구 한정이다. NC 벤치마크는 학습과 서비스에서 제외했다.

281의 20대화 두 묶음은 자체 작성·판독이다. 2차 최초 관련 응답은 기존 0, 개선 규칙 6, 분류기 보조 8, 로컬 Qwen3.5 4B 72건으로 분모는 각각 80이다. 4B는 첫 응답 175초, 이후 포함 중앙 659ms, 사실 위험 7건 및 게임 시작 불안정으로 비활성이다. 1.7B는 Ollama 제한 초과 후 HF 4대화만 완료했다. 대형 모델 미세조정은 하지 않았다. 최종 사후 회귀 관련 답은 1차 79/80과 2차 20/80이며 2차 조건 복구 2/20이다. 새로운 주제의 일반화를 입증하지 못했다. eval의 *-review.csv에 실패 답까지 있다.

### 대조와 실제 실행 범위

- 277~284 신규 8, 관리 문서와 .dockerignore 포함 수정 28, 삭제 0, 다음 285. 로컬 모델과 검증 산출물 별도. 014·243·259·270·271·275는 격리 출력, 진입점, 실행 및 검증 경계에 맞췄다. 원본 지문은 integrity.json 기준이다.
- 전 회차 1,143건에서 284의 17건을 더했다. 1차 백엔드 1,014통과 1실패 후 감사 질문을 고쳐 1,015건 통과, 연구 145건 통과. Python 경고 3건은 Starlette/AnyIO, FastMCP/Authlib, LangChain/Pydantic v1 호환성이다. ESLint·빌드 통과. voice의 P&J 비교 누락도 고쳐 저장 후 재조회까지 확인했다. 일반 연동은 general2.txt의 FastAPI·자체 MCP·추천·회원 흐름이다. 사용 계정과 날짜 기준을 분리했고 외부 실예약·유료 호출은 없다.
- QA는 FOLLOW 30통과·2부분, NEXT 47통과·1부분, CHAT 14통과다. 소개 03 판본, 과거 이력의 공백, 실제 심야 재입실이 남았다. 통제와 정적 검사를 포함하며 자동 테스트 합계에 더하지 않는다. 기록을 남기지 않은 시기와 원본 기획서는 전수 판정을 주장하지 않는다.
- 저장 여행 상세 1366폭, 준비 1회 뒤 각 3회 중앙값은 첫 방문 표시 165→160ms, 첫 사용자 말풍선 30→32ms, 수정 답 10→12ms, 마지막 답 14→16ms다. 이미지 합 9,100,887→11,152,505바이트, 중복 0. 앞뒤 번들 및 실행 환경 차이가 있어 속도 개선으로 결론 내리지 않는다. Docker 입력에 승인 프레임과 누락된 공개 자료를 허용했다. compose 설정 검사는 성공했으나 데몬 미연결로 이미지 실행과 다른 PC 복구는 미검증이다.

## 여행 대화 통합

사용자 결정에 따라 독립 수다와 밸런스 게임을 서비스에서 종료했다. 이전 장의 별도 대화창 정책을 대체한다. 267·283과 과거 판독 자료는 연구용으로 보존하고 004의 옛 공개 경로를 내렸다. [통합 대화 결과](../.verification/travel-chat-unified/PnJ_통합대화_요약보고서.txt) · [화면 비교](../.verification/travel-chat-unified/index.html) · [QA 대조](../.verification/travel-chat-unified/QA_results.csv) · [파일 장부](../.verification/travel-chat-unified/변경파일.csv). 검증 자료는 로컬 전용이다.

### 두 입구와 저장 경계

- 070·074의 대화하기와 여행중 수정은 268의 같은 261을 연다. 여행·회원·친구에 따라 임시 문맥을 구분한다. 비교 중에는 추천안을 확인하고 해당 안만 다룬다. 닫기는 초안·최근 제안·질문을 남기고, 새 대화·계정 전환 등은 요청과 타이머를 정리한다. 새로고침 후 복원되는 것은 저장한 일정이다.
- 260·264·266·273과 신규 285가 정정, 날짜, 시각·호텔 번호, 문의와 실제 변경 의사를 나눈다. 기존에는 추가 계산 결과를 매번 그대로 말해 날짜만 언급해도 같은 답과 카드가 반복됐다. 제안은 최신 한 장만 조작하고 중간 말풍선에는 달라진 조건만 남긴다. 대기·미소 단독 반응은 장소를 조회하지 않는다.
- 287의 실제 로컬 Chromium에서 2일차 기존 3곳을 남기고 베이스캠프 추가 시각을 17:29 → 17:45 → 17:29로 되짚었다. 확정 1회 뒤 재로그인 때 같은 4곳과 약도를 복원했다. 다른 탭의 이전 버전은 409로 거절하고 초안을 유지한 채 최신 일정을 받는다. 288은 별도 프로세스 동시 쓰기도 점검했다. 다중 서버 전체에 취소 신호를 동기화하는 기능은 없다.

### 표현과 자산

- 212·272·279가 초상화 한 곳에 표정과 모션을 표시한다. 1366×768에서 창 880×660·얼굴 영역 192, 390×844에서 113, 320×415에서 96px. 9개 크기 46회에서 같은 창 너비별 가로·세로 변동과 넘침은 0px였다. 모바일·확대는 CSS 가시 영역 모사다. [최종 모션](../.verification/travel-chat-unified/최종프레임.csv).
- 218·182·183과 Vite가 기존 클럽 WebP를 포함한다. 홍대 클럽 NB2와 텔러의 업종 근거를 확인했다. 실사진과 대표 그림을 분리했다. 256의 계획용 추정 이동시간 누락도 한·영 모두 수정했다. [자산과 모델 대조](../.verification/travel-chat-unified/PnJ_누락활용_대조표.csv)
- 자체 관광 MCP의 공개 전시 후보 51건과 질의에 기존 ONNX 임베딩을 사용했다. 여행 정보 질문에서 278의 주제 분류기 활성·비활성·누락·손상 시험은 최종 문구에 차이가 없어 기본 비활성이다. 신규 학습이나 유료 호출은 없었다.

### 검증과 한계

백엔드 1,056건(신규 288의 41건 포함), 연구 145건, 합계 1,201건 통과. ESLint와 프로덕션 빌드 통과. 289는 성향검사 28번에서 성공 응답을 잃는 상황을 주입해 29번으로 복구한 뒤 두 번 모두 36문항과 12축을 확인했다. 실제 과거 장애 원인은 미확정이다. QA는 별도 집계로 신규 42건과 변경 기준 적용 기존 87건 통과, 부분 확인 6건, 연구 이력 분리 1건이다.

286의 합성 평가 중 개발에 사용하지 않은 최종 20묶음 60턴은 종합 15→38, 인접 동일 응답 13→2/40, 세 턴 모두 충족 1→7/20이었다. 기존 A~E는 개발 회귀로 취급한다. 마지막 별도 검수 이후 기존 QA의 동행인·경청·금액 상한·구매 질문을 보완하고 F 응답·상태 60건을 재대조했다. 사람 만족도는 측정하지 않았다. 식후 시각과 새 식사, 계단 회피와 피로, 전시 종류 정정에 한계가 있다. [발화 쌍과 분모](../.verification/travel-chat-unified/blind/final/검수안내.md) · [재개 기록](../.verification/travel-chat-unified/RESUME.md)

새 파일은 285~289 다섯 개, 다음 번호는 290이다. 기능 판정과 학습·검수의 경계, 실물 스마트폰·실시간 숙소·컨테이너 기동 미확인 범위는 요약보고서에 남겼다.


## 서울의 낮

### 친구를 고르는 장면

[수정 전후 화면](../.verification/seoul-day/화면비교.html) · [요약](../.verification/seoul-day/PnJ_서울의낮_요약보고서.txt) · [40항목](../.verification/seoul-day/QA_results.csv) · [실행 기록](../.verification/seoul-day/RESUME.md)

첨부 16개 파일, 시안의 선택·취소·확정·기분 입력과 직전 화면 5장을 대조했다. 일반 앱의 이전 프런트 빌드를 격리하고 같은 조건으로 전후를 캡처했다. 211의 명단과 승인 전신을 유지하고 212·213에서 선택창 안의 옛 그림만 교체했다. 005가 마지막에 읽는 291은 서울 낮 풍경과 하단 40%에 겹치는 연한 석재 바닥을 분리한다. 줄눈은 얇은 SVG다. 신발의 불투명 경계에 맞춘 접촉 그림자와 투영을 후경에만 붙이고 들린 발의 그림자는 엷게 그린다. 기분 입력의 다른 풍경과 약도에는 적용하지 않는다. 풍경만 끄기, 바닥만 끄기, 지연·실패와 중간 전환 화면을 남겼다. 야경 요청·관련 빌드 이미지 0개. 서울 낮 파일은 제공본과 배포 빌드의 바이트가 같다.

12크기에서 4인 교대 48장, 후경 양쪽 밑선 288점. 들린 신발을 제외한 그림자 중심과 밑선의 수직 차이는 최대 1.22 CSS px였다. 짧은 가로 화면의 이름표를 안쪽으로 이동해 아래 여유 최소 3.1px를 확보했다. 미리보기·닫기·취소·Esc는 회원 쓰기 0회. 변경을 확정할 때만 저장하고 모의 503 이후 재시도와 기본 복귀를 확인했다. 한·영 기분 화면은 선택 전을 포함해 5상태 × 2언어 × 2폭을 캡처했다.

### 조작과 여행 대화

251·252·255·257·261·272·291에 변경, 확인, 생략, 취소와 포커스의 위계를 적용했다. 290이 수집한 [버튼 전후 실측](../.verification/seoul-day/버튼_전후.csv)은 이전 2,600·이후 3,726상태이며 2,583개가 같은 키다. 화면·크기·라벨·비활성 여부별 측정으로 같은 버튼이 반복된다. 477개 키에서 실제 클릭 이벤트를 기록했다. 버튼과 요약 펼침 2,097개 키에서 44×44 미만은 0개였다. 글자와 경계의 계산색 대비 최솟값은 5.82와 3.37이다. 배경 그림과 그라데이션의 모든 픽셀, 링크·라디오·지도까지 접근성 인증을 한 것은 아니다. SVG 약도 4상태의 한 축은 44px 미만이라 좌표를 유지하고 하단 목록 버튼을 병행한다.

[대화창 실측](../.verification/seoul-day/창_측정.csv)의 14개 상태에서 가로 초과 0, 모달 1개. 799→800→801→800 왕복에서 첫 말풍선, 제안, 입력 초점과 ‘저녁 예약은’ 초안을 유지했다. 진입 말풍선 150×58과 120×50, 창 안 초상화 192/186과 113/107을 지켰다. 320×415는 키보드가 열린 높이 모사다. Ctrl 확대에 해당하는 683×384와 DPR 2, 모바일 터치·회전, IME 조합 이벤트도 Chromium 모사다. 287·290이 두 진입점을 확인했다. 변경 저장은 실제 공개 자료를 쓴 격리 앱에서 2→3, 응답 유실을 주입한 별도 합성 일정에서 1→2로 각각 한 번만 확정했다. 재로그인 후 약도를 대조했고 다른 탭의 버전 충돌은 409로 막았다.

### 후속 발화

시간 기준과 활동이 섞이거나 짧은 정정이 새 의도로 분기되면서 직전 제안과 제약을 잃었다. 273의 의도, 264의 분기, 285의 시간·조회·조건, 266의 삽입 검산, 260의 임시 상태와 저장 경계를 같이 확인했다. 다음 날 점심은 실제 일차를 조회하고, 미방문과 완료, 예약 거절과 숙소 변경, 제안 열람과 취소를 분리한다. 뒤늦은 정정이 오면 이전 제안은 새 조건으로 다시 검토한다. F082는 저녁 이후 19:03 카페로 옮겼고 F083은 저장 없이 같은 안을 유지했다. 계단 없는 진입이나 조각전 후보의 근거가 없을 때는 확답하지 않았다. 공개 회귀에서 저녁 이후 제외, 자동 예약 거절, 한 식당만 방문한 경우도 추가 보완했다.

[공개 F](../.verification/seoul-day/F60_수정전후.csv)의 발화 충족은 38→60/60, 조건 유지 24→41/41, 세 턴 동시 충족 7→20/20이다. [별도 고정 G](../.verification/seoul-day/eval/검수지표.csv)의 첫 판독은 40/60, 29/44, 8/20. 이후 공개 회귀에서 60/60, 44/44, 20/20이다. 둘 다 합성 대화와 격리 서버의 개발 판독이다. G 첫 판독에서 적절해 보였어도 늦은 저녁 후보를 놓친 사례가 있었다. 사용자 만족도나 미공개 성능으로 확대하지 않는다. 4차 서버를 다시 돌려 F082 표현만 바뀌고 시간·제안·쓰기와 G 전체가 같음을 확인했다. 격리 브라우저에서는 F08·09·17·19·20의 15턴도 따로 재생했다.

### 범위와 한계

백엔드 1,073건, 연구 145건 통과. 288에 17건을 추가했다. ESLint·빌드와 일반 앱의 가입·검사·추천·저장·복원, 자체 MCP 경로, P/P&J/J와 약도를 재확인했다. 219는 출력 디렉터리만 메모리에서 분리해 장소 그림 15묶음을 확인했다. 이전 136항목은 [별도 대조](../.verification/seoul-day/이전QA_대조.csv)했고 과거 상태를 새 통과로 세지 않았다. 기존 부분 6개·연구 1개는 유지했다. 외부 업체의 현장 정보, 실기기, 신규 사람 평가는 확인하지 않았다. 검증 산출물은 로컬 전용이다. 290·291과 제공 이미지가 새 파일이며 다음 번호는 292다.

## 서울 루프톱

[실제 야경](../.verification/seoul-rooftop/browser-h3UIR0/1366x768-yuri-night.png) · [전후 비교](../.verification/seoul-rooftop/화면비교.html) · [요약](../.verification/seoul-rooftop/PnJ_서울루프톱_요약보고서.txt)

### 선택 무대

이전의 야경 제외 결정을 이번 요청으로 바꿨다. 독립 HTML에서 낮과 밤, 미리보기, 취소·확정과 재진입을 실행하고 참고 그림 여섯 장과 함께 보았다. 독립 시안의 모의 DOM 10개는 서비스 검사에서 제외했다. 211의 승인 전신과 212의 좌석 이동은 유지했다. 292가 같은 선택창에서만 풍경 상태를 관리한다. 낮이 기본이며 밤을 눌러야 제공된 WebP를 요청한다. 읽기와 디코딩이 끝나면 배경과 바닥을 360ms에 걸쳐 바꾸고 동작 줄이기에서는 즉시 바꾼다. 지연 중 다시 누르면 같은 요청을 기다리며, 낮을 누르거나 창을 닫으면 오래된 응답은 반영하지 않는다.

291은 원경 아래 무대 높이의 약 66%에 수평 마감을 두었다. 낮의 수채화와 야경 원본은 그대로 유지했다. 밤에는 원경에만 색 보정을 하고 사진 하단의 파란 무늬를 제외했다. 원경 하단의 정적인 SVG 창문, 간접등 두 줄과 좌석별 넓은 빛으로 신발과 그림자를 구분한다. 장식에는 포인터·낭독 대상·반복 동작을 두지 않았다. Canvas 2D를 사용할 수 없으면 212에서 211의 승인 좌표를 쓴다. 별도 저장소·회원 설정·시간대 자동 전환은 추가하지 않았다.

### 화면과 조작 검증

| 항목 | 이번 실행 결과 |
|---|---|
| [기준 96개](../.verification/seoul-rooftop/96조합.csv) | 1366×768, 1920×1080, 975×696, 390×844, 360×740, 320×700, 320×415, 683×384, 844×390, 799·800·801×640에서 4인 × 2모드. 수정 전 48장과 인물·그림자·명찰 좌표 동일 |
| [추가 56개](../.verification/seoul-rooftop/추가검사.csv) | 920·921×640, 영어·동작 줄이기 320×415, 390×844, 920·921×390, 683×384 DPR 2. 전환 버튼 최소 44×44px. 921×390은 기존 창의 세로 스크롤로 명찰까지 확인 |
| [294의 접지·가림](../.verification/seoul-rooftop/qa-visual/최종_상태요약.csv) | 전후 좌표와 원본 알파를 대조했다. 912점 중 들린 발 114점 제외. 최대 수직 차이 1.22px, 이전 대비 증가 0. 끝선과 밑창 간 최소 22.27px. 탑 중심 79.38~79.41%, 전신과 기둥 최소 1.22px. 밤 76장 모두 기단 확인 |
| [290 전환](../.verification/seoul-rooftop/browser-xo1K03/roof-check.json) | 개발·빌드 각각 일반과 낮 요청 0. 캐시를 비우고 같은 창에서 두 번 왕복해도 야경 1회, 69,136바이트. 전환·취소·닫기 쓰기 0. 확정 두 번에 avatar_id만 1회. 미아 → 다른 계정 기본 → 원 계정 미아 |
| [QA 20개](../.verification/seoul-rooftop/QA_results.csv) | Chromium 격리 회원 검증과 모사 범위에서 20개 통과. 응답·디코딩 지연, 503 후 정상 재시도와 Canvas 제한은 통제된 시험. 실물 스마트폰과 다른 브라우저 엔진은 미검증 |

### 문제 수정과 인계

개발 서버에서 정적 이미지 모듈 요청까지 피하도록 Vite가 분석할 수 있는 URL을 밤 선택 시점에 만들었다. URL 전역 선언을 보완했다. 확대 해제 시 초기 폭으로 돌아가거나 부하에 따라 이동이 끝나기 전에 측정되던 문제는 확대 순서와 전환 완료 대기로 바로잡았다. 921×390은 처음 열린 화면과 세로로 이동한 화면을 함께 남겼다. 유리를 선택하는 243과 기본 친구를 찾는 075를 같은 계정으로 연이어 실행하면 시작 링크가 달라진다. 각 검사의 전제에 맞춰 독립 계정으로 다시 실행했다.

[최종 실행 기록](../.verification/seoul-rooftop/요약검증.csv)에서 ESLint·프로덕션 빌드·백엔드 1,073건·연구 145건과 격리 브라우저 결과를 확인할 수 있다. 기존 의존성 경고 3건은 남아 있다. 36문항·12축, 통합 대화와 수정·취소, 후보와 저장 경계, 두 탭 충돌, P/P&J/J·약도, 추가 후 명시적 저장과 재로그인을 재확인했다. 292~294와 제공 야경 1장 추가, 014·212·290·291 및 문서 6개 수정. 삭제 없음. 다음 번호는 295다. [변경 목록](../.verification/seoul-rooftop/변경파일.csv)과 [무결성](../.verification/seoul-rooftop/무결성.json)은 시작 당시 파일로 대조했다.

## 서울 루프톱의 낮

[한국어 요약](../.verification/seoul-rooftop-day/작업요약.txt) · [네 장면 비교](../.verification/seoul-rooftop-day/화면비교.html) · [실측과 실행 결과](../.verification/seoul-rooftop-day/요약검증.csv)

### 적용 범위와 복구

친구 선택창의 292에서 제공된 `Seoul-day-rooftop.webp`를 불러온다. 1962×802, 288,948바이트, SHA-256 `452d2569d72a7f5778229d0464d2ebba5fef5accb6c5f188e6f80d3eb28dc690`로 압축 안의 원본과 빌드 파일까지 동일하다. 정상적인 낮은 새 파일만 요청한다. 기존 낮과 밤은 각각 새 파일 실패와 밤 선택 때만 요청한다. 품질과 원본을 보존하고 태양·빌딩·타워를 덧그리지 않았다. 새 파일을 못 읽으면 1회만 원래 수채화의 확대와 덮개를 쓰고 이마저 실패하면 바탕색으로 남는다. 별도 설정 저장은 없다.

291은 기존 무대의 66% 끝선과 공통 투시 줄눈을 쓴다. 바닥 왼쪽부터 샴페인·아이보리·고른 청회색으로 빛이 넘어가고, 기존 네 조명의 위치에 낮은 강도의 햇빛이 남는다. 새 원경은 이미지와 상자 양쪽에서 x 78.0581%를 기준으로 잡고 실제 무대의 79.4%에 맞춘다. 낮은 가로 화면은 680px 높이에서 바뀌는 버튼 크기까지 고려해 사진의 세로 잘림만 조정한다. 인물과 명찰, 버튼은 이동시키지 않았다.

### 직접 측정

첨부된 CSS와 독립 시안의 네 캐릭터·전환을 확인하고 원본 7개 참고 화면을 살펴봤다. 아래는 격리된 일반 앱의 실측이다. 014의 이전 빌드와 최종 빌드로 폰트와 이미지 디코딩, 이동 완료 후 같은 데이터·앞자리·뒷좌석·언어·배율에서 비교했다. Chromium 159, 화면 및 터치·확대 모사다. 실기기나 Safari·Firefox는 미검증이다.

| 항목 | 결과 |
|---|---|
| [기본과 경계](../.verification/seoul-rooftop-day/qa-visual/배율검증_확인.json) | 기본 12×4×2에 56장을 더한 152장. 293에서 Playwright 캡처가 별도 세션의 화면 배율을 초기화하는 문제를 발견해 CDP로 캡처하고 PNG 헤더를 검사했다. 683×384 영문 8장 모두 전후 2배. 921×390 영문은 기존처럼 창 안에서 세로로 이동한다. |
| [좌석 검산](../.verification/seoul-rooftop-day/qa-visual/최종좌석_확인.json) | 1366·390·320에서 앞뒤를 교체하는 실제 클릭으로 가능한 24가지 순서를 각각 낮과 밤에서 순회했다. 144장, 동작 줄이기 적용. 기본과 일부 좌석이 겹친다. 296장 모두 위치 변화와 가로 넘침 0px, 버튼 최소 변 44px. |
| 인물과 배경 | 타워 중심 낮 79.396~79.400%, 밤 79.377~79.412%. 최대 가로 차이 0.065px. 낮 스위치와 최소 5.16px, 인물과 2.13px. 320에서 알파 40 이상 수평 외곽은 최소 2.196px, 민 2.856px. [손끝](../.verification/seoul-rooftop-day/qa-visual/final-320-jun-yuri-min-mia.png) · [옷자락](../.verification/seoul-rooftop-day/qa-visual/final-320-jun-min-mia-yuri.png) |
| 접지와 끝선 | 1,776점에서 유리의 들린 발 222점을 빼고 1,554점. 미아는 구두 구간을 따로 검사했다. 최대 오차 1.22px, 변화 0px. 바닥 시작 높이 65.992~66.029%. 296장 모두 끝선 색 확인. 좌표 반올림 차이 0.037px 이내, 빈 줄은 보이지 않았다. |
| 복구와 동작 | [개발](../.verification/seoul-rooftop-day/browser-isou6D/roof-check.json)과 [빌드](../.verification/seoul-rooftop-day/browser-1xWLEc/roof-check.json)에서 최초 밤 요청 0, 정상 두 왕복에 밤 1회. 한·영, 초안과 키보드, 선택과 기본값, 확정 두 번에 쓰기 1회, 회원별 복원. 모의 503·손상 응답·두 파일 실패·밤 재시도·지연·닫기·회전을 별도로 시험했다. |

### 야경 확인

초기 구현에서 둥근 모서리의 반투명 경계에 낮 배경이 비쳤다. 새 낮의 크롭은 전환 중 유지하고, 야간 레이어가 완전히 덮이는 시점에만 낮 사진과 바닥 반사광을 가린다. 이전 수채화 상단 종이색은 CSS로 처리해 정상 진입 시 추가 요청을 피한다. 동작 줄이기는 즉시 전환이다. 이전 야경 등 53개 스타일 선언과 순서 및 원본을 보존하고, 새 낮이 물러날 때의 규칙 두 개만 추가했다. 전용 낮 영역을 뺀 [빌드 규칙 2,240개와 이전 이미지 47개](../.verification/seoul-rooftop-day/reg-style-2.json)가 일치했다.

295는 1단계 색 차이도 집계하고 무대 안팎을 구분한다. [일반 야경](../.verification/seoul-rooftop-day/night-stable.csv) 76쌍에서 2,603픽셀, [좌석 야경](../.verification/seoul-rooftop-day/night-seats.csv) 72쌍에서 396픽셀 차이. 148쌍 중 50쌍은 완전히 일치했다. 무대 총 31,555,976픽셀 중 2,999픽셀(0.0095%)이 다르고 모서리 23 CSS px 사각 영역 안은 그중 256픽셀이다. 전체 채널 차이 최대 2/255. [기존판 재촬영](../.verification/seoul-rooftop-day/night-stable-repeat.csv)과 [기존 좌석 재촬영](../.verification/seoul-rooftop-day/night-seat-repeat.csv)도 2,753 + 696픽셀, 최대 2/255였다. 경계 혼합과 브라우저 합성 변동이 함께 있어 전체 픽셀 동일이라고 보지 않는다. 추가로 배율 보강 전 GPU 비활성화 실험에서는 전후 52,515픽셀, 기존 자체 반복 50,930픽셀 차이였다. 동일판도 큰 흔들림이 있어 기본 브라우저 수치와 별개로 남겼다.

### 회귀와 인계

백엔드는 Windows의 프로세스 분기 문제를 피하도록 실행 진입점을 바로잡고 연구 검사는 기존 학습 의존성이 설치된 환경에서 재실행했다. 1,073건과 145건 모두 통과, 의존성 경고 3건. ESLint와 프로덕션 빌드 통과. 합성 회원·격리 DB로 36문항·12축, 통합 여행 대화, 실제 자체 MCP 조회, TOP3, P/P&J/J·약도 및 저장 후 복원, 수정과 취소를 재확인했다. [추천과 약도](../.verification/seoul-rooftop-day/final-courses.txt) · [대화](../.verification/seoul-rooftop-day/final-chat.txt) · [방문 추가 저장](../.verification/seoul-rooftop-day/reg-saved.txt)

[변경 내역](../.verification/seoul-rooftop-day/변경파일.csv)은 소스 검사 295와 제공 이미지 1장 추가, 291·292와 014·290·293·294, 관리 문서 6개 수정, 삭제 0개다. [원본 대조](../.verification/seoul-rooftop-day/무결성.json)에 기존 이미지 73개, 회원·검수·발표 관련 DB 6개와 기존 작업 보존 여부를 기록했다. 다음 번호는 **296**이다.

## 아바타와 다일 숙박

### 객실 경고가 발생한 과정

2026-12-22~24 서울, 민, 기분 97자와 스타일 274자 다섯 줄을 따로 보내고 같은 창에서 ‘추천해 줘’를 보냈다. [첨부 전사본](../.verification/avatar-stay/input/00_Codex.txt)과 01의 A01을 사용했다. 압축 해제한 구성은 00~03 네 파일로, 사진 원본과 사용자의 실제 요청 로그는 없었다. 개인 프로필을 추정하지 않고 이전 코드 사본과 합성 계정으로 [전후 화면](../.verification/avatar-stay/화면비교.html)을 직접 재현했다.

1. **최초 오판은 수정 전 [170의 stay_tags 311~315행](../.verification/avatar-stay/before/backend/_170_dialog.py#L311)** 에서 발생했다. 첫날 호텔 희망이 있으면 다섯 줄 전체에서 ‘반드시·꼭’을 검색했다. 마지막 줄의 대패삼겹살·냉삼 요청이 이 검사에 걸렸고 호텔 세부 항목을 찾지 못한 값을 `호텔 필수 미확인`으로 기록했다.
2. [073 merge_turns](../.verification/avatar-stay/before/backend/_073_travel_chat.py#L640)는 그 표시 때문에 244 일차별 경로를 건너뛰었다. 식사와 호텔이 함께 있어 [238 prepare 139~140행](../.verification/avatar-stay/before/backend/_238_meal_stay.py#L139)이 검색 전 ‘객실의 필수 조건을 확인할 수 없어요. 숙소에 확인한 뒤 진행해 주세요.’를 만들었다. 이 정확한 문장의 발생 지점은 한 곳이다. 미확인 태그 외에 해당 경로의 실제 필수 태그도 같은 문구에 도달할 수 있었다. 073은 확인 요청을 `pending_stay`로 반환했고 074가 서버 문장을 그대로 표시했다. 기존 결과가 없는 후속 요청도 같은 원문을 다시 분류해 두 번 모두 0회 조회, 0안이었다.
3. **원인 분리**. A02는 식사 줄만 빼면 수정 전에도 5회 조회·3안, A08은 직전 12차-11 T01 조건에서 5회·2안이다. 121의 분할 결과는 A01도 0(공통)·1·2·3이었다. B01은 필수 강조만 빼면 구버전에서도 조회되지만 마지막 식사 희망이 셋째 날로 잘못 묶였다. ‘하루는’, 날씨, 늦잠, 날짜·친구를 바꾸는 대조와 원문 전송·빌드 및 개발판 결과를 확인했다. 숙박일 중복, 121의 과거 오류, 데이터 부족·후보 탈락, 날짜 잘림이나 민 사진 누락으로 이 경고가 생겼다는 근거는 없었다.

### 추천과 저장

- 296이 목적어와 동작이 이어지는 범위를 나누고 170은 같은 범위의 객실 조건만 필수로 넘긴다. 073·244·241이 날짜 미지정 한 끼와 숙박을 병행한다. 053·171은 객실 유형 근거를 대조하고, 232·238·207은 지점 메뉴와 시설 추정을 분리한다. 193에서 숙소만 제외하는 말과 전체 추천 중단을 구별한다. 자동 숙소는 기존 예약·숙소 제외·당일치기를 보호한다. 074·070은 식사 미확인을 결과와 저장 상세에 남긴다.
- A01은 054 → 053 자체 MCP 도구 5회, 식사 및 활동이 다른 3개 조건부 코스다. 보조 후보 414건 중 호텔 11건, 두 메뉴를 함께 입증할 근거 0건이다. 첫날 숙소는 나인브릭호텔·라이즈오토그래프컬렉션·머큐어 앰배서더 서울 홍대다. 추천을 다시 요청하면 결과를 유지하고 조회·저장은 0회다. 둘째 밤만 확인한다. B13~15의 장소 먼저·같은 곳·다른 곳 모두 기존 일차를 유지한다.
- 1안은 12월 22일 나인브릭호텔 입실 제안 후 강강술래 홍대점 → 홍대 벽화거리 → 홍대 클럽 NB2 → 숙소 복귀다. 23일은 13시까지 휴식·15시 이후 외출을 지키고 테이스티버거 → 상수동 카페거리 → 라멘트럭 상수본점으로 이어진다. 연박 시 24일 망원한강공원 조깅 → 호텔 퇴실 → 산띠 → 나이키 스타일 홍대에서 기념품 탐색 → 귀가 순이다. 셋째 날의 비·눈 회피 선호와 알림 요청은 예보 미확인과 분리한다. 빈방·요금·특별 영업·심야 출입·메뉴 판매·실제 이동시간은 보장하지 않는다.
- 둘째 날 같은 숙소에서 쉬면 퇴실 충돌이 없다. 바꾸는 경우 첫 숙소의 12시 퇴실 안내와 13시 휴식의 충돌만 알린다. 자동 숙소를 넣을 때 J 일정이 입실 안내 16시보다 20분 이른 문제도 수정했다. [스타일별 검산 36개](../.verification/avatar-stay/engine/숙소_스타일별_재검산.csv)는 심야 첫 입실과 재입실을 구별한다.
- [첨부 31건과 추가 18건](../.verification/avatar-stay/cases/숙박_사례별_검증.csv) 모두 기대한 처리였다. 첨부 전후 각 38응답에서 기존 객실 경고는 17회에서 0회로 줄었다. 필수 욕조는 실제 자료에서 입증되지 않아 객실별 확인을 요청했다. C04 메뉴 증거 제거·C07 연결 중단·C08 객실 표본은 통제 시험이다. D18 단일 냉삼은 복돈이 부추삼겹살과 아늑 호텔 영등포 후보로 연결됐다. [추적 118행](../.verification/avatar-stay/cases/숙박_요청별_추적.csv)과 [추가 문장](../.verification/avatar-stay/engine/추가표현_14.csv) 참조. 추가 문장 14건은 분기 검사, 그중 2건은 추천까지 확인했다.

### 아바타 경로와 복구

- 사용자가 친구별 폴더로 분류한 뒤 기존 등록명과 Vite의 단일 폴더 조회가 맞지 않았다. 211은 소유 친구와 상대경로, 역할, 프레임을 한 곳에 둔다. Vite와 Docker 허용 파일을 맞추고, 212는 같은 인물의 승인 포즈 → 경청·정면 → 고유 표기로 복구한다. 기존 회원은 캐릭터 ID를 그대로 사용한다. 279에서 필요한 장면만 읽고 한 곳만 움직인다. 동작 줄이기에서는 정지한다.
- [아바타 연결표](../.verification/avatar-stay/아바타_연결표.csv)는 사진 70장과 제작 지침 2개다. 이름·대소문자·한글 정규화·해상도·알파·공백·SHA-256·211·제품 빌드를 대조했다. 민 27/31, 유리 23/25, 미아 3/3, 준 2/2를 연결했다. 공통 검토 자료 9장과 두 친구의 보류 6장은 빌드에 포함되지 않는다. 유리 소개 정지 사진과 마지막 프레임의 바이트가 같아도 정지와 연속 역할을 구분한다.
- 민은 03 표의 13장 중 12장과 추가 동작 15장을 쓴다. 정면은 경청, welcome·ask·think·empathy·excited·surprise·present·sorry·success는 각각 첫인사·확인·조회·공감·설렘·뜻밖의 기쁨·제안·오해 및 복구·저장 성공이다. 전신1은 무대, 전신 PNG는 주 전신 실패 시에만 쓴다. 전신2는 손 방향이 달라 좌석을 보존했다. 기존 정면을 입 모양 첫 장으로 두고 chat f02~04, blink 1~3, guide 0~2, wave 0~2, 작업 중 들어온 nod 1~3을 사용한다. 취소·유지 확인의 끄덕임은 저장 성공이 아니다.
- 224·222는 현재 본인의 감정과 부정·타인 상황을 구별한다. 264·261은 오해 정정과 재시도 안내를 분리한다. 실패한 초안을 복원할 때 새 입력으로 보아 오류 표정을 덮던 문제도 수정했다. 민 503 통제 후 실제 카페 추가 제안과 취소를 확인했다. 유리의 말하기·생각·소개와 미아·준의 본인 정면을 유지했다.
- 서울 루프톱은 293·294의 96+56개 화면에서 [직전 기준과 좌표 차이 0px](../.verification/avatar-stay/qa-visual/browser-MIHIk5_확인.json). 기존 바깥 테두리와 모의 실루엣 안내 높이를 217의 측정 기준에 반영하고 1px 미만의 무릎·발 오차 검사를 유지했다. 화면 전체 픽셀 비교는 하지 않았다.

### 최종 확인과 인계

[검증 목록](../.verification/avatar-stay/검증목록.csv) · [한국어 요약](../.verification/avatar-stay/작업요약.txt) · [변경 파일](../.verification/avatar-stay/변경파일.csv) · [무결성](../.verification/avatar-stay/무결성.json)

- 서버 1,119건(기존 1,073 + 225에 5 + 297에 41), 연구 145건을 합쳐 1,264건 통과. Starlette·Authlib·Pydantic 호환성 경고 3건. ESLint와 제품 빌드 통과. 한영 가입·로그인·계정 분리·36문항·12축과 복원, 추천과 수정, 손상·404·느린 응답·빠른 친구 변경·동작 줄이기와 키보드·터치를 검사했다. 네 친구의 같은 입력과 미선택에서 일회용 ID를 뺀 추천안 지문이 일치했다.
- Chromium 1366×768·390×844의 4인 8회에서 회원 선택과 화면의 인물 일치, P/P&J/J별 장소·약도 순서, 저장 전후 여행과 재로그인 복원을 확인했다. 1920×1080·320×700에서 표정과 변경안을, 683×384 등 짧은 화면에서 통합 대화를 확인했다. 모바일은 브라우저 모사다. 실시간 예보와 예약은 미실행이다. 과거의 발표·수다 전용 절차는 실행하지 않았다.
- 296~298 추가, 기존 43개 수정(관리 문서 6개 포함), 삭제 0개. 사용자 추가 사진 4장은 작업 파일 수에서 분리했다. .verification 아래는 시험 산출물이다. 다음 번호 **299**. 매 회차 시작과 마감에 사용자 사진 추가·교체를 확인하고 제품용 사진은 연결 후 이름과 보류 근거를 남긴다.

## 프로젝트 마무리

2026-12-21 KST · 신규 여행 기능은 마감했다. 마지막 공개 화면은 공통 푸터 오른쪽 **관리자 페이지**다. `#admin`으로 직접 열면 회원 화면을 시작하지 않는다. 정적 요약 1회와 공개 자산만 요청하며 회원 API 요청은 0건이었다. 실제 권한·운영 조작·DB 열람 기능은 없다. 기존 화면에서 진입했다 돌아가면 같은 탭에서 작성한 글과 보던 위치가 이어진다. 새로고침 후 대화 원문을 되살리지는 않는다.

### 구조와 공개 범위

- 007이 301을 필요할 때 연다. 300은 여행 이야기 → 요청 해석 → 근거 확인 → 일정 편성 → 결과 비교를 그린다. 저장과 복원은 모두 본인 확인을 하는 서버를 거친다. 302는 16:9 구조를 작은 화면에서 세로로 바꾼다. 논리적 폴더, 구현·DB·배포 상태, 검증 기록과 한계는 각각 독립 탭이다.
- 299와 Vite가 공개 가능한 역할과 집계만 생성한다. 로컬 제품 빌드는 프런트 44, 백엔드 39, DB 접근 4, 데이터 처리 16, 연구 71, 테스트 85, 문서 72, 배포 설정 6, 총 337건이다. 개발 중 추가·이동·삭제, 비공개 경로와 연결 디렉터리 제외를 격리 사본으로 확인했다. 내부 검토 대상 49개는 경로를 내보내지 않았다. 웹 전용 컨테이너 빌드는 빌드에 주어진 범위만 표시한다.
- 303은 격리 환경에서 필수 결과의 누락·실패·오래됨·재검사 및 실제 배포와의 분리를 확인한다. 최신 소스와 증빙 지문, 결과 시각과 30일 유효성을 검사한다. 014·304는 실제 앱의 한영·경로·초점·복귀·오류 상태를 검사한다. 갱신 절차는 [README](../README.md)와 내부 상태갱신.txt를 참고한다. 제품 빌드를 다시 반영하기 전까지 배포된 정적 요약은 바뀌지 않는다.

### 이번 결함과 재검증

1. 254의 모바일 바로가기가 숨김 상태의 높이 0으로 여백을 지워 복귀 시 150px 위로 이동했다. 보일 때만 높이를 갱신한 뒤 1629px에서 돌아와 같은 위치였다. 추가 제출은 없었다.
2. 축약 입력 ‘호텔은 근처로 잡고, 냉삼은 꼭 먹고 싶어요.’에서 식당과 호텔은 직선 약 8.2km였다. 238·074가 원하는 근접성과 확인된 경로를 구별하고 297에서 요청 철회와 순서 보존을 확인한다. 식당 43곳 중 메뉴 근거 1곳, 숙박 24곳 중 호텔 6곳으로 한 안이 나왔다. 추천 순위는 바꾸지 않았다.
3. 256은 방문 없는 날짜에 같은 호텔명을 반복하던 문제를 고쳐 다음 밤 연박 여부 확인과 퇴실을 구분한다. 258의 추가 한영 검사와 실제 앱에서 대조했다. 249·258 검증용 의존성 캐시는 내부 원본 접근 차단과 충돌해 전용 위치로 분리했다.
4. 기존 296~298의 다섯 줄 원문은 PC·모바일에서 각각 공개 후보 조회 5회와 3안으로 재현했다. 필수 메뉴 미확인과 둘째 밤 질문이 남고 실제 욕조 필수는 확인 전 보류한다. 이전의 0회·0안은 과거 화면이다. 별도 산책 조건에서 냉삼 방문까지 배정하지 못한 한계는 남았다.
5. 직전 원본 목록 대비 민 6장 증가. Min_9_comparison은 비교본, Min_guide_right_1과 Min_letsgo_1은 기존 안내·배웅 동작의 별도 판본이다. Min_plan_1, Min_check_1, Min_compare_1은 새 역할이 필요해 이번 확정 디자인에는 연결하지 않았다. 기존 등록된 55장과 장소 그림 16장, 서울 배경 3장이 원본과 일치했다.

### 판정 및 인계

- 수정 전 서버 1,119 + 연구 145. 최종 **1,120 + 145 = 1,265건 통과**, 기존 의존성 경고 3건. ESLint·프로덕션 빌드 및 QA 26개는 지정 범위에서 통과했다. 별도 숙박 49건은 직전 집계다. 개발·제품 환경에서 각각 7조건 × 한영 × 4탭을 검사했다. 모바일·큰 글씨·확대는 브라우저 모사다.
- 실제 로컬 FastAPI·자체 MCP, 합성 회원의 격리 SQLite에서 시작·추천·오류 복구·저장 중복 방지·소유자 격리·프로세스 재시작 후 복원을 확인했다. 홍대 첫날 P·P&J·J는 2·3·4곳과 자유 312·240·180분이었다. 실제 예약·기상청 실시간 예보·실물 기기·운영 부하와 재해 복구는 검증하지 않았다.
- 로컬 확인 10개, 목표 설정·패키징 재기동·영속 복구 3개 미확인으로 **배포 준비 보류**. Compose 설정 문법만 확인했고 현재 Docker 엔진을 사용할 수 없었다. 실제 배포는 실행하지 않았으며 배포 여부 미확인이다.
- 신규 299~304 6개, 수정 18개(관리 문서 6개 포함), 삭제 0개. 다음 번호 **305**. 작업 중 사용자 추가 사진 2장과 자동 산출물은 별도다. 기존 DB 6개·이미지 94개의 시작 지문이 일치했다. 내부 근거는 `.verification/project-closeout/`의 최종보고서.txt, 화면비교.html, QA26.csv와 구조와호출.csv에 남겼다. 전달용은 PnJ_Work_Evidence.zip 단독으로 한정한다. 43개 자료와 목록 파일의 지문과 CRC를 재검사했다.

## 프로젝트 마무리 02

### 같은 여행에서 일정 밀도 바꾸기

추천 순위는 고른 코스를, P·P&J·J는 그 코스 안에서 선택 방문과 자유시간을 나누는 방식을 뜻한다. 이전 070은 다른 밀도를 저장 전 교체안으로 잡아 comparing 중 두 대화 버튼을 잠갔다. 069는 진행 기록이 있으면 재계산을 막았고 260은 저장본의 밀도 또는 후보 기본 일정에 의존했다. 밀도 전환만으로도 변경 저장부터 해야 하는 구조였다.

070·074·256에서 밀도 전용 경고와 취소·저장 띠를 없앴다. 추천 상세의 ‘일정 보기 · 수정’과 저장 상세 양쪽에서 선택한 일차와 추천안 또는 여행 ID를 유지한다. 069·245가 같은 원안을 현재 밀도로 다시 계산한다. 260·261은 표시된 일정과 같은 조건으로 변경안을 검산한다. 전환 중 도착한 옛 응답을 버리고 대화·초안은 보존한다. 기존 제안은 새 일정에서 재검토한 뒤 확정한다. 사용자가 뺀 방문은 다시 채우지 않는다. 예약, 완료, 숙소, 직접 추가한 방문과 보호 조건을 함께 유지한다.

추천을 저장하기 전에는 제안 취소와 임시 반영이 가능하다. ‘이 여행 저장’을 눌러야 여행이 생성된다. 저장 여행에서 ‘변경 저장’은 실제 변경안에만 있다. 화면 밀도만 바꾸면 재접속 때 마지막 명시 저장본이 열린다. 실제 변경이나 방문 진행을 직접 기록하면 그때의 밀도도 저장된다. 다른 계정은 접근할 수 없고 버전과 진행 기록이 바뀌면 동기화한다.

실제 앱의 같은 홍대 1순위 첫날에서 P는 나인브릭호텔과 홍대 클럽 NB2, P&J는 그 사이 강강술래 홍대점, J는 식당 다음에 홍대 벽화거리까지 들어갔다. 순서대로 방문 2·3·4곳, 체류 170·230·275분, 총 자유 312·240·180분, 최장 자유 312·164·83분, 이동 추정 16·18·23분이었다. 입력마다 달라지는 계산 결과다. 다른 검증 여행 3일차는 퇴실할 숙소 앞뒤 두 구간이 미정이어서 하루 합계는 계산할 수 없다. 13시 15분부터 31분까지 자유 16분과 테이스티버거에서 아더에러 홍대 스페이스까지 추정 9분은 계산 가능했다. 일부 최장 16분과 하루 전체 미확인을 구별했다.

추천 3개 × 저장 전후 × 6방향의 36개 전환에서 두 입구를 72회 열었다. 전환으로 발생한 저장·변경 요청은 0건이다. 실제 1·2·3안 결과에서 18회 전환과 일별 약도 54건도 확인했다. 3순위 P&J에서 임시 제외를 취소하고 다시 반영한 뒤 첫 저장 한 번과 재로그인 일치를 확인했다. 별도 3순위에서는 클럽만 빼기로 정정하고 P에서 J로 전환한 뒤 다시 확인했다. 중복 클릭과 저장 성공 응답 유실을 주입해도 한 번만 확정되고 버전이 1에서 2로 올랐다. 다른 탭의 오래된 변경은 409로 거절했다. 별도 실제 여행에서 베이스캠프를 추가해 방문 3곳이 4곳, 자유시간 68분이 18분으로 바뀌고 재로그인 후 복원됐다. 3순위 J에서 P로 전환해 치킨집을 한 번 넣고 예약과 타 순위를 보호한 검증은 후보를 통제했다.

### 세 번의 대화에서 사라진 방문

민, 마포구, 2026년 12월 22~24일, 3일차 화면을 별도 회원으로 재현했다. 전후 같은 J 원안 10곳 중 홍대 클럽 NB2는 첫날 22시부터 다음 날 0시 20분까지였다. 실제 사용자 계정은 열지 않았으므로 그 저장본도 정확히 같았는지는 알 수 없다. 밀도 전환 없이 J만 써도 재현됐다.

수정 전 264의 _answer 933행에서 사용자가 지정하지 않은 날짜를 화면의 3일차로 한정했다. 첫 문장은 meal_turn 661행에서 식사 교체로 좁혔다. 두 번째는 260의 focus가 제한된 날짜의 전체 상호와 일부 업종만 비교했다. 장소 그림의 클럽 구분이 수정 대화에는 적용되지 않았다. 마지막에는 ‘홍대NB2’와 ‘홍대클럽NB2’가 달랐고 273에서 ‘안갈꺼라고’도 놓쳤다. 264의 visit_turn은 장소 선택 대기를 이어 받아 망원한강공원·테이스티버거·아더에러 홍대 스페이스만 다시 제시했다.

305는 명시한 날짜, 같은 여행 원안, 현재 일정을 대조한다. 화면의 일차는 힌트로만 쓰고 동명이점·방문 회차·심야 구간과 밀도에 따라 빠진 방문을 구분한다. 실제 업종, 명칭 변형과 발음, 메뉴·활동 근거를 확인한다. 264·266·273은 제외와 첫 방문 요청을 함께 유지하고 후속 지목과 철회를 구분한다. ‘뺄게요’가 누락된 사례와 제외한 활동이 여행 제목에 남던 문제도 수정했다.

첫 요청 뒤 ‘어느 한 곳을 바꿀까요?’라고 묻던 화면이 첫날 NB2 제외와 치킨집 우선 방문을 함께 검토한다. ‘클럽을 삭제해달라고’에는 치킨 조건을 남겼다. ‘홍대 NB2를 안갈꺼라고!’에는 ‘지목하신 1일차 홍대 클럽 NB2 맞아요. 치킨집부터 가려는 조건도 유지했어요.’라고 답한 뒤 후보가 부족한 이유를 설명한다. ‘아니, 클럽만 빼. 치킨은 됐어’라고 정정한 뒤에는 NB2만 빼는 안이 나왔다.

공개 후보 442곳 중 확인한 치킨 메뉴 3건은 다른 지역 주점 2곳과 이미 둘째 날에 있는 산띠의 탄두리치킨이었다. 첫날 추가할 지점을 확인할 수 없어 기존 방문을 그대로 두고 제외만 검토할지 물었다. 합성 N13에서는 검증용 메뉴 근거와 시간·위치가 있는 경우 치킨집 첫 방문과 클럽 제외를 함께 처리했다. 14시 예약을 지키고 직선거리 합은 176m에서 352m로, 도보 추정은 4분에서 8분으로 바뀌었다. 마포에서 치킨집을 실제로 추가했다는 뜻은 아니다.

별도 20문장은 개발자가 기대값을 먼저 고정한 합성 회귀 자료다. 첫 개선 전·첫 개선·최종 순으로 제외 대상과 일차 일치 1→13→13건(13건 중), 실제 제안 1→12→12건이었다. 명칭 0/4→4/4, 업종 1/4→4/4, 메뉴 0/3→3/3, 활동 0/2→2/2였다. 유지 안내 3→3→4건(4건 중), 부재 확인 0→3→3건(3건 중)이었다. 불필요한 대상 재질문은 9/20에서 0/20, 복합 조건 유실은 2/2에서 0/2, 잘못된 제안은 전후 0/20이다. 최종 메모리 DB 검사에서 미확정 기록 변경은 0/20이다. 이전 함수 비교에서는 SQL 쓰기 횟수를 측정하지 않았다. 같은 좌표로 만든 한 사례는 검산할 이동시간이 없어 대상만 확인하고 보류했다.

### 공개 관리자 페이지

푸터 ‘관리자 페이지’ 또는 #admin에서 볼 수 있다. 첫 탭은 한 서버의 추천·대화 수정 경로와 회원 확인 후 저장·복원 경로를 13개 요소와 18개 방향선으로 표현한다. 조건부 조회는 점선이다. 한영 SVG와 1920×1080 PNG는 같은 화면 원본에서 내보냈다. 두 번째 탭은 공개 허용 파일 405개와 루트 포함 폴더 16개를 부모와 자식 관계로 표시한다. 트리에서 상대경로와 역할을 확인한다. 격리 사본에서 기본·추가·이름 변경·이동·삭제 5단계가 개발·빌드 모두 일치했다. 개발 서버에서는 감지 후 갱신하고 배포된 정적 파일은 다시 빌드해 교체해야 바뀐다. 폴더 공개 대상 밖의 경로·소스·원문은 내보내지 않는다.

기존 화면은 검증 하나라도 미등록이면 공통으로 ‘갱신 필요’를 표시했다. 직전 상태 사본에서 폴더 생성 성공과 배포 관련 3건 미등록을 함께 재현했다. 지금은 생성 시각과 각 검증의 누락·손상·기간 경과·코드 변경을 나눴다. 로컬 10/13이며 실제 패키지 재기동, 운영 환경과 HTTPS·인증정보 관리, 운영 영속 저장·복구는 확인 전이다. 관리자 직접 진입 시 회원 API 호출은 0건이다. 정적 결과 81개를 확인하고 원본과 이미지 지문 74개를 대조했다.

### 회귀와 남은 범위

서버 1,188건과 연구 145건을 새로 실행했다. 총 1,333건 통과, 실패·건너뜀 0건, 의존성 경고 3건이다. ESLint와 프로덕션 빌드도 통과했다. 관리자 화면은 Chromium 개발·빌드 각각 7가지 조건 × 한영 × 4탭의 56조합을 확인했다. 본문 가로 넘침과 브라우저 오류는 0건이다. 모바일과 200% 표시는 모사했다. 한국어·영어 가입과 36문항, 12축, 계정 전환, 추천·동선·통합 대화, 루프톱 낮밤도 회귀 확인했다. 필수 냉삼은 객실 필수 조건으로 넘어가지 않았고 연박과 퇴실, 둘째 밤 미정, 욕조 필수 보류를 구별했다. 약 8.2km는 직선거리이며 근접 충족을 뜻하지 않는다.

QA 38건 중 통과 26건, 통제 통과 11건, 실제 후보 부족 대응 통과 1건이다. 초기 연구 실행은 의존성이 맞지 않아 연구 환경에서 다시 실행했다. 중간 브라우저 실행에서 로그아웃과 설문 단계 시간 초과가 각 한 번 있었다. 같은 검사를 분리해 최종 성공했으나 처음 지연된 원인은 확정하지 못했다. 실물 기기, 운영 배포, 실시간 예보와 경로·영업·예약, 외부 사용자 일반화 평가는 미검증이다. 여러 날을 동시에 바꾸는 요청과 같은 방문 ID를 공유하는 오래된 중복 방문은 일괄 처리하지 않는다.

이번 작업은 신규 3개, 기존 43개 수정, 삭제 0개다. 305 방문 대상 해석, 306 서버 회귀, 307 밀도와 대화 브라우저 검사까지 사용했다. 다음 번호는 308이다. 사용자가 추가한 민의 자료는 이번 지시에 따라 확인만 했다. 원본·선택창·모델·기존 Work ZIP은 보존했다. PPT, 외부 배포, 유료 호출, Git commit·push는 진행하지 않았다.

[화면 비교](../.verification/course-fix/비교.html) · [QA 38건](../.verification/course-fix/QA38.csv) · [대화 전후](../.verification/course-fix/nlp/dialogue.csv) · [전환 기록](../.verification/course-fix/전환36.csv) · [아키텍처 근거](../.verification/course-fix/admin/아키텍처근거.csv) · [변경 파일](../.verification/course-fix/변경파일.csv) · [Work v2](../.verification/course-fix/PnJ_Work_Evidence_v2.zip)

## 프로젝트 마무리 03

### 여행자가 보고 설명할 수 있는 두 그림

푸터의 **관리자 페이지**와 `/#admin`은 로그인 없이 열리는 읽기 전용 화면이다. 1번 시스템 아키텍처는 실행 순서, 2번 폴더 구조는 파일의 포함 관계를 설명한다. 3번 구현·DB·배포 현황과 4번 검증 기록·한계를 유지하고 전체 탐색기를 5번 프로그램 구조 상세로 옮겼다. 007의 기존 복귀 경로와 일반 여행 화면은 유지했다.

- 300의 파란 **응답 후 표시**는 서버의 답을 받은 뒤 대화에서 결과로 이어지는 화면 순서다. 실제 요청과 응답은 별도 수직선이다. 한 FastAPI 안에서 073의 새 코스 추천과 260의 선택 일정 수정이 갈라져 추천·일정 계산에서 만난다. 새 코스는 최대 세 개, 수정은 고른 코스의 방문·예약·보호 조건을 확인한다. 전체 순위를 다시 정하지 않는다.
- 최근 완료한 36문항의 12축 성향, 자체 MCP를 거친 관광 후보, 지원 지역·날짜·설정에 따른 조건부 예보를 구별했다. 밀도 전환만으로 저장하지 않는다. 첫 저장과 변경 확정은 서버의 소유권과 유효기간 또는 버전 확인을 거친다. SQLite에서 읽은 여행도 서버를 통해 복원한다. 약도는 방문 순서를 그린다.
- v2의 구성요소 13개와 방향 관계 18개를 현행 호출에 대조했다. 여행자와 입력 화면을 묶고 왕복선은 양 끝에 방향을 표시했다. UI-01을 더한 19개 관계를 [내부 호출 근거](../.verification/admin-03/relations/아키텍처근거.csv)와 [공개 설명](../.verification/admin-03/Work-v3/13-flow.csv)으로 분리했다. 공개 페이지와 Work 묶음에는 소스 본문과 내부 검증 로그를 넣지 않았다.

### 같은 공개 목록에서 2번과 5번 갱신

299의 허용 경로를 301이 트리로 만들고 308이 그중 실재하는 대표 가지와 역할을 그린다. JSX·CSS는 src의 파일 유형이다. frontend/tests는 화면을, 최상위 tests는 서버를 검사한다. 관광 원본은 비공개로 두고 backend의 조회 역할을 표시했다. 294·295 화면 검사 파일과 신규 308을 포함해 이전 405개에서 408개가 됐다. 루트 포함 16개 폴더 중 12개를 상자로 그리고 Avatar 아래 네 폴더는 이름으로 요약했다. 이 수치는 이번 스캔 결과다.

- 이전 08과 유사하게 053을 선택하고 왼쪽만 위로 스크롤하면 선택이 화면 밖으로 나간다. 설명은 맞았다. 별도로 목록에서 사라진 선택이 같은 이름을 다시 만들 때 살아나는 문제를 확인해 누락된 선택과 펼침 상태를 정리했다. 다른 가지는 보존한다.
- 비어 있던 허용 폴더에 첫 배경 파일을 추가할 때 개발 서버가 변경을 놓쳤다. 상위 감시 범위를 보강해 같은 600ms 관찰 시점의 파일 수가 실제 3개와 일치했다. 격리 사본 17단계에서 추가·이름 변경·이동·삭제·공개 제외를 대조했다. 9단계는 실제 개발과 재빌드 양측에서 두 탭을 비교했다. 정적 결과에는 새 빌드를 반영해야 한다.
- [폴더 역할](../.verification/admin-03/trees/폴더역할대조.csv) · [변경 실험](../.verification/admin-03/trees/두탭갱신-최종.csv) · [선택 재현과 격리 조건](../.verification/admin-03/trees/검증메모-최종.txt)

### 이번 회차 검사와 최초 실패

서버 1,188건과 연구 145건이 통과했다. 실패와 건너뜀은 없다. Starlette의 AnyIO 별칭, Authlib의 jose, Python 3.14의 Pydantic V1 경고 3건은 남아 있다. ESLint와 프로덕션 빌드 통과. 처음에는 복귀선이 라벨을 가로지르는 문제가 있어 중앙을 비웠다. 폴더 이름과 아이콘 사이 여백, 영문 글자 확대 시 탭 줄바꿈도 보완했다. 303은 NTFS 접합점 생성 권한 때문에 첫 실행이 중단돼 허용된 환경에서 다시 검사했다. 소스 수정으로 효력이 없어진 근거는 다시 실행해 등록했다.

- 1366×768, 1920×1080, 390×844, 320×700, 740×360, 683×384 확대 모사, 390px 글자 200%의 한영 5탭을 개발 70/70, 제품 70/70 확인했다. 본문 가로 넘침과 브라우저 오류는 0이다. 1366×768에서 두 그림 하단은 y=756.31이다. 모바일에서는 전체 그림을 먼저 보고 확대·이동·원래 크기로 돌아간다. 대각선 스와이프는 한 축에 잠겨 수평과 수직을 나누어 두 그림 모두 확인했다. 실물 휴대폰과 학생 평가는 하지 않았다.
- 직접 진입과 새로고침 중 회원 API와 쓰기는 0건이었다. 제품 파일 81개와 원본 일치 이미지 74개를 점검했다. 격리 DB의 회원 분리와 복원, 3회 첫 저장 요청에서 한 건 생성, 실제 자체 MCP의 search_places 후보 3개를 확인했다. 조회 장애와 재시도는 통제했다.
- 환경별 밀도 전환 36회와 대화 입구 72회에서 자동 쓰기·자동 전송 0건. 민의 추천 3순위 2일차 P에서 후보와 저장본 모두 관리자 왕복 후 초안·포커스·스크롤·약도 일치. 시험 날짜를 고정하고 로컬 마포 자료로 3일차 화면에서 첫날 22시~익일 0시 20분 NB2를 지목했다. 치킨 우선 조건을 유지하다가 사용자의 철회 후 클럽만 제외했다. 응답 유실 시험 뒤에도 확정은 한 번, 재로그인 복원 확인. 첫날 새 치킨집은 근거가 부족했다.
- 독립·연속·통제 검사를 포함한 별도 14회 실행에서 정상 동작 중 이전 시간 초과는 재발하지 않았다. 014는 대기 시간을 늘리지 않고 각 문항의 선택 표시를 확인한다. 12번 응답 차단과 로그아웃 성공 응답 유실은 각각 유사 현상을 재현했다. 직전 실패 원인과 같다고 확정할 수 없다. [시간 초과 검토](../.verification/admin-03/regression/시간초과_대조.txt) · [밀도](../.verification/admin-03/regression/R02_전환.csv) · [대화](../.verification/admin-03/regression/R03_대화.csv)
- 03차 QA 24건을 검사했다. 직전 QA 38건 전체를 새 판정으로 계상하지 않았다. 로컬 근거는 10/13이다. 패키지 재기동, 운영 환경·HTTPS·인증정보 관리, 영속 저장소 복구는 검증 전이다. 외부 배포, 실시간 예보와 교통 검증은 하지 않았다.

### 인계

신규 308, 기존 코드·검사 8개와 관리 문서 6개 수정, 삭제 없음. 다음 번호 309. 두 환경의 한영 SVG는 같았다. PNG는 폴더 구조의 빨강 값만 한국어 4픽셀·영어 2픽셀에서 1단계 달랐다. Work에는 제품의 1920×1080 PNG와 SVG, 실제 화면, 역할과 상태를 13쪽 전용 증분본으로 담았다. 서로 다른 이전 12쪽 사례와 섞지 않았다.

[수정 전후 비교](../.verification/admin-03/화면비교.html) · [자체 판독](../.verification/admin-03/판독기록.txt) · [브라우저 140조합](../.verification/admin-03/브라우저140.csv) · [QA 24개](../.verification/admin-03/QA24.csv) · [변경 파일](../.verification/admin-03/변경파일.csv) · [무결성](../.verification/admin-03/무결성.json) · [요약보고서](../.verification/admin-03/마무리03_요약보고서.txt) · [Work v3](../.verification/admin-03/PnJ_Work_Evidence_v3.zip)

## 프로젝트 마무리 04

### 기분 입력 카드의 서울 배경

- 첫 카드에서만 212의 장식용 SeoulWalk를 덜어 내고 251에 제공된 1254×1254 WebP 한 장을 연결했다. 홈의 011, 292의 루프톱, 인물과 마스크는 유지했다. 기본 중앙 채우기에서 세로로 긴 카드가 나오는 761~1100px만 초점을 왼쪽 15%로 옮겼다. 흰 폼 경계와 실패 시의 기존 민트 바탕을 유지한다.
- 299가 정확한 파일명과 이번 검사 증빙을 읽는다. 308은 허용 목록에 새 이미지가 있을 때 기분 입력도 표시한다. 2·5번 탭에서 두 언어로 확인했다. 공개 파일은 408개에서 배경과 309가 더해져 410개다. 아키텍처 SVG는 이전과 같다.
- 014·309에서 개발과 제품 각각 4명 × 2언어 × 8화면, 제품에서 보존한 이전 빌드와 같은 세션의 64쌍을 확인했다. 1366·1920·390·320·740·768px에 200% 화면 모사와 글자 확대를 더했다. 인물과 버튼 등 9개 영역의 좌표와 치수가 모두 동일하고 본문 가로 넘침이 없었다. 반투명 가장자리를 제외하고 불투명 안쪽과 배경 바깥의 색차는 채널당 최대 1/255였다. 타워 왼쪽, 눈과 머리 주변의 여백은 자체 육안 검수다.
- 지연·404·연결 실패·손상 응답은 개발·제품에서 통제한 8건이다. 친구 전환 시 WebP 본문 재전송이 없었다. 최초 본문 244,116바이트, 캐시 확인 요청은 별도다. 초안·취소·확정·전송·생략과 루프톱 낮·밤을 확인했다. 303의 격리 폴더 시험은 최초 접합점 권한 오류 후 재실행해 통과했다. 304 관리자 검사는 각 70조합을 새로 실행했다.
- 307의 별도 여행 회귀에서 환경별 밀도 전환 36회·대화 진입 72회, 전환 자체 쓰기·전송 0회였다. 통제한 저장 응답 유실과 중복 조작에도 한 번 변경되고 재로그인 후 수정 여행과 약도가 일치했다. 시험 시계와 로컬 관광 자료를 썼다. 서버 1,188건과 연구 145건, ESLint, 제품 빌드를 통과했다. 과거 결과는 합산하지 않았다.
- QA 13개 통과, B14 부분 확인. 사진 원본 106개와 이전 증빙 ZIP을 보존했다. 격리 검사 전후에 일치했던 실사용 DB의 파일 지문이 이후 달라졌다. 2026-12-21 13시 52분 25초에 기존 개발 서버의 회원 설정 요청과 파일 수정 시각이 겹쳤으나 인과관계는 미확인이다. DB 내용 열람이나 복원은 하지 않았다. 실물 기기, 사람의 평가, 운영 HTTPS·비밀 관리·운영 복원은 미검증이다. 상세 한계와 근거는 아래 자료에 남겼다.

[화면비교](../.verification/mood-04/화면비교.html) · [QA04](../.verification/mood-04/QA04_결과.csv) · [파일 변경](../.verification/mood-04/변경파일.csv) · [원본 대조](../.verification/mood-04/무결성.json) · [한국어 보고서](../.verification/mood-04/마무리04_요약보고서.txt) · [Work v4 교체용 증분본](../.verification/mood-04/PnJ_Work_Evidence_v4.zip)

## 프로젝트 마무리 05

### 실사용 회원 DB 확인

- 사용자의 요청으로 작업 폴더의 기존 SQLite 파일에서 보조 저널 부재와 파일 지문·수정 시각을 확인한 뒤 메모리에서만 집계했다. 파일 경로로 SQLite 연결을 열지 않았다. 원문·식별자·실사용 DB 사본은 별도 저장하지 않았다. 04차 종료 시점과 이번 검사 지문이 일치했다.
- 당시 기존 서버 로그의 마지막 네 요청은 모두 친구 설정 PATCH 성공이었다. 파일 기록 시각은 DB와 2ms 차이가 났다. 212의 확정 동작에서 004·002의 본인 확인을 거쳐 회원의 친구 값만 갱신한다. 001의 커밋으로 파일 지문이 달라질 수 있다. 설정 변경이 유력하나 개인의 조작이나 다른 쓰기 유무를 입증한 기록은 없다.
- SQLite 무결성과 회원 연결, 36개 성향 응답과 12축 재계산, 저장 여행 15건의 두 형식·방문 순서·진행을 확인했다. 격리 합성 계정에서 같은 친구로 되돌려도 처음과 파일 3바이트가 달랐다. 여행과 성향을 포함한 다른 논리 값은 같았다.

### 화면 정돈과 검증

- 291·255의 친구 변경을 짙은 초록으로 통일했다. 251·252·257의 버튼, 카드, 입력과 정보 위계를 정돈했다. 007·008·009·010·017·055·063·205에서 중복 안내를 줄였다. 이름·점수는 펼쳐 두고 특성별 풀이와 검사 버전은 열어 읽는다. 070·074·256·261은 방문 순서와 날짜·시간 안내를 정리하고 위험·미정·직접 저장은 유지했다. 관리자 도식·루프톱과 추천·저장 로직은 그대로다.
- 빌드가 교체되는 동안 관리자 진입이 지연되고 빈 화면이 남은 일이 있었다. 그때의 개별 네트워크 원인은 확인되지 않았다. 007에서 관리자 모듈 로딩 실패를 수첩과 분리했다. 310의 통제 시험에서 이전 화면으로 돌아왔을 때 초안이 남았다.
- 제품 전후 14개 화면 상태 × 4개 크기를 대조했다. 390px에서 성향 결과 본문 649자에서 262자, 전체 높이 2437px에서 1776px로 줄었다. 회원별 시각과 시험 계정명은 달라질 수 있다. 여행 화면 7단계는 PC와 모바일을 따로 대조했다. 307에서 양 환경 각각 36회 밀도 전환·72회 대화 진입과 명시 저장·복원을 확인했다. 이 여행 회귀는 007의 예외 처리 추가 전에 수행했다.
- 014·309·310과 304의 별도 격리 검사, 서버 1,188건·연구 145건과 ESLint·제품 빌드를 확인했다. 중간 시험의 URI 처리·캐시 선행 접근·설문 저장 통신 실패와 관리자 복귀 지연은 이번 기록에 구분했다. 운영 배포·실물 단말·사람 대상 평가는 하지 않았다.

[보고서](../.verification/finish-05/마무리05_보고서.txt) · [화면 비교](../.verification/finish-05/화면비교.html) · [여행 화면](../.verification/finish-05/travel/화면비교.html) · [읽기 전용 집계](../.verification/finish-05/회원DB_읽기전용검사.json) · [격리 실험](../.verification/finish-05/experiment/avatar-db.json) · [변경 파일](../.verification/finish-05/변경파일.csv)

## 프로젝트 마무리 06

민의 첫 기분 입력과 환영을 구분하고 네 친구의 실제 반응을 확인했다. 05차의 수채화·에메랄드 버튼·루프톱·관리자 도식·일정 밀도 정책은 유지했다. [화면 비교와 시간순 캡처](../.verification/finish-06/화면비교.html) · [검사표](../.verification/finish-06/실사용검증.csv) · [요약](../.verification/finish-06/마무리06_보고서.txt)

### 첫 장면과 원고
- 02_Min_1.webp와 같은 지문이 기존 폴더에 없었다. 1254×1254, 60,808바이트 투명 원고를 변경 없이 Min_mood_1.webp로 별도 연결했다. 이전 환영 컷과 불투명 영역의 바깥 경계가 같다. 기분 작성 전·중·재진입·민으로 확정한 직후까지 기다린다. 전송이나 생략 뒤에만 대화 단계로 넘어간다. 통합 대화의 첫 환영에는 웃던 사진을 쓴다.
- 211의 사용 파일은 55→68개다. 민 48개 중 40개, 유리 25개 중 23개, 미아 3개와 준 2개 전부다. 공통 보관·비교용 10개를 포함해 총 88개 중 비공개 20개다. 원본과 검토 자료 외에 작업 중 새로 확인한 단체사진2.webp도 직접 열어 봤다. 다른 친구를 함께 노출하는 단체 컷이라 개인 동작에서 제외했다. 유리의 공감 B는 검토 전용이다. 유리의 마지막 소개 프레임과 정지 소개는 같은 지문이지만 장애 대체용 경로를 유지한다.
- 민의 신규 13개는 대기, 확인·비교·수정·계획·방향·출발, 생각 2~4번과 소개 1~3번이다. 민의 소개 프리뷰 내부 4컷은 개별 원고와 대조한 뒤 제외했다. 정지 화면의 색과 크기를 바꾸지 않고 실제 원고의 시선·입·손 변화를 썼다. [파일별 사용처](../.verification/finish-06/아바타연결표.csv) · [장면](../.verification/finish-06/상황연결.csv)

### 동작 및 보완
- 074·261의 실제 사건과 070의 선택 일차를 212·268의 현재 친구에 전달한다. 279는 새 묶음을 디코딩하고 한 번 재생하며 실제 대기가 길 때만 생각 마지막 컷에서 3.6초 쉬고 이어간다. 입력 중 첫 눈 깜빡임과 취소·유지 시 끄덕임은 저장 성공과 구분한다. 212는 제안 공개 뒤 수정 안내 사진이 준비되는 동안 이전 자세를 유지한다. 070에서는 저장 뒤 바로 일차를 고르면 저장 표시 상태를 끝내 방향·출발 사진을 복구한다.
- 311의 제품·개발 실측은 민 7묶음과 유리 3묶음이다. 대화·생각·소개는 1366·390에서 확인했다. 실제 API 응답 완료에 맞춰 중단한다. 변경안 전달 보류 6.4초, 404, 손상, 프레임 지연, 탭 숨김 신호와 동작 줄이기는 통제 시험이다. 미아·준은 211에 같은 빈 등록 자리가 있고 현재 본인 사진을 쓴다. 전신 예비 컷 복구도 별도 시험했다. [프레임별 시각](../.verification/finish-06/프레임.csv)
- 014·309·310·304·293 등은 합성 계정과 격리 SQLite로 실행했다. 기분 전후 64쌍의 9개 경계와 배경이 같았다. 주요 화면 개발·제품 각 56개, 관리자 각 70개, 루프톱 96+56개다. 실제 같은 회원에서 친구만 바꾼 4회는 응답 공감·말투 및 발급 ID를 뺀 3안의 지문이 일치했다. 299에서 공개 집계의 근거 위치만 옮겼다. 10개 통과, 패키징·대상·복구는 미확인이다.
- 대표 2개와 예비 1개를 개발·제품에서 각각 추천·변경하고 재로그인했다. 저장 여행 및 약도 6회 모두 일치했다. 홍대 클럽 NB2만 제외하고 호텔 유지, 조건 정정, 저장 직후 응답 유실을 확인했다. 예비안은 숙박 방문이 없었다. 밀도 전환만으로 저장·대화 전송은 없었다. [여행 회귀](../.verification/finish-06/journey/여행회귀.csv) · [기동과 현장 복구](../.verification/finish-06/journey/시연·복구메모.txt)

### 지연 및 해석 오류
- 격리 사본 05차와 06차를 각각 단독 8·병렬 18회 다시 실행했다. 이번 정상 시험에서 이전 9초 초과는 재현되지 않았다. 로그아웃을 서버가 완료한 뒤 응답만 유실되면 회원 화면이 남는 별도 결함을 고쳤다. 007에서 전송 오류에만 세션을 한 번 조회하고 401일 때만 종료한다. 36번 응답 누락·쓰기 잠금·완료 응답 유실·더블클릭은 통제 시험으로 구분한다. [시간 분석](../.verification/finish-06/timing/시간초과_분석.txt)
- 121은 3일 이상 이어지는 나열에서 마지막 날을 복구하고 264는 다녀오고·다녀와서 뒤에 넣는 방문 순서를 바로잡았다. 신규 242·270 회귀 11개는 전체에 포함했다. 수정 전 고정한 36건 중 충족은 9→12, 실패는 10→7이다. 추가 14건 포함 충족 20·부분 22·실패 8건이다. 50건은 합성 발화, 실제 ASGI 앱 및 자체 MCP 검사이며 이용자 조사가 아니다. 메뉴·혼잡도와 부정 범위, 시설 조건 철회 및 일차 지칭은 특히 보완할 부분이다. [개별 판정](../.verification/finish-06/nlp/자연어평가.csv)
- 백엔드 1,199건과 연구 145건 통과, 백엔드 의존성 경고 3건, ESLint 및 제품 빌드 성공. 실기기·외부 실시간 서비스·장기 부하 및 외부 운영은 미검증이다. [변경 목록](../.verification/finish-06/변경파일.csv) · [보호 범위](../.verification/finish-06/무결성.json)

### 인계
새 프로그램은 311 하나, 다음 312다. 일반 회차에는 Work용 자료·증빙 ZIP·증분본·통합본·발표 화면 모음·PPT 페이지별 목록을 만들지 않는다. 사용자가 최종 발표자료에 도움이 될 자료를 모아 달라고 별도로 요청한 시점에만 최신 결과를 선별한다. 이전 자료는 보존한다.

## 프로젝트 마무리 07

2026-12-21 · [한국어 보고](../.verification/finish-07/마무리07_보고서.txt) · [화면 비교](../.verification/finish-07/화면비교.html) · [검증 24건](../.verification/finish-07/QA24.csv)

### 추천과 최초 저장
- 마포 12월 22~24일 설렘 입력은 기존에도 10곳을 포함한 3안이었다. 휴식 입력에서 태그 4곳, 마포구 15곳 중 날짜·휴무 2곳, 참여 방식 12곳 탈락으로 서버가 9곳짜리 1안만 전달했다. 첨부와 이전 상태가 완전히 같다는 근거는 없다. 073·068에서 완성된 원안을 312가 먼저 보존하고 같은 지역·인접·서울·079 예비 순으로 실제 날짜와 조건을 다시 검산한다. 동일 숙소·다른 숙소·장소 우선 각각 3안을 확인했다.
- 동일한 합성 추천 요청을 06차 코드와 현재 코드로 다시 실행했다. 3안 제공 18/30 → 28/30, 54안 → 84안. 보충 30개 중 동일 8·인접 6·서울 16·대표 예비 0개. 접근 근거 부족 1건과 서울 밖 1건은 보류했다. 원조건 모두 확인 20/54 → 27/84, 해당 안이 하나 이상인 서울 요청은 11/29 → 14/29다. 전체 합성 50건은 충족 23·부분 27·실패 0, 추가 8건은 4·4·0이다. [항목별 판독](../.verification/finish-07/evaluation/회귀50.csv) · [처리 시간 및 부하 차이](../.verification/finish-07/evaluation/측정비교.csv)
- 069·070·074·256의 초기 선택과 미리보기는 P&J다. 이전 P·J는 유지하며 84안의 저장·재조회, 504회 방향 변경, Chrome 개발과 제품 각 36회 전환, 초안 유지·응답 유실 뒤 중복 제거를 대조했다. [저장 18건](../.verification/finish-07/격리저장검산.csv)

### 변경과 회귀
- 이전 260 try_day의 363행에서 대상과 무관한 호텔 체크아웃 장소가 미정이면 검산을 중단했다. 245와 같은 기준으로 미정인 이동을 유지하고 변경 구간을 검산한다. 3일차 망원한강공원·산띠를 지키고 카페 교체 → 삭제만 → 다시 교체가 연속·독립 대화에서 가능했다. J의 확인 구간 자유시간은 원래 20분, 삭제 95분, 더블유오앤 교체 28분이다. 숙소 이동 전체 시간은 미확인이다. [일정 변경](../.verification/finish-07/edit/N01-N08.json)
- 067의 신정·주말 휴무, 068의 실내·야외 동점 후보, 121의 상대적 혼잡 선호와 264의 보호일·실제 방문일을 구별했다. 이전 휴무 충돌 19안은 다시 계산했고 나머지 35안의 순위와 일차별 순서는 같았다. 혼잡도 실측·정확한 입장 가능 시각·동명 장소의 재질문은 개선이 필요하다.
- 211~213의 단체사진2.webp는 공통 대기와 수첩에만 사용한다. 작업 중 프로젝트 파일이 바뀌어 최신 2112×1600, 1,869,500바이트를 빌드와 재검산했다. 직접 수정하지 않았으며 변경 주체는 미확인이다. 네 개인 폴더는 변화가 없다. 수첩 3회 진입 시 개발·제품 각각 전송 1회, 이미지 실패 및 이탈 재시도와 기존 개인 모션·루프톱을 확인했다.
- 백엔드 1,255건(의존성 경고 3건)·연구 145건과 ESLint·빌드 통과. 일반 서비스와 관리자 탭은 로컬 Chromium에서 확인했다. 실물 모바일·외부 운영·사용자 평가는 미실시. 312·313 신규, 40개 수정, 삭제 0개, 다음 314번이다. [변경 파일](../.verification/finish-07/변경파일.csv) · [무결성](../.verification/finish-07/무결성.json). 별도 요청 전 Work용 자료는 만들지 않는다.

## 프로젝트 마무리 08

### 3일차에서 첫째 밤 숙소를 수정하기

- 민과 마포구 2026년 12월 22~24일 추천 1순위 P&J로 재현했다. 이전 264 hotel_turn이 기존 숙소의 이름을 새 후보에서 찾아 그 위치를 바꾸려고 했다. 263의 _choices와 replace는 보고 있는 req.day를 그대로 썼다. 3일차에 숙박이 없으니 나이키 스타일 홍대가 검색 기준으로 잡히고 나인브릭호텔이 교체 목록에 다시 나왔다. 안국 A를 누르면 서버는 지점 ID를 올바르게 받았으나 세 번째 밤을 찾아 거절했다. 1일차에서 시작한 대조 시험은 241이 자동 편성한 체크인의 시간 고정을 263 _locked가 예약 보호처럼 처리한 별도 실패였다.
- 264 _stay_target은 전체 원안의 숙박을 기준으로 밤과 기존 지점을 정한다. 261은 화면 일차·기존 숙박 지점·밤·새 호텔 ID를 구분한다. 263은 기존 숙소·중복을 제외하고 첫째 밤의 NB2를 거리 기준으로 사용한다. 공개 시설과 등급·요금을 구분하고 검색 결과는 한 요청 안에서 재사용한다. 연박은 동의 후에만 변경하고 미정인 밤을 기존 입실로 오인하지 않는다. 고정·완료·예약은 보호한다.
- 실사진 검색으로 선택한 안국 A는 16:30~18:00에 보행 편성 139분과 여유 10분을 넣을 수 없었다. 위치가 다른 개봉 지점으로의 오선택은 없었다. 사진 조건을 직접 풀고 별도로 라이즈오토그래프컬렉션을 선택했다. 261의 ‘이 호텔로 수정하기’에서 원안 유지, ‘여행코스 수정하기’에서 260이 다시 검산 후 같은 1순위 여행을 1회 갱신했다. 070은 창을 닫고 첫 변경 일차를 강조한다. 074는 선택 전 제안을 미리보기에만 반영한다. 응답 유실 때는 동일 여행·임시 안을 먼저 재조회한다.
- 1일차 예상 이동 18→19분, 귀환 포함 직선 739→829m, 자유 240→239분이다. 23일 00:20 NB2에서 출발해 00:28 귀환, 00:38까지 여유다. 2일차 이동 19→21분, 직선 829→892m, 자유 71→69분이다. 새 호텔의 안내 퇴실은 12시여서 오후 1시까지의 휴식은 숙소 확인 사항이다. 둘째 밤 미정과 3일차 전 일정, 미확인 구간은 보존했다. 실제 예약·운영·교통 확정은 포함하지 않는다.

### 조회와 편집 분리

- 기존 일반 안내와 ‘가정’에 의한 완료 발화 오인을 260→314의 예보·생성 근거·조건부 대안 분기로 수정했다. 004는 DB 읽기가 끝나고 예보를 조회한다. 083의 격자·발표 회차 캐시와 236의 지역·날짜 기준을 사용한다. 단순 조회로 제안·완료·저장이 변하지 않는다. 미래 알림은 제공하지 않는다.
- 브라우저 고정 시계 시험에서는 비활성 안내를 검증했다. 별도 실행에서 기존 인증으로 2026-12-21 17시 발표 마포구 기상청 단기예보를 실조회했다. 격자 59,127을 한 번 호출해 1,052행 확인. 22~24일 각각 24개 정시 강수형태상 강수 예보 없음, 일별 강수확률 최댓값 30·20·30%. 과거 코스 생성 당시의 근거와 구분한다. 혼합 강수·부분 누락·실패는 통제 사례다.
- 073은 실내 선호와 야외 산책 거절을 분리했다. 264·273·285는 보호일과 변경일, 장소 이름과 공통 업종, 입장 및 일정 시각을 구분한다. 이전 50개 중 10개만 전후 재실행했다. 8개 24안 저장·재조회 일치. 2개는 계단 회피 근거 부족 또는 서울 외 요청이다. 메뉴 근거와 실내 확인이 각각 1/3인 사례가 남는다. 별도로 수정 대화 4개를 세 밀도에서 검사했다.

### 이번 검증 범위

- 314·315 추가. 014·313의 격리 Chromium에서 개발 서버와 제품 빌드, 1366×768·390×844·320×700, 높이 378·420, 한영 및 양쪽 대화 입구를 확인했다. 9개 독립 숙소 복원 실행에서 원안·반영안, 확인 POST 1회, 버전 1→2, 일차별 약도 구간, 재로그인과 SQLite가 일치했다. 격리 여행 사본의 후보 4개 × 진입일 2개 × 밀도 3개 시험은 24건 모두 1회 반영, 재요청 409 후 시험별 롤백이다. 연박 동의 시험 12건은 제안 9건, 퇴실 충돌 3건이다. 추천안 3순위 선택 전 편집, 나이키 삭제·교체, 카페 추가·우선, NB2 제외, 밀도 전환 36회, 이전 P·J, 친구 동작·단체사진, 관리자 5탭 개발·빌드 각각 70조합을 확인했다.
- 이번 회차에 백엔드 1,319건(의존성 경고 3건), 연구 145건 및 ESLint·제품 빌드 통과. 첨부 18개 기준은 .verification/finish-08/QA18.csv에서 실자료·통제 및 모사 범위를 구분했다. 실기기 키보드, 실제 예약, 신규 숙박 추가, 외부 배포는 검증하지 않았다. 이전 실적과 합산하지 않는다. 실사용 DB와 기존 사용자 작업을 변경하지 않는다. 별도 요청 전 Work 묶음과 발표자료는 만들지 않는다.

## 프로젝트 마무리 09

2026-12-21. 기능은 08차에서 마감했다. 이번에는 정리와 격리 검증만 수행했다. [파일별 검토](../.verification/finish-09/파일별검토.csv) · [변경 목록](../.verification/finish-09/변경파일.csv) · [검증 결과](../.verification/finish-09/QA09.csv) · [정리 전후](../.verification/finish-09/최종정리.txt).

### 범위와 결정

- 직접 관리하는 코드·설정·JSON 319개(정리 전 96,783줄). 프런트 94, 서버 64, 루트 검사 50, 연구 98, 최상위 13. 별도 번호 자료 12개까지 331행이다. 전체 텍스트의 구문·구조와 참조, 진입점 및 동적 연결을 정적 분석하고 중복·삭제 후보와 실제 호출부를 대조했다. 모든 줄을 사람이 읽거나 모든 분기를 실행했다는 의미는 아니다. 외부 패키지, 가상환경, 자동 생성물, 인증정보, 데이터 원문·정답의 품질 재평가는 제외했다.
- 012·184·213·251에서 이전 홈·추천·상세·친구 배경에만 쓰인 규칙 63개와 혼합 규칙의 미사용 선택자 3개를 제거했다. PostCSS에서 나머지 1,513개 선택자의 상위 조건·순서·선언이 일치했다. 253의 세 화면 경계 판정을 하나로 모았다. 288의 미사용 import 한 개만 제거하고 자동 fixture는 유지했다.
- 정리 전 253은 선택 시 J 저장을 기대해 실패했다. 243도 원안 10곳과 P&J 저장본 9곳을 동일하게 비교했다. P&J 최초 저장과 화면 순서, 동일 여행의 J 원안 전체, 지연 응답과 재조회 후 불변을 각각 검사했다. 303은 과거 고정 경로를 없애 299의 검사 경로를 공유한다. 합성 자료와 실측 근거는 분리했다.
- 최종 분류는 정리 8, 기록 경로 갱신 1, 보존 299, 판단 보류 23개다. 자동 재기동 중인 서버의 003·004 등과 기준 지문에 묶인 연구 코드, 동적 호출 또는 용도가 다른 계산은 유지했다. 프로그램 추가·삭제 없이 기존 9개와 관리 문서 6개를 수정했다. 작업 전 사본은 이번 검사 폴더의 backup 아래에 원래 상대경로로 두었다. 번호는 315까지이며 316은 미사용이다.
- 개발 캐시 168개 10,061,729바이트만 선별 삭제했다. 테스트·연구 바이트코드 130개, pytest 6개, 별도 약도·비교 Vite 캐시 32개다. 기존 개발 서버와 연관된 파일 69개는 보존했다. 재측정 기준은 [무결성 기록](../.verification/finish-09/무결성.json)에 있다.

### 이번 실행

- 원본 저장소와 분리한 임시 사본, 별도 DB와 계정, 8191·5191에서 기존 start.ps1 기동·정지 2회. 격리 실행기에서 Windows 자식 프로세스 통신이 막혀 동일 사본·DB로 일반 Windows 실행 환경에서도 확인했다. 매번 직통·프록시 설문 36개 일치. 054에서 053의 표준 입출력 도구를 호출해 마포구 후보 15개, 서울 호텔 6개를 확인했다. 외부 실시간 확인과 구분한다.
- 격리 사본에 부족한 과거 회귀 입력을 보충했다. 연구 첫 실행 142 통과·2 실패·1 건너뜀 후 재실행 145건 전부 통과. 백엔드 1,319건 전부 통과. 실제 합계 1,464건이며 테스트 삭제나 대기시간 조정은 없었다. 기존 의존성 경고 3개 외에 새로 컴파일할 때 244의 108행에 기존 역슬래시 표기 경고 1개가 확인됐다. ESLint와 제품 빌드 통과.
- [브라우저 기록](../.verification/finish-09/브라우저.csv) 최종 21개 구성 통과. 병렬 실행 1회에서 취소 검사 후 성향 재검사 17번의 응답 저장 표시 뒤 다음 문항 이동을 확인하지 못했다. 009의 통신 오류 안내가 보였고 같은 설정의 단독 재검사는 통과했다. 발생 원인은 미확정이다. 최초 실패와 중간 실패는 최종 통과 건수에 더하지 않았다.
- [격리 저장 검산](../.verification/finish-09/격리DB검산.csv)에서 정리 전 1회, 이후 6회 첫째 밤 호텔 변경과 다음 날 출발, 순위·버전·약도·재로그인 복원이 일치했다. 36회 밀도 전환은 추가 저장·발화 0건이었다. 별도 제품 실행에서는 시계 고정도 해제했다. 한영 전환과 36문항·12축, 추가·삭제·교체, 실패 복구를 확인했다. 민·유리 동작 등 199개 관측 기록과 네 친구 대체 표시, 단체사진 및 고장 모사를 검사했다. 원본 111개 중 공개 등록 89개의 내용이 빌드에 포함됐다. 이전 아바타 목록과 차이 0개다.
- 관리자 5탭의 개발·제품 각 70조합에서 페이지 오류와 가로 넘침 0건. 공개 트리 430개 경로가 동일했다. 비공개 경로 안에 중첩한 Vite의 자체 모듈이 차단돼 303의 전용 합성 사이트만 정상 설치 경로의 Vite로 재검사했다. 차단을 유지하고 추가·이동·삭제 및 판정 등 17단계를 통과했다. 배포 관련 미확인 4항목은 그대로다.
- 08차 기준 18항목 중 15개 통과, 3개 부분 확인. 연박 전체 조합, 실시간 기상청 예보, 기존 자연어 표본 전체 재채점은 이번에 수행하지 않았다. 일부 수정 표현 해석 한계는 유지한다. 모바일은 Chromium 모사이며 실물 기기 평가는 하지 않았다.

### 원본 대조

실사용 DB의 파일 크기는 시작과 캐시 정리 직후 1,679,360바이트였고 19시 22분 31초 수정본은 2,162,688바이트였다. 검사 프로세스 종료 이후에도 달라져 19시 31분 38초 수정본은 2,277,376바이트였다. 작업 중 변화와 정리 효과를 구분했다. 기존 서버 로그에 추천과 저장 요청이 있으나 요청별 시각이 없어 변경 원인을 특정할 수 없다. 069는 추천 때도 임시 후보를 기록한다. 299 변경 감지로 기존 Vite가 설정을 다시 읽었고, 같은 포트와 프로세스가 유지됐다. 이 사실만으로 DB 쓰기 원인을 단정할 수 없다. 014의 전용 서버·DB, 자동 검사의 연결 경로 제한, 기동 경로를 확인했다. 실사용 DB의 내용 조회·복사·쓰기·복원은 하지 않았다. 회원별 저장 내용의 정상 여부는 판정하지 않았다. 검수 DB, 이미지, 모델과 기존 검사 자료의 대조 범위는 무결성 기록에 구분했다.

## 마무리 10차 · 보관 정리 (2026-12-21)

중복 캡처·격리 실행 사본·재생성 캐시 등 파일 56,176개와 빈 폴더 3,997개를 지정 임시휴지통의 PnJ_마무리10_20261221_202837로 이동했다. 두 이동목록과 원상복구.ps1은 해당 폴더에 보관한다. 격리 자동 검사 1,319+145건, ESLint·빌드, 기동·재기동, 브라우저 13개 구성 및 공개 목록 합성 검사를 통과했다. 서비스·디자인·번호 변경 없이 개발 종료 상태를 유지한다.
