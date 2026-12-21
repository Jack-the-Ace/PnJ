"""날짜별 희망을 다시 언급한 조건과 합치고 실제 방문 후보와 맞춘다.

[수업 기반] 01_Python/01_basic.py 69~83행 사전, 08/02 langgraph_conditional_edge.py
94~110행 분기, 09/01 github_mcp_client.py 84~98행 공개 조회 결과 확인.
[PnJ 적용] 탭에서 받은 입력은 요청 안에서만 다루고 방문·시간과 근거만 저장한다.
"""

import re

from . import _121_refinement as edits
from . import _296_stay_scope as scope


# 시간·거리·날씨 표현은 장소 분류에서 분리한다. 같은 날을 반복하면 그날의 조건만 보강한다.
CLOCK = re.compile(r"(?P<ampm>오전|오후|저녁|밤|아침)?\s*(?P<h>열[한두]?|[한두세네다섯여섯일곱여덟아홉]+|\d{1,2})"
                   r"(?:\s*시\s*(?P<m>\d{1,2}분|반)?|:(?P<minute>\d{2}))\s*(?:쯤|경|정도)?\s*(?P<end>까지|부터|이후|에)?")
HOURS = "한 두 세 네 다섯 여섯 일곱 여덟 아홉 열 열한 열두".split()
ACTIVE = {
    "조깅":r"조깅|러닝|달리기|뛰고|뛰러",
    "체크아웃":r"체크\s*아웃|퇴실|퇴방",
    "아침":r"아침\s*(?:먹|식사)|조식|브런치",
    "점심":r"점심(?:\s*식사)?|중식\s*먹",
    "저녁":r"저녁\s*(?:먹|식사)",
    "식사":r"맛집|음식점|식당|식사|먹거리|먹으러",
    "산책":r"산책|어슬렁|거닐|걸어\s*(?:다|보)|걷고|둘러보|돌아다니",
    "기념품":r"기념품|선물\s*사|선물\s*구매|소품\s*쇼핑",
    "쇼핑":r"쇼핑|쇼핑몰",
    "카페":r"카페|커피",
    "전시":r"전시|미술관|박물관",
    "체험":r"체험",
    "귀가":r"귀가|돌아가|돌아갈|집에\s*가|복귀",
}
TASK = re.compile("|".join(f"(?P<{key}>{pattern})" for key, pattern in ACTIVE.items()))
REMOVE = re.compile(r"^[만은는을를도이야\s]*(?:(?:절대|반드시|꼭|전부|모두)\s*)?(?:빼|제외|안\s*(?:할|가|갈)|하지\s*않|말고|취소|싫|생략|금지|피해|피하)")
NIGHT = re.compile(r"춤|클러빙|클럽|야간|술|음주|공연|야경|콘서트")
WEATHER = re.compile(r"비(?:(?:나|·|/|와|랑)\s*눈)?(?=을|은|이|가|는|도|만|를|와|소식|[ .,!]|$)|눈(?:(?:이나|·|/|과)\s*비)?(?=가|는|이|은|도|만|을|과|소식|[ .,!]|$)|날씨")
FREE_TIME = re.compile(r"(?:(오후|오전)\s*)?(\d{1,2})\s*시?\s*(?:[~∼–-]|부터)\s*(\d{1,2})\s*시(?:까지)?[는만 ]*(?:비워|비우|자유)")
SAME = re.compile(r"같은\s*(?:호텔|숙소|곳|객실)|연박|(?:호텔|숙소)[에서 ]*(?:이틀|2\s*박|두\s*밤)")


def day_labels(text, dates):
    """달력의 일자와 일차를 구분한다. 여행 길이나 시각 숫자는 번역하지 않는다."""
    if not dates or not dates[0]:
        return text
    index = {int(d[-2:]):i for i,d in enumerate(dates,1)}
    def named(hit):
        day = index.get(int(hit[1]))
        return f"{day}일차" if day else hit[0]
    return re.sub(r"(?<![\d박])(\d{1,2})일(?![차간동]|\s*여행)", named, text)


