"""날짜별 후보 → 직접·유사·발견 여행의 적합도순 조합. 외부 API와 회원 DB는 사용하지 않는다.

[수업 기반] 01_Python/01_basic.py 92~105행의 평균·정렬. 필수 조건은 067·073이 검사한다.
"""
from fractions import Fraction
from heapq import heappop, heappush, merge
from itertools import product

from ._061_personalization import fit_order


def mean_fit(scores):
    """[추가 개념] 저장된 수치의 정확한 평균으로 비교한다. 부동소수점 덧셈의 반올림이 동점 순서를 바꾸지 않게 한다."""
    return sum(map(Fraction, scores)) / len(scores) if scores else None


def overlap_cost(part, day_index, selected):
    """[PnJ 적용] 앞 카드와 동점인 하루 후보만 비교할 때 쓸 겹침 수를 구한다."""
    ids = set(part["stop_ids"])
    anchors = [s["place"] for s in part["days"][0]["stops"] if s["role"] == "anchor"]
    previous_ids = {pid for course in selected for pid in course["stop_ids"]}
    previous_days = [course["days"][day_index] for course in selected]
    same_day = sum(ids == {s["place"]["id"] for s in day["stops"]} for day in previous_days)
    # 같은 시설 안의 여러 활동을 전부 별도 일정처럼 세지 않는다. 핵심 장소의 공개 활동 묶음만 대조한다.
    past = [s["place"] for course in selected for day in course["days"]
            for s in day["stops"] if s["role"] == "anchor"]
    repeated = sum(p["id"] in {other["id"] for other in past} for p in anchors)
    activity_sets = [set(other.get("activities") or []) for other in past]
    same_program = sum(bool(p.get("activities")) and set(p["activities"]) in activity_sets for p in anchors)
    return repeated, len(previous_ids & ids), same_day, same_program


def trip_order(parts, penalties=None, offset=0):
    """빈 날과 미산출 점수는 평균에서 뺀다. 동점은 조건 근거, 앞 카드와 겹치는 정도, ID 순서로 결정한다."""
    visits = [p for p in parts if p is not None]
    scores = [p["personalization"]["score"] for p in visits if p["personalization"]["score"] is not None]
    priority = tuple(sum(p["personalization"]["priority"][i] for p in visits) for i in range(3))
    ids = tuple(tuple(p["stop_ids"]) if p else () for p in parts)
    # [추가 개념] 점수에 감점을 섞지 않고 정렬 키를 왼쪽부터 비교한다.
    # 겹침은 이미 고른 카드에 대해서만 일차별로 미리 계산해 더하므로 아래 큐의 정렬 순서가 유지된다.
    ties = [penalties[i, day] for i, day in enumerate(ids, offset) if day] if penalties else []
    overlap = tuple(map(sum, zip(*ties)))
    return fit_order(mean_fit(scores)), priority, overlap, tuple(not day for day in ids), ids


def one_grid(days, penalties=None):
    """[추가 개념] 우선순위 큐에서 바로 다음 조합만 꺼낸다. 한 순위 뒤의 날짜별 후보는 앞 후보를 앞서지 않는다."""
    def entry(indices):
        parts = tuple(day[i] for day, i in zip(days, indices))
        return trip_order(parts, penalties), indices, parts

    queue = [entry((0,) * len(days))]
    while queue:
        order, indices, parts = heappop(queue)
        yield order, parts
        for axis, index in enumerate(indices):
            if index + 1 < len(days[axis]):
                neighbor = (*indices[:axis], index + 1, *indices[axis+1:])
                heappush(queue, entry(neighbor))
            # 각 좌표는 첫 번째 0이 아닌 축에서만 되돌아온다. 같은 조합을 두 번 큐에 넣지 않는다.
            if index:
                break


def ordered_choices(daily, flexible, kinds, budget, selected=()):
    """점수 유무와 활동 일치 유형별로 나누고, 가능한 조합을 공통 점수순으로 한 건씩 반환한다."""
    layouts = [daily]
    if flexible:
        layouts = [[values if j == i else [None] for j in range(len(daily))]
                   for i, values in enumerate(daily) if any(p is not None for p in values)]
    penalties = {}
    if selected and len(daily) > 1 and not flexible:
        penalties = {(i, tuple(p["stop_ids"])): overlap_cost(p, i, selected)
                     for i, rows in enumerate(daily) for p in rows if p}
    streams = []
    for layout in layouts:
        grouped = []
        for i, candidates in enumerate(layout):
            groups = {}
            for part in candidates:
                kind = part.get("match_kind", "direct") if part else "free"
                # 이 그룹 안에서는 평균의 분모가 고정되므로 일차별 정렬이 여행 전체에도 성립한다.
                key = kind, part is not None and part["personalization"]["score"] is not None
                groups.setdefault(key, []).append(part)
            grouped.append([(key[0], sorted(values, key=lambda p: trip_order([p], penalties, i)))
                            for key, values in groups.items()])
        for groups in product(*grouped):
            categories = {kind for kind, _ in groups} - {"free"}
            kind = "discovery" if "discovery" in categories else "nearby" if "nearby" in categories else "direct"
            if not categories or kind not in kinds:
                continue
            days = [rows for _, rows in groups]
            if budget is not None and sum(min(p["cost"]["known_won"] if p else 0 for p in rows)
                                          for rows in days) > budget:
                continue
            streams.append(one_grid(days, penalties))
    # 각 그룹의 다음 후보 하나씩만 비교한다. 호출자는 필요한 코스 수를 확보하면 열거를 끝낸다.
    return merge(*streams, key=lambda item: item[0])
