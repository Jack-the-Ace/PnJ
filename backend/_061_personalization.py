"""공개 관광 후보와 현재 요청·회원의 최신 12축 점수를 받아 한 장소 경험을 최대 세 개 돌려준다.

[수업 기반] 01_Python/01_basic.py 56~95·103~105행의 딕셔너리, 집합, 함수, 평균, 정렬.
[PnJ 적용] 이미 검증한 MCP 장소를 순회한다. 원문·회원 식별자와 DB 접속은 필요하지 않다.
"""

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from ._053_tourism_mcp import Place, supports


WEIGHTS = {"activity": 0.40, "mood": 0.25, "profile": 0.20, "semantic": 0.15}
MODES = {"current", "profile", "combined"}
# 한 후보의 점수에 여러 축이 겹쳐도 성향 채널 전체는 1을 넘지 않는다.
# 세 번째 값이 빈 축은 검사 결과를 보존하되 장소 순위에는 적용하지 않는다.
TRAITS = {
    "E1": ("친화성", 0, ()),
    "E2": ("사교성·어울림", 0.7, ("사교", "독서 모임")),
    "E3": ("주도성·자기주장", 0, ()),
    "E4": ("활동성", 1.0, ("춤", "등산", "산책")),
    "O1": ("상상력", 0, ()),
    "O2": ("예술 관심", 1.0, ("미술 감상", "예술 공연")),
    "O3": ("정서성·감정 경험", 0, ()),
    "O4": ("새로운 경험에 대한 개방성", 0.65, ("체험",)),
    "O5": ("지적 호기심·탐구", 0.75, ("역사", "독서", "교육", "박물관 탐방")),
    "A3": ("이타성·배려", 0, ()),
    "C5": ("자기규율·계획 실행", 0, ()),
    "C6": ("신중함·숙고", 0, ()),
}
# 한 건물의 다른 프로그램을 같은 경험으로 합산하지 않도록 방문 목적별로 관련된 단서만 남긴다.
EXPERIENCE_FEATURES = {
    "휴식": {"휴식", "열람 좌석", "휴게 좌석", "휴게 공간"},
    "춤": {"춤", "체험", "사교", "K-POP"},
    "댄스 수업": {"댄스 수업", "춤", "체험", "사교", "K-POP"},
    "롤러스케이트": {"롤러스케이트", "스포츠", "체험"},
    "교류 프로그램": {"교류 프로그램", "사교"}, "클럽": {"클럽", "자유 댄스", "춤", "사교"},
    "음악 감상": {"음악 감상", "예술 공연"},
    "전시": {"전시", "미술 감상", "박물관 탐방", "역사"},
    "체험": {"체험", "춤", "창작", "사교", "전통문화", "교육"},
    "산책": {"산책", "자연", "야경"},
    "공연 관람": {"공연 관람", "예술 공연"}, "역사": {"역사", "박물관 탐방"},
    "쇼핑": {"쇼핑", "시장"}, "식사": {"식사", "시장"}, "카페": {"카페"},
    "독서": {"독서", "열람 좌석"}, "사교": {"사교", "독서 모임", "춤"},
}
MOOD_CONTEXTS = (
    ({"피로", "스트레스", "평온"}, {"휴식", "독서"}, {"열람 좌석", "휴게 좌석", "휴게 공간"}),
    ({"활기", "설렘", "기쁨", "지루함"}, {"체험", "새로운 경험", "춤"}, {"춤", "사교", "창작"}),
    ({"외로움"}, {"사교", "독서 모임"}, {"체험", "독서 모임"}),
)

