"""대화의 짧은 말 → 재추천을 멈출 때의 분기와 표시 문구. 원문을 보관하지 않는다.
[수업 기반] 06/03 한국어 영화 리뷰 셀 4·6 정규화, 08/02 조건 분기 94~116행.
[변경 이유] 187에서 짧은 '아니'와 긴 정정, 웃음과 부정이 함께 나타났다.
독립된 발화인지 먼저 확인하고 뒤에 새 요구가 남으면 170·121에 맡긴다.
"""
import re
from . import _296_stay_scope as scope

# '좋아요'만 있을 때는 진행 동의일 수 있어 감탄을 나타낸 단답만 분리한다.
DELIGHT = re.compile(r"[\sㅎㅋ.!,]*(?:(?:아|진짜|너무|정말|완전|참|넘)\s*)+좋(?:다|아|네요|아요)[\sㅎㅋ.!…]*")


def stop_search(text):
    """검색을 멈춰 달라는 말과 특정 장소를 제외해 다시 찾으라는 말을 가른다."""
    # 숙소를 이미 정해 둔 여행의 '숙소 추천은 필요 없어'는 외출 추천까지 취소하지 않는다.
    text = scope.DECLINE_HOTEL.sub("",text)
    phrase = re.sub(r"[\s,.!?~…’']+", "", text.casefold())
    if re.search(r"(?:대신|말고).{0,24}(?:찾아|해줘|추천|가자)|그만두지|멈추지|중단하지|dontstop|instead|butfind",phrase):
        return False
    return bool(re.search(
        # ‘찾아보는 건 잠깐’처럼 보조 용언·의존 명사가 끼어도 검색이라는 동작을 멈추는지 본다.
        r"(?:검색|조회|재?추천|탐색|알아보|찾아?보|찾기|찾아|찾는|골라|제안|보여주|고르는|둘러보|뽑아|찾지)"
        r"(?:(?!대신|말고|하지않|취소된|카페|계단|술|호텔|음주|마시|춤|입장|걸어|걷|예약|취식|배달|주류|숙소|전시|버스|지하철).){0,18}?"
        r"(?:그만|멈|중지|중단|하지마|지말|마세요|말아|마요|마$|취소해|필요없|안해도|않아도|됐어|보류|미뤄|나중에|잠깐쉬|하지않을)"
        r"|(?:그만|멈춰|중단)(?:좀|더)?(?:찾|검색|추천|알아)"
        r"|(?:더|새로|다시|이제)(?:는|이상)?(?:찾|알아|추천|검색).{0,6}(?:말아|마세요|마$|마요|않아도)"
        r"|(?:stop|cancel|pause|holdoffon|dont|donot|quit|noneedto|n(o|ever)more)(?:the|any|this|further|new|more|another|a)?"
        r"(?:search|recommend|look|find|suggest|brows|runanewsearch|showme)"
        r"|(?:search|look|recommend|suggest)nofurther", phrase))


