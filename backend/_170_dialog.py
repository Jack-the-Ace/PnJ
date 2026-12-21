"""여행 후속 발화 → 조건 변경, 화면에서만 답할 대화, 지원 지역과 객실 희망.
[수업 기반] 01/01_basic.py 56~95행의 목록·집합, 06/07 BERT 문맥기반 검색 의도 분석 셀 2,
08/02 langgraph_conditional_edge.py 94~119행. 모델 출력 대신 분기 근거를 직접 확인한다.
"""
import re
from typing import Literal

from . import _121_refinement as edits
from . import _016_baseline as rules
from . import _117_daily_context as daily
from ._015_intent import Contract
from ._193_turn import conversation, solo_trip, needs_seat_check, limited_transport, constraints, changed_now, mood_change, CHECKS, DETAILS
from ._193_turn import attributed, subject_boundaries, mood_scope
from ._144_request_scope import OTHER_DRINK, CROWDED, SPARSE, personal_words
from . import _053_tourism_mcp as catalog
from . import _296_stay_scope as scope


class TripPurpose(Contract):
    """화면과 일정에서 함께 보는 이번 여행의 맥락. 감정으로 활동을 추정하지 않는다."""
    event: Literal["", "프로젝트", "업무", "시험", "학업"] = ""
    tired: bool = False
    pace: Literal["", "active", "rest", "no_rest"] = ""
    crowd: Literal["", "avoid_sparse", "avoid_crowds"] = ""
    cost: Literal["", "open", "save"] = ""
    social: bool = False
    single: bool = False


# 완료한 일, 현재 컨디션과 하고 싶은 일은 동시에 달라질 수 있다.
# ‘마쳤으면’, ‘끝났다고 들었다’, ‘마치지 못했다’ 등은 완료 근거에서 제외한다.
DONE = re.compile(r"(프로젝트|업무|야근|작업|시험|과제|학기|논문)"
                  r"(?:까지|도|을|를|가|이|는|은)?\s*(?:(?:무사히|드디어|오늘|다|막|이제|전부|이젠|방금)\s*){0,3}"
                  r"(?:끝났|끝나서|끝냈|끝내고|마쳤|마치고|마쳐서|(?:마친|끝낸)\s*(?:뒤|후)|완료(?:했|됐|되었|해서)|마무리(?:했|됐)|종료(?:됐|되었))"
                  r"(?=기|니까|지만|는데|어|다(?!고|는)|네|더니|고|[.!…,\s]|$)(?!기\s*(?:전|를|만)|고\s*나면|\s*(?:에)?\s*(?:만약|언젠가))")
PACE = re.compile(
    r"(?P<rest>쉬고|쉴래|쉬자|쉬러|쉬기|휴식)"
    r"|(?P<active>활동적(?:인|으로)|활기차게|신나는\s*(?:여행|곳|장소|분위기|체험|활동)|신나게\s*(?:놀|즐기|보내|뛰|움직이)|(?:몸을?\s*)?움직이?고\s*싶|"
    r"놀고\s*싶|놀래|놀자|춤(?:을|만)?\s*(?:추고|추러|출래|즐기)|댄스\s*플로어)")
DECLINE = re.compile(r"^(?:은|는|를|을|도|만|이|가)?\s*(?:(?:하고|하고는|하고도|하기|기|고)?\s*싶(?:지|진|지는)?\s*않|"
                     r"안\s*(?:하고|할|갈|가|해)|말고|대신|빼|싫|피하|취소|원치\s*않|원하지\s*않|(?:하)?지\s*않)")
AVOID_AREA = re.compile(r"^(?:은|는|을|를|이|가)?\s*(?:한|조용한)?\s*(?:분위기|공간|장소|동네|곳|데|지역|거리)?"
                        r"[은는을를이가만도 ]*(?:(?:정말|절대|좀|너무|아예|되도록)\s*)?"
                        r"(?:피하(?!지\s*(?:않|마)|고\s*싶지\s*않)|피해|제외|싫(?!지|진)|말고|원하지\s*않|안\s*가|가지\s*않|별로)")
COST = re.compile(r"(?P<open>(?:예산|비용|가격|돈|금액)[은는이가을를 ]*(?:(?:얼마든지?|얼마나|크게|별로|딱히|전혀|아무)\s*){0,2}"
                  r"(?:상관\s*없|상관하지\s*않|관계\s*없|신경\s*(?:안|쓰지\s*않)|제한[이은도 ]*없|무관))"
                  r"|(?P<save>(?:경비|돈|비용|지출|예산)[은는이가을를 ]*(?:(?:최대한|되도록|가급적|가능한|많이)\s*){0,2}"
                  r"(?:아끼|줄이|절약|최소화|적게)|(?:저렴|알뜰|가성비)\s*(?:한|하게|좋))")
TOGETHER = re.compile(r"(?:사람|친구|이성|여성|남성|여자|남자|일행)(?:분)?(?:들)?[과와하고랑이 ]+"
                      r"(?:함께\s*|같이\s*|신나게\s*)*(?:춤|어울|즐기|놀|교류)|사교적인\s*분위기")


