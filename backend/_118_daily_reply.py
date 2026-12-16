"""11-M. 일상 문맥 → 공통 존댓말. 02/02_langchain.py 19~22행의 역할 분리를 참고한다."""
# [수업 기반] 06/06 문장 RNN 셀 3·8의 입력과 응답 선택 흐름을 참고했다.
# [PnJ 적용] 문장 전체를 정답 키로 쓰지 않는다. 확인한 사건·감정·희망을 조합하며
# 미해석은 사용자의 상태가 아닌 프로그램 쪽 한계로 알린다. 추천 상태에는 쓰지 않는다.
from ._097_companion_reply import FEELINGS
from ._105_context_reply import WISH, FOLLOW
from ._117_daily_context import describe

# (한국어 명사, 영어 명사, 한국어 반응, 영어 반응). 관용적 표현은 원래 뉘앙스를 남긴다.
MOODS = {
    "기쁨": ("기쁨", "joy", *FEELINGS["기쁨"]),
    "짜증": ("짜증", "frustration", *FEELINGS["짜증"]),
    # [변경 이유] 슬픔과 격한 기분이 진정되는 상황은 다르다. 097의 영어 응답은 그대로 둔다.
    "슬픔": ("슬픔", "sadness", "슬픈 마음이 드시는군요.", FEELINGS["슬픔"][1]),
    "우울함": ("우울한 마음", "feeling down", "기분이 우울하시군요.", FEELINGS["슬픔"][1]),
    "울적함": ("울적한 마음", "low spirits", "기분이 울적하시군요.", FEELINGS["슬픔"][1]),
    "괜찮음": ("괜찮은 기분", "feeling okay", "기분은 괜찮으시군요.", "You're feeling okay."),
    "기분 처짐": ("가라앉은 기분", "low spirits", "기분이 좀 처지셨군요.", FEELINGS["슬픔"][1]),
    "가라앉음": ("가라앉은 마음", "a shift in mood", "마음이 가라앉았다고 하셨네요.", "You mentioned a change in mood."),
    "진정": ("차분함", "calm", "이제는 마음이 한결 차분해지셨군요.", "You feel calmer now."),
    "불안": ("걱정", "worry", *FEELINGS["불안"]),
    "설렘": ("설렘", "excitement", *FEELINGS["설렘"]),
    "외로움": ("외로움", "loneliness", *FEELINGS["외로움"]),
    "평온": ("편안함", "calm", *FEELINGS["평온"]),
    "스트레스": ("스트레스", "stress", *FEELINGS["스트레스"]),
    "지루함": ("지루함", "boredom", *FEELINGS["지루함"]),
    "피로": ("피곤함", "tiredness", "오늘은 피곤하시군요.", "It sounds like you're tired today."),
    "홀가분함": ("홀가분함", "relief", "이제 한숨 돌리는 기분이시군요.", "It sounds like a weight has lifted."),
    "안심": ("안심", "relief", "마음이 놓이셨군요.", "It sounds like you're feeling relieved."),
    "뿌듯함": ("뿌듯함", "pride", "스스로 뿌듯하시군요.", "That sounds like a moment of pride."),
    "답답함": ("답답함", "frustration", "많이 답답하신가 봐요.", "That sounds stifling."),
    "부담감": ("부담감", "pressure", "부담이 되시는군요.", "It sounds like a lot to take on."),
    "졸림": ("졸림", "sleepiness", "지금 졸리시군요.", "You're feeling sleepy right now."),
    "무기력함": ("무기력함", "low energy", "지금은 의욕이 잘 나지 않으시는군요.", "It sounds hard to get going right now."),
    "섭섭함": ("아쉬움", "disappointment", "아쉬운 마음이 남으셨군요.", "That sounds disappointing."),
    "속상함": ("속상함", "upset", "마음이 속상하시군요.", "That sounds upsetting."),
    "힘듦": ("힘든 마음", "strain", "지금 힘이 드시는군요.", "It sounds hard right now."),
    "분노": ("화", "anger", "화가 나셨군요.", "You're feeling angry."),
    "시원섭섭함": ("시원섭섭함", "mixed feelings", "시원섭섭하시군요.", "That sounds bittersweet."),
}
GOALS = {
    **{k: (ko.removesuffix(" 마음"), en) for k, (ko,en) in WISH.items()},
    "집에 있기": ("집에 머물고 싶은", "staying home"),
    "외출": ("밖에 나가고 싶은", "going out"),
    "음주": ("술을 마시고 싶은", "having a drink"),
    "혼술": ("혼자 한잔하고 싶은", "having a drink on your own"),
    "클럽": ("클럽에 가고 싶은", "going clubbing"),
    "공연 관람": ("공연을 보고 싶은", "seeing the show"),
    "신나게 놀기": ("신나게 놀고 싶은", "having a good time"),
    "영상 관람": ("영상을 보고 싶은", "watching a video"),
    "음악 감상": ("음악을 듣고 싶은", "listening to music"),
    "강가": ("강가에서 시간을 보내고 싶은", "a little time by the river"),
    "교류": ("새로운 사람들과 어울리고 싶은", "meeting people"),
    "따뜻한 차": ("따뜻한 차를 마시고 싶은", "a cup of warm tea"),
    "기분 전환": ("기분을 전환하고 싶은", "a change of scenery"),
    "커피": ("커피를 마시고 싶은", "having coffee"),
    "수면": ("잠을 자고 싶은", "sleeping"),
}
TERMS = {
    "혼잡": ("사람이 붐비는 곳", "crowds"), "계단": ("계단", "stairs"), "음주": ("술", "alcohol"),
    "실내": ("실내", "an indoor setting"), "야외": ("야외", "an outdoor setting"),
    "조용한 환경": ("조용한 곳", "somewhere quiet"), "휠체어 접근": ("휠체어 접근", "wheelchair access"),
    "도보 이동": ("오래 걷는 길", "long walks"), "수면": ("잠을 자는 것", "sleeping"),
}
EVENTS = {
    "감기": ("감기에 걸리셨군요.", "You mentioned catching a cold."),
    "할 일": ("해야 할 일이 있으시군요.", "You've got things to get done."),
    "활동 미희망": ("지금은 아무것도 하고 싶지 않으시군요. 일정을 꼭 채우지 않아도 괜찮아요.",
                 "You don't feel like doing anything right now. It's okay to leave some time open."),
    "마무리": ("일을 마치셨군요.", "You've finished what you were working on."),
    "일상 반복": ("비슷한 하루가 반복되고 있군요.", "It's been the same routine lately."),
    "혼자 지냄": ("혼자 지내고 계시는군요.", "You've been spending time on your own."),
    "결과 대기": ("결과를 기다리고 계시는군요.", "You're still waiting to hear back."),
    "일정 변경": ("계획이 바뀌었군요.", "Your plans have changed."),
    "다른 희망": ("서로 원하는 게 다른 것 같아요. 어떤 쪽이 편하실까요?", "What would you prefer?"),
    "희망 변화": ("원하시는 게 달라졌군요. 지금은 어떠세요?", "What would you prefer now?"),
    "고장": ("고장이 났군요. 지금 가장 필요한 게 뭘까요?", "Something broke down. What would be most helpful now?"),
    "지연": ("이동이 늦어지고 있군요.", "You've run into a delay."),
    "커피 시간": ("커피 한 잔 할 여유가 생겼군요.", "You've got time for a coffee."),
    "이전 이야기": ("아까 나눈 이야기군요. 지금도 같은 생각이세요?", "Is that still what you have in mind?"),
    "내일": ("내일을 생각하고 계시는군요.", "Tomorrow is on your mind."),
    "말문 막힘": ("지금은 말이 잘 안 나오시는군요. 잠시 쉬었다 이어 가도 좋아요.", "It's okay to take a moment before saying more."),
    "기회": ("시간이 생겼군요. 어떻게 보내고 싶으세요?", "Some time has opened up. How would you like to spend it?"),
    "제출": ("지원서를 내셨군요.", "You've sent in your application."),
    "선발 탈락": ("원했던 결과를 얻지 못하셨군요.", "I'm sorry it didn't work out this time."),
    "교통편 놓침": ("타려던 차를 놓치셨군요. 지금 시간이 얼마나 남았어요?", "You've missed your connection. How much time do you have now?"),
    "함께 읽기": ("같은 책을 함께 읽을 기회가 생겼군요. 어떤 얘기를 나누고 싶으세요?", "What part of the book would you like to discuss together?"),
    "혼자 관람": ("혼자 보러 가시는군요.", "You're going to see it on your own."),
    "상대 반응": ("상대가 어떻게 받아들일지 마음에 걸리시나 봐요.", "You're thinking about how the other person would take it."),
}


