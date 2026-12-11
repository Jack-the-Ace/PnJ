"""71678 외부 원천·라벨 쌍 → 파일·세션·문맥 구조별 집계. 원문·참여자 정보는 출력하지 않는다.
수업 03/02 데이터분석 및 시각화 셀 21·23처럼 결측/그룹을 센다. 큰 자료는 한 쌍씩 읽는다.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


def audit(root):
    """동일 basename의 TXT와 JSON을 대조한다. 패키지에 공식 체크섬이 없어 배포 버전은 추정하지 않는다."""
    report = {}
    identities = {}
    fields = set()
    for split in ("Training", "Validation"):
        source = root / split / "01.원천데이터"
        labels = root / split / "02.라벨링데이터"
        files = {p.stem: p for p in source.glob("*/*.txt")}
        annotated = {p.stem: p for p in labels.glob("*/*.json")}
        if not files or not annotated:
            raise ValueError(f"{split} 파일 위치를 확인해 주세요.")
        totals = Counter(raw=len(files), label=len(annotated), raw_only=len(files.keys()-annotated.keys()),
                         label_only=len(annotated.keys()-files.keys()))
        levels = Counter()
        ids = set()
        # [추가 개념] 부분 표본의 구조와 전수 개수를 분리한다. 집계 중 원문·요약·프로필은 파일에 남기지 않는다.
        for key in sorted(annotated):
            p = annotated[key]
            content = p.read_bytes()
            totals["label_bytes"] += len(content)
            if key in files:
                raw = files[key].read_bytes()
                totals["raw_bytes"] += len(raw)
                totals["byte_identical"] += raw == content
            item = json.loads(content.decode("utf-8-sig"))
            group = item["multisessionInfo"]["multisessionID"]
            ids.add(hashlib.sha256(str(group).encode()).digest())
            sessions = item["sessionInfo"]
            levels[len(sessions)] += 1
            totals["sessions"] += len(sessions)
            totals["with_personas"] += bool(item["personaInfo"])
            for i, session in enumerate(sessions):
                turns = session["dialog"]
                totals["turns"] += len(turns)
                if i:
                    totals["linked_prior_id"] += session["prevSessionID"] == sessions[i-1]["sessionID"]
                    totals["has_prior_summary"] += any(session["prevAggregatedSummary"].values())
                totals["with_session_summary"] += bool(session["sessionSummary"].get("dialogSummary"))
                totals["two_speakers"] += len({turn["speaker"] for turn in turns}) == 2
                for turn in turns:
                    fields.update(turn)
                    totals["empty_turn"] += not bool(turn["utterance"].strip())
                # 어휘적 단서의 존재만 센다. 재언급·정정 의도의 정답으로 사용하지 않는다.
                if i:
                    totals["has_recall_phrase"] += any(re.search("지난번|지난 번|저번|그때 말씀|전에 말씀", t["utterance"]) for t in turns)
        identities[split] = ids
        report[split] = {"folders": sorted(p.name for p in labels.iterdir() if p.is_dir()),
                         "levels": levels, "unique_multisession_ids": len(ids), "counts": totals}
    report["cross_split_group_ids"] = len(identities["Training"] & identities["Validation"])
    report["turn_fields"] = sorted(fields)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="바탕화면에 보관한 71678의 실제 폴더")
    parser.add_argument("output", type=Path, help="새 집계 JSON")
    args = parser.parse_args()
    result = audit(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
