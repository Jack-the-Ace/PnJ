"""[수업 기반] 07_오픈소스 LLM 파인튜닝/01 ollama_openllm.py 14~33행의 messages·options.
[PnJ 적용] 개발 회귀 전용. 사전 동결한 합성 대화와 공개 QA → 엔진별 턴·비용 기록.
[변경 이유] 유료·외부 API나 회원 세션을 쓰지 않고 이 프로세스에서 연 로컬 서버만 호출한다.
한 실행에는 엔진 하나만 사용한다. 비교할 때 출력은 서로 다른 새 파일에 쓴다.
"""
import argparse
import ctypes
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import socket
import statistics
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".verification" / "cozy-companion-followup"
EVAL = WORK / "eval"
FROZEN = {
    "frozen": "ed73cbbfe6caef8e43aa3e0a1441babc468a00f89801e928db921303144c59bd",
    "fresh": "c4f1d0d327c3a356591b6ec95d988cf11af70c711b917992d94d361ab116820a",
}
MODELS = ("qwen3:1.7b", "qwen3.5:4b")
HF_ENGINE = "hf-qwen3-1.7b"
OPTIONS = {"num_ctx": 2048, "num_predict": 140, "temperature": 0, "seed": 37}
SYSTEM = (
    "당신은 짧은 수다를 나누는 한국어 대화 상대예요. 이번 질문에 맞춰 친근한 해요체 한두 문장으로 "
    "구체적으로 먼저 답하세요. 게임을 그만두고 다른 얘기를 꺼내면 즉시 전환하세요. 생략된 말은 "
    "앞선 사용자 발화와 정정을 보고 이해하세요. 이미 받은 조건을 되묻지 말고 필요한 질문만 한 번에 "
    "하나씩 하세요. 요청하지 않은 심리 추측, 허위 정보는 피하세요. 실시간 시세와 재고는 모른다고 "
    "말하세요. 도구 호출, 여행 계획 조회, 편집, 저장은 할 수 없어요."
)


def memory_kib():
    """비교 프로세스 자체의 최대 RSS. Ollama 하위 프로세스 적재량은 /api/ps로 별도 측정."""
    if os.name != "nt":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # PROCESS_MEMORY_COUNTERS의 첫 DWORD 두 개 다음 PeakWorkingSetSize 필드만 읽는다.
    counters = ctypes.create_string_buffer(8 + 8 * ctypes.sizeof(ctypes.c_size_t))
    if ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), counters, ctypes.sizeof(counters)):
        return ctypes.c_size_t.from_buffer(counters, 8).value // 1024
    return None


