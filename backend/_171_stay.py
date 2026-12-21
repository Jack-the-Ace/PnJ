"""서울 호텔의 확인 가능한 안내 → 연박을 한 방문으로 담는 조건부 계획.
[수업 기반] 09/01 github_mcp_client.py 38~56행의 도구 조회, 08/02 조건부 분기 94~119행.
[PnJ 적용] 공개 장소만 MCP에서 읽고 개인 조건·날짜를 여기에서 검사한다. 예약을 실행하지 않는다.
"""
import re
from . import _053_tourism_mcp as catalog
from . import _054_tourism_graph as tourism
from . import _061_personalization as scoring
from . import _170_dialog as dialog
from . import _181_amenities as amenities


def details(hotel, tags):
    """원하는 활동 중 시설 안내가 있는 비율. 객실별 가능 여부나 만족 확률로 쓰지 않는다."""
    evidence = {"호텔": True}
    netflix = amenities.facility(hotel)
    checks = ["객실·연박 가능 여부, 가격, 실제 예약과 이동 시간은 미확인이에요."]
    for service in ("디즈니+", "티빙", "왓챠"):
        if service in tags:
            evidence[service] = False
            checks.append(service + " 이용 가능 여부는 미확인이에요.")
    if tags & {"넷플릭스", "OTT", "영화"}:
        app = "넷플릭스" if "넷플릭스" in tags else "OTT"
        # '이용 불가'에도 앱 이름이 나온다. 확인한 지점별 자료만 안내 근거로 센다.
        evidence[app] = bool(hotel.ott) if app == "OTT" else netflix["status"] in {"official", "conditional"}
        checks.extend([hotel.ott or "객실 OTT 제공 여부는 미확인이에요.", hotel.account or "개인 계정 필요 여부는 미확인이에요."])
        if not evidence[app]:
            checks.append(f"{app} 이용은 별도 확인이 필요해요.")
    if "배달" in tags:
        evidence["배달 수령"] = bool(amenities.food_policy(hotel, "배달 수령"))
        checks.append(hotel.delivery or "배달 수령 가능 여부와 장소는 미확인이에요.")
    if tags & {"포장", "치킨", "배달", "객실 식사"}:
        evidence["객실 취식"] = bool(amenities.food_policy(hotel, "객실 취식"))
        checks.append(hotel.dining or "객실 취식 가능 여부는 미확인이에요.")
    if tags & {"혼술", "편의점", "간식", "치킨"}:
        checks.append("구체적인 메뉴와 주변 매장, 반입 규정은 확인해 주세요.")
    # 배달 수령 장소가 안내되어 있어도 원하는 메뉴를 주문할 수 있는지는 미확인이다.
    for label in ("치킨", "편의점", "혼술", "포장", "독서", "간식"):
        if label in tags:
            evidence[label] = False
    covered = [name for name, ok in evidence.items() if ok]
    # 기존 061의 활동 일치 비율과 재정규화를 쓴다. 호텔 유형 하나뿐이면 수치 비교를 보류한다.
    values = dict.fromkeys(scoring.WEIGHTS)
    if len(evidence) > 1:
        values["activity"] = len(covered) / len(evidence)
    notes = {"activity":"시설 안내가 있는 항목 " + "·".join(covered) if len(evidence) > 1 else "호텔 유형만 확인",
             "mood":"객실별 상태 적합 근거 없음", "profile":"객실별 특성 근거 없음", "semantic":"독립 관심 주제 없음"}
    score, components = scoring.weighted_score(values, notes)
    return checks, {"score":score, "components":components, "netflix":netflix,
                    "positive_coverage":{"requested":list(evidence), "matched":covered},
                    "profile_reason":"객실과 연결할 성향 근거가 부족해 평소 성향은 점수에 넣지 않았어요.",
                    "mood_reason":"원하신 객실 활동을 중심으로 잡았어요. 빈방과 비용은 예약 전에 확인해 주세요."}


