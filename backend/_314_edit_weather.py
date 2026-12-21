"""314 여행 대화의 예보 조회와 추천 당시의 날씨 근거 확인.

[수업 기반] 01_Python/01_basic.py 69~83행 사전·집합과
08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~112행의 분기.
[수업 기반] 01_Python/02_module.py 12~23행의 날짜·시간과 HTTP 응답 확인.
[PnJ 적용] 현재 코스와 질문을 받아 일정 쓰기 없이 날짜별 날씨 안내를 돌려준다.
"""
import re
from datetime import datetime, timedelta

from . import _236_trip_weather as weather
from . import _285_travel_reply as travel
from ._083_seoul_weather import GRIDS, KST


# ‘갈비가 오는지’, ‘준비 완료’, ‘눈으로’ 등 다른 단어에 포함된 음절과 구분한다.
WEATHER = re.compile(
    r"날씨|강수|강우|강설|폭설|폭우|소나기|기온|기상청|일기예보|"
    r"(?<!갈)(?<!경)(?<!준)(?<!티)(?<!식)(?<!장)(?<!교통)(?<!숙박)(?:비|눈)(?:가|이|는|은|도|나|랑|과|만)?"
    r"(?:안)?(?:오|올|온|와|왔|내리|내릴|내린|내려|소식|예보|확률|가능성|없|피하|어때)|"
    r"비나눈|눈이나비")
EN_WEATHER = re.compile(r"\b(?:weather|forecasts?|rain(?:y|ing|s|ed)?|snow(?:y|ing|s|ed)?|precipitation|temperatures?)\b", re.I)
HISTORY = re.compile(
    r"가정|전제|감안|반영|고려|짜[인여셨]|짰|계획할때|추천할때|추천당시|만들때|"
    r"assum|takeintoaccount|factor(?:ed)?in|consider|basedon|when(?:you)?(?:made|planned|created)")
EDIT = re.compile(
    r"바꿔|바꾸|교체|수정해|변경해|대신|취소해|추가해|넣어|빼줘|제외해|추천해|"
    r"change|replace|swap|move|switch|skip|add|remove")


def question(req):
    """280번대의 조건 정정은 따르되 조회만으로 방문 완료나 변경을 추정하지 않는다."""
    if not req.chat or req.hotel_id or req.target or req.through:
        return None
    text = re.sub(r"[\s,.!?…~·，。]+", "", req.text.casefold())
    if not (WEATHER.search(text) or EN_WEATHER.search(req.text)):
        return None
    if re.search(r"실내|indoor|inside", text) and EDIT.search(text) and re.search(
            r"오면|온다면|내리면|내린다면|올경우|올때|오는경우|if.*(?:rain|snow)", text):
        return "indoor"
    if EDIT.search(text):
        # 사용자가 현재 비를 직접 보고한 뒤 곧바로 장소 교체를 부탁한 경우 등.
        return None
    if HISTORY.search(text):
        return "history"
    # ‘비가 와서 쉬고 싶어’는 날씨 조회가 아닌 여행 활동 요청이다.
    if re.search(r"쉬고|쉬어|쉴|찾아|가고싶|갈래|피하고|다녀왔|마쳤|먹었", text) and not re.search(
            r"확률|예보|알려|어때|어떨|궁금|오려나|올까", text):
        return None
    return "forecast"


def requested_days(req, days, today):
    """보는 일차와 질문 날짜를 분리한다. 달력의 오늘은 서울 기준이며 일차는 여행 시작일 기준이다."""
    from ._264_edit_dialog import compact, day_numbers
    text = travel.corrected(compact(req.text))
    indices = day_numbers(text, len(days)) or travel.weekdays(text, days)
    if indices:
        return [d for d in days if d["day_index"] in indices]
    relative = {"오늘": 0, "내일": 1, "모레": 2, "today": 0, "tomorrow": 1}
    dates = {(today + timedelta(days=offset)).isoformat() for word, offset in relative.items() if word in text}
    for year, month, day in re.findall(r"(?:(\d{4})(?:년|[-/]))?(\d{1,2})(?:월|[-/])(\d{1,2})일?", text):
        dates.add((year + "-" if year else "") + month.zfill(2) + "-" + day.zfill(2))
    if dates:
        return [d for d in days if d.get("date") and (d["date"] in dates or d["date"][5:] in dates)]
    if re.search(r"이날|그날|지금보는날|thisday|selectedday", text):
        return [d for d in days if d["day_index"] == req.day]
    return days


