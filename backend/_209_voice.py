"""한 턴의 사건·감정·희망 → 공통 내용 → 표시용 표현. 점수, 회원 객체, 도구를 받지 않는다.
[수업 기반] 06/06 문장 RNN 셀 3의 대화 쌍, 08/02 조건 분기 94~116행.
[PnJ 적용] 117의 주체·시점 구분, 144의 제한된 관계명, 193의 미확인 조건을 재사용한다.
"""
import re

from . import _117_daily_context as daily
from . import _193_turn as spoken
from . import _170_dialog as dialog
from ._118_daily_reply import particle
from ._144_request_scope import OTHER, personal_words


def good_news(text, info):
    """좋은 사건 자체로 감정을 단정하지 않는다. 직접 기쁘다고 한 사건만 224에도 전달한다."""
    if (info["emotions"] != ["기쁨"] or any(info[k] for k in (
            "others", "past_emotions", "inferred", "conditional", "user_uncertain", "wanted_moods"))
            or daily.QUOTE.search(text) or daily.PAST.search(text)
            or re.search(r"걱정|불안|속상|싫|취소|아니|지\s*않|안\s*(?:기뻐|행복|좋)|모르겠|만약|다면|라면|했으면|다던데|라고|다고", text)):
        return ""
    if not re.search(r"기뻐|기쁘|행복|기분(?:이|은|도)?\s*좋", text):
        return ""
    if (re.search(r"(?:합격|당첨|우승|승진|수상|선발)(?:했|해서|됐|되어|돼서)|좋은\s*소식|선물[을이 ]*(?:받|왔)", text)
            or dialog.DONE.search(text)):
        return "surprise" if re.search(r"뜻밖|예상\s*(?:밖|못)|생각지도\s*못|깜짝|기대도\s*안\s*했", text) else "bright"
    return ""


def purpose_reply(text, mode):
    """[PnJ 적용] 170에서 일정에도 쓰는 사실을 먼저 조합하고 마지막 문장만 말투에 맞춘다."""
    purpose = dialog.trip_purpose(text)
    info = daily.describe(text)
    if info["others"] or info["user_uncertain"] or info["conditional"]:
        return ""
    if news := good_news(text, info):
        return ("뜻밖의 기쁜 소식이었군요! 그 기쁨을 함께 나눠 주셔서 고마워요."
                if news == "surprise" else "기쁜 일이 생겼군요! 좋은 소식 들려주셔서 고마워요.")
    if set(info["emotions"]) - {"피로", "스트레스", "힘듦"}:
        return ""
    if purpose.pace == "active":
        end = {
            "프로젝트": "프로젝트를 마치셨네요!", "업무": "하던 일을 마무리하셨네요!",
            "시험": "시험을 마치셨네요!", "학업": "공부하느라 애쓰셨겠어요.",
        }.get(purpose.event, "")
        if end and purpose.event == "프로젝트" and re.search(r"(?:대규모|큰)\s*프로젝트", text):
            end = "큰 " + end
        if purpose.tired:
            amount = "많이 " if re.search(r"(?:정말|무척|많이|너무)\s*(?:지쳤|지쳐|피곤)", text) else ""
            start = (end + " 고생 많으셨어요. " if end else "") + amount + "지치셨지만"
        elif end:
            start = end + " 이번엔"
        elif re.search(r"스트레스(?:를|가|도)?\s*(?:(?:많이|너무)\s*)?(?:받았|쌓였)", text):
            start = "그동안 스트레스를 받으셔서"
        elif re.search(r"힘들더라도|지치더라도|피곤하더라도", text):
            return "조금 힘이 들더라도 직접 움직이며 즐기는 경험을 해 보고 싶으시군요."
        elif (re.search(r"평소.{0,20}(?:조용|한적)|(?:조용|한적).{0,14}평소", text)
              and re.search(r"(?:좋아|선호)(?:하|했)(?:지만|는데|고|어도|더라도)", text)):
            return "평소엔 차분한 곳을 좋아하시지만, 이번엔 신나게 즐기고 싶으시군요."
        else:
            return ""
        intent = ("신나게 춤추고 싶은 날이군요." if re.search(r"춤(?:을|만)?\s*(?:추고|출래)", text)
                  and not re.search(r"춤.{0,10}(?:싫|취소|않|말고)", text) else "신나게 즐기고 싶으시군요.")
        if "음주" in info["avoided"]:
            intent = "술 없이 " + intent
        # 실제 후보를 보기 전에 짧은 동선이나 시설을 보장하지 않는다.
        return f"{start} {intent} " + (
            "이동에 힘을 덜 쓰고 즐길 수 있는 코스를 같이 찾아봐요.",
            "활동을 먼저 고르고, 이동 거리와 쉴 틈을 함께 살펴봐요.",
            "이번에는 마음껏 즐기고 나서 한숨 돌릴 여유도 같이 챙겨 봐요.",
        )[mode]
    if purpose.tired and purpose.pace == "no_rest":
        return "피곤하시지만 오늘은 쉬는 코스를 원하지 않으시는군요. 이동 부담은 덜 수 있게 살펴볼게요."
    if purpose.pace == "rest" and re.search(r"(?:놀고|춤추고|활동적).{0,12}지만.{0,16}(?:쉬고|쉴래|휴식)", text):
        return "지금은 무리하지 않고 쉬고 싶으시군요. 편하게 머물 곳부터 같이 찾아봐요."
    if purpose.crowd and not info["wishes"]:
        avoided = "너무 한산한 곳" if purpose.crowd == "avoid_sparse" else "사람이 너무 많은 곳"
        return f"{avoided}은 피하고 싶으시군요. 방문할 때 얼마나 붐빌지는 따로 확인이 필요해요."
    if purpose.cost and not info["wishes"]:
        return ("이번에는 예산에 상한을 두지 않으시는군요." if purpose.cost == "open"
                else "비용을 아끼고 싶으시군요. 확인된 요금과 아직 모르는 비용을 구분해 볼게요.")
    return ""


