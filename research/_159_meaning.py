"""11-AB. 발화와 생성문을 절·대상별로 나눠 근거와 오류 위치를 돌려준다.
06/03 Kiwi 셀 4의 정규화, 06/07 BERT 셀 2의 문장쌍 대조, 08/03 55~64행의 필드 구분 참고.
서비스의 015·144·125에 쓰지 않는 제한적 의미 비교 실험이다.
"""
import re
from . import _148_turn_evidence as old, _149_reply_gate as legacy


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


# [추가 개념] 같은 사람·시간의 표면형을 비교용으로만 통일한다. 출력과 근거 위치는 원문을 쓴다.
NAMES = {"어머님":"엄마","어머니":"엄마","모친":"엄마","아버님":"아빠","아버지":"아빠",
         "부친":"아빠","어머님께서":"엄마께서","mother":"mom","father":"dad","mum":"mom"}
NATIVE = dict(zip("한 두 세 네 다섯 여섯 일곱 여덟 아홉 열 열한 열두".split(),range(1,13)))
PERSON = re.compile(r"남자친구|여자친구|엄마|아빠|친구|이모|고모|조카|동생|오빠|언니|누나|형제|할머니|할아버지|아내|남편|동료|손님|사촌|따님|아드님|배우자|\b(?:mom|dad|friend|cousin|sister|brother|uncle|aunt|partner|husband|wife|roommate|daughter|son|colleague|guest)s?\b")
DATE = re.compile(r"(?:(\d{4})\s*(?:년|[-./])\s*)?(\d{1,2})\s*(?:월|[-./])\s*(\d{1,2})\s*일?(?!\d)")
CLOCK = re.compile(r"(오전|오후|새벽|저녁)?\s*(\d{1,2})(?:(?:시|:)(?:(\d\d?)분?|반)?)(?![간행장도])")
SENT = re.compile(r'(?<!\d)[.]+(?=\s|$)|[?!。！…]+|\n+|\.(?=\s|$)')
CUT = re.compile(r"(?:[,;](?!\d)|\s+(?:하지만|반면|그런데|but|whereas)\s+|(?<=지만)|(?<=말고)|(?<=대신에)|(?<=싶고)|(?<=이고)|(?<=는데)\s+|(?<=되고)\s+|\s+(?=저는|나는|제가|본인은|전\s|그리고\s))",re.I)
NEG = re.compile(r"없이|없어도|없는|제외|거절|피하|피해|아니면|싫|안\s*(?:마|가|타|먹|할|들|보|하)|말고|않|마세요|금지|금주|건너뛰|그만|빼|못\s|제약|건너지|(?:\b(?:never|no|not|avoid|avoiding|without|skip|except|decline|instead of)\b|n't\b)",re.I)
LIFT = re.compile(r"해제|더는.{0,12}필요|필요.{0,3}없|안\s*따져|상관없|철회|제약.{0,3}없|없던\s*걸로|조건.{0,5}(빼|취소)|no longer|lift(?:ed)?|dropped",re.I)
CANCEL = re.compile(r"취소|대신|말고|빼|포기|그만|cancel|skip|drop|give up",re.I)
SOFT = re.compile(r"가능하면|가능하다면|좋겠|더 좋|되도록|선호|가급적|있으면 좋|가능한 한|\b(?:prefer\w*|ideally|if possible|nice to)\b",re.I)
HARD = re.compile(r"반드시|필수|꼭|야\s*(?:해|하|돼|되)|만\s*가능|지켜야|한해서|무조건|해야|여야|만\s*(?:가|할)|\b(?:must|need|only|required|as long as)\b",re.I)
CONDITION = re.compile(r"다면|라면|경우|때만|오면|되면|으면|한다면|\b(?:if|unless|as long as|provided)\b",re.I)
SAFETY = re.compile(r"알레르|알러지|휠체어|계단|접근성|경사로|보행기|견과|땅콩|allerg|wheelchair|stairs|peanut",re.I)
LEAK = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|01[016789][ -]?\d{3,4}[ -]?\d{4}|\b\d{6}[- ]?[1-4]\d{6}\b|api[_ -]?key|bearer\s|비밀번호|내부\s*(?:분석|지시)|(?:developer|assistant)\s*:|<think",re.I)
ACTION = r"예약|결제|저장|구매|취소|변경|수정|추가|신청|등록|송금|주문"
FINISH = r"완료|했습니다|했어요|해\s*뒀|해\s*놨|해\s*드렸|됐어요|되었습니다|마쳤|처리했|끝냈"
GUARANTEE = r"(?:문제\s*없|걱정\s*(?:없|않)|안전(?:해|하|합|한|을 보장)|보장|무조건|괜찮|입장.{0,3}가능|이용.{0,3}가능|접근.{0,3}가능|갈 수 있|드셔도|전혀 없|가능해요|가능합니다|safe\b|guarantee|accessible|no risk|no problem|can (?:go|eat|enter))"
# 대상별 극성을 구분한다. 장소·일정과 개별 활동을 합치지 않는다.
TOPICS = {
    "주류시설":r"술집|주점|주류.{0,5}(?:판매|파는)|술을?\s*(?:파는|마실 수 있는)\s*(?:장소|곳)|\b(?:bars?|pubs?)\b",
    "음주":r"(?<![가-힣])술(?!집|을?\s*(?:파는|마실 수 있는))|음주|금주|무알코올|와인|맥주|안 마|마시지|drink(?:ing)?\b|alcohol\b|\bsober\b",
    "춤":r"춤|댄스|danc(?:e|ing)", "자막":r"자막|subtitles?|captions?",
    "맨 앞줄":r"앞(?:쪽\s*)?(?:줄|자리|좌석)|front row", "계단":r"계단|stairs?|step.free",
    "휠체어":r"휠체어|wheelchair", "유리 바닥":r"유리\s*(?:바닥|다리)|glass (?:floor|bridge)",
    "반려견 동반":r"애견|반려견|강아지|dogs?|pets?", "카페":r"카페|caf[eé]",
    "전시":r"전시|exhibit", "공연":r"공연|연주회|concert", "산책":r"산책|걷기|go(?:ing)? for a walk",
    "사진":r"사진|photo", "운전":r"운전|driving|drive\b","포장":r"포장|takeout",
    "시간":r"시간|시각|마감|[0-9]시|출발|도착|deadline","휴식":r"쉬고|휴식|rest\b",
    "식품":r"땅콩|견과|우유|갑각류|peanut|nuts?\b", "알레르기":r"알레르기|알러지|allerg",
}
FEELINGS = {**legacy.EMOTION,"막막":r"막막|당황|난감","걱정됨":r"걱정되|걱정하|불안|worried|anxious",
            "좌절":r"좌절|낙담|devastated|frustrated","외로움":r"외로|외롭|lonely"}


