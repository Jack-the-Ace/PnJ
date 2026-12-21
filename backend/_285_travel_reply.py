"""여행 대화의 후속 조건을 구분하고 검산한 제안을 이번 턴에 맞게 설명한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전과 목록.
[PnJ 적용] 이전 질문·현재 조건·서버 판정에서 대화용 한두 문장과 표정 단서를 만든다.
"""
import os
import re
from datetime import date

from . import _278_topic_model as topic_model


# ‘첫 번째 호텔’과 ‘첫날’을 섞지 않는다. ‘첫날 말고’는 뒤에 실제 날짜가 나올 때만 버린다.
DATE = r"(?:(?:첫째?|둘째|셋째|넷째|다섯째|여섯째|일곱째|마지막|(?:첫|두|세|네|다섯|여섯|일곱)번째)날|\d+일(?:차|째)|[월화수목금토일]요일)"
NUMBER = r"(?:(?:첫|두|세|네|다섯|여섯|일곱|\d+)번째(?!날)|\d+번(?!째))"
TIME_AGAIN = r"다른(?:시각|시간|때)|다음시간|(?:시간대?|시각|타임)(?:만|을|은|를)?(?:다르게|달리|다른|달라|변경)|언제또|anothertime|differenttime"
RECALL = r"아까|전(?:의|에)보|앞서|처음|이전|먼저본|earlier"
ASK_ONLY = r"질문.{0,5}(?:하지|안|말|그만)|더묻지|되묻지|물어보지|안물어|묻지|질문없이|그냥결과|지금조건(?:에서|으로)만"
ACT = r"추가|교체|대신|바꿔|바꾸|제외|삭제|넣|빼|제안|들르|들를|추천|찾아|사진보|대체|취소|add|remove|replace|change"
HOTEL = r"숙소|호텔|숙박|hotel|lodging"
PERIOD = r"아침|오전|점심|오후|저녁|밤"
PROTECTED = r"그대로|지켜|고정|건드리지|건들지|유지|남겨|손대지|그냥두|그냥둘|보존|두면돼|빼지마|빼진말|건드려선안|(?:계획|예정|원래|일정)대로|(?:바뀌|바꾸|변경하|밀리|늦어지)(?:지마|지말|면안|어선안|진않)"
NO_OTHER_DAY = r"(?:다른|딴|나머지)(?:날|일차|요일).{0,12}(?:싫|말|지마|안|제외|불가|필요없|생각은?없|않|원하지)|onlythatday"
STAIRS = r"(?:계단|단차|문턱|층계).{0,14}(?:없|안돼|안되|피하|피해|피할|어려|어렵|힘들|부담|못|불편|불가|곤란|안쓰|안타|안가|금지|싫|쓰지|오르지)|무장애|휠체어|무단차|stepfree|accessible"
WALK_OK = r"(?:걷|도보|걸어|보행|평지).{0,12}(?:괜찮|(?:문제|지장|어려움|부담|무리|불편)(?:은|이|가|은전혀)?없|가능해|할수있|상관없|좋아)"
COMPANION = r"친구|일행|동행|가족|부모|어머|아버|엄마|아빠|할머|할아버|아이|언니|동생|누나|형이|오빠|아내|남편|배우자|자녀|아들|딸이"
WIDER = r"넓|확대|멀리|반경|동네밖|밖으로|멀어도|인근지역|지역밖|거리상관없|(?:지역|동네|구역|거리).{0,6}(?:달라도|달라져도|무관|상관없|아니어도|넘어도)|widen|expand|further"
REENTRY = r"재입실|재입장|다시(?:들어|입장|입실|출입|들어올)|밤늦게들어|심야출입|드나들|늦게입실|심야입실|새벽.{0,5}출입|reenter|reentry|backafter|returnafter"
PREVIEW = r"(?:제안|변경안|미리보기|후보|수정안)(?:만|은보기만)(?:다시)?(?:볼|봐|보고|보여|확인|살펴)|(?:저장|확정|반영)(?:은|을)?(?:하지마|하지말|보류|나중|안할|안해|하지않)|미리보기만"
NOT_VISITED = r"(?:다녀오|방문하|가보|가|먹|마치|들르|끝내|들리|보)(?:진|지는|지|지도|지는아직)않|(?:다녀온|갔던|방문한|먹은)(?:건|거)?(?:아니|아냐)|아직.{0,5}(?:안|못)(?:가|갔|다녀|들|먹|마|방문)"


def corrected(text):
    for token in (DATE, NUMBER, PERIOD):
        text = re.sub(r"(?:"+token+r")(?:에는?|만|은|는|이|가|을|를|으로|로)?(?:말고|아니라|아니고|대신)(?=.{0,12}(?:"+token+r"))", "", text)
    # 가격을 제한하는 ‘말고’는 장소를 바꾸는 말이 아니다. 활동과 별도로 금액 상한을 남긴다.
    text=re.sub(r"((?:\d{1,8}|[일이삼사오육칠팔구])?[천만]?원)(?:보다|을?넘는|이?넘는|초과)(?:더)?(?:비싸|비싼|높은)?(?:곳|데|장소|건|거)?(?:은|는|을|를)?(?:말고|제외해|빼줘|싫어)",r"\1이하",text)
    def korean_minutes(match):
        numbers="영일이삼사오육칠팔구"
        value=numbers.index(match[1] or "일")*10+numbers.index(match[2] or "영")
        return str(value)+"분"
    return re.sub(r"([이삼사오육칠팔구]?)십([일이삼사오육칠팔구]?)분", korean_minutes,text)


