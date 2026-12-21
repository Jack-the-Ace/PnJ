"""[수업 기반] 01_Python/01_basic.py 69~83행의 사전과 목록, 08/02 조건 분기 94~110행.
[PnJ 적용] 수다 한 턴에서 질문 대상과 선택 기준을 갱신한다. 원문·일정·도구 권한은 받지 않는 기억이다.
"""
import re
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from . import _278_topic_model


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str = Field(default="", max_length=24, pattern=r"^[가-힣a-zA-Z0-9 ]*$")
    budget: str = Field(default="", pattern=r"^(?:[0-9]{1,8}(?:[.][0-9]{1,2})?[천만]?원)?$")
    traits: list[Annotated[str, Field(max_length=12)]] = Field(default_factory=list, max_length=12)
    details: dict[Annotated[str, Field(pattern=r"^[0-9]{1,3}$")], Annotated[str, Field(max_length=16)]] = Field(default_factory=dict, max_length=6)
    shopping: bool = False
    asked: bool = False
    declined: bool = False


# 실제 판매 정보와 구분한 비교 방법. 조건을 문장과 일대일로 연결하지 않는다.
GUIDE = {
    "와인": ("병 뒷면의 당도와 알코올 도수를 같이 보세요", "같은 용량끼리 비교하고, 단맛은 색보다 당도 표시로 골라 보세요"),
    "사진": ("먼저 담고 싶은 곳을 화면에서 눌러 초점을 맞춰 보세요", "빛을 등지고 찍은 사진과 옆에서 빛을 받은 사진을 비교해 보세요"),
    "기념품": ("받는 분이 자주 쓸 만한 작은 소품부터 살펴보세요", "엽서나 책갈피라면 가방에 부담이 적어요"),
    "커피": ("원두 설명의 산미와 쓴맛을 비교해 보세요", "카페인이 부담된다면 디카페인인지 확인해 보세요"),
    "차": ("향을 먼저 비교하고 시음할 수 있는지 살펴보세요", "카페인 표시와 한 잔 분량을 확인해 보세요"),
    "이어폰": ("오래 낄 땐 귀에 닿는 모양과 무게를 먼저 보세요", "통화가 잦다면 마이크 녹음 샘플도 들어 보세요"),
    "신발": ("발가락 앞에 여유가 있고 뒤꿈치는 들리지 않는지 보세요", "평소 신는 양말을 신고 두 발 모두 걸어 보세요"),
    "카메라": ("렌즈를 포함한 무게로 비교해 보세요", "밤에 자주 찍는다면 손떨림 보정 기능을 확인해 보세요"),
    "가방": ("빈 가방 무게와 어깨끈 폭을 먼저 살펴보세요", "늘 들고 다니는 물건이 들어가는지 안쪽 치수도 보세요"),
    "책": ("관심 있는 장을 골라 한 쪽만 먼저 읽어 보세요", "목차에서 지금 궁금한 주제가 있는지 보세요"),
    "영화": ("스포일러 없는 예고편으로 분위기를 먼저 보세요", "오늘 보고 싶은 분위기와 상영 시간을 함께 비교해 보세요"),
    "음악": ("좋아하는 곡 하나에서 비슷한 빠르기의 곡을 찾아보세요", "집중하고 싶다면 가사 없는 연주곡부터 들어 보세요"),
    "식물": ("먼저 집에 햇빛이 몇 시간 드는지 확인해 보세요", "잎과 흙 상태를 보고 물 주는 간격을 조절해 보세요"),
    "러닝": ("처음엔 걷기와 짧게 달리기를 번갈아 해 보세요", "옆 사람과 대화할 수 있는 편한 속도로 시작해 보세요"),
    "자전거": ("자주 달릴 길에 맞는 타이어와 자세를 비교해 보세요", "직접 타 보고 브레이크에 손이 편하게 닿는지 보세요"),
    "초콜릿": ("단맛은 같은 중량의 당류 표시로 비교해 보세요", "선물이라면 견과류 등 알레르기 표시도 확인해 보세요"),
    "향수": ("시향지에 뿌리고 조금 기다려 잔향을 비교해 보세요", "취향이 확실하지 않다면 작은 용량부터 살펴보세요"),
    "맥주": ("쓴맛과 도수 표시를 같이 비교해 보세요", "같은 용량 기준으로 가격을 비교해 보세요"),
    "숙소": ("숙소는 체크인 시간과 취소 조건부터 비교해 보세요", "숙소의 교통편과 늦은 시간 출입 조건도 확인해 보세요"),
    "식당": ("식당은 원하는 메뉴와 마지막 주문 시간을 확인해 보세요", "음식점의 메뉴판에서 1인분 기준과 추가 비용을 살펴보세요"),
    "관광": ("관광지는 쉬는 날과 마지막 입장 시간부터 확인해 보세요", "관람 시간과 사전 예약 필요 여부를 비교해 보세요"),
    "지하철": ("지하철은 출발역과 도착역을 기준으로 환승 횟수를 비교해 보세요", "이용할 방향의 막차와 출구 위치도 확인해 보세요"),
    "택시": ("택시를 탈 때는 승차 위치와 도착지를 지도에서 먼저 확인해 보세요", "택시 요금은 경로와 시간대에 따라 달라질 수 있어요"),
}
ALIASES = {"촬영":"사진", "야경":"사진", "선물용품":"기념품", "원두":"커피", "헤드폰":"이어폰",
           "운동화":"신발", "러닝화":"신발", "등산화":"신발", "배낭":"가방", "소설":"책",
           "달리기":"러닝", "화분":"식물", "노래":"음악", "초콜렛":"초콜릿", "홍차":"차", "녹차":"차"}
