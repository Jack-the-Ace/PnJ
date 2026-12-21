"""여행 대화 전환 전후의 동일 격리 일정·다회 발화 평가.
[수업 기반] 01_Python/01_basic.py 69~83행의 사전·집합·목록.
[PnJ 적용] 검수용 별도 입력과 기대 조건을 읽고, 각 턴의 응답과 변경 건수를 비교한다.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".verification/travel-chat-unified"
EVAL = WORK / "blind"
SOURCE = ROOT / ".verification/cozy-companion-followup/browser-Eg7n7A/browser-test.sqlite3"
SETS = {
    "a": "17d3c96ef02dbb4cd35f7b9043cc3ea54831191bdd36d0c5c04443c7e3103b60",
    "b": "7cbbe0d252db6809210d942b5c5aa86f23db6bf1dd58a7782ed6c37601c8796b",
    "c": "1533a16aee73dd48265510667b2fbeb4165fe42f86bd0014ed0cef3467430db4",
    "d": "dbc706415378da3c683d666e3d53b0ff3a28140981d82bd8323710c1b141fd78",
    "e": "999f964779b455fe087891709e8d3b2609d8f13d2fd43b8db80313205d506270",
    "f": "dad421c3385c02ddf2280e76141e44a765bf9510d72f11d740f5d5cf35e0fc74",
    "s": "7a2ddfc37475651f78a9f047b8cecc969f496e36895990d0b2623809e56095e9",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def engine(before):
    """수정 전 편집 경로는 보존본에서 읽고 관광 자료와 245는 동일한 경로를 쓴다."""
    os.environ["PNJ_DB_PATH"] = str(EVAL / "unused.sqlite3")
    sys.path.insert(0, str(ROOT))
    import backend
    if before:
        for num in (260, 263, 266, 273, 264):
            p = next((WORK / "before/backend").glob(f"_{num}_*.py"))
            name = f"backend.{p.stem}"
            spec = importlib.util.spec_from_file_location(name, p)
            mod = importlib.util.module_from_spec(spec)
            setattr(backend, p.stem, mod)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
            if num == 263:
                mod.ROOT = ROOT
                mod.CACHE = ROOT / "data/cache/phase11-plus"
    from backend import _260_trip_edit as edit, _266_add_visit as insert

    # 270의 통제 시계와 같은 기준. 첫날이 지나고 나서도 당시의 제안을 재검산한다.
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 20, 14, tzinfo=tz)

    insert.datetime = Clock
    return edit


def setup(db, edit, expected):
    """기존 합성 여행의 일정 하나만 열고 사용자·세션·대화·진행 정보는 가져오지 않는다."""
    with closing(sqlite3.connect(SOURCE.resolve().as_uri()+"?immutable=1&mode=ro", uri=True)) as older:
        raw, = older.execute("SELECT course_json FROM travel_plans WHERE version=2 AND style='P&J'").fetchone()
    if digest(raw.encode()) != expected:
        raise ValueError("기준 여행이 달라짐")
    db.row_factory = sqlite3.Row
    edit.plans.create_tables(db)
    course = json.loads(raw)["scheduled"]
    progress = {"revision": 0, "status": "planned", "visits": dict.fromkeys(course["stop_ids"], "pending")}
    db.execute("INSERT INTO travel_plans VALUES ('check',1,'original',2,?,'P&J',?,0)",
               (raw, json.dumps(progress)))
    db.commit()
    return course


def run_one(db, edit, original, case):
    """하나의 요청과 직전 응답 단서만 사용한다. 기대 조건은 추론 경로에 전달하지 않는다."""
    prev = {}
    for n, turn in enumerate(case["turns"], 1):
        req = edit.Edit(kind="plan", id="check", day=case["day"], version=2,
                        revision=0, dialog="isolated-"+case["id"], turn=n, chat=True,
                        context=prev, text=turn["utterance"])
        was = db.total_changes
        started = time.perf_counter()
        try:
            reply = edit.handle(db, 1, req)
        except Exception as exc:
            reply = {"ask": "exception", "message": type(exc).__name__ + " " + str(getattr(exc, "detail", ""))}
        ms = round((time.perf_counter()-started)*1000, 2)
        prev = reply.get("context", {})
        if reply.get("hotels") and not reply.get("more_photos"):
            prev["hotel_ids"] = [h["id"] for h in reply["hotels"]]
        updated = reply.get("course", original)
        lost = [s for s in original["stop_ids"] if s not in updated["stop_ids"]]
        extra = [s for s in updated["stop_ids"] if s not in original["stop_ids"]]
        yield dict(id=case["id"], turn=n, input=turn["utterance"], ms=ms,
                   answer=reply.get("message", ""), ask=reply.get("ask", ""), action=reply.get("action", ""),
                   ctx={k:v for k,v in prev.items() if v}, day=reply.get("day", 0),
                   hotels=[h["name"] for h in reply.get("hotels", [])],
                   gesture=reply.get("expression", ""), time=reply.get("when", ""),
                   lost=lost, added=extra, proposal=bool(reply.get("token")), writes=db.total_changes-was)
        if db.total_changes != was:
            db.rollback()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("corpus", choices=tuple(SETS))
    p.add_argument("engine", choices=("old", "new"))
    p.add_argument("tag", type=lambda s: re.fullmatch(r"[A-Za-z0-9-]{1,36}", s).group())
    args = p.parse_args()
    # 최종 보완 실험은 공개 전 판독 파일과 섞지 않는다.
    source = {"e": EVAL / "last", "f": EVAL / "final"}.get(args.corpus, EVAL)
    folder = source
    if args.tag.startswith("final-"):
        folder = EVAL / "final"
    elif args.tag.startswith("last-"):
        folder = EVAL / "last"
    data = (source / f"{args.corpus}.json").read_bytes()
    if digest(data) != SETS[args.corpus]:
        raise ValueError("평가 묶음이 달라짐")
    packet = json.loads(data)
    edit = engine(args.engine == "old")
    with closing(sqlite3.connect(":memory:")) as db:
        original = setup(db, edit, packet["입력계획"])
        rows = [r for c in packet["cases"] for r in run_one(db, edit, original, c)]
    with (folder / f"{args.corpus}-{args.engine}-{args.tag}.json").open("x", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(len(rows), "오류", sum(r["ask"] == "exception" for r in rows), "쓰기", sum(r["writes"] for r in rows))


if __name__ == "__main__":
    main()
