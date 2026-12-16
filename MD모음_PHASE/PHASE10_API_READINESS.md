# 10차 추가개발 2 · 외부 API와 여행 추천

2026년 12월 11일 프로젝트 루트의 13개 키 항목에서 값이 설정된 것을 확인했다. 실제 인증은 제공자의 정상 응답과 필요한 데이터가 함께 온 작업에서만 확인했다. 콘솔의 개인 잔여량이나 청구서를 조회하지 않았다.

## 인증·호출·요금 확인

| 키 또는 서비스 | 실제 확인 | 무료 범위·요금 및 사용 조건 |
|---|---|---|
| KOREA_TOUR_KEY | 국문 TourAPI 검색·상세 14회 정상 응답. 행사 6건과 기존 장소 좌표 2건 채택 | 무료. 개발계정 기본 신청 트래픽 1,000건으로 안내한다. 운영계정의 승인량은 별도다. 저작물별 출처·사진 권리를 확인해 사용한다. [공식 국문관광정보](https://www.data.go.kr/data/15101578/openapi.do) |
| SEOUL_OPEN_API_KEY | 설정 확인. HTTPS 연결을 먼저 검사했으나 사용할 수 없어 개인 키 전송 0회. 서울시가 공개한 표본에서 신규 행사 10건을 확보 | 열린데이터광장 API는 무료로 제공하며 일반 조회는 한 요청당 최대 1,000행이다. 공개 표본은 1~5행 범위다. 행사별 원문·이미지 이용조건을 확인한다. [서울시 문화행사](https://data.seoul.go.kr/dataList/OA-15486/A/1/datasetView.do) · [키와 요청 범위](https://data.seoul.go.kr/together/mypage/actkeyMain.do) · [서비스 약관](https://data.seoul.go.kr/etc/accessTerms.do) |
| SEOUL_SUBWAY_API_KEY | 설정 확인. 실시간 열차 도착 조회는 이번 추천 경로에 연결하지 않아 인증 미검증 | 일반 키와 별도인 무료 실시간 지하철 서비스. 기본 1일 1,000회, 한도 해제는 공개 서비스 활용사례 심사 대상이다. 도착정보는 생성시각 기준이며 고정 여행 이동시간으로 쓸 수 없다. [실시간 도착정보](https://data.seoul.go.kr/dataList/OA-12764/F/1/datasetView.do) · [서울시 안내](https://data.seoul.go.kr/together/mypage/actkeyMain.do) |
| KMA_WEATHER_KEY | 기상청 단기예보 인증·시간별 자료 확인. 마포구 추천 API와 연결. 중기는 로컬 공식 가이드·구역코드 확인까지 | 공공데이터포털 단기예보 무료, 개발계정 신청 트래픽 10,000건, 공공누리 제1유형. 앱은 발표 회차와 격자로 캐시하며 날짜 미정·기간 밖은 호출 0회다. [단기예보](https://www.data.go.kr/data/15084084/openapi.do) · [중기예보](https://www.data.go.kr/data/15059468/openapi.do) · [로컬 가이드와 실제 응답](PHASE10_WEATHER.md) |
| KAKAO_REST_API_KEY | 설정 확인. 사용자가 무료 잔여량 미확인으로 유료 가능 호출 보류를 선택해 인증 요청 0회 | 지도 제품은 계정에서 최초 활성화한 앱이 무료 대상이다. 대상 앱 기준 키워드 검색·주소 변환 각각 일 10만 건. 유료 단가는 키워드 장소 검색 2원/건, 주소→좌표 0.5원/건이다. 공개 장소 좌표로 여는 지도 링크에는 이 키를 쓰지 않는다. [공식 쿼터·요금](https://developers.kakao.com/docs/ko/getting-started/quota) |
| KAKAO_JS_API_KEY · KAKAO_NATIVE_APP_KEY | 각 키 설정 확인. 웹·네이티브 지도 SDK 초기화 0회, 인증 미검증 | 해당 앱·플랫폼용 SDK에 사용하는 키다. 무료 대상 지도 Web SDK, Android/iOS SDK는 각각 일 30만 건, 유료 단가 0.1원/건이다. 이번 웹앱 번들에는 키를 넣지 않았다. [공식 쿼터·요금](https://developers.kakao.com/docs/ko/getting-started/quota) |
| NAVER_CLIENT_ID · NAVER_CLIENT_SECRET | 신규 HUB 인증 헤더로 지역 검색, 검색어 트렌드, 쇼핑 인사이트를 각각 1회 호출했다. 업체 1건, 트렌드 그룹 1개, 쇼핑 분야 그룹 1개로 응답 형식을 검사했다. | HUB는 확인일 기준 한시 무료다. 공통 안내의 월 최대치는 검색 통합 775,000건, 트렌드·인사이트 각 50,000건이다. **프로젝트 제한은 사용자가 설정한 검색 일 150·월 3,000, 트렌드·인사이트 각각 월 3,000**이다. 앱 자동 호출은 없고 점검 명령 한 번에 한 API만 조회한다. 상대지수를 방문자 수나 추천 점수에 넣지 않는다. [제공 정책](https://guide.ncloud-docs.com/docs/apihub-overview) · [신규 인증 명세](https://api.ncloud-docs.com/docs/naver-api-hub-overview) |
| OPENAI_API_KEY | 설정 확인. 모델 호출 0회, 인증 미검증 | 사용 모델의 입력·출력 토큰과 일부 도구별 요금 체계다. 키 설정만으로 무료 크레딧이나 잔액을 확인할 수 없다. 이번 추천에는 외부 생성이 필요하지 않다. [가격](https://developers.openai.com/api/docs/pricing) · [서비스 약관](https://openai.com/policies/services-agreement/) |
| GOOGLE_API_KEY | 설정 확인. 활성 서비스·요금제·인증 미검증 | Gemini를 쓸 경우 모델·프로젝트·등급별 무료 한도 또는 입력·출력 과금이 적용된다. 무료 등급의 콘텐츠 이용조건도 별도다. 사용자 발화를 전송하지 않았다. 이 키의 사용 가능 제품을 이름만으로 확정할 수 없다. [가격·데이터 이용](https://ai.google.dev/gemini-api/docs/pricing) · [약관](https://ai.google.dev/gemini-api/terms) |
| EXAONE_API_KEY | 설정 확인. 모델 호출 0회, 인증 미검증 | LG는 K-EXAONE API의 현재 무료 제공을 안내한다. 계정별 초·분·일 제한과 잔여량은 응답 헤더에서 제공한다. 학습 이용 동의 여부에 따라 한도가 달라질 수 있어 개별 한도는 미확인이다. [공식 변경 기록](https://docs.exaone.ai/en/docs/changelog) · [호출 한도](https://docs.exaone.ai/en/docs/rate-limits) |
| YOUTUBE_API_KEY | 설정 확인. 영상 조회·검색 0회, 인증 미검증 | YouTube Data API 기본 할당은 일 검색 100회, 업로드 100회, 기타 작업 합산 10,000단위다. 추가 할당은 정책 준수 심사 대상이다. 영상·메타데이터 저장과 표시에는 개발자 정책이 적용된다. [공식 할당량](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits) · [이용조건](https://developers.google.com/youtube/terms/developer-policies/) |

### 네이버 점검 재현

087의 기본 실행은 오프라인이다. 앱을 시작하거나 회원이 추천을 받을 때 네이버를 호출하지 않는다. 점검 필요 시 아래에서 사용할 작업 하나만 고른다. 신규 주소는 `https://naverapihub.apigw.ntruss.com`이고 인증 헤더는 `X-NCP-APIGW-API-KEY-ID`와 `X-NCP-APIGW-API-KEY`다. 검색은 GET `/search/v1/local`, 트렌드와 인사이트는 각각 POST `/search-trend/v1/search`, `/shopping/v1/categories`다. [지역 검색](https://api.ncloud-docs.com/docs/naver-api-hub-search-local) · [검색어 트렌드](https://api.ncloud-docs.com/docs/en/naver-api-hub-search-trend) · [쇼핑 분야 추이](https://api.ncloud-docs.com/docs/naver-api-hub-shopping-insight-categories)

```powershell
.\.venv\Scripts\python.exe -X utf8 -m research._087_api_check
# 실호출 선택지: --naver search / --naver trend / --naver shopping
```

## 추천과 공개 정보

대화 → 073의 기간·활동 해석 → 062·053의 실제 MCP 후보 조회 → 061의 필수·회피·활동 근거 검사 → 068·067의 날짜·시간·예산 검사를 거친다. 1·2·3위 모두 적합도 내림차순이다. 과거의 0.025 이내 다양성 보정을 제거했다. 같은 장소 집합의 중복 코스는 점수가 높은 조합을 남긴다. 동점이면 기존 조건 근거로 순서를 정하며, 산출 근거가 없는 점수는 실제 0점보다 뒤에 둔다. 다일 코스는 점수가 있는 방문일의 기여도를 평균낸다. 기존 40/25/20/15 가중치와 활동 제약은 유지한다.

239건에서 **255건**으로 늘었다. 227개 장소·상설 프로그램과 28개 행사 회차다. 신규 16개 행사 모두 좌표를 확보했고 기존 청음 시설 2곳은 출처의 이름·번지를 확인해 좌표를 추가했다. 083은 TOP 3가 정해진 뒤 날짜별 방문지 자치구가 같으면 해당 구, 여러 구이면 서울 대표 격자 예보를 가져온다. 날짜별 결과는 기존 추천 화면에서 확인한다. 예보는 추천 점수와 분리하며, 기상청 장애가 나면 코스와 오류 상태를 함께 반환한다. [행사와 지도 근거](PHASE10_TOURISM_REFRESH.md) · [예보 범위](PHASE10_WEATHER.md) · [학습 자료 6종과 라이선스](PHASE10_DATA_AUDIT.md)

## 보존과 검증

12월 11~12일 “술을 마시며 춤추고 사람들과 어울리고 싶어”를 격리 회원으로 실행했다. 1위 텔러(0.8313)와 2위 이태원 펍크롤(0.8313)은 동점이고 3위는 홍대 클럽 NB2(0.5694)였다. 점수는 해당 회원과 요청에 대한 정규화 적합도다. 같은 날 실행한 마포구 산책에서는 망원한강공원(0.875) 한 곳이 남았고, 기상청 실응답에서 12월 12일 시간대별 기온 −1~6℃와 최고 강수확률 20%를 받았다. [밤 문화 대화·날짜별 순위](../.verification/browser-6jXFJV/travel-chat-browser.json) · [산책·MCP·예보 실응답](../.verification/phase10-mapowalk-ok.json)

백엔드 144건이 통과했고 의존성 경고가 3건 있었다. 프런트 린트·빌드 및 격리 계정의 PC·모바일 브라우저 검사도 통과했다. 예보 화면은 수신해 둔 기상청 실응답을 재생하여 검사했다. 펼치기·접기 뒤 장소 ID와 순서를 유지했고 추천을 추가 요청한 횟수는 0회였다. 실제 회원·검수 자료와 기존 모델 등을 포함한 보호 파일 60개의 작업 전후 지문이 일치했다. [코스와 회원 회귀 검사](../.verification/browser-dCWVnp/course-browser.json) · [예보 화면 검증](../.verification/weather-ui-95u6zl61/weather-expanded.json)

회원·검수 DB와 학습 모델은 기존 경로를 유지한다. Git 추적 목록에서 실제 .env·외부 원본·회원/검수 DB·가중치 0건을 확인했다. API 키 발급 화면 3개도 Git 제외 패턴에 추가했다. Docker는 허용 목록에 더해 소스 하위의 .env·SQLite·외부 원본·모델을 제외한다. Compose는 실행할 때 서버에 기상청 키만 선택적으로 전달한다. 개발용 데이터 수집은 별도 명령이다. Docker Engine 실빌드는 이번 환경에서 미검증이다.
