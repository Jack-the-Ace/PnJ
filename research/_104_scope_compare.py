"""공개 발화·정답과 11차 고정 예측을 읽어 절 분석·근거 제한 결합을 비교하고 그림을 만든다.
06/07 BERT 문맥기반 검색 의도 분석 셀 2의 동일 입력 비교, 03/02 시각화 셀 21·23을 참고했다.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
from time import perf_counter

from backend._015_intent import analyze
from backend._102_context_rules import contextual, frames, PAST, FUTURE, DIRECT_NEG
from ._021_annotation import Annotation
from ._042_reviewed_evaluation import score, summarize
from ._093_phase11_intent import OUT, ROOT, development_sets, fingerprint, read_json, sensitivity_groups

# [추가 개념] 분류기의 강도 추측을 막는다. 모델과 독립적으로 찾을 수 있는 현재 자기 진술이
# 같은 감정을 뒷받침할 때만 빈 감정 슬롯을 채운다. 의무·회피·정정은 이 분기로 수정할 수 없다.
EVIDENCE = {
    "피로": re.compile(r"진이?\s*빠|기운[이은이가]*\s*(?:다\s*)?(?:빠|없)|\bi(?:'m| am) running (?:on fumes|on empty|out of steam)\b"),
    "평온": re.compile(r"한시름\s*덜|짐을\s*내려놓은\s*(?:기분|느낌)|\ba weight off my shoulders\b"),
}
def witnesses(text):
    """관용 표현의 독립 근거를 찾는다. 같은 절의 주체·시점과 표현에 직접 걸린 부정을 검사한다."""
    labels=set()
    for clause,speaker in frames(text):
        if speaker!="self" or PAST.search(clause) or FUTURE.search(clause):
            continue
        for label,pattern in EVIDENCE.items():
            match=pattern.search(clause)
            if not match or DIRECT_NEG.search(clause[:match.start()]):
                continue
            # 어간 뒤 활용까지 본다. '진이 빠지지는 않았어요'나 '빠질까 봐'는 현재 피로의 근거가 아니다.
            if not re.match(r"\s*(?:지?(?:지|지는|진)\s*않|질(?:까|\s*것)|졌으면|지고\s*싶|것은\s*아니)",clause[match.end():]):
                labels.add(label)
    return labels

def combine(text, rule, model):
    result = deepcopy(rule)
    conflicts = []
    if not model:
        return result, ["model_rejected"]
    for slot in ("desired","avoided","required","preferences","emotions"):
        if set(rule["state"][slot]) != set(model["state"][slot]):
            conflicts.append(slot)
    if rule["state"]["emotions"] or rule["uncertainty"] != "none":
        return result, conflicts
    direct=witnesses(text)
    for mention in model["mentions"]:
        label = mention["label"]
        if (label not in EVIDENCE or mention["kind"] != "emotion" or mention["negated"] or
                mention["time"] != "present" or mention["subject"] != "self" or label not in model["state"]["emotions"]):
            continue
        if label in direct and label not in result["state"]["emotions"]:
            result["state"]["emotions"].append(label)
            result["mentions"].append({**mention,"intensity":None})
    return result, conflicts

def record(row, pred, annotation, ms, checks):
    flags, extra, counts = score("qwen-before" if annotation else "rules",row,pred)
    if row["gold"]["state"]["required"]:
        flags["positive_required_exact"]=flags["required_exact"]
    return dict(id=row["id"], prediction=pred, metrics={**checks,**flags}, ms=ms,
                extra_facts=extra, positive_avoid_labels=counts)

def checked(pred):
    try:
        return Annotation.model_validate(pred).model_dump()
    except ValueError:
        return None

def contrast(groups):
    data = read_json(ROOT/"data/pnj/103_contrast.json")
    norm = lambda txt: " ".join(re.findall(r"\w+", txt.casefold()))
    old = {norm(r["text"]) for rows in groups.values() for r in rows}
    seen = set()
    records = []
    for family in data["families"]:
        for r in family["rows"]:
            key = norm(r["text"])
            if key in seen or key in old:
                raise ValueError("대조 발화 중복")
            seen.add(key)
            states = [analyze(r["text"],r["previous"]).state, contextual(r["text"],r["previous"])[0].state]
            correct = [all(set(getattr(s,k)) == set(v) for k,v in r["expected"].items()) for s in states]
            records.append(dict(id=r["id"],family=family["family"],A=correct[0],B=correct[1]))
    # 감정·공감 데이터는 여행 슬롯이 미주석이다. 동일 원문 여부만 기록하고 여행 정답으로 쓰지 않는다.
    overlaps = {}
    for path in sorted((OUT/"clean").glob("*.jsonl")):
        count = 0
        with path.open(encoding="utf8") as fp:
            for line in fp:
                row=json.loads(line)
                values=[row.get("text"),row.get("situation")] + [t.get("text") for t in row.get("turns",[])]
                count += any(norm(v) in seen for v in values if v)
        overlaps[path.stem]=count
    return dict(rows=records, external_exact=overlaps)

def run(dest):
    _, groups=development_sets()
    model=read_json(OUT/"intent-qwen-phase11.json")
    baseline=read_json(OUT/"intent-rules.json")
    excluded={r["id"] for r in sensitivity_groups(groups)["evaluation"]}
    report=dict(splits={},details={},idiom_control={},contrast=contrast(groups),archived_single=model["one_request"],
                archived_peak_bytes=model["gpu_peak_allocated_bytes"],protocol_sha256=model["protocol_sha256"])
    for split, archive in model["splits"].items():
        rows=groups[split]
        if archive["sha256"] != fingerprint(rows) or [x["id"] for x in rows] != [x["id"] for x in archive["rows"]]:
            raise ValueError("회귀 분할 또는 순서가 바뀌었습니다.")
        recs={k:[] for k in "ABCD"}
        control=[]
        saved=baseline["splits"][split]
        if saved["sha256"]!=fingerprint(rows) or [x["id"] for x in saved["rows"]]!=[x["id"] for x in rows]:
            raise ValueError("기존 규칙의 기준 자료가 바뀌었어요.")
        for r,c,old in zip(rows,archive["rows"],saved["rows"]):
            start=perf_counter()
            a=analyze(r["text"],r["previous"]).model_dump()
            if a!=old["prediction"]:
                raise ValueError("015 원래 호출 동작이 11차 저장 결과와 달라요.")
            recs["A"].append(record(r,a,False,(perf_counter()-start)*1000,{"state_contract":True}))
            start=perf_counter()
            b=checked(contextual(r["text"],r["previous"])[1])
            rule_ms=(perf_counter()-start)*1000
            recs["B"].append(record(r,b,True,rule_ms,{"pnj_contract":b is not None}))
            stages={key:c["metrics"][key] for key in ("json_syntax","wire_fields","pnj_contract","grounded")}
            measured=record(r,c["prediction"],True,c["ms"],stages)
            if any(measured["metrics"][key]!=value for key,value in c["metrics"].items()):
                raise ValueError("보관한 Qwen 출력과 재채점 판정이 달라요.")
            recs["C"].append(measured)
            start=perf_counter()
            d,conflict=combine(r["text"],b,c["prediction"]) if b else (None,["rule_invalid"])
            d=checked(d)
            rec=record(r,d,True,(perf_counter()-start)*1000+rule_ms,{"pnj_contract":d is not None})
            recs["D"].append({**rec,"conflicts":conflict})
            # 소거 비교. 같은 문구 근거만 썼을 때도 맞는지 분리해 Qwen의 기여를 과장하지 않는다.
            lexical=deepcopy(b)
            if lexical and not lexical["state"]["emotions"] and lexical["uncertainty"]=="none":
                for label in sorted(witnesses(r["text"])):
                    lexical["state"]["emotions"].append(label)
                    lexical["mentions"].append(dict(kind="emotion",label=label,subject="self",time="present",negated=False,intensity=None))
            control.append(record(r,lexical,True,0,{}))
        report["idiom_control"][split]=summarize(control)["correct_total"]
        report["splits"][split]={k:summarize(v) for k,v in recs.items()}
        if split=="evaluation":
            report["splits"]["family49"]={k:summarize([r for r in v if r["id"] not in excluded]) for k,v in recs.items()}
        report["details"][split]=recs
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding="utf8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    keys=["emotion_exact","desired_exact","positive_avoid_exact","required_exact","request_exact"]
    fig,ax=plt.subplots(figsize=(10,4.7))
    for i,(k,s) in enumerate(report["splits"]["evaluation"].items()):
        vals=[s["correct_total"][x] for x in keys]
        bars=ax.bar([x+(i-1.5)*.19 for x in range(len(keys))],[a/b for a,b in vals],.18,label=dict(A="Original rules",B="Clause rules",C="Qwen adapter",D="Grounded hybrid")[k])
        ax.bar_label(bars,labels=[str(a) for a,b in vals],fontsize=8)
    ax.set_xticks(range(5),["Emotion /51","Activity /51","Avoidance /9","Required /51","Full request /51"])
    ax.set_ylabel("Exact match fraction"); ax.set_ylim(0,1.1)
    ax.set_title("Development set · counts above bars"); ax.legend(ncol=4,loc="upper center",bbox_to_anchor=(.5,-.09))
    fig.tight_layout();fig.savefig(dest/"intent.png",dpi=160);plt.close(fig)

def live(dest):
    """고정 어댑터를 다시 로드한다. 모델 대기·근거 병합을 함께 재고 재생 표의 CPU 시간과 구분한다."""
    import torch
    from ._093_phase11_intent import RUN, load_inference, read_config, predict_batch
    from ._042_reviewed_evaluation import inspect_generated
    cfg=read_config()
    model,tok=load_inference(cfg,RUN)
    torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats()
    row={"text":"친구는 긴장한다고 했어요. 저는 잠깐 산책하고 싶어요.","previous":None}
    start=perf_counter()
    b=contextual(row["text"])[1]
    raw=predict_batch(model,tok,[row],cfg)[0]
    pred, checks=inspect_generated(raw,row)
    d, conflicts=combine(row["text"],b,pred)
    torch.cuda.synchronize()
    out=dict(synthetic=row,device=torch.cuda.get_device_name(),elapsed_ms=(perf_counter()-start)*1000,
             peak_allocated=torch.cuda.max_memory_allocated(),checks=checks,model=pred,hybrid=d,conflicts=conflicts)
    dest.mkdir(parents=True,exist_ok=True)
    (dest/"live.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("destination",type=Path)
    cli.add_argument("--live",action="store_true")
    args=cli.parse_args()
    (live if args.live else run)(args.destination)
