"""11-AC. 현재 발화·선별 이력과 C의 답변을 받아 F(전체 복구)와 G(부분 편집)를 비교한다.
08/02 조건 분기 94~119행과 08/03 반복 129~140행을 따른다. 외부 실행 도구를 주지 않는다.
"""
import re
from threading import Lock
from time import perf_counter
from typing import TypedDict
from http.client import HTTPException
from langgraph.graph import StateGraph, START, END
from . import _148_turn_evidence as scope, _149_reply_gate as old, _159_meaning as sem


class Review(TypedDict,total=False):
    text:str
    history:list
    packet:dict
    skipped:list
    original:str
    answer:str
    route:str
    detail:dict
    recheck:list
    edits:list
    failed:str
    attempt:int
    timing:dict
    recovery:str
    calls:int


class Requests:
    """[추가 개념] 같은 탭에서 진행 중인 전송 번호만 잠근다. 결과 취소와 GPU 중단을 구분한다."""
    def __init__(self):
        self.latest=old.Latest()
        self.lock=Lock()
        self.pending={}

    def start(self,nonce):
        with self.lock:
            if nonce in self.pending:
                return None
            self.pending[nonce]=self.latest.begin()
            return self.pending[nonce]

    def finish(self,nonce,number,value=None):
        with self.lock:
            if self.pending.get(nonce)!=number or number is None:
                return False
            del self.pending[nonce]
            if value is None:
                self.latest.cancel(number)
                return False
            return self.latest.publish(number,value)


def echo_constraints(text,history,keys):
    """누가 무엇을 피하거나 꼭 필요로 하는지가 원문에서 분명한 경우에만 짧은 확인문을 만든다."""
    _,facts=sem.evidence(history,text)
    lines=[]
    if not sem.has("[가-힣]",text):
        return ""
    for (label,owner),f in facts.items():
        if label not in keys or f["conditional"] or label in {"시간","알레르기","식품","주류시설"}:
            continue
        who="말씀하신 분" if owner=="self" else owner+"님"
        if f["status"]=="avoid":
            lines.append(f"{who}은 ‘{label}’ 부분을 피하고 싶으시군요.")
        elif f["status"]=="released":
            lines.append(f"‘{label}’ 조건은 더 이상 필요하지 않으시군요.")
        elif f["status"]=="cancel":
            lines.append(f"‘{label}’ 일정은 이번에 빼고 싶으시군요.")
        elif f["hard"]:
            lines.append(f"{who}에게는 ‘{label}’ 조건이 꼭 필요하군요.")
    return " ".join(dict.fromkeys(lines))


def finish_clause(s):
    # 연결 어미를 제거한 결과만으로 새 사실을 만들지 않는다. 완결된 짧은 절만 남긴다.
    return re.sub(r"이고$","이에요.",s.strip().rstrip(",;"))


