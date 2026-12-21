"""여행 날짜 구간과 강수 조건을 대화에서 읽고 연속 일정별 예보를 대조한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 딕셔너리, 집합과 리스트 컴프리헨션.
[수업 기반] 01_Python/02_module.py 12~23행의 날짜·시간과 요청 결과 확인.
[PnJ 적용] 요청 순서와 선택일을 받아 여행 가능한 기간 및 서울 대표 격자별 근거를 반환한다.
"""
import re
from datetime import date, datetime, timedelta

from ._052_tourism_data import server_setting
from ._083_seoul_weather import KST, SOURCE, forecast_for_day, medium_forecast


# 073의 기존 기간 읽기 규칙을 공유한다. 여행 일수와 후보를 찾을 날짜 범위는 별도다.
SPAN = re.compile(r"(?:(\d{1,2})\s*박\s*(?:(\d{1,2})\s*일)?|(\d{1,2})\s*일\s*(?:간|동안|여행|코스)|이틀|사흘|당일(?:치기)?|\b(?:overnight|two[- ]days?|three[- ]days?|day trip)\b)", re.I)


def room_nights(hit):
    # ‘호텔에서 1박’은 특정 숙소의 숙박 수다. 이미 선택한 여행 기간을 줄이지 않는다.
    return bool((hit[1] or hit[0] in {"이틀","사흘"}) and not hit[2] and (
        re.search(r"(?:호텔|모텔|숙소|펜션)(?:에서|에|은|는)?\s*(?:딱|만)?\s*$",hit.string[:hit.start()])
        or re.match(r"^\s*(?:만\s*)?(?:묵|숙박|호텔|머물)",hit.string[hit.end():])))


def mentioned_days(hit):
    if hit[1]:
        return int(hit[2]) if hit[2] else int(hit[1]) + 1
    if hit[3]:
        return int(hit[3])
    if re.search(r"사흘|three", hit[0], re.I):
        return 3
    return 2 if re.search(r"이틀|two|overnight", hit[0], re.I) else 1


NEXT_WEEK = re.compile(r"다음\s*주(?!문)|담\s*주|차주|\bnext\s+week(?:end)?\b", re.I)
WEEKDAY = re.compile(r"([월화수목금토일])\s*요일")
FIXED_DATE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}\s*월\s*\d{1,2}\s*일|(?:오늘|내일|모레)(?:부터|로\s*바꿔|로\s*변경|(?:\s*당일)?\s*(?:여행|출발))|(?:날짜|일정)(?:는|은|를|을)?\s*(?:아직\s*)?미정")
RAIN_CHANGE = re.compile(
    r"(?<!티)(?<!준)(?<!경)(?<!갈)(?<!장)(?<!회)(?<!교통)"
    r"(?:(?P<withdraw>비(?:가|는|도)?\s*(?:와도|오더라도|와두|내려도|오든\s*안\s*오든|"
    r"(?:오|내리)는\s*날(?:이?라도|이어도|도|은|이든)?)\s*(?:괜찮|괜찬|상관\s*없|돼|되|좋|무관)"
    r"|(?:날씨|비|강수)(?:\s*여부)?(?:는|가|에|와)?\s*(?:상관\s*없|상관\s*없이|무관|신경\s*쓰지\s*마)"
    r"|(?:비|날씨|강수)\s*(?:조건|제약)(?:은|을|도)?\s*(?:빼|취소|해제|철회|없애)|rain\s+is\s+(?:ok|fine))"
    r"|(?P<dry>비(?:가|는|도|만)?\s*(?:안\s*(?:오|올|와야|왔으면|내리|내릴|내렸으면)|(?:오|내리)지\s*않|없|오면\s*안\s*(?:되|돼)|"
    r"(?:오|내리)는\s*(?:날|건)(?:은|을)?\s*(?:제외|말고|빼|피|싫))|비를?\s*피(?:해|할|하)|강수\s*(?:예보\s*)?없|"
    r"비\s*예보(?:가|는)?\s*없|no\s+rain|without\s+rain|rain[- ]free|avoid\s+rain))", re.I)


def rain_rule(text, previous=None):
    """기상 조건에 붙은 강제·희망·철회만 갱신한다. 식사나 숙박 등 다른 조건은 건드리지 않는다."""
    rule = previous
    for match in RAIN_CHANGE.finditer(text):
        before = re.split(r"[.?!,\n]", text[:match.start()])[-1][-16:]
        after = re.split(r"[.?!,\n]", text[match.end():])[0][:16]
        if match["withdraw"]:
            if not re.match(r"\s*(?:하?지[는도]?\s*(?:마|말|않)|다는\s*(?:뜻|말).*아니)", after):
                rule = "withdrawn"
            continue
        if re.search(r"필수|꼭|반드시|무조건|(?:날|때|일)만|must|only", before + after, re.I):
            rule = "required"
        elif re.search(r"가능하?면|되도록|가급적|으면\s*좋|되면\s*좋|선호|우선|가장\s*좋|prefer|if possible", before + match[0] + after, re.I):
            rule = "preferred"
        elif rule != "preferred":
            rule = "required"
    return rule


