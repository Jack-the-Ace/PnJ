# 파일 생성 순서

다음 번호는 **078**이다. 000부터 077까지 프로젝트 전체에서 한 번씩 썼다. 새 파일을 만들 때 이 표를 이어 쓰고, 삭제한 파일은 해당 번호의 이력을 남긴다. 화면을 따라 읽는 순서는 README에 있다.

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
| 074 | `frontend/src/074_TravelChat.jsx` | 미호와의 대화 → 날짜·스타일 편집, 로딩·오류 복구·후보 선택 | 08/02 위 분기, 09/01 github_mcp_client.py 84–98행 응답·오류 확인 | 한글 조합 중 전송 방지, 요청 취소·중복 방지, 결과 제목으로 초점 이동 |
| 075 | `frontend/tests/075_travel_chat.mjs` | 격리 브라우저 → 대화·TOP 3·회원별 저장·서버 응답 대조 | 09/01 github_mcp_client.py 73–98행 반환값 확인 | 사진 디코딩·화면 배치·중복 요청 수·재시도 확인 |
| 076 | `tests/_076_test_travel_chat.py` | 날짜·코스·격리 회원 → 누락·정정·필수 조건·소유권 회귀 | 08/02 langgraph_conditional_edge.py 95–127행 경로 분기 | 날짜 미정·기간 한도·일부 날짜 조회 실패·원문 비저장 검사 |
| 077 | `backend/077_gwanak_places.json` | 관악구 TourAPI 4개 공식 레코드 → 053에서 지역 조회와 추천에 병합 | 01_Python/02_module.py 19–23행 HTTP 응답 확인을 자료 점검에 적용 | 공식 장소 ID·활동 근거·사진 권리·확인 시점, 미확인 필드 분리 |


수업 위치는 기준 경로 `C:\Users\mbc\MBCA\00_Remind`에서 시작한다. **Python 기초**는 `01_Python/01_basic.py`, **Python 모듈**은 `01_Python/02_module.py`, **시각화 노트북**은 `03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb`다. 셀 번호는 마크다운 셀을 포함해 위에서부터 1로 센다. 수업의 Python 그래프를 브라우저에 실행하는 방식 대신 축과 값의 대응 원리를 React SVG에서 구현했다.

## 고정 이름과 생성물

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
| `PHASE4_DATA.md`, `PHASE4_CLASSIFIERS.md`, `PHASE4_RESULTS.md` | 4차 원천 데이터 통계·분류기 학습 기록·여행 평가와 복습 안내 |
| `PHASE5_REVIEW.md`, `PHASE5_AUDIT.md` | 5차 검수·학습·비교 실행 안내, 원천 집계와 여행 발화 분포 재점검 |
| `PHASE6_RESULTS.md`, `CODEX_REVIEW.md`, `PHASE6_QLORA.md` | 6차 최초 실행 기록, 재개 후 문장별 검수와 실제 QLoRA 실험 보고서 |
| `PHASE7_DATA.md`, `PHASE7_RESULTS.md` | 관광 표본 수집·권리·키·원천 매뉴얼, 실제 MCP·그래프·검색·화면 검증 기록 |
| `PHASE8_DATA.md`, `PHASE8_SEARCH.md`, `PHASE8_SCORING.md`, `PHASE8_RESULTS.md` | 추천 데이터·검색 비교·성향 설정과 실제 A–F 실험을 설명하는 문서 |

가상환경, node_modules, 패키지 캐시, 배포 빌드, 테스트 스크린샷·임시 DB 등 실행 중 생성하는 파일에는 번호를 붙이지 않는다.
9차 결과 문서 `PHASE9_DATA.md`, `PHASE9_SCHEDULE.md`, `PHASE9_UI.md`, `PHASE9_RESULTS.md`는 근거·계산·화면·검증을 읽기 위한 문서다. 공급자 응답과 컴파일된 그래프 도식도 실행 산출물이다.
10차의 `PHASE10_DIAGNOSIS.md`, `PHASE10_UI.md`, `PHASE10_RESULTS.md`에는 변경 전후 응답, 회원 비교, 화면 및 검증 결과를 기록했다. 격리 실험 응답·실행 화면·원천 조회 결과에는 번호를 붙이지 않는다.
외부 원본 GoEmotions 파일은 출처의 파일명을 유지한다. 연구 실행이 출력한 JSON 보고서와 SFT JSONL도 생성물이다.
