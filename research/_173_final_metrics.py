"""격리 검증에서 얻은 공개 사례별 API 응답 → 코스 비교표·계산 근거·발표용 그림.
[수업 기반] 03/02 데이터분석 및 시각화.ipynb 23·24셀의 pandas 집계와 matplotlib 막대.
[PnJ 적용] 회원·검수 DB를 열지 않는다. 기존 실행 산출물이 없는 환경에서 과거 값을 재구성하지 않는다.
"""
import json
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".verification/phase11-final"
OUTPUT = ROOT / "data/processed/phase11-final"


def summarize(name, response):
    """원점수와 실제 일차별 근거를 분리한다. 연박은 첫날의 호텔 ID 한 번만 센다."""
    for section in ("options", "related", "discovery"):
        for i, course in enumerate(response[section], 1):
            fit = course["personalization"]
            value = fit["score"]
            dates = []
            for day in course["days"]:
                stops = day["stops"]
                dates.append({"day": day["day_index"], "date":day["date"], "names":[s["place"]["name_ko"] for s in stops],
                              "ids":[s["place"]["id"] for s in stops], "stay":day.get("stay"),
                              "anchors":[s["place"]["id"] for s in stops if s["role"] == "anchor"]})
            yield {"run":name,"section":section,"order":i,"days":dates,"score":value,
                   "display":"미산출" if value is None else f"{value*100:.2f}%",
                   "notes":course.get("checks",[]), "personalization":fit}


def overlap(rows):
    """일차 쌍의 분모와 방문 수의 분모는 다르다. 첫 등장 다음부터 센 방문 수와 세 쌍의 같은 날을 비교한다."""
    ids = [ident for row in rows for day in row["days"] for ident in day["ids"]]
    pairs = [(d,e) for a,b in combinations(rows, 2) for d,e in zip(a["days"], b["days"])]
    return {"반복 방문":len(ids)-len(set(ids)), "총 방문":len(ids),
            "같은 일차":sum(bool(a["ids"]) and a["ids"] == b["ids"] for a,b in pairs), "비교 일차":len(pairs)}


def chart(pairs):
    plt.rcParams["font.family"] = "Malgun Gothic"
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    for ax, (field, base) in zip(axes, [("반복 방문","총 방문"), ("같은 일차","비교 일차")]):
        ratios = pairs[field] / pairs[base] * 100
        bars = ax.barh(pairs.index, ratios, color=["#ad6035","#036653"], height=.48)
        ax.invert_yaxis()
        ax.set_xlim(0, 100)
        ax.set_title(field + " 비율", pad=16, fontsize=14)
        ax.bar_label(bars, labels=[f" {a}/{b}  ({v:.1f}%)" for a,b,v in zip(pairs[field], pairs[base], ratios)], padding=3)
        ax.set_xticks([0,25,50,75,100], ["0%","25%","50%","75%","100%"])
        ax.spines[["left","right","top"]].set_visible(False)
        ax.tick_params(length=0, pad=8)
    fig.suptitle("서울 3일 여행  |  동점 코스 3개의 방문지 중복\n2026.12.15–17   ·   기분, 활동, 프로필 모두 미입력", fontsize=15)
    fig.supxlabel("반복 방문은 전체 중 첫 등장 이후의 방문 수, 같은 일차는 두 코스의 당일 장소와 순서가 모두 같은 경우예요.", fontsize=10)
    fig.savefig(OUTPUT/"overlap.png", dpi=155)
    plt.close(fig)


def run():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    data, plans = {}, []
    for path in sorted(SOURCE.glob("*.json")):
        if not path.name.startswith(("before-", "after-", "rank-final-", "confirm-", "last-", "checked-")):
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        if not all(key in record for key in ("options","related","discovery","state")):
            continue
        data[path.stem] = {k:record.get(k) for k in ("status","message","state","retrieval","day_decisions","travel_notes")}
        plans.extend(summarize(path.stem, record))
    # 자동 산출물이다. 응답의 원본과 직접 작성한 개발 문항은 수정하지 않는다.
    if not all(label in data for label in ("before-open","after-open")):
        raise ValueError("수정 전후 격리 측정 파일이 모두 필요합니다.")
    table = pd.DataFrame(plans)
    table.groupby(["run","section"]).size().unstack(fill_value=0).reindex(sorted(data), fill_value=0).to_csv(OUTPUT/"section-counts.csv",encoding="utf-8-sig")
    (OUTPUT/"course-audit.json").write_text(json.dumps({"runs":data, "plans":plans},ensure_ascii=False,indent=2),encoding="utf-8")
    pairs = pd.DataFrame([overlap([r for r in plans if r["run"]==version+"-open" and r["section"]=="options"])
                          for version in ("before","after")], index=["수정 전","수정 후"])
    print(pairs)
    chart(pairs)


if __name__ == "__main__":
    run()
