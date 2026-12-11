"""공개 대화 18건의 표현·반복·지연 비교. 생성문은 회원 상태에 전달되지 않는다.
02/02_langchain.py 19~22행의 지시·입력 분리, 094 학습 실험과 100의 로컬 호출을 사용한다.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter
from urllib.request import build_opener, ProxyHandler

from backend._015_intent import analyze
from backend._097_companion_reply import companion_reply as original
from backend._102_context_rules import contextual
from backend._105_context_reply import companion_reply as revised
from ._094_phase11_empathy import PROBES
from ._100_empathy_prompt import api, NoRedirect, MODEL, DIGEST, OPTIONS, LOCALIZED

ROOT=Path(__file__).resolve().parents[1]
def summarize(rows, lang):
    """표면 지표다. 실제로 공감받았는지와 공손한 뉘앙스는 블라인드 사람 평정에서 확인한다."""
    endings=[re.split(r"(?<=[.?!])\s+",r["reply"].strip())[-1] for r in rows]
    return dict(n=len(rows), distinct_endings=len(set(endings)), max_same_ending=max(Counter(endings).values()),
                language=sum(bool(re.search("[가-힣]",r["reply"]))==(lang=="ko") and bool(r["reply"].strip()) for r in rows),
                haeyo=(sum(all(re.search(r"(요|까요|세요)[.?!…]*$",s) for s in re.split(r"(?<=[.?!])\s+",r["reply"].strip())) for r in rows) if lang=="ko" else None),
                repeated_block=sum(bool(re.search(r"(.{2,10})\1{2,}",r["reply"])) for r in rows),
                median_ms=median(r["ms"] for r in rows) if all(r["ms"] is not None for r in rows) else None)

def run(dest, local, attributed=False):
    archive=ROOT/"data/models/phase11"
    raw=json.loads((archive/"empathy-qwen-language-v2/responses.json").read_text("utf8"))
    gru=json.loads((archive/"empathy-v1/metrics.json").read_text("utf8"))
    generated={r["text"]:r for r in raw["responses"]}
    opener=build_opener(ProxyHandler({}),NoRedirect())
    if local:
        if not any(m["name"]==MODEL and m["digest"]==DIGEST for m in api(opener,"tags")["models"]):
            raise ValueError("지정한 로컬 모델이 필요해요.")
        if any(m.get("size_vram") for m in api(opener,"ps")["models"] if m["name"]==MODEL):
            raise RuntimeError("실행 중인 GPU 모델 세션은 변경하지 않아요.")
    data={}
    for lang,probes in PROBES.items():
        methods={}
        for i,text in enumerate(probes):
            state=analyze(text).state
            def save(method,reply,ms):
                methods.setdefault(method,[]).append(dict(id=f"{lang}-{i+1}",text=text,reply=reply,ms=ms))
            for name,fn in (("prior",original),("new",revised)):
                for mode in (None,"T","F"):
                    start=perf_counter()
                    response=(fn(text,state.emotions,state.desired,style=mode) if name=="prior"
                              else fn(text,style=mode))
                    save(f"{name}-{mode or 'common'}",response,(perf_counter()-start)*1000)
            old=generated[text]
            save("qwen-localized-archive",old["response"],old["seconds"]*1000)
            probe=gru[lang]["probes"][i]
            if probe["input"]!=text:raise ValueError("GRU 비교 자료 불일치")
            save("gru-archive",probe["generated"],None)
            if local:
                start=perf_counter()
                _,ann=contextual(text)
                # [추가 개념] 같은 언어 지시·디코딩 설정, 사용자 입력만 구조화한다. 원문·개인정보를 전송하지 않는다.
                # 다른 사람이나 과거 시점을 감정으로 복원하지 않도록 현재 자기 슬롯과 불확실 여부만 제공한다.
                payload=json.dumps(dict(language=lang,current=ann["state"]["emotions"],wants=ann["state"]["desired"],
                             unclear=ann["uncertainty"],avoid=ann["state"]["avoided"]),ensure_ascii=False)
                if attributed:
                    # 두 번째 조건은 입력 표현만 바꾼다. 과거·타인의 언급을 시간·주체와 함께 보존한다.
                    # 이번 실험은 한국어 레이블을 쓰는 기존 021 계약을 그대로 전달한다.
                    payload=json.dumps(dict(language=lang,current=ann["state"],mentions=ann["mentions"],
                                            uncertainty=ann["uncertainty"]),ensure_ascii=False)
                result=api(opener,"chat",dict(model=MODEL,stream=False,think=False,keep_alive="1m",options=OPTIONS,
                    messages=[dict(role="system",content=LOCALIZED[lang]),dict(role="user",content=payload)]))
                save("qwen-attributed" if attributed else "qwen-structured",result["message"]["content"],(perf_counter()-start)*1000)
        data[lang]={k:dict(rows=v,summary=summarize(v,lang)) for k,v in methods.items()}
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding="utf8")

def plot(path):
    """저장된 실제 측정으로만 그림을 만든다. 사람 만족도와 표면 지표를 구분한다."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    measured=json.loads(path.read_text("utf8"))
    names=["prior-common","new-common","prior-T","new-T","prior-F","new-F"]
    fig,axes=plt.subplots(1,2,figsize=(10,4),sharey=True)
    for ax,lang in zip(axes,["ko","en"]):
        scores=[measured[lang][name]["summary"]["distinct_endings"] for name in names]
        bars=ax.bar(range(6),scores,color=["#9da6a1","#22654b"]*3)
        ax.bar_label(bars);ax.set_xticks(range(6),["Old","New","Old T","New T","Old F","New F"])
        ax.set_ylim(0,10);ax.set_title({"ko":"Korean","en":"English"}[lang])
    axes[0].set_ylabel("Distinct closing sentences / 9 situations")
    fig.tight_layout();fig.savefig(path.with_name("empathy-endings.png"),dpi=160);plt.close(fig)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest",type=Path);parser.add_argument("--local",action="store_true")
    parser.add_argument("--attributed",action="store_true")
    parser.add_argument("--plot",action="store_true")
    args=parser.parse_args()
    if args.attributed and not args.local:parser.error("--attributed에는 --local이 필요해요.")
    if args.plot:plot(args.dest)
    else:run(args.dest,args.local,args.attributed)
