"""방문일·서울 자치구에서 기상청의 단기예보를 조회한다.

[수업 기반] 01_Python/02_module.py 12~23행의 발표시각 처리, 요청 제한 시간과 응답 확인.
"""
import json
from datetime import date, datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from xml.etree import ElementTree

from ._052_tourism_data import NoRedirect, configured_key


KST = timezone(timedelta(hours=9))
SOURCE = "https://www.data.go.kr/data/15084084/openapi.do"
ENDPOINT = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
# 기상청 2610 격자표에서 3단계(동)가 비어 있는 서울·25구의 대표 지점을 사용한다.
GRIDS = {
    "서울특별시": (60, 127), "종로구": (60, 127), "중구": (60, 127), "용산구": (60, 126),
    "성동구": (61, 127), "광진구": (62, 126), "동대문구": (61, 127), "중랑구": (62, 128),
    "성북구": (61, 127), "강북구": (61, 128), "도봉구": (61, 129), "노원구": (61, 129),
    "은평구": (59, 127), "서대문구": (59, 127), "마포구": (59, 127), "양천구": (58, 126),
    "강서구": (58, 126), "구로구": (58, 125), "금천구": (59, 124), "영등포구": (58, 126),
    "동작구": (59, 125), "관악구": (59, 125), "서초구": (61, 125), "강남구": (61, 126),
    "송파구": (62, 126), "강동구": (62, 126),
}
SKY = {"1": "맑음", "3": "구름 많음", "4": "흐림"}
RAIN = {"0": "없음", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}
# [추가 개념] 같은 격자와 발표회차를 여러 회원이 요청해도 한 번만 내려받는다.
# 키·회원·방문일은 캐시에 저장하지 않고 격자당 한 회차의 공개 예보만 유지한다.
_locks = {grid: Lock() for grid in set(GRIDS.values())}
_cache = {}


def latest_issue(now):
    """한국시각 기준 제공 시각(발표 후 10분)이 지난 가장 최근 3시간 발표 회차를 찾는다."""
    available = now.astimezone(KST) - timedelta(minutes=10)
    return (available - timedelta(hours=(available.hour - 2) % 3)).replace(minute=0, second=0, microsecond=0)


def _provider_status(code):
    if code in {"20", "21", "30", "31", "32"}:
        return "authorization_error"
    if code == "22":
        return "quota_exceeded"
    if code == "03":
        return "no_data"
    return "provider_error"