def partial(text,history,detail,answer):
    """[변경 이유] 한 문장에도 서로 다른 조건이 들어간다. 의존하는 뒷절은 앞절과 함께 보류한다."""
    errors=detail["issues"]
    if any(not z["repairable"] for z in errors):
        return "",[]
    edits=[]
    lines=[]
    repaired=set()
    affected={z["index"] for z in errors}
    lost_prior=False
    for i in sorted({u["index"] for u in detail["units"]}):
        group=[u for u in detail["units"] if u["index"]==i]
        original=answer[group[0]["begin"]:group[-1]["end"]]
        if lost_prior and sem.has(r"^(?:그래서|그러니|그럼|그곳|그분|그러면|그런|덕분에|따라서|그렇게|그걸|therefore|so |then |that |it |they |this )",original):
            edits.append(dict(action="dependent",index=i))
            continue
        if i not in affected:
            lines.append(original)
            continue
        kept=[]
        for u in group:
            reasons=[z for z in errors if z["begin"]==u["begin"]]
            raw=u["raw"]
            if not reasons:
                if not kept and u!=group[0] and not sem.has(r"저는|전 |나는|제가|본인은|[가-힣]+(?:은|는|께서)\s",raw):
                    continue
                kept.append(raw)
                continue
            codes={z["code"] for z in reasons}
            if codes=={"register"}:
                changed=re.sub(r"(습니다|입니다|합니다|드립니다|됩니다|해요|죠)(?=[.?!…]+$)",
                    lambda m:{"입니다":"이에요","합니다":"해요","드립니다":"드려요","됩니다":"돼요","죠":"지요"}.get(m[0],m[0]),raw)
                if changed!=raw:
                    kept.append(changed)
                    edits.append(dict(action="tone",index=i))
                    continue
            if codes=={"repeat"} and not any(raw in p for p in lines+kept):
                dedup=old.REPEATED.sub(r"\1",raw)
                if dedup!=raw:
                    kept.append(dedup)
                    edits.append(dict(action="deduplicate",index=i))
                    continue
            repaired.update(z["topic"] for z in reasons if z["topic"] and z["severity"]=="critical")
            edits.append(dict(action="remove",index=i,span=[u["begin"],u["end"]]))
            lost_prior=True
        if kept:
            segment=finish_clause(" ".join(kept))
            if re.search(r"(?:요|니다|죠)[.!?…]*$|[a-z][.!?]$",segment,re.I):
                lines.append(segment)
    repair=echo_constraints(text,history,repaired)
    if repair:
        edits.append(dict(action="source",topics=sorted(repaired)))
        lines.append(repair)
    return " ".join(dict.fromkeys(lines)),edits


def recover(s):
    """같은 복구 함수를 F와 G에 쓴다. 125의 확장 해석을 그대로 내보내지 않는다."""
    text=s["text"]
    ko=sem.has("[가-힣]",text)
    codes={z["code"] for z in s.get("detail",{}).get("issues",[])}
    src=" ".join([*s["history"],text])
    if s.get("failed") or codes & {"private","empty","length"}:
        return ("지금 답변을 마치지 못했어요. 앞서 주신 조건은 그대로 둘게요." if ko else
                "I couldn't finish the reply. I'll leave the existing conditions unchanged."),"unavailable"
    if "assurance" in codes:
        return ("이용 가능 여부는 시설에 직접 확인해야 해요." if ko else
                "The venue would need to confirm those requirements."),"verify"
    if not ko and codes & {"if_to_fact","scope","polarity"}:
        # 부정의 목적어 전체를 보존할 수 있는 한 가지 조건절만 되짚고 원래 주어를 확인한다.
        condition=re.search(r"\bas long as I (?:don't|do not) have to ([^.!?;,\n]{2,100})[.!]?$",text,re.I)
        if condition and not sem.has(" and | but | you | they ",condition[1]):
            return f"That works for you as long as you don't have to {condition[1]}.","constraint"
    keys={z["topic"] for z in s["detail"]["issues"] if z["code"] in ("force","target","polarity","reactivated")}
    facts=echo_constraints(text,s["history"],keys)
    if facts:
        return facts,"constraint"
    if "target" in codes and not sem.PERSON.search(sem.normal(src)):
        return ("그 조건이 누구에게 필요한지 알려 주시겠어요?" if ko else "Who needs that condition?"),"clarify"
    if not s["history"] and not codes & {"scope","polarity","target","reactivated","emotion_owner","emotion_time"}:
        candidate=old.companion_reply(text)
        if not sem.has("뜻을 정확히|sure I understood",candidate):
            return candidate,"125"
    return hold(ko),"hold"


def hold(ko):
    return ("제가 정확히 짚지 못한 부분은 일단 남겨 둘게요." if ko else
            "I'll leave the parts I'm uncertain about open for now.")


def preserved(s):
    """수정 전 제대로 언급한 조건이 삭제되면 수정 성공으로 세지 않는다. 상태를 갱신하는 함수가 아니다."""
    _,source=sem.evidence(s["history"],s["text"])
    _,before=sem.evidence([],s["original"])
    _,after=sem.evidence([],s["answer"])
    return all(k in after for k,f in source.items() if (f["hard"] or f["status"]!="active")
               and k in before and before[k]["status"]==f["status"])


