"""출처별 감정 분류 학습. 026 JSONL을 받아 2개 분류기·평가표를 앱 밖 data/models에 저장한다.
06_NLP/03 한국어 영화 리뷰 감성 분류-kiwi 셀 7·10·14의 TF-IDF·로지스틱 회귀·분리 평가,
06_NLP/07 BERT 문맥기반 검색 의도 분석 셀 2의 토크나이저·분류 헤드를 참고했다.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from time import perf_counter
import unicodedata

os.environ["USE_TF"] = "0"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import joblib
import numpy as np
from safetensors.torch import load_file, save_file
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
import torch
from torch import nn
from transformers import AutoModel, BertTokenizer

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "processed" / "phase4"
MODEL_ROOT = ROOT / "data" / "models" / "phase4"
REVISION = "3f076fdb1ab68d5b2880cb87a0886f315b8146f8"
SNAPSHOT = Path.home() / ".cache/huggingface/hub/models--bert-base-multilingual-cased/snapshots" / REVISION
SEED = 41
MAX_LENGTH = 64
BATCH = 32
EPOCHS = 2
SOURCES = ("aihub271", "goemotions", "aihub86")


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def fresh_test_rows(test_rows, previous_folder, count):
    """이미 본 시험의 ID·대화·정규화 문장을 제외하고, 사전에 정한 시드로 새 대화만 뽑는다."""
    previous_ids = set(json.loads((previous_folder/"selected_ids.json").read_text("utf-8"))["test"])
    prior = [row for row in test_rows if row["id"] in previous_ids]
    if len(prior) != len(previous_ids):
        raise ValueError("기존 시험 행을 모두 찾을 수 없습니다. 같은 전처리 자료인지 확인하세요.")
    def key(row):
        return " ".join(unicodedata.normalize("NFKC", row["text"]).casefold().split())
    used_groups = {row["group"] for row in prior}
    used_texts = {key(row) for row in prior}
    shuffled = sorted(test_rows, key=lambda r: str(r["id"]))
    random.Random(141).shuffle(shuffled)
    selected = []
    for row in shuffled:
        normalized = key(row)
        if row["group"] in used_groups or normalized in used_texts:
            continue
        selected.append(row)
        used_groups.add(row["group"])
        used_texts.add(normalized)
        if len(selected) == count:
            return selected
    raise ValueError("중복을 제외하면 요청한 새 시험 행 수에 못 미칩니다.")


def load_splits(source, train_limit, eval_limit, previous_folder=None):
    """원천별 정제 분할에서 학습 행만 희소 레이블을 일부 우선 표집한다. 시험 분포는 임의로 맞추지 않는다."""
    rows = [json.loads(line) for line in (INPUT / f"{source}.jsonl").read_text(encoding="utf-8").splitlines()]
    grouped = {s: [r for r in rows if r["split"] == s] for s in ("train", "validation", "test")}
    labels = sorted({k for r in grouped["train"] for k in r["labels"]})
    groups = [{r["group"] for r in sub} for sub in grouped.values()]
    if any(groups[a] & groups[b] for a, b in [(0, 1), (0, 2), (1, 2)]):
        raise ValueError("학습·검증·시험에 같은 대화 그룹이 있습니다.")
    for i, (name, items) in enumerate(grouped.items()):
        if not items:
            raise ValueError(f"{source}의 {name}에 행이 없습니다.")
        if previous_folder is not None and name == "test":
            grouped[name] = fresh_test_rows(items, previous_folder, eval_limit)
            continue
        shuffled = sorted(items, key=lambda r: str(r["id"]))
        random.Random(SEED+i).shuffle(shuffled)
        if name != "train":
            grouped[name] = shuffled[:eval_limit]
            continue
        # 단일 분류는 학습 표본 절반까지 균등 배분한다. 다중 레이블은 희소 감정의 최소 지지도를 확보한다.
        minimum = min(20, train_limit // (2 * len(labels))) if source == "goemotions" else train_limit // (2 * len(labels))
        by_label = {k: [r for r in shuffled if k in r["labels"]] for k in labels}
        selected = {}
        for k in sorted(labels, key=lambda k: len(by_label[k])):
            for record in by_label[k][:minimum]:
                selected[record["id"]] = record
        for record in shuffled:
            if len(selected) >= train_limit:
                break
            selected.setdefault(record["id"], record)
        grouped[name] = list(selected.values())
    return labels, grouped


def targets(rows, labels):
    """감정 정답만 multi-hot 벡터로 바꾼다. 여행 활동에는 정답을 생성하지 않는다."""
    indexes = {name: i for i, name in enumerate(labels)}
    result = np.zeros((len(rows), len(labels)), dtype=np.int64)
    for i, row in enumerate(rows):
        if not row["labels"]:
            raise ValueError("감정 미주석 행이 있습니다.")
        for label in row["labels"]:
            result[i, indexes[label]] = 1
    return result


class EmotionBert(nn.Module):
    """기존 다국어 인코더의 위쪽 두 층과 새 감정 헤드만 학습한다."""
    def __init__(self, folder, num_labels):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(folder, local_files_only=True, add_pooling_layer=False)
        self.encoder.requires_grad_(False)
        for layer in self.encoder.encoder.layer[-2:]:
            layer.requires_grad_(True)
        self.dropout = nn.Dropout(0.1)
        self.classifier = nn.Linear(self.encoder.config.hidden_size, num_labels)

    def forward(self, input_ids, attention_mask):
        encoded = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(encoded.dtype)
        mean = (encoded * mask).sum(dim=1) / mask.sum(dim=1).clamp_min(1)
        return self.classifier(self.dropout(mean))


def encode(tokenizer, texts, max_length=MAX_LENGTH):
    # 고정 상한만 정하고, 실제 GPU 배치에서는 가장 긴 유효 문장까지만 전송한다.
    encoded = tokenizer(texts, truncation=True, padding="max_length", max_length=max_length, return_tensors="pt")
    return encoded["input_ids"], encoded["attention_mask"]


def logits_batch(model, encoded, indices, device):
    ids, masks = (array[indices] for array in encoded)
    length = int(masks.sum(1).max())
    return model(ids[:, :length].to(device), masks[:, :length].to(device))


def bert_scores(model, encoded, device, multi):
    model.eval()
    outputs = []
    with torch.inference_mode():
        for start in range(0, len(encoded[0]), BATCH):
            logits = logits_batch(model, encoded, slice(start, start+BATCH), device)
            probs = logits.sigmoid() if multi else logits.softmax(dim=1)
            outputs.append(probs.cpu().numpy())
    return np.vstack(outputs)


def fit_bert(folder, train_x, y, multi, device):
    """정답 체계에 맞게 BCE 또는 교차 엔트로피를 적용한다. 고정된 아래층에는 드롭아웃도 끈다."""
    model = EmotionBert(folder, y.shape[1]).to(device)
    eligible = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW([
        {"params": model.encoder.encoder.layer[-2:].parameters(), "lr": 4e-5},
        {"params": model.classifier.parameters(), "lr": 5e-4},
    ], weight_decay=0.01)
    if multi:
        positive = y.sum(0).clip(1)
        weights = np.sqrt((len(y)-positive) / positive).clip(1, 8)
        loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(weights, dtype=torch.float32, device=device))
        answers = torch.tensor(y, dtype=torch.float32)
    else:
        loss_fn = nn.CrossEntropyLoss()
        answers = torch.tensor(y.argmax(1), dtype=torch.long)
    losses = []
    for epoch in range(EPOCHS):
        model.train()
        model.encoder.eval()
        for layer in model.encoder.encoder.layer[-2:]:
            layer.train()
        total = 0.0
        for ix in torch.randperm(len(y), generator=torch.Generator().manual_seed(SEED+epoch)).split(BATCH):
            optimizer.zero_grad(set_to_none=True)
            logits = logits_batch(model, train_x, ix, device)
            loss = loss_fn(logits, answers[ix].to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(eligible, 1.0)
            optimizer.step()
            total += loss.detach().item() * len(ix)
        losses.append(total/len(y))
    return model, losses


def decisions(probs, multi, threshold):
    if multi:
        return (probs >= threshold).astype(np.int64)
    return np.eye(probs.shape[1], dtype=np.int64)[probs.argmax(1)]


def choose_threshold(y, probs, multi):
    """검증 구획 micro-F1으로 단일 전역 임계값을 고른다. 단일 분류는 argmax만 적용한다."""
    if not multi:
        return None
    options = np.arange(0.10, 0.86, 0.05).round(2).tolist()
    return max(options, key=lambda cut: (f1_score(y, decisions(probs, True, cut), average="micro", zero_division=0), cut))


def metrics(y, pred, labels):
    precision, recall, f1, support = precision_recall_fscore_support(y, pred, average=None, zero_division=0)
    report = {"exact_accuracy": float(accuracy_score(y, pred))}
    for avg in ("micro", "macro"):
        p, r, f, _ = precision_recall_fscore_support(y, pred, average=avg, zero_division=0)
        report[avg] = {"precision": float(p), "recall": float(r), "f1": float(f)}
    report["class"] = {label: {"support": int(support[i]), "precision": float(precision[i]),
                               "recall": float(recall[i]), "f1": float(f1[i]),
                               "fp": int(((y[:,i]==0) & (pred[:,i]==1)).sum()),
                               "fn": int(((y[:,i]==1) & (pred[:,i]==0)).sum())}
                       for i, label in enumerate(labels)}
    return report


def prediction_labels(array, labels):
    return [[labels[i] for i in np.flatnonzero(row)] for row in array]


def train(source, folder, out, train_limit, eval_limit, max_length=MAX_LENGTH, previous_folder=None):
    from importlib.metadata import version
    labels, rows = load_splits(source, train_limit, eval_limit, previous_folder)
    multi = source == "goemotions"
    y = {split: targets(items, labels) for split, items in rows.items()}
    if not multi and any(np.any(a.sum(1) != 1) for a in y.values()):
        raise ValueError("단일 레이블 원천에 복수 레이블이 있습니다.")
    texts = {split: [r["text"] for r in items] for split, items in rows.items()}
    torch.manual_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    with (folder/"model.safetensors").open("rb") as weights:
        base_hash = hashlib.file_digest(weights, "sha256").hexdigest()
    metadata = {"source": source, "labels": labels, "multi": multi, "seed": SEED, "base": folder.name,
                "base_safetensors_sha256": base_hash,
                "counts": {k:len(items) for k,items in rows.items()}, "thresholds": {},
                "label_counts": {k:dict(zip(labels,values.sum(axis=0).tolist(),strict=True)) for k,values in y.items()},
                "max_length": max_length, "batch_size": BATCH, "epochs": EPOCHS,
                "device": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
                "versions": {k:version(k) for k in ("torch","transformers","scikit-learn","numpy","safetensors")}}
    save_json(out/"selected_ids.json", {k:[r["id"] for r in v] for k,v in rows.items()})
    results = {}
    for name in ("tfidf", "bert"):
        started = perf_counter()
        if name == "tfidf":
            base = LogisticRegression(C=3, max_iter=150, random_state=SEED)
            estimator = OneVsRestClassifier(base) if multi else base
            model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2,4), sublinear_tf=True,
                                                   max_features=25000, dtype=np.float32), estimator)
            model.fit(texts["train"], y["train"] if multi else y["train"].argmax(1))
            joblib.dump(model, out/"tfidf.joblib")
            def score(split):
                return model.predict_proba(texts[split])
            resources = {"gpu_peak_bytes": 0}
        else:
            if device == "cuda":
                torch.cuda.reset_peak_memory_stats()
                torch.set_float32_matmul_precision("high")
            tokenizer = BertTokenizer.from_pretrained(folder, local_files_only=True)
            train_x = encode(tokenizer, texts["train"], max_length)
            model, losses = fit_bert(folder, train_x, y["train"], multi, device)
            delta = {k:v.detach().cpu().contiguous() for k,v in model.named_parameters() if v.requires_grad}
            save_file(delta, str(out/"bert-trainable.safetensors"))
            metadata["trainable_parameters"] = sum(v.numel() for v in delta.values())
            metadata["total_parameters"] = sum(p.numel() for p in model.parameters())
            def score(split):
                return bert_scores(model, encode(tokenizer, texts[split], max_length), device, multi)
            resources = {"train_loss_by_epoch": losses,
                         "gpu_peak_bytes": torch.cuda.max_memory_allocated() if device == "cuda" else None}
        resources["train_and_save_seconds"] = perf_counter()-started
        stats = {}
        for split in ("validation","test"):
            t0 = perf_counter()
            p = score(split)
            elapsed = perf_counter()-t0
            if split == "validation":
                cut = choose_threshold(y[split], p, multi)
                metadata["thresholds"][name] = cut
            pred = decisions(p, multi, cut)
            stats[split] = metrics(y[split], pred, labels)
            stats[split]["batch_eval_ms_per_row"] = 1000*elapsed/len(pred)
            save_json(out/f"{name}-{split}-predictions.json", [
                {"id":r["id"], "gold":r["labels"], "predicted":got} for r,got in
                zip(rows[split], prediction_labels(pred, labels), strict=True)])
        stats["resources"] = resources
        results[name] = stats
        print(source, name, "test", stats["test"]["exact_accuracy"], stats["test"]["micro"], flush=True)
    save_json(out/"metadata.json", metadata)
    save_json(out/"metrics.json", results)
    if previous_folder is not None:
        # 첫 모델의 시험 성적은 그대로 보존하고 새 표본에 대한 예측만 별도 파일에 남긴다.
        del model
        prior_metrics = {}
        for method in ("tfidf", "bert"):
            predict = load_predictor(source, method, root=previous_folder.parent, bert_dir=folder, device=device)
            start = perf_counter()
            predicted = predict(texts["test"])
            elapsed = perf_counter() - start
            matrix = np.array([[int(label in values) for label in labels] for values in predicted])
            prior_metrics[method] = metrics(y["test"], matrix, labels)
            prior_metrics[method]["batch_eval_ms_per_row"] = 1000 * elapsed / len(predicted)
            save_json(out/f"previous-{method}-test-predictions.json", [
                {"id":r["id"], "gold":r["labels"], "predicted":got}
                for r,got in zip(rows["test"], predicted, strict=True)])
        save_json(out/"fresh-panel.json", {"source":source, "new_test_seed":141,
                  "previous":prior_metrics, "extended":{k:v["test"] for k,v in results.items()}})


def load_predictor(source, method, *, root=MODEL_ROOT, bert_dir=SNAPSHOT, device=None):
    """로컬 학습 결과를 읽고 텍스트 목록 → 원천 감정 레이블 목록 함수를 제공한다. 앱·DB에는 접근하지 않는다."""
    if source not in SOURCES or method not in {"tfidf","bert"}:
        raise ValueError("지원하지 않는 원천 또는 방법")
    location = Path(root)/source
    meta = json.loads((location/"metadata.json").read_text(encoding="utf-8"))
    labels, multi, cut = meta["labels"], meta["multi"], meta["thresholds"][method]
    if method == "tfidf":
        # 이 프로젝트에서 직접 만든 joblib만 연다.
        pipeline = joblib.load(location/"tfidf.joblib")
        score = pipeline.predict_proba
    else:
        if Path(bert_dir).name != meta["base"]:
            raise ValueError("학습 당시 원본 모델 리비전과 다릅니다.")
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        tokenizer = BertTokenizer.from_pretrained(bert_dir, local_files_only=True)
        model = EmotionBert(bert_dir, len(labels))
        state = load_file(str(location/"bert-trainable.safetensors"))
        if set(state) != {k for k,v in model.named_parameters() if v.requires_grad}:
            raise ValueError("학습 가중치 목록 불일치")
        model.load_state_dict(state, strict=False)
        model.to(device).eval()
        def score(texts):
            return bert_scores(model, encode(tokenizer, texts, meta["max_length"]), device, multi)
    def predict(texts):
        if not texts:
            return []
        return prediction_labels(decisions(score(texts), multi, cut), labels)
    return predict


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=SOURCES)
    parser.add_argument("--bert-dir", type=Path, default=SNAPSHOT)
    parser.add_argument("--output-root", type=Path, default=MODEL_ROOT)
    parser.add_argument("--train-limit", type=int, default=1536)
    parser.add_argument("--eval-limit", type=int, default=384)
    parser.add_argument("--max-length", type=int, default=MAX_LENGTH)
    parser.add_argument("--compare-previous-root", type=Path,
                        help="이 위치에 보존된 기존 모델과 대화가 겹치지 않는 새 시험 행에서 비교")
    args = parser.parse_args()
    if args.train_limit < 28 or args.eval_limit < 1:
        parser.error("학습 한도는 28 이상, 평가 한도는 1 이상이어야 합니다.")
    if not 4 <= args.max_length <= 512:
        parser.error("mBERT 토큰 상한은 4~512로 지정하세요.")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    args.output_root.mkdir(parents=True, exist_ok=True)
    destination = args.output_root/args.source
    if destination.exists():
        parser.error("같은 학습 결과가 이미 있습니다. 새 --output-root를 지정하세요.")
    with TemporaryDirectory(dir=args.output_root) as run:
        staged = Path(run)/args.source
        staged.mkdir()
        previous = args.compare_previous_root/args.source if args.compare_previous_root else None
        train(args.source, args.bert_dir, staged, args.train_limit, args.eval_limit, args.max_length, previous)
        staged.rename(destination)
