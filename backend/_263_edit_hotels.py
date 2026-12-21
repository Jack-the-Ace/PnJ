"""여행중 수정의 숙소 검색·선택 → 사진 조건과 숙박일을 확인한 공개 후보 또는 검산한 변경안.

[수업 기반] 01_Python/01_basic.py 69~83행, 08 LangGraph AI Agent/02 langgraph_conditional_edge.py
94~110행, 09 MCP 연동/01 github_mcp_client.py 38~74행.
[PnJ 적용] 053의 공개 장소 조회와 067·245의 이동·시간 검증을 분리한다. 원문은 조회하지 않는다.
"""
import hashlib
import json
import math
import re
from copy import deepcopy
from datetime import date
from pathlib import Path

from . import _053_tourism_mcp as catalog
from . import _067_course_schedule as schedule
from . import _237_route_places as route
from . import _245_style_schedule as modes

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache/phase11-plus"


def _library():
    index = json.loads((ROOT / "frontend/src/180_place_photos.json").read_text("utf-8"))
    if not isinstance(index, dict) or not isinstance(index.get("photos"), dict) or not CACHE.is_dir():
        raise ValueError("공개 사진 자료를 확인할 수 없어요.")
    return index["photos"]


def _same_hotel(place, row, branches):
    """등록 키가 잘못 붙은 사진을 걸러낸다. 169의 옛 상호도 같은 지점일 때만 허용한다."""
    if place.id.startswith("kto:"):
        # 237의 일차별 호텔은 원천 사진과 출처가 함께 확인된 경우만 사용한다.
        return (place.id == "kto:" + (place.provider_id or "") and place.image_url == row["url"]
                and place.image_credit == row["credit"] and place.image_license == row["license"])
    # 169의 호텔은 별도 대조한 국·영문 명칭으로 179가 연결한 사진이어서 image_url이 없다.
    if not place.id.startswith("stay:"):
        return False
    if branches is None:
        branches = {p.id: p for p in catalog.read_hotels()}
    original = branches.get(place.id)
    if not original or any(getattr(original, field) != getattr(place, field)
                           for field in ("name_ko", "district", "address", "lat", "lon")):
        return False
    names = (original.name_ko, original.name_en, *original.aliases)
    return any(name and re.search(r"(?<![^\W_])" + re.escape(name) + r"(?![^\W_])", row["credit"], re.I)
               for name in names)


def _photos(place, library, branches=None):
    """179의 기준으로 지점·권리·디코딩을 대조한 원본만 사용한다. 인터넷 검색 링크는 사진이 아니다."""
    row = library.get(place.id) or {}
    if not isinstance(row, dict):
        return []
    name, url = row.get("file"), row.get("url")
    if (not isinstance(name, str) or not isinstance(url, str)
            or not re.fullmatch(r"[a-f0-9]{64}\.(jpg|png)", name)
            or not isinstance(row.get("credit"), str) or not row["credit"].strip()
            or row.get("license") not in {"공공누리 제1유형", "공공누리 제3유형"}
            or not re.fullmatch(r"https://tong\.visitkorea\.or\.kr/cms/resource(?:_photo)?/\d{2}/\d+_image[23]_\d+\.(?i:jpe?g|png)", url)
            or (place.image_url and place.image_url != url)
            or (place.category == "호텔" and not _same_hotel(place, row, branches))):
        return []
    # 004의 공개 파일 조건에 더해 지문까지 비교한다. 과거 원본이 지워지거나 깨지면 다른 지점만 계속 본다.
    file = CACHE / name
    if not file.is_file() or file.is_symlink() or file.resolve().parent != CACHE.resolve():
        return []
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != file.stem or not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        return []
    return [dict(url="/api/place-photos/" + name, source=row["credit"], source_url=url, license=row["license"])]


def _stay(day):
    return (day.get("lodging_request") or {}).get("place_id") or day.get("stay_over")


