"""합법적으로 확보한 외부 자료→통계·주제 학습·격리 평가. 원문·참여자·발화 지문 비출력.
[수업 기반] 06_NLP 자연어 처리/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 셀 13, 14.
[PnJ 적용] 학습 분할만 fit하고 수다에서 재현 가능한 분류 계수만 JSON으로 분리한다.
"""
import csv
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from research._186_corpus import PROJECT, external_root

BASE = PROJECT / ".verification/cozy-companion-followup/ml"
NEW = "AI_Hub_한국어 멀티세션 대화"
OLD = "AI_Hub_일상대화 한국어 멀티세션"
WOS = "KLUE_Wizard_of_Seoul"
KONU = "Hugging Face SNU-Thunder-KoNUBench"
SEED = 277


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj):
    with path.open("x", encoding="utf8") as file:
        json.dump(obj, file, ensure_ascii=False, indent=2)


def read_dialog(path):
    raw = path.read_bytes()
    item = json.loads(raw)
    sessions = item["sessionInfo"]
    texts = [str(turn.get("utterance") or "").strip() for s in sessions for turn in s["dialog"]]
    return item, texts, sha(raw), len(raw)


def inventory():
    """전체 지문과 원천·주석 대조. 원본 파일명에 포함된 참여자 코드를 보고서에 남기지 않는다."""
    folder = external_root()
    batch = BASE / "inventory"
    batch.mkdir(parents=True, exist_ok=False)
    indexes = {}
    report = {}
    with (batch / "files.csv").open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("묶음", "경로", "파일명(멀티세션은 SHA256)", "확장자", "바이트", "파일 SHA256", "세션", "발화", "상태"))
        for name in [WOS, KONU, NEW, OLD]:
            if not (folder / name).is_dir():
                raise FileNotFoundError(name)
            counts = defaultdict(Counter)
            fields = defaultdict(set)
            index = defaultdict(set)
            indexes[name] = index
            pairs = {}
            files = 0
            for root, dirs, filenames in os.walk(folder / name):
                dirs.sort()
                for filename in sorted(filenames):
                    path = Path(root) / filename
                    rel = path.relative_to(folder / name)
                    multi = name in (NEW, OLD)
                    category = "/".join(rel.parts[:2]) if multi else rel.as_posix()
                    c = counts[category]
                    files += 1
                    if files % 10000 == 0:
                        print(name, files, flush=True)
                        output.flush()
                    c["files"] += 1
                    rows = turns = 0
                    size = path.stat().st_size
                    c["bytes"] += size
                    digest = ""
                    status = "ok"
                    try:
                        if not multi:
                            raw = path.read_bytes()
                            digest = sha(raw)
                            if raw.startswith(b"version https://git-lfs"):
                                raise ValueError("포인터")
                            if path.suffix == ".parquet":
                                import pyarrow.parquet as pq

                                # KoNU는 원문·정답 활용 없이 구조와 파일 건전성 통계만 확인한다.
                                table = pq.read_table(path)
                                c["rows"] = table.num_rows
                                for col in table.column_names:
                                    c["null_" + col] = table[col].null_count
                                    if col in ("idx", "guid", "raw_id"):
                                        ids = table[col].to_pylist()
                                        c["duplicate_" + col] = len(ids) - len(set(ids))
                                        c["overlap_" + col] = len(set(ids) & index[col])
                                        index[col].update(ids)
                                    elif str(table[col].type) == "string":
                                        vals = table[col].to_pylist()
                                        c["empty_" + col] = sum(not (x or "").strip() for x in vals)
                                        if col == "original_sentence":
                                            docs = {sha(x.encode()) for x in vals if x}
                                            c["duplicate_doc"] = len(vals) - len(docs)
                                            c["overlap_doc"] = len(docs & index["doc"])
                                            index["doc"].update(docs)
                            elif path.suffix == ".pdf":
                                assert raw.startswith(b"%PDF")
                            else:
                                raw.decode("utf8")
                        else:
                            data, texts, digest, size = read_dialog(path)
                            sessions = data["sessionInfo"]
                            rows, turns = len(sessions), len(texts)
                            c["sessions"] += rows
                            c["turns"] += turns
                            c["null_text"] += texts.count("")
                            c["missing_session"] += int(not rows)
                            c["missing_dialog"] += sum(not s["dialog"] for s in sessions)
                            fields["document"].update(data)
                            fields["session"].update(sessions[0])
                            fields["utterance"].update(sessions[0]["dialog"][0])
                            fields["topic"].update(data["topicInfo"])
                            fingerprint = sha(re.sub(r"\s+", "", "".join(texts)).encode())
                            if path.suffix == ".txt":
                                pairs[(rel.parts[0], path.stem)] = fingerprint
                            if path.suffix == ".json":
                                original = pairs.pop((rel.parts[0], path.stem), None)
                                c["missing_source"] += original is None
                                c["different_text"] += original is not None and original != fingerprint
                                for k, val in [("dialog", fingerprint), ("stem", path.stem),
                                               ("multi", data["multisessionInfo"].get("multisessionID"))]:
                                    c["duplicate_" + k] += val in index[k]
                                    index[k].add(val)
                                for s in sessions:
                                    c["duplicate_session"] += s["sessionID"] in index["session"]
                                    index["session"].add(s["sessionID"])
                            c["duplicate_file"] += digest in index["byte"]
                            index["byte"].add(digest)
                    except (ValueError, OSError, AssertionError, TypeError, IndexError, KeyError) as error:
                        status = type(error).__name__
                        c[status] += 1
                    writer.writerow((name, rel.parent.as_posix(), sha(filename.encode()) if multi else filename,
                                     path.suffix, size, digest, rows, turns, status))
            report[name] = {"counts": counts, "fields": {k: sorted(v) for k, v in fields.items()},
                            "unpaired_sources": len(pairs)}
            save(batch / (name + ".json"), report[name])
    report["ai_hub_overlap"] = {k: len(v & indexes[OLD][k]) for k, v in indexes[NEW].items()}
    save(batch / "totals.json", report)


