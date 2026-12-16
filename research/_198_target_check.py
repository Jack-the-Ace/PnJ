"""195의 합성 발화만 입력하여 176의 네 경로를 비교하고 199 판독을 연결한다.

[수업 기반] 06/03 한국어 영화 리뷰 감성 분류-kiwi 14셀의 평가 구분,
03/02 데이터분석 및 시각화 14·21·23셀의 표·결측·그룹 집계를 따른다.
[PnJ 적용] 190처럼 같은 상황의 같은 답변은 한 번 판독한다. 답변에 정규식을 대어 채점하지 않는다.
회원·추천 상태를 열거나 실제 코스를 생성하지 않는다. 합성 발화 → 표시 보조 문구까지 측정한다.
"""
from collections import Counter
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter_ns
import argparse

from research._186_corpus import OUT, PROJECT
from research._190_context_eval import digest, key, read, write

INPUT = PROJECT / "tests/195_targeted_turns.json"
READING = PROJECT / "tests/199_target_reading.json"
FIXED = "b401895283629da2052bc9f18c48b70c9a0ff14c7105b8e6b50380fa1ebd1fc9"
MODES = "ABCD"


def cases():
    if digest(INPUT) != FIXED:
        raise ValueError("195의 사전 고정 지문과 다릅니다.")
    return read(INPUT)["rows"]


def run():
    """같은 요청마다 1회 예열 뒤 호출 순서를 바꿔 5회 측정한다. 오류가 나도 전체 분모에 남긴다."""
    from backend import _176_talk as talk

    sources = [Path(talk.__file__), PROJECT/"backend/175_daily_words.json", INPUT, Path(__file__)]
    sources += [p for p in (PROJECT/"backend").glob("_*.py") if p.name[:4] in {"_117", "_118", "_125", "_193"}
                and not any(s in p.name.casefold() for s in ("note", "zz"))]
    hashes = {file.name: digest(file) for file in sources}
    samples, blind = [], []
    for i, row in enumerate(cases()):
        answers = {}
        times = {mode: [] for mode in MODES}
        errors = {mode: [] for mode in MODES}
        for cycle in range(6):
            first = (i + cycle) % 4
            for mode in MODES[first:] + MODES[:first]:
                start = perf_counter_ns()
                try:
                    text = talk.trial_reply(row["text"], mode, tuple(row["prior"]))
                    if not isinstance(text, str):
                        raise TypeError
                except Exception as exc:
                    text = ""
                    errors[mode].append([cycle, type(exc).__name__])
                elapsed = (perf_counter_ns() - start) / 1_000_000
                if cycle:
                    times[mode].append(elapsed)
                    if answers[mode] != text:
                        raise ValueError("같은 입력에 대한 출력이 달라 판독을 중단합니다.")
                answers[mode] = text
        unique = sorted(set(answers.values()))
        Random(198 + i).shuffle(unique)
        blind.extend({"id": row["id"], "key": key(row, a), "answer": a} for a in unique)
        for mode in MODES:
            answer = answers[mode]
            samples.append(dict(id=row["id"], mode=mode, key=key(row, answer), answer=answer,
                                ms=times[mode], errors=errors[mode]))
    if hashes != {file.name: digest(file) for file in sources}:
        raise ValueError("실행 중 소스가 변경됐습니다.")
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT/"targeted-run.json", dict(sources=hashes, samples=samples))
    write(OUT/"targeted-blind.json", blind)


def summarize(rows):
    """한 사례에 여러 금지 사유가 있어도 금지된 답변은 한 번만 센다."""
    times = sorted(ms for row in rows for ms in row["ms"])
    counts = Counter(r["answer"] for r in rows if r["answer"])
    return dict(total=len(rows), level=Counter(r["level"] for r in rows),
                kind=Counter(r["kind"] for r in rows), forbidden=sum(bool(r["errors_read"]) for r in rows),
                risks=Counter(c for r in rows for c in r["risks"]),
                flagged_rows=sum(bool(r["errors_read"] or r["risks"]) for r in rows),
                flags=Counter(c for r in rows for c in r["errors_read"]), repeated=sum(n-1 for n in counts.values()),
                exceptions=sum(len(r["errors"]) for r in rows), median_ms=median(times),
                p95_ms=times[(95*len(times)+99)//100 - 1], max_ms=max(times))


def grade():
    """판독 당시의 문항·답변 전문이 확인될 때만 비교한다. 코드 수정 후 답변이 바뀌면 새 판독이 필요하다."""
    data = read(OUT/"targeted-run.json")
    annotations = read(READING)
    by_key = {note["key"]: note for note in annotations["rows"]}
    texts = {row["id"]: row for row in cases()}
    samples = data["samples"]
    if (data["sources"][INPUT.name] != FIXED or annotations["input_sha256"] != FIXED
            or len(by_key) != len(annotations["rows"]) or set(by_key) != {s["key"] for s in samples}
            or Counter((s["id"], s["mode"]) for s in samples)
            != Counter((uid, mode) for uid in texts for mode in MODES)):
        raise ValueError("자료와 판독 범위가 다릅니다.")
    for s in samples:
        row = texts[s["id"]]
        note = by_key[s["key"]]
        if (s["key"] != key(row, s["answer"]) or note["id"] != row["id"]
                or note["level"] not in annotations["levels"] or not note["why"]):
            raise ValueError("답변과 판독이 맞지 않습니다.")
        s.update(note, prior=row["prior"], text=row["text"], group=row["group"])
    scopes = {"전체": list(texts), "첫 발화": [k for k, v in texts.items() if not v["prior"]],
              "후속": [k for k, v in texts.items() if v["prior"]]}
    for uid, row in texts.items():
        scopes.setdefault(row["group"], []).append(uid)
    data["summary"] = {name: {mode: summarize([s for s in samples if s["mode"] == mode and s["id"] in ids])
                             for mode in MODES} for name, ids in scopes.items()}
    data["annotation_sha256"] = digest(READING)
    data["grade_sha256"] = digest(Path(__file__))
    data["scope"] = "Codex의 기능별 도전 평가. 공감 보조 문구만 비교. 170.prepare나 추천·저장 결과는 별도 확인."
    write(OUT/"targeted.json", data)
    print(data["summary"]["전체"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "grade"))
    if parser.parse_args().action == "run":
        run()
    else:
        grade()
