"""[수업 기반] 01_Python/01_basic.py 69~83행 사전과 목록, 08/02 조건 분기 94~110행.
[PnJ 적용] 한 발화와 탭에서 받은 짧은 단서 → 수다 답변과 표정, 선택적 수정 초안.
회원 번호·여행·도구·장소 API를 받지 않는다. 계정 검사는 004가 담당한다.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import _117_daily_context as daily
from ._209_voice import good_news
from . import _283_discussion as discussion


# [추가 개념] 원문 전체를 매번 보내거나 DB에 남기는 대신 다음 질문에 필요한 단서만 잇는다.
class Memory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: discussion.Question = Field(default_factory=discussion.Question)
    model_used: bool = False
    quiet: bool = False
    invite: bool = False
    waiting: Literal["", "bus", "train", "subway"] = ""
    round: int = Field(default=-1, ge=-1, le=4)
    last_pick: int = Field(default=0, ge=0, le=2)
    topic: Literal["", "camera", "collection", "bag", "rest", "friend", "trip", "food", "feeling"] = ""
    collection: str = Field(default="", max_length=26)
    bag: str = Field(default="", max_length=20)
    item: str = Field(default="", max_length=26)
    interest: str = Field(default="", max_length=24)
    borrowed: bool = False
    mono: bool = False
    last: str = Field(default="", max_length=24)


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=600)
    lang: Literal["ko", "en"] = "ko"
    context: Memory = Field(default_factory=Memory)


# 일정으로 넘길 수 있는 것은 사용자가 별도로 누르는 초안 한 문장뿐이다.
# 취향을 묻거나 과거를 회상하는 문장, 도중에 그만둔 말, 이전 수다는 넘기지 않는다.
def edit_draft(text):
    parts = re.split(r"[.!?。！？\n]+|[,;]|(?:그런데|근데|하지만|그러고보니|그나저나|아무튼)|\b(?:but|anyway)\b", text, flags=re.I)
    part = next((p.strip() for p in reversed(parts) if p.strip()), "")
    small = re.sub(r"\s+", "", part.casefold())
    if re.search(r"하다가|말았|않|말아|했|하지마|적지마|그만|아니|좋아해|궁금|고민|모르겠|줘야|말까|지마|"
                 r"don't|dont|never|maybe|notnow|donot|wouldyourather", small):
        return ""
    if re.search(r"(?:일차|째날|첫날|여행|일정|코스|산책|카페|식당|집|예약|숙소|호텔|약속|식사|점심|저녁|동선|전시|공원|박물관|방문)", small):
        if re.search(r"(?:추가해|넣어|껴|빼|제외해|바꿔|옮겨|변경해|수정해|미뤄|당겨|빼내|들르게해|들러|잡아)"
                     r"(?:줘|주라|봐|주세요|둘래|줄래|줄수있(?:어|나요)|줄수없을까|줘봐|다오)?(?:요)?$", small):
            return part
    if (re.search(r"\b(?:day|trip|itinerary|course|visit|café|cafe|restaurant|hotel|schedule|museum|walk|lunch|dinner)\b", part, re.I)
            and re.search(r"^(?:can you |could you |please |let['’]s )*(?:add|insert|remove|replace|switch|change|move|skip|reschedule)\b", part, re.I)):
        return part
    return ""


# 선택지와 선택별 반응은 같은 라운드에 둔다. 새 게임은 사용자가 다시 요청할 때만 시작한다.
ROUNDS = (
    (("항상 창가에 앉기", "옆자리가 늘 비어 있기"),
     ("밖이 잘 보여야 이동하는 재미가 있죠.", "옆에 여유가 있으면 몸을 돌리기도 편하죠.")),
    (("한 도시에서 한 달 살기", "매일 다른 도시로 떠나기"),
     ("단골 빵집이 생길 만큼 한 동네를 천천히 보는 쪽이네요.", "아침마다 낯선 풍경을 만나는 재미가 있겠어요.")),
    (("바다가 보이는 아침", "별이 쏟아지는 밤"),
     ("창을 열자마자 파도 소리가 들리는 아침이군요.", "불을 끄고 한참 하늘만 올려다봐도 좋겠어요.")),
    (("평생 사진만 남기기", "평생 일기만 남기기"),
     ("한눈에 그날로 돌아가는 쪽이네요.", "사진에 안 담기는 마음까지 남길 수 있겠어요.")),
    (("출발 전에 설레는 하루", "돌아와서 푹 쉬는 하루"),
     ("짐을 꾸리며 내일을 기다리는 쪽이네요.", "가방을 풀고 느긋하게 쉬는 데까지가 여행이겠죠.")),
)
EN_ROUNDS = (
    (("Always get a window seat", "Always have the next seat free"),
     ("A moving view makes the ride part of the adventure.", "A little elbow room goes a long way.")),
    (("One month in one city", "A new city every day"),
     ("Time to become a regular at a local bakery.", "A different view every morning.")),
    (("Wake up by the sea", "Watch the stars at night"),
     ("That first sound of waves could be lovely.", "A whole sky to explore.")),
    (("Only take photos", "Only keep a journal"),
     ("One look can take you back there.", "Words can capture what a photo misses.")),
    (("An extra day before departure", "A day to rest back home"),
     ("More time to enjoy the anticipation.", "Time to unpack at your own pace.")),
)


def play(state, text, en):
    """선택한 쪽을 지금 보인 두 가지와 맞추고, 다른 화제로 넘어가면 게임이 가로채지 않는다."""
    rounds = EN_ROUNDS if en else ROUNDS
    start = re.search(r"밸런스게임|벨런스게임|게임하|게임시작|게임한판|balancegame|wouldyourather|playagame", text)
    yes = re.fullmatch(r"응+|어|그래|넵|네|좋아(?:요)?|해보자|하자|시작|다음|yes|ok(?:ay)?|sure|letsgo", text)
    stop = re.search(r"그만|안할|안해|싫|하지마|말고|끝내|그냥얘기|싫어|중단|멈춰|퀴즈끝|여기까지|게임종료|stop|quit|nogame|justtalk", text)
    if stop and (state.round >= 0 or state.invite or start):
        state.round, state.invite = -1, False
        return ("We can just talk." if en else "게임은 여기까지 하고 편하게 얘기해요."), "listening", []
    if state.quiet and not start:
        return
    prefix = ""
    if start or state.invite and yes:
        state.invite = False
        state.round = state.last_pick = 0
        state.quiet = False
    elif state.round >= 0:
        pair, comments = rounds[state.round]
        pick = 0
        for i, pattern in enumerate((r"첫번|첫째|첫쪽|1번|전자가?|first|option1|^1$|^a$",
                                     r"두번|둘째|두번째|두번쨰|2번|후자가?|second|option2|^2$|^b$")):
            if re.search(pattern, text) or pair[i].casefold().replace(" ", "") in text:
                pick = i+1
        if not pick:
            for i, pattern in enumerate(((r"창가|window", r"옆자리|nextseat"),
                                         (r"한도시|한달|onemonth", r"매일|다른도시|neweveryday"),
                                         (r"바다|sea", r"별|stars"),
                                         (r"사진|photo", r"일기|journal"),
                                         (r"출발|before", r"돌아와|home"))[state.round]):
                if re.search(pattern, text):
                    pick = i+1
        if not pick:
            if not (yes or re.search("다시|뭐였|어느거|choices|repeat", text)):
                state.round = -1
                return
        else:
            prefix = comments[pick-1]
            if state.round == 0 and pick == 2 and re.search("짐|가방|bag|luggage", text):
                state.bag = "many"
                prefix = "No juggling bags on your lap, then." if en else "짐이 많으면 무릎에 다 안고 가기 힘들죠."
            state.last_pick = pick
            state.round += 1
            if state.round == len(rounds):
                state.round = -1
                return prefix + (" That was the last round!" if en else " 다섯 판 다 했어요!"), "bright", []
    else:
        return
    pair = rounds[state.round][0]
    prompts = (("둘 중에 하나만 고른다면요?", "이번엔 어디서 보낼까요?", "어떤 풍경이 더 끌려요?",
                "기억을 하나만 남긴다면요?", "마지막이에요. 하루가 더 생긴다면요?"),
               ("Which would you choose?", "Where would you spend your time?", "Which view would you pick?",
                "How would you remember it?", "Last round. How would you spend an extra day?"))
    return (prefix + " " + prompts[int(en)][state.round]).strip(), "playful", list(pair)


def respond(request: Message, tone=""):
    """읽기 전용. 다음 발화에 쓸 짧은 기억과 화면용 응답만 반환한다."""
    raw = request.text
    en = request.lang == "en"
    state = request.context.model_copy(deep=True)
    state.model_used = False
    text = re.sub(r"[\s!?~.…。,'’]+", "", raw.casefold())

    def say(ko, english, face="listening", *, choices=(), draft="", tag=""):
        state.last = tag
        return {"message": english if en else ko, "context": state.model_dump(),
                "expression": face, "choices": list(choices), "draft": draft}

    if re.search(r"질문.{0,9}(?:그만|않|말|마|싫|없)|묻지|물어보지|물어보는건그만|아무말(?:도)?말|그냥들어|(?:얘기|말|이야기)만들어|"
                 r"조용히(?:있|하고)|위로.{0,8}(?:말고|됐)|조언.{0,5}말고|justlisten|stopasking|noquestions|dontask|noadvice", text):
        # 질문 거절과 조건에 맞춘 추천 요청을 한꺼번에 말해도 뒷부분을 놓치지 않는다.
        if not en and re.search("추천|골라|알려|조건|정리|기억|뭐였|말해",text) and not re.search("추천하지|추천안|조언.{0,5}말고",text):
            state.quiet, state.invite, state.round = True, False, -1
            result = discussion.answer(state, raw, text)
            if result:
                message, face, tag = result
                return say(message, "", face, tag=tag)
        quiet = state.quiet
        state.quiet, state.invite, state.round = True, False, -1
        return (say("네, 조용히 듣고 있을게요.", "I’m listening.") if quiet or "조용히" in text
                else say("알겠어요. 묻거나 조언하지 않고 들을게요.", "I’ll listen without asking questions or giving advice."))
    if re.fullmatch("(?:이제|그럼)?(?:질문해(?:도|줘)|물어봐도|물어봐줘)(?:돼|좋아|요)?|askmeagain",text):
        state.quiet = False
        return say("그럼 하나만 물어볼게요. 오늘 제일 기억에 남은 순간은 언제였어요?",
                   "What moment from today do you think you’ll remember?", "curious")
    # 질문·독백에는 동작 권한이 없다. 수정 의사가 명백한 마지막 요청을 별도 초안으로 제시한다.
    if draft := edit_draft(raw):
        state.invite, state.round = False, -1
        return say("이 얘기는 일정에서 이어갈 수 있어요. 아직 바뀐 건 없어요.",
                   "You can take that request to the trip editor. Nothing has changed.", draft=draft)

    if re.search("내위치|여기가어디|어디있게|whereami|mylocation", text):
        return say("현재 위치는 알 수 없어요. 수다에서는 위치를 수집하지 않아요.",
                   "I don’t have access to your location here.")
    if re.search("실시간날씨|지금날씨|오늘날씨|날씨어때|비와|weather", text):
        return say("실시간 날씨는 여기서 알 수 없어요. 외출 전에 지역 예보를 확인해 보세요." if not state.quiet
                   else "지금 날씨는 여기서 알 수 없어요.", "I can’t check live weather in this chat.")
    if re.search("예약해|결제해|예약취소|저장해|지워줘|삭제해|방문처리|cancelmy|bookme|savemy|deletemy", text):
        return say("수다에서는 예약이나 저장, 삭제를 할 수 없어요.",
                   "I can’t book, save or delete anything in casual chat.")

    info = daily.describe(raw)
    feelings = set(info["emotions"])
    if re.fullmatch(r"(?:(?:오늘|내|제|얘기|이야기|참|잘|끝까지|해줘서|들어줘서|정말|너무|진짜))*"
                    r"(?:고마워|감사해|감사합니다|고마웠어)(?:요)?|thanks|thankyou(?:forlistening)?",text):
        return say("얘기 나눠 주셔서 저도 고마워요.", "Thanks for talking to me, too.")
    if re.search(r"아까보다|전보다|이제는?|조금|한결|지금은|좀|better", text) and re.search(
            r"나아졌|나아진|괜찮아졌|덜해|편해졌|가라앉|feelbetter|bitbetter", text) and not re.search(
            "지않|아니야|좋아진건아|안나아|안괜찮|notbetter", text) and not info["others"]:
        state.topic = "rest"
        return say("조금은 나아진 거군요. 지금은 그만큼만 편해져도 좋아요.",
                   "A bit better, then. There’s no need to rush the rest.", "relief")
    if re.search("친구.{0,10}(?:보고싶|그리워)|imissmyfriend|ireallymissmyfriend",text):
        return say("친구가 생각나는 날이군요.", "Sounds like you miss your friend.")
    # 대여를 정정한 경우 ‘친구가 빌려준’은 이전 물건의 출처다. 친구 감정과 구별한다.
    lender = (state.topic == "camera" and re.search("빌려준|빌려줬|lentme",text)
              and re.search("친구(?:가|는)|지인이|가족이|lentme",text)
              and not any(item.get("emotions") for item in info["others"]))
    if (info["others"] and not lender) or re.search("친구(?:가|는|한테).{0,10}(?:힘들|지쳤|슬프|피곤|우울|속상)", text):
        state.topic = "friend"
        if "괜찮음" in feelings or re.search(r"(?:난|나는|전|저는).{0,10}괜찮", text):
            return say("친구분은 힘든 일이 있었고, 오늘은 무난하게 지내고 계시는군요.",
                       "Your friend had a hard time, and you’re doing okay today.")
        return say("그분이 겪은 일을 이야기해 주고 계시는군요.", "I hear you talking about what they went through.")
    # 지나간 피로를 현재 상태로 단정하지 않는다. 질문 거절 이후에도 부담 없이 이어 간다.
    if not feelings and info["past_emotions"] and not info["conditional"] and not daily.QUOTE.search(raw):
        if re.search("괜찮아|아무렇지않|다나았|이젠편|fin(e|enow)|okaynow", text) and not re.search("안괜찮|괜찮아지지",text):
            return say("그때와 지금은 다르군요. 지금은 괜찮다니 다행이에요.", "I’m glad things feel different now.", "relief")
        if "피로" in info["past_emotions"]:
            return say("많이 지치는 시간이었군요. 그때 얘기, 천천히 듣고 있을게요.",
                       "That sounds like it was tiring. I’m listening.")
        if "힘듦" in info["past_emotions"]:
            return say("그때는 쉽지 않으셨군요. 여기선 편하게 얘기해도 돼요.", "That was a difficult time. I’m listening.")
    if re.search(r"(?:친구|그친구|그사람).{0,10}(?:들어줬|들어주|듣고|들었)|얘기좀들어줬", text):
        state.topic = "friend"
        return say("그 친구 곁에서 이야기를 들어주셨군요.", "You took the time to listen to your friend.")
    if re.search("취소됐|취소되|취소당|무산됐|취소야|gotcancel|wascancel|werecancel", text):
        event = re.search(r"(?:미팅|약속들?|회의|모임|공연|면접|수업)(?:이|가)?(?:\s*(?:한|두|세|네|\d+)\s*(?:개|번|건)(?:나|이나)?)?", raw)
        return say((event.group() if event else "일정이") + " 취소됐군요. 그 시간에 맞춰 준비하셨을 텐데요.",
                   "Those plans fell through after you’d set the time aside.", "empathyA")
    if news := good_news(raw, info):
        return say("뜻밖의 기쁜 소식이네요! 들려주셔서 고마워요." if news=="surprise"
                   else "기뻐하실 만한 일이네요. 같이 축하하고 싶어요!",
                   "What a lovely surprise!" if news=="surprise" else "How exciting! Thanks for sharing it.",
                   "surprised" if news=="surprise" else "bright")
    if (not info["conditional"] and not info["user_uncertain"] and not daily.QUOTE.search(raw)
            and (feelings & {"피로", "스트레스", "힘듦", "외로움", "슬픔", "걱정", "불안", "우울함", "속상함", "답답함", "분노", "짜증"}
                 or re.search(r"기분이?안좋아|(?:화나|속상해|긴장돼|불편해|울고싶어)(?:요)?$",text) and not re.search(r"안화나|별로|안속상|않",text)
                 or en and re.search(r"i(?:m|feel)(?:so|very|really)?(?:tired|lonely|sad|stressed|exhausted)",text))):
        state.invite, state.round = False, -1
        repeated = state.topic == "feeling"
        state.topic = "feeling"
        if state.quiet or repeated:
            return say("그 마음, 듣고 있어요.", "I’m here to listen.", "empathyA")
        if "외로움" in feelings or en and "lonely" in text:
            return say("외로운 날엔 별것 아닌 얘기도 나누고 싶어지죠.", "Even a little conversation can help on a lonely day.", "empathyA")
        if "피로" in feelings or en and ("tired" in text or "exhausted" in text):
            ko = {"T":"지치셨군요. 지금은 천천히 이야기해도 돼요.", "F":"많이 지치셨군요. 여기서는 애써 괜찮은 척하지 않아도 돼요."}
            return say(ko.get(tone,"많이 지치셨군요. 천천히 얘기해도 괜찮아요."),
                       "That sounds tiring. Take your time.", "empathyA")
        return say("마음 쓰이는 일이 있으셨군요. 편하게 말씀해 주세요.",
                   "It sounds like you have a lot on your mind. Take your time.", "empathyA")

    # 게임 종료 문구를 확정하기 전에 같은 발화에 담긴 다음 질문부터 처리한다.
    # 이미 들은 대여·출처에 대한 후속 감사는 수다의 기존 대화 흐름이 우선이다.
    has_history = state.topic == "camera" and re.search("감사|고마|고맙|빌려|빌렸|첫장|첫컷",text)
    if not en and not has_history and (result := discussion.answer(state, raw, text)):
        state.invite, state.round = False, -1
        message, face, tag = result
        return say(message, "", face, tag=tag)
    vehicle = re.search(r"버스|기차|지하철|전철|bus|train|subway", text)
    if vehicle:
        state.waiting = {"버스":"bus","기차":"train","전철":"subway","지하철":"subway"}.get(vehicle.group(),vehicle.group())
    if state.waiting and re.search(r"왔(?:다|어|네)|도착했|탔어|타야겠|탈게|arrived|ishere|onboard", text) and not re.search(
            "나왔|안왔|안탔|못탔|아직|던데|notyet|hasnt",text):
        state.waiting, state.invite, state.round = "", False, -1
        return say("짐 잘 챙기고, 편하게 다녀오세요!" if state.bag else "드디어 왔군요. 편하게 다녀오세요!",
                   "Enjoy the ride, and remember your bag!" if state.bag else "There it is! Enjoy the ride.", "bright")
    if re.search("가방|짐|bag|luggage",text) and re.search("하나|한개|한쪽|onebag|justone|onlyone",text):
        state.bag, state.topic = "one","bag"
        state.round = -1
        return say("아, 오늘은 가방 하나만 들고 나오셨군요." + (" 그래도 옆이 널찍하면 좋죠." if state.last_pick==2 else ""),
                   "Ah, just one bag today. Got it.")
    # “무슨 색”은 새 단서가 아니다. 먼저 회상 여부를 보고 응답에서 확인한 색만 사용한다.
    if re.search(r"(?:가방|배낭).{0,6}(?:무슨|뭔|어떤|뭐)|whatcolo[u]?r",text):
        if state.bag and state.bag not in {"one","many"}:
            return say(f"{state.bag}이라고 하셨어요.", f"You said {state.bag}.")
        return say("지금 이 대화에서는 색깔을 듣지 못했어요.","I haven’t heard the color in this chat.")
    if (color := re.search(r"(?:가방|배낭)(?:은|이|색은|색깔은)?([가-힣]{1,6}색)|(?:my)?bagis([a-z]{3,14})", text)):
        state.topic, state.bag = "bag", color.group(1) or color.group(2)
        return say(f"{state.bag} 가방이군요.", f"A {state.bag} bag, got it.")

    if match := play(state, text, en):
        state.question = discussion.Question()
        message, face, choices = match
        return say(message, message, face, choices=choices, tag="game")
    if re.search("심심|지루|기다리|기다려|할게없|bored|waiting", text) and not re.search("안심심|notbored",text):
        if state.quiet:
            return say("시간이 천천히 흐르는 것 같을 때가 있죠.", "Sometimes time passes so slowly.")
        state.invite = True
        intro = ("기다리는 시간은 유독 길게 느껴지죠." if state.waiting else "별일 없는 날도 길게 느껴지죠.")
        return say(intro+" 밸런스 게임 한 판 할까요?", "Time can drag. Want to play Would You Rather?", "curious",
                   choices=["Yes","Just talk"] if en else ["좋아","그냥 얘기하자"])
    state.invite = False

    if re.search("뭘모|뭐모|뭐를모|무엇을모|무슨.{0,4}모|whatdoicollect|whatwasicollect|뭐였지",text):
        if state.collection:
            return say(f"{state.collection} 모으신다고 했어요.",f"You said you collect {state.collection}.")
        return say("지금 대화에선 뭘 모으시는지 아직 못 들었어요.", "You haven’t told me what you collect in this chat.")
    collect = re.search(r"([가-힣a-z]{1,20}?)(?:을|를)?\s*(?:모(?:아|으는|으고|았어)|수집(?:해|하|중))",raw)
    english = re.search(r"\b(?:collect|collecting)\s+([a-z -]{2,25})",raw,re.I)
    if collect or english:
        subject = re.sub(r"^(?:요즘|난|나는|저는|최근에|요새)", "", (collect or english).group(1))
        if subject:
            state.collection, state.topic = subject,"collection"
            if state.quiet:
                return say(f"{subject} 모으는 재미가 있군요.", f"So you collect {subject}.")
            return say(f"{subject} 모으시는군요. 그중에 제일 아끼는 건 어떤 거예요?",
                       f"You collect {subject}! Do you have a favorite?", "curious")
    if re.search("카메라|사진|흑백|필름|첫장|첫컷|camera|photograph|firstshot|firstphoto",text):
        state.topic = "camera"
        state.item = "필름 카메라" if "필름" in text or "film" in text else state.item or "카메라"
    if state.topic=="camera":
        if lender or re.search("빌렸|빌린|borrow|lentme",text):
            state.borrowed = True
            return say("아, 직접 산 게 아니라 빌린 "+state.item+"군요. 제가 바로잡을게요.",
                       "Ah, a borrowed camera. Thanks for the correction.", "sorry")
        if re.search("샀|구입|장만|bought",text):
            state.borrowed = False
            if state.quiet:
                return say(state.item+"를 새로 장만하셨군요.", "You have a new camera.")
            return say(state.item+"를 장만하셨군요. 어떤 사진을 제일 먼저 찍고 싶어요?",
                       "A new camera! What would you like to photograph first?", "curious")
        if re.search("흑백|모노크롬|blackandwhite|monochrome",text):
            state.mono = not re.search("말고|아니|싫어|notblack",text)
            if state.mono and not re.search("첫장|첫컷|추천|뭐가|first|suggest",text):
                return say("흑백이면 빛하고 그림자가 더 도드라지겠어요.", "Black and white can bring out light and shadow.")
        if re.search("컬러|칼라|색감|colo[u]?r",text):
            state.mono = False
            return say("이번에는 색을 살려서 찍고 싶으시군요.", "This time you’d like to keep the colors.")
        if re.search("고맙|고마|감사|thank",text):
            if state.borrowed:
                return say("“카메라 빌려줘서 고마워. "+("흑백으로 " if state.mono else "")+"찍은 첫 사진은 너한테 제일 먼저 보여 줄게!”는 어때요?"
                           if not state.quiet else "“카메라 빌려줘서 고마워. 첫 사진은 너한테 먼저 보여 줄게” 정도가 좋겠어요.",
                           "Try “Thanks for lending me your camera. You’ll get the first look at my photos!”")
            return say("어떤 점이 고마웠는지 한 가지만 콕 집어 말해 봐요.", "Name one thing you really appreciated.")
        if re.search("첫장|첫컷|뭐가|무엇|뭘찍|뭐찍|다른건|다른거|또뭐|first|whatshould|somethingelse",text):
            if state.last=="shot":
                return say("골목 벽에 비친 나뭇잎 그림자도 좋아요. 바람이 잦아드는 순간을 기다려 봐요.",
                           "Try leaf shadows on a wall just as the breeze dies down.", tag="alternate")
            return say("첫 장은 햇빛이 비치는 창가의 컵을 찍어 봐요. "+("흑백이면 긴 그림자와 테두리가 또렷해져요."
                       if state.mono else "세로로 담으면 길게 늘어진 그림자도 들어와요."),
                       "Try a cup by a sunny window. "+("Its shadow will stand out in black and white."
                       if state.mono else "A vertical frame leaves space for the shadow."), tag="shot")
        if state.borrowed and re.search("어디서|어떻게|뭐라고|기억|remember",text):
            return say(state.item+"를 빌렸다고 하셨어요.", "You said you borrowed the camera.")
    if re.search("응원해|응원부탁|cheermeon|wishmeluck",text):
        return say("준비한 만큼만 차근차근 해 봐요. 응원할게요!", "One step at a time. I’m rooting for you!", "cheer")
    if re.search("웃겨|재밌네|웃겼|재밌었|funny",text) and not re.search("안웃|별로|안재밌|notfunny",text):
        return say("같이 웃을 얘기가 생겼네요.", "That gave us something to laugh about.", "laugh")
    if re.search("농담이|장난이|웃기지|justkidding|joking",text):
        return say("아, 장난이었군요. 이제 알겠어요.", "Ah, you were kidding. I get it now.", "laugh")
    if re.search("좋아해|먹어봤|맛있을까|먹고싶|맛있어|맛있겠|doyoulike|haveyoutried",text) and re.search(
            "고기|삼겹|국밥|냉면|밥|떡볶|갈비|빵|라면|커피|케이크|피자|파스타|수박|음식|pork|food|pizza|coffee",text):
        state.topic="food"
        if re.search("삼겹|갈비|고기|pork",text):
            return say("직접 맛보진 못해도, 노릇하게 구운 고기를 한입에 싸 먹는 재미는 상상돼요.",
                       "I can’t taste it myself, but I can imagine the contrast of crisp edges and a fresh lettuce wrap.")
        return say("직접 먹어 보진 못해요. 맛을 말로 들을 때가 제일 생생해요.",
                   "I can’t taste it myself, but I enjoy hearing how you describe it.")
    if re.search("가봤|다녀봤|먹어봤|어디살|한잔할래|마셔봤|너도.{0,8}적있|haveyoubeen|doyoulive|haveyouever",text):
        return say("저는 직접 가 본 경험은 없어요. 여기서 이야기를 나눌 수 있어요.",
                   "I don’t have first-hand experiences. I can talk about yours, though.")
    if "설렘" in feelings or en and "excited" in text:
        return say("기다리는 시간까지 설레는 일이군요.", "Even the anticipation feels exciting.", "bright")
    if "기쁨" in feelings and not info["conditional"] and not info["past_emotions"] and not info["others"] and not daily.QUOTE.search(raw):
        return say("반가운 얘기네요. 오늘의 그 기분, 오래 남으면 좋겠어요.", "I hope that good feeling stays with you.", "bright")
    if re.search("다녀왔|여행갔|여행했|여행때|여행갔다|lasttrip|traveled|travelled",text):
        state.topic = "trip"
        if not state.quiet:
            return say("그 여행에서 지금도 생각나는 장면이 있어요?", "What scene from that trip stayed with you?", "curious")
    if state.topic == "trip" and re.search("남아|기억|떠올|생각나|remember|남았",text):
        return say("그 순간이 여행을 떠올리게 해 주는군요.", "That moment still brings the trip back.")
    if re.search("안녕|반가워|그냥얘기|수다떨|수다시작|^hi$|hello|justtalk",text):
        return say("좋아요. 오늘 있었던 일부터 두서없이 말해도 돼요.", "Sure. We can talk about anything on your mind.")
    # 새 취미로 주제가 바뀌면 질문·정정의 대상도 함께 바꾼다. 장기 성향이나 여행 조건으로 옮기지 않는다.
    if re.search(r"(?:내|나의|제)취미.{0,6}(?:뭐|기억|맞혀|맞춰)|whatsmyhobby|remembermyhobby",text):
        if state.interest:
            return say(f"아까 {state.interest} 얘기를 하셨어요.", f"You mentioned {state.interest}.")
        return say("아직 취미 얘기는 못 들었어요.", "You haven’t told me about a hobby yet.")
    if re.search(r"취미.{0,5}(?:그만|아니|관뒀)|이제.{0,6}안해|stoppedmyhobby",text):
        state.interest = ""
        return say("그 얘기는 이제 접어 둘게요.", "I’ll leave that topic there.")
    interest = re.search(r"(?:취미(?:는|가|로)?|요즘|요새)\s*([가-힣]{2,12}?)(?:이야|야|예요|이에요|에\s*빠|[을를]\s*(?:좋아|시작|배우|해|했|하고))",raw)
    hobby = re.search(r"\b(?:my hobby is|i enjoy|i took up|i started)\s+([a-z ]{2,23})",raw,re.I)
    if interest or hobby:
        state.interest = (interest or hobby).group(1).strip()
        if state.quiet:
            return say(f"{state.interest} 이야기군요.", f"I hear you talking about {state.interest}.")
        return say(f"{state.interest}에 관심이 있으시군요. 처음엔 어떻게 시작했어요?",
                   f"What got you into {state.interest}?", "curious", tag="hobby")
    if state.last=="hobby" and state.interest:
        return say(f"그렇게 {state.interest}에 빠지게 되셨군요.", f"So that’s how you got into {state.interest}.")
    if re.search("노래|음악|플레이리스트|music|song",text) and re.search("듣|들었|들어|들으|listening|listen",text):
        if state.quiet:
            return say("음악 듣는 시간이군요.", "Time for a little music.")
        return say("어떤 노래를 듣고 계세요? 가사가 좋은지, 멜로디가 좋은지도 궁금해요.",
                   "What are you listening to? Do you notice the lyrics first, or the tune?", "curious", tag="song")
    if state.last=="song":
        return say("그 곡이 오늘의 분위기를 담아 주나 봐요.", "That sounds like a fitting soundtrack for today.")
    if re.search(r"잠(?:이|을)?(?:안와|안오|못자|못잤|설쳤)|cantsleep|couldntsleep",text):
        return say("잠이 안 오는 밤은 유난히 길게 느껴지죠. 여기서 잠깐 이야기 나눠도 좋아요.",
                   "Sleepless nights can feel long. We can talk for a bit.", "empathyA")
    if state.quiet:
        return say("천천히 말씀해 주세요." if state.last=="quiet" else "네, 듣고 있어요.",
                   "Take your time." if state.last=="quiet" else "I’m listening.", tag="pause" if state.last=="quiet" else "quiet")
    if re.fullmatch("응+|그래|네|맞아|맞지|맞아요|yes|yeah|right",text):
        return say("그렇군요. 이어서 들을게요.", "I see. I’m listening.")
    if state.topic=="collection" and state.collection and re.search("처음|선물|아끼|제일|좋아|favorite",text):
        return say(f"모으신 {state.collection} 중에서도 특별한 사연이 있군요.", "That one has a story of its own.")
    # 답을 모르는 정보 질문도 감정 질문으로 돌려보내지 않는다.
    if not en and re.search(r"알려|어떤|무엇|왜|얼마|추천|방법|고르|고를|아냐고|얘기해|어떻게|있을까|알아|[?？]",raw):
        return say("그 부분까지 정확히 답하기는 어려워요. 확인되지 않은 내용을 지어내진 않을게요." if state.last!="limit"
                   else "지금 가진 정보로는 더 정확하게 확인할 수 없어요.", "", tag="limit")
    # 모르는 화제는 대답을 지어내지 않는다. 짧은 주제어만 되묻고 같은 질문이 반복되지 않게 한다.
    topic = re.search(r"(?:^|\s)([가-힣]{1,10}?)(?:에\s*관해|에\s*대해|이라는|이란|라는|을|를|에서|한테)(?:\s|$)",raw)
    if topic and state.last!="topic":
        return say(f"‘{topic.group(1)}’ 얘기를 조금 더 들려주실래요?", "Tell me a little more about that?", "curious", tag="topic")
    if state.last=="unclear":
        return say("그 부분은 제가 잘 모르겠어요. 아는 척하진 않을게요.", "I don’t know enough to say.", tag="listen")
    return say("제가 그 얘기를 다 따라가진 못했어요. 어떤 부분이 가장 마음에 남았어요?",
               "I didn’t catch all of that. What stood out most to you?", "curious", tag="unclear")

