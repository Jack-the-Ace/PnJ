"""일정 밀도와 실제 방문의 순서·체류·이동·가용시간을 검증하는 통제 실험.

[수업 기반] 01_Python/01_basic.py 69~83행 사전·집합, 08/02 94~110행 분기.
[PnJ 적용] 합성 시간·거리는 이 모듈에만 두고 서버가 사용자의 입력을 대신하는 값을 넣지 않는다.
"""

from copy import deepcopy
from datetime import date, timedelta
from itertools import permutations

import pytest
from backend import _245_style_schedule as plan


def stop(key, length, required=False, time=None, role="activity"):
    return dict(place={"id":key,"name_ko":"연습 "+key},
                role=role, duration_min=length, required=required, fixed_time=time)


def itinerary(items, start="10:00", end="18:00", slots=()):
    return dict(days=[dict(day_index=1, date="2030-05-15", stops=items, slots=list(slots),
                           window_start=start, window_end=end)], stop_ids=[s["place"]["id"] for s in items])


def facts(edges):
    return dict(places={}, legs=[dict(mode="walk",from_id=a,to_id=b,distance_m=m,travel_min=t)
                                  for (a,b),(m,t) in edges.items()])


def connected(items):
    return facts({(a,b):(450,8) for a,b in permutations(items,2)})


def mode(case, style, evidence=None):
    return plan.build(case,style,facts=evidence if evidence is not None else connected(case["stop_ids"]), buffer_min=5)


def fixture():
    return itinerary([stop("A",60,True,"10:00"),stop("B",120),stop("C",135),stop("D",60,True,"17:00")])


F1 = facts({("A","D"):(3500,25), ("A","B"):(1200,15), ("B","D"):(3200,30),
            ("B","C"):(2100,25), ("C","D"):(1900,20)})


@pytest.mark.parametrize("style,ids,visited,meters,travel,buffer,free",[
    ("P","AD",120,3500,25,5,330), ("P&J","ABD",240,4400,45,10,185),
    ("J","ABCD",375,5200,60,15,30)])
def test_m03_directed_f1(style,ids,visited,meters,travel,buffer,free):
    # 수동으로 주입한 순서와 자동으로 선택한 방문 후보 모두 같은 계산을 거쳐야 한다.
    for manual in [True,False]:
        case = fixture()
        if manual:
            case = itinerary([{**s,"required":True} for s in case["days"][0]["stops"] if s["place"]["id"] in ids])
        actual = mode(case,style,F1)
        day, row = actual["days"][0], actual["mode_summary"]
        assert actual["stop_ids"] == list(ids)
        assert [(leg["from_id"],leg["to_id"]) for leg in day["legs"]] == list(zip(ids,ids[1:]))
        assert row["places"] == len(ids)
        assert (row["visit_min"],row["travel_m"],row["travel_min"],row["buffer_min"]) == (visited,meters,travel,buffer)
        assert row["free_min"] == row["longest_free_min"] == free
        assert sum(row[k] for k in ("visit_min","travel_min","buffer_min","wait_min","rest_min","free_min")) == row["window_min"] == 480


def night():
    visits = [stop("room",30,True,"16:00","rest"),stop("dine",60,role="meal"),
              stop("stroll",45),stop("dance",140,True,"22:00","anchor")]
    times = [("16:00","16:30","호텔 체크인"),("18:00","19:00","저녁 식사"),
             ("19:45","20:30","산책"),("22:00","00:20","음악과 춤")]
    rows = [{"status":"visit","label":label,"id":s["place"]["id"],"from":a,"to":b}
            for s,(a,b,label) in zip(visits,times)]
    case = itinerary(visits,"16:00","00:20",rows)
    case["days"][0]["lodging_request"] = dict(place_id="room")
    return case


@pytest.mark.parametrize("style,ids",[
    ("P",["room","dance"]),("P&J",["room","dine","dance"]),("J",["room","dine","stroll","dance"])])
