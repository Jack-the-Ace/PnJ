"""175의 확인된 표현·117의 현재 문맥 → 표시 전용 공감. 회원·관광·추천 상태에는 쓰지 않는다.
[수업 기반] 01/01_basic.py 56~105행의 집합·함수, 06/03 셀 4·6의 정규화와 맞춤 토큰화,
06/07 셀 2의 문맥별 비교, 08/02 94~119행 조건 분기.
[변경 이유] 같은 단어라도 말한 사람과 부정 방향이 다르다. 형태소 빈도 대신 조사와 어미를 남기고
102의 절 분리, 117의 화자와 시간 판정, 118의 희망 표현을 재사용한다. 표현 사전은 학습 자료가 아니다.
"""
import json
from pathlib import Path
import re

from . import _016_baseline as base
from . import _102_context_rules as scope
from . import _117_daily_context as daily
from . import _118_daily_reply as reply
from . import _125_display_guard as guard


from . import _193_turn as spoken
from . import _209_voice as voice

LEXICON = json.loads(Path(__file__).with_name("175_daily_words.json").read_text(encoding="utf-8"))


def read_words(section="entries"):
    """사전에 직접 쓴 표기만 허용한다. 표기 사이의 공백만 유연하게 인식한다."""
    words = {}
    for row in LEXICON[section]:
        if not row["service"]:
            continue
        label = row.get("emotion") or row["activity"]
        for variant in [row["word"], *row["variants"]]:
            compact = base.normalize(variant).replace(" ", "")
            # [추가 개념] re.escape는 사전의 기호를 정규식 명령이 아닌 글자 자체로 읽는다.
            # 긴 표기가 짧은 단어에 가려지지 않도록 016의 mentions와 같이 긴 일치를 우선한다.
            words.setdefault(label, set()).add(compact)
    return {label: re.compile("|".join(r"\s*".join(map(re.escape, w)) for w in sorted(forms, key=lambda s: (-len(s),s))))
            for label, forms in words.items()}


WORDS = read_words()
GOAL = {
    "혼밥":"혼자서 맛있는 한 끼를 즐기", "혼영":"혼자서 영화 한 편을 보",
    "혼코노":"혼자서 좋아하는 노래를 실컷 부르", "물멍":"물결을 바라보며 쉬",
    "불멍":"불빛을 가만히 바라보며 쉬", "카페투어":"여러 카페를 한 곳씩 둘러보",
    "감성카페":"분위기 좋은 카페에 들르", "미식":"맛있는 곳을 찾아다니",
    "멍때리기":"아무 생각 없이 잠깐 멍하니 있", "사진":"오래 남을 사진을 찍",
    "빵집":"빵집을 하나씩 찾아다니", "북캉스":"책 한 권과 함께 여유를 보내",
    "노래방":"노래방에서 노래를 부르", "서점":"동네 책방을 둘러보",
    "야경":"야경을 감상하", "놀이":"마음껏 놀", "늦잠":"아침에 늦잠을 자",
    "호캉스":"숙소에 머물며 편하게 쉬", "휴식":"느긋하게 쉬",
    "혼술":"혼자 한잔하", "클럽":"클럽에서 즐기", "춤":"춤추",
    "산책":"산책하", "카페":"카페에 들르", "전시":"전시를 보",
}
# 073이 탭 안에서만 보존할 수 있는 닫힌 목록이다. 사건·기분 단서로 장소를 확정하지 않는다.
TALK_CUES = frozenset(WORDS) | {
    "프로젝트", "과제", "시험", "발표", "업무", "공부", "감기", "마무리", "피로",
    "기쁨", "우울함", "울적함", "답답함", "영어", "식사", "치킨", "실내", "휴식",
}
RELATION = re.compile(r"(친구|동료|동행인?|언니|누나|동생|형|오빠|엄마|아빠|이모|아내|남편|팀원|가족)(?:들)?(?:은|는|이|가)")
REQUEST = re.compile(r"좋겠|가자|갈까|가고|갈래|자야지|가볼|보고\s*싶|하자|할래|하러|하고\s*싶|싶|해\s*볼|추천|보자|볼래|해야지|필요|야겠|출래|놀래|뿌시기|할까|찾아|보러|어때|즐기|하고파|겠어|want|i'd like|let's")
DROP = re.compile(r"취소|포기|빼|말고|안\s*(?:갈|가|볼|마실|마셔|먹|할|하|보)|싫|별로|원치|않|그만|철회|제외|ㄴㄴ|\b(?:don't|not|avoid|skip|instead of|without)\b")
DEVICE = re.compile(r"이어폰|배터리|휴대폰|충전기|스마트폰|핸드폰|노트북|기기|보조배터리|전기차|시계|카메라|폰이?|태블릿")
EVENT = re.compile(r"(프로젝트|과제|시험|발표|업무|공부|행사|공연|준비|일)(?:이|가|을|를|도)?\s*(?:드디어|모두|다|마침내|무사히|방금|끝까지|\s)*(?:마쳤|끝났|끝냈|끝나서|완료했|해냈)")
TASK = re.compile(r"(프로젝트|과제|시험|발표|업무|공부)")
DONE = re.compile(r"합격(?:했|이야|이에|이다)|합격\s*소식|수상했|우승했|당첨됐")
NEW_MOOD = re.compile(r"이제|지금|나아졌|회복|괜찮|기운.{0,3}돌아|피곤.{0,4}않|안\s*피곤|no longer|feel better")


def segments(text):
    """인용은 지우고 타인의 말 뒤에 본인 주어가 나오면 시점·주체를 다시 읽는다."""
    plain = base.normalize(daily.QUOTE.sub(" ",text))
    plain = re.sub(r"(?<=\s)(?=난\s|전\s|내가\s|나는|저는|지금은|이젠|이제는)", ". ", plain)
    for clause, owner in scope.frames(plain):
        other = RELATION.search(clause)
        if other or re.search(r"다(?:던데|길래|는데|더라|시더라|고\s*(?:해|하|했))|(?:다는|라는)\s*(?:친구|동료|가족|언니|동생|형)|싶대|쟤는|싶어\s*해", clause):
            owner = "other"
        yield clause, owner, other.group(1) if other else ""