def feeling(data, en):
    """직접 언급만 단정형으로 되짚는다. 사건이 있으면 그 사건에 맞는 연결 표현을 고른다."""
    moods, events = data["emotions"], data["events"]
    if len(moods) > 1:
        if {"힘듦", "홀가분함"} <= set(moods):
            lead = ("일을 마치고 나니 " if "마무리" in events else "")
            return (lead + "힘은 들어도 마음은 한결 가벼워지셨군요.", "It was hard, and there's some relief too.")[en]
        a, b = (MOODS[k][en] for k in moods[:2])
        return (f"{a}도 있고 {b}도 함께 느끼시는군요.", f"There's room for both {a} and {b}.")[en]
    if moods:
        if moods == ["피로"] and data["wishes"] and not (data["avoided"] or data["required"]):
            ko, english = GOALS[data["wishes"][0]]
            return (f"피곤해도 {ko} 마음이 드시는군요.",
                    f"Even with that tiredness, {english} still appeals to you.")[en]
        if moods == ["불안"] and "상대 반응" in events:
            return EVENTS["상대 반응"][en]
        if moods == ["불안"] and "결과 대기" in events:
            return ("결과를 기다리는 동안 마음이 불안하시군요.", "Waiting for the result is making you anxious.")[en]
        if moods == ["불안"] and "내일" in events:
            return ("내일 일이 걱정되시는군요.", "What's worrying you most about tomorrow?")[en]
        if moods == ["외로움"] and "혼자 지냄" in events:
            return ("혼자 지내다 보니 외로우시군요. 요즘은 어떨 때 그런 마음이 더 드세요?",
                    "It sounds lonely spending so much time on your own.")[en]
        if moods == ["답답함"] and "일상 반복" in events:
            return ("매일 비슷한 하루가 이어져 답답하시군요.", "The same routine has been feeling stifling.")[en]
        if moods == ["뿌듯함"] and "마무리" in events:
            return ("끝까지 해내신 게 뿌듯하시군요.", "You feel proud of seeing it through.")[en]
        return MOODS[moods[0]][en + 2]
    if data["inferred"]:
        return ("조금 졸리신 걸까요?", "Are you feeling a bit sleepy?")[en] if "졸림" in data["inferred"] else (
            "기운이 좀 빠지신 걸까요?", "Are you running low on energy?")[en]
    return ""