def itinerary(dates, tags, outing, hotel):
    """여러 날의 활동과 숙박 장소의 방문 ID를 구분한다. 날짜 미정은 그대로 둔다."""
    days = []
    wishes = [key for key in dialog.PLANS if key in tags]
    for index, date in enumerate(dates, 1):
        stops, items = [], []
        if index == 1:
            stops.append({"role":"anchor", "place":hotel.model_dump(),
                          "map_url":f"https://map.kakao.com/link/map/{hotel.lat},{hotel.lon}"
                          if hotel.lat is not None and hotel.lon is not None else None})
            items.append("체크인" if len(dates)>1 else "입실·이용 시간 확인")
        if index != len(dates) or index == 1:
            if index == 1 and wishes:
                items.append("·".join(wishes) + " 희망")
            items.append("객실 휴식" if index == 1 else "여유로운 식사와 객실 자유 시간")
        if index == outing.get("day"):
            if outing["label"] == "카페" and "커피숍" in hotel.facilities:
                items.append("호텔 커피숍 이용 희망 (당일 운영·가격 미확인)")
            else:
                items.append(outing["label"] + " 희망 (장소·이동 미확인)")
        if index == len(dates) and index > 1:
            items.append("체크아웃 후 귀가")
        days.append({"day_index":index, "date":date, "stops":stops, "stay":{"id":hotel.id, "items":items}})
    return days


def draft(hotel, state):
    info = state["stay"]
    tags = set(info["tags"])
    checks, fit = details(hotel, tags)
    room = info.get("rooms",{}).get(hotel.id)
    if room:
        checks.append(f"{room}의 {'·'.join(info['room_conditions'])} 안내를 확인했어요. 해당 객실의 빈방과 요금은 따로 확인해 주세요.")
    if info["outing"].get("label") == "카페" and "커피숍" in hotel.facilities:
        checks.append("숙소 시설 안내에 커피숍이 있어요. 이용 시간과 메뉴는 별도로 확인해 주세요.")
    days = itinerary(state["dates"], tags, info["outing"], hotel)
    fit["rules"] = {"district": hotel.district, "booking":"unverified", "required":"screened", "avoided":"screened"}
    match = fit["positive_coverage"]
    reason = ("시설 안내 기준 " + str(len(match["matched"])) + "/" + str(len(match["requested"])) +
              " · " + ", ".join(match["matched"]) + ". 이용 보장은 아니에요." if fit["score"] is not None
              else "숙소 유형만으로는 개인 적합도를 계산하기 어려워요.")
    return {"concept":hotel.name_ko + " · 객실에서 쉬는 여행", "kind":"stay", "days":days,
            "date":days[0]["date"], "stop_ids":[hotel.id], "fixed":[], "checks":checks,
            "reasons":[reason, *state["notes"]], "personalization":fit, "timing_status":"conditional",
            "match_kind":"direct" if fit["score"] in {None, 1} else "nearby",
            "match_reason":"객실의 OTT·배달·취식은 예약 전에 확인해 주세요." if fit["score"] is not None else None}


