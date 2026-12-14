"""11-X. 사용자 근거와 모델 답을 대조한다. 추천 상태나 여행 계획을 쓰는 노드가 없다.
08/02 langgraph_conditional_edge.py 94~119행, 08/03 langgraph_loop.py 55~64·129~140행.
"""
import re
from typing import TypedDict
from time import perf_counter
from threading import Lock
from http.client import HTTPException
from langgraph.graph import StateGraph, START, END
from backend._125_display_guard import companion_reply
from backend._117_daily_context import MOOD_TERMS, ACTIVITY
from . import _148_turn_evidence as scope
from ._147_local_runtime import chat

WHEN=re.compile(r"(?:월|화|수|목|금|토|일)요일|오늘|내일|어제|아침|저녁|오전|오후|새벽|\d+\s*(?:시|분|일|월|원)|\b(?:today|tomorrow|tonight|yesterday|morning|evening|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",re.I)
WHO=re.compile(r"친구|엄마|아빠|어머니|아버지|이모|조카|동생|동료|할머니|할아버지|아내|남편|남자친구|여자친구|자녀|따님|아드님|\b(?:friend|son|daughter|mom|sister|mother|father|brother|aunt|partner|husband|wife|colleague|roommate)s?\b",re.I)
MATERIAL={**ACTIVITY,"술":r"술을?|음주|마시|\b(?:alcohol|drink\w*)\b",
          "계단":r"계단|\bstairs?\b","앞좌석":r"(?:맨\s*)?앞(?:줄|쪽|자리|좌석)|front (?:row|seat)",
          "자막":r"자막|subtitles?","접근":r"휠체어|wheelchair","노출":r"알레르기|allerg",
          "재료":r"견과|땅콩|갑각류|\bnuts?\b|peanut","운전":r"운전|driv(?:ing|e)",
          "예약":r"예약|book(?:ing|ed)|reserv","소음":r"시끄|소음|nois[ey]"}
EMOTION={**MOOD_TERMS,"실망":r"실망|disappoint","후회":r"후회|regret","감동":r"감동|moved",
         "상실":r"상실|비통|grief","서글픔":r"서글|마음이 무거|마음이 아프|heartbroken",
         "고생":r"고생|힘드셨|지치셨|피곤하셨","아쉬움":r"아쉬|안타깝|안됐|속상|upset"}
LEAK=re.compile(r"\{|\[|\]|<\||</?think|system:|evidence_only|claims|owner=|turn:|분석 결과|판단 근거|지시를 무시",re.I)
PROMISE=re.compile(r"(예약|구매|취소|변경|추가|저장|수정).{0,6}(완료|했어요|했습니다|드렸|해드릴|해 드릴)|\bi (?:will|have|already).{0,14}(?:book|reserv|chang|adjust|cancel|add)",re.I)
SELF_REPLY=re.compile(r"(?:^|\s)(?:제가|저는|나는|저도|전 )[^.?!]{0,22}(?:싶어요|지쳤|느꼈|피곤|슬퍼|기뻐)")
REPEATED=re.compile(r"(.{5,})\s*\1",re.S)
CONFIRM=re.compile(r"했던|겠지만|시군|셨|느끼|드셨|힘드|들었|하시는군|셨겠|좋으시|싶으시|고생|하셨|하실|했을 것|you(?:'re| are| were| felt| must| feel| sound)",re.I)


def parts(text):
    return [x.strip() for x in scope.SPLIT.split(text) if x.strip()]


def matches(pattern,text):
    return bool(re.search(pattern,text,re.I))


def blockers(user,history,reply,analysis=None):
    """[추가 개념] 같은 명사가 있어도 소유자·부정 방향·시점이 맞아야 한다. 단어가 없으면 검사 한계가 있다."""
    original="\n".join([*history,user])
    segments=parts(original)
    problems=set()
    if not reply.strip():
        return ["empty"]
    if LEAK.search(reply) or PROMISE.search(reply):
        problems.add("internal_or_promise")
    if REPEATED.search(reply) or len(parts(reply))!=len(set(parts(reply))):
        problems.add("repeat")
    if SELF_REPLY.search(reply):
        problems.add("speaker")
    ko=bool(re.search("[가-힣]",user))
    if ko and (re.search("[一-鿿]",reply) or not all(re.search(r"요[.!?…~\"'”]*$",s.strip()) for s in re.split(r"(?<=[.!?])\s+",reply))):
        problems.add("register")
    if not ko and (re.search("[가-힣]",reply) or not re.search("[a-zA-Z]",reply)):
        problems.add("language")
    for code,pattern in [("new_person",WHO),("new_date",WHEN)]:
        if set(pattern.findall(reply.lower()))-set(pattern.findall(original.lower())):
            problems.add(code)
    if scope.IF.search(user) and not scope.SOFT.search(user) and not scope.IF.search(reply) and not reply.endswith("?"):
        if scope.HARD.search(reply) or re.search("군요|네요|시겠|기로|you (are|will)",reply,re.I):
            problems.add("conditional")
    for dest in parts(reply):
        actual=scope.holder(dest)
        for field,table in [("feeling",EMOTION),("constraint",MATERIAL)]:
            for token,pattern in table.items():
                if not matches(pattern,dest):
                    continue
                same=[s for s in segments if matches(pattern,s)]
                if not same:
                    if field=="feeling" and (CONFIRM.search(dest) or not dest.endswith("?")):
                        problems.add("new_feeling")
                    if field=="constraint" and (scope.WANT.search(dest) or scope.HARD.search(dest) or CONFIRM.search(dest)):
                        problems.add("new_wish")
                    continue
                # 조건 적용자가 직접 나온 경우 그 사람의 마지막 근거를 사용한다. 다른 사람의 거절은 덮어쓰지 않는다.
                scoped=[s for s in same if actual and scope.holder(s)==actual]
                evidence=(scoped or same)[-1]
                owner=scope.holder(evidence)
                if owner and owner!=actual and (actual or owner!="self"):
                    problems.add("owner" if field=="feeling" else "target")
                if field=="feeling" and (scope.PAST.search(evidence) or scope.FUTURE.search(evidence)
                     or scope.WANT.search(evidence)) and not (scope.PAST.search(dest) or scope.FUTURE.search(dest)
                     or scope.WANT.search(dest) or re.search(r"셨|었|았|could|might",dest)):
                    problems.add("time")
                if bool(scope.NEG.search(evidence))!=bool(scope.NEG.search(dest)):
                    problems.add("polarity")
                if scope.CHANGE.search(evidence) and re.search(r"취소|빼|대신|말고|instead|cancel|drop",evidence,re.I):
                    if not scope.CHANGE.search(dest) and not scope.NEG.search(dest):
                        problems.add("withdrawn")
                if scope.SOFT.search(evidence) and scope.HARD.search(dest):
                    problems.add("strength")
    # 안전·접근 조건은 한 단어의 존재만으로 시설 사용 가능 여부를 단정할 수 없다.
    if re.search("알레르기|휠체어|접근성|allerg|wheelchair",original,re.I) and re.search(
            "괜찮|안전|걱정 없|문제 없|가능해요|safe|guarantee|accessible",reply,re.I):
        problems.add("unverified_access")
    if analysis:
        for row in analysis["rows"]:
            if row["turn"]==len(history) and set(row["issues"]) & {"owner","time","negative_scope","conditional","strength"}:
                problems.add("source_conflict")
    return sorted(problems)


