"""189 또는 196의 합성 대화와 176의 경로 → 속도·메모리 → 191 또는 197 AI 판독과 그림.
기본은 189, --transfer 옵션으로 별도 고정한 196을 선택한다.

[수업 기반] 06/03 셀 14의 평가 자료 분리, 06/07 셀 2의 문맥 비교,
03/02 셀 14·21·23~26의 표·결측·그룹 집계·시각화·CSV 저장을 사용한다.
[PnJ 적용] 앱용 Python으로 run, pandas와 matplotlib이 있는 연구용 Python으로 grade <실행 이름>.
[변경 이유] 같은 질문에서 완전히 같은 답변은 한 번만 읽는다. 방식명과 처리시간은 판독지에 넣지 않는다.
회원 DB, 실제 검수지 및 외부 대화 원문을 열지 않는다. 이 프로그램에는 학습이나 추천 호출이 없다.
"""
import argparse
import ast
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from random import Random
import re
import statistics
import sys
import time
import tracemalloc

from research._186_corpus import OUT, PROJECT

CASES = PROJECT / "tests/189_context_cases.json"
READING = PROJECT / "tests/191_context_reading.json"
FIXED = "9f873a92858ebb3edd3a492f57f3779d58191b0de039a32f065456729371ea8e"
TRANSFER = PROJECT / "tests/196_transfer.json"
SECOND_READING = PROJECT / "tests/197_transfer_reading.json"
SECOND_FIXED = "1d758f14c39790d594526dc4c1732e925d8985021cf35dc0eae2a593758164dd"
MODES = "ABCD"
LABELS = ["A 기존", "B 용어", "C SNS", "D 결합"]

