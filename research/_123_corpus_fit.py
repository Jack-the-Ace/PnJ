"""기존 091 정제 자료, 71678 외부 폴더 → 개수·공감 대화쌍·문맥 단서 집계만 출력.
03/02 시각화 셀 21·23과 프로젝트 094·101의 화자 순서를 참고한다. 원문·ID는 저장하지 않는다.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from ._116_partial_intent import OUT, write_new
from ._035_review_store import ROOT


def count_source(path):
    """문장/대화 단위가 다른 자료는 각각 센다. 71305와 영어 공감은 연속한 화자→청자만 집계한다."""
    counts = Counter()
    with path.open(encoding="utf8") as fp:
        for line in fp:
            row = json.loads(line)
            counts[row["split"]] += 1
            if row["split"] != "train" or "turns" not in row:
                continue
            pairs = [(a,b) for a,b in zip(row["turns"],row["turns"][1:])
                     if a["role"]=="speaker" and b["role"]=="listener" and a["text"].strip() and b["text"].strip()]
            counts["dialogs_with_pairs"] += bool(pairs)
            counts["pairs"] += len(pairs)
            counts["with_strategy"] += sum(bool(b.get("strategies")) for a,b in pairs)
            # 관찰 지표다. 어미가 '요'로 끝났다는 이유만으로 정중함이나 공감 품질을 확정할 수 없다.
            counts["ending_yo"] += sum(bool(re.search("요[.!?…~ ]*$", b["text"].strip())) for _,b in pairs)
    return dict(counts)


def multisession(folder):
    """파일 쌍은 전수 대조, 내용은 학습 라벨의 세션 길이별 앞 32개씩만 확인한다."""
    result = {}
    for split in ["Training","Validation"]:
        part = folder / split
        raw = {p.stem for p in (part / "01.원천데이터").glob("*/*.txt")}
        labels = sorted((part / "02.라벨링데이터").glob("*/*.json"))
        both = raw.intersection(p.stem for p in labels)
        if not both:
            raise ValueError("외부 데이터 경로 확인 필요")
        result[split] = dict(raw=len(raw), labels=len(labels), pairs=len(both))
        if split == "Training":
            # 시험 자료의 대화를 열지 않고 학습 구획의 연결 구조만 표본으로 본다.
            counts = Counter()
            for group in sorted({p.parent for p in labels}):
                for path in [p for p in labels if p.parent==group][:32]:
                    sessions = json.loads(path.read_text("utf-8-sig"))["sessionInfo"]
                    counts["files"] += 1
                    counts["sessions"] += len(sessions)
                    for prior, later in zip(sessions, sessions[1:]):
                        counts["linked"] += later["prevSessionID"] == prior["sessionID"]
                        counts["summary"] += any(later["prevAggregatedSummary"].values())
                        counts["cue"] += any(re.search("그때|지난번|저번|전에 말씀", t["utterance"]) for t in later["dialog"])
            result["sample"]=dict(counts)
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("external",type=Path)
    args=parser.parse_args()
    clean=ROOT/"data/processed/phase11/clean"
    rows={p.stem:count_source(p) for p in sorted(clean.glob("*.jsonl"))}
    rows["71678"]=multisession(args.external)
    OUT.mkdir(exist_ok=True)
    write_new(OUT/"corpora.json",rows)
    print(rows)
