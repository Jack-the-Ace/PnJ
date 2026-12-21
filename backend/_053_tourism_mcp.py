"""공식 자료에서 정제한 서울 장소 목록을 읽는 stdio MCP 서버.

09 MCP 연동/수업자료/MCP 연동.pdf 16~19·26쪽의 도구 스키마와 별도 서버,
01 github_mcp_client.py 38~98행에서 확인한 목록·호출 순서를 따른다.
입력은 공개 조회 조건, 출력은 출처가 있는 장소·행사 목록이다.
"""

import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


CATALOG = Path(__file__).resolve().parents[1] / "data/processed/tourism/places.json"
RECOMMENDATION_CATALOG = CATALOG.with_name("recommendations.json")
DISTRICTS = (
    "종로구", "중구", "용산구", "성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구",
    "도봉구", "노원구", "은평구", "서대문구", "마포구", "양천구", "강서구", "구로구",
    "금천구", "영등포구", "동작구", "관악구", "서초구", "강남구", "송파구", "강동구",
)


class OpeningWindow(BaseModel):
    """공식 주간 운영표의 시작 요일·계절·현지시각. 종료가 더 이르면 다음 날 폐장이다."""
    model_config = ConfigDict(extra="forbid", strict=True)
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)
    months: list[Annotated[int, Field(ge=1, le=12)]] = Field(min_length=1, max_length=12)
    open: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    close: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    last_entry: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class Place(BaseModel):
    """[PnJ 적용] 화면과 MCP가 공유하는 자료형. 빈 필드는 조회한 자료에서 확인할 수 없는 값이다."""

    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)
    id: str = Field(min_length=1)
    provider_id: str | None = None
    name_ko: str = Field(min_length=1)
    name_en: str | None = None
    english_provider_id: str | None = None
    district: str | None = None
    venue: str | None = None
    address: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    coordinate_source: str | None = None
    coordinate_source_url: str | None = None
    coordinate_retrieved_at: str | None = None
    kind: Literal["place", "event"]
    category: str | None = None
    activities: list[str] = Field(default_factory=list)
    activity_basis: str | None = None
    description: str | None = None
    indoor: bool | None = None
    outdoor: bool | None = None
    hours: str | None = None
    opening_windows: list[OpeningWindow] = Field(default_factory=list)
    meeting_start: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    last_join: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    closed: str | None = None
    event_start: str | None = None
    event_end: str | None = None
    cost: str | None = None
    cost_verified: bool = False
    duration_minutes: int | None = Field(default=None, gt=0)
    duration_basis: str | None = None
    reservation: str | None = None
    image_url: str | None = None
    image_license: str | None = None
    image_credit: str | None = None
    source: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    operator_url: str | None = None
    retrieved_at: str

    @field_validator("source_url", "image_url", "operator_url", "coordinate_source_url")
    @classmethod
    def public_link(cls, value):
        # 원본을 덮어쓰지 않고 중복된 HTTPS 접두사만 제거한 뒤 같은 검사를 한다.
        if value and value.startswith("https://https://"):
            value = value.removeprefix("https://")
        if value:
            url = urlsplit(value)
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError("공개 HTTPS 링크를 확인해 주세요.")
        return value

    @model_validator(mode="after")
    def check_evidence(self):
        """기간·가격·권리 등의 근거가 사라진 레코드를 정상 자료처럼 전달하지 않는다."""
        if self.coordinate_source or self.coordinate_source_url or self.coordinate_retrieved_at:
            if (self.lat is None or self.lon is None or not self.coordinate_source or not self.coordinate_source_url
                    or not self.coordinate_retrieved_at or datetime.fromisoformat(self.coordinate_retrieved_at).utcoffset() is None):
                raise ValueError("보완한 좌표에는 위·경도, 공급자, 출처 링크와 조회 시각이 필요합니다.")
        if bool(self.meeting_start) != bool(self.last_join) or (self.last_join and self.last_join < self.meeting_start):
            raise ValueError("같은 날의 집결 시작과 마지막 합류 시각이 필요합니다.")
        if datetime.fromisoformat(self.retrieved_at).utcoffset() is None:
            raise ValueError("조회 시각의 시간대가 필요합니다.")
        for day in (self.event_start, self.event_end):
            if day and date.fromisoformat(day).isoformat() != day:
                raise ValueError("행사 날짜 형식을 확인해 주세요.")
        if self.event_start and self.event_end and self.event_start > self.event_end:
            raise ValueError("행사 기간을 확인해 주세요.")
        if (self.cost_verified and not self.cost) or (self.duration_minutes and not self.duration_basis):
            raise ValueError("요금 또는 체류시간 근거가 필요합니다.")
        if self.image_url and not self.image_license:
            raise ValueError("대표 이미지의 이용조건이 필요합니다.")
        return self


class SearchFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    district: str | None = None
    day: str | None = None
    areas: list[str] = Field(default_factory=list, max_length=16)
    terms: list[str] = Field(default_factory=list, max_length=64)
    excluded_terms: list[str] = Field(default_factory=list, max_length=64)
    activities: list[str] = Field(default_factory=list, max_length=32)
    required: list[str] = Field(default_factory=list, max_length=32)
    avoided: list[str] = Field(default_factory=list, max_length=32)
    unknown_query: bool = False

    @model_validator(mode="after")
    def check_filters(self):
        if self.district is not None and self.district not in DISTRICTS:
            raise ValueError("서울 자치구를 확인해 주세요.")
        if self.day is not None and date.fromisoformat(self.day).isoformat() != self.day:
            raise ValueError("날짜는 YYYY-MM-DD 형식입니다.")
        return self


def read_places(path=None, *, include_bulk=True):
    """도구마다 서버가 정한 공개 카탈로그를 읽는다. 호출자는 파일 경로를 지정할 수 없다."""
    path = path or CATALOG
    rows = json.loads(path.read_text(encoding="utf-8"))["places"]
    # [PnJ 적용] 원천 카탈로그와 증보 파일의 순서로 읽어 기존 장소 ID·저장한 계획을 보존한다.
    if path in (CATALOG, RECOMMENDATION_CATALOG):
        original = {row["id"] for row in rows}
        for name in ("077_gwanak_places.json", "079_seoul_places.json", "080_nightlife_places.json",
                     "084_tourism_update.json"):
            supplement = Path(__file__).with_name(name)
            if not supplement.is_file():
                supplement = CATALOG.with_name(name)
            if supplement.is_file():
                data = json.loads(supplement.read_text(encoding="utf-8-sig"))
                extra = data["places"]
                if len({row["id"] for row in extra}) != len(extra):
                    raise ValueError(f"{name}에 중복 관광 ID가 있습니다.")
                rows.extend(row for row in extra if row["id"] not in original)
                original.update(row["id"] for row in extra)
                if name == "084_tourism_update.json":
                    # 086이 공식 도로명 번지와 이름을 대조한 기존 시설이다. 원래 ID·운영 조건은 유지한다.
                    updates = data.get("coordinate_updates", {})
                    for row in rows:
                        fix = updates.get(row["id"])
                        if (fix and row.get("lat") is None and row.get("lon") is None
                                and (row["name_ko"], row["address"]) == (fix["name_ko"], fix["address"])):
                            for key in ("lat", "lon", "coordinate_source", "coordinate_source_url", "coordinate_retrieved_at"):
                                row[key] = fix[key]
        # 089가 별도로 검증한 상세만 추천한다. 수천 건의 기본 목록은 이 MCP 응답에 섞지 않는다.
        bulk = RECOMMENDATION_CATALOG.with_name("bulk-recommendations.json")
        if include_bulk and bulk.is_file():
            supplement = json.loads(bulk.read_text(encoding="utf-8"))
            extra = supplement["places"]
            if len({r["id"] for r in extra}) != len(extra):
                raise ValueError("상세 보강 자료에 중복 ID가 있습니다.")
            links = supplement.get("language_links", {})
            for row in rows:
                matched = links.get(row["id"])
                if matched and not row.get("name_en") and row["name_ko"] == matched["name_ko"]:
                    row.update(name_en=matched["name_en"], english_provider_id=matched["english_provider_id"])
            rows.extend(r for r in extra if r["id"] not in original)
    places = [Place.model_validate(row) for row in rows]
    if len({p.id for p in places}) != len(places):
        raise ValueError("중복 관광 ID가 있습니다.")
    return places


def supports(place, label):
    """조건이 사실이면 True, 반대가 명시되면 False, 자료로 증명할 수 없으면 None이다."""
    if label == "실내":
        return place.indoor
    if label == "야외":
        return place.outdoor
    district = next((d for d in DISTRICTS if label in {d, d[:-1]}), None)
    if district and place.district:
        return place.district == district
    if label in place.activities:
        return True
    if place.cost_verified and place.cost:
        # 좌석별 가격·할인·특별전 예외가 붙으면 한 금액으로 비교할 수 없다.
        fee = place.cost.replace(",", "").strip()
        amount = 0 if fee in {"무료", "0원", "무료입장"} else None
        if re.fullmatch(r"\d+\s*원", fee):
            amount = int(fee.removesuffix("원").strip())
        if label == "무료":
            return amount == 0 if amount is not None else (False if fee == "유료" else None)
        limit = re.fullmatch(r"(\d+)원 (이하|미만|이상|초과)", label)
        if amount is not None and limit:
            bound = int(limit[1])
            return {"이하": amount <= bound, "미만": amount < bound,
                    "이상": amount >= bound, "초과": amount > bound}[limit[2]]
    return None


