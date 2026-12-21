"""현재 요청과 실제 방문 자료에서 장소 근거·일정·확인사항을 구분해 카드별로 반환한다.

[수업 기반] 01_Python/01_basic.py 56~90행 딕셔너리·집합, 08/02 94~116행 상태별 분기.
[PnJ 적용] 순위가 정해진 새 제안에만 공개 자료와 표준 조건을 붙인다. 원문·회원 정보는 읽지 않는다.
"""
from . import _061_personalization as scoring
from . import _181_amenities as amenities
from ._053_tourism_mcp import Hotel, Place
from ._241_daily_itinerary import day_context


# 번역은 이미 판정한 조건을 양쪽 화면에서 같은 뜻으로 보여주기 위해서만 쓴다.
EN = {
    "독립서점":"Independent bookshop", "서점":"Bookshop", "만화방":"Comic book café",
    "전시":"Exhibition", "실내":"Indoors", "야외":"Outdoors", "무료":"Free admission",
    "휴식":"Rest", "카페":"Café", "독서":"Reading", "독서 모임":"Book club", "등산":"Hiking",
    "산책":"Stroll", "식사":"Dining", "쇼핑":"Shopping", "클럽":"Nightclub", "춤":"Dancing",
    "금주 장소":"Alcohol-free venue", "음주":"Alcohol", "계단":"Stairs", "휠체어 접근":"Wheelchair access",
    "미성년 입장":"Admission for minors", "혼잡":"Crowds", "조용한 환경":"Quiet setting",
    "도보 이동":"Long walks", "보행 최소":"Less walking", "댄스 수업":"Dance class", "자유 댄스":"Dance floor",
    "야간 활동":"Nightlife", "교류 프로그램":"Social event", "음악 감상":"Music listening",
    "조용한 음악 감상":"Quiet music listening", "공연 관람":"Performance", "박물관":"Museum",
    "호텔":"Hotel", "넷플릭스":"Netflix", "티빙":"TVING", "디즈니+":"Disney+", "왓챠":"Watcha",
    "배달 수령":"Delivery pickup", "객실 취식":"In-room dining", "포장":"Takeout", "치킨":"Fried chicken",
    "간식":"Snacks", "혼술":"Drinking alone", "편의점":"Convenience store", "관광":"Sightseeing",
    "개인 계정":"Personal account", "버스":"Bus", "대중교통":"Public transit", "지하철":"Subway", "자전거":"Bicycle",
    "도보":"Walking", "택시":"Taxi", "한강":"Han River", "서울":"Seoul",
    "체험":"Hands-on activity", "사교":"Socializing", "역사":"History", "전통문화":"Traditional culture",
    "자연":"Nature", "시장":"Market", "야경":"Night views", "스포츠":"Sports", "캠핑":"Camping",
    "전망":"Viewpoint", "반려동물 동반":"Pet-friendly", "주차":"Parking", "수어 통역":"Sign language",
    "한정식":"Korean set meal", "한식":"Korean food", "디저트":"Dessert", "브런치":"Brunch",
    "커피":"Coffee", "비빔밥":"Bibimbap", "냉면":"Cold noodles", "초밥":"Sushi",
    "떡볶이":"Tteokbokki", "비건":"Vegan", "채식":"Vegetarian",
    "홍대":"Hongdae", "성수":"Seongsu", "강남":"Gangnam", "종로":"Jongno", "잠실":"Jamsil", "북촌":"Bukchon",
}
VARIABLE = {
    "조용한 환경": ("방문 시간대의 소음은 확인되지 않았어요.", "Noise levels at your visit time are unknown."),
    "혼잡": ("방문 시간대의 혼잡도는 확인되지 않았어요.", "Crowd levels at your visit time are unknown."),
    "도보 이동": ("실제 보행거리와 계단 유무는 확인되지 않았어요.", "Walking distances and stairs have not been checked."),
    "보행 최소": ("실제 보행거리와 계단 유무는 확인되지 않았어요.", "Walking distances and stairs have not been checked."),
}


def row(status, label, label_en, detail, detail_en, *, place=None, day=None, priority=False, citation=None):
    """[추가 개념] 이력 스냅샷. 당시 확인한 장소·일차·출처를 선택한 코스에 묶어 둔다.
    추후 출처나 회원 희망이 달라져도 저장된 다른 계획을 다시 계산하지 않는다.
    """
    source, url = citation if citation else ((place.source, place.source_url) if place else (None, None))
    return {"status": status, "label": label, "label_en": label_en, "detail": detail, "detail_en": detail_en,
            "place_id": place.id if place else None, "day": day, "priority": priority or status == "conflict",
            "source": source, "source_url": url if url and url.startswith("https://") else None}