class Local:
    """기존 서버 간섭 방지. Ollama 보유 목록에 있는 설치본에만 통신한다."""
    def __init__(self, model):
        if model not in MODELS:
            raise ValueError("이 비교에 허용되지 않은 모델")
        self.model = model
        self.facts = {}

    def call(self, name, payload=None, timeout=240):
        # 147의 루프백 전용 전송 방식으로 프록시 및 원격 리디렉션을 사용하지 않는다.
        data = None if payload is None else json.dumps(payload).encode()
        conn = HTTPConnection(self.host, timeout=timeout)
        try:
            conn.request("POST" if payload else "GET", f"/api/{name}", data, {"Content-Type": "application/json"})
            result = conn.getresponse()
            if result.status != 200:
                raise OSError("로컬 추론 응답 실패", result.status)
            return json.loads(result.read())
        finally:
            conn.close()

    def start(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.host = f"127.0.0.1:{sock.getsockname()[1]}"
        home = EVAL / "local"
        home.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items() if k.upper() in (
            "SYSTEMROOT", "PATH", "WINDIR", "COMSPEC", "PATHEXT", "PROGRAMFILES", "PROGRAMDATA")}
        env.update(USERPROFILE=str(home), HOME=str(home), TEMP=str(home), TMP=str(home),
                   LOCALAPPDATA=str(home), OLLAMA_MODELS=str(Path.home() / ".ollama/models"),
                   OLLAMA_NOPRUNE="1", OLLAMA_HOST=self.host, OLLAMA_NO_CLOUD="1",
                   OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1")
        self.proc = subprocess.Popen(["ollama", "serve"], cwd=home, env=env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # 환경 변수 등은 출력하지 않는다. 실패·준비 여부만 실행기에 남긴다.
        def diagnostics():
            for raw in self.proc.stderr:
                line = raw.decode("utf-8", errors="replace")
                if "server config" in line or "env=" in line:
                    continue
                for key in ("level=ERROR", "level=WARN", "starting runner", "runner started",
                            "offloaded", "model weights", "CUDA error", "out of memory"):
                    if key in line:
                        print(key, flush=True)
        threading.Thread(target=diagnostics, daemon=True).start()
        for _ in range(80):
            if self.proc.poll() is not None:
                raise RuntimeError("격리 Ollama 시작 실패")
            try:
                self.verify_local()
                return
            except OSError:
                time.sleep(0.25)
        raise TimeoutError("로컬 모델 목록 확인 실패")

    def verify_local(self):
        tags = self.call("tags", timeout=2)["models"]
        tag = next((x for x in tags if x["name"] == self.model), None)
        if not tag:
            raise LookupError("로컬 모델이 없습니다")
        self.facts = dict(digest=tag["digest"], disk=tag["size"], details=tag["details"],
                          options=OPTIONS, prompt=SYSTEM, version=self.call("version"))

    def chat(self, turns):
        payload = dict(model=self.model, messages=turns, stream=False, think=False,
                       options=OPTIONS, keep_alive="60s")
        obj = self.call("chat", payload, timeout=240 if len(turns) == 2 else 30)
        if not obj.get("done") or obj.get("model") != self.model:
            raise ValueError("모델명 또는 생성 완료 여부 불일치")
        if not obj.get("message", {}).get("content", "").strip():
            raise ValueError("빈 답변")
        return dict(message=obj["message"]["content"].strip(),
                    reason=obj.get("done_reason"), tokens=obj.get("eval_count"),
                    input_tokens=obj.get("prompt_eval_count"),
                    load_ns=obj.get("load_duration"))

    def close(self):
        if hasattr(self, "proc") and self.proc.poll() is None:
            try:
                if self.facts:
                    self.call("generate", dict(model=self.model, keep_alive=0, stream=False), timeout=5)
            except (OSError, ValueError, HTTPException):
                pass
            finally:
                self.proc.terminate()
                self.proc.wait(timeout=10)


class TransformersLocal:
    """132의 실제 연구 베이스를 로컬 파일로 불러온다. 의도·공감 전용 어댑터는 쓰지 않는다."""

    def start(self):
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        revision = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
        source = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3-1.7B/snapshots" / revision
        if not source.is_dir() or not torch.cuda.is_available():
            raise RuntimeError("로컬 Qwen 원본과 CUDA가 필요합니다.")
        start = time.perf_counter()
        torch.cuda.reset_peak_memory_stats()
        self.tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True)
        self.model = AutoModelForCausalLM.from_pretrained(source, local_files_only=True,
                                                         dtype=torch.float16, device_map="cuda").eval()
        torch.cuda.synchronize()
        self.facts = dict(revision=revision, options=OPTIONS, prompt=SYSTEM, torch=torch.__version__,
                          transformers=transformers.__version__, dtype="float16",
                          startup_s=time.perf_counter() - start)
        print("로컬 모델 적재 완료", flush=True)

    def chat(self, turns):
        encoded = self.tokenizer.apply_chat_template(turns, add_generation_prompt=True,
                                                     enable_thinking=False, return_tensors="pt")
        k = encoded.shape[-1]
        if k + OPTIONS["num_predict"] > OPTIONS["num_ctx"]:
            raise ValueError("입력 맥락 상한 초과")
        with self.torch.inference_mode():
            ids = self.model.generate(input_ids=encoded.to("cuda"),
                                      attention_mask=self.torch.ones_like(encoded, device="cuda"),
                                      max_new_tokens=OPTIONS["num_predict"], do_sample=False,
                                      top_p=None, temperature=None, top_k=None,
                                      pad_token_id=self.tokenizer.pad_token_id)[0, k:]
        reply = self.tokenizer.decode(ids, skip_special_tokens=True).strip()
        if not reply:
            raise ValueError("빈 답변")
        self.facts["peak_cuda_bytes"] = self.torch.cuda.max_memory_allocated()
        reason = "length" if len(ids) == OPTIONS["num_predict"] else "stop"
        return dict(message=reply, input_tokens=k, tokens=len(ids), reason=reason)

    def close(self):
        if hasattr(self, "model"):
            del self.model


def with_recovery(engine, history, fallback):
    """로컬 생성의 실패가 기본 대화까지 막지 않는지를 격리 실험에서 확인한다."""
    try:
        return engine.chat(history)
    except (ValueError, LookupError, OSError, HTTPException) as exc:
        return dict(message=fallback["message"], error=type(exc).__name__)


def failures(module):
    from unittest.mock import Mock
    sample = "안녕하세요!"
    baseline = module.respond(module.Message(text=sample))
    local = Local(MODELS[0])
    local.call = Mock(return_value=dict(models=[]))
    try:
        local.verify_local()
    except LookupError as exc:
        local.call.side_effect = exc
    else:
        raise AssertionError("설치되지 않은 모델이 허용됐습니다.")
    events = {}
    for expected in ["LookupError", "TimeoutError", "ValueError"]:
        if expected == "TimeoutError":
            local.call.side_effect = TimeoutError()
        if expected == "ValueError":
            local.call.side_effect = None
            local.call.return_value = dict(message=dict(content=" "), model=local.model, done=True)
        ret = with_recovery(local, [dict(role="user", content=sample)], baseline)
        assert ret["message"] == baseline["message"] and ret.get("error") == expected
        events[expected] = ret
    return events


def compare(engine, frozen, output, module, local, digest, limit):
    costs, duplicates, loaded = [], 0, []
    # 시간이 긴 추가 연구만 대화 단위로 제한한다. 일부만 실행했을 때는 공개 사례를 합치지 않는다.
    cases = frozen["blind"] + frozen["public"] if limit is None else frozen["blind"][:limit]
    for case in cases:
        history = [dict(role="system", content=SYSTEM)]
        context, previous = {}, ""
        for number, text in enumerate(case["turns"], 1):
            # [추가 개념] API 직렬화와 같은 형식으로 문맥을 이어간다. 생성형은 자신의 답을 참조한다.
            history.append(dict(role="user", content=text))
            start = time.perf_counter_ns()
            result = module.respond(module.Message(text=text, context=context))
            context = result["context"]
            if local:
                # 비교 시간은 모델 요청부터 답 반환까지. 장애 대비 대체 응답 생성은 제외.
                start = time.perf_counter_ns()
                result = with_recovery(local, history, result)
            costs.append((time.perf_counter_ns() - start) / 1e6)
            duplicates += int(previous == result["message"])
            previous = result["message"]
            history.append(dict(role="assistant", content=previous))
            row = dict(id=case["id"], turn=number, text=text, ms=costs[-1], result=result)
            print(json.dumps(row, ensure_ascii=False), file=output, flush=True)
            if local and "error" in result:
                raise RuntimeError("로컬 추론 실패. 해당 턴의 대체 결과까지만 기록합니다.")
            if isinstance(local, Local) and number == 1:
                loaded.extend(local.call("ps")["models"])
        print(case["id"], len(costs), round(costs[-1], 3), flush=True)
    return dict(engine=engine, frozen=digest, n=len(costs), first_ms=costs[0],
                median_ms=statistics.median(costs), max_ms=max(costs),
                p95_ms=sorted(costs)[(95 * len(costs) - 1) // 100],
                max_rss_kib=memory_kib(), duplicate=duplicates,
                max_loaded_bytes=max((r["size"] for r in loaded), default=None),
                max_vram_bytes=max((r["size_vram"] for r in loaded), default=None),
                local=local.facts if local else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("before", "off", "on", *MODELS, HF_ENGINE))
    parser.add_argument("label", help="새 결과 이름(한 경로 구성 요소)")
    parser.add_argument("--set", choices=list(FROZEN), default="frozen")
    parser.add_argument("--limit", type=int, choices=range(1, 21), help="사전 고정 세트 앞에서부터 실행할 대화 수")
    args = parser.parse_args()
    if not args.label.replace("-", "").replace("_", "").isalnum():
        parser.error("결과 이름은 한 경로 구성 요소여야 합니다.")
    payload = (EVAL / f"{args.set}.json").read_bytes()
    if hashlib.sha256(payload).hexdigest() != FROZEN[args.set]:
        raise ValueError("고정 대화와 채점 기준을 확인하세요")
    base = WORK / "original" if args.engine == "before" else ROOT
    os.environ["PNJ_DB_PATH"] = str(EVAL / "isolated.sqlite3")
    if args.engine != "on":
        os.environ["PNJ_TOPIC_MODEL"] = "off"
    else:
        os.environ.pop("PNJ_TOPIC_MODEL", None)
    sys.path.insert(0, str(base))
    from backend import _267_companion as module
    assert Path(module.__file__).resolve().parent == base / "backend"
    local = Local(args.engine) if args.engine in MODELS else None
    if args.engine == HF_ENGINE:
        local = TransformersLocal()
    try:
        with (EVAL / f"{args.label}.jsonl").open("x", encoding="utf-8") as stream:
            if local:
                local.start()
            stats = compare(args.engine, json.loads(payload), stream, module, local,
                            FROZEN[args.set], args.limit)
        stats["sha267"] = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
        for prefix in ("_278_", "_283_"):
            for path in (base / "backend").glob(prefix + "*.py"):
                stats[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        stats["simulated_failures"] = failures(module)
        with (EVAL / f"{args.label}.json").open("x", encoding="utf-8") as stream:
            json.dump(stats, stream, ensure_ascii=False, indent=2)
    finally:
        if local:
            local.close()


if __name__ == "__main__":
    main()