def history(course, days, en):
    """073·244가 코스 생성 당시 남긴 필수·선호·알림과 확인 결과만 사용한다."""
    wording = {
        "risk": ("강수 예보가 있었어요.", "Precipitation was forecast."),
        "checked": ("조회한 시간에는 해당 예보가 없었어요.", "None was forecast in the hours checked."),
        "irrelevant": ("날씨 제한이 없었어요.", "There was no weather restriction."),
    }
    lines = []
    has_rules = any(day.get("weather") for day in days)
    for day in days:
        n = day["day_index"]
        rule = day.get("weather") or {}
        if not rule:
            if has_rules:
                lines.append(f"Day {n} · no record" if en else f"{n}일차 · 날씨 조건 기록 없음")
            continue
        conditions = []
        for field, ko, eng in (("avoid", "피하기 선호", "prefer to avoid"), ("notify", "소식 요청", "check for")):
            wanted = rule.get(field)
            if wanted:
                names = ["rain" if w == "비" else "snow" for w in wanted]
                conditions.append(eng+" "+"/".join(names) if en else "·".join(wanted)+" "+ko)
        note = wording.get(rule.get("status"), ("예보는 미확인이었어요.", "The forecast was unverified."))[en]
        lines.append(" · ".join([f"Day {n}" if en else f"{n}일차", *conditions, note]))
    if lines:
        return "\n".join(["When this course was planned" if en else "코스를 만들 때 확인한 날씨 조건이에요.", *lines])
    notice = course.get("weather_notice") or ""
    if notice.startswith("비 없는 날"):
        if not en:
            return "추천 당시 기록이에요. " + notice
        rule = "Required" if notice.startswith("비 없는 날만") else "Preferred"
        result = ("Unverified." if course.get("weather_pending") else
                  "No rain forecast then." if "비 예보가 없어요" in notice else
                  "Rain was forecast." if "비 예보가 있어요" in notice else "Forecast result not verified.")
        return f"{rule} when planned · no rain. {result}"
    return ("I can’t confirm whether this course took rain forecasts into account." if en else
            "이 코스를 만들 때 비 예보를 반영했는지는 확인할 수 없어요.")


def times(hours):
    """연속된 정시만 묶어 표시한다. 두 관측 사이에 빠진 자료를 끼워 넣지 않는다."""
    ranges = []
    for stamp in hours:
        hour = int(stamp[:2])
        if ranges and ranges[-1][1]+1 == hour:
            ranges[-1][1] = hour
        else:
            ranges.append([hour, hour])
    return ", ".join(f"{a:02}:00" + (f"–{b:02}:00" if a != b else "") for a, b in ranges)


def summary(row, en):
    types = row.get("precipitation_types")
    labels = {"비": "Rain", "비/눈": "Rain/snow", "눈": "Snow", "소나기": "Showers"}
    parts = []
    for kind in types or []:
        if kind in labels:
            hours = times(row.get("precipitation_times", {}).get(kind, []))
            parts.append(((labels[kind] if en else kind) + " " + hours).strip())
    if weather.day_status(row) == "dry":
        parts.append("No precipitation forecast" if en else "강수 예보 없음")
    elif not parts:
        parts.append("Precipitation type unknown" if en else "강수 형태 미확인")
    if row.get("precipitation_hours") != 24 or "미확인" in (types or ()):
        if row.get("from_time") and row.get("to_time"):
            parts.append(("Partial forecast " if en else "일부 예보 ") +
                         f"{row['from_time'][:2]}–{row['to_time'][:2]}" + ("" if en else "시"))
        else:
            parts.append("Partial forecast" if en else "일부 시간 미확인")
    chance = row.get("max_precipitation_probability")
    if chance is not None:
        parts.append(("Max precipitation chance " if en else "최고 강수확률 ") + f"{chance}%")
    low, high = row.get("temperature_min_c"), row.get("temperature_max_c")
    if low is not None and high is not None:
        parts.append((f"{low:g}~{high:g}" if low != high else f"{low:g}") + "℃")
    return " · ".join(parts)


