"""공개 공감 진단문 18개를 로컬 Qwen에 보내 실제 생성문·지연을 연구 폴더에 저장한다.

[수업 기반] 07/01 ollama_openllm.py 16~31행의 messages/options, 02/02_langchain.py
19~22행의 system/human 역할 분리. 입력은 094의 합성 문장, 출력은 사람 평가 전의 실험 기록이다.
"""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from research._094_phase11_empathy import PROBES


ROOT = Path(__file__).resolve().parents[1] / "data/models/phase11"
SERVER = "http://127.0.0.1:11434"
MODEL = "qwen3:1.7b"
DIGEST = "8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7"
SYSTEM = (
    "You are a companion listening to a user. Reply only with one or two short, natural sentences "
    "in the language they used. For Korean use polite conversational 해요체, not 반말 or 합니다체. "
    "For English use friendly, respectful conversational English. Acknowledge only what was said. "
    "Keep the owner and time of each feeling intact. If a feeling is unclear, allow uncertainty. "
    "Do not invent events, identity, diagnosis, intimacy or promises. Do not offer travel plans. "
    "Avoid generic praise, unnecessary advice, and questions unless needed. No analysis or headings."
)
OPTIONS = {"num_gpu": 0, "num_thread": 2, "temperature": 0, "seed": 100, "num_ctx": 1024, "num_predict": 96}
LOCALIZED = {
    "ko": (
        "한국어 여행 동반자로서 사용자에게 직접 답장을 쓰세요. 대화체 존댓말로 자연스러운 한두 문장만 "
        "쓰세요. 상대가 직접 말한 상황·감정·바람을 잘 듣고 짧게 받아 주세요. 타인의 이야기나 과거 "
        "감정을 현재 사용자의 마음으로 바꾸지 마세요. 언급하지 않은 사실, 친밀한 관계, 진단이나 "
        "약속을 만들지 마세요. 조언, 여행 계획, 형식 설명, 말머리 없이 바로 답하세요."
    ),
    "en": (
        "Write your reply in English. You are a kind travel companion listening to someone. Respond "
        "directly in one or two courteous, conversational sentences. Acknowledge their stated situation, "
        "feelings or wishes without parroting. Preserve who felt what and when. Leave unclear feelings "
        "open. Avoid advice, diagnoses, promises, claims of intimacy, invented facts and itineraries."
    ),
}


class NoRedirect(HTTPRedirectHandler):
    # [추가 개념] 외부 호스트로의 리디렉션이 오면 요청을 거부하여 예문은 루프백 안에서만 처리한다.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api(opener, path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(SERVER + "/api/" + path, data=data, headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=120) as response:
        return json.load(response)


def run(output, prompt_mode="shared"):
    """모델 목록·지문·상주 장치를 확인한다. 회원 원문이나 외부 자료를 입력받는 경로는 없다."""
    if output.exists():
        raise FileExistsError("기록이 이미 있어요. 새로운 실행명을 입력해 주세요.")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    model = next((item for item in api(opener, "tags")["models"] if item["name"] == MODEL), None)
    if not model or model["digest"] != DIGEST:
        raise ValueError("실험과 같은 로컬 모델 지문을 확인하지 못했어요.")
    loaded = [item for item in api(opener, "ps")["models"] if item["name"] == MODEL]
    if any(item["size_vram"] > 0 for item in loaded):
        raise RuntimeError("다른 작업에서 이 모델을 GPU로 사용 중이에요.")
    metadata = api(opener, "show", {"model": MODEL})["details"]
    rows = []
    for lang, probes in PROBES.items():
        for index, probe in enumerate(probes, 1):
            started = perf_counter()
            result = api(opener, "chat", {
                "model": MODEL, "stream": False, "think": False, "keep_alive": "1m", "options": OPTIONS,
                "messages": [{"role": "system", "content": SYSTEM if prompt_mode == "shared" else LOCALIZED[lang]},
                             {"role": "user", "content": probe}],
            })
            elapsed = perf_counter() - started
            resident = next(item for item in api(opener, "ps")["models"] if item["name"] == MODEL)
            if resident["size_vram"] or resident["digest"] != model["digest"]:
                raise RuntimeError("모델 장치·지문이 바뀌어 실험을 중단했어요.")
            rows.append({"id": f"{lang}-{index}", "text": probe, "response": result["message"]["content"],
                         "seconds": elapsed, "done_reason": result.get("done_reason"),
                         "tokens": result["eval_count"], "load_seconds": result["load_duration"] / 1e9,
                         "vram_bytes": resident["size_vram"], "resident_bytes": resident["size"]})
    report = {"model": MODEL, "digest": DIGEST, "details": metadata, "prompt_mode": prompt_mode,
              "system": SYSTEM if prompt_mode == "shared" else LOCALIZED, "options": OPTIONS,
              "training_updates": 0, "provenance": "094 AI-authored development probes",
              "median_seconds": median(r["seconds"] for r in rows), "responses": rows}
    # 실험 중 오류가 발생하면 불완전한 결과가 성공 기록을 대체하지 않도록 마지막에 공개한다.
    ROOT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ROOT) as temp:
        staged = Path(temp) / output.name
        staged.mkdir()
        (staged / "responses.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        staged.rename(output)
    print(MODEL, len(rows), output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="empathy-qwen-v1")
    parser.add_argument("--prompt", choices=("shared", "localized"), default="shared")
    args = parser.parse_args()
    if not args.run or args.run in {".", ".."} or Path(args.run).name != args.run:
        parser.error("프로젝트 연구 경로 안의 새 실행 이름을 사용해 주세요.")
    run(ROOT / args.run, args.prompt)
