"""343. 041의 체크포인트 검사와 01/01_basic.py 69~83. 승인된 연구 산출물만 프로젝트 안으로 이중 보관한다.
기존 가중치는 열람 및 대조만 한다. 회원 DB, 검수 원문, 학습 문장, 가상환경은 복사하지 않는다.
"""
import json
from pathlib import Path
import shutil
import sys
from research import _326_rapport_data as d, _328_qwen35_files as q4
from research import _342_rapport_report as stats

DEST=d.ROOT/'data/models/research-03/candidates'
RUNS=['rapport01','long01','q4trial01']


def copy(src,relative):
    target=DEST/relative
    assert src.is_file() and not src.is_symlink() and target.resolve().is_relative_to(DEST)
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        with src.open('rb') as f, target.open('xb') as new:
            shutil.copyfileobj(f,new,1024*1024)
    assert d.sha(src)==d.sha(target),relative


def materialize():
    assert DEST.resolve()==DEST
    paths=['4b-hashes.json','split03/split.json','split03/counts.json','length03/real.json',
        'length03/length.json','long01/plan.json','rapport01/config.json','q4trial01/reload.json',
        'long-01/reload.json','short-01/reload.json','long-eval.json','고정.sha256','long.sha256',
        'acts01/train.json','audit01/overlap.json','source01.json']
    for p in paths:
        copy(d.OUT/p,p)
    for f in (d.OUT/'sessions02').glob('*.json'):
        copy(f,Path('sessions02')/f.name)
    for name in RUNS:
        state=stats.read(name+'/final.json')
        root=d.OUT/name
        sub=root/state['folder']
        assert d.sha(sub/'adapter_model.safetensors')==state['weights']
        conf=json.loads((sub/'adapter_config.json').read_bytes())
        assert conf['base_model_name_or_path'].startswith('Qwen/')
        for src in (sub/'adapter_config.json',sub/'adapter_model.safetensors',root/'final.json',*root.glob('loss-*.jsonl')):
            copy(src,Path(name)/src.name)
    # 02 A의 별도 보존 목록 외에, 이 폴더에는 옵티마이저가 없는 추론용 후보만 둔다.
    env=stats.read('before.json')
    target=DEST/'runtime.json'
    if not target.exists():
        d.write(target,dict(env=env['env'],packages=env['packages'],cuda=env['gpu'],driver=env['nvidia_driver'],
            framework4={'transformers':'5.8.0','huggingface-hub':'1.13.0'},hf4=q4.WEIGHTS.relative_to(d.ROOT).as_posix(),
            hf1_revision=stats.read('rapport01/config.json')['revision'],purpose='개인 PC 오프라인 연구만. 제품 자동 적용 금지.'))
    print('후보와 분할 설정 검증 완료')


def manifest(folder):
    expected=stats.read('4b-hashes.json')
    assert set(expected)==set(q4.FILES)
    paths=[]
    for k in expected:
        f=q4.WEIGHTS/k
        assert d.sha(f)==expected[k]
        paths.append(('공식 4B',f,expected[k]))
    for p in DEST.rglob('*'):
        if p.is_file():
            paths.append(('연구용 후보와 설정',p,d.sha(p)))
    active=d.ROOT/'data/models/daily/acts-03.json'
    assert d.sha(active)==stats.read('acts01/train.json')['sha']
    paths.append(('제품 분류기',active,d.sha(active)))
    # 학습 재개용. 완료된 후보 사본과 별도 경로이므로 필요 용량에도 포함한다.
    for sub in RUNS:
        for p in (d.OUT/sub).rglob('*'):
            if p.is_file():
                paths.append(('체크포인트와 로그',p,d.sha(p)))
    assert len(paths)==len({str(p) for _,p,_ in paths})
    stats.table(folder/'백업핵심파일.csv',['구분','절대경로','PnJ 기준 상대경로','바이트','SHA256'],
                [(k,str(p),p.relative_to(d.ROOT).as_posix(),p.stat().st_size,h)for k,p,h in paths])
    for group in dict.fromkeys(k for k,p,h in paths):
        print(group,len([k for k,p,h in paths if k==group]),sum(p.stat().st_size for k,p,h in paths if k==group))


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    folder=d.OUT/sys.argv[1]
    folder.mkdir()
    materialize()
    manifest(folder)