def _download(grid, issued, key):
    """단기예보 한 회차만 요청한다. 키를 담은 URL이나 제공처의 오류 본문은 응답에 싣지 않는다."""
    params = {"serviceKey": key, "dataType": "JSON", "pageNo": 1, "numOfRows": 2000,
              "base_date": issued.strftime("%Y%m%d"), "base_time": issued.strftime("%H%M"),
              "nx": grid[0], "ny": grid[1]}
    request = Request(ENDPOINT + "?" + urlencode(params), headers={"Accept": "application/json"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=3) as response:
            raw = response.read(1_000_001)
    except HTTPError as exc:
        if exc.code in {401, 403}:
            return "authorization_error", []
        return ("quota_exceeded" if exc.code == 429 else "provider_error"), []
    except (URLError, OSError):
        return "network_error", []
    if len(raw) > 1_000_000:
        return "invalid_result", []
    try:
        result = json.loads(raw)["response"]
        code = str(result["header"]["resultCode"])
        if code != "00":
            return _provider_status(code), []
        body = result["body"]
        if int(body["totalCount"]) == 0:
            return "no_data", []
        records = body["items"]["item"]
        if not isinstance(records, list) or len(records) != int(body["totalCount"]):
            return "invalid_result", []
        return "ok", records
    except (ValueError, TypeError, KeyError, UnicodeError):
        # 게이트웨이는 JSON 요청에도 XML 오류를 줄 수 있다. 알려진 오류 코드만 읽는다.
        try:
            error = ElementTree.fromstring(raw)
            code = error.findtext(".//returnReasonCode") or error.findtext(".//resultCode")
            return (_provider_status(code) if code else "invalid_result"), []
        except (ElementTree.ParseError, ValueError):
            return "invalid_result", []


def _records_for(grid, issued, key):
    with _locks[grid]:
        cached = _cache.get(grid)
        if cached and cached[0] == issued and (cached[2] == "ok" or monotonic() < cached[1]):
            return cached[2], cached[3]
        status, rows = _download(grid, issued, key)
        # 장애 때도 다른 회원 요청이 공급자의 호출 한도를 연달아 소모하지 않게 한다.
        _cache[grid] = (issued, monotonic() + 300, status, rows)
        return status, rows


def _summary(rows, grid, issued, visit, now):
    """요청한 격자·발표·방문일의 실제 남은 예보시각만 모아 온도와 강수 범위를 구한다."""
    day_code = visit.strftime("%Y%m%d")
    base_date, base_time = issued.strftime("%Y%m%d"), issued.strftime("%H%M")
    first_hour = now.hour if visit == now.date() else 0
    forecast = {}
    for row in rows:
        if not isinstance(row, dict) or (row.get("fcstDate"), row.get("baseDate"), row.get("baseTime")) != (
                day_code, base_date, base_time):
            continue
        try:
            if (int(row["nx"]), int(row["ny"])) != grid:
                continue
            clock = str(row["fcstTime"])
            if len(clock) != 4 or clock[2:] != "00" or not first_hour <= int(clock[:2]) <= 23:
                continue
            category, value = row["category"], str(row["fcstValue"])
            if category == "TMP" and -60 <= float(value) <= 60:
                result = float(value)
            elif category == "POP" and 0 <= int(value) <= 100:
                result = int(value)
            elif category == "PTY" and value in RAIN:
                result = RAIN[value]
            elif category == "SKY" and value in SKY:
                result = SKY[value]
            else:
                continue
            forecast.setdefault(clock, {})[category] = result
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
    if not forecast:
        return None
    clocks = sorted(forecast)
    temperatures = [period["TMP"] for period in forecast.values() if "TMP" in period]
    chances = [period["POP"] for period in forecast.values() if "POP" in period]
    precipitation = sorted({period["PTY"] for period in forecast.values() if period.get("PTY") not in (None, "없음")})
    skies = list(dict.fromkeys(forecast[clock]["SKY"] for clock in clocks if "SKY" in forecast[clock]))
    start, end = clocks[0][:2] + "시", clocks[-1][:2] + "시"
    parts = [f"{start}~{end} 예보"]
    if temperatures:
        parts.append(f"기온 {min(temperatures):g}~{max(temperatures):g}℃")
    if chances:
        parts.append(f"시간대별 강수확률 최고 {max(chances)}%")
    if precipitation:
        parts.append("강수 형태 " + "·".join(precipitation))
    elif skies:
        parts.append("하늘 " + "·".join(skies))
    return {"message": " · ".join(parts), "from_time": clocks[0], "to_time": clocks[-1],
            "time_count": len(clocks), "temperature_min_c": min(temperatures) if temperatures else None,
            "temperature_max_c": max(temperatures) if temperatures else None,
            "max_precipitation_probability": max(chances) if chances else None,
            "precipitation_types": precipitation if any("PTY" in period for period in forecast.values()) else None,
            "sky_states": skies or None}


def forecast_for_day(travel_date, district=None):
    """서울 대표 격자 또는 지정 구의 단기예보를 반환한다. 미정·기간 밖 요청은 호출 전에 처리한다."""
    area = district or "서울특별시"
    result = {"date": travel_date, "district": area, "source": "기상청 단기예보", "source_url": SOURCE}
    if not travel_date:
        return {**result, "status": "undated", "message": "여행 날짜를 정하면 예보를 확인할 수 있어요."}
    try:
        visit = date.fromisoformat(travel_date)
    except (TypeError, ValueError):
        return {**result, "status": "invalid_date", "message": "방문 날짜를 확인해 주세요."}
    if area not in GRIDS:
        return {**result, "status": "unsupported_area", "message": "서울 자치구 예보 격자를 확인할 수 없어요."}
    now = datetime.now(KST)
    issued = latest_issue(now)
    last_day = issued.date() + timedelta(days=4 if issued.hour >= 17 else 3)
    if not now.date() <= visit <= last_day:
        return {**result, "status": "outside_forecast", "message": "해당 날짜는 현재 단기예보 제공 기간 밖이에요."}
    key = configured_key("KMA_WEATHER_KEY")
    if not key:
        return {**result, "status": "not_configured", "message": "기상청 예보 인증정보가 설정되지 않았어요."}
    grid = GRIDS[area]
    status, rows = _records_for(grid, issued, key)
    result.update(issued_at=issued.isoformat(), grid=list(grid))
    if status == "ok":
        summary = _summary(rows, grid, issued, visit, now)
        if summary:
            return {**result, "status": "ok", **summary}
        status = "no_data"
    messages = {
        "no_data": "해당 날짜·시간의 기상청 예보 자료가 없어요.",
        "authorization_error": "기상청 예보 인증 또는 이용 권한을 확인해야 해요.",
        "quota_exceeded": "기상청 조회 한도에 도달했어요.",
        "network_error": "기상청 예보 서비스에 연결할 수 없어요.",
        "provider_error": "기상청 예보 서비스에서 오류가 발생했어요.",
        "invalid_result": "기상청 예보 응답 내용을 확인할 수 없어요.",
    }
    return {**result, "status": status, "message": messages[status]}