UNAVAILABLE = {
    "undated": ("날짜 미정", "Date not set"),
    "past": ("이미 지난 날짜예요.", "This date has passed."),
    "outside_forecast": ("단기예보 기간 밖이에요.", "Outside the short-term forecast range."),
    "unsupported_area": ("방문 지역 미확인", "Visit area not verified"),
    "disabled": ("기상청 예보 조회가 꺼져 있어요.", "KMA forecast lookup is disabled."),
    "not_configured": ("기상청 예보 조회가 설정되지 않았어요.", "KMA forecast lookup is not configured."),
    "no_data": ("해당 날짜 예보 자료가 없어요.", "Forecast data is missing for this date."),
}


def forecast(days, course, today, en):
    """일차별 실제 방문과 숙소 출발지의 구를 찾는다. 083이 격자·발표 회차별로 통신을 묶는다."""
    enabled = (weather.server_setting("PNJ_WEATHER_ENABLED") or "1").lower() not in {"0", "false", "off"}
    places = {s["place"]["id"]: s["place"] for d in course["days"] for s in d["stops"]}
    lines, failures, issues = [], {}, []
    for day in days:
        stamp, index = day.get("date"), day["day_index"]
        stops = [s["place"] for s in day["stops"]]
        if day.get("origin_id") in places:
            stops.insert(0, places[day["origin_id"]])
        for area in dict.fromkeys(p.get("district") for p in stops) or [None]:
            label = f"Day {index}" if en else f"{index}일차"
            if stamp:
                label += " " + stamp[5:].replace("-", "/")
            if area:
                label += " " + area
            if not stamp:
                status = "undated"
            elif stamp < today.isoformat():
                status = "past"
            elif area not in GRIDS:
                status = "unsupported_area"
            elif not enabled:
                status = "disabled"
            else:
                row = weather.forecast_for_day(stamp, area)
                status = row["status"]
                if status == "ok":
                    lines.append(label + " · " + summary(row, en))
                    if row.get("issued_at"):
                        issues.append(datetime.fromisoformat(row["issued_at"]).astimezone(KST).strftime("%m/%d %H:%M"))
                    continue
            failures.setdefault(status, []).append(label)
    if issues:
        lines.append(("KMA short-term forecast · " if en else "기상청 단기예보 · ") +
                     ", ".join(dict.fromkeys(issues)) + (" KST" if en else " 발표"))
    for status, labels in failures.items():
        message = UNAVAILABLE.get(status, ("기상청 예보 조회에 실패했어요.", "KMA forecast lookup failed."))[en]
        lines.append(", ".join(labels) + (" · Unverified. " if en else " · 미확인. ") + message)
    return "\n".join(lines)


def answer(req, course, kind):
    """답변만 돌려주고 선택 중인 지점과 기존 제안, 방문 완료 상태는 그대로 둔다."""
    en = req.lang == "en"
    today = datetime.now(KST).date()
    days = requested_days(req, course["days"], today)
    result = dict(ask="weather", context=req.context.model_dump(), expression="chat", preserve_proposal=True)
    if not days:
        result["message"] = ("That date is not listed in this trip." if en else "이 여행에 해당 날짜가 없어요.")
    elif kind == "history":
        result["message"] = history(course, days, en)
    else:
        result["message"] = forecast(days, course, today, en)
        if kind == "indoor":
            result.update(preserve_proposal=False, expression="asking")
            # 아직 방문을 고르지 않았다. 다른 요청의 대상이나 숙소 변경을 ‘응’만으로 이어 가지 않는다.
            result["context"].update(topic="visit", pending="place", target="",
                                     day=days[0]["day_index"] if len(days)==1 else 0,
                                     request="Change to an indoor stop" if en else "실내로 바꿔 줘")
            result["message"] += ("\nWant an indoor alternative? Choose a day. Nothing has changed." if en else
                                  "\n실내 대안을 살펴볼까요? 날짜를 골라 주세요. 기존 일정은 그대로예요.")
            result["choices"] = [
                {"label": f"Day {n} · Indoors" if en else f"{n}일차 실내 대안",
                 "text": f"Day {n} change to an indoor stop" if en else f"{n}일차 실내로 바꿔 줘"}
                for n in (d["day_index"] for d in days) if 1 <= n <= 7]
        elif re.search(r"알림|알려|notify|alert", req.text, re.I) and re.search(
                r"면|다면|경우|if|알림|notify|alert", req.text, re.I):
            result["message"] += ("\nI can’t send future alerts." if en else "\n나중에 따로 알림을 보낼 수는 없어요.")
    return result
