"""여행중 수정의 요청 동작과 보존 범위. 입력은 공백을 줄인 한 턴, 출력은 동작·방문 종류다.

[수업 기반] 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 94~110행의 조건 분기.
[PnJ 적용] 264에서 후보를 고르기 전에 의도를 나눈다. 사실 판단과 저장은 266·260이 맡는다.
"""
import re

# 주목할 대상은 마지막으로 원하는 활동이다. 앞의 'A 말고', 'A 다음'을 새 장소로 오인하지 않는다.
TYPES = {
    "치킨집": r"치킨(?!까스|가스|샌드위치|버거|샐러드)|통닭|friedchicken",
    "고깃집": r"고[깃기](?:집|식당|구이)?|삼겹살|목살|한우|갈비집|소고기|돼지고기|바비큐|barbecue|bbq|steakhouse",
    "국밥집": r"국밥(?:집)?|gukbap",
    "카페": r"커피|카페|찻집|차한잔|coffee|cafe",
    "빵집": r"베이커리|빵집|제과점|bakery",
    "편의점": r"편의점|conveniencestore",
    "전시": r"전시|박물관|미술관|갤러리|그림전|회화전|사진전|조각전|museum|exhibition|gallery",
    "체험": r"체험|공방|원데이클래스|workshop",
    "수영": r"수영장|수영하|수영은|swimming",
    "쇼핑": r"쇼핑|백화점|shopping",
    "디저트": r"디저트|아이스크림|케이크|dessert|icecream",
    "와인바": r"와인바|winebar",
    "주점": r"맥주집|주점|호프집|술집|맥주펍|맥주.{0,8}바[를에만]|beerpub",
    "산책": r"산책|공원|walk|park",
    "식사": r"식당|밥집|맛집|밥(?:먹|도|은|을|한)|식사|restaurant|lunch|meal",
}
PROTECT = (r"(?:제외|삭제|취소|제거|생략|포기|빼|빼내|빼놓|빼는|빼고|빼야|빼기|빼지|빼진|빼면|뺄|뺀|빼놓을|빠지|빼버리|줄이|없애|건너뛰)"
           r"(?:[^.!?]{0,11}?(?:없이|없게|없도록|말고|말아|않|않고|아니|아냐|아닙|아뇨|아님|원치|금지|안돼|싫|거절|말자|마세요|하지마|진마|지마|안했|한적없|불가|않아도|필요없|안되|못해|해야만|야만|야해|야돼|야하|야되|야갈|거나|없이는|없어야|없나요)|야|려고하진)"
           r"|(?:절대|안|못)(?:빼|지우|제외|삭제|건너뛰)|(?:그대로|남겨두|남기고|몽땅살리|빠지는거없이|지켜줘|빼면안|모두유지|다유지|전부유지|전부살|꼭가야|그냥두|다갈|다가고|다들르|빠짐없이|하나도빠지|손대지|유지한채|유지하면서)"
           r"|(?:without|donot|don't|never|no)(?:any|ever)?(?:remov|delet|skip|replac|drop|cancel)|keep(?:every|all|the|my)")
REMOVE = r"빼|제외|삭제|생략|빼버|제거|취소|없애|건너뛰|지워|skip|remove|drop|delete"
INSERT = (r"추가|끼워|끼울|한칸더|하나더|한데더|들른뒤|(?:도|하나)더|가고싶은데|껴[줘넣]|삽입|넣|보태|늘려|한(?:곳|군데|번|집|개|끼|잔)만?더|"
          r"더(?:갈|가(?!까)|들|방문|다녀|먹|마시|갈까|구경|넣|보고)|(?:도|만|좀)(?:갈|가[고자볼]|다녀|들[를르렀려]|먹|넣|가능)|"
          r"(?:들렀다가|들르(?!는곳|는장소)|들릴|들를|들려|들러|거쳐|경유|먹을시간|시간(?:을)?내|들렀다)|"
          r"add|another|onemore|fitin|squeeze|insert|stopby|also(?:go|visit|eat)")
SWAP = r"교체|바꾸|바꿔|대체|변경|대신|갈아|옮기|교환|말고.{1,14}(?:으?로|갈래)|빼고.+(?:으로|로|가자)|replace|swap|instead|switch"
NO_ADD = r"(?:추가|넣|끼워|들르|보태|더가)(?:하|해)?(?:지|지는|진|는건)?(?:마|말|않|안해|싫|아니)|안넣|(?:don't|donot|no)add"
ONLY = r"있는지만|가능(?:한지|한지만|여부|할지|한가만)|여부만|되는지만|갈수있는지|시간(?:이)?되나만|그냥(?:물어|궁금)|건드리지마|답만|확인만|알려만|just(?:ask|check|tell)|onlycheck"
MEAL_INFO = r"(?:식사|고기|맛집|밥|먹|식당|restaurant|meal).*(?:어디|언제|뭐야|어느|보여|알려|where)|where.*(?:eat|meal|restaurant)"
AFTER_FIRST = re.compile(r"(?:첫(?:번째)?|1번(?:째)?)(?:방문(?:지)?|장소|일정)(?:이?끝난|을?마치고)?(?:뒤|다음|직후|후)|after(?:the)?first(?:stop|visit)")
ADD_FIRST = re.compile(r"(?:제일|맨|가장)먼저|맨앞|첫(?:번째)?(?:코스|방문|일정|장소)(?:으로|로|앞|전)|as(?:the)?first")

