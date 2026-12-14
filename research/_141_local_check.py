"""추가 비교. 공개·합성 문장만 로컬 4B에 보내고 원문 응답과 소요 시간을 저장한다.
02/02_langchain.py 19~23행의 역할 분리와 132의 원문 프롬프트 그대로. Ollama 실행기까지 달라진다.
"""
import json
import os
import shutil
import socket
import subprocess
import time
from http.client import HTTPConnection
from pathlib import Path
from statistics import median
from ._132_empathy_generate import OUT, ROOT, inputs, messages, file_sha, write_new, read, protocol

NAME="qwen3.5:4b"
BASE=Path.home()/".ollama/models"
MANIFEST=BASE/"manifests/registry.ollama.ai/library/qwen3.5/4b"


def installed():
    """받기 명령 없이 기존 파일 크기와 공식 매니페스트의 내용 지문을 대조한다."""
    info=read(MANIFEST)
    result={MANIFEST.name:file_sha(MANIFEST)}
    for node in [info["config"],*info["layers"]]:
        digest=node["digest"]
        path=BASE/"blobs"/digest.replace(":","-")
        if not path.is_file() or path.stat().st_size!=node["size"] or "sha256:"+file_sha(path)!=digest:
            raise RuntimeError("미확보 또는 손상된 모델입니다.")
        result[path.name]=node["size"]
    return result


def call(port,endpoint,body=None):
    # [추가 개념] 외부 프록시·리디렉션을 따르지 않는 루프백 연결로 요청 하나와 JSON 한 건을 대응시킨다.
    session=HTTPConnection("127.0.0.1",port,timeout=180)
    try:
        session.request("POST" if body else "GET","/api/"+endpoint,
                        json.dumps(body).encode() if body else None,{"Content-Type":"application/json"})
        reply=session.getresponse()
        if reply.status!=200:
            raise RuntimeError(f"로컬 추론 실패 {reply.status}")
        return json.loads(reply.read())
    finally:
        session.close()


def run(port,item,history):
    turns=messages(item["text"],item["history"] if history else [])
    start=time.perf_counter()
    res=call(port,"chat",dict(model=NAME,messages=turns,stream=False,think=False,
              options=dict(temperature=0,num_predict=80,num_ctx=2048,seed=42)))
    if not res["done"] or res["model"]!=NAME:
        raise ValueError("로컬 모델 응답 확인 필요")
    return dict(id=item["id"],reply=res["message"]["content"].strip(),ms=1000*(time.perf_counter()-start),
                limit=res["done_reason"]=="length",length=res["eval_count"])


def main():
    data=inputs()
    if read(OUT/"protocol.json")!=protocol(data):
        raise ValueError("문장과 원문 프롬프트를 고정한 후 실행하세요.")
    check=installed()
    exe=shutil.which("ollama")
    if not exe or (OUT/"F.json").exists():
        raise RuntimeError("로컬 설치와 기존 결과를 확인하세요.")
    work=ROOT/".verification/phase11-qu/ollama"
    work.mkdir(parents=True,exist_ok=True)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port=probe.getsockname()[1]
    # 전용 임시 홈과 빈 포트를 쓴다. 외부 연결과 모델 정리를 끄고 사용자 서버에는 관여하지 않는다.
    env={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","PATH","WINDIR","COMSPEC","PATHEXT","PROGRAMFILES","PROGRAMDATA")}
    env.update(USERPROFILE=str(work),HOME=str(work),TEMP=str(work),TMP=str(work),LOCALAPPDATA=str(work),
               OLLAMA_HOST=f"127.0.0.1:{port}",OLLAMA_MODELS=str(BASE),OLLAMA_NO_CLOUD="1",OLLAMA_NOPRUNE="1")
    # 구동 실패 원인 확인용. 사용자 입력과 앱 환경을 쓰지 않고 격리된 서버의 기본 처리 로그만 로컬에 둔다.
    log=(work/"startup.log").open("ab")
    child=subprocess.Popen([exe,"serve"],cwd=work,env=env,stdout=subprocess.DEVNULL,stderr=log,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(60):
            if child.poll() is not None:
                raise RuntimeError("격리 서버 시작 실패")
            try:
                version=call(port,"version")
                break
            except OSError:
                time.sleep(.25)
        else:
            raise TimeoutError("로컬 실행기 준비 시간 초과")
        meta=call(port,"show",dict(model=NAME))
        first=run(port,next(x for x in data if x["id"]=="D01"),True)
        print("warmup ms",first["ms"],flush=True)
        size=next(x["size_vram"] for x in call(port,"ps")["models"] if x["name"]==NAME)
        for name in ("F","F0"):
            if (OUT/(name+".json")).exists():
                continue
            records=[]
            for x in data:
                if name=="F" or x["history"]:
                    records.append(run(port,x,name=="F"))
                    if len(records)%10==0:
                        print(name,len(records),records[-1]["ms"],flush=True)
            samples=[r["ms"] for r in records if r["id"] in ("D01","D02","D03")]
            write_new(OUT/(name+".json"),dict(rows=records,version=version,details=meta["details"],files=check,
                      vram_mib=size/2**20,median_ms=median(samples) if samples else None,
                      code=file_sha(Path(__file__)),protocol=file_sha(OUT/"protocol.json")))
            print(name,len(records),size/2**20,samples,flush=True)
    finally:
        if child.poll() is None:
            try:
                call(port,"chat",dict(model=NAME,messages=[],keep_alive=0,stream=False))
            finally:
                child.terminate()
                child.wait(timeout=15)
        log.close()
    if installed()!=check:
        raise ValueError("비교한 로컬 모델 지문이 바뀌었습니다.")


if __name__=="__main__":
    main()