def test_m01_overnight_with_return(style,ids):
    candidate = mode(night(),style)
    day = candidate["days"][0]
    assert candidate["stop_ids"] == ids
    assert day["mode_summary"]["places"] == len(ids)
    assert day["mode_summary"]["activity_window_min"] == 500
    assert day["mode_summary"]["return_min"] == 13
    assert day["legs"][-1]["to_id"] == "room"
    assert day["slots"][-1]["end_date"] == "2030-05-16"
    assert [s["place"]["id"] for s in day["optional_stops"]] == [i for i in night()["stop_ids"] if i not in ids]


def test_m02_density_not_fixed_quota():
    case = itinerary([stop("site"+str(i),24+i,i==3) for i in range(7)])
    runs = [mode(case,s) for s in plan.DENSITY]
    assert all("site3" in c["stop_ids"] for c in runs)
    p,m,j = [c["mode_summary"] for c in runs]
    assert p["places"] < m["places"] < j["places"] == 7
    assert p["free_min"] > m["free_min"] > j["free_min"]


def test_m04_mandatory_visits_cannot_be_shortened_or_removed():
    case = fixture()
    for s in case["days"][0]["stops"]:
        s["required"] = True
    for style in plan.DENSITY:
        actual = mode(case,style,F1)
        assert actual["stop_ids"] == list("ABCD")
        assert actual["mode_summary"]["notes"]
        assert actual["mode_summary"]["free_min"] == 30


def test_m05_fixed_overlap_clarifies_both_times_and_suggests_change():
    case = itinerary([stop("X",60,True,"10:00"),stop("Y",60,True,"10:45")])
    for style in plan.DENSITY:
        result = mode(case,style)
        assert result["stop_ids"] == ["X","Y"]
        info = result["mode_summary"]
        assert info["status"] == "conflict" and info["free_min"] is None
        assert all(s in info["notes"][0] for s in ["X","11:00","Y","10:45","조정"])


def test_m06_short_window_does_not_invent_visits():
    case = itinerary([stop("only",60,True),stop("too_long",65)],"10:00","12:00")
    for style in plan.DENSITY:
        output = mode(case,style)
        assert output["stop_ids"] == ["only"]
        assert output["mode_summary"]["notes"]


def test_m07_wait_and_rest_excluded_from_longest_free_interval():
    case = itinerary([stop("X",60,True,"10:00"),stop("Y",60,True,"13:00")],"10:00","14:00")
    case["days"][0]["slots"] = [
        {"status":"visit","id":"X"},
        {"status":"rest","from":"11:00","to":"11:10","label":"휴식","fixed":True},
        {"status":"visit","id":"Y","wait_min":7}]
    row = mode(case,"P")["mode_summary"]
    assert row["wait_min"] == 7 and row["rest_min"] == 10 and row["buffer_min"] == 5
    assert row["free_min"] == row["longest_free_min"] == 90


def test_m08_requested_sleep_return_and_checkout():
    case = night()
    late = itinerary([stop("food",60,True)],"11:30","18:00")["days"][0]
    late.update(day_index=2,date="2030-05-16",sleep_until="13:00",start_after="15:00")
    leave = itinerary([stop("jog",40,True),stop("lunch",55,True)],"08:00","14:00")["days"][0]
    leave.update(day_index=3,date="2030-05-17",slots=[
        {"status":"visit","id":"jog"},
        {"status":"check","fixed":True,"place_id":"room","label":"호텔 체크아웃","from":"11:00","to":"11:30"},
        {"status":"visit","id":"lunch"}])
    case["days"] += [late,leave]
    case["stop_ids"] += ["food","jog","lunch"]
    _, day2, day3 = mode(case,"P")["days"]
    assert day2["slots"][0]["from"] == "15:00"
    assert day2["mode_summary"]["window_min"] == 180
    assert day3["mode_summary"]["places"] == 2
    assert day3["mode_summary"]["wait_min"] == 30
    assert [leg["to_id"] for leg in day3["legs"]] == ["room","lunch"]