def grams(text, n):
    return {text[i:i + n] for i in range(max(1, len(text) - n + 1))}


class Similar:
    """앞 분할의 정규화된 문장과 3글자 집합 유사도 0.78 이상을 찾는다."""
    def __init__(self, source):
        from backend._278_topic_model import normalize
        self.keys = {normalize(t) for t in source if t}
        self.buckets = defaultdict(list)
        # 희소한 단서부터 비교해 '안녕하세요'와 같은 공통 첫머리의 후보 폭증을 막는다.
        self.counts = Counter(g for key in self.keys for g in grams(key, 3))
        for key in self.keys:
            group = grams(key, 3)
            for token in self.prefix(group):
                self.buckets[token].append(group)

    def prefix(self, group):
        # 공통 원소가 최소 78%라면 그 공통 원소 중 최소 하나가 두 접두부에 모두 존재한다.
        return sorted(group, key=lambda g: (self.counts[g], g))[:1 + len(group) * 22 // 100]

    def overlap(self, text):
        from backend._278_topic_model import normalize
        key = normalize(text)
        if key in self.keys:
            return True
        group = grams(key, 3)
        for token in self.prefix(group):
            for other in self.buckets.get(token, ()):
                if min(len(group), len(other)) < 0.78 * max(len(group), len(other)):
                    continue
                common = len(group & other)
                if common >= 0.78 * (len(group) + len(other) - common):
                    return True
        return False


def wos_samples(path, summary):
    import pyarrow.parquet as pq
    from backend._278_topic_model import TOPICS
    table = pq.read_table(path)
    for dialog in table.to_pylist():
        prior = {}
        previous = ""
        summary["dialogs"] += 1
        seen = False
        for turn in dialog["dialogue"]:
            if turn["role"] != "user":
                summary["other_turns"] += 1
                continue
            summary["user_turns"] += 1
            text = turn["text"] or ""
            state = {}
            for item in turn["state"] or ():
                triple = item.split("-", 2)
                if len(triple) != 3 or not triple[2].strip():
                    summary["missing_slot"] += 1
                    continue
                domain, slot, value = triple
                summary["slot_" + slot] += 1
                state[domain, slot] = value
            changes = set()
            for key, value in state.items():
                if key not in prior:
                    summary["add"] += 1
                elif prior[key] != value:
                    summary["replace"] += 1
                else:
                    summary["retain"] += 1
                    continue
                changes.add(key[0])
            summary["missing_from_state"] += len(set(prior) - set(state))
            if not text:
                summary["missing_turn"] += 1
            elif not state:
                summary["empty_state"] += 1
            elif not changes:
                summary["no_new_value"] += 1
            elif len(changes) > 1:
                summary["multiple_domains"] += 1
            elif next(iter(changes)) in TOPICS:
                target = next(iter(changes))
                summary["eligible_" + target] += 1
                seen = True
                yield dialog["guid"], text, previous, target
            else:
                summary["unknown_domain"] += 1
            previous = text
            prior = state
        summary["dialogs_with_label"] += int(seen)


def clean_wos(samples, heldout, stats):
    index = Similar(text for row in heldout for text in row[1:3])
    if {row[0] for row in samples} & {row[0] for row in heldout}:
        raise ValueError("대화 ID 겹침")
    filtered = []
    for key, text, previous, label in samples:
        if index.overlap(text):
            stats["removed"] += 1
            continue
        if previous and index.overlap(previous):
            stats["omit_previous"] += 1
            previous = ""
        filtered.append((key, text, previous, label))
    stats["dialogs"] = len({r[0] for r in filtered})
    stats["rows"] = len(filtered)
    return filtered


def keyword_topic(text):
    for topic, cue in (("숙소", "숙소|호텔|모텔|게스트하우스|묵을|민박|펜션"),
                       ("식당", "맛집|식당|음식점|한식|중식|일식|양식|식사"),
                       ("관광", "관광|구경|명소|박물관|공원|미술관|전시|가볼"),
                       ("지하철", "지하철|전철|호선|환승"), ("택시", "택시")):
        if re.search(cue, text):
            return topic
    return "-"


def report_scores(y, pred, labels):
    from sklearn.metrics import accuracy_score, f1_score
    return dict(rows=len(y), correct=sum(a == b for a, b in zip(y, pred)),
                accuracy=round(accuracy_score(y, pred), 6),
                macro_f1=round(f1_score(y, pred, labels=list(labels), average="macro", zero_division=0), 6),
                confusion=Counter(f"{a}->{b}" for a, b in zip(y, pred)))


def metrics(y, pred, probs, threshold):
    chosen = [(a, b) for a, b, p in zip(y, pred, probs) if p >= threshold]
    n = sum(a == b for a, b in chosen)
    return dict(n=len(chosen), correct=n, coverage=len(chosen)/len(y), accuracy=n/max(len(chosen), 1))


def evaluate_wos(samples, matrix, model, threshold=None):
    from backend._278_topic_model import TOPICS
    y = [r[-1] for r in samples]
    prob = model.predict_proba(matrix)
    scores = prob.max(axis=1)
    pred = model.classes_[prob.argmax(axis=1)].tolist()
    baseline = [keyword_topic(r[1]) for r in samples]
    if threshold is None:
        for k in range(60, 96, 5):
            threshold = k / 100
            test = metrics(y, pred, scores, threshold)
            if test["coverage"] >= .10 and test["accuracy"] >= .93:
                break
        else:
            threshold = 1.
    return {"threshold": threshold, "baseline": report_scores(y, baseline, TOPICS),
            "trained": report_scores(y, pred, TOPICS),
            "selected": metrics(y, pred, scores, threshold)}


def fit_wos(directory, results):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from backend._278_topic_model import features, predict, TOPICS
    root = external_root() / WOS
    valid = list(wos_samples(next(root.glob("validation*.parquet")), results["official"]))
    rows = list(wos_samples(next(root.glob("train*.parquet")), results["train_source"]))
    train, dev = [], []
    for row in rows:
        (dev if int(sha(row[0].encode()), 16) % 10 == 0 else train).append(row)
    dev = clean_wos(dev, valid, results["dev_split"])
    train = clean_wos(train, dev + valid, results["train_split"])
    print("train/dev/official", len(train), len(dev), len(valid), flush=True)

    def vectorize(samples):
        return [" ".join(features(r[1], r[2])) for r in samples]

    vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False,
                          min_df=4, max_features=22000, binary=True)
    start = time.perf_counter()
    matrix = vec.fit_transform(vectorize(train))
    model = LogisticRegression(solver="lbfgs", max_iter=150, random_state=SEED, C=5)
    save(directory / "before.json", {"features": matrix.shape[1], "trained": False,
                                     "target": TOPICS, "initialization": "zero"})
    model.fit(matrix, [r[-1] for r in train])
    assert tuple(model.classes_) == TOPICS
    results["fit"] = {"steps": int(model.n_iter_[0]), "seconds_including_vectorize": time.perf_counter()-start}
    x_dev = vec.transform(vectorize(dev))
    results["dev"] = evaluate_wos(dev, x_dev, model)
    threshold = results["dev"]["threshold"]
    idf = vec.idf_
    data = {"format": "pnj-topic-v1", "classes": TOPICS, "threshold": threshold,
            "source": "Park et al., KLUE WoS v1 (2021), https://huggingface.co/datasets/klue/klue",
            "license": "https://creativecommons.org/licenses/by-sa/4.0/",
            "changes": "User-turn single changed-domain classifier. Hashed TF-IDF, logistic regression.",
            "bias": model.intercept_.tolist(),
            "terms": {key: [float(idf[i]), *model.coef_[:, i].tolist()] for key, i in vec.vocabulary_.items()}}
    path = directory / "topic.json"
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    results["artifact"] = {"sha256": sha(path.read_bytes()), "bytes": path.stat().st_size}
    # 공식 평가에 들어가기 전에 훈련 구간에서 실행기와 sklearn의 계산 일치를 검증한다.
    data = json.loads(path.read_bytes())
    expected = model.predict_proba(x_dev)
    ms = []
    unseen = 0
    for i, sample in enumerate(dev):
        start = time.perf_counter()
        label, score = predict(data, sample[1], sample[2])
        ms.append((time.perf_counter()-start) * 1000)
        if x_dev[i:i+1].nnz == 0:
            # sklearn은 단서가 없어도 절편으로 다수 주제를 고른다. 수다에서는 판단을 명시적으로 보류한다.
            assert label is None and score == 0
            unseen += 1
        else:
            assert label == TOPICS[expected[i].argmax()] and abs(score - max(expected[i])) < 1e-9
    results["runtime"] = {"equal": len(ms) - unseen, "no_cues_abstain": unseen,
                          "p50_ms": float(np.median(ms)), "p95_ms": float(np.percentile(ms, 95))}
    results["validation"] = evaluate_wos(valid, vec.transform(vectorize(valid)), model, threshold)
    results["eligible_for_review"] = all(
        r["trained"]["macro_f1"] >= r["baseline"]["macro_f1"] + .03 and
        r["selected"]["accuracy"] >= .9 and r["selected"]["coverage"] >= .10
        for r in (results["dev"], results["validation"]))