def conversation(text):
    """조건을 바꾸지 않는 발화만 (동작, 안내)로 반환한다. 불일치하면 기존 흐름을 진행한다."""
    # '아니 카페 말고 산책'에서 첫마디만 읽으면 실제 정정을 잃는다.
    short = re.sub(r"[\s,.!?~…，。！？]+", "", text.casefold())
    short = re.sub(r"[ㅎㅋㅠㅜ]+$", "", short)
    if DELIGHT.fullmatch(text):
        return "feeling", "기존 여행 조건은 유지했어요."
    if (re.search(r"(?:계속|자꾸|또|같은|반복).{0,12}(?:물어|묻|질문)|(?:뭘|뭐를|무엇을)더(?:말|얘기|설명)",short)
            and not re.search(r"추가|바꿔|대신|말고|빼줘|싶|찾아줘|검색|피해|금지|필수|필요|알레르|휠체어|계단|해야",short)):
        return "complaint", "같은 말씀을 다시 하실 필요는 없어요. 지금까지 알려 주신 내용을 바탕으로 이어 갈게요."
    # '그 조건'을 멋대로 모든 조건으로 확대하지 않는다. 지명·지점 고정은 별도 편집이 필요하다.
    if (re.search(r"(?:그|이|아까말한)(?:조건|요구|제한|요청|필수사항)(?:만|은|을|이|도)*"
                  r"(?:없어도|빼|해제|철회|취소|상관없|필요없|지워|빼줘)|(?:drop|remove|cancel)that(?:requirement|condition)",short)
            and not re.search(r"취소하지|빼지|철회하지",short)):
        return "clarify_target", "기존 조건과 장소는 그대로 둘게요. 어떤 조건을 빼면 될까요?"
    if (re.search(r"(?:장소|위치|지점|동네|지역|코스)[은는을를만도]*(?:그대로|똑같|유지|바꾸지|같은곳)",short)
            and re.search(r"대신|다른|바꿔|바꾸|교체|추가|빼|없어도|나머지",short)):
        return "partial", "장소를 고정한 부분 변경은 아직 어려워요. 지금 조건과 장소는 그대로 둘게요."
    if stop_search(text):
        return "chat", "새로 찾지 않고 여기서 멈출게요. 기존 조건과 저장된 계획은 그대로예요."
    if re.match(r"(?:다른|추가|새로운|새)?추천(?:은|도|이제)?(?:됐어|그만|필요없)",short) and not re.search("대신|추가해|찾아|바꿔|갈래",short):
        return "chat", "더 추천하지 않고 지금 결과를 그대로 둘게요."
    if re.fullmatch(r"(?:잠시만|잠깐만)(?:요)?(?:전화|연락|잠시|좀|받고|하고|올게|올께|이따|다녀|올래|나중에|할게|요)*",short):
        return "chat", "천천히 다녀오세요. 지금 코스는 그대로 둘게요."
    if re.search(r"[은는]됐어(?:요)?.*(?:만탈래|만할래|만갈래)",short):
        return "partial", "한 가지 활동만 남기고 싶으시군요. 기존 일정을 지우지 않고 변경은 보류할게요."
    # '그대로'를 새 검색어로 만들거나 실제로 적용되지 않은 교체를 취소했다고 하지 않는다.
    if re.fullmatch(r"(?:응|네|아니|그래|그럼)?(?:그건|그거|그걸|그대로)(?:은|는)?(?:그냥)?(?:둘게|둬|두자|두세요|유지|그대로)?(?:요)?", short) and re.search("두자|둘게|그대로|둬|유지|두세요",short):
        return "keep", "그 부분은 그대로 둘게요. 지금까지 확정한 조건은 바뀌지 않았어요."
    if re.search(r"(?:그대로|유지|살려).{0,16}(?:카페|식당|밥집|전시|공연|숙소|호텔|공원|장소|산책)[은는을를만]*(?:다른곳으로|다른데로)?(?:바꿔|바꾸|교체|변경)",short):
        return "partial", "그 장소만 다른 곳으로 바꾸는 기능은 아직 없어요. 나머지 일정까지 달라지지 않게 지금 코스를 그대로 둘게요."
    if re.fullmatch(r"(?:keepit|leaveit|keepthat|asbefore|sameasbefore|yeskeepit)(?:asis|unchanged|thesame)?",short):
        return "keep", "I'll leave the current choices and conditions as they are."
    if re.fullmatch(r"(?:아니(?:요)?|아냐|이제|일단|그럼|그냥|됐어|됐어요){0,3}"
                    r"(?:됐어(?:요)?|됐습니다|그만(?:할래|해줘|할게|하자)?|안갈래|안할래|안가요|관둘래|필요없어)(?:요)?", short):
        return "chat", "그럼 여기서 잠시 멈출게요. 기존 일정은 건드리지 않을게요."
    if re.fullmatch(r"(?:ㄴㄴ|ㅇㅇ|ㅇㅋ|ㄱㄱ|아무거나|알아서|상관없어|몰라요|글쎄요|그냥그래요)", short):
        return "chat", "아직 새로 정한 건 없어요. 바꾸고 싶은 게 생기면 그때 말씀해 주세요."
    if re.fullmatch(r"(?:아니(?:요)?|됐어(?:요)?|그럼|일단)?(?:아까|방금|전에|처음에)?(?:말한|얘기한|정한)?"
                    r"(?:거|걸|대로|그거|그건|그걸|일정|조건|요청|카페|전시|산책|호텔|숙소|예약|공연|코스|여행){0,2}"
                    r"[은는만을를]?(?:그대로|이대로|유지)(?:둬|두고|둘래|가자|할래|해|하고|해줘|해주세요|진행해|진행해줘|가요|좋아)?(?:요)?", short):
        target = re.search(r"카페|전시|산책|호텔|숙소|예약|공연|코스", short)
        if target:
            return "keep", f"{target[0]} 관련 요청은 그대로 둘게요. 다른 조건도 바뀌지 않았어요."
        return "keep", "말씀하신 내용은 그대로 둘게요. 다른 조건은 새로 넣지 않을게요."
    if re.fullmatch(r"(?:아니|그냥)?(?:그거|그건|그걸|그것만|그거만|그건좀|그거는|그건아니고|아까그거)"
                    r"(?:말고|취소|빼줘|취소해줘|제외해줘|빼|바꿔줘|말구)(?:요)?", short):
        return "chat", "어떤 부분을 바꿀까요? 지금은 기존 조건을 그대로 둘게요."
    # 위치를 지정한 수정은 전체 추천의 공통 제외 조건으로 확장하지 않는다.
    if (re.search(r"(?:[123]번(?:째)?|[첫두세]번째|첫|[123]위)(?:의)?(?:코스|일정|추천|여행|카드)", short)
            and re.search(r"제외|취소|빼|바꾸|바꿔|변경|교체|대신|말고|추가|넣어", short)):
        return "partial", "한 코스만 골라 고치는 기능은 아직 없어요. 다른 코스까지 바뀌지 않게 지금은 그대로 둘게요."
    if (re.search(r"(?:예약|예매)(?:해둔|한|한곳|해놓은|한숙소|한호텔|한장소)?[은는을를만도]*(?:그대로|유지|건드리지|빼지마)", short)
            and re.search(r"나머지|다른곳|그외", short)):
        return "partial", "예약한 곳은 그대로 두고 싶으시군요. 그곳만 고정해 나머지를 바꾸기는 어려워서 일정은 그대로 둘게요."
    return None

