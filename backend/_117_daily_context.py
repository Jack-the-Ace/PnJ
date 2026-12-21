"""11-L. 일상 발화 → 표시용 근거와 불확실성. 06 한국어 영화 리뷰 4번 셀의 전처리 순서를 참고한다."""
# [수업 기반] 06/03 셀 6의 맞춤 토큰화, 08/02 langgraph_conditional_edge.py 94~103행의 분기.
# [변경 이유] 추천에 쓰는 015의 현재 상태와 공감 근거를 분리한다. 부정·시점과 인용을 잃지 않도록
# 문장을 절로 나눈 뒤 016의 긴 어구 우선 탐색과 102의 화자 판정을 재사용한다. 원문은 저장하지 않는다.
import re

from . import _016_baseline as base
from . import _102_context_rules as scope
from ._015_intent import MindState
from ._193_turn import mood_change
from ._144_request_scope import separate_atmosphere

# 세부 표현은 공감용이다. '졸림'을 활동 '수면'으로 바꾸거나 015의 상태에 넣지 않는다.
FEELINGS = {
    **base.EMOTIONS,
    "기쁨": base.EMOTIONS["기쁨"] + r"|기분(?:은|도)\s*좋|신이\s*나|신이\s*났",
    "설렘": base.EMOTIONS["설렘"] + r"|들떠|들뜨|두근거|기대되",
    "속상함": r"\bupset\b|속상해",
    "홀가분함": scope.RELIEF.pattern + r"|후련|마음.{0,5}가벼|feel(?:ing)? lighter",
    "섭섭함": r"섭섭|서운|아쉽|아쉬워|아쉬움|\bdisappointed\b",
    "시원섭섭함": r"시원\s*섭섭|\bbittersweet\b",
    "답답함": r"답답|갑갑|\bstir.crazy\b",
    "부담감": r"부담(?:스|돼|이|감|되)|\boverwhelmed\b",
    "졸림": r"졸리|졸려|졸림|\bsleepy\b",
    "무기력함": r"무기력|의욕이?\s*없|아무것도\s*하기\s*싫|\bunmotivated\b",
    "뿌듯함": r"뿌듯|성취감|\bproud of myself\b",
    "힘듦": r"힘들|힘든|힘이\s*들|\bworn down\b",
    "안심": r"안심",
    "분노": r"화가\s*(?:좀\s*)?(?:나|났|난)|\b(?:angry|furious)\b",
}
INDIRECT = {"졸림": r"눈이?\s*(?:자꾸\s*)?감겨|눈꺼풀이?\s*무거|barely keep my eyes open",
            "피로": r"진이?\s*빠|몸이?\s*천근만근|running on fumes|out of steam"}