def stay_request(turn, text, tags, mind, dates):
    """숙박 관련 후보만 다룬다. 확인 못 한 필수 조건은 점수로 상쇄하지 않는다."""
    def stop(message):
        return {"status":"clarify", "message":message}
    if re.search(r"알레르|알러지|allerg|휠체어|계단|단차|무장애|wheelchair|step.free", text, re.I) or tags.intersection({"식품 확인","접근 확인"}):
        return stop("접근성이나 식품 안전 조건을 이 호텔 자료로 확인할 수 없어요. 시설에 먼저 확인해 주세요.")
    conditions = dialog.scope.room_conditions(tags)
    if (tags.intersection({"호텔 필수 미확인","금주 시설","입장 확인"}) or any(t.startswith("필수:") and t[3:] not in conditions for t in tags) or set(mind["required"]) - {"실내", "휴식"}
            or re.search(r"무료|[0-9]\s*만?\s*원|이하|미만|불가|가능한\s*곳만|되는\s*곳만|되는\s*호텔만|금주\s*장소|미성년", text)
            or mind["context"]["budget"]):
        if "필수:넷플릭스" in tags:
            return stop("넷플릭스가 필수라면 예약할 객실에서 시청할 수 있는지 호텔에 먼저 문의해 주세요. 앱 안내만으로는 해당 객실의 이용을 보장할 수 없어요.")
        if conditions:
            return stop(dialog.scope.room_message(conditions))
        return stop("필수 조건이나 금액을 객실별로 확인할 자료가 부족해요. 확정 일치로 소개하지 않을게요. 입실과 객실 휴식, 퇴실 순서로 계획하고 예약 전 조건을 확인해 주세요.")
    districts = [s for s in catalog.DISTRICTS if s in text and not tourism.excludes_term(text, s)]
    for extra in reversed(turn.refinements):
        latest = [area for area in catalog.DISTRICTS if area in extra]
        if latest:
            if len(latest) == 1 and re.search(r"바꿔|정정|변경|옮겨", extra):
                districts = latest
            break
    if len(districts) > 1:
        return stop("숙소와 방문지로 말씀하신 지역이 달라요. 숙박할 지역을 하나 정해 주세요.")
    if "예약 유지" in tags and sum(turn.mood.hotels.values()) != 1:
        return stop("예약하신 숙소는 그대로 둘게요. 체크인 후 객실에서 쉬고 퇴실하는 일정으로 생각해 보세요. 위치를 모르는 상태에서는 주변 장소를 확인하기 어려워요.")
    if re.search(r"(?:술|음주).{0,9}(?:없이|안\s*마|싫)|금주", text) or "음주" in mind["avoided"]:
        tags.discard("혼술")
    if "휴식" in mind["avoided"] or "실내" in mind["avoided"]:
        return stop("객실 휴식과 피하고 싶은 조건이 겹쳐요. 이번에는 실내에서 쉬어도 괜찮으세요?")
    # 혼잡·보행거리처럼 시설 목록만으로 피할 수 있는지 알 수 없는 조건은 미리 보류한다.
    # 활동을 하지 않기로 한 경우와 해당 시설이 아예 없어야 하는 경우는 따로 다룬다.
    if set(mind["avoided"]) & {"혼잡", "조용한 환경", "도보 이동", "계단", "휠체어 접근"}:
        return stop("피하고 싶은 환경이나 이동 조건을 호텔 자료로 확인할 수 없어요. 호텔에 먼저 확인해 주세요.")
    outing = {}
    for n, part in dialog.edits.day_parts(text, len(dates)).items():
        for m in dialog.OUT.finditer(part):
            name = {"cafe":"카페","nightclub":"클럽","museum":"박물관","sightseeing":"관광"}.get(m[0].lower(),m[0])
            if re.match(r"[은는이가을를만도 ]*(?:다\s*)?(?:빼|제외|싫|안|취소|말고)", part[m.end():]):
                if outing.get("label") == name:
                    outing = {}
                continue
            if "객실만" not in tags and name not in mind["avoided"]:
                # 사용자 문장을 저장하지 않고 사전 안의 활동 이름만 표시한다.
                outing = {"day":n or 1, "label":name}
    return {"status":"ready", "stay":{"tags":sorted(tags), "outing":outing, "hotel_choices":turn.mood.hotels,
            "room_conditions":conditions,
            "districts":districts
                        or ([turn.mood.district] if turn.mood.district else []),
            "excluded":[s for s in catalog.DISTRICTS if tourism.excludes_term(text, s)] + turn.mood.avoided_districts}}


