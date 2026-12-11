"""감정·공감 원천을 구획별로 점검하고, 누출을 제거한 로컬 학습 자료를 만든다.

[수업 기반] 03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 21·23·27셀의
결측 점검·그룹별 집계·저장 파일 다시 읽기. 입력은 승인된 원천, 출력은 출처별 JSONL과 통계다.
"""
import argparse
import csv
import hashlib
import json
import os
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path

from research._085_audit_external import (
    EXTERNAL, allowed, empathy_en, empathy_ko, fingerprint, kote, shared_keys, verify_prior_sources,
)


PHASE4 = EXTERNAL.parent / "processed" / "phase4"
OUT = EXTERNAL.parent / "processed" / "phase11" / "clean"
SPLITS = ("test", "validation", "train")
SOURCES = ("aihub86", "aihub271", "goemotions", "kote", "empatheticdialogues", "aihub71305")
DIALOGUES = {"aihub71305", "empatheticdialogues"}


@contextmanager
def atomic_output(path):
    """중단 시 기존 처리 결과를 덮어쓰지 않도록 완성한 임시 파일만 같은 디렉터리에서 교체한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", mode="w", encoding="utf-8", delete=False)
    try:
        with handle:
            yield handle
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def dump_line(handle, row):
    handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def english_sessions(split):
    """첫 화자 ID로 역할을 복원한다. 다음 응답 후보 열은 버리고 원래 턴 순서를 검사한다."""
    filename = {"train": "train", "validation": "valid", "test": "test"}[split]
    with (EXTERNAL / "empatheticdialogues" / f"{filename}.csv").open(encoding="utf-8-sig") as stream:
        if next(stream).strip().split(",")[:6] != ["conv_id", "utterance_idx", "context", "prompt", "speaker_idx", "utterance"]:
            raise ValueError("영문 공감 자료의 헤더 불일치")
        fields = (line.rstrip("\r\n").split(",")[:6] for line in stream)
        for ident, dialogue in groupby(fields, key=lambda row: row[0]):
            rows = list(dialogue)
            first_speaker, emotion, situation = rows[0][4], rows[0][2], rows[0][3]
            turns = []
            for position, (_, index, current_emotion, prompt, speaker, text) in enumerate(rows, 1):
                if int(index) != position or current_emotion != emotion or situation != prompt or not speaker:
                    raise ValueError("영문 대화 내 턴 순서·상황·화자 불일치")
                role = "speaker" if speaker == first_speaker else "listener"
                turns.append({"role": role, "text": text.replace("_comma_", ","), "strategies": []})
            yield {"id": ident, "split": split, "emotion": emotion, "situation": situation.replace("_comma_", ","), "turns": turns}


def korean_sessions(split):
    """공식 라벨 JSON을 한 번씩 읽는다. 평가점수·후속 감정·참여자 이름은 학습 JSONL에 넣지 않는다."""
    if split == "test":
        return
    folder = EXTERNAL / "AI_Hub_공감형 대화" / {"train": "Training", "validation": "Validation"}[split]
    for path in sorted(folder.rglob("*.json")):
        if not allowed(path):
            continue
        item = json.loads(path.read_text(encoding="utf-8-sig"))
        info, turns = item["info"], []
        for position, turn in enumerate(item["utterances"], 1):
            if turn["role"] not in ("speaker", "listener") or int(turn["utterance_id"].rsplit(".", 1)[1]) != position:
                raise ValueError("한국어 대화의 역할·턴 순서 불일치")
            turns.append({"role": turn["role"], "text": turn["text"], "strategies": turn.get("listener_empathy") or []})
        yield {"id": info["id"], "split": split, "situation": info["situation"], "emotion": info["speaker_emotion"],
               "relation": info["relation"], "turns": turns}


def kote_rows(split, audit):
    """5인 주석이 합쳐진 원래 레이블 ID를 보존한다. 같은 구획의 같은 본문에 다른 레이블이면 양쪽을 보류한다."""
    filename = {"train": "train", "validation": "val", "test": "test"}[split]
    rows, targets = [], defaultdict(set)
    with (EXTERNAL / "KOTE-main" / f"{filename}.tsv").open(encoding="utf-8-sig", newline="") as stream:
        for ident, body, raw in csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE):
            labels = raw.split(",") if raw else []
            if not ident or not body.strip() or not labels or any(not tag.isdecimal() or int(tag) not in range(44) for tag in labels):
                audit["invalid_input_rows"] += 1
                continue
            targets[fingerprint(body)].add(tuple(sorted(labels)))
            rows.append({"id": ident, "group": ident, "split": split, "text": body, "labels": labels, "source": "kote"})
    for row in rows:
        if len(targets[fingerprint(row["text"])]) > 1:
            audit["conflicting_labels_in_same_split"] += 1
            continue
        yield row


def session_texts_86():
    """026에 기록된 JSON 원천 행 순서로 실제 HS 발화 경계를 복구한다. 세션 감정은 여전히 세션당 한 개다."""
    result = {}
    for part in ("Training", "Validation"):
        paths = [p for p in (EXTERNAL / "AI_Hub_감성대화").rglob(f"*{part}.json") if allowed(p)]
        if len(paths) != 1:
            raise ValueError("86 원천 JSON 목록을 확인해 주세요.")
        for index, row in enumerate(json.loads(paths[0].read_text(encoding="utf-8-sig")), 1):
            turns = [(row["talk"]["content"].get(f"HS0{i}") or "").strip() for i in range(1, 4)]
            result[f"{part}-{index}"] = [t for t in turns if t]
    return result


def row_keys(row):
    """[추가 개념] 본문을 정규화한 SHA-256 지문으로 대조한다. 상황문이 상대 구획의 발화로 쓰인 경우까지 막는다."""
    group = row.get("group", row["id"])
    if "turns" in row:
        turns = row["turns"]
        units = [turn["text"] for turn in turns]
        complete = json.dumps([(turn["role"], fingerprint(turn["text"]).hex()) for turn in turns])
    else:
        units = row.get("human_turns", [row["text"]])
        complete = row["text"]
    if not group or not units or any(not unit.strip() for unit in units):
        raise ValueError("분할 검증에 필요한 그룹 또는 발화 결측")
    keys = {"group": {fingerprint(group)}, "dialogue_or_record": {fingerprint(complete)}, "turn": {fingerprint(t) for t in units}}
    if "situation" in row:
        if not row["situation"].strip():
            raise ValueError("상황문 결측")
        keys["situation"] = {fingerprint(row["situation"])}
    return keys


def combine_text_keys(keys):
    return keys["turn"] | keys.get("situation", set())


def split_counts(row, counts):
    counts["records"] += 1
    if "turns" in row:
        counts["turns"] += len(row["turns"])
        counts["labels:" + row["emotion"]] += 1
        if "relation" in row:
            counts["relation:" + row["relation"]] += 1
        for turn in row["turns"]:
            counts["role:" + turn["role"]] += 1
            for tag in turn["strategies"]:
                counts["strategy:" + tag] += 1
    else:
        for label in row["labels"]:
            counts["labels:" + label] += 1
        counts["multilabel_rows"] += int(len(row["labels"]) > 1)


def memberships(sets, kind):
    return {split: by_kind[kind] for split, by_kind in sets.items()}


def process_source(source, out=OUT):
    """시험→검증→학습 순으로 상위 구획을 보호하고, 한 부분이라도 겹친 하위 세션은 통째로 제외한다."""
    human_turns = session_texts_86() if source == "aihub86" else {}
    old_rows = defaultdict(list)
    if source in {"aihub86", "aihub271", "goemotions"}:
        for row in read_jsonl(PHASE4 / f"{source}.jsonl"):
            if human_turns:
                row["human_turns"] = human_turns[row["id"]]
                if " ".join(row["human_turns"]) != row["text"]:
                    raise ValueError("86의 원천 HS 발화와 전처리 세션 불일치")
            old_rows[row["split"]].append(row)
    prior, prior_text = defaultdict(set), set()
    raw_keys, clean_keys, stats = {}, {}, {}
    higher_exposed = []
    old_train_turns = {fingerprint(t) for r in old_rows["train"] for t in r.get("human_turns", [])}
    old_val_turns = {fingerprint(t) for r in old_rows["validation"] for t in r.get("human_turns", [])}
    old_val_exposed = []
    with atomic_output(out / f"{source}.jsonl") as handle:
        for split in SPLITS:
            raw, kept, removed, details = Counter(), Counter(), Counter(), Counter()
            if source == "aihub71305":
                records = korean_sessions(split)
            elif source == "empatheticdialogues":
                records = english_sessions(split)
            elif source == "kote":
                records = kote_rows(split, details)
            else:
                records = old_rows[split]
            raw_keys[split], clean_keys[split] = defaultdict(set), defaultdict(set)
            for row in records:
                keys = row_keys(row)
                split_counts(row, raw)
                aspects = [name for name, vals in keys.items() if vals & prior[name]]
                if combine_text_keys(keys) & prior_text and not ({"situation", "turn"} & set(aspects)):
                    aspects.append("turn_used_as_situation")
                for name, vals in keys.items():
                    raw_keys[split][name].update(vals)
                if aspects:
                    removed["higher_split_overlap"] += 1
                    details.update("overlap:" + k for k in aspects)
                    continue
                if keys["dialogue_or_record"] & clean_keys[split]["dialogue_or_record"]:
                    removed["repeated_dialogue_or_text_same_split"] += 1
                    continue
                if source in DIALOGUES and keys["group"] & clean_keys[split]["group"]:
                    raise ValueError("한 구획의 원천 대화 ID에 서로 다른 대화가 있습니다.")
                if old_train_turns and split != "train" and keys["turn"] & old_train_turns:
                    higher_exposed.append(row["id"])
                if split == "test" and keys["turn"] & old_val_turns:
                    old_val_exposed.append(row["id"])
                for name, vals in keys.items():
                    clean_keys[split][name].update(vals)
                split_counts(row, kept)
                dump_line(handle, row)
            for name, vals in raw_keys[split].items():
                prior[name].update(vals)
            prior_text.update(combine_text_keys(raw_keys[split]))
            stats[split] = {"input": raw, "kept": kept, "removed": removed, "details": details}
    overlap = {}
    for name in ("group", "dialogue_or_record", "turn", "situation"):
        before = shared_keys(memberships(raw_keys, name))
        after = shared_keys(memberships(clean_keys, name))
        if any(after.values()):
            raise ValueError("처리 후 구획 사이에 같은 그룹·상황·발화가 있습니다.")
        overlap[name] = {"before": before, "after": after}
    after_text = shared_keys({s: combine_text_keys(v) for s, v in clean_keys.items()})
    if any(after_text.values()):
        raise ValueError("처리 후 구획 간 상황·발화 본문 중복")
    report = {"source": source, "splits": stats, "cross_split_unique_keys": overlap, "cross_role_text_after": after_text,
              "old_phase4_train_turn_overlap_with_heldout_ids": higher_exposed,
              "old_phase4_validation_turn_overlap_with_test_ids": old_val_exposed}
    with atomic_output(out / f"{source}.audit.json") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    return report


def verify_saved(out=OUT):
    """수업의 파일 다시 읽기처럼 저장된 행 자체를 재점검한다. 언어·출처별로 분할과 행 수를 대조한다."""
    summary = {}
    for source in SOURCES:
        audit = json.loads((out / f"{source}.audit.json").read_text(encoding="utf-8"))
        groups = defaultdict(set)
        texts = defaultdict(set)
        counts = Counter()
        for row in read_jsonl(out / f"{source}.jsonl"):
            split = row["split"]
            if split not in SPLITS:
                raise ValueError(f"{source}의 구획 이름 오류")
            keys = row_keys(row)
            groups[split].update(keys["group"])
            texts[split].update(combine_text_keys(keys))
            counts[split] += 1
        if any(shared_keys(groups).values()) or any(shared_keys(texts).values()):
            raise ValueError(f"{source}의 직렬화된 파일에서 누출 발견")
        if any(counts[s] != audit["splits"][s]["kept"].get("records", 0) for s in SPLITS):
            raise ValueError(f"{source}의 보고된 건수와 실제 파일 내용 불일치")
        with (out / f"{source}.jsonl").open("rb") as binary:
            digest = hashlib.file_digest(binary, "sha256").hexdigest()
        summary[source] = {"records": counts, "sha256": digest, "group_overlaps": shared_keys(groups),
                           "text_overlaps": shared_keys(texts)}
    with atomic_output(out / "verified.json") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    return summary


def audit_raw(out=OUT):
    """085의 파일 대응·원천 레이블 검사를 재사용하여 이번 실행에서 읽은 원천 상태를 따로 저장한다."""
    raw = {"inputs_sha256": verify_prior_sources(), "aihub71305": empathy_ko(EXTERNAL / "AI_Hub_공감형 대화"),
           "kote": kote(EXTERNAL / "KOTE-main"), "empatheticdialogues": empathy_en(EXTERNAL / "empatheticdialogues")}
    with atomic_output(out / "raw-reaudit.json") as handle:
        json.dump(raw, handle, ensure_ascii=False, indent=2)


def plot_counts(out=OUT):
    """원천마다 단위가 달라 행마다 단위를 달고 11차 입력과 분할 청소 후의 수량을 나란히 그린다."""
    os.environ.setdefault("MPLCONFIGDIR", str(out / ".mpl-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    titles = ("AI Hub 86 · sessions", "AI Hub 271 · turns", "GoEmotions · comments",
              "KOTE · comments", "EmpatheticDialogues · dialogues", "AI Hub 71305 · dialogues")
    before, after = [], []
    for source in SOURCES:
        splits = json.loads((out / f"{source}.audit.json").read_text(encoding="utf-8"))["splits"]
        before.append(sum(s["input"].get("records", 0) for s in splits.values()))
        after.append(sum(s["kept"].get("records", 0) for s in splits.values()))
    fig, axis = plt.subplots(figsize=(9, 4.6), layout="constrained")
    positions = list(range(len(SOURCES)))
    axis.barh([x + 0.17 for x in positions], before, 0.32, color="#a4bbb2", label="Before phase 11")
    kept = axis.barh([x - 0.17 for x in positions], after, 0.32, color="#205b46", label="After split cleanup")
    axis.bar_label(kept, labels=[f"{n:,}" for n in after], padding=3, fontsize=8)
    axis.set_yticks(positions, titles)
    axis.set_xlabel("Records (source-specific unit)")
    axis.set_xlim(0, max(before) * 1.2)
    axis.spines[["top", "right"]].set_visible(False)
    axis.legend(loc="lower right")
    fig.savefig(out / "split-counts.png", dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=SOURCES, nargs="+", default=SOURCES)
    parser.add_argument("--verify", action="store_true", help="기존 정제 결과 6개의 격리와 건수 재검증")
    parser.add_argument("--audit-raw", action="store_true", help="085의 원천 파일·레이블·결측을 다시 점검")
    parser.add_argument("--plot", action="store_true", help="기존 정제 결과의 그래프만 생성 (matplotlib 필요)")
    args = parser.parse_args()
    if args.verify or args.plot or args.audit_raw:
        if args.audit_raw:
            audit_raw()
        if args.verify:
            print({s: data["records"] for s, data in verify_saved().items()})
        if args.plot:
            plot_counts()
        return
    if set(args.source) & {"aihub86", "aihub271", "goemotions"}:
        check = verify_prior_sources()
        if check["matching_sha256"] != check["audited_inputs"]:
            raise ValueError("4차와 다른 원천이 있어 026의 분할부터 재생성해야 합니다.")
    for source in args.source:
        results = process_source(source)
        print(source, {s: counts["kept"].get("records", 0) for s, counts in results["splits"].items()}, flush=True)


if __name__ == "__main__":
    main()
