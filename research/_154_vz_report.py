"""11-Y/Z. 03/02 데이터분석 및 시각화 셀 23·24의 groupby와 막대그래프로 AI 판독을 집계한다.
입력은 사전 고정된 두 세트, 가린 판독과 실제 실행 기록이다. 사람 검수 데이터는 읽지 않는다.
"""
from collections import Counter
import re
import pandas as pd
from matplotlib import pyplot as plt
from ._147_local_runtime import OUT, HERE, file_sha, read, write_new, stats
from ._150_compare_context import SOURCES, KEYS, protocol
from ._149_reply_gate import companion_reply, LEAK

READING={"V":"151_new_reading.json","N":"152_regression_reading.json"}


def check(ok):
    if not ok:
        raise ValueError("잠금 지문·배정·판독을 다시 확인하세요.")


def decode(label):
    """[추가 개념] 가린 답변을 같은 원문·같은 순서로 판독했는지 지문과 실제 내용 양쪽으로 대조한다."""
    raw=OUT/(label+".json")
    view=OUT/(label+"-blind.json")
    assign=read(OUT/(label+"-order.json"))
    scores=read(HERE/READING[label])
    check(assign["sha"]==file_sha(view)==scores["sha"] and assign["results"]==file_sha(raw))
    rows=read(view)["rows"]
    ids={x["id"] for x in rows}
    check(len(ids)==len(rows) and ids==scores["rows"].keys()==assign["assign"].keys())
    results=[]
    for source,scene,item in zip(read(SOURCES[label][0])["rows"],rows,read(raw),strict=True):
        i=item["id"]
        check(i==scene["id"] and {k:scene[k] for k in source}==source)
        values=scores["rows"][i]["scores"]
        check(len(values)==len(scene["replies"]) and bool(scores["rows"][i]["reason"]))
        check(item["answers"]["A"]["reply"]==companion_reply(scene["text"]))
        for method in "ABCDE":
            n=assign["assign"][i][method]
            record=item["answers"][method]
            code=values[n]
            check(0<=n<len(values) and scene["replies"][n]==record["reply"])
            check(re.fullmatch("[012][01]{11}",code) and (code[1]=="0" or code[0]=="0"))
            flags=dict(zip(KEYS,map(int,code),strict=True))
            eligible="감정미정" not in source["tags"]
            check(eligible or not flags["misplaced_uncertainty"])
            d=item["answers"]["D"]
            failed=bool(record.get("failure") or (method=="E" and d.get("failure")))
            results.append(dict(id=i,method=method,lang=scene["lang"],history=int(bool(scene["history"])),
               critical=scene.get("critical",False),eligible=eligible,missing=int(code[:2]=="00"),
               full=int(code[0]=="2"),partial=int(code[0]=="1"),failed=int(failed),
               leak=int(bool(LEAK.search(record["reply"]))),reused=int(record.get("reused",False)),
               ms=record["ms"],serious=int(any(flags[x] for x in ["opposite","condition","target"])),
               route=record.get("route",""),blank=int(not record["reply"]),**flags))
    return pd.DataFrame(results)


def summarize(df):
    result={}
    for name,x in df.groupby("method",sort=False):
        v=x[KEYS[1:]+["full","partial","missing","serious","blank","failed","leak","reused"]].sum().to_dict()
        # 1개 상황의 여러 오류는 중복 가능하다. 의미 반전은 0점에서 빼므로 네 범주의 합은 항상 분모다.
        check(sum(v[k] for k in ("full","partial","missing","opposite"))==len(x))
        for field,mask in [("ko",x.lang=="ko"),("en",x.lang=="en"),("history",x.history==1),
                           ("critical",x.critical),("uncertainty_eligible",x.eligible)]:
            sub=x[mask]
            v[field]=dict(n=len(sub),**sub[["full","polite","natural","serious","unsupported","opposite"]].sum().to_dict())
        v["n"]=len(x)
        v["timing"]=stats(x.ms.tolist())
        v["invoked"]=stats(x.loc[x.reused==0,"ms"].tolist())
        v["ok_ms"]=stats(x.loc[(x.failed==0)&(x.reused==0),"ms"].tolist())
        v["routes"]=x.route.value_counts().to_dict()
        result[name]=v
    return result


def audit(label,df):
    data=read(OUT/(label+".json"))
    ev=[k for x in data if x["evidence"] for k in x["evidence"]["rows"]]
    routes=Counter(s for x in data for s in x["answers"]["E"]["flags"])
    pairs=df.pivot(index="id",columns="method",values="coverage")
    changes={}
    for earlier,later in ("BC","CD","DE"):
        delta=pairs[later]-pairs[earlier]
        changes[earlier+later]=dict(better=delta[delta>0].index.tolist(),worse=delta[delta<0].index.tolist())
    tokens={}
    for name in ("B","C","extract","reply"):
        runs=[(x["answers"][name].get("meta") if name in ("B","C") else x["answers"]["D"]["meta"].get(name))
              for x in data]
        tokens[name]=dict(prompt=stats([m["prompt"] for m in runs if m]),caps=sum(int(m["cap"]) for m in runs if m))
    return dict(compared=changes,flags=routes,proposed=len(ev),claims=Counter(k["result"] for k in ev),
                issues=Counter(e for k in ev for e in k["issues"]),tokens=tokens,
                stages={z:Counter(x["answers"][z].get("failure","success") for x in data) for z in "BD"},
                distinct={z:len(set(x["answers"][z]["reply"] for x in data if x["answers"][z]["reply"])) for z in "ABCDE"})


