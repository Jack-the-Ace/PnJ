"""원본 JSON과 사람이 내린 검수 결정을 합쳐 읽는다. 입력은 구획·행·수정본, 출력은 편집 화면 또는 승인 행이다.
01_Python/01_basic.py 56–95행의 딕셔너리·집합·함수에서 출발했다. 변경 이력·충돌 검사·평가 봉인은 SQLite로 관리한다.
"""
from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import unicodedata

from backend._015_intent import MindState
from backend._016_baseline import ACTIVITIES, CONDITIONS, CONTEXT, EMOTIONS
from ._021_annotation import validate_prediction
from ._030_travel_compare import EXAMPLE, decode, flatten, wire_target

ROOT = Path(__file__).resolve().parents[1]
QUEUES = ("train", "validation", "candidate", "regression", "final")
DECISIONS = ("draft", "approved", "excluded", "deferred")
APPLICATION_ID = 0x504E4A35


class ReviewError(ValueError):
    """API는 검수자가 조치할 수 있는 설명과 해당 HTTP 상태를 전달한다."""
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def file_rows(root):
    """과거 공개 정답과 신규 분할의 동일 발화·가족·대화를 구분한다. 모델 결과 파일은 열지 않는다."""
    folder = root / "data/pnj"
    corpus = read_json(folder / "028_travel.json")
    groups = {"train": corpus["train"], "validation": corpus["validation"],
              "regression": read_json(folder / "029_blind.json")["final"]}
    for name, filename, key in (("candidate", "033_candidates.json", "train"),
                                ("final", "034_final_intake.json", "final")):
        path = folder / filename
        groups[name] = read_json(path)[key] if path.exists() else []

    public = [EXAMPLE, *read_json(root / "tests/018_intent_cases.json")["cases"]]
    old = read_json(root / "research/022_development.json")
    public.extend(old["train"] + old["validation"])
    public.extend(read_json(root / "research/023_final.json")["final"])
    texts, ids, families, dialogues = set(), set(), {}, {}
    for split, rows in [("historical", public), *((q, groups[q]) for q in QUEUES)]:
        # 후보는 승인 후 학습에 쓰이는 동일 분할이다. 기존 학습 가족의 대조문도 후보로 둘 수 있다.
        partition = "train" if split == "candidate" else split
        for row in rows:
            text = normalized(row["text"])
            key = row.get("id")
            family = row.get("family") or row.get("family_id")
            if not text or (split != "historical" and (not key or not family or row.get("language") not in {"ko", "en"})):
                raise ReviewError(f"{split} 자료의 ID·가족·언어·발화를 확인해 주세요.")
            if split != "historical" and (text in texts or key in ids):
                raise ReviewError(f"{split} 자료의 발화 또는 ID가 다른 사례와 겹칩니다 ({key}).")
            for value, registry in ((family, families), (row.get("dialogue_id"), dialogues),
                                    (row.get("conversation_id"), dialogues)):
                if value:
                    value = normalized(value)
                    if registry.setdefault(value, partition) != partition:
                        raise ReviewError(f"가족 또는 대화가 다른 분할에 있습니다 ({key}).")
            texts.add(text)
            if key:
                ids.add(key)
            if split == "historical":
                continue
            if row.get("previous") is not None:
                MindState.model_validate(row["previous"])
            if split == "final":
                # 최종 검수자에게 제안 정답·기존 예측·결과 지표를 전달하는 입력 자체를 거부한다.
                allowed = {"id", "family", "language", "source", "text", "previous", "dialogue_id", "conversation_id",
                           "previous_dialogue", "human_review"}
                if set(row) - allowed:
                    raise ReviewError(f"독립 평가 원문에는 제안 정답·해석 단서를 넣을 수 없습니다 ({key}).")
            elif not isinstance(row.get("gold"), dict):
                raise ReviewError(f"원본 주석이 빠졌습니다 ({key}).")
    return groups