# [PnJ 적용] 함께 즐길 감각·참여 방식이 있는 활동만 연결한다. 관계 자체에는 점수를 부여하지 않는다.
# '춤 → 음악 감상'은 듣는 경험을 제안할 수 있다는 뜻이다. 청음 장소에서 춤출 수 있다는 근거로 쓰지 않는다.
RELATED_ACTIVITIES = {
    "춤": ("자유 댄스", "댄스 수업", "음악 감상", "롤러스케이트"), "자유 댄스": ("클럽", "음악 감상"),
    "댄스 수업": ("춤", "K-POP"), "K-POP": ("춤", "음악 감상"),
    "클럽": ("자유 댄스", "야간 활동"), "야간 활동": ("야경", "클럽"),
    "교류 프로그램": ("사교",), "사교": ("교류 프로그램",),
    "조용한 음악 감상": ("음악 감상",), "음악 감상": ("조용한 음악 감상", "예술 공연"),
    "전시": ("미술 감상", "역사", "전통문화"), "역사": ("전통문화", "박물관 탐방"),
    "공연 관람": ("예술 공연", "음악 감상"), "전통문화": ("역사", "박물관 탐방"),
    "휴식": ("열람 좌석", "산책", "독서"), "산책": ("자연", "전망"),
    "자연": ("산책", "전망"), "독서": ("열람 좌석",),
    "쇼핑": ("시장",), "시장": ("쇼핑", "식사"), "식사": ("시장",),
    "야경": ("전망", "야간 활동"), "전망": ("야경", "산책"),
    "체험": ("창작", "댄스 수업"), "스포츠": ("자전거", "등산"),
}
ADMISSION_QUALIFICATION = re.compile(
    r"이용 자격|외국인 여행객 대상|어린이와 성인 보호자가 함께 입장|회원 동반 또는 .*회원 본인 입장")


def features(place):
    """가공 태그는 출처 근거가 있을 때만 사용한다. 관람과 직접 참여를 구별한다."""
    tags = set(place.activities) if place.activity_basis else set()
    title_category = f"{place.name_ko} {place.category or ''}"
    if "전시" in tags and re.search("미술관|회화|민화|공예|갤러리|조각", title_category):
        tags.add("미술 감상")
    if "전시" in tags and "박물관" in title_category:
        tags.add("박물관 탐방")
    if "공연 관람" in tags and re.search("공연|국악|음악|연극|무용|발레", title_category):
        tags.add("예술 공연")
    # 8차 원본 태그 '춤'만으로 수업을 판정하지 않는다. 공식 자료의 방문 활동 설명도 대조한다.
    if "춤" in tags and "댄스 스튜디오" in title_category and re.search("수업|레슨", place.activity_basis):
        tags.add("댄스 수업")
    if "스포츠" in tags and re.search(r"롤러스케이트.{0,12}(?:대여|강습)", place.activity_basis):
        tags.add("롤러스케이트")
    return tags


def minor_admission(reservation, day):
    """공식 안내가 명시한 입장 연령만 판정한다. 특정 DJ 회차 조건을 다른 날에 확대하지 않는다."""
    for sentence in re.split(r"(?<=[.!?])\s+", reservation or ""):
        session_day = re.search(r"\d{4}-\d{2}-\d{2}", sentence)
        if session_day and session_day.group() != day:
            continue
        if re.search(r"(?:^|회차는\s*)(?:만\s*)?19세\s*이상(?:[,·]|이며|만\s*(?:입장|참가))|"
                     r"성인\s*전용|미성년(?:자)?\s*(?:입장|출입)\s*(?:금지|불가)", sentence):
            return False
        if re.search(r"(?:모든\s*연령|전\s*연령|미성년(?:자)?도)\s*(?:입장|참가|관람)\s*가능", sentence):
            return True
    return None