def visits(day):
    """추천한 방문 순서만 본다. 주변의 미선택 장소나 자유 시간 선택지는 일정에 포함하지 않는다."""
    found = []
    for stop in day.get("stops", []):
        try:
            place = Place.model_validate(stop.get("place"))
        except ValueError:
            # 일부 정보가 없을 때는 누락된 장소를 빼고 '모두 확인'이라고 하지 않는다.
            return []
        found.append((place, scoring.features(place)))
    return found


def condition(day, places, role, label, person=None):
    """061에서 실제로 쓰는 같은 판정으로 각 장소를 대조한다. 필수·회피는 모든 방문에 적용한다."""
    index = day.get("day_index", 1)
    avoid = role == "avoided"
    strict = role in {"required", "avoided"}
    prefix, prefix_en = {"required":("필수 · ", "Required · "), "avoided":("피하기 · ", "Avoid · "),
                         "preferences":("선호 · ", "Prefer · ")}.get(role, ("", ""))
    if person:
        prefix, prefix_en = person + " · " + prefix, "Companion · " + prefix_en
    title = prefix + label
    english = prefix_en + EN.get(label, label)
    if label in VARIABLE:
        return row("check", title, english, *VARIABLE[label], day=index,
                   priority=strict or label in {"도보 이동", "보행 최소"})
    if label == "휴식" and not strict and not person:
        # 실제로 카페 체류 시간을 넣은 날에만 휴식 일정을 설명한다. 좌석·소음·예약의 보장은 아니다.
        for (p, tags), stop in zip(places, day.get("stops", [])):
            minutes = stop.get("stay", {}).get("min_minutes")
            if "카페" in tags and minutes:
                return row("scheduled", title, english,
                           f"{p.name_ko}에서 {minutes}분 이상 쉬는 일정이에요. 좌석은 미확인이에요.",
                           f"At least {minutes} minutes at {p.name_en or p.name_ko}. Seating is unverified.",
                           place=p, day=index)
    values = [(p, scoring.evidence(p, tags, label, avoidance=avoid, day=day.get("date"))) for p, tags in places]
    passed = [p for p, value in values if value is not None and value != avoid]
    opposite = [p for p, value in values if value is not None and value == avoid]
    if opposite and (strict or len(opposite) == len(values)):
        p = opposite[0]
        return row("conflict", title, english, p.name_ko + "의 안내가 이 조건과 달라요.",
                   f"{p.name_en or p.name_ko} conflicts with this request.", place=p, day=index)
    if not passed or (strict and len(passed) != len(day.get("stops", []))):
        return row("check", title, english, "방문지 자료만으로는 확인하기 어려워요.",
                   "The venue information does not verify this request.", day=index, priority=strict)
    p = passed[0]
    name, en = p.name_ko, p.name_en or p.name_ko
    if strict and len(passed) > 1:
        name, en = f"{name} 외 {len(passed) - 1}곳", f"{name} and {len(passed) - 1} more"
    if avoid and label == "음주":
        return row("confirmed", title, english, f"{name}에서 술 없이 참여할 수 있어요. 주류 판매 여부와는 별개예요.",
                   f"You can participate without drinking at {en}. Alcohol may still be sold.", place=p, day=index, priority=True)
    if not strict and not person and label in {"식사", "카페", "휴식", "산책", "쇼핑", "독서"}:
        return row("scheduled", title, english, f"{index}일차에 {name} 방문을 넣었어요.",
                   f"Day {index} includes a visit to {en}.", place=p, day=index)
    if role == "preferences" and label in {"실내", "야외"} and len(passed) < len(values):
        # 곁들인 방문 한 곳의 실내 근거를 코스 전체 또는 휴식 장소의 근거로 확대하지 않는다.
        detail = f"{len(values)}곳 중 {name}에서만 {label} 조건을 확인했어요."
        if len(passed) > 1:
            detail = f"{name} 등 {len(values)}곳 중 {len(passed)}곳에서만 {label} 조건을 확인했어요."
        return row("confirmed", title, english, detail,
                   f"Verified at {len(passed)} of {len(values)} stops, including {en}.", place=p, day=index)
    if label == "전시" and not avoid and p.indoor is True and len(passed) == 1:
        return row("confirmed", title, english, f"{name}에 실내 전시 안내가 있어요.",
                   f"{en} lists indoor exhibitions.", place=p, day=index, priority=strict)
    return row("confirmed", title, english, f"{name}의 공개 자료와 대조했어요.",
               f"Checked against public information for {en}.", place=p, day=index, priority=strict)