def weekdays(text, days):
    result = []
    for name in re.findall(r"([월화수목금토일])요일", text):
        match = []
        for n, day in enumerate(days, 1):
            try:
                weekday = date.fromisoformat(day.get("date") or "").weekday()
            except ValueError:
                continue
            if "월화수목금토일"[weekday] == name:
                match.append(n)
        result.extend(match or [0])
    return result


def outward(text, raw=""):
    """짧은 반응만으로 끝나는 문장은 일정 조회 전에 분리한다. 뒤에 요청이 붙으면 전체를 처리한다."""
    # 상담·안부만 있는 턴을 일정 변경으로 해석하지 않는다. 뒤에 실제 장소 요청이 붙으면 전체를 넘긴다.
    if re.search(r"(?:회의|미팅|수업|면접).{0,9}취소(?:됐|되었)(?:어|어요|네요|대|지|더라|군요|음|거든|잖아)?$",text) and not re.search(
            r"추가|변경|수정|취소해|일정|여행|추천|빼|대신|가자|가고싶|예약|바꿔|시간|어디|카페|할까|넣어|방문|찾아|갈래",text):
        return "예정했던 일이 취소됐군요. 듣고 있어요.", "Your plans fell through. I’m listening.", "listening"
    if not re.search(ACT+r"|장소|근처|식당|숙소|카페|이동|가고싶|찾|일정|쉴곳|계단|약속|어디",text):
        if re.search(r"(?:그냥|조용히|조언.{0,8}말고|위로.{0,8}말고).{0,10}(?:들어|듣기)(?:만)?(?:줘|주|만|바라)",text):
            return "네, 조언이나 질문 없이 들을게요.", "I’ll just listen.", "listening"
        if re.search(r"(?:친구|일행|가족|동행).{0,10}(?:얘기|이야기|고민).{0,6}들어(?:줬|주었|드렸)",text):
            return "곁에서 이야기를 들어 주셨군요.", "You took the time to listen.", "listening"
        if re.search(r"(?:친구|일행|가족|동행).{0,14}(?:힘들|피곤|지쳤|지친|아프).{0,16}(?:나는|난|저는|전).{0,9}(?:괜찮|좋아|좋네|좋았)",text):
            return "함께하신 분과는 달리 지금은 괜찮으시군요.", "It sounds like you’re feeling okay yourself.", "listening"
    if re.search(r"(?:사고싶|구입|구매|제품|상품).{0,24}(?:추천|골라|알려|저렴|저가)",text) and not re.search(
            r"어디|장소|매장|가게|가볼|살수있|곳|여행|카페|숙소|식당|전시|코스|호텔|들르|일정|추가|빼|바꿔|취소|예약|근처",text):
        return "지금 팔고 있는 제품과 가격은 확인하기 어려워요. 여행 중 들를 가게는 같이 살펴볼 수 있어요.", "I can look for places to visit, but I can’t verify products or prices.", "listening"
    if re.fullmatch(r"(?:이제|자|드디어|우리|같이|그럼)*(?:여행(?:을|으로)?)?(?:출발(?:하자|할까|할게|해요|해볼까|해보자|합니다|해줘)?|떠나자|떠나볼까|가보자|letsgo|let'sgo)(?:요|야)?",text):
        return "좋아요, 함께 출발해요!", "Let’s get going!", "letsgo"
    if re.search(r"좋은일|좋은소식|기뻐|기쁘|신나|행복|좋아|기분좋",text) and not re.search(
            ACT+r"|그대로|가고싶|약속|없|아니|아냐|싫|않|걱정|힘들|실망|불안|친구|어제|예전|말고|추천|취소",text):
        # 267의 기쁜 소식 판단과 같은 117·209 기준을 따른다. 단순 호응이나 타인의 소식은 제외한다.
        from . import _117_daily_context as context
        from ._209_voice import good_news
        body=raw or text
        info=context.describe(body)
        event=good_news(body,info)
        if not event and re.fullmatch(
                r"(?:오늘|방금|나|저|에게|한테|는|난|드디어|정말|너무|아주|뜻밖에?|뜻밖의|깜짝|예상밖의|생각지도못한)*(?:좋은일|좋은소식)(?:이|을|도)?(?:생겼|있었|생겨|왔|받았|들었)(?:어|다|어요|네요|지|어용)?",text) and not any(
                info[k] for k in ("others","conditional","user_uncertain")):
            event="surprise" if re.search("뜻밖|깜짝|예상밖|생각지도못",text) else "bright"
        if event=="surprise":
            return "와, 뜻밖의 좋은 소식이네요! 같이 기뻐하고 싶어요.", "What a lovely surprise!", "surprised"
        if event:
            return "좋은 소식이네요! 들려주셔서 고마워요.", "I’m glad to hear your good news!", "bright"
    if not re.search(ACT+"|사진|방문|알려|보여줘.*(?:장소|호텔|시간)|식사|술|여행지|코스.*(?:수정|변경)", text):
        if re.search(r"(웃는(?:얼굴|표정|모습)|미소).{0,5}(?:보자|볼래|보고싶|봐도|보여|부탁|지어)|(?:웃어|미소지어)(?:봐|줘|볼래|주세요|줄수있어|줄수있나요|줄래요?|줄수있을까|주면좋겠어)$", text) and not re.search("말|마|싫|않|사진|동영상|카페|어디|일정|호텔|방문",text):
            return "이렇게요? 😊", "Like this? 😊", "bright"
        if re.search(r"(?:버스|기차|택시|지하철|전철).{0,5}(?:타러가|탔어|타는중|타고있)",text):
            return "이동 중이시군요. 다음에 들를 곳을 살펴볼까요?", "On your way? Shall we check your next stop?", "chat"
        if re.search(r"(?:버스|기차|택시|지하철|전철).{0,6}기다(?:려|리|리는중)", text) and not re.search("얼마|어디|몇분|시간",text):
            return "기다리는 동안 다음 코스를 같이 볼까요?", "Want to check your next stop while you wait?", "chat"
    if re.fullmatch(r"(?:유리야|민아|미아야|준아|친구야)?(?:한번|살짝|활짝|좀|예쁘게)?(?:웃어(?:봐|줘|줄래|볼래|주세요|볼까요|보자)?|미소(?:를)?(?:지어|보여)(?:줘|봐|줄래)?|smile(?:please)?)", text):
        return "이렇게요? 😊", "Like this? 😊", "bright"
    if re.fullmatch(r"(?:나|지금|나지금)?(?:버스|기차|택시|지하철|전철)(?:를|을)?기다리(?:고있어|는중)(?:이야|이에요|요)?", text):
        return "기다리는 동안 다음 코스를 같이 볼까요?", "Want to check your next stop while you wait?", "chat"
    if re.fullmatch(r"(?:그냥|잠깐|조금|우리)*(?:수다|잡담|얘기|대화|이야기)(?:좀|나누자|떨자|하자|할래|해요|할까|하자고|나눌까|해볼까)*", text):
        return "좋아요. 여행하면서 또 가고 싶어진 곳이 있었어요?", "Was there a place you’d love to visit again?", "chat"
    if not re.search(ACT,text) and re.search("어떤|무슨|무엇|뭐",text) and re.search("사면|사야|살까|구입|고를까|골라야|구매",text):
        return "상품을 고르는 건 어려워요. 여행 중 들를 곳은 함께 찾아볼 수 있어요.", "I can help you plan stops, not pick products.", "listening"
    if re.search(r"(?:에대해|에관해|알긴).{0,7}(?:아냐고|아니냐고|아시냐고|아는지)",text) and not re.search(ACT+"|곳|장소|가는법|여행|일정|호텔|카페|식당|이동",text):
        return "그 주제는 자세히 알지 못해요. 여행지와 일정에 관해 도와드릴 수 있어요.", "That’s outside what I know about trips.", "listening"
    if not re.search(ACT, text) and re.search(r"(?:사다|사고싶|사면|구매|쇼핑|입맛|맛있|비싸|저가).{0,20}(?:않|뭐|어때|어느|알아|알려|무슨|어떤)|(?:에대해|에관해|에대해서|에관해서|잘)(?:서)?(?:좀|많이|잘)?(?:알아|아니|아냐|아세요|알고있)", text):
        return "상품 고르는 건 잘 몰라요. 여행지나 이동에 관해선 도와드릴 수 있어요.", "I can help with your journey, not product advice.", "listening"


