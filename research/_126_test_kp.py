"""11-K~P 실험 경계 검사. 06/07 BERT 셀 2의 입력·평가 구분을 모의 입력과 공개 사례에서 점검한다.
사람 답안이나 자체 모델을 불러오지 않고 평가 대상, 거절된 예측, 구획과 답변의 지문을 검사한다.
"""
import json
import pytest

from research import _116_partial_intent as partial
from research import _119_response_audit as audit
from research._123_corpus_fit import count_source


def test_pass_only_selected_inputs(monkeypatch):
    """보류 문항과 정답 메모가 평가 입력으로 새어 들어가지 않아야 한다."""
    form = {"intent":[{"id":"sample", "text":"예문", "previous":None, "memo":"보류"}, {"id":"held"}]}
    monkeypatch.setattr(partial, "verify", lambda:(form, None, None))
    assert partial.inputs({"tasks":[{"id":"sample"}]}) == [{"id":"sample", "text":"예문", "previous":None}]


def test_requires_both_mentions_and_valid_output():
    task = {"slot":"desired", "expected":["산책", "휴식"]}
    assert not partial.hit(None, task)
    assert not partial.hit({"state":{"desired":["산책"],"avoided":["휴식"]}}, task)
    assert partial.hit({"state":{"desired":["휴식","산책"]}}, task)


def test_change_must_preserve_operation():
    task = {"slot":"changes", "expected":[{"operation":"withdraw","from_value":"산책"}]}
    assert not partial.hit({"changes":[{"operation":"add","from_value":"산책"}]}, task)
    assert partial.hit({"changes":task["expected"]}, task)


def test_saved_result_cannot_be_overwritten(tmp_path):
    out = tmp_path / "frozen.json"
    partial.write_new(out, {"value":"고정"})
    with pytest.raises(FileExistsError):
        partial.write_new(out, {})
    assert json.loads(out.read_text(encoding="utf8"))["value"]=="고정"


@pytest.mark.parametrize("bad", ["digest","misplaced_uncertainty","generic"])
def test_reject_mismatched_audit(bad):
    rows = [dict(reply=str(i),ms=1,haeyo=True,lang="ko",repeated_sentence=False) for i in range(20)]
    review = dict(digest=audit.fingerprint([r["reply"] for r in rows]),specific=[],unsupported=[],
                  generic=[],misplaced_uncertainty=[])
    assert audit.summarize({"rows":rows},review)["unique"]==20
    review[bad] = {"digest":"다른 답변","misplaced_uncertainty":[11],"generic":[3,3]}[bad]
    with pytest.raises(ValueError):
        audit.summarize({"rows":rows}, review)


def test_pairs_count_only_training_and_correct_role(tmp_path):
    path = tmp_path / "dialogs.jsonl"
    rows = [dict(split=split,turns=[dict(role="listener",text="앞"),dict(role="speaker",text="중간"),
                                  dict(role="listener",text="들었어요."),dict(role="listener",text="또")])
            for split in ["train","validation","test"]]
    path.write_text("\n".join(json.dumps(r) for r in rows),encoding="utf8")
    stats=count_source(path)
    assert stats["pairs"]==stats["ending_yo"]==stats["dialogs_with_pairs"]==1
    assert stats["train"]==stats["validation"]==stats["test"]==1
