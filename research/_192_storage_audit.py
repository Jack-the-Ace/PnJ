"""[수업 기반] 01_basic.py 56~90행, 03 데이터분석 02 셀 14·23.
연구자가 보관한 폴더 → 파일 단위 지문과 합계. 원문과 압축 결과는 저장하지 않는다.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote
import zlib

from ._186_corpus import FOLDERS, PROJECT, dataset

REPORTS = PROJECT / "MD모음_PHASE"


def report_path(name):
    """새 보고서 생성기의 공통 목적지. 경로 이동과 역사적 판본 덮어쓰기를 방지한다."""
    if not re.fullmatch(r"PHASE[A-Za-z0-9_-]+\.md", name):
        raise ValueError("PHASE 보고서의 파일명만 지정하세요.")
    REPORTS.mkdir(exist_ok=True)
    return REPORTS / name


def check_links():
    """현재 문서의 로컬 인라인 링크와 이미지 대상만 검사한다. 웹과 앵커 본문은 제외한다."""
    count, broken = 0, []
    for folder in (PROJECT, REPORTS):
        for path in folder.glob("*.md"):
            if re.search("note|zz", path.name, re.I):
                continue
            for link in re.findall(r"\]\(([^)\n]+)\)", path.read_text("utf-8-sig")):
                target = unquote(link.split("#")[0].strip("<>"))
                if target and "://" not in target and not target.startswith("mailto:"):
                    count += 1
                    if not (folder / target).exists():
                        broken.append((path.name, target))
    return {"checked": count, "broken": broken}


def scan(path, measure=False, fingerprint=False):
    """압축량은 로컬 실험값이다. 제작 기관의 ZIP 크기나 파일 일치 증명이 아니다."""
    exts, files, total, folders = Counter(), [], 0, 0
    digest = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_dir():
            folders += 1
            continue
        if re.search("note|zz", p.name, re.I):
            continue
        exts[p.suffix.lower()] += 1
        size = p.stat().st_size
        total += size
        if not (measure or fingerprint):
            continue
        h = hashlib.sha256()
        if measure:
            # [추가 개념] 매 1MiB를 같은 압축기에 이어 넣고 반환된 바이트 수만 더한다.
            # 압축을 끝낼 때 남은 출력도 포함해야 파일 전체의 크기가 된다.
            compressor = zlib.compressobj(level=6)
            n = 0
        with p.open("rb") as f:
            for buf in iter(lambda: f.read(1024**2), b""):
                h.update(buf)
                if measure:
                    n += len(compressor.compress(buf))
        relative = p.relative_to(path).as_posix()
        digest.update(relative.encode("utf8") + b"\0" + h.digest())
        if measure:
            files.append(dict(file=relative, bytes=size, sha256=h.hexdigest(),
                              zlib6=n + len(compressor.flush())))
            print(len(files), size, flush=True)
    result = dict(path=str(path), count=sum(exts.values()), folders=folders, bytes=total, formats=exts)
    if measure:
        result.update(files=files, zlib6=sum(row["zlib6"] for row in files))
    if measure or fingerprint:
        result["tree_digest"] = digest.hexdigest()
    return result


def inventory():
    external = PROJECT / "data/external"
    results = {}
    for p in sorted(external.iterdir()):
        if p.is_dir():
            results[p.name] = scan(p)
    for p in sorted((external / "phase11-plus").iterdir()):
        if p.is_dir():
            results[p.name] = scan(p)
    results["pnj"] = scan(PROJECT / "data/pnj")
    for sn in FOLDERS:
        results[str(sn)] = scan(dataset(sn), measure=sn != 71678, fingerprint=True)
    return results


if __name__ == "__main__":
    from ._186_corpus import batch_output
    folder = batch_output("inventory.json")
    result = inventory()
    with (folder / "inventory.json").open("x", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(check_links())