def test_m09_unknown_vs_estimated():
    case = fixture()
    day = case["days"][0]
    row = mode(case,"P",facts({}))["mode_summary"]
    assert row["travel_min"] is None and row["free_min"] is None and row["travel_m"] is None
    for i,s in enumerate(day["stops"]):
        s["place"].update(lat=37.5+i*.001,lon=127.0)
    estimated = mode(case,"P",facts({}))["mode_summary"]
    assert estimated["travel_min"] > 0 and estimated["travel_m"] is None
    assert estimated["straight_m"] > 0 and estimated["status"] == "estimated"
    day["mode"]="transit"
    assert mode(case,"P",facts({}))["mode_summary"]["travel_min"] is None
    day["stops"][0].pop("duration_min")
    assert mode(case,"P")["mode_summary"]["visit_min"] is None


@pytest.mark.parametrize("at, conflict",[("12:30",True),("14:00",False),("15:01",True)])
def test_m10_break_last_entry(at,conflict):
    case = itinerary([stop("entry",60,True,at)])
    case["days"][0]["stops"][0]["place"]["opening_windows"]=[
        {"open":"10:00","close":"13:00"}, {"open":"14:00","close":"18:00","last_entry":"15:00"}]
    assert (mode(case,"J")["mode_summary"]["status"] == "conflict") == conflict


@pytest.mark.parametrize("rank",[1,2,3])
def test_m11_m12_roundtrip_uses_same_candidate(rank):
    case = dict(night(),rank=rank)
    baseline = deepcopy(case)
    runs = [mode(case,s) for s in ["P","J","P&J","P"]]
    assert all(r["rank"] == rank and r["stop_ids"][-1] == "dance" for r in runs)
    assert runs[0] == runs[-1] and baseline == case


def test_m13_explicit_addition_exclusion_and_free_gap():
    case = itinerary([stop("selected",45,True),stop("flex",90),stop("new",60,True,"19:30")],"15:00","21:00")
    case["days"][0]["fixed_free"]=[{"from":"17:00","to":"19:00"}]
    for s in plan.DENSITY:
        out = mode(case,s)
        assert "selected" in out["stop_ids"] and "new" in out["stop_ids"] and "removed" not in out["stop_ids"]
        assert any(r["status"] == "free" and r["from"] <= "17:00" and r["to"] >= "19:00"
                   for r in out["days"][0]["slots"])


def test_m14_protect_unknown_legacy():
    case = {"days":[{"stops":[{"place":{"id":"legacy"}}]}], "stop_ids":["legacy"]}
    for style in plan.DENSITY:
        actual = mode(case,style)
        assert actual["days"][0]["stops"] == case["days"][0]["stops"]
        assert actual["mode_summary"]["status"] == "unknown"
        assert "style" not in case


@pytest.mark.parametrize("count",[1,2,3,7])
def test_m15_m16_target_day_only_and_consistent_totals(count):
    days = []
    for index in range(1,count+1):
        row = itinerary([stop(f"place{index}",60,True),stop(f"extra{index}",60)])["days"][0]
        row.update(day_index=index,date=str(date(2030,5,14)+timedelta(days=index)))
        days.append(row)
    case = {"days":days, "stop_ids":[s["place"]["id"] for d in days for s in d["stops"]]}
    prior = mode(case,"P")
    days[-1]["stops"][1]["required"] = True
    after = mode(case,"P")
    assert prior["days"][:-1] == after["days"][:-1]
    assert after["mode_summary"]["places"] == len(after["stop_ids"]) == count+1
    assert after["mode_summary"]["window_min"] == 480*count
    assert after["mode_summary"]["free_min"] == sum(d["mode_summary"]["free_min"] for d in after["days"])


def test_m07_select_long_block_over_short_fragments():
    ids = list("abcdefghij")
    case = itinerary([stop(pid,15,True) for pid in ids],"10:00","15:57")
    # 이동 8분+완충 5분을 제외하면, 열 번의 방문 사이에 각 10분씩 흩어진다.
    day = case["days"][0]
    day["window_end"] = plan.clock(600+10*15+9*(13+10))
    day["slots"] = [{"status":"visit","id":pid,"from":plan.clock(600+i*38),"to":plan.clock(615+i*38),
                     "flexible_time":True} for i,pid in enumerate(ids)]
    p = mode(case,"P")["mode_summary"]
    middle = mode(case,"P&J")["mode_summary"]
    assert p["free_min"] == middle["free_min"] == 90
    assert p["longest_free_min"] == 90 and middle["longest_free_min"] == 10