def matches(place, filters, kind):
    """같은 함수를 서버와 그래프 양쪽에서 사용해 필수·회피·기간 조건을 확인한다."""
    if filters.unknown_query or place.kind != kind:
        return False
    if filters.district and place.district != filters.district:
        return False
    if kind == "event" and filters.day:
        if not (place.event_start and place.event_end and place.event_start <= filters.day <= place.event_end):
            return False
    text = " ".join(v for v in (place.name_ko, place.name_en, place.category, place.description) if v).casefold()
    address = " ".join(v for v in (place.name_ko, place.address, place.district, place.venue) if v)
    if any(area not in address for area in filters.areas):
        return False
    if any(term.casefold() not in text for term in filters.terms):
        return False
    if any(term.casefold() in text for term in filters.excluded_terms):
        return False
    if any(supports(place, label) is not True for label in filters.activities + filters.required):
        return False
    return all(supports(place, label) is False for label in filters.avoided)


def search(filters, kind):
    regional = [p for p in read_places() if p.kind == kind and (not filters.district or p.district == filters.district)]
    rows = [p.model_dump() for p in regional if matches(p, filters, kind)]
    return {"places": rows[:3], "total": len(rows), "region_count": len(regional)}


class CandidateFilter(BaseModel):
    """[PnJ 적용] 개인 성향과 감정 원문을 서버에 보내지 않고 공개 조회 조건만 받는다."""

    model_config = ConfigDict(extra="forbid", strict=True)
    district: str | None = None
    kind: Literal["place", "event"] | None = None
    tags: list[str] = Field(default_factory=list, max_length=64)
    # 232·238의 방문 순서 검색만 업종·메뉴·객실 근거를 보강한다. 일반 추천의 모집단은 유지한다.
    route: bool = False
    # 날짜별 편성에만 검증된 주변 식사·숙박을 추가한다. 조건이나 회원 정보는 MCP로 보내지 않는다.
    daily: bool = False

    @field_validator("district")
    @classmethod
    def valid_region(cls, value):
        if value is not None and value not in DISTRICTS:
            raise ValueError("서울 자치구를 확인해 주세요.")
        return value


def in_pool(place, filters):
    """날짜·개별 필수 조건은 다음 노드에서 확인하고, 여기서는 조회 범위만 좁힌다."""
    return ((not filters.kind or place.kind == filters.kind)
            and (not filters.district or place.district == filters.district)
            and (not filters.tags or bool(set(place.activities).intersection(filters.tags))))


class NeighborhoodFilter(BaseModel):
    """[PnJ 적용] 최대 세 핵심 ID와 출발·예약 장소 ID만 stdio에 전달한다."""
    model_config = ConfigDict(extra="forbid", strict=True)
    anchor_ids: list[str] = Field(min_length=1, max_length=3)
    origin_id: str | None = None
    fixed_place_id: str | None = None


def course_facts():
    """066은 검토한 공개 운영·이동 자료다. 컨테이너에서는 같은 파일을 데이터 볼륨에서 읽는다."""
    path = Path(__file__).with_name("066_course_facts.json")
    if not path.exists():
        path = CATALOG.with_name("course_facts.json")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def separation_km(a, b):
    """[추가 개념] 구면 코사인 거리로 주변 검색 반경만 정한다. 통행 경로나 시간으로 환산하지 않는다."""
    if None in (a.lat, a.lon, b.lat, b.lon):
        return math.inf
    lat_a, lat_b = math.radians(a.lat), math.radians(b.lat)
    cosine = math.sin(lat_a)*math.sin(lat_b) + math.cos(lat_a)*math.cos(lat_b)*math.cos(math.radians(a.lon-b.lon))
    return 6371 * math.acos(min(1, max(-1, cosine)))


def neighborhoods(filters):
    """공개 카탈로그로 핵심 장소별 반경 1.2 km 이내 후보와 검토된 동일 권역의 자료를 한 번에 읽는다."""
    records = {p.id: p for p in read_places(RECOMMENDATION_CATALOG)}
    facts = course_facts()
    result = {}
    for ident in filters.anchor_ids:
        anchor = records[ident]
        same_zone = {p for ids in facts["zones"].values() if ident in ids for p in ids}
        nearby = [p for p in records.values() if p.id != ident and
                  (p.id in same_zone or separation_km(anchor, p) <= 1.2)]
        nearby.sort(key=lambda p: (p.id not in same_zone, separation_km(anchor, p), p.id))
        ids = {ident, filters.origin_id, *(p.id for p in nearby)}
        subset = {"places": {k: v for k, v in facts["places"].items() if k in ids},
                  "legs": [leg for leg in facts["legs"] if leg["from_id"] in ids and leg["to_id"] in ids]}
        if filters.origin_id in records:
            subset["origin_place"] = records[filters.origin_id].model_dump()
        result[ident] = {"places": [p.model_dump() for p in nearby], "facts": subset}
    return {"by_anchor": result}


