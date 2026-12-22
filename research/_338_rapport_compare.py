"""338. 330의 같은 한국어 36문항과 333의 32개 고정 대화. 041의 분리 재로딩과 07/01 Ollama 호출.
첫 응답과 일반 응답을 구별하며, 긴 사례는 같은 과거 기록 뒤 마지막 사용자 요청 한 번만 모델에 채점한다.
"""
from collections import Counter
import http.client
import json
import os
import re
import statistics
import sys
import time

from research import _326_rapport_data as d
from research import _330_rapport_eval as ev


def fixed():
    assert (d.OUT/'long.sha256').read_text(encoding='utf-8-sig').strip()==d.sha(d.OUT/'long-eval.json')
    return json.loads((d.OUT/'long-eval.json').read_bytes())


def context(case):
    return [s for pair in case['turns'] for s in pair]+[case['query']]


def observe(row,msg,t,**kw):
    return dict(id=row['id'],n=row['n'],kind=row['kind'],reply=msg,sec=t,
                cue=bool(re.search(row['yes'],msg)) and not re.search(row['no'],msg),
                disallowed=bool(re.search(row['no'],msg)),**kw)


def record(where,send):
    rows=[]
    with (where/'memory.jsonl').open('x',encoding='utf8')as f:
        for item in fixed():
            ob=send(item)
            print(json.dumps(ob,ensure_ascii=False),file=f,flush=True)
            rows.append(ob)
    print(where.name,'recall cue',sum(x['cue'] for x in rows),flush=True)


def hf(name,tag):
    from research import _327_rapport_lora as q, _334_long_data as raw, _335_context_probe as long
    start=time.perf_counter()
    four=name in ('hf4','hf4plus')
    if four:
        from research import _332_rapport_4b as qt
        net,tok=qt.load()
    else:
        q.setup()
        net=q.load_net()
        tok=q.base.tokenizer_for_base()
    adapter=None
    folder={'short':'rapport01','long':'long01','hf4plus':'q4trial01'}.get(name)
    if folder:
        run=d.OUT/folder
        saved=json.loads((run/'final.json').read_bytes())
        assert os.getpid()!=saved['pid']
        adapter=run/saved['folder']
        assert d.sha(adapter/'adapter_model.safetensors')==saved['weights']
    elif name=='old':
        adapter=d.OLD/'adapter'
        assert d.sha(adapter/'adapter_model.safetensors')==json.loads((d.OLD/'metrics.json').read_bytes())['adapter']['adapter_model.safetensors']
    if adapter:
        net=q.base.attach_adapter(net,adapter)
    load=time.perf_counter()-start

    def send(item):
        reply,sec,n=q.infer(net,tok,ev.history(item),64)
        return ev.measure(item,reply,sec,tokens=n)
    out=ev.benchmark(tag,send,ev.inputs())
    meta=dict(name=name,init_seconds=load,pid=os.getpid(),revision=q.base.REVISION if not four else qt.repo.REV,
              adapter_hash=d.sha(adapter/'adapter_model.safetensors') if adapter else None)
    if not four:
        subset=d.fetch(d.OUT/'split03',['validation','test'])
        data=raw.get_real(d.OUT/'length03')
        meta['loss']={k:q.score(net,tok,[q.encode(tok,r)for r in vals],6) for k,vals in subset.items()}
        meta['extended_loss']={k:q.score(net,tok,[long.encode(tok,r)for r in data[k]],1)for k in ('validation','test')}
        if name in ('short','long'):
            before=saved['history'][-1]['short'] if name=='long' else saved['scores'][-1]['loss']
            assert abs(before-meta['loss']['validation'])<.01
            if name=='long':
                assert abs(saved['history'][-1]['long']-meta['extended_loss']['validation'])<.01
    d.write(out/'reload.json',meta)
    print('reloaded',name,meta,flush=True)

    def ask(item):
        history=context(item)
        num=len(tok.encode(q.make_input(tok,history),add_special_tokens=False))
        assert num+48<=4096
        reply,t,n=q.infer(net,tok,history,48)
        return observe(item,reply,t,input=num,output=n)
    record(out,ask)
    d.write(out/'peak.json',dict(allocated=q.torch.cuda.max_memory_allocated(),reserved=q.torch.cuda.max_memory_reserved()))


