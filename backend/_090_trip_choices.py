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


def trip_order(parts):
    """빈 날과 미산출 점수는 평균에서 뺀다. 동점은 기존 우선순위, 일차별 장소 ID 순서로 결정한다."""
    visits = [p for p in parts if p is not None]
    scores = [p["personalization"]["score"] for p in visits if p["personalization"]["score"] is not None]
    priority = tuple(sum(p["personalization"]["priority"][i] for p in visits) for i in range(3))
    ids = tuple(tuple(p["stop_ids"]) if p else () for p in parts)
    return fit_order(mean_fit(scores)), priority, ids


def one_grid(days):
    """[추가 개념] 우선순위 큐에서 바로 다음 조합만 꺼낸다. 한 순위 뒤의 날짜별 후보는 앞 후보를 앞서지 않는다."""
    def entry(indices):
        parts = tuple(day[i] for day, i in zip(days, indices))
        return trip_order(parts), indices, parts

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


def ordered_choices(daily, flexible, kinds, budget):
    """점수 유무와 활동 일치 유형별로 나누고, 가능한 조합을 공통 점수순으로 한 건씩 반환한다."""
    layouts = [daily]
    if flexible:
        layouts = [[values if j == i else [None] for j in range(len(daily))]
                   for i, values in enumerate(daily) if any(p is not None for p in values)]
    streams = []
    for layout in layouts:
        grouped = []
        for candidates in layout:
            groups = {}
            for part in candidates:
                kind = part.get("match_kind", "direct") if part else "free"
                # 이 그룹 안에서는 평균의 분모가 고정되므로 일차별 정렬이 여행 전체에도 성립한다.
                key = kind, part is not None and part["personalization"]["score"] is not None
                groups.setdefault(key, []).append(part)
            grouped.append([(key[0], sorted(values, key=lambda p: trip_order([p])))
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
            streams.append(one_grid(days))
    # 각 그룹의 다음 후보 하나씩만 비교한다. 호출자는 필요한 코스 수를 확보하면 열거를 끝낸다.
    return merge(*streams, key=lambda item: item[0])