# 여행 도메인은 일상 쇼핑과 분리한다. 모르는 대상에 무조건 여행 답을 붙이지 않는다.

# 사전은 기초적인 선택·취미 안내용이다. 모르는 화제도 사용자가 밝힌 조건의 정정과 회상은 가능하다.
GUIDE.update({
    "키보드": ("키를 누를 때와 뗄 때의 소리가 달라 직접 두드려 보는 게 좋아요", "조용한 곳에선 스페이스바 소리도 따로 들어 보세요"),
    "원두": ("원두 봉투의 산미와 볶은 정도를 비교해 보세요", "견과류나 초콜릿으로 향을 표현한 원두도 살펴보세요"),
    "수영": ("수영복과 수모, 물안경부터 챙기고 이용할 수영장의 규정을 확인해 보세요", "물안경은 끈을 세게 조이기 전에 눈 둘레에 편하게 밀착되는지 보세요"),
    "화초": ("키울 자리의 밝기와 통풍에 맞는 종류를 고르는 게 먼저예요", "화분의 배수 상태와 잎이 빛 쪽으로 웃자라는지 살펴보세요"),
    "독서": ("페이지 수보다 한 번에 읽기 편한 분량을 정해 보세요", "다음에 이어 읽을 때 기억나게 마지막 장면을 한 줄만 적어 보세요"),
    "뜨개질": ("밝은 색 실과 실에 맞는 바늘로 네모난 조각부터 떠 보세요", "작은 조각으로 코 수를 세고 원하는 너비를 맞춰 보세요"),
    "헤드폰": ("안경을 쓴다면 귀와 안경다리를 누르지 않는지 살펴보세요", "무게와 이어패드 크기부터 비교해 보세요"),
    "수채화": ("종이와 붓, 물감을 준비하고 물의 양을 바꿔 가며 같은 색을 칠해 보세요", "밝은 부분은 종이의 흰색을 남기고 연한 색부터 쌓아 보세요"),
    "캠핑": ("텐트는 실제 바닥 치수와 짐 둘 자리를 함께 확인해 보세요", "설치 난이도와 접었을 때의 부피도 비교해 보세요"),
    "제빵": ("발효 과정에서 생기는 기체가 반죽을 부풀리고 풍미도 더해요", "반죽이 얼마나 부푸는지 볼 수 있게 투명한 그릇에 담아 보세요"),
    "악기": ("빠르게 한 곡을 끝내기보다 짧은 구절을 천천히 연습해 보세요", "손을 가볍게 풀고 어려운 구절을 반복한 뒤 앞뒤를 이어 보세요"),
    "보드게임": ("함께 할 수 있는 인원과 한 판에 걸리는 시간을 같이 보세요", "설명이 쉬운지 규칙서 첫 장도 읽어 보세요"),
    "펜": ("종이에 써 보고 번짐과 마르는 속도를 살펴보세요", "늘 쓰는 종이에 한 줄 써 보고 손에 묻어나는지 확인해 보세요"),
    "외국어": ("자주 쓸 짧은 문장 하나로 시작해 보세요", "짧은 대화를 먼저 듣고 한 문장씩 따라 해 보세요"),
    "도시락": ("가방에 들어가는지와 뚜껑의 밀폐 방식을 확인해 보세요", "세척할 때 뚜껑 패킹을 뺄 수 있는지도 살펴보세요"),
    "노트북": ("많이 쓰는 프로그램의 권장 사양과 화면 크기부터 보세요", "휴대하려면 충전기까지 더한 무게와 배터리 조건도 비교해 보세요"),
    "향초": ("처음엔 작은 용량으로 향의 세기부터 확인해 보세요", "선물이라면 상대가 평소 쓰는 향 계열에 맞춰 보세요"),
    "공연": ("장르와 관람 시간, 마지막 입장 기준을 살펴보세요", "좌석별 시야가 다르니 공연장 안내도 확인해 보세요"),
    "홍차": ("찻잎에 맞게 물 온도와 우리는 시간을 조절하면 떫은맛이 달라져요", "떫다면 조금 더 짧게 우려 보세요"),
    "녹차": ("물 온도와 우리는 시간에 따라 떫은맛이 달라져요", "떫다면 물을 조금 식히거나 더 짧게 우려 보세요"),
})
ALIASES.update({"원두":"원두", "헤드폰":"헤드폰", "홍차":"홍차", "녹차":"녹차",
                "텐트":"캠핑", "종이책":"독서", "사진기":"카메라","차우릴":"차",
                "빵만들":"제빵","발효":"제빵","기타연습":"악기","볼펜":"펜"})
