"""TourAPI·서울시의 소량 응답을 보존하고 검색용 장소 스냅숏을 만든다.
수업 01_Python/02_module.py 19–23행의 타임아웃·응답 확인과 03 시각화 노트북 21·22셀의
결측치 점검을 적용한다. 입력은 공식 API와 지역 조건, 출력은 원천 JSON 및 공통 레코드다.
실행: python -m backend._052_tourism_data collect (이 모듈을 import할 때는 통신하지 않는다).
"""
import argparse
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, unquote, urlencode, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

ROOT = Path(__file__).resolve().parents[1]
SEOUL_SOURCE = "https://data.seoul.go.kr/dataList/OA-15486/A/1/datasetView.do"
KTO_SOURCE = "https://www.data.go.kr/data/15101578/openapi.do"
CITY = {"lDongRegnCd": "11"}
CATEGORIES = {"12": "관광지", "14": "문화시설", "15": "축제·공연·행사", "25": "여행코스",
              "28": "레포츠", "32": "숙박", "38": "쇼핑", "39": "음식점"}


class NoRedirect(HTTPRedirectHandler):
    """[추가 개념] URL에 든 인증키가 다른 호스트로 전달되지 않도록 리다이렉트를 따르지 않는다."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def write_json(path, data):
    """같은 폴더의 임시 파일을 완성한 뒤 교체해 동시에 읽는 MCP가 반쪽 JSON을 보지 않게 한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        pending = Path(stream.name)
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def server_setting(name):
    """서버 환경을 우선하고 값이 지정되지 않았으면 프로젝트 .env의 해당 설정을 읽는다."""
    value = os.environ.get(name)
    path = ROOT / ".env"
    if value is None and path.is_file():
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            return None
        for line in lines:
            field, sep, raw = line.partition("=")
            if sep and field.strip() == name:
                value = raw.strip().strip("\"'")
                break
    if not value or not value.strip():
        return None
    return value.strip()


def configured_key(name="KOREA_TOUR_KEY"):
    """공공데이터포털에서 복사한 인코딩 서비스키만 URL 조립 전에 한 번 복원한다."""
    value = server_setting(name)
    if value and name in {"KOREA_TOUR_KEY", "KMA_WEATHER_KEY"}:
        return unquote(value)
    return value


def download(url):
    """[수업 기반] 시간 제한과 HTTP 상태를 확인한다. 실패에는 키를 포함할 수 있는 예외 본문을 버린다."""
    try:
        request = Request(url, headers={"User-Agent": "PnJ-tourism-sample/1", "Accept": "application/json"})
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            payload = response.read(2_000_001)
            if len(payload) > 2_000_000:
                return None, "size_limit"
            return json.loads(payload.decode("utf-8-sig")), "ok"
    except HTTPError as exc:
        return None, f"http_{exc.code}"
    except URLError as exc:
        return None, f"network_{type(exc.reason).__name__}"
    except (OSError, ValueError) as exc:
        return None, type(exc).__name__


def text_value(value):
    if not isinstance(value, str) or not value.strip():
        return None
    # 외부 HTML은 콘텐츠다. 태그를 지우고 일반 텍스트로만 화면에 보낸다.
    cleaned = re.sub(r"<[^>]*>", " ", unescape(value))
    return " ".join(cleaned.split()) or None


def web_url(value):
    if isinstance(value, str):
        try:
            parsed = urlsplit(value)
            if (parsed.scheme in ("https", "http") and parsed.hostname and not parsed.username
                    and not parsed.password and not re.search(r"\s",value)):
                return value
        except ValueError:
            pass
    return None


def operator_page(value):
    """운영자가 원천에 제공한 HTTPS 홈페이지를 기록한다. 스킴·도메인을 추측하지 않는다."""
    for url in re.findall(r"https://[^\s<>\"']+", value or ""):
        if web_url(url):
            return url
    return None


def iso_date(value):
    try:
        v = str(value).split(" ")[0]
        return date.fromisoformat(v).isoformat()
    except ValueError:
        return None


def coordinate(value, low, high):
    try:
        n = float(value)
        return n if low <= n <= high else None
    except (ValueError, TypeError):
        return None


