# 파일 생성 순서

다음 번호는 **222**이다. [12차-4 표정 전환과 검증](MD모음_PHASE/PHASE12.md#12차-4)을 확인한다. 000부터 221까지 프로젝트 전체에서 한 번씩 썼다. 새 파일을 만들 때 이 표를 이어 쓰고, 삭제한 파일은 해당 번호의 이력을 남긴다. 화면을 따라 읽는 순서는 README에 있다.

| 번호 | 실제 경로 | 역할과 입출력 | 수업에서 연결한 내용 | 새로 추가한 개념 |
|---|---|---|---|---|
| 000 | `backend/000_questionnaire.json` | 버전·축·문항 ID → 화면 문구와 공식 채점 방향 | 해당 없음. IPIP 원표와 지침을 사용 | 고정 번역, 축별 선정 이유, 문항별 출처·원표 내 위치 |
| 001 | `backend/_001_database.py` | DB 경로 → SQLite 연결과 표·인덱스 | Python 기초 121–128행 예외 처리 | 트랜잭션·외래 키·회원당 작성 중 검사 1개 |
| 002 | `backend/_002_accounts.py` | 입력·쿠키 → 검증된 회원 | Python 기초 121–128행 예외 처리 | 이메일 정규화, Argon2id, 만료 세션 |
| 003 | `backend/_003_assessments.py` | 버전·문항 ID별 원응답 → 초안 또는 12개 점수 | Python 기초 56–95행 자료구조·함수·합산, Python 모듈 1–24행 import·datetime | 입력 검증, 회차, 수정 버전, 원자적 완료 처리 |
| 004 | `backend/_004_main.py` | HTTP 요청 → 인증된 API 응답 또는 웹 화면 | Python 모듈 1–24행 import와 HTTP 상태 코드 | FastAPI 라우트·Origin 검사·정적 파일 |
| 005 | `frontend/src/005_main.jsx` | HTML의 root → React 앱 | 해당 없음 | React 진입점 |
| 006 | `frontend/src/006_api.js` | 경로·메서드·데이터 → 서버 JSON/오류 | 해당 없음 | fetch와 동일 출처 쿠키 |
| 007 | `frontend/src/007_App.jsx` | 서버의 회원·검사 상태와 사용자 동작 → 홈·마이페이지·화면 전환 | 해당 없음 | React 상태와 세션 복원 |
| 008 | `frontend/src/008_Auth.jsx` | 가입·로그인 입력 → 제출할 양식 | 해당 없음 | 브라우저 양식 검증과 오류 표시 |
| 009 | `frontend/src/009_Survey.jsx` | 설문·초안 → 문항 선택·이동·완료 요청 | 해당 없음 | 문항 ID별 선택 상태, 언어 전환 |
| 010 | `frontend/src/010_Profile.jsx` | 축과 저장된 점수 → 레이더 차트·텍스트 결과 | 시각화 노트북 24번째 셀(In[66]), 인덱스와 값을 점으로 표시 | SVG, 극좌표, 화면 반올림 |
| 011 | `frontend/src/011_TravelArt.jsx` | 서울 여행 서비스 첫 화면의 안내용 그래픽 | 해당 없음 | 직접 작성한 UI 도식 |
| 012 | `frontend/src/012_styles.css` | 화면 상태·폭 → 색·배치·글자와 조작 영역 | 해당 없음 | 반응형 CSS |
| 013 | `tests/_013_test_api.py` | 테스트 계정·분리 DB·HTTP 요청 → 서버 회귀 검사 | Python 기초 56–95행 딕셔너리·집합 | pytest fixture와 TestClient |
| 014 | `frontend/tests/014_flow.mjs` | 빌드된 앱·임시 DB·로컬 브라우저 → 실제 화면 검증 | 수업 외 추가한 테스트 | Playwright Core, 브라우저 조작·화면 측정 |
| 015 | `backend/_015_intent.py` | 현재 텍스트·선택한 이전 상태 → 버전 있는 해석 결과 | NLP 수업의 전처리 단계 분리, LangGraph 조건 분기 예제의 상태 구조와 비교 | Pydantic 입출력, 제한된 상태 재사용, 변경 병합 |
| 016 | `backend/_016_baseline.py` | 문장 → 절별 표준 라벨·수정 지시·확인할 표현 | NLP 수업 `03 한국어 영화 리뷰 감성 분류-kiwi.ipynb` 셀 3·4·6 및 `01 토큰화 및 형태소 분석-NLTK.ipynb`의 정규화 | 한·영 어구 사전, 부정 범위, 긴 어구 우선 인식 |
| 017 | `frontend/src/017_Mind.jsx` | 텍스트·명시적 이전 선택 → 감정·활동·조건·미정 표시 | 수업 외 UI | 로그인 탭 메모리, 생략·명시적 재사용·지우기 |
| 018 | `tests/018_intent_cases.json` | 합성 문장과 이전 상태 → 비교할 정답 | 시계열 수업의 분할·훈련 전용 전처리 및 NLP 수업의 train/test 분리 원칙 | 문장 가족 단위 분리, 다중 슬롯·정정 정답 |
| 019 | `tests/_019_test_mind.py` | 합성 정답·테스트 계정 → 회귀 검사와 문장별 차이 | 수업 외 서비스 테스트, NLP 수업의 예측·정답 대조 원리 | 슬롯별 일치 및 변경 순서 비교, 원문·프로필 비저장 검사 |
| 020 | `_020_dev_servers.py` | 포트·명령 → 서버 준비 확인, 로그·종료 | 수업 외 Windows 개발 실행 | Windows Job Object, PID 소속 검증, Uvicorn 개발용 작업자 교체 |
| 021 | `research/_021_annotation.py` | 발화·주석 JSON → 015 호환 상태와 언급 검증 | 07/05 fine tuning_lora 셀 4의 질문·정답 분리 | 주체·시점·부정·명시적 강도와 근거, 변경 연산의 양쪽 대상 검사 |
| 022 | `research/022_development.json` | 합성 학습 예시 9건·검증 4건과 gold | 같은 수업 셀 4·5의 샘플·정답 분리, 문장은 PnJ에서 작성 | family, 작성 출처, 검수 상태, 다중 레이블 |
| 023 | `research/023_final.json` | 별도 고정한 신규 합성 평가 8건과 gold | 수업 코드 직접 인용 없음. 018과 분리 | 모델 최초 비교 시점의 가족별 분리 평가, 사람 검수 대기 |
| 024 | `research/_024_compare.py` | 모델·분할 → 문장별 예측·지표. 5차 학습 자료 내보내기는 041을 안내 | 06/07 BERT 셀 2, 07/01 ollama_openllm 18–19·38–40행, 07/05 LoRA 셀 4·5·7 | 동결 BERT 최근접 비교, 로컬 채팅과 스키마·값 검증, 계측 |
| 025 | `tests/_025_test_research.py` | 주석·메시지·생성 스키마 → pytest 검사 | 07/05 LoRA 셀 4의 대화 형식 | 분할 누출·강도 근거·허용값·지표 지원 범위 검사 |
| 026 | `research/_026_prepare_emotions.py` | AI Hub 2종·GoEmotions → 출처별 정제 JSONL·통계·분포 PNG | 03/02 데이터분석 및 시각화 셀 21·23·24·28·29, 06/03 kiwi 셀 10 | Excel/JSON 대화 대조, 학습 단위·미주석 구분, 그룹 누출 제거 |
| 027 | `research/_027_train_emotions.py` | 026 분할 → TF-IDF·mBERT 체크포인트, 평가·오류 기록 | 06/03 kiwi 셀 7·10·14 및 06/07 BERT 셀 2 | 단일·복수 레이블별 손실, 부분 미세조정, 검증 임계값, 별도 시험 표본 |
| 028 | `data/pnj/028_travel.json` | 편집 가능한 한·영 학습 174·검증 46행과 021 정답 | 데이터는 AI 작성, 수업 문장 인용 없음 | 같은 상황·번역·대조쌍의 family와 사람 검수 표시. 로컬 전용 |
| 029 | `data/pnj/029_blind.json` | 새 상황 16개의 비교용 발화와 정답 | 데이터는 AI 작성, 수업 문장 인용 없음 | 프롬프트 작성과 분리한 합성 평가. 로컬 전용 |
| 030 | `research/_030_travel_compare.py` | 합성 입력 → 규칙·저장한 분류기·Qwen 예측, 동일 상태 계약의 평가 | 07/01 ollama_openllm 18–19·38–40행, 07/05 LoRA 셀 4 | 원문 근거·이전 슬롯 검증, 언어별 비교, 알려지지 않은 레이블의 기권 |
| 031 | `research/_031_qwen_probe.py` | 028 형식 감사·QLoRA 배치 점검, 041에서 재사용하는 메시지 변환 | 07/05 fine tuning_lora 셀 4·7·11·13 및 05 fine tuning_Assignment 셀 2·5·8·9 | 4차 정답 마스크·NF4·VRAM 이력. 5차부터 실제 내보내기·학습은 041 사용 |
| 032 | `tests/_032_test_training.py` | 고정 합성 예문 → 근거·이전 값·정답 변환·분할·검수 검사 | 07/05 LoRA 셀 4의 메시지 형식 | 계약 거부·기권과 감정 미검출 구분 |
| 033 | `data/pnj/033_candidates.json` | 희귀 표현 학습 후보 6건과 수정 가능한 제안 정답 | 직접 작성한 합성 자료 | 문장 가족·대화 ID·검수 대기 |
| 034 | `data/pnj/034_final_intake.json` | 독립 평가 입력 8건과 이전 상태 | 직접 작성한 합성 자료 | 원문만 보고 사람이 별도로 정답 작성 |
| 035 | `research/_035_review_store.py` | 원본 JSON + SQLite 검수 결정 → 최신 수정본·승인 스냅숏 | 01_Python/01_basic.py 56–95행 사전·집합·함수 | 원본 지문·결정 이력·동시 수정 검사·평가 봉인 |
| 036 | `research/_036_review_api.py` | 로컬 검수 HTTP 요청 → 별도 저장·이동·정적 화면 | 기존 FastAPI와 035 재사용, 직접 참고한 수업 셀 없음 | 루프백·동일 Origin·별도 DB |
| 037 | `frontend/review/037_Review.jsx` | 원문·이전 상태·원안 → 한국어 편집기와 사람 결정 | 수업 외 React, 기존 021 계약 | 일반 검수와 독립 평가 전용 진입 |
| 038 | `frontend/review/038_Review.css` | 검수 항목·상태 → 데스크톱 및 모바일 배치 | 수업 외 CSS | 입력 레이블·상태와 원안 비교 |
| 039 | `frontend/review/039_build.mjs` | JSX·CSS → 로컬 검수 정적 파일 | 수업 외 esbuild | 사용자 앱과 다른 빌드 경로 |
| 040 | `research/040_qlora.json` | 입력 설정 → 041 검증·학습·생성 조건 | 07/05 fine tuning_lora 셀 7·11, 05 fine tuning_Assignment 셀 5·8 | 모델 리비전·NF4·LoRA 설정 |
| 041 | `research/_041_reviewed_training.py` | 승인된 학습·검증 → JSONL·어댑터·손실·재로딩 | 07/05 fine tuning_lora 셀 4·7·11·13, 05 fine tuning_Assignment 셀 2·5·8·9 | 최신 승인 재대조·패딩과 정답 EOS 구별·실패 상태 |
| 042 | `research/_042_reviewed_evaluation.py` | 동일한 원문과 정답 → 모델별 지원 지표·자원·오류 | 07/05 fine tuning_Assignment 셀 11의 기대값 대조 | 회피 양성 분모·정정 순서·계약/의미 분리 |
| 043 | `tests/_043_test_review.py` | 격리된 예문·SQLite → 검수 저장·봉인·접근 검사 | 01_Python/01_basic.py 56–95행 | 원본 불변·동시 충돌·회원 DB 보호 |
| 044 | `tests/_044_test_reviewed_models.py` | 소형 테스트 자료 → 승인·토큰·평가 검사 | 07/05 fine tuning_lora 셀 4·11 | 패딩 마스크·변조·기권 및 회피 양성 분모 |
| 045 | `frontend/tests/045_review.mjs` | 격리 검수 서버와 Chromium → 상호작용·화면 확인 | 수업 외 Playwright Core | 수정·재접속·봉인 및 모바일 테스트 |
| 046 | `data/pnj/046_codex_train_a.json` | 028 학습 앞 86건에 대한 Codex 판단과 사람 승인 6건 대조 | 수업 문장 인용 없음 | 원안 지문·별도 수정 권고 |
| 047 | `data/pnj/047_codex_train_b.json` | 028 학습 뒤 88건의 Codex 주석·보류 질문 | 수업 문장 인용 없음 | 부정 범위·이전 요청의 시점 대조 |
| 048 | `data/pnj/048_codex_validation_candidates.json` | 028 검증 46건·033 후보 6건의 Codex 판단 | 수업 문장 인용 없음 | 장소 한정 회피와 문장 가족 |
| 049 | `research/_049_ai_experiment.py` | 원본·사람 결정·Codex 주석 → 출처별 선정·실험 번들·어댑터 | 07/05 fine tuning_lora 셀 4·7, 05 fine tuning_Assignment 셀 9 | 사람 승인 모드와 별도 판본·지문 재확인 |
| 050 | `tests/_050_test_ai_experiment.py` | 임시 결정·합성 예문 → 출처·보류·분할·변조 검사 | 07/05 fine tuning_lora 셀 4 | 두 학습 모드의 격리 |
| 051 | `research/_051_loss_plot.py` | 실제 학습 로그 → 배치 손실·토큰 가중 평균·검증 실측점 PNG | 03/02 데이터분석 및 시각화 셀 23·24 | 손실 단위·실측 step·epoch 끝 검증 관측 |
| 052 | `backend/_052_tourism_data.py` | 소량 공식 API 응답 → 원천 회차·호출 기록·통합 장소/행사 목록 | 01/02_module.py 19–23행 요청·상태 확인, 03/02 데이터분석 및 시각화 셀 21·22 결측 점검 | 키를 제외한 원천 저장, 영문 연결 근거, 사진별 권리, 원자적 파일 교체 |
| 053 | `backend/_053_tourism_mcp.py` | 정제 목록과 지역·날짜·활동 필터 → 최대 세 후보를 반환하는 읽기 전용 MCP 도구 | 09/MCP 연동.pdf 16–19·26쪽, 01 github_mcp_client.py 38–98행 | stdio 서버, 명시된 근거만 인정하는 장소 계약 |
| 054 | `backend/_054_tourism_graph.py` | 기존 요청 해석 → 장소·행사 분기 → MCP 호출 → 조건 재검증·설명 | 08/01 langgraph_basic.py 30–65행, 02 langgraph_conditional_edge.py 95–127행, 03 langgraph_loop.py 112–173행, 09 GitHub 클라이언트 38–98행 | 최소 환경 자식 프로세스, 입력 스키마 검사, 실패 분류·시도 상한 |
| 055 | `frontend/src/055_Tourism.jsx` | 새 검색 조건·선택한 이전 상태 → 로그인 회원의 후보 화면 | 09/01 github_mcp_client.py 81–98행의 오류·구조화 결과 순회 | 권리 확인 사진, 자료 출처·운영기관, 확인 필요 표시 |
| 056 | `research/_056_tourism_search.py` | 같은 7개 장소와 공개 개발 질문 4개 → 키워드·임베딩 순위 및 근거 검사 | 06/07 BERT 문맥기반 검색 의도 분석.ipynb 셀 2의 질의·문서, 셀 3의 SBERT 설치 주석 | 동결 인코더의 패딩 제외 평균·코사인, 공개 문서 벡터 캐시 |
| 057 | `tests/_057_test_tourism.py` | 격리 요청·DB → 인증·결측·일치 조건·오류 종료 검사 | 08/03 langgraph_loop.py 112–138행, 09 GitHub 클라이언트 오류 분기 | 실제 자료 검증과 통제된 실패 사례 분리 |
| 058 | `frontend/tests/058_tourism.mjs` | 014의 로그인 세션·실제 카탈로그 → 화면과 반환 레코드 비교 | 09 GitHub 클라이언트 81–98행에서 반환값을 읽는 순서 | 실브라우저 날짜·지역·원문 링크·사진 표시·모바일 검증 |
| 059 | `backend/_059_expand_tourism.py` | 원천 검색·상세·시설별 공식 안내 → 추천용 서울 카탈로그 | 01/02_module.py 19–23행, 03/02 데이터분석 및 시각화.ipynb 셀 21·22 | 호출 상한, 활동의 직접 근거, 기존 자료를 보존하는 오프라인 재현 |
| 060 | `backend/_060_semantic_search.py` | 공개 장소와 한·영 질의 → 장소별 코사인, 세 방식 비교 | 06/07 BERT 문맥기반 검색 의도 분석.ipynb 셀 2·3, 06/04 단어 임베딩 Word2Vec.ipynb 셀 6 | 다국어 SBERT의 양자화 ONNX, 공개 장소 벡터 캐시 |
| 061 | `backend/_061_personalization.py` | 조건·후보·본인 성향 → 최대 세 경험과 점수 기여 | 01/01_basic.py 56–95·103–105행 | 확인·위반·미확인, 가중치 재정규화, 다양성 |
| 062 | `backend/_062_recommendation_graph.py` | 현재 요청 → 자체 MCP 조회 → 검증·개인화·한정된 재조회 | 08/01 langgraph_basic.py 30–65행, 02 langgraph_conditional_edge.py 95–127행, 03 langgraph_loop.py 126–160행, 09/01 github_mcp_client.py 38–98행 | 회원정보와 공개 도구 인자 분리, 같은 신호의 이중 가산 방지 |
| 063 | `frontend/src/063_Recommendations.jsx` | 오늘의 요청 → 한 장소 경험·근거·개발용 계산 내역 | 09/01 github_mcp_client.py 81–98행 결과 순회 | 구조화된 이전 상태의 명시적 선택, 조건부 방문 안내 |
| 064 | `tests/_064_test_recommendations.py` | 격리 회원·공개 테스트 입력 → 추천 계약 회귀 검사 | 08/03 langgraph_loop.py 128–157행의 종료 조건, 09/01 github_mcp_client.py 81–93행의 오류 확인 | 소유권·조건·실패 시 재조회와 점수 검증 |
| 065 | `research/_065_compare_recommendations.py` | 실제 API로 가입·검사한 격리 회원 두 명 → A–F 비교와 그래프 도식 | 01/01_basic.py 사전 순회, 08/02 langgraph_conditional_edge.py 95–127행 | 가중치 단계별 동일 자료 비교와 실제 그래프 추출 |
| 066 | `backend/066_course_facts.json` | 12개 장소 ID → 계절별 운영·요금·체류 근거·40개 도보 구간 | 01_Python/02_module.py 19–23행 요청·응답, 03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 21–22번째 셀의 결측 집계 | 경로망 응답·방향·출처와 미확인 분리 |
| 067 | `backend/_067_course_schedule.py` | 핵심·주변·여행 제약 → 방문 순서·최소/최대 시각·제외 이유 | 01_Python/01_basic.py 56–105행 사전·함수·정렬, 02_module.py의 datetime, 08/02 langgraph_conditional_edge.py 95–127행 분기 | 시간 구간 누적, 입장 마감·예약·휴일 검사 |
| 068 | `backend/_068_course_graph.py` | 개인화 핵심 조회 → 실제 MCP → 공통 코스 | 08/02 langgraph_conditional_edge.py 95–127행 route_question, 09/01 github_mcp_client.py 38–98행 목록·스키마·호출 | 동일 상태 재사용, 종료 조건과 소유권 분리 |
| 069 | `backend/_069_travel_plans.py` | 서버 제안 ID → 회원별 선택·스타일·진행 | 01_Python/01_basic.py 83–105행 일반 함수·사전, 기존 001 쓰기 트랜잭션 | 후보 만료, 재전송 중복 방지, 진행 revision |
| 070 | `frontend/src/070_Courses.jsx` | 저장된 계획 한 건 → P·P&J·J 화면·지도·진행 동작 | 08/02 langgraph_conditional_edge.py 95–127행 분기, 09/01 github_mcp_client.py 81–98행 응답 순회 | 같은 ID로 세 안내, 위치도·범위·출처 표기 |
| 071 | `tests/_071_test_travel_plans.py` | 격리 DB·공개 장소 → 계약·예약·회원 격리·경합 검증 | 08/02 langgraph_conditional_edge.py 95–127행 경로별 동작 | 만료·재로그인·지연·의미 중복의 회귀 검사 |
| 072 | `frontend/tests/072_courses.mjs` | 격리 회원과 Chrome → 세 모드·불가능한 일정·저장 화면 대조 | 09/01 github_mcp_client.py 81–98행 오류·반환 확인 | 화면과 서버 순서 대조, 전환 도중 재추천 감시 |
| 073 | `backend/_073_travel_chat.py` | 구조화한 기분·기간·최신 스타일·회원 성향 → 날짜별 실코스 최대 3개 | 08/01 langgraph_basic.py 29–66행, 08/02 langgraph_conditional_edge.py 95–127행 상태·노드·조건부 종료 | 대화 턴 병합, 일정 조합의 중복 방문·전체 비용 검사 |
| 074 | `frontend/src/074_TravelChat.jsx` | 여행 친구와의 대화 → 날짜·스타일 편집, 로딩·오류 복구·후보 선택 | 08/02 위 분기, 09/01 github_mcp_client.py 84–98행 응답·오류 확인 | 한글 조합 중 전송 방지, 요청 취소·중복 방지, 결과 제목으로 초점 이동 |
| 075 | `frontend/tests/075_travel_chat.mjs` | 격리 브라우저 → 대화·TOP 3·회원별 저장·서버 응답 대조 | 09/01 github_mcp_client.py 73–98행 반환값 확인 | 사진 디코딩·화면 배치·중복 요청 수·재시도 확인 |
| 076 | `tests/_076_test_travel_chat.py` | 날짜·코스·격리 회원 → 누락·정정·필수 조건·소유권 회귀 | 08/02 langgraph_conditional_edge.py 95–127행 경로 분기 | 날짜 미정·기간 한도·일부 날짜 조회 실패·원문 비저장 검사 |
| 077 | `backend/077_gwanak_places.json` | 관악구 TourAPI 4개 공식 레코드 → 053에서 지역 조회와 추천에 병합 | 01_Python/02_module.py 19–23행 HTTP 응답 확인을 자료 점검에 적용 | 공식 장소 ID·활동 근거·사진 권리·확인 시점, 미확인 필드 분리 |
| 078 | `research/_078_expand_tourism.py` | 서울 관광 원천 → 자치구·활동별 상세 표집과 079 재생성 | 01_Python/02_module.py 19–23행 HTTP 응답 확인 | 원천별 캐시, 여가 활동의 증거, 기존 ID·명칭 중복 및 사진 권리 검사 |
| 079 | `backend/079_seoul_places.json` | 관광공사 150곳·서울시 공원 2곳 → MCP 공개 장소 | 같은 수업 구간을 078의 실제 수집에 적용 | 출처가 제공한 사실과 PnJ 활동 태그 분리 |
| 080 | `backend/080_nightlife_places.json` | 공식 안내·주최자 예매 공지 → 야간·음악·교류 장소와 행사 10건 | 01_Python/02_module.py 19–23행 응답 확인 | 영업 시작 요일, 익일 폐장, 회차별 집결·마지막 접수 |
| 081 | `backend/_081_experience_intent.py` | 요청 → 주요·보조 희망, 필수와 회피, 한 장소에서 함께 확인할 활동 | 01_Python/01_basic.py 83–105행 함수·사전·정렬, 08/02 langgraph_conditional_edge.py 95–118행 분기 | 절 안에서 부정이 걸리는 활동과 최근 정정을 구분 |
| 082 | `research/_082_compare_experiences.py` | 격리 회원·합성 요청 11개 → 실제 API·MCP·코스와 활동 근거 대조 | 08/02 langgraph_conditional_edge.py 95–127행, 09/01 github_mcp_client.py 73–98행 응답 검사 | 순위 외에도 각 핵심 장소의 출처, 활동, 자유 일정과 성향 보존 확인 |
| 083 | `backend/_083_seoul_weather.py` | 서울 구·여행 날짜 → 기상청 발표 회차, 시간 범위와 예보 또는 미확인 사유 | 01_Python/02_module.py 12~23행 시각·HTTP 응답 | 기상청 격자·발표 간격, 동일 격자 동시 조회와 오류 캐시 |
| 084 | `backend/084_tourism_update.json` | 공개 행사 16건과 기존 청음시설 2곳의 좌표 근거 → 관광 MCP | 01_Python/02_module.py 19~23행 수집 응답 검사 | 좌표 보강은 시설명·도로명 번지 일치 시에만 적용 |
| 085 | `research/_085_audit_external.py` | 6종 외부 자료 → 대화·발화·댓글·레이블·중복 집계 | 03/02 데이터분석 및 시각화.ipynb 셀 21·23·27 | 구획별 동일 문장·상황 지문, TSV·JSON 이중 집계 방지 |
| 086 | `research/_086_refresh_tourism.py` | 제한된 관광공사·서울시 표본 조회 → 084 재생성 | 01_Python/02_module.py 19~23행 HTTP 응답 | 키 없는 전송 점검, 공개 표본·인증 조회 구분, 원천 재사용 |
| 087 | `research/_087_api_check.py` | 서버 키 이름 → 오프라인 설정 상태. 명시적 네이버 작업 → 실제 결과 상태·개수 | 01_Python/02_module.py 19~23행 HTTP 응답 | 신규 API HUB 헤더·데이터랩 POST, 1회 호출·리다이렉트 차단 |
| 088 | `tests/_088_test_external_apis.py` | 합성 후보·예보 → 세 순위·점수 미산출·날짜 미정·중복 호출 검사 | 01_Python/01_basic.py 92~105행, 02_module.py 19~23행 | 격리된 테스트에서 제공자 비용 없이 상태와 호출 횟수 확인 |
| 089 | `research/_089_bulk_tourism.py` | 서울 국·영문 페이지와 상세 → 중복을 정리한 기본 장소와 추천 후보·공개 장소 벡터 | 01_Python/02_module.py 19~23행 HTTP 응답 확인, 기존 052·060·078 | 페이지·상세 별 재개, 원천 ID와 주소·좌표로 번역명 대조 |
| 090 | `backend/_090_trip_choices.py` | 날짜별 후보·조건 → 같은 기준의 직접·유사·발견 코스를 적합도순으로 열거 | 01_Python/01_basic.py 92~105행 평균과 정렬 | 점수가 있는 날의 정확한 평균, 우선순위 큐로 조합을 필요한 순서만큼 열거 |
| 091 | `research/_091_phase11_data.py` | 여섯 원천 → 발표용 분포와 로컬 분할 JSONL | 03/02 데이터분석 및 시각화 셀 21·23·24·27 | 대화·상황·발화 지문 교차 검사와 파일 재검증 |
| 092 | `research/_092_phase11_emotion.py` | 원천별 단일·다중 감정 학습 및 기존 모델과의 비교 | 06/03 한국어 영화 리뷰 감성 분류-kiwi 셀 7·14와 06/07 BERT 문맥기반 검색 의도 분석 셀 2 | 기존 학습 노출 제외, 레이블별 지표와 임계값 |
| 093 | `research/_093_phase11_intent.py` | 승인·AI 검수 자료 → 고정 프롬프트 QLoRA 어댑터 및 의도 평가 | 07/05 fine tuning_lora 셀 4·7·9·11·13·14, 03/02 시각화 셀 23~25, 040·041 | 과거 정답 지문 대조, 배치 추론과 항목별 의미 검증 |
| 094 | `research/_094_phase11_empathy.py` | 언어별 대화 → 문자 GRU 답변 생성·복원·평가 | 06/05 문자 RNN 셀 4~7, 06/06 문장 RNN 셀 3~8 | 답변 이전 발화로 초기 상태 구성, 정답 문자 손실과 무정답 생성 분리 |
| 095 | `data/pnj/095_intent_train.json` | 직접 작성·Codex 검수한 학습 48문장과 근거 | 수업 데이터 인용 없이 기존 021 주석 계약 적용 | 가족·검수 주체 기록 |
| 096 | `data/pnj/096_intent_eval.json` | 새 평가 51문장과 요청 진단 10문장의 고정 정답 | 기존 021 계약과 042 비교 방식 | 공개 진단과 모델 미학습 평가 구획 분리 |
| 097 | `backend/_097_companion_reply.py` | 해당 발화와 기존 해석 → 한·영 동반자 응답 | 06/06 문장 RNN 셀 3·8의 대화쌍·응답 선택 | 화자·시점 단정 억제, 연구용 표현과 요청 상태 분리 |
| 098 | `tests/_098_test_phase11.py` | 가상 대화·구획 → 서비스 말투·누출 회귀 | 091의 구획 검사와 097의 표현 선택 | 응답 전후 추천 입력 동등성 |
| 099 | `research/_099_test_phase11_research.py` | 인공 사례와 텐서 → 연구 파이프라인 검사 | 03/02 데이터분석 및 시각화 셀 21·27, 091~094 | 데이터 누출·응답 토큰만의 손실·가중치 재로딩 대조 |
| 100 | `research/_100_empathy_prompt.py` | 공개 진단문 → 로컬 Qwen 공감 응답·지연 기록 | 07/01 ollama_openllm.py 16~31행, 02/02_langchain.py 19~22행 | 모델 지문·CPU 추론 확인, 공감 지시 비교 |
| 101 | `research/_101_multisession_audit.py` | 외부 71678의 TXT·JSON 쌍 → 세션·발화·요약 집계 | 03/02 데이터분석 및 시각화 셀 21·23 | 한 쌍씩 읽기, 동일 ID·이전 세션 대조 |
| 102 | `backend/_102_context_rules.py` | 한·영 절과 이전 상태 → 본인 현재 상태와 언급 주석 | 06/03 한국어 영화 리뷰 감성 분류-kiwi 셀 4·14, 08/02 조건부 엣지 96~105행 | 주체·시점·부정 범위를 먼저 판별 |
| 103 | `data/pnj/103_contrast.json` | AI 작성 8가족, 32개 대조 사례 → 명시한 슬롯만 채점 | 수업 원문 사용 없음, 095·096 형식 참고 | 미주석과 빈 정답 구별 |
| 104 | `research/_104_scope_compare.py` | 동일 발화·고정 예측 → 네 방식의 점수·그림 | 06/07 BERT 문맥기반 검색 의도 분석 셀 2, 03/02 셀 21·23, 기존 041·042·093 | 동일 입력 지문, 조건 충돌 기록, 관용어만 쓰는 대조군 |
| 105 | `backend/_105_context_reply.py` | 자기·현재 절 → 공통 공감, 오프라인 T/F | 02/02_langchain.py 19~22행의 입력과 표현 분리, 기존 097 | 추천 상태를 수정할 수 없는 표시 함수 |
| 106 | `research/_106_reply_compare.py` | 공개 18발화 → 한국어·영어 응답·반복·지연·그림 | 02/02_langchain.py 19~22행, 기존 094·100 | 같은 로컬 모델의 입력 표현 비교 |
| 107 | `data/pnj/107_human_prompts.json` | 사람이 정답·평점을 작성할 독립 후보 32+12개 | 새로 작성한 합성 상황, 수업 원문 사용 없음 | 정답·평점 없는 검수 전용 발화 |
| 108 | `research/_108_human_study.py` | 검수지를 만들고 사람이 명시적으로 완료한 결과 봉인 | 기존 035 정규화·지문, 06/07 셀 2 입력 분리 | 균형 무작위 배정, 근접 발화 점검, 덮어쓰기 차단 |
| 109 | `research/109_review.html` | 한국어 로컬 검수지 템플릿 → JSON 초안 | 수업 웹 양식 차용 없음, 기존 035의 초안·확정 구분 | 오프라인 파일 저장·복원, 연속 주체·시점 입력 |
| 110 | `tests/_110_test_context.py` | 실제·희망·타인·부정 및 서비스 표현 회귀 | 06/03 셀 14 결과 대조, 기존 098 | 문맥 경계 반례, 이전 상태 불변 검사 |
| 111 | `research/_111_test_scope_study.py` | 하이브리드와 검수 봉인의 격리 시험 | 기존 035·104·108 | 합성 fixture에서 불완전 평정과 중복 봉인 거부 |
| 112 | `frontend/tests/112_human_review.mjs` | PC·모바일 오프라인 검수지 브라우저 시험 | 기존 014·035, 직접 해당하는 수업 브라우저 코드 없음 | 초안 다운로드·복원, 평정과 화면 폭 확인 |
| 113 | `data/processed/phase11-extra/human-v1/private/113_intent_crosswalk.json` | 32문항 38묶음별 Codex의 부분 대응과 유보 이유, 로컬 전용 | 프로젝트 015·016·108의 허용값과 사람 자유 주석, 직접 대응하는 수업 코드 없음 | 봉인 답변 지문과 묶음 번호로 원본 연결, 채점·학습 제외 |
| 114 | `research/_114_human_results.py` | 배정·봉인·양식 일치 검사, 공감 답변 재현 및 방식별 평균·반복 집계 | 시각화 노트북 셀 14·21·23, 기존 035·108 | 의도 예측 없이 주석 대응, A/B에서 실제 방식 복원, 재사용과 한 답 안의 반복 구분 |
| 115 | `research/_115_human_report.py` | 114의 결과를 그림·JSON·로컬 대조표로 출력 | 시각화 노트북 셀 24·25, 108의 새 폴더 게시 방식 | 자유 입력을 안전하게 표시하고 당시 답변과 대응 제안을 분리 |
| 116 | `research/_116_partial_intent.py` | 봉인 및 113 대조 → 범위 고정 후 여섯 방식의 부분 검출 | 03/02 셀 23, 06/07 BERT 셀 2, 07/05 LoRA 셀 11 | 출력 확인 전에 평가 기준 지문 생성, 보류 칸 출력 폐기 |
| 117 | `backend/_117_daily_context.py` | 일상 표현을 절·사람·시점·근거별로 구별 | 06/03 Kiwi 셀 4·6·14, 08/02 94~103행 | 감정의 미정과 해석 실패를 분리 |
| 118 | `backend/_118_daily_reply.py` | 117의 사건·상태·희망으로 표시용 응답 구성 | 02/02 19~22행, 06/06 RNN 셀 3·8 | 조건문과 T/F 표현은 추천과 분리 |
| 119 | `research/_119_response_audit.py` | 공개 개발 예문 → 공감 네 방식 비교와 그림 | 02/02 19~22행, 06/07 셀 2, 03/02 셀 23~25 | 응답 지문으로 자동 검사와 Codex 판독 연결 |
| 120 | `research/120_practice.html` | human-v2 연습 3문항 입력·복원 | 08/02 21~48행, 06/07 셀 2, PnJ 109 | 선택적 탭 임시저장, 판본·구성 확인, 제안 분리 |
| 121 | `backend/_121_refinement.py` | 기존 희망과 후속 요청 → 날짜별 변경·숙박 희망 | 08/02 21~48·94~115행, 06/03 셀 4·6 | 같은 세션 안에서 순서대로 재해석, 충돌 시 재확인 |
| 122 | `research/122_reply_review.json` | 119 응답별 Codex 판독 기준·항목 번호·지문 | 공개 개발 예문과 실제 출력 직접 판독 | 자동 검사와 사람 점수 구분 |
| 123 | `research/_123_corpus_fit.py` | 정제 6종과 외부 멀티세션 → 집계 | 03/02 셀 21·23, PnJ 091·094·101 | 연속 화자쌍과 세션 연결을 별도로 확인 |
| 124 | `research/124_transfer.json` | 별도 합성 개발 12상황과 사전 관찰 기준 | Codex 직접 작성 | 주체·시간·부정과 핵심 전체·일부 반영 구별 |
| 125 | `backend/_125_display_guard.py` | 117·118과 모호한 표현 점검 → 앱 문구 | 08/02 94~103행 | 반어 가능성·영어 관용 표현의 단정 방지 |
| 126 | `research/_126_test_kp.py` | 가상 검수·평가·발화쌍 입력 → 11-K~P 연구 회귀 | 06/07 셀 2, 116·119·123 | 자료 혼입과 출력 덮어쓰기 차단 검사 |
| 127 | `research/127_scenes.json` | 새 합성 32가족·사전 판정 기준 | 06/03 셀 14·15, 06/07 셀 2 | 문장과 판독 정보 분리 |
| 128 | `research/_128_empathy_pairs.py` | 091의 71305 → 원문 화자·청자 쌍 | 06/06 셀 3·4, 06/03 셀 4·6·7·14, 06/07 셀 2·3, 03/02 셀 21·23·27 | 전략·문체와 교차 유사도 확인 |
| 129 | `research/129_practice.html` | 새 연습 세 문항 → 별도 초안 | 08/02 21~48·94~103행, 03/02 셀 23 | 조건별 대상, 해당 없음, 120 읽기 전용. 112 테스트 확장 |
| 130 | `research/_130_reply_replay.py` | 현재 발화만으로 105·118·125 재실행 | 03/02 셀 23, 06/07 셀 2 | 같은 답에만 기존 판독 연결 |
| 131 | `research/_131_evidence.py` | 이전·현재 문장 → 근거 구간, 가설과 보류 | 06/03 셀 4, 08/02 94~108행 | 글자 위치·원문 일치와 의미 분리 |
| 132 | `research/_132_empathy_generate.py` | 125, 원문·단서의 Qwen 생성과 재로딩 | 07/05 셀 4·8, 06/07 셀 2 | 왼쪽 패딩과 별도 단건 시간 |
| 133 | `research/_133_empathy_fit.py` | 128 → 공감 어댑터 | 07/05 셀 4·8·11·13 | 041 정답 마스킹, LoRA B 확인 |
| 134 | `research/_134_blind_views.py` | 32가족 답변 순서 섞기 | 03/02 셀 23, 기존 108 | 모델명 분리, 같은 답은 한 번 판독 |
| 135 | `research/135_scene_reading.json` | N01~16 Codex 판독 | 127·134, 03/02 셀 23 | 응답 지문·의미와 자연스러움 분리 |
| 136 | `research/136_scene_reading.json` | N17~32 Codex 판독 | 127·134, 03/02 셀 23 | 이력 없이 응답한 대조 포함 |
| 137 | `tests/_137_test_dialogue_bounds.py` | 073·121의 턴·길이·조건 회귀 | 08/02 21~48·94~103행 | 필수 조건 소실과 검색 전 중단 구분 |
| 138 | `research/138_development_reading.json` | 개발 20·전이 12의 생성 답변 판독 | 03/02 셀 23·27, 122·124 | 공개 문항 128개 응답 지문 |
| 139 | `research/_139_reply_results.py` | 익명 판독·실측 손실 → 통계와 그림 | 03/02 셀 23·24 | 판본·분모와 복창 민감도 확인 |
| 140 | `research/_140_test_empathy_qu.py` | 11-Q~T 연구 회귀 | 06/06 셀 3·4, 07/05 셀 4 | 채점·근거·마스킹·혼입 방지 |
| 141 | `research/_141_local_check.py` | 추가 로컬 4B 원문 비교 | 02/02_langchain.py 19~23행 | 기존 파일 검증·임시 루프백 서버·클라우드 비활성화 |
| 142 | `research/142_secondary_reading.json` | 후속 판독 기록 | 127과 같은 기준, 03/02 셀 23 | 최초 비교와 별도 보관 |
| 143 | `research/_143_second_look.py` | 후속 답변 순서·판독 대조와 그림 | 03/02 셀 23·24 | 모델과 실행기 차이, 사후 비교 분리 |
| 144 | `backend/_144_request_scope.py` | 발화 → 본인 요청, 동행인별 선택, 취소 장소 | 06/03 Kiwi 셀 4, 08/02 조건 분기 21~48·94~103행 | 주어와 거절 목적어의 범위, 허용된 태그만 유지 |
| 145 | `tests/_145_test_request_scope.py` | 기분·여행 스타일·정정 → 실제 검색 직전 조건 확인 | 08/02 조건 분기 21~48·94~103행 | 서로 반대인 동행인 사례와 철회 검사 |
| 146 | `research/146_dialogues.json` | 신규 24가족과 판독 기준 | 06/03 Kiwi 셀 14·15, 06/07 BERT 셀 2 | 중요 조건·앞 대화 별도 분모, 사용자 발화만 모델에 전달 |
| 147 | `research/_147_local_runtime.py` | 설치된 4B → 격리 서버와 실측 | 07/01 ollama_openllm.py 16~32행 | 루프백 통신, 입력 상한, 준비 시간과 동시 요청 대기 |
| 148 | `research/_148_turn_evidence.py` | 현재 및 앞 발화 → 근거·추론·보류 | 02/02_langchain.py 19~24행, 06/07 셀 2, 08/03 55~64행 | JSON 스키마와 131의 구간·주체 검사 분리 |
| 149 | `research/_149_reply_gate.py` | 구조화·생성·검증 → 수용 또는 복구 | 08/02 94~119행, 08/03 129~140행 | 동시 응답 번호 검사, 재시도 0회 |
| 150 | `research/_150_compare_context.py` | 판본·설정 잠금 → A~E와 가림 배정 | 06/07 셀 2, 07/01 16~32행, 08/02 94~119행 | 같은 답 한 번 판독, 이력 없는 C는 B 재사용 |
| 151 | `research/151_new_reading.json` | 신규 가림 답변 → Codex 판독과 이유 | 03/02 셀 23, 146 기준 | 답변 지문과 12개 판정 보존 |
| 152 | `research/152_regression_reading.json` | 127 회귀 가림 답변 → Codex 판독과 이유 | 03/02 셀 23, 146 기준 | 신규 평가와 다른 판독·분모 |
| 153 | `research/_153_test_vz.py` | 합성 고장·근거·가림 배정 검사 | 08/02 94~119행, 08/03 129~140행 | 수신하지 않는 포트와 오류 주입 구별 |
| 154 | `research/_154_vz_report.py` | 배정·응답·지문 대조 → 분모별 집계와 그림 | 03/02 셀 23·24 | 누락과 반전 분리, 응답시간 재사용 구분 |
| 155 | `research/155_reference_v.json` | 146의 C·D 48칸 → 의미와 사유 | 06/03 셀 14 | 표현 오류·의미 오류·보류 구분 |
| 156 | `research/156_reference_n.json` | 127의 C·D 64칸 → 의미와 사유 | 06/03 셀 14 | 같은 판정표와 원본 지문 |
| 157 | `research/157_dialogues.json` | 신규 24가족과 사전 기준 | 06/07 셀 2, 06/03 셀 4·14·15 | 이력 의존, 중복 점검 |
| 158 | `research/_158_control.py` | 같은 생성문과 149 → 복구 재현 및 기준선 | 06/03 셀 14, 03/02 셀 23 | 검사 오류 분모와 통과 기준 고정 |
| 159 | `research/_159_meaning.py` | 발화와 답변 → 절별 근거·심각도 | 06/03 셀 4, 06/07 셀 2, 08/03 55~64행 | 표기 통일, 대상별 부정, 중간 분석 분리 |
| 160 | `research/_160_local_repair.py` | C와 진단 → 전체 복구 F 또는 부분 편집 G | 08/02 94~119행, 08/03 129~140행 | 편집 1회·재검사·늦은 결과 폐기 |
| 161 | `research/_161_compare_aa.py` | 사전 고정 → 기존 답변 재생·로컬 신규 생성·가림 배정 | 07/01 16~32행, 02/02 19~24행, 08/02 94~119행 | 생성 공유와 별도 처리시간 |
| 162 | `research/162_v_audit.json` | 가린 V 92칸 → 판독과 사유 | 06/03 셀 14 | AI 판독, 동일 응답 접기 |
| 163 | `research/163_n_audit.json` | 가린 N 114칸 → 판독과 사유 | 06/03 셀 14 | 15항목과 오류 등급 분리 |
| 164 | `research/164_j_audit.json` | 가린 J 81칸 → 판독과 사유 | 06/03 셀 14 | 공란 포함, 사람 검수와 분리 |
| 165 | `research/_165_test_aa.py` | 반례·오류 주입 → 분기와 회복 검사 | 08/02 94~119행, 08/03 129~140행 | 실제 호출과 모의 오류 분리 |
| 166 | `research/_166_aa_results.py` | 판독·배정·원본 대조 → 집계와 그래프 | 03/02 셀 23·24 | 같은 답변 비교와 가공 전후 비교 |
| 167 | `research/_167_safety_cases.py` | 사후 정상·위험 16쌍 → 차단 및 수정 반례 | 06/07 셀 2 | 고정 평가와 별도 집계 |
| 168 | `tests/168_final_cases.json` | 한국어·영어 40가족 → 기대 상태 | 06/07 셀 2, 06/03 셀 14 | 수정 전 작성한 AI 개발 사례 |
| 169 | `backend/169_seoul_hotels.json` | 영문 TourAPI·공개 안내 → 서울 숙박 6곳과 출처 | 01/01 56~95행, 03/02 셀 14·21·23 | 시설 안내와 미확인 객실 조건 분리 |
| 170 | `backend/_170_dialog.py` | 후속 대화 → 목적·지역·숙박 희망과 유효 조건 | 01/01 56~95행, 06/07 셀 2, 08/02 94~119행 | 대화 표시 이력과 계산 입력 분리 |
| 171 | `backend/_171_stay.py` | 조건과 MCP 숙소 → 시설 근거·연박 일정 | 09/01 38~56행, 08/02 94~119행 | 숙박 방문 한 건과 날짜별 활동 |
| 172 | `tests/_172_test_final.py` | 168과 경계·반례 → 해석·조회·저장 검증 | 06/07 셀 2, 08/02 94~119행 | 합성 조건과 응답 대역 구분 |
| 173 | `research/_173_final_metrics.py` | 격리 실행 기록 → 항목별 표와 중복 비교 그림 | 03/02 셀 23·24 | 일차별 코스 쌍과 방문 건수의 분모 구분 |
| 174 | `tests/174_plus_dialog_cases.json` | 개발 42·별도 20가족, 기대 의미와 반례 | 06/07 셀 2 | 학습·사람 평가와 분리 |
| 175 | `backend/175_daily_words.json` | 직접 작성한 표현 101개와 표기·의미·반례·허용 범위 | 06/03 셀 4·6·14 | 검토 중인 표현은 서비스에서 제외 |
| 176 | `backend/_176_talk.py` | 첫 발화와 유효한 탭 단서 → 표시 문구 | 01/01 56~105행, 08/02 94~119행 | 125 판정 보존, 점수와 분리 |
| 177 | `research/_177_plus_dialog.py` | 같은 입력 A/B/C 비교 및 마지막 12가족 확인 | 03/02 셀 14·21·23, 06/07 셀 2 | 중복 점검·구간별 지연·새 실행 파일 |
| 178 | `tests/_178_test_talk.py` | 웃음·반어·주체·정정·영어 회귀 | 06/07 셀 2, 08/02 94~119행 | 긍정과 반례를 따로 검사 |
| 179 | `research/_179_place_photos.py` | 공공 사진 조회와 검증 → 지점별 목록과 원본 캐시 | 01/02 19~23행, 03/02 셀 14·21·23, 09/01 38~68행 | 사진 크기·권리·지문과 재사용 |
| 180 | `frontend/src/180_place_photos.json` | 공개 장소 ID → 305개 대표 사진 정보 | 179의 공개 결과 | 파일명·원본 주소·크기·저작자·권리 유형 |
| 181 | `backend/_181_amenities.py` | 호텔 시설 출처 및 별도의 합성 후기 분류 | 01/01 56~95행, 06/07 셀 2 | 조건부·미확인·불일치 구분 |
| 182 | `frontend/src/182_trip_story.js` | 확정된 방문 → 대표 사진·제목·이유·주의사항 | 01/01 56~105행, 08/02 94~119행 | 대표 방문과 사진의 장소 ID 일치 |
| 183 | `frontend/src/183_PlaceView.jsx` | 사진·상세·네이버 검색·호텔 안내 | 09/01 35~56행, 기존 070 | 로딩 실패 대체·기본 대화상자 |
| 184 | `frontend/src/184_trip.css` | 추천과 안내의 PC·모바일 배치 | 기존 012, 08/02 단계 구분 | 이미지 비율 보존·키보드 초점 |
| 185 | `tests/_185_test_plus.py` | 호텔 조건·후기·캐시·표시 경계 | 01/01 56~105행, 08/02 94~119행 | 격리 서버·그룹 가정 비교 |
| 186 | `research/_186_corpus.py` | 외부 경로·배열 읽기 | 01/01 56~90, 02/02 4~6 | 윈도 경로와 버퍼 한도 |
| 187 | `research/_187_sns.py` | 114 전수·71678 표본 | 03/02 셀 14·21·23, 06/03 셀 4·6 | 역할 순번과 중복 지문 |
| 188 | `research/_188_terms.py` | 71614·KoCulture·175 대조 | 03/02 셀 21·23, 06/03 셀 4·6 | 표기·뜻·구간·출처 검사 |
| 189 | `tests/189_context_cases.json` | 첫 60가족 | 06/07 셀 2 | 합성 기준 사전 고정 |
| 190 | `research/_190_context_eval.py` | 가림 판독·속도·그림 | 03/02 셀 14·21·23~26 | 문항별 고유 응답 및 분모 |
| 191 | `tests/191_context_reading.json` | 189 판독 | 190과 같음 | Codex 판독 |
| 192 | `research/_192_storage_audit.py` | 폴더 지문·압축·링크 | 01/01 56~90, 03/02 셀 23 | 원본을 쓰지 않는 집계 |
| 193 | `backend/_193_turn.py` | 후속 대화·조건 확인 | 06/06 셀 2·3, 08/02 94~116 | 행동 분기·근거 없는 확정 방지 |
| 194 | `research/_194_test_corpora.py` | 읽기·중복·경로 시험 | 01/01 56~92, 03/02 셀 21·23 | 격리 합성 파일과 손상 반례 |
| 195 | `tests/195_targeted_turns.json` | 기능별 48가족 | 06/07 셀 2 | 반례 포함 목적 표본 |
| 196 | `tests/196_transfer.json` | 후속 50가족 | 06/07 셀 2 | 기존 상황과 분리 |
| 197 | `tests/197_transfer_reading.json` | 196 판독 | 190과 같음 | Codex 판독 |
| 198 | `research/_198_target_check.py` | 195의 A~D 비교 | 03/02 셀 23, 06/03 셀 4 | 결과 안내와 공감 분리 |
| 199 | `tests/199_target_reading.json` | 표적 가림 판독 | 198과 같음 | 부분 반영과 금지 오류 분리 |
| 200 | `research/_200_semantic_probe.py` | 060 로컬 SBERT 보조 실험 | 06/07 셀 2·3, 06/03 셀 14 | 표지 간 차이와 보류 |
| 201 | `tests/_201_test_conversation.py` | 여행 해석 및 화면 회귀 | 01/01 56~90, 08/02 94~116 | 조건·주체·재추천 반례 |
| 202 | `research/_202_final_plus_report.py` | 서비스 문구 재실행·분포 그림 | 03/02 셀 14·21·23·24 | 선택적 반영 후 별도 회귀 |
| 203 | `tests/203_fresh_turns.json` | 합성 36가족, 기대 의미·금지·공감 필요성 | 06/07 셀 2 | 최초 평가 뒤 회귀로 구분 |
| 204 | `research/_204_turn_review.py` | 과거 실행 재현, 실제 073 응답 수집·판독 집계 | 06/03 셀 14, 08/02 94~116행, 03/02 셀 23 | 판본별 지문, 이름 가림, 분모 분리 |
| 205 | `frontend/src/205_MemberFields.jsx` | 가입·수정 공용 한영 입력과 오류 | 01/01 69~72행 | 생략과 삭제, 계정 전환 보호 |
| 206 | `tests/_206_test_member.py` | 합성 DB 전환과 회원 권한 검사 | 01/01 121~128행 | 트랜잭션 중단 주입 |
| 207 | `backend/_207_course_evidence.py` | 장소·일정 → 한영 조건별 근거 | 01/01 56~90행, 08/02 94~116행 | 제안 시점의 근거 보존 |
| 208 | `tests/_208_test_course_evidence.py` | 조건 위반·동점·숙박 회귀 | 01/01 56~90행 | 근거와 순위 분리 검증 |
| 209 | `backend/_209_voice.py` | 사건과 현재 상태 → 기본·T·F 표현 | 06/06 셀 3, 08/02 94~116행 | 추천 입력과 분리 |
| 210 | `tests/_210_test_voice.py` | 주체·시점·중지·정정과 말투 비교 | 06/07 셀 2, 08/02 94~116행 | 동일 상태 및 보류 확인 |
| 211 | `frontend/src/211_travel_friends.json` | 여행 친구 목록 → 공통 허용 ID·이름·표식·이미지 | 01/01 56~83행 | 활성 여부·개별 전신·구도 좌표 분리 |
| 212 | `frontend/src/212_TravelFriend.jsx` | 서버 선택 → 회원별 표시와 선택 창 | 01/01 56~83행, 08/02 94~112행 | Context·탭 간 변경 통지·모달 |
| 213 | `frontend/src/213_friend.css` | 212 → 공통 배경·인물 교대·원형 표식 | 212의 목록, 기존 012 | 반응형 배치·키보드 초점 |
| 214 | `tests/_214_test_avatar_matrix.py` | 5상태 × 3말투 → 실제 대화·코스·저장 비교 | 01/01 56~95행, 08/02 94~116행, 09/01 35~54행 | 가변 키 분리·지문 대조 |
| 215 | `frontend/tests/215_travel_friend.mjs` | 014 합성 회원 → 두 탭·한영 선택·복원·이미지 검증 | 01/01 56~83행 | 메모리 빌드와 지연 응답 |
| 216 | `frontend/tests/216_friend_cache.mjs` | 정면·경청·전신·호텔 그림 → 개발 중 교체와 재빌드·새로고침 및 선택 보존 비교 | 01/01 56~83행, 08/02 94~116행 | 파일 지문과 브라우저 캐시 |
| 217 | `frontend/tests/217_friend_lineup.mjs` | 215 선택 창과 격리 도형 → 네 화면 크기에서 앞뒤 배치·비율·실패 복구 측정 | 01/01 56~83행, 08/02 94~116행 | 전환 중간 화면과 가림 검사 |
| 218 | `frontend/src/218_place_kind.js` | 공개 업종·활동 근거 → 14개 장소 유형 또는 공통 그림 | 01/01 56~83행, 08/02 94~116행 | 표시와 추천 조건 분리 |
| 219 | `frontend/tests/219_place_images.mjs` | 합성 장소와 로컬 사진 → 이미지 순서·지연·오류·복구 검증 | 01/01 56~83행, 08/02 94~116행 | 격리 브라우저 요청 제어 |
| 220 | `frontend/tests/220_friend_chat.mjs` | 014의 합성 회원 → 첫 인사·작은 프로필·지연 중 변경과 재시도 검증 | 01/01 56~83행, 08/02 94~116행 | 응답 전달 시점 제어, 가상 시계, 표시 크기 측정 |
| 221 | `frontend/tests/221_friend_expressions.mjs` | 014 합성 회원·220 동작 → 유리 환영·경청과 준의 표시·전송·복구 검사 | 01/01 56~83행, 08/02 94~116행 | 디코딩, 프레임별 표시 수, 응답 보류와 오류 재현 |

[12차 수업 위치와 복습](STUDY_GUIDE.md#12차-여행-친구-복습) · 승인 이미지 파일은 자산명으로 관리한다. 검증용 DB·JSON·화면 캡처는 자동 산출물이다.

[11차 최종보강 1](MD모음_PHASE/PHASE11_FINAL_PLUS1.md)에서 각 수업과 함수의 연결을 확인한다. PHASE 보고서와 실행 산출물은 고정 경로 예외다.

11차 마무리 [수업 위치와 복습표](STUDY_GUIDE.md#11차-마무리-복습). `MD모음_PHASE/PHASE11_FINAL.md`와 `MD모음_PHASE/PHASE11_FINAL_BROWSER.md`, `MD모음_PHASE/PHASE11_FINAL_DATA.md`, `MD모음_PHASE/PHASE11_FINAL_RANK.md`는 고정 문서명이다. 검증용 DB·백업·캡처·지문 및 실행으로 만든 CSV·JSON·그림은 번호에서 제외한다.

11-AA~AE [수업 위치와 복습표](STUDY_GUIDE.md#11-aaae-복습). 고정 문서명 `MD모음_PHASE/PHASE11_AA.md`, `MD모음_PHASE/PHASE11_AA_SCENES.md`, `MD모음_PHASE/PHASE11_AA_CASES.md`, 실행으로 생성한 JSON·그림·백업은 번호 대상에서 제외했다.

11-V~Z의 실제 수업 전체 경로는 [복습표](STUDY_GUIDE.md#11-vz-복습)에 있다. 고정 문서명 `MD모음_PHASE/PHASE11_V_SERVICE.md`, `MD모음_PHASE/PHASE11_VZ_SCENES.md`, `MD모음_PHASE/PHASE11_VZ_PRACTICE.md`, `MD모음_PHASE/PHASE11_VZ.md`와 실행 산출물·백업은 번호 대상에서 제외했다. 기존 075 브라우저 테스트에 검사를 추가했다.


수업 위치는 기준 경로 `C:\Users\mbc\MBCA\00_Remind`에서 시작한다. **Python 기초**는 `01_Python/01_basic.py`, **Python 모듈**은 `01_Python/02_module.py`, **시각화 노트북**은 `03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb`다. 셀 번호는 마크다운 셀을 포함해 위에서부터 1로 센다. 수업의 Python 그래프를 브라우저에 실행하는 방식 대신 축과 값의 대응 원리를 React SVG에서 구현했다.

## 고정 이름과 생성물

`MD모음_PHASE/PHASE11_HUMAN.md`는 1인 검수 결과와 사전 채점안 문서다. 다운로드 원본 보관본은 제출 파일명을 유지한다. 108의 두 봉인 파일과 115가 만든 `analysis-v1/` 아래 `comparison.png`, `report.html`, `empathy.json`, `intent-proposal.json`은 생성물이다. 모두 로컬 검수 자료로 분리하며, 113은 직접 작성한 자료여서 번호를 부여했다.

`MD모음_PHASE/PHASE11_KP.md`, `MD모음_PHASE/PHASE11_DAILY.md`, `MD모음_PHASE/PHASE11_TRANSFER.md`, `MD모음_PHASE/PHASE11_PRACTICE.md`, `MD모음_PHASE/PHASE11_REFINEMENT.md`는 실험·검증 문서다. `data/processed/phase11-kp/`와 `.verification/` 안의 실행 결과·백업과 연습지 다운로드 파일은 자동 생성물이다.

| 실제 경로 | 이름을 유지하는 이유 |
|---|---|
| `start.ps1`, `stop.ps1` | 사용자가 지정한 Windows 개발 실행·종료 명령. 프로젝트 가상환경의 020을 호출한다. |
| `frontend/package.json`, `frontend/package-lock.json` | npm 의존성·스크립트와 자동 잠금 파일. package.json은 주석을 허용하지 않아 여기서 설명한다. |
| `frontend/index.html` | Vite가 찾는 HTML 진입점 |
| `frontend/vite.config.js`, `frontend/eslint.config.js` | 각 도구의 자동 탐색 이름 |
| `requirements.txt`, `requirements-dev.txt` | pip 설치·Docker 빌드에서 공통으로 사용하는 실행/검증 의존성 관례 |
| `pyproject.toml` | pytest가 번호 있는 Python 테스트를 수집하기 위한 설정 |
| `Dockerfile`, `compose.yaml`, `.dockerignore` | Docker·Compose가 찾는 이미지 빌드·서비스·빌드 컨텍스트 설정 |
| `.env.example`, `.gitignore` | 개발 환경 설정 예시 및 향후 Git에서 제외할 항목 |
| `AGENTS.md`, `FILE_ORDER.md`, `README.md`, `STUDY_GUIDE.md`, `IMPLEMENTATION_STATUS.md` | 요청한 작업 지침·순서·실행·복습·검증 문서 |
| `INTENT_DATA.md` | 2차 해석 데이터의 출처·라벨·분할·수업 코드 연구 기록. 사람이 읽는 문서 |
| `MODEL_COMPARISON.md` | 3차 모델별 결과·외부 자료 출처/이용조건·수업 위치·파인튜닝 준비 기록 |
| `MD모음_PHASE/PHASE4_DATA.md`, `MD모음_PHASE/PHASE4_CLASSIFIERS.md`, `MD모음_PHASE/PHASE4_RESULTS.md` | 4차 원천 데이터 통계·분류기 학습 기록·여행 평가와 복습 안내 |
| `MD모음_PHASE/PHASE5_REVIEW.md`, `MD모음_PHASE/PHASE5_AUDIT.md` | 5차 검수·학습·비교 실행 안내, 원천 집계와 여행 발화 분포 재점검 |
| `MD모음_PHASE/PHASE6_RESULTS.md`, `CODEX_REVIEW.md`, `MD모음_PHASE/PHASE6_QLORA.md` | 6차 최초 실행 기록, 재개 후 문장별 검수와 실제 QLoRA 실험 보고서 |
| `MD모음_PHASE/PHASE7_DATA.md`, `MD모음_PHASE/PHASE7_RESULTS.md` | 관광 표본 수집·권리·키·원천 매뉴얼, 실제 MCP·그래프·검색·화면 검증 기록 |
| `MD모음_PHASE/PHASE8_DATA.md`, `MD모음_PHASE/PHASE8_SEARCH.md`, `MD모음_PHASE/PHASE8_SCORING.md`, `MD모음_PHASE/PHASE8_RESULTS.md` | 추천 데이터·검색 비교·성향 설정과 실제 A–F 실험을 설명하는 문서 |

가상환경, node_modules, 패키지 캐시, 배포 빌드, 테스트 스크린샷·임시 DB 등 실행 중 생성하는 파일에는 번호를 붙이지 않는다.
9차 결과 문서 `MD모음_PHASE/PHASE9_DATA.md`, `MD모음_PHASE/PHASE9_SCHEDULE.md`, `MD모음_PHASE/PHASE9_UI.md`, `MD모음_PHASE/PHASE9_RESULTS.md`는 근거·계산·화면·검증을 읽기 위한 문서다. 공급자 응답과 컴파일된 그래프 도식도 실행 산출물이다.
10차의 `MD모음_PHASE/PHASE10_DIAGNOSIS.md`, `MD모음_PHASE/PHASE10_UI.md`, `MD모음_PHASE/PHASE10_RESULTS.md`에는 변경 전후 응답, 회원 비교, 화면 및 검증 결과를 기록했다. 격리 실험 응답·실행 화면·원천 조회 결과에는 번호를 붙이지 않는다.
10차 보완의 `MD모음_PHASE/PHASE10_EXPERIENCES.md`, `MD모음_PHASE/PHASE10_EXPANSION.md`, `MD모음_PHASE/PHASE10_NIGHTLIFE.md`는 각각 동일 요청 전후 비교, 지역·활동 분포, 시설별 활동·입장 근거를 기록한 문서다.
외부 원본 GoEmotions 파일은 출처의 파일명을 유지한다. 연구 실행이 출력한 JSON 보고서와 SFT JSONL도 생성물이다.

`MD모음_PHASE/PHASE10_API_READINESS.md`, `MD모음_PHASE/PHASE10_WEATHER.md`, `MD모음_PHASE/PHASE10_TOURISM_REFRESH.md`, `MD모음_PHASE/PHASE10_DATA_AUDIT.md`는 추가개발 2의 인증·요금, 예보, 관광 자료, 감정·공감 자료 검증 문서다.

`MD모음_PHASE/PHASE10_BULK.md`, `MD모음_PHASE/PHASE10_FINAL.md`는 대량 수집의 집계·재현과 추천 정책·화면의 최종 검증 기록이다. 089가 만드는 날짜별 원천·파생 JSON·벡터에는 번호를 부여하지 않는다.

11차 보완의 PHASE11_PLUS와 DIALOG·DATA·PHOTO·LINKS는 개발 문서다. 179가 만든 180은 프런트에서 직접 가져오므로 번호를 붙였다. 배포처 원본 파일명, 캐시, 개별 실험 결과와 격리 화면은 번호를 매기지 않는다.
