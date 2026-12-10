"""외부 원본 세 가지를 읽어 출처별 분류용 JSONL·통계·분포 그림을 data/processed/phase4에 쓴다.

03/02 데이터분석 및 시각화 셀 21·23·24·28·29의 결측·집계·그림·표 읽기,
06/03 한국어 영화 리뷰 감성 분류-kiwi 셀 10의 레이블 없는 입력 제외를 참고했다.
추가한 개념은 대화 단위 분할, 레이블 적용 단위 구분, 출처 간 미주석 필드 보존이다.
"""
import csv
import hashlib
import json
import os
import re
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = ROOT / "data" / "external"
OUT = ROOT / "data" / "processed" / "phase4"
SPLITS = ("test", "validation", "train")
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def normalized(text):
    """비슷한 표기·공백의 문장을 대조하는 키. 모델에 제공하는 원문에는 적용하지 않는다."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def bucket(group):
    return int.from_bytes(hashlib.sha256(("pnj-phase4-v1/" + group).encode()).digest()[:8], "big") % 100


def sheet_rows(path):
    """오프라인 환경에서 XLSX 첫 시트를 읽는다. 빈 셀의 좌표와 공유 문자열을 복원한다."""
    with zipfile.ZipFile(path) as workbook:
        strings = []
        if "xl/sharedStrings.xml" in workbook.namelist():
            xml = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
            strings = ["".join(t.text or "" for t in e.iter(NS + "t")) for e in xml]
        with workbook.open("xl/worksheets/sheet1.xml") as sheet:
            for _, row in ET.iterparse(sheet, events=("end",)):
                if row.tag != NS + "row":
                    continue
                cells = {}
                for cell in row.findall(NS + "c"):
                    value = cell.findtext(NS + "v", "")
                    if cell.get("t") == "s":
                        value = strings[int(value)]
                    elif cell.get("t") == "inlineStr":
                        value = "".join(t.text or "" for t in cell.iter(NS + "t"))
                    cells[re.sub(r"\d", "", cell.attrib["r"])] = value.strip()
                yield int(row.attrib["r"]), cells
                row.clear()


def only_file(files, description):
    files = list(files)
    if not files:
        raise FileNotFoundError(f"{description} 미확보")
    if len(files) != 1:
        raise ValueError(f"{description}: 1개가 필요합니다. 발견 {len(files)}개")
    return files[0]


def goemotions():
    """공식 구획과 원래의 복수 감정 레이블을 유지한다. 댓글 작성자 ID는 가공판에 없다."""
    folder = EXTERNAL / "goemotions"
    names = (folder / "emotions.txt").read_text(encoding="utf-8").splitlines()
    rows, raw = [], {}
    for split, filename in (("train", "train.tsv"), ("validation", "dev.tsv"), ("test", "test.tsv")):
        frame = pd.read_csv(folder / filename, sep="\t", header=None, names=["text", "labels", "id"],
                            dtype=str, keep_default_na=False, quoting=csv.QUOTE_NONE)
        missing = (frame.apply(lambda col: col.str.strip()) == "").sum().astype(int).to_dict()
        multi = frame.labels.str.contains(",").sum()
        raw[split] = {"rows": len(frame), "missing": missing, "multilabel_rows": int(multi)}
        counts = Counter()
        for text, codes, comment in frame.itertuples(index=False):
            if not text.strip() or not codes or not comment:
                continue
            indices = [int(k) for k in codes.split(",")]
            if any(i < 0 or i >= len(names) for i in indices) or len(indices) != len(set(indices)):
                raise ValueError("GoEmotions 레이블 ID 범위 또는 중복")
            labels = [names[i] for i in indices]
            counts.update(labels)
            rows.append(dict(id=comment, group=comment, split=split, text=text.strip(), labels=labels))
        raw[split]["label_counts"] = dict(counts)
    return rows, {"language":"en", "unit":"comment", "task":"multilabel", "classes":names,
                  "speaker":"공식 가공판은 댓글 ID만 제공. 작성자·대화 단위 누출 검사는 불가능",
                  "official_splits":raw, "policy":"배포 카드 Apache-2.0, 원본 LICENSE 고지 유지",
                  "source_url":"https://github.com/google-research/google-research/tree/master/goemotions"}


def aihub271():
    """S 표지별 대화를 묶고 줄 순서대로 가명 화자 A/B를 부여한다. 오탈자 레이블은 추정하지 않는다."""
    path = only_file(EXTERNAL.rglob("*연속적*대화*.xlsx"), "271 연속적 대화 Excel")
    iterator = iter(sheet_rows(path))
    _, legend = next(iterator)
    labels = [legend[col] for col in "FGHIJKL"]
    _, header = next(iterator)
    if header.get("B") != "발화" or header.get("C") != "감정":
        raise ValueError("271 시트 헤더 불일치")
    row_count = dialogue = turn = 0
    missing, invalid, observed = Counter(), Counter(), Counter()
    rows = []
    for index, cells in iterator:
        marker, text, label = (cells.get(k, "") for k in "ABC")
        if not (marker or text or label):
            missing["blank_sheet_rows"] += 1
            continue
        row_count += 1
        if marker == "S":
            dialogue += 1
            turn = 0
        if not dialogue or marker not in ("", "S"):
            raise ValueError("271 대화 시작 경계 불일치")
        group = f"dialogue-{dialogue:05d}"
        speaker = "AB"[turn % 2]
        turn += 1
        if not text:
            missing["text"] += 1
        if not label:
            missing["label"] += 1
        elif label not in labels:
            invalid[label] += 1
        else:
            observed[label] += 1
        if text and label in labels:
            fold = bucket(group)
            split = "test" if fold < 10 else "validation" if fold < 20 else "train"
            rows.append(dict(id=f"row-{index}", group=group, split=split, text=text, labels=[label],
                             speaker=speaker, turn=turn))
    return rows, {"language":"ko", "unit":"utterance", "task":"single", "classes":labels,
                  "rows":row_count, "dialogues":dialogue, "missing":dict(missing), "invalid_labels":dict(invalid),
                  "raw_label_counts":dict(observed), "speaker":"S 경계마다 교대 화자 A/B. 개인 식별 정보 없음",
                  "official_splits":None, "partition":"대화 ID SHA-256 버킷 80/10/10",
                  "policy":"KETI 연구용. 외부 제공·수정본 공개 승인, 상업 용도 별도 계약 및 성과 출처 표시",
                  "source_url":"https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=271"}


def excel_labels(path):
    """XLSX의 사람 발화 3칸을 JSON과 연결한다. 행 번호나 감정 코드의 숫자 순서는 가정하지 않는다."""
    stream = iter(sheet_rows(path))
    _, header = next(stream)
    cols = {title: col for col, title in header.items()}
    human = [cols[f"사람문장{i}"] for i in (1, 2, 3)]
    labels = defaultdict(set)
    occurrences = Counter()
    for _, cells in stream:
        key = tuple(normalized(cells.get(col, "")) for col in human)
        if not any(key):
            continue
        occurrences[key] += 1
        labels[key].add((cells.get(cols["감정_대분류"], ""), cells.get(cols["감정_소분류"], "")))
    return labels, occurrences


def aihub86():
    """하나의 세션 감정으로 사람 발화를 묶어 분류한다. 시스템 답변과 인구통계 속성은 입력에서 제외한다."""
    rows, official, codebook = [], {}, {}
    talk_ids, texts_by_id, profiles, full_keys = {}, {}, {}, {}
    for part, filename in (("Training", "*감성대화*Training.json"), ("Validation", "*감성대화*Validation.json")):
        path = only_file(EXTERNAL.rglob(filename), f"86 {part} JSON")
        xlsx = only_file(path.parent.parent.rglob(f"*{part}.xlsx"), f"86 {part} Excel")
        lookup, xlsx_keys = excel_labels(xlsx)
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        missing, major_counts, fine_counts, present, json_keys = (Counter() for _ in range(5))
        talk_ids[part], profiles[part], texts_by_id[part] = set(), set(), defaultdict(set)
        for index, dialogue in enumerate(data):
            info, profile = dialogue["talk"], dialogue["profile"]
            contents = info["content"]
            snippets = []
            for role in ("HS", "SS"):
                for turn in range(1, 4):
                    slot = f"{role}0{turn}"
                    value = (contents.get(slot) or "").strip()
                    if value:
                        present[slot] += 1
                    else:
                        missing[slot] += 1
                    if role == "HS":
                        snippets.append(value)
            key = tuple(normalized(s) for s in snippets)
            if not any(key):
                missing["empty_human_session"] += 1
                continue
            json_keys[key] += 1
            pairs = lookup.get(key, set())
            if len(pairs) != 1:
                missing["missing_or_conflicting_excel_match"] += 1
                continue
            major, fine = next(iter(pairs))
            code = profile["emotion"]["type"]
            if not (major and fine and code):
                missing["emotion"] += 1
                continue
            if codebook.setdefault(code, [major, fine]) != [major, fine]:
                raise ValueError("86 감정 코드와 Excel 범주의 대응 불일치")
            talk = info["id"]["talk-id"]
            if not talk:
                missing["talk_id"] += 1
                continue
            talk_ids[part].add(talk)
            profiles[part].add(profile["persona-id"])
            texts_by_id[part][talk].add(key)
            major_counts[major] += 1
            fine_counts[code] += 1
            split = "test" if part == "Validation" else ("validation" if bucket(talk) < 12 else "train")
            rows.append(dict(id=f"{part}-{index+1}", group=talk, split=split,
                             text=" ".join(s for s in snippets if s), labels=[major],
                             fine_code=code, fine_label=fine))
        full_keys[part] = set(json_keys)
        official[part] = {"json_sessions":len(data), "native_major_counts":dict(major_counts),
                          "native_fine_counts":dict(fine_counts), "unique_talk_id":len(talk_ids[part]),
                          "unique_profile_id":len(profiles[part]), "missing":dict(missing),
                          "utterances_per_slot":dict(present), "human_utterances":sum(v for k,v in present.items() if k.startswith("HS")),
                          "system_utterances":sum(v for k,v in present.items() if k.startswith("SS")),
                          "excel_nonempty_rows":sum(xlsx_keys.values()), "matched_json_sessions":sum(major_counts.values()),
                          "excel_rows_extra_vs_json":sum((xlsx_keys-json_keys).values())}
    shared_ids = talk_ids["Training"] & talk_ids["Validation"]
    return rows, {"language":"ko","unit":"session_human_turns","task":"single",
                  "classes":sorted({label[0] for label in codebook.values()}), "codebook":dict(sorted(codebook.items())),
                  "speaker":"HS01~03만 시간순 결합. SS01~03 답변 및 화자 메타데이터는 모델에 주지 않음",
                  "official_splits":official, "official_cross_split_talk_ids":len(shared_ids),
                  "shared_id_and_identical_human_turns":sum(bool(texts_by_id["Training"][k] & texts_by_id["Validation"][k]) for k in shared_ids),
                  "official_cross_split_exact_human_sessions":len(full_keys["Training"] & full_keys["Validation"]),
                  "official_cross_split_profile_ids":len(profiles["Training"] & profiles["Validation"]),
                  "partition":"공식 Validation은 test. 공식 Training에서 talk-id SHA-256 버킷 12% validation. 중복 ID는 상위 구획만 유지",
                  "policy":"AI Hub NIA 학습용 이용조건. 제3자 제공·국외 반출 승인 및 성과 표기",
                  "source_url":"https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=86"}


def finalize(source, rows, report):
    """동일 그룹과 정규화 문장을 한 구획에만 둔다. 평가 구획 우선, 같은 구획 내 상충 레이블은 제외한다."""
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError(f"{source} 유효한 행이 없습니다.")
    frame["key"] = frame.text.map(normalized)
    frame["label_key"] = frame.labels.map(lambda labels: tuple(sorted(labels)))
    report["eligible_rows_before_split_cleanup"] = len(frame)
    report["repeated_text_extra_rows"] = int(frame.key.duplicated().sum())
    report["normalized_text_crossing_splits"] = int((frame.groupby("key").split.nunique() > 1).sum())
    report["groups_crossing_splits"] = int((frame.groupby("group").split.nunique() > 1).sum())
    drop_counts, seen_groups, seen_texts = {}, set(), set()
    cleaned = []
    for split in SPLITS:
        original = frame.loc[frame.split == split]
        part = original.loc[~original.group.isin(seen_groups)]
        group_leak = len(original) - len(part)
        group_filtered = len(part)
        part = part.loc[~part.key.isin(seen_texts)]
        text_leak = group_filtered - len(part)
        conflicts = part.groupby("key").label_key.transform("nunique") > 1
        distinct = part.loc[~conflicts].drop_duplicates("key")
        drop_counts[split] = {"group_in_higher_priority_split":group_leak,"text_in_higher_priority_split":text_leak,
                              "conflicting_label_rows_within_split":int(conflicts.sum()),
                              "same_label_repeat_rows":int(len(part)-conflicts.sum()-len(distinct))}
        seen_groups.update(original.group)
        seen_texts.update(original.key)
        cleaned.append(distinct)
    final = pd.concat(cleaned, ignore_index=True)
    if final.key.duplicated().any() or (final.groupby("group").split.nunique() > 1).any():
        raise ValueError("구획 간 누출")
    report["removed"] = drop_counts
    report["processed_splits"] = {
        split: {"rows":len(part), "groups":int(part.group.nunique()),
                "label_counts":part.labels.explode().value_counts().astype(int).to_dict()}
        for split, part in final.groupby("split")
    }
    final["source"] = source
    final.drop(columns=["key", "label_key"], inplace=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=OUT, suffix=".tmp", encoding="utf-8", delete=False) as handle:
        final.to_json(handle, orient="records", lines=True, force_ascii=False)
        temporary = handle.name
    Path(temporary).replace(OUT / f"{source}.jsonl")
    return report


def distribution_chart(reports):
    """출처별 분포를 따로 그려 단일 레이블과 복수 레이블의 서로 다른 분모를 보여 준다."""
    os.environ.setdefault("MPLCONFIGDIR", str(OUT / ".mpl-cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import fontManager
    for font in ("Malgun Gothic", "Noto Sans CJK KR", "AppleGothic"):
        if any(f.name == font for f in fontManager.ttflist):
            plt.rcParams["font.family"] = [font, "DejaVu Sans"]
            break
    fig = plt.figure(figsize=(13, 10), layout="constrained")
    grid = fig.add_gridspec(2, 2)
    positions = {"goemotions":grid[:, 0], "aihub86":grid[0, 1], "aihub271":grid[1, 1]}
    titles = {"goemotions":"GoEmotions · 영어 댓글", "aihub86":"AI Hub 86 · 한국어 대화 세션",
              "aihub271":"AI Hub 271 · 한국어 발화"}
    for name, report in reports.items():
        if "processed_splits" not in report:
            continue
        counts, total = Counter(), 0
        for split in report["processed_splits"].values():
            counts.update(split["label_counts"])
            total += split["rows"]
        labels, nums = zip(*counts.most_common())
        ax = fig.add_subplot(positions[name])
        percents = [100 * n / total for n in nums]
        bars = ax.barh(labels, percents, color="#24735c")
        ax.invert_yaxis()
        ax.set_title(f"{titles[name]}  (n={total:,})", loc="left")
        ax.bar_label(bars, labels=[f"{p:.1f}%" for p in percents], padding=3, fontsize=8)
        ax.set_xlim(0, max(percents) * 1.22)
        ax.set_xlabel("해당 레이블이 있는 예시 (%)")
        ax.spines[["right", "top"]].set_visible(False)
    fig.suptitle("전처리 후 출처별 감정 레이블 분포\nGoEmotions에서는 한 댓글에 여러 감정을 표시할 수 있습니다.")
    fig.savefig(OUT / "emotion-distributions.png", dpi=135)
    plt.close(fig)


def audit():
    """파일 지문과 원본·학습용 통계를 기록한다. 한 출처가 없어도 나머지는 처리한다."""
    OUT.mkdir(parents=True, exist_ok=True)
    reports = {}
    paths = {p for p in (EXTERNAL / "goemotions").glob("*") if p.is_file() and p.name in
             {"train.tsv", "dev.tsv", "test.tsv", "emotions.txt", "LICENSE"}}
    for pattern in ("*감성대화*Training.json", "*감성대화*Training.xlsx", "*감성대화*Validation.json",
                    "*감성대화*Validation.xlsx", "*연속적*대화*.xlsx"):
        paths.update(EXTERNAL.rglob(pattern))
    origins = []
    for path in sorted(paths):
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        origins.append({"path":str(path.relative_to(ROOT)), "bytes":path.stat().st_size, "sha256":digest})
    for source, loader in (("goemotions", goemotions), ("aihub271", aihub271), ("aihub86", aihub86)):
        try:
            rows, report = loader()
        except FileNotFoundError as exc:
            reports[source] = {"available":False, "reason":str(exc)}
            continue
        report["available"] = True
        report["travel_slots"] = "unannotated"
        reports[source] = finalize(source, rows, report)
        print(source, {s:v["rows"] for s,v in report["processed_splits"].items()})
    if any(r["available"] for r in reports.values()):
        distribution_chart(reports)
    payload = {"version":"phase4-emotion-preprocess-1", "inputs":origins, "sources":reports}
    with tempfile.NamedTemporaryFile(mode="w", dir=OUT, suffix=".tmp", encoding="utf-8", delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temporary = handle.name
    Path(temporary).replace(OUT / "emotion-audit.json")


if __name__ == "__main__":
    audit()