def reject(label, clause, start, end):
    """일치 위치 좌우의 적용 범위를 본다. 감정 평가, 기기 상태와 작품 묘사를 구별한다."""
    left, right = clause[:start], clause[end:]
    if re.search(r"[가-힣]면(?![서적])",left):
        return True
    if daily.PAST.search(clause) or scope.DIRECT_NEG.search(left) or daily.NEGATED.match(right):
        return True
    if re.match(r"^(?:\s|이고|는|은|가|이|거|건|건데|보다|도|만|지|하|해|고|진|라는|란){0,7}(?:아니|아냐|않|싫|안\s|별로|없|대신|말고|취소|제외|빼|줄\s*알|라면|면|으면|뜻|관련|다더|대요|될까)",right):
        return True
    if re.search(r"희망사항|뜻이|뜻은|무슨\s*의미|인용|정의|가사|드라마|노래\s*제목", clause):
        return True
    if label in {"피로","활기","무료함","분노"} and re.search(
            r"줄의|선수|분위기|국물|국이|국은|간이|반찬|귀여|경기장|관객|영화|강연",clause):
        return True
    if label == "피로" and DEVICE.search(clause):
        return True
    if label == "호캉스" and re.search(r"마치고|다녀왔|끝났|기억", right):
        return True
    if label == "클럽" and re.search(r"독서|북\s*$|동아리|동호회", left):
        return True
    if label == "긍정적 전환" and re.match(r"\s*(?:보이|보여|진|지|하|할|한다)", right):
        return True
    if label in GOAL or label in {"배달","넷플릭스","뚜벅이"}:
        if re.search(r"[어으]면|[가오되프다리이부싸지]면(?!서)|만약",clause):
            return True
        if DROP.search(right[:13]) and not re.search(r"싶|갈래",right[:6]):
            return True
        if re.search(r"(?:안|취소한|이미|어제|대신할|아닌|싫은|\bnot|\bwithout)\s*$", left):
            return True
        if re.search(r"(?:다녀|구경하고|보고|하고|마시고|시켜먹고)\s*왔|했었|갔어|했어요|했어$|싶었",right):
            return True
        if label not in {"호캉스","넷플릭스","배달","뚜벅이"} and not (
                REQUEST.search(clause) or re.fullmatch(r"(?:요|이요|이나|도|만|\s)*",right)):
            return True
    if label not in GOAL and re.search(r"듯한|듯이|하면|싶어|싶다|내일|다음\s*주",right[:5]):
        return True
    return False


def signals(text, contextual=True):
    """사전 탐색 결과 → 본인과 타인의 표시 단서. 비교 B는 문맥 검사를 끄며 서비스는 항상 C만 쓴다."""
    mine, others, phrases = [], [], []
    for clause, owner, relation in segments(text) if contextual else [(base.normalize(text),"self","")]:
        if contextual and owner != "self":
            if relation:
                others.append((relation, clause))
            continue
        phrases.append(clause)
        for start, end, label in base.mentions(clause, WORDS):
            if not contextual or not reject(label, clause, start, end):
                daily.add(mine,label)
    own = ". ".join(phrases)
    if contextual:
        if re.search(r"안\s*마|마시(?:지|고\s*싶지)\s*않|금주|술.{0,6}(?:취소|말고|싫|빼)",own):
            mine = [w for w in mine if w!="혼술"]
        if re.search(r"호텔.{0,6}(?:잠만|싫|취소|말고|별로)|호캉스.{0,6}(?:취소|말고|별로|싫|대신)|잠만\s*자", own):
            mine = [w for w in mine if w!="호캉스"]
        if re.search(r"(?:오늘|이제|지금).{0,7}(?:괜찮|나아|회복|기운.{0,4}돌아)",own):
            mine = [w for w in mine if w not in {"당황","피로","충격","분노","처짐"}]
    return mine, own, others


def _baseline_cues(text):
    """기분 발화 → 정해진 단서만 최대 12개. 이전 상태를 저장하거나 다른 회원에게 전달하지 않는다."""
    data = daily.describe(text)
    cues, own, _ = signals(text)
    if data["language"] == "en":
        cues.insert(0,"영어")
    task = TASK.search(own)
    if task and not daily.PAST.search(own) and re.search(
            r"(?:하느라|길어져|때문|마치|끝내|준비|으로|로|에|하다|해서|야근|하다가|매달|밤샌|끝났).{0,12}(?:피곤|지쳤|기\s*빨|방전|힘들|힘든)",own[task.end():]):
        daily.add(cues,task.group(1))
    daily.add(cues, *(data["emotions"] + data["events"]))
    if "피로" in cues and (DEVICE.search(own) or not own or NEW_MOOD.search(own) and "괜찮" in own):
        cues.remove("피로")
    if "치킨" in own and not DROP.search(own):
        daily.add(cues,"치킨")
    return [word for word in cues if word in TALK_CUES][:12]


def hotel_reply(cues, own, previous=()):
    """숙박과 함께 직접 말한 행동만 조합한다. 가능한 객실이나 취식 여부는 여기서 확정하지 않는다."""
    if "호캉스" not in cues:
        return ""
    if not re.search("[가-힣]", own):
        if "넷플릭스" in cues:
            return "A staycation with time for Netflix sounds lovely. Let's check what each room offers."
        return "Let's leave room in your plans for a quiet stay at the hotel."
    wishes = []
    if "넷플릭스" in cues:
        wishes.append("넷플릭스도 보고")
    if re.search("치킨",own) and "배달" in cues:
        wishes.append("치킨도 시켜 드시면서")
    elif "배달" in cues:
        wishes.append("좋아하는 음식을 시켜 드시면서")
    elif not wishes and "늦잠" in cues:
        wishes.append("늦잠도 주무시고")
    if wishes:
        return "호텔에서 " + " ".join(wishes) + " 푹 쉬고 싶으시군요. 객실마다 다른 점도 같이 살펴봐요."
    if "피로" in previous and not NEW_MOOD.search(own):
        task = next((w for w in previous if w in {"업무","과제","프로젝트","발표","시험","공부"}), None)
        intro = f"{reply.particle(task,'을를')} 챙기느라 피곤할 때는" if task else "기운이 많이 빠진 날엔"
        return f"{intro} 멀리 다니지 않아도 좋죠. 이번엔 숙소에서 쉴 시간을 넉넉히 잡아 봐요."
    if "감기" in previous and not NEW_MOOD.search(own):
        return "감기도 걸리셨으니 이번엔 숙소에서 보내고 싶은 시간부터 생각해 봐요."
    return "이번에는 호텔에서 보내는 시간 자체가 여행이네요. 일정을 빽빽하게 채우지 않아도 좋겠어요."