# [수업 기반] 06 문장 RNN 셀 2·3의 말차례 쌍, BERT 검색 의도 분석 셀 2.
# [변경 이유] 187의 단문·무공백 빈도는 '읽어 볼 변형'의 단서일 뿐이다.
#             어말만 제한적으로 복원한다. 인용문·내부 숫자·이름은 건드리지 않는다.
def spoken_form(text):
    text = re.sub(r"(고|구)\s*(?:시퍼|시포|싶어용|십어|싶당|싶네용)(?=[^가-힣]|$)", "고 싶어", text)
    text = re.sub(r"(?:하|가|보|타|먹|쉬|걷|보내|놀)구(?=\s*싶)", lambda m: m[0][:-1]+"고", text)
    text = re.sub(r"겟(?=어|다|네|어요|습니다)", "겠", text)
    return re.sub(r"(?<=\S)할랭(?=[^가-힣]|$)", "할래",text)


# 어떤 접근 통로가 있는지와 동석 가능한 좌석이 있는지는 다른 정보다.
# 144의 기존 접근성 검사를 통과해도 별도 좌석 조건은 자동 충족으로 처리할 수 없다.
def needs_seat_check(text):
    return bool(re.search(r"휠체어|wheelchair",text,re.I)
                and re.search(r"좌석|나란히|옆자리|동반석|함께\s*앉|옆에.{0,8}앉|seats?\s+(?:next|beside)|sit\s+(?:together|beside|next)",text,re.I))


def care(text):
    """확인되지 않은 안전 정보를 선호로 낮추거나 실제로 확인했다고 쓰지 않는다."""
    if needs_seat_check(text):
        if not re.search("[가-힣]",text):
            return "The entrance and the seating arrangements both need checking with the venue."
        return "휠체어로 들어갈 수 있는지와 좌석 배치는 별도로 확인해야 해요. 함께 앉을 수 있는지도 아직 확인되지 않았어요."
    if re.search("알레르기|알러지|allerg",text,re.I) and not re.search("없|아니|아냐|않|not |no ",text,re.I):
        if not re.search("[가-힣]",text):
            return "The allergy matters here. I can't confirm ingredients or cross-contact from the venue listing."
        return "알레르기 얘기를 해 주셨네요. 재료나 조리 과정은 매장에 확인하기 전까지 안심할 수 있다고 말씀드리기 어려워요."
    return ""


# [수업 기반] 06/03 셀 4·6에서처럼 해석용 사본을 먼저 정규화한다.
# [변경 이유] 단어 빈도만으로는 '아이들이 안 웃어 속상하네요'가 누구의 마음인지
# 알 수 없다. 반응과 화자의 감상이 이어진 경우에만 경계를 되살려 144와 공유한다.
REACTION = re.compile(
    r"(?:웃|반응하|호응하|박수\s*치)(?:지|질|지를|지는)\s*않(?:아|아서|으니|으니까|는\s*바람에)"
    r"\s+(?=(?:너무\s*|정말\s*|좀\s*)*(?:속상|아쉬|서운)(?:하네|해요|해[.! ]|해$|하군|합니다|워))")


def subject_boundaries(text):
    from ._144_request_scope import OTHER
    if not OTHER.search(text):
        return text
    text = re.sub(r"(?<![가-힣])(?:나도|저도)\s+(?=마음|기분|속상|걱정|기쁘|기뻐)", "저는 ", text)
    return REACTION.sub(lambda m: m[0].rstrip() + ".", text)


def attributed(text):
    """발화에 관계 명사가 직접 주어로 쓰인 절과 본인 절을 구분한다. 이름을 추정하지 않는다."""
    from ._144_request_scope import PEOPLE
    subject = r"(?<![가-힣])(?:" + PEOPLE + r"|조카|친척|후배|선배|직원|언니|아내|남편|상사|동료|팀원|손주|삼촌|동기|지인)(?:들)?(?:이(?=\s)|가|은|는|께서|도\s)"
    part = re.split(r"[.。!?\n]|(?<=는데)\s+|(?<=지만)\s+|(?=\s(?:저는|나는|난|전|내가|제가)\s)",text)
    mine, other = [], []
    for chunk in part:
        target = other if re.search(subject,chunk) else mine
        if chunk.strip():
            target.append(chunk.strip())
    if not other:
        return None
    return ". ".join(mine), " ".join(other)


