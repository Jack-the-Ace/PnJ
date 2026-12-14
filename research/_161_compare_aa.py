"""11-AD. 07/01 Ollama 16~32행, 08/02 94~119행, 06/07 BERT 셀 2처럼 입력을 구분한다.
합성 문장만 받아 C 한 번, D 두 단계로 호출하고 같은 원문을 F/G에 넣는다. 출력은 연구 폴더 전용이다.
"""
from time import perf_counter
from pathlib import Path
import random
from . import _147_local_runtime as rt, _148_turn_evidence as scope, _149_reply_gate as old
from . import _150_compare_context as prev, _158_control as ctl, _159_meaning as sem, _160_local_repair as local
from ._147_local_runtime import read, write_new, file_sha, HERE
from ._158_control import OUT

NEW=HERE/"157_dialogues.json"


def lock():
    if file_sha(NEW)!="1247ac2cae2c0013c7420897d60c9be88502e74446fc46264a39099dcc5f247c":
        raise ValueError("신규 평가 자료 변경")
    if read(OUT/"baseline.json")["criteria"]!=ctl.RUBRIC or prev.protocol()!=read(ctl.PRIOR/"lock.json"):
        raise ValueError("판정 기준 변경")
    files=[Path(p.__file__) for p in (ctl,sem,local)]+[Path(__file__),NEW,OUT/"baseline.json"]
    return dict(criteria=ctl.RUBRIC,previous=prev.protocol(),files={p.name:file_sha(p) for p in files})


def generate(r,port,graph):
    text,h=r["text"],r["history"]
    a=prev.measure(text,old.companion_reply)
    c=prev.single(port,r,h)
    start=perf_counter()
    g=graph.invoke(dict(text=text,history=h))
    duration=1000*(perf_counter()-start)
    meter=g.get("meter",{})
    d=dict(reply=g.get("raw",""),ms=sum(t["ms"] for t in meter.values()) if not g.get("failure") else duration,meta=meter)
    if g.get("failure"):
        d["failure"]=g["failure"]
    e=dict(reply=g["answer"],ms=duration,route=g["route"],flags=g["flags"])
    return dict(id=r["id"],answers=dict(A=a,C=c,D=d,E=e),evidence=g.get("evidence"),skipped=g.get("skipped",[]))


def compare(r,item,graphs):
    """[추가 개념] 생성 결과를 공유한다. F/G 시간은 C 실측+각 경로의 별도 처리 실측으로 합산한다."""
    text,h=r["text"],r["history"]
    answers={k:item["answers"][k] for k in "ACDE"}
    controls={}
    for m in "CD":
        a=answers[m]
        raw=a["reply"]
        evidence=item.get("evidence") if m=="D" else None
        flags=old.blockers(text,h,raw,evidence) if raw else [a.get("failure","empty")]
        cap=a.get("meta",{}).get("reply" if m=="D" else "_",a.get("meta",{})).get("cap")
        if cap:
            flags.append("limit")
        controls[m]=dict(old=flags,new=sem.diagnose(text,h,raw,evidence))
        for mode,graph in graphs.items():
            start=perf_counter()
            # 길이 한도에 닿은 미완성 답변은 본문 진단을 기록하더라도 화면에는 전달하지 않는다.
            g=graph.invoke(dict(text=text,history=h,original=raw if not cap else ""))
            elapsed=(perf_counter()-start)*1000
            result={k:g[k] for k in ["route","attempt","timing","edits","recheck","failed","recovery","calls"] if k in g}
            result.update(reply=g["answer"],extra_ms=elapsed,ms=a["ms"]+elapsed)
            controls[m][mode]=result
            if m=="C":
                answers[mode]=result
    return dict(id=r["id"],answers=answers,controls=controls,evidence=item.get("evidence"),skipped=item.get("skipped"))


def save(label,pairs,graphs):
    rows=[]
    order={}
    blind=[]
    for r,item in pairs:
        row=compare(r,item,graphs)
        rows.append(row)
        texts=list(dict.fromkeys(x["reply"] for x in row["answers"].values()))
        random.SystemRandom().shuffle(texts)
        order[r["id"]]={k:texts.index(v["reply"]) for k,v in row["answers"].items()}
        blind.append(dict(**r,replies=texts))
        if len(rows)%8==0:
            print(label,len(rows),flush=True)
    raw=OUT/(label+".json")
    view=OUT/(label+"-blind.json")
    write_new(raw,rows)
    write_new(view,dict(guide=read(NEW)["criteria"],rubric=ctl.RUBRIC,rows=blind))
    write_new(OUT/(label+"-order.json"),dict(results=file_sha(raw),assign=order,sha=file_sha(view)))


def run():
    write_new(OUT/"lock.json",lock())
    graphs=dict(F=local.build(False),G=local.build(True))
    for label in "VN":
        save(label,ctl.originals(label),graphs)
    rt.WORK=rt.ROOT/".verification/phase11-aa"
    with rt.isolated() as (port,proc,report):
        print("server",report["version"],flush=True)
        rt.probe(port,proc,report)
        write_new(OUT/"runtime.json",report)
        print("ready",report["cold"],flush=True)
        graph=old.make_graph(lambda msg,schema:rt.chat(port,msg,schema))
        save("J",((r,generate(r,port,graph)) for r in read(NEW)["rows"]),graphs)
        write_new(OUT/"memory.json",rt.memory(port,proc))
    if lock()!=read(OUT/"lock.json"):
        raise ValueError("비교 조건 변경")
    print("verified",flush=True)


if __name__=="__main__":
    run()