def explain_combination(course, core=()):
    """061이 비교한 곳은 핵심 장소 하나다. 067이 보완한 방문을 핵심 장소의 미충족처럼 읽지 않게 한다."""
    if course.get("match_kind") != "nearby" or not course.get("match_reason"):
        return
    day = course["days"][0]
    if len(day["stops"]) < 2:
        return
    places = visits(day)
    anchor = next((p for (p,_),s in zip(places,day["stops"]) if s.get("role") == "anchor"), None)
    if not anchor:
        return
    covered = course["personalization"]["positive_coverage"]
    missing = [v for v in covered["requested"] if v not in covered["matched"]]
    # 한 장소가 함께 제공해야 하는 핵심 경험을 서로 다른 장소에서 충족했다고 합치지 않는다.
    if not missing or set(core) - scoring.features(anchor):
        return
    linked, pending = {}, []
    for label in missing:
        fact = condition(day, places, "desired", label)
        venue = next((p for p,_ in places if p.id == fact["place_id"] and p.id != anchor.id), None)
        if venue and fact["status"] in {"scheduled", "confirmed"}:
            linked.setdefault(venue.name_ko, []).append(label)
        else:
            pending.append(label)
    if not linked:
        return
    parts = [f"{name}에서 {'·'.join(labels)}" for name, labels in linked.items()]
    old = course["match_reason"]
    new = f"한 곳에 다 담기 어려워 {' / '.join(parts)} 시간을 따로 잡았어요."
    if pending:
        new += f" ‘{'·'.join(pending)}’ 활동은 아직 확인되지 않았어요."
    course["match_reason"] = new
    course["reasons"] = [new if r == old else r for r in course["reasons"]]
    # 061.screen이 해당 핵심 장소에 붙인 활동 메모만 교체한다. 운영·안전·필수 조건은 남긴다.
    activity_note = f"함께 원한 {', '.join(missing)} 활동은 이 장소 자료에서 확인되지 않았어요."
    course["checks"] = [c for c in course["checks"] if c != activity_note]