async def lookup(state):
    """054의 스키마 확인과 세션을 재사용한다. 원문은 MCP와 저장 계획에 넣지 않는다."""
    info = state["stay"]
    # 방에서 쉬거나 영화를 보겠다는 말만으로 호텔 희망을 확정할 수 없다.
    # 170이 분리한 객실 활동은 남기되, 지금 또는 앞선 턴의 숙박 근거가 있어야 실제로 조회한다.
    if not ({"숙박 희망", "예약 유지"} & set(info["tags"]) or any(info["hotel_choices"].values())):
        mind = dict(state["mind"])
        mind["stay_tags"] = [tag for tag in info["tags"] if tag != "숙박 중심"]
        message = "숙소는 아직 찾지 않았어요. 필요하시면 ‘숙소도 찾아줘’라고 말씀해 주세요."
        if state["turn"].text and not re.search("[가-힣]", state["turn"].text):
            message = "I haven't looked for accommodation. Say “find a hotel” if you’d like one."
        return {"status":"clarify", "message":message, "calls":[], "mind":mind}
    call = await tourism.request_mcp({"attempts":0}, "seoul_hotels")
    log = {"tool":"seoul_hotels", "failure":call["failure"]}
    try:
        rows = [catalog.Hotel.model_validate(p) for p in call["payload"]["places"]]
        if rows != catalog.read_hotels():
            raise ValueError("등록 자료와 응답이 달라요.")
    except (TypeError, KeyError, OSError, ValueError):
        return {"status":"unavailable", "message":"서울 호텔 자료를 읽지 못했어요. 잠시 후 다시 시도해 주세요.", "calls":[log]}
    log["count"] = len(rows)
    named = [key for key, keep in info["hotel_choices"].items() if keep]
    excluded = {key for key, keep in info["hotel_choices"].items() if not keep}
    notes = list(state["notes"])
    if "숙소 지정" in info["tags"] and not named and not excluded:
        return {"status":"clarify", "message":"지정한 호텔을 서울 숙박 자료에서 확인하지 못했어요. 다른 숙소로 변경하지 않았어요. 체크인 후 자유 시간과 체크아웃을 중심으로 계획해 주세요.", "calls":[log]}
    if info["outing"]:
        notes.append("추가 희망은 일정에 남겼어요. 호텔 밖 장소와 이동은 미확인이에요.")
    if len(state["dates"]) == 1:
        notes.append("이용일이 하루이거나 미정이에요. 숙박을 원하시면 퇴실 날짜와 이용 가능 시간을 확인해 주세요.")
    if "예약 유지" in info["tags"]:
        notes.append("기존 예약은 그대로예요. 실제 예약 내역을 조회하지 않았어요.")
    allowed = [h for h in rows if (not named or h.id in named) and h.id not in state["turn"].omit and h.id not in excluded
               and (not info["districts"] or info["districts"] == [h.district]) and h.district not in info["excluded"]]
    log["eligible"] = len(allowed)
    if not allowed:
        return {"status":"empty", "message":"이 조건에 맞는 다른 서울 호텔 정보가 없어요. 지역이나 숙소 지정을 확인해 주세요.", "calls":[log]}
    # 한 호텔 안에서도 객실 유형이 다르면 욕조와 주방 등의 근거를 서로 합칠 수 없다.
    if attributes := info.get("room_conditions"):
        rooms = {}
        for hotel in allowed:
            details_by_room = {}
            for entry in hotel.room_evidence:
                details_by_room.setdefault(entry.room,set()).add(entry.attribute)
            for room, features in details_by_room.items():
                if features.issuperset(attributes):
                    rooms[hotel.id] = room
                    break
        allowed = [h for h in allowed if h.id in rooms]
        log["room_verified"] = len(allowed)
        if not allowed:
            return {"status":"clarify","message":dialog.scope.room_message(attributes),"calls":[log]}
        state = {**state,"stay":{**info,"rooms":rooms}}
    plans = [draft(h, {**state, "notes":notes}) for h in allowed]
    plans.sort(key=lambda c: scoring.fit_order(c["personalization"]["score"]))
    for i, plan in enumerate(plans[:3], 1):
        plan["rank"] = i
    return {"status":"ok", "options":plans[:3], "related":plans[3:5], "calls":[log], "notes":notes,
            "message":"숙소에서 쉬는 시간을 중심으로 골랐어요. 객실별 이용 조건과 요금, 빈방은 예약 전에 확인해 주세요."}
