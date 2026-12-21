"""서울 루프톱 화면에서 인물과 타워의 가림, 신발 바닥면과 그림자 좌표를 검사한다.

[수업 기반] 01_Python/01_basic.py 56~83행의 목록, 사전, 집합과 컴프리헨션.
[PnJ 적용] 293의 grid.json 또는 seats.json, 원본 PNG, 211의 전신 알파, 290·293의 기준선을
읽고 화면별·뒷줄 신발별·언어와 모드별 대조 결과를 새 CSV와 JSON으로 기록한다.
[추가 개념] Windows WPF로 일반 PNG와 WebP를 동일 BGRA 형식으로 읽고
NumPy로 불투명 경계를 구한다. 사진 또는 앱 파일을 쓰거나 생성하지 않는다.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import re
import struct
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".verification/seoul-rooftop"
DAY_WORK = ROOT / ".verification/seoul-rooftop-day"
# 1962×802 승인 원본에서 안테나와 전망대·기둥을 각각 읽은 외곽이다.
# 행의 시작·끝, 해당 높이의 좌·우 위치다. 끝 좌표는 포함하지 않는다.
DAY_TOWER = (
    (468, 495, 1530, 1534), (495, 530, 1529, 1535),
    (530, 536, 1527, 1536), (536, 541, 1525, 1538),
    (541, 558, 1521, 1542), (558, 596, 1527, 1537),
    (596, 602, 1524, 1539), (602, 617, 1526, 1538),
)


def tocsv(path, data):
    with path.open("x", encoding="utf-8-sig", newline="") as fd:
        writer = csv.DictWriter(fd, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def j(path):
    return json.loads(path.read_bytes())


def dig(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as fd:
        return list(csv.DictReader(fd))


def silhouette(alpha, cut=100):
    """완전히 투명한 여백을 제외하고 각 행의 외곽과 각 열의 밑선을 비율로 반환한다."""
    visible = alpha > cut
    height, width = visible.shape
    occupied = np.where(visible.any(axis=1))[0]
    left = visible.argmax(axis=1)[occupied]
    right = width - 1 - visible[:, ::-1].argmax(axis=1)[occupied]
    columns = np.where(visible.any(axis=0))[0]
    bottom = height - 1 - visible[::-1, :].argmax(axis=0)[columns]
    return ((occupied + .5) / height, left / width, (right + 1) / width,
            (columns + .5) / width, (bottom + 1) / height)


def scaled(masks, person):
    """DOM의 실제 이미지 크기로 원본 비율을 CSS px로 투영한다."""
    x, y, w, h = person["body"]
    levels, left, right, columns, bottom = masks[person["id"]]
    return y+h*levels, x+w*left, x+w*right, x+w*columns, y+h*bottom


def rectdist(contour, box):
    """각 행의 좌우 끝을 채운 보수적인 외곽과 직사각형의 최단 거리다."""
    y, left, right, *_ = contour
    x, top, width, height = box
    dx = np.maximum(0, np.maximum(x-right, left-x-width))
    dy = np.maximum(0, np.maximum(top-y, y-top-height))
    return float(np.hypot(dx, dy).min())


def foot(masks, person, side):
    """신발 중심을 기준으로 좌우를 나눠 인접한 발의 밑선이 섞이지 않게 한다."""
    feet = person["feet"]
    centers = [(x+w/2, y+h/2) for x, y, w, h in feet]
    x, y = centers[side]
    sep = (centers[0][0] + centers[1][0]) / 2
    if person["id"] == "yuri":
        # 두 운동화가 맞닿아 있다. 앞 운동화의 둥근 오른쪽 끝을 제외한 뒤 들린 발을 잰다.
        sep += .006 * person["body"][3]
    *_, columns, bottom = scaled(masks, person)
    use = (columns < sep if side == 0 else columns >= sep) & (np.abs(columns-x) < feet[side][2]*.63)
    if not use.any():
        raise ValueError(f'{person["id"]}의 신발 범위를 찾지 못함')
    if person["id"] == "mia":
        # 1024px 원본에서 양쪽 구두 안쪽의 세로 띠를 따로 대조한다.
        # 기존 방식의 극값이 이 띠에 없으면 치맛단 또는 다른 신발일 수 있다.
        start, end = ((440, 490), (516, 568))[side]
        relative = (columns-person["body"][0])/person["body"][2]*1024
        sole = use & (relative >= start) & (relative < end)
        if not sole.any() or bottom[sole].max() != bottom[use].max():
            raise ValueError("미아 구두와 치맛단이 분리되지 않아 접지를 검산할 수 없습니다")
    return float(bottom[use].max()), x, y


def skyp(row):
    """제공한 1672×941 야경에서 본 탑 기둥 중심과 꼭대기·기단이다."""
    x, y, w, h = row["photo"]
    return x+.9312*w, y+h*445/941, y+h*565/941, w/1672*16


def daylight(row):
    """cover의 실제 잘린 폭과 높이를 뺀 원본 기준점에서 타워를 CSS px로 투영한다."""
    if row.get("art") != "seoul-morning" or row["daySize"] != [1962, 802] or row["dayFit"] != "cover":
        raise ValueError(f'{row["name"]} 승인된 낮 배경과 크롭 방식을 확인하세요')
    x, y, w, h = row["dayPhoto"]
    fx, fy = (float(value.removesuffix("%")) / 100 for value in row["dayPosition"].split())
    scale = max(w / 1962, h / 802)
    ox, oy = x + (w - 1962*scale)*fx, y + (h - 802*scale)*fy
    parts = [(ox + left*scale, oy + top*scale, (right-left)*scale, (end-top)*scale)
             for top, end, left, right in DAY_TOWER]
    # 낮은 가로 화면에서 사진 상자가 하늘보다 클 수 있다. 잘린 실제 가시부만 검사한다.
    sx, sy, sw, sh = row["dayLayer"]
    gap = max(x-sx, y-sy, sx+sw-x-w, sy+sh-y-h, row["deck"][1]-sy-sh, 0)
    return ox + 1531.5*scale, oy + 514*scale, parts, gap


def sidegap(contour, parts):
    """기둥 높이에 걸친 인물 외곽까지의 가로 간격. 음수는 겹침이고 해당 행이 없으면 제외한다."""
    ys, left, right, *_ = contour
    gaps = []
    for x, top, w, h in parts:
        overlap = (ys >= top) & (ys < top+h)
        if overlap.any():
            gaps.append(float(np.maximum(left[overlap]-x-w, x-right[overlap]).min()))
    return min(gaps, default=None)


def switchgap(box, parts):
    """낮 가로 무대에서는 버튼 왼쪽에 탑이 보일 수 있어 상하와 좌우를 함께 잰다."""
    x, y, width, height = box
    return min(float(np.hypot(max(0, x-left-w, left-x-width), max(0, y-top-h, top-y-height)))
               for left, top, w, h in parts)


def pwsh(command, names):
    """명령과 파일명을 분리해 PowerShell에 입력한다. Windows에서 읽은 원본 바이트만 반환한다."""
    source = """