# '한결 가벼워졌다'라는 변화만 인정하고 가방의 무게나 다른 사람의 기분을
# 사용자 상태로 삼지 않는다. 점수에 없는 감정은 임의의 긍정 점수로 환산하지 않는다.
LIGHTER = re.compile(r"(?:마음|기분)(?:이|은|도)?\s*(?:한결|조금|좀|훨씬)?\s*가벼워졌"
                     r"|(?:얘기|얘길|이야기|말).{0,14}(?:하|나누|털어놓|꺼내)고\s*나니\s*(?:한결|좀|훨씬)?\s*가벼워졌")
CALMED = re.compile(r"마음(?:이|은)?\s*(?:이제|한결|좀|많이)?\s*가라앉(?:았|아)")
RESOLVED = re.compile(r"(?:해결(?:돼|되어|됐)|풀려|풀렸).{0,15}(?:기뻐|기쁘|안심|다행|기분이?\s*좋)")
SHIFT = re.compile(r"(?:오늘|지금|이제|이젠|요즘|막상|현재)(?:은|는|도|엔)?\s*")
# '심심하다'를 음식의 간으로 해석하려면 같은 절에 맛의 근거가 있어야 한다.
TASTE = re.compile(r"(?<![가-힣])(?:간|맛|양념|국물|음식|카레|찌개|수프|반찬|국|소스|요리)"
                   r"(?:이|가|은|는|도)?\s*(?:좀|너무|살짝|약간|제법)?\s*(?P<word>심심)")
NOT_BURNOUT = re.compile(r"번\s*아웃(?=\s*(?:이|은|이란|인|온|이\s*온|이\s*왔던)?\s*(?:건|게|것은|것이)?\s*(?:아니|아냐|아닙))")
REPORTED = re.compile(r"(?:우울|속상|피곤|슬퍼|지쳐|불안|힘들)(?:(?:해|하다고)?\s*보(?:인다고|인다며|인다는데|인대|이더라|였다고)"
                      r"|하다고\s*했(?:지만|는데)(?=\s*(?:난|전|나는|저는)\s*괜찮))")
# '나보고 피곤하대'는 타인의 해석이다. 같은 말에 대한 본인의 부정이 함께 있는지
# 따로 본다. '안 피곤한 건 아니야' 같은 이중 부정과 과거 상태까지 지우지 않는다.
REPORT_TO_ME = re.compile(r"(?:나|저)(?:보고|더러)\s*(피곤|우울|불안|속상)하(?:대|다(?:고|며))")
DENIED = re.compile(r"(피곤|우울|불안|속상|피로)(?:하지(?:는|도)?\s*않(?:아|은데|습니다)|한\s*(?:건|게|것은)\s*(?:아니|아냐|아닌))")


def solo_trip(text, previous=False):
    """본인이 이번에 혼자 하겠다고 말한 여행·활동만 남긴다. '혼자 고민'은 인원 단서가 아니다."""
    own = (attributed(subject_boundaries(text)) or (text,))[0]
    for clause in re.split(r"[.,!?\n]|지만|는데", own):
        if re.search(r"지난|예전|어제|혼자였|다녀왔|싶었|혼자.{0,15}(?:했|갔|쉬었)", clause):
            continue
        if re.search(r"혼자.{0,12}(?:말고|아니|취소|철회|싫|않)|(?:함께|같이)\s*(?:갈래|가요|가기로|가고\s*싶어)|"
                     r"(?:친구|가족|부모님|동생|언니|동료)(?:들)?(?:랑|와|과)\s*(?:함께|같이|갈래|가요|가기로)", clause):
            previous = False
        elif re.search(r"혼자(?:서)?\s*(?:(?:조용히|편히|편하게|푹|좀|잠깐)\s*){0,3}"
                       r"(?:쉬|쉴|휴식|여행|산책|놀|걷|갈래|갈\s*거|가요|가고\s*싶)|나\s*홀로\s*여행", clause):
            previous = True
    return previous


def denied_report(text):
    report = REPORT_TO_ME.search(text)
    if not report or re.search(r"어제|아까|지난|예전|않았|아니었|사실은|지금은\s*다시",text):
        return ""
    own = (attributed(text) or (text,))[0]
    tag = report[1]
    if re.search(r"(?:안|않)\s*" + tag + r"한\s*(?:건|게|것은)",own):
        return ""
    if any(m[1] == tag for m in DENIED.finditer(own)) or re.search(r"안\s*" + tag + r"(?:해|한데)",own):
        return tag
    return ""


def corrects_report(text):
    # 남의 평가를 인용했어도 그 뒤에 자신이 직접 정정했다면 현재 상태의 근거가 된다.
    return bool(REPORTED.search(text) and re.search(r"(?:난|전|나는|저는)\s*(?:지금은?\s*)?괜찮(?:아|아요|습니다)[.! ]*$",text))


