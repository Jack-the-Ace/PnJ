"""11-B 감정 분류 실험. 출처별 정제 발화와 기존 분류기를 읽고 같은 표본의 비교표를 저장한다.

수업 참조: 06_NLP/03 한국어 영화 리뷰 감성 분류-kiwi 셀 7·14의 TF-IDF와 학습·평가,
07 BERT 문맥기반 검색 의도 분석 셀 2의 분류 모델. 027의 로컬 mBERT 복원을 재사용한다.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from time import perf_counter
import unicodedata

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

from research import _027_train_emotions as previous


ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/processed/phase11/clean"
SOURCE = ("aihub86", "aihub271", "goemotions", "kote")
SEED = 9114
PROBES = {
    "ko": [
        "피곤하지만 신나게 춤추고 싶어요.", "친구는 우울하대요. 저는 오늘 기뻐요.",
        "어제는 우울했는데 오늘은 기분이 좋아요.", "끝나서 홀가분하면서도 아쉽네요.",
        "지금 무슨 기분인지 잘 모르겠어요.", "혼자 저녁을 먹으면 외롭고 걱정돼요.",
    ],
    "en": [
        "My friend feels sad. I feel happy for the first time today.",
        "I was terrified yesterday but I feel relieved now.",
        "I feel grateful and sad at the same time.", "I can't tell how I feel.",
    ],
}


def read_rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def normal(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def audited_splits(rows):
    """입력 파일에 잘못된 구획, 빈 정답, 문장·대화의 구획 중복이 있으면 학습 전에 중단한다."""
    grouped = {split: [] for split in ("train", "validation", "test")}
    ownership = {}
    ids = set()
    for row in rows:
        split = row["split"]
        if (not normal(row["text"]) or not row["labels"] or row["id"] in ids
                or not row["group"] or len(row["labels"]) != len(set(row["labels"]))):
            raise ValueError("감정 정답·식별자·본문을 확인하세요.")
        ids.add(row["id"])
        for key in (("group", row["group"]), ("text", normal(row["text"]))):
            if ownership.setdefault(key, split) != split:
                raise ValueError("구획에 걸쳐 재사용된 대화 또는 본문")
        grouped[split].append(row)
    if not all(grouped.values()):
        raise ValueError("학습·검증·시험 모두 필요합니다.")
    return grouped


def previous_directories(source):
    if source == "kote":
        return []
    roots = [previous.MODEL_ROOT / source]
    if source == "aihub86":
        roots.append(ROOT / "data/models/phase4-extended/aihub86")
    return roots


def past_exposure(source, directories):
    """이전 분류기 학습·튜닝·공개 시험에서 본 행과 같은 그룹/문장을 새 비교 표본에서 뺀다."""
    if not directories:
        return set(), set(), set()
    seen_ids = set()
    for directory in directories:
        recorded = json.loads((directory / "selected_ids.json").read_text(encoding="utf-8"))
        for identifiers in recorded.values():
            seen_ids.update(identifiers)
    seen = [r for r in read_rows(previous.INPUT / f"{source}.jsonl") if r["id"] in seen_ids]
    if len(seen) != len(seen_ids):
        raise ValueError("이전 모델의 실제 표본 ID를 원천에 대조하지 못했습니다.")
    return seen_ids, {r["group"] for r in seen}, {normal(r["text"]) for r in seen}


def human_turns_86():
    """026에서 여러 발화를 이어 붙인 세션을 원본 ID로 찾아 개별 발화 노출까지 대조한다."""
    turns = {}
    for split in ("Training", "Validation"):
        files = list((ROOT / "data/external/AI_Hub_감성대화").rglob(f"*감성대화*{split}.json"))
        if len(files) != 1:
            raise ValueError("86 원천 JSON을 하나로 특정할 수 없습니다.")
        with files[0].open(encoding="utf-8-sig") as stream:
            for i, record in enumerate(json.load(stream), 1):
                fields = record["talk"]["content"]
                turns[f"{split}-{i}"] = {normal(fields[k]) for k in ("HS01", "HS02", "HS03") if fields.get(k)}
    return turns


def prepare_panel(source, grouped, directories, eval_size):
    """동일 평가 ID를 학습 전에 고정한다. 이전 모델에 노출된 행은 비교 대상 전체에서 뺀다."""
    ids, groups, texts = past_exposure(source, directories)
    turns = human_turns_86() if source == "aihub86" else {}
    previous_turns = {t for key in ids for t in turns.get(key, ())}
    panels, counts = {}, {}
    for i, split in enumerate(("train", "validation", "test")):
        before = grouped[split]
        keep = before
        if split != "train":
            keep = [
                r for r in before if r["id"] not in ids and r["group"] not in groups
                and normal(r["text"]) not in texts and not previous_turns.intersection(turns.get(r["id"], ()))
            ]
        shuffled = sorted(keep, key=lambda row: str(row["id"]))
        random.Random(SEED + i).shuffle(shuffled)
        panels[split] = shuffled if split == "train" else shuffled[:eval_size]
        if not panels[split]:
            raise ValueError("노출 자료 제거 후 남는 평가 표본이 없습니다.")
        counts[split] = {"clean": len(before), "excluded_previous_exposure": len(before) - len(keep)}
    return panels, counts


def class_names(source, labels):
    if source != "kote":
        return dict(zip(labels, labels, strict=True))
    # [추가 개념] 배포 README의 44개 이름을 데이터의 숫자 ID에 연결한다. 예제 코드는 실행하지 않는다.
    readme = (ROOT / "data/external/KOTE-main/README.md").read_text(encoding="utf-8")
    start = readme.index("['불평/불만'")
    names = ast.literal_eval(readme[start:readme.index("]", start) + 1])
    if len(names) != 44 or set(map(int, labels)) != set(range(44)):
        raise ValueError("KOTE 원본 범주에 변화가 있습니다.")
    return {key: names[int(key)] for key in labels}


def score_report(gold, pred, labels, names, multi):
    shown = [names[label] for label in labels]
    result = previous.metrics(gold, pred, shown)
    if multi:
        mask = gold.sum(axis=1) > 1
        result["multiple_gold_count"] = int(mask.sum())
        if mask.any():
            subset = previous.metrics(gold[mask], pred[mask], shown)
            result["multiple_gold_exact"] = subset["exact_accuracy"]
            result["multiple_gold_micro_f1"] = subset["micro"]["f1"]
    else:
        result["confusion_rows_gold"] = confusion_matrix(
            gold.argmax(1), pred.argmax(1), labels=list(range(len(labels)))
        ).tolist()
    return result


def mean_loss(gold, probs, multi):
    """원천별로 단일 범주 교차엔트로피 또는 레이블별 BCE를 계산한다. 정규화 벌점은 별도다."""
    p = np.clip(np.asarray(probs, dtype=np.float64), 1e-12, 1 - 1e-12)
    if multi:
        return float(-(gold * np.log(p) + (1 - gold) * np.log1p(-p)).mean())
    return float(-(gold * np.log(p)).sum(axis=1).mean())


def run_previous(source, directory, panels, labels, names, multi):
    gold = previous.targets(panels["test"], labels)
    texts = [r["text"] for r in panels["test"]]
    stats = {}
    for name in ("tfidf", "bert"):
        predict = previous.load_predictor(source, name, root=directory.parent, device="cpu")
        predict(texts[:2])
        started = perf_counter()
        result = predict(texts)
        elapsed = perf_counter() - started
        pred = np.asarray([[int(label in found) for label in labels] for found in result])
        stats[name] = score_report(gold, pred, labels, names, multi)
        stats[name]["warm_batch_ms_per_row"] = 1000 * elapsed / len(texts)
    return stats


def fit_candidate(panels, labels, names, multi, limit, out, probes):
    """올바른 원천의 학습에만 fit한다. 두 실험은 같은 파라미터와 고정된 표본 순서를 쓴다."""
    train = panels["train"][:limit]
    rows = {**panels, "train": train}
    texts = {k: [r["text"] for r in v] for k, v in rows.items()}
    gold = {k: previous.targets(v, labels) for k, v in rows.items()}
    if not np.all(gold["train"].sum(0)) or (not multi and not np.all(gold["train"].sum(1) == 1)):
        raise ValueError("학습 표본의 클래스 지지도를 확인하세요.")
    classifier = LogisticRegression(C=3, max_iter=200, random_state=SEED, tol=1e-4)
    if multi:
        classifier = OneVsRestClassifier(classifier)
    pipe = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True,
                        max_features=25000, dtype=np.float32), classifier,
    )
    started = perf_counter()
    pipe.fit(texts["train"], gold["train"] if multi else gold["train"].argmax(1))
    fit_seconds = perf_counter() - started
    heads = classifier.estimators_ if multi else [classifier]
    iterations = [int(h.n_iter_[0]) for h in heads]
    if any(n >= classifier.get_params(deep=True).get("max_iter", 200) for n in iterations):
        raise RuntimeError("지정한 최적화 반복 상한에 도달했습니다.")
    nonzero = sum(int(np.count_nonzero(h.coef_)) for h in heads)
    if not nonzero or not min(iterations):
        raise RuntimeError("분류기의 가중치 갱신을 확인하지 못했습니다.")
    loss = {}
    for split in ("train", "validation"):
        zero = 0.5 if multi else 1 / len(labels)
        p = pipe.predict_proba(texts[split])
        loss[split] = {"zero_logits": mean_loss(gold[split], np.full(p.shape, zero), multi),
                       "fitted": mean_loss(gold[split], p, multi)}
    cut = previous.choose_threshold(gold["validation"], p, multi)
    probe_p = pipe.predict_proba(probes)
    probe_y = previous.decisions(probe_p, multi, cut)
    joblib.dump({"pipeline": pipe, "labels": labels, "threshold": cut, "multi": multi}, out)
    restored = joblib.load(out)
    same = np.allclose(probe_p, restored["pipeline"].predict_proba(probes), atol=1e-12, rtol=0)
    if not same:
        raise RuntimeError("저장 후 실제 추론 확률이 다릅니다.")
    started = perf_counter()
    p = restored["pipeline"].predict_proba(texts["test"])
    pred = previous.decisions(p, multi, cut)
    elapsed = perf_counter() - started
    result = score_report(gold["test"], pred, labels, names, multi)
    result.update({
        "train_count": len(train), "fit_seconds": fit_seconds, "gpu_used": False,
        "solver": "L-BFGS", "accepted_solver_iterations_per_head": iterations,
        "solver_iterations_total": sum(iterations), "nonzero_coefficients": nonzero,
        "loss": loss, "threshold_from_validation": cut, "reload_verified": bool(same),
        "warm_batch_ms_per_row": 1000 * elapsed / len(p),
        "probes_ai_authored": [
            {"text": text, "prediction": [names[labels[i]] for i in np.flatnonzero(row)]}
            for text, row in zip(probes, probe_y, strict=True)
        ],
    })
    return result


def plot(results, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "Malgun Gothic"
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6), layout="constrained")
    for ax, (key, title) in zip(axes[:2], [("exact_accuracy", "정답 전체 일치율"), ("macro", "감정별 F1의 평균")], strict=True):
        entries = {}
        for name, result in results["models"].items():
            entries[name] = result[key]["f1"] if key == "macro" else result[key]
        ax.barh(list(entries), list(entries.values()), color="#265d50")
        ax.set(xlim=(0, 1), title=title)
        for i, value in enumerate(entries.values()):
            ax.text(min(value + 0.01, 0.93), i, f"{value:.3f}", va="center")
    for name, result in results["models"].items():
        if "loss" in result:
            vals = result["loss"]["validation"]
            axes[2].plot([0, 1], [vals["zero_logits"], vals["fitted"]], marker="o", label=name)
    axes[2].set(xticks=[0, 1], xticklabels=["초기 0 가중치", "학습 후"], ylabel="평균 손실",
                title="검증 손실의 두 측정점")
    axes[2].legend()
    fig.suptitle(f"{results['source']} · 같은 시험 {len(results['selected_ids']['test'])}건")
    fig.savefig(output, dpi=150)
    plt.close(fig)


def run(source, output_root, sizes, eval_size):
    clean_file = CLEAN / f"{source}.jsonl"
    grouped = audited_splits(read_rows(clean_file))
    directories = previous_directories(source)
    panels, excluded = prepare_panel(source, grouped, directories, eval_size)
    labels = sorted({s for r in panels["train"] for s in r["labels"]})
    names = class_names(source, labels)
    multi = source in ("kote", "goemotions")
    if len(panels["train"]) < max(sizes):
        raise ValueError("소규모와 확대 실험에 지정한 실제 학습 수량이 부족합니다.")
    destination = output_root / source
    if destination.exists():
        raise FileExistsError("기존 실험을 보존하려면 새 run 이름을 사용하세요.")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_root) as tmp:
        stage = Path(tmp) / source
        stage.mkdir()
        ids = {k: [r["id"] for r in v] for k, v in panels.items() if k != "train"}
        ids["train_nested_order"] = [r["id"] for r in panels["train"][:max(sizes)]]
        results = {"source": source, "seed": SEED, "labels": [names[k] for k in labels],
                   "selected_ids": ids, "excluded": excluded, "models": {},
                   "input_sha256": hashlib.sha256(clean_file.read_bytes()).hexdigest()}
        if directories:
            baseline = run_previous(source, directories[-1], panels, labels, names, multi)
            for name, data in baseline.items():
                results["models"][f"4차 {name}"] = data
        for size in sizes:
            name = f"11차 TF-IDF {size}"
            probes = PROBES["en" if source == "goemotions" else "ko"]
            results["models"][name] = fit_candidate(
                panels, labels, names, multi, size, stage / f"tfidf-{size}.joblib", probes
            )
        previous.save_json(stage / "metrics.json", results)
        plot(results, stage / "comparison.png")
        stage.rename(destination)
    print(source, len(ids["test"]), destination, flush=True)


def travel_report(source, output_root):
    """공개 029에서 본인 현재 감정만 평가한다. 범주 투영 불가와 감정 미언급을 구분한다."""
    from backend._015_intent import MindState, analyze
    from research._030_travel_compare import MAPPING

    folder = output_root / source
    output = folder / "public-travel.json"
    if output.exists():
        raise FileExistsError("기존 여행 회귀 결과를 보존합니다.")
    rows = json.loads((ROOT / "data/pnj/029_blind.json").read_text(encoding="utf-8"))["final"]
    lang = "en" if source == "goemotions" else "ko"
    rows = [r for r in rows if r["language"] == lang]
    texts = [r["text"] for r in rows]
    mapping = dict(MAPPING)
    if source == "kote":
        # 넓은 '힘듦/지침'에는 신체 피로 이외의 의미도 있다. 여행 진단용 좁은 대응만 정한다.
        mapping.update({"불안/걱정": "불안", "행복": "기쁨", "기쁨": "기쁨",
                        "슬픔": "슬픔", "짜증": "짜증"})
    def project(native):
        if len(native) == 1 and native[0] in {"중립", "neutral", "없음"}:
            return []
        if not native or any(v not in mapping for v in native):
            return None
        return sorted({mapping[v] for v in native})

    def measure(predicted):
        cases = []
        for row, found in zip(rows, predicted, strict=True):
            expected = sorted(row["gold"]["state"]["emotions"])
            cases.append({"id": row["id"], "gold": expected, "predicted": found,
                          "exact": found is not None and sorted(found) == expected})
        nonempty = [r for r in cases if r["gold"]]
        return {"correct": sum(r["exact"] for r in cases), "total": len(cases),
                "nonempty_correct": sum(r["exact"] for r in nonempty), "nonempty_total": len(nonempty),
                "unmapped_or_abstained": sum(r["predicted"] is None for r in cases), "cases": cases}

    results = {"rules": measure([
        analyze(row["text"], MindState.model_validate(row["previous"]) if row["previous"] else None).state.emotions
        for row in rows
    ])}
    folders = previous_directories(source)
    if folders:
        for method in ("tfidf", "bert"):
            predictor = previous.load_predictor(source, method, root=folders[-1].parent, device="cpu")
            results[f"4차 {method}"] = measure([project(v) for v in predictor(texts)])
    for file in sorted(folder.glob("tfidf-*.joblib")):
        data = joblib.load(file)
        pred = previous.decisions(data["pipeline"].predict_proba(texts), data["multi"], data["threshold"])
        names = class_names(source, data["labels"])
        translated = [[names[k] for k in values] for values in previous.prediction_labels(pred, data["labels"])]
        results[file.stem] = measure([project(v) for v in translated])
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(source, "public 029", len(rows), output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=SOURCE)
    parser.add_argument("--train-counts", type=int, nargs="+", default=[2048, 12288])
    parser.add_argument("--eval-count", type=int, default=384)
    parser.add_argument("--run", default="emotion-v1")
    parser.add_argument("--public-travel", action="store_true",
                        help="학습 없이 저장된 분류기의 공개 029 감정 전이를 측정합니다.")
    args = parser.parse_args()
    if (Path(args.run).name != args.run or args.run in ("", ".", "..")
            or args.train_counts != sorted(set(args.train_counts)) or min(args.train_counts) < 1
            or args.eval_count < 1):
        parser.error("독립 실행명과 오름차순의 양수 표본 수가 필요합니다.")
    previous.torch.set_num_threads(2)
    output_root = ROOT / "data/models/phase11" / args.run
    with threadpool_limits(limits=2):
        if args.public_travel:
            travel_report(args.source, output_root)
        else:
            run(args.source, output_root, args.train_counts, args.eval_count)