def _week_limits(text, week_days, week_end):
    """월=0, 일=6. 출발 요일을 지정하는 것과 여행 내내 평일·주말에 머무는 것은 구분한다."""
    if re.search(r"주\s*말(?!고)|\bweekend\b", text, re.I):
        if re.search(r"주\s*말(?:은|을|만)?\s*(?:말고|빼|제외|피)", text):
            week_days, week_end = list(range(5)), 4
        else:
            week_days, week_end = [5, 6], 6
    elif re.search(r"평일|주중(?:에|만|으로)", text):
        # ‘다음주 중 아무 때나’의 ‘중’은 평일 한정이 아니다.
        week_days, week_end = list(range(5)), 4
    elif re.search(r"요일(?:은|이)?\s*(?:상관\s*없|무관)|아무\s*요일", text):
        week_days, week_end = None, 6
    mentions = list(WEEKDAY.finditer(text))
    if not mentions:
        return week_days, week_end
    numbers = ["월화수목금토일".index(hit[1]) for hit in mentions]
    if len(mentions) == 2 and re.search(r"부터|[~～]", text[mentions[0].end():mentions[1].start()]):
        return list(range(numbers[0], numbers[1]+1)), numbers[1]
    allowed, avoided = [], set()
    for hit, number in zip(mentions, numbers):
        if re.match(r"\s*(?:은|을|만)?\s*(?:말고|빼|제외|아니라|피)", text[hit.end():]):
            avoided.add(number)
        else:
            allowed.append(number)
    if allowed:
        return sorted(set(allowed)), 6
    return sorted(set(week_days if week_days is not None else range(7)) - avoided), week_end


def parse(words, start, end, today=None, *, rain=None, days=None, flexible=False,
          week_days=None, week_end=6):
    """달력과 전송된 문장으로 탐색 범위를 정한다. 고정일과 미정 해석은 073의 결과를 따른다."""
    today = today or datetime.now(KST).date()
    first = date.fromisoformat(start) if start else None
    last = date.fromisoformat(end) if end else None
    length = (last - first).days + 1 if first and last else days or 1
    for text in words:
        rain = rain_rule(text, rain)
        for marker in re.finditer(NEXT_WEEK.pattern + "|" + FIXED_DATE.pattern, text, re.I):
            flexible = bool(NEXT_WEEK.fullmatch(marker[0]))
            week_days, week_end = None, 6
        if flexible:
            week_days, week_end = _week_limits(text, week_days, week_end)
        for hit in SPAN.finditer(text):
            if not room_nights(hit) or length == 1:
                length = mentioned_days(hit)
    windows = []
    if flexible:
        # 월요일부터 일요일까지 일정의 마지막 날까지 포함되어야 한다.
        first = today + timedelta(days=7 - today.weekday())
        start = end = None
    if first and 1 <= length <= 7:
        count = week_end + 2 - length if flexible else 1
        for i in range(count):
            if flexible and week_days is not None and i not in week_days:
                continue
            if (date.max - first).days >= i + length - 1:
                windows.append([(first + timedelta(days=j)).isoformat() for j in (i, i + length - 1)])
        if not flexible and windows:
            start, end = windows[0]
    return {"start": start, "end": end, "days": length, "rain": rain, "flexible": flexible,
            "windows": windows, "week_days": week_days, "week_end": week_end}


FAILURES = {"network_error", "authorization_error", "provider_error", "quota_exceeded", "invalid_result"}


def day_status(forecast):
    """비·비/눈·소나기는 한 시간만 있어도 제외한다. 하늘 상태와 강수확률은 강수 형태가 아니다."""
    if forecast["status"] in FAILURES:
        return "error"
    if forecast["status"] != "ok":
        return "unknown"
    types = forecast.get("precipitation_types")
    if types and set(types) & {"비", "비/눈", "소나기"}:
        return "rain"
    # 083이 격자, 발표 회차와 방문일을 확인한 서로 다른 시각만 집계한다.
    # 당일 남은 시간, 3시간 단위 예보, 눈 또는 상충하는 자료는 종일 무강수로 볼 수 없다.
    if types == [] and forecast.get("precipitation_hours") == 24:
        return "dry"
    return "unknown"


def evaluate_routes(plan, options, district=None):
    """추천 순서를 유지하고 조건을 통과한 코스의 인덱스만 돌려준다. 빈 후보도 날씨는 따로 확인한다."""
    if not options:
        return {**evaluate(plan, [district]), "eligible": []}
    groups = []
    for option in options:
        stops = [stop for day in option.get("days") or [option] for stop in day.get("stops", [])]
        # 장소가 있지만 구가 누락된 경우 서울 대표 격자를 해당 장소의 확정 근거로 쓰지 않는다.
        areas = {(stop.get("place") or {}).get("district") or district or "지역 미확인" for stop in stops}
        groups.append(areas or {district or "지역 미확인"})
    return _evaluate(plan, groups)