def first_reply(text, data, *, contextual=True):
    """문맥상 확실한 근거를 조합할 수 있을 때에만 118의 응답을 보완한다."""
    cues, own, other = signals(text, contextual)
    moods, events = data["emotions"], data["events"]
    if contextual and re.search(r"만약|(?:빠지|느껴지|들|되|가|오|싸|프|이|좋으|있으|없으)면(?!서)",own):
        return ""
    if not own or data["user_uncertain"] or not text.strip():
        return ""
    if data["language"] == "en":
        if "호캉스" in cues and not DROP.search(own):
            return hotel_reply(cues, own)
        return ""
    if contextual and (data["required"] or data["conditional"] or data["changes"] or
                       scope.META_NEG.search(own) or re.search(r"알레르기|필수|반드시|휠체어|계단|꼭\s",own)):
        return ""
    # [PnJ 적용] 웃음·눈물·초성은 감정이나 장소의 근거가 아니다. 명시한 부정과 주변 명사를 우선한다.
    if contextual:
        if len(moods)>1 and events:
            return ""
        if moods == ["피로"] and not (cues or events or data["wishes"] or data["avoided"] or other) and not daily.PAST.search(own):
            return "피곤할 때는 일정을 정하는 것도 일이죠. 오늘은 마음이 가는 것부터 하나씩 골라 봐요."
        short = re.sub(r"[.!?\s]+","",text)
        if re.fullmatch("[ㅋㅎㅠㅜㄴㅇㄱㅈㅅㅊㄹ]+", short):
            return "편하게 얘기해 주세요. 한두 마디부터 시작해도 좋아요."
        if re.search(r"(?:국물?|간|반찬|요리|소스|맛)(?:이|가|은|는|도).{0,8}심심",own):
            return "간이 조금 약했나 봐요. 어떤 음식이 입맛에 더 잘 맞으세요?"
        if re.search(r"안\s*웃|웃기지\s*않",own):
            return "웃어넘길 일은 아니었나 봐요. 어떤 일이 있었는지 편하게 얘기해 주세요."
        if re.search(r"킹\s*받.{0,6}귀여",own):
            return "얄미운데 귀여운 구석도 있나 봐요."
        if re.search(r"미쳤|미친",own):
            if re.search(r"가격|비용|입장료|요금|물가", own):
                if re.search(r"비싸|안\s*가|안\s*갈",own):
                    return "그 가격이면 선뜻 가기 어렵겠어요. 비용부터 살펴보는 게 좋겠네요."
                return "가격이 눈에 띄셨군요. 생각보다 비쌌나요, 아니면 반대였나요?"
            if re.search(r"맛이?|풍미",own) and not re.search("맛집",own):
                return "그 맛이 꽤 인상에 남으셨네요. 어떤 점이 제일 기억에 남아요?"
            if re.search(r"사람.{0,6}많|인파|붐비|북적",own):
                return "사람이 꽤 많았나 봐요. 이번엔 덜 붐비는 쪽이 좋으세요?"
        if re.search(r"수다|얘기.{0,6}들어|이야기.{0,6}해도",own) and not DROP.search(own):
            return "그럼요. 여행 얘기가 아니어도 좋아요. 무슨 얘기부터 해 볼까요?"
        if re.fullmatch(r".{0,6}(?:고마워|감사해|감사합니다)(?:요)?",own):
            return "저도 함께 이야기할 수 있어서 좋아요."
        if DEVICE.search(own) and "방전" in own and not DROP.search(own) and not daily.PAST.search(own):
            return "배터리가 다 됐군요. 필요할 때 쓰려면 충전부터 챙겨야겠어요."
        if (re.search(r"혼술|술|맥주",own) or any(re.search(r"술|맥주",line) for _,line in other)) and re.search(r"안\s*마실|마시지\s*않|마시고\s*싶지\s*않",own):
            if "춤" in data["wishes"] or "춤" in cues:
                return "술은 마시지 않고 춤만 즐기고 싶으시군요. 그 두 가지를 같이 생각해 볼게요."
            return "오늘은 술을 마시지 않는 쪽으로 마음을 정하셨군요."
        if re.search(r"예전|어제|아까|지난",own) and NEW_MOOD.search(own) and re.search("괜찮(?:아|네|은데)",own):
            if not re.search(r"괜찮(?:은\s*건|지|진|지는)\s*(?:않|아니)",own):
                return "지금은 괜찮으시다니 다행이에요. 오늘 기분에 맞춰 천천히 정해 봐요."
        if re.search(r"아무\s*것도.{0,7}(?:하기\s*싫|하고\s*싶지\s*않|안\s*하고)",own):
            if "나쁘지 않" in own or "괜찮음" in moods:
                return "기분이 나쁘지 않아도 아무것도 하고 싶지 않은 날이 있죠. 꼭 일정으로 채우지 않아도 돼요."
        if re.search(r"몸.{0,5}힘든",own) and "설렘" in moods and not data["wishes"]:
            return "몸은 힘들어도 설레는 마음이 함께 있군요. 그 설렘도 누릴 수 있게 천천히 가요."
        has_cold = "감기" in events or (
            re.search(r"감기(?:에)?\s*걸려\s",own) and not daily.PAST.search(own))
        if has_cold and (data.get("task") or TASK.search(own)) and not data["wishes"]:
            task = TASK.search(own)[1] if TASK.search(own) else data["task"]
            sentence = f"하필 {reply.particle(task,'을를')} 챙겨야 할 때 감기까지 걸리셨네요."
            if "우울함" in moods or "울적함" in moods:
                word = "우울" if "우울함" in moods else "울적"
                return sentence + f" 기분도 {word}하시다니, 오늘은 무리하지 않는 선에서 함께 생각해 봐요."
        if DONE.search(own) and not re.search(r"듯|처럼|된\s*기분|으면|했을|했었다|아니|않|어제|친구|동료|싶|취소|걱정|불안",own):
            what = "합격" if "합격" in own else "우승" if "우승" in own else "수상" if "수상" in own else "당첨"
            return f"{what}을 축하해요! 이 소식을 어떻게 기념하고 싶으세요?"
        done = EVENT.search(own)
        if done and not daily.PAST.search(own) and not re.search(r"미뤄|아니|않|취소|싶었|끝났으면|끝났을|아쉽|섭섭|실망|끝난다면", own):
            if "놀이" in cues or "신나게 놀기" in data["wishes"]:
                return f"{reply.particle(done[1],'이가')} 드디어 끝났네요! 그동안 고생 많으셨어요. 오늘은 마음껏 즐길 만한 곳을 같이 찾아봐요."
            if "홀가분함" in moods:
                return f"{reply.particle(done[1],'을를')} 마치고 한숨 돌리시는군요. 그동안 고생 많으셨어요."
        if other and not data["avoided"]:
            person, clause = other[-1]
            theirs = next((w for w in ("클럽","술","혼코노","공연","전시") if w in clause),None)
            if theirs and not DROP.search(clause) and re.search(r"가자|보자|싶|갈래|가겠|마시자",clause):
                wants_rest = re.search(r"쉬고\s*싶|그냥\s*쉴래",own) and not DROP.search(own)
                if "호캉스" in cues or "휴식" in data["wishes"] or wants_rest:
                    who = {"친구":"친구분","엄마":"어머니","아빠":"아버지"}.get(person,"같이 가는 분")
                    goal = {"혼코노":"코인 노래방","술":"한잔하는 자리"}.get(theirs,theirs)
                    where = "숙소에서 " if "호캉스" in cues else ""
                    return f"{reply.particle(who,'은는')} {reply.particle(goal,'을를')} 원하시지만, 오늘은 {where}편히 쉬는 쪽이 더 끌리시는군요."
        if (re.search(r"(?:호캉스|호텔)(?:는|은|가|이)?\s*(?:별로|말고|싫)", own)
                and not data["wishes"] and not other and not re.search(r"아닌|아니|찮|않|없|했었",own)):
            return "이번에는 호텔에서 시간을 보내는 쪽은 빼고 생각해 볼게요."
    if data["avoided"] and contextual:
        return ""
    if "긍정적 전환" in cues:
        lead = "예정이 바뀐 덕분에 " if "취소" in own else ""
        if "늦잠" in cues:
            return lead + "아침에 조금 더 주무실 여유가 생겼네요. 그 시간은 비워 두어도 좋겠어요."
        if re.search(r"(?:^|\s)비(?:가|온| |라니)|소나기",own):
            return "비 소식도 반가우시군요. 빗소리를 들으며 보낼 시간을 생각해 봐도 좋겠어요."
        return "생각과 달라진 점이 오히려 마음에 드셨군요."
    if "호캉스" in cues:
        return hotel_reply(cues, own)
    if "피로" in cues and ("춤" in cues or "클럽" in cues):
        action = "클럽에서 놀" if "클럽" in cues else "춤추"
        return f"기운은 빠졌어도 {action}고 싶은 마음은 그대로네요. 즐기다가 쉬어 갈 여유도 두면 좋겠어요."
    if "활기" in cues and "춤" in cues:
        return "오늘 그 흥을 춤으로 풀고 싶으시군요! 몸을 움직이며 즐길 만한 곳을 찾아봐요."
    if "피로" in cues and "혼술" in cues:
        return "기운이 많이 빠지셨나 봐요. 오늘은 혼자만의 시간을 갖고 싶으시군요."
    if contextual and moods and data["wishes"] and not set(cues)-{"산책","춤","전시","카페","혼술"}:
        if moods == ["답답함"] and "산책" in data["wishes"]:
            return "답답할 때 잠깐 걷다 보면 눈앞에 보이는 풍경도 달라지죠. 걸을 곳을 함께 골라 봐요."
        return ""
    if "피로" in cues and not data["wishes"]:
        if "번아웃" in own:
            return "계속 힘을 쏟다 보니 많이 지치셨나 봐요. 오늘은 잠시 숨 돌릴 여유를 두면 어떨까요?"
        if re.search("출퇴근|출근|퇴근",own):
            return "오가는 길만으로도 기운이 많이 빠지셨겠어요. 이번엔 서두르지 않아도 좋은 곳을 같이 생각해 봐요."
        return "기운이 많이 빠지셨나 봐요. 오늘은 어떤 속도가 편할지부터 생각해 봐요."
    if contextual and len(moods)>1:
        return ""
    for word in cues:
        if word in {"전시","산책","클럽","카페","춤","혼술"} and word in data["wishes"]:
            continue
        if word in GOAL:
            if word == "물멍":
                return "가만히 물결을 바라보는 시간도 좋죠. 발길을 멈추고 쉬어 갈 곳을 찾아봐요."
            if word == "혼영":
                return "혼자 영화 한 편, 좋네요. 보고 싶은 작품과 시간에 온전히 맞출 수 있겠어요."
            if word == "휴식" and ("뒹굴" in own or "아무것도" in own):
                return "느긋하게 뒹굴며 쉬는 것도 좋은 하루죠. 시간을 꼭 채우지 않아도 괜찮아요."
            if word=="휴식" and "괜찮음" in moods:
                return ""
            return GOAL[word] + "고 싶으시군요. " + ("어디로 갈지는 같이 정해 봐요." if "어디" in own or "갈 데" in own else
                                               "그 시간을 중심으로 하루를 그려 봐요.")
        if word in REACTIONS:
            return REACTIONS[word]
    return ""


