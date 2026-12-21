"""다일 여행에서 객실, 숙박 시각, 식사 메뉴에 붙은 강도와 대상을 분리한다.

[수업 기반] 01_Python/01_basic.py 69~83행 사전·집합, 08/02 langgraph_conditional_edge.py 94~116행 분기.
[PnJ 적용] 170·073에서 받은 문장의 범위와 날짜 단서만 사용한다. 전체 발화는 보관하지 않는다.
"""

import re


# 숙소의 시설 안내와 객실 유형별 근거는 다르다. 053의 객실별 근거로 검증하는 속성만 허용한다.
ROOM_ITEMS = {
    "욕조": r"욕조|bathtub",
    "주방": r"주방|취사\s*시설|kitchenette",
    "세탁기": r"세탁기|washing machine",
    "발코니": r"발코니|베란다|balcony",
    "금연 객실": r"금연\s*(?:객실|룸|방)|non[- ]?smoking room",
    "개인 수영장": r"(?:개인|전용|객실|프라이빗)\s*수영장|private pool",
}
MANDATORY = re.compile(r"반드시|필수|꼭|무조건|이어야|여야|가능해야|있어야|되는\s*호텔만|없는\s*(?:호텔|숙소|객실)|must|need to",re.I)
RELAX = re.compile(r"(?:필수\s*)?조건[은을만 ]*(?:취소|철회)|필수[는가 ]*(?:아니|아냐)|꼭.{0,8}(?:않아도|없어도|필요\s*없)")
FOOD = re.compile(r"맛집|식당|음식점|한\s*끼|메뉴|먹고|먹을|먹어|먹겠|먹자|식사|저녁|점심|아침|조식|meal|restaurant",re.I)
IN_ROOM = re.compile(r"(?:객실|호텔|숙소|(?<![가-힣])방)에서.{0,15}(?:먹|식사)|룸서비스|객실\s*내|room service",re.I)
NIGHT = re.compile(r"자정|한밤|심야|새벽|밤\s*12시|밤\s*열두")
ARRIVE = re.compile(r"체크\s*인|입실|입방")
# 식사와 숙소를 한 문장으로 이어도 강조어가 다른 동작으로 넘어가지 않게 경계를 공유한다.
CONNECT = r"(?<=싶고)|(?<=는데)|(?<=지만)|(?<=괜찮고)|(?<=상관없고)|(?<=주고)|(?<=먹고)(?!\s*싶)|(?<=묵고)(?!\s*싶)|(?<=가고)(?!\s*싶)"
CUT = re.compile(r"[,;.!?\n]+|(?:그리고|그런데|하지만)\s+|" + CONNECT)
# '숙소는 따로 예약했으니 추천하지 마'처럼 부정된 대상이 숙소일 때만 전체 검색 중지에서 제외한다.
DECLINE_HOTEL = re.compile(
    r"(?:숙소|호텔|숙박)[은는만을 ]*(?:(?:(?:이미|따로|직접|미리)\s*){0,2}(?:예약했|정했|잡았|정해\s*[뒀둔]|예약해\s*[뒀둔])[가-힣]{0,5}\s*)?"
    r"(?:따로\s*)?(?:추천|검색|조회)[을은 ]*(?:해\s*줄|할)?\s*(?:필요\s*없|하지\s*마|안\s*해도)[가-힣]*")


def room_marks(text, plans, hotel, out):
    """강조어와 같은 절의 객실 대상만 보낸다. 앞 발화의 숙소는 새 메뉴의 수식 대상이 아니다."""
    marks = set()
    for part in CUT.split(text):
        if not MANDATORY.search(part) or RELAX.search(part):
            continue
        items = {k for k,p in ROOM_ITEMS.items() if re.search(p,part,re.I)}
        plans_here = {k for k,p in plans.items() if re.search(p,part,re.I)}
        if items:
            # 부정 요구는 '시설 있음'의 근거로 충족 처리하면 안 된다.
            if re.search(r"없[는어]|안\s*되|제외|금지",part):
                marks.add("호텔 필수 미확인")
            else:
                marks.update("필수:" + k for k in items)
        if (FOOD.search(part) or out.search(part)) and not IN_ROOM.search(part):
            if not items and not re.search(r"객실|호캉스|룸서비스|침대|넷플릭스|OTT|수영장|주차|투숙|사우나",part,re.I):
                continue
        marks.update("필수:" + k for k in plans_here)
        if not (items or plans_here) and (hotel.search(part) or re.search("침대|조식|수영장|주차|사우나|투숙",part)):
            marks.add("호텔 필수 미확인")
    return marks


def room_conditions(tags):
    return [name for name in ROOM_ITEMS if "필수:" + name in tags]


def room_message(items):
    return "·".join(items) + " 필수 조건을 객실 유형별 공개 자료로 확인하지 못했어요. 예약할 객실의 시설을 숙소에 확인해 주세요."


