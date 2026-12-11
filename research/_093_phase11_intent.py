"""11-C 합성 의도 자료의 근거·분할을 점검한 뒤 040·041과 같은 Qwen QLoRA를 비교한다.

07_오픈소스 LLM 파인튜닝/05 fine tuning_lora.ipynb의 format_messages, chat,
LoraConfig 및 trainer.train() 흐름을 따른다. 입력은 검수본, 출력은 별도 연구용 어댑터와 측정값이다.
03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 셀 22~24(0 기반)의 집계·산점도를 평가 그림에 쓴다.
"""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from time import perf_counter

from backend._015_intent import MindState, analyze
from ._030_travel_compare import ROOT, grounded_messages
from ._031_qwen_probe import chat_example, validate_partitions
from ._035_review_store import fingerprint, normalized, read_json
from ._041_reviewed_training import (
    DEFAULT_CONFIG, encode_records, export_bundle, fit, load_inference, measured_loss,
    prompt_ids, protocol_digest, read_config, tokenized_example,
)
from ._042_reviewed_evaluation import (
    excess_annotations, inspect_generated, score, summarize,
)
from ._049_ai_experiment import human_snapshot, load_verdicts, resolve


SOURCE = ROOT / "data/pnj"
FROZEN = ROOT / "data/processed/phase6/codex-v1"
OUT = ROOT / "data/processed/phase11"
RUN = ROOT / "data/models/phase11/intent-v1"
BUNDLE = OUT / "intent-bundle-v1"


def prior_rows():
    """기존 승인 철회를 존중한다. 지정된 자료만 읽고 봉인 대기함은 열지 않는다."""
    original = read_json(SOURCE / "028_travel.json")
    candidates = read_json(SOURCE / "033_candidates.json")["train"]
    queues = dict(train=original["train"], validation=original["validation"], candidate=candidates)
    original_by_id = {r["id"]: r for rows in queues.values() for r in rows}
    verdicts = load_verdicts(ROOT)
    humans = human_snapshot(ROOT / "data/review/phase5/reviews.sqlite3")
    manifest = read_json(FROZEN / "manifest.json")
    saved = read_json(ROOT / "data/models/phase6/codex-v1/bundle-manifest.json")
    if manifest != saved or manifest["protocol"] != protocol_digest():
        raise ValueError("기존 Qwen 프롬프트·출력 계약 지문이 달라졌어요.")
    records, groups = {}, {}
    for split in ("train", "validation"):
        data = (FROZEN / f"{split}.jsonl").read_bytes()
        if hashlib.sha256(data).hexdigest() != manifest["sha256"][split]:
            raise ValueError(f"6차 {split} 파일이 변경됐어요.")
        records[split] = [json.loads(line) for line in data.splitlines()]
        groups[split] = []
        for record in records[split]:
            key = record["id"]
            row = original_by_id[key]
            queue = record["queue"]
            decision, gold, _ = resolve(row, verdicts[key], humans[queue].get(key))
            if decision != record["review_status"] or decision not in {"ai_reviewed", "human_reviewed"}:
                raise ValueError(f"{key} 검수 상태가 달라졌어요. 해당 학습 판본을 먼저 재검토하세요.")
            sample = {**row, "gold": gold}
            if record["messages"] != chat_example(sample):
                raise ValueError(f"{key}의 현재 검수 정답과 기존 고정본이 달라요.")
            groups[split].append(sample)
    return records, groups


def new_examples(name):
    doc = read_json(SOURCE / name)
    expected = "train" if name == "095_intent_train.json" else "evaluation"
    if doc["format"] != "pnj-phase11-intent-v1" or doc["partition"] != expected:
        raise ValueError("11차 의도 파일 판본 또는 분할이 다릅니다.")
    rows = doc["rows"]
    for row in rows:
        allowed = {"train"} if expected == "train" else {"public_diagnostic", "evaluation"}
        if row["use"] not in allowed or row["language"] not in {"ko", "en"}:
            raise ValueError(f"{row['id']}의 분할 또는 언어를 확인하세요.")
        if row["review_subject"] != "Codex" or row["human_review"] != "not_reviewed":
            raise ValueError(f"{row['id']}의 검수 주체가 다릅니다.")
        if row["previous"]:
            MindState.model_validate(row["previous"])
        chat_example(row)
    return rows


