"""감정·의도·공감 실험의 분할, 정답 토큰과 가중치 복원 경계를 인공 예제로 검증한다.

03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb의 21·27셀(결측 점검·파일 읽기)을
091처럼 활용한다. 입력은 테스트가 직접 만든 문장과 텐서이고, 출력은 pytest 단언이다.
"""
import json

import numpy as np
import pytest
import torch
from torch.nn.functional import cross_entropy

from research import _092_phase11_emotion as emotion
from research import _093_phase11_intent as intent
from research import _094_phase11_empathy as empathy


def sample(identifier, split):
    return {"id": identifier, "group": "g-" + identifier, "split": split,
            "text": "문장 " + identifier, "labels": ["기쁨"]}


def test_similarity_excludes_translation_of_a_nearby_family(monkeypatch, tmp_path):
    """한국어 표현이 학습 문장에 가까우면 같은 가족의 영어판도 검증 분모에서 뺀다."""
    grouped = {"train": [{"id": "train", "family": "source"}],
               "validation": [{"id": "a-ko", "family": "a"}, {"id": "a-en", "family": "a"}],
               "evaluation": [{"id": "b-ko", "family": "b"}]}
    audit = {"reference_sha256": {s: intent.fingerprint(rows) for s, rows in grouped.items()},
             "nearest_training_text": {"validation": [{"id": "a-ko", "char_cosine": .40}],
                                       "evaluation": [{"id": "b-ko", "char_cosine": .39}]}}
    (tmp_path / "intent-audit.json").write_text(json.dumps(audit), encoding="utf8")
    monkeypatch.setattr(intent, "OUT", tmp_path)
    excluded = intent.sensitivity_groups(grouped)
    assert {row["id"] for row in excluded["validation"]} == {"a-ko", "a-en"}
    assert not excluded["evaluation"]
    grouped["validation"][0]["id"] = "다른 판본"
    with pytest.raises(ValueError, match="판본"):
        intent.sensitivity_groups(grouped)


@pytest.mark.parametrize("fault", ["reused_group", "equivalent_text", "duplicate_id", "empty_labels", "duplicate_labels"])
def test_emotion_rejects_contaminated_or_unlabeled_input(fault):
    train, val, test = (sample(key, split) for key, split in zip("abc", ("train", "validation", "test")))
    if fault == "reused_group":
        val["group"] = train["group"]
    elif fault == "equivalent_text":
        train["text"], val["text"] = "mixed   case", "ＭＩＸＥＤ Case"
    elif fault == "duplicate_id":
        val["id"] = train["id"]
    elif fault == "empty_labels":
        val["labels"] = []
    else:
        val["labels"] = ["기쁨", "기쁨"]
    with pytest.raises(ValueError):
        emotion.audited_splits([train, val, test])


def test_emotion_prior_turn_exposure_excludes_whole_session(monkeypatch):
    grouped = {s: [sample(str(i), s)] for i, s in enumerate(("train", "validation", "test"))}
    grouped["test"].append(sample("exposed", "test"))
    monkeypatch.setattr(emotion, "past_exposure", lambda *args: ({"old"}, set(), set()))
    monkeypatch.setattr(emotion, "human_turns_86", lambda: {
        "old": {"공통 발화"}, "exposed": {"다른 발화", "공통 발화"}, "2": {"시험 전용 발화"},
    })
    panels, counts = emotion.prepare_panel("aihub86", grouped, [], eval_size=4)
    assert [row["id"] for row in panels["test"]] == ["2"]
    assert counts["test"]["excluded_previous_exposure"] == 1


def test_emotion_multilabel_metrics_count_simultaneous_truth_separately():
    gold = np.array([[1, 1], [1, 0]], dtype=int)
    pred = np.array([[1, 0], [1, 0]], dtype=int)
    scores = emotion.score_report(gold, pred, ["0", "1"], {"0": "기쁨", "1": "안도"}, True)
    assert scores["exact_accuracy"] == 0.5
    assert scores["multiple_gold_count"] == 1
    assert scores["multiple_gold_exact"] == 0


def test_intent_refuses_human_approval_on_ai_authored_source(monkeypatch):
    row = {"id": "synthetic", "use": "evaluation", "language": "ko",
           "review_subject": "Codex", "human_review": "approved"}
    monkeypatch.setattr(intent, "read_json", lambda path: {
        "format": "pnj-phase11-intent-v1", "partition": "evaluation", "rows": [row]})
    with pytest.raises(ValueError, match="검수 주체"):
        intent.new_examples("synthetic.json")