def slot_rows(day, places):
    """241이 실제 배정한 방문·미편성 사유만 읽는다. 제안한 휴식은 사용자가 요청한 자유일이 아니다."""
    index = day.get("day_index", 1)
    slots = day["slots"]
    missing = [slot for slot in slots if slot["status"] == "missing"]
    if not places and not missing:
        yield row("check", "방문 미정", "No confirmed visit",
                  "이날은 조건에 맞춰 확정할 수 있는 방문지가 없어요. 시간대나 범위를 조정해 볼까요?",
                  "No visit could be verified for this day. Could we adjust the time or area?",
                  day=index, priority=True)
    for slot in missing:
        yield row("check", "미편성 · " + slot["label"], "Unscheduled stop", slot["reason"],
                  "No suitable stop could be scheduled. Check the timing or widen the search area.",
                  day=index, priority=True)
    if day.get("date") and day["date"][5:] in {"12-24", "12-25"} and places:
        yield row("check", "연말 특별 운영", "Holiday schedule",
                  "크리스마스이브와 성탄절의 특별 운영·혼잡도·입장 제한은 별도 확인이 필요해요.",
                  "Check Christmas Eve and Christmas Day opening hours, crowds and admission limits.", day=index)
    unchecked = {s["id"] for s in slots if s["status"] == "visit" and not s.get("hours_checked")}
    if unchecked:
        yield row("check", "방문 시각", "Visiting hours",
                  f"{len(unchecked)}곳은 운영 시간을 대조하지 못했어요. 표시된 시각은 제안이에요.",
                  f"Hours are unverified at {len(unchecked)} stops. The times shown are suggestions.", day=index)
    lodging = day.get("lodging_request") or {}
    # 예약 희망과 후보 방문은 다르다. 실제 일정에도 들어간 같은 숙소 ID만 연결한다.
    hotel = next((p for p, _ in places if p.id == lodging.get("place_id")
                  and any(s.get("id") == p.id and s["status"] == "visit" for s in slots)), None)
    if hotel and lodging.get("status") == "candidate":
        km = lodging.get("km")
        distance = f" 기준 방문지와 직선 약 {km:g}km예요." if km is not None else ""
        distance_en = f" About {km:g} km from the reference stop in a straight line." if km is not None else ""
        late = lodging.get("arrival_type")=="late_first"
        label, label_en = ("자정 이후 첫 입실","First check-in after midnight") if late else (
            ("외출 전 체크인","Check-in before going out") if lodging.get("arrival_type")=="return" else ("체크인","Check-in"))
        entry, entry_en = ("심야 첫 입실","late initial check-in") if late else (
            ("심야 재입실","late re-entry") if lodging.get("arrival_type")=="return" else ("입퇴실 시각","arrival and departure times"))
        yield row("scheduled", "근처 숙박 후보", "Suggested nearby stay",
                  f"{hotel.name_ko} · {label}을 제안해요.{distance}",
                  f"{label_en} at {hotel.name_en or hotel.name_ko}.{distance_en}",
                  place=hotel, day=index, priority=True)
        yield row("check", "숙박·이동", "Booking and transport",
                  f"예약된 숙소가 아니에요. 빈방·요금·{entry} 및 실제 교통편을 확인해 주세요.",
                  f"Not booked. Check vacancies, price, {entry_en} and transport.",
                  place=hotel, day=index, priority=True)
    elif lodging:
        yield row("check", "근처 숙박", "Nearby stay", "숙소와 빈방, 실제 이동 시간은 확인되지 않았어요.",
                  "Lodging, vacancies and travel time are unverified.", day=index, priority=True)
    for slot in slots:
        if slot.get("unverified"):
            yield row("check",slot["unverified"],slot.get("label_en","Activity check"),slot["reason"],slot["reason_en"],
                      day=index,priority=True)
        if slot["status"]=="check" and slot["label"]=="둘째 밤 숙소":
            yield row("check",slot["label"],"Second night's stay",slot["reason"],
                      "Check the second night's accommodation and checkout time.",day=index,priority=True)
        if slot["status"] == "check" and slot["label"] == "나머지 숙박":
            yield row("check", slot["label"], "Other nights", slot["reason"],
                      "Only one night is proposed. Do you have a place to stay for the other nights?", priority=True)


