"""같은 조건에서 293으로 찍은 두 묶음의 야경을 RGB 단위로 대조한다.

[수업 기반] 01_Python/01_basic.py 69~83행의 사전과 집합으로 좌석·언어·화면을 맞춘다.
[PnJ 적용] 첫 인자는 기존 grid.json 또는 seats.json, 둘째는 비교본, 마지막은 새 CSV 이름.
[추가 개념] 294의 읽기 전용 도구를 재사용한다. 작은 색 차이도 0으로 처리하지 않는다.
"""
import argparse
from pathlib import Path
import re

import numpy as np

from _294_rooftop_review import DAY_WORK, dig, j, pwsh, tocsv


def nights(source):
    path = source.resolve(strict=True)
    if not path.is_relative_to(DAY_WORK) or path.name not in ("grid.json", "seats.json"):
        raise ValueError("이번 검증 폴더의 293 측정 파일을 지정하세요.")
    rows = [r for r in j(path)["rows"] if r["mode"] == "night"]
    index = {r["name"]: r for r in rows}
    if not index or len(index) != len(rows) or not all(re.fullmatch("[a-z0-9-]+", k) for k in index):
        raise ValueError("비어 있거나 중복·오류가 있는 캡처 이름입니다.")
    return index


def stage_pairs(paths):
    """PNG 전체의 해시가 다르더라도 무대 바깥의 차이는 무대 안과 구분한다."""
    return pwsh("""
Add-Type -AssemblyName System.Drawing
$stream = [Console]::OpenStandardOutput()
foreach ($item in $inputLines) {
    $img = [Drawing.Bitmap]::new($item)
    try {
        $area = [Drawing.Rectangle]::new(0,0,$img.Width,$img.Height)
        $lock = $img.LockBits($area, [Drawing.Imaging.ImageLockMode]::ReadOnly,
                              [Drawing.Imaging.PixelFormat]::Format32bppArgb)
        try {
            if ($lock.Stride -ne $img.Width*4) { throw "Unexpected stride" }
            $buf = [byte[]]::new($img.Height*$lock.Stride)
            [Runtime.InteropServices.Marshal]::Copy($lock.Scan0,$buf,0,$buf.Length)
            $stream.Write($buf,0,$buf.Length)
        } finally { $img.UnlockBits($lock) }
    } finally { $img.Dispose() }
}
""", paths)


def compare(before, after):
    left, right = nights(before), nights(after)
    if left.keys() != right.keys():
        raise ValueError("전후의 야경 목록이 다릅니다.")
    records, todo = [], []
    for name, a in left.items():
        b = right[name]
        for key in ("width", "height", "dpr", "lang", "people", "controls", "label",
                    "switchBox", "scene", "deck", "photo", "skyOpacity", "preview", "ms"):
            if a[key] != b[key]:
                raise ValueError(f"{name} 측정 조건이 다릅니다 ({key})")
        d = a["dpr"]
        x, y, w, h = a["scene"]
        x1, y1, x2, y2 = [round(t*d) for t in (x, y, x+w, y+h)]
        files = [source.parent / (name + ".png") for source in (before, after)]
        record = {"화면": name, "기준": before.parent.name, "비교": after.parent.name,
                  "무대 픽셀": (x2-x1)*(y2-y1), "차이": 0, "모서리": 0, "최대 RGB 차": 0,
                  "무대 밖 차이": 0, "차이 범위 xyXY": ""}
        records.append(record)
        if dig(files[0]) != dig(files[1]):
            todo.append((files, record, (a["height"]*d, a["width"]*d), (x1, y1, x2, y2), 23*d))

    # 한꺼번에 수백 장을 풀지 않고 작은 묶음씩 현재 화면의 실제 픽셀을 비교한다.
    for start in range(0, len(todo), 6):
        group = todo[start:start+6]
        data = stage_pairs([str(f.resolve()) for files, *_ in group for f in files])
        offset = 0
        for _, row, (h, w), (x1, y1, x2, y2), edge in group:
            frames = np.frombuffer(data, np.uint8, 8*w*h, offset).reshape(2, h, w, 4)
            offset += 8*w*h
            changed = np.not_equal(frames[0], frames[1]).any(axis=2)
            yy, xx = np.where(changed[y1:y2, x1:x2])
            row["무대 밖 차이"] = int(changed.sum()) - len(xx)
            if not len(xx):
                continue
            corners = ((xx < edge) | (xx >= x2-x1-edge)) & ((yy < edge) | (yy >= y2-y1-edge))
            row["차이"] = len(xx)
            row["모서리"] = int(corners.sum())
            vals = frames[:, yy+y1, xx+x1, :3].astype(np.int16)
            row["최대 RGB 차"] = int(np.abs(vals[0]-vals[1]).max())
            row["차이 범위 xyXY"] = f"{xx.min()+x1} {yy.min()+y1} {xx.max()+x1} {yy.max()+y1}"
        if offset != len(data):
            raise ValueError("스크린샷의 해상도가 기록과 일치하지 않습니다.")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("tag")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]{1,64}", args.tag):
        parser.error("새 파일의 이름만 지정하세요.")
    output = DAY_WORK / (args.tag + ".csv")
    report = compare(args.before, args.after)
    tocsv(output, report)
    print(output, len(report), "쌍, 다른 무대 픽셀", sum(r["차이"] for r in report),
          "최대 채널 차", max(r["최대 RGB 차"] for r in report))
