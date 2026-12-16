"""로컬 통계와 공개 합성 입력 → 회귀 대조 및 분포 그림. 실제 DB나 사람 평정은 읽지 않는다.
[수업 기반] 03/02 데이터분석 및 시각화 셀 14·21·23·24, 06/03 전처리 셀 4.
"""
from collections import Counter
import json
import os
from pathlib import Path
from statistics import median
import time

from backend import _176_talk as talk
from ._186_corpus import PROJECT, OUT
from ._192_storage_audit import check_links, report_path


def read(p):
    return json.loads(p.read_text("utf8"))


def replay():
    """정해진 합성 대화만 재생한다. 073이 결과 본문과 별도로 반환하는 공감 문구만 측정한다."""
    result = {}
    ref = read(PROJECT/".verification/phase11-plus/dialog-run-5.json")["rows"]
    for group in ("177","189","195","196"):
        rows = ref if group=="177" else read(next((PROJECT/"tests").glob(group+"_*.json")))["rows"]
        samples = []
        for row in rows:
            x, prior = row["text"], row["prior"]
            old = talk.trial_reply(x,"A",prior)
            if group=="177":
                assert row["C"]["reply"] == old
            start = time.perf_counter()
            answer = (talk.continue_reply(talk.mood_cues(prior[0]),x,prior[1:])
                      if prior else talk.companion_reply(x))
            elapsed = 1000*(time.perf_counter()-start)
            samples.append(dict(id=row.get("id",row["family"]), prior=bool(prior), original=old,
                                current=answer, changed=old!=answer, ms=elapsed))
        result[group] = dict(total=len(samples), changes=sum(r["changed"] for r in samples),
                             median_ms=median(r["ms"] for r in samples), rows=samples)
    return result


def graphs(folder):
    """[추가 개념] 분모가 다른 대화와 용어를 따로 그린다. 무응답도 '누락'에 포함한다."""
    os.environ.setdefault("MPLCONFIGDIR",str(OUT/"plot-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    plt.rcParams.update({"font.family":"Malgun Gothic", "font.size":11, "axes.spines.top":False,
                         "axes.spines.right":False, "axes.spines.left":False})
    sns = read(OUT/"sns.json")
    terms = read(OUT/"terms.json")
    freq = Counter()
    for split in sns["splits"].values():
        freq.update({int(k):v for k,v in split["utterances_per_dialogue"].items()})
    df = pd.DataFrame(sorted(freq.items()),columns=["발화 수","대화 수"])
    assert df["대화 수"].sum()==sum(s["totals"]["records"] for s in sns["splits"].values())
    fig,(a,b) = plt.subplots(1,2,figsize=(11.6,4.3),layout="constrained")
    domains = terms["domains"]["top_level_domain"]
    bars=a.barh(list(domains),list(domains.values()),color=["#145444","#268479","#b08937"])
    a.bar_label(bars,fmt="{:,.0f}",padding=5)
    a.set_xlim(0,max(domains.values())*1.25)
    a.set_title("71614  ·  용어 90,433건의 분야",loc="left",pad=18)
    b.bar(df["발화 수"],df["대화 수"]/10000,color="#237061")
    b.set_xlabel("대화 한 건에 담긴 발화 수")
    b.set_ylabel("대화 수 (만 건)")
    b.set_title("114  ·  SNS 대화 1,799,996건의 길이",loc="left",pad=18)
    fig.savefig(folder/"distribution.png",dpi=160)
    plt.close(fig)
    result=read(OUT/"targeted.json")["summary"]["전체"]
    fig,(a,b)=plt.subplots(1,2,figsize=(12,4.4),layout="constrained",gridspec_kw={"width_ratios":[1.3,1]})
    labels=["A  기존","B  용어","C  SNS","D  결합"]
    def stack(ax,labels,levels,title):
        offset=[0]*len(labels)
        for name,color in zip(("전체","일부","누락"),("#154f44","#8dbba3","#e1e4de")):
            values=[d.get(name,0) for d in levels]
            rect=ax.barh(labels,values,left=offset,color=color,height=.66,label=name)
            ax.bar_label(rect,labels=[str(v) if v else "" for v in values],label_type="center",
                         color="white" if name=="전체" else "#112d2a",fontsize=10)
            offset=[v+w for v,w in zip(offset,values)]
        ax.invert_yaxis()
        ax.set_xticks([])
        ax.set_title(title,loc="left",pad=16)
    stack(a,labels,[v["level"] for v in result.values()],"기능별 48가족  ·  반영한 정도 (건)")
    a.legend(loc="lower center", bbox_to_anchor=(.5,-.22),ncol=3,frameon=False)
    rows=[]
    for name in ("context","transfer"):
        summary=read(next(OUT.glob(name+"-*/report-*/summary.json")))
        assert len({tuple(r[k]["n"] for k in ("full","partial","missing")) for r in summary.values()})==1
        rows.append(dict(zip(("전체","일부","누락"),[summary["A"][k]["n"] for k in ("full","partial","missing")])))
    stack(b,["1차 60","2차 50"],rows,"넓은 평가  ·  각 차수 내 A~D 동일")
    fig.suptitle("공감 문구가 핵심 의미를 담았나요?   |   Codex 판독, 후속 공감 문구 없음 포함",fontsize=14)
    fig.savefig(folder/"comparison.png",dpi=160)
    plt.close(fig)


if __name__=="__main__":
    destination = OUT / time.strftime("replay-%Y%m%d-%H%M%S")
    destination.mkdir(parents=True, exist_ok=False)
    data = replay()
    with (destination/"replay.json").open("x",encoding="utf8") as handle:
        json.dump(data,handle,ensure_ascii=False,indent=2)
    graphs(destination)
    print(destination.name, check_links())
    print(report_path("PHASE11_FINAL_PLUS1.md"))