# WoS 분류는 설명의 초점만 돕는다. 일정 권한, 후보·시각과 사실의 근거는 기존 경로를 거친다.
GUIDE = {
    "택시": ("택시 요금과 대기 시간은 실제 승차 전에 확인해야 해요.", "Please check the fare and wait time before boarding."),
    "지하철": ("막차와 환승은 출발역과 가는 방향에 따라 달라요. 출발 전에 운행 안내를 확인해 주세요.", "Check your station and direction before relying on a transfer or last train."),
    "관광": ("전시나 관광지는 방문일의 운영 시간과 마지막 입장 시간을 확인해 주세요.", "Check opening hours and last entry for your visit date."),
    "식당": ("영업시간 외에 주문 마감과 쉬는 시간도 들르기 전에 확인해 주세요.", "Check last orders and breaks as well as opening hours."),
    "숙소": ("체크인 가능 시간과 늦은 입실 방법은 숙소에 직접 확인해 주세요.", "Check arrival times and late check-in directly with the hotel."),
}


def travel_info(text):
    if re.search(ACT+r"|말고|정정|하지마|다녀왔|예약했|아니|시간만|위치|여기|아까|그대로|후보|보여", text):
        return
    if not re.search(r"알려|궁금|어떻게|어때|궁금|주의|확인|어떤|얼마|언제|몇시|막차|준비|비용|가격|운영|조언|유의|뭘|뭐야", text):
        return
    subjects = [k for k, expr in topic_model.DOMAINS.items() if re.search(expr, text)]
    if len(subjects) != 1:
        return
    # 한 가지 분야가 분명할 때만 설명한다. 모델의 추가 이득이 없으므로 기본은 규칙이고
    # 명시적으로 켜는 비교 실험에서만 같은 주제인지 확인한다. 파일 오류는 규칙으로 복귀한다.
    use_model = os.getenv("PNJ_TOPIC_MODEL","").strip().lower() in {"on","1","true"}
    hint = topic_model.topic_hint(text) if use_model else None
    if hint==subjects[0]:
        return (*GUIDE[hint],hint)
    return (*GUIDE[subjects[0]],"")