def current(text):
    """과거 경험과 달리 현재도 유효하다고 말한 절만 감정의 근거로 삼는다."""
    if re.search(r"지금은?|오늘은?|이제는?", text):
        text = re.split(r"(?:어제|예전|지난주|아까)[^.!?\n]*?(?=오늘|지금|이제)", text)[-1]
    return text


def present(text, pattern):
    for m in re.finditer(pattern, text, re.I):
        before = re.split(r"[,.!?\n]|지만|는데", text[:m.start()])[-1]
        after = text[m.end():].lstrip()
        if (daily.PAST.search(before) or re.search(r"(?:안|않|별로|전혀|not|never)\s*$",before,re.I)
                or re.match(r"(?:진?|하지|지는|하진|한\s*건|이|가|은|는|도)?\s*(?:않|아니|아냐|없|안\s*나|나지\s*않|안\s*돼)|(?:했|었|났|왔|던|했으면|고\s*싶|면|대요|다고)",after)):
            continue
        return True
    return False


def situation(text, own):
    """같은 사건도 사용자 평가가 다르면 다르게 반응한다. 부호·웃음은 독립 근거가 아니다."""
    denied = spoken.denied_report(text)
    if denied:
        return f"다른 분이 그렇게 말씀하셔도 본인은 {denied}하지 않으시군요."
    if spoken.corrects_report(text):
        return "누군가 그렇게 말씀하셨어도 지금은 괜찮으시군요." if OTHER.search(text) else "지금은 괜찮으시군요."
    if spoken.NOT_BURNOUT.search(own):
        food = re.search(r"토스트|식빵|요리|음식|쿠키|케이크", own)
        if food and re.search(r"태웠|태워|타버렸",own):
            return f"{particle(food[0],'을를')} 태우셨군요. 번아웃이 온 건 아니라고 하셨고요."
        return "번아웃이 온 건 아니시군요."
    if spoken.TASTE.search(own):
        if (re.search(r"(?:딱|꼭)\s*(?:내|제)\s*입맛|간이?\s*세지\s*않아(?:서)?\s*좋|입맛에\s*맞아",own)
                and not re.search(r"별로|아니|싫|안\s*맞|좋지",own)):
            return "간이 세지 않은 게 오히려 입맛에 맞으셨군요."
        return "음식의 간에 대해 말씀하셨군요."
    if spoken.LIGHTER.search(own) and spoken.changed_now(own):
        lead = "이야기를 꺼내고 나니 " if re.search(r"(?:얘기|얘길|이야기|말).{0,14}(?:하|나누|털어놓|꺼내)고",own) else ""
        walk = ""
        if re.search(r"산책(?:하러|하고\s*싶|할래)|걷고\s*싶",own) and not re.search(r"말고|않|안\s*가|아니|싶었|싫",own):
            walk = " 강가를 따라 걷고 싶으시군요." if re.search("강가|강변",own) else " 산책도 하고 싶으시군요."
        return lead + "마음이 한결 가벼워지셨군요." + walk
    if spoken.RESOLVED.search(own) and present(own,"기뻐|기쁘") and re.search(r"걱정.{0,10}(?:했|많았|풀려|풀렸)",own):
        return "걱정하던 일이 풀려서 기쁘시군요."
    if present(own,r"걱정|불안") and re.search(r"좋은\s*소식(?:이|은|도)",own):
        return "좋은 소식인데도 한편으론 걱정이 되시는군요."
    if re.search(r"좋을\s*줄\s*알았",own) and re.search(r"막상.{0,12}불안해",own) and present(own,"불안"):
        return "좋을 거라 생각했는데, 막상 그때가 다가오니 불안하시군요."
    if re.search(r"(?:아까|어제).{0,8}괜찮았",text) and present(own,"속상"):
        return "괜찮아졌다가 지금은 다시 속상하시군요."
    if (re.search(r"여행(?:이|은|도)?\s*기대돼",own) and present(own,"기대돼")
            and not re.search(r"싶|갈래|할래|피곤|힘들|걱정|불안",own)):
        return "이제 여행이 기다려지시는군요."
    if re.search(r"(?:비|눈)(?:가|이)?\s*(?:온다|오네|오다|오니)",own) and present(own,"최악"):
        return ("비" if "비" in own else "눈")+" 소식이 반갑지 않으시군요."
    # 반어나 사건을 생략한 단답에서는 실제로 말한 평가까지만 되짚는다.
    if re.fullmatch(r"[\sㅎㅋ.!,]*(?:(?:아|진짜|너무|정말|완전|참|넘)\s*)*(?:어이가?\s*없|황당하)(?:다|어|네|네요|어요|군요)?[\sㅎㅋ.!…]*",own):
        return "참 어이없는 일이었나 봐요."
    if spoken.DELIGHT.fullmatch(own):
        return "정말 좋으셨군요!"
    return ""