def weather_conditions(text, prior):
    avoid, notify = set(prior.get("avoid",[])), set(prior.get("notify",[]))
    for part in re.split(r"[,.;!?\n]|(?<=되고)\s*",text):
        hit = WEATHER.search(part)
        if not hit:
            continue
        topics = {v for v in ("비","눈") if v in hit[0]}
        if re.search(r"무관|상관\s*없|와도\s*(?:되|돼|괜찮)|내려도\s*(?:되|돼|괜찮)",part):
            avoid.difference_update(topics or {"비","눈"})
            notify.difference_update(topics or {"비","눈"})
        if re.search(r"피하|피해|피할|피했|안\s*(?:오|왔|내)|없었으면|오지\s*않|싫|내리지\s*않",part):
            avoid.update(topics)
        if re.search(r"알려|소식|안내|예보|확인|알림",part):
            notify.update(topics)
    return {"avoid":sorted(avoid),"notify":sorted(notify)}


def day_constraints(text, spec):
    for interval in FREE_TIME.finditer(text):
        start,end = (int(s) for s in interval.group(2,3))
        if interval[1]=="오후":
            start,end = start%12+12,end%12+12
        if not 0 <= start < end <= 24:
            raise edits.Clarification("비워 둘 시간의 시작과 끝을 다시 확인해 주세요.")
        spec.setdefault("fixed_free",[]).append({"from":f"{start:02}:00","to":f"{end:02}:00"})
    text = FREE_TIME.sub("",text)
    afternoon = False
    for hit in CLOCK.finditer(text):
        h = int(hit["h"]) if hit["h"].isdigit() else HOURS.index(hit["h"])+1 if hit["h"] in HOURS else None
        if h is None:
            continue
        if hit["ampm"]:
            afternoon = hit["ampm"] in ("오후","저녁","밤")
        elif hit["end"] in ("부터","이후") and 1 <= h <= 5 and re.search("천천히|느지막|늦잠",text[:hit.start()]):
            afternoon = True
        if afternoon and h < 12:
            h += 12
        if hit["ampm"] in ("오전","아침") and h == 12:
            h = 0
        m = 30 if hit["m"]=="반" else int(hit["minute"] or (hit["m"] or "0").rstrip("분"))
        if h>23 or m>59:
            raise edits.Clarification("일정을 시작할 시간을 24시간제로 확인해 주세요.")
        if hit["end"]=="까지" and re.search("잠|자|쉬|기상|휴식",text[max(0,hit.start()-7):hit.end()+10]):
            spec["sleep_until"] = f"{h:02}:{m:02}"
        elif hit["end"] in ("부터","이후"):
            spec["start_after"] = f"{h:02}:{m:02}"
    if WEATHER.search(text) or re.search("상관없",text):
        spec["weather"] = weather_conditions(text,spec.get("weather",{}))
    tasks = spec.setdefault("tasks",[])
    for m in TASK.finditer(text):
        label = m.lastgroup
        tail = text[m.end():]
        if REMOVE.match(tail) and not re.search(r"지\s*(?:마|말|않)",tail[:12]):
            if label in tasks:
                tasks.remove(label)
                spec.setdefault("removed",[]).append(label)
            if re.search("절대|제외|금지|안\s*가|피하|싫",tail[:12]):
                spec.setdefault("avoid",[]).append(label)
        elif label not in tasks and not (label=="쇼핑" and "기념품" in tasks):
            tasks.append(label)
    # ‘산책만 빼’의 ‘만’은 삭제 대상의 범위다. 원래 남겨 둔 식사까지 줄이지 않는다.
    if re.search(r"(?:맛집|식사|한\s*곳|산책|카페|전시)만(?!\s*(?:빼|제외|삭제|하지|말고|취소|생략))",text):
        spec["only"] = True
    if "체크아웃" in tasks and "귀가" in tasks:
        # ‘조깅하고 체크아웃하고 귀가’에서 중복된 귀가 동작 없이 마지막 위치를 보존한다.
        tasks.remove("귀가")
        tasks.append("귀가")
    if re.search(r"느지막|늦잠|늦게\s*시작",text):
        spec["late"] = True