def preferences(ctx, text):
    """발화 전체를 저장하지 않고 사용자가 지정한 범위와 명시적으로 정정한 값만 남긴다."""
    if re.search(DATE+r"(?:에|으로|로)?만|그날만|"+NO_OTHER_DAY, text):
        ctx.only_day = True
    if re.search(r"다른날(?:도|로도)괜찮|아무날|날짜상관없|anyday", text):
        ctx.only_day = False
    if re.search(COMPANION,text):
        ctx.companion=True
    if re.search(STAIRS,text):
        ctx.access=True
    if re.search(WALK_OK,text):
        ctx.walking_ok=True
    elif re.search(r"걷.{0,8}(?:힘|부담|어려|못)|보행.{0,6}(?:어려|불편)",text):
        ctx.walking_ok=False
    if re.search(r"화장실|restroom|toilet",text):
        ctx.restroom=True
    if re.search(r"실내(?:만|로|위주|인곳|여야|에서|에화장실|카페|쇼핑|공간|가게|전시)|안에서(?:보|놀|볼|쉴|구경)|비(?:가|를)?(?:안맞|맞지않)|indoorsonly", text):
        ctx.require_indoor=True
    if re.search(r"실외도괜찮|실내아니어도|야외도좋", text):
        ctx.require_indoor=False
    if re.search(r"(?:입장료|비용|요금).{0,6}(?:무료|공짜|없는)|무료(?:만|인곳|인장소)|freeonly", text):
        ctx.free_only=True
    money=re.search(r"(\d{1,8}|일|이|삼|사|오|육|칠|팔|구)?(천|만)?원(?:까지|이내|안|이하|미만|으?로)",text)
    if not money:
        money=re.search(r"(?:예산|상한|최대|한도)(?:은|이|을|는|으로|한도|최대)*(\d{1,8}|[일이삼사오육칠팔구])?(천|만)?원",text)
    if money and any(money.groups()):
        digits="영일이삼사오육칠팔구"
        part=money[1] or "1"
        n=int(part) if part.isdigit() else digits.index(part)
        amount=n*{"천":1000,"만":10000}.get(money[2],1)-int(money[0].endswith("미만"))
        if 0<amount<=1000000000:
            ctx.budget=amount
    if re.search(r"입장료상관없|유료도괜찮|무료아니어도", text):
        ctx.free_only=False
    if re.search(r"(?:기한|제한|마감|까지라는말).{0,5}(?:취소|해제|없애|풀어)|시간상관없",text):
        ctx.latest_end=0
    clock = re.search(r"(오전|오후|저녁|밤|낮)?(\d{1,2}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|열한|열두)시(반|\d{1,2}분)?(전|까지|까진|이전|에다른|엔다른|에약속|쯤|에들|에방문|부턴)",text)
    if clock:
        ampm,hour,minute,suffix=clock.groups()
        names="한 두 세 네 다섯 여섯 일곱 여덟 아홉 열 열한 열두".split()
        value=int(hour) if hour.isdigit() else names.index(hour)+1
        end=30 if minute=="반" else int(minute[:-1]) if minute else 0
        if ampm:
            value=value%12+(0 if ampm=="오전" else 12)
        # 오전/오후가 없는 1~11시는 한쪽으로 추정해 범위를 정하지 않는다.
        if (ampm or value>=12) and 0<value<=23 and 0<=end<60:
            if suffix in ("쯤","에들","에방문"):
                ctx.start_minute=value*60+end
            else:
                ctx.latest_end=value*60+end
    if re.search(ASK_ONLY, text):
        ctx.no_questions = True


def duration(match):
    n, half, minutes, plain = match.groups()
    hours = {"한": 1, "두": 2, "세": 3, "반": .5}.get(n, int(n) if n and n.isdigit() else 0)
    return int(hours*60)+(30 if half else int(minutes or plain or 0))


LENGTH = re.compile(r"(한|두|세|반|\d{1,2})시간(?:(반)|(\d{1,2})분)?|(\d{1,3})분")


def visit_preferences(ctx, text):
    fragment = re.split("말고|대신|아니라|아니고|보다(?:는)?", text)[-1]
    if ctx.activity!="전시":
        ctx.art=""
    elif re.search("회화|그림|미술품|유화|수채화", fragment):
        ctx.art = "회화"
    elif "조각" in fragment:
        ctx.art="조각"
    elif re.search("사진전|사진전시|사진(?:쪽|이좋|으로|이낫|을볼)", fragment):
        ctx.art = "사진"
    elif re.search("종류상관없|아무전시", fragment):
        ctx.art = ""
    # ‘한 시간 전시’의 체류는 보존하고 ‘식사 30분 뒤’의 간격은 264에서 따로 적용한다.
    durations=re.sub(r"(?:\d{1,2}|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)시\d{1,2}분","",text)
    for match in LENGTH.finditer(durations):
        ctx.minutes = duration(match)


def meal_rows(day, rows, label="식사"):
    """일정에 붙은 역할·표기와 같은 방문 ID만 연결한다. 단순 음식점에 붙은 카페를 식당으로 세지 않는다."""
    stops={s["place"]["id"]:s for s in day["stops"]}
    result=[]
    for row in rows:
        stop=stops.get(row["id"])
        if not stop:
            continue
        name=row.get("label","")
        if label!="식사":
            if not re.search({"점심":"점심|중식|브런치","저녁":"저녁|석식","아침":"아침|조식"}[label],name):
                continue
        elif not (re.search("점심|아침|저녁|식사|조식|중식|석식|브런치",name) or
                  stop.get("role")=="meal" or "식사" in stop["place"].get("activities",[])):
            continue
        result.append(row)
    return result