def trip_purpose(text, prior=None):
    """[수업 기반] 01/01_basic.py 69~83행 사전과 08/02 94~116행의 상태별 분기.
    [PnJ 적용] 동행인·완료 사건·현재 희망을 나누고 이번 턴에서 직접 바꾼 항목만 덮는다.
    """
    state = prior.model_copy() if prior else TripPurpose()
    own = personal_words(subject_boundaries(daily.QUOTE.sub(" ", text)))
    own = (attributed(own) or (own,))[0]
    if not own:
        return state
    if re.search(r"한\s*(?:곳|장소)(?:에만|에서만|만|에서\s*(?:오래|계속|쉬))|하루\s*한\s*곳",own):
        state.single = not bool(re.search(r"한\s*(?:곳|장소)(?:만)?\s*(?:말고|대신)",own))
    elif re.search(r"여러\s*(?:곳|장소)|한\s*곳만\s*말고",own):
        state.single = False
    for hit in DONE.finditer(own):
        left = re.split(r"[.,!?\n]", own[:hit.start()])[-1]
        if not daily.PAST.search(left) and not re.search(r"내일|다음\s*주|모레|만약|언젠가", left):
            state.event = {"과제":"학업", "학기":"학업", "논문":"학업", "시험":"시험",
                           "프로젝트":"프로젝트"}.get(hit[1], "업무")
    if changed_now(own) or re.search(r"안\s*피곤|피곤(?:하)?지(?:는)?\s*않|피로(?:가|는)?\s*(?:풀|사라)", own):
        state.tired = False
    elif "피로" in daily.describe(mood_scope(own))["emotions"]:
        state.tired = True
    for clause in rules.CLAUSE_BREAK.split(own):
        if daily.PAST.search(clause) and not re.search(r"오늘|지금|이번", clause):
            continue
        for hit in PACE.finditer(clause):
            after = clause[hit.end():].lstrip()
            if re.match(r"^(?:싶)?(?:었|았|던|대|다고|다더|다길|어\s*하)", after):
                continue
            verb = re.sub(r"^(?:경험|여행|활동|일정|체험|곳|건|걸|것)[은는을를 ]*", "", after)
            denied = DECLINE.search(verb) or re.search(r"(?:안|못)\s*$", clause[:hit.start()])
            if hit.lastgroup == "rest":
                if not denied:
                    state.pace = "rest"
                elif state.pace != "active":
                    state.pace = "no_rest"
            elif not denied:
                state.pace = "active"
            elif state.pace == "active":
                state.pace = ""
        if re.search(r"(?:붐비는|북적이는|혼잡한).{0,7}(?:싫(?!지|진)|피해|피하(?!지\s*않)|제외|만\s*아니면)", clause):
            state.crowd = "avoid_crowds"
        for pattern, value in ((SPARSE, "avoid_sparse"), (CROWDED, "avoid_crowds")):
            for hit in pattern.finditer(clause):
                tail = clause[hit.end():]
                if AVOID_AREA.match(tail):
                    state.crowd = value
                elif state.crowd == value and re.match(r"^(?:은|한)?\s*(?:곳|장소|동네)?[은는도 ]*(?:괜찮|상관\s*없|싫지\s*않)", tail):
                    state.crowd = ""
        for hit in COST.finditer(clause):
            if not DECLINE.search(clause[hit.end():]):
                state.cost = hit.lastgroup
        if rules.MONEY.search(clause):
            state.cost = ""
        # 만남이나 특정 방문객은 데이터로 검증할 수 없다. 함께 즐기려는 목적만 보관한다.
        for hit in TOGETHER.finditer(clause):
            state.social = not re.search(r"^(?:을\s*추고|리고|고)?\s*(?:싶지\s*않|싫|안|지\s*않)", clause[hit.end():])
    return state

# [PnJ 적용] 지명은 명시된 목적지만 판정한다. 출발지·제외 지역·상호 속의 도시명은 제외한다.
OUTSIDE = re.compile(r"계양구(?:청)?|인천(?!공항철도)|수원(?!지)|부산|해운대|광안리|대구(?!탕)|대전(?!시관)|울산|제주|경기도|고양시|일산|분당|성남|강릉|춘천|전주(?!비빔)|여수|경주|판교|가평|(?:경상|전라|충청)[남북]도|강원도|광주광역시|\b(?:incheon|busan|haeundae|gwangalli|suwon|jeju|daegu)\b", re.I)
SEOUL = re.compile(r"서울(?:시)?(?:에서|로|이라도|도|이면|은|의|만|에는|에|[ ,.?!]|$)|\bseoul\b", re.I)
YES = re.compile(r"(?:네|넵|응|그래|그래요|좋아|좋아요|yes|ok)[.! ]*", re.I)
# [수업 기반] 06/07 셀 2의 다의어 구분. 숙박 단서와 단지 방 안에서 하는 행동을 분리한다.
HOTEL = re.compile(r"호캉스|호텔|숙소|숙박|객실|체크인|체크아웃|룸서비스|staycation|\b(?:hotel|room service)\b", re.I)
NEG_STAY = re.compile(
    r"(?:호텔|숙박|숙소|호캉스)[은는이가을를만도 ]*(?:없는|없이|안\s*(?:할|해|가|묵)|말고|말구|빼|"
    r"(?:취소|철회)(?!하지\s*마)|싫(?!지\s*않)|제외|아니|필요\s*없|원하지\s*않|"
    r"(?:에\s*)?(?:하지|가지|묵지|(?:하고|가고|묵고)\s*싶지)\s*않|"
    r"에서\s*(?:푹\s*)?(?:쉬|자|묵)(?:고\s*싶)?지\s*않|"
    r"별로(?:야|예요|에요|다|고|라|$|[.!?])|별로\s*(?:하고\s*싶지|안\s*(?:끌|당겨)))|"
    r"(?:no|not a) (?:hotel|staycation)", re.I)