$ErrorActionPreference = 'Stop'
$inputLines = [System.Console]::In.ReadToEnd() | ConvertFrom-Json
""" + command
    return subprocess.check_output(
        ["pwsh", "-NoProfile", "-NoLogo", "-NonInteractive", "-Command", source],
        cwd=ROOT, input=json.dumps(names, ensure_ascii=True).encode("ascii"),
    )


def silhouettes():
    """Windows WebP 코덱과 WPF를 사용해 211 등록 원본에서 알파 채널 경계를 읽는다."""
    registry = j(ROOT / "frontend/src/211_travel_friends.json")
    avatars = ROOT / "frontend/src/images/Avatar"
    paths = {a["id"]: (avatars / a["fullBody"]).resolve() for a in registry["friends"] if a["active"]}
    if any(path.parent != avatars / key.capitalize() for key, path in paths.items()):
        raise ValueError("승인 전신 폴더 밖의 경로")
    buf = pwsh("""
Add-Type -AssemblyName PresentationCore
$stdout = [System.Console]::OpenStandardOutput()
foreach ($path in $inputLines) {
    $decoder = [System.Windows.Media.Imaging.BitmapDecoder]::Create(
        [System.Uri]$path, [System.Windows.Media.Imaging.BitmapCreateOptions]::IgnoreColorProfile,
        [System.Windows.Media.Imaging.BitmapCacheOption]::OnLoad)
    $frame = [System.Windows.Media.Imaging.FormatConvertedBitmap]::new(
        $decoder.Frames[0],[System.Windows.Media.PixelFormats]::Bgra32,$null,0)
    $stride = 4*$frame.PixelWidth
    $bytes = [byte[]]::new($stride*$frame.PixelHeight)
    $frame.CopyPixels($bytes,$stride,0)
    foreach ($v in @($frame.PixelWidth,$frame.PixelHeight)) {
        $stdout.Write([BitConverter]::GetBytes([int]$v),0,4)
    }
    $stdout.Write($bytes,0,$bytes.Length)
}
""", [str(p) for p in paths.values()])
    masks, faint = {}, {}
    offset = 0
    for key in paths:
        w, h = struct.unpack_from("<ii", buf, offset)
        offset += 8
        pixels = np.frombuffer(buf, dtype=np.uint8, offset=offset, count=w*h*4)
        alpha = pixels.reshape(h, w, 4)[:, :, 3]
        masks[key] = silhouette(alpha)
        # 기존 100 초과 접지·야간 판정과 별도로 머리카락과 손끝을 포함한 경계도 비교한다.
        faint[key] = silhouette(alpha, 39)
        offset += w*h*4
    return masks, {key: dig(path) for key, path in paths.items()}, faint


def pixelstats(grid, antenna):
    """끝선 색과 밤 기단의 녹색광, 새 낮 안테나의 붉은 띠를 실제 캡처에서 찾는다."""
    samples = pwsh("""