REACTIONS = {
    "충격":"갑작스러운 일에 정신이 없으셨겠어요. 잠시 숨을 고르고 이야기해도 좋아요.",
    "허탈":"문득 허탈한 마음이 드셨나 봐요. 어떤 순간이 제일 마음에 걸렸어요?",
    "당황":"예상 밖의 일에 당황하셨나 봐요. 당장 뭔가 정하지 않아도 괜찮아요.",
    "분노":"정말 짜증 나는 순간이었겠어요. 기분을 좀 바꿀 만한 게 있을까요?",
    "기쁨":"그만큼 행복한 순간이었다니, 좋은 소식을 나눠 주셔서 고마워요.",
    "처짐":"한풀 기운이 꺾인 것 같으시군요. 지금 편한 쪽으로 같이 생각해 봐요.",
    "활기":"오늘은 흥이 한껏 오르셨나 봐요! 그 기운으로 뭘 해 보고 싶으세요?",
    "복합":"웃기면서도 마냥 웃을 수만은 없는 일이네요.",
    "무료함":"무료한 하루에 작은 변화를 주고 싶으시면 같이 찾아봐요.",
}


def _baseline_follow(cues, text, previous=()):
    """탭의 표준 기분 단서와 이번 요청, 남은 조건 배열 → 필요할 때만 연결 문장을 돌려준다.

    [추가 개념] 서버에 대화 기록을 저장하는 대신 요청 안의 유효한 조건을 한 번씩 다시 읽는다.
    '취소했던 말 자체'를 되돌리면 이미 170이 해당 요청을 뺐으므로 앞선 희망이 복원된다.
    이전 감정은 첫 요청에만 연결한다. 최신 기분을 말했거나 조건이 복잡하면 이전 감정을 덧붙이지 않는다.
    """
    if not text.strip() or len(previous)>32:
        return ""
    current, own, _ = signals(text)
    if not own or re.search("알레르기|휠체어|계단|필수|반드시|꼭|예약|취소했|다시|변경하지",own):
        return ""
    if not re.search("[가-힣]",own):
        return hotel_reply(current, own) if not DROP.search(own) else ""
    active = set(cues).intersection(TALK_CUES)
    # 여러 번의 수정에서 앞선 희망을 확정된 일정이나 예약처럼 말하지 않는다.
    for turn in previous:
        valid, old, _ = signals(turn)
        for term in ("클럽","전시","카페","춤","호캉스","산책"):
            if term in old and DROP.search(old):
                active.discard(term)
        active.update(valid)
        if "클럽" in old and not DROP.search(old) and REQUEST.search(old):
            active.add("클럽")
    # 최근 요청에 명시적인 대체 대상이 있어야 한다. 과거 요청을 기호로 확장하지 않는다.
    if "산책" in current and re.search(r"전시.{0,6}(?:취소|말고|대신|안\s*볼|빼)",own):
        return "전시는 이번에 빼고, 걸으면서 시간을 보내고 싶으시군요."
    if "카페투어" in current and re.search(r"(?:호텔|호캉스|숙소).{0,5}(?:대신|말고|빼)",own):
        return "숙소에 머물기보다 카페를 한 곳씩 둘러보고 싶으시군요."
    if "전시" in active and "카페" in current and re.search(r"도|추가|같이|그대로",own) and not DROP.search(own):
        return "전시는 그대로 보고, 카페에서 잠깐 쉬어 가는 시간도 더해 볼까요?"
    if "춤" in current and re.search(r"술.{0,7}(빼|없이|안\s*마|말고)",own):
        return "술은 빼고 춤을 즐기는 데 집중해 볼게요."
    if "호캉스" in current:
        if "클럽" in active and re.search(r"클럽.{0,8}(?:취소|말고|빼)", own):
            return "클럽 대신 숙소에서 보내는 시간으로 바꿔 보고 싶으시군요."
        return hotel_reply(current, own, () if previous else cues)
    if "미식" in current and not DROP.search(own.split("맛집")[-1]):
        return "이번엔 먹어 보고 싶은 음식부터 골라 봐요. 맛집을 찾아다니는 재미도 있겠어요."
    if not previous and not NEW_MOOD.search(own) and "피로" in active and "산책" in current:
        return "지친 날인 만큼, 걷다가 쉬고 싶을 때 편하게 멈출 수 있는지도 함께 살펴봐요."
    return ""


