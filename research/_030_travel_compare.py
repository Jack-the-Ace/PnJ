"""합성 여행 발화에 규칙·분류기·로컬 Qwen을 적용하고 서비스 계약 및 의미를 분리해 평가한다.
07/01 ollama_openllm.py 18–19·38–40행의 로컬 호출과 05 LoRA 셀 4의 messages를 활용한다.
입력은 원문·이전 상태, 출력은 연구용 점수 파일이다. 서비스와 회원 DB에서 호출하지 않는다.
"""
import argparse
import hashlib
import json
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import Field
from backend._015_intent import Contract, MindState, analyze
from backend._016_baseline import ACTIVITIES, CONDITIONS, CONTEXT, EMOTIONS
from ._021_annotation import Annotation, Mention, validate_prediction
from ._024_compare import evaluate, generation_schema, messages, ollama
from backend._015_intent import Change

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "data/pnj/028_travel.json"
BLIND = ROOT / "data/pnj/029_blind.json"
RESULTS = ROOT / "data/processed/phase4/comparisons"
TAG = "qwen3:1.7b"
STATE = ("emotions", "desired", "avoided", "required", "preferences")
CONTEXT_KEYS = ("time", "place", "budget", "transport")
SLOTS = STATE + CONTEXT_KEYS
# 평가 전에 고정한 좁은 대응표. neutral/중립과 매핑 불가능한 native 레이블은 따로 처리한다.
MAPPING = {"행복": "기쁨", "기쁨": "기쁨", "슬픔": "슬픔", "불안": "불안",
           "joy": "기쁨", "sadness": "슬픔", "annoyance": "짜증", "excitement": "설렘",
           "nervousness": "불안", "relief": "평온"}

class Fact(Contract):
    slot: Literal["emotions", "desired", "avoided", "required", "preferences", "time", "place", "budget", "transport"]
    value: str = Field(min_length=1, max_length=40)
    quote: str | None = Field(max_length=1000)


class Grounded(Contract):
    facts: list[Fact] = Field(max_length=100)
    mentions: list[Mention] = Field(max_length=64)
    changes: list[Change] = Field(max_length=32)
    uncertainty: Literal["none", "ambiguous", "possible_irony"]


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def flatten(state):
    """여행 상황까지 (슬롯, 값)으로 펴서 정답 비교와 이전 값 소유 여부에 같은 기준을 쓴다."""
    return {(k, v) for k in SLOTS for v in
            (state.get(k, []) if k in STATE else state.get("context", {}).get(k, []))}


def wire_target(row):
    """SFT 초안은 문장 단위 정답이다. 새 값에는 전체 발화를 약한 근거로 표시한다."""
    previous = flatten(row["previous"] or {})
    gold = row["gold"]
    return {"facts": [{"slot": slot, "value": value, "quote": None if (slot, value) in previous else row["text"]}
                      for slot, value in sorted(flatten(gold["state"]))],
            **{k: gold[k] for k in ("mentions", "changes", "uncertainty")}}


def canonical_state(prediction, text):
    """두 생성 방식에 공통인 021 계약을 검사한다. 근거 문자열의 진위는 별도로 검사한다."""
    state = MindState().model_dump()
    for fact in prediction.facts:
        destination = state if fact.slot in STATE else state["context"]
        destination[fact.slot].append(fact.value)
    out = prediction.model_dump(exclude={"facts"})
    return validate_prediction(json_text({"state": state, **out}), text).model_dump()


def decode(raw, row):
    """명시적 근거 또는 같은 슬롯의 이전 값만 상태로 변환한다. 잘못된 값은 행 전체를 거부한다."""
    prediction = Grounded.model_validate_json(raw)
    inherited = flatten(row["previous"] or {})
    for fact in prediction.facts:
        if fact.quote is None:
            if (fact.slot, fact.value) not in inherited:
                raise ValueError("근거 없이 새 값을 생성함")
        elif not fact.quote.strip() or fact.quote not in row["text"]:
            raise ValueError("인용을 입력에서 찾을 수 없음")
    return canonical_state(prediction, row["text"])


def sparse_schema():
    """공통 계약의 표제어와 형식을 생성기에도 제공한다. 의미 검증은 출력 후 계속 필요하다."""
    schema = Grounded.model_json_schema()
    defs = schema["$defs"]
    values = set(EMOTIONS) | set(ACTIVITIES) | set(CONDITIONS)
    for vocabulary in CONTEXT.values():
        values.update(vocabulary)
    defs["Fact"]["properties"]["value"] = {"anyOf": [
        {"type": "string", "enum": sorted(values)},
        {"type": "string", "pattern": r"^[0-9]{1,9}원( (이하|미만|이상|초과|정도))?$"},
        {"type": "string", "pattern": r"^((오전|오후) )?[0-9]{1,2}시( [0-9]{1,2}분)?$"}]}
    base = generation_schema(True)["$defs"]
    defs["Change"] = base["Change"]
    defs["Mention"]["properties"]["label"] = base["Mention"]["properties"]["label"]
    return schema


