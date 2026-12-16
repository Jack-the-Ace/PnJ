# 11-PLUS · 장소 안내와 지도 링크 확인

2026년 12월 15일 12시 22~23분 한국 시간에 **12곳을 표본**으로 확인했다. [169 호텔 목록](../backend/169_seoul_hotels.json)의 6곳, 수정 전 화면에서 추천한 박물관 3곳, 전시 후보 2곳과 카페 1곳이다. 고유 장소별 외부 안내 주소는 추가 확인한 박물관 링크를 포함해 11개였다. 그중 10개에서 HTTP 200 응답을 받았고 1개에서 보안 연결 오류가 발생했다. 맷카페는 후보 데이터에 개별 안내 주소가 없어 분모에서 뺐다.

## 무엇을 확인했나요?

- [183 장소 화면](../frontend/src/183_PlaceView.jsx)의 운영사 안내, 공공 안내와 네이버지도 검색 주소를 점검했다. 기준 자료는 관광 후보의 `operator_url`·`source_url`과 이름·주소다. 약관을 우회하거나 로그인·API 키를 사용하지 않았다.
- HTTPS GET은 서버에 공개 페이지를 요청하는 방식이다. 200은 서버가 응답했다는 뜻이다. 자바스크립트 실행 후 정확한 지점이 표시됐는지, 시설·운영·예약 정보를 신뢰할 수 있는지와 구별한다. 특히 아늑호텔 세 지점은 문서 제목이 모두 같다.
- 기존 후보에서 국립중앙박물관, 세종대왕박물관, 한국잡지박물관과 맷카페의 출처가 같은 [공공데이터포털](https://www.data.go.kr/data/15101578/openapi.do)이었다. 200이어도 이 페이지는 TourAPI 배포 안내다. 장소별 소개 실적에서는 제외했다. 세 박물관은 아래 별도 페이지의 도로명과 건물 번호를 대조했다.
- [로컬 실측 기록](../.verification/phase11-plus/links.json)은 수정 전 후보 연결과 새 대체 안내를 분리한다. `cases`는 최초의 장소 안내 12건과 지도 3건, `alternatives`는 추가 안내 3건이다. 같은 배포처 4건을 한 번만 요청해 총 **15개 URL 중 14개 HTTP 200, 1개 보안 연결 실패**였다. 재시도와 유료 호출은 0회다. 도메인 조회가 차단된 격리 환경에서의 사전 연결 확인 1회와 별도 웹 문서 검색은 이 GET 집계에 포함하지 않았다.

## 표본별 판정

| 확인 장소 | 연결과 결과 |
|---|---|
| [머큐어 앰배서더 서울 마곡](https://www.homehmc.com/ko/mercure-seoul-magok/) | 운영사 200 |
| [호텔 인피니](https://www.songpa.go.kr/culture/detailInfo.do?cpn=3&key=3845&rcpp=6&resrceCd=TR0230-1002882&sc1=TR0230) | 송파구 문화관광 200 |
| [아늑 에어 개봉](https://anookhotel.com/branches/anook-air-seoul-gaebong) | 운영사 지점 경로 200 |
| [아늑 호텔 앤 스파 서울 종로 안국 A](https://anookhotel.com/branches/anook-hotel-and-spa-seoul-jongno-anguk-a) | 운영사 지점 경로 200 |
| [아늑 호텔 영등포](https://anookhotel.com/branches/anook-hotel-seoul-yeongdeungpo) | 운영사 지점 경로 200 |
| [호텔국도](https://www.hotelkukdo.com/) | 운영사 200 |
| [국립중앙박물관](https://www.museum.go.kr/MUSEUM/contents/M0103010000.do) | 추가 확인한 박물관 전체 안내 200. 서빙고로 137 일치 |
| [세종대왕박물관](https://sejongkorea.org/main/sub.html?pageCode=34) | 추가 확인한 세종대왕기념사업회 관람 안내 200. 회기로 56 일치 |
| [한국잡지박물관](https://www.much.go.kr/cooperation/net/hjb.do) | 추가 확인한 대한민국역사박물관 협력망 공공 안내 200. GET 첫 구간에서 주소를 추출하지 못해 별도 웹 문서의 기본 정보에서 여의대방로67길 11 일치 확인 |
| [숭실대학교 한국기독교박물관](https://museum.ssu.ac.kr) | 운영사 200 |
| [서울생활사박물관](https://museum.seoul.go.kr/sulm) | 로컬 HTTPS 보안 연결 실패 `SSLError`. 인증서 검증은 유지했다. [별도 웹 문서의 공식 관람 안내](https://museum.seoul.go.kr/sulm/information/viewGuide/viewGuide2th.jsp)는 확인했지만 실패를 성공으로 바꾸지 않았다. |
| 맷카페 | 후보의 외부 주소는 자료 배포처뿐이다. 지도 검색과 장소 자체 정보를 구분한다. |

## 지도와 화면의 차이

머큐어 앰배서더 서울 마곡, 국립중앙박물관, 맷카페 각각의 **장소명과 전체 주소를 결합한 네이버지도 검색 링크 3개 모두 HTTP 200**이었다. [로컬 기록](../.verification/phase11-plus/links.json)의 `naver_search`에 검색 URL을 남겼다. 네이버 지도 장소 ID를 추정하지 않았다. 검색 결과의 첫 순위, 지점 상세 일치, 길찾기와 실물 스마트폰 앱 전환은 확인 대상에서 제외했다. 이 결과만으로 클릭 동작이나 화면 표시 성공을 보증할 수 없다.