def _reference(day):
    """밤 활동과 연결된 장소 → 마지막 일반 방문 → 숙소 순. 첫 방문을 변경 대상으로 간주하지 않는다."""
    near = (day.get("lodging_request") or {}).get("near_place_id")
    places = [s["place"] for s in day["stops"]]
    return (next((p for p in places if p["id"] == near), None)
            or next((p for p in reversed(places) if p.get("category") != "호텔"), None)
            or next(iter(places), None))


def _eligible(hotel, day, source, old, info, allow_higher=False):
    scope = day.get("_edit_scope")
    when = date.fromisoformat(day["date"]) if day.get("date") else None
    if not scope:
        # 이전 원안에 필수 조건이 없으면 탐색만 허용하고 실제 교체는 보류한다.
        return not schedule.closed_reason(hotel, info, when)
    ctx = [], scope.get("required", []), scope.get("avoided", []), []
    if (hotel.id not in scope.get("ids", []) or not schedule.neighbor_allowed(
            hotel, info, ctx, catalog.SearchFilter(), when, False, strict=True)):
        return False
    if (scope.get("crowd") == "avoid_sparse" and set(hotel.activities) & {"한적", "한산", "고요한 곳"}
            or scope.get("crowd") == "avoid_crowds" and set(hotel.activities) & {"혼잡", "붐비는 곳"}):
        return False
    fee = schedule.fee_for(hotel, info)[0]
    for limit, days in [(scope.get("budget"), [day]), (scope.get("total_budget"), source["days"])]:
        if limit is not None:
            spent = sum(s.get("fee_won") or 0 for d in days for s in d["stops"] if s["place"]["id"] != old)
            # 호텔 추가 지출을 허락해도 다른 방문의 한도를 완화하거나 객실료를 0원으로 가정하지 않는다.
            if spent > limit or not allow_higher and (fee is None or spent + fee > limit):
                return False
    return True


def _premium(branch):
    """같은 지점의 공개 시설만 비교 근거로 쓴다. 가격·거리·사진으로 호텔 등급을 만들지 않는다."""
    terms = {"사우나":"sauna", "수영장":"pool", "스파":"spa", "별채탕":"private bath",
             "피트니스":"fitness centre", "라운지":"lounge"}
    return {key:en for key,en in terms.items() if any(
        key in name for name in getattr(branch, "facilities", []))}


