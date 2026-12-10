"""합성 문장에 대한 로컬 비교. 입력은 분할·모델, 출력은 문장별 예측과 계측 JSON이다.
수업 06/07 BERT 셀 2의 토큰화, 07/01 ollama_openllm.py의 로컬 호출, 07/05 LoRA 셀 4의 messages.
"""
import argparse
import json
import os
import statistics
import time
import unicodedata
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from backend._015_intent import MindState, analyze
from backend._016_baseline import ACTIVITIES, CONDITIONS, CONTEXT, EMOTIONS
from ._021_annotation import Annotation, validate_prediction

HERE = Path(__file__).resolve().parent
MODELS = {"qwen": "qwen3:1.7b", "exaone": "sam860/exaone-4.0:1.2b"}
SYSTEM = (
    "Extract travel intent as JSON. state is the speaker's CURRENT resolved travel request; "
    "do not transfer other people's wishes, past moods, or sarcasm into state. "
    "mentions annotate attributed emotions and desired/avoided activities, including negated or other people's. "
    "time is when the feeling or wish holds, not when travel occurs. "
    "changes is only explicit add/withdraw/replace. Preserve other previous slots. "
    "intensity=null unless explicit self-report on a 0-10 scale, including verbatim evidence. "
    "Prefer empty lists to guesses. Use only these Korean labels. Emotions: " + ", ".join(EMOTIONS)
    + ". Activities: " + ", ".join(ACTIVITIES) + ". Conditions: " + ", ".join(CONDITIONS)
    + ". Provide all context keys time/place/budget/transport as Korean string arrays. "
    "Output keys: state {emotions,desired,avoided,required,preferences,context}, "
    "mentions [{kind: emotion/activity,label,subject: self/companion/third_party/unknown,"
    "time: past/present/future/unknown,negated: boolean,intensity: null or {value,evidence}}], "
    "changes [{operation: add/withdraw/replace,from_value,to_value}], "
    "uncertainty: none/ambiguous/possible_irony. Use null for absent edit endpoints."
)


def load_cases(include_final=False):
    """공유 family·문장·ID의 분할 누출과 정답 형식 오류를 추론 전에 확인한다."""
    groups = json.loads((HERE / "022_development.json").read_text(encoding="utf-8"))
    groups = {k: groups[k] for k in ("train", "validation")}
    if include_final:
        groups["final"] = json.loads((HERE / "023_final.json").read_text(encoding="utf-8"))["final"]
    ids, families, texts = set(), {}, {}
    for split, rows in groups.items():
        for row in rows:
            key = " ".join(unicodedata.normalize("NFKC", row["text"]).casefold().split())
            if (row["id"] in ids or families.setdefault(row["family"], split) != split
                    or texts.setdefault(key, split) != split):
                raise ValueError("중복 ID 또는 분할 누출")
            ids.add(row["id"])
            validate_prediction(json.dumps(row["gold"]), row["text"])
            if row["previous"] is not None:
                MindState.model_validate(row["previous"])
    return groups


