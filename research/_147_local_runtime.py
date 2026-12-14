"""11-W/Y. 설치된 로컬 4B만 격리해 호출하고 로딩·토큰·지연과 실패를 기록한다.
07/01 ollama_openllm.py 16~32행 messages·options와 141의 설치 파일 확인 방식을 쓴다.
"""
import os
import socket
import shutil
import subprocess
import json
import time
import math
from pathlib import Path
from http.client import HTTPConnection,HTTPException
from statistics import median
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import psutil
from ._141_local_check import installed, NAME, BASE
from ._116_partial_intent import ROOT, read, write_new, file_sha

OUT=ROOT/"data/processed/phase11-vz"
WORK=ROOT/".verification/phase11-vz"
HERE=Path(__file__).parent
STARTER="오늘은 약속 전에 수첩을 사려고 해요."
MODEL_OPTIONS=dict(num_ctx=4096,seed=42,temperature=0)
clock=time.perf_counter


def stats(values):
    """p95는 작은 표본에서도 관측값을 돌려주도록 오름차순 ceil(0.95×건수)번째를 쓴다."""
    if not values:
        return dict(n=0)
    x=sorted(values)
    return dict(n=len(x),median=median(x),p95=x[math.ceil(len(x)*.95)-1],maximum=x[-1])


def request(port,path,body=None,timeout=15):
    """[변경 이유] 자동 모델 받기·프록시·리디렉션 없이 지정한 루프백 포트의 JSON 한 건만 받는다."""
    if path not in ("version","show","ps","chat"):
        raise ValueError("unsupported endpoint")
    conn=HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        conn.request("POST" if body else "GET","/api/"+path,json.dumps(body).encode() if body else None,
                     {"Content-Type":"application/json"})
        r=conn.getresponse()
        if r.status!=200:
            raise RuntimeError(f"http_{r.status}")
        return json.loads(r.read())
    finally:
        conn.close()


def memory(port,proc):
    """상주 모델 크기는 Ollama ps, 시스템과 전용 서버 프로세스의 작업 집합은 psutil로 구분한다."""
    sizes=[m['size_vram'] for m in request(port,"ps")["models"] if m["name"]==NAME]
    parent=psutil.Process(proc.pid)
    rss=0
    for p in [parent,*parent.children(recursive=True)]:
        try:
            rss+=p.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return dict(vram_mib=sum(sizes)/2**20,rss_mib=rss/2**20,system_used_mib=psutil.virtual_memory().used/2**20)


@contextmanager
def isolated():
    """임시 홈과 비어 있는 포트로 전용 프로세스만 소유한다. 기존 서버나 모델 파일은 정리하지 않는다."""
    check=installed()
    exe=shutil.which("ollama")
    if not exe:
        raise FileNotFoundError("Ollama")
    home=WORK/"ollama"
    home.mkdir(parents=True,exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port=probe.getsockname()[1]
    env={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","PATH","WINDIR","COMSPEC","PATHEXT","PROGRAMFILES","PROGRAMDATA")}
    env.update(USERPROFILE=str(home),HOME=str(home),TEMP=str(home),TMP=str(home),LOCALAPPDATA=str(home),
               OLLAMA_HOST=f"127.0.0.1:{port}",OLLAMA_MODELS=str(BASE),OLLAMA_NO_CLOUD="1",OLLAMA_NOPRUNE="1",
               OLLAMA_NUM_PARALLEL="1")
    ready=False
    start=clock()
    proc=subprocess.Popen([exe,"serve"],cwd=home,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(45):
            if proc.poll() is not None:
                raise RuntimeError("서버 종료")
            try:
                version=request(port,"version",timeout=5)
                ready=True
                break
            except OSError:
                time.sleep(.2)
        if not ready:
            raise TimeoutError("서버 준비 실패")
        report=dict(start_ms=1000*(clock()-start),files=check,version=version,tag=NAME,
                    details=request(port,"show",dict(model=NAME))["details"],preload=memory(port,proc))
        yield port,proc,report
    finally:
        if proc.poll() is None:
            try:
                if ready:
                    request(port,"chat",dict(model=NAME,messages=[],keep_alive=0,stream=False),timeout=15)
            except (OSError,HTTPException,ValueError,RuntimeError):
                pass
            finally:
                proc.terminate()
                proc.wait(timeout=15)
        if installed()!=check:
            raise ValueError("설치 모델 지문 불일치")


def chat(port,turns,schema=None,timeout=15):
    """[추가 개념] 구조화 요청의 형식과 답변 생성은 별도다. 처리 시간·입출력 토큰만 진단에 사용한다."""
    start=clock()
    limit=320 if schema else 100
    body=dict(model=NAME,messages=turns,stream=False,think=False,keep_alive="15m",
              options=dict(**MODEL_OPTIONS,num_predict=limit))
    if schema:
        body["format"]=schema
    # 템플릿 여유를 남긴 보수적 UTF-8 바이트 상한이다. 오래된 제약을 조용히 잘라내지 않는다.
    if sum(len(x["content"].encode()) for x in turns)+limit+256>MODEL_OPTIONS["num_ctx"]:
        raise ValueError("context_budget")
    res=request(port,"chat",body,timeout)
    reply=res["message"]["content"].strip()
    if res["model"]!=NAME or not res["done"] or not reply:
        raise ValueError("empty_or_incomplete")
    return reply,dict(ms=(clock()-start)*1000,load_ms=res.get("load_duration",0)/1e6,
                      prompt=res.get("prompt_eval_count"),generated=res.get("eval_count"),cap=res.get("done_reason")=="length")


def probe(port,proc,report):
    msg=[dict(role="user",content=STARTER)]
    def once(i):
        start=clock()
        try:
            _,meta=chat(port,msg,timeout=240 if not i else 15)
            return meta
        except (OSError,ValueError,RuntimeError,HTTPException) as e:
            return {"error":type(e).__name__,"ms":(clock()-start)*1000}
    report["cold"]=once(0)
    if "error" in report["cold"]:
        raise RuntimeError(report["cold"]["error"])
    report["loaded"]=memory(port,proc)
    report["sequential"]=[once(i) for i in range(1,11)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        report["concurrent"]=list(pool.map(once,range(1,7)))
    time.sleep(8)
    report["idle8"]=once(11)
    # 실제 소켓 타임아웃을 한 번만 일으킨다. 자동 재시도하지 않고 정상 응답 여부를 별도로 본다.
    try:
        chat(port,msg,timeout=.001)
        report["short_timeout"]="completed"
    except OSError as e:
        report["short_timeout"]=type(e).__name__
    report["recovered"]=once(12)
    return report


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/"runtime.json").exists():
        raise FileExistsError("기존 기록 보호")
    with isolated() as (port,proc,report):
        print("runtime ready",report["version"],flush=True)
        write_new(OUT/"runtime.json",probe(port,proc,report))
        print("probe ready",report["cold"],flush=True)
        # 기준과 코드가 모두 고정된 경우에만 실험을 진행한다. 개발 대기 시간에도 상한을 둔다.
        for _ in range(720):
            if (OUT/"lock.json").is_file():
                from ._150_compare_context import run
                run(port,proc)
                break
            time.sleep(1)
    try:
        request(port,"version",timeout=1)
        stopped=False
    except OSError:
        stopped=True
    write_new(OUT/"closed.json",dict(unavailable=stopped,sha_verified=True))