def compare_reply(text, mode):
    """기준선은 125 원본이다. 표시 후보가 있을 때만 125의 기존 질문 우선 조건과 대조한다."""
    original = guard.companion_reply(text)
    if mode == "A":
        return original
    # [변경 이유] 125의 확인 질문과 국소 정정을 새 어휘가 덮지 않도록 한다.
    # 117의 기본 해석을 118로 표현한 값과 125가 선택한 문구가 다르면 125의 판단을 유지한다.
    # 호출 한 번을 줄이려고 125의 판정 규칙을 이쪽에 복제하면 두 기준이 달라질 수 있다.
    data = daily.describe(text)
    if not guard.supported(data) or original != reply.respond(data):
        return original
    return first_reply(text, data, contextual=mode=="C") or original



# [수업 기반] 06/03 셀 4·6, 06/07 셀 2, 08/02 94~116행.
# [PnJ 적용] 188이 확인한 다의어는 표제어보다 주변 목적어와 서술어를 먼저 본다.
# 175의 추가 표기는 기존 mentions와 segments를 그대로 써서 표시 문구에만 사용한다.
EXTRA = read_words("context_entries")
EXTRA_GOAL = {r["activity"]:r["phrase"] for r in LEXICON["context_entries"] if r["service"]}
GAME = re.compile(r"포켓몬|스킬|기술(?:을|이|로|인|명|로|도|$)|데미지|대미지|유희왕|카드\s*효과|마나|턴제")
ASK = re.compile(r"어때|해\s*볼|할까|보고\s*싶|즐기|가자|할래|가\s*볼|하자|[고하]\s*싶|갈래|하고파|떠나|해볼까|원해|추천|해보고|하고\s*파|할거|갈까|좋겠|놀래")
PAUSE = re.compile(r"알레르기|휠체어|접근성|필수|반드시|무조건|재료|계단|예약|안전|꼭\s|입장")
UNSURE = re.compile(r"아닐|아니|아냐|싫|별로|취소|말고|포기|그만|빼|ㄴㄴ|안\s*[가-힣]|못\s*[가-힣]|않|없|피하|대신|말자|원치|말라|했다|했어|왔어|싶었|지만\s*안|갈까\s*말까|뜻|후기|의미|라고|라는|[으가오되하이려]면(?!서)|[다래]던|했는데|했지|작년|예전에|지난|[고하]픈\s*게\s*아")
BAD_TARGET = re.compile(r"방전")


def literal_context(text):
    """기기·게임의 방전을 감정 탐색에서만 뺀다. 다른 절의 본인 피로나 활동은 보존한다."""
    if "방전" not in text:
        return text
    def replace(match):
        part = match[0]
        if DEVICE.search(part) or GAME.search(part) or re.search(r"게임.{0,8}방전|방전\s*(?:공격|기술|스킬|현상)", part):
            return BAD_TARGET.sub("전력", part)
        return part
    return re.sub(r"[^,.!?\n]+", replace, text)


def term_reply(text, cues, own, other):
    """확인된 활동의 목적어를 순서대로 잇고, 어휘만 언급한 경우는 그대로 둔다."""
    if not own or other or UNSURE.search(text) or daily.PAST.search(own) or re.search("친구|동료|동생|언니|누나|아빠|엄마|싶대|싶어해|면 좋겠다는",text):
        return ""
    if re.search(r"경기|시합|결승|중계|직관",own) and not re.search(r"경기[도장]|카드|대중교통",own):
        if re.search(r"직관|(?:경기|시합|결승|중계).{0,8}(?:보러|볼래|보고\s*싶)",own):
            return "경기를 직접 보러 가고 싶으시군요. 현장 분위기도 기대할 만하겠어요." if re.search("직관|보러",own) else "경기를 보고 싶으시군요. 어디에서 볼지 함께 생각해 봐요."
    activities = []
    for clause, who, _ in segments(text):
        if who != "self":
            continue
        for start, end, label in base.mentions(clause, {**WORDS, **EXTRA}):
            if label not in EXTRA_GOAL and label not in ("혼밥","혼코노","혼영","혼술","물멍","불멍","카페투어"):
                continue
            if label in EXTRA and (start and clause[start-1] not in " ,.!?" or
                    re.match("행|자|러|족|중|하는데|라는|라는말|인지|하고왔", clause[end:])):
                continue
            if label in EXTRA and not ASK.search(clause[end:]) and not re.search("하고파|추천|해보",clause):
                continue
            if label in WORDS and label not in cues and not ASK.search(clause[end:]):
                continue
            if label not in activities:
                activities.append(label)
    if len(activities) == 1 and activities[0] in EXTRA_GOAL:
        label = activities[0]
        if label in ("혼텔","혼커","혼여","혼놀"):
            return f"{EXTRA_GOAL[label]}고 싶으시군요. 누구한테도 시간 맞출 필요 없이 내 속도로 보내는 하루도 좋죠."
        if label in ("맛캉스","맛집 순례"):
            return f"{EXTRA_GOAL[label]}고 싶으시군요. 지금 생각나는 음식이 있으세요?"
        if label == "홈캉스":
            return "이번 휴가는 집에서 보내고 싶으시군요. 멀리 나가지 않아도 나만의 휴일을 즐길 수 있죠."
        return f"이번에는 {EXTRA_GOAL[label]}고 싶으시군요."
    if len(activities) == 2 and re.search(r"갔다가|했다가|하고|다가|다음|이어서|한\s*뒤|끝나고",own) and ASK.search(own):
        a,b = (EXTRA_GOAL.get(w) or GOAL[w] for w in activities)
        return f"{a}고, 이어서 {b}고 싶으시군요."
    if "호캉스" in cues and "치킨" in own and "배달" not in cues and re.search(r"먹|시켜",own):
        watch = "넷플릭스를 보면서 " if "넷플릭스" in cues else ""
        return f"호텔에서 {watch}치킨도 드시며 쉬고 싶으시군요. 객실에서 가능한지는 따로 확인해 봐야 해요."
    return ""