HOME_REST = re.compile(r"(?<![가-힣])(?:(?:우리|저희)\s*집|집|(?:내|제)\s*(?:방|침대))에서(?:만)?"
                       r"(?:\s*(?:오늘은|하루|종일|혼자|그냥|조용히|좀|푹|편히|편하게|실컷)){0,5}"
                       r"\s*(?:쉬(?!고\s*싶지|지\s*않)|쉴(?!\s*생각[은이]?\s*없)|휴식|뒹굴)|"
                       r"(?<!don't )(?<!not )\brest at home\b", re.I)
# 낮에 갈 카페와 밤에 잘 집을 함께 말하면 '집에서'는 054가 찾을 관광 지역이 아니다.
# 수면 절만 구분하고 '집에서 가까운 카페'의 위치 조건이나 부정은 그대로 둔다.
HOME_SLEEP = re.compile(r"(?<![가-힣])(?:잠[은만을]?\s*)?집에서(?:만)?\s*(?:잠만?\s*)?"
                        r"(?:잘\s*(?:거(?:고|야|예요|라서)?|게|래|생각(?![은이]?\s*없))|자고(?!\s*싶지)|자려|잡니다)|"
                        r"(?<!don't )(?<!not )\bsleep at home\b", re.I)
BOOKED = re.compile(r"(?:호텔|숙소|숙박|객실).{0,14}(?:예약(?:[은을 ]*(?:끝|완|했|해\s*뒀|한|된|되어|했어|해둔))|잡았|정했|변경하지|바꾸지)|(?:예약한|잡아둔|정해\s*둔)\s*(?:호텔|숙소)|booked (?:a |the |my )?(?:hotel|room)", re.I)
NAMED = re.compile(r"(?<![가-힣])(?!(?:근처|그냥|근방|숙박|서울|주변|인근|해당|같은|좋은|근처의|저렴한|가까운|추천|조용한|하루|도심|여행|[가-힣]+구|[가-힣]+에서|[가-힣]+하고)\s*호텔)[가-힣a-zA-Z]{2,}호텔")
ROOM = re.compile(r"호캉스|객실|호텔에만|체크아웃|staycation|room service|룸서비스", re.I)
# 만화방·노래방 등 업종 이름의 마지막 '방'은 방을 잡겠다는 뜻이 아니다.
# 독립된 방·침대와 객실 활동만 있는 경우에도 171에서 숙박 의사를 한 번 확인한 뒤 조회한다.
ROOM_HINT = re.compile(r"(?<![가-힣])(?:방에서.{0,14}(?:영화|넷플릭스|배달)|침대에서.{0,10}뒹굴)|\bin my room\b", re.I)
PLANS = {
    "넷플릭스": r"넷플릭스|netflix", "OTT": r"(?<![a-z])ott(?![a-z])|스트리밍",
    "디즈니+": r"디즈니|disney", "티빙":r"티빙|tving", "왓챠":r"왓챠|watcha",
    "배달": r"배달|시켜\s*먹|시키고|deliver(?:ed|y)", "치킨": r"치킨|fried chicken",
    "객실 식사": r"취식|룸서비스|room service|(?:객실|숙소|호텔|(?<![가-힣])방)에서.{0,15}(?:식사|먹)",
    "포장": r"포장|takeout", "영화": r"영화|movie", "혼술": r"혼술|혼자.{0,6}술",
    "편의점": r"편의점", "간식":r"과자|간식", "독서":r"독서|소설|책\s*읽",
}
OUT = re.compile(r"카페|공원|산책|관광|맛집|식당|국숫집|전시|박물관|미술관|공연|클럽|외출|쇼핑|춤|댄스|museum|sightseeing|cafe|nightclub", re.I)
STAY_MARKS = {"혼자 여행", *CHECKS, *DETAILS, "이동수단 확인", "동반 좌석 확인", "숙박 중심", "예약 유지", "숙소 지정", "숙박 희망", "객실만", "호텔 필수 미확인", "식품 확인", "접근 확인", "입장 확인", "외출 없는 휴식", "집에서 휴식", "숙박 제외", "금주 시설", *PLANS,
              *("필수:" + label for label in [*PLANS, *scope.ROOM_ITEMS])}