MOOD_TERMS = {k: v + "|" + INDIRECT[k] if k in INDIRECT else v for k,v in FEELINGS.items()}
ACTIVITY = {
    **base.ACTIVITIES,
    "산책": base.ACTIVITIES["산책"] + r"|\bwalk\b",
    # 물·차 등을 drink한다고 해서 음주로 넓히지 않는다. 목적어가 생략된 drink는 관용적 의미를 확인한다.
    "음주": base.ACTIVITIES["음주"] + r"|\bdrink(?:ing)?\s*$",
    "커피": r"\bcoffee\b|커피(?!숍)",
    "독서": base.ACTIVITIES["독서"] + r"|책(?:을|이나|도)\s*(?:보|읽)",
    "공연 관람": r"(?:춤\s*)?공연|춤(?:을)?\s*(?:관람|보|볼)|(?:see|watch) (?:a |the )?(?:show|concert|performance)\b",
    "기분 전환": r"기분\s*전환|바람\s*쐬|머리\s*식|clear my head|change of scenery",
    "집에 있기": r"집에(?:서|만)?\s*(?:그냥\s*)?(?:있|머물|쉴|쉬)|stay(?:ing)? (?:at )?home",
    "신나게 놀기": r"신나게\s*(?:놀|즐기)|실컷\s*놀|have (?:some )?fun",
    "강가": r"강가|강변|\b(?:by the river|riverside)\b",
    "따뜻한 차": r"(?:따뜻한|따듯한|뜨거운)\s*차(?!량)|\b(?:warm|hot) tea\b",
    "음악 감상": r"음악(?:을|이나|도)?\s*(?:듣|들|감상)|listen to music",
    "수면": r"자고(?=\s*싶)|잠(?:을)?\s*자고|\bsleep\b",
    "영상 관람": r"(?:춤|댄스)\s*(?:동)?영상",
    "외출": r"나가야|나가고|외출",
    "교류": r"사람들?(?:을|과|이랑)\s*(?:좀\s*)?(?:만나|어울리)|meet (?:new )?people",
}
CONDITIONS = {**base.CONDITIONS, "혼잡": base.CONDITIONS["혼잡"] + r"|사람(?:이|들이)?\s*(?:너무\s*)?많|북적"}
EVENTS = {
    "마무리": r"(?:일|과제|프로젝트|시험|준비|발표|행사|공연).{0,18}(?:끝났|끝나서|끝내서|마쳤|마치고)|(?:직접|제 손으로).{0,8}(?:마쳤|끝내서)|\b(?:finished|completed) (?:my |the )?(?:work|project)\b",
    "일상 반복": r"(?:집|회사|학교).{0,12}(?:집|회사|학교).{0,12}(?:반복|매일|오가|왔다\s*갔다)|매일.{0,8}반복|same routine",
    "혼자 지냄": r"혼자\s*(?:지내|살|있으)|living alone",
    "결과 대기": r"(?:결과|발표).{0,12}기다|waiting for (?:the |my )?results?|the wait is still",
    "일정 변경": r"(?:약속|계획|일정).{0,10}(?:바뀌|바꿨|바꼈|취소됐|취소했|변경됐|미뤄졌)|plans? (?:have )?changed",
    "고장": r"고장\s*(?:나서|났)|\bbroke down\b",
    "지연": r"(?:열차|버스|기차|항공편).{0,6}(?:지연|늦어)|\b(?:train|bus|flight) (?:is|was) (?:late|delayed)\b",
    "커피 시간": r"커피.{0,10}시간.{0,5}(?:생겼|있)|time for (?:a )?coffee",
    "말문 막힘": r"말(?:이|도)?\s*안\s*나오|말문이?\s*막|lost for words",
    "기회": r"(?:시간|기회)(?:이|가)\s*(?:생겼|났)|got a chance",
    "내일": r"\babout tomorrow\b",
    "제출": r"(?:원서|서류|지원서).{0,6}(?:냈|제출했)|(?:sent|submitted) (?:my |the )?application",
    "선발 탈락": r"(?:면접|오디션|시험).{0,10}떨어졌|didn't get the (?:part|job)|wasn't selected",
    "함께 읽기": r"(?:같이|함께|친구와|친구랑).{0,20}책(?:을|도)?\s*읽|read (?:a|the same) book together",
    "혼자 관람": r"혼자(?:서)?\s*(?:공연|전시|영화).{0,8}보러",
    "상대 반응": r"(?:상대|친구|사람|동행).{0,8}실망할까",
    "교통편 놓침": r"(?:열차|기차|버스|비행기).{0,4}놓쳤|missed (?:my |the )?(?:train|bus|flight)",
}
# 인용 안의 말과 과거에 원했던 일은 현재 자기 상태를 채우지 않는다.
QUOTE = re.compile(r"""“[^”]*”|‘[^’]*’|"[^"]*"|(?<!\w)'[^']*'(?!\w)""")
PAST = re.compile(scope.PAST.pattern + r"|아까|아침엔|새벽엔|싶었|전에는|before that|earlier|\bwanted\b")
NEGATED = re.compile(r"^\s*(?:하|해|되|워|이|스럽)?(?:지|진|지는|지도|은|는|이|가|다고)?\s*(?:건\s*|것은\s*)?(?:않|아니|못)")
# '울적한 곡'은 작품 묘사, '우울한 건 아냐'는 부정이어서 현재 내 기분을 확인한 근거로 쓰지 않는다.
NOT_SELF_REPORT = re.compile(
    r"^(?:증|장애|으?면(?!서)|았을\s*때|한\s*(?:곡|노래|사진|장면|내용|이야기)|"
    r"(?:한|했던|다는|하다는|았다는|았던)\s*(?:게|건|것(?:은|이)?)\s*(?:아니|아냐))")
NOT_WANTED = re.compile(r"싶(?:진|지|지는)\s*않|안\s*(?:끌|땡|당기|당겨|내키|가고)|내키지\s*않|별로(?:야|예|$)")
UNCLEAR = re.compile(r"모르겠|모르네|모르지|모르죠|모르겟|알\s*수가?\s*없|가늠이\s*안|헷갈|모르다|"
                     r"\b(?:not sure|can't tell|don't know|haven't figured out|not certain)\b")