def evidence(place, tags, label, *, avoidance=False, day=None):
    """확인/반대/미확인을 유지한다. 태그 부재만으로 회피 조건이 충족됐다고 보지 않는다."""
    if label == "미성년 입장":
        return minor_admission(place.reservation, day)
    if label == "음주" and avoidance:
        if "음주 없는 활동" in tags:
            return False
        if "음주 필수" in tags or ("음주" in tags and tags <= {"음주", "시음"}):
            return True
        return None  # 판매 여부와 본인에게 음주가 필요한지는 별개다.
    if label in tags:
        return True
    if label == "클럽" and avoidance and {"독서", "열람 좌석"} <= tags and place.indoor is True:
        # 이 후보가 제안하는 것은 출처가 확인한 실내 열람실 방문이다. 주변 상권은 판정 대상이 아니다.
        return False
    if label == "금주 장소":
        return None  # 음주 없는 수업만으로 건물 전체의 음주 금지를 증명할 수 없다.
    if label in place.activities and not place.activity_basis:
        return None
    clock = re.fullmatch(r"(?:(오전|오후) )?(\d{1,2})시(?: (\d{1,2})분)?", label)
    # 요일·층·회차별 예외가 없는 단일 구간만 시간으로 비교한다. 폐장 시각은 입장 가능한 시간에서 뺀다.
    interval = re.fullmatch(r"(\d{1,2}):(\d{2})\s*[~–-]\s*(\d{1,2}):(\d{2})", place.hours or "")
    if clock and interval:
        period, hour, minute = clock.groups()
        hour = int(hour) % 12 + (12 if period == "오후" else 0) if period else int(hour)
        start_h, start_m, end_h, end_m = map(int, interval.groups())
        start, end = 60 * start_h + start_m, 60 * end_h + end_m
        if start != end and start_h < 24 and end_h <= 24 and max(start_m, end_m) < 60:
            requested = hour * 60 + int(minute or 0)
            return start <= requested < end if start < end else requested >= start or requested < end
    if place.cost_verified and place.cost and (label == "무료" or re.fullmatch(r"\d+원 (이하|미만|이상|초과)", label)):
        # 1회 요금이 독립적으로 명시된 경우만 단순 금액으로 바꾼다. 특별전·프로그램별 예외는 미확인이다.
        single = re.fullmatch(r"1회 수강권 ([\d,]+)원(?:\s*\(다회권 별도\))?", place.cost)
        if single:
            return supports(place.model_copy(update={"cost": single[1] + "원"}), label)
        group = re.fullmatch(r"그룹 수업 1인 ([\d,]+)원, 단독 예약 1팀 ([\d,]+)원", place.cost)
        if group:
            options = {supports(place.model_copy(update={"cost": fee + "원"}), label) for fee in group.groups()}
            return options.pop() if len(options) == 1 else None
    return supports(place, label)


def profile_affinity(tags, profile):
    """[추가 개념] 50을 중립으로 둔 약한 가설이다. 검사 점수를 장소 이용 자격으로 쓰지 않는다."""
    if not profile:
        return None, []
    alignment = 0.0
    strength = 0.0
    used = []
    valid = False
    for trait, (label, weight, associated) in TRAITS.items():
        value = profile.get(trait)
        if not weight or not isinstance(value, (int, float)) or not 0 <= value <= 100:
            continue
        valid = True
        match = next((tag for tag in associated if tag in tags), None)
        if match is None:
            continue
        alignment += weight * (value / 100 - 0.5)
        strength += weight
        used.append({"id": trait, "label": label, "score": value, "feature": match,
                     "direction": "up" if value > 50 else "down" if value < 50 else "neutral"})
    if not valid:
        return None, []
    # 근거 한 개만 있는 경우에도 극단적인 성향 친화도를 주지 않는 중립 기준항이다.
    return 0.5 + alignment / (1 + strength), used


def mood_fit(emotions, goals, tags):
    """현재 감정과 본인이 함께 밝힌 활동을 읽고, 활동 외에 확인할 만한 프로그램 단서를 찾는다."""
    for feelings, activities, extras in MOOD_CONTEXTS:
        overlap = emotions & feelings
        if not overlap or not goals & activities:
            continue
        # 이미 현재 희망에 가산한 '춤' 등을 감정에서도 다시 세지 않는다.
        matched = sorted((extras - goals) & tags)
        if matched:
            return 1.0, f"오늘 표현한 상태({', '.join(sorted(overlap))})와 활동 희망을 함께 보았어요. 이곳 자료에는 ‘{', '.join(matched)}’ 안내도 있어요."
    return None, "감정과 활동을 함께 뒷받침하는 별도 단서가 없어 가중치를 제외했어요."


def weighted_score(values, notes):
    """[변경 이유] 수업의 평균에서 확장해 사용 가능한 입력의 가중치 합으로만 나눈다."""
    denominator = sum(weight for key, weight in WEIGHTS.items() if values[key] is not None)
    trace = {}
    for key, weight in WEIGHTS.items():
        value = values[key]
        effective = weight / denominator if denominator and value is not None else 0.0
        trace[key] = {"value": value, "weight": weight, "effective_weight": effective,
                      "contribution": effective * value if value is not None else 0.0, "note": notes[key]}
    return (sum(part["contribution"] for part in trace.values()) if denominator else None), trace