def run(mode):
    import platform
    import psutil
    import pyarrow
    import sklearn
    from threadpoolctl import threadpool_limits
    start = time.perf_counter()
    directory = BASE / mode
    if directory.exists():
        directory = BASE / (mode + time.strftime("-%Y%m%d-%H%M%S"))
    directory.mkdir(parents=True)
    results = defaultdict(Counter)
    with threadpool_limits(1):
        if mode == "wos":
            fit_wos(directory, results)
        elif mode in ("session", "session-old"):
            fit_session(directory, results, NEW if mode == "session" else OLD)
        else:
            raise ValueError(mode)
    rss = psutil.Process().memory_info()
    results["runtime_info"] = dict(python=platform.python_version(), sklearn=sklearn.__version__, pyarrow=pyarrow.__version__,
                                   seed=SEED, total_seconds=time.perf_counter()-start,
                                   rss_bytes=rss.rss, peak_wset_bytes=getattr(rss, "peak_wset", None))
    save(directory / "metrics.json", results)
    print(directory, results["runtime_info"], flush=True)



def session_candidates(summary, dataset):
    """다음 세션 첫 네 발화와 직전 세션을 연결하는 오프라인 대조. 요약은 읽지 않는다."""
    root = external_root() / dataset
    pairs = defaultdict(list)
    seen = set()
    users = defaultdict(set)
    # 공식 Validation 내부에서만 최종 평가를 한다. 참여자 ID가 공식 경계를 넘을 수 있어
    # 두 사람 모두 같은 그룹인 대화만 쓰고 원문이나 사용자 ID는 저장하지 않는다.
    for part in ("Validation", "Training"):
        paths = sorted((root / part).glob("*/*/*.json"))
        summary[part] = len(paths)
        for path in paths:
            if part == "Training" and int(sha(path.stem.encode()), 16) % 4:
                continue
            summary[part + "_sample"] += 1
            item = json.loads(path.read_bytes())
            people = {item["participantsInfo"][n]["participantID"] for n in ["speaker1", "speaker2"]}
            if any(not p for p in people) or len(people) < 2:
                summary["participants_missing"] += 1
                continue
            splits = set()
            for person in people:
                bucket = int(sha(f"{SEED}:{person}".encode()), 16) % 100
                splits.add("train" if bucket < 60 else "dev" if bucket < 80 else "validation")
            if len(splits) != 1 or (part == "Validation") != ("validation" in splits):
                summary[part + "_group_conflict"] += 1
                continue
            split = splits.pop()
            a, b = item["sessionInfo"][:2]
            context = [t["utterance"] for t in a["dialog"]]
            next_turns = [t["utterance"] for t in b["dialog"][:4]]
            if len(next_turns) < 4 or not all(context + next_turns):
                summary["too_short"] += 1
                continue
            digest = sha(re.sub(r"\s+", "", "".join(context + next_turns)).encode())
            if digest in seen:
                summary["duplicated"] += 1
                continue
            users[split].update(people)
            seen.add(digest)
            pairs[split].append((" ".join(context), " ".join(next_turns), people))
    for a in users:
        summary[a + "_participants"] = len(users[a])
        assert all(not (users[a] & users[b]) for b in users if a != b)
    prior = []
    for name in ("validation", "dev", "train"):
        held = Similar(prior)
        clean = [(a, b, people) for a, b, people in pairs[name] if not held.overlap(a) and not held.overlap(b)]
        summary[name + "_near_duplicate"] = len(pairs[name]) - len(clean)
        pairs[name] = clean
        prior.extend(s for a, b, _ in clean for s in (a, b))
        summary[name + "_pairs"] = len(clean)
    return pairs