def region(text, previous=False):
    """요청 순서대로 지역 변경을 반영한다. 단독 진행이나 이유 질문은 변경 근거가 없다."""
    if previous and any(re.search(area+r"(?:로|에서|에\s*갈|가\s*좋)", text) for area in catalog.DISTRICTS):
        if not re.search(r"안\s*가|싫|피하|제외|말고|않", text):
            previous = False
    hits = [(m, outside) for regex, outside in ((OUTSIDE, True), (SEOUL, False)) for m in regex.finditer(text)]
    for m, outside in sorted(hits, key=lambda pair: pair[0].start()):
        tail = text[m.end():]
        if re.match(r"(?:시|구|에서|은|는|을|를|에|말고는|도|로)?\s*(?:출발|말고|아니|싫|빼|제외|안\s*가|가지\s*않|살|사는|거주|떠나)", tail):
            continue
        if not outside and re.search(r"변경하지|가지\s*않|원치|안\s*할|가면\s*안|안\s*(?:돼|되|옮|갈)|원하지|바꾸지|못\s*가|싫|말고|아니|어려|바꾸면|가능할까|거절", tail[:14]):
            continue
        if outside and (re.search(r"from\s*$", text[:m.start()], re.I) or re.match(r"(?:막걸리|빵|여행기|국수|갈비|역사|사투리|장|음악)", tail)):
            continue
        previous = outside
    return previous


