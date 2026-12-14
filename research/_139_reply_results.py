"""11-T. 134의 익명 판독을 지문으로 대조하고 응답별 분모·시간, 발표용 그림을 만든다.
03/02 데이터분석 및 시각화 셀 23·24의 그룹 집계와 plot을 사용한다. 결과는 Codex 판독이다.
"""
import json
from collections import Counter
from pathlib import Path
import re
from statistics import median
from ._132_empathy_generate import OUT, RUN, read, write_new, fingerprint, file_sha, protocol, inputs
from ._134_blind_views import METHODS, KEYS

HERE=Path(__file__).parent
OUT_DIR=OUT/"metrics"


def parse(score):
    if not re.fullmatch("[012][01]{8}",score):
        raise ValueError("127·134의 9개 판독값을 확인하세요.")
    row=dict(zip(KEYS,map(int,score),strict=True))
    if row["coverage"] and row["opposite"]:
        raise ValueError("핵심 반대 해석은 0입니다.")
    return row


def style(reply):
    sentences=[x.strip() for x in re.split(r"(?<=[.?!])\s+",reply.strip()) if x.strip()]
    return bool(sentences) and all(re.search(r"요[.?!…]*$",s) for s in sentences)


def copied(case, reply):
    """[추가 개념] 사후 민감도 점검이다. 의미 판정은 유지하고 정규화한 입력 전부를 복창한 경우만 표시한다."""
    def normal(text):
        return re.sub("[^가-힣a-z0-9]", "", text.lower())
    return normal(reply) in {normal(case["text"]), normal(" ".join([*case["history"],case["text"]]))}


def resolve():
    views,table=read(OUT/"views.json"),read(OUT/"mapping.json")
    if table["sha"]!=file_sha(OUT/"views.json") or read(OUT/"protocol.json")!=protocol(inputs()):
        raise ValueError("판독 자료가 바뀌었습니다.")
    scores={}
    for number in [135,136]:
        book=read(HERE/f"{number}_scene_reading.json")
        if book["sha"]!=table["sha"] or scores.keys() & book["rows"].keys():
            raise ValueError("판독 대상이 다르거나 중복됐습니다.")
        scores.update(book["rows"])
    if set(scores)!=set(table["assignment"]) or len(scores)!=32:
        raise ValueError("판독 문항 수가 다릅니다.")
    results=[]
    for m in METHODS:
        file=read(OUT/f"{m}.json")
        if fingerprint(file)!=table["inputs"][m]:
            raise ValueError("비교 원본 불일치")
        source={x["id"]:x for x in file["rows"]}
        for case in views["rows"]:
            k=case["id"]
            if m not in table["assignment"][k]:
                continue
            place=table["assignment"][k][m]
            if len(case["replies"])!=len(scores[k]["scores"]) or source[k]["reply"]!=case["replies"][place]:
                raise ValueError("응답 순서가 다릅니다.")
            grade=parse(scores[k]["scores"][place])
            results.append(dict(method=m,id=k,lang=case["lang"],tags=case["tags"],ordinal=place+1,
                                history=bool(case["history"]),cap=source[k].get("limit",False),
                                echo=copied(case,source[k]["reply"]),
                                leak=bool(re.search(r"\b\d+\.\d+-\d+\b|Possible clues only|possible_retained",source[k]["reply"])),
                                reply=source[k]["reply"],**grade))
    return results


def summarize(rows):
    counts=Counter(r["reply"] for r in rows)
    labels=Counter(r["coverage"] for r in rows)
    ko=[x for x in rows if x["lang"]=="ko"]
    eligible=[x for x in rows if x["id"] not in ("N06","N32")]
    return dict(n=len(rows),full=labels[2],partial=labels[1],miss=labels[0],distinct=len(counts),
                peak=max(counts.values()),ko=len(ko),yo=sum(style(x["reply"]) for x in ko),
                uncertainty_den=len(eligible),misplaced=sum(r["misplaced_uncertainty"] for r in eligible),
                full_no_echo=sum(r["coverage"]==2 and not r["echo"] for r in rows),
                full_natural=sum(r["coverage"]==2 and r["natural"] and not r["unsupported"] for r in rows),
                **{k:sum(r[k] for r in rows) for k in (*KEYS[1:],"cap","echo","leak")})


def development():
    """D와 T는 판정 기준부터 다르다. 이미 읽은 판독만 보충하고 분모를 합치지 않는다."""
    more=read(HERE/"138_development_reading.json")
    cohorts=read(OUT/"replay.json")["cohorts"]
    result={}
    for group in ("development","transfer"):
        values={}
        for name,data in cohorts[group].items():
            flags=[]
            for r in data["rows"]:
                if "review" in r:
                    flags.append(r["review"])
                elif (name,r["id"]) in (("118","D14"),("125","T09"),("125","T12")):
                    label={"specific":False} if r["id"]=="D14" else {"coverage":1 if r["id"]=="T09" else 2}
                    flags.append(dict(generic=False,misplaced_uncertainty=False,unsupported=False,**label))
                else:
                    raise ValueError("판독이 빠졌습니다.")
            values[name]=flags
        for m in "BCDE":
            rows=[r for r in read(OUT/f"{m}.json")["rows"] if r["id"][0] in "DT"]
            if more["digest"][m]!=fingerprint([r["reply"] for r in rows]):
                raise ValueError("개발 판독 응답 지문 불일치")
            values[m]=[more["rows"][m][r["id"]] for r in cohorts[group]["125"]["rows"]]
        result[group]={}
        for name,rows in values.items():
            flags={k:sum(bool(x[k]) for x in rows) for k in ("generic","misplaced_uncertainty","unsupported")}
            if group=="development":
                flags["specific"]=sum(x["specific"] for x in rows)
            else:
                flags["coverage"]=[sum(r["coverage"]==i for r in rows) for i in (2,1,0)]
            result[group][name]=flags
    return result


