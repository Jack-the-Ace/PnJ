"""328. 허가된 별도 4B 연구용 원본 취득. 공식 리비전과 파일명만 허용, 프로젝트 경로에만 기록.
[추가 개념] 대용량 모델은 041의 파일 지문 대조와 326의 기존 파일 보존 원칙을 적용한다.
"""
from pathlib import Path
import hashlib
import json
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'.verification/second-03'
REV = '851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a'
WEIGHTS = ROOT/'data/models/research-03/Qwen3.5-4B'/REV
FILES = ('LICENSE','config.json','tokenizer_config.json','chat_template.jinja','merges.txt','vocab.json',
         'tokenizer.json','model.safetensors.index.json','preprocessor_config.json','video_preprocessor_config.json',
         'model.safetensors-00001-of-00002.safetensors','model.safetensors-00002-of-00002.safetensors')


def fetch(info):
    WEIGHTS.mkdir(parents=True,exist_ok=True)
    assert WEIGHTS.resolve()==WEIGHTS
    meta={x['rfilename']:x for x in info['siblings']}
    hashes={}
    for name in FILES:
        f=WEIGHTS/name
        x=meta[name]
        size=x['size']
        assert f.resolve()==f
        for attempt in range(6):
            start=f.stat().st_size if f.exists() else 0
            if start==size:
                break
            assert 0<=start<size
            req=urllib.request.Request(f'https://huggingface.co/Qwen/Qwen3.5-4B/resolve/{REV}/{name}',
                headers={'Range':f'bytes={start}-'} if start else {})
            try:
                with urllib.request.urlopen(req,timeout=70) as src:
                    if start and (src.status!=206 or not src.headers.get('Content-Range','').startswith(f'bytes {start}-')):
                        raise OSError('partial unsupported')
                    with f.open('ab' if start else 'xb') as dst:
                        while chunk:=src.read(2**21):
                            assert dst.tell()+len(chunk)<=size
                            dst.write(chunk)
                if f.stat().st_size==size:
                    break
            except (OSError,EOFError) as e:
                print(name,attempt,type(e).__name__,getattr(e,'code',None),flush=True)
                time.sleep(2+attempt)
        assert f.stat().st_size==size,name
        with f.open('rb') as r:
            h=hashlib.file_digest(r,'sha256').hexdigest()
        if 'lfs' in x:
            assert h==x['lfs']['sha256']
        else:
            assert hashlib.sha1(f'blob {size}\0'.encode()+f.read_bytes()).hexdigest()==x['blobId']
        hashes[name]=h
        print(name,size,'ok',flush=True)
    manifest=OUT/'4b-hashes.json'
    if manifest.exists():
        assert json.loads(manifest.read_bytes())==hashes
    else:
        with manifest.open('x') as f:
            json.dump(hashes,f,indent=1)


if __name__=='__main__':
    info=json.loads((OUT/'repo4.json').read_bytes())
    assert info['sha']==REV
    fetch(info)

