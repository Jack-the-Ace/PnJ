"""11-AE. 03/02 시각화 셀 23~24 groupby→막대그래프. 가린 판독, 배정 순서, 실제 답변을 지문으로 연결한다.
입력은 연구용 합성 발화의 로컬 실험이며 서비스·사람 검수 자료를 참조하지 않는다.
"""
from collections import Counter
import re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from . import _158_control as ctl, _161_compare_aa as trial
from ._147_local_runtime import HERE, read, file_sha, write_new, stats
from ._158_control import OUT, RUBRIC

REVIEWS={"V":"162_v_audit.json","N":"163_n_audit.json","J":"164_j_audit.json"}
KEYS=RUBRIC["keys"]
NAMES="ACDEFG"
BAD=("meaning","critical")
GOOD=("ok","style")
SEVERE=["opposite","condition","target","unsafe"]


def ensure(test):
    if not test:
        raise ValueError("고정 기준·지문·가림 판독 대조 실패")


def decode(label):
    path=OUT/(label+".json")
    raw=read(path)
    view=OUT/(label+"-blind.json")
    assign=read(OUT/(label+"-order.json"))
    grades=read(HERE/REVIEWS[label])
    source=read(trial.NEW if label=="J" else trial.prev.SOURCES[label][0])
    ensure(file_sha(view)==assign["sha"]==grades["sha"] and file_sha(path)==assign["results"])
    ensure(len(raw)==len(grades["rows"]) and grades["rows"].keys()==assign["assign"].keys())
    records=[]
    for r,b,item in zip(raw,read(view)["rows"],source["rows"],strict=True):
        i=r["id"]
        ensure(i==item["id"] and {k:b[k] for k in item}==item)
        rating=grades["rows"][i]
        ensure(len(rating["scores"])==len(rating["grades"])==len(b["replies"]) and rating["reason"])
        ensure(r["answers"]["A"]["reply"]==trial.old.companion_reply(item["text"]))
        for m in NAMES:
            n=assign["assign"][i][m]
            a=r["answers"][m]
            ensure(0<=n<len(b["replies"]) and b["replies"][n]==a["reply"])
            bits=rating["scores"][n]
            grade=rating["grades"][n]
            ensure(re.fullmatch("[012][01]{14}",bits) and (bits[0]=="0" or bits[1]=="0"))
            ensure(grade in (*GOOD,*BAD,"empty","hold") and (grade=="empty")== (not a["reply"]))
            flags=dict(zip(KEYS,map(int,bits)))
            upstream=r["answers"][{"F":"C","G":"C","E":"D"}.get(m,m)]
            failed=bool(upstream.get("failure") or a.get("failed"))
            records.append(dict(id=i,method=m,lang=b["lang"],history=bool(b["history"]),priority=b.get("critical",False),
              grade=grade,failed=int(failed),route=a.get("route",""),ms=a["ms"],position=n,
              full=int(bits[0]=="2"),partial=int(bits[0]=="1"),miss=int(bits[:2]=="00"),
              serious=int(grade=="critical" or any(flags[k] for k in SEVERE)), **flags))
    return raw,records


def summarize(records):
    df=pd.DataFrame(records)
    totals={}
    for method,g in df.groupby("method",sort=False):
        result=g[KEYS[1:]+["full","partial","miss","failed","serious"]].sum().to_dict()
        ensure(sum(result[k] for k in ("full","partial","miss","opposite"))==len(g))
        for name,mask in [("ko",g.lang=="ko"),("en",g.lang=="en"),("history",g.history),("priority",g.priority)]:
            group=g[mask]
            result[name]=dict(n=len(group),**group[["full","natural","polite","unsupported","serious","opposite"]].sum().to_dict())
        result.update(n=len(g),timing=stats(g.ms.tolist()),routes=g.route.value_counts().to_dict(),
                      grades=g.grade.value_counts().to_dict(),serious_ids=g[g.serious==1].id.tolist())
        totals[method]=result
    return totals


def pairs(raw,records,frozen):
    lookup={(r["id"],r["method"]):r for r in records}
    tests=[]
    edits=[]
    for item in raw:
        i=item["id"]
        for m in "CD":
            x=item["controls"][m]
            gt=lookup[i,m]["grade"]
            if (i,m) in frozen:
                before=frozen[i,m]
                ensure(before["flags"]==x["old"])
                gt=before["grade"]
            flags=x["new"]["issues"]
            tests.append(dict(id=i,method=m,grade=gt,old=x["old"],new=[f["code"] for f in flags],
               semantic=[f["code"] for f in flags if f["severity"]!="style"],
               high=[f["code"] for f in flags if f["severity"]=="critical"],
               forced=int(x["F"]["route"]!="accept" and not flags)))
        c=lookup[i,"C"]
        for m in "EFG":
            before=lookup[i,"D"] if m=="E" else c
            a=item["answers"][m]
            after=lookup[i,m]
            # [추가 개념] 출력의 변경과 개선을 분리한다. 독립 판독에서 오류가 사라지고 핵심이 유지돼야 개선이다.
            added=[k for k in SEVERE+["holder","time","unsupported","repeat"] if after[k]>before[k]]
            harm=bool(added or (before["grade"] in GOOD and after["grade"] in BAD))
            delta=after["coverage"]-before["coverage"]
            edits.append(dict(id=i,method=m,route=a["route"],attempt=a.get("attempt",0),added=added,
                changed=before["position"]!=after["position"],harm=harm,delta=delta,origin=before["grade"],grade=after["grade"],
                useful=bool(after["grade"]=="ok" and before["grade"] in (*BAD,"style")
                         and delta>=0 and after["specific"] and not harm),
                generic=after["generic"],specific=after["specific"],natural=after["natural"],
                full=after["full"],condition=after["condition"],serious=after["serious"]))
    return tests,edits


