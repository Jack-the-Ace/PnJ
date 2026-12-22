"""330. 325의 고정 합성 사례를 같은 순서로 재생. 041 재로딩, 07/01 ollama_openllm 16~28행.
자동 측정은 표면 관측치다. 별도로 판독한 자연스러움·허위 추가와 구분한다. 실회원·여행 접근 없음.
"""
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

from research import _326_rapport_data as d


def history(case):
    # 이전 챗봇의 맞거나 틀린 응답이 다음 모델에 힌트로 들어가지 않게 중립적으로 고정한다.
    rows=[]
    for turn in case['turns'][:-1]:
        rows.extend([turn,'하루 종일 음악 듣기와 하루 종일 그림 그리기, 어느 쪽이에요?' if '밸런스'in turn else '듣고 있어요.'])
    return rows+[case['turns'][-1]]


def measure(case,reply,elapsed,**extra):
    cues=case['cues'].split(',')
    normalized=d.normal(reply)
    words=[s.strip() for s in re.split(r'[.!?\n]+',reply) if len(d.normal(s))>3]
    ok=all(re.search('(죠|요|니다|까요|예요|세요|네요|데요)[~… ]*$',s) for s in words) and bool(words)
    return dict(id=case['id'],goal=case['goal'],turns=case['turns'],message=reply,seconds=elapsed,
                cue=any(all(t in reply for t in k.split('+')) for k in cues),
                polite=bool(ok),question='?' in reply,
                repeat=bool(re.search('(.{3,})'+r'\1{2,}',normalized)),**extra)


def benchmark(tag,send,cases):
    out=d.OUT/tag
    out.mkdir()
    stats=[]
    with (out/'results.jsonl').open('x',encoding='utf8') as f:
        for case in cases:
            result=send(case)
            stats.append(result)
            print(json.dumps(result,ensure_ascii=False),file=f,flush=True)
    times=[t['seconds'] for t in stats]
    meta=dict(eval_sha=d.sha(d.EVAL),pid=os.getpid(),n=len(stats),first=times[0],
              warm_median=statistics.median(times[1:]),warm_p95=sorted(times[1:])[int(.95*(len(times)-1))],
              duplicate=len(stats)-len({d.normal(r['message']) for r in stats}),
              **{k:sum(x[k]for x in stats)for k in ('cue','polite','question','repeat')})
    d.write(out/'surface.json',meta)
    print(tag,meta,flush=True)
    return out


def local(name,tag,cases,run):
    from research import _327_rapport_lora as q
    start=time.perf_counter()
    q.setup()
    net=q.load_net()
    tok=q.base.tokenizer_for_base()
    path=d.OUT/run
    meta=json.loads((path/'config.json').read_bytes())
    final=json.loads((path/'final.json').read_bytes())
    ref=meta['source']
    selected=None
    if name=='old':
        selected=d.OLD/'adapter'
        assert d.sha(selected/'adapter_model.safetensors')==json.loads((d.OLD/'metrics.json').read_bytes())['adapter']['adapter_model.safetensors']
    if name in ('new','last'):
        seen=final['best_step'] if name=='new' else final['seen']
        selected=next(p.parent for p in sorted(path.glob(f'step-{seen:05d}*/done.json'),reverse=True))
        assert d.sha(selected/'adapter_model.safetensors')==json.loads((selected/'done.json').read_bytes())['weights']
    if selected is not None:
        net=q.base.attach_adapter(net,selected)
    elapsed=time.perf_counter()-start

    def send(case):
        reply,t,n=q.infer(net,tok,history(case))
        return measure(case,reply,t,tokens=n)

    # 첫 토큰 준비가 검증 손실로 이미 끝나지 않게 순서를 고정한다.
    out=benchmark(tag,send,cases)
    rows=d.fetch(d.OUT/ref,['validation','test'])
    measured={k:q.score(net,tok,[q.encode(tok,r)for r in rr],meta['bs'])for k,rr in rows.items()}
    record=dict(load_sec=elapsed,revision=q.base.REVISION,origin=name,pid=os.getpid(),
                weights=d.sha(selected/'adapter_model.safetensors') if selected else None,
                path=selected.relative_to(d.ROOT).as_posix() if selected else None,
                peak=q.torch.cuda.max_memory_allocated(),loss=measured,counts={k:len(x) for k,x in rows.items()})
    if name in ('new','last'):
        old=next(it['loss'] for it in final['scores'] if it['seen']==seen)
        record['reload_delta']=abs(measured['validation']-old)
        assert record['reload_delta']<.01
    d.write(out/'reload.json',record)
    print(record,flush=True)


def ollama(tag,cases):
    import http.client
    def request(url,obj=None):
        conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=100)
        try:
            conn.request('GET' if obj is None else 'POST',url,None if obj is None else json.dumps(obj),{'Content-Type':'application/json'})
            resp=conn.getresponse()
            assert resp.status==200
            return json.loads(resp.read(1024*256))
        finally:
            conn.close()
    info=next(x for x in request('/api/tags')['models'] if x['name']=='qwen3.5:4b')
    assert info['digest'].startswith('d8b0f5e9760c')
    resident=any(m.get('name')==info['name'] for m in request('/api/ps')['models'])

    def send(case):
        messages=[dict(role='system',content=d.SYSTEM)]
        messages.extend(dict(role='assistant' if i%2 else 'user',content=s) for i,s in enumerate(history(case)))
        start=time.perf_counter()
        obj=request('/api/chat',dict(model=info['name'],messages=messages,stream=False,think=False,keep_alive='4m',
                                     options=dict(seed=327,num_ctx=1536,num_predict=64,temperature=0)))
        return measure(case,obj['message']['content'].strip(),time.perf_counter()-start,
                       tokens=obj['eval_count'],load_sec=obj['load_duration']/1e9)
    out=benchmark(tag,send,cases)
    d.write(out/'engine.json',dict(sha=info['digest'],residentAtStart=resident,version=request('/api/version')))


def rules(tag,cases):
    from backend import _320_daily as service
    def send(case):
        state={}
        for text in case['turns']:
            start=time.perf_counter()
            result=service.respond(service.Message(text=text,context=state,local=False))
            state=result['context']
        return measure(case,result['message'],time.perf_counter()-start,choices=result['choices'],
                       engine=result['engine'],draft=bool(result['draft']),game=state['game'])
    benchmark(tag,send,cases)


def inputs():
    assert d.sha(d.EVAL).upper()==(d.OUT/'고정.sha256').read_text(encoding='utf-8-sig').strip()
    return json.loads(d.EVAL.read_bytes())['cases']


if __name__=='__main__':
    name,tag,*run=sys.argv[1:]
    assert re.fullmatch('[a-z0-9-]+',tag)
    cases=inputs()
    if name in ('base','old','new','last'):
        local(name,tag,cases,run[0] if run else 'rapport01')
    else:
        {'ollama':ollama,'rules':rules}[name](tag,cases)