def development_sets():
    records, groups = prior_rows()
    extra = new_examples("095_intent_train.json")
    eval_rows = new_examples("096_intent_eval.json")
    public = read_json(SOURCE / "029_blind.json")["final"]
    diagnostic = [r for r in eval_rows if r["use"] == "public_diagnostic"]
    held = [r for r in eval_rows if r["use"] == "evaluation"]
    groups["train"] = groups["train"] + extra
    groups.update(legacy=public, evaluation=held)
    validate_partitions(groups)
    conversation_splits = {}
    for split, rows in groups.items():
        for row in rows:
            for key in ("conversation_id", "dialogue_id"):
                value = row.get(key)
                if value and conversation_splits.setdefault(normalized(value), split) != split:
                    raise ValueError(f"{row['id']} 대화가 두 분할에 있어요.")
    # 사용자 지정 10문장은 이미 공개된 진단이다. 과거 실습 예문과 겹쳐도 새 평가에 합산하지 않는다.
    training_texts = {normalized(r["text"]) for r in groups["train"]}
    if any(normalized(r["text"]) in training_texts for r in diagnostic):
        raise ValueError("지정 진단문이 학습 자료에 있어요.")
    groups["public_diagnostic"] = diagnostic
    for row in extra:
        records["train"].append(dict(id=row["id"], family=row["family"], review_subject="Codex",
                                     review_status="ai_reviewed", source_hash=fingerprint(row),
                                     messages=chat_example(row)))
    return records, groups


def encode_experiment(_):
    records, _ = development_sets()
    return encode_records(records, "pnj-11c-codex-augmentation-v1")