def spoken_reply(text, own, other, cues, active):
    """187에서 본 웃음·긍부정 동반, 무공백, 정정 신호를 현재 발화에만 적용한다."""
    if not own:
        return ""
    short = re.sub(r"\s+", "", own)
    if re.search(r"(?<![가-힣])(?:엄마|아빠|친구|동생|언니|누나|이모|동료)",own) and not other:
        return ""
    if other and base.NO_DRINK.search(own) and not re.search("커피|음료|물은|주스|차는|아니|거절한적",short):
        if any("술" in c and not DROP.search(c) and REQUEST.search(c) for _, c in other):
            if "춤" in cues:
                return "다른 분은 한잔하고 싶어 하셔도, 오늘은 술 없이 춤을 즐기고 싶으시군요."
            return "같이 가는 분은 한잔하고 싶어 하시지만, 오늘은 술을 안 드시겠다는 거죠. 두 분이 다르게 즐겨도 괜찮아요."
    if re.search(r"(?:싫|별로|말고|안가|아니|없|않|못|안할|ㄴㄴ|않아|그만|거짓말|반어|농담|싶었|했었|되면|했으면|일까|긴가)",short):
        if re.search(r"(?:호텔|숙소|호캉스)[은는이가]*?(?:싫어|말고|별로)",short) and re.search(r"캠핑장.{0,5}(?:자고싶|잘래|묵고싶)",short) and not re.search("않|아니|안갈|근데안|못|안자",short):
            return "호텔 말고 캠핑장에서 하룻밤 보내고 싶으시군요. 잘 곳을 정할 때 그 차이가 중요하겠어요."
        if not re.search("어이가?없|아무것도안하|아무것도하고싶지않",short):
            return ""
    if daily.PAST.search(own) or re.search("과거|작년|인용|가사|예전|싶어하는|으면|다면|라고했",short):
        return ""
    if re.search(r"어이가?없|황당해",short) and not re.search("않|안웃|맛|절경|풍경|칭찬|사진|아니",short):
        return "참 황당한 일이었나 봐요. 어떤 일이 있었어요?"
    if re.search(r"(?:^|\s)(?:비(?:가|소식|온|올)|소나기|폭우|눈이\s*온)",own) and re.search("최악|망했|짜증|속상",short) and not re.search("오히려좋|싫지|아니|않",short):
        return "날씨 소식이 영 반갑지 않으시군요. 날씨에 덜 얽매이는 쪽으로 생각해 볼까요?"
    if ("아무것도안하" in short or "아무것도하고싶지않" in short) and not re.search("싫은건|안하기싫|안하는건|나가고싶|가고싶|말자는|건아니",short):
        if re.search("호텔|숙소|호캉스|객실",short) and not re.search("호텔은싫|말고|취소|별로|싫어|아니|안가|나갈",short):
            lead = "기운이 바닥난 날엔 일정을 짜는 것도 일이죠. " if "피로" in cues or "피로" in active else ""
            return lead + "이번엔 숙소에서 아무 일정 없이 쉴 시간을 넉넉히 두면 좋겠어요."
    if re.search(r"귀찮(?:아|네|다)|귀차나|귀차니즘|귀찮은데",short) and not re.search("지않|귀찮아하",short):
        return "이것저것 챙기기 귀찮을 때가 있죠. 우선 꼭 하고 싶은 것만 남겨 봐도 좋아요."
    if "피로" in cues and not DROP.search(own) and re.search(r"(?:춤|댄스).{0,5}(?:고싶|출래|추자|추러|하자|갈래)",short):
        return "기운이 빠져도 춤은 추고 싶으시군요. 중간에 쉬어 갈 여유도 두면 좋겠어요."
    if re.search("엄청좋다|너무좋다|정말좋아|진짜좋다|넘좋다|기분짱|기분최고",short) and not re.search("싶|때|날씨|맛|가격|향기|사진|았|었|속상|최악|짜증|망|참잘|퍽|욕|힘들",short):
        return "어떤 점이 그렇게 좋았어요? 그 얘기도 듣고 싶어요."
    if re.search(r"그게아니라|그게아니고|다시생각|생각해보|아까말한",short) and re.search(r"숙소|호텔",short) and re.search("쉴|쉬고|쉬겠",short):
        return "숙소에서 쉬는 시간을 원하시는 거군요. 그 시간을 중심으로 다시 생각해 봐요."
    return ""


def current_focus(text):
    """자기 절만 돌려준다. 서로 다른 사람이 언급되면 '그 사람=나'라는 기본값을 버린다."""
    parts = spoken.attributed(text)
    if not parts:
        return text
    mine, rest = parts
    if not re.search(r"한대|했대|라고|하셨|(?:다|라|었|이)고|이래|대요|걱정|피곤|슬프|우울|아프|행복|좋아|무서|긴장|답답|지쳤|설레|힘들|속상|기분|기뻐|떨린|멘붕|기빨",rest):
        return text
    if not daily.describe(rest)["emotions"] and not signals(rest,False)[0]:
        return text
    return mine


def conversational_context(text, data, old, active, previous, later):
    """발화자·시제와 최신 요청을 먼저 확인한다. 직전 요청을 다시 저장하거나 실행하지 않는다."""
    if daily.QUOTE.search(text):
        return ""
    detail = spoken.care(text)
    if detail:
        return detail
    if PAUSE.search(text) or data["required"] or data["conditional"]:
        return ""
    mine = current_focus(text)
    if mine != text:
        if not mine:
            return old if "친구분" in old or "다른 분" in old else "그분에게 있었던 일이군요. 그 이야기를 조금 더 들려주셔도 좋아요."
        focused = daily.describe(mine)
        if focused["emotions"] or focused["wishes"]:
            return compare_reply(mine, "C")
        return "두 분이 같은 마음이라고 짐작하지 않을게요. 원하시는 쪽부터 얘기해 봐요."
    if not re.search("[가-힣]",text):
        return ""
    if data["user_uncertain"] or base.UNCLEAR_NEGATION.search(text):
        return ""
    cues, own, others = signals(text)
    if not own or others:
        return ""
    if later and previous and not old:
        # “그대로”는 전부 유지하겠다는 동의가 아닐 수 있다. 다른 대상이 붙은 경우만
        # 현재 요청의 방향을 되짚는다. 확정 상태나 실제 변경 결과를 새로 만들지 않는다.
        if re.search("그대로|유지",own) and re.search(r"빼\s*주|빼\s*줘|제외|취소|철회",own) and not re.search("말아|말고|취소하지|않|아니|빼지",own):
            return "이번에 말씀하신 부분만 빼고 나머지는 그대로 두고 싶으시군요."
        if not DROP.search(own) and re.search(r"또|추가|그다음|이어서|같이|도\s*(?:가|보|갈|한|하)",own):
            before, words, third = signals(previous[-1])
            if not third and not DROP.search(words) and not PAUSE.search(words):
                first = [w for w in before if w in GOAL]
                second = [w for w in cues if w in GOAL]
                if len(first) == len(second) == 1 and first != second and not re.search("바꿔|대신|정정|취소|그게 아니라",text):
                    return f"{GOAL[first[0]]}고, 이어서 {GOAL[second[0]]}고 싶으시군요."
    if later and not previous and "피로" in active and "휴식" in cues and not DROP.search(own) and not NEW_MOOD.search(own):
        return "기운이 많이 빠졌다고 하셨죠. 이번에는 아무것도 안 해도 되는 시간을 남겨 봐요."
    # 일상어 속 지명이 장소 요청으로 바뀌는 것을 막는다. 상품·가격 이야기를
    # 예산으로 해석하거나 수치를 자동 설정하지 않는다.
    if re.search("성수기|비수기",text) and not data["wishes"] and re.search("요금|금액|가격|비용|비싸",text):
        return "시기에 따라 달라지는 비용도 신경 쓰이죠. 어느 정도가 편한지는 천천히 정해도 돼요."
    # 현재 본인의 평범한 하루를 이해 실패로 돌리지 않는다. 과거·타인·다른 조건은 기존 판정을 따른다.
    if (not later and "제가 뜻을 정확히" in old and not data["wishes"] and not data["avoided"]
            and re.fullmatch(r"(?:오늘(?:은|도)?\s*)?(?:그냥\s*)?(?:평범한|무난한|별일\s*없는)\s*하루(?:였어|야|예|였네|입니다)(?:요)?[.!~ ]*",own.strip())):
        return "평소처럼 하루를 보내셨군요. 이번 여행에서 해 보고 싶은 일이 있다면 편하게 말해 주세요."
    if daily.PAST.search(own) or DROP.search(own) or data["changes"]:
        return ""
    # SNS의 짧은 반응처럼 사건이 확실할 때만 한 가지를 짚는다.
    # 감정 이름만으로 사건이나 원인을 만들어 내지 않는다.
    if not later and "제가 뜻을 정확히" in old and not re.search(r"어제|과거|예전|으면|[가이되하]면|했을|싶어하는|다는|라고|듯이|줄 알|때마다|공감해|무슨 뜻|기분이었",own):
        feelings = [
            (r"울컥(?:해|하네|했어|한다)|뭉클(?:해|하네|하다)", "마음이 움직인 순간이었나 봐요. 어떤 장면이 가장 오래 남았어요?"),
            (r"허탈(?:해|하다|하네)|맥이\s*빠지네", "참 맥 빠지는 일이네요. 지금은 잠시 숨을 돌려도 좋겠어요."),
            (r"막막(?:해|하네|하다)|막막한데", "어디부터 시작할지 막막하시군요. 한꺼번에 다 정하지 않아도 돼요."),
            (r"긴장(?:돼|되네|된다)|떨려요", "긴장되는 순간이군요. 지금 제일 마음에 걸리는 게 있어요?"),
            (r"감격(?:해|스럽|이다)|감동이야", "그만큼 마음에 남는 일이었군요. 좀 더 들려주세요."),
        ]
        if not data["wishes"] and not data["avoided"] and len(data["emotions"]) <= 1:
            for pattern, words in feelings:
                if re.search(pattern + r"(?:요|용)?(?:[. !?]|$)", own) and not re.search("더라|더라고|했대|싶|는데도|지만|다고|아니|친구|동생|아빠|엄마|동료",own):
                    return words
    return ""