Add-Type -AssemblyName System.Drawing
$selected = Get-Item -LiteralPath $inputLines.path
$items = (Get-Content -LiteralPath $selected.FullName -Raw -Encoding utf8 | ConvertFrom-Json).rows
$all = foreach ($i in $items) {
    $path = Join-Path $selected.DirectoryName ($i.name+'.png')
    $img = [System.Drawing.Bitmap]::new($path)
    try {
        $d = $img.Width/$i.width
        $night = $i.mode -eq 'night'
        $morning = !$night -and $i.art -eq 'seoul-morning'
        $center = [Math]::Round($i.deck[1]*$d)
        $hits = 0
        $line = $null
        foreach ($y in ($center-3)..($center+4)) {
            if ($y -lt 0 -or $y -ge $img.Height) { continue }
            $n = 0
            for ($x=[int](($i.deck[0]+$i.deck[2]*.04)*$d); $x -lt ($i.deck[0]+$i.deck[2]*.96)*$d; $x+=3) {
                $c = $img.GetPixel($x,$y)
                $gold = $c.R -ge 248 -and $c.G -ge 220 -and $c.B -ge 166 -and $c.B -le 199
                $white = $c.R -ge 250 -and $c.G -ge 250 -and $c.B -gt 236 -and $c.B -lt 248
                if ($morning) { $white = $c.R -ge 250 -and $c.G -ge 240 -and $c.G -le 249 -and $c.B -ge 210 -and $c.B -le 225 }
                if (($night -and $gold) -or (!$night -and $white)) { $n++ }
            }
            if ($n -gt $hits) { $hits=$n; $line=$y }
        }
        $peak=$null; $xp=$null; $xT=$null
        if ($night) {
            $xT = ($i.photo[0]+$i.photo[2]*1557/1672)*$d
            $yT = ($i.photo[1]+$i.photo[3]*559/941)*$d
            $lim = [Math]::Ceiling(8*$i.photo[2]/1672*$d)
            $xc = [Math]::Floor($xT)
            $yc = [Math]::Floor($yT)
            if ($yc -ge 1 -and $yc+1 -lt $img.Height) {
                $peak = -1
                foreach ($x in ($xc-$lim)..($xc+$lim)) {
                    $green=0
                    foreach ($y in ($yc-1)..($yc+1)) { $green+=$img.GetPixel($x,$y).G }
                    if ($green -gt $peak) { $peak=$green; $xp=$x }
                }
            }
        }
        $red=$null; $xr=$null
        if ($morning) {
            $target=$inputLines.antenna.($i.name)
            $xT=$target[0]*$d
            $xc=[Math]::Floor($xT)
            $yc=[Math]::Floor($target[1]*$d)
            $lim=[Math]::Ceiling(3*$d)
            foreach ($x in ($xc-$lim)..($xc+$lim)) {
                foreach ($y in ($yc-$lim)..($yc+$lim)) {
                    $c=$img.GetPixel($x,$y)
                    if ($null -eq $red -or $c.R-$c.B -gt $red) { $red=$c.R-$c.B; $xr=$x }
                }
            }
        }
        [pscustomobject]@{id=$i.name;factor=$d;edge=$line;hits=$hits;x=$xT;px=$xp;g=$peak;xr=$xr;red=$red}
    } finally {
        $img.Dispose()
    }
}
$all | ConvertTo-Json -Depth 3 -Compress
""", {"path": str(grid), "antenna": antenna})
    return {row["id"]: row for row in json.loads(samples)}


def history(masks, baseline):
    """기존 290 또는 변경 전의 293 좌표로 접지 오차를 재계산한다."""
    old = {}
    data = j(baseline)
    if "rows" in data:
        for shot in data["rows"]:
            for p in shot["people"]:
                if p["seat"] != "0":
                    for side in (0, 1):
                        old[shot["name"], p["id"], side] = foot(masks, p, side)
        return old, {"비교 방식": "293 수정 전 동일 화면·친구·모드"}
    for shot in data["shots"]:
        if not shot["name"].startswith("pick-"):
            continue
        for p in shot["people"]:
            if p["seat"] == "0":
                continue
            for side in (0, 1):
                old[shot["name"], p["id"], side] = foot(masks, p, side)
    previous = WORK.parent / "seoul-day/밑창_접지.csv"
    check = {}
    if previous.is_file():
        previous_rows = rows(previous)
        match = 0
        for r in previous_rows:
            key = (r["캡처"], r["네임"], int(r["신발/치맛단"] == "오른쪽"))
            if key in old and round(old[key][0], 2) == float(r["밑창 y"]):
                match += 1
        check = {"과거 측정 SHA256": dig(previous), "과거 기록": len(previous_rows), "0.01px 일치": match}
    return old, check


def shoes(masks, item, old):
    """앞 인물은 그림자가 숨었는지만 확인하고 실제 뒷줄 여섯 지점을 각각 기록한다."""
    edge = item["deck"][1]
    shot = "pick-" + item["name"].rsplit("-", 1)[0]
    result = []
    for p in item["people"]:
        front = p["seat"] == "0"
        if p["opacity"] != ("0" if front else "1"):
            raise ValueError(f'{item["name"]} {p["id"]} 그림자 표시 오류')
        if front:
            continue
        for side in (0, 1):
            sole, sx, sy = foot(masks, p, side)
            # 들린 운동화는 정상적인 높이 차이가 있으므로 접지 오차 최대값에서는 제외한다.
            scope = "접지"
            if p["id"] == "yuri" and side == 1:
                scope = "들린발"
            elif p["id"] == "mia":
                scope = "구두"
            prior = old.get((item["name"], p["id"], side), old.get((shot, p["id"], side)))
            if prior is None and not item["extra"]:
                raise ValueError(f'{shot}의 기준선에 {p["id"]} 신발이 없음')
            diff = prior[0] - prior[2] if prior else None
            result.append({
                "화면": item["name"], "친구": p["id"], "뒷자리": p["seat"],
                "신발": "왼쪽" if side == 0 else "오른쪽", "범위": scope,
                "그림자 중심x": round(sx, 3), "그림자 중심y": round(sy, 3),
                "밑창y": round(sole, 3), "그림자 중심 대비 밑창y": round(sole - sy, 3),
                "기준선 밑창과 중심 차이": round(diff, 3) if prior else "",
                "기준선 대비 오차 변화": round(sole - sy - diff, 3) if prior else "",
                "바닥 끝선~밑창 px": round(sole - edge, 3),
                "밑창~이름표 px": round(p["name"][1] - sole, 3),
            })
    return result


def scene(masks, item, opposite, samples, faint):
    """타워의 중심만 재지 않고 기둥 폭까지 포함하여 얼굴을 포함한 전신과 대조한다."""
    x, y, w, h = item["scene"]
    edge = item["deck"][1]
    people = item["people"]
    contours = {p["id"]: scaled(masks, p) for p in people}
    rear = [p for p in people if p["seat"] != "0"]

    def nearest(box):
        return min((rectdist(contour, box), key) for key, contour in contours.items())

    def identical(key):
        return item[key] == opposite[key]

    sd, sid = nearest(item["switchBox"])
    ld, lid = nearest(item["label"])
    night = item["mode"] == "night"
    morning = not night and item.get("art") == "seoul-morning"
    tx = ty = by = gap = drift = td = tid = hd = hand = ""
    if morning or night:
        if night:
            tx, ty, by, bw = skyp(item)
            parts = [(tx - bw/2, ty, bw, by - ty)]
        else:
            tx, _, parts, gap = daylight(item)
            ty, by = parts[0][1], parts[-1][1]+parts[-1][3]
            drift = round(abs(tx-skyp(opposite)[0]), 3)
            gap = round(gap, 3)
        td, tid = min(nearest(box) for box in parts)
        # 가장 가까운 대각 거리와 같은 높이에서 잰 좌우 여백은 다르므로 따로 기록한다.
        gaps = {p["id"]: sidegap(scaled(faint, p), parts) for p in people}
        hd = round(min(v for v in gaps.values() if v is not None), 3)
        if gaps["min"] is not None:
            hand = round(gaps["min"], 3)
    _, top, _, sh = item["switchBox"]
    # 무대는 1px 테두리 안에서 사진과 바닥을 배치한다. 측정 기준도 그 내부 너비와 높이다.
    return {
        "화면": item["name"], "화면군": "추가" if item["extra"] else "기준 12",
        "언어": item["lang"], "모드": item["mode"], "DPR": item["dpr"],
        "상대모드 동일좌표": all(map(identical, ("people", "scene", "deck", "label", "switchBox"))),
        "좌표기준 넘침": item["overflow"],
        "버튼 최소변": min(min(c["box"][2:]) for c in item["controls"]),
        "인물~스위치 px": round(sd, 2), "스위치 최인접": sid,
        "인물~미리보기 px": round(ld, 2), "미리보기 최인접": lid,
        "주 타워 x%": round(100*(tx-x-1)/(w-2), 3) if night or morning else "",
        "탑 x": round(tx, 2) if night or morning else "", "탑 상단y": round(ty, 2) if night or morning else "",
        "탑 기단y": round(by, 2) if night or morning else "",
        "탑~인물 px": round(td, 2) if night or morning else "", "탑 최인접": tid,
        "탑 상단~스위치 아래 수직 px": round(ty-top-sh, 2) if night or morning else "",
        "탑~스위치 간격 px": round(switchgap(item["switchBox"], parts), 3) if night or morning else "",
        "하늘 위~탑 상단 px": round(ty-y-1, 3) if night or morning else "",
        "탑 기단~끝선 px": round(edge - by, 2) if night or morning else "",
        "알파40 가로 간격 px": hd, "알파40 민 가로 간격 px": hand,
        "밤 중심과 차이 px": drift, "원경 여백 px": gap,
        "끝선 높이%": round(100*(edge-y-1)/(h-2), 3),
        "최단 끝선~밑창 px": round(min(r["바닥 끝선~밑창 px"] for r in samples), 2),
        "최소 이름표 하단 여백 px": round(min(y+h-p["name"][1]-p["name"][3] for p in rear), 2),
        "최소 이름표~화면 하단 px": round(min(item["height"]-p["name"][1]-p["name"][3] for p in rear), 2),
        "최대 접지오차 px": max(abs(r["그림자 중심 대비 밑창y"]) for r in samples if r["범위"] != "들린발"),
        "기준선 대비 오차 변화 최대": max(
            (abs(r["기준선 대비 오차 변화"]) for r in samples if r["기준선 대비 오차 변화"] != ""), default=""),
    }


def pixels(folder, item, p):
    """캡처 픽셀로 끝선 색과 타워 발광부를 재확인한다. 가려져 관측 못 한 값은 빈칸으로 둔다."""
    scale = p["factor"]
    edge = item["deck"][1]
    found = p["edge"] is not None
    glow = p["px"] is not None
    red = p["xr"] is not None
    return {
        "캡처 원본 배율": scale, "끝선 예상y": edge,
        "끝선 색 관측y": round(p["edge"] / scale, 2) if found else "",
        "색 관측과 예상 차이 px": round(p["edge"] / scale - edge, 2) if found else "",
        "밝은 색 3px 표본 수": p["hits"],
        "타워 기단 녹색 최대 x": round((p["px"] + .5) / scale, 2) if glow else "",
        "상대좌표 오차 px": round((p["px"] + .5 - p["x"]) / scale, 2) if glow else "",
        "타워 발광 G 평균": round(p["g"] / 3, 1) if glow else "",
        "낮 안테나 R-B": p["red"] if red else "",
        "안테나 관측 x": round((p["xr"]+.5)/scale, 2) if red else "",
        "안테나 오차 절대값 px": round(abs(p["xr"]+.5-p["x"])/scale, 2) if red else "",
        "캡처 SHA256": dig(folder / (item["name"] + ".png")),
    }


def summarize(scenes, samples, group, mode):
    subset = [r for r in scenes if (group == "전체" or group == r["화면군"] + "/" + r["언어"])
              and r["모드"] == mode]
    picked = {r["화면"] for r in subset}
    points = [r for r in samples if r["화면"] in picked]

    def measure(column, func=min):
        return func((r[column] for r in subset if r[column] != ""), default="")

    return {
        "화면군": group, "모드": mode, "화면 수": len(subset), "신발 수": len(points),
        "접지 표본 수": sum(r["범위"] != "들린발" for r in points),
        "세로 이동": sum(r["세로 이동"] for r in subset),
        "모드간 좌표차가 있는 화면": sum(not r["상대모드 동일좌표"] for r in subset),
        "넘침 최대 px": measure("좌표기준 넘침", max), "버튼 최소변": measure("버튼 최소변"),
        "인물~스위치 최소 px": measure("인물~스위치 px"),
        "인물~미리보기 최소 px": measure("인물~미리보기 px"),
        "탑 x 최소%": measure("주 타워 x%"), "탑 x 최대%": measure("주 타워 x%", max),
        "탑~인물 최소 px": measure("탑~인물 px"),
        "탑~스위치 세로 최소 px": measure("탑 상단~스위치 아래 수직 px"),
        "탑~스위치 간격 최소 px": measure("탑~스위치 간격 px"),
        "하늘 위~탑 상단 최소 px": measure("하늘 위~탑 상단 px"),
        "탑 발광 관측 수": sum(r["타워 기단 녹색 최대 x"] != "" for r in subset),
        "알파40 최소 가로 간격 px": measure("알파40 가로 간격 px"),
        "알파40 민 최소 가로 간격 px": measure("알파40 민 가로 간격 px"),
        "밤 중심과 최대 차이 px": measure("밤 중심과 차이 px", max),
        "원경 최대 여백 px": measure("원경 여백 px", max),
        "낮 안테나 최대 오차 px": measure("안테나 오차 절대값 px", max),
        "낮 안테나 최소 R-B": measure("낮 안테나 R-B"),
        "끝선 색 관측 수": sum(r["끝선 색 관측y"] != "" for r in subset),
        "끝선 관측 오차 최대 px": max((abs(r["색 관측과 예상 차이 px"]) for r in subset
                                  if r["끝선 색 관측y"] != ""), default=""),
        "끝선 높이 최소%": measure("끝선 높이%"), "끝선 높이 최대%": measure("끝선 높이%", max),
        "끝선~밑창 최소 px": min(r["바닥 끝선~밑창 px"] for r in points),
        "밑창~이름표 최소 px": min(r["밑창~이름표 px"] for r in points),
        "이름표~무대 아래 최소 px": measure("최소 이름표 하단 여백 px"),
        "최대 접지오차 px": measure("최대 접지오차 px", max),
        "기준선 대비 오차 변화 최대": measure("기준선 대비 오차 변화 최대", max),
    }


def concerns(r):
    """허용 여부를 단정할 수 없는 관측 누락도 재검토 목록에 포함한다."""
    issues = []
    if not r["상대모드 동일좌표"]:
        issues.append("모드간 좌표 변경")
    if r["좌표기준 넘침"] or r["버튼 최소변"] < 44:
        issues.append("가로 넘침 또는 클릭 면적 부족")
    if r["기준선 대비 오차 변화 최대"] not in ("", 0):
        issues.append("기준선 대비 신발 오차 변화")
    if r["끝선 색 관측y"] == "":
        issues.append("끝선 미관측")
    elif abs(r["색 관측과 예상 차이 px"]) > 1:
        issues.append("끝선 위치 확인")
    if r["모드"] == "night":
        if r["타워 기단 녹색 최대 x"] == "":
            issues.append("타워 미관측")
        if r["탑 상단~스위치 아래 수직 px"] <= 0:
            issues.append("탑 상단~스위치 아래 수직 px")
    if r["밤 중심과 차이 px"] != "":
        if r["밤 중심과 차이 px"] > .25 or r["원경 여백 px"] > .1:
            issues.append("낮 중심 또는 원경 여백 확인")
        if r["낮 안테나 R-B"] == "" or r["낮 안테나 R-B"] <= -20 or r["안테나 오차 절대값 px"] > 2:
            issues.append("낮 안테나 관측 확인")
    for key in ("인물~스위치 px", "인물~미리보기 px", "탑~인물 px", "탑~스위치 간격 px", "하늘 위~탑 상단 px",
                "탑 기단~끝선 px", "최단 끝선~밑창 px", "최소 이름표 하단 여백 px", "최소 이름표~화면 하단 px",
                "알파40 가로 간격 px"):
        if r[key] != "" and r[key] <= 0:
            issues.append(key)
    return issues


def review(grid, baseline, tag):
    # 이전 검증 폴더는 그대로 두고 새 입력에 대응하는 출력 위치를 선택한다.
    current = WORK.parent / "avatar-stay"
    output = (current if grid.is_relative_to(current) else DAY_WORK if grid.is_relative_to(DAY_WORK) else WORK) / "qa-visual"
    paths = [output / (tag + "_" + stem + ".csv") for stem in ("무대가림", "그림자", "상태요약")]
    report = output / (tag + "_확인.json")
    if report.exists() or any(path.exists() for path in paths):
        raise FileExistsError("기존 측정 자료를 보존하기 위해 다른 --tag가 필요합니다")
    data = j(grid)["rows"]
    items = {row["name"]: row for row in data}
    seats = grid.name == "seats.json"
    if seats:
        for size in ((320, 700), (390, 844), (1366, 768)):
            for mode in ("day", "night"):
                arrangements = {tuple(p["id"] for p in sorted(r["people"], key=lambda p: p["seat"]))
                                for r in data if (r["width"], r["height"]) == size and r["mode"] == mode}
                if len(items) != 144 or len(data) != 144 or len(arrangements) != 24:
                    raise ValueError(f"{size} {mode} 24가지 자리 순서를 확인하세요")
    elif len(data) != 152 or len(items) != 152 or sum(not r["extra"] for r in data) != 96:
        raise ValueError("293에서 전체 152장과 기준 96장의 기록이 끝나야 합니다")
    masks, hashes, faint = silhouettes()
    old, check = history(masks, baseline)
    prior = {row["name"]: row for row in j(baseline).get("rows", [])}
    if prior and prior.keys() != items.keys():
        raise ValueError("수정 전후의 캡처 구성이 다릅니다")
    if prior:
        # 화면별로 맞춘 예외를 두지 않는다. 같은 원본 위의 좌표여야 판정에 의미가 있다.
        morning_file = "Seoul-day-rooftop.webp"
        sha = dig(ROOT / "frontend/src/images/Seoul" / morning_file)
        supplied = DAY_WORK / "input/assets" / morning_file
        if supplied.exists() and dig(supplied) != sha:
            raise ValueError("동봉한 낮 원본과 프로젝트 원경이 다릅니다")
        check.update({"낮 원경 SHA256": sha, "동봉본 대조": supplied.exists(),
                      "낮 외곽 (시작행, 끝행, 왼쪽, 오른쪽)": DAY_TOWER})
    ids = r"(?:-(?:yuri|min|mia|jun)){4}" if seats else r"-(?:yuri|min|mia|jun)"
    antenna = {}
    for key, r in items.items():
        if not re.fullmatch(r"[0-9]+x[0-9]+(?:-en)?" + ids + r"-(?:day|night)", key):
            raise ValueError("293 형식이 아닌 파일명")
        if {p["id"] for p in r["people"]} != set(masks) or {p["seat"] for p in r["people"]} != set("0123"):
            raise ValueError(f"{key} 인물 또는 자리 누락")
        if r["mode"] == "day" and (prior or r.get("art") == "seoul-morning"):
            antenna[key] = daylight(r)[:2]
    observed = pixelstats(grid, antenna)
    scenes, samples = [], []
    review_list = {}
    for key, r in items.items():
        other = key.rsplit("-", 1)[0] + ("-night" if r["mode"] == "day" else "-day")
        points = shoes(masks, r, old)
        record = scene(masks, r, items[other], points, faint)
        record["세로 이동"] = r.get("needsScroll", False)
        record["스크롤 전 SHA256"] = dig(grid.parent / (key + "-top.png")) if record["세로 이동"] else ""
        record.update(pixels(grid.parent, r, observed[key]))
        flags = concerns(record)
        if prior:
            keys = ("people", "scene", "deck", "label", "switchBox", "controls", "lang", "dpr",
                    "preview", "canSave", "ms", "skyOpacity", "needsScroll")
            changed = [name for name in keys if prior[key][name] != r[name]]
            record["수정 전과 다른 항목"] = ", ".join(changed)
            if changed:
                flags.append("수정 전과 다른 항목 " + record["수정 전과 다른 항목"])
        if flags:
            review_list[key] = flags
        scenes.append(record)
        samples.extend(points)
    groups = ["전체"] + sorted({r["화면군"] + "/" + r["언어"] for r in scenes})
    summary = [summarize(scenes, samples, group, mode) for group in groups for mode in ("day", "night")]
    report_data = {
        "293": grid.relative_to(ROOT).as_posix(), "293 SHA256": dig(grid),
        "기준선": baseline.relative_to(ROOT).as_posix(), "기준선 SHA256": dig(baseline),
        "211 승인 전신 SHA256": hashes, "294 SHA256": dig(Path(__file__)),
        "기준선 표본": len(old), **check, "전체": summary[:2], "재검토": review_list,
        "판독": [
            "검사 좌표는 CSS px다. 293의 소수점 한 자리 DOM 좌표와 원본 알파 100 초과를 사용했다.",
            "인물과 타워 거리는 밤 기둥 폭 16 원본 px, 새 낮 높이별 8개 외곽과 전신 각 행의 양쪽 끝으로 계산했다.",
            "추가로 알파 40 이상인 인물의 같은 높이에서 수평 여백을 계산했다. 민은 손끝을 포함한 외곽이다.",
            "가로 무대에서 새 낮 탑이 버튼 왼쪽에 놓이면 수직 차는 음수일 수 있어 2차원 최단 거리로 확인한다. 밤에는 수직 차도 양수여야 한다.",
            "원경 여백은 이미지·하늘의 0.001px 좌표와 끝선 0.1px 좌표를 대조한 최대 잔차로, 0.1px 이내는 반올림 범위다.",
            "발 측정값은 원본에서 재구성한 밑창과 DOM 그림자 중심의 수직 차이다. 유리의 들린 오른발은 최대 접지오차에서 제외했다.",
            "미아는 구두 내부 두 구간에서 같은 밑선이 나오는지 대조했다.",
            "끝선은 색 표본, 밤 기단은 주위 3행의 녹색 채널, 새 낮 안테나는 붉은 띠 주변의 R-B 최댓값을 검산했다.",
            "재검토 목록은 수치와 관측 누락을 기준으로 한다. 실제 가시성과 그림자 표현은 캡처 육안 확인을 함께 이용한다.",
        ],
    }
    output.mkdir(exist_ok=True)
    for path, data in zip(paths, (scenes, samples, summary)):
        tocsv(path, data)
    with report.open("x", encoding="utf-8") as fd:
        json.dump(report_data, fd, ensure_ascii=False, indent=2)
    print(report, f"화면 {len(scenes)}장, 신발 {len(samples)}점, 재검토 {len(review_list)}장")
    for s in summary[:2]:
        print(s)
    return int(bool(review_list))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path, help="293에서 생성한 grid.json 또는 seats.json")
    parser.add_argument("--baseline", type=Path, required=True, help="변경 전 293의 동명 파일 또는 290의 scene.json")
    parser.add_argument("--tag", help="보존용 출력 이름. 생략 시 캡처 폴더 이름")
    args = parser.parse_args()
    grid, baseline = args.grid.resolve(strict=True), args.baseline.resolve(strict=True)
    tag = args.tag or grid.parent.name
    if not re.fullmatch(r"[a-zA-Z0-9가-힣_-]{1,64}", tag):
        parser.error("--tag에는 한글, 영문, 숫자, 밑줄과 하이픈만 허용합니다")
    if any(not path.is_relative_to(ROOT / ".verification") for path in (grid, baseline)):
        parser.error("PnJ의 .verification 내부 자료만 사용합니다")
    return review(grid, baseline, tag)


if __name__ == "__main__":
    raise SystemExit(main())