def hotel_choices(text, prior=()):
    """공개 이름·별칭에 바로 붙은 거절을 검사한다. 저장하는 값은 공개 ID와 포함/제외 방향뿐이다."""
    choices = dict(prior)
    normalized = re.sub(r"\s+", "", text).casefold()
    if not normalized:
        return choices
    try:
        hotels = catalog.read_hotels()
    except (ValueError, KeyError, OSError):
        # 숙박 자료 장애가 일반 관광의 기분 단계까지 막지 않게 한다. 실제 조회 오류는 171에서 알린다.
        return choices
    for hotel in hotels:
        names = [re.sub(r"\s+", "", n).casefold() for n in [hotel.name_ko, hotel.name_en, *hotel.aliases] if n]
        hits = list(re.finditer("|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)), normalized))
        if hits:
            tail = normalized[hits[-1].end():]
            choices[hotel.id] = not bool(re.match(r"[은는을를이가만도]*(?:말고|빼|취소|제외|싫|대신|안가|가지않|피하|빼주)", tail))
    return choices


def solo_refusal(text, prior=()):
    """144에서 동행인을 분리한 뒤, '혼술' 뒤에 생략된 음주 거절의 목적어만 보충한다."""
    if "혼술" not in prior and "혼술" not in text:
        return text
    def explicit(match):
        left = text[:match.start()]
        if "혼술" not in prior and "혼술" not in left:
            return match[0]
        # '커피는 안 마실래'나 '친구가 안 마셔'를 본인의 금주로 확대하지 않는다.
        clause = re.split(r"[.!?,\n]|지만|는데|대신", left)[-1]
        if OTHER_DRINK.search(clause) or re.search(
                r"친구|동행|가족|동생|엄마|아빠|이모|[가-힣]차|(?:물|차|주류|음주|맥주|와인|(?<![가-힣])술)[을를은는도 ]*$", clause):
            return match[0]
        return "술을 " + match[0]
    return rules.NO_DRINK.sub(explicit, text)


def rest_notice(words, tags, desired):
    """집이나 외출 없는 하루를 직접 지정한 경우에만 방문지 조회를 생략한다."""
    booked = " 기존 예약은 그대로예요." if "예약 유지" in tags else ""
    if "집에서 휴식" in tags:
        return {"status":"rest", "message":"집에서 쉬고 싶으시군요. 따로 방문할 곳은 넣지 않을게요." + booked}
    if any(OUT.search(word) for word in words) or set(desired) - {"휴식"}:
        return None
    if "외출 없는 휴식" in tags:
        return {"status":"rest", "message":"오늘은 방문지를 정하지 않고 편하게 쉴 수 있도록 비워 둘게요." + booked}
    # 잠은 집에서 자되 낮에만 쉴 때, 장소를 따로 찾는 요청까지 막지 않는다.
    last = words[-1]
    if ("숙박 제외" in tags and re.search(r"낮에만\s*(?:잠깐|조금|푹|편히|그냥)?\s*(?:쉬고\s*싶|쉴래|휴식)", last)
            and not re.search(r"찾아|추천|어디|장소|말고|않|싫|다음|그다음|그\s*뒤", last)):
        return {"status":"rest", "message":"숙박은 넣지 않고 낮에 잠시 쉬는 시간만 남겨 둘게요." + booked}
    return None


def stay_tags(text, prior=()):
    """기분 단계와 스타일 단계 사이에는 허용된 항목명만 둔다. 호텔명이나 원문은 복사하지 않는다."""
    tags = constraints(text, prior)
    # 인원 희망과 장소의 실제 1인 이용 가능 여부는 구분한다. 숙박·추천 점수에는 사용하지 않는다.
    if solo_trip(text, "혼자 여행" in tags):
        tags.add("혼자 여행")
    else:
        tags.discard("혼자 여행")
    # 같은 대화 안의 확인 필요 표시만 남긴다. 실제 좌석 예약이나 안전을 보장할 수 없다.
    if limited_transport(text):
        tags.add("이동수단 확인")
    elif re.fullmatch(r"\s*(?:교통|이동)\s*수단\s*(?:조건|제한)[은는을를 ]*(?:철회|취소)(?:해|해줘|할게)?[요.! ]*", text):
        tags.discard("이동수단 확인")
    if needs_seat_check(text):
        tags.add("동반 좌석 확인")
    elif re.search(r"(?:동반\s*좌석|동반석|옆자리|좌석\s*배치)(?:\s*조건)?[은는을를 ]*(?:철회|취소|필요\s*없)",text):
        tags.discard("동반 좌석 확인")
    if re.search(r"아무것도.{0,12}(?:안|않|싫)", text):
        tags.add("외출 없는 휴식")
    if re.search(r"미성년|무장애|장애인|만\s*\d+\s*세|주차.{0,5}필수|반려동물|반려견|underage|minor\b", text, re.I):
        tags.add("입장 확인")
    if BOOKED.search(text) or re.search(r"(?:숙소|호텔|숙박).{0,12}(?:정해\s*[뒀둔]|예약해\s*[뒀둔])",text):
        tags.add("예약 유지")
    if re.search(r"예약[을은 ]*취소(?:했|하고|한|됐|한|함)|cancelled (?:the |my )?booking", text, re.I):
        tags.discard("예약 유지")
    if re.search(r"휠체어|단차|계단|wheelchair|step.free", text, re.I):
        tags.add("접근 확인")
    # 판매 장소 자체를 피하는 조건만 공통 필터에 남긴다. 개인의 비음주와 주류 판매 희망은 제외한다.
    if re.search(r"금주\s*장소|(?:주류|술|음주)[을를이가 ]*(?:판매|파는|가능한|허용하는|마실\s*수\s*있는)"
                 r"[^.!?\n]{0,12}?(?:금지|없는|않|안\s*[하해가갈]|피하|피해|피할|싫|제외|말고|빼)", text):
        tags.add("금주 시설")
    if NAMED.search(text):
        tags.add("숙소 지정")
    if re.search("알레르기|알러지|allerg", text, re.I):
        tags.add("식품 확인")
    for label, pattern in PLANS.items():
        for match in re.finditer(pattern, text, re.I):
            tail = text[match.end():]
            if re.match(r"[은는을를만도가이 ]*(?:필수\s*)?(?:조건[은을 ]*)?(?:빼|취소|철회|싫|안\s*(?:볼|보|먹|할|해|시)|말고|제외|필요\s*없|없는)", tail):
                tags.discard(label)
                if re.match(r"[을를은는 ]*(?:필수\s*)?조건[은을 ]*(?:취소|철회)", tail):
                    tags.discard("필수:" + label)
            else:
                tags.add(label)
    if "혼술" in tags and any(re.search(r"(?<![가-힣])술[을은도 ]*$", text[:m.start()])
                         for m in rules.NO_DRINK.finditer(text)):
        tags.discard("혼술")
    home = HOME_REST.search(text)
    if home and not OUT.search(text):
        tags.add("집에서 휴식")
    elif HOTEL.search(text) or OUT.search(text):
        tags.discard("집에서 휴식")
    # 숙박 요청만 철회한다. 기예약 숙소·접근성·알레르기 정보는 그대로 두고
    # '집에서 잘 거고 낮에만 쉬고 싶다'의 낮 활동은 관광 경로에 남긴다.
    declined = NEG_STAY.search(text) or scope.DECLINE_HOTEL.search(text)
    # '호텔 말고 모텔'은 숙박 전체를 취소한 것이 아니다. 모텔 조회는 238에서만 수행한다.
    replacement = re.search(r"모\s*텔(?![은는이가을를 ]*(?:말고|대신|싫|제외|빼|취소|안\s*가))",
                            text[declined.end():] if declined else text)
    if home or HOME_SLEEP.search(text) or (declined and not replacement and not hotel_choices(text)):
        tags.add("숙박 제외")
    elif HOTEL.search(text) or replacement:
        tags.discard("숙박 제외")
    if "숙박 제외" in tags:
        tags.difference_update({"숙박 중심", "숙박 희망", "객실만", "숙소 지정"})
        return tags
    hotel = HOTEL.search(text)
    room = ROOM.search(text) or ROOM_HINT.search(text)
    if hotel:
        tags.add("숙박 희망")
        if re.fullmatch(r"\s*(?:호텔|숙소|숙박|hotel)(?:이요|요|에서|여행| 여행)?[. !]*", text, re.I):
            tags.add("숙박 중심")
    if re.search(r"(?:호텔|객실|숙소)에만|(?:밖|외출|관광지).{0,9}(?:싫|빼|안\s*나|않)|안\s*나갈|don't want to go out", text, re.I):
        tags.add("객실만")
    if room or hotel:
        in_room = tags.intersection({"넷플릭스", "OTT", "디즈니+", "티빙", "왓챠", "배달", "포장", "객실 식사"})
        if (room or in_room or re.search(r"(?:숙소|호텔)에서.{0,15}(?:쉬|쉴|잘래|뒹굴|잠들)", text)
                or re.search(r"(?:호텔|숙소)에(?:만|서)?\s*(?:그냥\s*)?(?:있|머물)고\s*싶(?:어|네|다|습니다|$)(?!\s*않)", text)
                or (not OUT.search(text) and re.search(r"골라|추천|찾아|정해|묵을|묵고|잡아|\b(?:recommend|find)\b", text, re.I)
                    and not re.search(r"근처|주변|인근|nearby", text, re.I))):
            tags.add("숙박 중심")
    if hotel and (re.search(r"아무것도|안\s*나갈|나가기\s*싫|(?:호텔|숙소)[이여]어?야|호텔(?:을|이)?\s*(?:원해|원하|필요)|(?:호텔|숙소)만\s*있", text)
                  or tags & {"예약 유지","숙소 지정"} and not OUT.search(text)):
        tags.add("숙박 중심")
    if "배달" in tags and tags.intersection({"영화","넷플릭스","OTT","티빙","디즈니+","왓챠"}):
        tags.add("숙박 중심")
    if re.search(r"잠만|only (?:to )?sleep", text, re.I):
        tags.discard("숙박 중심")
    if tags.intersection({*PLANS, "숙박 희망", "숙박 중심", "숙소 지정"}):
        # 식사나 외출의 '꼭'은 방의 조건이 아니다. 철회 역시 해당 속성에만 적용한다.
        for part in scope.CUT.split(text):
            if scope.RELAX.search(part):
                for label, pattern in scope.ROOM_ITEMS.items():
                    if re.search(pattern,part,re.I) or (label=="개인 수영장" and "수영장" in part):
                        tags.discard("필수:" + label)
        tags.update(scope.room_marks(text, PLANS, HOTEL, OUT))
    return tags


def action(text):
    """순서가 중요하다. '그대로 진행하고 카페 추가'처럼 조건이 있는 절은 일반 요청으로 남긴다."""
    # 장소나 활동을 추가하지 않는 실행 요청은 조건 재생에서 제외한다.
    short = re.sub(r"[\s,.!?~…]+", "", text)
    # 이미 알려 준 조건으로 실행을 재촉한 말은 새 조건·장소로 기록하지 않는다.
    if re.fullmatch(r"(?:왜)?(?:여행|여행지|코스|일정)?추천(?:을)?(?:안하|안해주|안해|안했)(?:고뭐해|고뭐하|지|나요|는거야|줘|주세요)?요?"
                    r"|(?:아까|앞서|이전|방금|기존|앞에서)(?:나눈|말한|얘기한|말했던|말씀드린)?(?:대화|내용|조건|말)?(?:를|을)?(?:기반으로|바탕으로|대로|로|으로)(?:해서)?(?:\d+박\d+일)?(?:여행지?|코스|일정)?(?:을|를)?(?:추천해|짜|찾아)(?:줘요?|주세요|줄래요?)?", short):
        return "resume"
    if re.fullmatch(r"(?:일단|우선)?(?:가능한|확인된)(?:장소|곳|방문지|코스)(?:만|부터)?(?:먼저)?(?:보여|찾아|추천해)(?:줘요?|주세요)",short):
        return "resume"
    if re.fullmatch(r"(?:다른|새로운)(?:장소|데|곳|코스)(?:으?로|으로해줘|으로바꿔줘)", short):
        return "more"
    if re.fullmatch(r"(?:응|네|그럼|우선|일단)?(?:여행)?(?:코스|일정|장소|후보|여행지|식당과숙소)(?:부터|를|을|만)?(?:다시)?(?:짜|보여|찾아|만들어|추천해)(?:줘요?|주세요|줄래요?)?|다시(?:찾아|조회해|검색해)(?:줘요?|주세요)", short):
        return "resume"
    pause = conversation(text)
    if pause:
        return pause[0]
    short = re.sub(r"[\s.!?~…]+", "", text.lower())
    if re.fullmatch(r"(?:any|showme|arethereany|doyouhaveany)(?:other|more)(?:places|options|trips|courses|ideas)", short):
        return "more"
    if re.fullmatch(r"(?:아니|그럼|그냥)?(?:그거|그건|그걸|그것)(?:만|은|으로)?(?:좀)?(?:바꿔|바꾸자|고쳐|취소해)(?:줘|주세요|요)?", short):
        return "ambiguous"
    if re.search(r"(?:(?:일차|날)만다시|(?:코스|일정).{0,15}(?:마지막|맨끝|\d번째).{0,7}(?:바꿔|교체|빼))", short):
        return "partial"
    if re.match(r"(?:방금|직전|마지막|아까)(?:에)?(?:말한|추가한|넣은|요청한)?(?:조건|건|거|것|요청|수정|변경)[은는을를만]?(?:취소|철회|되돌)|undo(?:my)?last", short):
        return "undo"
    if re.search(r"^(?:서울이아니|서울말고|서울은싫|아니).*(?:숙소|호텔|계양|인천).*(?:유지|그대로|바꾸지)", short):
        return "keep"
    if re.search(r"(?:서울만|서울밖|지원지역|서비스범위|까지지원|어디까지|인천도|경기도도).{0,8}(?:돼|되|지원|가능|하나요|해요|추천)|servicearea", short):
        return "scope"
    if re.search(r"(싫지않은건아|않고싶지않|안.{1,4}는건아니)", short):
        return "ambiguous"
    if re.search(r"(?:추가|넣어|빼줘|가고싶|먹고싶|필수|피하고)", short) and OUT.search(text):
        return "withdraw" if edits.REMOVE.search(text) else "add"
    if (re.search(r"추천(?:한|된|해준|했|하신|기준)|선정|골랐|고른|이곳|여기|점수|적합도",short)
            and re.search(r"왜|어떤이유|이유|까닭|근거|어떻게|설명",short)):
        return "explain"
    if re.search(r"^(?:왜|무슨|도대체|대체|뭘|어떤조건이|뭐를|무엇을|무엇이|뭐가|이유|why|whatdo|어떻게해야)|추천(?:한|하는)이유|무슨뜻|설명해", short):
        return "explain"
    if re.match(r"(?:아까말했|이미말했|별로야|마음에안|맘에안|추천이마음에안|이건아니|실망|별로예요|싫어요)", short):
        return "complaint"
    # 유지할 순서나 조건을 먼저 말해도 다음 요청이 다른 후보 조회라면 직전 주요 장소를 제외한다.
    other = re.sub(r"^(?:같은|동일한|기존|원래|이전)(?:순서|조건|동선)(?:으로|로|대로|그대로),?", "", short)
    if re.fullmatch(r"(?:혹시|그럼)?다른(?:코스|거|곳|데|여행|후보|추천|일정)(?:도|는|좀|을)?(?:없|보여|추천|있|볼|알려).*", other) and not OUT.search(short):
        return "more"
    if re.fullmatch(r"(?:없어|없어요|아무데나괜찮아|아무데나괜찮아요)", short):
        return "go"
    if re.search(r"서울(?:로|은|에)?(?:가면안|안갈|안가|바꾸지|싫|말고)|(?:예약한|원래|인천).{0,12}(?:숙소|호텔).{0,8}(?:유지|그대로)", short) and not OUT.search(text):
        return "keep"
    if YES.fullmatch(text.strip()):
        return "yes"
    if re.fullmatch(r"(?:아니|아니요|됐어|됐어요|알겠어|알겠어요|알았어|고마워|감사합니다|안녕|안녕하세요|그렇구나|고마워요|thanks|thankyou|okey)", short):
        return "chat"
    if re.fullmatch(r"(?:네가|니가|그냥|일단|지금|그대로|앞에서|아까|말한대로|알아서|계속|이대로|그렇게|다음으로|바로|그럼|좀|알겠어)*(?:진행|추천|유지|시작|계속|가|넘어가)?(?:해|해줘|해줘요|할래|해주세요|하자|해봐|부탁해|해줄래|해주시겠어요|줘|할게|하죠)?|proceed|goahead", short):
        return "keep" if re.search("유지|그대로|이대로", short) else "go"
    # 사건의 취소를 내 계획 철회와 구분한다. 새 요청·제약이 섞인 발화는 원래 경로로 보낸다.
    if ((re.search(r"취소됐|취소돼서|우울|속상|기분|설레|들떠|짜증|안심|피곤|지쳤|기뻐|걱정|불안해|기대돼|어이(?:가)?\s*없|황당|최악|i feel\b",text,re.I)
         # 미호전과 타인의 경과도 대화로 받되, 073이 본인 상태를 갱신할지는 따로 본다.
         or mood_change(text) or re.search(r"나아졌(?:대|다고\s*해)", text) or changed_now(text))
            and not re.search(r"싶|할래|갈래|줘|주세요|해야|필수|필요|피해|빼|말고|대신|추가|제외|예약한|취소해|바꿔|추천|거야|싫|안\s*마|찾아|원해|하자|갈까|해줘|첫날|둘째|대중교통|가고|want|need|avoid|change",text,re.I)
            and not OUTSIDE.search(text) and not HOTEL.search(text)
            and (not OUT.search(text) or re.search(r"취소됐|취소돼서",text))
            and not constraints(text) and not stay_tags(text)):
        return "feeling"
    if edits.REMOVE.search(text) or edits.RELEASE.search(text):
        return "withdraw"
    return "change" if edits.CHANGE.search(text) else "add"


def prepare(turn):
    """후속 원문 목록 → 재계산할 조건만 남긴 복사본과 화면 안내. 중간에 수정된 과거 목록도 다시 검사한다."""
    actions = []
    outside = region(turn.text, turn.mood.outside)
    intent = "initial"
    raw = [*turn.refinements]
    if turn.question:
        raw.append(turn.question)
    notice = ""
    consent_only = False
    for word in raw:
        intent = action(word)
        if intent == "yes" and outside and turn.seoul_offer:
            word, intent = "서울에서 비슷하게", "switch"
            consent_only = True
        if intent == "undo":
            if actions:
                actions.pop()
                outside = region("\n".join([turn.text, *actions]), turn.mood.outside)
                notice = "방금 추가한 조건을 취소하고 그 전 조건으로 다시 찾았어요."
            else:
                intent = "no_undo"
            continue
        if intent in {"add", "change", "withdraw", "switch"}:
            if outside and not region(word, outside):
                intent = "switch"
            outside = region(word, outside)
            actions.append(word)
    explain = {
        "feeling":"기존 여행 조건은 유지했어요.",
        "clarify_target":"어떤 조건을 빼면 될까요?",
        "keep":"기존 요청과 일정은 그대로예요. 마음에 드는 카드에서 ‘이 코스 선택’을 눌러 주세요.",
        "go":"지금 목록에서 코스를 선택하시면 저장하고 안내를 시작할 수 있어요.",
        "explain":"각 카드의 ‘추천 근거와 확인사항’에서 희망 활동과 점수 근거를 볼 수 있어요. 결과가 없다면 위 안내에서 확인이 필요한 조건을 살펴봐 주세요.",
        "chat":"알겠어요. 여행 조건은 바꾸지 않았어요.", "yes":"지금 조건을 유지할게요.",
        "scope":"지금은 서울 안의 여행만 안내해요. 서울의 자치구는 지정하지 않으셔도 돼요.",
        "complaint":"같은 조건을 다시 입력하지 않으셔도 돼요. 다른 코스를 보거나 바꾸고 싶은 부분만 알려 주세요.",
        "no_undo":"취소할 추가 조건이 없어요. 처음 말씀하신 내용은 여행 스타일 수정에서 고칠 수 있어요.",
        "partial":"특정 날짜나 코스의 한 장소만 고정해 바꾸는 기능은 아직 없어요. 기존 코스는 그대로예요. 날짜별로 원하는 활동을 말씀해 주시면 새 코스를 찾을 수 있어요.",
        "ambiguous":"원하시는지 피하고 싶으신지 구분하기 어려워요. 원하는 활동과 제외할 활동을 나눠 말씀해 주세요.",
    }
    if outside and intent in {*explain, "more"}:
        notice = ("원래 지역을 유지했어요. 서울 밖 숙소는 지금 조회할 수 없어 예약을 바꾸거나 서울 코스를 넣지 않았어요."
                  if intent in {"go","keep","chat","yes"} else
                  "이미 충분히 알려 주셨어요. 문제는 입력이 아니라 서비스 지역이에요. 서울 밖의 일정은 제공하지 않아요. 서울로 바꿔도 괜찮다면 ‘서울에서 비슷하게’라고 알려 주세요.")
    elif intent in explain:
        # 193이 이미 식별한 안내를 표시한다. 지역 변경 동의와 조건 재생 경로는 유지한다.
        pause = conversation(raw[-1]) if raw else None
        notice = pause[1] if pause and pause[0] == intent else explain[intent]
        if intent == "ambiguous":
            notice = "지금 조건은 그대로 둘게요. 어떤 부분을 바꾸면 될까요?"
        if re.search("[a-z]", raw[-1], re.I) and not re.search("[가-힣]", raw[-1]):
            notice = {"clarify_target":"Which condition would you like to remove? Your other choices are unchanged.",
                      "keep":"I’ll keep the current conditions.", "go":"Choose a course to save it and start the guide.",
                      "yes":"I’ll keep the current conditions.", "chat":"Your current options are unchanged.",
                      "explain":"On each card, open the recommendation details to see which requests are supported and what still needs checking.",
                      "scope":"I can suggest trips in Seoul only.", "partial":"I can’t replace just that stop. Your current course is unchanged.",
                      "complaint":"You can ask for different options or tell me what you’d like to change."}.get(intent, notice)
    elif intent == "switch":
        notice = "서울에서 비슷한 여행을 찾도록 지역만 바꿨어요. 원래 지역의 숙소는 예약하거나 변경하지 않아요."
    # 처음 보내는 요청은 메타 질문이 아닌 경우 기존 여행 그래프에 넘긴다.
    return turn.model_copy(update={"refinements": actions, "question": ""}), {
        "action": intent, "consent_only":consent_only, "message": notice, "outside": outside, "keep": intent in explain or (outside and intent == "more")}