# [수업 기반] 06/03 한국어 영화 리뷰 셀 4·6의 전처리와 01_basic.py 69~83행의 사전.
# [변경 이유] '나아졌으면'과 '나아졌어요'는 같은 어간이어도 정반대다. 앞에서 한 일과
# 뒤의 결과를 따로 읽고, 015·117·209가 같은 판정을 쓰도록 원문 대신 표지와 위치만 돌려준다.
PAST_STRESS = re.compile(
    r"스트레스(?:를|가|는|도)?\s*(?:(?:너무|많이|조금|좀)\s*){0,2}"
    r"(?:받(?:는|을|았던)\s*(?:일[이도]?\s*(?:있었|있어서|생겼)|날이었)|"
    r"받았|받고\s*있었|심했|쌓였|많았|받아서|받다가|받아\s*왔)")
COPING = re.compile(
    r"(?P<activity>운동|산책|조깅|러닝|달리기)(?:을|를|도)?\s*"
    r"(?:하(?:고\s*나(?:니까|니|서)|니(?:까)?|면서|고(?=\s*$))|했(?:더니|는데도?|지만|어요|어|다|고)|해\s*보니|해도)")
MOOD_RESULT = re.compile(
    r"(?:(?P<mood>기분|마음)(?:이|은|도)?\s*)?(?P<degree>한결|조금|좀|훨씬|많이|꽤)?\s*"
    r"(?P<negative>안\s*)?(?P<result>나아졌|좋아졌|나아지지\s*않았)"
    r"(?P<ending>으면\s*좋겠(?:어요|어|다|네요)|다가|어요|어|네요|네|습니다|다)(?=\s|[.,!~…]|$)")


def mood_change(text):
    """기분 변화가 명확한 본인 발화만 받는다. '날씨가 나아졌다'는 마음의 근거가 아니다."""
    # '신난 건 아니다'는 이전의 우울함을 다시 말한 것도, 기쁘다고 한 것도 아니다.
    relief = re.search(r"(?:지금|이제|현재)[은는 ]*(?:(?:기분|마음)[이은 ]*)?(?:한결|조금|좀|많이|훨씬)\s*가벼워(?:진\s*(?:느낌|기분)이?\s*(?:들어|든다)|졌(?:어|네|다))", text)
    if (relief and re.search(r"지쳤|스트레스|우울했|힘들었|부담",text[:relief.start()])
            and not (attributed(text) or re.search(r"가방|몸무게|짐이|라고|다고\s*했|라면|모르겠|바라|다시\s*(?:힘들|우울)",text))):
        return {"status":"better","relief":True, "stress":bool(PAST_STRESS.search(text)),
                "work":bool(re.search(r"회사|업무|프로젝트|일하",text[:relief.start()])),
                "activity_span":None,"activity":None,"degree":"","reframed":False,"end":relief.end()}
    if not re.search(r"나아졌|나아지지|좋아졌", text):
        return None
    if attributed(text) or re.search(r'''["'“”‘’]|만약|라고|다고\s*했|다던데|모르겠''', text):
        return None
    found = list(MOOD_RESULT.finditer(text))
    if len(found) != 1:
        return None
    hit = found[0]
    before, after = text[:hit.start()], text[hit.end():]
    prior = PAST_STRESS.search(before)
    if prior and re.search(r"(?:안|않|아니|아냐|없었)", before[prior.end():prior.end()+10]):
        prior = None
    activity = COPING.search(before)
    if activity and (re.search(r"(?:못|안)\s*$", before[:activity.start()])
                     or not re.fullmatch(r"(?:하나도|아직|전혀|별로|지금은?|이제는?|오늘은?|[\s,])*", before[activity.end():])):
        activity = None
    # 결과의 대상이 생략되었다면 앞의 대처와 이어지거나 독립적인 시점 정정인지 확인한다.
    if not hit["mood"] and not activity and not re.fullmatch(
            r"\s*(?:저는|나는|전|난)?\s*(?:지금은?|이제는?|이젠|잠깐|잠시)\s*", before):
        return None
    # 과거 표지가 앞 사건에만 붙은 경우와 결과를 말할 때 다시 나온 경우를 구별한다.
    timing = before[prior.end():] if prior and activity and prior.end() <= activity.start() else before
    if re.search(r"어제|지난주|예전|그때|아까", timing) and not re.search(r"지금|오늘|이제|이젠|현재", timing):
        return None
    if hit["ending"] == "다가":
        if hit["negative"] or not re.match(r"\s*(?:지금|이제|오늘)(?:은|는)?\s*(?:더\s*)?힘들(?:어|어요|다|네요)[. !]*$", after):
            return None
        status = "worse"
    elif hit["ending"].startswith("으면"):
        status = "hope"
    elif hit["negative"] or "않" in hit["result"]:
        status = "unchanged"
    elif (re.search(r"잠깐|잠시", before) or
          re.search(r"다시|더\s*힘들|여전히|아니|아냐|잠깐|잠시|스트레스|우울|불안|속상|피곤", after)):
        return None
    else:
        status = "better"
    reframed = bool(re.search(r"원영적\s*사고(?:로|를?\s*(?:발휘|해\s*보|했|하니|덕분))", before)
                    and not re.search(r"원영적\s*사고.{0,10}(?:않|아니|못|말고)", before))
    return {"status": status, "stress": bool(prior), "activity": activity["activity"] if activity else "",
            "activity_span": activity.span() if activity else None,
            "reframed": reframed, "degree": hit["degree"] or "", "end": hit.end()}