def requests(words, dates):
    """첫날 활동을 061의 핵심 후보로 찾고, 이후 동선은 241의 일자별 지역 검색으로 이어 준다."""
    if len(dates)<2:
        return None
    texts = [day_labels(w, dates) for w in words]
    if not any(edits.DAY_SPECIFIC.search(w) for w in texts):
        return None
    by_day, first, stays, common, clauses = {}, [], "", [], {}
    for text in texts:
        if re.match(r"^(?:둘째\s*(?:날|밤)|2\s*일차|다음\s*날)?[은에밤도는 ]*(?:첫(?:째)?\s*날과\s*)?(?:같은|다른)\s*(?:호텔|숙소|곳)",text):
            stays = "same" if SAME.search(text) else "other"
            continue
        if re.fullmatch(r"\s*(?:(?:둘째|두\s*번째|2일차)\s*밤[^.!?\n]{0,24}[,.\s]+)?"
                        r"(?:일단|우선)?\s*장소(?:들)?부터(?:\s*(?:보여|볼|보고)[가-힣 ]*)?[.!?\s]*",text):
            stays = "later"
            continue
        for number,part in edits.day_parts(text,len(dates)).items():
            if not part:
                continue
            if number==0:
                common.append(part)
                continue
            if number==1:
                first.append(part)
                if SAME.search(part):
                    stays = "same"
            spec = by_day.setdefault(number,{})
            clauses.setdefault(number,[]).append(part)
            day_constraints(part,spec)
    special = any(i>1 and (d.get("start_after") or d.get("sleep_until") or
                           {"조깅","체크아웃","기념품","귀가"} & set(d["tasks"]))
                  for i,d in by_day.items())
    arrival_type = scope.arrival_type(first)
    if not first or not (special or arrival_type and NIGHT.search(" ".join(first))):
        return None
    # 허용 범위 밖의 새로운 핵심 활동과 자유일은 종전의 073 일차별 검색을 그대로 사용한다.
    if any(i>1 and re.search(r"자유\s*일정|비워|독서|등산|공연|콘서트|클럽|야경", " ".join(parts)) for i,parts in clauses.items()):
        return None
    if not stays and len(dates)>2 and re.search(r"호텔|숙소"," ".join(first)) and any(i>2 and "체크아웃" in d["tasks"] for i,d in by_day.items()):
        stays = "ask"
    core = edits.ensure_short(edits.join(common+first))
    # 연결 어미와 생략된 목적어를 보강한다. 부정·거절한 행동은 긍정형으로 다시 만들지 않는다.
    core = re.sub(r"춤\s*(?:춘\s*뒤|추고(?=\s*(?:근처|주변|호텔|숙소)))", "춤추고 싶어. ", core)
    if arrival_type:
        # '춤추고 자정 넘어…'처럼 희망 종결어미가 뒤쪽 체크인에만 있는 경우도 춤은 첫날의 희망이다.
        core = re.sub(r"춤(?:을\s*)?추고(?=\s*(?:나서\s*)?(?:자정|새벽|한밤|심야))","춤추고 싶어. ",core)
    return {"days":by_day,"stay":stays,"core":core,"clauses":clauses,"arrival_type":arrival_type}


# 희망 활동, 자료에 있는 장소 속성, 제안 시작 분, 체류 여유 분을 별도로 둔다.
# 예약·공식 소요시간이나 추천 점수로 간주하지 않는다.
TASKS = {
    "조깅":("activity",[{"조깅","러닝"},{"공원","자연"}],525,45),
    "아침":("meal",[{"식사"}],540,55),
    "점심":("meal",[{"식사"}],735,60),
    "저녁":("meal",[{"식사"}],1080,60),
    "식사":("meal",[{"식사"}],720,60),
    "산책":("activity",[{"산책"}],620,45),
    "기념품":("activity",[{"기념품"},{"쇼핑"}],780,55),
    "쇼핑":("activity",[{"쇼핑"}],750,65),
    "카페":("activity",[{"카페"}],640,45),
    "체험":("activity",[{"체험"}],660,90),
    "전시":("activity",[{"전시"}],660,70),
}


