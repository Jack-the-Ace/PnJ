"""프로젝트 키의 설정 여부와 NAVER API HUB 실제 응답을 각각 점검한다.

[수업 기반] 01_Python/02_module.py 19~23행의 요청·응답 확인. 기본 실행은 오프라인이다.
명시한 조회 하나에만 고정된 공용 예문을 전송하고, 키·업체명·응답 본문은 출력하지 않는다.
"""
import argparse
from datetime import date, timedelta
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from backend._052_tourism_data import NoRedirect, configured_key


NAMES = ("OPENAI_API_KEY", "GOOGLE_API_KEY", "EXAONE_API_KEY", "KOREA_TOUR_KEY",
         "SEOUL_OPEN_API_KEY", "SEOUL_SUBWAY_API_KEY", "KAKAO_REST_API_KEY", "KAKAO_JS_API_KEY",
         "KAKAO_NATIVE_APP_KEY", "KMA_WEATHER_KEY", "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET",
         "YOUTUBE_API_KEY")
HUB = "https://naverapihub.apigw.ntruss.com"
OPERATIONS = {"search": "/search/v1/local", "trend": "/search-trend/v1/search",
              "shopping": "/shopping/v1/categories"}


def present(name):
    """값을 보여주지 않고 빈 값과 예시 표기를 구분한다. 인증 성공은 서버 응답으로 별도 검사한다."""
    key = configured_key(name)
    if not key:
        return "미설정"
    if key.lower().startswith(("your_", "your-", "${", "<")) or key.lower() in {"sample", "example", "changeme"}:
        return "예시 또는 참조"
    return "설정됨"


def check_hub(operation):
    """공식 게이트웨이로 한 번만 전송한다. 허용량을 소모하는 재시도·페이지 순회는 수행하지 않는다."""
    if any(present(name) != "설정됨" for name in ("NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET")):
        return {"status": "not_configured"}
    url = HUB + OPERATIONS[operation]
    headers = {"X-NCP-APIGW-API-KEY-ID": configured_key("NAVER_CLIENT_ID"),
               "X-NCP-APIGW-API-KEY": configured_key("NAVER_CLIENT_SECRET")}
    body = None
    if operation == "search":
        url += "?" + urlencode({"query": "국립중앙박물관", "display": 1, "format": "json"})
    else:
        last = date.today() - timedelta(days=3)
        params = {"startDate": (last - timedelta(days=6)).isoformat(), "endDate": last.isoformat(), "timeUnit": "date"}
        if operation == "trend":
            params["keywordGroups"] = [{"groupName": "서울 여행", "keywords": ["서울 여행"]}]
        else:
            params["category"] = [{"name": "패션의류", "param": ["50000000"]}]
        body = json.dumps(params).encode()
        headers["Content-Type"] = "application/json"
    try:
        with build_opener(NoRedirect()).open(Request(url, data=body, headers=headers), timeout=6) as response:
            data = json.loads(response.read(300_001))
        if not isinstance(data, dict) or "error" in data or "errorCode" in data:
            return {"status": "provider_error"}
        records = data.get("items" if operation == "search" else "results")
        if not isinstance(records, list):
            return {"status": "invalid_response"}
        if operation == "search":
            valid = all(isinstance(r, dict) and r.get("title") for r in records)
        else:
            valid = all(isinstance(r, dict) and isinstance(r.get("data"), list) for r in records)
        return {"status": ("ok" if records else "empty") if valid else "invalid_response", "records": len(records)}
    except HTTPError as error:
        return {"status": "http_error", "http": error.code}
    except (OSError, URLError):
        return {"status": "network_error"}
    except (ValueError, UnicodeError):
        return {"status": "invalid_response"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--naver", choices=OPERATIONS, help="무료 정책과 앱 한도를 확인한 뒤 선택한 API 한 번 호출")
    args = parser.parse_args()
    result = check_hub(args.naver) if args.naver else {name: present(name) for name in NAMES}
    print(json.dumps(result, ensure_ascii=False))
    if args.naver and result["status"] not in {"ok", "empty"}:
        raise SystemExit(1)