def change_reply(change, mode):
    """193에서 확인한 사실을 먼저 고정한다. 추정한 기간이나 완전히 회복했다는 말은 보태지 않는다."""
    activity = change["activity"]
    if change["status"] == "hope":
        return "기분이 좀 나아지면 좋겠다는 말씀이군요."
    if change["status"] == "worse":
        return "나아졌다가 지금은 다시 힘드시군요."
    if change["status"] == "unchanged":
        return (f"{particle(activity, '을를')} 해 보셨는데도 " if activity else "") + "아직 나아지지 않으셨군요."
    event = "스트레스를 받는 일이 있으셨군요. " if change["stress"] else ""
    action = "원영적 사고로 생각을 바꿔 보고 " if change["reframed"] else ""
    if activity:
        action += activity + ("도 하면서 " if action else "한 뒤에 ")
    elif action:
        action = "원영적 사고로 생각을 바꿔 보니 "
    degree = (change["degree"] + " ") if change["degree"] else ""
    ending = ("나아졌다니 다행이에요.", "나아지셨네요.", "나아졌다니 저도 마음이 놓여요.")[mode]
    return event + action + "기분이 " + degree + ending


def observation(text, mode=0):
    """표현이 분명한 사건을 짧은 해요체로 구성한다. 원문을 답변에 그대로 끼워 넣지 않는다."""
    if not text.strip() or daily.QUOTE.search(text) or re.search(r"만약|가정하면|무슨\s*뜻|라던데",text):
        return ""
    marks = spoken.constraints(text)
    if spoken.needs_seat_check(text):
        marks.update({"접근 확인","동반 좌석 확인"})
    if marks & spoken.PENDING:
        if not re.search("[가-힣]", text):
            return "I can’t verify those requirements for each venue and journey yet."
        return seating(text,marks)
    pause = spoken.conversation(text)
    if pause and pause[0] in {"complaint","keep"}:
        return pause[1]
    attributed = spoken.attributed(spoken.subject_boundaries(text))
    own = current(attributed[0] if attributed else text)
    if not own:
        return ""
    change = spoken.mood_change(text)
    if change and change.get("relief"):
        lead = "일로 마음이 많이 무거우셨군요." if change["work"] else "그동안 마음이 많이 무거우셨군요."
        return lead + " 지금은 한결 가벼워진 느낌이 드신다니 다행이에요."
    if change:
        return change_reply(change, mode)
    lead = situation(text,own)
    if lead:
        return lead
    # ① 144처럼 관계명에 붙은 감정과 현재 내 감정을 따로 읽는다.
    if attributed:
        other = attributed[1]
        who = OTHER.search(other)
        if who and spoken.REACTION.search(text) and present(own,"속상"):
            subject = who[1]+("들" if "들" in who[0] else "")
            reaction = "웃지 않아서" if "웃" in other else "반응을 보이지 않아서"
            scene = re.search("마지막 장면|첫 장면|무대|공연", other)
            return (scene[0]+"에서 " if scene else "") + f"{particle(subject,'이가')} {reaction} 속상하셨군요."
        if who and present(other,"속상") and re.search(r"마음이?\s*안\s*좋",own):
            return f"{who[1]}도 속상해하시니 마음이 편치 않으시군요."
        if who and re.search(r"합격(?:해서|했|해|하셔서)|우승(?:해서|했|해)",other) and present(own,"기뻐|기쁘"):
            achievement = "합격" if "합격" in other else "우승"
            return f"{who[1]}의 {achievement} 소식이 정말 기쁘시군요. 축하드려요!"
        if who and re.search(r"여행.{0,8}가고\s*싶(?:대|어\s*해)",other) and re.search(r"별로(?:야|에요|예요|라)",own):
            return f"{particle(who[1])} 여행을 가고 싶어 하시지만, 본인은 별로 내키지 않으시는군요."
        if who and present(other, "걱정|긴장|불안") and present(own, "들떠|설레|기대돼"):
            event = re.search(r"첫\s*(독립|출근|여행|공연|발표|무대|이사)",own)
            start = f"첫 {event[1]}을 앞두고 " if event and event[1] in {"독립","출근","여행","공연"} else ""
            if not start and re.search(r"독립(?:이|도|은)?\s*기대",own):
                start = "독립을 앞두고 "
            feeling = "걱정이 많으시" if "걱정" in other else "긴장하고 계시" if "긴장" in other else "불안해하시"
            return f"{start}마음이 설레시는데, {particle(who[1])} {feeling}군요."
        if who and present(other,"우울|속상") and present(own,"기분이?\\s*좋|즐거워|행복"):
            together = " 한편으로 걱정도 되시고요." if present(own,"걱정") else ""
            return f"{particle(who[1])} {'우울' if '우울' in other else '속상'}하시지만 본인은 기분이 좋으시군요." + together
        # 허용·거절·희망의 관계를 이미 확인한 경우만 결합한다.
        choices = []
        mine = personal_words(text,choices=choices)
        if (any(c.label == "클럽" and c.role == "desired" for c in choices)
                and dialog.trip_purpose(mine).pace == "rest" and not dialog.HOTEL.search(mine)):
            return "동행은 클럽에 가고 싶어 하지만, 본인은 편히 쉬고 싶으시군요."
        if (any(c.label=="음주" and c.role=="desired" for c in choices)
                and re.search(r"안\s*마|마시지\s*않|술\s*없이|안\s*먹",mine)
                and re.search(r"춤.{0,6}(?:추고\s*싶|출래|추러|추자)",mine)
                and not re.search(r"춤.{0,10}(?:않|싫|말고|취소)",mine)):
            return "동행은 한잔하고 싶어 하시지만, 직접 술을 드시기보다는 춤만 즐기고 싶으시군요."
    pet = re.search(r"(반려견|강아지|반려묘|고양이)(?:가|이|는|은).{0,18}신났",own)
    if pet and re.search(r"(?:제가|내가|저는|나는)\s*먼저\s*들떠",own) and present(own,"들떠"):
        outing = "산책을 나설 때 " if "산책" in own else ""
        return f"{outing}예전엔 {particle(pet[1],'이가')} 신나 했는데, 요즘엔 먼저 설레시는군요."
    # ② 사건의 발생만으로 평가를 확정하지 않는다. 웃음 기호는 판단에서 제외한다.
    if re.search(r"취소(?:됐|되었|돼서|되어|되니|되는\s*바람)",own) and not re.search(r"취소.{0,6}(?:아니|않|안\s*됐|다행히\s*막)",own):
        event = re.search(r"예약|약속|공연|수업|체험|모임|일정",own)
        name = particle(event[0],"이가") if event else ""
        if re.search(r"늦잠",own) and present(own,r"오히려\s*좋|좋아|다행|반가"):
            if not re.search(r"늦잠.{0,8}(?:못|않|싫)",own):
                subject = f"예정된 {name}" if name else "예정이"
                return f"{subject} 취소된 덕분에 오히려 늦잠도 자고 아침을 여유롭게 보낼 수 있겠네요."
        if present(own,r"짜증|화가\s*나|속상|아쉬워"):
            feeling = "짜증이 나" if "짜증" in own else "화가 나" if "화가" in own else "속상하" if "속상" in own else "아쉬우"
            again = "또 " if re.search(r"(또|다시)\s*취소",own) else ""
            return f"{name} {again}취소돼서 {feeling}셨군요.".strip()
    if (re.search(r"방전",own) and re.search(r"자동차|차가|차량|배터리|휴대폰|노트북|시동",own)
            and re.search(r"해결(?:됐|했|돼)|다시\s*걸|충전했",own)
            and not re.search(r"(?:안|못)\s*(?:해결|충전|걸)|해결.{0,4}않",own)):
        thing = "차량" if re.search("차가|자동차|시동|차량",own) else "기기"
        if present(own,r"안심|한시름|다행|안도"):
            return f"{thing} 배터리 문제가 해결돼서 이제 한시름 놓으셨군요."
        return f"{thing} 배터리 문제가 해결돼서 다행이에요."
    # ③ 해야 했던 일과 몸 상태를 명시한 경우에만 두 내용을 연결한다.
    task = re.search(r"프로젝트|과제|공부|시험\s*준비|발표\s*준비|업무|연습|작업",own)
    if (task and not attributed and re.search("감기|몸살",own)
            and re.search(r"못\s*(?:하|해|했|끝|마|가|한)|하기\s*어려|밀려|미뤄",own)
            and not re.search(r"다\s*나았|나아서|회복했|괜찮아|감기.{0,5}(?:아니|않)",own)):
        illness = "감기" if "감기" in own else "몸살"
        mood = next((word for word in ("우울","속상","답답","불안") if present(own,word)),None)
        if mood:
            return f"{illness} 때문에 {particle(task[0],'을를')} 뜻대로 못 해서 {mood}하시군요."
    return ""


