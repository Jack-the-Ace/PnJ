"""11-Q. 공개 예문과 현재 발화만 받아 세 규칙의 실제 응답·지연과 이전 판독 일치를 기록한다.
03/02 시각화 셀 23의 그룹별 비교, 06/07 BERT 셀 2의 평가 입력 분리를 참고했다.
사람 점수·의도 예측·회원 DB는 읽지 않는다. 같은 출력에만 이전 Codex 판단을 연결한다.
"""
import json
import re
from statistics import median
from time import perf_counter
from collections import Counter
from pathlib import Path

from backend import _105_context_reply as v105, _118_daily_reply as v118, _125_display_guard as v125
from backend._117_daily_context import describe
from ._119_response_audit import SCENES
from ._116_partial_intent import write_new, file_sha, read, ROOT
from ._035_review_store import fingerprint

OUT=ROOT/"data/processed/phase11-qu"
MODULES={"105":v105,"118":v118,"125":v125}
NEW=Path(__file__).with_name("127_scenes.json")


def cases():
    """각 방식에 현재 문장만 전달한다. 이전 상태가 있던 과거 실행과 구별한다."""
    return {"development":[dict(id=f"D{i:02}",text=s,history=[],focus=f) for i,(s,f) in enumerate(SCENES,1)],
            "transfer":read(Path(__file__).with_name("124_transfer.json"))["rows"],
            "public":read(ROOT/"data/pnj/107_human_prompts.json")["empathy"]}


def measure(text, fn):
    start=perf_counter()
    reply=fn(text)
    return dict(reply=reply,ms=(perf_counter()-start)*1000)


def profile(rows):
    counts=Counter(x["reply"] for x in rows)
    return dict(distinct=len(counts),peak=max(counts.values()),median_ms=median(x["ms"] for x in rows))


def replay():
    old=read(ROOT/".verification/phase11-kp/transfer-results.json")["rows"]
    labels=read(Path(__file__).with_name("122_reply_review.json"))
    previous={}
    for method,key in [("105","B"),("118","C")]:
        answers=read(ROOT/f"data/processed/phase11-kp/dev1/{key}.json")["rows"]
        if labels[key]["digest"]!=fingerprint([r["reply"] for r in answers]):
            raise ValueError("판독한 응답이 달라요.")
        previous[method]=answers
    result={}
    for group,items in cases().items():
        values={}
        for name,module in MODULES.items():
            rows=[]
            for i,item in enumerate(items):
                row=dict(id=item["id"],**measure(item["text"],module.companion_reply))
                if group=="development":
                    src="105" if name=="105" else "118"
                    # 중첩된 측정 항목. '구체적'과 '포괄적'은 완전한 상호 여집합이 아니다.
                    if row["reply"]==previous[src][i]["reply"]:
                        lab=labels[{"105":"B","118":"C"}[src]]
                        row["review"]={k:i+1 in lab[k] for k in ("specific","generic","unsupported","misplaced_uncertainty")}
                if group=="transfer":
                    assert item["id"]==old[i]["id"]
                    src=old[i]["105" if name=="105" else "118"]
                    if row["reply"]==src["text"]:
                        row["review"]=src["codex"]
                rows.append(row)
            values[name]={"rows":rows,**profile(rows)}
        result[group]=values
    return dict(cohorts=result,inputs=fingerprint(cases()),prior=False,
                code={p.name:file_sha(p) for p in [Path(__file__),*map(lambda m:Path(m.__file__),MODULES.values()),
                      ROOT/"backend/_117_daily_context.py",ROOT/"backend/_073_travel_chat.py",
                      ROOT/"frontend/src/074_TravelChat.jsx"]},
                observations={r["id"]:describe(r["text"]) for group in cases().values() for r in group})


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    data=replay()
    write_new(OUT/"replay.json",data)
    for group,methods in data["cohorts"].items():
        for method,d in methods.items():
            print(group,method,d["distinct"],d["peak"],round(d["median_ms"],3),
                  [r["id"] for r in d["rows"] if group!="public" and "review" not in r])
