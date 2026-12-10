"""한국관광공사 서울 검색·상세와 확인한 시설 안내에서 추천 전용 표본을 만든다.

[수업 기반] 01_Python/02_module.py 19~23행의 HTTP 요청과 응답 검사,
03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 21~22셀의 결측치 확인.
[PnJ 적용] 052의 인증·정제 함수를 사용한다. 입력은 서울 자료, 출력은 원천 회차와 추천용 JSON이다.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from urllib.parse import urlencode

from backend import _052_tourism_data as source
from backend._053_tourism_mcp import Place


RAW_ROOT = source.ROOT / "data/external/tourism"
PROCESSED = source.ROOT / "data/processed/tourism"
# 기존 Project·Project2의 공원·시장·궁궐·한류·활동 구성을 검색어 선정에 활용한다.
# 지도 좌표, 예상 체류시간, 과거 개관 정보는 해당 프로젝트에서 복사하지 않는다.
# keyword, 공식 콘텐츠 유형, 이번 표본의 최대 채택 수. 검색어는 활동의 증거로 쓰지 않는다.
GROUPS = (
    ("공원", "12", 5), ("수목원", "12", 2), ("한강공원", "12", 4),
    ("시장", "38", 5), ("카페", "39", 5), ("한정식", "39", 3),
    ("궁", "12", 4), ("한옥", "12", 4), ("박물관", "14", 4),
    ("미술관", "14", 4), ("전망대", "12", 3), ("쇼핑", "38", 3),
    ("공방", "12", 3), ("문화체험", "12", 2), ("극장", "14", 2),
    ("하이커 그라운드", "12", 1),
)
MAX_CALLS = 92


def collect():
    """같은 검색을 반복하지 않고 한 회차의 소량 원천을 남긴다. 실패가 있으면 정제본은 건드리지 않는다."""
    key = source.configured_key()
    if not key:
        raise ValueError("한국관광공사 인증키가 필요합니다.")
    now = datetime.now(timezone.utc)
    run = "recommend-" + now.strftime("%Y%m%dT%H%M%S%fZ")
    raw = RAW_ROOT / run
    raw.mkdir(parents=True, exist_ok=False)
    manifest = {"retrieved_at": now.isoformat(timespec="seconds"), "calls": [], "sample": []}

    def fetch(label, operation, **filters):
        if len(manifest["calls"]) >= MAX_CALLS:
            raise RuntimeError("한 회차 호출 상한에 도달했습니다.")
        params = dict(MobileOS="ETC", MobileApp="PnJ", _type="json", numOfRows=1, pageNo=1)
        params.update(filters)
        response, status = source.download(
            "https://apis.data.go.kr/B551011/KorService2/" + operation + "?"
            + urlencode({**params, "serviceKey": key}))
        rows = []
        if status == "ok":
            status, _, rows = source.kto_rows(response, operation)
        call = dict(label=label, operation=operation, filters=filters, status=status, rows=len(rows))
        if status == "ok":
            target = raw / (label + ".json")
            source.write_json(target, response)
            call["sha256"] = sha256(target.read_bytes()).hexdigest()
        manifest["calls"].append(call)
        source.write_json(raw / "manifest.json", manifest)
        if status != "ok":
            raise RuntimeError(f"{label} 조회 중단 ({status}). 원천 기록 {run}")
        return rows

    used = set()
    baseline = json.loads((PROCESSED / "places.json").read_text(encoding="utf-8"))
    baseline_ids = {p["id"] for p in baseline["places"]}
    for index, (word, content_type, take) in enumerate(GROUPS):
        label = f"list-{index:02d}"
        rows = fetch(label, "searchKeyword2", keyword=word, lDongRegnCd="11",
                     contentTypeId=content_type, numOfRows=18)
        # 검색 순위에 주변 시설도 섞인다. 유형·주소와 제목 중심으로 표본을 고른다.
        rows.sort(key=lambda r: (word.replace(" ", "") not in r["title"].replace(" ", ""),
                                 len(r["title"]), r["contentid"]))
        picked = 0
        for row in rows:
            ident = row["contentid"]
            if ident in used or ("kto:" + ident) in baseline_ids:
                continue
            if row["contenttypeid"] != content_type or not row.get("addr1", "").startswith("서울"):
                continue
            if word in ("궁", "한옥") and not re.search(
                    r"(?:덕수궁|창덕궁|창경궁|경희궁|운현궁|한옥)", row["title"]):
                continue
            if word in ("공원", "수목원", "한강공원", "시장", "박물관", "미술관", "전망대", "공방", "극장"):
                if word not in row["title"]:
                    continue
            manifest["sample"].append(dict(label=label, id=ident, ctype=content_type, group=index))
            used.add(ident)
            picked += 1
            if picked == take:
                break
    # 분야별로 최소 한 곳부터 상세 수집을 배정한다. 2차 상세(소개)는 전체 호출 한도 안에서 배분한다.
    seen_per_group = Counter()
    ordered = []
    for entry in manifest["sample"]:
        k = entry["group"]
        ordered.append((seen_per_group[k], k, entry))
        seen_per_group[k] += 1
    ordered.sort(key=lambda item: item[:2])
    for _, _, entry in ordered:
        fetch("common-" + entry["id"], "detailCommon2", contentId=entry["id"])
    for _, _, entry in ordered[:max(0, MAX_CALLS - len(manifest["calls"]))]:
        fetch("intro-" + entry["id"], "detailIntro2", contentId=entry["id"], contentTypeId=entry["ctype"])
    manifest["complete"] = True
    source.write_json(raw / "manifest.json", manifest)
    return run


# 공식 안내의 사실을 직접 확인한 자료. 사진·기사 본문을 가져오지 않고 출처 링크와 사실을 요약한다.
# retrieved_at은 원천을 읽은 시각이다. API 회차를 재실행해도 이 사실의 확인일은 자동으로 바뀌지 않는다.
EDITORIAL_AS_OF = "2026-12-10T09:26:00+09:00"
EDITORIAL = (
    dict(id="visitseoul:KOP034360", provider_id="KOP034360", name_ko="원밀리언 댄스 스튜디오",
         name_en="1MILLION Dance Studio", category="댄스 스튜디오", district="성동구",
         address="서울 성동구 뚝섬로13길 33", source="서울 공식 관광정보 Visit Seoul",
         source_url="https://korean.visitseoul.net/entertainment/원밀리언-댄스-스튜디오/KOP034360",
         operator_url="https://www.1milliondance.com/", activities=["춤", "체험", "사교", "음주 없는 활동"],
         activity_basis="수강생이 직접 춤을 배우는 그룹 또는 개인 레슨. 음주 없는 활동은 댄스 수업 선택을 뜻한다.",
         description="성수동 댄스 스튜디오에서 그룹 또는 개인 수업으로 안무를 배운다.",
         indoor=True, hours="15:00~22:00", cost="1회 수강권 30,000원 (다회권 별도)", cost_verified=True,
         reservation="운영사 홈페이지 또는 앱에서 수업 일정·잔여석 확인 후 예약"),
    dict(id="visitseoul:KOP9i4l1b", provider_id="KOP9i4l1b", name_ko="아나 댄스 홍대 K-pop 클래스",
         name_en="ANA DANCE", category="댄스 스튜디오", district="마포구",
         address="서울 마포구 와우산로29길 39 지하 1층", source="서울 공식 관광정보 Visit Seoul",
         source_url="https://korean.visitseoul.net/area/ANA-DANCE/KOP9i4l1b",
         operator_url="https://anadanceclass.com/", activities=["춤", "체험", "사교", "K-POP", "음주 없는 활동"],
         activity_basis="그룹 수업은 최대 8명. 준비운동과 안무 연습 뒤 춤 영상을 촬영하는 구성으로 참여한다.",
         description="외국인 여행객 대상 영어 수업이다. 그룹 또는 단독 예약으로 K-pop 안무를 배우고 촬영한다.",
         indoor=True, hours="월~토요일 11시·13시·15시 시작", closed="일요일",
         cost="그룹 수업 1인 62,500원, 단독 예약 1팀 250,000원", cost_verified=True,
         duration_minutes=90, duration_basis="공식 안내에 수업 1회 90분으로 명시",
         reservation="외국인 여행객 대상 영어 수업. 온라인 예약제이며 이용 자격·잔여석 확인"),
    dict(id="seoul-media:2014985", provider_id="2014985", name_ko="대현산 숲속 책 쉼터",
         category="독서 쉼터", district="성동구", address="서울 성동구 독서당로63길 60",
         source="서울특별시 내 손안에 서울", source_url="https://mediahub.seoul.go.kr/archives/2014985",
         activities=["독서", "휴식", "열람 좌석"], activity_basis="건물 안 열람 공간에 앉아서 독서·사색을 할 수 있다.",
         description="숲을 바라보는 실내 열람 공간에서 앉아서 책을 읽으며 쉴 수 있다.",
         indoor=True, hours="화~일요일 10:00~20:00", closed="월요일"),
    dict(id="visitseoul:KOP016320", provider_id="KOP016320", name_ko="낙산공원",
         category="공원", district="종로구", address="서울 종로구 낙산길 41", outdoor=True,
         source="서울 공식 관광정보 Visit Seoul", source_url="https://korean.visitseoul.net/attractions1/낙산공원-야경/KOP016320",
         activities=["산책", "자연", "야경", "역사"], activity_basis="한양도성 성곽 산책길에서 도심의 야경을 보는 공원이다.",
         description="저녁에는 성곽을 따라 걸으며 야경을 볼 수 있다. 오르막 구간이 있다.",
         hours="24시간", closed="연중무휴", cost="무료", cost_verified=True),
    dict(id="kto-guide:8b6e4076", provider_id="8b6e4076-7cd6-4071-a992-443e972ae67e",
         name_ko="하이커 그라운드", name_en="HiKR Ground", category="문화시설", district="중구",
         address="서울 중구 청계천로 40", indoor=True, source="한국관광공사 열린관광 · 서울특별시 내 손안에 서울",
         source_url="https://access.visitkorea.or.kr/ms/detail.do?cotId=8b6e4076-7cd6-4071-a992-443e972ae67e",
         operator_url="https://hikr.visitkorea.or.kr/",
         supporting_sources=["https://mediahub.seoul.go.kr/archives/2017923"],
         activities=["춤", "K-POP", "체험", "전시", "휴식", "음주 없는 활동"],
         activity_basis="한국관광공사의 K-pop 뮤직비디오 제작 체험. 서울시 현장 취재에서 세트장 댄스 촬영과 5층 라운지 휴식을 확인했다.",
         description="2층 세트장에서 춤을 촬영하거나 5층 라운지를 이용할 수 있다. 주 출입구까지 턱 없는 접근로와 엘리베이터가 있다.",
         hours="2~4층 전시·체험 화~일 10:00~20:00, 입장 마감 20분 전", closed="체험 전시관 월요일 휴무",
         cost="무료 (유료 프로그램은 별도 공지)", cost_verified=True),
)


def tag_record(place, item):
    """명칭·시설 분류나 설명에서 확인한 단서에만 태그를 붙인다. 감정과 활동 가능성을 분리한다."""
    labels = dict.fromkeys(place["activities"], place["activity_basis"])
    title = place["name_ko"]
    description = place.get("description") or ""
    category = place.get("category")
    patterns = (
        ("자연", r"공원|수목원|식물원|서울숲", title if category == "관광지" else ""),
        ("산책", r"산책로|산책길|산책을|산책하기|걷기 좋은", description),
        ("휴식", r"휴식처|휴식 공간|휴식공간|휴식과 사색|쉼터|쉴 수 있는|휴식을 취할 수", description),
        ("카페", r"카페|커피전문점|커피숍|찻집", title + " " + description if category == "음식점" else ""),
        ("시장", r"시장", title if category == "쇼핑" else ""),
        ("역사", r"덕수궁|창덕궁|창경궁|경희궁|운현궁|경복궁|역사박물관", title),
        ("전통문화", r"한옥마을|한옥거리|고궁|한옥체험|전통공예|전통문화행사", title),
        ("야경", r"야경을|야경이|야경 명소|야경 명물", description),
        ("체험", r"체험 프로그램|체험프로그램|체험할 수|만들기 체험|원데이\s*클래스|클라이밍 일일체험|가드닝 프로그램",
         description),
        ("공연 관람", r"극장|콘서트|국악공연|독주회|음악회", title),
        ("K-POP", r"K-POP", description),
        ("전시", r"화랑", title if category == "문화시설" else ""),
        ("전망", r"전망대", title if category == "관광지" else ""),
    )
    for tag, pattern, text in patterns:
        hit = re.search(pattern, text)
        if hit:
            labels[tag] = f"{tag} ← {hit.group()}"
    if place["kind"] == "event" and category in {"무용", "콘서트", "클래식"}:
        labels["공연 관람"] = f"공연 관람 ← 서울문화포털 행사 분류 {category}"
    if place["kind"] == "event" and category == "교육/체험":
        labels["체험"] = "체험 ← 서울문화포털 행사 분류 교육/체험"
    if place["kind"] == "event" and "버스킹 공연" in description:
        labels["공연 관람"] = "공연 관람 ← 행사 프로그램에 명시된 버스킹 공연"
    if category == "관광지" and re.search("조선시대|조선 시대", description) and "역사" in labels:
        labels["전통문화"] = "전통문화 ← 조선 궁궐·유적 안내"
    if category == "문화시설" and re.search(r"전시실|전시관 내부|상설전시관", description):
        place["indoor"] = True
    if category == "관광지" and "자연" in labels and ("공원" in title or "야외" in description):
        place["outdoor"] = True
    # 식음료 구분은 카페의 식사 보장과 다르다.
    if item.get("cat3") == "A05020900":
        labels["카페"] = "카페 ← TourAPI 분류 카페/전통찻집"
    if "카페" in labels and not re.search(r"식사 메뉴|브런치|식사류|한 끼 식사", description):
        labels.pop("식사", None)
    if place["id"] == "kto:126508":
        labels["역사"] = "역사 ← 경복궁의 궁궐 안내"
    # 7차 목록에서 상세 설명이 빠졌던 두 레코드는 동일 장소·행사의 공식 상세에서 활동만 보강했다.
    if place["id"] == "kto:129854":
        labels["전시"] = "전시 ← 평창동 가나아트센터 공식 관광안내에 명시된 전시 공간"
        place["operator_url"] = "https://korean.visitseoul.net/attractions/가나아트센터/KOP002082"
    if place["id"] == "kto:2598331":
        labels["공연 관람"] = "공연 관람 ← 서울문화포털의 서울광장 무대 공연 안내. 개별 공연일은 별도 확인"
        place["operator_url"] = "https://culture.seoul.go.kr/culture/culture/cultureEvent/view.do?cultcode=157652&menuNo=200110"
    place["activities"] = list(labels)
    place["activity_basis"] = " · ".join(dict.fromkeys(v for v in labels.values() if v)) or None
    return place


def prepare(run):
    """고정 회차와 7차 카탈로그를 합친다. 결측은 그대로 두고 추천 파일만 원자적으로 교체한다."""
    if not re.fullmatch(r"recommend-\d{8}T\d{12}Z", run):
        raise ValueError("8차 원천 수집 회차 이름을 확인하세요.")
    raw = RAW_ROOT / run
    manifest = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    if not manifest.get("complete"):
        raise ValueError("수집이 완료된 회차가 필요합니다.")
    records = {}
    for call in manifest["calls"]:
        path = raw / (call["label"] + ".json")
        if sha256(path.read_bytes()).hexdigest() != call["sha256"]:
            raise ValueError("저장한 원천의 지문과 수집 기록이 다릅니다.")
        status, _, records[call["label"]] = source.kto_rows(json.loads(path.read_text(encoding="utf-8")), call["operation"])
        if status != "ok" or len(records[call["label"]]) != call["rows"]:
            raise ValueError("원천 응답을 재현할 수 없습니다.")
    baseline = json.loads((PROCESSED / "places.json").read_text(encoding="utf-8"))
    places = {p["id"]: tag_record(p, {}) for p in baseline["places"]}
    for entry in manifest["sample"]:
        ident = entry["id"]
        item = next(row for row in records[entry["label"]] if row["contentid"] == ident)
        common = next(iter(records["common-" + ident]), {})
        intro = next(iter(records.get("intro-" + ident, [])), {})
        row = source.kto_place(item, common, intro, {}, manifest["retrieved_at"])
        if intro.get("opentime"):
            row["hours"] = source.text_value(intro["opentime"])
        if intro.get("restdateshopping"):
            row["closed"] = source.text_value(intro["restdateshopping"])
        # 보통의 체류시간은 개인마다 다르므로 공급자가 단일 분 단위로 제시한 경우만 숫자로 바꾼다.
        duration = source.text_value(intro.get("spendtime"))
        match = re.fullmatch(r"(?:약\s*)?(\d{1,3})\s*분(?:\s*소요)?", duration or "")
        if match and int(match[1]) > 0:
            row.update(duration_minutes=int(match[1]), duration_basis=f"공급자 관람 소요시간 안내 {duration}")
        row = tag_record(row, item)
        if row["activities"]:
            places[row["id"]] = row
    for entry in EDITORIAL:
        row = {**source.common_fields(), "kind":"place", "retrieved_at":EDITORIAL_AS_OF, **entry}
        # 별도 시설 안내도 같은 명칭·도로명 주소면 기존 공급자 ID에 합친다. 같은 건물의 다른 체험은 구별한다.
        same = next((p for p in places.values() if p["name_ko"] == row["name_ko"]
                     and p.get("address") and re.sub(r"서울특별시", "서울", p["address"]) == row["address"]), None)
        if same:
            for key, value in row.items():
                if value is not None and key not in {"id", "provider_id"}:
                    same[key] = value
        else:
            places[row["id"]] = row
    for row in places.values():
        Place.model_validate(row)
    result = {"version":"tourism-recommend-v1", "source_run":run, "baseline_run":baseline["source_run"],
              "retrieved_at":manifest["retrieved_at"], "places":list(places.values())}
    source.write_json(PROCESSED / "recommendations.json", result)
    return {"records":len(places), "calls":len(manifest["calls"]), "run":run,
            "kinds":dict(Counter(p["kind"] for p in places.values())),
            "activities":dict(Counter(a for p in places.values() for a in p["activities"]))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["collect", "prepare"])
    parser.add_argument("--run", help="네트워크 없이 전처리할 기존 8차 원천 회차")
    args = parser.parse_args()
    if (args.mode == "prepare") != bool(args.run):
        parser.error("prepare 모드에만 --run 회차 이름을 지정하세요.")
    print(json.dumps(prepare(args.run or collect()), ensure_ascii=False, indent=2))
