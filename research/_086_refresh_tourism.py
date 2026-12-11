"""서울 행사·장소 원천을 소량 조회하고 084의 공개 후보를 갱신한다.

[수업 기반] 01_Python/02_module.py 19~23행 HTTP 응답 검사. 052의 크기 제한,
리다이렉트 차단, 공급자별 상태 코드 판정과 공식 필드 변환을 재사용한다.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
import re
from urllib.parse import quote, urlencode

from backend import _052_tourism_data as source
from backend import _053_tourism_mcp as catalog


KST = timezone(timedelta(hours=9))
RAW = source.ROOT / "data/external/tourism/phase10-refresh"
TARGET = source.ROOT / "backend/084_tourism_update.json"
EVENT_IDS = ("674004", "2640874", "1095732", "4181939", "3473295", "4101384")
# 담당자가 이번 표본의 상세·프로그램 설명에서 실제 확인한 문구다. 갱신 때 근거가 바뀌면 해당 활동은 보류한다.
PROGRAMS = {
    "674004": {"전망": "일출 감상", "공연 관람": "합창단 축하공연"},
    "2640874": {"야경": "미디어파사드", "야간 활동": "겨울 밤"},
    "1095732": {"전시": "빛 조형물 전시", "야경": "야간 빛 축제", "야간 활동": "야간 빛 축제", "체험": "체험 프로그램"},
    "4181939": {"공연 관람": "정기공연", "전통문화": "전통춤"},
    "3473295": {"역사": "역사와 의미", "체험": "해설사와 함께"},
    "4101384": {"전시": "사진 거장 17인의 명작 80여 점"},
}
MUSIC_IDS = {"seoul-guide:music-library": "3428325", "seoul-guide:vinyl-plastic": "2711768"}


def capture(directory, label, url, operation):
    """회차별 원천 응답을 재사용해 중복 호출을 줄인다. 인증정보가 있는 URL은 기록하지 않는다."""
    path = directory / (label + ".json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["rows"]
    payload, status = source.download(url)
    if status != "ok":
        raise RuntimeError(f"{label}: {status}")
    if operation == "culturalEventInfo":
        code, rows = source.seoul_rows(payload)
        if code != "INFO-000":
            raise RuntimeError(f"{label}: {code}")
    else:
        status, code, rows = source.kto_rows(payload, operation)
        if status != "ok":
            raise RuntimeError(f"{label}: {status}")
    source.write_json(path, {"operation": operation, "code": code, "retrieved_at": datetime.now(KST).isoformat(),
                             "rows": rows})
    print(f"{label} {code} · {len(rows)}건", flush=True)
    return rows


def collect(day):
    """서울에서 시작하는 행사와 기존 청음 시설의 공공 좌표를 공식 공급자에만 요청한다."""
    directory = RAW / day.isoformat()
    key = source.configured_key()
    if not key:
        raise ValueError("KOREA_TOUR_KEY 미설정")

    def tour(label, operation, **conditions):
        params = {"MobileOS": "ETC", "MobileApp": "PnJ", "_type": "json", "pageNo": 1,
                  "numOfRows": 1, "serviceKey": key, **conditions}
        return capture(directory, label, "https://apis.data.go.kr/B551011/KorService2/" +
                       operation + "?" + urlencode(params), operation)

    events = tour("events", "searchFestival2", lDongRegnCd="11", eventStartDate=day.strftime("%Y%m%d"),
                  eventEndDate=(day + timedelta(days=60)).strftime("%Y%m%d"), numOfRows=25)
    tour("music", "searchKeyword2", lDongRegnCd="11", keyword="현대카드", numOfRows=20)
    # 서울시 공식 안내는 HTTP다. 공용 표본만 요청하며 개인 키는 이 주소로 보내지 않는다.
    for label, genre in (("seoul", ""), ("seoul-traditional", "국악"), ("seoul-theatre", "연극")):
        url = "http://openapi.seoul.go.kr:8088/sample/json/culturalEventInfo/1/5/" + quote(genre, safe="")
        capture(directory, label, url, "culturalEventInfo")
    listed = {str(row["contentid"]) for row in events}
    for ident in EVENT_IDS:
        if ident in listed:
            tour(f"common-{ident}", "detailCommon2", contentId=ident)
            tour(f"intro-{ident}", "detailIntro2", contentId=ident, contentTypeId="15")


def to_event(row, common, intro, stamp):
    """운영 날짜·장소·요금은 공급자 필드로 채우고 관람·참여는 확인한 프로그램에서만 파생한다."""
    place = source.kto_place(row, common, intro, {}, stamp)
    ident = str(row["contentid"])
    evidence = " ".join(filter(None, [place["description"], source.text_value(intro.get("program"))]))
    matched = {tag: phrase for tag, phrase in PROGRAMS[ident].items() if phrase in evidence}
    place.update(activities=list(matched), activity_basis=" · ".join(f"{tag} ← {phrase}" for tag, phrase in matched.items()),
                 venue=source.text_value(intro.get("eventplace")))
    place["reservation"] = " · ".join(filter(None, [source.text_value(intro.get("agelimit")),
                                                    source.text_value(intro.get("bookingplace"))])) or None
    if ident == "3473295":
        if "매주 월요일" in evidence:
            place["closed"] = "매주 월요일, 신정·설·추석 당일 휴무" if "신정, 설, 추석 당일" in evidence else "매주 월요일"
        if "정규 코스 60분" in evidence:
            place.update(duration_minutes=60, duration_basis="TourAPI 행사 프로그램의 정규 코스 60분")
    return place


def to_city_event(row, stamp):
    place = source.seoul_event(row, stamp)
    category = place["category"]
    # 연극교실처럼 수강생 모집과 발표 공연 구분이 필요한 이름은 자동 편입하지 않는다.
    if "교실" in place["name_ko"] or re.search("모집|취소|온라인|비대면", place["name_ko"]):
        return None
    if category in {"연극", "국악", "클래식", "콘서트", "무용"}:
        tags = ["공연 관람"]
        if category in {"국악", "클래식", "콘서트"}:
            tags.append("음악 감상")
        place.update(activities=tags, activity_basis=" · ".join(f"{tag} ← 서울문화포털 행사 분류 {category}" for tag in tags))
    place["reservation"] = source.text_value(row.get("USE_TRGT"))
    return place


def coordinate_updates(records, source_rows, stamp):
    """다른 공급자의 ID에 연결할 때 운영 중인 자료의 시설명·자치구·도로명 번지를 정확히 대조한다."""
    by_provider = {str(row["contentid"]): row for row in source_rows}
    result = {}
    for ident, provider_id in MUSIC_IDS.items():
        current, row = records[ident], by_provider.get(provider_id)
        if not row:
            continue
        address = re.sub(r"\s*\([^()]*\)\s*$", "", row.get("addr1", "")).strip()
        if row.get("title", "").strip() != current["name_ko"] or address != current["address"]:
            continue
        lat = source.coordinate(row.get("mapy"), 37, 38)
        lon = source.coordinate(row.get("mapx"), 126, 128)
        if lat is not None and lon is not None:
            result[ident] = {"name_ko": current["name_ko"], "address": address, "lat": lat, "lon": lon,
                             "coordinate_source": "한국관광공사 TourAPI · " + provider_id,
                             "coordinate_source_url": source.KTO_SOURCE, "coordinate_retrieved_at": stamp}
    return result


def prepare(day):
    """저장한 공개 원천을 오프라인에서 정제하고 유효한 회차만 추가한다. 기존 여행 ID를 보존한다."""
    directory = RAW / day.isoformat()
    def read(label):
        return json.loads((directory / (label + ".json")).read_text(encoding="utf-8"))

    def first(label):
        rows = read(label)["rows"]
        return rows[0] if len(rows) == 1 else {}

    preserved = json.loads(TARGET.read_text(encoding="utf-8-sig"))
    merged = {p["id"]: p for p in preserved["places"]}
    existing = {p.id: p.model_dump() for p in catalog.read_places(catalog.RECOMMENDATION_CATALOG) if p.id not in merged}
    def identity(p):
        return p["district"], re.sub(r"\s+", "", p["name_ko"]).casefold(), p.get("event_start"), p.get("event_end")

    known = {identity(p): p["id"] for p in [*existing.values(), *merged.values()]}
    listings = read("events")
    candidates = []
    for row in listings["rows"]:
        ident = str(row["contentid"])
        if ident in EVENT_IDS:
            candidates.append(to_event(row, first("common-" + ident), first("intro-" + ident),
                                       read("intro-" + ident)["retrieved_at"]))
    for label in ("seoul", "seoul-traditional", "seoul-theatre"):
        data = read(label)
        candidates.extend(to_city_event(row, data["retrieved_at"]) for row in data["rows"])
    for place in candidates:
        if not place or place["id"] in existing or not place["activities"] or not place["venue"]:
            continue
        if (place["district"] not in catalog.DISTRICTS or not place["event_start"] or not place["event_end"]
                or place["event_end"] < day.isoformat() or re.search(r"취소|운영\s*종료", place["name_ko"])):
            continue
        signature = identity(place)
        if known.get(signature, place["id"]) != place["id"]:
            continue
        catalog.Place.model_validate(place)
        merged[place["id"]] = place
        known[signature] = place["id"]
    music = read("music")
    updates = {**preserved.get("coordinate_updates", {}), **coordinate_updates(existing, music["rows"], music["retrieved_at"])}
    source.write_json(TARGET, {"description": preserved["description"], "places": list(merged.values()),
                               "coordinate_updates": updates})
    print(f"084 행사 {len(merged)}건, 기존 시설 좌표 보완 {len(updates)}곳")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["collect", "prepare"])
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(KST).date())
    args = parser.parse_args()
    if args.command == "collect":
        collect(args.as_of)
    else:
        prepare(args.as_of)