def messages(row, vocabulary=False):
    """모델은 원문과 이전 상태만 받는다. 정답과 분할 ID는 평가기에 남긴다."""
    payload = {k: row[k] for k in ("text", "previous")}
    instruction = SYSTEM
    if vocabulary:
        instruction += (" Empty state example: " + json.dumps(MindState().model_dump(), ensure_ascii=False)
                        + ". Output empty arrays when unspecified. Travel time records only travel arrangements. "
                        + "Allowed travel context examples: " + json.dumps({k: list(v) for k, v in CONTEXT.items()},
                                                                         ensure_ascii=False)
                        + ". Clock time and won amounts may also be explicit, e.g. 오전 9시 or 20000원 이하.")
    return [{"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]


def sft_lines(train_rows, vocabulary):
    """학습 구획만 messages JSONL로 바꾼다. assistant 답을 user 입력과 분리한다."""
    for row in train_rows:
        answer = {"role": "assistant", "content": json.dumps(row["gold"], ensure_ascii=False)}
        yield json.dumps({"messages": messages(row, vocabulary) + [answer]}, ensure_ascii=False)


def generation_schema(vocabulary):
    """015의 사전 검증이 JSON Schema에 드러나지 않는 항목을 생성기에도 알려 준다."""
    schema = Annotation.model_json_schema()
    if not vocabulary:
        return schema
    definitions = schema["$defs"]
    terms = sorted(ACTIVITIES.keys() | CONDITIONS.keys())
    state = definitions["ExplicitState"]["properties"]
    state["emotions"]["items"]["enum"] = sorted(EMOTIONS)
    state["desired"]["items"]["enum"] = terms
    context = definitions["TravelContext"]
    context["required"] = list(context["properties"])
    for slot in ("place", "transport"):
        context["properties"][slot]["items"]["enum"] = sorted(CONTEXT[slot])
    definitions["Mention"]["properties"]["label"]["enum"] = sorted(EMOTIONS.keys() | ACTIVITIES.keys())
    for slot in ("from_value", "to_value"):
        definitions["Change"]["properties"][slot]["anyOf"] = [{"type": "string", "enum": terms}, {"type": "null"}]
    return schema


def ollama(path, body=None):
    opener = build_opener(ProxyHandler({}))
    data = json.dumps(body).encode() if body is not None else None
    request = Request("http://127.0.0.1:11434/api/" + path, data=data,
                      headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=120) as response:
        return json.load(response)


def bert_predictor(folder, train):
    """훈련 예문의 동결 mBERT 평균 임베딩과 가장 가까운 1개 예문의 감정 목록을 반환한다."""
    os.environ["USE_TF"] = "0"
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from transformers import AutoModel, BertTokenizer
    tokenizer = BertTokenizer.from_pretrained(folder, local_files_only=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModel.from_pretrained(folder, local_files_only=True).to(device).eval()

    @torch.inference_mode()
    def encode(sentences):
        batch = tokenizer(sentences, return_tensors="pt", padding=True, truncation=True,
                          max_length=256).to(device)
        mask = batch.attention_mask.unsqueeze(-1)
        hidden = model(**batch).last_hidden_state
        return torch.nn.functional.normalize((hidden * mask).sum(1) / mask.sum(1))

    anchors = encode([r["text"] for r in train])

    def predict(row):
        index = (encode([row["text"]]) @ anchors.T).argmax().item()
        return {"state": {"emotions": train[index]["gold"]["state"]["emotions"]}}, None
    return predict


def evaluate(name, row, result):
    """지원 항목만 채점한다. JSON 실패도 의미 정확도의 분모에 포함한다."""
    gold = row["gold"]
    state = (result or {}).get("state", {})
    metrics = {}
    slots = ("emotions",) if name == "bert" else ("emotions", "desired", "avoided", "required", "preferences")
    for slot in slots:
        metrics[slot] = result is not None and sorted(state[slot]) == sorted(gold["state"][slot])
    if name != "bert":
        metrics["context"] = result is not None and all(
            sorted(state["context"][k]) == sorted(v) for k, v in gold["state"]["context"].items())
        if gold["changes"] or (result or {}).get("changes"):
            metrics["edits"] = result is not None and result["changes"] == gold["changes"]
    if name in MODELS:
        def signature(items, attr):
            return sorted((m["kind"], m["label"], m[attr]) for m in items)
        for attr in ("subject", "time", "negated"):
            metrics[attr] = result is not None and signature(result["mentions"], attr) == signature(gold["mentions"], attr)
        metrics["uncertainty"] = result is not None and result["uncertainty"] == gold["uncertainty"]
    # 부정된 감정을 긍정하거나 회피한 활동을 희망·일반 선호로 뒤집었는지 별도로 센다.
    denied = [m for m in gold["mentions"] if m["negated"] and (name != "bert" or m["kind"] == "emotion")]
    if denied and result:
        metrics["no_polarity_flip"] = all(m["label"] not in (
            state["emotions"] if m["kind"] == "emotion" else state["desired"] + state["preferences"])
            for m in denied)
    return metrics


def compare(args, groups):
    try:
        import psutil
    except ImportError:
        psutil = None  # 앱 전용 venv에서도 규칙 비교를 실행할 수 있다. 미계측은 null이다.
    start = time.perf_counter()
    metadata = {}
    if args.model == "bert":
        if not args.bert_dir or not args.bert_dir.is_dir():
            raise ValueError("--bert-dir에는 이미 내려받은 mBERT snapshot 경로가 필요합니다.")
        predict = bert_predictor(args.bert_dir, groups["train"])
        metadata["snapshot"] = args.bert_dir.name
    elif args.model in MODELS:
        tag = MODELS[args.model]
        installed = {m["name"]: m["digest"] for m in ollama("tags")["models"]}
        metadata.update(tag=tag, digest=installed[tag], ollama=ollama("version")["version"],
                        protocol="vocabulary-v1" if args.vocabulary else "initial-v1")
        schema = generation_schema(args.vocabulary)
        def predict(row):
            payload = {"model": tag, "messages": messages(row, args.vocabulary), "stream": False,
                       "format": schema, "options": {
                           "temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 700}}
            if args.model == "qwen":
                payload["think"] = False
            response = ollama("chat", payload)
            return response["message"]["content"], response.get("load_duration", 0) / 1e6
    else:
        def predict(row):
            previous = MindState.model_validate(row["previous"]) if row["previous"] else None
            return analyze(row["text"], previous).model_dump(), None

    metadata["setup_ms"] = round((time.perf_counter() - start) * 1000, 2)
    rows = []
    for row in groups[args.split]:
        start = time.perf_counter()
        output, load_ms = predict(row)
        error, parsed = None, output
        json_ok = None
        if args.model in MODELS:
            try:
                json.loads(output)
                json_ok = True
                parsed = validate_prediction(output, row["text"]).model_dump()
            except ValueError as exc:
                json_ok, error, parsed = bool(json_ok), str(exc), None
        entry = {"id": row["id"], "elapsed_ms": round((time.perf_counter()-start)*1000, 3),
                 "load_ms": load_ms, "json_parse": json_ok, "error": error, "output": output,
                 "scores": evaluate(args.model, row, parsed)}
        rows.append(entry)
    if args.model in MODELS:
        metadata["ollama_model_vram_bytes"] = next((m["size_vram"] for m in ollama("ps")["models"]
                                                   if m["name"] == tag), None)
    elif args.model == "bert":
        import torch
        metadata["torch_peak_allocated_bytes"] = torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None
    memory = psutil.Process().memory_info() if psutil else None
    metadata["client_peak_working_set_bytes"] = getattr(memory, "peak_wset", getattr(memory, "peak_rss", None))
    metrics = sorted({k for r in rows for k in r["scores"]})
    summary = {k: [sum(r["scores"].get(k, False) for r in rows), sum(k in r["scores"] for r in rows)] for k in metrics}
    metadata["median_ms"] = statistics.median(r["elapsed_ms"] for r in rows)
    report = {"model": args.model, "split": args.split, "resources": metadata, "summary": summary, "rows": rows}
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=["rules", "bert", *MODELS, "sft"])
    parser.add_argument("--split", choices=["validation", "final"], default="validation")
    parser.add_argument("--bert-dir", type=Path)
    parser.add_argument("--vocabulary", action="store_true", help="개발 분할에서 허용값을 생성 단계에도 제공")
    parser.add_argument("--sft-output", type=Path, help="이전 형식 점검 옵션. 현재 내보내기는 041을 사용")
    args = parser.parse_args()
    if args.model == "sft" or args.sft_output:
        parser.error("사람 승인본 내보내기는 python -m research._041_reviewed_training export 명령을 사용하세요.")
    if args.vocabulary and (args.model not in MODELS or args.split == "final"):
        parser.error("--vocabulary 실험은 생성 모델의 validation에서 사용한다.")
    compare(args, load_cases(include_final=args.split == "final"))