def seating(text, marks):
    """좌석 제약은 서로 독립이다. 누구에게 필요한지 드러날 때만 인물을 붙인다."""
    parts = []
    templates = {"자막 확인":"자막이 필요해요", "앞줄 제외":"앞줄을 피하고 싶으시군요", "앞줄 필수":"앞줄 좌석이 필요해요",
                 "동반 좌석 확인":"휠체어 옆 동반 좌석", "보행 상한":"보행 한도"}
    for tag, content in templates.items():
        if tag not in marks:
            continue
        clause = next((s for s in re.split(r"[.,!?\n]|(?<=하고)\s+|(?<=고)\s+(?=저는|전 |나는|난 )", text)
                       if (tag=="동반 좌석 확인" and re.search("옆자리|동반석|나란히|함께 앉",s))
                       or tag in spoken.constraints(s)), "")
        who = OTHER.search(clause)
        holder = (who[1]+"께는 ") if who else "본인은 " if re.search(r"(?:저는|전 |나는|난 )",clause) else ""
        parts.append(holder+content)
    if "접근 확인" in marks:
        parts.insert(0,"휠체어 출입 동선")
    if "환승 제한" in marks:
        m = re.search(r"환승.{0,6}?((?:한|두|세|\d+)\s*(?:번|회))\s*(?:까지|이하|이내|만)",text)
        parts.append("환승 "+m[1]+"까지" if m else "환승 제한")
    if "동반 좌석 확인" in marks:
        related = OTHER.search(text)
        if related and re.search(related[1]+r".{0,12}휠체어",text):
            parts[0] = related[1]+"의 "+parts[0]
        return " · ".join(parts).replace("본인은 휠체어 옆 동반 좌석","본인의 동반 좌석")+" — 각각 확인이 필요해요. 현재 자료로는 가능하다고 말씀드릴 수 없어요."
    if marks - spoken.DETAILS <= {"자막 확인","앞줄 제외","앞줄 필수","보행 최소"}:
        return ". ".join(parts)+". 실제 상영과 좌석 정보는 따로 확인해야 해요."
    return spoken.pending_message(marks)


