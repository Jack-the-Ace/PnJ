"""대화 주석의 근거, 이전 값·SFT 왕복, 평가 경계를 검사한다.
07/05 fine tuning_lora 셀 4의 messages 형식. 입력은 비식별 합성 단위 예문, 출력은 pytest 단언이다.
"""
import json
from copy import deepcopy

import pytest

from research._030_travel_compare import EXAMPLE, EXAMPLE_OUT, decode, grounded_messages, project, slot_scores
from research._031_qwen_probe import approved, chat_example, validate_partitions


def sample():
    row = {**EXAMPLE, "id": "unit"}
    row["gold"] = decode(json.dumps(EXAMPLE_OUT), row)
    return row


def test_quotes_and_previous_slots():
    row = sample()
    for wrong in (None, "", "다른 말"):
        out = deepcopy(EXAMPLE_OUT)
        out["facts"][0]["quote"] = wrong
        with pytest.raises(ValueError):
            decode(json.dumps(out), row)
    row["previous"] = {"desired": ["전시"]}
    out["facts"][0]["quote"] = None
    assert decode(json.dumps(out), row)["state"]["desired"] == ["전시"]
    out["facts"][0]["slot"] = "avoided"
    with pytest.raises(ValueError):
        decode(json.dumps(out), row)


def test_invalid_values_are_rejected():
    row = sample()
    for bad in ("여행과 다른 자유문", "999시"):
        out = deepcopy(EXAMPLE_OUT)
        out["facts"][0].update(slot="time", value=bad)
        with pytest.raises(ValueError):
            decode(json.dumps(out), row)
    out = deepcopy(EXAMPLE_OUT)
    out["facts"].append(out["facts"][0])
    with pytest.raises(ValueError):
        decode(json.dumps(out), row)


def test_sft_roundtrip_and_review_gate():
    row = sample()
    chat = chat_example(row)
    assert chat[:-1] == grounded_messages(row)
    assert json.loads(chat[-2]["content"]) == {"text": row["text"], "previous": None}
    assert decode(chat[-1]["content"], row) == row["gold"]
    assert approved([dict(row, human_review="pending", reviewed_by="someone")]) == []
    assert approved([dict(row, human_review="approved")]) == []


def test_partial_coverage_and_vacuous_negatives():
    assert project(["anger"]) is None
    assert project(["neutral"]) == {"state": {"emotions": []}}
    assert project(["joy", "admiration"]) == {"state": {"emotions": ["기쁨"]}}
    row = sample()
    scores, extra = slot_scores("aihub86-bert", row, None)
    assert scores == {"emotions": False}
    assert extra is None
    scores, extra = slot_scores("qwen-grounded", row, None)
    assert not any(scores.values())
    assert extra is None


def test_corpus_leakage_checks_before_export():
    train = {"text": "A new unit fixture.", "family": "unit-family-one", "id": "U1"}
    valid = {"text": "Another unit fixture.", "family": "unit-family-two", "id": "U2"}
    validate_partitions({"train": [train], "validation": [valid]})
    for changed in ({"text": " A  NEW unit FIXTURE."}, {"family": train["family"]},
                    {"id": train["id"]}, {"text": EXAMPLE["text"]}):
        with pytest.raises(ValueError):
            validate_partitions({"train": [train], "validation": [dict(valid, **changed)]})