def meal_summary(ctx, day, rows, text, protect=False):
    label=next((label for label in ("점심","아침","저녁") if label in text),"식사")
    meals=meal_rows(day,rows,label)
    names={s["place"]["id"]:s["place"]["name_ko"] for s in day["stops"]}
    ctx.asked_meal=bool(meals)
    ctx.last_query="meal"
    ctx.reference=meals[0]["id"] if len(meals)==1 else ""
    if not meals:
        return f"{ctx.day}일차에는 {label} 일정이 없어요.", f"No meal is listed for that time on day {ctx.day}."
    listing=", ".join(((v.get("from") or "")+" "+names[v["id"]]).strip() for v in meals)
    if protect:
        ctx.protected=list(dict.fromkeys(ctx.protected+[r["id"] for r in meals]))
        return f"{ctx.day}일차 {label} 일정을 지킬게요. {listing} 방문은 그대로예요.", "I’ll keep these stops and times. "+listing
    return f"{ctx.day}일차 {label} 일정은 {listing} 순이에요." if len(meals)>1 else f"{ctx.day}일차 {label} 일정은 {listing} 방문이에요.", f"Day {ctx.day} meals: {listing}."


def conditions(ctx):
    """표시에는 명시한 값만 사용하고 미확인 금액은 만들지 않는다."""
    period=ctx.period
    if ctx.inferred_period and ctx.meal_side=="before" and ctx.meal_anchor:
        period=ctx.meal_anchor+" 전"
    labels=[f"{ctx.day}일차",period,"실내" if ctx.require_indoor else "",ctx.art,ctx.activity]
    if ctx.minutes:
        labels.append(f"{ctx.minutes}분")
    if ctx.free_only or ctx.budget:
        labels.append("무료" if ctx.free_only else f"{ctx.budget:,}원 이하")
    return " ".join(filter(None,labels))


def add_message(req, ctx, view, text):
    """새 제안과 동일 안의 날짜·저녁 보존 확인을 구별한다. 검산 전 시각은 인용하지 않는다."""
    prev = req.context
    slot = view["when"].split("–")[0]
    name = view["after"]
    day = str(view["day"])+"일차"
    if req.lang == "en":
        return f"{name} fits at {slot} on day {view['day']}. Your original visits keep their times."
    if prev.topic == "add" and prev.activity == ctx.activity and prev.pending == "add_offer":
        if prev.day != ctx.day:
            return f"{day}로 다시 보니 {slot}에 {name}에 들를 수 있어요."
        if ctx.dinner and "저녁" in text and re.search(PROTECTED,text):
            dinners=[s["from"] for s in view["course"]["days"][ctx.day-1]["slots"]
                     if s["status"]=="visit" and "저녁" in s.get("label","") and s.get("from")]
            clock=dinners[0]+" " if len(dinners)==1 else ""
            return f"{clock}저녁 시각은 그대로 둘게요. {slot}에 들를 수 있어요."
        if ctx.minutes and prev.minutes!=ctx.minutes:
            return f"{slot}부터 {ctx.minutes}분 동안 {name}에 들를 수 있어요."
        if ctx.latest_end and prev.latest_end!=ctx.latest_end:
            deadline=f"{ctx.latest_end//60:02}:{ctx.latest_end%60:02}"
            return f"{deadline}까지 마칠 수 있어요. {view['when']}에 {name}에 들르는 안이에요."
        if ctx.meal_anchor and ctx.meal_side!=prev.meal_side:
            side="뒤" if ctx.meal_side=="after" else "전"
            return f"{ctx.meal_anchor} {side}에만 시간을 찾아봤어요. {slot}에 {name}에 들를 수 있어요."
        if re.search(r"(?:전부|모두|기존|원래|다).{0,8}(?:두면|유지|그대로|지켜)", text):
            return f"기존 방문을 전부 지키고 {slot}에 {name}만 추가하는 안이에요."
        if re.search(DATE, text):
            return f"네, {day}만 볼게요." if ctx.only_day else f"{day}에 맞춰 봤어요."
        if ctx.choice != prev.choice:
            if re.search(RECALL+"|"+NUMBER, text):
                return f"다시 확인했어요. {slot}에 {name}에 들르는 안이에요."
            return f"그럼 {slot}에 {name}에 들르는 건 어때요?"
        return f"{slot}에 들르는 안이 지금 조건에 맞아요."
    if prev.topic=="add" and prev.activity and prev.activity!=ctx.activity:
        return f"{ctx.activity} 쪽으로 다시 봤어요. {day} {slot}에 {name}에 들러 볼까요?"
    after = view.get("insert_after")
    start = f"{after} 다음에 " if after else f"{day} {slot}에 "
    return f"기존 방문을 모두 지킬 수 있어요. {start}{name}에 들러 볼까요?"


