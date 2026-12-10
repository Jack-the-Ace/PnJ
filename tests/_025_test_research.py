"""합성 말뭉치와 학습용 메시지·값 검증의 회귀 검사. 입력은 연구용 예문, 출력은 pytest 단언이다.
07/05 fine tuning_lora 셀 4의 대화 형식, 수업 외의 분할 누출·폐쇄 어휘·자기보고 척도 검사.
"""
import json
import unicodedata
from copy import deepcopy
from pathlib import Path

import pytest

from research._021_annotation import validate_prediction
from research._024_compare import evaluate, generation_schema, load_cases, messages, sft_lines


def test_partitions_and_provenance():
    groups = load_cases(include_final=True)
    assert {k: len(v) for k, v in groups.items()} == {"train": 9, "validation": 4, "final": 8}
    old = json.loads(Path(__file__).with_name("018_intent_cases.json").read_text(encoding="utf-8"))["cases"]
    def normalized(text):
        return " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    assert {normalized(r["text"]) for r in old}.isdisjoint(normalized(r["text"]) for r in groups["final"])
    assert "final" not in load_cases()
    for rows in groups.values():
        for row in rows:
            assert (row["source"], row["human_review"]) == ("ai_synthetic", "pending")
            user_input = json.loads(messages(row)[1]["content"])
            assert user_input == {"text": row["text"], "previous": row["previous"]}


def test_self_report_requires_original_evidence_and_scale():
    row = next(r for r in load_cases()["train"] if r["id"] == "T8")
    gold = deepcopy(row["gold"])
    assert validate_prediction(json.dumps(gold), row["text"]).mentions[0].intensity.value == 7
    for text in ("7점", "0.7/10", "8/10", "80점 만점에 7점"):
        gold["mentions"][0]["intensity"]["evidence"] = text
        with pytest.raises(ValueError):
            validate_prediction(json.dumps(gold), text)
    gold["mentions"][0]["intensity"]["evidence"] = "7/10"
    with pytest.raises(ValueError):
        validate_prediction(json.dumps(gold), "기분이 좀 나아졌어.")
    gold["mentions"][0]["subject"] = "companion"
    with pytest.raises(ValueError):
        validate_prediction(json.dumps(gold), "7/10")


@pytest.mark.parametrize(("key", "value"), [
    ("subject", "speaker2"), ("time", "yesterday"), ("label", "걷고 싶대"),
    ("negated", "false"), ("intensity", 0.89),
])
def test_out_of_contract_mentions(key, value):
    row = load_cases()["train"][0]
    prediction = deepcopy(row["gold"])
    prediction["mentions"][0][key] = value
    with pytest.raises(ValueError):
        validate_prediction(json.dumps(prediction), row["text"])


def test_missing_context_and_replacement_endpoint():
    row = load_cases()["validation"][2]
    prediction = deepcopy(row["gold"])
    del prediction["state"]["context"]["time"]
    with pytest.raises(ValueError):
        validate_prediction(json.dumps(prediction), row["text"])
    prediction = deepcopy(row["gold"])
    prediction["changes"][0]["operation"] = "replace"
    with pytest.raises(ValueError):
        validate_prediction(json.dumps(prediction), row["text"])


def test_supported_dimensions_and_rejected_json():
    row = load_cases()["validation"][0]
    gold = row["gold"]
    assert all(evaluate("qwen", row, gold).values())
    assert not any(evaluate("qwen", row, None).values())
    assert set(evaluate("bert", row, gold)) == {"emotions"}
    assert "subject" not in evaluate("rules", row, gold)


def test_training_export_and_constrained_generation():
    rows = load_cases()["train"]
    examples = [json.loads(line)["messages"] for line in sft_lines(rows, vocabulary=True)]
    assert len(examples) == len(rows)
    for example, row in zip(examples, rows, strict=True):
        assert [m["role"] for m in example] == ["system", "user", "assistant"]
        assert json.loads(example[-1]["content"]) == row["gold"]
    context = generation_schema(True)["$defs"]["TravelContext"]
    assert set(context["required"]) == {"time", "place", "budget", "transport"}
    assert "서울" in context["properties"]["place"]["items"]["enum"]
    assert "enum" not in generation_schema(False)["$defs"]["TravelContext"]["properties"]["place"]["items"]