# 식사와 산책은 새 활동일 수도, 이미 있는 두 방문 사이의 경계일 수도 있다.
# [PnJ 적용] 264가 앞뒤 관계를 일차의 실제 방문과 대조한다. ‘먹고 싶다’는 ‘먹고 나서’와 다르다.
ANCHOR = re.compile(
    r"(?P<label>아침|점심|저녁|조식|중식|석식|식사|밥|산책|전시|카페)"
    r"(?:식사|밥|시간)?(?:이|가|을|를|은|는|하고)?(?:바로)?"
    r"(?P<side>(?:먹기|하기|먹으러가기|시작하기)?(?:직전|이전|전(?!시))|앞에|"
    r"직후|이후|후|끝나(?:고|면)|끝난(?:뒤|다음|후)|마치고|마친(?:뒤|다음|후)|"
    r"먹고(?!싶|있|왔|나왔)(?:나서|난뒤|난다음)?|먹은(?:뒤|다음|후)|뒤에?|다음에?(?!날))")
DELAY = re.compile(r"(?:(한|두|세|반|\d{1,2})시간(?:반)?|(\d{1,3})분)(?:쯤|정도|가량|좀)?(?:지나|지난|있다|있다가|후|뒤|늦게)")


def relative_stops(text):
    """수식하는 구간만 분리하여 시간·활동 분류가 서로 덮어쓰지 않게 한다."""
    anchors=[]
    def extract(match):
        label=match["label"]
        label={"조식":"아침","중식":"점심","석식":"저녁","밥":"식사"}.get(label,label)
        side="before" if match["side"].endswith(("전","앞에")) else "after"
        anchors.append((label,side))
        return ""
    body=ANCHOR.sub(extract,text)
    return anchors,body


def has(pattern,text):
    return bool(re.search(pattern,text))


def kind_of(text):
    text=re.sub(r"(?:산책|식사|카페|고깃집|일정|전시|방문수|예약)(?:은|는)(?:그대로|유지해|건드리지)[가-힣]*$","",text) if re.search("바꿔|변경|교체",text) and "그대로" in text else text
    fragment = re.split("말고|대신|빼고|아니라|다음에|이후에|앞에|뒤에|beforethe|insteadof",text)[-1]
    # ‘공원에 다녀오고 식당 추가’의 공원은 기준 방문이다. 뒤에 새 업종이 나올 때만 그 부분을 읽는다.
    next_activity = re.split("다녀오고(?!싶)|다녀와서|갔다가|보고나서|에서나와", fragment)[-1]
    if next_activity != fragment and any(re.search(pattern, next_activity) for pattern in TYPES.values()):
        fragment = next_activity
    # '고기 식당'처럼 포괄 분류가 붙어도 구체적인 요구를 보존한다.
    matches = [(m.start(),name) for name,pattern in TYPES.items() if name!="식사" for m in re.finditer(pattern,fragment)]
    if matches:
        return max(matches)[1]
    if re.search(r"(아침|점심|저녁|조식|석식)(?:밥)?(?:을|도|만|한끼|하나|한번|식당|식사|추가|넣)",fragment):
        return "식사"
    return "식사" if has(TYPES["식사"],fragment) else ""


def veto_removal(text):
    """제외의 부정·정정·가정은 원안 보호다. 제안 생성 직전에도 이 조건을 대조한다."""
    return has(r"(?:"+REMOVE+r"|뺀|뺄|지운|없앤).{0,16}(?:아니|아냐|아뇨|아닙|아님|아닌|싫|원치|철회|곤란|생각이없|맘이없|마음이없|좀그런|안할|안하려|취소해|절대안|진마|지마|않|필요없|한적없|없이는|없이|말자|마세요|거절|못해|안했|안돼|안되|하지마|금지)",text) or has(
        r"(?:못|안|절대안|절대못|말한적없).{0,2}(?:"+REMOVE+r")|(?:안|못)(?:갈|가)(?:수도|면)|(?:나머지|기존|전부|모두|다).{0,6}(?:남겨|보존|그대로|유지)(?!하고.{0,5}빼)", text) and not has(r"만(?:빼|삭제|제외|취소|건너뛰)",text)