def tag_activities(name, category, description):
    """PnJ 파생 활동은 출처의 구체적 낱말과 묶는다. 공연 관람을 직접 춤추기로 해석하지 않는다."""
    out = []
    basis = []
    for tag, pattern, evidence in [
        ("전시", r"미술관|박물관|전시", f"{name} {category}"),
        ("산책", r"산책로|산책길", description or ""),
        ("휴식", r"휴식과 사색의 공간|휴식 공간|휴식공간", description or ""),
        ("식사", r"^음식점$", category),
        ("쇼핑", r"^쇼핑$", category),
    ]:
        match = re.search(pattern, evidence)
        if match:
            out.append(tag)
            basis.append(f"{tag} ← {match.group()}")
    return out, "; ".join(basis) or None


def common_fields():
    return dict(name_en=None, district=None, address=None, lat=None, lon=None, description=None,
                indoor=None, outdoor=None, hours=None, closed=None, event_start=None, event_end=None,
                cost=None, cost_verified=False, duration_minutes=None, duration_basis=None, reservation=None,
                image_url=None, image_license=None, image_credit=None, operator_url=None)


def kto_place(item, common, intro, photo, stamp):
    values = {**item, **{k: v for k,v in common.items() if v}}
    identifier = values["contentid"]
    ctype = str(values["contenttypeid"])
    k = CATEGORIES.get(ctype, "기타")
    address = text_value(values.get("addr1"))
    dist = re.search(r"서울(?:특별시|시)?\s+([가-힣]+구)(?:\s|$)", address or "")
    desc = text_value(values.get("overview"))
    name = text_value(values.get("title"))
    hours = intro.get("usetime") or intro.get("usetimeculture") or intro.get("playtime") or intro.get("opentimefood")
    cost = text_value(intro.get("usefee") or intro.get("usetimefestival"))
    fields = common_fields()
    fields.update(id=f"kto:{identifier}", provider_id=identifier, name_ko=name, kind="event" if ctype=="15" else "place",
                  category=k, district=dist.group(1) if dist else None, address=address,
                  lat=coordinate(values.get("mapy"), 37, 38), lon=coordinate(values.get("mapx"), 126, 128),
                  description=desc, hours=text_value(hours), closed=text_value(intro.get("restdate") or
                  intro.get("restdateculture") or intro.get("restdatefood")), event_start=iso_date(values.get("eventstartdate")),
                  event_end=iso_date(values.get("eventenddate")), cost=cost, cost_verified=cost is not None,
                  reservation=text_value(intro.get("bookingplace") or intro.get("reservationfood")),
                  source="한국관광공사 TourAPI", source_url=KTO_SOURCE,
                  operator_url=operator_page(values.get("homepage")), retrieved_at=stamp)
    fields["activities"], fields["activity_basis"] = tag_activities(name, k, desc)
    # 매뉴얼의 항목별 저작권 코드 Type1만 배포 대상으로 삼는다. 개별 썸네일도 같은 항목의 것이어야 한다.
    for row, label, key in [(photo, "originimgurl", "imgname"), (values, "firstimage", "title")]:
        url = web_url(row.get(label))
        if row.get("cpyrhtDivCd") == "Type1" and url and urlsplit(url).hostname == "tong.visitkorea.or.kr":
            fields.update(image_url=urlunsplit(urlsplit(url)._replace(scheme="https")), image_license="공공누리 제1유형",
                          image_credit=f"한국관광공사 TourAPI · {text_value(row.get(key)) or name}")
            break
    return fields