def suitable(label, place, tags):
    # 임의의 산책 거리를 달리기 코스로, 일반 소매점을 기념품 판매처로 확정하지 않는다.
    if label=="조깅":
        return bool(tags.intersection({"조깅","러닝"}) or
                    ("공원" in (place.category+place.name_ko) and ("산책" in tags or "공원" in tags)))
    return True


def required(day, reason):
    day["stops"][-1]["required"] = True
    slot = day["slots"][-1]
    slot["required"] = True
    if reason:
        slot["reason"] = reason


def add_tasks(spec, day, nearby, clock, minute, wait, start, total, choice):
    """241의 방문 가능 여부·예산·영업 검사와 사용자가 정한 활동의 선후 관계를 함께 지킨다."""
    tasks = spec["tasks"]
    number = day["day_index"]
    wake = spec.get("sleep_until")
    if wake:
        day["sleep_until"] = wake
        day["slots"].append(dict(status="rest",label="늦잠",reason=f"{wake}까지 편하게 쉴 수 있게 오전을 비웠어요."))
    earliest = max(start,minute(spec.get("start_after")) or 0,(minute(wake)+30 if wake else 0),720 if spec.get("late") else 0)
    if earliest:
        day["start_after"] = clock(earliest)
    for task in tasks:
        if task=="귀가":
            day["slots"].append(dict(status="check",label="귀가",reason="마지막 방문 뒤 귀가해요. 출발지와 실제 귀가 교통편을 확인해 주세요."))
            break
        if task=="체크아웃":
            # 후보 숙소가 하루뿐이면 마지막 날의 퇴실 숙소를 임의로 정하지 않는다.
            slot = dict(status="check",label="호텔 체크아웃",required=True,
                        reason="점심 전 퇴실을 제안해요. 실제 숙소와 퇴실 가능 시각은 확인해 주세요.")
            cursor = wait()
            if max(cursor,earliest)<=660:
                slot.update({"fixed":True,"from":"11:00","to":"11:30"})
                wait(725)
            else:
                slot["reason"] = "앞 일정과 퇴실 시각이 겹칠 수 있어요. 늦은 체크아웃이 가능한지 확인해 주세요."
            day["slots"].append(slot)
            continue
        kind,goals,target,duration = TASKS[task]
        place = nearby(kind,task,goals,max(earliest,target),duration)
        if place:
            reason = {
                "조깅":"아침에 가볍게 뛰어 볼 후보예요. 실제 러닝 구간과 노면 상태를 확인하세요.",
                "식사":"일정을 시작할 시간에 맞춰 주변 식당을 골랐어요. 대기와 주문 마감은 확인해 주세요.",
                "산책":"동네를 천천히 거닐고 싶다는 말씀을 반영했어요.",
                "기념품":"점심 뒤 둘러볼 쇼핑 후보예요. 기념품 판매 여부와 재고는 미확인이에요.",
                "점심":"이동 순서를 고려한 점심 식당 후보예요.",
            }.get(task)
            required(day,reason)
            if task=="기념품":
                day["slots"][-1].update(label="기념품 쇼핑 후보",label_en="Shopping option",
                    reason_en="Souvenir sales and stock have not been verified.",unverified="기념품 판매")
            if task=="조깅":
                day["slots"][-1].update(label_en="Jogging option",
                    reason_en="Check running access and path conditions.",unverified="조깅 여건")
    if number==2 and choice=="other":
        room = nearby("hotel","호텔 체크인",[{"숙박"}],max(960,earliest),30)
        if room:
            day["lodging_request"] = {"place_id":room.id,"kind":"호텔","night":day["date"],"status":"candidate"}
            required(day,"첫날과 다른 숙소 후보예요. 체크인과 예약을 따로 확인해 주세요.")
    if number<total and not spec.get("only") and "귀가" not in tasks and tasks:
        if "저녁" not in tasks:
            nearby("meal","저녁 식사",[{"식사"}],max(1125,earliest),60,True)
        if not spec.get("removed") and "산책" not in tasks and "카페" not in tasks:
            nearby("activity","저녁 차 한 잔",[{"카페"}],max(1225,earliest),40,True)