class RoomEvidence(BaseModel):
    """숙소 공용시설과 구분하는 객실 단위의 공개 근거. 공실·예약 보장을 뜻하지 않는다."""
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    room: str = Field(min_length=1, max_length=100)
    attribute: str = Field(min_length=1, max_length=50)
    source: str = Field(pattern=r"^https?://[^/\s]+\.[^/\s]+(?:/[^\s]*)?$")
    checked_on: str

    @field_validator("checked_on")
    @classmethod
    def valid_day(cls, value):
        date.fromisoformat(value)
        return value


class Hotel(Place):
    """169의 공개 시설 정보. 체크인 범위와 개별 조건의 설명은 시각이나 보장 여부로 바꾸지 않는다."""
    check_in: str | None = None
    check_out: str | None = None
    ott: str | None = None
    account: str | None = None
    delivery: str | None = None
    dining: str | None = None
    aliases: list[str] = Field(default_factory=list)
    facilities: list[str] = Field(default_factory=list)
    room_evidence: list[RoomEvidence] = Field(default_factory=list)


def read_hotels():
    rows = json.loads(Path(__file__).with_name("169_seoul_hotels.json").read_text(encoding="utf-8"))["places"]
    items = [Hotel.model_validate(row) for row in rows]
    if (len({h.id for h in items}) != len(items)
            or any(h.district not in DISTRICTS or h.category != "호텔" or not h.id.startswith("stay:") for h in items)):
        raise ValueError("숙박시설 유형과 소재지를 확인해 주세요.")
    return items


def route_places(*, daily=False):
    """공개 조건만 받는 기존 도구 안에서 방문지와 숙소를 합치고 ID·유형·출처를 다시 검증한다."""
    if __package__:
        from . import _237_route_places as route
    else:
        # 054의 stdio는 이 파일을 패키지 밖에서 직접 실행한다.
        import _237_route_places as route
    rows = read_places(RECOMMENDATION_CATALOG)
    records = route.enrich([p.model_dump() for p in rows + read_hotels()])
    if daily:
        records = route.daily_places(records)
    places = [Place.model_validate(record) for record in records]
    if len({p.id for p in places}) != len(places):
        raise ValueError("보강 장소 ID가 중복됩니다.")
    return places


def build_server():
    """[수업 기반] MCP 연동.pdf 26쪽. stdio 호출로만 구동하며 쓰기 도구를 등록하지 않는다."""
    from fastmcp import FastMCP

    server = FastMCP("PnJ 서울 관광 자료", mask_error_details=True)
    annotations = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}

    @server.tool(annotations=annotations)
    def search_places(filters: SearchFilter) -> dict:
        """확보한 서울 관광 장소를 자치구·활동·필수 조건에 맞춰 최대 세 곳 조회한다."""
        return search(filters, "place")

    @server.tool(annotations=annotations)
    def search_events(filters: SearchFilter) -> dict:
        """확보한 서울 행사를 자치구와 해당 날짜를 포함하는 공식 행사 기간으로 조회한다."""
        return search(filters, "event")

    @server.tool(annotations=annotations)
    def recommendation_candidates(filters: CandidateFilter) -> dict:
        """추천용 서울 자료에서 해당 지역·종류·활동의 후보 전체를 읽는다. 개인별 점수는 계산하지 않는다."""
        candidates = (route_places(daily=filters.daily) if filters.route or filters.daily
                      else read_places(RECOMMENDATION_CATALOG))
        rows = [p.model_dump() for p in candidates if in_pool(p, filters)]
        return {"places": rows, "total": len(rows)}

    @server.tool(annotations=annotations)
    def course_neighborhoods(filters: NeighborhoodFilter) -> dict:
        """선택할 핵심 장소의 주변 공개 장소와 출처가 있는 운영·요금·이동 기록을 조회한다."""
        return neighborhoods(filters)

    @server.tool(annotations=annotations)
    def seoul_hotels() -> dict:
        """숙소 중심 여행 전용 공개 호텔 목록. 날짜별 재고와 예약 정보는 포함하지 않는다."""
        return {"places": [p.model_dump() for p in read_hotels()]}

    return server


if __name__ == "__main__":
    build_server().run(transport="stdio", show_banner=False)
