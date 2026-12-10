"""검수본 내보내기, 정답 토큰 마스크, 평가 항목별 분모를 작은 격리 예시로 확인한다.
07/05 fine tuning_lora 셀 4·11의 메시지와 loss를 참고했다. 실자료에 검수 결정을 쓰지 않는다.
"""
import json
from copy import deepcopy

import pytest

from backend._015_intent import MindState
from research._030_travel_compare import wire_target
from research._041_reviewed_training import checked_bundle, collate_examples, export_bundle, tokenized_example
from research._042_reviewed_evaluation import excess_annotations, inspect_generated, score, strict_json, summarize


def sample(key, **slots):
    state = MindState(**slots).model_dump()
    return {"id": key, "family": key, "text": f"{key} 산책하고 싶어요.", "previous": None,
            "source": "test_fixture", "human_review": "approved", "source_hash": "mock",
            "review_revision": 1, "reviewed_by": "fixture", "language": "ko",
            "gold": {"state": state, "mentions": [], "changes": [], "uncertainty": "none"}}


class FixtureStore:
    def __init__(self):
        self.rows = {"train": [sample("train")], "validation": [sample("val")], "candidate": []}

    def approved_snapshot(self, queues):
        return {queue: self.rows[queue] for queue in queues}


def test_bundle_requires_both_splits_and_matches_latest_decision(tmp_path):
    store = FixtureStore()
    target = tmp_path / "bundle"
    export_bundle(store, target)
    assert checked_bundle(store, target)["train"][0]["messages"][-1]["role"] == "assistant"
    with pytest.raises(FileExistsError):
        export_bundle(store, target)
    store.rows["train"][0]["review_revision"] += 1
    with pytest.raises(ValueError, match="변경"):
        checked_bundle(store, target)
    store.rows["validation"].clear()
    with pytest.raises(ValueError, match="승인"):
        export_bundle(store, tmp_path / "empty")
    assert not (tmp_path / "empty").exists()


def test_bundle_rejects_modified_completion(tmp_path):
    target = tmp_path / "bundle"
    store = FixtureStore()
    export_bundle(store, target)
    (target / "train.jsonl").write_bytes(b"{}\n")
    with pytest.raises(ValueError, match="변경"):
        checked_bundle(store, target)


def test_only_last_answer_and_its_eos_have_loss():
    class Tokenizer:
        eos_token_id = 9

        def apply_chat_template(self, messages, **options):
            assert [m["role"] for m in messages] == ["user", "assistant", "user"]
            assert options["add_generation_prompt"] and not options["enable_thinking"]
            return [2, 7, 3]

        def encode(self, content, add_special_tokens):
            assert content == "정답" and not add_special_tokens
            return [4, 5]

    row = {"id": "mask", "messages": [{"role": r, "content": c} for r, c in
           [("user", "시연"), ("assistant", "예시 답"), ("user", "새 질문"), ("assistant", "정답")]]}
    encoded = tokenized_example(Tokenizer(), row, 6)
    assert encoded["labels"] == [-100, -100, -100, 4, 5, 9]
    padded = collate_examples([encoded, {"input_ids": [2, 9], "labels": [-100, 9]}], pad_id=9)
    assert padded["labels"][1] == [-100, 9, -100, -100, -100, -100]
    assert padded["attention_mask"][1] == [1, 1, 0, 0, 0, 0]
    with pytest.raises(ValueError, match="max_length"):
        tokenized_example(Tokenizer(), row, 5)


@pytest.mark.parametrize("raw", ['{"a":1,"a":2}', 'NaN', '{"a":Infinity}'])
def test_rejects_nonstandard_json(raw):
    with pytest.raises(ValueError):
        strict_json(raw)


def test_wire_contract_grounding_and_semantics_are_independent():
    row = sample("walk", desired=["산책"])
    wire = wire_target(row)
    raw = json.dumps(wire, ensure_ascii=False)
    out, checks = inspect_generated(raw, row)
    assert all(checks.values()) and score("qwen-before", row, out)[0]["request_exact"]
    _, checks = inspect_generated("{}", row)
    assert checks["json_syntax"] and not checks["wire_fields"]
    wire["facts"][0]["quote"] = "인용되지 않은 문구"
    out, checks = inspect_generated(json.dumps(wire), row)
    assert out is None and checks["pnj_contract"] and not checks["grounded"]
    wire["facts"][0].update(value="허용되지 않은 활동", quote=row["text"])
    assert not inspect_generated(json.dumps(wire), row)[1]["pnj_contract"]
    wire["facts"] = []
    out, checks = inspect_generated(json.dumps(wire), row)
    assert all(checks.values()) and not score("qwen-after", row, out)[0]["request_exact"]


def test_positive_avoid_denominator_and_rejection():
    rows = [sample(str(i)) for i in range(4)] + [sample("avoid", avoided=["음주"])]
    records = []
    for row in rows:
        out = deepcopy(row["gold"]) if not row["gold"]["state"]["avoided"] else None
        flags, extra, counts = score("qwen-after", row, out)
        records.append({"metrics": flags, "extra_facts": extra, "positive_avoid_labels": counts, "ms": 2})
    report = summarize(records)
    assert report["correct_total"]["avoided_exact"] == [4, 5]
    assert report["correct_total"]["positive_avoid_exact"] == [0, 1]
    assert report["positive_avoid"]["fn"] == 1 and report["positive_avoid"]["precision"] is None
    assert report["extra_rows_among_usable"] == [0, 4]


def test_subject_time_uncertainty_and_ordered_changes():
    row = sample("change")
    gold = row["gold"]
    gold["uncertainty"] = "ambiguous"
    gold["changes"] = [{"operation": "withdraw", "from_value": "산책", "to_value": None},
                       {"operation": "add", "from_value": None, "to_value": "카페"}]
    gold["mentions"] = [{"kind": "activity", "label": "카페", "subject": "companion",
                         "time": "past", "negated": False, "intensity": None}]
    out = deepcopy(gold)
    out["changes"].reverse()
    out["mentions"][0].update(subject="self", time="present")
    out["uncertainty"] = "none"
    out["state"]["desired"] = ["카페"]
    flags, extra, _ = score("qwen-after", row, out)
    assert extra == [("desired", "카페")]
    assert excess_annotations(gold, out) == {"mentions": 1, "changes": 0}
    assert not any(flags[k] for k in ["changes_exact", "subject", "time", "request_exact", "defer_on_uncertain", "annotation_exact"])
    emotion_only = score("aihub271-bert", row, {"state": {"emotions": []}})[0]
    assert set(emotion_only) == {"emotion_exact"}
