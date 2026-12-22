"""354. 332 공식 NF4와 338의 Ollama를 같은 346·333 문항으로 평가. 07/01 Ollama 호출.
동일 토큰 예산으로 기본 채팅 템플릿과 공식 렌더링을 구분한다. 저장된 대화·회원정보를 읽지 않는다.
"""
import http.client, json, os, re, sys, time, hashlib, statistics
from pathlib import Path
from research import _347_four_data as data, _326_rapport_data as d
from research import _338_rapport_compare as old, _330_rapport_eval as ev


def cases():
    for case in data.fixed():
        yield 'daily',case,ev.history(case),64
    for case in old.fixed():
        yield 'memory',case,old.context(case),48


def flags(case,s):
    dirty=bool(re.search('[一-鿿ぁ-ゟ゠-ヿA-Za-z]',s))
    repeat=bool(re.search(r'(.{4,})\1',s))
    parts=[w.strip() for w in re.split('[.!?。？！\n]+',s)if len(d.normal(w))>3]
    polite=bool(parts)and all(re.search(r'(?:요|죠|니다|세요|까)[,~…]*$',w)for w in parts)
    bad=bool(case['no'] and re.search(case['no'],s))
    cue=bool(re.search(case['yes'],s))and not bad
    return dict(cue=cue,forbidden=bad,mixed=dirty,polite=polite,repeat=repeat,question='?'in s or '？'in s,
                clean=cue and polite and not dirty and not repeat)


def request(path,payload=None):
    c=http.client.HTTPConnection('127.0.0.1',11434,timeout=90)
    try:
        c.request('GET' if payload is None else 'POST','/api/'+path,None if payload is None else json.dumps(payload),{'Content-Type':'application/json'})
        response=c.getresponse()
        assert response.status==200,response.status
        return json.loads(response.read())
    finally:
        c.close()


def run(tag,variant,run_id='last01'):
    assert tag.isalnum() and run_id.isalnum()
    from research import _327_rapport_lora as q, _332_rapport_4b as four
    out=data.OUT/tag
    out.mkdir()
    start=time.perf_counter()
    meta=dict(pid=os.getpid(),kind=variant,seed=q.SEED,from_run=run_id if variant in ('lora','end') else None)
    service=variant in ('chat','raw','neutral')
    if service:
        name='qwen3.5:4b'
        record=next(r for r in request('tags')['models'] if r['name']==name)
        assert record['digest'].startswith('d8b0f5e9760c')
        show=request('show',dict(model=name))
        meta.update(digest=record['digest'],quant=record['details']['quantization_level'],
                    template=hashlib.sha256(show['template'].encode()).hexdigest(),parameters=show.get('parameters',''))
        tok=four.tr.AutoTokenizer.from_pretrained(four.repo.WEIGHTS,local_files_only=True)
    else:
        assert variant in ('base','lora','end')
        from research._359_pread import streaming
        with streaming():
            net,tok=four.load()
        if variant in ('lora','end'):
            folder=data.OUT/run_id
            state=data.read(folder/'final.json')
            chosen=state['selected'] if variant=='lora' else state['seen']
            path=folder/('step-%05d'%chosen)
            done=data.read(path/'done.json')
            assert done['weights']==d.sha(path/'adapter_model.safetensors')
            assert all(p['pid']!=os.getpid() for p in done['processes'])
            net=q.base.attach_adapter(net,path)
            meta.update(seen=chosen,weights=done['weights'])
        meta['init']=time.perf_counter()-start
        _,dev,test,_=data.prepare(tok)
        meta.update(val_loss=q.score(net,tok,dev,2),test_loss=q.score(net,tok,test,2))
        if variant in ('lora','end'):assert abs(meta['val_loss']-done['checks'][-1]['validation'])<.02
    d.write(out/'reload.json',meta)
    with (out/'all.jsonl').open('x',encoding='utf8') as f:
        for family,case,hist,cap in cases():
            prompt=q.make_input(tok,hist)
            n=len(tok.encode(prompt,add_special_tokens=False))
            assert n+cap<=4096
            extra={}
            if service:
                parameters=dict(model=name,stream=False,options=dict(temperature=0,num_predict=cap,seed=327,num_ctx=4096),keep_alive='3m')
                begin=time.perf_counter()
                # 모델 내장 반복 관련 설정과 템플릿을 각각 하나씩 분리한다.
                if variant=='neutral':
                    parameters['options'].update(presence_penalty=0.,frequency_penalty=0.,repeat_penalty=1.)
                if variant in ('raw','neutral'):
                    raw=request('generate',dict(**parameters,raw=True,prompt=prompt))
                    msg=raw['response'].strip()
                else:
                    msgs=[dict(role='system',content=d.SYSTEM)]+[dict(role='user'if i%2==0 else 'assistant',content=s)for i,s in enumerate(hist)]
                    raw=request('chat',dict(**parameters,think=False,messages=msgs))
                    msg=raw['message']['content'].strip()
                t=time.perf_counter()-begin
                size=raw['eval_count']
                extra.update(load=raw['load_duration']/1e9,actual_input=raw.get('prompt_eval_count'),stop=raw['done_reason'])
            else:
                msg,t,size=q.infer(net,tok,hist,cap)
            info=dict(id=case['id'],set=family,kind=case.get('type')or case.get('kind'),reply=msg,sec=t,formal_input=n,
                      tokens=size,hash=hashlib.sha256(prompt.encode()).hexdigest(),**extra,**flags(case,msg))
            print(json.dumps(info,ensure_ascii=False),file=f,flush=True)
            if case['id']%8==0:print(family,case['id'],flush=True)
    peak=({'ctx':[m['context_length']for m in request('ps')['models'] if m['name']==name]}
          if service else dict(peak=q.torch.cuda.max_memory_allocated(),reserved=q.torch.cuda.max_memory_reserved()))
    d.write(out/'timing.json',dict(wall=time.perf_counter()-start,**peak))


if __name__=='__main__':
    run(*sys.argv[1:])