# 분류와 표시명을 분리한다. 같은 화제의 세부 유형을 정정해도 이전의 공통 조건은 남긴다.
FAMILY = {"차":"차","홍차":"차","녹차":"차","커피":"원두","원두":"원두"}
ITEMS = sorted((set(GUIDE) | set(ALIASES)) - {"차", "숙소", "식당", "관광", "지하철", "택시"}, key=len, reverse=True)
TRAITS = {"선물용": "선물|기념으로", "가벼운": "가볍|가벼|무겁지|경량", "저렴한": "저가|저렴|부담없는|가성비|비싸지|싼|싸게|저예산",
          "달콤한": "달고|달달|단맛|달콤|단건|단걸|단거|달면|달아|달게|달짝|단게|달았|스위트|달지",
          "부드러운": "부드", "초보용": "처음|초보|입문", "작은": "작은|작고|소형|미니", "무선": "무선",
          "조용한": "조용|시끄럽지", "따뜻한": "따뜻", "편한": "편한|편하게", "휴대용": "휴대|들고다니"}
QUESTION = r"하는데|할때|살때|할줄|봐야|고르|소개해|도와줄|주의|비교|배우|조언|색깔|시작하|해보고|가르쳐|인거야|가이드|고를때|차이가|설명해|어때|궁금|어디서|가능한|잘아|뭐부터|필요한|요령|온도|준비물|무슨|하는법|고를|처음|뭘|질문|중요|아냐|아는거|어디가|기준|해야|봐야|뭐가|할만|어느|아니[요까]?$|아냐고|알아|알려|아는지|대해|관해|아세요|뭐야|어떻게|왜|뭔가요|설명|궁금|무엇|어떤게|어떤걸|방법|하는법|고르는법|찍는법|추천|골라|팁|고를|고르려|얘기하|이야기하|도알|뭐가좋|어때$"
REFER = r"그대로|그조건|같은조건|방금|아까말|앞에서|아까그|그중|다른건|그걸로|아까처럼|더알려|또다른|아냐고|그얘기|그거말|이조건|앞서|그가격|그예산"
MONEY = re.compile(r"(?<!\d)(\d{1,8}(?:[.]\d{1,2})?[천만]?원)")
STOP = r"(?:여기까지|중단|멈춰|종료|끝[.!]|말고|그만(?:하고|하자|해|할래)?|끝내(?:고|자)?|접고|됐고|대신|관두고)[\s,.…!]*"