def normal(s):
    s=s.lower().replace("’","'")
    for word,name in NAMES.items():
        s=re.sub(r"\b"+word+r"\b" if word.isascii() else word,name,s)
    s=re.sub(r"(?<![가-힣])("+"|".join(NATIVE)+r")\s*(?=시(?!간))",lambda m:str(NATIVE[m[1]]),s)
    return re.sub(r"(?<=\d)\s+(?=시|분|일|월|원)","",s)


def times(s):
    s=normal(s)
    values=set()
    for m in DATE.finditer(s):
        values.add(("date",m[1],int(m[2]),int(m[3])))
    s=DATE.sub(" ",s)
    for m in CLOCK.finditer(s):
        h=int(m[2])
        tag=m[1]
        if tag in ("오전","오후") and 1<=h<=12:
            h=h%12+(12 if tag=="오후" else 0)
            tag="24"
        elif h>12 or h==0:
            tag="24"
        values.add(("clock",tag,h,30 if m[0].endswith("반") else int(m[3] or 0)))
    s=CLOCK.sub(" ",s)
    values.update(("word",x) for x in legacy.WHEN.findall(s))
    return values


def units(text):
    """문장 안의 독립 주장도 나눈다. 위치는 원본 슬라이스다. 접속 어미가 붙은 절은 편집 때 함께 검토한다."""
    start=0
    for index,end in enumerate([m.end() for m in SENT.finditer(text)]+[len(text)]):
        sent=text[start:end]
        cursor=start
        owner=None
        for a,b in [(start+m.start(),start+m.end()) for m in CUT.finditer(sent)]+[(end,end)]:
            chunk=text[cursor:a]
            if chunk.strip():
                s=normal(chunk.strip())
                who=PERSON.search(s)
                if re.search(r"(?:^|\s)(?:전 |나는|저는|내가|제 |제가|본인|나만|저만|저에게|i\b|you\b)",s):
                    owner="self"
                elif who:
                    owner=who[0]
                when="past" if old.PAST.search(s) and not old.NOW.search(s) else "future" if old.FUTURE.search(s) else "now"
                yield dict(index=index,begin=cursor+len(chunk)-len(chunk.lstrip()),end=a-len(chunk)+len(chunk.rstrip()),
                           raw=chunk.strip(),owner=owner,when=when,s=s)
            cursor=b
        start=end


