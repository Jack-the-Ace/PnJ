"""격리 예문으로 Codex 선정·사람 우선권·번들 출처를 확인한다. 입력은 가짜 검수 결정, 출력은 회귀 검사다.
07/05 fine tuning_lora 셀 4의 메시지 구성을 사용한다. 실제 회원·검수 DB에는 쓰지 않는다.
"""
from contextlib import closing
import json
import sqlite3

import pytest

from backend._015_intent import MindState
from research import _049_ai_experiment as exp
from research._035_review_store import ReviewStore, canonical, row_hash
from research._041_reviewed_training import checked_bundle, encoded_bundle, export_bundle


def fixture_row(key):
    return dict(id=key, family=key, language="ko", text=f"{key}에서 산책하고 싶어요.",
                previous=None, gold={"state": MindState(desired=["산책"]).model_dump(),
                "mentions": [], "changes": [], "uncertainty": "none"})


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    groups = {q: [fixture_row("fixture-" + q)] for q in exp.QUEUES}
    monkeypatch.setattr(exp, "file_rows", lambda root: groups)
    db = ReviewStore(tmp_path).db_path
    folder = tmp_path / "data/pnj"
    folder.mkdir()
    for file, (queue, rows) in zip(exp.SHARDS, groups.items(), strict=True):
        row = rows[0]
        review = dict(id=row["id"], queue=queue, source_hash=row_hash(queue, row), status="ai_reviewed",
                      gold=row["gold"], reason="산책을 희망하고 감정은 명시하지 않았다.")
        doc = {"version": "codex-semantic-v1", "reviewer": "Codex", "rows": [review]}
        (folder / file).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return tmp_path, groups, db


def test_provenance_and_conflicting_modes(experiment):
    root, groups, db = experiment
    artifact = root / "experiment-bundle"
    manifest = export_bundle(root, artifact, encode=exp.experiment_bundle)
    assert manifest["format"] == exp.FORMAT and manifest["counts"] == {"train": 2, "validation": 1}
    rows = checked_bundle(root, artifact, encode=exp.experiment_bundle)
    assert all(r["review_subject"] == "Codex" and r["human_revision"] is None for r in rows["train"])
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("select count(*) from decisions").fetchone()[0] == 0
    row = groups["candidate"][0]
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("insert into decisions(queue,item,revision,source_hash,status,gold,reviewer,note) values(?,?,?,?,?,?,?,?)",
                     ("candidate",row["id"],1,row_hash("candidate",row),"excluded",None,"fixture",""))
        conn.commit()
    with pytest.raises(ValueError, match="변경"):
        checked_bundle(root, artifact, encode=exp.experiment_bundle)
    gates = type("Fixture", (), {"approved_snapshot": lambda self, qs: {q: [] for q in qs}})()
    with pytest.raises(ValueError, match="사람 승인"):
        encoded_bundle(gates)


def test_human_resolution_and_stale_source(experiment):
    root, groups, _ = experiment
    row = groups["train"][0]
    v = exp.load_verdicts(root)[row["id"]]
    human = dict(status="approved",source_hash=v.source_hash,gold=canonical(v.gold),reviewer="테스트",revision=1)
    advice = exp.Advice(revision=1,decision="recommend_change",reason="감정 근거를 다시 읽어 주세요.")
    v.human_advice = advice
    assert exp.resolve(row,v,human)[0] == "needs_review"
    human["revision"] = 2
    assert exp.resolve(row,v,human)[0] == "human_reviewed"
    assert exp.resolve(row,v,{**human,"status":"deferred"})[0] == "needs_review"
    with pytest.raises(ValueError, match="원본이 변경"):
        exp.resolve({**row,"text":"달라진 원문"},v,human)


def test_duplicate_missing_and_final_rejected(experiment):
    root, groups, _ = experiment
    path = root / "data/pnj" / exp.SHARDS[0]
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["rows"].append(doc["rows"][0])
    path.write_text(json.dumps(doc),encoding="utf-8")
    with pytest.raises(ValueError, match="중복"):
        exp.load_verdicts(root)
    doc["rows"] = []
    path.write_text(json.dumps(doc),encoding="utf-8")
    with pytest.raises(ValueError, match="ID"):
        exp.selection(root)
    with pytest.raises(ValueError):
        exp.Verdict.model_validate(dict(id="blind",queue="final",source_hash="x",status="ai_reviewed",gold={},reason="x"))