def changed_now(text):
    """이전 감정을 비워도 되는지 판정한다. '피곤하지만 즐거워'는 두 감정을 모두 남긴다."""
    change = mood_change(text)
    if change:
        return change["status"] in {"better", "worse"}
    if corrects_report(text) or denied_report(text):
        return True
    own = (attributed(subject_boundaries(text)) or (text,))[0]
    if re.search(r"라고|대요|다고\s*했|가벼워졌으면|해결되지|안\s*해결|모르겠|가라앉았으면|낫지\s*않|(?:기쁘|괜찮|안심|속상|불안|기대)(?:하)?지(?:는)?\s*않", own):
        return False
    return bool(LIGHTER.search(own) or (CALMED.search(own) and re.search("화났|긴장|화가|지금은|이제는",own)) or RESOLVED.search(own)
                or re.search(r"줄\s*알았.{0,8}막상.{0,12}불안해(?:요)?[.! ]*$",own)
                or re.search(SHIFT.pattern + r"(?:(?:마음|기분)[은이]?\s*)?(?:좀\s*|한결\s*)?(?:괜찮아|안심|다시\s*속상|기대돼|불안해)",own))


def mood_scope(text):
    """감정만 조정하고 활동이나 조건은 보존한다. 073의 첫 해석과 062 직전 모두 적용한다."""
    # 희망하는 활동의 난도를 감수하는 표현은 지금 피곤하다는 근거로 쓰지 않는다.
    # 그 앞에서 직접 밝힌 ‘지쳤어’와 뒤의 ‘그래도 즐기고 싶어’는 보존한다.
    text = re.sub(r"(?:힘들|피곤하|지치|고되)(?:더라도|더라면|게\s*되더라도)", " ", text)
    # 장소에 바라는 '신나는 분위기'와 화자의 '지금 신난다'를 같은 기쁨으로 저장하지 않는다.
    text = re.sub(r"신나는(?=\s*(?:곳|장소|여행|체험|활동|분위기|경험|음악))", "활기찬", text)
    text = re.sub(r"기쁜\s*(?:일|소식)[은이도 ]*(?:아니|아냐)", "", text)
    text = re.sub(r"스트레스[를도 ]*(?:많이\s*)?받았으니(?=.{0,24}(?:놀|즐기|쉬|쉴|활동))", "", text)
    change = mood_change(text)
    if change:
        # 기분이 나아진 정도를 '기쁨' 점수로 바꾸지 않는다. 이전 사건과 이미 한 행동만
        # 해석용 사본에서 걷어 내고, 이어서 새로 희망한 산책이나 다른 필수 조건은 남긴다.
        cut = change["end"]
        past = text[:cut]
        if change["activity_span"]:
            # '산책하고 기분이 나아졌어 카페에 가고 싶어'처럼 문장부호가 없어도
            # 결과 바로 앞에서 확인한 행동 하나만 뺀다. 다른 절의 '산책'은 남긴다.
            start, end = change["activity_span"]
            past = past[:start] + " " + past[end:]
        if change["stress"] and change["status"] in {"better", "worse"}:
            past = PAST_STRESS.sub(" ", past)
        if change.get("relief"):
            past = re.sub(r"우울했(?:었)?|한결\s*가벼워", "", past)
            text = text[:cut] + re.sub(r"(?:엄청|많이|아주)?\s*(?:신나|들떠|기뻐)\s*(?:있는)?\s*(?:상태|건|것)?(?:은|는|이)?\s*아니", "", text[cut:])
        if change["status"] != "better":
            past = past.replace("좋아졌", "나아졌")
        text = past + text[cut:]
    text = TASTE.sub(lambda m: m[0][:-2]+"담백",text)
    text = NOT_BURNOUT.sub("",text)
    # 부정 어미를 혼자 남겨 앞 활동까지 거절한 것으로 읽지 않도록 같은 감정 구간만 걷어 낸다.
    denied = denied_report(text)
    if denied:
        text = DENIED.sub(lambda m: " " if m[1] == denied else m[0], text)
    text = REPORT_TO_ME.sub("",text)
    text = REPORTED.sub("",text)
    # '좋을 줄 알았다' 같은 기대와 끝난 사건을 현재 감정으로 넘기지 않는다.
    if SHIFT.search(text) or RESOLVED.search(text):
        text = re.sub(r"(?:걱정|불안|긴장)(?:이|은|도)?\s*(?=풀려|풀렸|해소됐)", "", text)
        text = re.sub(r"(?:걱정(?:이\s*많)?|슬펐|우울|속상|기뻤|화났|피곤|신났|불안|짜증|설렜|긴장)"
                      r"(?:했|났|았|었|했었)?(?:는데|지만|다가|더니)"
                      r"(?=[ ,.]*(?:오늘|지금|이제|이젠|요즘|막상|현재|해결|풀려|풀렸))", "", text)
    # 반려동물의 감정만 걸러 내고 뒤에서 본인이 말한 감정과 활동은 그대로 남긴다.
    text = re.sub(r"((?:반려견|강아지|반려묘|고양이)(?:가|이|는|은)(?:(?!내가|제가|저는|나는|전 |난 )[^,.!?\n]){0,18}?)"
                  r"(?:신나(?!게)|신났|기뻐|들떠)", r"\1", text)
    return text