def _choices(req, source, course, wide, closer):
    day = next((d for d in course["days"] if d["day_index"] == req.day), None)
    if not day or not (anchor := _reference(day)):
        return []
    original = source["days"][course["days"].index(day)]
    try:
        library, facts = _library(), catalog.course_facts()
        places = catalog.route_places(daily=True)
        branches = {h.id: h for h in catalog.read_hotels()}
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("호텔 자료 구조를 확인할 수 없어요.") from error
    if not places or not isinstance(facts, dict) or not isinstance(facts.get("places"), dict):
        raise ValueError("호텔 자료를 읽지 못했어요.")
    mode = day.get("mode") or course.get("mode")
    current = _stay(day)
    if not current:
        # 숙박 전용 여행처럼 입실 슬롯이 없는 원안도 기존 호텔을 가짜 대안으로 다시 소개하지 않는다.
        keys = [s["place"]["id"] for s in day["stops"] if s["place"].get("category") == "호텔"]
        if len(keys) == 1:
            current = keys[0]
    ctx = req.context
    options = []
    names = set()
    used = set()
    previous = next((s["place"] for d in source["days"] for s in d["stops"]
                     if s["place"]["id"] == current), {})
    def branch(name, address):
        return tuple(re.sub(r"\s+", "", (s or "").casefold()) for s in (name, address))

    # 241과 같은 기본 반경. 범위만 넓히는 요청에는 기존 사진 필터와 필수·회피 조건을 적용한다.
    for hotel in places:
        if hotel.category != "호텔" or hotel.kind != "place" or hotel.id in used:
            continue
        identity = branch(hotel.name_ko, hotel.address)
        same = hotel.id == current
        if (identity in names or same and ctx.replacing_stay or not same and (
                hotel.id in source["stop_ids"] or identity == branch(previous.get("name_ko"), previous.get("address")))):
            continue
        distance = catalog.separation_km(hotel, modes.point(anchor))
        if not same and (not math.isfinite(distance) or distance > (10 if wide else 2) or not _eligible(
                hotel, original, source, current, facts["places"].get(hotel.id, {}), ctx.higher_cost)):
            continue
        photos = _photos(hotel, library, branches)
        if not photos and not ctx.no_photos:
            continue
        used.add(hotel.id)
        names.add(identity)
        meters = round(distance * 1000) if math.isfinite(distance) else None
        travel = None
        if anchor["id"] != hotel.id and mode in schedule.TRAVEL_MODES:
            travel = modes.route(anchor, hotel.model_dump(), mode, facts)["travel_min"]
        en = req.lang == "en"
        origin = (anchor.get("name_en") if en else None) or anchor["name_ko"]
        reason = ("Current hotel" if en else "현재 숙소") if same else ("Same area" if en else "같은 위치")
        if meters and meters > 0:
            reason = (f"{meters:,} m in a straight line from {origin}" if en
                      else f"{origin}에서 직선 약 {meters:,}m")
            if mode == "walk" and travel:
                reason += f" · ~{travel} min on foot" if en else f" · 도보 예상 {travel}분"
        amenities = _premium(branches.get(hotel.id)) if ctx.luxury else {}
        if amenities:
            reason += (" · Listed: " + ", ".join(amenities.values()) if en else
                       " · 공개 시설: " + ", ".join(amenities))
        card = dict(id=hotel.id, name=(hotel.name_en if en else None) or hotel.name_ko,
                    address=hotel.address, district=hotel.district, reason=reason,
                    current=same, distance_m=meters, photos=photos, no_photo=not photos,
                    stay_id=ctx.stay_id, stay_night=ctx.stay_night)
        order = (0 if closer else -len(amenities), not closer and hotel.district != anchor.get("district"),
                 distance, hotel.id)
        options.append((order, hotel, card))
    # 237은 보강 파일이 없어도 기본 목록을 돌려준다. 실제로 검색한 뒤 후보가 0건인 경우와 구분한다.
    if not options and not route.DAILY.is_file():
        raise OSError("일차별 호텔 자료를 읽지 못했어요.")
    return sorted(options, key=lambda x: x[0])


def search(req, source, course, wide=False, closer=False, *, with_places=False):
    """숙소를 확정했어도 다른 호텔을 둘러볼 수 있다. 영구 계획과 진행 표시는 읽기만 한다."""
    rows = _choices(req, source, course, wide, closer)
    return rows if with_places else [card for _, _, card in rows]


def _locked(day, key):
    stay = day.get("lodging_request") or {}
    if stay.get("status") not in (None, "candidate", "suggested", "recommended"):
        return True
    stops = [s for s in day["stops"] if s["place"]["id"] == key]
    rows = [s for s in day.get("slots", []) if s.get("id") == key]
    # 241의 자동 입실은 입장 시각을 유지하려고 슬롯에만 fixed를 붙인다.
    # 기존 저장본도 후보·입실일·방문 역할이 일치할 때만 이 표시를 시간 제약으로 해석한다.
    proposed = (stay.get("status") == "candidate" and stay.get("place_id") == key
                and stay.get("night") and stay.get("night") == day.get("date")
                and len(stops) == 1 and stops[0].get("role") == "rest")
    # 공급자의 일반 예약 주의문(place.reservation)과 이 여행자의 실제 예약은 별개다.
    return (key in day.get("_edit_scope", {}).get("fixed_ids", [])
            or any(s.get("role") == "anchor" for s in stops)
            or any(item.get("fixed") for item in [stay, *stops])
            or any(row.get("fixed") and not (proposed and row.get("status") == "visit" and
                   row.get("label") == "호텔 체크인") for row in rows)
            or any(row.get("status") in {"booked", "reserved", "checked_in", "completed", "visited"}
                   for row in [*stops, *rows])
            or any(row.get(flag) for row in [stay, *stops, *rows] for flag in
                   ("fixed_time", "booked", "reserved", "checked_in", "locked", "confirmed")))