def _context_reply(text, mode, previous_cues=None, previous=()):
    """같은 입력으로 어휘(B), 구어 문맥(C), 양쪽(D)의 기여를 각각 잰다.

    [추가 개념] 한 기능씩 꺼 보는 대조 실험이다. 기존 177의 A/B/C 이름과 섞지 않는다.
    사용자는 실험 모드를 선택하지 않는다. 이전 기분은 새 요청 첫 회에서만 참고한다.
    """
    if mode not in ("A","B","C","D"):
        raise ValueError("비교 방식 오류")
    later = previous_cues is not None
    old = _baseline_follow(previous_cues, text, previous) if later else compare_reply(text,"C")
    if mode == "A" or not text.strip() or len(previous) > 32:
        return old
    if not re.search("[가-힣ㄱ-ㅎ]",text):
        if mode in ("C","D") and not daily.QUOTE.search(text):
            return spoken.care(text) or old
        return old
    terms, use_sns = mode in ("B","D"), mode in ("C","D")
    if use_sns:
        pause = spoken.conversation(text)
        if pause and (later or pause[0] == "partial" or re.search("됐어|안 갈래|그만",text)):
            return pause[1]
    clean = literal_context(text) if terms else text
    if use_sns and not daily.QUOTE.search(text):
        revised = spoken.spoken_form(clean)
        if revised != clean:
            old = _baseline_follow(previous_cues,revised,previous) if later else compare_reply(revised,"C")
    else:
        revised = clean
    data = daily.describe(revised)
    if use_sns:
        answer = conversational_context(revised,data,old,previous_cues or (),previous,later)
        if answer:
            return answer
    cues, own, other = signals(revised)
    if clean != text:
        old = _baseline_follow(previous_cues,clean,previous) if later else compare_reply(clean,"C")
        if GAME.search(clean) and re.search("게임|포켓몬|유희왕|스킬|마나",text):
            if not data["emotions"] and not data["wishes"] and not other:
                return "게임에서 쓰는 기술 얘기군요."
        elif DEVICE.search(text) and not data["emotions"] and not data["wishes"] and not other:
            return compare_reply(text,"C") if not later else old
    if use_sns and not later and not daily.QUOTE.search(text):
        # 114에서 짧은 '아니'는 변경과 함께 쓰이기도 했다. 반례가 있는 조건은 재확인이 우선이다.
        if re.search(r"^(?:도대체|대체|또|아까|이미).{0,20}(?:얘기|말|묻|물어|설명)",text) and re.search(r"뭘|왜|무엇|더\s*말|또\s*물",text):
            return "같은 얘기를 또 하실 필요는 없어요. 지금까지 말씀하신 내용부터 살펴볼게요."
        match = RELATION.search(text)
        if match and re.search(r"계단\s*(?:이\s*)?(?:없|없는)|계단.{0,5}(?:피해|피하|안\s*돼)",text) and not re.search(r"아니|괜찮|취소|철회|싫|상관|계단.{0,10}않|있어야|없어도|없으면|나[는만]|저[는만]|전\s|친구랑|이지만|필요\s*없",text):
            who = {"엄마":"어머니","아빠":"아버지"}.get(match[1])
            if who and len(RELATION.findall(text)) == 1 and re.search("무릎|걷기|다리|휠체어|거동",text[match.end():]):
                return f"{who}께는 계단 없이 이동할 수 있는지가 중요하군요. 실제로 가능한지는 따로 확인해야 해요."
    if (not own or data["user_uncertain"] or data["conditional"] or data["required"]
            or PAUSE.search(text) or scope.META_NEG.search(own) or daily.QUOTE.search(text)):
        return old
    if terms and not data["changes"] and not data["avoided"]:
        answer = term_reply(revised,cues,own,other)
        if answer:
            return answer
    if use_sns:
        active = previous_cues if later and not previous and not NEW_MOOD.search(own) else ()
        answer = spoken_reply(text,own,other,cues,active)
        if answer:
            return answer
        if later and not other and not DROP.search(own) and not old and not data["changes"]:
            # 71678 표본처럼 직전 화제만 잇는다. 여러 대상이나 취소가 섞이면 대상을 추측하지 않는다.
            if previous and re.search("아까|거기|그다음|이어서|추가|그대로|같이",own):
                earlier, before, third = signals(previous[-1])
                if not third and not DROP.search(before) and not PAUSE.search(before):
                    prior = [w for w in ("산책","전시","카페","춤") if w in earlier]
                    added = [w for w in ("산책","전시","카페","춤") if w in cues and w not in prior]
                    if len(prior)==len(added)==1 and not re.search("대신|바꾸|수정|정정|교체",own):
                        return f"{reply.particle(prior[0],'은는')} 그대로 두고 {reply.particle(added[0],'을를')} 더하고 싶으시군요."
    return old


