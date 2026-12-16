# PnJ · 서울 여행 수첩

## 나의 여행 친구

[12차-4 유리의 환영·경청과 네 친구의 사진](MD모음_PHASE/PHASE12.md#12차-4) · 유리는 첫 이야기를 보내면 듣는 표정으로 바뀌어요. 입력만 할 때는 웃는 인사를 유지해요. 민·미아·준은 정면 사진으로 함께해요. `frontend`에서 빌드 후 `node tests/014_flow.mjs --expressions`로 확인할 수 있어요. 경청용 사진은 승인한 정확한 파일명을 211의 `chat`에 등록하고 컨테이너용 `.dockerignore`도 맞춰 주세요.

마이페이지 또는 여행 대화의 **친구 변경**에서 유리·민·미아·준을 고르고 미리보기를 확인한 뒤 **이 친구와 함께하기**를 누르세요. 처음 보이는 유리는 자동으로 저장되지 않아요. **취소**하면 기존 친구가 그대로 남고 **기본으로 돌아가기 → 기본으로 저장**을 누르면 ‘PnJ 여행 친구’로 돌아갑니다. 사진 없이도 선택할 수 있어요. 다음 로그인에서도 친구가 유지됩니다. 대화 원문은 저장하지 않습니다.

[12차-3 실제 화면과 다음 이미지 제작 가이드](MD모음_PHASE/PHASE12.md#12차-3) · 처음에는 정면 사진과 인사말이 함께 보여요. 전송한 뒤에는 작은 프로필을 누르면 답변을 기다리는 중에도 친구를 바꿀 수 있어요. 같은 화면을 새로고침하면 친구 설정은 유지되고 대화 입력은 새로 시작해요. `frontend`에서 빌드 후 `node tests/014_flow.mjs --friend-chat`으로 확인하세요.

[12차-2C 선택 화면과 사진 교체](MD모음_PHASE/PHASE12.md#12차-2c)를 참고하세요. 이제 네 명 모두 정면과 전신을 사용하고 사진이 열리지 않으면 같은 친구의 표식이나 실루엣을 써요. 승인 이미지 교체는 `frontend/src/images/Avatar/` 또는 `frontend/src/images/장소_기본_이미지/`에서 기존 이름을 유지하세요. 개발 서버가 파일을 감지한 뒤 일반 새로고침으로 확인하세요. 배포할 때는 `frontend`에서 `npm run build` 후 새 `dist` 전체를 반영하세요. 사진만 바꾸면 DB 작업은 없어요. 서버도 `frontend/src/211_travel_friends.json`의 활성 ID를 읽으므로 목록을 바꾸면 이 파일을 포함하고 API도 다시 시작하세요. 기존 DB는 백업 후 정상 기동하면 없는 열만 추가됩니다. 격리 검증은 빌드 후 `node tests/014_flow.mjs --friends --final-handoff --voice`, `node tests/216_friend_cache.mjs`, `node tests/219_place_images.mjs`로 실행합니다.

## 이전 변경

[11차 최종보강 2와 12차 인계](MD모음_PHASE/PHASE11_FINAL_PLUS2.md)에서 가입·대화·코스 근거·이미지와 검증 결과를 확인할 수 있습니다. 새 회원은 성별, 만 나이(1~120), 거주 국가와 지역을 입력합니다. MBTI는 선택이며 마이페이지에서 지우면 다음 답변부터 기본형입니다. 기존 회원은 빈 항목을 그대로 두어도 됩니다. 기존 DB에서는 다음 정상 서버 시작 때 빠진 열만 추가됩니다. 시작 전에는 해당 DB의 일관된 백업을 보관하세요.

여행 대화에서 조건을 말씀하신 뒤 카드의 **말씀하신 조건**을 살펴보세요. 같은 내용을 저장 후 세 가지 안내 방식에서도 확인할 수 있습니다. 사진 대신 사용한 그림에는 일러스트 표시가 있습니다. 복습은 205 → 002 → 073·209 → 207 → 074·183 → 070 순서입니다. `frontend`에서 `node tests/014_flow.mjs --final-handoff --voice`로 격리 회원 비교를 실행합니다.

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

기존 `start.ps1`·`stop.ps1`로 실행하고 로그인한 뒤 **나를 위한 서울 여행**에서 기분, 기간, 원하는 여행을 순서대로 입력한다. 예를 들어 2박 3일을 고르고 ‘넷플릭스 보면서 치킨을 시켜 먹는 호캉스’를 말해 본다. 시설 안내가 있는 항목과 예약 전 확인할 사항은 카드에서 확인한다. 코스를 직접 선택하면 같은 계획을 P·P&J·J로 볼 수 있다.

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
2. 시작일과 종료일을 고르거나 **아직 미정**을 누른다. 당일부터 3일까지 코스를 구성한다. 숙박과 날짜 사이의 이동은 별도 확인이 필요하다.
3. 여행 스타일에 원하는 활동·지역·피할 조건을 한 문장으로 답하고 **전송**한다. **스타일 생략**도 가능하다. 예를 들어 “관악구에서 산책하고 싶어”라고 입력하면 관악구 안에서 산책 근거를 찾는다.
4. 추천 카드에서 날짜별 장소 순서와 현재 마음·평소 성향을 반영한 이유를 읽는다. 최대 3개를 제시하며 조건을 지키는 후보가 부족하면 가능한 수와 이유를 보여 준다.
5. **이 코스 선택**을 누르면 저장된 계획이 P&J로 열린다. P 또는 J로 바꿔 같은 장소와 순서를 다른 방식으로 볼 수 있다. 다음 로그인에서는 **마이페이지 → 저장한 여행**으로 돌아온다.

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