# 068은 대중교통 전체를 묶어 추정한다. 지하철만 이용하거나 버스 환승을 빼라는
# 요청을 교통 선호로 넘기면 실제 구간이 반대일 수 있으므로 별도 확인이 필요하다.
MODE = r"(?:대중\s*교통|버스(?!킹)|지하철|택시|자전거)"
PROHIBITED = re.compile(
    rf"({MODE})(?:로|를|는|은|만|도|을|에|에서)?\s*(?:(?:갈아타는|환승하는|이용하는|타는)\s*(?:구간|것|일정|코스)?[은는을를]?\s*)?"
    r"(?:말고|없이|이용하지\s*않|안\s*이용|넣지\s*마|빼\s*주|빼\s*줘|금지|타지\s*않|피해|제외|싫어|안\s*(?:타|탈|가|돼)|못\s*타)"
)
RESTRICTED = re.compile(rf"{MODE}만\s*(?:탈|타|이용|가능|쓸|써|으로|고집|다닐)|(?:only\s+(?:by\s+)?(?:subway|bus)|no\s+bus(?:es)?\b)",re.I)


def limited_transport(text):
    return bool(PROHIBITED.search(text) or RESTRICTED.search(text))


def travel_input(text):
    """원래 희망을 추가하지 않고 기기·공연과 교통수단을 구분하는 073 분석용 사본."""
    # 버스킹은 거리 공연을 말한다. 장소명과 전송 문장·길이 검사는 원래 입력을 유지한다.
    value = mood_scope(text).replace("버스킹","공연")
    # 동음이의어의 일부를 상태로 흘리지 않는다. 과거 감정은 지워도 같은 절의 제약은 남긴다.
    value = re.sub(r"((?:간|맛|양념|국물)[이가은는 ]{0,3})심심",r"\1담백",value)
    value = re.sub(r"들떠(?=요|서|있|[ .!]|$)","설레",value)
    value = re.sub(r"(?:어제|어젯밤|지난주|아까)[^.!?\n]{0,38}(?=[.!?\n ]*(?:오늘|지금|이제))",
                   lambda m: re.sub(r"긴장|설레|피곤|우울|걱정|화났|불안|짜증","",m[0]),value)
    if "방전" in value:
        value = re.sub(r"[^,.!?\n]+",lambda m: m[0].replace("방전","전력") if
                       re.search(r"시동|(?:^|\s)차(?:가|는|량)|자동차|차량|오토바이",m[0]) else m[0],value)
    # 거절된 교통수단을 선호로 보내지 않는다. 회피는 별도 확인 표시로 남는다.
    # '전시를 보고, 카페에서 쉬고 싶어'의 마지막 희망형은 앞 활동에도 걸린다.
    # 관람 취소·타인·과거는 제외하고 015가 읽는 사본만 보완한다.
    if re.search(r"(?:가고|쉬고|걷고|먹고|하고)\s*싶(?:어|네|습니다|다)", value) and not re.search(
            r"않|싫|취소|말고|아니|봤|어제|친구|대신|싶었|안\s*보", re.sub(r"많이\s*걷지\s*않고","",value)):
        value = re.sub(r"(전시(?:회)?|미술관)(?:을|를)?\s*보고(?=[,\s]+[^.!?]{0,48}(?:카페|식사|산책|휴식|쉬고))",r"\1 보고 싶어. ",value)
    return PROHIBITED.sub(" ",value).strip()


