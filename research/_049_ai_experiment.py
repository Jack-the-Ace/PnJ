"""Codex의 문장별 주석과 별도 사람 결정을 결합하는 명시적 AI 실험 모드.
입력 028·033, 046–048, 검수 DB(읽기 전용). 출력은 출처가 붙은 messages·확인 목록·실험 어댑터다.
07/05 fine tuning_lora 셀 4·7, 05 fine tuning_Assignment 셀 9의 messages와 정답 토큰 학습을 041에서 재사용한다.
"""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ._031_qwen_probe import chat_example, validate_partitions
from ._035_review_store import (
    APPLICATION_ID, ROOT, ReviewError, approved_gold, canonical, current_decisions,
    file_rows, fingerprint, row_hash,
)
from ._041_reviewed_training import DEFAULT_CONFIG, encode_records, export_bundle, fit, read_config

SHARDS = ("046_codex_train_a.json", "047_codex_train_b.json", "048_codex_validation_candidates.json")
QUEUES = ("train", "validation", "candidate")
FORMAT = "pnj-codex-experiment-v1"


class Advice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(gt=0)
    decision: Literal["agree", "recommend_change", "needs_review"]
    reason: str = Field(min_length=1)


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    queue: Literal["train", "validation", "candidate"]
    source_hash: str
    status: Literal["ai_reviewed", "needs_review", "excluded"]
    gold: dict | None
    reason: str = Field(min_length=1)
    question: str | None = None
    human_advice: Advice | None = None


def load_verdicts(root):
    """226개 원문 각각에 대응하는 기록을 읽고, 중복 결정과 익명·다른 판본을 거부한다."""
    verdicts = {}
    for name in SHARDS:
        doc = json.loads((root / "data/pnj" / name).read_text(encoding="utf-8-sig"))
        if doc["version"] != "codex-semantic-v1" or doc["reviewer"] != "Codex":
            raise ReviewError(f"{name} 검수 판본 또는 주체 오류")
        for data in doc["rows"]:
            v = Verdict.model_validate(data)
            if v.id in verdicts or not v.reason.strip() or (v.status == "needs_review" and not (v.question or "").strip()):
                raise ReviewError(f"{v.id} 중복, 판단 근거 또는 확인 질문 누락")
            verdicts[v.id] = v
    return verdicts


def human_snapshot(db_path):
    """실검수 DB를 초기화하지 않고 세 자료함을 같은 읽기 트랜잭션에서 조회한다."""
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
            raise ReviewError("검수 전용 DB를 확인하세요.")
        db.execute("BEGIN")
        return {q: current_decisions(db, q) for q in QUEUES}


def meaning(gold):
    """상태와 언급의 나열 순서는 무시하되 정정 연산 순서는 비교한다."""
    state = {k: sorted(v) for k, v in gold["state"].items() if k != "context"}
    state["context"] = {k: sorted(v) for k, v in gold["state"]["context"].items()}
    return dict(state=state, mentions=sorted(canonical(m) for m in gold["mentions"]),
                changes=gold["changes"], uncertainty=gold["uncertainty"])


def resolve(row, v, human):
    """기존 승인과 AI 권고가 충돌하면 격리한다. 이후 사람이 다시 결정한 판본을 존중한다."""
    if v.source_hash != row_hash(v.queue, row):
        raise ReviewError(f"{v.id}: Codex 검수 이후 원본이 변경되었습니다.")
    ai_gold = approved_gold(row, canonical(v.gold)) if v.gold is not None else None
    if v.status == "ai_reviewed" and ai_gold is None:
        raise ReviewError(f"{v.id}: AI 검수 완료 정답이 없습니다.")
    if human is None:
        if v.human_advice is not None:
            raise ReviewError(f"{v.id}: 검토 당시 존재한 사람 승인 기록을 찾을 수 없습니다.")
        return v.status, ai_gold, v.question
    if human["source_hash"] != v.source_hash:
        return "needs_review", None, "사람 결정 이후 원문이 바뀌었습니다. 현재 문장을 다시 확인해 주세요."
    if human["status"] == "excluded":
        return "excluded", None, None
    if human["status"] != "approved":
        return "needs_review", None, "사람이 임시 저장하거나 보류한 정답을 다시 확인해 주세요."
    if not human["reviewer"].strip():
        raise ReviewError(f"{v.id}: 사람 승인자 누락")
    human_gold = approved_gold(row, human["gold"])
    if v.human_advice is not None:
        if human["revision"] < v.human_advice.revision:
            raise ReviewError(f"{v.id}: 검수 당시보다 오래된 사람 결정입니다.")
        if human["revision"] == v.human_advice.revision:
            equal = ai_gold is not None and meaning(ai_gold) == meaning(human_gold)
            if v.human_advice.decision == "agree" and not equal:
                raise ReviewError(f"{v.id}: 일치 권고와 실제 정답 차이")
            if v.human_advice.decision != "agree":
                return "needs_review", None, v.human_advice.reason
    return "human_reviewed", human_gold, None