def seoul_event(row, stamp):
    name, district = text_value(row.get("TITLE")), text_value(row.get("GUNAME"))
    source_page = web_url(row.get("HMPG_ADDR")) or web_url(row.get("ORG_LINK"))
    # 서울문화포털 상세 링크의 원천 행사번호를 우선한다. 번호가 없으면 동명 행사·회차를 복합키로 구별한다.
    parts = [name, district, row.get("PLACE"), row.get("STRTDATE"), row.get("END_DATE")]
    identifier = sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:24]
    if source_page and urlsplit(source_page).hostname=="culture.seoul.go.kr":
        number = parse_qs(urlsplit(source_page).query).get("cultcode", [""])[0]
        if number.isascii() and number.isdigit():
            identifier = number
    category = text_value(row.get("CODENAME")) or "문화행사"
    cost = text_value(row.get("USE_FEE")) or text_value(row.get("IS_FREE"))
    fields = common_fields()
    fields.update(id="seoul-event:"+identifier, provider_id=identifier, name_ko=name, district=district,
                  venue=text_value(row.get("PLACE")), category=category, kind="event",
                  description=text_value(row.get("PROGRAM")), lat=coordinate(row.get("LAT"),37,38),
                  lon=coordinate(row.get("LOT"),126,128), hours=text_value(row.get("PRO_TIME")),
                  event_start=iso_date(row.get("STRTDATE")), event_end=iso_date(row.get("END_DATE")),
                  cost=cost, cost_verified=cost is not None, source="서울특별시 서울문화포털",
                  source_url=source_page if source_page and source_page.startswith("https://") else SEOUL_SOURCE,
                  operator_url=operator_page(row.get("ORG_LINK")), retrieved_at=stamp)
    fields["activities"], fields["activity_basis"] = tag_activities(name, category, fields["description"])
    return fields


def kto_rows(payload, operation):
    """정상 0건과 잘못된 응답을 구분한다. 식별할 수 없는 레코드는 기존 카탈로그를 대체할 수 없다."""
    try:
        response = payload["response"]
        code = str(response["header"]["resultCode"])
        if code not in ("0000", "00"):
            return "api_" + (code if re.fullmatch(r"[A-Za-z0-9_-]{1,25}", code) else "error"), "", []
        body = response["body"]
        total = int(body["totalCount"])
        items = body.get("items")
        if items not in (None, "", []) and not isinstance(items, dict):
            raise ValueError
        rows = items["item"] if isinstance(items, dict) and items else []
        if not isinstance(rows, list) or total < len(rows) or (total > 0 and not rows):
            raise ValueError
        for row in rows:
            if not isinstance(row, dict) or not row.get("contentid"):
                raise ValueError
            if operation in ("areaBasedList2", "searchKeyword2", "searchFestival2"):
                if not row.get("contenttypeid") or not row.get("title") or str(row.get("lDongRegnCd")) != "11":
                    raise ValueError
        return "ok", code, rows
    except (KeyError, TypeError, ValueError):
        return "invalid_payload", "", []


def seoul_rows(payload):
    """서울시의 상태 코드와 실제 행사 배열을 함께 확인한다. 오류 본문은 출력하지 않는다."""
    try:
        data = payload.get("culturalEventInfo", payload)
        code = data["RESULT"]["CODE"]
        if code != "INFO-000":
            return code if isinstance(code, str) and re.fullmatch(r"[A-Z]+-\d+", code) else "invalid_payload", []
        rows = data["row"]
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) and r.get("TITLE") for r in rows):
            return "invalid_payload", []
        return code, rows
    except (AttributeError, KeyError, TypeError):
        return "invalid_payload", []