def tourism_rows(course, result):
    """날짜별로 마지막까지 남긴 조건만 읽는다. 여러 날의 첫 활동을 다른 날로 복제하지 않는다."""
    overall = result.get("mind", {})
    decisions = {item["day_index"]: item for item in result.get("day_decisions", [])}
    scores = course.get("personalization", {})
    active = iter(scores.get("daily") or [scores])
    purpose = course.get("purpose",{})
    if purpose.get("crowd")=="avoid_sparse":
        yield row("check","한산한 동네 피하기","Avoid deserted areas",
                  "시간대별 인파는 미확인이에요. 방문 전에 유동 인구를 확인해 주세요.",
                  "Check the area at your planned time. Live footfall is unknown.")
    if purpose.get("social"):
        yield row("check","어울리는 분위기","Social atmosphere",
                  "방문객이나 만남은 확인할 수 없어요.","Visitors and encounters cannot be guaranteed.")
    for day in course.get("days", []):
        index = day.get("day_index", 1)
        detailed = "slots" in day
        if day.get("free_day") and (not detailed or day.get("allocation") == "requested"):
            yield row("scheduled", "자유 시간", "Free time", f"{index}일차는 자유 일정이에요.",
                      f"Day {index} is free.", day=index)
            continue
        places = visits(day)
        # 241에서 식사·체험만 추가한 날이 다른 날의 핵심 추천 점수와 조건을 소비하면 안 된다.
        anchors = [s for s in day.get("stops", []) if s.get("role") == "anchor"]
        primary = not detailed or bool(anchors)
        fit = next(active, {}) if primary else {}
        decision = decisions.get(index, {})
        mind = decision.get("state", overall)
        checked = fit.get("rules", {})
        labels = {k:list(checked.get(k, mind.get(k, []))) for k in ("required", "avoided", "preferences")}
        labels["desired"] = list(fit.get("positive_coverage", {}).get("requested", mind.get("desired", [])))
        labels["desired"].extend(decision.get("core", []))
        if detailed:
            yield from slot_rows(day, places)
            if not places:
                continue
            # 241과 같은 구분을 쓴다. 계단·금주 장소 등은 모든 방문, 춤 등은 핵심 방문에서 검증한다.
            _, required, avoided, _ = day_context(result, index)
            labels["required"] = list(dict.fromkeys((labels["required"] if primary else []) + sorted(required)))
            labels["avoided"] = list(dict.fromkeys(labels["avoided"] + sorted(avoided)))
            if not primary:
                labels["desired"] = []
                labels["preferences"] = [v for v in labels["preferences"] if v in VARIABLE]
        if "보행 최소" in overall.get("stay_tags", []) and "도보 이동" not in labels["preferences"]:
            labels["preferences"].append("보행 최소")
        # 공통 접근 조건도 실제 대상은 보존한다. 동행인의 희망으로 본인 활동을 추가하지 않는다.
        companions = overall.get("companions", [])
        for item in companions:
            if not primary and item["role"] in {"desired", "preferences"}:
                continue
            yield condition(day, places, item["role"], item["label"], item["person"])
        for (place, _), stop in zip(places, day.get("stops", [])):
            if stop.get("role") == "anchor":
                for label in fit.get("food_labels", []):
                    yield row("confirmed", label, EN.get(label, label),
                              f"{place.name_ko}의 공개 안내에 나와요. 당일 메뉴는 확인해 주세요.",
                              f"Listed by {place.name_en or place.name_ko}. Check the menu for your visit.",
                              place=place, day=index)
        seen = {(item["role"], item["label"]) for item in companions if item["role"] in {"required", "avoided"}}
        # '전시 후 카페에서 쉬고 싶어요'는 카페 방문과 희망 휴식의 장소·근거가 같다.
        # 미확인 소음과 보행거리가 먼저 보이도록 다른 희망보다 휴식 시간 설명을 뒤에 둔다.
        after = []
        for role in ("required", "avoided", "desired", "preferences"):
            for label in dict.fromkeys(labels[role]):
                if (role, label) in seen or (role == "desired" and label in labels["required"] + labels["avoided"]):
                    continue
                if detailed and role == "required" and label not in required:
                    core = {**day, "stops":anchors}
                    entry = condition(core, visits(core), role, label)
                else:
                    entry = condition(day, places, role, label)
                if detailed and role=="preferences" and label=="체험" and entry["status"]=="check":
                    # 이번 여행의 활동성은 핵심 방문 외 다른 날짜의 체험으로도 충족할 수 있다.
                    for other in course["days"]:
                        if other is not day and any("체험" in s["place"]["activities"] for s in other["stops"]):
                            entry = condition(other,visits(other),role,label)
                            break
                if role == "desired" and label == "휴식" and "카페" in labels["desired"]:
                    after.append(entry)
                else:
                    yield entry
        yield from after
        if not detailed and day.get("lodging_request"):
            yield row("check", "근처 숙박", "Nearby stay", "숙소와 빈방, 실제 이동 시간은 확인되지 않았어요.",
                      "Lodging, vacancies and travel time are unverified.", day=index, priority=True)
        context = mind.get("context", {})
        for location in context.get("place", []):
            if location == "서울" or location in labels["avoided"] + labels["required"]:
                continue
            local = next((p for p,_ in places if location in (p.address or "") or location in (p.district or "")), None)
            if local:
                yield row("confirmed", location, EN.get(location,location), f"{local.name_ko}의 주소를 확인했어요.",
                          f"Matched against the address of {local.name_en or local.name_ko}.", place=local, day=index)
            else:
                yield row("check", location, EN.get(location,location), "정확한 위치는 지도에서 확인해 주세요.",
                          "Check the exact location on the map.", day=index)
        if "혼자 여행" in overall.get("stay_tags", []) and index == 1:
            yield row("check", "혼자 여행", "Solo trip", "혼자 방문할 때의 이용 조건은 장소별로 확인해 주세요.",
                      "Check each venue’s policy for solo visitors.", day=index)
        for mode in context.get("transport", []):
            # 대중교통 추정만으로 버스·지하철의 구체적 노선을 확인했다고 말할 수 없다.
            if mode == "도보" and day.get("legs") and all(leg["mode"] == "walk" for leg in day["legs"]):
                yield row("scheduled", "도보", "Walking", "도보 구간으로 편성했어요. 실제 거리는 미확인이에요.",
                          "Walking segments are planned. Actual distances are unknown.", day=index)
            else:
                yield row("check", mode, EN.get(mode, mode), "실제 이동 경로와 소요 시간은 확인되지 않았어요.",
                          "The route and travel time are unverified.", day=index)