def row_hash(queue, row):
    return fingerprint([queue, row])


def approved_gold(row, raw):
    """021의 값·근거와 030의 학습 출력 형식을 함께 검증한다. 상태 배열의 나열 순서는 의미가 없다."""
    try:
        gold = validate_prediction(raw, row["text"]).model_dump()
        sample = {"text": row["text"], "previous": row.get("previous"), "gold": gold}
        restored = decode(canonical(wire_target(sample)), sample)
        if (flatten(gold["state"]) != flatten(restored["state"]) or
                any(gold[key] != restored[key] for key in ("mentions", "changes", "uncertainty"))):
            raise ValueError("학습용 출력에서 정답을 복원할 수 없습니다.")
        return gold
    except ValueError as exc:
        raise ReviewError("정답의 허용값·필드·강도 근거·학습 출력 한도를 확인하세요. " + str(exc)) from exc


def current_decisions(conn, queue):
    rows = conn.execute("""
        SELECT d.* FROM decisions AS d
        JOIN (SELECT item, MAX(revision) AS revision FROM decisions WHERE queue=? GROUP BY item) AS latest
        ON latest.item=d.item AND latest.revision=d.revision WHERE d.queue=?
    """, (queue, queue))
    return {d["item"]: d for d in rows}


def seal_digest(rows, decisions):
    return fingerprint([[row["id"], row_hash("final", row), d["revision"], d["status"], d["gold"], d["reviewer"]]
                        for row in rows for d in [decisions[row["id"]]]])