# [수업 기반] 01_basic.py 56~79행의 집합. [PnJ 적용] 사용자가 말한 범위만 태그로 전달한다.
# 입장·좌석·환승은 검증에 필요한 자료가 다르다. 한 항목의 철회는 나머지를 지우지 않는다.
CHECKS = {
    "자막 확인": r"자막(?:이|은|을|도|만|있는)?\s*(?:꼭|반드시|영화)?\s*(?:필요|필수|있어야|되는|있는|여야|만)|(?:꼭|반드시)\s*자막|자막이?\s*있는.{0,10}(?:만|해야|필요)|(?:need|require|must have)\s+(?:english\s+)?(?:subtitles|captions)",
    "앞줄 제외": r"(?:맨\s*)?앞\s*(?:줄|자리|열)(?:은|을|만|이|에|에는|엔)*\s*(?:절대\s*)?(?:피|빼|제외|싫|말고|아니|안|앉지|않)|(?:avoid|no|except|not in)\s+(?:the )?front row",
    "앞줄 필수": r"앞\s*(?:줄|자리|열)(?:에|이|이어야|만)?\s*(?:앉아야|필수|필요)",
    "환승 제한": r"환승.{0,8}(?:한|두|세|[0-9]+)\s*(?:번|회)\s*(?:까지만?|이하|이내|미만|만|넘지)|환승.{0,6}(?:없는|없어야|없이|금지)|(?:at most|no more than|only)\s*(?:one|two|\d+)\s*(?:transfers?|changes?)",
    "보행 상한": r"(?:도보|보행|걷는|걸어서).{0,12}\d+\s*(?:m|미터|km|킬로|분|보).{0,5}(?:이내|이하|미만|까지만|넘|제한)|(?:많이|오래)\s*(?:걸으면\s*안|못\s*걸)|(?:cannot|can't) walk far",
    "보행 최소": r"(?:많이|오래)\s*걷지\s*않|(?:걷는|도보|보행).{0,8}(?:최소|줄|적게|짧)|(?:less|minimal|little) walking",
}
RELEASE = {"자막 확인":"자막", "앞줄 제외":"앞줄|앞자리|앞열", "앞줄 필수":"앞줄|앞자리|앞열",
           "환승 제한":"환승", "보행 상한":"도보|보행|걷는 거리", "보행 최소":"도보|보행|걷는 거리"}
PENDING = frozenset(CHECKS) - {"보행 최소"}


# 제한 수치와 당사자는 확인 안내용으로만 유지한다. 허용된 호칭과 수치 밖의 원문은 저장하지 않는다.
OWNERS = ("본인","이모","어머니","엄마","아버지","아빠","조카","친구","동생","언니","할머니","할아버지","동행")
LIMITS = {f"환승 {n}회 이하" for n in range(10)}
DETAILS = LIMITS | {f"{label}/{person}" for label in PENDING for person in OWNERS}


def update_detail(tags, label, clause):
    if label == "환승 제한":
        tags.difference_update(LIMITS)
        limit = re.search(r"환승.{0,6}?([한두세0-9])\s*(?:회|번)\s*(까지|이하|이내|미만|만)",clause)
        if limit:
            value = int(limit[1].translate(str.maketrans("한두세","123"))) - int(limit[2]=="미만")
            if value >= 0:
                tags.add(f"환승 {value}회 이하")
        return
    target = re.search(r"(?:^|\s)("+"|".join(OWNERS)+r"|나|저|전|난)(?:은|는|께서|가|도|이|\s)",clause)
    if target and label in PENDING:
        name = target[1] if target[1] in OWNERS else "본인"
        tags.add(f"{label}/{name}")


def constraints(text, prior=()):
    """명확한 조건만 인식한다. 단순 언급과 의문, 명시적 해제를 구분한다."""
    tags = set(prior)
    for clause in re.split(r"[.,!?\n]|(?<!까)지만|(?<=고)\s+(?=저는|전 |나는|난 )", text):
        for label, pattern in CHECKS.items():
            key = RELEASE[label]
            if re.search(rf"(?:{key})(?:\s*(?:제한|거리|제외|필수|조건))*[은는이가을를도 ]*(?:취소|철회|상관없|필요\s*없|필수.{0,3}아니|없어도|안\s*필요)",clause):
                if not re.search(r"취소하지|철회하지",clause):
                    tags.discard(label)
            elif re.search(pattern,clause,re.I):
                tags.add(label)
                update_detail(tags,label,clause)
    for tag in tags & DETAILS:
        if (tag.split("/")[0] if "/" in tag else "환승 제한") not in tags:
            tags.discard(tag)
    return tags


def pending_message(tags):
    """누락된 시설·교통 근거를 동시에 알리고, 가능하다고 약속하지 않는다."""
    labels = {"접근 확인":"출입 동선", "동반 좌석 확인":"휠체어 옆 동반 좌석", "이동수단 확인":"구간별 이동수단과 환승",
              "환승 제한":"환승 횟수 제한", "자막 확인":"자막 제공", "앞줄 제외":"앞줄 제외", "앞줄 필수":"앞줄 좌석", "보행 상한":"보행 한도"}
    labels["환승 제한"] = next(iter(sorted(set(tags) & LIMITS)),labels["환승 제한"])
    for tag in labels:
        names = sorted(v.split("/")[1] for v in tags if v.startswith(tag+"/"))
        if names:
            labels[tag] = "·".join(names)+" "+labels[tag]
    needs = " · ".join(label for tag,label in labels.items() if tag in tags)
    return needs + " 조건을 모두 확인할 자료가 부족해요. 확인 전에는 조건에 맞는 코스로 확정하지 않을게요."