def term(value, en):
    """조건의 알려진 뜻만 읽는다. 영어에서도 번역되지 않은 한국어 값을 노출하지 않는다."""
    if value in TERMS:
        return TERMS[value][en]
    if value in GOALS:
        return GOALS[value][1] if en else value
    return ("말씀하신 조건", "that condition")[en]


def particle(word, pair="은는"):
    """한글 마지막 음절의 받침 유무로 작은 조사 한 글자를 고른다. 조건 명칭을 바꿔도 자연스럽게 읽는다."""
    last = ord(word[-1]) - ord("가")
    return word + (pair[0] if 0 <= last <= ord("힣")-ord("가") and last % 28 else pair[1])


def request(data, en):
    """최신 희망과 제외 대상을 함께 표현한다. 일정 취소는 영구 회피로 말하지 않는다."""
    wants, avoid, need = data["wishes"], data["avoided"], data["required"]
    if data["conditional"]:
        cond = next((x for x in data["conditional"] if x["role"] in ("required","avoided")),data["conditional"][0])
        when = ("비가 오면","If it rains")[en] if cond["when"]=="비" else ("눈이 오면","If it snows")[en]
        item = term(cond["value"], en)
        if cond["role"] == "avoided":
            return (f"{when} {particle(item)} 피하고 싶으시군요.", f"{when}, you'd like to avoid {item}.")[en]
        must = cond["role"] == "required"
        if wants and cond["value"] in ("실내","야외"):
            ko, english = GOALS[wants[0]]
            condition = f"꼭 {item}여야 하는군요." if must else f"{item} 쪽이 더 좋으시군요."
            return (f"{ko} 거군요. {when} {condition}",
                    f"You're interested in {english}. {when}, you {'need' if must else 'prefer'} {item}.")[en]
        return (f"{when} {particle(item,'이가')} {'꼭 필요하시군요' if must else '더 좋으시군요'}.",
                f"{when}, you {'need' if must else 'prefer'} {item}.")[en]
    if wants:
        ko, english = GOALS[wants[0]]
        if avoid:
            item = term(avoid[0], en)
            return (f"{particle(item)} 피하면서 {ko} 거군요.", f"You'd like to enjoy {english} without {item}.")[en]
        if "조용한 환경" in data["preferences"] and wants[0] == "산책":
            return ("조용한 곳에서 걷고 싶으시군요.", "You'd like a quiet walk.")[en]
        if "조용한 환경" in data["preferences"] and wants[0] == "휴식":
            return ("조용한 곳에서 쉬고 싶으시군요.", "You'd like to rest somewhere quiet.")[en]
        if need and need[0] != wants[0]:
            item = term(need[0], en)
            return (f"{ko}데 {item} 조건이 꼭 필요하시군요.", f"For {english}, you need {item}.")[en]
        if "장소" in data["unknown"]:
            return (f"{ko}데 어디로 갈지 고민 중이시군요.", f"You'd like {english} and are still deciding where to go.")[en]
        if data["changes"] and data["changes"][0]["operation"] == "replace":
            old = term(data["changes"][0]["from_value"], en)
            return (f"이번에는 {old} 대신 {ko} 거군요.", f"You'd prefer {english} instead of {old}.")[en]
        if "희망 변화" in data["events"] and len(data["past_wishes"]) == 1:
            old = term(data["past_wishes"][0], en)
            return (f"지금은 {old}보다 {ko} 마음이 더 크시군요.", f"Now you'd prefer {english} to {old}.")[en]
        if "이전 이야기" in data["events"]:
            return (f"지금은 {ko} 쪽으로 마음이 바뀌셨군요.", f"You're leaning towards {english} now.")[en]
        if "선발 탈락" in data["events"]:
            return (f"그래도 {ko} 마음은 그대로군요.", f"It sounds like {english} still matters to you.")[en]
        if len(wants) > 1:
            second, english_second = GOALS[wants[1]]
            return (f"{ko.removesuffix(' 싶은')} {second} 거군요.",
                    f"You'd like to make room for both {english} and {english_second}.")[en]
        if wants[0] == "신나게 놀기":
            return ("오늘은 신나게 놀고 싶으시군요. 어떤 걸 할 때 가장 신이 나세요?",
                    "You're up for some fun. What would you enjoy most?")[en]
        return (f"{ko} 거군요.", f"It sounds like you're interested in {english}.")[en]
    if avoid:
        if need:
            return (f"{particle(term(need[0],en),'이가')} 필요하고 {particle(term(avoid[0],en))} 피하고 싶으시군요.",
                    f"You need {term(need[0],en)} and want to avoid {term(avoid[0],en)}.")[en]
        return (f"{particle(term(avoid[0], en))} 피하고 싶으시군요.", f"You'd like to avoid {term(avoid[0], en)}.")[en]
    if need:
        return (f"{particle(term(need[0], en),'이가')} 꼭 필요하시군요.", f"You need {term(need[0], en)}.")[en]
    if data["changes"]:
        old = term(data["changes"][0]["from_value"], en)
        return (f"이번 일정에서 {old} 계획만 빼고 싶으시군요.", f"You'd like to leave {old} out of this plan.")[en]
    if data["preferences"]:
        if "카페" in data["preferences"] and "조용한 환경" in data["preferences"]:
            return ("조용한 카페를 선호하시는군요.", "You'd prefer a quiet café.")[en]
        item = term(data["preferences"][0], en)
        return (f"가능하면 {item} 쪽이 좋으시군요.", f"You'd prefer {item} if possible.")[en]
    if data["wanted_moods"]:
        name = MOODS[data["wanted_moods"][0]][en]
        return (f"{particle(name,'을를')} 느끼고 싶으시군요.", f"You'd like to feel a sense of {name}.")[en]
    if data["travel"]:
        details = ", ".join(data["travel"])
        return (f"여행 조건으로 말씀하신 {details}부터 살펴볼게요.", "Let's start with the travel details you shared.")[en]
    return ""


