# 7차 · 서울 관광 후보 조회 실측

2026-12-09, 로그인한 사용자의 요청으로 공식 자료에서 장소·행사를 조회하는 기능을 연결했다. 홈의 **관광 후보 찾기**, 또는 ‘오늘의 마음’의 **이 조건으로 관광 후보 찾기**에서 사용한다. FastAPI가 세션을 확인한 뒤 LangGraph가 기존 규칙 해석기와 별도 stdio MCP 서버를 호출한다. 현재 표본은 **장소 7건·행사 10건**이다. 화면은 수집 시점의 후보를 보여 준다. [수집 통계와 재현](PHASE7_DATA.md) · [화면 진입과 실행](../README.md#서울-관광-후보-조회)

## 외부 서비스와 자체 MCP

| 경로 | 실제 확인한 범위 |
|---|---|
| 한국관광공사 TourAPI | 국문 19회·영문 2회 정상. 서울 지역·키워드 검색, 국문 행사·상세·소개·이미지를 조회했다. 무효 테스트 키 1회는 HTTP 403. 원천 관광지 7건·행사 5건을 반영했다. 경복궁은 국영문 이름·우편번호·좌표를 대조해 서로 다른 원천 ID를 연결했다. [국문 서비스](https://www.data.go.kr/data/15101578/openapi.do) · [영문 서비스](https://www.data.go.kr/data/15101753/openapi.do) |
| 서울시 문화행사 | 공용 샘플의 실제 응답 `INFO-000`과 행사 5건을 확인했다. 공개 샘플은 공식 HTTP 예시로 조회했다. 8088 포트의 HTTPS 요청은 실패했고, 개인 키를 HTTP로 전송하지 않았다. [공식 데이터셋](https://data.seoul.go.kr/dataList/OA-15486/A/1/datasetView.do) |
| 서울관광재단 PlayMCP | 공개 등록 화면에는 제작자 서울관광재단 MCP, 상태 Online, 도구 3개가 표시됐다. `search_contents`는 유형·키워드·기간·지역·언어·페이지, `get_content_detail`은 ID·언어, `get_sync_status`는 출처·유형을 안내한다. 공개 화면의 명세를 확인한 범위다. [등록 화면](https://playmcp.kakao.com/mcp/58367713495527550) · [재단 안내](https://prompt2026.sto.or.kr/) |
| 외부 서버 직접 연결 | 공식 MCP Registry의 `io.github.namuaix/seoul-tourism` 0.1.1에 게시된 Streamable HTTP 주소 `https://mcp.namu.ai.kr/mcp`로 FastMCP 세션 연결을 시도했다. 이 PC에서는 DNS 조회 단계에서 실패했다. 원격 세션의 도구 목록, 실제 호출 권한, 반환 레코드는 미확인이다. PlayMCP 도구함 경로는 카카오 계정으로 로그인해 도구를 추가하고 지원 클라이언트에서 인증한다. PnJ 백엔드에서 이 경로를 쓸 수 있는지는 별도 확인이 필요하다. [공식 등록부](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.namuaix%2Fseoul-tourism) · [도구함 연결 안내](https://www.kakaocorp.com/page/detail/11817) · [실제 연결 기록](../.verification/phase7/external-mcp.json) |
| PnJ 자체 MCP | 별도 Python 프로세스와 stdio로 연결해 `list_tools()`, `inputSchema` 검증, `call_tool()`, `is_error`·구조화 결과 처리를 수행했다. 도구는 `search_places`, `search_events` 두 개다. 읽는 자료는 정제한 공식 관광 파일 한 개다. 조회 경로에서 회원 DB·검수 DB·.env를 열지 않는다. [실제 응답](../.verification/phase7/tourism-mcp.json) · [최종 도구 명세와 조건 실측](../.verification/phase7/condition-check.json) |

현재 앱은 기존 `KOREA_TOUR_KEY`로 수집한 자료와 서울시 공개 샘플을 사용한다. 별도 키 없이 현재 후보를 조회할 수 있다. 서울시 API의 샘플 5건을 넘기는 수집에는 서울 열린데이터광장 Open API 인증키가 필요하다. 상세 신청 방법과 향후 서버 측 보관 위치는 데이터 보고서에 적었다. [키 발급·사용 범위](PHASE7_DATA.md#키와-출처)

## 실제 그래프와 예문

아래 도식은 054에서 컴파일한 그래프의 업무 노드 6개와 시작·종료를 포함한 엣지 10개에 대응한다. 요청 1회에 같은 조건으로 최대 2회 시도한다. 정상 응답의 빈 목록은 재시도하지 않는다. 연결 또는 반환 레코드 검증 실패는 한 번 더 시도하고, 도구 오류는 별도 상태로 안내한다.

```mermaid
flowchart TD
    START([START]) --> analyze_request[기존 규칙으로 요청 해석]
    analyze_request --> classify_request[조회 유형과 조건 결정]
    classify_request -->|place| lookup_places[장소 MCP 호출]
    classify_request -->|event| lookup_events[행사 MCP 호출]
    lookup_places --> validate_results[자료형·출처·조건 검사]
    lookup_events --> validate_results
    validate_results -->|place 재시도| lookup_places
    validate_results -->|event 재시도| lookup_events
    validate_results -->|finish| explain[결과와 사유 설명]
    explain --> END([END])
```

실제 도구 인자는 `search_events({"filters":{"district":"종로구","day":"2026-12-15"}})`였다. 광화문 마켓, 국악공연 진연, 남산봉수의식 등 전통문화행사 3건이 돌아왔다. 광화문 마켓은 **2026-12-11~2027-01-10**, 요금 **무료**였다. 국악공연 진연은 정제본에 요금 근거가 없어 ‘확인 필요’로 처리한다. 각 행사일에 운영이 바뀔 수 있어 자료 조회 시각·출처를 함께 제공한다.

| 확인할 상황 | 관찰 결과 |
|---|---|
| 서울 관광지 / 특정 활동 | 지역 탐색에는 서울시립미술관 서소문본관·서울숲·선유도공원. 전시 희망에는 서울시립미술관 서소문본관·가회민화박물관. 결과는 최대 세 곳이다. |
| 행사 없음 / 미확인 조건 | 표본에 없는 주제·기간은 0건이다. 혼잡 회피·휠체어 필수는 충족 근거가 없어 0건이었다. |
| 날짜·부정 표현 | 초기 구현에서 날짜를 붙인 경복궁이 행사로 분기했고 무료 거절이 무료 희망으로 해석됐다. 수정 후 경복궁+날짜는 장소 1건, 무료 거절은 무료 장소 제외, ‘무료가 필수는 아니다’는 가격 강제 없이 종로 행사 3건을 반환했다. |
| 연결·도구 실패 | 별도 검증에서 실행 파일이 없는 stdio 서버는 2회 후 연결 실패로 종료했다. 실제 서버의 미등록 도구 및 형식이 잘못된 인자는 오류 응답이었다. 공급자 인증 실패, MCP 장애, 유효 후보 0건을 구분한다. |
| 웹·회원 회귀 | 격리된 회원으로 Vite·FastAPI·LangGraph·MCP 경로를 실행했다. 데스크톱 장소, 모바일 날짜별 행사, 명시적 이전 상태 전달, 이미지·출처·운영기관 링크, 미확인값과 0건을 확인했다. 기존 36문항·재로그인·재검사·검수실도 격리 DB에서 확인했다. [데스크톱](../.verification/browser-KbI2po/12-desktop-tourism.png) · [모바일](../.verification/browser-KbI2po/13-mobile-event.png) |

## 키워드와 문장 임베딩

056은 장소 7건에 대해 동일한 네 문장을 비교한다. 키워드 열은 앱과 같은 053·054 검색 조건을 사용한다. 문장 임베딩은 기존 다국어 BERT를 동결한 뒤 GPU에서 토큰 벡터의 패딩 제외 평균을 정규화해 계산했다. 이번 PC의 관련 모델 캐시에서 검색 학습을 마친 한국어 SBERT 가중치를 찾지 못했다. 06 수업 노트북 셀 3에는 설치 주석만 있다. 아래는 **동결 mBERT 문장 임베딩 실험**이다. 직접 참여·회피·운영 여부에는 별도의 근거 검사를 적용하며, 수치는 코사인 유사도다.

| 입력 | 키워드·활동 조건 검색 | 임베딩 원순위 1위 | 조건 대조 후 |
|---|---|---|---|
| 조용한 곳에서 쉬고 싶어. | 선유도공원 | 선유도공원 0.55067 | 휴식 1건. 설명의 ‘휴식과 사색의 공간’이 활동 근거이며 실시간 정숙성은 미확인 |
| 직접 춤추고 새로운 사람들과 어울리고 싶어. | 0건 | 서울숲 0.57881 | 0건. 참여 가능한 춤이나 모임에 대한 근거 부족 |
| 색다른 전시를 구경하고 싶어. | 서울시립미술관 서소문본관, 가회민화박물관 | 서울시립미술관 서소문본관 0.62907 | 전시 2건. ‘색다름’은 개인별 평가 |
| 사람이 많은 곳은 피하고 싶어. | 0건 | 선유도공원 0.53848 | 0건. 혼잡 회피 가능 여부 미확인 |

같은 네 문장을 최종 LangGraph에 전달해 실제 stdio MCP 응답도 대조했다. 반환된 장소 이름과 순서가 표의 키워드·활동 조건 열과 일치했다. 독립적인 사람 적합도 정답이 없어 개인화 추천 정확도는 미측정이다. SBERT 가중치와 `sentence-transformers`가 준비된 연구 환경에서는 `--local-sbert <로컬 모델 디렉터리>`로 같은 실험을 반복할 수 있다. 기본 명령은 기존 연구용 Python에서 실행한다. [네 문장의 실제 도구 결과](../.verification/phase7/four-live-queries.json)

```powershell
python -X utf8 -m research._056_tourism_search --output data/processed/tourism/embedding-comparison.json
```

원천은 `data/external/tourism/<회차>/`, 정제 자료는 `data/processed/tourism/places.json`, 공개 장소 임베딩 캐시는 `data/cache/tourism/`에 있다. 캐시는 문서 내용·모델·전처리로 구분하고 재생성할 수 있다. 웹앱 검색은 매번 로컬 카탈로그에서 조회한다. [실험의 상위 3개·필터·자료 지문](../data/processed/tourism/embedding-comparison.json) · [캐시 재사용 대조](../.verification/phase7/embedding-cache-check.json)

## 실행 환경과 다음 단계

FastMCP 4의 Starlette 요구사항이 기존 FastAPI와 충돌했다. 프로젝트 가상환경에 FastMCP 3.0.2, MCP 1.30.0, LangGraph 1.2.16, Starlette 0.50.0을 적용해 기존 FastAPI 0.121.3·Pydantic 2.12.5와 함께 실행했다. `pip check`, 프런트 lint/build와 브라우저 검증을 통과했다. FastMCP의 Authlib, LangChain의 Pydantic V1 호환, Starlette TestClient의 AnyIO 관련 경고가 있다. PnJ 계약은 Pydantic V2를 사용한다. 실제 개발 스크립트의 격리 사본에서 CSS 자동 반영·Python 재시작 후 세션 유지·중복/충돌 처리·다른 프로세스 보존을 확인했다. Docker CLI가 없어 이미지 빌드·컨테이너 실행은 미검증이다. [자동 반영과 종료 실측](../.verification/phase7-dev-dc092c40/verification.json)

백엔드 테스트는 84건 통과했다. 마지막 Chromium 재실행에서도 가입부터 재검사까지 기존 회원 흐름, 장소·행사 조회, 후보 없음, 이전 마음의 전시 희망 전달을 확인했다. [최종 데스크톱 화면](../.verification/browser-vwwW93/12-desktop-tourism.png) · [최종 모바일 화면](../.verification/browser-vwwW93/13-mobile-event.png)

기본 규칙·회원 DB·검수 이력·기존 모델은 보존했다. 실회원 데이터와 독립 평가 8문장은 관광 검색 실험에 사용하지 않았다. 개인화 추천 전에는 실제 참여 활동(댄스 체험과 관람 구분), 접근성·혼잡·영업시간의 확인 범위, 장소 간 중복과 수집 갱신 범위를 넓힐 필요가 있다. 다음 실험에서는 사람이 여행 의도와 후보의 적합성을 평가한 뒤, 필수 조건을 통과한 후보 안에서만 12특성 가중치의 효과를 비교한다. [파일 번호와 수업 출처](../FILE_ORDER.md) · [권장 복습 순서](../STUDY_GUIDE.md#서울-관광정보-조회-복습)