def render(text, base, tone="", *, follow=False):
    """공통 관찰과 다음 행동을 정한 다음에만 말투를 적용한다. 답의 목적과 검증 상태는 고정한다."""
    if not text.strip() or daily.QUOTE.search(text):
        return base
    mode = {"T":1,"F":2}.get(tone,0)
    lead = observation(text, mode)
    mine = current((spoken.attributed(text) or (text,))[0])
    en = not re.search("[가-힣]",text)
    if not mine or spoken.constraints(text) & spoken.PENDING or spoken.needs_seat_check(text):
        return lead or base
    if not en and not lead and not follow and not spoken.attributed(text):
        combined = purpose_reply(text, mode)
        if combined:
            return combined
    rest = bool(re.search(r"쉬고\s*싶|쉬고파|쉴래|쉬러|쉬자|쉬려|휴식하고|(?:want|like|need|plan)\s+to\s+(?:rest|relax)",mine,re.I))
    if re.search(r"싫|대신|말고|취소|않|안\s*쉬|not |don't|never|싶었|싶대|면\s",mine,re.I):
        rest = False
    quiet = bool(re.search(r"조용|한적|quiet|peaceful",mine,re.I))
    # 장소와 목적을 함께 말한 첫 희망은 한 문장으로 잇는다. 실제 숙박 가능 여부는
    # 171에서 따로 검증하므로 여기서는 시청·휴식 의사까지만 확인한다.
    if (not en and not lead and not follow and not spoken.attributed(text) and not daily.PAST.search(mine)
            and not re.search(r"안|않|말고|취소|싫|빼|별로|대신|아니|예약|없|못|싶대|싶었|필수|조건|만약|다면|필요|가능|[?]", mine)):
        if ("제가 뜻을 정확히" in base and present(mine, "호캉스|호텔에서|숙소에서")
                and re.search(r"넷플릭스(?:도|를)?\s*(?:보고\s*싶|보며|보면서|볼래|시청하고\s*싶)", mine)):
            return "숙소에서 넷플릭스를 보며 쉬고 싶으시군요. 시청할 수 있는지는 객실별로 확인해야 해요."
        if rest and "쉬고 싶은 거군요" in base:
            place = re.search(r"(카페|호텔|숙소)에서(?:만)?\s*(?:잠깐|잠시|푹|편히|조용히)?\s*쉬", mine)
            if place:
                return place[1] + "에서 여유롭게 쉬고 싶으시군요."
    # 피로와 휴식은 서로 모순되는 조건이 아니다. 117의 현재 본인 감정과
    # 같은 절에서 직접 밝힌 원인만 연결한다. 동행·회피·정정은 기존 판단에 맡긴다.
    if rest and not lead and not en and not follow and not OTHER.search(text):
        cause = re.search(r"(회사\s*일|직장\s*일|업무|야근)(?:\s*때문에|하느라|에)\s*(?:(?:너무|많이|정말|무척)\s*)*(?:지쳤|지쳐|피곤해|피곤하네요)", mine)
        if (cause and not daily.PAST.search(mine)
                and not re.search(r"아니|전혀|별로|었지만|였지만|대신|다가|했는데|지금은|이제는|다더|다고|아닌|거절|불구|다며|대요|처럼|아냐|안\s*지|해 보", mine)):
            state = daily.describe(text)
            if (state["emotions"] == ["피로"] and state["wishes"] == ["휴식"]
                    and not any(state[k] for k in ("others", "past_emotions", "conditional", "required", "avoided", "inferred", "changes"))):
                work = re.sub(r"\s*일$", " 일", cause[1])
                pace = ("혼자 " if spoken.solo_trip(text) else "") + ("조용히 " if "조용한 환경" in state["preferences"] else "")
                return work+"에 많이 지치셨군요. "+(
                    f"{pace}숨을 돌릴 만한 곳을 함께 찾아봐요.",
                    f"{pace}쉴 곳을 먼저 살펴보고, 이동이 부담스럽지 않은지도 확인해 봐요.",
                    f"이번엔 서두르지 말고 {pace}한숨 돌릴 수 있는 곳을 같이 찾아봐요.",
                )[mode]
        if quiet and re.search(r"피곤해서|지쳐서|지쳤으니", mine):
            details = daily.describe(mine)
            if (details["emotions"] == ["피로"] and details["wishes"] == ["휴식"]
                    and "조용한 환경" in details["preferences"]):
                return "피곤하셔서 조용히 쉬고 싶으시군요. 편하게 숨 돌릴 곳을 함께 찾아봐요."
    if lead and rest and not en:
        target = "조용히 " if quiet else ""
        prompt = (f"오늘은 {target}쉴 곳을 함께 찾아봐요.",
                  f"이번엔 {target}쉴 곳을 우선으로 보고, "+("소음은 따로 확인해 봐요." if quiet else "이동이 부담스럽지 않은지도 살펴봐요."),
                  f"오늘은 {target}쉬면서 한숨 돌릴 곳을 천천히 같이 찾아봐요.")
        return lead+" "+prompt[mode]
    if lead:
        if mode and not en and not follow and "취소" in lead and "짜증" in lead:
            return lead+(" 당장 새로 정하지 않아도 돼요. 바꿀 부분이 있다면 그 부분부터 살펴봐요." if mode==1
                         else " 바로 다시 계획을 세우지 않아도 괜찮아요. 천천히 이야기해요.")
        return lead
    if (en and rest and present(mine,r"\b(?:tired|drained|exhausted)\b")
            and not re.search(r"\b(?:he|she|they|friend|yesterday|was|avoid|need a|allergy|wheelchair)\b",mine,re.I)):
        target = "somewhere quiet" if quiet else "somewhere to rest"
        return "You’re feeling worn out. " + (
            f"Let's find {target} where you can take a break.",
            f"Let's start with {target} and check the travel distance.",
            f"Let's take it slowly and find {target} where you can catch your breath.",
        )[mode]
    if not base or not mode or re.search(r"알레르|계단|휠체어|필수|반드시|접근|확인|취소|않|싫|피해|already|allerg|wheelchair|avoid|don't",text,re.I):
        return base
    # 기본 문구에 질문이 이미 있으면 같은 질문을 반복하지 않는다.
    if en or "?" in base or len(base)>85:
        return base
    if (not follow and not spoken.attributed(text)
            and present(mine,r"피곤|지쳤|기\s*빨|방전|고생|드디어")
            and re.search(r"(?:놀|춤|클럽).{0,10}(?:싶|갈래|추러|자)",mine)
            and not re.search("기기|배터리|안 |말고|아니|했었|말래",mine)):
        return base+(" 장소를 고를 때 이동 거리와 운영 시간도 살펴봐요." if mode==1 else " 오늘은 마음 가는 대로 즐길 수 있으면 좋겠어요.")
    if rest and present(mine,"피곤|지쳤|기운이?\\s*없|우울|힘들"):
        return base+(" 이동 부담도 하나씩 살펴봐요." if mode==1 else " 잠깐이라도 편히 숨 돌릴 시간이 있으면 좋겠어요.")
    return base