INSTRUCTION = (
    "Extract ONLY what the traveler says, using the Korean labels. facts = all resolved current speaker slots. "
    "Each new fact needs a verbatim quote; use null only for a value already in the SAME previous slot. "
    "No stated trip conditions? Leave those facts out. A trip idea is not an emotion. "
    "Do not guess mood from activity or an activity from mood. Attribute reported wishes and feelings to their owner. "
    "mentions includes affirmed and negated emotions/activities, even for other people and other times. "
    "A mention's time is when the wish/feeling holds. The time fact is a travel arrangement. "
    "changes records only an explicit add, withdrawal or replacement. Replacing does not imply lasting avoidance. "
    "intensity is null without an explicit self-rating out of 10. Flag ambiguous or possible_irony when appropriate. "
    "Emotion labels: " + ", ".join(EMOTIONS) + ". Activities: " + ", ".join(ACTIVITIES)
    + ". Conditions: " + ", ".join(CONDITIONS) + ". Context: "
    + json_text({k: list(v) for k, v in CONTEXT.items()}) + ". Respond with JSON only."
)
# 형식 시연용 신작 한 문장. 기존 평가 자료는 이 지시에도 재사용하지 않는다.
EXAMPLE = {"text": "내가 고른 건 전시 관람이야.", "previous": None}
EXAMPLE_OUT = {"facts": [{"slot": "desired", "value": "전시", "quote": "전시 관람"}],
               "mentions": [{"kind": "activity", "label": "전시", "subject": "self", "time": "present",
                             "negated": False, "intensity": None}],
               "changes": [], "uncertainty": "none"}


def grounded_messages(row):
    return [{"role": "system", "content": INSTRUCTION},
            {"role": "user", "content": json_text(EXAMPLE)},
            {"role": "assistant", "content": json_text(EXAMPLE_OUT)},
            {"role": "user", "content": json_text({k: row[k] for k in ("text", "previous")})}]


def slot_scores(model, row, out):
    """형식 거부는 의미 일치 분모에도 남긴다. 근거 없는 추가와 누락은 별도 집계한다."""
    classifier = model not in ("rules", "qwen-v3", "qwen-grounded")
    role = "bert" if classifier else ("rules" if model == "rules" else "qwen")
    scores = evaluate(role, row, out)
    gold = row["gold"]
    if len(gold["state"]["emotions"]) > 1:
        scores["compound_emotions"] = scores["emotions"]
    if any(item["negated"] for item in gold["mentions"]) and role == "qwen":
        scores["negation_scope"] = scores["negated"]
    if not classifier:
        scores["state_exact"] = out is not None and flatten(out["state"]) == flatten(gold["state"])
    extra = None
    if out is not None:
        actual, expected = flatten(out["state"]), flatten(gold["state"])
        if classifier:
            expected = {x for x in expected if x[0] == "emotions"}
        extra = sorted(actual - expected)
    return scores, extra


def project(labels):
    mapped = sorted({MAPPING[x] for x in labels if x in MAPPING})
    if not mapped and set(labels) - {"neutral", "중립"}:
        return None
    return {"state": {"emotions": mapped}}


def audit_contracts(split, destination):
    """이미 생성한 원응답을 재생해 공통 021 계약, 추가 인용 검사 및 의미 오류를 분리한다."""
    file = {"final": BLIND, "validation": DRAFT, "regression": ROOT / "research/022_development.json"}[split]
    rows = json.loads(file.read_text(encoding="utf-8"))["validation" if split == "regression" else split]
    cases = {r["id"]: r for r in rows}
    report = {}
    for model in ("qwen-v3", "qwen-grounded"):
        saved = json.loads((RESULTS / f"{model}-{split}.json").read_text(encoding="utf-8"))
        if saved["meta"]["dataset_sha256"] != hashlib.sha256(file.read_bytes()).hexdigest():
            raise ValueError("저장된 측정 이후 정답 자료가 변경되었습니다.")
        counts, extras = Counter(), Counter()
        for record in saved["rows"]:
            row, raw = cases[record["id"]], record["raw"]
            counts["rows"] += 1
            counts["syntax"] += record["json_parse"] is True
            counts["accepted"] += record["valid"] is True
            try:
                if model == "qwen-grounded":
                    canonical = canonical_state(Grounded.model_validate_json(raw), row["text"])
                else:
                    canonical = validate_prediction(raw, row["text"]).model_dump()
            except ValueError:
                if record["valid"]:
                    raise ValueError("공통 계약 재현 불일치")
                continue
            counts["common_contract"] += 1
            extra = flatten(canonical["state"]) - flatten(row["gold"]["state"])
            counts["extra_before_evidence_filter"] += bool(extra)
            counts["state_exact_before_evidence_filter"] += flatten(canonical["state"]) == flatten(row["gold"]["state"])
            extras.update(slot for slot, value in extra)
        report[model] = {"counts": dict(counts), "extra_facts_by_slot": dict(extras)}
    with destination.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(json_text(report))