def hotel_rows(course, result):
    """숙소라는 사실·객실 일정·개별 시설의 조건을 구분한다. 사진 및 개인 후기에서 유추하지 않는다."""
    days = course.get("days", [])
    if not days or not days[0].get("stops"):
        return
    try:
        hotel = Hotel.model_validate(days[0]["stops"][0].get("place"))
    except ValueError:
        return
    info = result.get("stay", {})
    fit = course["personalization"]
    wants = fit["positive_coverage"]["requested"]
    netflix = fit["netflix"]
    citation = amenities.citation(hotel)
    yield row("confirmed", "호텔", "Hotel", hotel.name_ko, hotel.name_en or hotel.name_ko, place=hotel)
    yield row("scheduled", "객실 휴식", "Rest at the hotel", "객실에서 쉬는 시간을 넣었어요. 예약은 별도예요.",
              "Time to rest in your room is planned. Booking is separate.", place=hotel, day=1)
    mind = result.get("mind", {})
    if "음주" in mind.get("avoided", []) and "혼술" not in info.get("tags", []):
        yield row("scheduled", "피하기 · 음주", "Avoid · Alcohol", "음주 일정을 넣지 않았어요. 주류 판매 여부와는 별개예요.",
                  "No drinking is planned. Alcohol may still be sold.", day=1, priority=True)
    for label in mind.get("preferences", []):
        yield condition(days[0], [(hotel,scoring.features(hotel))], "preferences", label)
    for item in mind.get("companions", []):
        yield condition(days[0], [(hotel,scoring.features(hotel))], item["role"], item["label"], item["person"])
    if "예약 유지" in info.get("tags", []):
        yield row("check", "기존 예약 유지", "Keep your booking",
                  "예약을 변경하지 않았어요. 실제 예약 내역은 따로 확인해 주세요.",
                  "Your booking was not changed. Verify the reservation separately.", place=hotel, priority=True,
                  citation=(None, None))
    if "넷플릭스" in wants:
        known = netflix["status"] in {"conditional", "official"}
        yield row("check", "넷플릭스", "Netflix",
                  ("앱 안내가 있어요. " if known else "") + "객실별 넷플릭스 이용 여부는 호텔에 문의해 주세요.",
                  ("The app is listed. " if known else "") + "Ask the hotel if your specific room supports Netflix.",
                  place=hotel, citation=citation if known else (None, None), priority=True)
        account = netflix["account"] if hotel.account else None
        listed = account and account == hotel.account and "필요할 수" not in account
        yield row("confirmed" if listed else "check", "개인 계정", "Personal account",
                  account or "개인 계정이 필요한지 호텔에 문의해 주세요.",
                  "NOL lists use of a personal login." if listed else "Check whether a personal login is needed.",
                  place=hotel, citation=citation if account else (None, None))
    for label in wants:
        if label in {"호텔", "넷플릭스"}:
            continue
        if label in {"배달 수령", "객실 취식"}:
            fact = amenities.food_policy(hotel, label)
            if fact:
                ko, en = fact
                yield row("confirmed", label, EN[label], ko, en, place=hotel, citation=citation)
                continue
        if label == "치킨":
            text = ("치킨 반입과 취식 허용 여부는 따로 확인해 주세요.", "Check whether fried chicken is allowed in your room.")
        elif label == "OTT":
            text = ("객실별 시청 가능한 앱을 확인해 주세요.", "Check the streaming apps available in your room.")
        else:
            text = ("이용 가능 여부와 조건을 호텔에 문의해 주세요.", "Ask the hotel about availability and conditions.")
        yield row("check", label, EN.get(label, label), *text, place=hotel, citation=(None, None))
    if outing := info.get("outing"):
        label = outing["label"]
        yield row("check", label, EN.get(label, label), f"{outing['day']}일차 희망이에요. 방문지는 미정이에요.",
                  f"Requested for day {outing['day']}. The venue is undecided.", day=outing["day"])


