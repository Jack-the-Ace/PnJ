"""선택한 분할의 동일한 정답으로 규칙·학습 전후 Qwen·감정 분류기를 비교한다. 출력은 원문 없는 JSON 보고서다.
07/05 fine tuning_Assignment.ipynb 셀 11의 입력·기대값 대조, 021 계약과 030의 상태·인용 검사를 재사용한다.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from multiprocessing import get_context
from pathlib import Path
import statistics
from time import perf_counter

from backend._015_intent import MindState, analyze
from ._030_travel_compare import BLIND, ROOT, Grounded, canonical_state, decode, flatten, project

GENERATORS = ("qwen-before", "qwen-after")
CLASSIFIERS = tuple(f"{source}-{model}" for source in ("aihub86", "aihub86-extended", "aihub271", "goemotions")
                    for model in ("tfidf", "bert"))
METHODS = ("rules", *GENERATORS, *CLASSIFIERS)


def strict_json(raw):
    """비표준 NaN·Infinity와 중복 키는 정답 평가 전에 거부한다."""
    def checked_pairs(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError("JSON 키 중복")
        return obj
    def bad_constant(value):
        raise ValueError("JSON 값 오류")
    return json.loads(raw, object_pairs_hook=checked_pairs, parse_constant=bad_constant)


def inspect_generated(raw, row):
    """문법·출력 필드·공통 계약·근거 검사를 분리한다. 반려된 예측을 정상 상태로 채우지 않는다."""
    stages = dict(json_syntax=False, wire_fields=False, pnj_contract=False, grounded=False)
    try:
        strict_json(raw)
        stages["json_syntax"] = True
        obj = Grounded.model_validate_json(raw)
        stages["wire_fields"] = True
        canonical_state(obj, row["text"])
        stages["pnj_contract"] = True
        out = decode(raw, row)
        stages["grounded"] = True
        return out, stages
    except ValueError:
        return None, stages


def mention_signature(mentions, fields):
    return sorted(tuple(m[k] for k in fields) for m in mentions)


def score(method, row, out):
    """오답·기권을 전체 일치의 분모에 남긴다. 회피 양성과 불확실 사례의 분모를 따로 계산한다."""
    gold = row["gold"]
    expected = gold["state"]
    valid = out is not None
    actual = out["state"] if valid else {}
    flags = {"emotion_exact": valid and set(actual["emotions"]) == set(expected["emotions"])}
    if len(expected["emotions"]) > 1:
        flags["compound_emotion_exact"] = flags["emotion_exact"]
    values = flatten(actual)
    reference = flatten(expected)
    if method in CLASSIFIERS:
        reference = {v for v in reference if v[0] == "emotions"}
    else:
        for slot in ("desired", "avoided", "preferences", "required"):
            flags[f"{slot}_exact"] = valid and set(actual[slot]) == set(expected[slot])
        flags["context_exact"] = valid and all(set(actual["context"][k]) == set(v)
                                                for k, v in expected["context"].items())
        flags["changes_exact"] = valid and out["changes"] == gold["changes"]
        if gold["changes"]:
            flags["explicit_changes_exact"] = flags["changes_exact"]
        if expected["avoided"]:
            flags["positive_avoid_exact"] = flags["avoided_exact"]
        flags["request_exact"] = valid and values == reference and flags["changes_exact"]
        uncertain = (out.get("uncertainty") != "none" if method in GENERATORS
                     else out.get("status") == "uncertain") if valid else None
        should_defer = gold["uncertainty"] != "none"
        flags["defer_decision"] = valid and uncertain == should_defer
        if should_defer:
            flags["defer_on_uncertain"] = valid and uncertain
        if method in GENERATORS:
            for name, attrs in (("subject", ("kind", "label", "subject")),
                                ("time", ("kind", "label", "time")),
                                ("scope", ("kind", "label", "negated")),
                                ("attribution", ("kind", "label", "subject", "time", "negated"))):
                flags[name] = valid and mention_signature(out["mentions"], attrs) == mention_signature(gold["mentions"], attrs)
            if any(m["negated"] for m in gold["mentions"]):
                flags["scope_on_negated"] = flags["scope"]
            flags["uncertainty_exact"] = valid and out["uncertainty"] == gold["uncertainty"]
            # 강도와 직접 인용한 근거를 포함해 언급 순서만 무시한다.
            serialize = lambda items: sorted(json.dumps(m, sort_keys=True, ensure_ascii=False) for m in items)
            flags["annotation_exact"] = (flags["request_exact"] and flags["uncertainty_exact"]
                                         and serialize(out["mentions"]) == serialize(gold["mentions"]))
    # 잘못 추가한 항목의 범위는 분류기의 경우 감정, 나머지는 현재 상태 전체다.
    extra = sorted(values - reference) if valid else None
    avoid_counts = None
    if method not in CLASSIFIERS and expected["avoided"]:
        got = set(actual.get("avoided", []))
        target = set(expected["avoided"])
        avoid_counts = {"tp": len(got & target), "fp": len(got - target), "fn": len(target - got)}
    return flags, extra, avoid_counts


def excess_annotations(gold, prediction):
    """현재 상태에는 없는 동행인 감정이나 정정도 잘못 덧붙일 수 있어 항목별 초과 개수를 센다."""
    if prediction is None:
        return None
    counts = {}
    for field in ("mentions", "changes"):
        def entries(items):
            return Counter(json.dumps(item, sort_keys=True, ensure_ascii=False) for item in items)
        counts[field] = sum((entries(prediction[field]) - entries(gold[field])).values())
    return counts


def summarize(records):
    yes, total, support = Counter(), Counter(), Counter()
    approved_outputs = excess_rows = excess_values = 0
    for record in records:
        for key, value in record["metrics"].items():
            yes[key] += int(value)
            total[key] += 1
        if record["extra_facts"] is not None:
            approved_outputs += 1
            excess_rows += int(bool(record["extra_facts"]))
            excess_values += len(record["extra_facts"])
        if record["positive_avoid_labels"] is not None:
            support.update(record["positive_avoid_labels"])
    result = {"n": len(records), "correct_total": {key: [yes[key], n] for key,n in total.items()},
              "extra_rows_among_usable": [excess_rows, approved_outputs], "extra_values": excess_values,
              "median_ms": statistics.median(r["ms"] for r in records) if records else None}
    if "avoided_exact" in total:
        tp, fp, fn = (support[k] for k in ("tp","fp","fn"))
        result["positive_avoid"] = {"positive_rows": total["positive_avoid_exact"], "tp": tp, "fp": fp, "fn": fn,
                                    "precision": tp/(tp+fp) if tp+fp else None,
                                    "recall": tp/(tp+fn) if tp+fn else None,
                                    "f1": 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    annotated = [r["extra_annotations"] for r in records if r.get("extra_annotations") is not None]
    if annotated:
        result["extra_annotations_among_usable"] = {
            key: {"rows": sum(a[key] > 0 for a in annotated), "usable_rows": len(annotated),
                  "values": sum(a[key] for a in annotated)} for key in ("mentions", "changes")}
    return result


def reviewed_cases(split, store=None):
    if split == "legacy029":
        return json.loads(BLIND.read_text(encoding="utf-8"))["final"]
    if split == "codex-validation":
        from ._049_ai_experiment import eligible, selection
        rows = [{**e["row"], "gold": e["gold"]} for e in eligible(selection(), "validation")]
        if not rows:
            raise ValueError("AI 실험 검증에 사용할 정답이 없습니다.")
        return rows
    if store is None:
        from ._035_review_store import ReviewStore
        store = ReviewStore()
    rows = store.approved_rows(split)
    if not rows:
        raise ValueError(f"{split}에 사용 가능한 사람 승인 정답이 0건입니다.")
    return rows


def evaluate_model(method, rows, config_path, run_dir):
    """두 Qwen의 로더·프롬프트·디코딩·시간 측정을 공유한다. 준비 시간과 요청 시간을 분리한다."""
    torch_api = None
    init = perf_counter()
    if method in CLASSIFIERS:
        unsupported = ["희망·회피·필수·선호·상황", "주체·시점·부정 범위", "정정", "불확실성 판단", "요청 전체", "JSON 생성 계약"]
    elif method == "rules":
        unsupported = ["언급별 주체·시점·부정 범위", "전체 주석", "JSON 생성 계약"]
    else:
        unsupported = []
    meta = {"method": method, "unsupported": unsupported}
    if method in GENERATORS:
        import torch as torch_api
        from ._041_reviewed_training import generate_one, load_inference, protocol_digest, read_config
        cfg = read_config(config_path)
        model, tokenizer = load_inference(cfg, run_dir if method == "qwen-after" else None)
        meta.update(protocol=protocol_digest(), config=cfg.model_dump(mode="json"), adapter=str(run_dir) if method=="qwen-after" else None)
        def predict(row):
            return inspect_generated(generate_one(model, tokenizer, row, cfg), row)
    elif method == "rules":
        def predict(row):
            previous = MindState.model_validate(row["previous"]) if row["previous"] else None
            return analyze(row["text"], previous).model_dump(), {}
    else:
        from ._027_train_emotions import load_predictor
        source, model_type = method.rsplit("-", 1)
        folder = ROOT / "data/models" / ("phase4-extended" if source.endswith("-extended") else "phase4")
        source = source.removesuffix("-extended")
        classifier = load_predictor(source, model_type, root=folder)
        lang = "en" if source == "goemotions" else "ko"
        rows = [r for r in rows if r["language"] == lang]
        meta.update(source=source, language=lang)
        if model_type == "bert":
            import torch as torch_api
        def predict(row):
            return project(classifier([row["text"]])[0]), {}
    cuda = bool(torch_api and torch_api.cuda.is_available())
    if cuda:
        torch_api.cuda.synchronize()
        torch_api.cuda.reset_peak_memory_stats()
    meta["load_seconds"] = round(perf_counter()-init, 3)
    records = []
    for row in rows:
        start = perf_counter()
        prediction, checks = predict(row)
        if cuda:
            torch_api.cuda.synchronize()
        elapsed_ms = round((perf_counter()-start)*1000, 3)
        flags, extra, counts = score(method, row, prediction)
        records.append({"id": row["id"], "language": row["language"], "ms": elapsed_ms,
                        "metrics": {**checks, **flags}, "extra_facts": extra, "positive_avoid_labels": counts,
                        "extra_annotations": excess_annotations(row["gold"], prediction) if method in GENERATORS else None})
    meta["cuda_peak_allocated_bytes"] = torch_api.cuda.max_memory_allocated() if cuda else None
    try:
        import psutil
        proc = psutil.Process().memory_info()
        meta["process_peak_working_set_bytes"] = getattr(proc, "peak_wset", None)
    except ImportError:
        meta["process_peak_working_set_bytes"] = None
    return {"meta": meta, "summary": summarize(records),
            "per_language": {lang: summarize([r for r in records if r["language"] == lang])
                             for lang in sorted({r["language"] for r in records})}, "rows": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=METHODS, required=True)
    parser.add_argument("--split", choices=("validation","codex-validation","regression","legacy029","final"), default="validation")
    parser.add_argument("--run", type=Path, help="검증·저장이 완료된 041 실행 폴더")
    parser.add_argument("--config", type=Path, default=ROOT/"research/040_qlora.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("이미 존재하는 결과 경로입니다. 새 파일 이름을 선택하세요.")
    if "qwen-after" in args.models and not args.run:
        parser.error("학습 후 모델에는 --run이 필요합니다.")
    try:
        rows = reviewed_cases(args.split)
    except ValueError as exc:
        parser.error(str(exc))
    sample = [{"id": r["id"], "family": r["family"], "text": r["text"], "previous": r["previous"],
               "gold": r["gold"]} for r in rows]
    digest = hashlib.sha256(json.dumps(sample, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    result = {"created_utc": datetime.now(timezone.utc).isoformat(), "dataset": args.split, "fingerprint": digest,
              "source_rows": len(rows), "models": {}}
    for method in dict.fromkeys(args.models):
        # 모델마다 프로세스를 새로 열어 이전 분류기의 Windows 작업 집합과 CUDA 캐시를 섞지 않는다.
        with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
            report = pool.submit(evaluate_model, method, rows, args.config, args.run).result()
        result["models"][method] = report
        print(method, json.dumps(report["summary"], ensure_ascii=False))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
