"""TourAPI 서울 목록 페이지와 개별 상세 → 중복을 정리한 장소 목록과 추천 후보.

[수업 기반] 01_Python/02_module.py 19~23행 HTTP 응답 확인. 기존 052의 통신과
078의 장소·활동 변환을 재사용한다. 원천은 날짜별 보관하며 정제와 임베딩은 오프라인이다.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
import re
from time import sleep
from urllib.parse import urlencode

from backend import _052_tourism_data as source
from backend import _053_tourism_mcp as catalog
from backend import _060_semantic_search as semantic
from research import _078_expand_tourism as expansion


RAW = source.ROOT / "data/external/tourism/phase10-bulk"
PROCESSED = source.ROOT / "data/processed/tourism"
KST = timezone(timedelta(hours=9))
TYPES = ("12", "14", "28", "38", "39")
SIZE = 100
# 프로그램 단위로 판매·안내하는 두 기존 레코드다. 해당 수업과 언어교류는 별도 장소 수에서 뺀다.
PROGRAM_IDS = {"visitseoul:KOP9i4l1b", "seoul-guide:yna"}


def get_page(folder, label, language, operation, counter, **filters):
    """캐시한 성공 페이지를 먼저 사용한다. 인증 오류·한도 소진 시 다음 호출을 중단한다."""
    path = folder / (label + ".json")
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    if counter["used"] >= counter["budget"]:
        raise RuntimeError("이번 실행의 호출 상한에 도달했습니다. 같은 날짜를 지정해 이어 수집하세요.")
    key = source.configured_key()
    if not key:
        raise ValueError("관광공사 키 미설정")
    params = dict(MobileOS="ETC", MobileApp="PnJ", _type="json", pageNo=1, numOfRows=1)
    params.update(filters)
    counter["used"] += 1
    url = "https://apis.data.go.kr/B551011/" + language + "Service2/" + operation
    payload, status = source.download(url + "?" + urlencode({**params, "serviceKey": key}))
    if status == "ok":
        status, code, rows = source.kto_rows(payload, operation)
    if status != "ok":
        raise RuntimeError(f"{label} {status}. 성공 원천은 보존했습니다.")
    body = payload["response"]["body"]
    if operation == "areaBasedList2" and int(body["pageNo"]) != filters["pageNo"]:
        raise RuntimeError(f"{label} 응답 페이지 번호가 요청과 다릅니다.")
    page = dict(operation=operation, language=language, filters=filters, code=code,
                retrieved_at=datetime.now(KST).isoformat(), total=int(body["totalCount"]), rows=rows)
    source.write_json(path, page)
    sleep(0.12)
    return page


def collect_lists(folder, pages, counter):
    """5개 국문 유형을 한 페이지씩 순회하고, 연결 후보로 영문 공식 목록도 수집한다."""
    finished = set()
    for page_no in range(1, pages + 1):
        for language, kind in [("Kor", kind) for kind in TYPES] + [("Eng", "all")]:
            if (language, kind) in finished:
                continue
            filters = dict(lDongRegnCd="11", numOfRows=SIZE, pageNo=page_no, arrange="A")
            if kind != "all":
                filters["contentTypeId"] = kind
            page = get_page(folder, f"list-{language}-{kind}-{page_no:04}", language, "areaBasedList2",
                            counter, **filters)
            if page_no * SIZE >= page["total"]:
                finished.add((language, kind))
        print(f"{page_no}페이지까지 완료. 이번 실행 신규 호출 {counter['used']}회", flush=True)


def norm(text):
    return re.sub(r"[^가-힣a-z0-9]", "", (text or "").casefold())


def inventory(folder):
    """같은 원천 ID·서울 주소와 시설명이 같은 항목을 정리하고 검증되는 영문 별칭만 붙인다."""
    english = defaultdict(list)
    for path in sorted(folder.glob("list-Eng-*.json")):
        for row in expansion.read(path)["rows"]:
            key = (row["zipcode"], row["mapx"], row["mapy"])
            if all(key):
                english[key].append(row)
    units, seen = {}, set()
    for path in sorted(folder.glob("list-Kor-*.json")):
        page = expansion.read(path)
        for row in page["rows"]:
            ident, title = row["contentid"], row["title"]
            district = re.match(r"서울(?:특별시|시)?\s+([가-힣]+구)\s", row.get("addr1") or "")
            if not district or district[1] not in catalog.DISTRICTS:
                continue
            if not (source.coordinate(row.get("mapy"), 37, 38) and source.coordinate(row.get("mapx"), 126, 128)):
                continue
            identity = (norm(title), norm(row["addr1"]))
            if ident in units or identity in seen:
                continue
            seen.add(identity)
            matches = []
            for en in english.get((row["zipcode"], row["mapx"], row["mapy"]), []):
                # 같은 건물의 여러 매장·번역본이 있으므로 좌표만으로 병합하지 않는다.
                names = re.findall(r"\(([^()]+)\)", en["title"])
                if any(norm(name) == norm(title) for name in names):
                    matches.append(en)
            other = matches[0] if len(matches) == 1 else {}
            units[ident] = dict(row=row, district=district[1], checked=page["retrieved_at"],
                                name_en=other.get("title"), english_id=other.get("contentid"))
    if not units:
        raise ValueError("서울 기본 목록을 먼저 수집하세요.")
    return units


def existing_places():
    """이 회차의 산출물만 제외해 같은 입력을 다시 정제해도 기존 후보와 같은 비교를 한다."""
    places = catalog.read_places(catalog.RECOMMENDATION_CATALOG, include_bulk=False)
    return [p.model_dump() for p in places]


def select_details(units, existing, count):
    """기존 장소의 중복을 빼고 지역·활동이 한쪽에 몰리지 않게 상세 조사 순서를 정한다."""
    ids = {p["id"] for p in existing}
    names = {expansion.identity(p) for p in existing}
    groups = defaultdict(list)
    for ident, unit in units.items():
        row = unit["row"]
        title = row["title"]
        if ("kto:" + ident in ids or expansion.EXCLUDE_TITLES.search(title)
                or re.search(r"실탄|사격장|\[서울둘레길|\[북한산 둘레길|실외수영장|야외수영장", title)):
            continue
        place = expansion.place_from(row, unit["checked"])
        if expansion.identity(place) in names:
            continue
        if row["contenttypeid"] == "38" and not re.search("시장|상가|쇼핑몰|백화점|서점|공방", title):
            continue
        if row["contenttypeid"] == "28" and not re.search("롤러|볼링|클라이밍|자전거|캠핑|스케이트|테니스|실내수영", title):
            continue
        if row["contenttypeid"] == "12" and not (place["activities"] or re.search("공방|체험|공예", title)):
            continue
        if row["contenttypeid"] == "14" and not re.search("극장|전시|도서관|미술관|박물관|화랑|음악당|공연장|체험", title):
            continue
        group = {"12": "관광지", "14": "문화시설", "28": "레포츠", "38": "시장·쇼핑",
                 "39": "카페" if row.get("lclsSystm3") == "FD050100" else "식당"}[row["contenttypeid"]]
        groups[group].append(unit)
    districts = Counter(p["district"] for p in existing if p["kind"] == "place")
    chosen = []
    while any(groups.values()) and len(chosen) < count:
        for group in groups.values():
            if not group or len(chosen) >= count:
                continue
            group.sort(key=lambda unit: (districts[unit["district"]], unit["row"]["contentid"]))
            unit = group.pop(0)
            key = (unit["district"], norm(unit["row"]["title"]))
            if key in names:
                continue
            names.add(key)
            chosen.append(unit["row"])
            districts[unit["district"]] += 1
    return chosen


def collect_details(folder, count, counter):
    """유형·자치구별 표본의 공통 상세와 소개를 각각 저장하고 마지막 성공 파일부터 재개한다."""
    manifest = folder / f"detail-sample-{count}.json"
    if manifest.is_file():
        chosen = expansion.read(manifest)
    else:
        chosen = select_details(inventory(folder), existing_places(), count)
        source.write_json(manifest, chosen)
    for i, row in enumerate(chosen):
        ident = row["contentid"]
        get_page(folder, f"common-{ident}", "Kor", "detailCommon2", counter, contentId=ident)
        get_page(folder, f"intro-{ident}", "Kor", "detailIntro2", counter,
                 contentId=ident, contentTypeId=row["contenttypeid"])
        if (i + 1) % 20 == 0:
            print(f"{i+1}곳의 상세 원천 확보. 신규 호출 {counter['used']}회", flush=True)


def detailed_place(unit, common, intro, stamp):
    """본문과 소개의 실제 활동·입장 단서를 기록한다. 대상·개장 기간이 불확실한 회차는 보류한다."""
    row = unit["row"]
    if not common.get("overview") or not intro:
        return None, "공통 설명 또는 소개 누락"
    place = expansion.place_from(row, stamp, common, intro)
    name, desc = place["name_ko"], place["description"] or ""
    if (expansion.EXCLUDE_TITLES.search(name) or name in {"서울광장 스케이트장", "서울 고려대학교 중앙도서관"}
            or re.search(r"(?:임시\s*휴관|운영\s*중단|잠정\s*폐쇄|휴업)\s*(?:중|안내|입니다)", desc)):
        return None, "유효기간·외부인 입장 또는 운영 재확인"
    # 수업명·주변 체험 언급보다 실제 시설 분류와 본문을 우선한다. 댄스·음주 태그는 시설명으로 만들지 않는다.
    if row["contenttypeid"] == "39":
        cafe = row.get("lclsSystm3") == "FD050100"
        tag = "카페" if cafe else "식사"
        menu = source.text_value(intro.get("firstmenu") or intro.get("treatmenu"))
        if not menu:
            return None, "음식점 메뉴 확인 필요"
        place.update(activities=[tag], activity_basis=f"{tag} ← 관광공사 업종·공개 메뉴 {menu}")
    elif row["contenttypeid"] == "38":
        tag = "시장" if "시장" in name else "쇼핑"
        place.update(activities=[tag], activity_basis=f"{tag} ← 관광공사 쇼핑 시설 {name}")
    if name == "롤퀸롤러장" and "롤러 강습" in desc and "보호장비" in desc:
        place.update(activities=["스포츠", "체험", "음주 없는 활동"],
                     activity_basis="스포츠·체험·음주 없는 활동 ← 독립 결제하는 롤러스케이트 대여·강습",
                     reservation="양말과 보호장비 착용. 기본 이용권 2시간")
    if name.startswith("위니아트") and "오케스트라" in desc:
        place.update(activities=["공연 관람", "음악 감상"],
                     activity_basis="공연 관람·음악 감상 ← 독주와 오케스트라를 소개하는 대공연장",
                     reservation="공연별 일정·티켓 확인")
    if "최소 하루 전 전화로 관람 예약" in (place["hours"] or ""):
        place["reservation"] = "관람 최소 하루 전 전화 예약"
    if name == "서울백제어린이박물관" and "사전 예약시 관람 가능" in (place["hours"] or ""):
        place["reservation"] = "주말·공휴일 관람은 사전 예약 필요"
    if name == "서울생활사박물관" and "어린이 체험실은 사전예약제" in (place["hours"] or ""):
        place["reservation"] = "어린이 체험실 이용 시 사전 예약 필요"
    if not place["activities"] or not place["activity_basis"]:
        return None, "활동 근거 부족"
    place.update(name_en=unit["name_en"], english_provider_id=unit["english_id"])
    return catalog.Place.model_validate(place).model_dump(exclude_none=True), None


def basic_record(unit):
    """목록에 있는 명칭·주소·좌표·분류와 시점을 보관한다. 기본 행에는 추천용 활동을 부여하지 않는다."""
    row = unit["row"]
    return dict(id="kto:" + row["contentid"], name_ko=row["title"], name_en=unit["name_en"],
                english_provider_id=unit["english_id"], district=unit["district"], address=row["addr1"],
                lat=float(row["mapy"]), lon=float(row["mapx"]), category=source.CATEGORIES[row["contenttypeid"]],
                class_code=row.get("lclsSystm3") or None, source_url=source.KTO_SOURCE,
                modified_at=row.get("modifiedtime") or None, retrieved_at=unit["checked"])


def street_name(address):
    """서울 표기와 법정동 괄호를 통일해 같은 도로명 번지의 표기를 대조한다."""
    street = re.sub(r"\([^()]*\).*", "", address or "").strip()
    return norm(re.sub(r"^서울(?:특별시|시)?\s*", "", street))


def basic_inventory(units):
    """서울 신규 목록과 기존 고정 방문지를 연결한다. 회차와 상설 수업은 장소 개수에서 제외한다."""
    mapped = {record["id"]: record for record in map(basic_record, units.values())}
    for place in existing_places():
        if place["kind"] != "place" or place["id"] in PROGRAM_IDS:
            continue
        if place["id"] in mapped:
            # 별도 출처에서 이미 연결을 확인한 번역명과 식별자는 기본 목록에도 남긴다.
            if not mapped[place["id"]]["name_en"] and place.get("name_en"):
                mapped[place["id"]]["name_en"] = place["name_en"]
                mapped[place["id"]]["english_provider_id"] = place.get("english_provider_id")
            continue
        mapped[place["id"]] = {k: place.get(k) for k in ("id", "name_ko", "name_en", "english_provider_id",
                               "district", "address", "lat", "lon", "category", "source_url", "retrieved_at")}
    return list(mapped.values())


def merge_snapshot(path, incoming, excluded, as_of, language_links=None):
    """이번에 확인한 ID만 갱신한다. 오래된 회차로 최신 자료를 바꾸지 않고, 확인된 제외 ID는 제거한다."""
    old = expansion.read(path) if path.exists() else {}
    if old.get("as_of", "") > as_of:
        raise ValueError("더 최근 회차의 결과가 있습니다. 이전 원천은 별도 경로에서 비교하세요.")
    merged = {row["id"]: row for row in old.get("places", []) if row["id"] not in excluded}
    for row in incoming:
        merged[row["id"]] = row
    # 제공자가 다른 ID로 재등록한 경우 가장 최근의 같은 주소·시설명 하나만 표시한다.
    latest = {}
    for row in sorted(merged.values(), key=lambda p: (p["retrieved_at"], p["id"])):
        latest[street_name(row["address"]), norm(row["name_ko"])] = row
    rows = sorted(latest.values(), key=lambda p: p["id"])
    snapshot = {"as_of": as_of, "source_url": source.KTO_SOURCE, "places": rows}
    if language_links is not None:
        snapshot["language_links"] = language_links
    source.write_json(path, snapshot)
    return rows


def prepare(folder, count):
    """목록과 두 상세 응답의 식별자를 확인한 뒤 기존 카탈로그에 합칠 별도 파생 자료를 저장한다."""
    units = inventory(folder)
    sample = expansion.read(folder / f"detail-sample-{count}.json")
    extra, excluded = [], {}
    for row in sample:
        ident = row["contentid"]
        common, intro = [expansion.read(folder / (prefix + ident + ".json")) for prefix in ("common-", "intro-")]
        for page in (common, intro):
            if len(page["rows"]) > 1 or any(r["contentid"] != ident or r["contenttypeid"] != row["contenttypeid"]
                                             for r in page["rows"]):
                raise ValueError(f"상세 ID 또는 유형 불일치 {ident}")
        if ident not in units:
            excluded["kto:" + ident] = "현재 서울 목록에서 좌표·주소·식별자 재확인 필요"
            continue
        place, reason = detailed_place(units[ident], (common["rows"] or [{}])[0], (intro["rows"] or [{}])[0],
                                       min(common["retrieved_at"], intro["retrieved_at"]))
        if place:
            extra.append(place)
        else:
            excluded["kto:" + ident] = reason
    basics = merge_snapshot(PROCESSED / "bulk-places.json", basic_inventory(units), set(), folder.name)
    previous_ids = {p["id"] for p in existing_places() if not p.get("name_en")}
    links = {r["id"]: {k: r[k] for k in ("name_ko", "name_en", "english_provider_id")} for r in basics
             if r["id"] in previous_ids and r.get("english_provider_id") and r.get("name_en")}
    rows = merge_snapshot(PROCESSED / "bulk-recommendations.json", extra, excluded, folder.name, links)
    print(f"기본 {len(basics)}곳 · 상세 {len(rows)}곳 · 이번 보류 {dict(Counter(excluded.values()))}")


def build_vectors():
    """실제 MCP 카탈로그가 읽는 공개 장소와 행사의 문서만 기존 060 캐시에 증분 반영한다."""
    places = catalog.read_places(catalog.RECOMMENDATION_CATALOG)
    vectors, rebuilt = semantic.document_vectors([p.model_dump() for p in places])
    print(f"SBERT 전체 {vectors.shape[0]}개 × {vectors.shape[1]}차원, 새로 계산한 벡터 {rebuilt}개")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "details", "prepare", "vectors"])
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(KST).date())
    parser.add_argument("--pages", type=int, default=5)
    parser.add_argument("--max-calls", type=int, default=150)
    parser.add_argument("--count", type=int, default=105)
    args = parser.parse_args()
    if min(args.pages, args.max_calls, args.count) < 1:
        parser.error("페이지와 호출 상한은 양수입니다.")
    directory = RAW / args.as_of.isoformat()
    budget = {"used": 0, "budget": args.max_calls}
    if args.action == "list":
        collect_lists(directory, args.pages, budget)
    elif args.action == "details":
        collect_details(directory, args.count, budget)
    elif args.action == "prepare":
        prepare(directory, args.count)
    else:
        build_vectors()
