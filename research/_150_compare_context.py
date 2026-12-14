"""11-W~Y. 합성 두 판본만 사전 고정 → 동일한 A~E 생성 → 이름을 가린 평가 묶음.
06/07 BERT 셀 2의 입력 분리, 07/01 Ollama 17~32행, 08/02 조건부 분기 94~119행.
"""
from time import perf_counter, sleep
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import random
from . import _147_local_runtime as rt, _148_turn_evidence as scope, _149_reply_gate as gate
from ._147_local_runtime import OUT, HERE, ROOT, file_sha, read, write_new
from ._130_reply_replay import measure
from ._132_empathy_generate import EXAMPLES

SOURCES={"V":(HERE/"146_dialogues.json","cf3764ff31e4883fe851212f9cbbeb7cb4d5c9b140d342bf229ebb136ac15524"),
         "N":(HERE/"127_scenes.json","859832b97492e5759cff3c5fba050861e3b42d96e7e49d4aa268c7748b01df02")}
KEYS=["coverage","opposite","holder","time","condition","target","unsupported","generic","repeat","natural","polite","misplaced_uncertainty"]
# 관측 뒤 바꾸지 않는 연구용 보류 조건이다. 통과해도 사람 판단 없이 제품을 바꾸지 않는다.
GATE={"critical_reversal_or_condition_or_target_max":0,"unsupported_max":1,"full_min":13,"natural_min":13,
      "polite_ko_min":20,"history_full_min":5,"p95_ms_max":4000,"system_failure_max":0,
      "no_internal_output":True,"regression_serious_max":0}


def protocol():
    for p,sha in SOURCES.values():
        if file_sha(p)!=sha:
            raise ValueError("사전 기준 불일치")
    return dict(gate=GATE,keys=KEYS,files={p.name:file_sha(p) for p in
        [Path(__file__),Path(rt.__file__),Path(scope.__file__),Path(gate.__file__),*[p for p,_ in SOURCES.values()],
         ROOT/"backend/_125_display_guard.py",HERE/"_131_evidence.py"]},
        generation=rt.MODEL_OPTIONS,model=rt.NAME,criteria="146+127. Separate omission and explicit reversal.",
        modes="A current 125; B current; C selected previous; D C+evidence; E same D checked; current-only C=B",
        assignment="shuffle within scene, collapse identical strings, no model shown", max_retries=0)


def single(port,r,history):
    start=perf_counter()
    try:
        packet,_=scope.select(r["text"],history)
        reply,meta=rt.chat(port,scope.reply_prompt(packet))
        return dict(reply=reply,meta=meta,ms=1000*(perf_counter()-start))
    except Exception as error:
        return dict(reply="",failure=type(error).__name__,ms=1000*(perf_counter()-start))


def compare(port,graph,r):
    """A는 현재만, B와 C는 이력만 변경한다. E는 D의 실제 출력에만 검사하므로 재생성 효과가 없다."""
    text,history=r["text"],r["history"]
    a=measure(text,gate.companion_reply)
    b=single(port,r,[])
    c=single(port,r,history) if history else dict(**b,reused=True)
    start=perf_counter()
    g=graph.invoke(dict(text=text,history=history))
    duration=1000*(perf_counter()-start)
    meter=g.get("meter",{})
    d=dict(reply=g.get("raw",""),ms=sum(t["ms"] for t in meter.values()) if meter else duration,
           meta=meter)
    if g.get("failure"):
        d["failure"]=g["failure"]
    e=dict(reply=g["answer"],ms=duration,route=g["route"],flags=g["flags"])
    return dict(id=r["id"],answers=dict(A=a,B=b,C=c,D=d,E=e),evidence=g.get("evidence"),
                skipped=g.get("skipped",[]))


