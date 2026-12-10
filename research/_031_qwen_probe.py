"""Qwen 로컬 스냅숏의 NF4·LoRA 배치를 점검한다. 입력은 028 합성 행, 출력은 무갱신 계측이다.
07/05 fine tuning_lora 셀 4·7·11·13, 05 fine tuning_Assignment 셀 2·5·8·9의 템플릿·저비트·정답 전용 손실.
"""
import argparse
import json
import os
import time
import unicodedata
from pathlib import Path

from ._021_annotation import validate_prediction
from ._030_travel_compare import BLIND, DRAFT, EXAMPLE, ROOT, decode, grounded_messages, json_text, wire_target

REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
SNAPSHOT = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3-1.7B/snapshots" / REVISION
OUT = ROOT / "data/processed/phase4"
MODELS = ROOT / "data/models/phase4"
LIMIT = 1536


def read_train_dev():
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    train, dev = draft["train"], draft["validation"]
    validate_partitions({"train": train, "validation": dev})
    return train, dev


def validate_partitions(groups):
    """같은 발화·가족의 분할 누출을 검사한다. 학습 명령은 보류 평가 파일을 열지 않는다."""
    def normalized(text):
        return " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    historical = [EXAMPLE]
    historical.extend(json.loads((ROOT / "tests/018_intent_cases.json").read_text(encoding="utf-8"))["cases"])
    for path, keys in (("022_development.json", ("train", "validation")), ("023_final.json", ("final",))):
        old = json.loads((ROOT / "research" / path).read_text(encoding="utf-8"))
        for key in keys:
            historical.extend(old[key])
    historical_families = {r.get("family") or r.get("family_id") for r in historical} - {None}
    texts, ids, families = {normalized(r["text"]) for r in historical}, set(), {}
    for split, rows in groups.items():
        if not rows:
            raise ValueError(f"{split}에 발화가 없습니다.")
        for row in rows:
            text, family = normalized(row["text"]), row["family"]
            if (not text or not family or row["id"] in ids or text in texts
                    or family in historical_families or families.setdefault(family, split) != split):
                raise ValueError(f"{split}의 {row['id']} 발화·ID·가족 중복 또는 누락")
            ids.add(row["id"])
            texts.add(text)


def chat_example(row):
    """근거가 첨부된 압축 표현을 정답으로 내보내기 전에 021로 복원해 원 정답을 대조한다."""
    target = wire_target(row)
    original = validate_prediction(json_text(row["gold"]), row["text"]).model_dump()
    restored = decode(json_text(target), row)
    # 목록 순서가 의미를 갖지 않는 상태만 정렬한다. 변경 연산은 원래 순서를 보존한다.
    if any(sorted(restored["state"][k]) != sorted(v) for k, v in original["state"].items() if k != "context"):
        raise ValueError("SFT 정답의 상태 복원 실패")
    if any(sorted(restored["state"]["context"][k]) != sorted(v) for k, v in original["state"]["context"].items()):
        raise ValueError("SFT 여행 상황 복원 실패")
    if any(original[k] != restored[k] for k in ("mentions", "changes", "uncertainty")):
        raise ValueError("SFT 언급 또는 정정 복원 실패")
    return grounded_messages(row) + [{"role": "assistant", "content": json_text(target)}]


def tensor_batch(torch, tokenizer, row):
    """inference와 같은 비사고 모드 접두사를 쓰고 마지막 assistant 답과 종료 토큰만 지도한다."""
    chat = chat_example(row)
    prompt = tokenizer.apply_chat_template(chat[:-1], tokenize=True, add_generation_prompt=True,
                                           enable_thinking=False)
    ending = tokenizer.encode(chat[-1]["content"] + tokenizer.eos_token, add_special_tokens=False)
    if len(prompt) + len(ending) > LIMIT:
        raise ValueError(f"{row['id']} 수열이 {LIMIT}토큰 초과. 잘린 정답으로 학습할 수 없습니다.")
    ids = torch.tensor([prompt + ending], device="cuda")
    labels = ids.clone()
    labels[:, :len(prompt)] = -100
    return {"input_ids": ids, "attention_mask": torch.ones_like(ids), "labels": labels}, len(ending)