def site_text(place):
    return " ".join(v for v in (place.name_ko, place.name_en, place.category, place.description) if v).casefold()


def calendar_conflict(place, day, today):
    """정확한 행사 기간과 예외 없는 단일 정기휴무만 확정한다. 개관을 역으로 추론하지 않는다."""
    if place.kind == "event":
        if place.event_end and place.event_end < today.isoformat():
            return True
        if day and ((place.event_start and day < place.event_start) or (place.event_end and day > place.event_end)):
            return True
    if day and place.closed:
        closure = re.fullmatch(r"(?:매주\s*)?([월화수목금토일])요일(?:\s*휴[무관])?", place.closed.strip())
        if closure and closure[1] == "월화수목금토일"[date.fromisoformat(day).weekday()]:
            return True
    return False


def request_context(mind, filters):
    """정규화된 목표·필수·회피·선호를 분리한다. '가능하면 카페'를 필수 방문으로 바꾸지 않는다."""
    desired = list(dict.fromkeys([*mind.desired, *(a for a in filters.activities if a not in mind.preferences)]))
    avoided = list(dict.fromkeys([*filters.avoided, *mind.avoided]))
    required = list(dict.fromkeys([*filters.required, *(v for v in mind.required if v not in mind.context.place),
                                   *(b for b in mind.context.budget if b.endswith((" 이하", " 미만", " 이상", " 초과")))]))
    required = [label for label in required if label not in {"오늘", "내일"}]
    preferences = [label for label in mind.preferences if label not in required + avoided + desired]
    return desired, required, avoided, preferences


def geographic_match(place, filters):
    if filters.district and place.district != filters.district:
        return False
    location = " ".join(v for v in (place.name_ko, place.name_en, place.district, place.venue, place.address) if v)
    return all(area.casefold() in location.casefold() for area in filters.areas)


def screen(place, filters, context, today, expanded=False, core_activities=()):
    """장소·시간·활동·필수 조건을 먼저 검사하고 확인된 근거만 점수 단계로 전달한다."""
    if not geographic_match(place, filters):
        return None, "지역 불일치"
    if calendar_conflict(place, filters.day, today):
        return None, "날짜·휴무 불일치"
    text = site_text(place)
    if any(term.casefold() in text for term in filters.excluded_terms):
        return None, "제외한 장소·주제"
    if any(term.casefold() not in text for term in filters.terms):
        return None, "지정한 장소·주제 불일치"
    desired, required, avoided, preferences = context
    tags = features(place)
    matched = [goal for goal in desired if evidence(place, tags, goal) is True]
    if expanded and "자유 댄스" in core_activities and "자유 댄스" not in tags:
        matched = [goal for goal in matched if goal != "춤"]
    if desired and not matched and not expanded:
        return None, "희망 활동 근거 없음"
    checks = []
    unmet = [goal for goal in desired if goal not in matched]
    if unmet:
        checks.append(f"함께 원한 {', '.join(unmet)} 활동은 이 장소 자료에서 확인되지 않았어요.")
    rules = {"required": {}, "avoided": {}, "preferences": {}}
    for label in required:
        state = evidence(place, tags, label, day=filters.day)
        # '술을 파는 장소 자체를 피하기'는 개인의 음주 거절보다 강하다.
        # 음주 없는 프로그램도 시설 전체의 금주 여부가 미확인이면 통과시키지 않는다.
        if label == "금주 장소" and state is not True:
            return None, "시설 전체 금주 여부 미확인"
        if state is False:
            return None, "필수 조건 위반"
        rules["required"][label] = "confirmed" if state is True else "unknown"
        if state is None:
            checks.append(f"필수 조건 ‘{label}’의 충족 여부를 운영처에 확인해 주세요.")
    for label in avoided:
        state = evidence(place, tags, label, avoidance=True)
        if state is True:
            return None, "회피 조건 위반"
        rules["avoided"][label] = "clear" if state is False else "unknown"
        if state is None:
            checks.append(f"피하고 싶은 ‘{label}’에 관한 자료가 부족해 별도 확인이 필요해요.")
    if expanded and any("unknown" in rules[k].values() for k in ("required", "avoided")):
        return None, "필수·회피 조건 충족 미확인"
    if (required or avoided) and not (desired or preferences or filters.terms or filters.district or filters.areas):
        if "confirmed" not in rules["required"].values() and "clear" not in rules["avoided"].values():
            return None, "요청한 조건을 뒷받침하는 근거 없음"
    pref_values = []
    for label in preferences:
        state = evidence(place, tags, label)
        rules["preferences"][label] = {True: "confirmed", False: "opposite", None: "unknown"}[state]
        if state is None:
            checks.append(f"선호한 ‘{label}’은 자료에서 확인되지 않았어요.")
        else:
            pref_values.append(int(state))
    if preferences and not (desired or required or avoided or filters.terms or filters.district or filters.areas):
        if not any(pref_values):
            return None, "선호한 활동·조건의 근거 없음"
    # 희망 탐색의 일부만 맞을 때는 그 개수와 남은 항목을 명시한다.
    activity = None
    if desired or pref_values:
        # 명시적으로 선호한 교류 등에 근거가 없으면 가산하지 않는다. 분모에서까지 빼면
        # 사교 근거가 없는 클럽도 확인된 클럽과 똑같은 활동 일치율 1을 얻는다.
        activity = (len(matched) + sum(pref_values)) / (len(desired) + len(preferences))
    return {"tags": tags, "matched": matched, "activity": activity, "rules": rules, "checks": checks}, None