# 조건은 한두 낱말의 허용된 속성으로만 이어 간다. 연락처·이름·자유문장 전체를 기억하지 않는다.
GROUPS = (
    ("시원","따뜻","더운","차가운"), ("출퇴근","통학","여행용","사무실","문서","게임용"),
    ("산미","신맛","고소","쓴맛","순한"), ("실내","야외"), ("무선","유선"), ("혼자","둘이","셋이"),
    ("접이식","고정식"), ("스테인리스","플라스틱","유리병","종이컵"), ("협력","대결"),
    ("어두운","밝은","햇빛이적","햇빛이좋","그늘"), ("녹차","홍차","커피"), ("꽃향","과일향","우디"),
    ("읽기","말하기","쓰기","듣기"), ("아침","저녁","점심","주말","자기전"),
    ("흙길","아스팔트","도로","산길"), ("인물","풍경"), ("수채화","유화"), ("왼손","오른손"),
    ("목도리","받침","모자"), ("환경","비건","유기농"), ("새제품","중고"), ("식빵","모닝빵"),
    ("수영복","물안경"), ("통밀","쌀가루"), ("일렉기타","피아노","바이올린"),
    ("수동","자동"), ("자국","밀착"), ("마르는","건조"), ("떫은","떫게"), ("엽서","A4"),
)
VALUES = {v:i for i,group in enumerate(GROUPS) for v in group}
DISPLAY = {"셋이":"세 명", "둘이":"두 명", "자국":"자국 적게", "마르는":"건조 속도",
           "햇빛이적":"햇빛 부족", "햇빛이좋":"햇빛 충분", "떫게":"떫은맛 줄이기", "받침":"받침", "새제품":"새 제품"}
LIMIT = r"(?:실시간|최저가|지금얼마|얼마에팔|재고|판매처|얼마야|오늘가격)"
DETAIL = r"(?:여전히|모르|생각|앞에|선호|유지|요약|언제|몇|어디|어떤|얼마|기억|원했|말한|전에|했지|설명|기억|정리|뭐였|말했|라고했|그거|그만큼|유지|더알|어떻|좋겠|대신|좋아|별로|쓰려|기준|필요|조건|뭘|추천|어느|알려|준비|정정|그걸|그게|어때|해볼|하자|아니|얼마|왜|할래|다른건|싫|맞아|적어)"
def extract(text):
    compact = re.sub("선없는|선이없는", "무선", text)
    result = {}
    for match in re.finditer("|".join(sorted(VALUES,key=len,reverse=True)),compact):
        v = match.group()
        tail = compact[match.end():match.end()+7]
        if re.match("(?:[은는을를이가도])?(?:말고|빼|아니|싫|보다|안해|필요없|별로|제외)",tail):
            result[VALUES[v]] = ""
        else:
            result[VALUES[v]] = DISPLAY.get(v,v)
    for m in re.finditer(r"([0-9]{1,3}|한|두|세|네)(분|시간|명|인용|인분|살|kg|cm|개|권|장|일간)",text):
        if not re.match("(?:이)?아니",text[m.end():]):
            result[100+{"시간":0,"분":0,"명":1,"인용":1}.get(m[2],2)] = m.group()
    return result


def merge(q, facts):
    for i,v in facts.items():
        if v:
            q.details[str(i)] = v
        else:
            q.details.pop(str(i),None)
    # 장시간 대화에서도 메모와 답변 길이 제한
    q.details = dict(list(q.details.items())[-6:])


