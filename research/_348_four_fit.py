"""348. 공식 Qwen3.5 4B NF4 비교 및 연속 학습. 07/05 LoRA 셀 10, 332·327의 마스킹과 재개 경계.
학습용 인덱스와 합성 개발 질문만 읽는다. 346의 정답으로 중간 모델을 고르지 않는다.
"""
import json
import math
import re
import sys
import time
import os
from collections import Counter

from research import _347_four_data as data, _332_rapport_4b as four, _327_rapport_lora as q
from research import _326_rapport_data as d
import torch
import peft

CONFIG={'thin':(8,[27,31],['q_proj','v_proj']),
        'wide':(4,[19,23,27,31],['q_proj','v_proj','o_proj']),
        'last':(16,[31],['q_proj','v_proj','o_proj'])}


def monitor(net,tok):
    results=[]
    for history,cue,wrong in data.DEV:
        msg,t,n=q.infer(net,tok,history,42)
        hit=bool(re.search(cue,msg)) and not (wrong and re.search(wrong,msg))
        clean=not re.search(r'[一-鿿A-Za-z]|(.{4,})\1',msg)
        polite=bool(re.search(r'(요|죠|니다|까요|세요)[\s.!?~…]*$',msg))
        results.append(dict(answer=msg,hit=hit,polite=polite,clean=clean,time=t,tokens=n))
    return dict(good=sum(r['hit']and r['clean']and r['polite'] for r in results),
                hit=sum(r['hit']for r in results),polite=sum(r['polite'] for r in results),
                dirty=sum(not r['clean']for r in results),rows=results)


def signature(x):
    return {k:x[k] for k in ('seed','config','revision','order','split','data_script','program','val')}