def approved(rows):
    return [r for r in rows if r.get("human_review") == "approved" and r.get("reviewed_by")]


def execute(args):
    if args.mode in {"export", "fit"}:
        raise SystemExit(f"검수 DB의 승인본을 사용하는 명령을 실행하세요: python -m research._041_reviewed_training {args.mode}")
    train, dev = read_train_dev()
    if args.mode == "audit":
        groups = {"train": train, "validation": dev}
        if args.include_final:
            groups["final"] = json.loads(BLIND.read_text(encoding="utf-8"))["final"]
            validate_partitions(groups)
        for split, rows in groups.items():
            for row in rows:
                chat_example(row)
            print(split, len(rows), "families", len({r["family"] for r in rows}), "approved", len(approved(rows)))
        return
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError("새 결과 경로를 사용하세요.")
    if not args.snapshot.is_dir():
        raise FileNotFoundError("이미 확보한 Qwen3-1.7B 스냅숏 디렉터리를 지정하세요.")
    os.environ.update(USE_TF="0", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      TOKENIZERS_PARALLELISM="false")
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    if not torch.cuda.is_available():
        raise RuntimeError("이 배치 점검에는 로컬 CUDA GPU가 필요합니다.")
    torch.manual_seed(42)
    start = time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    free_before, capacity = torch.cuda.mem_get_info()
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(args.snapshot, local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
    model = AutoModelForCausalLM.from_pretrained(args.snapshot, local_files_only=True, dtype=dtype,
                 quantization_config=quant, device_map={"": 0}, attn_implementation="sdpa")
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                           gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0,
                                 target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    trainable = [p for p in model.parameters() if p.requires_grad]
    load_seconds = time.perf_counter() - start
    losses, lengths = [], []
    step_start = time.perf_counter()
    model.train()
    for row in train[:1]:
        batch, completion = tensor_batch(torch, tokenizer, row)
        with torch.autocast("cuda", dtype=dtype):
            loss = model(**batch).loss
        if not torch.isfinite(loss):
            raise ValueError("유한하지 않은 손실")
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(trainable, 1.0, error_if_nonfinite=True).item()
        if norm <= 0:
            raise ValueError("어댑터 기울기가 없습니다.")
        model.zero_grad(set_to_none=True)
        losses.append(float(loss.detach()))
        lengths.append({"id": row["id"], "tokens": batch["input_ids"].shape[1], "completion_tokens": completion})
    torch.cuda.synchronize()
    step_seconds = time.perf_counter() - step_start
    report = {"mode": args.mode, "revision": args.snapshot.name, "gpu": torch.cuda.get_device_name(0),
              "torch": torch.__version__, "cuda": torch.version.cuda, "dtype": str(dtype), "quantization": "NF4",
              "rank": 8, "trainable_parameters": sum(p.numel() for p in trainable), "losses": losses,
              "grad_norm_last": norm, "optimizer_steps": 0, "batches": lengths,
              "validation_loss": None, "adapter": None,
              "load_seconds": load_seconds, "step_seconds": step_seconds, "capacity_bytes": capacity,
              "free_before_bytes": free_before, "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
              "peak_reserved_bytes": torch.cuda.max_memory_reserved()}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json_text(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["audit", "export", "probe", "fit"])
    parser.add_argument("--include-final", action="store_true", help="audit에서만 보류 평가 자료까지 분할·정답 검사")
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    parser.add_argument("--adapter-dir", type=Path, default=MODELS / "qwen-reviewed-adapter")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--steps", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    if args.include_final and args.mode != "audit":
        parser.error("보류 평가 자료는 audit에서만 읽습니다.")
    if not args.output:
        args.output = OUT / ("travel-train.messages.jsonl" if args.mode == "export" else f"qwen-{args.mode}.json")
    execute(args)
