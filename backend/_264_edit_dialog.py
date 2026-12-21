"""여행중 대화 한 턴과 현재 여행 → 확인 질문, 사진 후보 또는 검증된 한 가지 제안.

[수업 기반] 01_Python/01_basic.py 69~83행, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py
94~110행. [PnJ 적용] 조회·확인·제안을 분기하고 260만 확정 시 회원별 저장을 담당한다.
"""
import re
from . import _260_trip_edit as edit
from . import _273_visit_intent as intent
from . import _263_edit_hotels as hotels
from . import _285_travel_reply as travel
from . import _305_visit_target as visit_target


def compact(text):
    return re.sub(r"[\s,.!?…~·，。]+", "", text.casefold()).replace("café", "cafe")


def day_numbers(text, total):
    # ‘두 번째 호텔’은 후보 번호이고 ‘둘째 날’은 일차다. 사용자가 지정한 순서로 읽는다.
    words = ("첫", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째")
    names = {w+"날": n for n, w in enumerate(words, 1)}
    for n, word in enumerate(("첫", "두", "세", "네", "다섯", "여섯", "일곱"), 1):
        names[word+"번째날"]=n
    for n, word in enumerate(("first","second","third","fourth","fifth","sixth","seventh"),1):
        names[word+"day"]=n
    names.update({"첫째날":1, "마지막날":total, "lastday":total})
    pattern = "|".join(names)+r"|(?:day)?\d+일(?:차|째)|day\d+"
    return list(dict.fromkeys(names[k] if k in names else int(re.search(r"\d+", k)[0])
                              for k in re.findall(pattern, text)))


def _keep_days(text, course):
    """추가 요청 앞뒤의 ‘n일차 일정은 그대로’만 분리한다. 그날의 한 장소 보호와 구분한다."""
    days = set()
    pattern = (r"("+travel.DATE+r")(?:에는?|만)?(?:의)?(?:일정|계획|코스)?(?:은|는|을|를|만)?"
               r"(?:절대|제발|그냥|전부)?(?:손대지|바꾸지|건드리지|건들지|수정하지|변경하지|"
               r"그대로|지켜|고정|놔둬|놔두|유지)")
    for word in re.findall(pattern,text):
        days.update(day_numbers(word,len(course["days"])) or travel.weekdays(word,course["days"]))
    return days


VISIT_DAY_END = re.compile(r"(?:에|을|를)?(?:가는|방문하는|들르는)날(?:의|에는?|엔)?(?:맨뒤|제일뒤|맨끝|(?:맨)?마지막)(?:에|으로)")


def append_day(text, marker, course, days):
    """‘A에 가는 날 맨 뒤’의 A는 날짜 단서다. 그대로 둘 날과 바꿀 날을 따로 대조한다."""
    held = set()
    for date in re.findall(travel.DATE+r"(?=(?:의)?(?:일정)?(?:은|는|을|를|만)?(?:놔둬|놔두|"+travel.PROTECTED+r"))",text):
        held.update(day_numbers(date,len(course["days"])) or travel.weekdays(date,course["days"]))
    specified = set(days)-held
    prefix = text[:marker.start()]
    # 같은 지명의 다른 지점을 고르지 않도록 등록명 전체가 일치하는 가장 긴 이름부터 본다.
    matches = [(len(name),day["day_index"]) for day in course["days"] for stop in day["stops"]
               if (name:=compact(stop["place"]["name_ko"])) and prefix.endswith(name)]
    longest = max((length for length,_ in matches),default=0)
    targets = {n for length,n in matches if length==longest and n not in held and (not specified or n in specified)}
    if len(targets)==1 and len(specified)<=1:
        return targets.pop()


def ordinal(text):
    text = re.sub(r"(?:첫|두|세|네|다섯|여섯|일곱|\d+)번째날|첫째날", "", text)
    m = re.search(r"(\d+)(?:번째|번(?!째날)|호호텔|st|nd|rd|th)", text)
    if m:
        return int(m[1])
    if re.search(r"(?:맨)?처음(?:에)?(?:나온|보여준|봤던|보던|보여줬던|본)(?:그)?(?:호텔|숙소|곳|데)|(?:맨위|최상단|제일위|가장위).{0,7}(?:곳|거|호텔|숙소)",text):
        return 1
    for i, word in enumerate(("첫|첫번|첫째|first", "두번|둘째|second", "세번|셋째|third",
                              "네번|넷째|fourth", "다섯번|다섯째|fifth"), 1):
        if re.search("(?:"+word+")(?!날)(?:째|번|호텔|숙소|hotel|로|거|걸|$)", text):
            return i


def pick(req, ko, en):
    return en if req.lang == "en" else ko


def chip(req, ko, en, **data):
    label = pick(req, ko, en)
    return dict(label=label, text=label, **data)


def reply(req, ctx, code, ko, en, **data):
    return dict(edit.message(req, code, ko, en), context=ctx.model_dump(), **data)



NIGHTS = ("첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째")


def _nights(text, course, days):
    """숙박 날짜만 찾는다. ‘둘째 밤’을 ‘두 번째 호텔’로, ‘세 번째 호텔’을 일차로 읽지 않는다."""
    found = list(days)
    for i, (ko, count, en) in enumerate(zip(
            NIGHTS, ("첫", "두", "세", "네", "다섯", "여섯", "일곱"),
            ("first", "second", "third", "fourth", "fifth", "sixth", "seventh")), 1):
        if re.search(fr"(?:{ko}|{count}번째|{i}번째|(?<!\d){i})밤|{en}night|night{i}", text):
            found.append(i)
    if "첫밤" in text:
        found.append(1)
    if re.search("마지막밤|lastnight", text):
        found.append(len(course["days"])-1)
    for year, month, day in re.findall(r"(?<!\d)(?:(\d{4})[년/-])?(\d{1,2})[월/-](\d{1,2})(?!\d)", text):
        stamp = f"{int(month):02}-{int(day):02}"
        dates = [d["day_index"] for d in course["days"] if (d.get("date") or "").endswith(stamp)
                 and (not year or d["date"].startswith(year))]
        found.extend(dates or [0])
    if not found:
        # ‘2박 3일’의 3일은 숙박 날짜가 아니다.
        for day in re.findall(r"(?<![\d박])(\d{1,2})일(?!차|째|동안|간|여행)", text):
            found.extend([d["day_index"] for d in course["days"]
                          if (d.get("date") or "").endswith(f"-{int(day):02}")] or [0])
    if len(set(found))>1:
        for i, ko in enumerate(NIGHTS,1):
            if re.search(fr"{ko}밤(?:은|는|만)?(?:그대로|두고|유지|건드리지|바꾸지)", text):
                found = [n for n in found if n!=i]
    return list(dict.fromkeys(found))


def _stay_target(req, ctx, source, text, nights):
    """원안의 숙박만 센다. 복귀와 체크아웃은 독립 숙박이 아니며 화면의 일차는 검색 힌트에 그친다."""
    booked = {d["day_index"]: hotels._stay(d) for d in source["days"] if hotels._stay(d)}
    locations = {stop["place"]["id"]:stop["place"] for d in source["days"] for stop in d["stops"]}
    # 카드의 원래 밤과 ID를 함께 확인한다. 후보 버튼의 표시용 텍스트는 이름 해석에 쓰지 않는다.
    if req.stay_id or req.stay_night:
        if (not req.stay_id or booked.get(req.stay_night) != req.stay_id
                or req.hotel_id and (ctx.stay_id, ctx.stay_night) != (req.stay_id, req.stay_night)):
            return reply(req, ctx, "expired", "전에 본 숙소와 숙박일이 지금 일정과 달라요. 후보를 다시 찾아 주세요.",
                         "The original stay has changed. Please search again.")
        return req.stay_night, req.stay_id
    named = [] if req.hotel_id else [i for i, key in booked.items() if any(
        name and compact(name) in text for name in (locations.get(key, {}).get("name_ko"),
                                                   locations.get(key, {}).get("name_en")))]
    available = named or list(booked)
    chosen = nights[0] if nights else 0
    if not nights and ctx.topic=="stay" and ctx.stay_night and not ctx.stay_id and not named:
        chosen = ctx.stay_night
    if (nights or chosen) and chosen not in booked and not named:
        if not 1 <= chosen < len(source["days"]):
            return reply(req, ctx, "day", "여행 중 머무는 밤을 확인해 주세요. 마지막 출발일에는 숙박이 없어요.",
                         "Choose an overnight date. There is no stay on the departure day.")
        ctx.topic, ctx.stay_id, ctx.stay_night, ctx.selected = "stay", "", chosen, ""
        ctx.day = chosen
        ctx.pending, ctx.hotel_ids = "", []
        return reply(req, ctx, "empty_night",
                     f"{NIGHTS[chosen-1]} 밤은 미정이에요. 새로 입실할 숙소를 넣으려면 귀환과 다음 날 출발부터 정해야 해요. 다른 밤은 그대로 뒀어요.",
                     f"Night {chosen} is unassigned. A new stay needs a return and next-day departure. Other nights are unchanged.")
    if not available:
        return req.day, ""
    if not nights:
        if len(set(booked[i] for i in available)) == 1:
            chosen = available[0]
        elif ctx.stay_night in available and booked[ctx.stay_night] == ctx.stay_id:
            chosen = ctx.stay_night
    if chosen not in available or len(set(booked.get(i) for i in nights)) > 1:
        choices = []
        for i in available:
            label = (source["days"][i-1].get("date") or "")[5:].replace("-", "/")
            choices.append(chip(req, f"{NIGHTS[i-1]} 밤 {label}", f"Night {i} {label}",
                                stay_id=booked[i], stay_night=i))
        # 숙박일을 확인하는 동안만 직전 요청을 탭 안에 둔다. 서버의 여행 원안에는 기록하지 않는다.
        if ctx.pending!="ask_day" or ctx.topic!="stay":
            ctx.request = text[:600]
        ctx.topic, ctx.pending = "stay", "ask_day"
        ctx.stay_id, ctx.stay_night = "", 0
        return reply(req, ctx, "day", "어느 밤의 숙소를 바꿀까요? 현재 계획에 있는 숙박일만 골라 주세요.",
                     "Which existing night should I check?", choices=choices)
    return chosen, booked[chosen]


def _stay_filters(ctx, text, picture, changing):
    """가격 허용은 호텔 계산에만 한정한다. 사진 필터는 범위 확대·정렬로 풀리지 않는다."""
    if re.search(r"고급|럭셔리|특급|[45]성|luxur|upscale|fancier|higherclass", text):
        ctx.luxury = not bool(re.search("필요없|원치않|아니어도|싫|notluxur", text))
    if re.search(r"(?:돈|예산|비용|가격|요금|비싸|비싼).{0,14}(?:괜찮|좋아|상관없|무관|상향|더써도|올려|늘려)|"
                 r"(?:pay|spend|cost)more|higherbudget|nobudgetlimit", text):
        ctx.higher_cost = not bool(re.search("안돼|싫|안좋|지마|않|don't|cannot", text))
    if re.search("예산.{0,6}(?:지켜|그대로|유지)|초과.{0,5}(?:안|금지)|비싸면안|keepmybudget", text):
        ctx.higher_cost = False
    if re.search(r"(?:사진|이미지).{0,6}(?:풀|빼|없어도|무관|상관없)|withoutphotos|removephotofilter", text):
        ctx.no_photos = True
    elif picture:
        ctx.no_photos = False
    elif changing and ctx.topic != "stay":
        ctx.no_photos = True
    ctx.replacing_stay |= bool(changing or ctx.luxury)


def _more_hotels(req, ctx):
    choices = []
    if ctx.no_photos:
        choices.append(chip(req,"사진 있는 호텔 다시 찾기","Find hotels with photos again"))
    else:
        choices.append(chip(req,"사진 조건 풀기","Include hotels without photos"))
    if not ctx.wide:
        choices.append(chip(req,"범위 넓히기","Widen search"))
    choices.append(chip(req,"기존 일정 유지","Keep original"))
    return choices


def hotel_turn(req, ctx, source, course, progress, text, days, number):
    """사진 조회는 비파괴적이다. 화면의 순번은 ID로만 바꾸고 계산과 확정 때마다 실제 후보를 다시 검증한다."""
    nights = _nights(text,course,days)
    follow_date = ctx.topic=="stay" and ctx.pending=="ask_day" and ctx.request and (nights or req.stay_night)
    if follow_date and not req.hotel_id and not re.search(travel.ACT+"|사진|실사진|범위",text):
        # 날짜만 재지정한 답변이다. 주소·후보명과 선택 조건은 이어 가되 지난 날짜를 되살리지 않는다.
        text = ctx.request
        number = ordinal(text)
    widen = bool(re.search(travel.WIDER,text))
    closer = bool(re.search("더가까|가까운순|가장가깝|가까운데|가까이|closer|nearest", text))
    picture = re.search("사진|이미지|포토|photo|picture",text)
    price = re.search("가격|얼마|요금|공실|빈방|예약가능|예약할수|예약돼|금액|price|cost|availability|howmuch",text)
    location = re.search("주소|어디|위치|거리|어때|정보|자세히|where|location|address|detail",text)
    operate = req.hotel_id or re.search("교체|변경해|바꿔|바꾸고|할래|선택|대신|choose|switch|replace|change",text)
    query = bool(picture or price or location) and not operate
    another = re.search("다른호텔|다른숙소|다시찾|다시추천|조건풀|없어도|필터해제|otherhotel|findanother|withoutphotos",text)
    want_all = req.stay_all or bool(re.search("연박전체|모든밤|전부바|둘다바|이틀모두|allnights|whole(s|trip)",text))
    # 명시한 밤과 후보 순번은 별개다. ‘둘째 밤은 첫 번째 호텔’에서만 두 숫자가 함께 쓰인다.
    if nights:
        number = ordinal(re.sub(r"(?:첫째?|둘째|셋째|넷째|다섯째|여섯째|일곱째|\d+|(?:첫|두|세|네)번째)밤|"
                                r"(?:first|second|third|fourth|fifth|sixth|seventh)night", "", text))
    _stay_filters(ctx, text, picture, operate or another or req.stay_id)
    target = _stay_target(req,ctx,source,text,nights)
    if isinstance(target,dict):
        return target
    day, old = target
    # 숙박 문맥은 다른 일차에 있던 일반 방문·삭제 제안과 섞이지 않게 한다.
    if ctx.stay_id and old != ctx.stay_id:
        ctx.selected, ctx.hotel_ids, ctx.all_nights = "", [], False
    ctx.stay_id, ctx.stay_night = old, day if old else 0
    ctx.day = day
    req = req.model_copy(update={"day":day, "context":ctx})
    keys = ctx.hotel_ids
    key = req.hotel_id
    if key == old and old:
        return reply(req,ctx,"same","이미 그날 묵을 숙소예요. 다른 후보를 살펴볼까요?",
                     "That is already your hotel. Would you like another option?")
    if key and key not in keys:
        return reply(req,ctx,"expired","지금 목록에서 고른 호텔이 아니에요. 다시 찾아 주세요.",
                     "Choose a hotel from the current list.",choices=_more_hotels(req,ctx))
    more = picture and (number or ctx.selected or len(keys)==1) and re.search(
        r"(?:사진|이미지|포토).{0,6}(?:더|추가)|더.*사진|more(?:photo|picture)",text)
    follow = ctx.topic == "stay" and (nights or want_all or ctx.dinner and "저녁" in text)
    choose = key or number or re.search(
        r"(?:이|그|저)(?:호텔|숙소|걸로|곳으로)|로(?:해줘|할래|바꿔)|교체|선택|바꿔|변경|replace|switch|thishotel|choose|change",text)
    if number is not None and not key:
        if not 1 <= number <= len(keys):
            return reply(req,ctx,"number","화면에 나온 호텔 번호로 다시 골라 주세요.",
                         "Choose a hotel number from the visible list.")
        key = keys[number-1]
    # ‘첫날 사진 있는 호텔을 보여 줘’에는 이전 선택이 있어도 바꾸겠다는 의사가 없다.
    browsing = query and not (key or want_all or more or price or location) and not (
        ctx.selected and re.search(r"(?:이|그)(?:곳|호텔|숙소)",text))
    ctx.focus_kind = "hotel"
    ctx.topic = "stay"
    ctx.target = ctx.request = ctx.pending = ""
    prior_wide = ctx.wide
    if not key and (closer or widen or another or browsing):
        ctx.selected = ""
        ctx.closer = closer
        ctx.wide = widen or ctx.wide
        if ctx.no_photos and picture:
            # 사진 조건을 푼 뒤에는 숙박지 근처부터 찾는다. 멀리까지 찾았던 호텔을 우선하지 않는다.
            ctx.wide, ctx.closer = False, True
    destination = re.split("대신|말고|아니라",text)[-1]
    # 지점 지정은 사진 검색을 먼저 하지 않아도 받는다. 실명 일치가 없으면 원래 범위 안에서만 안내한다.
    direct = bool(not key and choose and not (closer or widen or another or browsing))
    try:
        rows = hotels.search(req,source,course,wide=ctx.wide or direct,closer=ctx.closer,with_places=True)
    except (OSError, ValueError, RuntimeError, TimeoutError):
        return reply(req,ctx,"unavailable","호텔 자료를 불러오지 못했어요. 다시 시도해 주세요.",
                     "Hotel data is unavailable. Please retry.",retry=True)
    if not key and not (closer or widen or another or browsing):
        # ‘A 대신 B’에서 교체될 A를 새 호텔로 지정하지 않는다. 현재 지점은 항상 교체 대상에서 제외한다.
        named = [p.id for _,p,card in rows if not card["current"] and any(
            name and compact(name) in destination for name in (p.name_ko,p.name_en))]
        if len(named)==1 and (choose or re.search("할래|할게|갈래|로해|으로|please",text)):
            key = named[0]
            if any(c["id"]==key and c["distance_m"]>2000 for _,_,c in rows):
                ctx.wide = True
        elif follow or more or query and (price or location) or re.search("그걸로|그곳으로|이걸로|이호텔로|thatone",text):
            key = ctx.selected or (keys[0] if len(keys)==1 and query else "")
    if direct and not ctx.wide:
        rows = [row for row in rows if row[2]["current"] or row[2]["distance_m"]<=2000]
    cards = [card for _, _, card in rows]
    by_id = {h["id"]:h for h in cards}
    if key and key not in by_id:
        return reply(req,ctx,"expired","선택한 호텔을 이 날짜와 범위에서 확인할 수 없어요. 다시 찾아볼까요?",
                     "I can’t verify that hotel for this day and area. Search again?",
                     choices=_more_hotels(req,ctx))
    if key and query and not more:
        item = by_id[key]
        ctx.selected = key
        if re.search("예약|book",text):
            return reply(req,ctx,"details",item["name"]+"의 예약 가능 여부는 여기서 알 수 없어요. 호텔에 날짜와 요금을 확인해 주세요.",
                         "I can’t verify bookings at "+item["name"]+". Check dates and rates with the hotel.",hotels=[item],expression="guide")
        return reply(req,ctx,"photo" if picture else "details",
                     item["name"]+"의 공개 자료예요. 실시간 빈방과 요금은 확인할 수 없어요.",
                     "Here is the public listing for "+item["name"]+". Live rates and availability are unknown.",
                     hotels=[item],more_photos=True,expression="present")
    # 방금 보던 후보를 유지하되, 사진을 더 본다는 말만으로 교체 제안으로 넘어가지 않는다.
    if more and key:
        ctx.selected = key
        item = by_id[key]
        extra = item["photos"][1:]
        if not extra:
            return reply(req,ctx,"photo",item["name"]+"의 다른 공개 사진은 확인되지 않아요. 기존 사진을 참고해 주세요.",
                         "I have no additional verified photos of "+item["name"]+".")
        return reply(req,ctx,"photo",item["name"]+"의 다른 사진이에요.","More photos of "+item["name"]+".",
                     more_photos=True, hotels=[{**item,"photos":extra}])
    if not key:
        ctx.selected = ""
        ctx.all_nights = False
        choices = _more_hotels(req,ctx)
        if widen:
            cards = [h for h in cards if h["id"] not in keys and (not prior_wide or not keys)]
        if not cards:
            ctx.pending = "" if ctx.wide else "widen"
            if not widen:
                ctx.hotel_ids = []
            if ctx.no_photos:
                ko = "여행 조건을 지키면서 추가로 볼 수 있는 호텔이 없어요."
                en = "No more hotels meet your travel requirements."
            else:
                ko = ("넓힌 범위에서도 실사진을 확인한 새 호텔이 없어요. 사진 조건을 풀어 볼까요?" if ctx.wide else
                      "이 근처에 공개 실사진이 확인되는 다른 호텔이 없어요. 범위를 넓혀 볼까요?")
                en = ("No more verified photos in this area. Include hotels without photos?" if ctx.wide else
                      "No other hotels with verified photos nearby. Search a wider area?")
            return reply(req,ctx,"empty",ko,en,choices=choices,hotels=[])
        cards = cards[:30]
        ctx.hotel_ids = [h["id"] for h in cards]
        summary = "호텔 공개 사진이에요. 객실 사진인지는 확인되지 않아요." if "객실" in text else "공개 사진이 있는 호텔이에요."
        english = "Here are hotels with public photos."
        if ctx.no_photos:
            summary = "사진이 없는 후보도 포함했어요."
            english = "Including hotels without verified photos."
        elif widen:
            summary = "범위를 넓혀 실사진이 있는 새 호텔만 찾았어요."
            english = "New hotels with verified photos in the wider area."
        elif closer:
            summary = "실사진이 있는 곳 중 동선과 가장 가까운 곳부터 보여드릴게요."
            english = "The closest option with a public photo is "+cards[0]["name"]+"."
        if old and ctx.replacing_stay:
            label = next((s["place"]["name_ko"] for d in source["days"] for s in d["stops"]
                          if edit.place_id(s)==old), "숙소")
            summary = f"{NIGHTS[day-1]} 밤 {label} 대신 살펴볼 후보예요. " + summary
            english = f"Alternatives for night {day} at {label}. " + english
            if ctx.luxury:
                summary += " 고급 숙소를 원하셔서 공개 시설을 살폈어요. 등급은 미확인이에요."
                english += " I checked listed amenities. Hotel ratings are unverified."
            if ctx.higher_cost:
                summary += " 숙박비 증액도 고려했어요."
                english += " A higher room price is allowed."
        return reply(req,ctx,"photos",summary+" 빈방과 요금은 호텔에 확인해 주세요.",
                     english+" Check availability and prices with the hotel.",
                     hotels=cards,choices=choices,expression="present")
    ctx.selected = key
    if key not in ctx.hotel_ids:
        ctx.hotel_ids = [key]
    ctx.all_nights = bool(want_all or ctx.all_nights and follow and not nights and not number and not req.hotel_id)
    if ctx.locked:
        return reply(req,ctx,"protected","예약하거나 입실한 숙소는 유지할게요. 다른 호텔의 사진은 계속 볼 수 있어요.",
                     "I’ll keep the booked stay. You can still browse hotel photos.")
    # 한 턴에서 목록과 교체 계산에 같은 조회 결과를 사용한다. 확정 턴은 260에서 다시 검산한다.
    result = hotels.replace(req.model_copy(update={"stay_all":ctx.all_nights}),source,course,progress,key,
                            wide=ctx.wide,choices=rows)
    if isinstance(result,dict):
        if result.get("ask")=="stay_all":
            ctx.pending="stay"
            result["choices"]=[chip(req,"연박 전체 변경안 보기","Preview all nights",stay_all=True,hotel_id=key,
                                     stay_night=ctx.stay_night,stay_id=ctx.stay_id),
                               chip(req,"원래대로","Keep original")]
        elif result.get("ask") in ("same","scope","protected"):
            result["message"] = by_id[key]["name"]+" · "+result["message"]
            result["choices"]=_more_hotels(req,ctx)
        return {**result,"context":ctx.model_dump()}
    return proposal(req,ctx,result)


def proposal(req, ctx, result):
    raw, view = result
    day = view["day"]
    kept = ""
    if view["action"]!="add" and ctx.dinner and any("저녁" in slot.get("label","") for slot in edit.visits(view["course"]["days"][day-1])):
        kept = pick(req, " 저녁 일정은 그대로예요.", " Dinner stays as planned.")
    view.setdefault("message",pick(req,f"{day}일차에 이렇게 바꾸면 어떨까요?",f"How about this change on day {day}?"))
    view.update(context=ctx.model_dump(),expression="present")
    if view["action"]=="store":
        view["message"]+=pick(req," 심야 영업과 숙소 재입실 가능 여부는 방문 전에 확인해 주세요.",
                               " Please verify late hours and re-entry with the hotel.")
    view["message"] += kept
    return raw,view


def lunch_ids(day):
    return [s["id"] for s in edit.visits(day) if s["label"] in ("식사","점심","점심 식사","브런치")]


def visit_turn(req,ctx,source,course,progress,text,days,yes,keep,*,matched=False):
    """대상과 대안을 별개로 기억한다. 점심까지 마쳤다는 사용자 진술이 있을 때만 진행을 앞당긴다."""
    if len(days)>1:
        return reply(req,ctx,"scope","한 번에 하루씩 바꿀 수 있어요. 어느 날을 먼저 바꿀까요?",
                     "Which single day would you like to change?")
    day = course["days"][req.day-1]
    prior = ctx.topic=="visit"
    # 버튼 대신 방문명으로 대답해도 앞서 요청한 활동을 이어간다.
    if prior and ctx.pending in {"place","through"} and not (req.through or req.target):
        field = "target" if ctx.pending=="place" else "through"
        named = [edit.place_id(s) for s in day["stops"] if compact(s["place"]["name_ko"]) in text]
        if not named and field=="through" and re.search("아직출발전|아직안갔|출발전|notstarted",text):
            named=["start"]
        if len(named)==1 and not re.search("대신|제외|바꿔|바꾸|변경|실내|replace|change|skip",text):
            req=req.model_copy(update={field:named[0]})
    # '저녁은 그대로'만 덧붙이면 직전 제안을 보완한다. 새 변경 내용까지 말하면 이번 요청을 우선한다.
    keep_only = keep and not re.search("카페|커피|산책|실내|전시|편의점|제외|빼|교체|cafe|coffee|walk|indoor|skip",text)
    repeat = prior and bool(ctx.request) and (
        req.target or req.through or yes or keep_only or re.fullmatch(
            r"(아니|아니야|그럼|그럼요|일단|no)?(첫날|[가-힣]+째날|\d+일차|day\d+)(만|로|로만|만으로|only)?(바꿔줘|수정|으로해줘)?",text))
    alternative = ctx.pending=="alternative" and (yes or re.search("카페|커피|cafe|coffee",text))
    if alternative:
        # 실내가 확인되지 않은 대안은 동의로만 전환한다. 장소와 완료 지점은 이어받는다.
        prompt = "카페로"
    elif repeat:
        prompt = ctx.request
    else:
        prompt = req.text
    if days and repeat:
        prompt = re.sub(r"(?:첫|둘째|셋째|넷째|다섯째|여섯째|일곱째)\s*날|\d+\s*일차|day\s*\d+", "",prompt,flags=re.I)
    normalized = compact(prompt)
    if ctx.topic=="rest" and re.search("숙소|호텔|hotel|lodging",text) and not re.search("말고|아니|빼고|not",text):
        stay = day.get("stay_over") or (day.get("lodging_request") or {}).get("place_id")
        room = next((s["place"] for d in course["days"] for s in d["stops"] if edit.place_id(s)==stay),None)
        if not room:
            return reply(req,ctx,"scope","이날 돌아갈 숙소를 확인하지 못했어요. 근처 카페를 볼까요?",
                         "No return stay is listed for this day. Look for a café instead?",
                         choices=[chip(req,"근처 카페","Nearby café")])
        return reply(req,ctx,"target",room["name_ko"]+"로 돌아가기 전에 어느 방문을 건너뛸까요?",
                     "Which stop should we skip before returning to "+room["name_ko"]+"?",
                     choices=targets(req,day,course,progress,"제외","Skip"))
    wants_cafe = re.search("커피|카페|coffee|cafe",normalized)
    if ctx.topic=="rest" and not wants_cafe and re.search("근처|가까|주변|near|around",text):
        ctx.pending="destination"
        return reply(req,ctx,"destination","어느 장소 근처에서 쉬고 싶으세요? 방금 다녀온 곳도 좋아요.",
                     "Where would you like a break? You can name the place you just visited.",
                     choices=[chip(req,"근처 카페","Nearby café"),chip(req,"실내에서 쉬기","Rest indoors")])
    through = req.through or ctx.through
    if edit.reached_visit(normalized, lunch=True) and not req.through:
        if not lunch_ids(day) and not days:
            candidates = [d for d in course["days"] if lunch_ids(d)]
            if len(candidates)==1:
                day=candidates[0]
                ctx.day=day["day_index"]
                req=req.model_copy(update={"day":ctx.day})
        if len(lunch_ids(day))==1:
            through=lunch_ids(day)[0]
        else:
            return reply(req,ctx,"through","어느 날의 점심까지 마치셨나요?","Which day’s lunch did you finish?",
                         choices=[chip(req,f"{d['day_index']}일차 점심까지 다녀왔어. 근처 카페로",
                                       f"Day {d['day_index']} finished lunch, nearby café")
                                  for d in course["days"] if lunch_ids(d)])
    key = req.target or (ctx.target if repeat or alternative else "")
    if not key and prior and ctx.target and ctx.pending=="destination":
        key=ctx.target
    if not key and prior and ctx.target and re.search("대신|말고|다시|바꿔|instead",text) and not re.search("산책|walk|식사",text):
        key = ctx.target
    if wants_cafe and "커피" in normalized and "카페" not in normalized:
        prompt=prompt.replace("커피","카페")
    prompt=re.sub("coffee","cafe",prompt,flags=re.I)
    ctx.topic="visit"
    ctx.pending=""
    ctx.request=prompt
    ctx.through=through
    ctx.target=key
    # ‘근처 카페’는 목적지다. 바꾸려는 산책 장소가 하나인 경우에만 제안하고, 모호하면 직접 묻는다.
    if not key and wants_cafe and re.search("근처|주변|커피|가까|near|coffee",normalized) and not re.search("빼|제외|대신|skip|remove",normalized):
        stops = [s for s in day["stops"] if "산책" in s["place"].get("activities",[])
                 and (through in ("","start") or through in course["stop_ids"] and
                      course["stop_ids"].index(edit.place_id(s))>course["stop_ids"].index(through))]
        if len(stops)==1:
            key=ctx.target=edit.place_id(stops[0])
            prompt=ctx.request="카페로"
            if not through and not yes and not keep and not days:
                ctx.pending="place"
                name=stops[0]["place"]["name_ko"]
                return reply(req,ctx,"place",f"{name} 대신 카페를 찾고 나머지 일정은 그대로 둘까요?",
                             f"Replace {name} with a café and keep the remaining visits?",
                             choices=[chip(req,"응","Yes"),chip(req,"아니, 원래대로","Keep original")],expression="asking")
    work = req.model_copy(update=dict(text=prompt,through=through,target=key))
    match = edit.focus(work,course,progress,allow_selected=matched)
    if isinstance(match,dict):
        if match["ask"]=="scope" and key:
            ctx.pending="destination"
        if match["ask"] in ("through","target"):
            ctx.pending = "through" if match["ask"]=="through" else "place"
            if ctx.pending=="through":
                match["choices"]=[chip(req,"아직 출발 전","Not started",through="start")]+[
                    chip(req,s["place"]["name_ko"]+"까지", "Through "+s["place"]["name_ko"],through=edit.place_id(s))
                    for s in day["stops"]]
            else:
                match["choices"]=targets(req,day,course,progress)
                if not match["choices"]:
                    match["message"]=pick(req,"이날은 바꿀 수 있는 방문이 없어요. 다른 일차를 알려 주세요.",
                                          "There are no editable stops on this day. Try another day.")
        if match["ask"]=="target" and match.get("choices") and req.lang=="ko":
            verb,kind=intent.operation(normalized)
            if req.context.pending=="place":
                label=match["choices"][0]["label"]
                match["message"]=f"어느 방문인지 아직 구분하기 어려워요. 아래에서 {label}처럼 장소를 직접 골라 주세요."
            elif verb=="remove":
                match["message"]=f"{req.day}일차에서 어느 곳을 빼고 싶으세요?"
            elif verb=="replace":
                match["message"]=f"{kind}로 바꾸고 싶은 방문은 어디예요?" if kind else "어느 방문을 다른 곳으로 바꿀까요?"
        return {**match,"context":ctx.model_dump(),"expression":"asking"}
    _,key,action,done=match
    ctx.target=key
    if done>=0 and not through:
        ctx.through=course["stop_ids"][done]
    if ctx.dinner and any(s["id"]==key and "저녁" in s["label"] for s in edit.visits(day)):
        return reply(req,ctx,"protected","저녁은 그대로 둘게요. 다른 방문을 골라 주세요.",
                     "Dinner is protected. Choose another visit.")
    result=edit.propose(work,source,course,progress,allow_selected=matched)
    if isinstance(result,dict):
        if result["ask"]=="shortage":
            ctx.pending="alternative"
            result["choices"]=[chip(req,"카페로 다시 찾기","Try a café"),chip(req,"원래대로","Keep original")]
        if action=="cafe" and result["ask"]=="scope":
            # 교체 실패는 제외 허락이 아니다. 버튼을 눌러야 별도 삭제 제안을 검산한다.
            ctx.topic="visit"
            ctx.omit_phase="blocked"
            ctx.omit_target=key
            ctx.omit_day=req.day
            result["message"]+=pick(req," 원안을 유지할까요, 이 방문만 빼는 안을 볼까요?",
                                   " Keep this trip or review skipping just this stop?")
            result["choices"]=[chip(req,"원안 유지","Keep original"),
                               chip(req,"제외만 검토","Review removal only",target=key)]
        return {**result,"context":ctx.model_dump()}
    if action=="cafe":
        view=result[1]
        view["message"]=pick(req,f"{req.day}일차 {view['before']} 대신 근처의 {view['after']}에 들르는 안이에요.",
                             f"On day {req.day}, I suggest replacing {view['before']} with {view['after']}, a nearby café.")
    return proposal(req,ctx,result)


def targets(req,day,course,progress,ko="",en=""):
    stay = day.get("stay_over") or (day.get("lodging_request") or {}).get("place_id")
    fixed={x.get("place_id") for x in course.get("fixed",[])}
    fixed.update(s["id"] for s in edit.visits(day) if s.get("fixed"))
    return [chip(req,s["place"]["name_ko"]+ko,(en+" "+s["place"]["name_ko"]).strip(),target=edit.place_id(s))
            for s in day["stops"] if edit.place_id(s)!=stay and not s.get("reserved") and
            not s.get("fixed_time") and s.get("role")!="anchor" and edit.place_id(s) not in fixed and
            progress["visits"].get(edit.place_id(s))=="pending"]


def referenced(day,text):
    """부분 이름도 해당 일차에서 한 곳으로 좁혀질 때만 연결한다."""
    found=[]
    for stop in day["stops"]:
        name=compact(stop["place"]["name_ko"])
        words=[compact(w) for w in stop["place"]["name_ko"].split() if len(w)>=3 and not w.endswith(("점","지점"))]
        if name in text or any(w in text for w in words) or any(name[i:] in text for i in range(1,len(name)-3)):
            found.append(edit.place_id(stop))
    return found


def set_anchors(ctx,day,rows,anchors,text,delay):
    """기준 방문과 그 전후를 함께 저장한다. 방향을 뒤집으면 반대편의 같은 방문만 비운다."""
    if ctx.meal_anchor and not anchors and not getattr(ctx,ctx.meal_side or "after"):
        anchors=[(ctx.meal_anchor,ctx.meal_side or "after")]
    if len(anchors)>1 and len(set(side for label,side in anchors))<len(anchors):
        return "기준이 두 곳이에요. 어느 방문을 기준으로 볼까요?"
    previous=ctx.meal_anchor
    for label,side in anchors:
        if label in ("점심","저녁","아침","식사"):
            if label=="식사" and previous:
                label=previous
            ctx.meal_anchor=label
            ctx.meal_side=side
            matches=travel.meal_rows(day,rows,label)
            # 같은 날 식사 순번과 화면의 제안 순번은 다르다. 일정 순서에서만 순번을 센다.
            explicit=re.search(r"(첫째?|둘째|셋째|두|세|네|\d+)(?:번째|번)?(?:식사|끼니|밥|점심|저녁|아침)",text)
            if explicit:
                n=int(explicit[1]) if explicit[1].isdigit() else {"첫":1,"첫째":1,"둘째":2,"셋째":3,"두":2,"세":3,"네":4}[explicit[1]]
                if not 1<=n<=len(matches):
                    return f"{ctx.day}일차에는 {n}번째 {label} 일정이 없어요. 어느 방문을 기준으로 할까요?"
                matches=[matches[n-1]]
            elif re.search("마지막(?:식사|끼니|밥)",text):
                matches=matches[-1:]
            if not matches and label!="식사":
                # ‘식사’라고만 적힌 방문을 특정 끼니로 단정하지 않는다.
                plain=[r for r in rows if r.get("label")=="식사"]
                if len(plain)==1:
                    if re.fullmatch("응+|네+|그래|맞아|그식사|그거|그때|그시간|yes",text):
                        matches=plain
                    elif plain[0].get("from"):
                        prompt=f"{ctx.day}일차에 {label} 표시는 없어요."
                        if ctx.delay:
                            prompt=f"{ctx.activity} 방문은 식사 종료 {ctx.delay}분 뒤로 볼게요."
                        return f"{prompt} {plain[0]['from']} 식사를 기준으로 볼까요?"
            if not matches:
                return f"{ctx.day}일차에는 {label}로 표시된 방문이 없어요. 어느 방문을 기준으로 할까요?"
        else:
            ids=travel.find_visits(label,rows,day["stops"])
            matches=[r for r in rows if r["id"] in ids]
        if len(matches)!=1:
            return f"{ctx.day}일차의 {label} 방문을 한 곳으로 좁히기 어려워요. 어디를 기준으로 할까요?"
        key=matches[0]["id"]
        if side=="after":
            if ctx.before==key:
                ctx.before=""
                if ctx.inferred_period:
                    ctx.period=""
                    ctx.inferred_period=False
            if ctx.after and ctx.after!=key and not delay:
                ctx.delay=0
            ctx.after=key
        else:
            if ctx.after==key:
                ctx.after=""
                if ctx.inferred_period:
                    ctx.period=""
                    ctx.inferred_period=False
                ctx.delay=0
            ctx.before=key


def extra_turn(req,ctx,source,course,progress,text,kind,verb,days,*,exclude_side=False):
    from . import _266_add_visit as insert
    day=course["days"][req.day-1]
    rows=edit.visits(day)
    old=ctx.topic=="add"
    prior=ctx.target
    anchors,body=intent.relative_stops(text)
    if exclude_side:
        label,side=anchors[0]
        anchors=[(label,"before" if side=="after" else "after")]
    delay=intent.DELAY.search(body)
    preview=bool(re.search(travel.PREVIEW,text))
    if delay:
        body=intent.DELAY.sub("",body)
    ctx.offer=""
    if not old or (kind and kind!=ctx.activity) or req.context.day!=req.day:
        ctx.shown=[]
        ctx.choice=0
    if not old or (kind and kind!=ctx.activity):
        ctx.minutes=0
        ctx.art=""
    ctx.focus_kind="time"
    if not old:
        ctx.before=ctx.after=ctx.period=ctx.activity=""
        ctx.inferred_period=False
        ctx.meal_anchor=ctx.meal_side=ctx.nearby=""
        ctx.delay=0
        ctx.inquiry=False
    ctx.topic="add"
    ctx.pending=ctx.target=""
    if kind or not old:
        menu=re.search("삼겹살|소고기|돼지고기|목살|한우",text)
        ctx.request=menu[0] if menu and kind=="고깃집" else ""
    if kind:
        ctx.activity=kind
    travel.visit_preferences(ctx,body)
    if ctx.activity=="카페" and re.search("앉|좌석|의자",text):
        ctx.seat=True
    elif ctx.activity!="카페":
        ctx.seat=False
    if re.search(r"(?:거기|그곳|그).{0,2}(?:주변|근처|인근|옆)",text):
        if not ctx.reference or ctx.reference not in [r["id"] for r in rows]:
            return reply(req,ctx,"anchor","어느 장소 근처를 볼까요?","Which place should I look near?")
        ctx.nearby=ctx.reference
    if len(days)>1:
        ctx.pending="ask_day"
        return reply(req,ctx,"day","어느 날부터 살펴볼까요? 기존 방문은 모두 남길게요.","Which day should we check first?")
    if verb in ("add","info"):
        ctx.inquiry=verb=="info" or intent.has(intent.ONLY,text)
    other_time=bool(old and ctx.shown and re.search(travel.TIME_AGAIN,text))
    more=other_time or old and re.search("다른제안|다음제안|다른방법|anotheroption|anotherproposal",text)
    # 비교할 때만 다음 순번을 열며 이미 본 앞 순번도 재계산 후 제안한다.
    earlier=ordinal(text) if old and not anchors and re.search("제안|아까|번으로|번째|시간|option|proposal|처음",text) else None
    if old and re.search("처음|먼저본|첫(?:시간|시각|제안)",text) and not re.search("처음부터|다시처음",text):
        earlier=1
    if earlier==len(ctx.shown)+1 and ctx.shown and re.search(r"(?:번째|번)(?:시간|시각)",text):
        earlier=None
        other_time=more=True
    recall=""
    if earlier is not None and not 1<=earlier<=len(ctx.shown):
        return reply(req,ctx,"number","아직 보지 않은 제안이에요. 다른 제안도 살펴볼까요?",
                     "We haven’t seen that option yet. Look at another one?",
                     choices=[chip(req,"다른 제안","Another option")])
    if earlier:
        recall=ctx.shown[earlier-1]
    elif more and not other_time:
        ctx.choice=min(100,ctx.choice+1)
    elif kind or verb=="add" or days and req.context.day!=req.day:
        ctx.choice=0
    if re.search("시간상관없이|아무때|아무시간|제한없이|anytime",text):
        ctx.after=ctx.before=ctx.period=""
        ctx.inferred_period=False
        ctx.meal_anchor=ctx.meal_side=""
        ctx.delay=0
        ctx.latest_end=ctx.start_minute=0
    if re.search("다른날|다음날|anotherday",text) and not days and not ctx.only_day:
        ctx.pending="ask_day"
        return reply(req,ctx,"day","어느 날을 살펴볼까요?","Which day should we check?")
    # 방문 완료와 단순한 순서 지시를 구별한다. 완료를 추측하지 않는다.
    if req.through:
        ctx.through=req.through
    elif edit.reached_visit(text,lunch=True) or edit.reached_visit(text):
        ids=lunch_ids(day) if edit.reached_visit(text,lunch=True) else referenced(day,text.split("까지")[0])
        if len(ids)!=1:
            ctx.pending="through"
            return reply(req,ctx,"through","어디까지 다녀오셨어요? 그 뒤로만 찾아볼게요.",
                         "Which visit did you finish?",choices=[chip(req,s["place"]["name_ko"],s["place"]["name_ko"],
                                                                     through=edit.place_id(s)) for s in day["stops"]])
        ctx.through=ids[0]
    if delay:
        ctx.delay=travel.duration(travel.LENGTH.match(delay[0]))
    # ‘첫 방문 뒤’는 첫 장소 조회나 제안 순번이 아니라 현재 밀도의 실제 기준 방문이다.
    if intent.AFTER_FIRST.search(text) or intent.ADD_FIRST.search(text):
        if not rows:
            return reply(req,ctx,"anchor","첫 방문이 정해지지 않았어요. 원하는 시각을 알려 주세요.","What time would work for the first visit?")
        ctx.after=ctx.before=ctx.meal_anchor=ctx.meal_side=""
        if intent.AFTER_FIRST.search(text):
            ctx.after=rows[0]["id"]
        else:
            ctx.before=rows[0]["id"]
        body=intent.AFTER_FIRST.sub("",body)
        body=intent.ADD_FIRST.sub("",body)
    problem=set_anchors(ctx,day,rows,anchors,text,delay)
    if problem:
        ctx.pending="slot"
        ctx.shown=[]
        return reply(req,ctx,"anchor",problem,"Which visit should I use as the time reference?")
    if not ctx.after and ctx.before and re.match("그다음|그뒤",text) and ctx.reference in [r["id"] for r in rows]:
        ctx.after=ctx.reference
    if "사이에" in text and len(anchors)<2:
        pair=travel.find_visits(text.split("사이에")[0],rows,day["stops"])
        if len(pair)!=2:
            return reply(req,ctx,"anchor","어떤 두 장소 사이를 볼까요?","Which two stops should it be between?")
        ctx.after,ctx.before=pair
    # '다녀오고'는 완료 기록이 아니라 방문 뒤의 추가 위치다. '다녀오고 싶어'는 순서로 단정하지 않는다.
    at_end=VISIT_DAY_END.search(text)
    if at_end:
        if not rows or anchors:
            return reply(req,ctx,"anchor","어느 방문 뒤에 추가할까요?","Which visit should it follow?")
        ctx.after=rows[-1]["id"]
        ctx.before=ctx.meal_anchor=ctx.meal_side=""
    anchor=re.search(r"(.+?)(?:다음에?|갔다가|다녀오고(?!싶)|다녀와서|이후|끝나고|뒤에?|앞에|전에|보고나서|에서나와)",body) if not anchors and not at_end else None
    if anchor and not re.search(r"뒤로밀|시간대|(?:시|분)(?:까지|전|이전)|(?:점심|아침|저녁)(?:밥|식사|먹기|시간)?(?:전|후)|다음날|전날",text):
        prefix=anchor[1]
        # 같은 동네 이름이 여러 곳에 들어가도 조사를 뺀 전체 상호가 맞으면 그 지점을 먼저 본다.
        # 현재 밀도에 빠진 원안의 상호와 같은 지명 일부를 가진 다른 방문은 대체 기준으로 쓰지 않는다.
        exact = [(len(name),edit.place_id(s)) for s in source["days"][req.day-1]["stops"]
                 if (name:=compact(s["place"]["name_ko"])) and re.search(re.escape(name)+r"(?:을|를|에|에서)?$",prefix)]
        found=[key for size,key in exact if size==max(n for n,_ in exact)] or referenced(day,prefix)
        if exact and len(found)==1 and not any(row["id"]==found[0] for row in rows):
            return reply(req,ctx,"anchor","말씀하신 기준 방문은 지금 일정 밀도에 없어요. 해당 장소가 있는 밀도에서 요청해 주세요.",
                         "That visit is missing at this itinerary density. Select a density with the visit and try again.")
        if not found:
            found=travel.find_visits(prefix,rows,day["stops"])
        if not found:
            # 두 글자 줄임말은 직접 지목을 확정하지 않고 추가 위치를 한 곳으로 좁힐 때만 쓴다.
            found=[edit.place_id(s) for s in day["stops"] if any(
                w[:2] in prefix for w in s["place"]["name_ko"].split() if len(w)>3)]
        if not found and re.search(r"(?:거기|거긴|그|곳)$",prefix):
            found=[prior or ctx.through or ctx.after] if prior or ctx.through or ctx.after else []
        if not found:
            found=[s["id"] for s in rows if s.get("label") and compact(s["label"]) in prefix]
        if len(found)==1:
            if anchor[0].endswith(("앞에","전에")):
                ctx.before=found[0]
            else:
                ctx.after=found[0]
        elif not re.search(r"다음날|다른시간|다음제안",text):
            return reply(req,ctx,"anchor","어떤 방문 기준인지 알려 주세요. 장소 이름과 앞뒤를 같이 말해 주시면 돼요.",
                         "Which stop should it come before or after?")
    time=re.search(r"(아침|오전|점심|오후|저녁|밤)(?:에|쯤|시간대|으로|만|중|$|(?=사진전|조각전|회화전|전시|그림|카페|커피|한시간|\d+분))",body)
    if time:
        ctx.period=time[1]
        ctx.inferred_period=False
    if not time and len(anchors)==1 and (not ctx.period or ctx.inferred_period):
        ctx.period={("점심","before"):"오전",("저녁","before"):"오후"}.get(anchors[0],"")
        ctx.inferred_period=bool(ctx.period)
    if not anchors and ctx.activity=="식사" and re.search("점심|저녁|아침",body) and not re.search(travel.PROTECTED,body):
        ctx.period=re.search("점심|저녁|아침",body)[0]
        ctx.inferred_period=False
    if re.search("밤늦|심야",text):
        ctx.period="밤"
        ctx.inferred_period=False
    revised=any(getattr(ctx,k)!=getattr(req.context,k) for k in (
        "day","activity","latest_end","start_minute","period","after","before","art","minutes","delay","nearby",
        "budget","require_indoor","access","free_only","restroom"))
    if revised:
        ctx.shown=[]
        ctx.choice=0
    if not ctx.activity:
        ctx.pending="kind"
        return reply(req,ctx,"kind","이동하고 머물 시간이 이어서 비면 한 곳 더 갈 수 있어요. 어디에 들르고 싶어요?",
                     "We can fit in a stop if there’s enough time to get there and stay. What kind of place?",
                     choices=[chip(req,"고깃집","BBQ"),chip(req,"카페","Café")],expression="asking")
    if ctx.access or ctx.restroom:
        needs="·".join(k for flag,k in ((ctx.access,"계단 없는 출입구·엘리베이터"),(ctx.restroom,"화장실")) if flag)
        return reply(req,ctx,"info",f"{travel.conditions(ctx)} 후보의 {needs} 여부는 확인할 수 없어요. 방문 전에 시설에 문의해야 해요.",
                     "Step-free access or restroom availability is unverified. Please check with the venue.")
    # ‘30분 지나서’는 체류 30분과 다르다. 늦춰진 시각으로도 양쪽 이동과 완충을 266에서 다시 검산한다.
    limits=ctx
    if ctx.delay:
        ends=[edit.modes.interval(v)[1] for v in rows if v["id"]==ctx.after]
        if len(ends)!=1 or ends[0] is None:
            return reply(req,ctx,"anchor",f"어느 방문이 끝난 뒤 {ctx.delay}분일까요?","After which visit?")
        start=ends[0]+ctx.delay
        if ctx.start_minute and ctx.start_minute!=start:
            return reply(req,ctx,"anchor","두 시작 시각이 달라요. 어느 시각을 지킬까요?","Which start time should I use?")
        limits=ctx.model_copy(update={"start_minute":start})
    if not revised and old and not more and not earlier and not kind and req.context.offer:
        recall=req.context.offer
    closer=old and re.search("더가까|가까운데|closer",text)
    work=req.model_copy(update={"through":ctx.through,"text":(ctx.request or ctx.activity)+(text if closer else ""), "context":limits})
    # 이전부터 표시하던 ‘오후/오전’ 추정과 사용자가 직접 한정한 시간대를 구별한다.
    # 식사 직전의 실제 구간 끝은 18시/12시가 아니라 그날의 식사 시작 시각이다.
    result=insert.add(work,source,course,progress,ctx.activity,after=ctx.after,before=ctx.before,
                      period="" if ctx.meal_side=="before" and ctx.before and ctx.inferred_period else ctx.period,
                      choice=ctx.choice,recall=recall,other_time=other_time)
    if isinstance(result,dict):
        # 이미 하루 전체를 계산했으면 ‘다른 시간’으로 같은 실패를 반복시키지 않는다.
        ctx.pending="retry_add" if result.get("retry") else "change_kind" if result["ask"]=="shortage" else "slot"
        choices=[]
        if result["ask"]=="time" and not (ctx.after or ctx.before or ctx.period or ctx.nearby):
            many=len(course["days"])>1 and not ctx.only_day
            ctx.pending="ask_day" if many else "change_kind"
            question=pick(req, "다른 날도 살펴볼까요?" if many else "다른 종류의 장소를 볼까요?",
                          "Check another day?" if many else "Try another kind of stop?")
            result["message"]=result["message"].rsplit(". ",1)[0]+". "+question
        if ctx.period or ctx.after or ctx.before:
            choices.append(chip(req,"시간 상관없이","Any time"))
        if len(course["days"])>1 and not ctx.only_day and not ctx.nearby:
            choices.append(chip(req,"다른 날","Another day"))
        # 날짜·시각·체류 요청은 각각 한 번만 읽어주고, 검산에서 실제로 나온 제한을 설명한다.
        if result["ask"] in ("shortage","time","scope") and (
                ctx.minutes or ctx.latest_end or limits.start_minute or ctx.budget or ctx.require_indoor or
                ctx.activity in ("전시","와인바","주점","쇼핑","수영","디저트","체험")):
            labels=[travel.conditions(ctx)]
            if limits.start_minute:
                labels.append(f"{edit.modes.clock(limits.start_minute)} 시작")
            if ctx.latest_end:
                labels.append(f"{edit.modes.clock(ctx.latest_end)}까지 종료")
            condition=" ".join(filter(None,labels))
            limit=re.search(r"최소 (\d+)분 부족",result["message"])
            if req.lang=="ko":
                reason=(f"연속 시간이 최소 {limit[1]}분 부족해요." if limit else
                        "요청한 체류시간을 확인하기 어려워요." if "머물 수 있는 근거" in result["message"] else
                        "정해진 시각에 이동과 체류를 맞추기 어려워요." if limits.start_minute else
                        "기존 일정 사이에 연속 시간이 없어요." if "연속 시간이 없어요" in result["message"] else
                        "영업시간과 이동시간을 맞추기 어려워요." if "영업시간" in result["message"] else
                        "맞는 곳을 확인하지 못했어요.")
                result["message"]=f"{condition} 조건으로는 {reason} 기존 일정은 그대로예요."
        if req.lang=="ko" and result.get("estimate"):
            e=result["estimate"]
            wait=f", 대기 {e['wait']}분" if e["wait"] else ""
            result["message"]=(f"{e['begin']}~{e['end']} 사이에 앞뒤 이동 {e['incoming']}분·{e['outgoing']}분, "
                               f"여유 {e['buffer']}분{wait}, 체류 {e['stay']}분을 합하면 최소 약 {e['total']}분이에요. "
                               f"{ctx.activity}에서 {e['stay']}분만 머물 수 있는지는 확인되지 않아요.")
        if req.lang=="ko" and ctx.nearby:
            name=next((s["place"]["name_ko"] for s in day["stops"] if edit.place_id(s)==ctx.nearby),"")
            if name:
                result["message"]=name+" 근처를 봤어요. "+result["message"]
        if ctx.seat:
            result["message"]+=pick(req," 지금 빈 좌석이 있는지도 확인하기 어려워요."," Current seating is unverified.")
        if req.lang=="ko" and preview:
            result["message"]="저장하지 않았어요. 지금 조건에 맞는 제안이 없어요."
        elif req.lang=="ko" and req.context.offer and revised:
            result["message"]="조건이 달라져 이전 제안은 거뒀어요. "+result["message"]
        if ctx.avoid_meat and ctx.activity in insert.MEALS:
            result["message"]=pick(req,f"{ctx.activity} 후보가 육류를 쓰지 않는 곳인지 확인하기 어려워요. 일정은 그대로 둘게요.","I can’t verify meat-free preparation, so your trip stays unchanged.")
        if more and ctx.shown:
            ctx.choice=req.context.choice
        if at_end:
            result["message"]=pick(req,f"{req.day}일차 마지막 방문 뒤를 확인했어요. ",
                                   f"I checked after the last visit on day {req.day}. ")+result["message"]
        result.update(context=ctx.model_dump(),choices=choices,expression="asking")
        return result
    candidate,view=result
    if not insert.preserves(course,view):
        return reply(req,ctx,"conflict","기존 방문을 지킬 수 없어 제안을 멈췄어요. 다른 시간대를 볼까요?",
                     "The original visits wouldn’t be preserved. Try another time?")
    key=view.pop("proposal_ref")
    if key not in ctx.shown:
        ctx.shown=(ctx.shown+[key])[-101:]
    ctx.choice=view.get("selection",ctx.choice)
    if ctx.inquiry:
        return reply(req,ctx,"info",f"{view['when']}에 {view['after']}에 들를 수 있어요. 지금은 가능 여부만 확인했어요.",
                     view["message"])
    view["choices"]=[]
    if view.get("has_next") and view.get("selection",ctx.choice)<100:
        view["choices"].append(chip(req,"다른 제안","Another option"))
    if ctx.choice:
        view["choices"].append(chip(req,"첫 번째 제안","First proposal"))
    ctx.pending="add_offer"
    ctx.offer=key
    view["position"]=ctx.shown.index(key)+1
    view["message"]=travel.add_message(req,ctx,view,text)
    if preview:
        view["message"]=pick(req,f"저장하지 않고 {view['when']} {view['after']} 제안만 보여 드릴게요.","Here’s the proposal. Nothing was saved.")
    if ctx.seat:
        view["message"]+=pick(req," 빈 좌석은 확인되지 않아요."," Seating is unverified.")
    if ctx.activity=="고깃집":
        view["evidence"]=pick(req,"공개된 구이 메뉴를 참고했어요. 당일 판매·영업은 확인이 필요해요.",
                             "Based on a published grilled meat menu. Check today’s hours and menu.")
    return proposal(req,ctx,(candidate,view))


def meal_turn(req,ctx,source,course,progress,text,kind):
    from . import _266_add_visit as insert
    day=course["days"][req.day-1]
    ctx.topic="visit"
    # "추가 대신 A를 B로"의 '대신'은 장소가 아니라 동작을 정정한다.
    target_text=re.split("추가(?:하(?:는|기))?(?:대신|말고)|추가가아니라",text)[-1]
    names=referenced(day,re.split("대신|말고|빼고|으로바꿔",target_text)[0])
    if "저녁" in text:
        names=[r["id"] for r in edit.visits(day) if "저녁" in r["label"]]
    if req.target:
        names=[req.target]
    if len(names)!=1:
        ctx.pending="destination"
        ctx.request=req.text
        return reply(req,ctx,"target","어느 한 곳을 바꿀까요? 다른 방문은 그대로 둘게요.",
                     "Which visit should we replace?",choices=targets(req,day,course,progress))
    ctx.target=names[0]
    if ctx.dinner and any(r["id"]==ctx.target and "저녁" in r["label"] for r in edit.visits(day)):
        return reply(req,ctx,"protected","저녁은 그대로 둘게요. 다른 장소를 골라 주세요.","Dinner is protected.")
    result=insert.replace(req.model_copy(update={"through":ctx.through}),source,course,progress,kind,ctx.target)
    if isinstance(result,dict):
        return {**result,"context":ctx.model_dump()}
    return proposal(req,ctx,result)


def route(req,source,course,progress):
    ctx=req.context.model_copy(deep=True)
    text=travel.corrected(compact(req.text))
    result=_answer(req,ctx,source,course,progress,text)
    view=result if isinstance(result,dict) else result[1]
    # 새 제안이 기존 보호 방문을 삭제하거나 시각을 바꾸면 버튼을 발급하기 전에 중단한다.
    if not isinstance(result,dict) and ctx.access and view.get("action")!="remove":
        return reply(req,ctx,"info","계단 없는 동선과 무단차 출입을 확인할 수 없어 변경하지 않았어요.",
                     "I couldn’t verify step-free access, so nothing changed.")
    if not isinstance(result,dict) and ctx.protected:
        def protected_visits(plan):
            return [(day.get("date"),v["id"],v.get("from"),v.get("to"))
                    for day in plan["days"] for v in edit.visits(day) if v["id"] in ctx.protected]
        if protected_visits(course)!=protected_visits(view["course"]):
            return reply(req,ctx,"protected","지켜 달라고 하신 방문과 시각을 그대로 둘게요.","I’ll preserve your protected visits.")
    if view.get("interval") and req.lang=="ko" and not re.search(travel.PREVIEW,text):
        slot=view["interval"]
        if None not in (slot["incoming"],slot["outgoing"]):
            view["message"]+=f" 앞뒤 이동은 약 {slot['incoming']}분과 {slot['outgoing']}분, 이동 여유는 {slot['buffer']}분이에요."
    if ctx.no_questions and "ask" in view and "?" in view["message"]:
        view["choices"]=[]
        view["message"]=view["message"].rsplit(". ",1)[0]+"." if ". " in view["message"] else pick(req,
            "지금 정보만으로는 변경 범위를 확인하기 어려워요.","I can’t verify the change with the current details.")
        view["expression"]="listening"
    view.setdefault("expression","asking" if "?" in view["message"] else "chat" if view.get("ask") in ("info","photo") else "listening")
    return result


def follow_up(req,ctx,source,course,progress,text,days,yes):
    """현재 조건과 방문의 관계가 명확한 경우만 처리하고 일반 동작은 기존 경로로 보낸다."""
    day=course["days"][req.day-1]
    # [PnJ 적용] 조회·보류·고정은 편집 요청과 별개다. 진행을 추측하지 않고 문맥만 갱신한다.
    rows=edit.visits(day)
    prior_add=ctx.topic=="add" and bool(ctx.activity)
    anchors,body=intent.relative_stops(text)
    activity=intent.kind_of(body)
    change=re.search("추가|넣|들르|바꿔|바꿀|바꾸고|대신|교체|빼줘|빼자|제외해|삭제|건너뛰|하나더|보태",text)
    if re.search("못가면|못간다면|닫으면|휴무면|만약",text) and re.search("바꿀|교체할|대신",text):
        return reply(req,ctx,"clarify","혹시 못 가는 경우를 말씀하셨군요. 기존 방문은 두고 대안만 알아볼까요?",
                     "I’ll keep the current stop. Would you like to check alternatives?")
    if prior_add and anchors and re.search(r"(?:넣|추가하|들르)(?:지|지는|진)(?:마|말|않)",text):
        ctx.offer=ctx.pending=""
        ctx.shown=[]
        # 식사의 한쪽 구간 전체를 제외하면 반대편 구간만 검산한다. ‘직후’처럼 일부만 제외하면 다시 묻는다.
        boundary=intent.ANCHOR.match(text)
        if (len(anchors)==1 and boundary and anchors[0][0] in ("아침","점심","저녁","식사")
                and "직" not in boundary["side"] and re.fullmatch(
                    r"(?:에|엔|에는|는|은|로)?(?:넣|추가하|들르)(?:지|지는|진)(?:마|말아|말아줘|마세요|말아주세요)",body)):
            return extra_turn(req,ctx,source,course,progress,text,"","unknown",days,exclude_side=True)
        return reply(req,ctx,"clarify",f"{ctx.activity} 제안은 잠시 보류했어요. 어느 시간대에만 들를까요?",
                     "I’ve paused the proposal. Which time window should I use?")
    if not change and re.search(r"아직남(?:았어|았어요|아있어|아있어요|았습니다)$",text):
        named=travel.find_visits(text,rows,day["stops"])
        if len(named)==1:
            ctx.reference=named[0]
            ctx.last_query=""
            name=next(s["place"]["name_ko"] for s in day["stops"] if edit.place_id(s)==ctx.reference)
            return reply(req,ctx,"info",f"{name} 방문은 아직 남아 있군요. 완료로 표시하지 않을게요.",
                         "That visit is still ahead. I won’t mark it complete.")
    # 식사 순번은 그날의 끼니 중에서만 센다. 다른 날까지 완료한 것으로 확대하지 않는다.
    if not change and len(days)<=1 and re.fullmatch(
            r"(?:"+travel.DATE+r"(?:에|의|엔)?)?"+travel.NUMBER+r"(?:로)?(?:(?:가|들르|방문하)기로한)?(?:식당|식사|밥집)"
            r"(?:은|는|에|도|을|를)?(?:이미|벌써)?(?:다녀왔|방문했|마쳤|끝냈)(?:어|어요|습니다)",text):
        n=ordinal(text)
        meals=travel.meal_rows(day,rows)
        if not n or n>len(meals):
            return reply(req,ctx,"clarify","해당 순서의 식사를 찾지 못했어요. 어느 곳을 다녀오셨나요?",
                         "Which restaurant did you visit?")
        key=meals[n-1]["id"]
        ctx.reference,ctx.last_query=key,"meal"
        ctx.protected=list(dict.fromkeys(ctx.protected+[key]))
        name=next(s["place"]["name_ko"] for s in day["stops"] if edit.place_id(s)==key)
        return reply(req,ctx,"info",f"{ctx.day}일차 식사 장소인 {name}에 다녀오셨군요. 그 방문은 그대로 둘게요.",
                     f"You’ve visited {name}. I’ll keep that stop.")
    if not change and re.search(travel.NOT_VISITED,text):
        if ctx.through and ctx.through==ctx.reference:
            ctx.through=""
        return reply(req,ctx,"info","아직 방문 전이시군요. 완료로 표시하지 않을게요.","I won’t mark that stop as visited.")
    if not change and re.search(travel.PREVIEW,text) and not anchors and not activity:
        if prior_add and ctx.offer:
            return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
        return reply(req,ctx,"info","저장하지 않았어요. 지금 조건에 맞는 제안이 없어요.","No changes saved. There’s no current proposal.")
    if prior_add and ctx.meal_anchor and ctx.meal_side and not getattr(ctx,ctx.meal_side) and yes:
        return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
    protected=re.search(travel.PROTECTED,text)
    meal=re.search("식사|식당|밥집|밥먹|점심|저녁|아침",text)
    # ‘다른 곳은 남겨 두고 카페도’에서 보호하는 방문과 새 희망을 따로 읽는다.
    if protected and activity and not anchors and not re.search(
            r"대신|교체|바꿔|빼줘|아니라|하지마|넣지|추가말고|없어도|취소|제외해|싫|원하지",text):
        requests=re.search(r"(?:"+intent.TYPES[activity]+r")(?:로|으로|도|에|를|을)?.{0,4}(?:알아|마실|마시|먹고싶|가고싶|갈래|갈까|찾아|추가|넣)",text)
        if requests and (prior_add or ctx.topic=="visit"):
            return extra_turn(req,ctx,source,course,progress,text,activity,"add",days)
    if not change and not activity and not meal and not anchors and not re.search(
            "주소|길|호텔|숙소|시간|이동|영업|가고싶|추가|추천|예약|바꾸|들르|보여준|부터|하룻밤|얼마|요금|가격|비용|다른일정|다음에|약속|시엔|시까지",text):
        # 시간대 질문은 그때 시작하는 방문만 안내하고, 일정을 바꾸거나 실제 운영을 보장하지 않는다.
        period=re.search(r"(오전|오후|밤|야간|심야)(?:에|은|이|엔|일정|코스|기간|에는)?",text)
        if period and re.search("어디|일정|코스|어느|가기로|뭐하|알려|보여",text):
            from ._266_add_visit import PERIODS
            low,high=PERIODS.get(period[1],PERIODS["밤"])
            named={s["place"]["id"]:s["place"]["name_ko"] for s in day["stops"]}
            selected=[r for r in rows if r.get("from") and low<=edit.modes.interval(r)[0]<high and r["id"] in named]
            if len(selected)==1:
                ctx.reference=selected[0]["id"]
                ctx.last_query="time"
            listing=", ".join(r["from"]+" "+named[r["id"]] for r in selected)
            if listing:
                return reply(req,ctx,"info",f"{ctx.day}일차 {period[1]}에는 {listing} 방문이 예정돼 있어요.",
                             "Scheduled visits: "+listing,expression="guide")
            return reply(req,ctx,"info","그 시간대에 시작하는 방문은 없어요.","No visits start in this time window.")
    # 보존과 추가를 함께 요청했다면 기존 방문은 266이 검사하고 새 활동은 그대로 검토한다.
    if not meal and not change and not anchors and not re.search(intent.INSERT+"|근처|숙소|숙박|호텔|대체|바꾸|빼야",text) and (
            protected or intent.veto_removal(text)):
        protected_ids=referenced(day,text) or travel.find_visits(text,rows,day["stops"])
        if not protected_ids and re.search("거기|거긴|그곳|그방문",text) and ctx.target:
            protected_ids=[ctx.target]
        if len(protected_ids)==1:
            key=protected_ids[0]
            name=next((s["place"]["name_ko"] for s in day["stops"] if edit.place_id(s)==key),None)
            if name:
                ctx.protected=list(dict.fromkeys(ctx.protected+[key]))
                if prior_add and ctx.offer:
                    return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
                if not prior_add:
                    ctx.topic=ctx.pending=ctx.target=ctx.request=""
                return reply(req,ctx,"hold",f"{name} 방문은 지킬게요."+(
                    f" {ctx.activity} 추가 조건도 그대로예요." if prior_add else ""),"I’ll keep that visit.")
    if protected and meal and not re.search("호텔|숙소|시간대|전조건|대신|지키지",text):
        label=next((x for x in ("점심","저녁","아침") if x in text),"식사")
        ids=[r["id"] for r in travel.meal_rows(day,rows,label)]
        ctx.protected=list(dict.fromkeys(ctx.protected+ids))
    if not change and not anchors and not re.search("사진|숙소|호텔|체크인|다녀|예정|마쳤|끝났|먹었|먹은|어디부터|첫장소|영업|주소|다음에|그다음|하고가는곳",text):
        if meal and activity in ("","식사") and not re.search("가능|가고싶|먹고싶|추천|찾아|시간있|몇분|여유|틈|걸려",text):
            if protected and not prior_add and not (ctx.topic=="visit" and ctx.request):
                return reply(req,ctx,"hold",*travel.meal_summary(ctx,day,rows,text,True))
            meal_correction=req.context.last_query=="meal" and (days or re.search("얘기|말한|말이|아니라|말고|정정",text))
            if not protected and (meal_correction or re.search(r"확인|뭐야|어디|언제|어느|알려|보여|어떻게|뭐먹|정해|있어|있니|(?:점심|아침|저녁|식사|식당)(?:은|는|요|은요|는요)$",text)):
                return reply(req,ctx,"info",*travel.meal_summary(ctx,day,rows,text),expression="guide")
    if re.search(travel.STAIRS+"|"+travel.WALK_OK,text) and (ctx.access or re.search(travel.STAIRS,text)):
        if prior_add and (not activity or activity==ctx.activity):
            return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
        if not activity:
            if ctx.walking_ok:
                return reply(req,ctx,"hold","걷기는 괜찮으시군요. 계단을 피하는 조건은 유지할게요.",
                             "Walking is fine. I’ll keep the step-free requirement.")
            who="동행하시는 분을 위해 " if ctx.companion else ""
            return reply(req,ctx,"hold",who+"계단은 피할게요. 무단차 출입 여부는 따로 확인해야 해요.",
                         "I’ll keep the step-free requirement. Access needs checking.")
    if ctx.access and activity and not re.search("대신|교체|빼|제외|취소|삭제|아니|하지마|바꾸지",text):
        return extra_turn(req,ctx,source,course,progress,text,activity,"add",days)
    if not change and re.search("쉴|쉬고|쉬어|휴식|앉|의자|좌석",text) and not re.search("숙소|호텔|빼|말고|없애|건드리지|그대로",text):
        if re.search("앉|의자|좌석",text):
            ctx.seat=True
            if re.search(r"들어가|안에|실내",text):
                ctx.require_indoor=True
        if activity=="카페":
            return extra_turn(req,ctx,source,course,progress,text,activity,"add",days)
        if ctx.require_indoor:
            ctx.topic,ctx.pending="rest","destination"
            if ctx.seat:
                return reply(req,ctx,"destination","실내에서 앉아 쉴 곳을 원하시는군요. 빈 좌석은 확인할 수 없지만 카페를 찾아볼까요?",
                             "Look for an indoor café? Seating is unverified.",
                             choices=[chip(req,"실내 카페 추가","Add an indoor café")],expression="asking")
            return reply(req,ctx,"destination","일행과 실내에서 쉬고 싶으시군요. 카페를 찾아볼까요?" if ctx.companion else
                         "실내에서 쉬어 갈 카페를 찾아볼까요?","Look for a café indoors?",
                         choices=[chip(req,"실내 카페 추가","Add an indoor café")],expression="asking")
    if anchors and (activity or prior_add) and not re.search("대신|교체|빼줘|삭제|바꾸지|여기서취소|추가하지|다녀왔|숙소|호텔|클럽|공연|조건.{0,5}(?:빼|뺄|풀|취소|해제)",text):
        if prior_add or re.search(intent.INSERT+"|갈틈|갈수|갈래|볼래|가고싶|해볼까|여유|가능|시간있",body):
            # ‘식사 뒤로 옮겨’에서 활동은 생략됐다. ‘점심도 넣어’는 그대로 활동으로 분류한다.
            return extra_turn(req,ctx,source,course,progress,text,activity,"add" if activity else "unknown",days)
    if prior_add:
        if ctx.activity=="전시" and re.search("조각|사진전|회화|그림|유화|수채화",text) and not re.search(
                "빼줘|삭제|제외|취소|하지마|어디|주소|영업",text):
            return extra_turn(req,ctx,source,course,progress,text,"전시","unknown",days)
        if not change and not activity and re.search("아까대로|아까처럼|이전대로|전과같|그대로",text) and re.search("시간|예산|금액|요금",text) and not meal:
            if not re.search(r"\d+|[한두세]시간|[천만]원",text):
                if ctx.offer:
                    return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
                unset=" 예산은 아직 정하지 않으셨어요." if "예산" in text and not ctx.budget and not ctx.free_only else ""
                return reply(req,ctx,"info",travel.conditions(ctx)+" 조건을 유지할게요."+unset,
                             "I’ll keep your current requirements.")
        if protected and not change and not meal and re.search("기존|모두|원래|전부|방문",text):
            if ctx.offer:
                return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
            return reply(req,ctx,"hold",f"기존 방문은 지킬게요. {ctx.activity} 추가만 살펴볼게요.","I’ll keep your original visits.")


def _answer(req,ctx,source,course,progress,text):
    if req.hotel_id or req.stay_night or req.stay_id:
        # 번호·카드에 연결된 요청은 버튼의 표시 문구를 자연어로 다시 해석하지 않는다.
        return hotel_turn(req,ctx,source,course,progress,text,day_numbers(text,len(course["days"])),None)
    quick=travel.outward(text,req.text)
    if quick:
        return reply(req,ctx,"chat",*quick[:2],expression=quick[2])
    cancel=re.search(r"(?:제안|변경안|수정안|그안|이번안)(?:은|을|만|도)?.{0,10}(?:취소|철회|거절|접어|거둬|닫|없애)|^(?:아니|아냐|그럼)?취소할게$",text)
    if cancel and re.search(r"취소(?:하)?(?:지|진|할생각|할마음)(?:는|이|은)?(?:말|마|않|없)",text):
        cancel=None
    if not text or cancel or re.search(r"원래대로|예전대로|원래계획을따|원안대로|지금코스대로|관두자|그만두자|원안유지|기존일정유지|그냥놔두자|없던(?:일|걸|거)로|^취소$|^취소해줘$|^아니(?:야)?그냥(?:물어본|궁금한)(?:거야|거예요)$|^아니(?:야)?그만$|^아냐$|그만할|하지말자|이대로둘|keeporiginal|cancelproposal|nevermind",text):
        # 제안 취소는 이미 알려 준 예약·진행·저녁 보호를 해제하지 않는다.
        ctx.topic = "stay" if ctx.hotel_ids else ""
        ctx.pending = ctx.selected = ctx.request = ctx.target = ""
        ctx.all_nights = False
        ctx.focus_kind=""
        ctx.shown=[]
        ctx.art=ctx.period=ctx.activity=""
        ctx.minutes=ctx.choice=ctx.budget=ctx.latest_end=ctx.start_minute=0
        ctx.before=ctx.after=ctx.reference=ctx.last_query=""
        ctx.meal_anchor=ctx.meal_side=ctx.nearby=ctx.offer=""
        ctx.inferred_period=False
        ctx.delay=0
        ctx.seat=False
        ctx.asked_meal=ctx.require_indoor=ctx.free_only=False
        ctx.no_questions=ctx.only_day=False
        visit_target.forget(ctx)
        return reply(req,ctx,"cancel","제안을 거뒀어요. 원래 여행은 그대로예요.",
                     "Proposal dismissed. Your trip is unchanged.")
    travel.preferences(ctx,text)
    if re.search(r"(?:"+travel.COMPANION+r").{0,12}(?:힘들|피곤|지치|지쳤|기운이없|아프|다리아파)",text) and not re.search(travel.ACT+"|(?<!누)나는|저는|나도|저도|계단|단차|휠체어",text):
        return reply(req,ctx,"info","같이 가는 분이 힘드신가 봐요. 모두 쉬어 갈 곳을 찾아볼까요?",
                     "Would a break together help your companion?",expression="empathyA")
    if re.search(r"(?:일행|친구|동행|언니|동생|다른사람).{0,30}(?:나는|난|저는|내가|전).{0,16}(?:안마셔|안마실|안먹|음주안|마시기싫|싫어|안할래|별로|안가|안갈|원치않)",text):
        if re.search("술|맥주|와인|음주|마셔|마실",text):
            ctx.avoid_alcohol=True
            return reply(req,ctx,"hold","술은 원하지 않으시는군요. 일행의 희망과 따로 볼게요.","I’ll respect your choice not to drink.")
        return reply(req,ctx,"hold","일행의 희망만으로 일정을 바꾸지 않을게요.","I’ll leave your plans as they are.")
    # 재조회 대상이 없거나 불분명할 때 ‘그 조건’으로 임의 수정하지 않는다.
    if ctx.topic=="add" and ctx.activity and re.fullmatch(r"(?:그|같은|방금말한)조건(?:으로|대로)(?:만|다시|봐줘|알려줘|찾아줘|해줘|요)*",text):
        if ctx.pending=="change_kind" and not re.search("다시|찾아|봐줘",text):
            return reply(req,ctx,"info","네, 말씀하신 조건을 유지할게요. 지금은 추가할 곳이 없어요.",
                         "I’ll keep those requirements. There isn’t a match to add yet.",expression="listening")
        return extra_turn(req.model_copy(update={"day":ctx.day or req.day}),ctx,source,course,progress,text,"","info",[])
    if (re.search(travel.ASK_ONLY,text) or re.fullmatch(r"(?:방금|아까|지금)(?:말한|얘기한|얘기했던)(?:그대로|대로|거야|조건그대로)(?:야|예요|지|요)?", text)) and not re.search(travel.ACT,text):
        if ctx.topic=="add" and ctx.activity:
            if (ctx.day or req.day)<=len(course["days"]):
                return extra_turn(req.model_copy(update={"day":ctx.day or req.day}),ctx,source,course,progress,text,"","info",[])
        return reply(req,ctx,"info","말씀하신 범위만 볼게요. 지금은 확정할 변경이 없어요." if not req.context.no_questions else
                     "네, 더 묻지 않을게요. 원래 일정은 그대로예요.","I’ll keep your itinerary as it is.")
    days=list(dict.fromkeys(day_numbers(text,len(course["days"]))+travel.weekdays(text,course["days"])))
    if len(days)>1 and intent.operation(text)[0] in ("add","info"):
        keep_days = _keep_days(text,course)
        mutable = [i for i in days if i not in keep_days]
        if keep_days and len(mutable)==1:
            ctx.only_day=True
            days=mutable
    if (marker:=VISIT_DAY_END.search(text)) and intent.operation(text)[0]=="add":
        chosen=append_day(text,marker,course,days)
        if not chosen:
            return reply(req,ctx,"day","말씀하신 장소와 날짜를 한 날로 좁히기 어려워요. 며칠째 마지막에 추가할까요?",
                         "Which day should I check for a stop after the last visit?")
        days=[chosen]
    # 명시 일차 뒤의 정정은 그 일차를 기준으로 한다. ‘다음날인 수요일’의 수요일을 또 하루 밀지 않는다.
    relative=re.search("전날|하루전|하루뒤|다음날|이튿날",text)
    if relative and not re.search("새벽|자정|심야|재입실|체크인|출입",text) and (
            not days or len(days)==1 and days[0] and re.search(travel.DATE+r".{0,4}(?:말고|아니라|아니고).{0,3}$",text[:relative.start()])):
        base=days[0] if days else ctx.day or req.day
        days=[base+(-1 if relative[0] in ("전날","하루전") else 1)]
    if not days and re.search("내일|모레",text):
        # 현재 보고 있는 탭의 일차는 오늘 날짜가 아니다. 266과 같은 서울 시계로 대조한다.
        from . import _266_add_visit as insert
        today=insert.datetime.now(insert.timezone(insert.timedelta(hours=9))).date()
        wanted=(today+insert.timedelta(days=2 if "모레" in text else 1)).isoformat()
        days=[i for i,d in enumerate(course["days"],1) if d.get("date")==wanted]
        if len(days)!=1:
            return reply(req,ctx,"day",f"여행 기간에 {wanted} 날짜가 없어요. 며칠째를 볼까요?","Which day of the trip?")
    # 새로 묵을 곳은 일반 방문 한 곳을 더 넣는 것과 다르다. 기존 숙박 교체나 연장으로 바꾸지 않는다.
    if (re.search(travel.HOTEL,text) and re.search(r"추가|넣어|추가해|add(?:a|another)?hotel",text)
            and not re.search("사진|추가비용|비용추가|이미지|편의점|근처에|앞에|옆에|가기전|숙소로돌아",text)
            and not intent.kind_of(text) and not re.search(intent.NO_ADD,text)):
        night = _nights(text,course,days)
        if not night:
            candidates = [d for d in source["days"][:-1] if not hotels._stay(d)]
            if len(candidates)==1:
                night = [candidates[0]["day_index"]]
        if len(night)!=1 or night[0] in [d["day_index"] for d in source["days"] if hotels._stay(d)]:
            return reply(req,ctx,"stay_add","기존 숙소를 그대로 뒀어요. 아직 숙소가 없는 밤을 알려 주세요.",
                         "I kept the current stay. Which unassigned night do you mean?")
        return _stay_target(req,ctx,source,text,night)
    if ctx.topic=="stay" and re.fullmatch(r"(?:한번더|조금더|더|검색|범위|거리를?)*(?:넓혀|넓히기|확대)(?:줘|봐|해줘)?",text):
        return hotel_turn(req,ctx,source,course,progress,text,days,None)
    # [PnJ 적용] 사용자가 지정한 날과 화면의 일차는 다르다. 제외 대상부터 원안 전체에서 확인한다.
    target = visit_target.resolve(req,ctx,source,course,progress,text,days)
    if target is not None:
        return target
    visit_target.forget(ctx)
    index=days[0] if days else ctx.day or req.day
    if index not in range(1,len(course["days"])+1):
        weekday=re.search("[월화수목금토일]요일",text)
        reason=f"{weekday[0]}은 여행 기간에 없어요." if weekday else f"이 여행은 {len(course['days'])}일이에요."
        return reply(req,ctx,"day",f"{reason} {ctx.activity} 일정은 어느 날을 볼까요?",
                     f"This trip has {len(course['days'])} days. Which day do you mean?")
    if ctx.day!=index:
        ctx.target=ctx.after=ctx.before=""
        ctx.nearby=ctx.offer=""
        ctx.reference=ctx.last_query=""
    elif ctx.last_query=="address" and not re.search("거기|거긴|그곳|그장소|그지점|그다음|그담|아직|그근처|그주변",text):
        ctx.reference=ctx.last_query=""
    req=req.model_copy(update={"day":index})
    ctx.day=index
    keep=bool(re.search("저녁.{0,10}("+travel.PROTECTED+"|늦추면안|늦어지면안|안돼)|keep.{0,8}dinner|dinnerunchanged",text))
    ctx.dinner |= keep
    yes=bool(re.fullmatch("응+|네+|그래|그래줘|좋아|그렇게해줘|맞아|해줘|예|좋아요|yes|ok(ay)?|sure|please",text))
    if ctx.only_day and re.search(travel.NO_OTHER_DAY,text):
        if ctx.topic=="add" and ctx.activity and (ctx.offer or ctx.after or ctx.before):
            updated=extra_turn(req,ctx,source,course,progress,"","","unknown",days)
            view=updated if isinstance(updated,dict) else updated[1]
            if view.get("estimate") and req.lang=="ko":
                view["message"]=f"{index}일차 {ctx.activity} {ctx.minutes}분 조건을 유지할게요. 다른 날로 옮기지 않았어요."
            else:
                view["message"]=pick(req,f"{index}일차 안에서만 볼게요. ","Only that day. ")+view["message"]
            return updated
        return reply(req,ctx,"hold",f"{ctx.day}일차 안에서만 볼게요. 기존 방문은 모두 남겨둘게요.",
                     "I’ll only consider this day and keep every visit.")
    day=course["days"][index-1]
    if re.search(r"(?:육류|고기).{0,6}(?:안돼|안먹|못먹|제외|싫)",text):
        ctx.avoid_meat=True
        ctx.offer=""
        ctx.shown=[]
        if ctx.pending=="add_offer":
            ctx.pending="change_kind"
        return reply(req,ctx,"hold","육류는 피할게요. 메뉴만으로 재료가 불확실한 곳은 제안하지 않을게요.",
                     "I’ll avoid meat and unverified ingredients.")
    if not req.target and not req.hotel_id and not req.through:
        if intent.AFTER_FIRST.search(text) or intent.ADD_FIRST.search(text):
            op,kind=intent.operation(text)
            if op in ("add","info") and kind:
                return extra_turn(req,ctx,source,course,progress,text,kind,op,days)
        answer=follow_up(req,ctx,source,course,progress,text,days,yes)
        if answer is not None:
            return answer
        rows=edit.visits(day)
        # 취소 수수료와 예약 약관은 일정의 ‘첫 장소’나 취소 실행으로 해석하지 않는다.
        if re.search(r"(?:취소|환불)(?:조건|규정|방법|수수료|약관)",text):
            status=travel.info_on_day(text,day,ctx)
        else:
            status=travel.schedule_read(ctx,text,day,rows) or travel.info_on_day(text,day,ctx)
        if status:
            return reply(req,ctx,"info",*status[:2],expression=status[2])
        if not re.search(travel.ACT,text):
            if re.search("점심|식사",text):
                ctx.asked_meal=True
            if re.search(r"(?:만약|예정|다면|더라면|가정|일경우|치면|갈지.{0,6}몰라|안갔|못갔|(?:먹은|갔던|다녀온)건아니)",text):
                return reply(req,ctx,"info","가정하신 상황이니까 완료 기록은 남기지 않을게요." if re.search("다면|만약|치면|가정",text) else "아직 다녀온 곳으로 표시하지 않을게요.","I won’t count that visit as complete.")
            through=travel.through_visit(text,edit.visits(day),day["stops"])
            if not through and re.search(r"다녀왔어|다녀왔습니다|방문했어|보고왔어|먹고왔어",text) and not re.search("조건|만약|못|아니|아냐|않|아직",text):
                named=referenced(day,text)
                if len(named)==1:
                    through=named[0]
            if ctx.reference and ctx.last_query=="next" and re.search("다먹었|다녀왔|마쳤|끝났",text) and ctx.reference in [s["id"] for s in edit.visits(day)]:
                through=ctx.reference
            if not through and ctx.asked_meal and re.search("다먹었|먹고나왔|식사도?마쳤|식사끝났",text) and len(lunch_ids(day))==1:
                through=lunch_ids(day)[0]
            if through:
                ctx.asked_meal=False
                ctx.through=through
                return reply(req,ctx,"info","다녀온 곳은 남기고 그 뒤부터 살펴볼게요.","I’ll look only after the visit you finished.")
            if re.search("함께볼|꼭볼|함께갈|같이갈|다두자|꼭갈거|꼭가기로|가야될것|가야할것|예전대로|원래대로|갈거야|남겨둘|건들지|건드리지",text) and not re.search(intent.INSERT,text):
                return reply(req,ctx,"hold","그 방문도 그대로 둘게요.","I’ll keep that visit.")
            if re.search("실내(?:로)?만|실내위주",text) and not intent.kind_of(text) and ctx.topic!="add":
                return reply(req,ctx,"clarify","실내로 확인된 곳만 볼게요. 어떤 활동을 할까요?","I’ll check indoor venues only. What activity?")
    if not re.search(travel.ACT+"|카페|커피|실내|전시|추천|식당|산책", text) and not req.through and not req.target:
        if re.search(r"(?:점심|방문|까지).{0,20}(?:예정|다면|더라면|가정|만약|을경우|다고치면|먹었으면|아직안|진않)",text):
            return reply(req,ctx,"info","아직 다녀온 곳으로 표시하지 않을게요.","I won’t treat that as a completed visit.")
        if edit.reached_visit(text,lunch=True) or edit.reached_visit(text):
            day=course["days"][index-1]
            known=lunch_ids(day) if edit.reached_visit(text,lunch=True) else referenced(day,text.split("까지")[0])
            if len(known)==1:
                ctx.through=known[0]
                return reply(req,ctx,"info","거기까지 다녀오셨군요. 다음 제안은 그 뒤부터 살펴볼게요.",
                             "I’ll consider changes after that stop only.")
            return reply(req,ctx,"through","어디까지 다녀오셨어요? 그 뒤로만 볼게요.","Which visit did you finish?",
                         choices=[chip(req,s["place"]["name_ko"],s["place"]["name_ko"],through=edit.place_id(s)) for s in day["stops"]])
        if re.search(r"(?:잠깐|좀|근처|비오면|비가오면).{0,8}(?:쉴|쉬어|쉬고|앉아)",text) and not re.search("카페|커피|호텔|숙소",text):
            # 보존을 명시한 휴식 요청은 다음 짧은 답도 삽입으로 이어 간다. 교체 대상을 추정하지 않는다.
            if re.search("없애진말|없애지말|그대로|유지|빼지말|건드리지|제외하지|안빼고|바꾸지",text):
                ctx.topic,ctx.pending,ctx.activity="add","retry_add","카페"
                ctx.minutes=ctx.choice=0
                ctx.after=ctx.before=ctx.target=ctx.request=ctx.period=""
                ctx.shown=[]
                ctx.inquiry=False
                seat="의자나 좌석은 현장에서 확인해야 해요. " if re.search("의자|좌석|벤치",text) else ""
                return reply(req,ctx,"destination",seat+"기존 일정은 지킬게요. 잠깐 쉬어 갈 곳으로 카페는 어때요?",
                             "I’ll keep your visits. Would a café break work? Seating isn’t confirmed.",expression="asking")
            ctx.topic,ctx.pending="rest","destination"
            return reply(req,ctx,"destination","어느 장소 근처에서 쉴까요? 기존 방문은 그대로 둘게요.",
                         "Near which stop would you like a break? I’ll keep all original visits.",expression="asking")
    if ctx.topic=="add" and re.search("먹고난다음|식사후|식사다음|먹고나서|먹은뒤",text) and not re.search("방문했|다녀왔|먹었어",text):
        meals=[s for s in edit.visits(day) if "저녁" in s["label"] or "점심" in s["label"]]
        wanted=[s for s in meals if ctx.period=="오후" and "저녁" in s["label"] or ctx.period=="오전" and "점심" in s["label"]]
        if len(wanted or meals)==1:
            ctx.after=(wanted or meals)[0]["id"]
            ctx.before=""
            if ctx.inferred_period:
                ctx.period=""
            ctx.meal_side="after"
            ctx.inferred_period=False
            return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
        return reply(req,ctx,"anchor","어느 식사 뒤를 볼까요? 방문 완료로 표시하진 않을게요.",
                     "After which meal? I won’t mark it as visited.")
    # 심야 재입실은 사진·영업 시각·호텔 후보 선택만으로는 확인할 수 없는 별도 조건이다.
    if (ctx.topic=="stay" or ctx.last_query=="stay" or re.search("호텔|숙소|hotel",text)) and re.search(travel.REENTRY,text):
        hotel=ordinal(text)
        if hotel and hotel>len(ctx.hotel_ids):
            return reply(req,ctx,"number","그 번호의 호텔은 아직 확인되지 않아요. 심야 출입도 숙소에 확인해야 해요.",
                         "No such hotel was shown. Late entry should be checked with the hotel.")
        if hotel:
            ctx.selected=ctx.hotel_ids[hotel-1]
        return reply(req,ctx,"info",
                     "자정 이후 재입실 가능 여부는 확인되지 않았어요. 숙소에 심야 출입 방법과 프런트 운영 시간을 확인해 주세요.",
                     "Re-entry after midnight is unverified. Please check night access and front desk hours with the hotel.")
    verb,kind=intent.operation(text)
    prior_add=ctx.topic=="add"
    if ctx.topic=="stay" and re.search(r"바꾼|교체|바꾸|변경",text) and re.search(r"아니|아냐|않아|생각없|마세요|하지마",text) and not days:
        ctx.selected=ctx.pending=""
        return reply(req,ctx,"hold","숙소는 그대로 둘게요. 사진은 계속 볼 수 있어요.","Your hotel stays unchanged. You can still view its photos.")
    if ctx.topic=="stay" and re.search("심야|새벽|자정|외출",text) and not re.search(travel.ACT,text):
        return reply(req,ctx,"info","심야 재입실은 호텔에 직접 확인해야 해요.","Please verify late re-entry with the hotel.")
    if ctx.topic=="stay" and re.search(r"(?:연박|잔다|묵는|머문|예약).{0,12}(?:아니|아냐|말한적없|않|안했)",text):
        ctx.all_nights=False
        return reply(req,ctx,"hold","숙박일을 늘리지 않을게요. 기존 일정은 그대로예요.","I’ll keep the original nights only.")
    # 시간대라는 제한을 푼다는 말은 방문 삭제가 아니다. 다른 제약과 기존 방문은 남긴다.
    release=re.search(r"(아침|오전|점심|오후|저녁|밤)(?:식사|먹기|밥|시간)?(전|후)?.{0,12}(?:조건|제한)(?:은|는|을|만|도|을좀)?(?:빼|뺄|취소|풀|없애|삭제|철회|해제)",text)
    if prior_add and ctx.activity and release and not re.search("말아|말자|지마|말고|하지|지않|아니|아냐|싫|대신|교체|추가|넣어|안돼|금지",text):
        period={("저녁","전"):"오후",("점심","전"):"오전"}.get(release.groups(),release[1])
        if ctx.period!=period:
            return reply(req,ctx,"clarify","그 시간대로 한정한 제안은 없어요. 원래 일정은 그대로예요.",
                         "There is no such time limit in this proposal. Your visits are unchanged.")
        ctx.period=""
        ctx.inferred_period=False
        if ctx.meal_anchor==release[1]:
            if ctx.meal_side=="before":
                ctx.before=""
            else:
                ctx.after=""
                ctx.delay=0
            ctx.meal_anchor=ctx.meal_side=""
        v=extra_turn(req,ctx,source,course,progress,"","","unknown",days)
        response=v if isinstance(v,dict) else v[1]
        response["message"]=pick(req,"시간대 제한만 풀었어요. ","I removed only the time window. ")+response["message"]
        return v
    # ‘식당은 그대로’의 식당은 지킬 대상이다. 직전 추가 제안의 업종을 덮어쓰지 않는다.
    preserve=bool(re.search(travel.PROTECTED+r"|예정대로|꼭가야",text))
    if prior_add and ctx.activity and kind and kind!=ctx.activity and preserve and verb not in ("remove","replace") and not re.search(
            r"추가|더들|하나더|대신|교체|바꿔|보태|넣|그대로.{0,12}(?:말고|아니|싫|않|말자)|제외해|빼줘|취소해",text):
        v=extra_turn(req,ctx,source,course,progress,"","","unknown",days)
        response=v if isinstance(v,dict) else v[1]
        response["message"]=pick(req,f"기존 방문은 지키고 {ctx.activity} 추가만 볼게요. ",
                                  "I’ll keep your visits and check only the previous addition. ")+response["message"]
        return v
    keep_meal=bool(re.search(r"(?:점심|식사|저녁|약속).{0,10}(?:미루지|밀고싶지|밀고싶진|그대로|늦추지|지켜|건드리지|변경하지|예정대로)",text))
    if prior_add and ctx.activity and ctx.budget!=req.context.budget and not kind and not re.search(travel.ACT+"|약속|예약|식사|점심|저녁",text):
        return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
    if prior_add and (keep_meal or keep) and not re.search("교체|대신|바꿔줘|추가|보태|넣",text):
        if ctx.meal_anchor and ctx.meal_side and not getattr(ctx,ctx.meal_side):
            return reply(req,ctx,"hold",f"예약 시각은 그대로 둘게요. {ctx.activity} 추가는 {ctx.meal_anchor} 시각을 확인한 뒤에 볼게요.",
                         "I’ll keep the reservation time and wait for the meal reference.")
        v=extra_turn(req,ctx,source,course,progress,text if keep else "식사유지", "","unknown",days)
        response=v if isinstance(v,dict) else v[1]
        if req.lang=="ko":
            if isinstance(v,dict) and not response["message"].startswith("식사 시각"):
                response["message"]="식사 시각은 지킬게요. "+response["message"].split(". ")[0]+"."
            elif not isinstance(v,dict) and not keep:
                response["message"]=f"식사 시각은 그대로 둘게요. {response['when']}에 들를 수 있어요."
        return v
    if prior_add and (keep or ctx.budget!=req.context.budget or ctx.latest_end!=req.context.latest_end or ctx.free_only!=req.context.free_only or
            ctx.require_indoor!=req.context.require_indoor or ctx.access!=req.context.access or ctx.restroom!=req.context.restroom or ctx.start_minute!=req.context.start_minute or re.search(r"(?:\d+분|(?:한|두|세|반|\d+)시간)",text)):
        if not kind or ctx.activity==kind:
            return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
    if ctx.pending=="place" and ctx.topic=="visit" and not req.target and not re.search(travel.ACT,text):
        named=referenced(day,text)
        if len(named)==1:
            req=req.model_copy(update={"target":named[0]})
    if ctx.topic=="stay" and (re.search(travel.TIME_AGAIN,text) or re.search(r"번째시간|번시간",text)):
        ctx.focus_kind="uncertain"
        return reply(req,ctx,"clarify","호텔 사진을 보고 계셨어요. 시간은 어느 방문을 말씀하시는 걸까요?",
                     "Which visit did you mean by another time?")
    if ordinal(text) and not re.search(travel.HOTEL+"|시간|제안|시각|호텔|사진|후보|숙박",text) and (
            ctx.focus_kind=="uncertain" or ctx.shown and ctx.hotel_ids and re.search(travel.RECALL,text)):
        return reply(req,ctx,"clarify","호텔 후보와 방문 시각 중 어느 쪽 번호예요?",
                     "Do you mean a hotel or a visit time?")
    if re.search(travel.HOTEL,text) and ordinal(text) and ctx.hotel_ids:
        prior_add=False
        ctx.topic="stay"
    if not req.hotel_id and not req.target and not days and not (ctx.topic=="stay" and re.search("가격|요금|위치|주소|얼마|사진|번호",text)):
        if verb=="unknown" and not re.search("사진|공실|예약|점심|저녁|먹을곳|이동시간|다른시간",text):
            info=travel.travel_info(text)
            if info:
                return reply(req,ctx,"info",*info[:2],expression="guide")
    if kind and verb=="unknown" and ctx.pending not in ("destination","place") and re.search(
        r"갈수있|먹을수있|먹으러갈|갈만한|추천해|잠깐갈|마시러갈|마실수있|들릴수|들를수|구경할|보고싶|추가가능|방문할수",text) and not re.search(
        r"대신|교체|빼|제외|안가|싫|않|그대로|호텔|숙소|아니|없애|말고|시각만|앞당|미루|예약",text):
        verb="add"
    if kind=="전시" and re.search("보고싶|보러|관람|그림|회화|조각|사진전|볼까|구경|분만|전시로알려|머물고",text) and not re.search("빼줘|추가하지|바꿔|교체|취소|삭제|제외|하지마",text):
        verb="add"
        text=re.split("말고|아니라",text)[-1]
    if kind in ("편의점","디저트","체험","수영","쇼핑") and verb=="unknown" and re.search("갈까|먹자|사자|들러|어때|사고싶|만한|가능|갈틈",text):
        verb="add"
    if kind in ("와인바","카페","주점") and ctx.pending!="destination" and verb=="unknown" and re.search("가고|가볼|가능|갈수|갈까|마실래|마시자",text) and not re.search("대신|바꾸|교체|안갈|싫|않|아니|말고|마시지",text):

        verb="add"
    # 일정의 기간과 장소 순번은 독립적으로 정정한다. 단순 거절은 과거 제안 재생이 아니다.
    if prior_add and not re.search(travel.HOTEL,text) and not kind and (
        re.search(travel.TIME_AGAIN+"|처음|먼저본",text) or ordinal(text) is not None and not re.search("빼|삭제|교체",text)
        or days and not re.search("빼|삭제|교체|바꿔|찾아|제외",text)):
        return extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
    store=bool(kind=="편의점" and re.search("클럽|공연|club|concert|숙소가기전|복귀|숙소돌아가기전|backtohotel",text))
    # ‘응’은 직전 질문이 요청한 정보만 잇는다. 후보를 선택·확정하거나 다른 날로 건너뛰지 않는다.
    if prior_add and yes:
        if ctx.pending=="ask_day":
            return reply(req,ctx,"day","어느 날을 볼까요?","Which day should we check?",expression="asking")
        if ctx.pending in ("kind","change_kind"):
            return reply(req,ctx,"kind","어떤 곳을 더 들르고 싶어요?","What kind of stop would you like?",expression="asking")
        if ctx.pending=="slot":
            return reply(req,ctx,"slot","언제 들르고 싶으세요?","When would you like to go?",expression="asking",
                         choices=[chip(req,"시간 상관없이","Any time")])
        # 제안 직후의 짧은 호응에는 같은 안만 재검사한다. 저장은 별도 확인 버튼에서만 한다.
        if ctx.pending not in ("retry_add","add_offer"):
            return reply(req,ctx,"hold","일정은 그대로예요. 원하시면 다시 제안할게요.","Nothing has changed. I can show another proposal.",
                         choices=[chip(req,"다시 찾기","Try again")])
    if prior_add and ctx.activity and re.search("뺀다|빼라|빼달|제외하|삭제하",text) and re.search("안했|한적없|말한적없",text) and not kind:
        # 지적한 삭제를 다시 제안하지 않고, 이미 알고 있는 추가 요청만 원안에 대조한다.
        retry=extra_turn(req,ctx,source,course,progress,text,"","unknown",days)
        answer=retry if isinstance(retry,dict) else retry[1]
        answer["message"]=pick(req,"빼지 않고 다시 봤어요. ","I checked again without removing a stop. ")+answer["message"]
        return retry
    if prior_add and re.search("그냥그대로|그집은그대로|거기는그대로|그곳은그대로|역시하지마|추가하지마",text):
        ctx.topic=ctx.pending=ctx.request=ctx.target=""
        return reply(req,ctx,"hold","이번 제안을 거뒀어요. 원래 일정은 그대로예요.","I’ve dropped this proposal.")
    if prior_add and re.search("가능하냐|가능한지만|그냥물어|되는지만|여부만",text):
        return extra_turn(req,ctx,source,course,progress,text,kind,"info",days)
    if verb=="info" and not (intent.has(intent.ONLY,text) and intent.has(intent.INSERT,text)):
        meals=[s["place"]["name_ko"] for s in course["days"][index-1]["stops"]
               if "식사" in s["place"].get("activities",[]) or s["place"].get("category")=="음식점"]
        ctx.topic=ctx.pending=ctx.target=ctx.request=""
        return reply(req,ctx,"info",f"{index}일차 식사 장소는 "+", ".join(meals)+"예요." if meals else
                     "이날 식사 장소는 따로 확인되지 않아요. 일정은 그대로예요.",
                     "Meals: "+", ".join(meals) if meals else "No confirmed meal stops on this day.")
    if verb=="clarify" and re.search(r"(?:두|세|[2-9])(?:군데|곳|개소)|두장소|twostops",text):
        ctx.topic=ctx.pending=ctx.request=ctx.target=""
        return reply(req,ctx,"clarify","한 곳씩 추가할 수 있어요. 어디부터 알아볼까요?",
                     "One stop at a time. Which one first?",expression="asking")
    if verb=="clarify" or verb=="time":
        return reply(req,ctx,"clarify","어느 곳을 남기고 어디를 바꿀까요?" if verb=="clarify" else
                     "시각만 옮기는 건 아직 어려워요. 기존 방문 사이에 다른 곳을 들러 볼까요?",
                     "Which visit should stay and which should change?" if verb=="clarify" else
                     "I can’t move just the time. Look for an extra stop instead?",expression="asking")
    continuing=prior_add and (yes or keep or days or req.through or
        re.search("다시찾|tryagain|다른시간|다른날|다른제안|다음제안|상관없이|오전|오후|더가까|가까운데|closer|다른방법|번째제안|번제안|번으로|아까|anotheroption|anytime|anotherday|proposal",text)
        or (kind and verb=="unknown" and not re.search("빼|사진|검색|대신|어디",text)))
    if not store and (kind=="전시" or not re.search("사진|이미지|photo|picture",text)) and (
            verb in ("add","info") or continuing and verb in ("unknown","hold") and not re.search(intent.NO_ADD,text)):
        return extra_turn(req,ctx,source,course,progress,text,kind,verb,days)
    if re.search("뺀다|빼라|빼달|제외하",text) and re.search("안했|한적없|말한적없",text):
        ctx.target=ctx.request=ctx.topic=""
        return reply(req,ctx,"hold","잘못 짚었어요. 모두 그대로 두고, 어디를 더 들르면 될까요?","Sorry, I misunderstood. Which stop should we add while keeping all visits?",expression="sorry")
    if prior_add and verb=="hold" and (intent.veto_removal(text) or re.search("유지|그대로|빼지",text)) and not re.search(intent.NO_ADD,text):
        ctx.pending=""
        return reply(req,ctx,"hold","기존 방문은 모두 남길게요. 추가 장소만 살펴보고 있어요.",
                     "I’ll keep the original visits and consider only an extra stop.")
    if verb=="hold" and not (keep or re.search("호텔|숙소|사진|hotel|photo",text)):
        ctx.topic=ctx.pending=ctx.request=ctx.target=""
        return reply(req,ctx,"hold","산책은 그대로 둘게요." if kind=="산책" else "기존 일정은 그대로 둘게요.","Your itinerary stays as planned.")
    if yes and not ctx.topic:
        return reply(req,ctx,"hold","그대로 두었어요. 더 궁금한 게 있나요?","Nothing changed. What else would you like to know?")
    if req.target and ctx.pending=="destination" and ctx.request and intent.operation(compact(ctx.request))[0]=="replace":
        verb,kind=intent.operation(compact(ctx.request))
    if verb=="replace" and kind in ("식사","고깃집","국밥집","빵집") and not re.search("호텔|숙소|hotel",text):
        return meal_turn(req,ctx,source,course,progress,text,kind)
    if ctx.topic=="stay" and re.search(r"(?:"+travel.WIDER+r").{0,8}(?:싫|말|않|아니|안돼|안괜찮|아냐)",text):
        return reply(req,ctx,"hold","거리를 더 넓히지 않을게요.","I won’t widen the search.")
    if ctx.topic=="stay" and re.search("근방아니어도|근처아니어도|멀어도괜찮|다른지역도",text):
        text="widen"
    if yes and ctx.pending=="widen":
        text="widen"
    if yes and ctx.pending=="stay":
        req=req.model_copy(update={"stay_all":True})
    # ‘첫 번째 말고 두 번째’에서 제외한 쪽에 변경을 적용하지 않는다.
    correction = re.split("말고|아니라|대신",text)[-1]
    number = ordinal(correction)
    if ctx.topic=="stay" and correction!=text and ordinal(text) and not number and not re.search(
            "카페|산책|실내|사진|추천|전시|숙소로돌아",correction):
        return reply(req,ctx,"number","어느 호텔을 대신 살펴볼까요? 후보 번호를 알려 주세요.",
                     "Which other hotel should we look at? Give me its number.")
    tired = re.search("피곤|지쳤|지치|지친|지쳐|힘들|(?:다리|발).{0,3}(?:아파|뻐근|쑤셔|무거워)|걷(?:는게|기가?|는건)(?:좀)?부담|걷기버겁|쉬고싶|쉬었으면|기운이없|tired|exhausted",text)
    specific = re.search("커피|카페|실내|산책|편의점|바꿔|대신|제외|사진|coffee|cafe|indoor|walk|change|skip|photo",text)
    if tired and ctx.topic!="rest" and not specific and not re.search("안피곤|피곤하지않|안힘들|nottired",text):
        ctx.topic=ctx.pending="rest"
        ctx.target=ctx.request=""
        return reply(req,ctx,"rest","많이 지치셨군요. 숙소로 돌아가실래요, 근처에서 잠깐 쉬어 갈까요?",
                     "That sounds tiring. Return to your stay or take a short break nearby?",
                     choices=[chip(req,"숙소로 돌아가기","Return to hotel"),chip(req,"근처에서 쉴래","Rest nearby")],
                     expression="empathyA")
    lodging = re.search("호텔|숙소|숙박|호텔방|hotel|lodging|accommodation",text)
    # 저녁 예약과 숙소 예약이 한 문장에 있어도 보호할 대상을 섞지 않는다.
    booked = r"(?:이미|벌써|미리)?예약(?:을)?(?:했|한|완료|해놨|해뒀|돼있|되어있)"
    if re.search(r"(?:저녁|저녁식사|식당)(?:은|는|을|를)?"+booked,text):
        ctx.dinner=True
    if (re.search(r"(?:호텔|숙소|숙박)(?:은|는|을|를|에|도|방)?"+booked,text)
            or re.search(r"예약(?:한|해둔|해놓은|된)(?:호텔|숙소)|체크인(?:을)?(?:했|완료)|alreadybooked(?:the|my)?hotel|checkedin",text)):
        ctx.locked=True
    back = re.search("말고|복귀|돌아|귀가|편의점|returnto|backto|insteadof",text)
    follow = ctx.topic=="stay" and not re.search("카페|커피|전시|산책|실내|편의점|cafe|coffee|walk|museum|indoor",text)
    # 날짜나 후보 번호가 없는 새 조건을 대답으로 오인하지 않는다.
    if (re.search(r"바꾸지|변경하지|교체하지|교체말고|그대로둬|keepmyhotel|donotchange",text)
            and not keep and not re.search("사진|찾아|추천|보여|photo|search",text)):
        ctx.selected=ctx.pending=ctx.request=ctx.target=""
        return reply(req,ctx,"cancel","변경하지 않았어요. 필요한 부분만 다시 말씀해 주세요.",
                     "Your trip is unchanged. Tell me just the part you want to edit.")
    if ctx.topic=="rest" and not re.search("사진|추천|찾아|검색|photo|search",text):
        back=True
    if lodging and re.search("사진|이미지|photo|picture",text):
        back=False
    if lodging and re.search("말고|insteadof",text) and re.search(travel.HOTEL,re.split("말고|insteadof",text)[-1]):
        back=False
    if number and ctx.hotel_ids and correction!=text:
        text=correction
        back=False
    if follow and yes and ctx.selected and not req.stay_all:
        # '다른 후보를 볼까요?'의 긍정은 저장 동의가 아니다.
        text="다시찾기"
        lodging=True
    if req.stay_all or (lodging and not back) or (follow and (number or days or keep or _nights(text,course,days) or
            re.search(travel.WIDER+"|가까|사진|이걸로|교체|연박|둘다|선택|요금|가격|얼마|주소|위치|다시찾|연박|바꿔|조건풀|고급|예산|closer|photo|price|address|allnights|choose|premium|luxury|withoutphotos",text))):
        return hotel_turn(req,ctx,source,course,progress,text,days,number)
    if yes and ctx.pending=="rest":
        return reply(req,ctx,"destination","숙소와 근처 중 어느 쪽이 편하실까요?",
                     "Would you prefer your stay or somewhere nearby?",
                     choices=[chip(req,"숙소로 돌아가기","Return to hotel"),chip(req,"근처 카페","Nearby café")])
    if verb=="replace" and kind=="카페" and not req.target and not re.search("실내|indoor", text):
        matched=visit_target.cafe_target(req,ctx,source,course,text,days)
        if isinstance(matched,dict):
            return matched
        if matched:
            number,key=matched
            ctx.day=number
            work=req.model_copy(update={"day":number,"target":key})
            return visit_turn(work,ctx,source,course,progress,text,days,yes,keep,matched=True)
    # ‘빼고’의 단순 언급은 제외 허락이 아니다. 모호한 교체도 삭제로 낮추지 않는다.
    if verb in ("remove","replace") and not req.target:
        # ‘A 말고 B만 빼’에서 앞의 A를 제거 대상으로 되살리지 않는다.
        target_phrase=re.split("말고|아니라",text)[-1] if verb=="remove" else re.split("대신|말고",text)[0]
        names=referenced(course["days"][req.day-1],target_phrase)
        if verb=="remove" and target_phrase!=text:
            if len(names)!=1 or not re.search(intent.REMOVE,target_phrase):
                return reply(req,ctx,"clarify","어느 방문 한 곳을 제외할까요?","Which single visit should I leave out?")
            req=req.model_copy(update={"text":target_phrase})
        if len(names)==1:
            req=req.model_copy(update={"target":names[0]})
    if (verb=="unknown" and not req.target and not req.through and not yes and not keep and
            not ctx.pending and not kind and not re.search(travel.ACT+"|수정|변경|걸|쉴|쉬|실내|예약|말고|마쳤|갔어|다녀|제거|교환|돌아|싫|시간|하려|숙소|호텔|다른|근처|대안|날짜",text)):
        # 대상을 특정하지 않은 일정 질문을 장소 삭제·교체로 보내지 않는다.
        names=[s["place"].get("name_ko","") for s in day["stops"]]
        if names and re.search("일정|코스|방문|갈지|어디|가야|몇곳|몇군데|남았|다음|순서|무슨|어떤|전체",text):
            return reply(req,ctx,"info",f"{index}일차는 "+" → ".join(names)+" 순서로 잡혀 있어요.",
                         f"Day {index}: "+" → ".join(names),expression="guide")
        return reply(req,ctx,"clarify","여행 일정에서 궁금한 점이나 더 들르고 싶은 곳을 말씀해 주세요.",
                     "Ask about this trip, or tell me where else you’d like to stop.")
    result=visit_turn(req,ctx,source,course,progress,text,days,yes,keep)
    if isinstance(result,tuple) and result[1]["action"]=="remove" and verb!="remove" and not (
            (req.target or req.through or yes) and intent.operation(compact(ctx.request))[0]=="remove"):
        return reply(req,ctx,"clarify","그대로 둘 곳과 변경할 곳을 한 곳씩 알려 주시겠어요?",
                     "Which stop should stay and which one should change?")
    return result
