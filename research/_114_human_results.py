"""봉인한 사람 평가와 기존 배정표 → 원문을 분리한 주석 제안·공감 통계·경로 추적.
03/02 데이터분석 및 시각화.ipynb 14·21·23번 셀의 표 구성, 결측 검사, 그룹 집계를 사용한다.
실행 중 의도 32건은 모델에 전달하지 않는다. 공감 12건만 과거 답변을 다시 대조한다.
"""
from collections import Counter, defaultdict
from hashlib import file_digest
from pathlib import Path
import json
import re

import pandas as pd

from backend import _016_baseline as vocab
from backend._015_intent import analyze, valid_budget
from backend._097_companion_reply import SCOPE, companion_reply as old_reply
from backend._102_context_rules import AMBIGUOUS, META_NEG, contextual, read_clauses
from backend._105_context_reply import companion_reply as new_reply
from ._035_review_store import fingerprint, ROOT
from ._108_human_study import FIELDS, PROMPTS, SCALES, TEMPLATE, validate

STUDY = ROOT / "data/processed/phase11-extra/human-v1"
PRIVATE = STUDY / "private"
CROSSWALK = PRIVATE / "113_intent_crosswalk.json"
METHODS = {"prior": "097 기존 규칙", "context": "105 문맥 규칙"}
OWNER = {"본인": "self", "동행인": "companion", "제3자": "third_party", "불명확": "unknown"}
TIME = {"과거": "past", "현재": "present", "미래": "future", "불명확": "unknown"}


def read(path):
    """중복 키가 있으면 마지막 값만 남을 수 있어 통계를 내기 전에 거부한다."""
    def reject_duplicates(items):
        obj = dict(items)
        if len(items) != len(obj):
            raise ValueError(f"{path.name}의 JSON 키가 중복됐어요.")
        return obj
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=reject_duplicates)


