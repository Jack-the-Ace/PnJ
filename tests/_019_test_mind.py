"""오늘의 마음 API와 합성 평가 사례를 검증한다. 수업 외 추가한 평가·서비스 통합 검사.
입력은 공개된 합성 문장과 정답이다. 출력은 슬롯별 차이와 세션·비저장 동작의 검사 결과다.
"""

import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path

import pytest

from backend._001_database import database
from backend._015_intent import MindRequest, analyze
from tests._013_test_api import ORIGIN, body, client, enroll, full_answers, submit

CORPUS = Path(__file__).with_name("018_intent_cases.json")
ENDPOINT = "/api/mind/analyze"
FIELDS = ("emotions", "desired", "avoided", "required", "preferences")
CONTEXT_FIELDS = ("time", "place", "budget", "transport")


def cases():
    return json.loads(CORPUS.read_text(encoding="utf-8"))["cases"]


def interpret(case):
    """서버와 같은 입력 검증·해석 함수를 사용해 합성 문장을 재현한다."""
    request = MindRequest(text=case["text"], previous=case.get("previous"))
    return analyze(request.text, request.previous).model_dump(mode="json")


def differences(case, result):
    """슬롯은 순서와 무관하게 비교한다. 변경 연산은 발생 순서와 양쪽 대상을 확인한다."""
    expected = case["expected"]
    state = result["state"]
    slots = [(key, expected[key], state[key]) for key in FIELDS]
    slots.extend(
        (f"context.{key}", expected["context"][key], state["context"][key])
        for key in CONTEXT_FIELDS
    )
    errors = {key: {"gold": gold, "actual": actual} for key, gold, actual in slots
              if sorted(gold) != sorted(actual)}
    actions = [{key: entry[key] for key in ("operation", "from_value", "to_value")}
               for entry in result["changes"]]
    if actions != expected["changes"]:
        errors["changes"] = {"gold": expected["changes"], "actual": actions}
    if "status" in expected and result["status"] != expected["status"]:
        errors["status"] = {"gold": expected["status"], "actual": result["status"]}
    return errors


def test_dataset_groups_and_labels():
    rows = cases()
    assert len({row["id"] for row in rows}) == len(rows)
    assert {row["split"] for row in rows} == {"train", "dev", "heldout"}
    families, normalized = {}, {}
    for row in rows:
        split = row["split"]
        assert families.setdefault(row["family_id"], split) == split
        text = " ".join(unicodedata.normalize("NFKC", row["text"]).casefold().split())
        assert normalized.setdefault(text, split) == split
        assert all(isinstance(row["expected"][key], list) for key in (*FIELDS, "changes"))
        assert set(row["expected"]["context"]) == set(CONTEXT_FIELDS)


@pytest.mark.parametrize("case", [row for row in cases() if row["id"] in {
    "D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08",
}], ids=lambda row: row["id"])
def test_requested_examples(case):
    result = interpret(case)
    errors = differences(case, result)
    assert not errors, errors
    assert result["unknowns"]  # 예문 모두 미정인 여행 조건이 하나 이상 있다.


def test_previous_budget_and_transport_are_revised():
    first = analyze("버스로 갈래. 예산은 1만원 이하야.")
    next_result = analyze("버스는 싫어. 지하철로 갈래. 예산은 2만원 정도야.", first.state)
    assert first.state.context.budget == first.state.required == ["10000원 이하"]
    assert next_result.state.context.budget == ["20000원 정도"]
    assert next_result.state.context.transport == ["지하철"]
    assert next_result.state.avoided == ["버스"]
    assert not next_result.state.required


def test_private_endpoint_rejects_invalid_inputs(client):
    assert client.post(ENDPOINT, json={"text": "피곤해"}).status_code == 401
    enroll(client)
    invalid_origin = client.post(ENDPOINT, json={"text": "피곤해"},
                                 headers={"origin": "https://elsewhere.example"})
    assert invalid_origin.status_code == 403
    client.headers.pop("origin")
    assert client.post(ENDPOINT, json={"text": ""}).status_code == 403
    client.headers["origin"] = ORIGIN
    private = "검증전용-미저장문장"
    for invalid in ({"text": private * 200}, {"text": 7}, {"text": "", "user_id": 1},
                    {"text": "", "previous": {"emotions": [private]}}):
        response = client.post(ENDPOINT, json=invalid)
        assert response.status_code == 422
        assert private not in response.text


def test_session_scoped_inputs_without_database_writes(client):
    draft = enroll(client)["draft"]
    profile = submit(client, draft, body(draft, full_answers())).json()
    with database() as db:
        before = list(db.iterdump())
    marker = "브라우저테스트식별문자"
    response = client.post(ENDPOINT, json={"text": "피곤하지만 춤추고 싶어. " + marker})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert marker not in response.text
    result = response.json()
    assert "춤" in result["state"]["desired"] and result["state"]["emotions"]
    assert set(result["metrics"].values()) == {None}
    assert len(result["metrics"]) == 5

    skipped = client.post(ENDPOINT, json={"text": ""}).json()
    assert skipped["status"] == "skipped"
    assert all(not skipped["state"][key] for key in FIELDS)
    reused = client.post(ENDPOINT, json={"text": "", "previous": result["state"]}).json()
    assert reused["status"] == "reused" and reused["state"] == result["state"]
    assert client.get("/api/me").json()["latest"] == profile
    with database() as db:
        assert list(db.iterdump()) == before

    client.post("/api/logout")
    assert client.post(ENDPOINT, json={"text": ""}).status_code == 401
    enroll(client, email="second-mind@example.com")
    other = client.post(ENDPOINT, json={"text": ""}).json()
    assert other["state"] == skipped["state"]


def report(split):
    """규칙을 고정한 후 지정 분할만 비교한다. 불일치도 남겨 다음 모델의 기준으로 쓴다."""
    rows = [r for r in cases() if r["split"] == split]
    failed_fields = Counter()
    exact = 0
    for row in rows:
        result = interpret(row)
        errors = differences(row, result)
        failed_fields.update(errors.keys())
        exact += not errors
        print(json.dumps({"id": row["id"], "text": row["text"], "status": result["status"],
                          "state": result["state"], "changes": result["changes"],
                          "differences": errors}, ensure_ascii=False))
    print(json.dumps({"split": split, "cases": len(rows), "exact": exact,
                      "mismatched_fields": dict(failed_fields)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="합성 정답과 개발용 해석기의 문장별 결과를 대조")
    parser.add_argument("--split", choices=["train", "dev", "heldout"], required=True)
    report(parser.parse_args().split)