def local_llm(tag,limit):
    def post(messages):
        c=http.client.HTTPConnection('127.0.0.1',11434,timeout=100)
        try:
            start=time.perf_counter()
            c.request('POST','/api/chat',json.dumps(dict(model='qwen3.5:4b',messages=messages,think=False,stream=False,
                      options=dict(num_ctx=limit,temperature=0,num_predict=48,seed=327),keep_alive='4m')),{'Content-Type':'application/json'})
            res=c.getresponse()
            assert res.status==200
            x=json.loads(res.read(65536))
            return x,time.perf_counter()-start
        finally:
            c.close()

    def resident():
        c=http.client.HTTPConnection('127.0.0.1',11434,timeout=15)
        try:
            c.request('GET','/api/ps')
            return [dict(ctx=m.get('context_length'),vram=m['size_vram'],digest=m['digest'])
                    for m in json.loads(c.getresponse().read(65536))['models'] if m['name']=='qwen3.5:4b']
        finally:
            c.close()
    handles=http.client.HTTPConnection('127.0.0.1',11434,timeout=15)
    handles.request('GET','/api/tags')
    assert any(m['digest'].startswith('d8b0f5e9760c') and m['name']=='qwen3.5:4b' for m in
               json.loads(handles.getresponse().read(65536))['models'])
    handles.close()
    def ask(case):
        msg=[dict(role='system',content=d.SYSTEM)]
        msg.extend(dict(role='assistant' if i%2 else 'user',content=s)for i,s in enumerate(context(case)))
        res,t=post(msg)
        return observe(case,res['message']['content'].strip(),t,input=res['prompt_eval_count'],
                       output=res['eval_count'],load_sec=res['load_duration']/1e9)
    out=d.OUT/tag
    out.mkdir()
    before=resident()
    record(out,ask)
    d.write(out/'runtime.json',dict(before=before,after=resident(),requested=limit))


def packed(tag,limit):
    """고정 32건에서 320의 발화 포장과 생성을 실측한다. 실제 라우팅은 344로 따로 검증한다."""
    from backend import _320_daily as service
    from unittest.mock import patch
    os.environ['PNJ_DAILY_CONTEXT']=str(limit)
    assert service._limit()==limit
    out=d.OUT/tag
    out.mkdir()
    def ask(case):
        prior=[a for a,b in case['turns']]
        question=case['query']
        state=service.State(notes=prior+[question],speakers=['user']*(len(prior)+1),last=case['turns'][-1][1])
        rows=service._background(['user: '+p for p in prior],limit,question,state.last)
        # 실제 생성 응답의 길이·원문과 서비스의 거절 여부를 분리한다. 고정 합성 사례만 사용한다.
        raw={}
        read=http.client.HTTPResponse.read
        def collect(response,*args,**kwargs):
            data=read(response,*args,**kwargs)
            if data.startswith(b'{') and b'"eval_count"' in data and b'"message"' in data:
                raw.update(json.loads(data))
            return data
        start=time.perf_counter()
        with patch.object(http.client.HTTPResponse,'read',collect):
            chosen,issue=service.generated(question,state,False)
        sec=time.perf_counter()-start
        return observe(case,raw.get('message',{}).get('content',''),sec,accepted=chosen,issue=issue,
                       input=raw.get('prompt_eval_count'),notes=len(rows.splitlines()),first=prior[0] in rows)
    record(out,ask)


def engine(tag):
    from backend import _320_daily as service
    out=d.OUT/tag
    out.mkdir()
    def send(case):
        state={}
        responses=[]
        for msg in [r[0] for r in case['turns']]+[case['query']]:
            t=time.perf_counter()
            ans=service.respond(service.Message(text=msg,local=False,context=state))
            elapsed=time.perf_counter()-t
            state=ans['context']
            responses.append(ans['message'])
        return observe(case,ans['message'],elapsed,notes=len(state['notes']),dups=len(responses)-len(set(responses)))
    record(out,send)


if __name__=='__main__':
    mode,tag,*options=sys.argv[1:]
    assert re.fullmatch('[a-z0-9-]+',tag)
    if mode=='ollama':
        local_llm(tag,int(options[0]))
    elif mode=='packed':
        packed(tag,int(options[0]))
    elif mode=='app':
        engine(tag)
    else:
        assert mode in ('base','old','short','long','hf4','hf4plus')
        hf(mode,tag)