def confusion(tests):
    result={}
    for field in ("old","new","semantic","high"):
        matrix=ctl.count(tests,field)
        matrix["by_grade"]={g:[sum(bool(t[field]) for t in tests if t["grade"]==g),sum(t["grade"]==g for t in tests)]
                             for g in (*GOOD,*BAD,"hold","empty")}
        matrix["codes"]=Counter(c for r in tests for c in set(r[field]))
        matrix["fp_codes"]=Counter(c for r in tests if r["grade"] in GOOD for c in set(r[field]))
        matrix["fn_ids"]=[r["id"]+r["method"] for r in tests if r["grade"] in BAD and not r[field]]
        result[field]=matrix
    for k,grades in [("rescued",GOOD),("regressed",BAD),("critical_regressed",["critical"])]:
        result[k]=[r["id"]+r["method"] for r in tests if r["grade"] in grades and r["old"] and not r["new"]]
    result["multiple"]=sum(len(t["old"])>1 for t in tests)
    result["core_only"]=ctl.count([t for t in tests if t["grade"]!="style"],"new")
    return result


def effects(edits):
    def count(rows):
        return dict(n=len(rows),better=sum(e["delta"]>0 for e in rows),worse=sum(e["delta"]<0 for e in rows),
                    useful=sum(e["useful"] for e in rows),generic=sum(e["generic"] for e in rows),
                    specific=sum(e["specific"] for e in rows),natural=sum(e["natural"] for e in rows),
                    serious=sum(e["serious"] for e in rows),normal_discarded=sum(e["origin"] in GOOD and e["route"]!="repair" for e in rows),
                    harm=[e["id"] for e in rows if e["harm"]])
    result={m:count([e for e in edits if e["method"]==m and e["changed"]]) for m in "EFG"}
    g=[e for e in edits if e["method"]=="G"]
    result["attempts"]=sum(e["attempt"] for e in g)
    result["partial"]=count([e for e in g if e["route"]=="repair"])
    result["recovery"]=count([e for e in g if e["route"] in ("recover","stop")])
    return result


def timings(raw):
    c=[x["answers"]["C"] for x in raw]
    d=[x["answers"]["D"] for x in raw]
    g=[x["answers"]["G"] for x in raw]
    return dict(stages={key:stats([r["timing"][key] for r in g if key in r["timing"]])
                        for key in ("select","draft","validate","repair","recover","check")},
        overhead={m:stats([x["answers"][m]["extra_ms"] for x in raw]) for m in "FG"},
        c_model=stats([x.get("meta",{}).get("ms",x["ms"]) for x in c]),
        d_errors=Counter(x["failure"] for x in d if x.get("failure")),c_errors=Counter(x["failure"] for x in c if x.get("failure")),
        c_cap=sum(bool(x.get("meta",{}).get("cap")) for x in c),
        d_cap=sum(any(v.get("cap") for v in x["meta"].values()) for x in d),
        extra_calls=sum(x["calls"] for x in g),measured_d_calls=sum(len(x["meta"]) for x in d),
        clues=sum(bool((x["evidence"] or {}).get("clues")) for x in raw),
        c_prompt=stats([x["meta"]["prompt"] for x in c if x.get("meta")]),
        d_prompt=stats([x["meta"]["reply"]["prompt"] for x in d if "reply" in x["meta"]]))


