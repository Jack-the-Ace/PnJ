"""임시 원본과 별도 DB에서 원본 분리·재개·동시 수정·독립 평가 봉인을 점검한다.
01_Python/01_basic.py 56–95행의 딕셔너리·집합을 사용한다. 실제 검수 행과 회원 DB에는 쓰지 않는다.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
import pytest

from backend._015_intent import MindState
from research._035_review_store import ROOT, ReviewError, ReviewStore
from research._036_review_api import create_app

ORIGIN = "http://127.0.0.1:8765"
GOLD = {"state": MindState().model_dump(), "mentions": [], "changes": [], "uncertainty": "none"}


def put_json(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def record(key, blind=False):
    row = {"id": key, "language": "ko", "family": f"가족 {key}", "source": "ai_synthetic",
           "text": f"{key} 전용으로 쓴 테스트 문장.", "previous": None}
    if not blind:
        row["gold"] = deepcopy(GOLD)
    return row


@pytest.fixture
def workspace():
    fixtures = ROOT / ".test-data"
    fixtures.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=fixtures) as folder:
        root = Path(folder)
        put_json(root / "tests/018_intent_cases.json", {"cases": []})
        put_json(root / "research/022_development.json", {"train": [], "validation": []})
        put_json(root / "research/023_final.json", {"final": []})
        put_json(root / "data/pnj/028_travel.json", {"train": [record("t1"), record("t2")], "validation": [record("v")]})
        put_json(root / "data/pnj/029_blind.json", {"final": [record("r")]})
        put_json(root / "data/pnj/033_candidates.json", {"train": [record("c")]})
        put_json(root / "data/pnj/034_final_intake.json", {"final": [record("f", blind=True)]})
        yield root


def decide(store, queue, status="approved", index=0, gold=GOLD):
    item = store.get_item(queue, index)
    return store.save(queue, index, revision=item["revision"], source_hash=item["source_hash"],
                      status=status, gold=gold, reviewer="테스트", note="격리 예시")


def test_overlay_editor_resume_and_original(workspace):
    store = ReviewStore(workspace)
    source = workspace / "data/pnj/028_travel.json"
    before = source.read_bytes()
    assert store.approved_rows("train") == []
    changed = dict(GOLD, uncertainty="ambiguous")
    updated = decide(store, "train", index=1, gold=changed)
    assert updated["original_gold"] == GOLD
    assert updated["gold"] == changed and updated["revision"] == 1
    reopened = ReviewStore(workspace)
    overview = reopened.summary()
    assert overview["queues"]["train"]["counts"]["approved"] == 1
    assert overview["active_queue"] == "train" and overview["queues"]["train"]["cursor"] == 1
    item = reopened.approved_rows("train")[0]
    assert item["reviewed_by"] == "테스트" and item["gold"] == changed and item["source_hash"]
    decide(reopened, "train", index=1, status="deferred", gold=None)
    assert reopened.approved_rows("train") == []
    decide(reopened, "regression")
    assert reopened.approved_snapshot(("train", "validation", "candidate")) == {"train": [], "validation": [], "candidate": []}
    assert before == source.read_bytes()


def test_stale_approval_refused_and_rereview(workspace):
    store = ReviewStore(workspace)
    prior = decide(store, "train")
    file = workspace / "data/pnj/028_travel.json"
    doc = json.loads(file.read_text(encoding="utf-8"))
    doc["train"][0]["text"] += " 수정."
    put_json(file, doc)
    current = store.get_item("train", 0)
    assert current["status"] == "stale" and current["source_hash"] != prior["source_hash"]
    with pytest.raises(ReviewError):
        store.approved_rows("train")
    with pytest.raises(ReviewError):
        store.save("train", 0, revision=1, source_hash=prior["source_hash"], status="approved", gold=GOLD, reviewer="test")
    decide(store, "train")
    assert store.approved_rows("train")[0]["review_revision"] == 2


def test_domain_and_training_wire_contract(workspace):
    store = ReviewStore(workspace)
    gold = deepcopy(GOLD)
    gold["state"]["context"].update(time=["오후 3시"], budget=["20000원 이하"])
    gold["state"]["desired"] = ["산책", "카페"]
    assert decide(store, "train", gold=gold)["gold"] == gold
    for field, value in (("desired", "없는 활동"), ("emotions", "미확인 감정")):
        invalid = deepcopy(gold)
        invalid["state"][field] = [value]
        with pytest.raises(ReviewError):
            decide(store, "train", gold=invalid)
    for key, value in (("time", "오후 79시"), ("budget", "그때 생각할래")):
        invalid = deepcopy(gold)
        invalid["state"]["context"][key] = [value]
        with pytest.raises(ReviewError):
            decide(store, "train", gold=invalid)
    # 021은 언급 수를 제한하지 않지만 030 학습용 출력 형식은 64개까지만 지원한다.
    invalid = deepcopy(gold)
    invalid["mentions"] = [{"kind": "activity", "label": "산책", "subject": "self",
                            "time": "present", "negated": False, "intensity": None}] * 65
    with pytest.raises(ReviewError):
        decide(store, "train", gold=invalid)
    assert store.approved_rows("train")[0]["gold"] == gold


def test_concurrent_review_keeps_one_decision(workspace):
    store = ReviewStore(workspace)
    item = store.get_item("candidate", 0)
    def update(alias):
        try:
            store.save("candidate", 0, revision=0, source_hash=item["source_hash"],
                       status="approved", gold=GOLD, reviewer=alias)
            return 200
        except ReviewError as exc:
            return exc.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(update, ("검수1", "검수2"))) == [200, 409]
    assert len(store.approved_rows("candidate")) == 1


def test_human_blind_seal_and_drift(workspace):
    store = ReviewStore(workspace)
    first = store.get_item("final", 0)
    assert first["original_gold"] is None and first["gold"] is None
    with pytest.raises(ReviewError):
        store.approved_rows("final")
    with pytest.raises(ReviewError):
        store.seal_final("테스트")
    decide(store, "final")
    assert store.seal_final("검수자")["final_sealed"]
    assert store.approved_rows("final")[0]["gold"] == GOLD
    with pytest.raises(ReviewError):
        decide(store, "final", status="excluded")
    file = workspace / "data/pnj/034_final_intake.json"
    data = json.loads(file.read_text(encoding="utf-8"))
    data["final"].append(record("new", blind=True))
    put_json(file, data)
    with pytest.raises(ReviewError):
        store.approved_rows("final")


@pytest.mark.parametrize("change", ["text", "family", "dialogue_id", "gold"])
def test_split_leak_or_blind_suggestion_rejected(workspace, change):
    f = record("f", blind=True)
    t = record("t1")
    if change == "dialogue_id":
        t[change] = "공통 대화"
    f[change] = t[change]
    put_json(workspace / "data/pnj/034_final_intake.json", {"final": [f]})
    put_json(workspace / "data/pnj/028_travel.json", {"train": [t], "validation": [record("v")]})
    with pytest.raises(ReviewError):
        ReviewStore(workspace).summary()


def test_local_request_validation_and_decision_actions(workspace):
    app = create_app(workspace)
    with TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 45000)) as client:
        assert client.get("/api/review", headers={"host": "unrelated.test"}).status_code == 403
        assert client.get("/.env").status_code == 404
        overview = client.get("/api/review").json()
        assert overview["queues"]["candidate"]["total"] == 1
        url = "/api/review/train/0"
        row = client.get(url).json()
        body = dict(gold=GOLD, revision=0, source_hash=row["source_hash"], reviewer="", note="", status="approved")
        assert client.put(url, json=body).status_code == 403
        assert client.put(url, json=body, headers={"origin": "http://localhost:8777"}).status_code == 403
        same = {"origin": ORIGIN}
        assert client.put(url, json=body, headers=same).status_code == 422
        invalid = dict(GOLD, uncertainty="아마도")
        assert client.put(url, json=dict(body, reviewer="test", gold=invalid), headers=same).status_code == 422
        for i, status in enumerate(("draft", "deferred", "excluded", "approved")):
            sent = dict(body, revision=i, status=status, reviewer="test")
            assert client.put(url, json=sent, headers=same).json()["status"] == status
        assert client.put(url, json=dict(body, reviewer="test"), headers=same).status_code == 409
        assert client.post("/api/review/cursor", headers=same, json={"queue":"validation","index":0}).status_code == 200
        assert client.get("/api/review").json()["active_queue"] == "validation"
    with TestClient(app, base_url=ORIGIN, client=("192.0.2.10", 45000)) as remote:
        assert remote.get("/api/review").status_code == 403


def test_reject_member_or_unrelated_database(workspace, monkeypatch):
    with pytest.raises(ReviewError):
        ReviewStore(workspace, workspace / "data/pnj.sqlite3")
    foreign = workspace / "other.sqlite3"
    with closing(sqlite3.connect(foreign)) as conn:
        conn.execute("CREATE TABLE other (id INTEGER)")
    before = (foreign.read_bytes(), foreign.stat().st_mtime_ns)
    with pytest.raises(ReviewError):
        ReviewStore(workspace, foreign)
    assert (foreign.read_bytes(), foreign.stat().st_mtime_ns) == before
    assert not list(workspace.glob("other.sqlite3-*"))
    custom_member = workspace / "elsewhere" / "accounts.db"
    monkeypatch.setenv("PNJ_DB_PATH", str(custom_member))
    with pytest.raises(ReviewError):
        ReviewStore(workspace, custom_member)
    assert not custom_member.parent.exists()