def run(tag,variant,mode='train',max_batch='4'):
    assert tag.isalnum() and mode in ('resume','train')
    root=data.OUT/tag
    assert not (root/'final.json').exists()
    if mode=='train':
        root.mkdir()
    start=time.perf_counter()
    net,tok=four.load()
    rows,valid,test,excludes=data.prepare(tok)
    n=len(rows) if variant!='thin' else 128
    rows=rows[:n]
    rank,layers,targets=CONFIG[variant]
    model=peft.get_peft_model(net,peft.LoraConfig(r=rank,lora_alpha=rank*2,lora_dropout=.04,
            target_modules=targets,layers_to_transform=layers,task_type='CAUSAL_LM'))
    params=[p for p in model.parameters()if p.requires_grad]
    initial=[p.detach().clone() for p in params]
    assert len(params)==2*len(layers)*len(targets)
    opt=torch.optim.AdamW(params,lr=.00007,weight_decay=.01)
    info=dict(variant=variant,seed=q.SEED,config=[rank,layers,targets],n=n,revision=four.repo.REV,
              program=d.sha(data.Path(__file__)),data_script=d.sha(data.Path(data.__file__)),
              exclusions=excludes,trainable=sum(p.numel() for p in params),
              split=[d.sha(d.OUT/'split03/split.json'),d.sha(d.OUT/'length03/real.json')],
              order=[list(z[:3]) for z in rows],val=len(valid),test_not_used=len(test),group=8,lr=.00007,
              stop='after 1024 if loss exceeds best by .07, or development score falls by >=2 vs initial twice, or two contaminated responses')
    if mode=='train':
        d.write(root/'plan.json',info)
    else:
        prev=data.read(root/'plan.json')
        assert signature(prev)==signature(info)
    st=dict(seen=0,steps=0,train_sec=0.,peak=0,reserved=0,processes=[],checks=[],samples={},bad=0,stop='')
    if mode=='resume':
        last=sorted(p.parent for p in root.glob('step-*/done.json'))[-1]
        st=data.read(last/'done.json')
        assert d.sha(last/'optimizer.pt')==st['optimizer'] and d.sha(last/'adapter_model.safetensors')==st['weights']
        peft.set_peft_model_state_dict(model,q.load_file(str(last/'adapter_model.safetensors')))
        point=torch.load(last/'optimizer.pt',map_location='cpu',weights_only=True)
        opt.load_state_dict(point['opt'])
        torch.set_rng_state(point['cpu'])
        torch.cuda.set_rng_state(point['gpu'])
    st['processes'].append(dict(pid=os.getpid(),batch=int(max_batch),from_row=st['seen']))
    print('ready',variant,n,info['trainable'],flush=True)
    def save():
        folder=root/('step-%05d'%st['seen'])
        while folder.exists():
            folder=folder.with_name(folder.name+'-next')
        folder.mkdir()
        model.peft_config['default'].base_model_name_or_path='Qwen/Qwen3.5-4B'
        model.save_pretrained(folder,save_embedding_layers=False)
        torch.save(dict(opt=opt.state_dict(),cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),folder/'optimizer.pt')
        st.update(folder=folder.name,optimizer=d.sha(folder/'optimizer.pt'),weights=d.sha(folder/'adapter_model.safetensors'),
              changed=sum(not torch.equal(a,b) for a,b in zip(initial,params)),
              l2=math.sqrt(sum(float((a-b.detach()).float().square().sum()) for a,b in zip(initial,params))),
              peak=max(st['peak'],torch.cuda.max_memory_allocated()),reserved=max(st['reserved'],torch.cuda.max_memory_reserved()),
              samples=dict(Counter(x[0] for x in rows[:st['seen']])))
        d.write(folder/'done.json',st)
        print('checkpoint',st['seen'],st['steps'],round(st['train_sec'],2),st['peak'],st['reserved'],flush=True)

    def evaluate():
        loss=q.score(model,tok,valid,min(int(max_batch),2))
        dev=monitor(model,tok)
        record=dict(seen=st['seen'],validation=loss,dev=dev)
        st['checks'].append(record)
        print('quality',st['seen'],round(loss,4),dev['good'],dev['hit'],dev['dirty'],flush=True)
        first=st['checks'][0]
        st['bad']=st['bad']+1 if dev['good']+2<=first['dev']['good'] else 0
        if st['seen']>=1024 and (loss>min(x['validation']for x in st['checks'])+.07 or st['bad']>=2 or dev['dirty']>=2):
            st['stop']='validation_or_generation'
    if mode=='train':
        evaluate()
        save()
    with (root/('loss-%d.jsonl'%time.time_ns())).open('x') as log:
        for a in range(st['seen'],n,8):
            if st['stop']: break
            group=rows[a:a+8]
            net.train()
            model.train()
            opt.zero_grad(set_to_none=True)
            # 같은 갱신당 8개를 유지하고 긴 예제에서만 물리 배치를 줄인다.
            size=max(z[2] for z in group)
            bs=min(int(max_batch),(4 if size<=252 else 2 if size<=480 else 1) if variant=='last' else (2 if size<=245 else 1))
            labels=sum(len(z[3][1])for z in group)
            lr=info['lr']*min(1,(a+16)/128)*(.35+.65*(1-a/3072))
            for g in opt.param_groups:g['lr']=lr
            begin=time.perf_counter()
            loss=0.
            for j in range(0,len(group),bs):
                ce,count=q.loss(model,q.pack(tok,[z[3]for z in group[j:j+bs]]))
                value=ce*(count/labels)
                value.backward()
                loss+=float(value.detach())
            norm=torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True)
            opt.step()
            torch.cuda.synchronize()
            st['train_sec']+=time.perf_counter()-begin
            st['steps']+=1
            st['seen']=a+len(group)
            print(json.dumps(dict(seen=st['seen'],seconds=st['train_sec'],norm=float(norm),loss=loss,labels=labels,
                                  lr=lr,bs=bs,length=size,peak=torch.cuda.max_memory_allocated())),file=log,flush=True)
            if torch.cuda.max_memory_allocated()>7500000000:
                save()
                if bs>1:raise RuntimeError('메모리 상한 도달. 같은 실험 resume 물리 배치 1')
                raise RuntimeError('긴 표본에서 메모리 상한 도달')
            if st['seen'] in (128,512,1024,2048,n):
                evaluate()
                save()
            elif st['seen']%256==0 or st['seen']==32:
                save()
    # 346 미공개 평가 전에 선택한다. 동점은 오염, 손실, 학습량 순이다.
    def quality(x):
        s=x['dev']
        return (s['good'],s['hit']-s['dirty'],s['polite'],-s['dirty'],-x['validation'],-x['seen'])
    options=[x for x in st['checks']if x['seen']>=min(512,n) and x['dev']['dirty']<2]
    st['selected']=max(options or st['checks'][1:],key=quality)['seen']
    st['stop']=st['stop']or 'end'
    st['last_process_sec']=time.perf_counter()-start
    d.write(root/'final.json',st)
    print('done',variant,st['stop'],st['selected'],flush=True)


if __name__=='__main__':
    run(*sys.argv[1:])