def activity_reasons(place, matched):
    """오늘 고른 활동에 대응하는 원천 문구만 화면의 이유로 전달한다."""
    if not matched:
        return []
    reasons = [f"오늘 원한 {', '.join(matched)} 활동을 이곳 자료에서 확인했어요."]
    basis = place.activity_basis or ""
    if "←" in basis:
        phrases = []
        for entry in re.split(r"\s*[·;]\s*", basis):
            label, arrow, phrase = entry.partition("←")
            if arrow and label.strip() in matched and phrase.strip():
                phrases.append(phrase.strip())
        if phrases:
            reasons.append(f"자료에 나온 단서 · {', '.join(phrases)}")
    elif basis:
        sentences = [s.strip() for s in re.split(r"(?<=\.)\s+", basis) if s.strip()]
        excerpts = [s for s in sentences if any(goal in s for goal in matched)]
        if excerpts:
            # 여러 프로그램의 공통 문구에서 다른 활동의 첫 문장을 임의로 인용하지 않는다.
            reasons.append(f"활동 근거 · {excerpts[0]}")
    return reasons


def evaluate(place, mind, filters, context, profile, cosine, mode, emotions, independent_semantic, today,
             *, expanded=False, core_activities=()):
    """필수 검사를 통과한 경험에 점수를 붙이고 그 계산·주의사항·방문 순서를 구성한다."""
    screened, failure = screen(place, filters, context, today, expanded, core_activities)
    if failure:
        return None, failure
    desired, required, avoided, preferences = context
    tags, matched = screened["tags"], screened["matched"]
    activity, checks, rules = screened["activity"], screened["checks"], screened["rules"]
    missing = list(dict.fromkeys([g for g in desired if g not in matched] +
                                 [g for g in core_activities if g not in tags]))
    # 직접 일치하지 않은 희망마다 실제 장소에서 확인한 인접 활동을 보관한다.
    related = {g: next((a for a in RELATED_ACTIVITIES.get(g, ()) if a in tags), None) for g in missing}
    related_labels = list(dict.fromkeys(a for a in related.values() if a))
    kind = "direct"
    if expanded and missing:
        kind = "nearby" if (matched or related_labels) else "discovery"
        # 수업·개별 청음·클럽처럼 참여 방식이 분명할 때는 표면적으로 겹치는 한 단어만으로 대체하지 않는다.
        if ("댄스 수업" in desired and not tags.intersection({"댄스 수업", "K-POP"}) or
            "조용한 음악 감상" in desired and tags.intersection({"클럽", "자유 댄스"}) or
            "자유 댄스" in core_activities and not tags.intersection({"클럽", "자유 댄스", "야간 활동"})):
            return None, "요청한 활동의 참여 방식과 다름"
    focus = tags
    focus_labels = matched + (related_labels if expanded and kind == "nearby" else [])
    if focus_labels:
        focus = set().union(*(EXPERIENCE_FEATURES.get(label, {label}) for label in focus_labels)) & tags
    # 복합시설의 다른 체험이 감정 가점에 들어가지 않도록, 실제로 선택한 활동의 근거를 공유한다.
    mood, mood_note = mood_fit(emotions, set(matched) | set(preferences), focus)
    trait_score, used = profile_affinity(focus, profile) if mode != "current" else (None, [])
    discover_traits = [axis for axis in used if axis["direction"] == "up"]
    mood_features = sorted(set().union(*((activities | extra) & focus for feelings, activities, extra in MOOD_CONTEXTS
                                         if feelings & emotions)))
    if expanded and not desired and mood_features:
        # 기분만 입력했어도 검증된 활동 단서가 있으면 기존 감정 채널을 쓴다. 값 1은 근거의 존재이며 강도가 아니다.
        mood = 1.0
        mood_note = f"오늘 표현한 ‘{', '.join(sorted(emotions))}’ 상태를 고려했어요. 장소 안내에서 ‘{mood_features[0]}’ 활동을 확인했어요."
    discovery_basis = ""
    if discover_traits:
        axis = discover_traits[0]
        discovery_basis = f"평소 {axis['label']} 응답과 연결되는 ‘{axis['feature']}’ 활동이 이곳에 있어요."
    elif mood_features:
        discovery_basis = f"오늘 표현한 상태를 고려해 ‘{mood_features[0]}’ 단서가 있는 곳을 골랐어요."
    if kind == "discovery" and not discovery_basis:
        return None, "희망 활동·성향·현재 상황과 연결할 근거 없음"
    similarity = None
    if mode == "combined" and independent_semantic and cosine is not None and math.isfinite(cosine):
        if -1.00001 <= cosine <= 1.00001:
            similarity = (max(-1.0, min(1.0, cosine)) + 1.0) / 2
    notes = {"activity": "현재 희망 활동과 확인 가능한 일반 선호의 일치 비율",
             "mood": mood_note,
             "profile": "이번 방문 활동과 관련된 근거가 있는 축만 중립값 0.5에서 조정",
             "semantic": "독립적인 긍정 문맥의 코사인을 (cos+1)/2로 환산" if similarity is not None
                         else "독립적 긍정 문맥·임베딩이 없거나 해당 비교 모드에서 제외"}
    if activity is None:
        notes["activity"] = "일치 여부를 확인할 선호 근거가 없어요." if preferences else "점수에 적용할 희망 활동이 없어요."
    if trait_score is None:
        notes["profile"] = "성향을 제외한 비교예요." if mode == "current" else "채점에 쓸 완료 성향이 없어요."
    elif not used:
        notes["profile"] = "방문 활동과 연결되는 성향 축이 없어 기존 중립 기준값 0.5만 적용했어요."
    score, components = weighted_score(dict(activity=activity, mood=mood, profile=trait_score, semantic=similarity), notes)
    if independent_semantic:
        # 유사도를 계산했더라도 요청한 세부 주제의 특정 프로그램이 실제 운영되는지는 별도 사실이다.
        checks.append("더 자세히 표현한 관심 주제가 현재 프로그램에 포함되는지는 운영 안내에서 확인해 주세요.")
    conditional = any("unknown" in rules[key].values() for key in ("required", "avoided"))
    reasons = activity_reasons(place, matched)
    match_reason = ""
    if kind == "nearby":
        alternative = ", ".join(related_labels or matched)
        match_reason = (f"원한 ‘{', '.join(missing)}’ 활동은 이곳에서 확인되지 않았어요. "
                        f"대신 자료에서 확인한 ‘{alternative}’ 경험을 제안해요.")
        reasons.insert(0, match_reason)
    elif kind == "discovery":
        match_reason = discovery_basis
        reasons.insert(0, match_reason)
    if mood is not None:
        reasons.append(mood_note)
    if not reasons and filters.terms:
        reasons.append(f"요청한 {', '.join(filters.terms)}에 맞는 장소예요.")
    if "음주" in avoided and rules["avoided"]["음주"] == "clear":
        reasons.append("술을 마시지 않고 참여할 수 있는 프로그램을 골랐어요.")
    required_hits = [name for name, result in rules["required"].items() if result == "confirmed"]
    if required_hits:
        reasons.append(f"자료로 확인한 필수 조건 · {', '.join(required_hits)}")
    pref_hits = [name for name, result in rules["preferences"].items() if result == "confirmed"]
    if pref_hits:
        reasons.append(f"선호한 조건 중 {', '.join(pref_hits)}에 해당해요.")
    profile_reasons = [f"평소 {x['label']} 응답을 이곳의 {x['feature']} 활동과 함께 고려했어요."
                       for x in used if x["direction"] == "up"]
    if not profile_reasons and matched and any(x["direction"] == "down" for x in used):
        profile_reasons.append("평소 성향과의 일치도는 낮아도 오늘 직접 원한 활동을 우선했어요.")
    if not reasons:
        reasons.append("이번에 입력한 조건 안에서 서울 관광 자료를 살펴볼 수 있는 후보예요.")
    if place.kind == "event" and not (place.event_start and place.event_end):
        checks.append("행사 시작일과 종료일을 확인해 주세요.")
        conditional |= bool(filters.day)
    elif place.kind == "event" and not filters.day:
        checks.append(f"날짜 지정 행사예요. {place.event_start}~{place.event_end}에 참여할 수 있는지 확인해 주세요.")
    if filters.day and place.kind == "place":
        checks.append("지정일 운영·임시휴무 여부는 운영처 안내를 확인해 주세요.")
    if not place.cost_verified:
        checks.append("이용요금이 확인되지 않았어요.")
    if not place.hours:
        checks.append("운영시간이 확인되지 않았어요.")
    if place.reservation:
        # 특정 동반자나 회원 자격이 필요한 시설은 사용자가 이를 확인할 때까지 조건부다.
        if ADMISSION_QUALIFICATION.search(place.reservation):
            conditional = True
            checks.append(place.reservation)
    for slot in [*mind.context.transport, *mind.context.time, *mind.context.budget]:
        if slot not in required + avoided + ["오늘", "내일"]:
            checks.append(f"여행 조건 ‘{slot}’에 맞는지는 방문 전에 확인해 주세요.")
    if expanded and conditional:
        return None, "입장 자격 또는 일정 확인 필요"
    concept = next(iter(focus_labels), None) or next((x["feature"] for x in used if x["direction"] == "up"), None)
    # 감정만 말한 경우 첫 시설 태그가 '춤'이라고 해서 춤 희망으로 표시하지 않는다.
    title = f"{concept} 중심의 한 장소 방문" if concept else f"{place.name_ko} 둘러보기"
    trace = {"mode": mode, "score": score, "components": components, "traits": used,
             "positive_coverage": {"matched": matched, "requested": desired}, "rules": rules,
             "cosine": cosine if similarity is not None else None, "experience_features": sorted(focus), "diversity": ""}
    return {"place": place.model_dump(), "concept": title, "match_kind": kind, "match_reason": match_reason,
            "discovery_basis": discovery_basis,
            "plan": {"kind": "single_place", "stop_ids": [place.id]},
            "reasons": reasons, "profile_reasons": profile_reasons, "checks": list(dict.fromkeys(checks)),
            "conditional": conditional, "score": score, "trace": trace}, None