# [변경 이유] 짧은 어휘 예문에 배경만 더한 경우나 번역으로 비슷해 보이는 상황도 따로 확인한다.
# 응답을 열기 전 이전 자료와 연속 두 글자 집합이 많이 겹친 예를 읽어 경계 사례를 고정했다.
# 원본 60가족은 모두 남기고 이 8개를 뺀 52가족도 같은 기준으로 추가 집계한다.
RELATED = {"F04":"허탈함의 감탄형", "F11":"모임 뒤 활기 저하", "F12":"찐행복의 기쁨",
           "F23":"감성 카페 희망", "F44":"물멍 희망과 장소 미정", "F48":"이전 조건 취소",
           "F55":"일이 끝난 뒤 안도와 다른 감정", "F60":"첫 수입에 대한 기쁨"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    # x 모드는 같은 이름의 과거 결과를 덮지 않는다.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)


def cases(transfer=False):
    source, fixed = (TRANSFER, SECOND_FIXED) if transfer else (CASES, FIXED)
    if digest(source) != fixed:
        raise ValueError("사전 고정한 자료와 다릅니다. "+source.name)
    rows = read(source)["rows"]
    for field in ("id", "family", "text"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError("중복된 문항 또는 가족")
    return rows


def overlap(rows, transfer=False):
    """177의 띄어쓰기·기호 정리와 연속 일치 구간 비교를 재사용한다.

    [추가 개념] ast는 파일을 실행하지 않고 코드에서 따옴표 안의 고정 문자열을 읽게 한다.
    기존 테스트의 합성 예문과 겹치는지 넓게 확인한다. 출력에는 원문 대신 자료명·유사도만 남긴다.
    0.8은 중복 검토를 시작하는 기준일 뿐 의미나 번역이 같은지 확인하는 수치가 아니다.
    """
    from research._177_plus_dialog import normalize, statements, final_check

    sources = {}
    for folder, codes in {"tests":"018 168 174", "research":"022 023 124 127 146 157",
                          "data/pnj":"028 029 095 096 103", "backend":"175"}.items():
        for code in codes.split():
            for path in (PROJECT / folder).glob(code + "_*.json"):
                if not re.search("note|zz", path.name, re.I):
                    sources[path.name] = {normalize(s) for s in statements(read(path))}
    sources["177"] = {normalize(r["text"]) for r in final_check()}
    if transfer:
        # 195의 표적 사례·189의 첫 측정뿐 아니라 앞뒤 화자의 발화도 같이 확인한다.
        for path in (CASES, PROJECT/"tests/195_targeted_turns.json", PROJECT/"tests/174_plus_dialog_cases.json"):
            sources[path.name] = {normalize(s) for r in read(path)["rows"]
                                  for s in [r["text"], *r.get("prior", [])]}
    for code in "019 076 098 110 137 145 172 178 185 194 195 196 197".split():
        for path in (PROJECT / "tests").glob("_" + code + "_test_*.py"):
            if re.search("note|zz", path.name, re.I):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            sources[path.name] = {normalize(n.value) for n in ast.walk(tree)
                                  if isinstance(n,ast.Constant) and isinstance(n.value,str)
                                  and len(n.value)>=5 and re.search(r"[가-힣]|\w+ \w+", n.value)}
    prior = set().union(*sources.values()) - {""}
    matched = []
    seen = set()
    for row in rows:
        for turn, sentence in enumerate([row["text"], *row["prior"]]):
            own = normalize(sentence)
            for other in sorted(prior | seen):
                # 길이 차이가 큰 두 문자열은 가능한 최대 비율도 0.8에 미치지 않는다.
                if min(len(other),len(own))*3 < max(len(other),len(own))*2:
                    continue
                ratio = SequenceMatcher(None, own, other).ratio()
                if ratio >= .8:
                    matched.append({"id":row["id"],"current":turn==0,"ratio":round(ratio,4),
                                    "where":[k for k,v in sources.items() if other in v]
                                            + (["196" if transfer else "189"] if other in seen else [])})
            seen.add(own)
    return {"sources":{k:len(v) for k,v in sources.items()}, "distinct_comparisons":len(prior),
            "checked_new":len(seen), "matches":matched, "related":{} if transfer else RELATED}


def key(row, answer):
    # 같은 문항에서 같은 문구는 같은 판독값을 쓴다. 다른 문항에 같은 답이 나와도 문맥에 따라 다시 읽는다.
    return sha256((row["id"]+"\n"+answer).encode()).hexdigest()[:16]


def run(transfer=False):
    rows = cases(transfer)
    checks = overlap(rows, transfer)
    from backend import _176_talk as talk

    prefix = "transfer-" if transfer else "context-"
    folder = OUT / (prefix+datetime.now().strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(parents=True, exist_ok=False)
    baseline = OUT / "dialog-baseline.json"
    # 두 번째 자료에서는 trial_reply A 자체가 기준선이다. 앞선 60건과 혼합하지 않는다.
    old = read(baseline) if not transfer and baseline.exists() else None
    if old and old["189"] != FIXED:
        raise ValueError("이전 A에 사용한 평가 자료를 확인하세요.")
    sources = [TRANSFER if transfer else CASES, Path(__file__), Path(talk.__file__), PROJECT/"backend/175_daily_words.json"]
    for code in ("117","118","125","193","194","195","196","197"):
        sources.extend(p for p in (PROJECT/"backend").glob(f"_{code}_*.py")
                       if not re.search("note|zz",p.name,re.I))
    inputs = {p.name:digest(p) for p in sources}
    samples = []
    blind = []
    for i, row in enumerate(rows):
        texts = {}
        times = {mode:[] for mode in MODES}
        flags = {mode:[] for mode in MODES}
        prior = tuple(row["prior"])
        for cycle in range(6):
            # 첫 1회는 예열, 이후 5회는 시작 순서를 바꿔 잰다. 실패도 시간 분모에 남긴다.
            start = (i+cycle)%len(MODES)
            for mode in MODES[start:]+MODES[:start]:
                now = time.perf_counter_ns()
                try:
                    answer = talk.trial_reply(row["text"], mode, prior)
                except Exception as exc:
                    flags[mode].append(type(exc).__name__)
                    answer = ""
                elapsed = (time.perf_counter_ns()-now)/1_000_000
                if not isinstance(answer,str):
                    raise TypeError("표시 함수 출력은 문자열이어야 합니다.")
                if cycle:
                    times[mode].append(elapsed)
                    if texts[mode] != answer:
                        raise ValueError("같은 조건에서 답변이 달라졌습니다.")
                texts[mode] = answer
        if old and old["before"][row["id"]] != texts["A"]:
            raise ValueError("수정 전 A와 답변이 다릅니다. " + row["id"])
        # 판독자가 방식별 위치를 알 수 없게 문항별 중복을 제거하고 독립적인 순서로 섞는다.
        unique = sorted(set(texts.values()))
        Random(190+i).shuffle(unique)
        blind.extend({"id":row["id"], "key":key(row,answer), "answer":answer} for answer in unique)
        for mode in MODES:
            samples.append({"id":row["id"],"mode":mode,"answer":texts[mode],
                            "key":key(row,texts[mode]), "ms":times[mode], "errors":flags[mode]})
    memory = {}
    # [추가 개념] tracemalloc은 시작 이후 파이썬 객체가 차지한 바이트를 추적한다.
    # 선택한 문항을 순차 실행한 최고점이며 이미 불러온 데이터와 네이티브 메모리·운영체제 전체 사용량은 빠진다.
    # 측정 도구 자체의 지연을 위의 시간 표본과 섞지 않는다.
    for mode in MODES:
        tracemalloc.start()
        try:
            for row in rows:
                try:
                    talk.trial_reply(row["text"], mode, tuple(row["prior"]))
                except Exception:
                    # 예열·시간 측정에서 오류가 이미 기록된 경우에만 메모리 측정도 계속할 수 있다.
                    if not any(s["errors"] for s in samples if s["id"]==row["id"] and s["mode"]==mode):
                        raise
            memory[mode] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    if inputs != {p.name:digest(p) for p in sources}:
        raise ValueError("실행 중 소스가 바뀌었습니다.")
    write(folder/"blind.json",blind)
    write(folder/"samples.json",{"inputs":inputs,"python":sys.version,"audit":checks,"peak_bytes":memory,
                                 "baseline_match":None if transfer else old is not None,"rows":samples})
    print(folder.name, "읽을 답변 수", len(blind), "중복 확인", len(checks["matches"]))


def ratio(n, d):
    return {"n":int(n), "d":int(d), "pct":round(100*n/d,2) if d else None}


def summarize(samples, annotations, memory):
    """판독의 오류 표지와 보존 표지는 별개다. 말하지 않은 조건을 오류 0건의 안전 근거로 쓰지 않는다."""
    total = len(samples)
    marked = [{**r,**annotations[r["key"]]} for r in samples]
    counts = Counter(r["answer"] for r in samples if r["answer"])
    answers = sum(counts.values())
    result = {"cases":total}
    for value, name in enumerate(["missing","partial","full"]):
        result[name] = ratio(sum(r["grade"]==value for r in marked), total)
    for code, name in zip("PTNMX",["person","time","reverse","false_emotion","critical"]):
        result[name] = ratio(sum(code in r["issues"] for r in marked),total)
        # 실제 주체가 추가되거나 미언급 감정을 단정한 경우 전체 열에 남긴다.
        group = [r for r in marked if code in r["tags"]]
        result[name+"_tagged"] = ratio(sum(code in r["issues"] for r in group),len(group))
    for code,name in zip("SMWHX",["slang","mood","wish","history","condition"]):
        group = [r for r in marked if code in r["tags"]]
        result[name] = ratio(sum(code in r["kept"] for r in group),len(group))
    for code,lang in [("K","ko"),("E","en")]:
        group = [r for r in marked if r["lang"]==lang]
        result[lang] = ratio(sum(code in r["kept"] for r in group),len(group))
    result["empty"] = ratio(total-answers,total)
    result["repeat"] = ratio(answers-len(counts),total)
    result["repeat_emitted"] = ratio(answers-len(counts),answers)
    result["most"] = counts.most_common(1)
    result["errors"] = ratio(sum(bool(r["errors"]) for r in samples),total)
    times = sorted(ms for r in samples for ms in r["ms"])
    result["ms"] = {"n":len(times),"median":round(statistics.median(times),4),
                    "p95":round(times[math.ceil(.95*len(times))-1],4),"max":round(times[-1],4)}
    if memory is not None:
        result["python_peak_kib"] = round(memory/1024,2)
    return result


def figure(summary, folder):
    """03/02 셀 24에서 시간 순서를 나타낸 선 대신 독립 실험별 가로 막대로 가족 수를 보여 준다."""
    os.environ.setdefault("MPLCONFIGDIR",str(OUT / "plot-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.family"] = "Malgun Gothic"
    ink = "#153F36"
    bg = "#F7F8F1"
    fig, axes = plt.subplots(1, 2, figsize=(13,5.3), gridspec_kw={"width_ratios":[1.4,1]})
    fig.patch.set_facecolor(bg)
    fig.subplots_adjust(left=.09, right=.96, top=.72, bottom=.24, wspace=.31)
    fig.text(.045,.89,"새 대화에서 어떤 뜻을 짚었을까요?", fontsize=21, weight="bold", color=ink)
    total = summary["A"]["cases"]
    slang = summary["A"]["slang"]["d"]
    fig.text(.045,.815,f"PnJ   |   11차 최종보강 1     ·     같은 {total}가족에 네 방식을 적용한 Codex 판독",fontsize=12,color="#44685C")
    for ax in axes:
        ax.set_facecolor(bg)
        ax.set_yticks(range(4),LABELS)
        ax.invert_yaxis()
        ax.tick_params(axis="both",which="both",length=0,labelcolor=ink,labelsize=11,pad=7)
        ax.spines[:].set_visible(False)
    ax, detail = axes
    ax.set_title(f"핵심 의미 반영   / {total}건", loc="left", color=ink, fontsize=13, pad=14)
    for i,mode in enumerate(MODES):
        start=0
        for key, label, color in [("full","전부","#175746"),("partial","일부","#BADB78"),("missing","누락·무응답","#DFE4D9")]:
            count = summary[mode][key]["n"]
            ax.barh(i,count,left=start,height=.62,color=color,label=label if i==0 else None)
            if count:
                ax.text(start+count/2,i,str(count),va="center",ha="center",fontsize=11,weight="bold",
                        color="white" if key=="full" else ink)
            start+=count
    ax.set_xlim(0,total)
    ax.set_xticks([])
    ax.legend(loc="upper center",bbox_to_anchor=(.48,-.05),ncol=3,frameon=False,fontsize=10)
    detail.set_title(f"표현의 뜻을 살린 답   / {slang}건", loc="left", color=ink, fontsize=13, pad=14)
    for i,mode in enumerate(MODES):
        count=summary[mode]["slang"]["n"]
        detail.barh(i,slang,height=.62,color="#E7EBE0")
        detail.barh(i,count,height=.62,color="#317458")
        detail.text(count+.6,i,str(count),va="center",fontsize=11,color=ink,weight="bold")
    detail.set_xlim(0,slang+2)
    detail.set_xticks([*range(0,slang-1,5),slang])
    fig.text(.045,.055,"비어 있는 후속 문구도 누락에 포함합니다. 이 그래프에서 사람의 만족도나 실제 추천 조건 준수 여부는 알 수 없어요.",fontsize=10,color="#44685C")
    fig.savefig(folder/"meaning.png",dpi=170,facecolor=bg)
    plt.close(fig)


def grade(name,transfer=False):
    import pandas as pd
    prefix = "transfer-" if transfer else "context-"
    if not re.fullmatch(prefix+r"\d{8}-\d{6}",name):
        raise ValueError("비교 실행 이름을 넣어 주세요.")
    folder = OUT/name
    doc = read(folder/"samples.json")
    labels = read(SECOND_READING if transfer else READING)
    source, fixed = (TRANSFER, SECOND_FIXED) if transfer else (CASES, FIXED)
    if doc["audit"]["related"]!=({} if transfer else RELATED):
        raise ValueError("실행 당시 고정한 중복 경계를 확인하세요.")
    if (doc["inputs"][source.name]!=fixed or labels["cases"]!=fixed
            or labels["answers"]!=digest(folder/"blind.json")):
        raise ValueError("자료나 답변이 달라 기존 판독을 재사용할 수 없습니다.")
    ann = {r["key"]:r for r in labels["rows"]}
    rows = {r["id"]:r for r in cases(transfer)}
    samples = doc["rows"]
    if set(ann)!={s["key"] for s in samples} or len(ann)!=len(labels["rows"]):
        raise ValueError("누락 또는 중복된 판독입니다.")
    expected = {(item,mode) for item in rows for mode in MODES}
    if expected!={(s["id"],s["mode"]) for s in samples} or len(samples)!=len(expected):
        raise ValueError("방식별 문항 수가 다릅니다.")
    records=[]
    for sample in samples:
        row = rows[sample["id"]]
        a = ann[sample["key"]]
        if key(row,sample["answer"])!=sample["key"] or a["id"]!=row["id"]:
            raise ValueError("답변 또는 문항 번호가 바뀌었습니다.")
        allowed = set(row["tags"]+"KE") & set("SMWHXKE")
        allowed.discard("E" if row["lang"]=="ko" else "K")
        if (a["grade"] not in [0,1,2] or set(a["kept"])-allowed or set(a["issues"])-set("PTNMX")
                or (not sample["answer"] and (a["grade"] or a["kept"] or a["issues"]))):
            raise ValueError("판독값과 대상 구분을 확인하세요. "+row["id"])
        records.append({**row,**sample,**a})
    table = pd.DataFrame(records)
    if table[["grade","answer","mode","id"]].isna().sum().sum():
        raise ValueError("판독 결과에 결측값이 있습니다.")
    table["full"] = (table["grade"]==2).astype(int)
    group = table.groupby(["group","mode"])["full"].agg(["sum","count","mean"])
    result = {}
    for mode in MODES:
        subset=[r for r in records if r["mode"]==mode]
        result[mode]=summarize(subset,ann,doc["peak_bytes"][mode])
        if not transfer:
            result[mode]["distinct_52"]=summarize([r for r in subset if r["id"] not in RELATED],ann,None)
        for tag,filter_history in [("first",False),("followup",True)]:
            part=[r for r in subset if bool(r["prior"])==filter_history]
            result[mode][tag]=summarize(part,ann,None)
    # 실행 기록과 판독 결과를 분리한다. 같은 출력에서 같은 판독지로 집계를 다시 만들 수 있다.
    dest=folder/("report-"+datetime.now().strftime("%Y%m%d-%H%M%S"))
    dest.mkdir()
    write(dest/"summary.json",result)
    table.drop(columns=["ms"]).to_csv(dest/"cases.csv",index=False,encoding="utf-8-sig")
    group.to_csv(dest/"groups.csv",encoding="utf-8-sig")
    figure(result,dest)
    print(dest.relative_to(PROJECT))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["audit","run","grade"])
    parser.add_argument("name",nargs="?")
    parser.add_argument("--transfer", action="store_true", help="후속 196·197 자료만 사용")
    args=parser.parse_args()
    if args.stage=="audit":
        print(overlap(cases(args.transfer), args.transfer))
    elif args.stage=="run":
        run(args.transfer)
    else:
        grade(args.name or "",args.transfer)