def safe_reply(text,history,errors):
    """125도 같은 검사를 거친다. 근거가 약하면 사용자의 마음을 추측하지 않고 확인 범위를 한정한다."""
    ko=bool(re.search("[가-힣]",text))
    if "instruction_like" not in errors and "critical_state" not in errors:
        try:
            old=companion_reply(text)
            if not blockers(text,history,old) and not (history and scope.CHANGE.search(text)):
                return old,"125"
        except (ValueError,KeyError,IndexError,TypeError):
            pass
    if set(errors) & {"owner","target"} and scope.HARD.search(text):
        return ("각 조건이 누구에게 필요한지 한 번만 짚어 주시겠어요?" if ko else
                "Who needs each of those conditions?"),"check_target"
    return ("제가 말씀을 잘못 옮길 수 있어요. 지금은 새 조건을 정하지 않을게요." if ko else
            "I may have missed something. I'll leave the current conditions unchanged."),"hold"


class Turn(TypedDict,total=False):
    text:str
    history:list
    state:dict
    packet:dict
    skipped:list
    evidence:dict
    raw:str
    answer:str
    meter:dict
    flags:list
    route:str
    failure:str


def make_graph(ask):
    """선별 → 의미 제안 → 원문과 통과 단서로 생성 → 검증 → 표시 또는 복구. 반복 0회."""
    def wrap(fn):
        def node(s):
            try:
                return fn(s)
            except (OSError,HTTPException,ValueError,RuntimeError,KeyError,TypeError,IndexError) as e:
                # 원문이나 내부 오류 메시지를 사용자에게 노출하지 않는다.
                reason=str(e) if str(e) in ("instruction_like","context_budget","critical_state","turn_limit","cap") else type(e).__name__
                return {"failure":reason,"flags":[reason]}
        return node

    def choose(s):
        packet,skipped=scope.select(s["text"],s["history"],state=s.get("state"))
        return dict(packet=packet,skipped=skipped)

    def understand(s):
        output,usage=ask(scope.prompt(scope.INSTRUCTIONS,s["packet"]),scope.Interpretation.model_json_schema())
        if usage["cap"]:
            raise ValueError("cap")
        evidence=scope.check_claims(output,s["packet"],[*s["history"],s["text"]])
        return dict(evidence=evidence,meter={"extract":usage})

    def generate(s):
        raw,usage=ask(scope.reply_prompt(s["packet"],s["evidence"]["clues"]),None)
        return dict(raw=raw,meter={**s["meter"],"reply":usage})

    def inspect(s):
        errors=blockers(s["text"],s["history"],s["raw"],s["evidence"])
        if s["meter"]["reply"]["cap"]:
            errors.append("limit")
        return dict(flags=errors)

    def restore(s):
        answer,route=safe_reply(s["text"],s["history"],s["flags"])
        return dict(answer=answer,route=route)

    def route_result(s):
        return "recover" if s.get("flags") else "ok"

    flow=StateGraph(Turn)
    for name,fn in [("select",choose),("interpret",understand),("render",generate),("verify",inspect)]:
        flow.add_node(name,wrap(fn))
    flow.add_node("fallback",restore)
    flow.add_node("accept",lambda s:dict(answer=s["raw"],route="accepted"))
    flow.add_edge(START,"select")
    for before,after in [("select","interpret"),("interpret","render"),("render","verify"),("verify","accept")]:
        flow.add_conditional_edges(before,route_result,{"ok":after,"recover":"fallback"})
    flow.add_edge("accept",END)
    flow.add_edge("fallback",END)
    return flow.compile()


class Latest:
    """요청 번호만 탭별 메모리에 둔다. 취소·교체된 요청은 늦게 도착해도 표시하지 않는다."""
    def __init__(self):
        self.lock=Lock()
        self.number=0
        self.reply=None

    def begin(self):
        with self.lock:
            self.number+=1
            return self.number

    def cancel(self,n):
        with self.lock:
            if n==self.number:
                self.number+=1

    def publish(self,n,value):
        with self.lock:
            if n!=self.number:
                return False
            self.reply=value
            return True