def priority(candidate):
    """적합도가 같을 때 조건 근거와 일치한 희망 수로 순서를 정한다."""
    rules = candidate["trace"]["rules"]
    unknown = sum(result == "unknown" for key in ("required", "avoided") for result in rules[key].values())
    return (int(candidate["conditional"]), unknown, -len(candidate["trace"]["positive_coverage"]["matched"]))


def fit_order(score):
    """계산된 적합도 내림차순으로 정렬한다. 점수 미산출은 실제 0점 뒤에 둔다."""
    return (score is None, -score if score is not None else 0)


def select_by_fit(candidates, limit=3):
    """활동·필수·회피 검사를 통과한 후보를 1~3위 모두 같은 기준으로 고른다."""
    ordered = sorted(candidates, key=lambda c: (fit_order(c["score"]), priority(c), c["place"]["id"]))
    return [{**candidate, "rank": rank} for rank, candidate in enumerate(ordered[:limit], 1)]


def record_order(candidate):
    """같은 시설은 직접 근거·조건·점수로 비교한다. 같으면 카탈로그의 기존 ID를 유지한다."""
    kind = ("direct", "nearby", "discovery").index(candidate["match_kind"])
    return kind, candidate["conditional"], fit_order(candidate["score"])


def rank_candidates(places, mind, filters, profile, similarities=None, mode="combined", today=None,
                    *, context_emotions=(), independent_semantic=False, candidate_limit=3, core_activities=(), expanded=False):
    """MCP에서 받은 후보를 한 번씩 평가한다. 자료가 비거나 조건에 맞지 않으면 실제 후보 수를 반환한다."""
    if mode not in MODES:
        raise ValueError("지원하지 않는 비교 방식입니다.")
    today = today or datetime.now(timezone(timedelta(hours=9))).date()
    context = request_context(mind, filters)
    emotions = set(mind.emotions) | set(context_emotions)
    rejected = Counter()
    unique_places = {}
    for row in places:
        place = row if isinstance(row, Place) else Place.model_validate(row)
        if filters.unknown_query:
            rejected["해석되지 않은 요청"] += 1
            continue
        if core_activities and not expanded:
            # 클럽에서 음주하며 춤을 추려면 한 장소에 해당 근거가 함께 있어야 한다.
            # 주류점+댄스 학원의 부분 일치를 합쳐 같은 밤문화 체험으로 보여 주지 않는다.
            missing_core = set(core_activities) - features(place)
            if missing_core:
                rejected["핵심 경험 근거 부족 · " + ", ".join(sorted(missing_core))] += 1
                continue
        candidate, failure = evaluate(place, mind, filters, context, profile, (similarities or {}).get(place.id),
                                      mode, emotions, independent_semantic, today, expanded=expanded,
                                      core_activities=core_activities)
        if failure:
            rejected[failure] += 1
            continue
        if "교류 프로그램" in core_activities or "사교" in context[3]:
            candidate["checks"].append("교류할 수 있는 공간·프로그램이에요. 당일 참여자와 대화 여부는 달라질 수 있어요.")
        # 같은 주소에서 띄어쓰기만 다른 이름은 하나로 본다. 같은 건물의 다른 시설이나 이름이
        # 비슷한 별개 공원을 임의로 합치지 않도록 주소와 정식 명칭을 함께 비교한다.
        identity = ("".join(place.name_ko.casefold().split()),
                    "".join((place.address or place.district or place.id).casefold().split()))
        prior = unique_places.get(identity)
        if prior:
            rejected["같은 장소"] += 1
            if record_order(prior) <= record_order(candidate):
                continue
        unique_places[identity] = candidate
    candidates = list(unique_places.values())
    discovery = []
    if expanded:
        discovery = [c for c in candidates if c["discovery_basis"] and
                     (c["match_kind"] == "discovery" or not context[0])]
        candidates = [c for c in candidates if c["match_kind"] != "discovery"]
    confirmed = [c for c in candidates if not c["conditional"]]
    if confirmed and len(confirmed) < len(candidates):
        # 검증된 한 곳만 있어도 실내 여부 등 근거가 없는 곳으로 목록을 채우지 않는다.
        rejected["검증된 후보 우선·조건 미확인"] += len(candidates) - len(confirmed)
        candidates = confirmed
    # 당일 휴관·여러 날 중복을 일정 단계에서 검사할 수 있도록 내부 핵심 후보만 최대 아홉 곳까지 준비한다.
    recommendations = select_by_fit(candidates, len(candidates) if expanded else candidate_limit)
    count = len(recommendations)
    if count == 0:
        message = "조회한 자료에서 현재 희망과 조건에 맞는 후보를 확인하지 못했어요."
        if rejected:
            reason, number = rejected.most_common(1)[0]
            message += f" 가장 많이 제외된 이유는 ‘{reason}’({number}곳)이에요."
    elif count < 3:
        message = f"조회한 자료에서 현재 희망과 조건에 맞는 후보 {count}곳을 찾았어요."
    else:
        message = f"오늘의 조건을 바탕으로 방문할 수 있는 후보 {count}곳을 골랐어요."
    return {"recommendations": recommendations, "eligible_count": len(candidates),
            "discovery": select_by_fit(discovery, len(discovery)),
            "excluded_counts": dict(rejected), "message": message}