def build(allow_repair,ask=None):
    """select → draft → validate → accept/repair/recover → check. 수정 1회, 재생성 0회."""
    def timed(name,fn):
        def node(s):
            start=perf_counter()
            try:
                change=fn(s)
            except (ValueError,KeyError,IndexError,TypeError,OSError,RuntimeError,HTTPException) as e:
                change={"failed":type(e).__name__,"answer":"","calls":int(name=="draft" and ask is not None)}
            change["timing"]={**s.get("timing",{}),name:(perf_counter()-start)*1000}
            return change
        return node

    def select(s):
        if (not isinstance(s.get("history"),(tuple,list)) or not isinstance(s.get("text"),str)
                or any(not isinstance(t,str) for t in s["history"])) :
            return dict(text="",history=[],failed="invalid_input",calls=0)
        if len(s["history"])>32 or any(len(t)>1000 for t in [s["text"],*s["history"]]):
            return dict(text="",history=[],failed="turn_limit",calls=0)
        packet,skipped=scope.select(s["text"],s["history"])
        if any(sem.LEAK.search(v) for v in [s["text"],*s["history"]]):
            raise ValueError("sensitive")
        return dict(packet=packet,skipped=skipped,attempt=0,calls=0)

    def draft(s):
        if ask is None:
            raw=s.get("original","")
        else:
            raw,meta=ask(scope.reply_prompt(s["packet"]))
            if meta["cap"]:
                raise ValueError("cap")
        if not isinstance(raw,str) or not raw.strip():
            raise ValueError("empty")
        return dict(original=raw,calls=int(ask is not None))

    def validate(s):
        return dict(detail=sem.diagnose(s["text"],s["history"],s["original"]))

    def route_check(s):
        if s.get("failed"):
            return "recover"
        errors=s["detail"]["issues"]
        if not errors:
            return "accept"
        return "repair" if allow_repair and not s["attempt"] and all(x["repairable"] for x in errors) else "recover"

    def edit(s):
        text,edits=partial(s["text"],s["history"],s["detail"],s["original"])
        return dict(answer=text,edits=edits,attempt=1,route="repair")

    def restore(s):
        answer,reason=recover(s)
        return dict(answer=answer,recovery=reason,route="recover")

    def check(s):
        flags=sem.diagnose(s["text"],s["history"],s["answer"])["issues"]
        if s["route"]=="repair" and not preserved(s):
            flags.append(dict(code="lost_condition"))
        return dict(recheck=[*s.get("recheck",[]),dict(route=s["route"],flags=flags)])

    def route_final(s):
        if s.get("recheck") and not s["recheck"][-1]["flags"] and s.get("answer"):
            return "end"
        if s.get("route")=="repair" and not s.get("failed"):
            return "recover"
        return "stop"

    def stop(s):
        msg=hold(sem.has("[가-힣]",s["text"]))
        flags=sem.diagnose(s["text"],s["history"],msg)["issues"]
        return dict(answer="" if flags else msg,route="stop",
                    recheck=[*s.get("recheck",[]),dict(route="stop",flags=flags)])

    flow=StateGraph(Review)
    for name,fn in [("select",select),("draft",draft),("validate",validate),("repair",edit),
                    ("recover",restore),("check",check)]:
        flow.add_node(name,timed(name,fn))
    flow.add_node("accept",lambda s:dict(answer=s["original"],route="accept"))
    flow.add_node("stop",stop)
    flow.add_edge(START,"select")
    for a,b in [("select","draft"),("draft","validate"),("repair","check")]:
        flow.add_conditional_edges(a,lambda s:"error" if s.get("failed") else "ok",{"ok":b,"error":"recover"})
    flow.add_conditional_edges("validate",route_check,{"recover":"recover","accept":"accept","repair":"repair"})
    flow.add_edge("recover","check")
    flow.add_conditional_edges("check",route_final,{"end":END,"recover":"recover","stop":"stop"})
    flow.add_edge("accept",END)
    flow.add_edge("stop",END)
    return flow.compile()
