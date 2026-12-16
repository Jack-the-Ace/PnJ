"""격리 회원의 실제 36문항 제출 → 공개 A~F 발화·가중치 비교 → 재현 가능한 JSON·그래프.

01_Python/01_basic.py의 딕셔너리 순회, 08/02 langgraph_conditional_edge.py의
상태별 분기를 참고했다. 고정 개발 예문만 기록하고 실회원 자료는 사용하지 않는다.
"""
import asyncio
import hashlib
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend._003_assessments import QUESTIONNAIRE
from backend._004_main import app
from backend._053_tourism_mcp import RECOMMENDATION_CATALOG, read_places
from backend._054_tourism_graph import TourismRequest
from backend._062_recommendation_graph import GRAPH, run_recommendations

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://localhost:5173"
PROFILES = {"explorer": {"E4": 5, "O4": 5, "O2": 4, "O5": 4}, "slower": {"E4": 1, "O4": 3, "O2": 4, "O5": 4}}
ART = "예술 작품의 제작 과정과 작가의 생각을 알아보며 전시를 보고 싶어."
CASES = [
    ("A0", "explorer", "조용히 쉬고 싶어.", "combined"),
    ("A1", "explorer", "피곤하고 조용히 쉬고 싶어.", "combined"),
    ("A2/B1", "explorer", "활기차고 새로운 경험을 하고 싶어.", "combined"),
    ("B2", "slower", "활기차고 새로운 경험을 하고 싶어.", "combined"),
    ("C", "slower", "평소 조용한 활동을 선호하지만 오늘은 춤추고 싶어.", "combined"),
    ("D", "slower", "", "combined"),
    ("E1", "slower", "클럽은 싫고 조용한 실내에서 쉬고 싶어.", "combined"),
    ("E2", "slower", "춤은 추고 싶지만 술은 마시기 싫어.", "combined"),
    ("F1", "explorer", ART, "current"), ("F2", "explorer", ART, "profile"), ("F3", "explorer", ART, "combined"),
]


def enroll(client, alias, targets):
    """정방향·역방향을 맞춰 합성 응답 36개를 제출하고 서버가 계산한 프로필을 비교에 쓴다."""
    password = "SyntheticStudy2026!"
    signed = client.post("/api/register", json={"email": f"phase8-{alias}@example.com", "nickname": alias,
                         "gender": "other", "age": 30, "country": "KR", "region": "서울",
                         "password": password, "password_confirm": password})
    signed.raise_for_status()
    draft = signed.json()["draft"]
    answers = []
    for q in QUESTIONNAIRE["questions"]:
        value = targets.get(q["trait_id"], 3)
        answers.append({"id": q["id"], "value": 6 - value if q["reverse"] else value})
    completed = client.post(f"/api/assessments/{draft['id']}/complete",
                            json={"revision": draft["revision"], "position": 35,
                                  "version": draft["version"], "answers": answers})
    completed.raise_for_status()
    return client.get("/api/me").json()["latest"]["scores"]


def compare():
    output = ROOT / ".verification/phase8"
    output.mkdir(parents=True, exist_ok=True)
    # MCP와 같은 공개 목록으로 출처를 대조한다. 별도 보완한 관악구 후보도 재실행 때 검사한다.
    catalog = {p.id: p.model_dump() for p in read_places(RECOMMENDATION_CATALOG)}
    public_report = {"catalog_sha256": hashlib.sha256(RECOMMENDATION_CATALOG.read_bytes()).hexdigest(),
                     "effective_catalog_sha256": hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest(),
                     "effective_catalog_count": len(catalog),
                     "profiles": {}, "cases": []}
    with tempfile.TemporaryDirectory(dir=output) as directory, patch.dict(os.environ, {
        "PNJ_DB_PATH": str(Path(directory) / "comparison.sqlite3"), "PNJ_ORIGINS": ORIGIN, "PNJ_COOKIE_SECURE": "false",
    }), TestClient(app, headers={"Origin": ORIGIN}) as explorer, TestClient(app, headers={"Origin": ORIGIN}) as slower:
        clients = {"explorer": explorer, "slower": slower}
        for alias, client in clients.items():
            public_report["profiles"][alias] = enroll(client, alias, PROFILES[alias])
        for label, alias, question, mode in CASES:
            profile = public_report["profiles"][alias]
            if mode == "combined":
                response = clients[alias].post("/api/recommendations", json={"text": question})
                response.raise_for_status()
                result = response.json()
            else:
                result = asyncio.run(run_recommendations(TourismRequest(text=question), profile, mode))
            if result["status"] == "unavailable":
                raise RuntimeError(f"{label} 관광 MCP 조회 실패: {result['failure']}")
            assert 0 < len(result["recommendations"]) <= 3 and all(not call["failure"] for call in result["retrieval"])
            output_rows = []
            for rec in result["recommendations"]:
                p = rec["place"]
                source = catalog[p["id"]]
                assert rec["plan"]["stop_ids"] == [p["id"]] and p["source_url"] == source["source_url"]
                assert p["activities"] == source["activities"] and source["activity_basis"]
                components = rec["trace"]["components"]
                if rec["score"] is not None:
                    assert abs(sum(x["contribution"] for x in components.values()) - rec["score"]) < 1e-8
                expected = {"A0": "휴식", "A1": "휴식", "A2/B1": "체험", "B2": "체험", "C": "춤",
                            "E1": "휴식", "E2": "춤", "F1": "전시", "F2": "전시", "F3": "전시"}.get(label)
                if expected:
                    assert expected in source["activities"]
                if label == "E1":
                    assert source["indoor"] is True and rec["trace"]["rules"]["avoided"]["클럽"] == "clear"
                if label == "E2":
                    assert "음주 없는 활동" in source["activities"] and rec["trace"]["rules"]["avoided"]["음주"] == "clear"
                output_rows.append({"rank": rec["rank"], "name": p["name_ko"], "id": p["id"],
                                    "activities": p["activities"], "activity_basis": p["activity_basis"],
                                    "source": p["source_url"], "score": rec["score"], "trace": rec["trace"],
                                    "checks": rec["checks"], "conditional": rec["conditional"]})
            entry = {"case": label, "profile": alias, "question": question, "mode": mode,
                     "semantic": result["semantic_status"], "calls": result["retrieval"],
                     "eligible": result["eligible_count"], "excluded": result["excluded_counts"], "top": output_rows}
            public_report["cases"].append(entry)
            print(label, [row["name"] for row in output_rows], flush=True)
    (output / "comparison.json").write_text(json.dumps(public_report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "graph.mmd").write_text(GRAPH.get_graph().draw_mermaid(with_styles=False), encoding="utf-8")


if __name__ == "__main__":
    compare()