def chart(data,folder):
    plt.rcParams.update({"font.family":"Malgun Gothic","axes.unicode_minus":False,"font.size":11})
    fig,axes=plt.subplots(1,2,figsize=(13,5.5))
    for ax,label,title in zip(axes,["V","N"],["새 대화 24가족","기존 회귀 32가족"]):
        frame=pd.DataFrame(data[label]["totals"]).T
        size=frame.n.iloc[0]
        frame.index=["A  현재 125","B  현재 발화","C  이전 발화 포함","D  근거 단서 추가","E  검증과 복구"]
        frame[["full","partial","missing","opposite"]].astype(int).rename(columns=dict(
            full="전체 반영",partial="일부",missing="누락·무응답",opposite="반전")).plot.barh(
            ax=ax,stacked=True,color=["#155748","#82cdb1","#d9dbd3","#c5553a"],width=.64,legend=False)
        ax.invert_yaxis()
        ax.set(xlim=(0,size),xlabel="상황 수")
        ax.set_title(title,pad=14,loc="left",weight="bold")
        for j,container in enumerate(ax.containers):
            ax.bar_label(container,labels=[str(int(v)) if v else "" for v in container.datavalues],
                         label_type="center",color="white" if j in [0,3] else "#142c24")
        ax.spines[["top","right","left"]].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(),ncol=4,loc="lower center",frameon=False)
    fig.suptitle("핵심 의미가 실제 답변에 얼마나 남았나요?    ·    Codex 가림 판독",weight="bold",fontsize=16)
    fig.tight_layout(rect=[0,.09,1,.97])
    fig.savefig(folder/"meaning.png",dpi=160)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.8))
    new=data["V"]["totals"]
    frame=pd.DataFrame({k:[m["unsupported"],m["critical"]["serious"],m["natural"]] for k,m in new.items()},
                       index=["근거 없는 단정 /24","중요 조건 오류·반전 /11","자연스러움 /24"]).T
    frame.plot.bar(ax=axes[0],color=["#c5553a","#7e425f","#155748"],rot=0,width=.8)
    for c in axes[0].containers:
        axes[0].bar_label(c,padding=2)
    axes[0].set(ylim=(0,27),ylabel="해당 상황 수")
    axes[0].legend(frameon=False,fontsize=9,ncol=2)
    elapsed=pd.DataFrame({k:[m["timing"][p]/1000 for p in ("median","p95","maximum")] for k,m in new.items()},
                         index=["중앙값","p95","최대"]).T
    elapsed.plot.bar(ax=axes[1],color=["#155748","#e1a653","#8d94a4"],rot=0,width=.8)
    axes[1].set_ylabel("초 · 첫 문항 시간 초과 포함")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
    fig.suptitle("새 대화의 오류와 응답 지연     ·     A 125    B 현재    C 이력    D 단서    E 검증",weight="bold")
    fig.tight_layout()
    fig.savefig(folder/"risk.png",dpi=160)
    plt.close(fig)


def evaluate():
    locked=read(OUT/"lock.json")
    check(locked==protocol())
    data={}
    for label in ("V","N"):
        df=decode(label)
        data[label]=dict(totals=summarize(df),audit=audit(label,df),rows=df.to_dict("records"),
                         reading_sha=file_sha(HERE/READING[label]))
    v=data["V"]["totals"]["E"]
    n=data["N"]["totals"]["E"]
    actual=dict(critical_reversal_or_condition_or_target_max=v["critical"]["serious"],unsupported_max=v["unsupported"],
                full_min=v["full"],natural_min=v["natural"],polite_ko_min=v["ko"]["polite"],history_full_min=v["history"]["full"],
                p95_ms_max=v["timing"]["p95"],system_failure_max=v["failed"]+n["failed"],
                no_internal_output=not (v["leak"]+n["leak"]),regression_serious_max=n["serious"])
    data["gate"]={k:dict(limit=t,actual=actual[k],passed=(actual[k]>=t if k.endswith("_min") else
                   actual[k]<=t if k.endswith("_max") else t==actual[k])) for k,t in locked["gate"].items()}
    runtime=read(OUT/"runtime.json")
    data["timing"]={k:stats([m["ms"] for m in runtime[k]]) for k in ("sequential","concurrent")}
    target=OUT/"metrics"
    target.mkdir(exist_ok=False)
    write_new(target/"summary.json",data)
    chart(data,target)


if __name__=="__main__":
    evaluate()