def trial_reply(text, mode, previous=()):
    """합성 평가 입력. 첫 항목은 당시 기분, 이후 항목은 현재 유효한 사용자 요청이다."""
    if not previous:
        return _context_reply(text,mode)
    initial = literal_context(previous[0]) if mode in ("B","D") else previous[0]
    if mode in ("C","D"):
        initial = current_focus(initial)
    return _context_reply(text,mode,_baseline_cues(initial),previous[1:])



def intent_text(text):
    """073만 사용하는 해석용 사본이다. 190의 A~D 실험과 구분한다."""
    return spoken.travel_input(literal_context(text))


def _plain_reply(text, cues=None, previous=()):
    """표적 시험 뒤 서비스에 남긴 범위. 추측·시점 오해가 드러난 문구는 표시하지 않는다."""
    follow = cues is not None
    if not text.strip() or len(previous)>32:
        return "" if follow else compare_reply(text,"C")
    # 재추천 화면의 안전·필수 확인은 073의 실제 결과 안내에 맡겨 이중 안내를 피한다.
    if follow and (PAUSE.search(text) or spoken.limited_transport(text)):
        return ""
    if not daily.QUOTE.search(text):
        if spoken.limited_transport(text):
            if not re.search("[가-힣]",text):
                return "I'll keep the transport restriction in mind. I can't verify each connection yet."
            excluded = spoken.PROHIBITED.search(text)
            concern = "이동수단 제한을 말씀하셨군요."
            if excluded:
                if re.search(r"환승|갈아타",excluded[0]):
                    concern = f"{excluded[1]} 환승 구간은 피하고 싶으시군요."
                else:
                    concern = f"{reply.particle(excluded[1],'을를')} 이용하지 않는 조건을 말씀하셨군요."
            return concern + " 구간별 이동과 환승은 아직 확인할 수 없어요."
        if "방전" in text and DEVICE.search(text) and not GAME.search(text):
            clean = intent_text(text)
            facts = daily.describe(clean)
            if not (facts["emotions"] or facts["wishes"] or facts["required"] or facts["avoided"] or spoken.attributed(text)):
                if not re.search(r"않|아니|되면|될까|안\s*됐|예전|어제|가정|뜻",text):
                    return "배터리가 다 됐군요. 필요할 때 쓰려면 충전부터 챙겨야겠어요."
                return "" if follow else "배터리 얘기군요. 이동 중에 충전할 곳이 필요한가요?"
        if (re.search(r"계단\s*(?:이\s*)?(?:없어야|없는|없이)|계단.{0,4}(?:피해|피하|안\s*돼)",text)
                and not re.search(r"아니|취소|철회|없어도|없으면|필요\s*없|계단.{0,10}않|피하지",text)):
            match = re.search(r"(엄마|아빠|어머니|아버지|할머니|할아버지)(?:가|는|께서|의|를)",text)
            who = ""
            if match and re.search("무릎|다리|걷기|거동|휠체어",text[match.end():]) and not re.search(r"저는|나는|친구|동생|아내|남편",text):
                who = {"엄마":"어머니", "아빠":"아버지"}.get(match[1],match[1]) + "께는 "
            return who + "계단 없이 이동할 수 있는지가 중요하군요. 실제 동선은 따로 확인해야 해요."
        if "버스킹" in text:
            if re.search(r"버스킹.{0,6}(?:보러|보고\s*싶|구경하|볼래)",text) and not (
                DROP.search(text) or spoken.attributed(text) or PAUSE.search(text) or daily.PAST.search(text)):
                return "거리 공연을 보며 시간을 보내고 싶으시군요. 공연이 열리는지는 따로 확인해야 해요."
            return "" if follow else "거리 공연 얘기군요. 어떤 점이 궁금하세요?"
        if "방전" in text and re.search(r"시동|(?:^|\s)차(?:가|는|량)|자동차|차량|오토바이",text):
            if re.search(r"시동이?\s*(?:다시\s*)?걸|해결했|해결됐",text) and not re.search(r"안\s*걸|않|못|까|다면",text):
                return "방전 문제가 해결됐다니 다행이에요." if "해결" in text else "다시 시동이 걸렸다니 다행이에요."
            return "차량 배터리 얘기군요. 이동 계획은 서두르지 않아도 돼요."
    # '직관'에는 직감이라는 뜻도 있다. 스포츠 맥락 + 관람 의사가 동시에 필요하다.
    weak_sport = ("직관" in text and not (re.search(r"야구|축구|농구|배구|경기|결승|스포츠|구장|응원",text)
                      and re.search(r"직관.{0,6}(?:가|갈|하|보|할)|보러",text)))
    # 어이없음·좋다는 평가는 반어나 대상 평가와 겹쳤다. 웃음 자체는 감정 근거가 아니다.
    uncertain = re.search(r"어이가?\s*없|황당|엄청\s*좋다|너무\s*좋다|정말\s*좋아|진짜\s*좋다|넘\s*좋다|기분\s*짱|기분\s*최고",text)
    mode = "A" if weak_sport else "B" if uncertain and not PAUSE.search(text) else "D"
    result = _context_reply(text,mode,cues,previous)
    # 희망에 없는 시간 여유, 동행 여부, 식당·시설 확보를 보태지 않는다.
    if result.endswith("누구한테도 시간 맞출 필요 없이 내 속도로 보내는 하루도 좋죠."):
        return result.split(". ",1)[0] + "."
    return result


def service_reply(text, cues=None, previous=(), *, tone=""):
    """기존 분석 결과에 명시적으로 확인한 사건만 더한다. 190의 A~D 기준선 함수와 분리한다."""
    plain = _plain_reply(text, cues, previous)
    if not text.strip() or len(previous) > 32:
        return plain
    if cues is not None and (spoken.conversation(text) or PAUSE.search(text)):
        return plain
    return voice.render(text,plain,tone,follow=cues is not None)


def companion_reply(text, *, tone=""):
    return service_reply(text,tone=tone)


def mood_cues(text):
    clean = current_focus(intent_text(text))
    cues = _baseline_cues(clean)
    # 기기와 사람의 피로를 서로 다른 절에서 이야기할 수 있다. 기기 표현만으로
    # 자기 감정 전체를 지우지 않고 별도 절에 현재 피로의 명시 근거가 있는지 본다.
    if DEVICE.search(clean) and "피로" not in cues and "피로" in daily.describe(clean)["emotions"]:
        if any(who=="self" and not DEVICE.search(part) and "피로" in daily.describe(part)["emotions"]
               for part,who,_ in segments(clean)):
            return ["피로",*cues][:12]
    return cues


def continue_reply(cues, text, previous=(), *, tone=""):
    return service_reply(text,cues,previous,tone=tone)
