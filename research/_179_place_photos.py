"""공개 관광 이미지 권리·장소 대조 → 허용한 원본 캐시와 180 표시 목록.
[수업 기반] 01_Python/01_basic.py 56~95행, 03/02 데이터분석 및 시각화.ipynb 셀 14·21·23.
[PnJ 적용] 회원 정보 없이 저장한 공개 카탈로그와 관광공사 사진 제공 기록만 비교한다.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from PIL import Image
from backend import _052_tourism_data as source
from backend import _053_tourism_mcp as catalog

ROOT = source.ROOT
RAW = ROOT / "data/external/tourism"
EXTRA = RAW / "phase11-plus"
CACHE = ROOT / "data/cache/phase11-plus"
AUDIT = ROOT / "data/processed/phase11-plus/photos"
INDEX = ROOT / "frontend/src/180_place_photos.json"
# [PnJ 적용] 한국관광공사 국문 ID가 없는 기존 장소만 명칭·지번/도로명·좌표를 따로 대조했다.
# 숙박은 169의 같은 도로명·번지 지점이다. 옛 상호인 경우에도 사진 출처에는 공급 시 이름을 남긴다.
MATCH = {
    "visitseoul:KOP016320":"129501", "seoul-guide:music-library":"3428325",
    "kto-guide:8b6e4076":"2834048", "seoul-park:1":"126485",
    "stay:anook-gaebong":"3488290", "stay:anook-anguk-a":"3486299",
    "stay:anook-yeongdeungpo":"3488289", "stay:kukdo":"1340544",
}
# 촬영 지점과 화면 구도를 대조한 뒤 같은 원천 ID 안에서 고른 사진이다.
# 남산둘레길의 첫 이미지들은 화장실 이용 안내여서 실제 산책로를 선정했다.
# 사진에 담긴 당시 모습으로 접근성이나 객실 이용 조건을 유추하지 않는다.
REPRESENTATIVE = {
    "stay:anook-gaebong":"3484538", "stay:anook-yeongdeungpo":"3484470",
    "stay:anook-anguk-a":"3484389", "stay:kukdo":"1363452",
    "kto:1018855":"1042108", "kto:130173":"2991504",
    "kto:4181148":"3400248", "kto:130353":"2639029", "kto:2783557":"3458857",
}
# 인증키·이용자 입력을 입력받지 않는다. 공식 이미지의 지정 경로와 형식만 읽는다.
KTO = re.compile(r"https://tong\.visitkorea\.or\.kr/cms/resource(?:_photo)?/\d{2}/\d+_image[23]_\d+\.(?i:jpe?g|png)")
MAX_BYTES = 3500000


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_images(obj):
    """[추가 개념] 여러 회차의 원천 JSON은 포장 구조가 달라 내부 개별 이미지 행까지 내려간다."""
    if isinstance(obj, list):
        for sub in obj:
            yield from read_images(sub)
    elif isinstance(obj, dict):
        if obj.get("firstimage") or obj.get("originimgurl"):
            yield obj
        else:
            for sub in obj.values():
                yield from read_images(sub)


def inventory():
    """보유한 URL별로 권리 충돌을 검사한다. 한 장소의 모든 사진에 동일 권리를 부여하지 않는다."""
    originals = defaultdict(dict)
    rights = defaultdict(set)
    # 조회 기록을 옮기지 않은 환경에서도 이전에 검증한 공식 축소본은 같은 원천 행에서 찾을 수 있다.
    selected = {v["url"] for v in load(INDEX)["photos"].values()} if INDEX.exists() else set()
    for path in sorted(RAW.rglob("*.json")):
        if re.search("note|zz", path.name, re.I) or any(p.startswith(".") for p in path.parts):
            continue
        for item in read_images(load(path)):
            url = (item.get("firstimage") or item["originimgurl"]).replace("http:", "https:")
            if not KTO.fullmatch(url):
                continue
            cid = str(item.get("contentid"))
            right = item.get("cpyrhtDivCd")
            rights[url].add(right)
            if right in ("Type1", "Type3"):
                ref = dict(path=path.relative_to(ROOT).as_posix(), title=item.get("title") or item.get("imgname"),
                           provider=cid, right=right, url=url)
                originals[cid][url] = ref
                # 용량 제한으로 넘긴 제1유형에 한해 같은 원천 행의 공식 축소본을 사용한다.
                checked = AUDIT / "fetch" / (sha256(url.encode()).hexdigest()+".json")
                thumb = (item.get("firstimage2") or "").replace("http:","https:")
                if (right == "Type1" and KTO.fullmatch(thumb)
                        and (thumb in selected or checked.is_file() and load(checked).get("error") == "size")):
                    rights[thumb].add(right)
                    originals[cid][thumb] = dict(ref, url=thumb, thumbnail=True)
    places = catalog.read_places(catalog.RECOMMENDATION_CATALOG) + catalog.read_hotels()
    photos = {}
    for place in places:
        key = place.id
        cid = MATCH.get(key, key.removeprefix("kto:"))
        items = [v for u, v in originals[cid].items() if len(rights[u]) == 1]
        # 기존 표시 사진 → 제1유형 → 제3유형 순. 형식과 출처가 확인된 대상만 후보로 둔다.
        preferred = REPRESENTATIVE.get(key)
        items.sort(key=lambda v: (f"/{preferred}_image" not in v["url"], v["url"] != place.image_url, v["right"], v["url"]))
        kind = "hotel" if key.startswith("stay:") else place.kind
        # 11차 마무리의 장소 집계처럼 시설에 열리는 교류·수업 프로그램을 독립 시설로 중복 집계하지 않는다.
        if key in {"visitseoul:KOP9i4l1b", "seoul-guide:yna"}:
            kind = "program"
        photos[key] = dict(name=place.name_ko, kind=kind, before=place.image_url, candidates=items)
    return photos


def supplement():
    """호텔과 사진이 없는 기존 관광공사 지점만 무료 국·영문 API로 확인한다."""
    key = source.configured_key()
    if not key:
        print("인증 정보 없음")
        return
    # [PnJ 적용] 띄어쓰기·브랜드 표기 변형을 고려해 같은 서울 숙박 분류에서 이름 일부도 확인한다.
    searches = [(name, {"keyword":name,"contentTypeId":32,"lDongRegnCd":11})
                for name in ["머큐어 앰배서더 서울 마곡", "호텔 인피니", "머큐어", "인피니"]]
    # 11차 마무리의 개발 검증에서 노출된 장소. 기존 사진 목록에 없는 후보만 조회한다.
    for cid in ["2384136","1018855","130173","2393103","1052741","134793","2935186","2718417","2751810"]:
        searches.append((cid,{"contentId":cid,"imageYN":"Y"}))
    # 영문 목록의 호텔 4곳은 외관뿐이라 시설·객실을 더 잘 보여 줄 공개 사진이 있는지 확인한다.
    for label, cid in MATCH.items():
        if label.startswith("stay:"):
            searches.append(("eng-" + cid, {"contentId":cid, "imageYN":"Y"}))
    # 앞선 우선 조회 후에도 대표 사진이 비어 있던 기존 국문 지점만 28곳 이내에서 확인한다.
    # [추가 개념] 새 후보가 늘어도 일괄 요청 수가 커지지 않도록 한 실행의 상한을 둔다.
    planned = {label for label, _ in searches}
    remaining = [pid[4:] for pid, place in inventory().items()
                 if re.fullmatch(r"kto:\d+",pid) and not place["candidates"] and pid[4:] not in planned]
    for cid in remaining[:28]:
        searches.append((cid, {"contentId":cid,"imageYN":"Y"}))
    for word, query in searches:
        path = EXTRA / (word + ".json")
        if path.exists():
            print(word, "기존 응답 사용")
            continue
        op = "detailImage2" if "contentId" in query else "searchKeyword2"
        params = dict(query, MobileOS="ETC", MobileApp="PnJ", _type="json", numOfRows=10, pageNo=1)
        lang = "Eng" if word.startswith("eng-") else "Kor"
        payload, status = source.download(f"https://apis.data.go.kr/B551011/{lang}Service2/{op}?" + urlencode(dict(params,serviceKey=key)))
        if status == "ok":
            status, _, rows = source.kto_rows(payload, op)
            if status == "ok":
                # 원본 응답에서 요청 주소·인증값과 무관한 공개 행만 남긴다.
                source.write_json(path, dict(operation=op, filters=params, rows=rows,
                                             retrieved_at=datetime.now(timezone.utc).isoformat()))
                print(word, [(r["contentid"],r.get("title",r.get("imgname")),r.get("addr1"),r.get("cpyrhtDivCd")) for r in rows][:3])
        print(word, status, flush=True)
        if status != "ok":
            break
        sleep(0.5)


def inspect(image):
    """[추가 개념] 상태 200이어도 오류 HTML일 수 있다. 허용한 그림을 끝까지 읽어 해상도와 원본 지문만 구한다."""
    with Image.open(BytesIO(image)) as file:
        if file.format not in ("JPEG", "PNG") or file.width * file.height > 24000000:
            raise ValueError
        file.load()
        name = sha256(image).hexdigest() + (".jpg" if file.format == "JPEG" else ".png")
        return dict(file=name, width=file.width, height=file.height, size=len(image))


def fetch(url):
    """[수업 기반] 01_Python/02_module.py 19~23행. 수업과 달리 최대 크기·주소를 제한하고 리다이렉트를 막는다."""
    if not KTO.fullmatch(url):
        return {"error": "address"}
    try:
        req = Request(url, headers={"User-Agent": "PnJ-offline-audit/1", "Accept":"image/jpeg,image/png"})
        with build_opener(source.NoRedirect()).open(req, timeout=10) as res:
            data = res.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                return {"error":"size"}
        info = inspect(data)
        cache = CACHE / info["file"]
        if not cache.exists():
            with cache.open("xb") as out:
                out.write(data)
        return info
    except HTTPError as exc:
        return {"error": "http_" + str(exc.code)}
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        return {"error": type(exc).__name__}


def cached(url):
    log = AUDIT / "fetch" / (sha256(url.encode()).hexdigest()+".json")
    if not log.exists():
        return None
    reply = load(log)
    if reply["url"] != url:
        raise ValueError("사진 조회 주소를 확인해 주세요.")
    if "file" in reply:
        if not re.fullmatch(r"[0-9a-f]{64}\.(?:jpg|png)",reply["file"]):
            raise ValueError("사진 파일 이름을 확인해 주세요.")
        file = CACHE / reply["file"]
        if not file.exists():
            return None
        if inspect(file.read_bytes())["file"] != reply["file"]:
            raise ValueError("원본 사진과 지문이 달라요.")
    return reply


def write_audit(photos, output):
    """[PnJ 적용] 원천 참조와 실제 검증한 대표·추가 사진을 구분한 표를 만든다. 모델 학습에는 쓰지 않는다."""
    rows = []
    for key, place in photos.items():
        current = output.get(key,{})
        files = set()
        raw = set()
        for item in place["candidates"]:
            if not item.get("thumbnail"):
                raw.add(item["url"])
            log = AUDIT / "fetch" / (sha256(item["url"].encode()).hexdigest()+".json")
            if log.exists():
                name = load(log).get("file")
                if name and re.fullmatch(r"[0-9a-f]{64}\.(jpg|png)",name) and (CACHE/name).is_file():
                    files.add(name)
        missing = "제공처·이용조건 확인 사진 없음" if not raw else "미검사 또는 중복·실패"
        if current:
            missing = ""
        row = dict(id=key, name=place["name"], kind=place["kind"], visits=place["visits"],
                   before=int(bool(place["before"])), after=int(bool(current)), sources=len(raw),
                   extra_downloaded=len(files - {current.get("file")}), reason=missing,
                   ratio=round(current["width"]/current["height"],4) if current else None)
        rows.append({**row, **current})
    fields = [*row, "file","width","height","url","license","credit"]
    with (AUDIT/"places.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def audit(limit):
    CACHE.mkdir(parents=True, exist_ok=True)
    photos = inventory()
    output = {}
    total = hits = failures = consecutive = 0
    # 이전 합성 시험의 순위 등장 횟수는 수집 순서에만 쓴다. 회원 정보나 안내 점수를 사용하지 않는다.
    old = ROOT / "data/processed/phase11-final/course-audit.json"
    counts = Counter()
    if old.exists():
        for row in load(old)["plans"]:
            for day in row["days"]:
                counts.update(day["ids"])
    used = {}
    for key in sorted(photos,key=lambda k:(not k.startswith("stay:"),-counts[k],k)):
        place = photos[key]
        place["visits"] = counts[key]
        for candidate in place["candidates"]:
            url = candidate["url"]
            # 별도 선정한 지점은 검토한 사진만 허용한다. 불러오지 못했다고 다른 사진으로 대체하지 않는다.
            if key in REPRESENTATIVE and f"/{REPRESENTATIVE[key]}_image" not in url:
                continue
            status = cached(url)
            if status:
                hits += 1
            elif total < limit and consecutive < 3:
                # 웹 페이지 순회 없이 기존 후보 1곳당 대표사진 1개만 받는다. 실패 시 자동 재시도하지 않는다.
                status = dict(url=url, checked=datetime.now(timezone.utc).isoformat(), **fetch(url))
                source.write_json(AUDIT / "fetch"/(sha256(url.encode()).hexdigest()+".json"), status)
                total += 1
                if "error" in status:
                    consecutive += 1
                    failures += 1
                    if status["error"] in ("http_429","http_403"):
                        consecutive = 3
                else:
                    consecutive = 0
                if total % 25 == 0 or total < 5:
                    print(total,key,str(status.get("error") or status["size"]),flush=True)
                sleep(0.25)
            if not status:
                continue
            place["checked"] = status
            if "error" in status:
                if status["error"] == "size":
                    continue
                break
            if status["file"] in used:
                place["duplicate"] = used[status["file"]]
                break
            used[status["file"]] = key
            row = {k:status[k] for k in ("file","width","height","url")}
            row["license"] = "공공누리 제" + candidate["right"][-1] + "유형"
            row["credit"] = "한국관광공사 TourAPI · " + (candidate["title"] or place["name"])
            output[key] = row
            break
    # [변경 이유] 캐시와 원천 일부가 빠진 환경에서 재실행해 기존 화면의 사진이 사라지는 일을 막는다.
    previous = load(INDEX)["photos"] if INDEX.exists() else {}
    if set(previous) - set(output):
        raise ValueError("기존 사진이 누락되어 표시 목록을 갱신하지 않았어요. 원천 및 캐시를 확인해 주세요.")
    source.write_json(AUDIT / "inventory.json", photos)
    write_audit(photos, output)
    if output != previous or not INDEX.exists():
        source.write_json(INDEX, {"photos":output})
    print("대표",len(output),"다운로드 시도",total,"실패",failures,"기록 재사용",hits)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--supplement", action="store_true")
    cli.add_argument("--limit",type=int,default=0,choices=range(0,310),metavar="0..309")
    args = cli.parse_args()
    if args.supplement:
        supplement()
    else:
        audit(args.limit)
