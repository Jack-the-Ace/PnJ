"""11-S/T. 합성 발화와 이력 → 규칙·로컬 Qwen 원문 응답. 앱과 별도 실행한다.
[수업 기반] 07/05 fine tuning_lora 셀 4·8 대화 형식과 로드, 06/07 BERT 셀 2 평가 모드.
"""
import argparse
import re
import statistics
from time import perf_counter
from pathlib import Path
from . import _041_reviewed_training as ops
from ._130_reply_replay import OUT, NEW, ROOT, read, write_new, cases, file_sha, fingerprint, MODULES, measure
from ._131_evidence import build, hints

RUN=ROOT/"data/models/phase11-qu/empathy-v1"
FROZEN="859832b97492e5759cff3c5fba050861e3b42d96e7e49d4aa268c7748b01df02"
EXAMPLES=[
    ("오늘은 전시를 보고 싶어요.","카페도 같이 가면 좋겠어요."),
    ("오늘 저녁에 공연을 보고 싶어요.","공연 말고 조용히 산책하고 싶어요."),
    ("피곤하지만 신나게 놀고 싶어요.","이야기하다 보니 기분은 좀 나아졌어요."),
    ("친구는 술을 마시고 싶어 해요.","나는 오늘 안 마시고 싶어요."),
    ("","오전에 예약한 체험이 취소됐어요. 덕분에 오랜만에 늦잠 잘 수 있겠네요."),
    ("","동생은 더 둘러보고 싶대요. 저는 좀 지쳤는데 돌아가려니 아쉽기도 해요.")]
KO="상대에게 한국어 해요체로 한두 문장만 답하세요. 말한 상황을 구체적으로 짚고 자연스럽게 공감하세요. 사람과 시점, 부정과 조건을 구분하세요. 말하지 않은 감정이나 사실을 단정하지 마세요. 꼭 필요할 때만 하나를 물어보세요."
EN="Respond directly in polite, natural English in one or two sentences. Acknowledge the specific situation. Respect who, when, negation and constraints. Do not assume unstated feelings or facts. Ask one question only if needed."


def messages(text,history=(),structured=False):
    """출력 채점 기준·예시 답안·사후 메타데이터는 입력에서 빼고 원문을 항상 제공한다."""
    content=text if not history else "\n".join(f"[{i}] {s}" for i,s in enumerate([*history,text]))
    if structured:
        content+="\n[Possible clues only. Check against original]\n"+hints(build(text,history))
    return [{"role":"system","content":KO if re.search("[가-힣]",text) else EN},
            {"role":"user","content":content}]


def inputs():
    if file_sha(NEW)!=FROZEN:
        raise ValueError("평가 문항판이 다릅니다.")
    items=[*read(NEW)["rows"], *cases()["development"], *cases()["transfer"]]
    items.extend(dict(id=f"X{i}",text=b,history=[a] if a else []) for i,(a,b) in enumerate(EXAMPLES,1))
    assert len({r["id"] for r in items})==len(items)
    return [dict(id=r["id"],text=r["text"],history=r.get("history") or []) for r in items]


def protocol(rows):
    return dict(scenes=FROZEN,inputs=fingerprint(rows),revision=ops.REVISION,limit=80,batch=6,
                code={p.name:file_sha(p) for p in (Path(__file__),Path(__file__).with_name("_131_evidence.py"),
                                                   Path(ops.__file__))}, history="A current; B,D raw; C,E raw+clues; 0 current only")


def infer(model,tok,rows,structured,previous):
    """[추가 개념] 왼쪽 패딩으로 서로 다른 길이의 마지막 입력을 맞춘다. 시간을 묶음 단위로 잰다."""
    import torch
    from transformers import GenerationConfig
    torch.cuda.synchronize()
    start=perf_counter()
    ids=[ops.prompt_ids(tok,messages(r["text"],r["history"] if previous else [],structured)) for r in rows]
    width=max(map(len,ids))
    x=torch.tensor([[tok.pad_token_id]*(width-len(a))+a for a in ids],device="cuda")
    mask=torch.tensor([[0]*(width-len(a))+[1]*len(a) for a in ids],device="cuda")
    config=GenerationConfig(do_sample=False,num_beams=1,max_new_tokens=80,pad_token_id=tok.pad_token_id,
                             eos_token_id=tok.eos_token_id)
    with torch.inference_mode():
        y=model.generate(input_ids=x,attention_mask=mask,generation_config=config,use_model_defaults=False,
                         use_cache=True)[:,width:].tolist()
    replies=tok.batch_decode(y,skip_special_tokens=True)
    torch.cuda.synchronize()
    ms=1000*(perf_counter()-start)
    return [dict(id=r["id"],reply=answer.strip(),limit=tok.eos_token_id not in tokens,batch_ms=ms,
                 size=len(rows),length=len(a)) for r,answer,tokens,a in zip(rows,replies,y,ids)]


def main(mode):
    import torch
    ops.offline()
    data=inputs()
    if mode=="base" and not (OUT/"protocol.json").exists():
        write_new(OUT/"protocol.json",protocol(data))
    if read(OUT/"protocol.json")!=protocol(data):
        raise ValueError("같은 실행 조건인지 확인하세요.")
    if mode=="base" and not (OUT/"A.json").exists():
        write_new(OUT/"A.json",dict(rows=[dict(id=r["id"],**measure(r["text"],MODULES["125"].companion_reply))
                                          for r in data]))
        write_new(OUT/"frames.json",{r["id"]:build(r["text"],r["history"]) for r in data})
    model,tok=ops.load_inference(ops.read_config())
    if mode=="trained":
        state=read(RUN/"result.json")
        if (state["adapter"]!=ops.fingerprints(RUN/"adapter",ops.ADAPTER_FILES)
                or state["base"]!=ops.base_files() or state["protocol"]!=file_sha(OUT/"protocol.json")):
            raise ValueError("학습 결과 지문 불일치")
        model=ops.attach_adapter(model,RUN/"adapter")
    for method in (["B","C","B0"] if mode=="base" else ["D","E","D0"]):
        path=OUT/(method+".json")
        if path.exists():
            continue
        carry=not method.endswith("0")
        structured=method in ("C","E")
        subset=data if carry else [r for r in data if r["history"]]
        torch.cuda.reset_peak_memory_stats()
        results=[]
        for batch in ops.batches(subset,6):
            results.extend(infer(model,tok,batch,structured,carry))
        # 단건 지연은 개발 문항 3건을 매번 같은 순서로 별도 실행한다.
        singles=[infer(model,tok,[r],structured,carry)[0]["batch_ms"] for r in data if r["id"] in ("D01","D02","D03")]
        record=dict(rows=results,single_ms=singles,median_ms=statistics.median(singles),
                    peak_mib=torch.cuda.max_memory_allocated()/2**20,protocol=file_sha(OUT/"protocol.json"))
        write_new(path,record)
        print(method,len(results),record["median_ms"],record["peak_mib"],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("base","trained"))
    main(parser.parse_args().mode)