def operation(text):
    """실행과 조회를 구분한다. 가정·부정·정정 중인 삭제 표현만으로 방문을 줄이지 않는다."""
    text=re.sub(r"[’‘]","'",text)
    kind=kind_of(text)
    if not kind and has("밥은그다음|밥은그뒤",text):
        return "add","식사"
    if has(REMOVE,text) and veto_removal(text) and not has(INSERT,text) and not has("바꿔|교체|대신",text):
        if kind and has("그뒤|그다음|이후|앞에|전에",text):
            return "add",kind
        return "hold",kind
    if has(r"(?:없애|지우|뺄|빼|제외|취소|삭제).{0,10}(?:아니|아냐|없어|없다|한적없|하지말|싫어|안했)",text) and not has(INSERT,text):
        if kind and has("그뒤|그다음|이후|앞에|전에",text):
            return "add",kind
        return "hold",kind
    if has(r"(?:추가|넣|보태|들르).{0,4}(?:지마|지말|필요없|하지않|안해|는건아니)",text) and not has(r"대신|말고.{1,12}(?:추가|바꿔|넣|교체)",text) and not has(MEAL_INFO,text):
        return "hold",kind
    if has(r"(?:빼지|삭제하지|건너뛰지|지우지|제외하지)(?:는|도)?(?:마|말|않|못)",text) and not has(INSERT,text) and not has(SWAP,text):
        return "hold",kind
    if has(r"(?:만)?없이(?:진행해|가자|갈게|가고싶어)",text) and not has("제외|빼|변경|삭제|취소|교체|추가|혼잡|사람|술|음주|예약|숙소|사진",text):
        return "remove",kind
    omit=has(REMOVE,text)
    keep=has(PROTECT,text)
    swap=has(SWAP,text)
    add=has(INSERT,text)
    if add and has(r"(?:두|세|[2-9])(?:군데|곳|개소)|두장소|twostops",text):
        return "clarify",""
    if has(r"추가말고|넣지말고|추가가아니라|아니.{0,16}(?:교체|바꿔)",text):
        add=False
    if has(r"(?:교체|변경|바꾸|바꿔|대체)(?:하지|지|가)?(?:말|마|않|없이|아니)|대신이아니라",text):
        swap=False
        keep=True
    if has(r"다른(?:데|곳|장소)는?안넣|추가.{0,3}(?:안해도|필요없)",text):
        add=False
    if has(r"(?:변경|수정)(?:하지마|하고싶지않)|(?:그냥|지금은)?이대로(?:가자|갈래|하자)|아직모르|다음에생각|하(?:다|려다)말았",text):
        return "hold",""
    if has(r"(?:그거|그곳|그건|그장소).*(?:다른|딴).*(?:바꾸|바꿔|교체)",text) and keep:
        return "clarify",kind
    if has(r"(?:추가|넣|더들르).{0,5}말고.{0,12}(?:교체|바꿔|변경)",text):
        return "replace",kind
    if has(ONLY,text) and kind and add:
        return "info",kind
    if has(NO_ADD,text) and not swap and not has("아니지.*(?:더|추가|넣)",text):
        if has(MEAL_INFO,text):
            return "info","식사"
        if not omit or keep:
            return "hold",kind
        add=False
    if has(r"빼야겠(?:어|다|네요)|제외해야겠|삭제해야겠",text) and not veto_removal(text):
        return "remove",kind
    if has(r"(?:빼야|제외해야|취소해야|포기해야|지워야|빼면|뺀다면|제외한다면)",text):
        return ("add" if kind and has("갈|먹|들르|추가|가능|가려|넣|가고",text) else "hold" if keep else "clarify"),kind
    if has(r"그(?:거|곳|집|쪽|건).*바꿀까",text) and keep and not kind:
        return "clarify",kind
    if has(r"빼지말고|하나도안빼|빼는곳없이|빠지는곳없이",text) and kind and not swap:
        return "add",kind
    if not keep and has(r"(?:빼고|제외하고|건너뛰고)(?:바로|그냥)?(?:호텔|숙소|집|귀가|돌아)",text):
        return "remove",""
    if has(r"빼고|대신|바꾸|바꿔|교체|변경|replace|swap",text) and swap and not (
            keep and add and not has("말고.{0,10}바꿔|추가말고",text)):
        return "replace",kind
    if add or (keep and kind and has("도가|더|가자|갈|먹을시간|먹을여유|마실|마시|들르|가능|추가",text)):
        return "add",kind
    if omit:
        return ("hold" if keep or has(r"(뺀다|빼라|빼달|삭제하|제외하).*(?:안했|아니|않|없)|제외되|취소됐|취소된|되돌",text) else "remove"),kind
    if has(MEAL_INFO,text):
        return "info","식사"
    if has("시간만|시간.{0,5}(?:늦|당겨|옮|미뤄)|늦춰|분(?:만)?미뤄|reschedule",text):
        return "time",kind
    if keep and not kind:
        return "hold",kind
    return "unknown",kind
