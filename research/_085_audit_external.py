"""공개 감정·공감 자료를 읽어 구획별 세션·발화·레이블 수를 집계한다.

[수업 기반] 03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 21, 23, 27셀의
결측 확인, 그룹별 집계와 CSV 읽기. 큰 디렉터리는 파일 하나씩 읽고 집계만 출력한다.
"""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import unicodedata


EXTERNAL = Path(__file__).resolve().parents[1] / "data" / "external"


def allowed(path):
    return "note" not in path.name.casefold() and "zz" not in path.name.casefold()


def fingerprint(value):
    """구획 간 동일 문장·상황을 세되 화면이나 출력 파일에 원문·해시를 남기지 않는다."""
    normalized = " ".join(unicodedata.normalize("NFKC", value).casefold().split())
    return hashlib.sha256(normalized.encode()).digest()


def shared_keys(splits):
    return {f"{left}-{right}": len(keys & splits[right])
            for index, (left, keys) in enumerate(splits.items())
            for right in list(splits)[index + 1:]}


def empathy_ko(folder):
    """한 세션의 원천 TSV와 라벨 JSON을 대응시켜 이중 집계를 막고 화자별 주석을 센다."""
    report, ids, situations = {}, {}, {}
    for split in ("Training", "Validation"):
        base = folder / split
        sessions = Counter()
        raw_files = Counter(p.stem for p in base.rglob("*.tsv") if allowed(p))
        paired_files = Counter()
        emotions, relations, roles, strategies, changes = (Counter() for _ in range(5))
        ids[split], situations[split] = set(), set()
        for path in base.rglob("*.json"):
            if not allowed(path):
                continue
            record = json.loads(path.read_text(encoding="utf-8-sig"))
            info = record["info"]
            paired_files[path.stem] += 1
            ids[split].add(info["id"])
            if info.get("situation"):
                situations[split].add(fingerprint(info["situation"]))
            emotions[info["speaker_emotion"]] += 1
            relations[info["relation"]] += 1
            sessions["sessions"] += 1
            for turn in record["utterances"]:
                sessions["turns"] += 1
                roles[turn["role"]] += 1
                if not (turn.get("text") or "").strip():
                    sessions["empty_text"] += 1
                if turn.get("listener_empathy"):
                    strategies.update(turn["listener_empathy"])
                    sessions["tagged_turns"] += 1
                if turn.get("speaker_changeEmotion"):
                    changes[turn["speaker_changeEmotion"]] += 1
        if not sessions:
            raise ValueError(f"공감형 대화 {split}의 라벨 JSON을 찾을 수 없습니다.")
        report[split] = {
            **sessions, "roles": roles, "emotions": emotions, "relations": relations,
            "strategies": strategies, "change": changes, "id_count": len(ids[split]),
            "raw_files": sum(raw_files.values()), "only_raw": sum((raw_files - paired_files).values()),
            "only_label": sum((paired_files - raw_files).values()), "situation_count": len(situations[split]),
        }
    report["shared_ids"] = shared_keys(ids)
    report["shared_situations"] = shared_keys(situations)
    return report


def kote(folder):
    """댓글 한 줄의 쉼표로 구분한 레이블 ID를 집계한다. 같은 줄의 복수 레이블을 보존한다."""
    report, ids, texts = {}, {}, {}
    for split in ("train", "val", "test"):
        counts, labels = Counter(), Counter()
        ids[split], texts[split] = set(), set()
        with (folder / f"{split}.tsv").open(encoding="utf-8-sig", newline="") as stream:
            for ident, text, annotation in csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE):
                counts["rows"] += 1
                ids[split].add(ident)
                texts[split].add(fingerprint(text))
                tags = annotation.split(",") if annotation else []
                if not (ident and text.strip() and tags):
                    counts["missing"] += 1
                if any(not tag.isdecimal() or not 0 <= int(tag) <= 43 for tag in tags):
                    counts["invalid_label"] += 1
                labels.update(tags)
                if len(tags) > 1:
                    counts["multi_label_rows"] += 1
                    if "24" in tags:
                        counts["none_with_emotion"] += 1
        report[split] = {**counts, "labels": labels, "unique_ids": len(ids[split]), "unique_texts": len(texts[split])}
    report["shared_ids"] = shared_keys(ids)
    report["shared_texts"] = shared_keys(texts)
    return report


def empathy_en(folder):
    """공식 empchat.py처럼 한 물리 행을 한 발화로 읽어 인용 부호 탓에 다음 대화가 합쳐지는 일을 막는다."""
    report, ids, prompts = {}, {}, {}
    for split in ("train", "valid", "test"):
        labels, counts, column_counts = Counter(), Counter(), Counter()
        seen_turns = set()
        ids[split], prompts[split] = set(), set()
        with (folder / f"{split}.csv").open(encoding="utf-8-sig") as stream:
            header = next(stream).rstrip().split(",")
            if header[:6] != ["conv_id", "utterance_idx", "context", "prompt", "speaker_idx", "utterance"]:
                raise ValueError("EmpatheticDialogues 헤더의 열 순서를 확인해 주세요.")
            for line in stream:
                fields = line.rstrip("\r\n").split(",")
                column_counts[len(fields)] += 1
                ident, turn_index, context, prompt, speaker, utterance = fields[:6]
                ids[split].add(ident)
                prompts[split].add(fingerprint(prompt.replace("_comma_", ",")))
                seen_turns.add((ident, turn_index))
                labels[context] += 1
                counts["turns"] += 1
                if not all(value.strip() for value in (ident, turn_index, context, prompt, speaker, utterance)):
                    counts["missing_required"] += 1
        report[split] = {
            **counts, "sessions": len(ids[split]), "unique_turns": len(seen_turns),
            "unique_prompts": len(prompts[split]), "columns": column_counts, "contexts_by_turn": labels,
        }
    report["shared_ids"] = shared_keys(ids)
    report["shared_prompts"] = shared_keys(prompts)
    return report


def verify_prior_sources():
    """폴더명이 바뀐 4차 원본의 SHA-256을 대조해 기존 실측 결과가 지금도 적용되는지 확인한다."""
    prior = EXTERNAL.parent / "processed/phase4/emotion-audit.json"
    stored = json.loads(prior.read_text(encoding="utf-8"))
    files = {}
    for name in ("goemotions", "AI_Hub_감성대화", "한국어 감정 정보가 포함된 연속적 대화 데이터셋"):
        for path in (EXTERNAL / name).rglob("*"):
            if path.is_file() and allowed(path):
                if path.name in files:
                    raise ValueError("4차 원본 파일명이 중복됩니다. 지문 비교 대상을 확인해 주세요.")
                files[path.name] = path
    matches = 0
    for row in stored["inputs"]:
        name = row["path"].replace("\\", "/").rsplit("/", 1)[-1]
        path = files[name]
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"]:
                matches += 1
    return {"audited_inputs": len(stored["inputs"]), "matching_sha256": matches}


def main():
    report = {
        "prior_sources": verify_prior_sources(),
        "aihub71305": empathy_ko(EXTERNAL / "AI_Hub_공감형 대화"),
        "kote": kote(EXTERNAL / "KOTE-main"),
        "empatheticdialogues": empathy_en(EXTERNAL / "empatheticdialogues"),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