def continuity(a, b):
    """직전 맥락과 새 발화 간 겹침을 숫자로만 변환한다. 원문·이름·주제 태그·미래 요약은 사용하지 않는다."""
    a, b = re.sub(r"[^가-힣]", "", a), re.sub(r"[^가-힣]", "", b)
    values = []
    for n in (1, 2, 3, 4, 5):
        left, right = grams(a, n), grams(b, n)
        num = len(left & right)
        values.extend((num, num / len(right), num / len(left | right)))
    return values


def session_features(examples):
    x, y = [], []
    for i, (context, opening, people) in enumerate(examples):
        # 같은 분할 안에서 다른 참여자의 세션을 순환 선택한다.
        for j in range(1, len(examples)):
            _, other, users = examples[(i + j) % len(examples)]
            if not (people & users) and other != opening:
                x.extend([continuity(context, opening), continuity(context, other)])
                y.extend([1, 0])
                break
    if not y:
        raise ValueError("독립적인 세션 쌍 부족")
    return x, y


def fit_session(directory, results, dataset):
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    results["dataset"] = dataset
    pairs = session_candidates(results["source"], dataset)
    x, y = session_features(pairs["train"])
    scaler = StandardScaler()
    scaled = scaler.fit_transform(x)
    model = LogisticRegression(random_state=SEED, max_iter=150)
    save(directory / "before.json", {"features": len(x[0]), "trained": False, "initialization": "zero"})
    start = time.perf_counter()
    model.fit(scaled, y)
    results["fit"] = {"steps": int(model.n_iter_[0]), "rows": len(y), "seconds": time.perf_counter()-start}
    save(directory / "linkage.json", {
        "source": dataset + " https://aihub.or.kr",
        "coef": model.coef_.tolist(), "bias": model.intercept_.tolist(),
        "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
    })
    # 기준선도 train에서만 (두 글자 겹침 수의) 최적 임곗값을 고른다.
    cutoff = max(range(1, 51), key=lambda k: sum((r[3] >= k) == v for r, v in zip(x, y)))
    results["threshold"] = cutoff
    for split in ("dev", "validation"):
        test, labels = session_features(pairs[split])
        results[split] = {
            "constant": report_scores(labels, [0] * len(test), (0, 1)),
            "simple": report_scores(labels, [int(r[3] >= cutoff) for r in test], (0, 1)),
            "fitted": report_scores(labels, model.predict(scaler.transform(test)).tolist(), (0, 1)),
        }


