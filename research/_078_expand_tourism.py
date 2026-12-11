"""기존 서울 원천과 보강 조회 → 출처·활동 근거가 있는 079 카탈로그.
[수업 기반] 01_Python/02_module.py 19~23행 요청과 응답 확인. 인증·사진 권리 검사는 052를 재사용한다.
원천은 호출별로 저장하고, prepare 명령에서는 네트워크나 .env를 읽지 않는다.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from urllib.parse import urlencode

from backend import _052_tourism_data as source
from backend import _053_tourism_mcp as catalog
from backend import _059_expand_tourism as previous

OLD = previous.RAW_ROOT / "recommend-20261210T002440612600Z"
RAW = previous.RAW_ROOT / "phase10-activity"
TARGET = source.ROOT / "backend/079_seoul_places.json"
KEYWORDS = ("야영장", "클라이밍", "수영장", "스케이트", "볼링장", "둘레길", "생태공원", "콘서트홀",
            "음악당", "공예", "야경", "자전거", "금천", "강북", "도봉", "중랑", "강동", "노원")
MAX_ADDITIONS = 150
SEOUL_PARKS = "https://data.seoul.go.kr/dataList/OA-394/A/1/datasetView.do"
# 기존 Project의 공원 후보와 첫 집계에서 장소가 1~3곳이었던 지역을 실제 공식 명칭으로 재조회한다.
DISTRICT_SUPPLEMENTS = {
    "보라매공원": "동작구", "사육신공원": "동작구", "서대문형무소역사관": "서대문구",
    "서서울호수공원": "양천구", "디뮤지엄": "성동구",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fetch(label, op, **filters):
    """호출에 성공한 응답과 시점만 저장한다. 같은 회차를 이어 실행하면 성공한 호출은 재사용한다."""
    path = RAW / (label + ".json")
    if path.exists():
        return
    key = source.configured_key()
    if not key:
        raise ValueError("관광공사 인증키가 필요합니다.")
    params = dict(MobileOS="ETC", MobileApp="PnJ", pageNo=1, numOfRows=1, _type="json")
    params.update(filters)
    payload, status = source.download("https://apis.data.go.kr/B551011/KorService2/" + op + "?"
                                      + urlencode({**params, "serviceKey": key}))
    if status == "ok":
        status, _, _ = source.kto_rows(payload, op)
    if status != "ok":
        raise SystemExit(f"{label} {status}. 기존 자료를 보존하고 중단합니다.")
    source.write_json(path, {"operation": op, "filters": filters, "checked": datetime.now(timezone.utc).isoformat(),
                             "response": payload})


def collect_lists():
    for index, keyword in enumerate(KEYWORDS):
        fetch(f"search-{index:02}", "searchKeyword2", keyword=keyword, lDongRegnCd="11", numOfRows=14)
    for index, name in enumerate(DISTRICT_SUPPLEMENTS):
        fetch(f"district-{index:02}", "searchKeyword2", keyword=name, lDongRegnCd="11", numOfRows=5)
    path = RAW / "seoul-parks.json"
    if not path.exists():
        # 공개 sample에는 사용자 인증키가 없고, 공식 샘플이 제공하는 첫 5건만 조회한다.
        for base in ("https://openapi.seoul.go.kr:8088", "http://openapi.seoul.go.kr:8088"):
            result, status = source.download(base + "/sample/json/SearchParkInfoService/1/5/")
            section = (result or {}).get("SearchParkInfoService", {})
            if status == "ok" and section.get("RESULT", {}).get("CODE") == "INFO-000":
                source.write_json(path, {"checked": datetime.now(timezone.utc).isoformat(), "response": result})
                break
        else:
            print("서울시 공원 샘플 조회 실패. TourAPI 자료로 진행합니다.")


def rows(payload, op):
    status, _, records = source.kto_rows(payload, op)
    if status != "ok":
        raise ValueError(f"{op} 원천을 읽을 수 없습니다.")
    return records


def identity(place):
    """같은 구의 동명 시설을 한 번만 쓴다. 이 자료의 본점·지점명은 유지한다."""
    return (place["district"], re.sub(r"[\s()·]", "", place["name_ko"]).casefold())


def baseline():
    return read(catalog.RECOMMENDATION_CATALOG)["places"] + read(TARGET.with_name("077_gwanak_places.json"))["places"]


def source_list():
    """이전 수집 회차의 지문을 확인하고 최신 목록에 같은 ID가 있으면 그쪽을 쓴다."""
    manifest = read(OLD / "manifest.json")
    listed = {}
    for call in manifest["calls"]:
        if call["operation"] == "searchKeyword2":
            path = OLD / (call["label"] + ".json")
            if sha256(path.read_bytes()).hexdigest() != call["sha256"]:
                raise ValueError("기존 원천 지문이 다릅니다.")
            for row in rows(read(path), call["operation"]):
                listed[row["contentid"]] = (row, manifest["retrieved_at"])
    for index in range(len(KEYWORDS)):
        page = read(RAW / f"search-{index:02}.json")
        for row in rows(page["response"], page["operation"]):
            listed[row["contentid"]] = (row, page["checked"])
    return listed


EXCLUDE_TITLES = re.compile(r"폐업|폐관|운영\s*종료|임시\s*휴관|리모델링|공사\s*중|사업\s*종료|초등학교|올리브영|삼성스토어|롯데하이마트|LG전자|다이소|안경|골프프렌드")
TITLE_ACTIVITIES = {
    "독서": r"도서관", "캠핑": r"캠핑장|야영장", "산책": r"둘레길|산책로",
    "자전거": r"자전거도로|자전거공원", "스포츠": r"클라이밍|수영장|스케이트장|자전거도로",
    "음악 감상": r"콘서트홀|음악당", "역사": r"서원\(서울\)|경희궁 (?:숭정전|흥화문)",
    "체험": r"전통공예체험관|문화체험관", "전시": r"전시관|미술관|박물관",
}


def place_from(row, stamp, common=None, intro=None):
    common, intro = common or {}, intro or {}
    p = previous.tag_record(source.kto_place(row, common, intro, {}, stamp), row)
    # 개별 이미지와 이용조건은 같은 응답 행에서 확인한다. 과거 목록의 허가를 새 사진에 적용하지 않는다.
    if p["image_url"] and common:
        image = common if common.get("firstimage") else row
        if image.get("cpyrhtDivCd") != "Type1":
            p.update(image_url=None, image_license=None, image_credit=None)
    tags, reason = set(p["activities"]), [p["activity_basis"]] if p["activity_basis"] else []
    for tag, pattern in TITLE_ACTIVITIES.items():
        if hit := re.search(pattern, p["name_ko"]):
            tags.add(tag)
            reason.append(f"{tag} ← 시설명 {hit[0]}")
    if p["name_ko"].endswith("불빛정원") and "야간" in (p["description"] or ""):
        tags.add("야경")
        reason.append("야경 ← 시설명 불빛정원·공식 설명의 야간 안내")
    if row.get("lclsSystm3") == "FD050100":
        tags.add("카페")
        reason.append("카페 ← TourAPI 카페 분류")
        if not re.search("브런치|식사 메뉴", p["description"] or ""):
            tags.discard("식사")
    # 공연장 부속 박물관은 전시 시설이며 실제 공연 관람 단서를 따로 확인해야 한다.
    if "박물관" in p["name_ko"]:
        tags.discard("공연 관람")
    if common:
        # 둘레길의 '자연을 체험'이나 미술관에 연결된 공원 산책로는 별도 참여 프로그램이 아니다.
        if "둘레길" in p["name_ko"]:
            tags.discard("체험")
        if "도서관" in p["name_ko"]:
            tags.discard("전시")
        if "미술관" in p["name_ko"]:
            tags.discard("산책")
        if p["name_ko"] == "에이비카페":
            tags.discard("체험")  # 휴양지 분위기를 체험한다는 카페 설명
    snippets = (v for entry in reason for v in re.split(r" · |; ", entry))
    p.update(activities=sorted(tags), activity_basis=" · ".join(dict.fromkeys(v for v in snippets if v.split(" ← ")[0] in tags)))
    p["hours"] = p["hours"] or source.text_value(intro.get("opentime") or intro.get("usetimeleports"))
    p["closed"] = p["closed"] or source.text_value(intro.get("restdateshopping") or intro.get("restdateleports"))
    p["reservation"] = p["reservation"] or source.text_value(intro.get("reservation"))
    if not p["reservation"]:
        for phrase in re.split(r"(?<=[다요])\.\s+", p["description"] or ""):
            if re.search(r"예약(?:은|이)\s*필수|사전예약제로\s*운영", phrase) and len(phrase) <= 140:
                p["reservation"] = phrase
                break
    if p["name_ko"] == "국립중앙박물관 어린이박물관":
        p.update(reservation="어린이와 성인 보호자가 함께 입장. 온라인 사전예약·모바일티켓 필요",
                 hours="09:30~17:20, 하루 5회차", cost="무료", cost_verified=True,
                 operator_url="https://www.museum.go.kr/CHILD/contents/C0102000000.do")
    if fee := source.text_value(intro.get("usefeeleports")):
        p.update(cost=fee, cost_verified=True)
    if period := source.text_value(intro.get("openperiod")):
        p["hours"] = " / ".join(filter(None, ["공개 운영기간 " + period, p["hours"]]))
    age = source.text_value(intro.get("expagerange") or intro.get("expagerangeleports"))
    if age:
        p["reservation"] = " / ".join(filter(None, [p["reservation"], "공급자 체험 연령 안내 " + age]))
    return p


def choose():
    """명칭·분류로 확인한 활동이 있는 장소에서, 확보 수가 적은 구·활동부터 순서대로 뽑는다."""
    existing = baseline()
    ids = {p["id"] for p in existing}
    names = {identity(p) for p in existing}
    districts = Counter(p["district"] for p in existing if p["kind"] == "place")
    tags = Counter(t for p in existing for t in p["activities"])
    pool = []
    for row, stamp in source_list().values():
        if row["contenttypeid"] not in {"12", "14", "28", "38", "39"} or EXCLUDE_TITLES.search(row["title"]):
            continue
        p = place_from(row, stamp)
        if (p["id"] not in ids and identity(p) not in names and p["activities"] and p["district"] in catalog.DISTRICTS
                and p["lat"] and p["lon"]):
            pool.append((p, row))
            names.add(identity(p))
    chosen = []
    while pool and len(chosen) < MAX_ADDITIONS:
        pool.sort(key=lambda item: (districts[item[0]["district"]], min(tags[t] for t in item[0]["activities"]), item[0]["id"]))
        p, row = pool.pop(0)
        chosen.append(row)
        districts[p["district"]] += 1
        tags.update(p["activities"])
    for index, (name, district) in enumerate(DISTRICT_SUPPLEMENTS.items()):
        page = read(RAW / f"district-{index:02}.json")
        for row in rows(page["response"], page["operation"]):
            if re.sub(r"\s", "", row["title"]) == name and district in row["addr1"]:
                if "kto:" + row["contentid"] not in ids and row["contentid"] not in {v["contentid"] for v in chosen}:
                    chosen.append(row)
                break
    return chosen


def collect_details():
    """시설별 현재 게시된 설명과 운영 안내만 각 한 번 받는다. 이번 회차 최대 155곳·310회다."""
    for item in choose():
        ident = item["contentid"]
        fetch("common-" + ident, "detailCommon2", contentId=ident)
        fetch("intro-" + ident, "detailIntro2", contentId=ident, contentTypeId=item["contenttypeid"])


def parks():
    path = RAW / "seoul-parks.json"
    if not path.exists():
        return []
    page = read(path)
    places = []
    for row in page["response"]["SearchParkInfoService"]["row"]:
        district = row.get("RGN")
        if district not in catalog.DISTRICTS or not row.get("PARK_ADDR", "").startswith("서울"):
            continue
        activities = ["자연"]
        evidence = ["서울시 공원 등록"]
        for tag, clue in [("산책", "산책"), ("휴식", "휴식"), ("전망", "전망대")]:
            if clue in (row.get("PARK_OTLN", "") + row.get("MAIN_FCLT", "")):
                activities.append(tag)
                evidence.append(f"{tag} ← 서울시 시설 설명 {clue}")
        places.append(dict(id="seoul-park:" + str(row["SN"]), provider_id=str(row["SN"]), kind="place",
                           category="공원", name_ko=row["PARK_NM"], district=district, address=row["PARK_ADDR"],
                           lat=source.coordinate(row.get("YCRD"), 37, 38), lon=source.coordinate(row.get("XCRD"), 126, 128),
                           activities=activities, activity_basis=" · ".join(evidence), outdoor=True,
                           source="서울특별시 서울 열린데이터광장 주요 공원현황", source_url=SEOUL_PARKS,
                           operator_url=source.operator_page(row.get("URL")), retrieved_at=page["checked"]))
    return places


def prepare():
    """양쪽 상세 ID와 장소 데이터 계약을 확인한 뒤에만 079를 교체한다. 빈 운영 정보는 미확인이다."""
    places = []
    for item in choose():
        ident = item["contentid"]
        details = {}
        for label in ("common", "intro"):
            page = read(RAW / f"{label}-{ident}.json")
            records = rows(page["response"], page["operation"])
            if len(records) > 1 or any(r["contentid"] != ident for r in records):
                raise ValueError(f"상세 식별자 불일치 {ident}")
            details[label] = records[0] if records else {}
        if not details["common"] or EXCLUDE_TITLES.search(details["common"].get("title", "")):
            continue
        p = place_from(item, page["checked"], **details)
        if p["name_ko"] == "서대문형무소역사관":
            p.update(activities=["역사", "전시"], activity_basis="역사·전시 ← 공식 역사관 설명 및 전시 시설")
        if p["name_ko"] == "디뮤지엄":
            p.update(activities=["전시"], activity_basis="전시 ← 대림문화재단 디뮤지엄 안내의 전시 공간",
                     operator_url="https://www.daelimmuseum.org/visit")
        # 뚝섬미술관의 마지막 공개 판매는 종료됐다. 운영사 새 전시를 확인할 때까지 보류한다.
        if p["name_ko"] == "뚝섬미술관":
            continue
        # 계절 시설은 특정 연도의 개장·폐장일 미확인 상태로 당일 코스에 넣지 않는다.
        if "수영장(실외)" in p["name_ko"] or p["name_ko"] == "서울광장 스케이트장":
            continue
        if re.search(r"(폐관|폐업|운영\s*종료|잠정\s*폐쇄|임시\s*휴관)\s*(하였|했|중|되었|입니다)", p["description"] or ""):
            continue
        places.append(p)
    names = {identity(p) for p in baseline() + places}
    for p in parks():
        if identity(p) not in names:
            places.append(p)
            names.add(identity(p))
    for p in places:
        catalog.Place.model_validate(p)
    source.write_json(TARGET, {"version":"seoul-expansion-v1","source_runs":[OLD.name, RAW.name],"places":places})
    print(f"공식 장소 {len(places)}곳 저장")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["lists", "details", "prepare"])
    step = parser.parse_args().step
    {"lists": collect_lists, "details": collect_details, "prepare": prepare}[step]()
