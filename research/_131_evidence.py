"""현재·이전 사용자 말 → 원문 위치와 역할을 보존하는 연구용 기록. 서비스 상태로 변환하지 않는다.
06/03 한국어 영화 리뷰 셀 4의 전처리, 08/02 조건 분기 94~108행, 117의 절별 관찰을 참고했다.
"""
import re
from backend._117_daily_context import describe, ACTIVITY
from backend import _102_context_rules as scope

# [추가 개념] 문자열 정규화로 인용 위치가 틀어지지 않도록 먼저 원문의 반열린 구간을 잡는다.
# 모르는 사건도 버리지 않는다. 인용문 안의 화자나 시점은 추가 근거 없이 확정하지 않는다.
CLAUSE = re.compile(r'[^.!?。;\n]+?(?=[.!?。;\n]|$|(?:\s+|,\s*)(?:저는|저도|제가|나는|나도|내가|지금은|오늘은|(?:but )?I\b))', re.I)
PERSON = re.compile(r'(?:^|\s)(친구|동료|아이|아빠|아버지|엄마|어머니|동생|누나|형|언니|손님|배우자|동행|부모님)(?:이|은|가|는|께서|도|에게|을|를)')
FOR = re.compile(r'(\w+?)(?:을|를)\s*위해|(\w+?)(?:에게|한테)\s*필요|\bfor my (\w+)',re.I)
IF = re.compile(r'다면|으면|라면|경우|(?:오|되|가)면|\b(?:if|unless)\b',re.I)
TURN = re.compile(r'아까|방금|먼저|그거|거기|그대로|추가|취소|대신|말고|이어|유지|정정|\b(?:also|instead|keep|cancel|that|it)\b',re.I)
NEG = re.compile(r'싫|않|말고|빼|거절|없이|안\s|못\s|취소|\b(?:not|never|without|avoid|no)\b|n.t\b',re.I)
KEYS=("emotions","past_emotions","wanted_moods","wishes","avoided","required","preferences",
      "conditional","changes","others","events","unknown","inferred","travel")


def verify(source, span):
    """별도 추출기가 제안한 구간도 발화 번호·위치·원문이 모두 같아야 통과한다. 의미 검증은 따로 한다."""
    i, a, b = span["turn"],span["start"],span["end"]
    return (all(type(n) is int for n in (i,a,b)) and 0 <= i < len(source)
            and 0 <= a < b <= len(source[i]) and source[i][a:b] == span["quote"])


def fragments(utterance):
    for m in CLAUSE.finditer(utterance):
        full=m.group()
        a=m.start()+len(full)-len(full.lstrip(" ,"))
        b=m.end()-len(full)+len(full.rstrip(" ,"))
        if a<b:
            yield a,b,utterance[a:b]


def observe(turn,a,b,quote):
    """발화자는 사용자다. 언급된 인물·조건 대상·감정 주인은 서로 다를 수 있으므로 후보로 분리한다."""
    view=describe(quote)
    target=FOR.search(quote)
    person=PERSON.search(quote)
    quoted=any(c in quote for c in '“”"‘’') or scope.REPORTED.search(quote)
    actor=person[1] if person else "other" if view["others"] else "self" if scope.SELF.search(quote.lower()) else None
    when="past" if scope.PAST.search(quote.lower()) or view["past_emotions"] else (
        "future" if scope.FUTURE.search(quote.lower()) or view["wanted_moods"] else None)
    unresolved=list(view["unknown"])
    if quoted:
        unresolved.append("인용·전언 범위")
    if actor and actor!="self" and view["emotions"]:
        unresolved.append("감정 귀속")
    # 원문은 명시 증거, 아래 필드들은 검토할 가설이다. 과거의 희망과 인용문은 새 현재 희망으로 승격하지 않는다.
    hypotheses={k:view[k] for k in KEYS if view[k] and k!="unknown"}
    if target:
        hypotheses["applies_to"]=next(g for g in target.groups() if g)
    if actor:
        hypotheses["holder"]=actor
    if when:
        hypotheses["when"]=when
    if IF.search(quote) and not re.search(r"면\s*좋겠",quote):
        hypotheses["if"]=True
    if re.search(r"(?:기분|마음|몸|상태).{0,10}(?:나아|나았|나은|좋아졌|가벼워졌)",quote):
        hypotheses["state_change"]="improved"
    if NEG.search(quote):
        hypotheses["negative_scope"]=True
    return dict(turn=turn,start=a,end=b,quote=quote,speaker="user",possible=hypotheses,unresolved=unresolved)


def link(turns):
    """표현된 조작에 한해서만 이전 자기 희망을 갱신한다. 감정 변화, 타인 발화만으로 일정을 지우지 않는다."""
    active,changes=[],[]
    missing_object=[]
    for i,text in enumerate(turns):
        local=describe(text)
        if local["others"] and not local["wishes"]:
            continue
        if local["conditional"] or scope.REPORTED.search(text) or scope.META_NEG.search(text):
            continue
        if i and NEG.search(text) and not local["avoided"] and not local["wishes"]:
            # 한 사람의 앞 요청과 같은 동사가 반복될 때만 생략 대상을 후보로 둔다.
            prior=describe(turns[i-1])
            alternatives=[w for other in prior["others"] for w in other["wishes"]]
            shared=set(re.findall(r"([가-힣]{2,})고\s*싶",turns[i-1])) & set(re.findall(r"([가-힣]{2,})고\s*싶",text))
            if shared and len(alternatives)==1 and scope.SELF.search(text):
                missing_object.append(dict(turn=i,possible_avoid=alternatives[0],source=i-1,confirm=True))
        for action in local["changes"]:
            key=action["from_value"]
            if key in active:
                active.remove(key)
                changes.append(dict(turn=i,op="withdraw",activity=key))
        for key in local["avoided"]:
            if key in active and re.search("대신|말고|instead",text,re.I):
                active.remove(key)
                changes.append(dict(turn=i,op="replace",activity=key))
        optional=[v for v in local["preferences"] if v in ACTIVITY and re.search(r"도\s|추가|같이|also",text)]
        for key in local["wishes"]+optional:
            if key not in active:
                active.append(key)
                changes.append(dict(turn=i,op="add_optional" if key in optional else "add",activity=key))
    return {"possible_retained":active,"changes":changes,"needs_check":missing_object}


def build(text, history=()):
    """출처를 잃는 잘라내기를 하지 않는다. 선택한 연구 문장들의 이전 발화만 현재 호출에서 쓴다."""
    source=[*history,text]
    spans=[observe(i,a,b,s) for i,value in enumerate(source) for a,b,s in fragments(value)]
    if not all(verify(source,x) for x in spans):
        raise ValueError("발화 구간 불일치")
    return {"spans":spans, "current":len(history), "continuity":link(source) if history else {}}


def hints(frame):
    """모델에는 중복 원문을 줄이고 줄 번호와 주의점을 보낸다. 검증하지 않은 추론을 사실로 고정하지 않는다."""
    lines=[]
    for part in frame["spans"]:
        evidence=part["possible"]
        labels=[f"{k}={v}" for k,v in evidence.items() if k in ("holder","when","applies_to","state_change")]
        if part["unresolved"]:
            labels.append("unclear")
        if evidence.get("negative_scope"):
            labels.append("negation")
        if evidence.get("if"):
            labels.append("conditional")
        lines.append(f'{part["turn"]}.{part["start"]}-{part["end"]} {part["quote"]} [{" ".join(labels)}]')
    if frame["continuity"]:
        lines.append(str(frame["continuity"]))
    return "\n".join(lines)