class ReviewStore:
    def __init__(self, root=ROOT, db_path=None):
        self.root = Path(root).resolve()
        self.db_path = Path(db_path or self.root / "data/review/phase5/reviews.sqlite3").resolve()
        member_paths = {(self.root / "data/pnj.sqlite3").resolve(), (ROOT / "data/pnj.sqlite3").resolve()}
        if os.environ.get("PNJ_DB_PATH"):
            member_paths.add(Path(os.environ["PNJ_DB_PATH"]).resolve())
        if self.db_path in member_paths:
            raise ReviewError("회원 DB는 검수 저장소로 사용할 수 없습니다.")
        if self.db_path.exists() and self.db_path.stat().st_size:
            # 읽기 전용으로 파일 헤더만 확인한다. 다른 SQLite의 WAL·저널도 만들지 않는다.
            with self.db_path.open("rb") as existing:
                header = existing.read(100)
            if header[:16] != b"SQLite format 3\0" or int.from_bytes(header[68:72], "big") != APPLICATION_ID:
                raise ReviewError("이 파일은 PnJ 검수 전용 DB가 아닙니다.")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as conn:
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            app_id = conn.execute("PRAGMA application_id").fetchone()[0]
            if app_id != APPLICATION_ID and (tables or app_id):
                raise ReviewError("이 파일은 PnJ 검수 전용 DB가 아닙니다.")
            conn.executescript(f"""
                PRAGMA application_id={APPLICATION_ID};
                CREATE TABLE IF NOT EXISTS decisions(
                    queue TEXT NOT NULL, item TEXT NOT NULL, revision INTEGER NOT NULL, source_hash TEXT NOT NULL,
                    status TEXT NOT NULL, gold TEXT, reviewer TEXT NOT NULL, note TEXT NOT NULL,
                    saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(queue,item,revision));
                CREATE TABLE IF NOT EXISTS cursors(queue TEXT PRIMARY KEY, item TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS final_seal(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    digest TEXT NOT NULL, reviewer TEXT NOT NULL, sealed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            """)

    @contextmanager
    def transaction(self, write=False):
        with closing(sqlite3.connect(self.db_path, timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield conn

    @staticmethod
    def select(groups, queue, index):
        if queue not in groups or type(index) is not int or not 0 <= index < len(groups[queue]):
            raise ReviewError("해당 검수 문장을 찾을 수 없습니다.", 404)
        return groups[queue][index]

    @staticmethod
    def item_view(row, queue, index, decision):
        digest = row_hash(queue, row)
        stale = decision is not None and decision["source_hash"] != digest
        source_gold = None if queue == "final" else row["gold"]
        effective = source_gold
        if decision and not stale:
            effective = json.loads(decision["gold"]) if decision["gold"] is not None else None
        return {"id": row["id"], "family": row["family"], "language": row["language"], "text": row["text"],
                "previous": row.get("previous"), "previous_dialogue": row.get("previous_dialogue"),
                "source": row.get("source"), "queue": queue, "index": index,
                "original_gold": source_gold, "gold": effective,
                "status": "stale" if stale else decision["status"] if decision else "pending",
                "revision": decision["revision"] if decision else 0, "source_hash": digest,
                "reviewer": decision["reviewer"] if decision else "", "note": decision["note"] if decision else ""}

    def get_item(self, queue, index):
        groups = file_rows(self.root)
        row = self.select(groups, queue, index)
        with self.transaction() as conn:
            decision = current_decisions(conn, queue).get(row["id"])
            return self.item_view(row, queue, index, decision)

    def summary(self):
        groups = file_rows(self.root)
        with self.transaction() as conn:
            queues = {}
            for queue in QUEUES:
                decisions = current_decisions(conn, queue)
                cursor = conn.execute("SELECT item FROM cursors WHERE queue=?", (queue,)).fetchone()
                index, counts = 0, Counter(dict.fromkeys(("pending", *DECISIONS, "stale"), 0))
                for i, row in enumerate(groups[queue]):
                    if cursor and row["id"] == cursor["item"]:
                        index = i
                    counts[self.item_view(row, queue, i, decisions.get(row["id"]))["status"]] += 1
                queues[queue] = {"total": len(groups[queue]), "cursor": index, "counts": dict(counts)}
            selected = conn.execute("SELECT value FROM preferences WHERE key='active_queue'").fetchone()
            sealed = conn.execute("SELECT 1 FROM final_seal").fetchone() is not None
            return {"queues": queues, "active_queue": selected[0] if selected else "train", "final_sealed": sealed,
                    "vocab": {"emotions": list(EMOTIONS), "activities": list(ACTIVITIES),
                              "conditions": list(CONDITIONS), "context": {k: list(v) for k, v in CONTEXT.items()}}}

    @staticmethod
    def remember(conn, queue, item_id):
        conn.execute("INSERT OR REPLACE INTO cursors VALUES(?, ?)", (queue, item_id))
        conn.execute("INSERT OR REPLACE INTO preferences VALUES('active_queue', ?)", (queue,))

    def cursor(self, queue, index):
        row = self.select(file_rows(self.root), queue, index)
        with self.transaction(write=True) as conn:
            self.remember(conn, queue, row["id"])

    def save(self, queue, index, *, revision, source_hash, status, gold, reviewer="", note=""):
        """한 트랜잭션에서 지문과 수정 번호를 다시 보고 원본에 손대지 않은 새 결정을 기록한다."""
        reviewer = reviewer.strip()
        if status not in DECISIONS or (status == "approved" and (not reviewer or gold is None)):
            raise ReviewError("승인하려면 검수자 별칭과 작성한 정답이 모두 필요합니다.")
        with self.transaction(write=True) as conn:
            row = self.select(file_rows(self.root), queue, index)
            if queue == "final" and conn.execute("SELECT 1 FROM final_seal").fetchone():
                raise ReviewError("독립 평가가 이미 고정되어 수정할 수 없습니다.", 409)
            last = current_decisions(conn, queue).get(row["id"])
            if source_hash != row_hash(queue, row) or revision != (last["revision"] if last else 0):
                raise ReviewError("원본 또는 검수가 변경됐습니다. 최신 문장을 다시 열어 주세요.", 409)
            packed = None
            if gold is not None:
                if not isinstance(gold, dict):
                    raise ReviewError("정답은 JSON 객체로 작성하세요.")
                try:
                    packed = canonical(gold)
                except (ValueError, TypeError) as exc:
                    raise ReviewError("정답은 표준 JSON 값으로 작성하세요.") from exc
                if status == "approved":
                    packed = canonical(approved_gold(row, packed))
            conn.execute("""INSERT INTO decisions(queue,item,revision,source_hash,status,gold,reviewer,note)
                            VALUES(?,?,?,?,?,?,?,?)""",
                         (queue, row["id"], revision + 1, source_hash, status, packed, reviewer, note))
            self.remember(conn, queue, row["id"])
            return self.item_view(row, queue, index, current_decisions(conn, queue)[row["id"]])

    @staticmethod
    def verify_final(rows, decisions):
        if not rows or {row["id"] for row in rows} != decisions.keys():
            raise ReviewError("모든 독립 평가 문장에 승인 또는 제외 결정을 먼저 기록하세요.", 409)
        if not any(d["status"] == "approved" for d in decisions.values()):
            raise ReviewError("고정할 독립 평가에는 승인한 정답이 한 개 이상 필요합니다.", 409)
        for row in rows:
            d = decisions[row["id"]]
            if d["status"] not in {"approved", "excluded"} or d["source_hash"] != row_hash("final", row):
                raise ReviewError("새로 바뀌거나 검수가 끝나지 않은 독립 평가 문장이 있습니다.", 409)
        return seal_digest(rows, decisions)

    def seal_final(self, reviewer):
        if not reviewer.strip():
            raise ReviewError("평가를 고정할 검수자 별칭이 필요합니다.")
        with self.transaction(write=True) as conn:
            rows = file_rows(self.root)["final"]
            digest = self.verify_final(rows, current_decisions(conn, "final"))
            sealed = conn.execute("SELECT digest FROM final_seal").fetchone()
            if sealed:
                if sealed[0] != digest:
                    raise ReviewError("고정 이후 독립 평가 원본이 변경되었습니다.", 409)
            else:
                conn.execute("INSERT INTO final_seal(singleton,digest,reviewer) VALUES(1,?,?)", (digest, reviewer.strip()))
            return {"final_sealed": True, "digest": digest}

    def approved_snapshot(self, queues):
        """여러 구획의 현재 승인본을 동일 SQLite 스냅숏에서 읽고, 이전 승인과 원본 지문을 재대조한다."""
        groups = file_rows(self.root)
        result = {}
        with self.transaction() as conn:
            for queue in queues:
                if queue not in groups:
                    raise ReviewError("알 수 없는 검수 구획입니다.")
                rows = groups[queue]
                decisions = current_decisions(conn, queue)
                if queue == "final":
                    sealed = conn.execute("SELECT digest FROM final_seal").fetchone()
                    if not sealed or sealed[0] != self.verify_final(rows, decisions):
                        raise ReviewError("독립 평가 정답이 고정되지 않았거나 지문이 달라졌습니다.", 409)
                approved = {item: d for item, d in decisions.items() if d["status"] == "approved"}
                if approved.keys() - {r["id"] for r in rows}:
                    raise ReviewError("승인했던 원본이 사라졌습니다. 원본 판본을 확인하세요.", 409)
                result[queue] = []
                for row in rows:
                    d = approved.get(row["id"])
                    if d is None:
                        continue
                    if d["source_hash"] != row_hash(queue, row) or not d["reviewer"].strip():
                        raise ReviewError("원본과 승인 결정의 지문 또는 검수자가 달라졌습니다.", 409)
                    gold = approved_gold(row, d["gold"])
                    result[queue].append({**row, "gold": gold, "human_review": "approved",
                                          "reviewed_by": d["reviewer"], "review_revision": d["revision"],
                                          "review_queue": queue, "source_hash": d["source_hash"]})
        return result

    def approved_rows(self, queue):
        return self.approved_snapshot((queue,))[queue]