def info_on_day(text, current, ctx=None):
    """일정에서 확인한 지점과 구간만 설명한다. 부분 이름은 한 곳으로 좁혀질 때만 쓴다."""
    if re.search(r"(?:취소|환불)(?:조건|규정|방법|수수료|약관)|(?:호텔|숙소).*취소가능", text):
        return "예약처의 취소 기한과 수수료를 먼저 확인해 주세요. 여기서는 예약을 취소하지 않아요.", "Check the deadline and cancellation fees with the booking provider. No booking was cancelled.", "guide"
    if not re.search(ACT+"|드나들|재입실|재입장|다시들어|늦게입실|심야입실|새벽출입|심야출입",text) and re.search("자정|새벽|심야|한밤|다음날",text) and re.search("클럽|숙소|호텔|복귀|귀환|외출|입장|입실",text):
        return "자정 이후 운영이나 복귀 가능 여부는 확인이 필요해요. 숙소에도 늦은 출입 방법을 확인해 주세요.", "Please check opening hours and late entry with the venue and hotel.", "guide"
    if re.search(ACT+r"|예약|문의|후보|숙소|호텔|전시|알고싶은게아니", text):
        return
    # ‘2만원까지, 시간은 그대로’의 상한은 방문 사이의 구간 끝점이 아니다.
    if re.search(r"(?:(?:천|만|\d)원|예산|비용)(?:까지|이하|이내)",text) and not re.search("소요|이동시간|얼마나",text):
        return
    if re.search(r"(?:까지|사이|부터|거기|근처).*(?:시간|여유|남나|얼마나)",text):
        # 함부로 두 지점을 택하거나 실제 소요 시간을 단정하지 않는다.
        pair=[]
        for stop in current["stops"]:
            place=stop["place"]
            name=re.sub(r"\s+","",place["name_ko"])
            if name in text:
                pair.append(place["id"])
        if len(set(pair))==2:
            for leg in current.get("legs",[]):
                if (leg.get("from_id"),leg.get("to_id"))==tuple(pair) and leg.get("travel_min") is not None:
                    estimate=leg["travel_min"]
                    return f"일정에서 이 구간의 이동은 약 {estimate}분으로 잡았어요. 실제 소요 시간은 달라질 수 있어요.",f"Allow about {estimate} min for the scheduled transfer. Actual time may vary.","guide"
        return "해당 구간의 여유 시간과 실제 이동시간을 확인하기 어려워요. 원래 일정은 그대로예요.", "I can’t verify the time between those stops.", "listening"
    if re.search(r"위치|가는길|길안내|길알려|주소|어디있|어딨어|어떻게가|어딘데|어디쯤", text):
        found=[]
        for stop in current["stops"]:
            place=stop["place"]
            name=re.sub(r"\s+","",place["name_ko"])
            if name in text or any(name[i:] in text for i in range(1,len(name)-2)):
                found.append(place)
        if len(found)==1 and found[0].get("address"):
            if ctx is not None:
                ctx.reference=found[0]["id"]
                ctx.last_query="address"
            label=found[0]["name_ko"]+" · "+found[0]["address"]
            return "일정에 있는 곳의 주소예요. "+label, "Address on this trip: "+label, "guide"
        return "일정에서 말씀하신 곳의 위치를 한 곳으로 확인하기 어려워요.", "I can’t verify that location in the itinerary.", "listening"


def through_visit(text, visits, stops):
    """명시적으로 끝난 방문을 한 곳 찾는다. 가정·예정·부정에는 완료 표시가 없다."""
    if re.search(r"가정|만약|예정|계획|다면|더라면|일때|치면|한다면|가면|끝나면|오면|진않|지않|아니|안봤|못봤",text):
        return ""
    marker=re.search(r"(?:다봤|다녀왔|방문했|끝냈|마쳤|끝났|보고왔|다먹었|먹고나왔|다돌았)",text)
    if not marker:
        return ""
    before=text[:marker.start()]
    ids=[]
    for stop,row in zip(stops,visits):
        name=re.sub(r"\s+","",stop["place"]["name_ko"])
        if (row["label"] and row["label"] in before or name in before or
                any(name[i:] in before for i in range(1,len(name)-3))):
            ids.append(row["id"])
    return ids[0] if len(ids)==1 else ""


def find_visits(text, rows, stops):
    """현재 일차의 실명, 줄여 부른 지명, 활동 이름 순으로 연결한다. 후보 여럿은 그대로 돌려준다."""
    hits=[]
    for slot,stop in zip(rows,stops):
        place=stop["place"]
        title=re.sub(r"\s+","",place["name_ko"].casefold())
        tags=set(place.get("activities",[]))
        fragments=set(s for s in re.split(r"\s+",place["name_ko"].casefold()) if len(s)>=3)
        fragments.update(title[i:] for i in range(1,len(title)-3))
        tokens={title}|fragments
        if any(t and t in text for t in tokens):
            hits.append(slot["id"])
            continue
        if slot.get("label") and slot["label"] in text:
            hits.append(slot["id"])
        elif "식사" in tags and re.search(r"식사|밥먹|먹는곳|식당|먹고|맛집",text):
            hits.append(slot["id"])
        elif "산책" in tags and re.search("산책|공원",text):
            hits.append(slot["id"])
        elif tags.intersection({"카페","숙박","클럽","전시"}) and any(t in text for t in tags if len(t)>1):
            hits.append(slot["id"])
    return list(dict.fromkeys(hits))