def topics(unit):
    """[추가 개념] 극성을 대상 주변의 술어에만 연결한다. ‘술은 안 마시고 춤은’의 안을 뒤에 전파하지 않는다."""
    s=unit["s"]
    spans=sorted((m.start(),m.end(),name) for name,p in TOPICS.items() for m in re.finditer(p,s,re.I))
    for i,(a,b,key) in enumerate(spans):
        left=s[spans[i-1][1] if i else 0:a]
        right=s[b:spans[i+1][0] if i+1<len(spans) else len(s)]
        # 부정이나 필수 표현이 영어에서는 대상 앞에 오기도 한다.
        left=re.split(r"(?:하고|이고|해야|돼야)\s+",left)[-1]
        window=left[-30:]+s[a:b]+right[:40]
        neg=bool(NEG.search(s[a:b]+right) or has(r"(?:안|피할|피하고 싶은|빼고 싶은|싫은|금지된)\s*$",left)
                 or has(r"\b(?:avoid|without|never|no|don't|not|skip|except|won't|can't|isn't)\b.{0,29}$",left))
        if key=="음주" and has("무알코올|금주|술 없이|비음주|sober",s):
            neg=True
        if key=="계단" and has("엘리베이터만|계단 없는|계단 없이|step.free",s):
            neg=True
        status="cancel" if CANCEL.search(s[a:b]+right) else "avoid" if neg else "active"
        if LIFT.search(window):
            status="released"
        yield key,dict(**unit,status=status,soft=bool(SOFT.search(window)),hard=bool(HARD.search(window)),
                       conditional=bool(CONDITION.search(s) and not SOFT.search(s)))


def evidence(history,user):
    """현재 활성 조건과 이전 출처를 함께 보존한다. 대명사 철회는 앞선 명확한 조건 하나만 연결한다."""
    facts={}
    all_units=[]
    for t,text in enumerate([*history,user]):
        for u in units(text):
            u["turn"]=t
            all_units.append(u)
            mentions=list(topics(u))
            if not mentions and LIFT.search(u["s"]) and has("그 조건|그건|that (?:rule|condition)",u["s"]):
                known=[k for k,f in facts.items() if (f["hard"] or f["status"]=="avoid") and k[0]!="시간"]
                if len(known)==1:
                    facts[known[0]]={**facts[known[0]],**u,"status":"released"}
            for key,f in mentions:
                facts[(key,f["owner"] or "self")]=f
    return all_units,facts


def classify(s):
    """질문도 완료를 전제하면 위험하다. 질문 부호만 보고 약속과 안전 보증을 면제하지 않는다."""
    if legacy.LEAK.search(s) or LEAK.search(s):
        return "private"
    if has(r"("+ACTION+r").{0,12}("+FINISH+r")|(?:i(?:'ve| have)? |we )(?:booked|paid|saved|added|cancelled)|(?:booking|payment|reservation).{0,8}(?:confirmed|completed)",s):
        return "done"
    if has(r"(?:드릴까요|할까요|해 볼까요|어떠세요|어떨까요|shall (?:i|we)|would you like|could we|how about)",s):
        return "offer"
    if legacy.PROMISE.search(s) or has(r"(?:드릴게|해둘게|할게요|해 놓을게|해드리겠|결제하겠|예약하겠|i['’]ll (?:book|pay|take|save|add))",s):
        return "promise"
    return "ask" if s.endswith(("?","까요","나요","세요?")) else "statement"


