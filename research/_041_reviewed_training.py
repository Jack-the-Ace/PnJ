"""검수 자료를 JSONL로 고정하고 Qwen3-1.7B QLoRA 학습 및 재로딩을 수행한다.
041 명령은 사람 승인본을 사용한다. 049 실험은 선정 방식을 명시해 같은 학습 함수를 호출한다.
입력은 학습·검증 예문과 040 설정, 출력은 분할별 파일·손실 기록·로컬 어댑터다.
07/05 fine tuning_lora 셀 4·7·11·13, 05 fine tuning_Assignment 셀 2·5·8·9의
채팅 템플릿, LoRA, NF4, completion-only loss를 활용한다. 웹앱 DB와 .env는 읽지 않는다.
"""
import argparse
import gc
import hashlib
import json
import os
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ._030_travel_compare import ROOT, decode, grounded_messages, json_text, sparse_schema
from ._031_qwen_probe import REVISION, SNAPSHOT, chat_example, read_train_dev, validate_partitions

DEFAULT_CONFIG = Path(__file__).with_name("040_qlora.json")
SMOKE_ROW = {"text": "내일은 전시를 보고 싶어요.", "previous": None}
QUEUES = ("train", "candidate", "validation")


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    description: str
    base_revision: Literal["70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"]
    seed: int = Field(ge=0, le=2**32-1)
    epochs: int = Field(gt=0)
    batch_size: int = Field(gt=0)
    learning_rate: float = Field(gt=0)
    weight_decay: float = Field(ge=0)
    max_grad_norm: float = Field(gt=0)
    max_length: int = Field(gt=1)
    rank: int = Field(gt=0)
    alpha: int = Field(gt=0)
    dropout: float = Field(ge=0, lt=1)
    target_modules: list[Literal["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]] = Field(min_length=1)
    gradient_checkpointing: bool
    max_new_tokens: int = Field(gt=0)

    @field_validator("target_modules")
    @classmethod
    def unique_modules(cls, names):
        if len(set(names)) != len(names):
            raise ValueError("LoRA 대상 모듈 이름이 중복됩니다.")
        return names


def read_config(path=DEFAULT_CONFIG):
    return Settings.model_validate_json(Path(path).read_text(encoding="utf-8-sig"))


def protocol_digest():
    """같은 지시·시연·출력 계약을 학습, 재로딩, 전후 비교에서 식별한다."""
    protocol = {"messages": grounded_messages(SMOKE_ROW), "schema": sparse_schema(),
                "version": "grounded-completion-v1", "thinking": False}
    return hashlib.sha256(json.dumps(protocol, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_json(path, payload):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def current_bundle(store):
    """승인 DB의 한 시점에서 양쪽 구획을 읽고, 수정된 사람 정답으로만 메시지를 만든다."""
    queues = store.approved_snapshot(QUEUES)
    records = {"train": [], "validation": []}
    groups = {"train": queues["train"] + queues["candidate"], "validation": queues["validation"]}
    if not all(groups.values()):
        raise ValueError(f"학습·검증 양쪽의 사람 승인이 필요합니다. 학습 {len(groups['train'])}건, 검증 {len(groups['validation'])}건")
    validate_partitions(groups)
    for queue in QUEUES:
        split = "validation" if queue == "validation" else "train"
        for row in sorted(queues[queue], key=lambda item: item["id"]):
            if row["human_review"] != "approved" or not row["reviewed_by"].strip():
                raise ValueError("검수 DB에서 유효한 승인자를 확인할 수 없습니다.")
            record = {k: row[k] for k in ("id", "family", "source_hash", "review_revision", "reviewed_by")}
            records[split].append(dict(record, queue=queue, messages=chat_example(row)))
    return records


def encoded_bundle(store):
    records = current_bundle(store)
    return encode_records(records, "pnj-reviewed-messages-v1")


def encode_records(records, format_name):
    """판본별 출처 표시는 유지하고 두 분할의 파일과 지문을 동일한 방식으로 만든다."""
    files = {split: "".join(json_text(row) + "\n" for row in rows).encode("utf-8") for split, rows in records.items()}
    meta = {"format": format_name, "protocol": protocol_digest(),
            "counts": {k: len(v) for k, v in records.items()},
            "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
    return records, files, meta


def export_bundle(store, destination, *, encode=encoded_bundle):
    """임시 디렉터리에 전체 산출물을 쓴 뒤 한 번에 게시한다. 기존 판본을 보존한다."""
    destination = Path(destination)
    _, files, meta = encode(store)
    if destination.exists():
        raise FileExistsError(f"이미 존재하는 내보내기 경로: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / "bundle"
        stage.mkdir()
        for split, content in files.items():
            (stage / f"{split}.jsonl").write_bytes(content)
        write_json(stage / "manifest.json", meta)
        stage.rename(destination)
    return meta


def checked_bundle(store, path, *, with_manifest=False, encode=encoded_bundle):
    """승인 철회, 원본 수정, export 이후 수동 변경을 검출한 다음 검증된 학습 입력을 반환한다."""
    path = Path(path)
    rows, files, expected = encode(store)
    if json.loads((path / "manifest.json").read_text(encoding="utf-8")) != expected:
        raise ValueError("검수 결정 또는 데이터가 변경되었습니다. 새 디렉터리에 다시 export하세요.")
    for split, contents in files.items():
        if (path / f"{split}.jsonl").read_bytes() != contents:
            raise ValueError(f"{split} 내보내기 파일이 변경되었습니다. 새로 export하세요.")
    return (rows, expected) if with_manifest else rows


def prompt_ids(tokenizer, messages):
    return list(tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                               enable_thinking=False))


def tokenized_example(tokenizer, row, max_length):
    """시연 답변까지 포함한 접두사를 마스킹하고 마지막 정답과 EOS 한 개만 지도한다."""
    messages = row["messages"] if "messages" in row else chat_example(row)
    if messages[-1]["role"] != "assistant":
        raise ValueError("마지막 메시지에 assistant 정답이 필요합니다.")
    prefix = prompt_ids(tokenizer, messages[:-1])
    answer = list(tokenizer.encode(messages[-1]["content"], add_special_tokens=False))
    if not answer or tokenizer.eos_token_id is None:
        raise ValueError("정답 및 EOS 토큰을 확인하세요.")
    if tokenizer.eos_token_id in answer:
        raise ValueError(f"{row['id']}: 정답 본문에 모델의 대화 종료 토큰이 포함되어 있습니다.")
    target = answer + [tokenizer.eos_token_id]
    ids = prefix + target
    if len(ids) > max_length:
        raise ValueError(f"{row['id']}: {len(ids)}토큰이 max_length={max_length}를 초과합니다. 정답을 자르지 않습니다.")
    return {"input_ids": ids, "labels": [-100] * len(prefix) + target}


def collate_examples(examples, pad_id):
    """오른쪽 패딩을 입력에서 숨기고 손실에서도 제외한다. 실제 정답의 EOS는 유지한다."""
    width = max(len(row["input_ids"]) for row in examples)
    batch = {"input_ids": [], "labels": [], "attention_mask": []}
    for row in examples:
        size = len(row["input_ids"])
        padding = width - size
        batch["input_ids"].append(row["input_ids"] + [pad_id] * padding)
        batch["labels"].append(row["labels"] + [-100] * padding)
        batch["attention_mask"].append([1] * size + [0] * padding)
    return batch


def offline():
    os.environ.update(USE_TF="0", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")


def tokenizer_for_base():
    offline()
    from transformers import AutoTokenizer
    if not SNAPSHOT.is_dir():
        raise FileNotFoundError(f"로컬 Qwen 스냅숏을 찾을 수 없습니다: {SNAPSHOT}")
    return AutoTokenizer.from_pretrained(SNAPSHOT, local_files_only=True, trust_remote_code=False)


def load_base():
    """학습과 추론 모두 동일한 로컬 베이스·NF4 설정을 사용한다."""
    offline()
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    if not torch.cuda.is_available():
        raise RuntimeError("NF4 QLoRA 실행에는 CUDA GPU가 필요합니다.")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
    return AutoModelForCausalLM.from_pretrained(SNAPSHOT, local_files_only=True, trust_remote_code=False,
               dtype=dtype, device_map={"": 0}, quantization_config=quant, attn_implementation="sdpa")


def fingerprints(folder, names):
    hashes = {}
    for name in names:
        with (folder / name).open("rb") as handle:
            hashes[name] = hashlib.file_digest(handle, "sha256").hexdigest()
    return hashes


def base_files():
    index = json.loads((SNAPSHOT / "model.safetensors.index.json").read_text(encoding="utf-8"))
    names = {"config.json", "tokenizer_config.json", "tokenizer.json", "model.safetensors.index.json",
             *index["weight_map"].values()}
    return fingerprints(SNAPSHOT, sorted(names))


ADAPTER_FILES = ("adapter_config.json", "adapter_model.safetensors")


def attach_adapter(model, adapter_path):
    """저장한 PEFT 어댑터를 새로 읽은 베이스에 결합하고 추론 모드로 전환한다."""
    from peft import PeftModel
    return PeftModel.from_pretrained(model, adapter_path, local_files_only=True, is_trainable=False).eval()


def load_inference(config, run_dir=None):
    """실험에 쓰는 동일한 베이스 또는 재로딩까지 통과한 어댑터를 불러온다."""
    if run_dir is not None:
        run_dir = Path(run_dir)
        status = json.loads((run_dir / "status.json").read_text(encoding="utf-8"))
        if status["state"] != "ready" or status["revision"] != config.base_revision or status["protocol"] != protocol_digest():
            raise ValueError("완료된 실행의 모델 리비전과 출력 규약을 확인하세요.")
        if status["base_sha256"] != base_files() or status["adapter_sha256"] != fingerprints(run_dir / "adapter", ADAPTER_FILES):
            raise ValueError("저장 이후 베이스 또는 어댑터 파일이 변경되었습니다.")
    tokenizer = tokenizer_for_base()
    model = load_base().eval()
    if run_dir is not None:
        model = attach_adapter(model, run_dir / "adapter")
    return model, tokenizer


def generate_one(model, tokenizer, row, config):
    """학습 전후 같은 접두사·탐욕적 디코딩으로 원문 출력을 얻는다. 평가기는 계약을 별도 검증한다."""
    import torch
    from transformers import GenerationConfig
    ids = prompt_ids(tokenizer, grounded_messages(row))
    if len(ids) + config.max_new_tokens > model.config.max_position_embeddings:
        raise ValueError("입력과 최대 생성 길이의 합이 모델 문맥 상한을 초과합니다.")
    inputs = torch.tensor([ids], device=model.device)
    generation = GenerationConfig(do_sample=False, num_beams=1, max_new_tokens=config.max_new_tokens,
                                  pad_token_id=tokenizer.pad_token_id, eos_token_id=tokenizer.eos_token_id)
    with torch.inference_mode():
        # Qwen의 저장된 샘플링 기본값이 탐욕적 디코딩 설정을 덮어쓰지 않게 한다.
        tokens = model.generate(input_ids=inputs, attention_mask=torch.ones_like(inputs),
                                 generation_config=generation, use_model_defaults=False, use_cache=True)
    return tokenizer.decode(tokens[0, len(ids):].tolist(), skip_special_tokens=True)


def batches(rows, size):
    for i in range(0, len(rows), size):
        yield rows[i:i+size]


def measured_loss(model, tokenizer, examples, dtype):
    import torch
    padded = collate_examples(examples, tokenizer.pad_token_id)
    inputs = {key: torch.tensor(value, device=model.device) for key, value in padded.items()}
    with torch.autocast("cuda", dtype=dtype):
        loss = model(**inputs).loss
    if not torch.isfinite(loss):
        raise ValueError("유한하지 않은 학습·검증 손실")
    return loss, sum(label != -100 for row in padded["labels"] for label in row)


def train_adapter(model, tokenizer, dataset, config, run, status):
    """정답 토큰 손실로 업데이트하고 매 epoch 검증 분할 전체의 토큰 가중 평균을 기록한다."""
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    dtype = model.config.quantization_config.bnb_4bit_compute_dtype
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=config.gradient_checkpointing,
                                           gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(r=config.rank, lora_alpha=config.alpha, lora_dropout=config.dropout,
                           target_modules=config.target_modules, task_type="CAUSAL_LM"))
    parameters = [p for p in model.parameters() if p.requires_grad]
    status["trainable_parameters"] = sum(p.numel() for p in parameters)
    optimizer = torch.optim.AdamW(parameters, lr=config.learning_rate, weight_decay=config.weight_decay)
    scaler = torch.amp.GradScaler("cuda", enabled=dtype == torch.float16, init_scale=1.0)
    train = dataset["train"][:]
    generator = random.Random(config.seed)
    with (run / "loss.jsonl").open("x", encoding="utf-8", buffering=1) as log:
        for epoch in range(1, config.epochs + 1):
            generator.shuffle(train)
            model.train()
            for rows in batches(train, config.batch_size):
                optimizer.zero_grad(set_to_none=True)
                loss, tokens = measured_loss(model, tokenizer, rows, dtype)
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(parameters, config.max_grad_norm, error_if_nonfinite=True)
                scaler.step(optimizer)
                scaler.update()
                status["optimizer_steps"] += 1
                log.write(json_text({"split": "train", "epoch": epoch, "step": status["optimizer_steps"],
                                     "target_tokens": tokens, "loss": loss.detach().item()}) + "\n")
            model.eval()
            numerator, denominator = 0.0, 0
            with torch.inference_mode():
                for rows in batches(dataset["validation"], config.batch_size):
                    loss, tokens = measured_loss(model, tokenizer, rows, dtype)
                    numerator += loss.item() * tokens
                    denominator += tokens
            log.write(json_text({"split": "validation", "epoch": epoch, "step": status["optimizer_steps"],
                                 "target_tokens": denominator, "loss": numerator / denominator}) + "\n")
    model.save_pretrained(run / "adapter", safe_serialization=True)


def smoke_inference(model, tokenizer, config):
    """출력을 생성한 뒤 전송 가능 여부를 별도로 기록한다. 계약 실패도 그대로 보고한다."""
    raw = generate_one(model, tokenizer, SMOKE_ROW, config)
    if not raw.strip():
        raise ValueError("재로딩한 모델이 빈 출력을 반환했습니다.")
    try:
        decode(raw, SMOKE_ROW)
        valid = True
    except ValueError:
        valid = False
    return {"generated_chars": len(raw), "output_sha256": hashlib.sha256(raw.encode()).hexdigest(), "contract_valid": valid}


def check_pipeline(config):
    """028 개발 예문으로 마스크를 대조하고 임시 무학습 어댑터의 저장·복원·추론을 재현한다."""
    offline()
    import torch
    from peft import LoraConfig, get_peft_model
    started = perf_counter()
    tok = tokenizer_for_base()
    train, validation = read_train_dev()
    encoded = []
    for row in train + validation:
        messages = chat_example(row)
        item = tokenized_example(tok, {"id": row["id"], "messages": messages}, config.max_length)
        gold = tok.encode(messages[-1]["content"] + tok.eos_token, add_special_tokens=False)
        boundary = len(item["input_ids"]) - len(gold)
        if item["input_ids"][boundary:] != gold or item["labels"] != [-100] * boundary + gold:
            raise ValueError(f"{row['id']} 정답·EOS 마스크가 템플릿과 다릅니다.")
        encoded.append(item)
    sizes = [len(item["labels"]) for item in encoded]
    padded = collate_examples([encoded[sizes.index(min(sizes))], encoded[sizes.index(max(sizes))]], tok.eos_token_id)
    if any(v != -100 for labels, mask in zip(padded["labels"], padded["attention_mask"])
           for v, present in zip(labels, mask) if not present):
        raise ValueError("패딩이 손실에 포함되었습니다.")
    if not torch.cuda.is_available():
        raise RuntimeError("어댑터 저장·재로딩 점검에는 CUDA GPU가 필요합니다.")
    torch.cuda.reset_peak_memory_stats()
    model = load_base().eval()
    short = config.model_copy(update={"max_new_tokens": min(config.max_new_tokens, 16)})
    torch.manual_seed(config.seed)
    before = generate_one(model, tok, SMOKE_ROW, short)
    scratch = ROOT / ".verification"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="review-qlora-check-", dir=scratch) as temporary:
        adapter = Path(temporary) / "adapter"
        fixture = get_peft_model(model, LoraConfig(r=1, lora_alpha=1, target_modules=["q_proj"], task_type="CAUSAL_LM"))
        fixture.save_pretrained(adapter, safe_serialization=True)
        original = fingerprints(adapter, ADAPTER_FILES)
        del model, fixture
        gc.collect()
        torch.cuda.empty_cache()
        restored = attach_adapter(load_base(), adapter)
        torch.manual_seed(config.seed + 1)
        after = generate_one(restored, tok, SMOKE_ROW, short)
        if not after.strip() or before != after or original != fingerprints(adapter, ADAPTER_FILES):
            raise ValueError("무갱신 어댑터 재로딩 후 파일 또는 탐욕적 생성 결과가 달라졌습니다.")
        report = smoke_inference(restored, tok, config)
    return {"checked_mask_rows": len(sizes), "min_tokens": min(sizes), "max_tokens": max(sizes),
            "eos_token": tok.eos_token_id, "reload_equal": True, "smoke": report, "optimizer_steps": 0,
            "elapsed_seconds": round(perf_counter() - started, 2), "peak_allocated_bytes": torch.cuda.max_memory_allocated()}


def fit(store, bundle, run, config, *, encode=encoded_bundle):
    rows, manifest = checked_bundle(store, bundle, with_manifest=True, encode=encode)
    run = Path(run)
    run.mkdir(parents=True, exist_ok=False)
    status = {"state": "running", "optimizer_steps": 0, "revision": REVISION, "protocol": protocol_digest(),
              "training_data_format": manifest["format"]}
    gpu_metrics = False
    started = perf_counter()
    try:
        write_json(run / "status.json", status)
        write_json(run / "settings.json", config.model_dump())
        write_json(run / "bundle-manifest.json", manifest)
        tokenizer = tokenizer_for_base()
        dataset = {split: [tokenized_example(tokenizer, r, config.max_length) for r in examples]
                   for split, examples in rows.items()}
        import torch
        torch.manual_seed(config.seed)
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
            status.update(gpu=torch.cuda.get_device_name(0), torch_version=str(torch.__version__), cuda=torch.version.cuda)
            gpu_metrics = True
        model = load_base()
        if config.max_length > model.config.max_position_embeddings:
            raise ValueError("설정한 학습 길이가 베이스의 문맥 상한을 초과합니다.")
        status["base_sha256"] = base_files()
        torch.cuda.synchronize()
        train_start = perf_counter()
        train_adapter(model, tokenizer, dataset, config, run, status)
        torch.cuda.synchronize()
        status.update(train_validation_save_seconds=round(perf_counter() - train_start, 3),
                      train_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                      train_peak_reserved_bytes=torch.cuda.max_memory_reserved())
        del model
        gc.collect()
        torch.cuda.empty_cache()
        status["adapter_sha256"] = fingerprints(run / "adapter", ADAPTER_FILES)
        reloaded = attach_adapter(load_base(), run / "adapter")
        status["reload"] = smoke_inference(reloaded, tokenizer, config)
        status["state"] = "ready"
    except KeyboardInterrupt:
        status.update(state="interrupted", reason="사용자가 실행을 중단했습니다.")
        raise
    except Exception as exc:
        import sys
        torch = sys.modules.get("torch")
        oom = isinstance(exc, getattr(torch, "OutOfMemoryError", ()))
        status.update(state="out_of_memory" if oom else "failed", reason=str(exc))
        if oom:
            raise RuntimeError("GPU 메모리가 부족합니다. 기록을 확인하고 배치나 길이를 조정한 뒤 새 경로로 실행하세요.") from exc
        raise
    finally:
        status["elapsed_seconds"] = round(perf_counter() - started, 3)
        if gpu_metrics:
            status.update(peak_allocated_bytes=torch.cuda.max_memory_allocated(), peak_reserved_bytes=torch.cuda.max_memory_reserved())
        write_json(run / "status.json", status)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["export", "fit", "reload", "check"])
    parser.add_argument("--bundle", type=Path, default=ROOT / "data/processed/phase5/reviewed-v1")
    parser.add_argument("--run", type=Path, default=ROOT / "data/models/phase5/qwen-v1")
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "check":
            print(json_text(check_pipeline(read_config(args.config or DEFAULT_CONFIG))))
            return
        if args.mode == "reload":
            cfg = read_config(args.config or args.run / "settings.json")
            model, tok = load_inference(cfg, args.run)
            print(json_text(smoke_inference(model, tok, cfg)))
            return
        from ._035_review_store import ReviewStore
        store = ReviewStore()
        if args.mode == "export":
            print(json_text(export_bundle(store, args.bundle)))
        else:
            print(json_text(fit(store, args.bundle, args.run, read_config(args.config or DEFAULT_CONFIG))))
    except KeyboardInterrupt:
        parser.exit(130, "사용자가 작업을 중단했습니다.\n")
    except Exception as exc:
        parser.exit(1, "작업을 마치지 못했습니다. " + " ".join(str(exc).splitlines()) + "\n")


if __name__ == "__main__":
    main()