def service_comparison(mode):
    """독립 프로세스에서 동일한 자체 질문을 267 진입점까지 실행. DB·모델 학습에 사용하지 않는다."""
    import sys
    import psutil
    import statistics
    base = BASE.parent / "original" if mode == "before" else PROJECT
    sys.path.insert(0, str(base))
    if mode == "off":
        os.environ["PNJ_TOPIC_MODEL"] = "off"
    from backend import _267_companion as chat
    assert Path(chat.__file__).resolve().parent == base / "backend"
    if mode == "missing":
        from backend import _278_topic_model as helper
        helper.MODEL_PATH = BASE / "missing-model.json"
        assert not helper.MODEL_PATH.exists()
    data = (BASE / "travel-check.tsv").read_text("utf-8-sig").splitlines()
    calls = []
    process = psutil.Process()
    rss = process.memory_info().rss
    for row in data:
        label, text = row.split("\t")
        req = chat.Message(text=text)
        start = time.perf_counter()
        reply = chat.respond(req)
        duration = (time.perf_counter() - start) * 1000
        context = reply["context"]
        topic = context.get("question", {}).get("subject")
        calls.append({"label": label, "input": text, "subject": topic, "model_used": bool(context.get("model_used")),
                      "reply": reply["message"], "ms": duration})
    durations = [r["ms"] for r in calls]
    result = {"rows": len(calls), "exact_travel": sum(r["label"] != "-" and r["subject"] == r["label"] for r in calls),
              "used": sum(r["model_used"] for r in calls),
              "wrong_model_hint": sum(r["model_used"] and r["label"] != r["subject"] for r in calls),
              "first_ms": durations[0], "median_rest_ms": statistics.median(durations[1:]),
              "rss_diff_bytes": process.memory_info().rss - rss,
              "input_sha256": sha((BASE / "travel-check.tsv").read_bytes()),
              "module_sha256": {p.name: sha(p.read_bytes()) for p in (base / "backend").glob("*.py")
                                if p.name.startswith(("_267_", "_278_", "_283_"))}}
    print(mode, {k: v for k, v in result.items() if "sha256" not in k}, flush=True)
    save(BASE / (mode + time.strftime("-%Y%m%d-%H%M%S") + ".json"), dict(result, calls=calls))


if __name__ == "__main__":
    import argparse
    args = argparse.ArgumentParser(description="외부 자료 읽기 전용 확인·격리 학습")
    args.add_argument("task", choices=("inventory", "wos", "session", "session-old", "before", "off", "on", "missing"))
    task = args.parse_args().task
    if task == "inventory":
        inventory()
    elif task in ("before", "off", "on", "missing"):
        service_comparison(task)
    else:
        run(task)