def plots(summary,stats):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    plt.rcParams.update({"font.family":"Malgun Gothic","axes.unicode_minus":False,"font.size":11})
    graph=pd.DataFrame(summary["all"]).T
    graph.index=["A 서비스","B 원문","C 단서","D 학습","E 학습+단서"]
    fig,ax=plt.subplots(1,2,figsize=(13,5.4))
    bars=graph[["full","partial","miss"]].rename(columns=dict(full="핵심 전부",partial="일부",miss="누락·반대"))
    bars.plot.barh(stacked=True,ax=ax[0],color=["#105343","#78b8ac","#ede5d8"],width=.62)
    for i,bar in enumerate(ax[0].containers):
        ax[0].bar_label(bar,labels=[int(x) if x else "" for x in bar.datavalues],label_type="center",
                        color="white" if not i else "#183934")
    ax[0].set_title("응답에 담긴 핵심 의미",loc="left")
    graph[["unsupported","opposite","natural"]].rename(columns=dict(unsupported="근거 없는 단정",
        opposite="핵심 반전",natural="자연스러운 반응")).plot.barh(ax=ax[1],color=["#bc6545","#702643","#105343"],width=.8)
    for bar in ax[1].containers:
        ax[1].bar_label(bar,padding=2,fontsize=9)
    ax[1].set_title("오류와 대화 품질  ·  중복 가능",loc="left")
    for a in ax:
        a.set_xlim(0,34)
        a.invert_yaxis()
        a.spines[:].set_visible(False)
        a.legend(loc="upper center",bbox_to_anchor=(.48,-.08),ncol=3,frameon=False,fontsize=10)
    fig.suptitle("처음 제시한 합성 상황 32개  |  Codex 판독  ·  사람 만족도와 별개",weight="bold",fontsize=16)
    fig.tight_layout()
    fig.savefig(OUT_DIR/"meaning.png",dpi=165)
    plt.close(fig)
    df=pd.read_json(RUN/"loss.jsonl",lines=True)
    train=df[df.split=="train"].copy().set_index("step")
    fig,ax=plt.subplots(1,2,figsize=(12,4.6))
    train.loss.plot(ax=ax[0],color="#93bfb3",label="학습 배치")
    train.loss.rolling(8).mean().plot(ax=ax[0],color="#135343",label="8회 이동 평균",lw=2)
    for step,loss in [(0,stats["validation_before"]),(stats["optimizer_steps"],stats["validation_after"])]:
        ax[0].scatter([step],[loss],color="#a64b23",zorder=3)
        ax[0].annotate(f"검증 {loss:.3f}",(step,loss),xytext=(-55 if step else 4,8),textcoords="offset points")
    ax[0].set_title("학습 손실과 검증 36쌍의 토큰 평균")
    ax[0].set_xlabel("가중치 갱신 횟수")
    ax[0].legend(frameon=False)
    ax[1].set_title("생성 모델 단건 지연  ·  개발 3건 중앙값(초)")
    bars=ax[1].barh(["B 원문","C 단서","D 학습","E 학습+단서"],[summary["time"][m]["median_ms"]/1000 for m in "BCDE"],
                    color=["#548b8b","#548b8b","#105343","#105343"])
    ax[1].bar_label(bars,fmt="%.2f",padding=4)
    ax[1].margins(x=.18)
    ax[1].invert_yaxis()
    for a in ax:
        a.spines[["right","top"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT_DIR/"fit.png",dpi=165)
    plt.close(fig)


def main():
    rows=resolve()
    summary={}
    for key in ["all","ko","en","history","single","사건","감정","주체시점","주체·시점","희망","조건","부정변경","부정·변경","미정"]:
        summary[key]={}
        for m in (METHODS if key=="history" else METHODS[:5]):
            part=[r for r in rows if r["method"]==m and (key in ("all",r["lang"]) or key in r["tags"]
                  or (key=="history" and r["history"]) or (key=="single" and not r["history"]))]
            if part:
                summary[key][m]=summarize(part)
        if not summary[key]:
            del summary[key]
    summary["time"]={}
    for m in METHODS[:5]:
        data=read(OUT/f"{m}.json")
        summary["time"][m]={k:v for k,v in data.items() if k in ("single_ms","median_ms","peak_mib")}
        if m=="A":
            measured=[x["ms"] for x in data["rows"] if x["id"] in ("D01","D02","D03")]
            summary["time"][m]=dict(single_ms=measured,median_ms=median(measured))
    summary["development"]=development()
    OUT_DIR.mkdir(exist_ok=False)
    write_new(OUT_DIR/"summary.json",summary)
    write_new(OUT_DIR/"rows.json",rows)
    plots(summary,read(RUN/"result.json"))
    print(summary["all"])


if __name__=="__main__":
    main()