FEELING_TARGET = re.compile(r"기분|마음|감정|느낌|how i feel|(?:my |i'm )?feelings?|what i(?:'m| am) feeling")

# [수업 기반] 06/03 셀 4·6처럼 입력을 정규화한 뒤 필요한 표현을 찾는다.
# [변경 이유] 같은 말도 문맥에 따라 달라지므로 빈도로 합치기 전에 절·주어·시점을 검사한다.
# 015의 슬픔과 149의 실험용 표는 유지한다. 016의 mentions는 길이가 같은 경우 앞선 항목을
# 남기므로 공감에서만 '우울'과 '슬픔', '마음이 놓이다'와 '홀가분하다'를 구별할 수 있다.
# '가라앉았어'처럼 변화의 결과가 지금도 이어지는 구어체에서는 과거 표지를
# 단어로 함께 읽는다. '어제', '가라앉았었어', '가라앉았으면'은 102의 시점·희망 검사를 남긴다.
SETTLED = r"가라앉(?:았(?!었|던|으면|을))?"
DISPLAY_MOODS = {
    "우울함": r"우울(?!증|장애)",
    "울적함": r"울적|기분(?:이|은|도)?\s*(?:좀\s*|너무\s*)?꿀꿀",
    "안심": r"안심|마음(?:이|은|도)?\s*(?:좀\s*|한결\s*)?놓",
    "괜찮음": r"기분(?:이|은|도)?\s*(?:좀\s*)?괜찮",
    "기분 처짐": r"기분(?:이|은|도)?\s*(?:좀\s*|많이\s*)?" + SETTLED,
    "가라앉음": r"마음(?:이|은|도)?\s*(?:좀\s*|한결\s*)?" + SETTLED,
    **{key: value for key, value in MOOD_TERMS.items() if key != "안심"},
}
DISPLAY_ACTIVITY = {**ACTIVITY, "혼술": r"혼술|혼자(?:서)?\s*술"}
# 감기는 사용자가 직접 말한 일로만 받는다. 증상에서 추측하지 않고 과거·가정·간접 전달은 제외한다.
CURRENT_EVENTS = {
    "감기": r"감기(?:에)?\s*걸(?:려(?:서|요|$)|렸(?!었|던|을|대|다[고던]|지만\s*다\s*나))",
    "할 일": r"(?<![가-힣])(프로젝트|과제|업무|일|공부|준비)(?:을|를|도)?\s*(?:열심히\s*|마저\s*)?(?:해|끝내|마쳐)야\s*(?:하|해|되|돼)",
    "활동 미희망": r"아무\s*것도\s*(?:하고\s*싶(?:지|진|지는)\s*않|안\s*하고\s*싶)",
}


def add(values, *new):
    """동일한 뜻의 표현이 반복돼도 감정 두 개로 세지 않고 발화 순서를 보존한다."""
    for value in new:
        if value not in values:
            values.append(value)


def feeling_terms(clause, past, subject):
    """감정의 근거와 시점, 부정 여부를 어구별로 판정한다. 직접과 간접 근거는 따로 남긴다."""
    for start, end, word in base.mentions(clause, DISPLAY_MOODS):
        left, right = clause[:start], clause[end:]
        # ‘힘들더라도’는 감수할 수 있다는 조건이다. 별도로 말한 현재 피로는 그대로 남긴다.
        if NOT_SELF_REPORT.match(right) or re.match(r"^(?:하|해|워|어)?(?:더라도|더라면|게\s*되더라도)", right):
            continue
        if (word == "기쁨" and (clause[start:end].startswith("신나") and
                re.match(r"^는\s*(?:곳|장소|여행|체험|활동|분위기|경험|음악)", right)
                or re.match(r"^\s*(?:일|소식)[은이도 ]*(?:아니|아냐)", right))):
            continue
        if scope.NONMOOD.search(right) or re.match(r"^(?:운|한|로운|는|될)\s*(?:일|사람|하루|길|가사|공간)", right):
            continue
        if re.search(r"(?:배터리|폰|기기|노트북|시계|battery|phone|laptop|watch).{0,10}$", left):
            continue
        if scope.DIRECT_NEG.search(left) or NEGATED.match(right) or re.match(r"^\s*(?:없이|없어|없네|이\s*없|은\s*없)", right):
            continue
        if re.search(r"(?:don't|not|didn't|can't)\s+(?:really\s+)?feel(?:ing)?\s*$", left):
            continue
        if (re.search(r"(?:not sure|don't know|wonder)\s+(?:if|whether)\b",left)
                or re.match(r"^(?:아|어|해|하|워)?(?:지면|면(?!서)|을지|ㄹ지|할지|겠다는|다는)",right)):
            continue
        if subject == "self" and re.search(r"(?:다고|대요|댔|다더|다길|냐고|겠다고)", right[:6]):
            continue
        if scope.WISHED_END.search(right) or scope.WISHED_START.search(left) or re.match(r"^(?:(?:이\s*)?됐|았|었)으면",right):
            group = "wanted_moods"
        elif (past or scope.MOOD_END_PAST.search(right) or
              (word == "스트레스" and re.match(r"^[를도 ]*(?:많이\s*)?받았으니", right))):
            group = "past_emotions"
        elif scope.FUTURE.search(clause) and not re.search(r"지금|걱정|기대|긴장|불안|설레|i (?:feel|am)|i'm", clause):
            continue
        elif word in INDIRECT and re.fullmatch(INDIRECT[word], clause[start:end]):
            group = "inferred"
        else:
            group = "emotions"
        yield group, word