def released_room(words, tags, out):
    """시설 한 가지를 철회한 뒤에도 별도로 요청한 외출·숙박은 보존한다."""
    if not words or set(tags) & {"객실만","예약 유지","숙소 지정","호텔 필수 미확인"} or any(
            t.startswith("필수:") for t in tags):
        return words
    released = {label for label,pattern in ROOM_ITEMS.items() if any(
        RELAX.search(w) and re.search(pattern if label!="개인 수영장" else "수영장",w,re.I) for w in words[1:])}
    if not released or not any(out.search(w) for w in words):
        return words
    cleaned = []
    for word in words:
        kept = []
        for piece in CUT.split(word):
            if out.search(piece) or not any(
                    re.search(ROOM_ITEMS[label] if label!="개인 수영장" else "수영장",piece,re.I) for label in released):
                kept.append(piece)
            elif MANDATORY.search(piece) and re.fullmatch(
                    r"\s*(?:숙소|호텔)?[는은만을 ]*(?:꼭|반드시|무조건)?\s*(?:객실에?\s*)?(?:"
                    + "|".join(ROOM_ITEMS[k] for k in sorted(released)) + r")[이가은는 ]*(?:있어야|필수|필요)[가-힣 ]*",piece):
                kept.append("숙소 추천")
            elif not RELAX.search(piece):
                kept.append(piece)
        if text := ". ".join(v.strip() for v in kept if v.strip()):
            cleaned.append(text)
    return cleaned or words


def pending_menu(words, patterns):
    """한 끼와 다른 활동이 같은 문장이면 표준 메뉴명만 확인 목록에 남긴다."""
    dishes = {}
    for word in words:
        for part in CUT.split(word):
            if IN_ROOM.search(part) or re.search(r"말고|빼고|피해|알레르|싫|제외|안\s*(?:먹|마시)",part):
                continue
            for name,pattern in patterns.items():
                part, count = re.subn(pattern," ",part,flags=re.I)
                if not count:
                    continue
                if RELAX.search(part) or re.search("취소|철회",part):
                    dishes.pop(name,None)
                elif MANDATORY.search(part):
                    dishes[name] = next((time for time in ("아침","점심","저녁") if time in part),"")
    return ({"menus":list(dishes),"required":True,"times":1,"period":next(iter(dishes.values())),"status":"unverified"}
            if dishes else {})


def split_menu(words, menu_patterns):
    """날짜 지정이 없는 한 끼를 따로 둔다. 마지막 일차에 붙이거나 호텔 시설로 넘기지 않는다."""
    # 기존 순서 지정 코스와 객실 안 식사는 해당 처리기가 담당한다.
    from . import _121_refinement as edits

    dishes = {}
    cleaned = []
    dinner = False
    for word in words:
        kept = []
        parts = re.split(r"(?<=[.!?\n;])|(?=그리고\s+)|(?<!그리고)(?<!전체)(?<=\S)(?=\s+(?:전체\s*)?(?:여행|일정)\s*(?:중|가는\s*동안|동안)\s*(?:하루|한\s*(?:번|끼)))",word)
        chunks = []
        for part in parts:
            if (MANDATORY.search(part) and re.search("호텔|숙소|숙박",part)
                    and not edits.DAY_SPECIFIC.search(part)
                    and not re.search(r"객실|룸서비스|체크\s*인|전[에까]|다음\s*날|이튿날|편의점|→",part)):
                chunks.extend(re.split(CONNECT + r"|(?<=,)",part))
            else:
                chunks.append(part)
        for part in chunks:
            if (not part.strip() or edits.DAY_SPECIFIC.search(part) or IN_ROOM.search(part)
                    or re.search(r"호텔|객실|숙소|입실|퇴실|예약|알레르|만\s*원|장애|계단|절대|금지|않|싫|피하|말고|제외|편의점|산책|조깅|전시|대중교통|술|→",part)
                    or not FOOD.search(part)):
                kept.append(part)
                continue
            # '대패삼겹살'에서 '삼겹살'을 중복 추출하지 않는다. 상호·원문도 저장하지 않는다.
            names = []
            rest = re.sub("한식당","식당",part)
            for name,pattern in menu_patterns.items():
                rest,n = re.subn(pattern," ",rest,flags=re.I)
                if n:
                    names.append(name)
            if not names or not (MANDATORY.search(part) or re.search(r"(?:여행|일정)\s*중|하루는|한\s*(?:끼|번)",part)):
                kept.append(part)
                continue
            for name in names:
                if re.search(r"취소|철회|빼\s*줘",part):
                    dishes.pop(name,None)
                else:
                    dishes[name] = bool(MANDATORY.search(part) and not RELAX.search(part))
            dinner |= "저녁" in part
        if "".join(kept).strip(" \n.?!"):
            cleaned.append("".join(kept).strip())
    if not dishes or not cleaned:
        return words, {}
    return cleaned, {"menus":list(dishes), "times":1, "required":any(dishes.values()),
                     "period":"저녁" if dinner else "", "status":"unverified"}


def menu_summary(menu, match=None):
    request = dict(menu)
    title = ((menu.get("period")+" ") if menu.get("period") else "") + "·".join(menu["menus"])
    if match:
        request.update(status="candidate",place_id=match,
                       reason=f"{title} 1회 · 해당 지점의 공개 메뉴를 대조했어요. 방문일 판매 여부는 확인해 주세요.")
    else:
        request["reason"] = f"메뉴 확인 필요 · {title} 1회. 동선 안에서 요청한 메뉴를 모두 확인한 식당을 배정하지 못했어요. 다른 식사와 별개로 남겨 두었어요."
    return request


def arrival_type(words):
    """자정이 지난 시점의 첫 입실과 외출 뒤의 복귀를 구분한다."""
    for text in reversed(words):
        if midnight := NIGHT.search(text):
            later = text[midnight.end():]
            if re.search("재입실|다시\\s*들어|돌아[가오올]|복귀",later) or ARRIVE.search(text[:midnight.start()]):
                return "return"
            if ARRIVE.search(later):
                return "late_first"
    return ""