def stay_details(days, choice):
    if not choice or len(days)<3:
        return
    lodging = days[0].get("lodging_request",{})
    follow = days[1].get("lodging_request",{})
    if choice=="same":
        if lodging.get("place_id"):
            lodging.update(nights=2,checkout=days[2]["date"])
            days[1]["stay_over"] = lodging["place_id"]
            reason = "같은 호텔에서 두 밤 묵는 안이에요. 연박과 마지막 날 체크아웃은 예약 전 확인해 주세요."
        else:
            reason = "연박을 원하셨지만 동선 안에서 첫날 숙소 후보를 찾지 못했어요. 이동 범위를 넓힐까요?"
    elif choice=="other":
        if follow.get("place_id"):
            follow.update(checkout=days[2]["date"],nights=1)
            reason = "둘째 밤은 다른 숙소 후보예요. 짐을 옮기는 시간은 확인해 주세요."
        else:
            reason = "둘째 밤에 옮길 숙소를 찾지 못했어요. 이동 범위를 넓혀 볼까요?"
        wake = days[1].get("sleep_until")
        original = next((s["place"] for s in days[0]["stops"]
                         if s["place"]["id"]==lodging.get("place_id")), {})
        deadline = re.search(r"(?:퇴실|체크\s*아웃)\s*(\d{1,2}:\d{2})(?!\s*[~∼–-])",original.get("hours") or "")
        if wake and deadline and deadline[1].zfill(5)<wake:
            reason += f" 첫 숙소 안내의 {deadline[1]} 퇴실과 {wake}까지 늦잠이 겹쳐요. 늦은 퇴실이 가능한지 확인해 주세요."
        elif wake and not deadline:
            reason += f" 첫 숙소의 퇴실 시각이 미확인이에요. {wake}까지 머물 수 있는지 확인해 주세요."
    elif choice=="later":
        reason = "둘째 밤 숙소는 보류했어요. 정하신 뒤 마지막 날 퇴실 동선을 확인해 주세요."
    else:
        reason = ("첫날 1박만 제안했어요. 마지막 날 퇴실하려면 둘째 밤 숙소 확인이 필요해요." if lodging.get("place_id")
                  else "동선 안에서 숙소 후보를 찾지 못했어요. 숙소와 퇴실 동선을 확인해 주세요.")
    days[1]["slots"].append(dict(status="check",label="둘째 밤 숙소",reason=reason))
    checkout = next((s for s in days[2]["slots"] if s["label"]=="호텔 체크아웃"),None)
    room = lodging if choice=="same" else follow
    if checkout and room.get("place_id"):
        checkout["place_id"] = room["place_id"]


def weather_report(result, forecasts):
    """당일 희망과 예보의 강수 형태만 대조한다. POP 수치나 제공기간 밖의 날짜로 맑음을 단정하지 않는다."""
    notices = []
    rules = result["bounds"]["request_days"]
    for number, spec in rules.items():
        if "weather" not in spec:
            continue
        rule = spec["weather"]
        when = result["dates"][number-1]
        areas = [p for p in forecasts if p.get("date")==when]
        forecast = areas[0] if areas else {}
        types = forecast.get("precipitation_types")
        wanted = sorted(set(rule["avoid"]+rule["notify"]))
        found = [v for v in wanted if any(v in t or v=="비" and t=="소나기" for t in types or [])]
        text = []
        if rule["avoid"]:
            text.append("·".join(rule["avoid"])+" 피하기 선호")
        if rule["notify"]:
            text.append("·".join(rule["notify"])+" 소식 요청")
        stamp = f" ({when})" if when else ""
        prefix = f"{number}일차{stamp} " + " · ".join(text)
        if not wanted:
            status, message = "irrelevant", f"{number}일차는 날씨로 제한하지 않았어요."
        elif found:
            status = "risk"
            message = prefix + ". " + "·".join(found) + " 예보가 있어요."
            if set(found).intersection(rule["avoid"]):
                message += " 야외 활동 대신 가까운 실내 전시도 살펴볼까요?"
        elif forecast.get("status")!="ok" or types is None or "미확인" in types:
            status = "error" if forecast.get("status") in {"error","unavailable","http_error","timeout","network_error","provider_error","authorization_error","quota_exceeded","invalid_result"} else "unknown"
            message = prefix + ". 예보 미확인이에요. " + forecast.get("message","조회된 시간대별 강수 자료가 없어 출발 전에 확인해 주세요.")
        else:
            status = "checked"
            # 하루치 강수형태가 모두 있을 때만 시간대 누락 경고를 생략한다. 예보는 실제 관측과 구별한다.
            message = prefix + ". 조회된 시간대에는 해당 강수 예보가 없어요."
            if forecast.get("precipitation_hours") != 24:
                message += " 나머지 시간은 미확인이에요."
        if wanted:
            notices.append(message)
        for course in result.get("options",[]):
            course["days"][number-1]["weather"] = {**rule,"status":status,"message":message}
    for course in result.get("options",[]):
        if notices:
            course["weather_notice"] = " ".join(notices)
            course["weather_pending"] = any(d.get("weather",{}).get("status") in {"unknown","error"} for d in course["days"])
    if (result["bounds"].get("stay_choice")=="ask" and result.get("options")
            and any(c["days"][0].get("lodging_request",{}).get("place_id") for c in result["options"])):
        result["stay_question"] = "둘째 밤도 첫날과 같은 호텔에서 묵으실까요?"