def plans(clause, prior):
    """활동 앞뒤의 부정 범위와 취소를 분리한다. 보조 어휘는 표시 전용이며 015에 재주입하지 않는다."""
    terms = base.mentions(clause, {**DISPLAY_ACTIVITY, **CONDITIONS})
    if scope.META_NEG.search(clause) or base.UNCLEAR_NEGATION.search(clause):
        yield "unknown", "부정 범위"
        return
    for i, (start, end, item) in enumerate(terms):
        left = clause[terms[i-1][1] if i else 0:start]
        right = clause[end:terms[i+1][0] if i+1 < len(terms) else len(clause)]
        # 한국어 '춤과 술은 싫다'는 뒤 술어를 공유한다. 영어 'dance without alcohol'의
        # without은 오른쪽 명사만 꾸미므로 앞의 dance까지 제외하지 않는다.
        if i+1 < len(terms) and re.fullmatch(r"\s*(?:곳)?(?:과|와|및|하고)\s*", right):
            right = clause[terms[i+1][1]:terms[i+2][0] if i+2 < len(terms) else len(clause)]
        korean_tail = bool(re.search("[가-힣]", right))
        if base.WITHDRAW.search(right) or re.search(r"\b(?:drop|cancel|remove)\b", left):
            yield "changes", {"operation": "withdraw", "from_value": item, "to_value": None}
        elif base.SWITCH.search(right) and item in prior:
            new = terms[i+1][2] if i+1 < len(terms) else None
            yield "changes", {"operation": "replace" if new else "withdraw", "from_value": item, "to_value": new}
        elif ((korean_tail and base.AVOID.search(right)) or NOT_WANTED.search(right) or base.SWITCH.search(right)
              or re.search(r"안\s*$|\b(?:not|never|avoid|without|no|don't|hate|can't)\b", left)):
            yield "avoided", item
        elif re.search(r"(?:수\s*없|불가능|못\s*해)", right):
            yield "unknown", "이용 가능 여부"
        else:
            needed = base.NEED.search(left + " " + right)
            if needed:
                yield "required", item
            if item in CONDITIONS:
                if not needed:
                    yield "preferences", item
            elif (base.WANT.search(clause) or re.search(r"보러\s*가|갈게|마실래|생각나|당겨|놀래|나가야|"
                                                       r"\bi'd (?:(?:still|just) )?like|\bi'll\b|\bwants\b", clause)
                  or base.ADD.search(right) or base.SWITCH.search(left) or needed or clause == clause[start:end]):
                yield "wishes", item
            elif base.PREFER.search(clause):
                yield "preferences", item


def route_context(data):
    """대화 목적을 고른다. 미해석은 시스템의 한계이며 화자가 감정을 모른다는 근거가 아니다."""
    if data["user_uncertain"]:
        return "uncertain"
    if data["emotions"] or data["inferred"]:
        return "feeling"
    if data["events"] or data["others"] or data["past_emotions"]:
        return "situation"
    if any(data[k] for k in ("wishes", "avoided", "required", "preferences", "wanted_moods", "changes", "travel", "conditional")):
        return "request"
    return "unparsed"


