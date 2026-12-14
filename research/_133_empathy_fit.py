"""11-S. 128의 원래 존댓말 대화쌍 → 연구 전용 Qwen 공감 어댑터.
07/05 fine tuning_lora 셀 4·8·11·13의 messages → NF4 → LoRA → SFT. 041의 손실·저장을 재사용한다.
"""
from time import perf_counter
from pathlib import Path
import json
from ._132_empathy_generate import RUN, OUT, FROZEN, messages, inputs, protocol, ops, file_sha, read, write_new


def prepare(tok,cfg):
    folder=OUT/"pairs"
    audit=read(folder/"audit.json")
    if audit["scenes_sha"]!=FROZEN or audit["code_sha"]!=file_sha(Path(__file__).with_name("_128_empathy_pairs.py")):
        raise ValueError("확정한 선별 기준과 다릅니다.")
    data,seen={},set()
    for split in ("train","validation"):
        path=folder/(split+".jsonl")
        if audit[split]["sha256"]!=file_sha(path):
            raise ValueError("분할 지문 불일치")
        data[split]=[]
        for line in path.read_text(encoding="utf8").splitlines():
            r=json.loads(line)
            if r["id"] in seen or r["history"]:
                raise ValueError("중복이거나 첫 쌍이 아닙니다.")
            seen.add(r["id"])
            prompt=messages(r["text"])
            full=prompt+[{"role":"assistant","content":r["reply"]}]
            row=ops.tokenized_example(tok,dict(id=r["id"],messages=full),cfg.max_length)
            n=len(ops.prompt_ids(tok,prompt))
            if row["labels"]!=[-100]*n+tok.encode(r["reply"],add_special_tokens=False)+[tok.eos_token_id]:
                raise ValueError("사용자 부분이 손실에 포함되거나 정답이 잘렸습니다.")
            data[split].append(row)
        assert len(data[split])==audit["counts"][split]["kept"]>0
    return data


def validation(model,tok,rows,batch):
    """문장별 길이 차이를 반영해 정답 토큰 수로 가중 평균한다. 검증 정답은 갱신에 쓰지 않는다."""
    import torch
    total=n=0
    with torch.no_grad():
        for items in ops.batches(rows,batch):
            loss,count=ops.measured_loss(model,tok,items,model.config.quantization_config.bnb_4bit_compute_dtype)
            total+=loss.item()*count
            n+=count
    return total/n


def main():
    import torch
    from safetensors.torch import load_file
    if read(OUT/"protocol.json")!=protocol(inputs()) or not all((OUT/f"{m}.json").is_file() for m in ("A","B","C","B0")):
        raise ValueError("동일 설정의 기준 측정이 필요합니다.")
    cfg=ops.read_config().model_copy(update=dict(description="71305 첫 대화쌍 공감 연구",batch_size=2,
                                                max_length=384,max_new_tokens=80))
    torch.manual_seed(cfg.seed)
    ops.offline()
    tok=ops.tokenizer_for_base()
    data=prepare(tok,cfg)
    RUN.mkdir(parents=True,exist_ok=False)
    result=dict(protocol=file_sha(OUT/"protocol.json"),settings=cfg.model_dump(),source=file_sha(OUT/"pairs/audit.json"),
                code=file_sha(Path(__file__)),base=ops.base_files(),optimizer_steps=0,
                device=torch.cuda.get_device_name(),maximum=max(len(x["labels"]) for rows in data.values() for x in rows),
                counts={s:len(rows) for s,rows in data.items()})
    write_new(RUN/"plan.json",result)
    try:
        model=ops.load_base().eval()
        result["validation_before"]=validation(model,tok,data["validation"],cfg.batch_size)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        start=perf_counter()
        ops.train_adapter(model,tok,data,cfg,RUN,result)
        torch.cuda.synchronize()
        result.update(seconds=perf_counter()-start,allocated_mib=torch.cuda.max_memory_allocated()/2**20,
                      reserved_mib=torch.cuda.max_memory_reserved()/2**20)
        result["adapter"]=ops.fingerprints(RUN/"adapter",ops.ADAPTER_FILES)
        # LoRA B 행렬은 0에서 시작한다. 저장된 파일을 CPU에 다시 읽어 실제 학습 변화를 확인한다.
        weights=load_file(RUN/"adapter/adapter_model.safetensors",device="cpu")
        b=[v for k,v in weights.items() if "lora_B" in k]
        if not b or any(not v.isfinite().all() or not v.count_nonzero() for v in b):
            raise ValueError("갱신된 행렬을 확인할 수 없습니다.")
        log=[json.loads(line) for line in (RUN/"loss.jsonl").read_text().splitlines()]
        result.update(nonzero_B=len(b),validation_after=log[-1]["loss"])
        write_new(RUN/"result.json",result)
        print(result["counts"],result["optimizer_steps"],result["seconds"],result["validation_before"],
              result["validation_after"],result["allocated_mib"])
    except Exception as error:
        write_new(RUN/"failure.json",dict(steps=result["optimizer_steps"],reason=type(error).__name__))
        raise


if __name__=="__main__":
    main()