def recall_summary(q):
    facts = ([q.budget+" 이내"] if q.budget else []) + q.traits + list(q.details.values())
    facts = [v for v in dict.fromkeys(facts) if v != q.subject]
    return (q.subject+" 얘기였죠. "+", ".join(facts)+" 조건으로 기억하고 있어요." if facts
            else f"지금까지는 {q.subject} 이야기를 했어요.")


# 사전에 없는 단어를 물어도 공감 문구로 주제를 바꾸지 않는다. 이름 한 덩어리만 짚고 한계를 알린다.
def explicit_subject(raw):
    part = re.split(STOP,raw)[-1]
    part = re.sub(r"^(?:[.,…!?\s]|(?:게임|퀴즈)(?:은|이)?\s*(?:종료|끝)|이제|혹시|근데|다른\s*(?:질문|주제|얘기)|그럼|그런데|나는|저는|궁금한데)+","",part)
    if re.search("전화|이름|번호|주소|비밀|비밀번호|메일|계정|암호|주민|카드|[0-9@]",part):
        return ""
    m = re.match(r"([가-힣A-Za-z]{2,14}?)(?:을|를|이|가|은|는|도|의|에서|으로|로)?\s*(?:고르|고를|어떻|준비|처음|시작|할\s*때|할\s*줄|사고|살\s*때|얘기|이야기|에\s*대|좀\s*알|좀\s*아|잘\s*알|에\s*관|추천|알아|배울|배우|뭐야|쓰는|사용|방법|할까|할래)",part)
    if not m:
        # 긴 수식구는 버리고 실제 질문이 붙은 명사부터 찾는다. 문장 전체를 주제로 저장하지 않는다.
        m = re.search(r"(?:^|\s)([가-힣A-Za-z]{2,12}?)(?:은|는|을|를|도|가|이)?\s+(?:고르는|고를|배울|연습|시작|팁|추천|어때|어떻게|관심|처음|잘하|어디|하는|할\s*때|좋아|할까)",part)
    if not m:
        return ""
    noun=m[1]
    if re.search("이제|말한|앞에|말고|그거|요즘|기억|조건|예산|일정|맞춰|그대로|게임|이거|그냥|다른|퀴즈|우리|어떤|어떻|그걸|아까|알려|네가|방금|지금|다시|좋은|근처|저렴|새로운|설명|취미|위로",noun):
        return ""
    return noun


def subject_of(part):
    if re.search("스페인어|영어|일본어|중국어|외국어|프랑스어|독일어",part):
        return "외국어"
    # 한 글자 품목을 다른 명사의 일부로 오인하지 않는다(펜션, 예약, 산책 등).
    found = list(re.finditer("|".join(v for v in ITEMS if len(v)>1) +
                             r"|펜(?!션|스|촉)|(?<!산|정|대|도|방|서)책(?!임|상|자|방)", part))
    if found:
        key = found[-1].group()
        return ALIASES.get(key, key)
    match = re.search(r"([가-힣a-z]{2,18}?)(?:에대해|에관해|좀아냐|좀아니|도알아|알아|추천|을사고|를사고|얘기하|고르는법)", part)
    if match:
        name = re.sub(r"^(?:근데|그런데|혹시|이제|궁금한데|그러면|나는|내가|저는|그럼|요즘|너는|너혹시|너(?=[가-힣]{2,}))+", "", match[1])
        name = re.sub(r"(?:을|를|은|는|좀)$", "", name)
        if not re.search("조건|그거|그것|그걸|있는|맞춰|금액|예산|그대로|방법|방금|질문|말한|주제|취향|걸로|기준|내게|다시|그중|줄래|그냥|하나|제품|좋은|싼거|알려|하나만|아까|저렴|선물|가격",name):
            return name
    return ""