def describe(text, previous=None):
    """한 발화와 선택적으로 전달된 이전 상태를 표시용 딕셔너리로 정리한다. 원문이나 임의 강도는 없다."""
    language = "en" if re.search("[a-zA-Z]", text) and not re.search("[가-힣]", text) else "ko"
    data = {key: [] for key in ("events", "wishes", "emotions", "inferred", "past_emotions", "wanted_moods",
                             "required", "avoided", "preferences", "unknown", "others", "changes", "travel",
                             "conditional", "past_wishes")}
    data.update(language=language, role="skip", user_uncertain=False, parse_failed=False)
    if not text.strip():
        return data

    if isinstance(previous, dict):
        previous = MindState.model_validate(previous)
    prior = list(previous.desired) if previous else []
    last_other = []
    # 102의 화자 규칙을 살리면서 인용문과 ‘아까는 … 지금은 …’의 시점을 별개로 처리한다.
    cleaned = separate_atmosphere(base.normalize(QUOTE.sub(" ", text)))
    cleaned = re.sub(r"\s+(?=지금은|오늘은|이제는|지금\s|now i\b)", ". ", cleaned)
    # 102의 '었는데' 분리가 바뀌기 전 시점의 표지까지 지우지 않도록 절 경계만 조정한다.
    # '지만'은 원래 102가 인식하는 경계이므로 같은 문장 안의 화자도 보존한다.
    cleaned = re.sub(r"(?<=났)는데(?=\s*이제\s+)|(?<=걸렸었)는데", "지만", cleaned)
    cleaned = re.sub(r"(?<=모르겠고),?\s+", ". ", cleaned)
    cleaned = re.sub(r"\b(?:if|whether) i(?: am| feel|'m)\b", "if feeling", cleaned)
    cleaned = re.sub(r"(?<=했)는데(?=\s)", ". ", cleaned)
    # how I feel의 I 앞에서는 절을 나누지 않는다. '내 기분'과 동일한 짧은 구로 본다.
    cleaned = re.sub(r"\bhow i feel\b", "my feelings", cleaned)
    # 타인에게 일어난 사건이 원인이어도 뒤에 나오는 감정은 화자 것일 수 있다.
    # '친구가 피곤해서 쉬고 싶대'처럼 감정으로 연결되는 전언에는 이 규칙을 적용하지 않는다.
    cleaned = re.sub(r"((?:퇴사|이사|전근|졸업|입사|합격|결혼|이직|출국)(?:해서|하니|하니까|해서인지))\s+", r"\1. ", cleaned)
    for clause, subject in scope.frames(cleaned):
        past = bool(PAST.search(clause))
        if re.search(r"(?:(?:친구|동료|엄마|아빠|언니|형|누나|동생|남편|아내)(?:가|이|은|는)|(?:^|\s)(?:she|he)\b)", clause):
            subject = "third_party"
        feelings = list(feeling_terms(clause, past, subject))
        goals = list(plans(clause, prior))
        if subject == "unknown" and past and goals and not any(k=="changes" for k,_ in goals):
            # 누가 한 말인지 생략된 과거 인용은 당시의 화자나 현재의 필수 조건으로 확정하지 않는다.
            add(data["events"], "이전 이야기")
            continue
        if subject == "unknown" and past and any(k=="changes" for k,_ in goals):
            subject = "self"
            past = False
        if subject != "self":
            other = {"subject": subject, "time": "past" if past or re.search(r"했대|였대|\bwas\b",clause) else "present",
                     "emotions": [v for k,v in feelings if k in ("emotions", "past_emotions")],
                     "wishes": [v for k,v in goals if k == "wishes"]}
            if re.search(r"친구|\bfriend\b", clause):
                other["relation"] = "친구"
            last_other = other["wishes"]
            if other["emotions"] or last_other or scope.OTHER_SUBJECT.search(clause):
                add(data["others"], other)
            continue

        if not past and UNCLEAR.search(clause):
            # ‘어디가 좋을지 모르겠어’의 대상은 장소다. 중간에 ‘기분 전환’이 있어도 혼동하지 않는다.
            if re.search(r"어디|장소|지역|where\b", clause):
                add(data["unknown"], "장소")
            elif re.search(r"뭘|무엇|뭐|어떤 활동|what to", clause):
                add(data["unknown"], "활동")
            elif FEELING_TARGET.search(clause):
                data["user_uncertain"] = True
                add(data["unknown"], "감정의 이유" if re.search(r"왜|why", clause) else "감정")
            else:
                add(data["unknown"], "대상")
        for key, word in feelings:
            # '화가 났었는데 이제…'에서 앞 절의 분노는 현재 감정이 아니다. 자기 발화에서
            # 변화 전 상태가 확인될 때만 진정으로 읽고, 단독 '마음이 가라앉다'는 단정하지 않는다.
            if key == "emotions" and word in {"가라앉음", "안심"}:
                previous_feelings = ("불안",) if word == "안심" else ("분노", "불안", "짜증")
                for old in previous_feelings:
                    if old in data["emotions"] and re.search(r"이제|지금|한결|다가", clause):
                        data["emotions"].remove(old)
                        add(data["past_emotions"], old)
                if word == "가라앉음" and set(data["past_emotions"]) & {"분노", "불안", "짜증"}:
                    word = "진정"
            add(data[key], word)
        if not scope.FUTURE.search(clause) or re.search(r"about tomorrow", clause):
            if not past:
                if "감기" in data["events"] and re.search(r"다\s*나았|다\s*나아|완쾌|(?:이제|이젠)\s*안\s*아파", clause):
                    data["events"].remove("감기")
                for name, pattern in CURRENT_EVENTS.items():
                    match = re.search(pattern, clause)
                    if match and not (NEGATED.match(clause[match.end():]) or NOT_SELF_REPORT.match(clause[match.end():])):
                        add(data["events"], name)
                        if name == "할 일":
                            # 자유 입력을 보관하지 않고 위 여섯 가지 명사 중 확인한 일만 공감에 남긴다.
                            data["task"] = match.group(1)
            for name, pattern in EVENTS.items():
                match = re.search(pattern, clause)
                if match and not NEGATED.match(clause[match.end():]):
                    add(data["events"], name)
        if past:
            add(prior, *(v for k,v in goals if k == "wishes"))
            continue
        if (NOT_WANTED.search(clause) or re.search(r"^i don't$", clause)) and not goals and len(last_other) == 1:
            # 동행의 단일 희망을 바로 이어서 거절하는 경우만 생략된 목적어의 후보로 남긴다.
            add(data["unknown"], "거절 대상")
            add(data["events"], "다른 희망")
        last_other = []
        # 조건절을 별도 보존한다. ‘비가 오면’이라는 가정이 모든 날의 실내 필수가 되지 않는다.
        when = re.search(r"(?:비|눈)(?:가|이)?\s*(?:오면|내리면|올 경우)|if it (?:rains|snows)", clause)
        for key, val in goals:
            if when and key in ("wishes","required","avoided","preferences"):
                weather = "비" if re.search(r"비|rain", when.group()) else "눈"
                add(data["conditional"], {"when":weather, "role":key, "value":val})
                continue
            if key == "changes" and val["from_value"] in data["wishes"]:
                data["wishes"].remove(val["from_value"])
            add(data[key], val)
        if not data["wishes"] and not data["emotions"]:
            for _,_,field,value in base.situation(clause, False):
                if field in {"budget", "transport", "place"}:
                    add(data["travel"], value)
    data["past_wishes"] = prior
    if data["wishes"] and prior and re.search(r"지금은|이제는|\bnow\b", cleaned) and not base.ADD.search(cleaned):
        if any(v not in prior for v in data["wishes"]):
            add(data["events"], "희망 변화")
    # '스트레스 받는 일이 있었는데 …'는 102에서 절을 나누면 끝의 과거 어미가
    # 사라진다. 전체 발화에서 193이 확인한 변화만 과거로 옮긴다. 표정도 이 자료를 쓴다.
    change = mood_change(text)
    if change and change["stress"] and change["status"] in {"better", "worse"}:
        if "스트레스" in data["emotions"]:
            data["emotions"].remove("스트레스")
        add(data["past_emotions"], "스트레스")
    if "시원섭섭함" in data["emotions"]:
        data["emotions"].remove("시원섭섭함")
        add(data["emotions"], "섭섭함", "홀가분함")
    # 같은 활동을 철회하거나 피한다고 정정했으면 앞서 읽은 희망을 그대로 되풀이하지 않는다.
    for val in data["avoided"]:
        for key in ("wishes", "preferences"):
            if val in data[key]:
                data[key].remove(val)
    data["role"] = route_context(data)
    data["parse_failed"] = data["role"] == "unparsed"
    return data