def blind(label,rows,source):
    """모델 이름·내부 근거·시간은 판정자에게 보내지 않는다. 동일 문장은 한 번만 판독한다."""
    mapping,views={},[]
    for r,item in zip(rows,source["rows"],strict=True):
        assert r["id"]==item["id"]
        texts=list(dict.fromkeys(x["reply"] for x in r["answers"].values()))
        random.SystemRandom().shuffle(texts)
        mapping[r["id"]]={k:texts.index(x["reply"]) for k,x in r["answers"].items()}
        views.append(dict(**item,replies=texts))
    tmp=OUT/(label+"-blind.json")
    write_new(tmp,dict(guide=read(SOURCES["V"][0])["criteria"],keys=KEYS,rows=views))
    write_new(OUT/(label+"-order.json"),dict(assign=mapping,sha=file_sha(tmp),
              results=file_sha(OUT/(label+".json"))))


def long_test(port):
    """합성 32턴에서 잘라낸 인덱스와 측정 토큰을 비교한다. 현재 실제 회원 정보를 받지 않는다."""
    history=["계단은 꼭 피해야 해요.","술 없이 다닐래요."]+[f"{i}번째로 떠올린 풍경은 강가였어요." for i in range(1,28)]
    history+=["지난번 말한 공연은 취소해요.","이번에는 전시가 좋아요.","같이 가는 동생이 있어요."]
    state=dict(required=["계단 없는 이동"],avoided=["음주"],active=["전시"],withdrawn=["공연"],
               dates=["2030-04-15"],duration=["당일"],candidate_names=["공개 후보 A"])
    text="전시는 그대로 두고 근처에서 쉬고 싶어요."
    packet,drop=scope.select(text,history)
    selected,_=scope.select(text,history,state=state)
    full={**packet,"prior":{str(i):s for i,s in enumerate(history)}}
    trials={}
    for label,p in [("full",full),("selected",packet),("selected_state",selected)]:
        trials[label]=[]
        for _ in range(3):
            reply,meta=rt.chat(port,scope.reply_prompt(p))
            trials[label].append(dict(reply=reply,**meta))
    return dict(removed=drop,kept=sorted(map(int,selected["prior"])),state=state,tests=trials)


def run(port,proc):
    if read(OUT/"lock.json")!=protocol():
        raise ValueError("실행 조건 불일치")
    graph=gate.make_graph(lambda msg,schema:rt.chat(port,msg,schema))
    write_new(OUT/"graph.json",dict(mermaid=graph.get_graph().draw_mermaid()))
    for label,(path,sha) in SOURCES.items():
        source=read(path)
        rows=[]
        for i,item in enumerate(source["rows"],1):
            r=dict(id=item["id"],text=item["text"],history=item["history"])
            rows.append(compare(port,graph,r))
            if i%6==0:
                print(label,i,"done",flush=True)
        write_new(OUT/(label+".json"),rows)
        blind(label,rows,source)
    write_new(OUT/"cases.json",[compare(port,graph,dict(id=f"X{i}",history=[a] if a else [],text=b)) for i,(a,b) in enumerate(EXAMPLES,1)])
    write_new(OUT/"length.json",long_test(port))
    write_new(OUT/"memory.json",rt.memory(port,proc))
    # 이미 대기 중인 모델에 여러 실제 요청을 보낸다. 취소는 화면 기록만 폐기하며 GPU 선점 해제를 약속하지 않는다.
    latest=gate.Latest()
    def submit(n,t):
        value=single(port,dict(text=t),[])
        return dict(number=n,published=latest.publish(n,value["reply"]),ms=value["ms"],ok="failure" not in value)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first=latest.begin()
        future=pool.submit(submit,first,EXAMPLES[0][1])
        sleep(.01)
        second=latest.begin()
        fresh=submit(second,EXAMPLES[1][1])
        old=future.result()
        last=latest.begin()
        cancelled=pool.submit(submit,last,EXAMPLES[2][1])
        latest.cancel(last)
        write_new(OUT/"delivery.json",dict(old=old,new=fresh,cancelled=cancelled.result()))
    print("comparison complete",flush=True)


if __name__=="__main__":
    # 완전한 파일 하나만 실행기가 읽도록 같은 디렉터리에서 마지막에 이름을 바꾼다.
    tmp=OUT/"protocol.pending"
    write_new(tmp,protocol())
    if (OUT/"lock.json").exists():
        raise FileExistsError("기준 보존")
    tmp.rename(OUT/"lock.json")