def audit():
    """가족·문장 정합성과 철회를 먼저 확인하고, 같은 언어의 가까운 문장을 교차 검토할 수 있게 한다."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import linear_kernel
    records, groups = development_sets()
    train = groups["train"]
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(3, 5))
    matrix = vectorizer.fit_transform([r["text"] for r in train])
    comparisons = {}
    for split in ("evaluation", "public_diagnostic", "validation", "legacy"):
        rows = groups[split]
        scores = linear_kernel(vectorizer.transform([r["text"] for r in rows]), matrix)
        comparisons[split] = sorted(
            [dict(id=row["id"], nearest_training_id=train[s.argmax()]["id"],
                  char_cosine=round(float(s.max()), 4)) for row, s in zip(rows, scores)],
            key=lambda x: -x["char_cosine"]
        )
    return {"counts": {s: len(r) for s, r in groups.items()},
            "families": {s: len({x["family"] for x in rows}) for s, rows in groups.items()},
            "effective_reviewers": {s: dict(Counter(x["review_subject"] for x in rows)) for s, rows in records.items()},
            "reference_sha256": {s: fingerprint(rows) for s, rows in groups.items()},
            "nearest_training_text": comparisons}


def predict_batch(model, tokenizer, rows, cfg):
    """[추가 개념] 독립 발화를 왼쪽 패딩해 함께 생성한다. 각 답은 해당 발화의 계약으로 따로 검사한다."""
    import torch
    from transformers import GenerationConfig
    sequences = [prompt_ids(tokenizer, grounded_messages(row)) for row in rows]
    width = max(map(len, sequences))
    if width + cfg.max_new_tokens > model.config.max_position_embeddings:
        raise ValueError("허용 모델 문맥을 넘는 배치입니다.")
    pads = [width - len(ids) for ids in sequences]
    inputs = torch.tensor([[tokenizer.pad_token_id] * n + ids for n, ids in zip(pads, sequences)],
                          device=model.device)
    attention = torch.tensor([[0] * n + [1] * len(ids) for n, ids in zip(pads, sequences)], device=model.device)
    generation = GenerationConfig(do_sample=False, num_beams=1, max_new_tokens=cfg.max_new_tokens,
                                  pad_token_id=tokenizer.pad_token_id, eos_token_id=tokenizer.eos_token_id)
    with torch.inference_mode():
        outputs = model.generate(input_ids=inputs, attention_mask=attention, generation_config=generation,
                                 use_model_defaults=False, use_cache=True)
    return tokenizer.batch_decode(outputs[:, width:].tolist(), skip_special_tokens=True)


def validation_loss(method="qwen-base", keep_ids=None):
    """동일 검증 정답 토큰에서 교차엔트로피를 재측정한다. 파라미터를 바꾸는 연산은 사용하지 않는다."""
    import torch
    records, _ = prior_rows()
    cfg = read_config()
    adapter = {"qwen-base": None, "qwen-phase6": ROOT / "data/models/phase6/codex-v1",
               "qwen-phase11": RUN}[method]
    model, tok = load_inference(cfg, adapter)
    dtype = model.config.quantization_config.bnb_4bit_compute_dtype
    full_loss, full_tokens, clean_loss, clean_tokens, clean_rows = 0.0, 0, 0.0, 0, 0
    with torch.inference_mode():
        for row in records["validation"]:
            encoded = tokenized_example(tok, row, cfg.max_length)
            loss, n = measured_loss(model, tok, [encoded], dtype)
            weighted = loss.item() * n
            full_loss += weighted
            full_tokens += n
            if keep_ids is None or row["id"] in keep_ids:
                clean_loss += weighted
                clean_tokens += n
                clean_rows += 1
    if not clean_tokens:
        raise ValueError("선택한 검증 가족에 남은 정답 토큰이 없습니다.")
    return {"model": method, "validation_rows": len(records["validation"]), "optimizer_steps": 0,
            "target_tokens": full_tokens, "loss": full_loss / full_tokens, "clean_rows": clean_rows,
            "clean_target_tokens": clean_tokens, "clean_loss": clean_loss / clean_tokens}


def sensitivity_groups(grouped):
    """중복 의심 기준에 걸린 가족의 번역과 여러 대화 행을 한꺼번에 제외하고 근거를 기록한다."""
    original = read_json(OUT / "intent-audit.json")
    if original["reference_sha256"]["train"] != fingerprint(grouped["train"]):
        raise ValueError("근접도를 계산한 학습 자료 판본이 다릅니다.")
    excluded = {}
    for split in ("validation", "evaluation"):
        rows = {row["id"]: row for row in grouped[split]}
        if original["reference_sha256"][split] != fingerprint(grouped[split]):
            raise ValueError("근접도와 요청 자료의 판본을 맞춰 주세요.")
        hits = {}
        for near in original["nearest_training_text"][split]:
            if near["char_cosine"] >= 0.40:
                family = rows[near["id"]]["family"]
                hits.setdefault(family, []).append(near)
        excluded[split] = [dict(id=row["id"], family=row["family"], triggers=hits[row["family"]])
                           for row in rows.values() if row["family"] in hits]
    return excluded


def rescore_fixed():
    """추가 훈련 없이 기존 예측을 새 가족 마스크에 대입한다. 6차 파일은 저장된 행별 판정을 사용한다."""
    _, groups = development_sets()
    exclusion = sensitivity_groups(groups)
    prior = read_json(ROOT / "data/processed/phase6/codex-validation.json")
    sample = [{k: row[k] for k in ("id", "family", "text", "previous", "gold")} for row in groups["validation"]]
    digest = hashlib.sha256(json.dumps(sample, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if digest != prior["fingerprint"]:
        raise ValueError("6차 보관 검증 사례와 정답이 현재 판본과 다릅니다.")
    methods = ("rules", "qwen-base", "qwen-phase6", "qwen-phase11")
    report = {"threshold": 0.40, "metric": "training-fitted char tf-idf cosine (3-5 grams)",
              "exclude_whole_family": True, "excluded": exclusion, "scores": {}}
    for split in exclusion:
        target = {r["id"]: r for r in groups[split]}
        excluded_ids = {x["id"] for x in exclusion[split]}
        results = {}
        for method in methods:
            current = OUT / (f"intent-{method}.json" if split == "evaluation" else "intent-validation-phase11.json")
            if split == "validation" and method != "qwen-phase11":
                key = {"qwen-base": "qwen-before", "qwen-phase6": "qwen-after", "rules": "rules"}[method]
                records = prior["models"][key]["rows"]
                protocol = "042 archived single-input flags"
            else:
                pack = read_json(current)["splits"][split]
                if pack["sha256"] != fingerprint(groups[split]):
                    raise ValueError("예측이 다른 분할의 정답을 참조합니다.")
                records = []
                for rec in pack["rows"]:
                    method_key = "rules" if method == "rules" else "qwen-before"
                    flags, extra, counts = score(method_key, target[rec["id"]], rec["prediction"])
                    records.append({**rec, "metrics": {**rec["metrics"], **flags},
                                    "extra_facts": extra, "positive_avoid_labels": counts})
                protocol = "093 fixed v1 predictions, batch 8"
            if len(records) != len(target) or {r["id"] for r in records} != set(target):
                raise ValueError("누락되거나 중복된 예측이 있습니다.")
            retained = [r for r in records if r["id"] not in excluded_ids]
            results[method] = {"source": protocol, "full": summarize(records)["correct_total"],
                               "family_filtered": summarize(retained)["correct_total"],
                               "retained_ids": [r["id"] for r in retained]}
        report["scores"][split] = results
    return report


def compare(method, splits, batch_size, destination, run_path=RUN):
    """모델마다 동일한 입력·정답·수치·생성 설정을 쓴다. 배치 시간과 개별 서비스 지연을 분리한다."""
    if destination.exists():
        raise FileExistsError(destination)
    _, groups = development_sets()
    started = perf_counter()
    model = tok = None
    cfg = read_config()
    if method != "rules":
        import torch
        source = {"qwen-base": None, "qwen-phase6": ROOT / "data/models/phase6/codex-v1",
                  "qwen-phase11": run_path}[method]
        model, tok = load_inference(cfg, source)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    report = {"method": method, "protocol_sha256": protocol_digest(), "generation": cfg.model_dump(),
              "load_s": perf_counter() - started, "batch_size": batch_size, "splits": {}}
    for split in splits:
        rows = groups[split]
        results, elapsed_batches = [], []
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            t0 = perf_counter()
            if model is None:
                predictions = []
                for r in batch:
                    previous = MindState.model_validate(r["previous"]) if r["previous"] else None
                    predictions.append((analyze(r["text"], previous).model_dump(), {}))
                score_method = "rules"
            else:
                raw = predict_batch(model, tok, batch, cfg)
                predictions = [inspect_generated(answer, r) for answer, r in zip(raw, batch)]
                torch.cuda.synchronize()
                score_method = "qwen-before"
            elapsed = (perf_counter() - t0) * 1000
            elapsed_batches.append(elapsed)
            for row, (out, checks) in zip(batch, predictions):
                flags, extra, counts = score(score_method, row, out)
                results.append({"id": row["id"], "language": row["language"], "ms": elapsed / len(batch),
                                "metrics": {**checks, **flags}, "extra_facts": extra,
                                "positive_avoid_labels": counts, "prediction": out,
                                "extra_annotations": excess_annotations(row["gold"], out) if model is not None else None})
        summary = summarize(results)
        # 042의 ms는 단일 입력용이다. 배치 처리량의 역수와 실제 기다린 배치 시간을 별도 필드에 둔다.
        summary.pop("median_ms")
        summary["amortized_ms_per_row"] = sum(elapsed_batches) / len(rows)
        report["splits"][split] = dict(sha256=fingerprint(rows), summary=summary,
                                        batch_latency_ms=elapsed_batches, rows=results)
        print(method, split, summary["correct_total"]["request_exact"], flush=True)
    if model is not None:
        # 병렬 처리량이 좋아져도 실제 고객 한 명의 대기는 다르므로 같은 한 발화를 따로 잰다.
        probe = groups["public_diagnostic"][0]
        t0 = perf_counter()
        answer = predict_batch(model, tok, [probe], cfg)[0]
        torch.cuda.synchronize()
        report["one_request"] = {"id": probe["id"], "elapsed_ms": 1000 * (perf_counter() - t0),
                                 "contract": inspect_generated(answer, probe)[1]}
        report["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    else:
        report["gpu_peak_allocated_bytes"] = None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)


def plot_comparison(destination):
    """[수업 기반] 모델마다 같은 평가 문장을 사용했는지 지문을 대조한 뒤 정확한 건수를 산점도에 적는다."""
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".verification/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    methods = ("rules", "qwen-base", "qwen-phase6", "qwen-phase11")
    names = ("Rules", "Qwen base", "Phase 6 adapter", "Phase 11 adapter")
    results = [read_json(OUT / f"intent-{m}.json")["splits"] for m in methods]
    panels = [("legacy", "request_exact", "Public regression / complete request"),
              ("evaluation", "request_exact", "New scenarios / complete request"),
              ("evaluation", "positive_avoid_exact", "New scenarios with avoidance / exact set"),
              ("evaluation", "explicit_changes_exact", "New scenarios with edits / exact operation")]
    colors = ("#30594a", "#a5603b", "#627a93", "#694d81")
    fig, axes = plt.subplots(2, 2, figsize=(10.8, 6), layout="constrained")
    for ax, (split, key, title) in zip(axes.flat, panels):
        if len({data[split]["sha256"] for data in results}) != 1:
            raise ValueError("서로 다른 평가 판본은 같은 그래프에 표시하지 않아요.")
        for i, data in enumerate(results):
            yes, total = data[split]["summary"]["correct_total"][key]
            pct = 100 * yes / total
            ax.scatter(pct, i, s=68, color=colors[i], zorder=3)
            ax.annotate(f"{yes}/{total}", (pct, i), xytext=(6, 0), textcoords="offset points", va="center")
        ax.set_yticks(range(len(names)), names)
        ax.set_ylim(3.6, -0.6)
        ax.set_xlim(-4, 110)
        ax.set_xticks(range(0, 101, 20))
        ax.set_xlabel("Exact matches (%)")
        ax.grid(axis="x", color="#dce5df")
        ax.set_title(title, loc="left", fontsize=10)
    fig.suptitle("Intent extraction on fixed AI-annotated cases", fontsize=15)
    try:
        with destination.open("xb") as output:
            fig.savefig(output, format="png", dpi=155)
    finally:
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("audit", "train", "compare", "base-loss", "plot",
                                         "sensitivity", "sensitivity-loss"))
    parser.add_argument("--method", choices=("rules", "qwen-base", "qwen-phase6", "qwen-phase11"))
    parser.add_argument("--splits", nargs="+", choices=("legacy", "evaluation", "public_diagnostic", "validation"),
                        default=["legacy", "evaluation", "public_diagnostic"])
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--run", type=Path, default=RUN, help="신규 혹은 재로딩할 11차 전용 어댑터 디렉터리")
    parser.add_argument("--bundle", type=Path, default=BUNDLE, help="11차 전용 학습 자료 판본 디렉터리")
    args = parser.parse_args()
    if args.mode == "train":
        if not args.bundle.exists():
            export_bundle(None, args.bundle, encode=encode_experiment)
        status = fit(None, args.bundle, args.run, read_config(DEFAULT_CONFIG), encode=encode_experiment)
        print(status["state"], status["optimizer_steps"], flush=True)
    elif args.mode in ("audit", "base-loss", "sensitivity", "sensitivity-loss"):
        suffix = f"-{args.method}" if args.mode == "sensitivity-loss" else ""
        dest = args.output or OUT / f"intent-{args.mode}{suffix}.json"
        if dest.exists():
            raise FileExistsError(dest)
        if args.mode == "sensitivity-loss":
            if args.method not in ("qwen-base", "qwen-phase6", "qwen-phase11"):
                parser.error("Qwen 검증 손실을 잴 --method를 지정하세요.")
            _, groups = development_sets()
            excluded = {r["id"] for r in sensitivity_groups(groups)["validation"]}
            result = validation_loss(args.method, {r["id"] for r in groups["validation"]} - excluded)
        elif args.mode == "sensitivity":
            result = rescore_fixed()
        elif args.mode == "audit":
            result = audit()
        else:
            result = validation_loss()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8") as fp:
            json.dump(result, fp, ensure_ascii=False, indent=2)
        print(result.get("counts", result.get("model", str(dest))))
    elif args.mode == "plot":
        plot_comparison(args.output or OUT / "intent-comparison.png")
    else:
        if not args.method or not args.output or args.batch_size <= 0:
            parser.error("비교에는 --method, --output 및 양의 배치 크기가 필요합니다.")
        compare(args.method, args.splits, args.batch_size, args.output, args.run)


if __name__ == "__main__":
    main()