def evaluate(plan, districts=None):
    """한 코스의 방문 구마다 여행일 전체를 대조한다. 판정은 장소 점수에 넣지 않는다."""
    return _evaluate(plan, [{district or "서울특별시" for district in districts or [None]}])


def _evaluate(plan, groups):
    result = {**plan, "status": "unchecked", "message": "", "candidates": [], "valid_windows": [],
              "checks": [], "outlooks": [], "eligible": list(range(len(groups)))}
    if plan["rain"] not in {"required", "preferred"}:
        if plan["flexible"] and plan["windows"]:
            result["start"], result["end"] = plan["windows"][0]
        if plan["rain"] == "withdrawn":
            result["message"] = "비 예보와 관계없이 날짜를 볼게요."
        return result
    if not plan["windows"]:
        result.update(status="unknown", message="날씨 미확인 · 날짜를 정하면 비 예보를 살펴볼게요.")
        return result

    # 코스 안의 여러 장소가 같은 구이면 구·날짜당 한 번만 판정한다.
    # 실제 요청은 083에서 다시 격자·발표 회차별로 묶는다. 미지정은 서울 대표 지점으로 한정한다.
    enabled = (server_setting("PNJ_WEATHER_ENABLED") or "1").lower() not in {"0", "false", "off"}
    areas = sorted(set.union(*groups))
    result["districts"] = areas
    evaluated, broad = {}, {}
    for start, end in plan["windows"]:
        days = [(date.fromisoformat(start) + timedelta(days=i)).isoformat() for i in range(plan["days"])]
        for day in days:
            for area in areas:
                if (area, day) not in evaluated:
                    row = forecast_for_day(day, area) if enabled else {"status": "disabled"}
                    state = day_status(row)
                    evaluated[area, day] = state
                    result["checks"].append({**row, "date": day, "district": area, "decision": state})
                    if row["status"] == "outside_forecast" and row.get("source_url") == SOURCE and day not in broad:
                        broad[day] = medium_forecast(day)
        # 코스 내부에서는 모든 방문 구와 날짜가 맞아야 한다. 다른 코스의 비 예보는 섞지 않는다.
        decisions = []
        for group in groups:
            states = {evaluated[area, day] for area in group for day in days}
            decisions.append(next(s for s in ("rain", "error", "unknown", "dry") if s in states))
        decision = next(s for s in ("dry", "unknown", "error", "rain") if s in decisions)
        result["candidates"].append({"start": start, "end": end, "status": decision, "routes": decisions})
        if decision == "dry":
            result["valid_windows"].append([start, end])

    result["outlooks"] = [item for item in broad.values() if item]
    states = {item["status"] for item in result["candidates"]}
    if result["valid_windows"]:
        # 같은 날짜에 보여 줄 수 있는 안이 가장 많은 구간을 고른다. 동수면 앞선 구간이다.
        best = max(result["candidates"], key=lambda c: c["routes"].count("dry"))
        eligible = [i for i, status in enumerate(best["routes"]) if status == "dry"]
        confirmed = sorted(set.union(*(groups[i] for i in eligible)))
        result.update(start=best["start"], end=best["end"], status="dry", eligible=eligible,
                      message=f"기상청 {', '.join(confirmed)} 대표 지점에 여행 기간 내내 비 예보가 없어요. 출발 전에 다시 확인해 주세요.")
        return result
    if states == {"rain"}:
        if plan["rain"] == "preferred":
            result.update(status="no_match", message="희망 기간의 모든 조합에 비 예보가 있어요. 비 소식이 있는 일정도 함께 볼게요.")
            result["start"], result["end"] = plan["windows"][0]
        else:
            result.update(status="no_match", eligible=[], message="여행 기간 안에서 비 예보를 피할 날짜가 없어요. 날짜 범위를 넓혀 볼까요?")
        return result
    cause = "방문 지역의 하루 전체 예보가 아직 부족해요."
    if "error" in states:
        cause = "기상청 예보 조회에 실패했어요. 잠시 뒤 다시 확인해 주세요."
    elif any(item["status"] == "ok" for item in result["outlooks"]):
        cause = "수도권 중기 전망으로는 방문 지역의 시간별 비 예보를 확인할 수 없어요."
    elif any(item["status"] in FAILURES for item in result["outlooks"]):
        cause = "단기예보 기간 밖이고 수도권 중기예보 조회에도 실패했어요."
    elif any(row["status"] in {"disabled", "not_configured"} for row in result["checks"]):
        cause = "현재 날씨 조회가 설정되어 있지 않아요."
    result["eligible"] = [i for i in range(len(groups))
                          if any(c["routes"][i] != "rain" for c in result["candidates"])]
    excluded = " 비 예보가 있는 일정은 제외했어요." if any("rain" in c["routes"] for c in result["candidates"]) else ""
    result.update(status="error" if states <= {"error", "rain"} else "unknown", message="날씨 미확인 · " + cause + excluded)
    return result