def collect(base=ROOT / "data", today=None, source_run=None, probe_invalid_key=False):
    """승인된 원천에 소량씩 요청한다. 원천 응답·조회 메타데이터와 검색용 사본의 수명을 분리한다."""
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    today = today or date.today()
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if source_run and not re.fullmatch(r"[0-9]{8}T[0-9]{12}Z",source_run):
        raise ValueError("원천 폴더의 수집 회차 이름을 확인하세요.")
    run = source_run or run
    raw = base / "external/tourism" / run
    if source_run:
        # 원천을 재처리할 때 조회 시각과 인증 결과는 당시 기록을 유지하고 키를 읽지 않는다.
        original = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
        stamp = original["retrieved_at"]
        captured = {c["call"]: c for c in original["calls"] if c["status"] in ("ok","INFO-000")}
        for label in captured:
            if not (raw / (label+".json")).is_file():
                raise ValueError(f"{label}: 성공 기록에 대응하는 원천 파일이 없습니다.")
    else:
        raw.mkdir(parents=True, exist_ok=False)
    key = None if source_run else configured_key()
    checks = []

    def tour(lang, operation, label, params, invalid=False):
        if source_run:
            if label not in captured:
                return []
            saved = raw / (label+".json")
            status, _, replay = kto_rows(json.loads(saved.read_text(encoding="utf-8")), operation)
            if status != "ok" or len(replay) != captured[label]["rows"]:
                raise ValueError(f"{label}: 원천 응답 또는 행 수가 수집 기록과 다릅니다.")
            return replay
        if not key and not invalid:
            checks.append({"call":label, "status":"key_missing", "rows":0})
            return []
        params = {"MobileOS":"ETC", "MobileApp":"PnJ", "_type":"json", "pageNo":1, "numOfRows":1, **params}
        url = f"https://apis.data.go.kr/B551011/{lang}Service2/{operation}?"
        obj, status = download(url + urlencode({**params, "serviceKey":"INVALID_PNJ_TEST" if invalid else key}))
        code, rows = "", []
        if status == "ok":
            status, code, rows = kto_rows(obj, operation)
        checks.append({"call":label, "provider":lang+"Service2", "operation":operation, "filters":params,
                       "status":status, "code":code, "rows":len(rows)})
        if status == "ok":
            write_json(raw / (label+".json"), obj)
        return rows

    # 서울 법정동 시도 코드 11을 명시한다. areaCode=1은 옛 분류라 현재 API 표본에는 적용하지 않는다.
    area = tour("Kor","areaBasedList2","ko-area",{**CITY,"numOfRows":3,"contentTypeId":"14"})
    en_area = tour("Eng","areaBasedList2","en-area",{**CITY,"numOfRows":2})
    terms = [("museum","서울시립미술관"), ("forest","서울숲"), ("park","선유도공원"), ("palace","경복궁")]
    requested = []
    for label, word in terms:
        rows = tour("Kor","searchKeyword2","ko-"+label,{**CITY,"keyword":word,"numOfRows":3})
        # 동명 음식점, 궁 주변 체험 등과 원래 시설을 구분한다. 문화시설·관광지 결과를 우선한다.
        rows = [r for r in rows if str(r.get("contenttypeid")) in ("12","14")]
        if rows:
            requested.append(min(rows, key=lambda r: (r.get("title")!=word,len(r.get("title","")))))
    en_palace = tour("Eng","searchKeyword2","en-palace",{**CITY,"keyword":"Gyeongbokgung Palace","numOfRows":3})
    events = tour("Kor","searchFestival2","ko-events",{
        **CITY,"eventStartDate":today.replace(day=1).strftime("%Y%m%d"),
        "eventEndDate":(today+timedelta(days=60)).strftime("%Y%m%d"),"numOfRows":5})
    if probe_invalid_key and not source_run:
        tour("Kor","areaBasedList2","invalid-key-check",CITY,invalid=True)
    rows = {}
    for r in requested + events + area:
        if r.get("contentid") and r.get("title") and r.get("lDongRegnCd")=="11":
            rows.setdefault(r["contentid"],r)
    places = []
    for index, (identifier, row) in enumerate(rows.items()):
        # 대표 관광지 및 행사에 한해 상세를 요청한다. 다른 레코드의 미확인 항목은 null로 유지한다.
        common = intro = photo = {}
        if index < 6:
            common = next(iter(tour("Kor","detailCommon2","ko-common-"+identifier,{"contentId":identifier})),{})
            intro = next(iter(tour("Kor","detailIntro2","ko-intro-"+identifier,{
                "contentId":identifier,"contentTypeId":row["contenttypeid"]})),{})
        if index == 0:
            photo = next(iter(tour("Kor","detailImage2","ko-image-"+identifier,{"contentId":identifier,"imageYN":"Y"})),{})
        place = kto_place(row,common,intro,photo,stamp)
        # 같은 좌표만으로 인근 시설이 합쳐질 수 있다. 동일 명소 명칭·우편번호·좌표를 함께 확인한다.
        if place["name_ko"]=="경복궁":
            for en in en_palace:
                eng_name = text_value(en.get("title")) or ""
                same_location = (row.get("zipcode") and row.get("zipcode")==en.get("zipcode")
                                 and row.get("mapx")==en.get("mapx") and row.get("mapy")==en.get("mapy"))
                if re.fullmatch(r"Gyeongbokgung Palace(?:\s*\(경복궁\))?",eng_name,re.I) and same_location:
                    place.update(name_en=eng_name, english_provider_id=en["contentid"],
                                 language_match_basis="명칭·우편번호·경위도 일치")
                    break
        places.append(place)

    # 서울시 명세의 무료 sample 키만 HTTP 예시에 사용할 수 있다. 개인 인증키는 이 경로에 전달하지 않는다.
    endpoints = ["https://openapi.seoul.go.kr:8088","http://openapi.seoul.go.kr:8088"]
    if source_run and "seoul-events" in captured:
        saved = json.loads((raw/"seoul-events.json").read_text(encoding="utf-8"))
        status, event_rows = seoul_rows(saved)
        if status!="INFO-000" or len(event_rows)!=captured["seoul-events"]["rows"]:
            raise ValueError("서울시 행사 원천 응답 또는 행 수가 수집 기록과 다릅니다.")
        places.extend(seoul_event(r,stamp) for r in event_rows)
    for host in ([] if source_run else endpoints):
        obj, status = download(host+"/sample/json/culturalEventInfo/1/5/")
        event_rows = []
        if status == "ok":
            status, event_rows = seoul_rows(obj)
        checks.append(dict(call="seoul-events",transport=urlsplit(host).scheme,status=status,
                           rows=len(event_rows)))
        if event_rows:
            write_json(raw/"seoul-events.json",obj)
            places.extend(seoul_event(r,stamp) for r in event_rows if r.get("TITLE"))
            break
    unique = {r["id"]:r for r in places}
    metadata = dict(run=run, retrieved_at=stamp, calls=checks, counts=dict(korean_tour_ids=len(rows),
                    english_area_rows=len(en_area), english_name_links=sum(bool(r["name_en"]) for r in unique.values()),
                    normalized=len(unique)))
    if source_run:
        metadata["calls"] = original["calls"]
    else:
        write_json(raw/"manifest.json",metadata)
    if not unique:
        raise RuntimeError(f"조회한 레코드가 없습니다. 기존 정제본을 유지합니다. 점검 기록: {run}")
    processed = base / "processed/tourism/places.json"
    if processed.exists():
        old = json.loads(processed.read_text(encoding="utf-8"))
        missing = {p["source"] for p in old["places"]} - {p["source"] for p in unique.values()}
        # 공급자 전체가 살아 있어도 한 조회만 오류면 그 지역·상세가 사라질 수 있다.
        # 서울시의 HTTPS 실패 후 공개 sample HTTP 성공은 한 번의 성공 조회로 취급한다.
        failed = [c["call"] for c in metadata["calls"]
                  if c["call"] not in ("seoul-events","invalid-key-check") and c["status"] != "ok"]
        if missing or failed:
            raise RuntimeError(f"공급원 누락 또는 일부 조회 실패로 기존 정제본을 보존합니다. 점검 기록: {run}")
    write_json(processed,{"version":"tourism-seoul-sample-v1","source_run":run,
                          "retrieved_at":stamp,"places":list(unique.values())})
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["collect","prepare"])
    parser.add_argument("--run", help="prepare에서 사용할 기존 원천 수집 회차")
    parser.add_argument("--probe-invalid-key", action="store_true", help="collect에서만 무효 키 거부를 추가로 점검한다.")
    args = parser.parse_args()
    if (args.command=="prepare") != bool(args.run):
        parser.error("prepare에는 --run이 필요하고 collect는 새 수집 회차를 만듭니다.")
    if args.command=="prepare" and args.probe_invalid_key:
        parser.error("무효 키 실측은 collect에서만 사용할 수 있습니다.")
    print(json.dumps(collect(source_run=args.run,probe_invalid_key=args.probe_invalid_key),ensure_ascii=False,indent=2))
