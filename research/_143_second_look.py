"""127과 같은 사전 기준으로 추가 로컬 후보를 확인한다. 03/02 시각화 셀 23·24 참고.
[변경 이유] 첫 실험 판독 뒤 실행해 별도 배정·별도 집계한다. 재학습이나 새 독립평가가 아니다.
"""
import argparse
import random
from ._139_reply_results import OUT, HERE, read, write_new, file_sha, parse, summarize, copied
from ._134_blind_views import KEYS, NEW, FROZEN


def prepare():
    if file_sha(NEW)!=FROZEN:
        raise ValueError("평가판 확인 필요")
    files={k:read(OUT/f"{k}.json") for k in ("F","F0")}
    answers={k:{r["id"]:r["reply"] for r in v["rows"]} for k,v in files.items()}
    cases=read(NEW)
    mapping={}
    for item in cases["rows"]:
        key=item["id"]
        group=list(answers) if item["history"] else ["F"]
        values=list(dict.fromkeys(answers[k][key] for k in group))
        random.SystemRandom().shuffle(values)
        mapping[key]={k:values.index(answers[k][key]) for k in group}
        item["replies"]=values
    write_new(OUT/"secondary.json",dict(rows=cases["rows"],rubric=cases["criteria"],keys=KEYS))
    write_new(OUT/"secondary_order.json",dict(assignment=mapping,sha=file_sha(OUT/"secondary.json")))


def report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    source=OUT/"secondary.json"
    grades=read(HERE/"142_secondary_reading.json")
    mapping=read(OUT/"secondary_order.json")
    if not file_sha(source)==grades["sha"]==mapping["sha"]:
        raise ValueError("응답 지문 불일치")
    candidate=[]
    details={}
    for method in ("F","F0"):
        rows=read(OUT/f"{method}.json")["rows"]
        by_id={r["id"]:r for r in rows}
        for item in read(source)["rows"]:
            key=item["id"]
            if method not in mapping["assignment"][key]:
                continue
            p=mapping["assignment"][key][method]
            r=by_id[key]
            scores=grades["rows"][key]["scores"]
            if len(scores)!=len(item["replies"]) or item["replies"][p]!=r["reply"]:
                raise ValueError("응답 순서가 다릅니다.")
            candidate.append(dict(id=key,method=method,lang=item["lang"],history=bool(item["history"]),
                cap=r["limit"],leak=False,reply=r["reply"],echo=copied(item,r["reply"]),**parse(scores[p])))
    for tag in ("all","single","ko","en","history","F0"):
        details[tag]=summarize([r for r in candidate if (tag=="F0" and r["method"]=="F0") or
            (r["method"]=="F" and (tag in ("all",r["lang"]) or (tag=="single" and not r["history"])
             or (tag=="history" and r["history"])))])
    first=read(OUT/"metrics/summary.json")["all"]
    df=pd.DataFrame({**first,"F":details["all"]}).T
    df.index=["A 서비스","B 원문","C 단서","D 학습","E 학습+단서","F 별도 4B"]
    plt.rcParams.update({"font.family":"Malgun Gothic","font.size":11})
    fig,ax=plt.subplots(1,2,figsize=(14,5.5))
    for axis,keys,labels,colors in [
        (ax[0],["full","full_no_echo","full_natural"],["핵심 전부","전부 중 완전 복사 제외","전부+자연스러움+근거"],["#71b2aa","#2e7772","#123e38"]),
        (ax[1],["unsupported","opposite","repeat"],["근거 없는 단정","핵심 반전","한 답 안의 반복"],["#a26827","#7f3546","#53577e"])]:
        df[keys].set_axis(labels,axis=1).plot.barh(ax=axis,width=.78,color=colors)
        for obj in axis.containers:
            axis.bar_label(obj,padding=3,fontsize=9)
        axis.legend(ncol=3,loc="upper center",bbox_to_anchor=(.5,-.07),fontsize=9,frameon=False)
        axis.spines[:].set_visible(False)
        axis.invert_yaxis()
        axis.set_xlim(0,34)
    fig.suptitle("같은 32개 상황에서 관찰한 답변  ·  Codex 판독, F는 후속 비교",fontsize=16,weight="bold")
    fig.tight_layout()
    write_new(OUT/"metrics/secondary.json",details)
    write_new(OUT/"metrics/secondary_rows.json",candidate)
    fig.savefig(OUT/"metrics/second.png",dpi=160)
    print(details["all"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("prepare","report"))
    args=parser.parse_args()
    prepare() if args.action=="prepare" else report()