def schedule_read(ctx, text, day, rows):
    """정보를 묻는 말에 현재 일정으로 답한다. 확인되지 않은 시설·실시간 정보를 만들어내지 않는다."""
    # 내비게이션에 주소를 입력하는 것은 일정에 장소를 넣으라는 동작이 아니다.
    if re.search(r"주소|위치|좌표",text) and re.search("내비|네비|길찾기|지도앱|지도에",text) and not re.search("일정|코스|방문|추가",text):
        text=re.sub(r"(?:넣|입력|등록|저장)","",text)
    if re.search(HOTEL+"|체크인|입실|프[런론]트|리셉션",text) or ctx.last_query=="stay" or (
            ctx.topic=="stay" and re.search("데스크|야간직원|예약하(?:진|지|지는)(?:마|말|않)",text)):
        if re.search(r"(?:방|예약|숙소|호텔).{0,13}(?:아니|아냐|(?:지|진|지는)(?:마|말)|안해|안할|않|생각없)",text) and not re.search("사진|변경|교체|바꾸|바꿔",text):
            ctx.last_query="stay"
            return "예약은 하지 않아요. 숙소와 일정은 그대로예요.", "I haven’t made a booking or changed your stay.", "listening"
        if re.search(r"프[런론]트|리셉션|데스크|직원.{0,6}(?:상주|야간|계속|있)",text):
            ctx.last_query="stay"
            return "그 숙소의 심야 프런트 운영은 확인되지 않아요. 늦게 도착한다면 입실 방법을 미리 문의해 주세요.", "Overnight reception is unverified. Ask the hotel about late check-in.", "guide"
        if re.search(r"(?:호텔|숙소|숙박).{0,10}(?:"+PROTECTED+r")",text) and not re.search("사진|다른|추가|대신|바꿔|보여",text):
            ctx.last_query="stay"
            ctx.selected=ctx.pending=""
            return "지금 숙소를 그대로 둘게요. 예약도 건드리지 않아요.", "Your current stay and bookings are unchanged.", "listening"
        if not re.search(ACT+"|"+REENTRY,text) and re.search("들어가|들어갈|입장|체크인|입실",text) and re.search("언제|부터|몇시|가능한시간",text):
            # 예약 가능 시간과 시간표의 예정 시각은 별개다.
            arrivals=[v for v in rows if "체크인" in v.get("label","") and v.get("from")]
            ctx.last_query="stay"
            prefix=""
            if len(arrivals)==1 and not ctx.selected:
                ctx.reference=arrivals[0]["id"]
                hotels=[s["place"] for s in day["stops"] if s["place"]["id"]==ctx.reference]
                published=re.search(r"체크인\s*([0-2]\d:[0-5]\d)",hotels[0].get("hours") or "") if len(hotels)==1 else None
                if published and int(published[1][:2])<24:
                    prefix=f"{hotels[0]['name_ko']}의 공개 체크인 시각은 {published[1]}, "
                prefix+=f"{ctx.day}일차 체크인 예정은 {arrivals[0]['from']}예요. "
            return prefix+"실제 입실 가능 시각은 숙소에 확인해 주세요.","Please confirm actual check-in hours with the hotel.", "guide"
    if re.search(r"추가|교체|바꿔|바꾸|빼|제외|삭제|취소해|지워|생략|대체|보태|편의점|들를|넣|그대로|추천|건너뛰|약속.{0,5}지켜|대신|가고싶",text):
        return
    if re.search(r"예약.{0,10}(?:여기서|대신|해주|되는지|어떻게)|예약해줘",text) and not re.search("이미|했|됐|돼|하지마|사진",text):
        ctx.last_query="stay"
        return "여기서는 빈방 확인이나 실제 예약을 할 수 없어요. 날짜와 요금을 숙소에 확인해 주세요.", "I can’t book rooms or check availability. Contact the hotel directly.", "guide"
    if re.search("체크인|입실|외출|재입장|드나들|출입",text) and not re.search("이미|(?:입실|체크인|예약)했|됐|완료|사진|첫번째|두번째|번호텔|다시들어|주소|그후|대신",text):
        if ctx.last_query=="stay" or re.search("야간|가능할|심야|늦|해도|시간|언제|몇시|밤|새벽|어떻게",text):
            if ctx.last_query=="stay" and "외출" in text:
                return "외출 전에 프런트 운영 시간과 출입 방법을 확인해 두세요.", "Ask reception about late re-entry before going out.", "guide"
            ctx.last_query="stay"
            hotel=next((s["place"]["name_ko"] for s in day["stops"] if "숙박" in s["place"].get("activities",[])),"숙소")
            return f"{hotel}에 도착 예정 시각을 알려 주세요. 체크인 마감과 심야 입실 방법은 직접 확인해야 해요.", "Check the check-in deadline and late entry with the property.", "guide"
    if re.search(r"붐빌|혼잡|사람많|한산할|대기줄|줄.{0,8}(?:길|서야|서나|서니|기다|오래)|대기.{0,6}(?:얼마|오래|길)",text):
        return "실제 혼잡도와 대기 시간은 확인되지 않아요. 방문 직전에 운영처 안내를 확인해 주세요.", "I can’t verify live crowds or queues.", "listening"
    if re.search(r"(?:숙소|호텔).*(?:돌아|다시(?:오|가)|복귀|귀가).*(?:방법|법|가는길|어떻게|거리|시간|교통|걸려|걸리|얼마|몇분)",text):
        ctx.last_query="stay"
        legs=[leg for leg in day.get("legs",[]) if leg.get("return")]
        if len(legs)==1 and legs[0].get("travel_min") is not None:
            estimate=legs[0]["travel_min"]
            return f"일정상 숙소 복귀는 약 {estimate}분이에요. 심야 교통편은 따로 확인해 주세요.", f"Allow about {estimate} min for the return leg. Check late transport.", "guide"
        return "이날 숙소로 돌아가는 경로는 확인하기 어려워요. 귀환 교통편과 입실 시각을 확인해 주세요.", "The return route isn’t confirmed. Check transport and check-in.", "guide"
    if re.search(r"택시|막차|지하철",text) and re.search("타야|이용해야|갈수|운행해|다닐까",text):
        return "실제 운행 여부는 알 수 없어요. 출발 전에 해당 구간의 교통편을 확인해 주세요.", "Please check current transport availability before leaving.", "guide"
    if re.search(r"(?:문을?|몇시에?|언제|지금|오늘).{0,8}(?:열어|여는|닫|마감|영업|입장|개장|입관)|"
                 r"(?:입장|개장|영업|폐장|입관)(?:은|이)?(?:시간|몇시|언제)|openinghours|whencanienter",text):
        if re.search(HOTEL+"|외출|입실|프런트",text):
            return "심야 출입과 프런트 운영은 숙소에 확인해 주세요.", "Check late re-entry with the hotel.", "guide"
        matches=find_visits(text,rows,day["stops"])
        if len(matches)==1:
            ctx.reference=matches[0]
            ctx.last_query="time"
            place=next((s["place"] for s in day["stops"] if s["place"]["id"]==ctx.reference),{})
            if place.get("hours"):
                label = place["name_ko"]+" · "+place["hours"]
                return (f"공개 운영 안내예요. {label}. 방문일 입장 가능 여부는 현장에 확인해 주세요.",
                        f"Listed hours: {label}. Please verify admission on your date.", "guide")
        return "일정에 적힌 방문 시각은 영업시간과 달라요. 방문일의 실제 운영은 해당 장소에 확인해 주세요.", "Visit times are planned. Check opening hours directly with the venue.", "guide"
    # ‘거기’가 가리키는 직전 안내 지점을 같은 날의 실재 방문 ID 하나와 다시 대조한다.
    if ctx.last_query in ("address","time","meal") and ctx.reference and re.search("거기|그곳|그장소|그지점",text) and re.search("주소|위치|지도",text):
        matches=[s["place"] for s in day["stops"] if s["place"]["id"]==ctx.reference]
        if len(matches)==1 and not re.search("근처|주변|옆|다른|다음",text) and not any(
                re.sub(r"\s+","",s["place"]["name_ko"]) in text for s in day["stops"] if s["place"]["id"]!=ctx.reference):
            place=matches[0]
            if place.get("address"):
                label=place["name_ko"]+" · "+place["address"]
                return "일정에 있는 곳의 주소예요. "+label,"Address on this trip: "+label,"guide"
            return place["name_ko"]+"의 주소는 일정에 없어요. 지도에서 장소명으로 확인해 주세요.", "No address is listed. Search the map for "+place["name_ko"]+".", "guide"
    if re.search("첫방문|시작하|언제시작|몇시부터|처음에어디|첫장소|첫일정|언제출발|어디부터|맨먼저|첫번째장소|(?:맨|제일|가장)?처음.{0,5}(?:가는곳|들르|어디|방문)",text):
        if not rows:
            return "이날은 시각이 정해진 방문이 없어요.", "There is no timed visit on this day.", "listening"
        start=rows[0].get("from") or ""
        visit=next((s["place"] for s in day["stops"] if s["place"]["id"]==rows[0]["id"]),None)
        if not visit:
            return "첫 방문지를 확인하기 어려워요.", "The first visit is unconfirmed.", "listening"
        ctx.last_query="address"
        ctx.reference=visit["id"]
        name=visit["name_ko"]
        return f"{ctx.day}일차는 {start} {name}에서 시작해요.",f"Day {ctx.day} starts at {name} {start}.","guide"
    next_stop=re.search(r"(?:다녀오면|나와서|이후|거쳐서|다음|다음엔|그담|먹고|하고나서|뒤에|다음에|마치고).*(?:어디|있어|누구|뭐|남아|가나|남았|또가|바로.{0,6}일정)|식사하고가는곳",text)
    leg_query=re.search("멀어(?!도)|거리.{0,5}(?:얼마|멀|몇|알려)|거리좀|사이에얼마|이동시간|걸리|걸려|소요시간",text)
    if not next_stop and not leg_query:
        return
    mentioned=find_visits(text,rows,day["stops"])
    if not mentioned and ctx.reference and re.search("그담|그다음|거기|그곳",text):
        mentioned=[ctx.reference]
    if next_stop and len(mentioned)==1:
        index=next((i for i,v in enumerate(rows) if v["id"]==mentioned[0]),-1)
        if index>=0:
            ctx.reference=mentioned[0]
            ctx.last_query="next"
            if index+1==len(rows):
                return f"{ctx.day}일차의 마지막 방문이에요. 그 뒤엔 정해진 방문지가 없어요.",f"That’s the last visit on day {ctx.day}.","guide"
            name=day["stops"][index+1]["place"]["name_ko"]
            t=rows[index+1].get("from") or ""
            return f"다음은 {t}에 {name}에 들러요." if t else f"다음은 {name}에 들러요. 시각은 미정이에요.",f"The next stop is {name} {t}.","guide"
    if leg_query:
        ctx.last_query="distance"
        if len(mentioned)==2:
            for leg in day.get("legs",[]):
                if (leg.get("from_id"),leg.get("to_id"))==tuple(mentioned) and leg.get("travel_min") is not None:
                    minutes=leg["travel_min"]
                    return f"일정에서 이 구간은 약 {minutes}분으로 잡았어요. 실제 시간은 달라질 수 있어요.",f"Allow roughly {minutes} min. Actual time may differ.","guide"
        return "지금 일정에서 두 곳을 잇는 구간의 이동시간을 확인하기 어려워요.", "There’s no confirmed travel time for that leg.", "listening"
    return "이날 일정에서 기준이 되는 방문을 한 곳으로 좁히기 어려워요. 어느 방문 다음을 볼까요?", "Which stop should I look after?", "asking"
