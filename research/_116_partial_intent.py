"""11-K. 113과 기존 봉인 → 제한 비교 기준, 015·102·Qwen·결합의 항목별 검출.
03/02 데이터분석 및 시각화 셀 23의 그룹 집계, 06/07 BERT 셀 2의 평가 모드,
07/05 fine tuning_lora 셀 11의 어댑터 구분을 참고한다. 기존 041로 읽기만 한다.
"""
import argparse
from pathlib import Path
from time import perf_counter

from backend._015_intent import MindState, analyze
from backend._102_context_rules import contextual
from ._035_review_store import fingerprint, ROOT
from ._041_reviewed_training import read_config, load_inference, protocol_digest
from ._042_reviewed_evaluation import inspect_generated
from ._093_phase11_intent import RUN, predict_batch
from ._104_scope_compare import combine, checked
from ._114_human_results import verify, intent_proposals, read, file_sha, STUDY, FIELDS
import json

OUT = ROOT / "data/processed/phase11-kp"
SLOTS = {"희망": "desired", "회피": "avoided", "필수": "required", "일반 선호": "preferences",
         "추가·정정·철회": "changes"}
# 답안 전체를 정답으로 복제하지 않고 113번에 명시된 한정된 의미만 동결한다.
# 014와 같은 숫자 식별자가 아닌 H의 주석 위치다. 과거·타인과 부분 동의어를 현재 본인 값에 섞지 않는다.
HELD = {("H2","감정·상태"): "과거 언급은 015의 현재 상태와 직접 비교 불가",
        ("H20","추가·정정·철회"): "타인의 변경이며 본인 일정은 유지",
        ("H25","일반 선호"): "같은 식사 희망을 중복 집계하지 않음"}


def write_new(path, obj):
    with path.open("x",encoding="utf8") as fp:
        json.dump(obj,fp,ensure_ascii=False,indent=2)


def protocol():
    """예측을 호출하지 않는다. 공란·미확인·대응 불가를 분모에서 각각 구별한다."""
    form, _, files = verify()
    proposals = intent_proposals(form)
    prior = read(STUDY / "analysis-v1/intent-proposal.json")
    if prior != proposals:
        raise ValueError("113 대응과 당시 기록이 다릅니다.")
    tasks, deferred, blank = [], [], 0
    for item in proposals["entries"]:
        ident = item["id"]
        for field in FIELDS:
            if field in item["unmentioned"]:
                blank += 1
                continue
            key = dict(id=ident, mention=item["mention"], field=field)
            values = item["partial"].get(field)
            reason = HELD.get((ident,field))
            if not values or reason:
                deferred.append({**key,"why":reason or "연결 기준·적용 범위 미확정 또는 메모"})
                continue
            if item["subject"] != "self" or item["time"] != "present" or ident=="H27":
                raise ValueError("현재 본인 이외의 조건은 채점 보류")
            # 혼자 먹는 점심이 좋겠다는 표현은 '원한다'의 직접 진술보다 약한 문맥적 희망이다.
            basis = "context" if ident=="H25" else "explicit"
            tasks.append({**key, "slot":SLOTS[field], "basis":basis, "expected":values})
    if len(tasks)!=11 or len({t["id"] for t in tasks})!=10:
        raise ValueError("고정할 평가 범위를 확인하세요.")
    return dict(study=form["study"],inputs=files,proposal=file_sha(STUDY/"analysis-v1/intent-proposal.json"),
                tasks=tasks, deferred=deferred, blank=blank,
                metric="선택한 해당 칸에서 지정한 의미 모두 검출. 나머지 내용의 옳고 그름은 평가하지 않음. 계약 거부는 미검출.",
                note="H10 두 사람 합계 한도는 required에서만, H14 도보 이동은 장시간 한정 대리 지표. 변경은 정확한 연산.",
                code_sha256=file_sha(Path(__file__)), protocol_digest=protocol_digest(), config=read_config().model_dump(),
                train=False, batch=5, full_accuracy=False)


def inputs(plan):
    """주석이나 사람 답변을 추론 입력으로 넘기지 않는다. 승인 범위 밖의 문장은 호출 자체에서 제외한다."""
    form, _, _ = verify()
    allowed={t["id"] for t in plan["tasks"]}
    return [{k:r[k] for k in ("id","text","previous")} for r in form["intent"] if r["id"] in allowed]


def hit(pred,task):
    if not pred:
        return False
    slot=task["slot"]
    got=pred["changes"] if slot=="changes" else pred["state"][slot]
    return all(v in got for v in task["expected"])


def run(plan, method):
    """예측은 메모리에서 검사하고 보류된 칸에 관한 모델 출력은 저장·표시하지 않는다."""
    rows=inputs(plan)
    cfg=read_config()
    start=perf_counter()
    sources={"base":None, "phase6":ROOT/"data/models/phase6/codex-v1","phase11":RUN}
    if method in sources:
        import torch
        model, tok = load_inference(cfg,sources[method])
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    result={k:{} for k in ([method,"hybrid"] if method=="phase11" else [method])}
    loaded=perf_counter()-start
    started=perf_counter()
    for i in range(0,len(rows),plan["batch"]):
        batch=rows[i:i+plan["batch"]]
        if method in sources:
            answers=predict_batch(model,tok,batch,cfg)
        for j,row in enumerate(batch):
            prev=MindState.model_validate(row["previous"]) if row["previous"] else None
            key=row["id"]
            if method=="015":
                pred=analyze(row["text"],prev).model_dump()
            elif method=="102":
                pred=checked(contextual(row["text"],prev)[1])
            else:
                pred,_=inspect_generated(answers[j],row)
                if method=="phase11":
                    base=checked(contextual(row["text"],prev)[1])
                    result["hybrid"][key]=checked(combine(row["text"],base,pred)[0]) if base else None
            result[method][key]=pred
    if method in sources:
        torch.cuda.synchronize()
    elapsed=perf_counter()-started
    for name,preds in result.items():
        details=[dict(id=t["id"],field=t["field"],basis=t["basis"],hit=hit(preds[t["id"]],t)) for t in plan["tasks"]]
        report=dict(method=name,run=method,loaded_s=loaded,elapsed_s=elapsed, accepted=sum(bool(p) for p in preds.values()),
                    max_cuda_allocated=torch.cuda.max_memory_allocated() if method in sources else 0,
                    protocol=fingerprint(plan), results=details, training_updates=0)
        write_new(OUT/f"partial-{name}.json",report)
        print(name,report["accepted"],"accepted", sum(x["hit"] for x in details),"hits",flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=["freeze","015","102","base","phase6","phase11"])
    args=cli.parse_args()
    path=OUT/"protocol.json"
    criteria=protocol()
    if args.action=="freeze":
        OUT.mkdir(exist_ok=True)
        write_new(path,criteria)
        print(fingerprint(criteria),len(criteria["tasks"]),len(criteria["deferred"]),criteria["blank"])
    else:
        if fingerprint(criteria)!=fingerprint(read(path)):
            raise ValueError("기준이 바뀌었습니다. 기존 평가를 중단합니다.")
        run(criteria,args.action)