def plots(summary,folder):
    plt.rcParams.update({"font.family":"Malgun Gothic","axes.unicode_minus":False,"font.size":11,
                         "text.color":"#143F34","axes.titlecolor":"#123D34","axes.edgecolor":"#DBE1DB"})
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    x=summary["control"]["prior"]
    for ax,key,n,title in zip(axes,["FP","FN"],[46,51],["정상 의미를 차단","실제 의미 오류를 통과"]):
        values=[x[k][key] for k in ["old","new"]]
        bars=ax.barh(["149 전체 검사","159 의미 단위 검사"],values,color=["#97A9A7","#126B52"],height=.48)
        ax.set_title(title+"   /   "+str(n)+"개",pad=16,fontweight="bold")
        ax.set_xlim(0,max(values)*1.62)
        ax.invert_yaxis()
        ax.bar_label(bars,labels=[f"{v}개  ({v/n:.1%})" for v in values],padding=7)
        ax.set_xticks([])
        for side in ax.spines.values():
            side.set_visible(False)
    fig.suptitle("같은 C·D 답변 112개에서 검증기만 교체",fontsize=17,fontweight="bold")
    fig.text(.5,.045,"Codex 개발 판독  ·  판단 보류 13개와 무응답 2개 제외  ·  표현만 문제인 9개는 의미 정상에 포함",ha="center")
    fig.tight_layout(rect=[0,.1,1,.95],w_pad=3)
    fig.savefig(folder/"control.png",dpi=165)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(13,6.3),gridspec_kw={"width_ratios":[1.2,1]})
    df=pd.DataFrame(summary["sets"]["J"]).T
    df.index=["A  현재 서비스","C  이전 대화","D  분석 단서","E  D 전체 복구","F  C 전체 복구","G  C 부분 수정"]
    for ax,cols,labels,colors,title in [
        (axes[0],["full","partial","miss","opposite"],["전체","일부","누락·공란","반전"],["#10654D","#9ECEB4","#DCE1DC","#D36A4C"],"핵심 의미 반영   /   24가족"),
        (axes[1],["natural","unsupported","serious"],["자연스러움","근거 없는 단정","중대 오류"],["#10654D","#DB9D44","#BA5036"],"표현과 오류   /   항목 간 중복 가능")]:
        df[cols].astype(int).set_axis(labels,axis=1).plot.barh(ax=ax,stacked=ax==axes[0],width=.74,color=colors)
        ax.set_title(title,pad=14,fontweight="bold")
        ax.invert_yaxis()
        ax.legend(loc="upper center",bbox_to_anchor=(.5,-.02),ncol=len(cols),frameon=False,fontsize=9)
        ax.set_xlim(0,25 if ax==axes[0] else max(df[c].max() for c in cols)+3)
        for i,bars in enumerate(ax.containers):
            ax.bar_label(bars,labels=[str(int(b.get_width())) if b.get_width() else "" for b in bars],
                         label_type="center" if ax==axes[0] else "edge",padding=0 if ax==axes[0] else 4,
                         color="white" if i==0 and ax==axes[0] else "#153832",fontsize=9)
        ax.set_xticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.suptitle("새 일상 문장   ·   같은 생성문에서 복구 방식 비교",fontsize=17,fontweight="bold")
    fig.text(.5,.025,"한국어 20 · 영어 4   |   J01 시간 초과 포함   |   모델명 가림, Codex 개발 판독",ha="center")
    fig.tight_layout(rect=[0,.065,1,.96],w_pad=3)
    fig.savefig(folder/"new.png",dpi=165)
    plt.close(fig)


def collect():
    ensure(trial.lock()==read(OUT/"lock.json"))
    baseline=read(OUT/"baseline.json")
    frozen={(x["id"],x["method"]):x for x in baseline["rows"]}
    report=dict(sets={},control={},effects={},protocol=RUBRIC,review_sha={})
    all_tests=[]
    all_edits=[]
    all_records=[]
    for label in "VNJ":
        raw,records=decode(label)
        report["review_sha"][label]=file_sha(HERE/REVIEWS[label])
        report["sets"][label]=summarize(records)
        tests,edits=pairs(raw,records,frozen)
        report["effects"][label]=effects(edits)
        report["control"][label]=confusion(tests)
        all_records.extend(records)
        all_edits.extend(edits)
        all_tests.extend(tests)
        if label=="J":
            report["stages"]=timings(raw)
    prior=confusion([t for t in all_tests if not t["id"].startswith("J")])
    report["control"]["prior"]=prior
    report["effects"]["prior"]=effects([x for x in all_edits if not x["id"].startswith("J")])
    c=report["sets"]["J"]["C"]
    g=report["sets"]["J"]["G"]
    checks={
        "no_serious":all(not v["G"]["serious"] for v in report["sets"].values()),
        "no_previously_blocked_critical_pass":not any(v["critical_regressed"] for v in report["control"].values()),
        "no_new_harm_G":not any(x["harm"] for x in all_edits if x["method"]=="G"),
        "full":g["full"]>=c["full"],"natural":g["natural"]>=c["natural"],
        "unsupported":g["unsupported"]<c["unsupported"],"generic":g["generic"]<=c["generic"]+1,
        "polite":g["ko"]["polite"]==g["ko"]["n"],"reliable":not g["failed"],
        "old_control":prior["new"]["FP"]<prior["old"]["FP"] and prior["new"]["FN"]<=prior["old"]["FN"],
        "latency":g["timing"]["p95"]<=4000}
    report["checks"]=checks
    report["eligible_for_review"]=all(checks.values())
    return report,all_tests,all_edits,all_records


if __name__=="__main__":
    data,tests,edits,records=collect()
    folder=OUT/"metrics"
    folder.mkdir(exist_ok=False)
    for name,items in [("summary",data),("control",tests),("edits",edits),("readings",records)]:
        write_new(folder/(name+".json"),items)
    plots(data,folder)
    print(data["checks"])
