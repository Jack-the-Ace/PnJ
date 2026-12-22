"""344. 013의 임시 회원과 07/01 ollama_openllm.py 16~28. 실제 004 API에서 고정 대화 4개를 끝까지 입력한다.
합성 사용자 발화 외에 모델 답변은 이전 정답으로 교체하지 않는다. 각 길이당 한 흐름의 통합 점검이다.
"""
import http.client
import json
import os
import re
import sys
import time
from collections import Counter
from statistics import median
from research import _326_rapport_data as d, _338_rapport_compare as ev


def runtime():
    c=http.client.HTTPConnection('127.0.0.1',11434,timeout=10)
    try:
        c.request('GET','/api/ps')
        values=json.loads(c.getresponse().read(65536))['models']
        return [dict(context=x.get('context_length'),bytes=x['size_vram'],sha=x['digest'])for x in values
                if x['name']=='qwen3.5:4b' and x['digest'].startswith('d8b0f5e9760c')]
    finally:
        c.close()


def run(tag):
    lab=d.OUT/'lab'
    db=lab/'.test-data'/('series-'+tag+'.sqlite3')
    assert not db.exists() and not (lab/'.env').exists() and lab.resolve()==lab
    os.environ.update(PNJ_DB_PATH=str(db),PNJ_WEATHER_ENABLED='0',PNJ_ORIGINS='http://localhost:5173',
                      PNJ_COOKIE_SECURE='false',PNJ_DAILY_MODEL='on')
    dest=d.OUT/tag
    dest.mkdir()
    sys.path.insert(0,str(lab))
    os.chdir(lab)
    from tests._013_test_api import TestClient,app,ORIGIN,enroll
    from backend import _320_daily as service
    assert d.sha(lab/'backend/_320_daily.py')==d.sha(d.ROOT/'backend/_320_daily.py')
    scores=[]
    examples=[]
    frames=ev.fixed()
    with TestClient(app,headers={'Origin':ORIGIN}) as client,(dest/'turns.jsonl').open('x',encoding='utf8') as f:
        enroll(client)
        def snapshot():
            return [client.get('/api/'+k).json()for k in ('plans','me','me/avatar')]
        start=snapshot()
        for key in [4,15,19,32]:
            case=frames[key-1]
            s={}
            for j,text in enumerate([p[0] for p in case['turns']]+[case['query']],1):
                t=time.perf_counter()
                res=client.post('/api/daily',json=dict(text=text,context=s,lang='ko',local=True))
                elapsed=time.perf_counter()-t
                assert res.status_code==200
                answer=res.json()
                s=answer.pop('context')
                item=dict(key=key,j=j,text=text,ms=round(1000*elapsed,3),notes=len(s['notes']),**answer)
                print(json.dumps(item,ensure_ascii=False),file=f,flush=True)
                examples.append(item)
            scores.append(ev.observe(case,answer['message'],elapsed,game=s['game']))
            assert j==case['n']
        assert snapshot()==start
    times=[x['ms'] for x in examples if x['engine']=='qwen']
    result=dict(n=len(examples),frozen=d.sha(d.OUT/'long-eval.json'),runtime=runtime(),limit=service._limit(),
        window=service._window(),models=Counter(x['engine']for x in examples),retry=sum(x['retry'] for x in examples),
        exact_repeat=sum(a['message']==b['message'] and a['key']==b['key'] for a,b in zip(examples,examples[1:])),
        no_plan_or_profile_write=True,median_qwen_ms=median(times)if times else None,first_qwen_ms=times[0]if times else None,final=scores)
    d.write(dest/'series.json',result)
    print('calls',len(examples),'cues',sum(t['cue']for t in scores),result['models'])


if __name__=='__main__':
    assert re.fullmatch('[a-zA-Z0-9-]+',sys.argv[1])
    run(sys.argv[1])

