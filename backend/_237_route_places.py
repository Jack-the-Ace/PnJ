"""순차 여행 전용 공개 장소 보강. 053에서 검증할 장소 딕셔너리를 만든다.

[수업 기반] 01_Python/01_basic.py 69~83행, 09 MCP 연동/01 github_mcp_client.py 84~98행.
[PnJ 적용] 공개 자료의 업종·메뉴·시설 근거만 조회한다. 개인 입력은 읽지 않는다.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlencode


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache/tourism/route-places.json"
DAILY = CACHE.with_name("daily-places.json")
MEAT = re.compile(
    r"삼겹살|목살|소갈비|돼지(?:왕)?갈비|갈비살|소고기|쇠고기|돼지고기|양고기|양갈비|양꼬치|"
    r"한우|불고기|보쌈|족발|돈까스|돈가스|차돌박이|등심|육회|닭갈비|치킨강정|훈제오리"
)


def meat_menu(basis):
    """메뉴 한 항목 안의 대체육·부정 단서를 함께 검사한다. 상호에 들어간 '고기'만으로는 부족하다."""
    _, separator, menu = basis.partition("메뉴")
    return bool(separator and any(MEAT.search(dish) and not re.search(
        r"비건|채식|대체육|콩고기|식물성|품절|중단|미판매|종료|없|않|굴보쌈김치|보쌈김치", dish
    ) for dish in re.split(r"[,/·]", menu)))


def enrich(records, path=CACHE):
    """별도 수집본은 선택 사항이다. 파일이 없어도 종전 메뉴 근거와 169의 호텔을 사용할 수 있다."""
    extra = json.loads(path.read_text("utf-8")) if path.is_file() else {}
    ids = {r["id"] for r in records}
    # 같은 도로명·번지의 169 호텔과 관광공사 모텔이 동시에 있으면 숙소 유형을 추측하지 않는다.
    hotel_addresses = {r["address"].split(" (")[0] for r in records if r["category"] == "호텔" and r.get("address")}
    for row in extra.get("places", []):
        if (row["category"] not in {"모텔", "편의점", "주점", "음식점"} or not row["activity_basis"]
                or row["source"] != "한국관광공사 TourAPI" or row["id"] != "kto:" + row["provider_id"]):
            raise ValueError("서울 보강 장소의 자료형 또는 출처를 확인해 주세요.")
        if row["category"] == "모텔" and row["address"].split(" (")[0] in hotel_addresses:
            continue
        if row["id"] not in ids:
            records.append(row)
            ids.add(row["id"])
    for row in records:
        # 053이 만든 새 딕셔너리에만 반영한다. 상호, 인근 매장 설명, 무알코올 메뉴는 근거가 아니다.
        tags = row["activities"]
        basis = row.get("activity_basis") or ""
        if row["category"] == "호텔":
            tags.append("숙박")
            if "객실 TV" in row.get("facilities", []):
                tags.append("객실 TV")
                basis += " · 객실 TV 시설 안내"
        if row["category"] == "음식점":
            menu = extra.get("menus", {}).get(row["id"])
            if menu:
                basis += " · 취급 메뉴 " + menu
            text = row.get("description") or ""
            if re.search(r"주류도?\s*판매한다|민속\s*주점이다", text):
                tags.append("음주")
                basis += " · 공개 소개의 주류 판매 또는 주점 분류"
        if "식사" in tags and meat_menu(basis):
            tags.append("고기 식사")
        row["activities"] = list(dict.fromkeys(tags))
        row["activity_basis"] = basis or None
    return records


def daily_windows(hours):
    """한 가지 정규 영업 구간만 구조화한다. 공휴일 예외·주문 마감·쉬는 시간을 단순 영업으로 덮지 않는다."""
    match = re.fullmatch(
        r"-?\s*(\d\d:\d\d)\s*[-~]\s*(\d\d:\d\d)(?:\s*[-(]\s*마지막\s*주문\s*(\d\d:\d\d)\)?)?",
        hours or "")
    if not match:
        return []
    opens, closes, last = match.groups()
    if opens == closes or any(v and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v)
                              for v in (opens, closes, last)):
        return []
    if last and not (opens <= last <= closes if opens < closes else last >= opens or last <= closes):
        return []
    # 마지막 주문은 입장 보장이 아니다. 방문 시작의 상한으로만 적용하고 원문 운영 안내를 함께 남긴다.
    return [{"weekdays":list(range(7)), "months":list(range(1, 13)),
             "open":opens, "close":closes, "last_entry":last}]



def daily_places(records, path=DAILY):
    """053의 기존 장소를 복사해 받은 뒤 추가 자료의 ID·주소·출처를 대조한다.

    [PnJ 적용] 일차별 보조 방문지는 요청이 있을 때만 읽는다. 같은 장소를 중복 등록하거나
    다른 주소로 이전한 곳에 종전 좌표를 붙이지 않는다. 파일이 없어도 일반 후보는 유지한다.
    """
    if not path.is_file():
        return records
    extra = json.loads(path.read_text("utf-8"))
    seen = {p["id"] for p in records}
    names = {(p["name_ko"], p["address"]) for p in records}
    for p in records:
        anchor = extra["coordinates"].get(p["id"])
        if (anchor and p.get("lat") is None and p.get("lon") is None and anchor["address"] == p["address"]
                and anchor["name_ko"] == p["name_ko"]
                and p["source"] == "서울관광재단 Visit Seoul" and 37 < anchor["lat"] < 38 and 126 < anchor["lon"] < 128
                and anchor["source_url"].startswith("https://korean.visitseoul.net/")
                and p["source_url"].endswith("/ENP" + anchor["source_url"].split("/KOP")[-1])):
            p.update(lat=anchor["lat"], lon=anchor["lon"], coordinate_source="서울관광재단 Visit Seoul",
                     coordinate_source_url=anchor["source_url"], coordinate_retrieved_at=extra["retrieved_at"])
    for row in extra["places"]:
        if (row["source"] != "한국관광공사 TourAPI" or row["id"] != "kto:" + row["provider_id"]
                or row["source_url"] != extra["source"] or not row["provider_id"].isdecimal()
                or row["category"] not in {"호텔", "음식점", "카페", "관광지", "문화시설", "쇼핑"}
                or not row["activity_basis"] or not row["activities"]):
            raise ValueError("주변 방문지의 공공 자료 근거를 확인해 주세요.")
        if row["category"] == "쇼핑" and row["activity_basis"].endswith("판매 품목 기타 서비스"):
            continue
        if row["category"] in {"음식점", "카페"}:
            # 089와 동일한 메뉴 근거 형식이므로 218의 기존 분류로 같은 업종의 그림을 고를 수 있다.
            row["activity_basis"] = re.sub(
                r"^관광공사 (식사|카페) 분류 (FD\d+) · 공개 메뉴 (.+)$", r"\1 ← 관광공사 업종·공개 메뉴 \3 (\2)",
                row["activity_basis"])
            if "식사" in row["activities"] and meat_menu(row["activity_basis"]):
                row["activities"].append("고기 식사")
        if not row.get("opening_windows") and row.get("closed") in (None, "연중무휴"):
            row["opening_windows"] = daily_windows(row.get("hours"))
        identity = (row["name_ko"], row["address"])
        if row["id"] not in seen and identity not in names:
            records.append(row)
            seen.add(row["id"])
            names.add(identity)
    return records


def public_reader(api, calls):
    """목록과 상세의 동일성 검사를 두 수집 명령에서 공유한다. 도구 실행 중에는 호출하지 않는다."""
    key = api.configured_key()
    if not key:
        raise SystemExit("TourAPI 설정이 없어 갱신하지 않았습니다.")

    def fetch(op, **filters):
        args = {"MobileOS": "ETC", "MobileApp": "PnJ", "_type": "json", "pageNo": 1, "numOfRows": 30,
                **filters, "serviceKey": key}
        url = "https://apis.data.go.kr/B551011/KorService2/" + op + "?" + urlencode(args)
        obj, status = api.download(url)
        if status in {"network_TimeoutError", "http_502", "http_503", "http_504"}:
            obj, status = api.download(url)
        if status == "ok":
            status, _, rows = api.kto_rows(obj, op)
        if status != "ok":
            raise SystemExit(f"{op} 조회 실패({status}). 기존 자료는 유지합니다.")
        if "contentId" in filters and any(str(row["contentid"]) != filters["contentId"] for row in rows):
            raise SystemExit("다른 장소의 상세 정보가 섞여 있어 중단합니다.")
        calls.append(dict(op=op, filters=filters, rows=len(rows)))
        return rows
    return fetch


def collect():
    """[수업 기반] 01_Python/02_module.py 19~23행. 명시 실행할 때만 052로 공개 자료를 소량 조회한다.

    089가 보존한 서울 업소 목록에서 표본을 고르고 새 분류 AC04·FD04로 누락된 업종을 보완한다.
    캐시에 사진·소개 원문·인증 정보는 넣지 않는다. 호출에 실패하면 이전 판본은 그대로 둔다.
    """
    from . import _052_tourism_data as api
    from . import _053_tourism_mcp as catalog

    calls = []
    stamp = datetime.now(timezone.utc).isoformat()
    fetch = public_reader(api, calls)

    archive = ROOT / "data/external/tourism/phase10-bulk"
    # 여러 차수의 원본이 있으면 089의 음식점 목록이 있는 가장 최근 회차를 쓴다.
    bulk = max((p for p in archive.glob("????-??-??")
                if re.fullmatch(r"\d{4}-\d\d-\d\d", p.name) and (p / "list-Kor-39-0001.json").is_file()),
               default=archive)
    menus = {}
    for path in sorted(bulk.glob("intro-*.json")):
        if not re.fullmatch(r"intro-\d+\.json", path.name):
            continue
        saved = json.loads(path.read_text("utf-8"))
        for item in saved["rows"]:
            if (item.get("contenttypeid") == "39" and item.get("treatmenu")
                    and item["contentid"] == saved["filters"]["contentId"]):
                menus["kto:" + item["contentid"]] = api.text_value(item["treatmenu"])

    # 식당명은 조회 표본 선정에만 쓴다. 주류나 특정 메뉴는 공식 세부 정보에서 재확인한다.
    targets = {}
    for path in sorted(bulk.glob("list-Kor-39-*.json")):
        if not re.fullmatch(r"list-Kor-39-\d+\.json", path.name):
            continue
        for r in json.loads(path.read_text("utf-8"))["rows"]:
            if re.search(r"삼겹살|양꼬치|갈비집|생갈비|갈빗집|돼지갈비|바비큐|생고기|고깃집", r["title"]):
                targets[r["contentid"]] = r
    targets = dict(list(targets.items())[:10])
    for category, code in [(32, "AC04"), (39, "FD04")]:
        rows = fetch("areaBasedList2", **api.CITY, contentTypeId=category, lclsSystm1=code[:2], lclsSystm2=code)
        for r in rows:
            if r.get("lclsSystm2") == code and r["contenttypeid"] == str(category):
                targets[r["contentid"]] = r
    # '편의점' 검색이 비어도 이전 영문 면세점 목록에서 발견한 체인 등으로 보완한다.
    # 개별 점포명은 고정하지 않고 한국어 공개 소개에 업종 근거가 있는 지점만 채택한다.
    for keyword in ("편의점", "세븐일레븐", "GS25", "이마트24", "씨유"):
        for r in fetch("searchKeyword2", **api.CITY, contentTypeId=38, keyword=keyword)[:10]:
            if r["contenttypeid"] == "38":
                targets[r["contentid"]] = r

    places = []
    for ident, row in targets.items():
        kind = row["contenttypeid"]
        if row.get("lDongRegnCd") != "11" or not ident.isdecimal():
            continue
        record = api.kto_place(row, {}, {}, {}, stamp)
        if record["district"] not in catalog.DISTRICTS or not record["lat"] or not record["lon"]:
            continue
        record.update(image_url=None, image_license=None, image_credit=None)
        if kind == "32":
            if row.get("lclsSystm3") != "AC040100":
                continue
            rooms = fetch("detailInfo2", contentId=ident, contentTypeId=kind)
            tv = [api.text_value(room["roomtitle"]) for room in rooms
                  if room.get("roomtv") == "Y" and api.text_value(room.get("roomtitle"))]
            record.update(category="모텔", activities=["숙박"], activity_basis="관광공사 분류 AC040100 모텔")
            if tv:
                record["activities"].append("객실 TV")
                record["activity_basis"] += " · TV 명시 객실 예시 " + ", ".join(tv[:3])
        else:
            common = fetch("detailCommon2", contentId=ident)
            if not common or common[0].get("title") != row["title"]:
                continue
            overview = api.text_value(common[0].get("overview")) or ""
            if kind == "38" and not re.search(r"편의점\s*(?:브랜드|이다|입니다|으로)", overview):
                continue
            intro = fetch("detailIntro2", contentId=ident, contentTypeId=kind)
            if not intro:
                continue
            info = intro[0]
            if kind == "38":
                record.update(category="편의점", activities=["편의점"], activity_basis="관광공사 점포 소개 편의점",
                              hours=api.text_value(info.get("opentime")), closed=api.text_value(info.get("restdate")))
            else:
                menu = " / ".join(dict.fromkeys(api.text_value(info[k]) for k in ("firstmenu", "treatmenu")
                                               if api.text_value(info.get(k))))
                if not menu:
                    continue
                # 공개 소개에 별도로 열거한 메뉴도 보강한다. 주변 식당의 메뉴는 제외한다.
                for part in re.split(r"[.!?\n]", overview):
                    if "메뉴" in part and not re.search(r"인근|근처|주변|중단|없|않", part):
                        for dish in re.findall(r"[가-힣]{0,5}보쌈|대패삼겹살|돼지갈비|양꼬치", part):
                            if dish not in menu:
                                menu += " / " + dish
                pub = row.get("lclsSystm2") == "FD04"
                record.update(category="주점" if pub else "음식점", activities=["식사"], activity_basis="공개 메뉴 " + menu,
                              hours=api.text_value(info.get("opentimefood")), closed=api.text_value(info.get("restdatefood")))
                if pub or any(re.search(r"(?:소주|생맥주|막걸리|전통주)(?:\s|$)", dish)
                              and not re.search(r"무알코올|무알콜|논알콜|논알코올|판매\s*중단", dish)
                              for dish in re.split(r"[,/]", menu)):
                    record["activities"].append("음주")
                    record["activity_basis"] += " · 관광공사 FD04 주점" if pub else " · 주류 메뉴"
        places.append(catalog.Place.model_validate(record).model_dump(exclude_defaults=True))
    if not places:
        raise SystemExit("서울 보강 후보가 없어 기존 자료를 유지합니다.")
    api.write_json(CACHE, dict(retrieved_at=stamp, source=api.KTO_SOURCE, calls=calls, menus=menus, places=places))
    print(f"공개 API {len(calls)}회, 보강 장소 {len(places)}곳, 기존 메뉴 {len(menus)}건")



def guide_point(api, places, url):
    """한국어 관광 안내의 지도와 기존 영문 안내의 장소 번호·이름·주소가 맞을 때만 좌표를 쓴다."""
    from urllib.request import Request, build_opener

    ident = re.fullmatch(r"https://korean\.visitseoul\.net/[\w%-]+/[\w%-]+/KOP([0-9]+)", url)
    if not ident:
        raise SystemExit("서울관광재단의 국문 상세 안내 URL을 확인해 주세요.")
    request = Request(url, headers={"User-Agent": "PnJ-public-places/1"})
    with build_opener(api.NoRedirect()).open(request, timeout=12) as response:
        html = response.read(2_000_000).decode("utf-8-sig")
    location = re.search(r"f_open_route_map\('([0-9.]+)',\s*'([0-9.]+)',\s*'([^']+)'", html)
    if location:
        lat, lon, name = location.groups()
        for p in places:
            if (p.source == "서울관광재단 Visit Seoul" and p.source_url.endswith("/ENP" + ident[1])
                    and name in p.name_ko and p.address and p.address.removeprefix("서울특별시 ") in api.text_value(html)
                    and 37 < float(lat) < 38 and 126 < float(lon) < 128):
                return {p.id: {"lat":float(lat), "lon":float(lon), "source_url":url,
                               "name_ko":p.name_ko, "address":p.address}}
    raise SystemExit("국문 장소 식별자·주소와 공개 지도 좌표를 확인하지 못했어요.")


def collect_daily(url):
    """공개 안내 지점 → 주변 업종·실제 운영 근거 → 다일차 전용 파일. 회원 위치와 입력을 사용하지 않는다.

    [수업 기반] 01_Python/02_module.py 19~23행. 공개 지점 주변을 한 번에 제한된 양만 확인한다.
    [변경 이유] 서울시 전체 집계와 별개로 실제 이동에 필요한 주변 후보의 메뉴·입퇴실 시각을 확인한다.
    """
    from . import _052_tourism_data as api
    from . import _053_tourism_mcp as catalog

    stamp = datetime.now(timezone.utc).isoformat()
    calls = []
    fetch = public_reader(api, calls)
    current = catalog.route_places()
    seen = {p.id for p in current}
    coordinates = guide_point(api, current, url)
    point = next(iter(coordinates.values()))
    places = []
    # 호텔·일반식사·카페·거리·체험·쇼핑을 분리한다. 한 업종이 전체 수집 한도를 차지하지 않도록 한다.
    limit = {"AC010100":5, "FD01":5, "FD02":4, "FD030200":2, "FD050100":4, "VE040100":4,
             "VE070300":2, "EX070200":4, "EX020400":2, "SH":3}
    for kind in ("32", "39", "12", "14", "38"):
        rows = fetch("locationBasedList2", mapX=str(point["lon"])[:12], mapY=str(point["lat"])[:11],
                     radius=1800, contentTypeId=kind, arrange="E", numOfRows=100)
        for row in rows:
            ident = row["contentid"]
            code = row.get("lclsSystm3") or ""
            group = next((prefix for prefix in limit if code.startswith(prefix) and limit[prefix]), None)
            if (not group or "kto:" + ident in seen or not ident.isdecimal()
                    or row["contenttypeid"] != kind or row.get("lDongRegnCd") != "11"):
                continue
            limit[group] -= 1
            intro = fetch("detailIntro2", contentId=ident, contentTypeId=kind)
            if not intro or intro[0].get("contenttypeid") != kind:
                continue
            info = intro[0]
            record = api.kto_place(row, {}, info, {}, stamp)
            if (record["district"] not in catalog.DISTRICTS or not record["lat"] or not record["lon"]
                    or not record["address"]):
                continue
            if kind == "32":
                entry, leave = info.get("checkintime"), info.get("checkouttime")
                if not entry or not leave:
                    continue
                record.update(category="호텔", activities=["숙박","휴식"],
                              activity_basis=f"관광공사 호텔 분류 {code} · 입실 {entry} · 퇴실 {leave}",
                              hours=f"체크인 {entry} · 체크아웃 {leave}",
                              reservation="심야 입실 가능 여부, 빈방과 객실 요금은 호텔에 확인해 주세요.")
            elif kind == "39":
                menu = api.text_value(info.get("firstmenu") or info.get("treatmenu"))
                if not menu or not record["hours"]:
                    continue
                tag = "카페" if group == "FD050100" else "식사"
                record.update(category="카페" if tag == "카페" else "음식점", activities=[tag],
                              activity_basis=f"관광공사 {tag} 분류 {code} · 공개 메뉴 {menu}")
            elif kind == "38":
                if not api.text_value(info.get("opentime")) or not api.text_value(info.get("saleitem")):
                    continue
                record.update(activities=["쇼핑"], hours=api.text_value(info["opentime"]),
                              closed=api.text_value(info.get("restdateshopping")),
                              activity_basis="관광공사 쇼핑시설 · 판매 품목 " + api.text_value(info["saleitem"]))
            else:
                # 체험시설·거리 상위 분류만으로 실제 체험 활동을 추측하지 않는다.
                common = fetch("detailCommon2", contentId=ident)
                if not common or common[0].get("title") != row["title"]:
                    continue
                text = api.text_value(common[0].get("overview")) or ""
                if re.search(r"임시\s*휴관|운영\s*중단|폐업|휴업\s*중", text):
                    continue
                if group == "VE040100" and re.search(r"거리|골목|산책|보행|길을", text):
                    record.update(activities=["산책"], activity_basis="관광공사 거리 분류와 공개 안내의 보행 공간")
                elif record["hours"] and re.search(r"체험|직접\s*만들|방탈출|공예|제작할", text):
                    record.update(activities=["체험"], activity_basis=f"관광공사 {code} · 이용 시간과 체험 내용 명시",
                                  reservation="프로그램 운영 시간과 예약 가능 여부를 확인해 주세요.")
                else:
                    continue
            places.append(catalog.Place.model_validate(record).model_dump(exclude_defaults=True))
            seen.add(record["id"])
    if not places:
        raise SystemExit("검증한 주변 영업 정보가 없어 기존 보강본을 유지합니다.")
    api.write_json(DAILY, dict(retrieved_at=stamp, source=api.KTO_SOURCE, calls=calls, coordinates=coordinates,
                               places=places))
    print(f"검증된 공개 지도 좌표 {len(coordinates)}개, 관광공사 응답 {len(calls)}건, 주변 장소 {len(places)}개")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=collect.__doc__)
    parser.add_argument("action", choices=["collect", "collect-daily"])
    parser.add_argument("--guide", default="", help="공식 국문 관광 안내 URL")
    args = parser.parse_args()
    if args.action == "collect-daily":
        collect_daily(args.guide)
    else:
        collect()