def answer(state, raw, text):
    """새 화제와 보충 조건, 지시어를 분리한다. 게임 종료만 있으면 기존 종료 응답으로 돌린다."""
    part = re.sub(r"[\s!?~.…。,'’]+", "", re.split(STOP, raw.casefold())[-1])
    ask = re.search(QUESTION, part)
    if not ask and re.search("[?？]",raw) and re.search("무슨|어디|뭐|할까|있어|잘해|아는|궁금|좋을|어때|기억|할수",part):
        ask = True
    recall = re.search(REFER, part)
    budget = MONEY.findall(re.sub(r"(?<=\d),(?=\d{3})", "", raw.replace(" ", "")))
    decline = re.search(r"몰라|모르겠|말하기싫|질문.{0,6}말|묻지|물어보지|아무거나|그대로|상관없|알아서", text)
    buying = re.search(r"추천|골라|구매|선물|살까|사고싶|사려|고르|사는법|찾고|구입", part)
    remembered = state.question
    traits = [key for key,pattern in TRAITS.items() if re.search(pattern, part)]
    if "향" in part and not re.search("맛|먹|마시",part):
        traits = [t for t in traits if t!="달콤한"]
    live = re.search(LIMIT,part)
    facts = extract(part)
    follow = remembered.subject and (re.search(DETAIL,part) or facts or live)
    topic = subject_of(part) if ask or buying or traits or follow else ""
    if re.search(r"밸런스게임|게임하자|게임시작|게임한판",part) or not part:
        return
    if not (ask or buying or recall or budget or decline or follow or traits or "흔들" in part):
        return
    if not (ask or buying or recall or budget or remembered.subject or (traits and topic and "좋" in part)):
        return
    if re.search(r"예약해|저장해|추가해|넣어줘|결제|삭제|바꿔줘|그냥들어|말만들어|그만하자$|^그만$|^안해$|뭘모|빌려|무슨색|잊어|창가에앉기|취미|모으|모아|사진은흑백", text):
        return
    if state.round >= 0 and not (ask or buying or budget):
        return
    if topic and topic not in GUIDE and remembered.subject and (recall or follow):
        if not re.search("얘기하|이야기|대해|관해|화제|주제",part):
            topic = ""

    # 학습한 도메인 힌트의 출력을 제한한다. 여행 계획 자체와 무관한 정보성 질문에만 사용한다.
    if ask and not recall and topic not in GUIDE and re.search(r"숙소|호텔|모텔|펜션|민박|객실|투숙|게스트하우스|숙박|묵을|식당|레스토랑|맛집|음식점|한식|중식|갈비|지하철|전철|환승|택시|관광|명소|박물관|볼거리|가볼|구경|전시관|놀거리|어디서먹|먹을곳|놀만한",part):
        predicted = _278_topic_model.topic_hint(raw)
        if predicted in ("숙소","식당","관광","지하철","택시"):
            state.model_used = True
            topic = predicted
        elif not topic:
            state.question = Question()
            return ("여기서는 영업 정보나 예약 상황을 확인할 수 없어요. 여행 대화에서 원하는 조건으로 찾아볼 수 있어요.", "listening", "limit")
    if ask and not topic and not recall and (not remembered.subject or re.search("말고|다른주제|대해|이야기|에관해",text)):
        topic = explicit_subject(raw)
    if not (topic or remembered.subject or budget or (buying and decline)):
        return
    if topic and topic != remembered.subject:
        if FAMILY.get(topic) and FAMILY[topic] == FAMILY.get(remembered.subject):
            remembered.subject = topic
        else:
            state.question = remembered = Question(subject=topic)
    q = remembered
    merge(q,facts)
    if budget:
        q.budget = budget[-1]
    if re.search("예산.{0,4}(상관없|취소|제한없)",text):
        q.budget = ""
    if decline:
        q.declined = True
    if re.search("달지않|달지말|안단|단(?:건|거|맛|걸).{0,4}(?:싫|아니|빼|말고)|드라이|덜단|안달",text):
        traits = [x for x in traits if x!="달콤한"] + ["단맛 적은"]
    if "달콤한" in traits or "단맛 적은" in traits:
        q.traits = [v for v in q.traits if v not in ("달콤한","단맛 적은")]
    q.traits = list(dict.fromkeys([v for v in q.traits+traits if v in TRAITS or v=="단맛 적은"]))[-12:]
    q.shopping = bool(q.shopping or budget or buying or "저렴한" in q.traits)
    if q.subject and live:
        return (recall_summary(q)+" 지금은 실시간 가격이나 재고를 확인할 수 없어요.", "listening", "limit")
    if q.subject and (re.search("기억|정리|조건만|뭐였|말해|원한다|싶다고|세가지",part) or
                      (q.details and (follow or recall) and not topic)):
        summary = recall_summary(q)
        if q.subject in GUIDE and not re.search("정리|기억|조건만|뭐였|말해|싶다고",part):
            summary += " "+GUIDE[q.subject][int(state.last!="detail")]+"."
        return (summary, "listening", "detail" if state.last!="detail" else "criteria")
    repeated = state.last in ("explain","suggest","budget") or bool(recall)
    # 현재 조건만 한국어로 읽어 준다. 예산 정정은 기존 취향을 지우지 않는다.
    criteria = " ".join(q.traits).replace("저렴한 달콤한", "저렴하고 달콤한").replace("가벼운 저렴한","가볍고 저렴한")
    label = q.subject
    if not label:
        return ((criteria+" 기준으로 " if criteria else "")+"같은 용량이나 개수로 가격을 비교해 보세요. 여기서는 판매가나 재고까지 확인할 수는 없어요.", "listening", "limit")
    if label=="사진" and re.search("밤|어두|흔들|야간",part):
        return ("밤에는 빛을 더 받으려고 셔터가 오래 열려 작은 움직임도 흔들려 보여요. 휴대폰을 난간에 기대고 타이머로 찍어 보세요.", "listening", "explain")
    intro = f"{label} 얘기라면 " if label in GUIDE else ""
    if q.shopping:
        price = (q.budget+" 안에서 ") if q.budget else ""
        intro = price + (criteria+" " if criteria else "") + label + ("은 " if (ord(label[-1])-0xac00)%28 else "는 ")
        if q.budget and state.last=="budget":
            intro = f"{q.budget}까지군요. "+(criteria+" " if criteria else "")+label+" 고를 때 "
    if label not in GUIDE:
        if q.shopping and (q.budget or re.search("구매|살까|사고싶|사려|구입",part)):
            return (intro+"실제 판매가를 확인할 수 없어요. 배송비까지 합친 가격과 반품 조건을 비교해 보세요.", "listening", "limit")
        if state.last=="limit" or q.details:
            return (recall_summary(q)+" 세부 내용은 직접 확인할 수 없어 단정하기 어려워요.", "listening", "criteria")
        return (f"‘{label}’에 관해 정확히 설명할 만큼 아는 게 없어요. 확인되지 않은 얘기는 보태지 않을게요.", "listening", "limit")
    other = repeated and state.last!="suggest"
    tip = GUIDE[label][int(other)]
    if label in _278_topic_model.TOPICS:
        # 주어가 이미 들어 있는 문장은 선택 기준만 앞에 둔다.
        intro = ((price + (criteria + " " if criteria else "")) if q.shopping else "") if not other else ""
        if other and not tip.startswith(label):
            intro = label + " 선택에선 "
    if label == "와인" and "달콤한" in q.traits:
        tip = ("같은 용량끼리 가격을 비교하고 뒷면 당도가 높은 병부터 보세요" if other else
               "색보다는 당도 표시를 보고 고르세요")
        if q.asked and not q.budget and not other:
            tip = "매장에서 단맛이 강한 순서로 두세 병만 보여 달라고 해 보세요"
    if q.shopping and (label in {"와인","기념품","이어폰","카메라","신발","초콜릿","키보드","가방","노트북","향수","향초","헤드폰"} or re.search("사고싶|저가|저렴|구입|구매",part)) and not (q.asked or q.budget or q.declined or state.quiet or state.model_used):
        q.asked = True
        return (intro+tip+". 얼마까지 생각하세요?", "curious", "budget")
    extra = ""
    if q.shopping and not state.model_used and (decline or re.search("재고|판매|어디서|가격|얼마",part)):
        extra = " 지금 판매가와 재고는 확인할 수 없어요."
    return (intro+tip+"."+extra, "listening", "suggest" if other else "explain")