def selection(root=ROOT, db_path=None):
    """035의 공개 자료·가족·대화 누출 검사를 적용하고 train/validation/candidate만 연결한다."""
    root = Path(root)
    original = file_rows(root)
    verdicts = load_verdicts(root)
    people = human_snapshot(db_path or root / "data/review/phase5/reviews.sqlite3")
    if set(verdicts) != {r["id"] for q in QUEUES for r in original[q]}:
        raise ReviewError("검수 기록과 전체 대상 ID가 일치하지 않습니다.")
    entries = []
    for queue in QUEUES:
        if people[queue].keys() - {r["id"] for r in original[queue]}:
            raise ReviewError("사람이 검수한 원본이 사라졌습니다.")
        for index, row in enumerate(original[queue]):
            v = verdicts[row["id"]]
            if v.queue != queue:
                raise ReviewError(f"{v.id}: 분할이 다릅니다.")
            human = people[queue].get(v.id)
            status, gold, question = resolve(row, v, human)
            entries.append(dict(row=row, index=index, review=v.model_dump(exclude_none=True), gold=gold,
                                status=status, queue=queue, question=question,
                                human_revision=human["revision"] if human else None,
                                human_status=human["status"] if human else None))
    return entries


def overview(entries):
    """개발자 UI와 보고서에는 사람이 판단할 행과 모든 상태의 실제 분모를 제공한다."""
    counts = Counter(e["status"] for e in entries)
    items = {}
    for e in entries:
        v = e["review"]
        items[v["id"]] = dict(status=e["status"], ai_status=v["status"], ai_gold=v.get("gold"),
                              reason=v["reason"], advice=v.get("human_advice"), question=e["question"],
                              queue=e["queue"], index=e["index"], text=e["row"]["text"])
    return {"counts": dict(counts), "items": items}


def eligible(entries, split):
    queues = {"train", "candidate"} if split == "train" else {"validation"}
    return [e for e in entries if e["queue"] in queues and e["status"] in {"ai_reviewed", "human_reviewed"}]


def experiment_bundle(root):
    """각 학습 행의 주체·출처와 결정 지문을 고정하고 사람이 승인한 것처럼 표시하지 않는다."""
    entries = selection(root)
    groups = {split: eligible(entries, split) for split in ("train", "validation")}
    validate_partitions({split: [e["row"] for e in rows] for split, rows in groups.items()})
    records = {}
    for split, rows in groups.items():
        records[split] = []
        for e in rows:
            row, v = e["row"], e["review"]
            record = dict(id=row["id"], family=row["family"], queue=e["queue"], source_hash=v["source_hash"],
                          review_subject="human" if e["status"] == "human_reviewed" else "Codex",
                          review_status=e["status"], human_revision=e["human_revision"],
                          decision_sha256=fingerprint(v), messages=chat_example({**row, "gold": e["gold"]}))
            records[split].append(record)
    return encode_records(records, FORMAT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("audit", "export", "fit"))
    parser.add_argument("--bundle", type=Path, default=ROOT / "data/processed/phase6/codex-v1")
    parser.add_argument("--run", type=Path, default=ROOT / "data/models/phase6/codex-v1")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    try:
        if args.mode == "audit":
            report = overview(selection())
            result = {"counts": report["counts"], "attention": [
                {"id": key, "text": item["text"], "question": item["question"]}
                for key, item in report["items"].items() if item["status"] == "needs_review"]}
        elif args.mode == "export":
            result = export_bundle(ROOT, args.bundle, encode=experiment_bundle)
        else:
            result = fit(ROOT, args.bundle, args.run, read_config(args.config), encode=experiment_bundle)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"실험을 진행할 수 없습니다. {exc}\n")


if __name__ == "__main__":
    main()