def visit_match(course, ids, role):
    """073의 후보 판정과 카드가 같은 실제 방문을 보게 한다. 임의의 주변 후보는 세지 않는다."""
    if not ids:
        return None
    ordered = [(day["day_index"], p) for day in course["days"] for p, _ in visits(day)]
    if [p.id for _, p in ordered] != course["stop_ids"]:
        return None
    if "추가" in role:
        # 앞 일정이 야경 등 특정 활동을 지목했다면 그 활동보다 먼저 놓인 서점은 제외한다.
        requested = course.get("personalization", {}).get("positive_coverage", {}).get("requested", [])
        first = next((i for i, (_, p) in enumerate(ordered)
                      if not requested or set(p.activities).intersection(requested)), None)
        if first is None:
            return None
        ordered = ordered[first + 1:]
    return next(((day, p) for day, p in ordered if p.id in ids), None)


def sequence_rows(course, result):
    """실제로 방문 ID가 있는 단계만 일정으로 표시한다. 호텔 시설은 해당 숙소의 자료만 읽는다."""
    day = course["days"][0]
    places = {p.id:p for p, _ in visits(day)}
    english = {"walk":"Walk", "meal":"Meal", "store":"Convenience store", "drink":"Drinks", "hotel":"Hotel check-in"}
    for other in course["days"][1:]:
        if other.get("allocation")=="incomplete" and not other.get("stay") and not other.get("stops"):
            yield row("check","일정 미정","Open day","이 날의 방문 순서는 아직 정해지지 않았어요. 원하는 활동을 알려 주세요.",
                      "No stop has been scheduled for this day. Tell us what to add.",day=other["day_index"],priority=True)
    for step in day["route_steps"]:
        label = step["label"]
        label_en = step.get("label_en") or english.get(step["kind"], label)
        place = places.get(step["place_id"])
        if place:
            yield row("scheduled", label, label_en, place.name_ko, place.name_en or place.name_ko,
                      place=place, day=day["day_index"])
        else:
            yield row("check", label, label_en, step["reason"], "No matching venue verified.",
                      day=day["day_index"], priority=True)
    if tv := course.get("room_tv"):
        place = places.get(tv["place_id"])
        verified = place and tv["status"] == "verified"
        yield row("confirmed" if verified else "check", "객실 TV", "In-room TV",
                  "숙소의 객실 TV 안내가 있어요. 예약할 객실도 확인해 주세요." if verified else "해당 객실에 TV가 있는지 숙소에 확인해 주세요.",
                  "TV listed. Check your room before booking." if verified else "Ask about TV in your room.",
                  place=place, day=day["day_index"], priority=not verified)
    if course["hotel_fit"]:
        hotel = next(s for s in day["stops"] if s["place"]["id"] == day["stay"]["id"])
        # 숙박 전용 근거 생성기의 첫 장소는 호텔이다. 실제 방문 순서는 변경하지 않는다.
        hotel_course = {"days":[{**day, "stops":[hotel]}], "personalization":course["hotel_fit"]}
        for item in hotel_rows(hotel_course, result):
            if item["label"] not in {"호텔", "객실 휴식"}:
                yield item


def attach(result):
    """073·068 새 제안용. 근거와 확인사항만 붙이고 순위·기존 점수·방문 순서는 건드리지 않는다."""
    for group in ("options", "related", "discovery"):
        for course in result.get(group, []):
            rows = hotel_rows if course.get("kind") == "stay" else tourism_rows
            if course.get("kind") == "sequence":
                rows = sequence_rows
            entries = list(rows(course, result))
            if meal := course.get("meal_request"):
                matched = meal.get("place_id") in course["stop_ids"] and meal.get("status")=="candidate"
                entries.append(row("scheduled" if matched else "check","요청한 식사","Requested meal",meal["reason"],
                                   "The venue lists the requested menu. Check availability."
                                   if matched else "The requested menu could not be verified on this route.",
                                   priority=not matched))
            # ‘야경을 보고 서점에도’처럼 대화에서 알아들은 요청이 있더라도,
            # 검증한 ID가 실제 방문 순서에 없으면 장소 링크·날짜·출처를 붙이지 않는다.
            for label,(ids,role,note) in result.get("visit_checks",{}).items():
                found = visit_match(course, ids, role)
                if found:
                    index, p = found
                    entries.append(row("scheduled",label,EN[label],f"{index}일차에 {p.name_ko} 방문을 넣었어요.",
                                       f"Day {index} includes {p.name_en or p.name_ko}.",place=p,day=index))
                else:
                    entries.append(row("check",label,EN[label],note,
                                       "This stop is not included. We could not verify a suitable visit.",priority=True))
            course["request_evidence"] = sorted(entries, key=lambda r:not r["priority"])