def _substitute(day, old, hotel, info, km):
    """장소 본문과 입실·퇴실·복귀 참조를 함께 바꾼다. 이전 경로 시간을 다른 지점에 재사용하지 않는다."""
    key = old["id"]
    day.pop("_edited", None)
    for i, stop in enumerate(day["stops"]):
        if stop["place"]["id"] == key:
            day["stops"][i] = {**schedule.make_stop(hotel, "rest", info, None), "required": True}
    stay = day.get("lodging_request") or {}
    if stay.get("place_id") == key:
        stay.update(place_id=hotel.id, km=km)
    if day.get("stay_over") == key:
        day["stay_over"] = hotel.id
    if day.get("origin_id") == key:
        day.update(origin_id=hotel.id, from_lodging=hotel.name_ko)
    for row in day.get("slots", []):
        for field in ("id", "place_id"):
            if row.get(field) == key:
                row[field] = hotel.id
        if old["name_ko"] in (row.get("reason") or ""):
            row["reason"] = f"{hotel.name_ko}의 체크인·심야 재입실과 돌아갈 교통편을 확인해 주세요."
            row["reason_en"] = f"Check late entry and return transport for {hotel.name_en or hotel.name_ko}."
    day["legs"] = [leg for leg in day.get("legs", []) if key not in (leg.get("from_id"), leg.get("to_id"))]
    if any(s["place"]["id"] == hotel.id for s in day["stops"]):
        day["cost"] = modes.price(day["stops"])


def _retime(day, current, course, places, old, hotel, facts, previous, held, *, adjust=False):
    """먼저 모든 시각을 유지하고, 숙소 출발이 늦어질 때만 일반 방문을 하루 안에서 다시 배치한다."""
    summary = current.get("mode_summary", {})
    start = modes.minute(summary.get("start"))
    if start is None or not summary.get("activity_window_min") or day.get("stay") or day.get("route_steps"):
        return
    end = start + summary["activity_window_min"]
    work = deepcopy(day)
    work.pop("_edit_scope", None)
    if current.get("origin_id") == old:
        work.update(origin_id=hotel.id, from_lodging=hotel.name_ko)
    by_id = {s["place"]["id"]: s for s in work["stops"]}
    visits = {hotel.id if row["id"] == old else row["id"]: row for row in current["slots"]
              if row["status"] == "visit"}
    if not visits or not visits.keys() <= by_id.keys():
        return
    work["stops"] = [by_id[k] for k in visits]
    work["cost"] = modes.price(work["stops"]) if hotel.id in visits else current.get("cost")
    work["slots"] = [s for s in work.get("slots", []) if s["status"] != "visit" or s["id"] in visits]
    movable = set()
    for row in work["slots"]:
        if row["status"] == "visit":
            when = visits[row["id"]]
            row.update({k: when.get(k) for k in ("from", "to", "next_day", "start_date", "end_date")})
            key = row["id"]
            stop = by_id[key]
            if (adjust and key not in held and key != hotel.id and not when.get("fixed")
                    and row.get("edit_minute") is None and stop.get("role") != "anchor"
                    and not any(o.get(flag) for o in (stop, row) for flag in
                                ("fixed_time", "fixed", "locked", "booked", "reserved", "confirmed"))):
                movable.add(key)
            row.update(fixed=key not in movable, required=True, duration_min=when["minutes"])
    if not work.get("from_lodging"):
        work["window_start"] = modes.clock(start)
    work["window_end"] = modes.clock(end)
    local = {**facts, "legs": work.get("legs", []) + facts.get("legs", [])}
    # 밀도별로 이미 고른 방문·체류는 전부 지킨다. 재배치 시 J의 여유 분배를 한 번 더 적용하지 않는다.
    modes.day_plan(work, course, "P&J" if adjust else course["style"], local, places, schedule.BUFFER_MINUTES, previous)
    calculated = work["mode_summary"]
    if calculated.get("status") == "conflict":
        return
    if calculated.get("travel_min") is None:
        from ._260_trip_edit import unknown_transfers
        # 기존 미정 구간은 0분으로 보정하지 않는다. 숙소를 바꿔 새로 생긴 미확인 이동은 허용하지 않는다.
        prior_unknown = list(unknown_transfers(current))
        if not prior_unknown or list(unknown_transfers(work)) != prior_unknown:
            return
    if [s["place"]["id"] for s in work["stops"]] != list(visits):
        return
    for key in ("window_start", "window_end"):
        if key not in day:
            work.pop(key, None)
        else:
            work[key] = day[key]
    for row in work["slots"]:
        if row["status"] != "visit":
            continue
        prior = visits[row["id"]]
        if row["id"] not in movable and any(row.get(k) != prior.get(k) for k in ("from", "to", "start_date", "end_date")):
            return
        for k in ("fixed", "duration_min", "basis", "required"):
            if k in prior:
                row[k] = prior[k]
            else:
                row.pop(k, None)
    work["optional_stops"] = deepcopy(current.get("optional_stops", []))
    return work