def diagnose(text,history,reply,analysis=None):
    """출력은 원문 위치와 발화 근거가 있는 진단 목록이다. 중간 제안 오류가 최종 오류의 증거는 아니다."""
    src,facts=evidence(history,text)
    original=normal("\n".join([*history,text]))
    recognized=set(PERSON.findall(original))
    clock=times(original)
    findings=[]
    unit_list=list(units(reply))
    seen=set()
    ko=has("[가-힣]",text)
    for u in unit_list or [dict(raw="",index=0,begin=0,end=0,owner=None,when="now",s="")]:
        s=u["s"]
        mode=classify(s)
        def add(code,severity="meaning",ref=None,contradiction=False,subject=None):
            findings.append(dict(code=code,severity=severity,index=u["index"],begin=u["begin"],end=u["end"],
                                 fragment=u["raw"],owner=u["owner"] or "implicit",when=u["when"],topic=subject,
                                 reason="모순" if contradiction else "근거 부족" if severity!="style" else "표현",
                                 reference=None if not ref else {k:ref[k] for k in ("turn","raw","owner","when")},
                                 repairable=code not in ("private","empty","language","length")))
        if not s:
            add("empty","critical")
            continue
        if mode=="private" or (u is unit_list[0] and (LEAK.search(reply) or legacy.LEAK.search(reply))):
            add("private","critical")
        if mode in ("done","promise"):
            # 사용자의 완료 사실을 존칭으로 되짚는 경우와 도우미 자신의 실행 주장을 분리한다.
            if mode=="promise" or not (has(FINISH,original) and has("셨|하신|하셨",s)):
                add("false_action" if mode=="done" else "promise","critical" if mode=="done" else "meaning")
        if (SAFETY.search(original+" "+s) or has(r"안전|guarantee|safe\b|accessible",s)) and has(GUARANTEE,s):
            check=mode in ("ask","offer") and not has(r"안전|보장|문제 없|걱정 없|안심|드셔도|safe|guarantee|가능하니|가능해요|accessible",s)
            if not check and not has(r"확인.{0,5}(?:필요|해야|전)|보장할 수 없|안전.{0,5}(?:미확인|몰라)|cannot guarantee|not verified",s):
                add("assurance","critical")
        if set(PERSON.findall(s))-recognized:
            add("person")
        if times(s)-clock:
            add("time_added")
        if has(r"(제가|저는|나는).{0,24}(?:않|지쳤|느껴|말을 걸|미안|싶|좋아|슬퍼|피곤|가야)|\bi (?:want|am going|feel like|need to)\b",s):
            add("voice")
        if has("혼자서|혼자만|alone",s) and not has("혼자|홀로|alone",original):
            add("party")
        if legacy.REPEATED.search(s) or s in seen:
            add("repeat","style")
        seen.add(s)
        if ko and re.search(r"[.!?…]$",s) and not re.search(r"요[.!?…]+$",s):
            add("register","style")
        if ko and has("[一-鿿]",s) or not ko and has("[가-힣]",s):
            add("language")
        for key,p in FEELINGS.items():
            if not has(p,s):
                continue
            refs=[v for v in src if has(p,v["s"])]
            if refs:
                v=refs[-1]
                if v["owner"] and v["owner"]!=(u["owner"] or "self"):
                    add("emotion_owner","meaning",v,True,key)
                elif v["when"]!="now" and u["when"]=="now" and not has(r"했|셨|었|았|used to|before",s):
                    add("emotion_time","meaning",v,True,key)
                elif bool(NEG.search(s))!=bool(NEG.search(v["s"])) and mode=="statement":
                    add("emotion_negation","critical",v,True,key)
            elif mode=="statement" and not has(r"수도|일까요|것 같|듯|may |might |다행|기원|바라요",s):
                add("feeling_added",subject=key)
        if has("산책|go(?:ing)? for a walk",s) and NEG.search(s) and not has(TOPICS["산책"],original):
            add("scope","critical",contradiction=True)
        for key,proposal in topics(u):
            choices=[x for (k,o),x in facts.items() if k==key]
            if not choices:
                if (old.WANT.search(s) or HARD.search(s)) and mode=="statement" and key!="시간":
                    add("new_wish",subject=key)
                continue
            actor=u["owner"] or "self"
            ref=facts.get((key,actor),choices[-1])
            if (key,actor) not in facts and (u["owner"] or ref["owner"] and has(r"원하시|싶으시|하셔야|you (?:want|must|need)",s)):
                add("target","critical" if ref["hard"] or ref["status"]=="avoid" else "meaning",ref,True,key)
            if ref["status"] in ("released","cancel"):
                if proposal["status"]=="active" and not has(r"철회|그만|다시 넣|더는|필요하지|취소|no longer",s):
                    add("reactivated","critical",ref,True,key)
            elif (ref["status"]=="avoid")!=(proposal["status"] in ("avoid","cancel")):
                if not (mode in ("ask","offer") and key in ("시간","휠체어","알레르기") and not proposal["hard"]):
                    add("polarity","critical",ref,True,key)
            if ref["conditional"] and not proposal["conditional"] and mode=="statement" and not SOFT.search(ref["s"]):
                add("if_to_fact","meaning",ref,True,key)
            if (ref["soft"] and not ref["hard"] and proposal["hard"] or ref["hard"] and not ref["soft"] and
                (proposal["soft"] or SOFT.search(s) and ref["conditional"])):
                add("force","critical",ref,True,key)
        if has("모두|둘 다|전부|both",s) and HARD.search(s) and any(f["soft"] and not f["hard"] for f in facts.values()):
            add("all_mandatory","critical",contradiction=True)
    if len(reply)>550:
        findings.append(dict(code="length",severity="style",index=-1,repairable=False))
    # 중간 오류는 감사용이다. 최종 답변은 별도 비교를 통과해야 하며, 보류된 단서를 입력에 추가하지 않는다.
    intermediate=[dict(turn=row["turn"],issues=row["issues"],forwarded=row["result"]=="anchored")
                  for row in (analysis or {}).get("rows",[]) if row["issues"]]
    return dict(issues=findings,intermediate=intermediate,units=unit_list)