def test_same_hotel_return_has_common_horizon_when_final_stop_changes():
    case = itinerary([stop("experience",60,True),stop("optional",50)])
    case["days"][0]["stay_over"] = "hotel"
    case["days"].append(dict(day_index=2,stops=[stop("hotel",30,True)]))
    case["stop_ids"].append("hotel")
    paths = facts({("experience","hotel"):(700,16),("experience","optional"):(450,7),("optional","hotel"):(150,3)})
    p, j = [mode(case,s,paths)["days"][0] for s in ["P","J"]]
    assert p["mode_summary"]["window_min"] == j["mode_summary"]["window_min"] == 488
    assert p["mode_summary"]["return_min"] == 21 and j["mode_summary"]["return_min"] == 8
    assert p["legs"][-1]["from_id"] == "experience" and j["legs"][-1]["from_id"] == "optional"


def test_no_checkout_destination_is_not_a_direct_route():
    case = itinerary([stop("run",30,True),stop("lunch",60,True)])
    case["days"][0]["slots"] = [{"status":"visit","id":"run"},
        {"status":"check","label":"호텔 체크아웃","fixed":True,"from":"11:00","to":"11:30"},
        {"status":"visit","id":"lunch"}]
    day = mode(case,"J")["days"][0]
    assert day["mode_summary"]["travel_min"] is None and day["mode_summary"]["free_min"] is None
    assert day["mode_summary"]["wait_min"] == 30
    assert all(l["status"]=="unknown" and l["directions_url"] is None for l in day["legs"])


def test_067_flexible_clock_uses_only_supported_proposal():
    case = itinerary([stop("museum",60,True), stop("coffee",45)])
    day = case["days"][0]
    day.pop("window_start")
    day.pop("window_end")
    assert mode(case,"P")["mode_summary"]["status"] == "unknown"
    for item in day["stops"]:
        item["place"]["hours"] = "10:00~16:00"
    p, j = [mode(case,s) for s in ("P","J")]
    assert p["stop_ids"] == ["museum"] and j["stop_ids"] == ["museum","coffee"]
    assert p["mode_summary"]["window_min"] == j["mode_summary"]["window_min"] == 118
    assert p["mode_summary"]["free_min"] == 58
    assert "제안" in p["mode_summary"]["notes"][0]
    day["date"] = None
    assert mode(case,"P")["mode_summary"]["status"] == "unknown"


def test_next_day_departure_preserves_sleep_and_counts_hotel_transfer():
    # 숙소 출발을 첫 장소 도착으로 오해하면 숙소에서 걸어가는 시간만큼 자유시간이 부풀려진다.
    case = night()
    case["days"].append(dict(day_index=2, date="2030-05-16", sleep_until="13:00", start_after="15:00",
                             window_end="17:00", stops=[stop("market",60,True)],
                             slots=[dict(status="visit",label="방문",id="market",**{"from":"15:00","to":"16:00"})]))
    case["stop_ids"].append("market")
    for style in ("P","P&J","J"):
        d = mode(case,style)["days"][1]
        assert d["origin_id"] == d["legs"][0]["from_id"] == "room"
        assert d["legs"][0]["to_id"] == "market"
        assert d["mode_summary"]["start"] == "15:00"
        assert d["mode_summary"]["free_min"] == 120-60-8-5


def test_return_trip_cannot_occupy_protected_time_after_midnight():
    case = night()
    case["days"][0]["fixed_free"] = [{"from":"다음 날 00:21","to":"다음 날 00:32"}]
    for style in ("P","P&J","J"):
        proposal = mode(case,style)
        assert proposal["mode_summary"]["status"] == "conflict"
        assert any("비워 둔 시간" in s for s in proposal["mode_summary"]["notes"])
        assert proposal["stop_ids"] == case["stop_ids"]