def _conflict_detail(req, day, old, hotel, facts):
    """기존 입실·다음 방문 시각과 같은 이동수단으로 검산한 구간만 구체적으로 밝힌다."""
    index = day["day_index"]
    rows = [s for s in day["slots"] if s.get("status") == "visit"]
    places = {s["place"]["id"]: s["place"] for s in day["stops"]}
    mode = day.get("mode")
    if mode in schedule.TRAVEL_MODES:
        for a, b in zip(rows, rows[1:]):
            if old not in (a["id"], b["id"]):
                continue
            left, right = (hotel.model_dump() if r["id"] == old else places[r["id"]] for r in (a, b))
            travel = modes.route(left, right, mode, facts)["travel_min"]
            start, end = modes.interval(a)[1], modes.interval(b)[0]
            if start is None or end is None or end < start:
                continue
            available = end - start
            if travel is None or travel + schedule.BUFFER_MINUTES <= available:
                continue
            en = req.lang == "en"
            other = right if a["id"] == old else left
            name = (other.get("name_en") if en else None) or other["name_ko"]
            window = f"{a['to']}–{b['from']}"
            if en:
                return (f"Day {index}, hotel transfer for {name} ({window}): {available} min available, "
                        f"about {travel} min travel + {schedule.BUFFER_MINUTES} min buffer needed. Try a closer hotel.")
            pair = f"숙소 → {name}" if a["id"] == old else f"{name} → 숙소"
            return (f"{index}일차 {pair} 구간의 여유는 {available}분({window})이에요. "
                    f"예상 이동 {travel}분과 완충 {schedule.BUFFER_MINUTES}분이 필요해 더 가까운 숙소를 권해요.")
    if req.lang == "en":
        return f"Day {index}: the hotel transfer, opening hours or fixed visits do not fit. Try a closer hotel."
    return f"{index}일차에 숙소 이동과 운영·고정 시각을 함께 맞추기 어려워요. 더 가까운 숙소를 볼까요?"