def benchmark(model, split, destination, classifier_root=None):
    file = {"final": BLIND, "validation": DRAFT, "regression": ROOT / "research/022_development.json"}[split]
    cases = json.loads(file.read_text(encoding="utf-8"))["validation" if split == "regression" else split]
    if split == "regression":
        cases = [dict(row, language="en" if row["text"].isascii() else "ko") for row in cases]
    meta = {"dataset_sha256": hashlib.sha256(file.read_bytes()).hexdigest(), "model": model, "split": split}
    predictor = None
    if model.startswith("qwen"):
        versions = {m["name"]: m["digest"] for m in ollama("tags")["models"]}
        meta.update(tag=TAG, digest=versions[TAG], ollama=ollama("version")["version"])
        schema = sparse_schema() if model == "qwen-grounded" else generation_schema(True)
    elif model != "rules":
        from ._027_train_emotions import load_predictor
        source, method = model.split("-")
        location = classifier_root or ROOT / "data/models/phase4"
        predictor = load_predictor(source, method, root=location)
        meta["classifier_root"] = str(location)
        cases = [row for row in cases if row["language"] == ("en" if source == "goemotions" else "ko")]
    results = []
    for row in cases:
        start = time.perf_counter()
        parsed, contract_ok, error, native, out = None, None, None, None, None
        if predictor:
            native = predictor([row["text"]])[0]
            out = project(native)
        elif model == "rules":
            prev = MindState.model_validate(row["previous"]) if row["previous"] else None
            out = analyze(row["text"], prev).model_dump()
        else:
            grounded = model == "qwen-grounded"
            chat = grounded_messages(row) if grounded else messages(row, True)
            response = ollama("chat", {"model": TAG, "stream": False, "think": False, "format": schema,
                              "messages": chat, "options": {"temperature": 0, "seed": 42,
                                                             "num_ctx": 4096, "num_predict": 900}})
            raw = response["message"]["content"]
            try:
                json.loads(raw)
                parsed = True
                out = decode(raw, row) if grounded else validate_prediction(raw, row["text"]).model_dump()
                contract_ok = True
            except ValueError as exc:
                parsed, contract_ok, error = bool(parsed), False, str(exc)
        ms = (time.perf_counter() - start) * 1000
        scores, extra = slot_scores(model, row, out)
        results.append({"id": row["id"], "language": row["language"], "ms": round(ms, 3),
                        "json_parse": parsed, "valid": contract_ok, "error": error,
                        "native": native, "output": out, "raw": raw if model.startswith("qwen") else None,
                        "scores": scores, "extra_facts": extra})
    if not results:
        raise ValueError("평가 발화 0건")
    totals = {}
    for group, rows in [("all", results)] + [(lang, [r for r in results if r["language"] == lang]) for lang in ("ko","en")]:
        if not rows:
            continue
        counts, correct = Counter(), Counter()
        for r in rows:
            for key, value in r["scores"].items():
                counts[key] += 1
                correct[key] += int(value)
        totals[group] = {"n": len(rows), "scores": {k: [correct[k], n] for k, n in counts.items()},
                         "parsed": sum(r["json_parse"] is True for r in rows),
                         "approved": sum(r["valid"] is True for r in rows),
                         "extra_rows": sum(bool(r["extra_facts"]) for r in rows),
                         "extra_denominator": sum(r["extra_facts"] is not None for r in rows),
                         "median_ms": round(statistics.median(r["ms"] for r in rows), 3)}
    if model.startswith("qwen"):
        meta["resident_vram_bytes"] = next((m["size_vram"] for m in ollama("ps")["models"] if m["name"] == TAG), None)
    elif model.endswith("-bert"):
        import torch
        meta["torch_peak_bytes"] = torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as fp:
        json.dump({"meta": meta, "summary": totals, "rows": results}, fp, ensure_ascii=False, indent=2)
    print(model, json_text(totals["all"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    classifiers = [f"{source}-{mode}" for source in ("goemotions","aihub271","aihub86") for mode in ("tfidf","bert")]
    parser.add_argument("model", choices=["rules","qwen-v3","qwen-grounded","audit",*classifiers])
    parser.add_argument("--split", choices=["validation","final","regression"], default="validation")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--classifier-root", type=Path, help="감정 분류기 체크포인트의 상위 폴더")
    args = parser.parse_args()
    destination = args.output or RESULTS / f"{args.model}-{args.split}.json"
    if args.model == "audit":
        audit_contracts(args.split, destination)
    else:
        benchmark(args.model, args.split, destination, args.classifier_root)