PLACE_EDIT = re.compile(r"추가|빼|삭제|제외|넣어|포함|반드시|들[러릴]|방문|다녀|정해|고정")
REMOVE_PLACE = re.compile(r"빼|삭제|제외|말고|취소")


def place_changes(texts, dates):
    """공개 목록의 정확한 이름만 ID로 고정한다. 장소명이 들어간 문장을 MCP로 보내지 않는다."""
    from . import _053_tourism_mcp as catalog

    changes = {}
    places = None
    cleaned = []
    for text in texts:
        if not (FREE_TIME.search(text) or (edits.DAY_SPECIFIC.search(text) and PLACE_EDIT.search(text))):
            cleaned.append(text)
            continue
        if places is None:
            try:
                places = sorted(catalog.route_places(daily=True),key=lambda p:-len(p.name_ko))
            except (ValueError,OSError,KeyError):
                raise edits.Clarification("지점 목록을 확인할 수 없어요. 입력은 남겨 두고 잠시 후 다시 조회해 주세요.")
        pieces = []
        for index,part in edits.day_parts(day_labels(text, dates),len(dates)).items():
            if not part:
                continue
            scope = changes.setdefault(index or 1,{})
            if FREE_TIME.search(part):
                reserved = {}
                day_constraints(part,reserved)
                scope.setdefault("fixed_free",[]).extend(reserved["fixed_free"])
                part = FREE_TIME.sub(" ",part)
            if PLACE_EDIT.search(part):
                # 한 절에 더할 지점과 뺄 지점이 섞여 있어도 각 지점 바로 뒤의 동사를 사용한다.
                for place in places:
                    name = place.name_ko
                    if len(name)<2 or name not in part:
                        continue
                    after = part.split(name,1)[1]
                    verb = re.match(r"[는은을를도가이만\s]*(?:꼭\s*)?("+PLACE_EDIT.pattern+")",after)
                    if not verb and not re.search(r"(?:반드시|꼭)\s*$",part.split(name,1)[0]):
                        continue
                    denied = verb and re.match(r"(?:하)?지\s*(?:마|말|않)", after[verb.end():])
                    add = bool(denied) == bool(verb and REMOVE_PLACE.search(verb[0]))
                    include = scope.setdefault("include",[])
                    exclude = scope.setdefault("exclude",[])
                    if place.id in include:
                        include.remove(place.id)
                    if place.id in exclude:
                        exclude.remove(place.id)
                    (include if add else exclude).append(place.id)
                    part = part.replace(name," ")
            if re.fullmatch(r"(?:[는은을를도가이만에\s,.?!]|그리고|추가|삭제|제외|넣어|빼|해|줘|주세요|하고|고|갈래|방문|포함|좀|시|요|뒤|할래|들러|꼭|반드시)*",part):
                continue
            pieces.append((f"{index}일차 " if index else "") + part)
        cleaned.append(edits.join(pieces))
    return cleaned, {k:v for k,v in changes.items() if v}