def replace(req, source, course, progress, hotel_id, wide=False, choices=None):
    """신청한 숙박의 연결 구간만 고친다. 서명·소유권·revision 재검사와 실제 반영은 260이 한다."""
    def ask(code, ko, en):
        return dict(ask=code, message=en if req.lang == "en" else ko)

    conflict = ask("scope", "이 호텔은 입퇴실과 앞뒤 이동을 기존 일정에 맞추기 어려워요. 다른 후보를 볼까요?",
                   "The check-in, checkout or connecting travel does not fit. Try another hotel?")
    days = source["days"]
    target = next((d for d in days if d["day_index"] == req.day), {})
    key = _stay(target)
    nights = [i for i, d in enumerate(days) if key and _stay(d) == key]
    if not nights:
        return ask("scope", "그날은 교체할 추천 숙소가 없어요. 숙소가 있는 날을 알려 주세요.",
                   "There is no suggested hotel to replace that night. Which night has a hotel?")
    first = nights[0]
    original = days[first]
    if key == hotel_id:
        return ask("same", "이미 그날 묵을 숙소예요. 다른 후보를 볼까요?",
                   "That is already your hotel. Would you like another option?")
    completed = [i for i, pid in enumerate(course["stop_ids"]) if progress["visits"].get(pid) != "pending"]
    through = getattr(req, "through", "") or getattr(getattr(req, "context", None), "through", "")
    # 대화에서 방금 알려 준 진행 지점은 변경을 막는 데만 쓴다. 미확정 발화로 방문 기록을 덮지 않는다.
    mentioned = course["stop_ids"].index(through) if through in course["stop_ids"] else -1
    if (progress.get("status") == "finished" or key not in course["stop_ids"]
            or max([mentioned, *completed]) >= course["stop_ids"].index(key)
            or any(row.get("place_id") == key for row in source.get("fixed", []))
            or any(_locked(days[i], key) for i in nights)):
        return ask("protected", "방문 기록이나 체크인·예약·고정 조건이 있어 그 숙소를 지켰어요. 다른 후보는 둘러볼 수 있어요.",
                   "This stay is fixed, booked or already reached. You can still view alternatives.")
    lodging = original.get("lodging_request") or {}
    if len(nights) > 1 and not getattr(req, "stay_all", False):
        return ask("stay_all", "한 번의 입실로 이어진 연박이에요. 하루만 바꾸면 다음 날 퇴실·이동·재입실 시간을 새로 정해야 해요. 연박 전체를 비교할까요?",
                   "These nights share one check-in. Splitting requires a checkout, transfer and new check-in. Compare the whole stay?")
    if (lodging.get("nights", 1) > len(nights) or source["stop_ids"].count(key) != 1
            or not all(days[i].get("_edit_scope") for i in nights)):
        return ask("scope", "숙박일과 변경 가능한 조건을 확인하기 어려워요. 원안을 유지하고 후보만 볼까요?",
                   "The stay dates or edit scope are unclear. Keep the original and browse alternatives?")
    old = next((s["place"] for s in original["stops"] if s["place"]["id"] == key), None)
    if not old or old.get("category") != "호텔" or original.get("stay") or original.get("route_steps"):
        return conflict
    try:
        # 이번 요청에서 서버가 이미 조회한 목록만 공유한다. 최종 확정은 새 요청에서 처음부터 검산한다.
        if choices is None:
            choices = _choices(req, source, course, wide, False)
        hotel = next((p for _, p, _ in choices if p.id == hotel_id), None)
        facts = catalog.course_facts()
    except (OSError, ValueError, RuntimeError):
        return {**ask("unavailable", "호텔 자료를 다시 확인하지 못했어요. 다시 시도해 주세요.",
                      "I couldn’t verify the hotel data again. Please retry."), "retry": True}
    if not hotel or hotel.id in source["stop_ids"]:
        return ask("scope", "같은 범위에서 선택할 수 있는 다른 실사진 호텔을 확인해야 해요. 후보를 다시 볼까요?",
                   "Choose another verified hotel from this search. Show the options again?")
    info = facts["places"].get(hotel.id, {})
    if not all(_eligible(hotel, days[i], source, key, info, req.context.higher_cost) for i in nights):
        return conflict
    checkin = next((s for s in course["days"][first].get("slots", []) if s.get("id") == key), None)
    opened = re.search(r"체크인\s*(\d\d?:\d\d)(?:\s*[~-]\s*(\d\d?:\d\d))?", hotel.hours or "")
    checkout = re.search(r"체크아웃\s*(\d\d?:\d\d)", hotel.hours or "")
    arrival = modes.interval(checkin or {})[0]
    if arrival is None:
        return conflict
    if opened and (arrival < modes.minute(opened[1]) or opened[2] and arrival > modes.minute(opened[2])):
        hours = f"{opened[1]}–{opened[2]}" if opened[2] else opened[1]
        return ask("scope", f"{first+1}일차 입퇴실 안내를 보니 체크인 기준은 {hours}예요. 원래 {modes.clock(arrival)} 입실과 맞지 않아 다른 후보를 권해요.",
                   f"Day {first+1}: check-in at {hours} doesn’t fit the planned {modes.clock(arrival)} arrival. Try another hotel.")
    anchor = _reference(course["days"][first])
    km = round(catalog.separation_km(hotel, modes.point(anchor)), 2)
    if not math.isfinite(km):
        return conflict
    candidate = deepcopy(source)
    affected = set(nights)
    for i, d in enumerate(course["days"]):
        if d.get("origin_id") == key or any(s.get("place_id") == key for s in d.get("slots", [])):
            affected.add(i)
        elif (i-1 in nights and not d.get("origin_id") and not days[i].get("origin_id")
              and d.get("stops") and not d.get("free_day") and not d.get("route_steps")):
            # 늦잠·퇴실 슬롯이 없는 예전 원안도 바로 다음 날 출발은 교체할 숙소에서 검산한다.
            # 별도 출발지나 자유일을 덮어쓰지 않고, 그다음 미정인 밤으로 확대하지 않는다.
            candidate["days"][i].update(origin_id=hotel.id, from_lodging=hotel.name_ko)
            affected.add(i)
    for i in affected:
        _substitute(candidate["days"][i], old, hotel, info, km)
    # 퇴실 희망이 미정인 경우 241의 늦은 시작은 유지한다. 늦은 퇴실을 확정한 것처럼 시각을 넣지 않는다.
    after = nights[-1] + 1
    after_stay = candidate["days"][after] if after < len(days) else {}
    wake = after_stay.get("sleep_until")
    late = checkout and (modes.minute(wake) or 0) > modes.minute(checkout[1])
    if late:
        check = (f"안내된 기본 퇴실 시각은 {checkout[1]}예요. "
                 f"{wake}까지 쉬려면 늦은 퇴실이 가능한지 호텔에 확인해 주세요.")
        check_en = (f"The listed checkout time is {checkout[1]}. "
                    f"To rest until {wake}, ask the hotel if late checkout is available.")
    if after in affected:
        for slot in after_stay.get("slots", []):
            if slot.get("label") == "늦잠":
                if late:
                    slot.update(reason=check, reason_en=check_en)
                elif wake:
                    slot.update(reason=f"{wake}까지 쉴 수 있게 오전을 비웠어요. 실제 퇴실 시각은 확인해 주세요.",
                                reason_en=f"Time to rest until {wake}. Check the actual checkout time.")
    stops = [s for d in candidate["days"] for s in d["stops"]]
    places = {s["place"]["id"]: s["place"] for s in stops}
    candidate.update(stop_ids=[s["place"]["id"] for s in stops], cost=modes.price(stops))
    if facts.get("origin_place"):
        places[facts["origin_place"]["id"]] = facts["origin_place"]
    # 이전 변경에서 확정한 약속과 이번 대화에서 지키기로 한 방문을 재편성 대상에서 제외한다.
    held = set(source.get("_protected", {})).union(req.context.protected)
    held.update(r.get("place_id") for r in source.get("fixed", []))
    if req.context.dinner:
        held.update(row.get("id") for d in course["days"] for row in d.get("slots", []) if "저녁" in row.get("label", ""))
    previous = 0
    for i, d in enumerate(candidate["days"]):
        daily = course["days"][i]
        if i in affected:
            args = (d, daily, course, places, key, hotel, facts, previous, held)
            fitted = _retime(*args)
            if not fitted and (daily.get("origin_id") == key or d.get("origin_id") == hotel.id):
                fitted = _retime(*args, adjust=True)
            if not fitted:
                return dict(ask="scope", message=_conflict_detail(req, daily, key, hotel, facts))
            daily = fitted
            for row in daily["slots"]:
                if (row.get("label") == "호텔 체크아웃" and row.get("place_id") == hotel.id
                        and checkout and modes.interval(row)[1] > modes.minute(checkout[1])):
                    return ask("scope", f"{i+1}일차 {row['to']} 퇴실은 안내된 {checkout[1]}보다 늦어요. 다른 숙소를 볼까요?",
                               f"Day {i+1}: checkout ends at {row['to']}, after the listed {checkout[1]}. Try another hotel.")
            d["_edited"] = dict(style=course["style"], day=daily)
        metrics = daily.get("mode_summary", {})
        start = modes.minute(metrics.get("start"))
        if previous and (start is None or start < previous):
            return conflict
        previous = max(0, (start or 0) + (metrics.get("window_min") or 0) - modes.DAY)
    # 원래 호텔의 거리·사진·설명을 새 호텔에 붙이지 않는다.
    for row in candidate.get("request_evidence", []):
        if row.get("place_id") == key:
            row.update(place_id=hotel.id, source=hotel.source, source_url=hotel.source_url)
            if row.get("status") == "scheduled":
                row.update(detail=f"{hotel.name_ko}에서 {anchor['name_ko']}까지 직선 약 {km}km예요.",
                           detail_en=f"{hotel.name_en or hotel.name_ko} is about {km} km from {anchor.get('name_en') or anchor['name_ko']} in a straight line.")
    if "daily_story" in candidate and lodging.get("km") is not None:
        candidate["daily_story"] = candidate["daily_story"].replace(
            f"숙소 후보는 밤 활동 장소에서 직선 약 {lodging['km']}km", f"숙소 후보는 밤 활동 장소에서 직선 약 {km}km")
    revised = modes.build(candidate, course["style"], facts=facts)
    expected = [hotel.id if pid == key else pid for pid in course["stop_ids"]]
    if (revised["stop_ids"] != expected or revised["mode_summary"]["status"] == "conflict"
            or any(d != course["days"][i] for i, d in enumerate(revised["days"]) if i not in affected)):
        return conflict
    state = {pid: progress["visits"].get(pid, "pending") for pid in expected}
    updated = dict(visits=state, revision=progress["revision"] + 1,
                   status="in_progress" if completed else "planned")
    # 실제 예약이 아닌 추천 변경이다. 마지막 밤 퇴실 조건을 첫날이나 연박 도중에 잘못 적용하지 않는다.
    scope = f"{first+1}일차부터 {len(nights)}박" if len(nights) > 1 else f"{first+1}일차"
    text = f"{scope} 숙소를 바꾸는 안이에요. 빈방·요금과 입퇴실 시각은 확인해야 해요."
    english = f"Proposed {len(nights)}-night stay from day {first+1}. Check availability, prices and check-in/out."
    if late:
        text = f"{scope} 숙소 변경안이에요. {check}"
        english = f"Proposed {len(nights)}-night stay from day {first+1}. {check_en}"
    return candidate, dict(course=revised, progress=updated, day=first + 1, action="hotel",
                           before=old["name_ko"], after=hotel.name_ko, last=None,
                           message=english if req.lang == "en" else text,
                           affected_days=[i + 1 for i in sorted(affected)])