def file_sha(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def check(ok, why):
    if not ok:
        raise ValueError(why)


def verify():
    """배정은 공개 지문에 들어 있지 않아 양식·원본·봉인·응답 대응을 각각 확인한다."""
    assignment = read(PRIVATE / "assignment.json")
    form = assignment["form"]
    source = PRIVATE / f"pnj-human-{form['study']}.json"
    draft = read(source)
    prompts = read(PROMPTS)
    check(form["version"] == fingerprint({k: v for k, v in form.items() if k != "version"}), "판본 오류")
    check(prompts["intent"] == form["intent"] and form["scales"] == SCALES and form["fields"] == FIELDS,
          "의도 문항 또는 척도 변경")
    scenes = [{k: v for k, v in scene.items() if k != "answers"} for scene in form["empathy"]]
    check(prompts["empathy"] == scenes, "공감 발화 변경")
    html = TEMPLATE.read_text("utf8").replace("__PUBLIC_FORM__", json.dumps(form, ensure_ascii=False).replace("<", r"\u003c"))
    check(html == (STUDY / "review.html").read_text("utf8"), "기존 HTML과 배정표 불일치")
    files = [source, PRIVATE / "assignment.json", STUDY / "review.html", PROMPTS, TEMPLATE]
    for kind, size in (("intent", 32), ("empathy", 12)):
        path = PRIVATE / f"sealed-{kind}.json"
        files.append(path)
        seal = read(path)
        answers = validate(draft, form, kind)
        check(len(answers) == len(form[kind]) == size and seal["kind"] == kind, "문항 집합 오류")
        check(seal["status"] == "human_declared" and seal["study"] == form["study"]
              and seal["form_sha256"] == form["version"], "봉인 출처 오류")
        check(fingerprint(answers) == fingerprint(seal["answers"]) == seal["answer_sha256"], "원본과 봉인 불일치")
    check(set(assignment["key"]) == set(draft["empathy"]), "배정표 누락")
    return form, assignment["key"], {str(f.relative_to(ROOT)): file_sha(f) for f in files}


def intent_proposals(form):
    """명시한 대응 부분에만 기존 어휘를 허용한다. 나머지는 원문 위치를 보존하고 자동 채점에서 유보한다."""
    sealed = read(PRIVATE / "sealed-intent.json")
    proposals = read(CROSSWALK)
    check(proposals["source_answers_sha256"] == sealed["answer_sha256"] and
          proposals["use_for_training"] is False, "검수 정답 판본 또는 용도 확인 필요")
    entries = proposals["entries"]
    by_id = {(e["id"], e["mention"]): e for e in entries}
    results = []
    for prompt in form["intent"]:
        key = prompt["id"]
        for number, raw in enumerate(sealed["answers"][key]["mentions"], 1):
            row = by_id[key, number]
            partial = row["partial"]
            check(set(partial) <= set(FIELDS), "미등록 주석 필드")
            for field, values in partial.items():
                check(raw[field].strip() and values, "빈칸에 새 정답을 넣을 수 없어요.")
                for value in values:
                    if field == "추가·정정·철회":
                        check(value["operation"] == "withdraw" and value["from_value"] in vocab.CONDITIONS | vocab.ACTIVITIES
                              and value["to_value"] is None, "철회 값 확인 필요")
                    elif field == "감정·상태":
                        check(value in vocab.EMOTIONS, "미등록 감정")
                    elif field == "희망":
                        check(value in vocab.ACTIVITIES, "미등록 희망")
                    else:
                        check(value in vocab.CONDITIONS | vocab.ACTIVITIES or valid_budget(value), "미등록 조건")
            results.append({**row, "subject": OWNER[raw["주체"]], "time": TIME[raw["시점"]],
                            "unmapped_nonempty": [f for f in FIELDS if raw[f].strip() and f not in partial],
                            "unmentioned": [f for f in FIELDS if not raw[f].strip()],
                            "source": f"sealed-intent.json#/answers/{key}/mentions/{number-1}"})
    check(len(results) == len(by_id) == len(entries), "누락·중복·추가 주석 묶음")
    return {**proposals, "entries": results, "subject_counts": dict(Counter(r["subject"] for r in results)),
            "time_counts": dict(Counter(r["time"] for r in results)), "scored": False}


def trace(scene, order):
    """과거 평가는 배정표에 실린 답을 쓴다. 현재 함수의 재현 여부와 분기 단서는 따로 기록한다."""
    text = scene["text"]
    state = analyze(text).state
    current, annotation = contextual(text)
    facts, issues, _ = read_clauses(text)
    detected = vocab.normalize(text)
    replay = {"prior": old_reply(text, state.emotions, state.desired), "context": new_reply(text)}
    return {
        "reproduced": [replay[k] == scene["answers"][i] for i, k in enumerate(order)],
        "scope_matches": [m.group().strip() for m in SCOPE.finditer(text)],
        "prior_emotions": state.emotions, "prior_desired": state.desired,
        "context_state": current.state.model_dump(), "context_issues": issues,
        "context_uncertainty": annotation["uncertainty"],
        "explicit_pattern": bool(AMBIGUOUS.search(detected) or META_NEG.search(detected)),
        "issues_without_facts": bool(issues and not facts),
    }


def pairs(form, key):
    """같은 문항의 A와 B를 실제 방식에 한 번씩만 연결한다. 선택은 직접 입력한 값을 사용한다."""
    answers = read(PRIVATE / "sealed-empathy.json")["answers"]
    rows, traces = [], {}
    for scene in form["empathy"]:
        ident = scene["id"]
        order = key[ident]
        check(sorted(order) == sorted(METHODS) and len(scene["answers"]) == 2, "답변 배정 오류")
        review = answers[ident]
        traces[ident] = trace(scene, order)
        for side, method, reply in zip("AB", order, scene["answers"]):
            scores = review["scores"][side]
            check(set(scores) == set(SCALES), "평정 척도 불일치")
            rows.append(dict(id=ident, language="ko" if re.search("[가-힣]", scene["text"]) else "en",
                             side=side, method=method, answer=reply, scores=scores, total=sum(scores.values()),
                             choice=review["choice"], selected=review["choice"] == side))
    return rows, traces


def repetition(rows):
    """동일 전문이 나타난 모든 노출과 첫 사용을 뺀 재사용을 분리한다. 문장 내부의 반복도 독립 집계한다."""
    whole, sentences = defaultdict(list), defaultdict(list)
    within = []
    for row in rows:
        whole[row["answer"]].append(row["id"])
        parts = re.split(r"(?<=[.!?])\s+", row["answer"].strip())
        for part in parts:
            sentences[part].append(row["id"])
        if len(parts) != len(set(parts)):
            within.append(row["id"])
    return dict(distinct=len(whole), occurrences_in_duplicates=sum(len(v) for v in whole.values() if len(v)>1),
                reused=len(rows)-len(whole), repeated_within_answer=within, full_text=dict(whole),
                sentences=dict(sentences))


def aggregate(rows):
    """1인 평정에서 상황당 가중치를 같게 두고 7개 항목을 평균한다. 동률을 점수로 다시 해석하지 않는다."""
    frame = pd.DataFrame([{**r["scores"], "방식": r["method"], "언어": r["language"]} for r in rows])
    check(len(frame) == 24 and not frame.isna().any().any(), "평점 누락")
    grouped = frame.groupby("방식")[SCALES]
    means = grouped.mean()
    sums = grouped.sum()
    by_language = frame.groupby(["방식", "언어"])[SCALES].mean()
    summary = {}
    for method in METHODS:
        group = [r for r in rows if r["method"] == method]
        summary[method] = dict(
            sums=sums.loc[method].to_dict(), means=means.loc[method].to_dict(),
            overall=float(means.loc[method].mean()), total=sum(r["total"] for r in group),
            preferred=[r["id"] for r in group if r["selected"]],
            languages={lang: {"mean": float(by_language.loc[(method, lang)].mean()),
                              "positions": dict(Counter(r["side"] for r in group if r["language"] == lang))}
                       for lang in ("ko", "en")}, repeats=repetition(group))
    return summary


def inspect_study():
    form, key, hashes = verify()
    rows, traces = pairs(form, key)
    return dict(study=form["study"], version=form["version"], file_sha256=hashes,
                reviewer_count=1, training_allowed=False, summary=aggregate(rows),
                ties=[r["id"] for r in rows if r["side"] == "A" and r["choice"] == "동률"],
                rows=rows, trace=traces), intent_proposals(form), form