def respond(data):
    """공감 문구가 추천의 새 요청이 되지 않도록 상태를 읽기만 한다."""
    en = int(data["language"] == "en")
    events, others, moods = data["events"], data["others"], data["emotions"]
    activity = request(data, en)
    if data["role"] == "skip":
        return "기분은 비워 두셔도 괜찮아요. 여행 이야기를 이어 가 볼까요?"
    if data["user_uncertain"]:
        if "감정의 이유" in data["unknown"]:
            opening = ("왜 그런 기분이 드는지 지금 다 설명하지 않으셔도 돼요.", "You don't have to explain why you feel this way right now.")[en]
        elif others:
            opening = ("다른 분의 마음과 내 마음은 다를 수 있어요. 지금 느끼는 건 천천히 살펴봐요.",
                       "Their feelings don't have to be yours. Take your time figuring out how you feel.")[en]
        else:
            opening = ("지금 딱 맞는 말을 찾지 못하셔도 괜찮아요.", "It's okay to take your time finding words for how you feel.")[en]
        return (opening + " " + activity).strip()
    if data["parse_failed"]:
        if "대상" in data["unknown"]:
            return ("어떤 부분이 아직 정해지지 않았는지 조금만 더 알려 주시겠어요?",
                    "Could you tell me a little more about what you're unsure of?")[en]
        return ("제가 뜻을 정확히 짚지 못했어요. 어떤 부분을 먼저 살펴보면 좋을까요?",
                "I'm not sure I understood. What would you like me to focus on?")[en]
    if "다른 희망" in events and others[-1]["wishes"]:
        item = term(others[-1]["wishes"][0], en)
        who = "친구분" if others[-1].get("relation") == "친구" else "상대"
        return (f"{particle(who,'과와')}는 마음이 다르시군요. {item} 없이 즐길 수 있는 쪽이 좋으세요?",
                f"Would something without {item} suit you better?")[en]

    reaction = feeling(data, en)
    # [PnJ 적용] 감기는 직접 들은 상황으로만 언급하고 휴식 희망이나 인과관계를 만들지 않는다.
    # 여행 조건이 있으면 기존 request의 필수·회피 표현을 보존한다. 표시 문장은 추천 입력에 돌려보내지 않는다.
    simple_wish = len(data["wishes"]) == 1 and not any(data[k] for k in (
        "required", "avoided", "preferences", "changes", "conditional", "unknown", "past_wishes"))
    if not en and simple_wish:
        goal = GOALS[data["wishes"][0]][0].removesuffix(" 싶은")
        if "감기" in events and not reaction and not data.get("task"):
            return f"감기에 걸리셨지만 {goal} 싶으시군요."
        if moods == ["괜찮음"] and not events:
            return f"기분은 괜찮고, 그냥 {goal} 싶으시군요."
        if moods in (["울적함"], ["우울함"]) and not events:
            return f"{reaction.removesuffix('군요.')}네요. {goal} 싶으시군요."
    if not en and "감기" in events:
        task = data.get("task")
        lead = f"{particle(task,'을를')} 해야 하는데 감기까지 걸리셨네요." if task else EVENTS["감기"][0]
        return " ".join(piece for piece in [lead, reaction, activity] if piece)
    if not en and "활동 미희망" in events and not activity:
        return (reaction + " " + EVENTS["활동 미희망"][0]).strip()
    if moods == ["피로"] and data["wishes"] and not (data["avoided"] or data["required"]):
        activity = ("편한 속도로 즐길 방법을 함께 살펴봐요.", "We can look for a way to enjoy it at your pace.")[en]
    if reaction and activity:
        if moods == ["설렘"] and "혼자 관람" in events and data["wishes"][0] == "공연 관람":
            return ("혼자 공연을 보러 가는 설렘이 느껴져요. 어떤 순간이 가장 기대되세요?",
                    "What are you looking forward to most about going to the show on your own?")[en]
        if moods == ["불안"] and "상대 반응" in events and data["wishes"][0] == "휴식":
            return ("쉬고 싶어도 상대가 실망할까 봐 마음에 걸리시는군요. 둘 다 편한 방법을 찾아볼까요?",
                    "You want to rest and worry about disappointing someone. What might work for you both?")[en]
        if moods == ["졸림"] and "수면" in data["avoided"]:
            return ("졸리긴 해도 지금은 자고 싶지 않으시군요.", "You're sleepy, but you'd rather stay awake.")[en]
        return reaction + " " + activity
    if reaction:
        if "제출" in events and "결과 대기" in events and "홀가분함" in moods:
            return ("제출하고 나니 한결 가벼워도 결과는 마음에 남아 있군요.",
                    "Sending it in brought some relief, and the wait is still on your mind.")[en]
        if "결과 대기" in events and len(moods)>1:
            return EVENTS["결과 대기"][en] + " " + reaction
        if moods == ["피로"]:
            return reaction + (" 천천히 이야기 나눠도 좋아요.", " We can take it at your pace.")[en]
        return reaction
    if activity:
        lead = next((k for k in ("일정 변경","선발 탈락","혼자 관람") if k in events), None)
        return EVENTS[lead][en] + " " + activity if lead else activity
    if "함께 읽기" in events:
        return EVENTS["함께 읽기"][en]
    if "지연" in events and "커피 시간" in events:
        return ("기다리는 동안 커피 한 잔 할 시간이 있군요.", "There’s time for coffee while you wait. How long do you have?")[en]
    if "일정 변경" in events:
        return EVENTS["일정 변경"][en] + (" 지금도 꼭 하고 싶은 일이 있으세요?", "What would you still like to do?")[en]
    if events:
        return EVENTS[events[0]][en]
    if others:
        if others[0].get("relation") == "친구":
            return ("친구분 이야기를 들려주셔서 고마워요. 그때 어떤 마음이 드셨어요?",
                    "Thank you for telling me. How did you feel about what your friend went through?")[en]
        return ("다른 분의 이야기를 들려주셔서 고마워요. 그 얘기를 들으신 마음은 어땠어요?",
                "Thank you for telling me. How did you feel hearing about it?")[en]
    return ("그때의 마음을 떠올리셨군요. 지금은 어떠세요?", "That's how it felt then. How do you feel now?")[en]


def companion_reply(text, *, style=None, previous=None):
    """T/F는 명시한 오프라인 실험에만 사용하고 두 방식 모두 공통 사실을 보존한다."""
    data = describe(text, previous)
    result = respond(data)
    if style not in ("T","F") or result.endswith("?") or data["role"] == "skip":
        return result
    moods = data["emotions"]
    tag = "open"
    if len(moods) > 1:
        tag = "mixed"
    elif "피로" in moods:
        tag = "tired"
    elif data["wishes"]:
        tag = "activity"
    elif moods:
        tag = "bright" if moods[0] in {"설렘","기쁨","홀가분함","뿌듯함","평온","안심","진정"} else "uneasy"
    return result + " " + FOLLOW[tag][int(style=="F")][int(data["language"]=="en")]