def test_intent_keeps_evaluation_and_public_probe_out_of_export(monkeypatch):
    """테스트가 제공한 자료만 열도록 해 경계 밖 평가 파일과 학습 자료의 혼입을 감지한다."""
    def case(name, use):
        return {"id": name, "family": name, "text": "고유 문장 " + name, "use": use}

    old = case("old", "train")
    extra = case("extra", "train")
    held = case("held", "evaluation")
    probe = case("probe", "public_diagnostic")
    public = case("public", "regression")
    files = {"095_intent_train.json": [extra], "096_intent_eval.json": [held, probe]}
    monkeypatch.setattr(intent, "prior_rows", lambda: (
        {"train": [{"id": "old"}], "validation": [{"id": "val"}]},
        {"train": [old], "validation": [case("val", "validation")]}))
    monkeypatch.setattr(intent, "new_examples", lambda name: files[name])
    monkeypatch.setattr(intent, "read_json", lambda path: {"029_blind.json": {"final": [public]}}[path.name])
    monkeypatch.setattr(intent, "chat_example", lambda row: [{"role": "user", "content": row["text"]}])
    monkeypatch.setattr(intent, "fingerprint", lambda row: "synthetic-hash")
    training, panels = intent.development_sets()
    assert [row["id"] for row in training["train"]] == ["old", "extra"]
    assert training["train"][-1]["review_status"] == "ai_reviewed"
    assert panels["evaluation"] == [held] and panels["public_diagnostic"] == [probe]
    assert panels["legacy"] == [public]


def write_sessions(path, rows):
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8")


def session(identifier, split, turns):
    return {"id": identifier, "split": split, "situation": "사후에만 아는 정보", "emotion": "정답",
            "turns": [{"role": role, "text": text} for role, text in turns]}


def test_empathy_uses_only_first_user_to_listener_transition(tmp_path):
    path = tmp_path / "test.jsonl"
    write_sessions(path, [session("a", "train", [
        ("listener", "인사"), ("speaker", "이전 발화"), ("speaker", "지금 발화"),
        ("listener", "정답 응답"), ("speaker", "나중 반응"), ("listener", "다음 응답"),
    ])])
    pairs = empathy.select_pairs(path, {"train": 1})
    assert [tuple(pair[1:]) for pair in pairs["train"]] == [("지금 발화", "정답 응답")]


def test_empathy_catches_label_response_reused_as_input(tmp_path):
    path = tmp_path / "test.jsonl"
    write_sessions(path, [
        session("a", "train", [("speaker", "입력 하나"), ("listener", "Shared  reply")]),
        session("b", "validation", [("speaker", "SHARED reply"), ("listener", "응답 둘")]),
    ])
    with pytest.raises(ValueError, match="구획"):
        empathy.select_pairs(path, {"train": 1, "validation": 1})


def test_empathy_loss_uses_only_the_real_next_reply_characters():
    rows = [("1", "xyz", "ab"), ("2", "x", "c")]
    vocab = empathy.charset(rows)
    batch = empathy.encode_batch(rows, vocab)
    users, lengths, replies = batch
    assert lengths.tolist() == [3, 1]
    assert replies.tolist() == [
        [empathy.BEGIN, vocab["a"], vocab["b"], empathy.END],
        [empathy.BEGIN, vocab["c"], empathy.END, empathy.PAD],
    ]
    model = empathy.ReplyModel(len(vocab) + 4)
    with torch.no_grad():
        logits, _ = model.decode(replies[:, :-1], model.context(users, lengths))
        wanted = replies[:, 1:]
        mask = wanted.ne(empathy.PAD)
        assert int(mask.sum()) == 5
        expected = cross_entropy(logits[mask], wanted[mask]).item()
    assert empathy.run_batches(model, [batch]) == pytest.approx(expected, rel=1e-5)


def test_empathy_weight_update_and_reload_keep_logits_and_answer(tmp_path):
    """한 번 갱신한 인공 모델을 다시 읽어서 정답 없이 생성한 결과와 실제 로짓을 각각 대조한다."""
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(11)
        rows = [("1", "calm", "hello"), ("2", "good", "good")]
        vocab = empathy.charset(rows)
        batch = empathy.encode_batch(rows, vocab)
        model = empathy.ReplyModel(len(vocab) + 4)
        before = model.output.weight.detach().clone()
        empathy.run_batches(model, [batch], torch.optim.Adam(model.parameters(), lr=.01))
        assert not torch.equal(before, model.output.weight)
        path = tmp_path / "weights.pt"
        torch.save({"weights": model.state_dict(), "vocab": vocab}, path)
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        restored = empathy.ReplyModel(len(checkpoint["vocab"]) + 4)
        restored.load_state_dict(checkpoint["weights"])
        users, lengths, replies = batch
        with torch.no_grad():
            a, _ = model.decode(replies[:, :-1], model.context(users, lengths))
            b, _ = restored.decode(replies[:, :-1], restored.context(users, lengths))
        torch.testing.assert_close(a, b, rtol=0, atol=0)
        assert empathy.generate(restored, checkpoint["vocab"], "calm") == empathy.generate(model, vocab, "calm")
