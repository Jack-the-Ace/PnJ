"""337. 327의 최우수 가중치를 334의 실제 긴 대화와 창작 회상 대화로 계속 훈련한다.
[수업 기반] 07/05 LoRA 셀 10. 실제 응답 토큰에만 손실을 준다. 335 부하 시험의 잘린 입력은 사용하지 않는다.
"""
import json
import os
import random
import sys
import time

import torch
from research import _326_rapport_data as d
from research import _327_rapport_lora as q
from research import _334_long_data as raw
from research import _335_context_probe as probe

TOPICS = ['백일장','야유회','음악회','동창회','운동회','강연회','송년회','독서회','작은 음악제','봄맞이 행사','바자회','시사회','취미 모임','야외 수업','토론 대회','발대식']
PEOPLE = ['동기','조수','막내','동료','후배','선배','이웃','친구']
THINGS = ['방석','장바구니','망원경','부채','연필꽂이','받침대','단추','필통','책갈피','나침반','시계','등불','물감','우표','배낭','노끈']
MOODS = ['후련했어','쓸쓸했어','살짝 서운했어','기뻤어','포근했어','뿌듯했어','살짝 떨렸어','즐거웠어']


def noun(word,pair):
    return word+pair[0 if (ord(word[-1])-44032)%28 else 1]


def callbacks(i,rng):
    topic=TOPICS[i%16]
    other,who=rng.sample(PEOPLE,2)
    gift,alt=rng.sample(THINGS,2)
    old,new=rng.sample(MOODS,2)
    # 교정·취소·모름·요구사항의 대상이 다르도록 화자와 사건, 선호를 독립적으로 뽑는다.
    cases=[
      (f'저번 {topic}에 {noun(other,"이가")} 다녀왔어.',f'아, {other} 말고 {noun(who,"이가")} 간 거야.',
       f'{topic}에는 누가 갔다고 했더라?',f'{noun(who,"이가")} 다녀왔다고 고쳐 주셨어요.'),
      (f'{topic} 때 받은 건 {gift} 같은데.',f'내가 착각했어. 받은 건 정확히 {noun(alt,"이였")}'+('었어.' if noun(alt,"이였").endswith('이') else '어.'),
       f'내가 {topic} 때 받은 게 뭐였지?',f'{noun(alt,"을를")} 받았다고 정정해 주셨어요.'),
      (f'{topic} 준비를 시작할 때는 {old}.',f'그런데 끝나고 나서 느낀 건 달라. 그때는 {new}.',
       f'{topic} 마치고 어떤 마음이었는지 기억나?',f'끝난 뒤에는 “{new}”라고 하셨어요.'),
      (f'다음 {topic} 때는 {noun(gift,"을를")} 챙겨 갈래.',f'잠깐, 준비물에 대해 한 말은 취소할게.',
       f'{topic}에 챙겨 갈 거 정한 게 있었지?',f'{topic} 준비물 얘기는 취소하셨어요. 지금 정해진 건 없어요.'),
      (f'이번 {topic}에 {noun(who,"이가")} 먼저 갔어.',f'나는 {noun(other,"을를")} 만나서 나중에 도착했고.',
       f'{topic}에 먼저 간 사람이 누구라고 했더라?',f'먼저 간 사람은 {who}라고 하셨어요.'),
      (f'{topic} 준비 때문에 {noun(who,"을를")} 만났어.',f'같이 낡은 {noun(alt,"을를")} 수선했지.',
       f'그때 {who}하고 만난 장소 이름 알아?',f'어디에서 만났는지는 말씀하지 않으셨어요.'),
      (f'{topic}에 가져갈 {noun(gift,"을를")} 골랐어.',f'{noun(alt,"은는")} 다음에 보기로 했어.',
       f'{topic}에 들고 가려고 고른 물건이 뭐야?',f'{noun(gift,"을를")} 골랐다고 하셨어요.'),
      (f'{topic}에서 {noun(who,"이가")} 잠깐 울었어.',f'내가 그랬던 건 아니야. 나는 {old}.',
       f'우리 중에 {topic}에서 운 사람은 누구였더라?',f'잠깐 눈물을 보인 분은 {who}였다고 하셨어요.')
    ]
    a,b,query,reply=cases[(i//16)%8]
    data=[a,'네, 듣고 있어요.',b,'그 부분을 좀 더 알겠어요.']
    if i%4==0:
        data.extend(['중간에 가볍게 놀자.','겨울 바다와 여름 산 중에 하나를 고를까요?',
                     '앞의 것을 고를래.','겨울 바다를 골랐군요.'])
    n=(5,9,12,15,18,23,27,31,33,35,37)[(i*7)%11]
    start=rng.randint(0,len(probe.PAIRS)-n)
    for row in probe.PAIRS[start:start+n]:
        data.extend(row.split('|'))
    return data+['아까 이야기로 돌아가서, '+query,reply]


def corpus(tok,maximum):
    rng=random.Random(337)
    rows=raw.get_real(d.OUT/'length03')
    short=d.fetch(d.OUT/'split03',['train','validation'])
    train=[]
    stats={}
    for kind,seq in [('real',rows['train']),('replay',short['train'][:128]),
                     ('authored',[callbacks(i,rng) for i in range(128)])]:
        lengths=[]
        for i,s in enumerate(seq):
            x,y=probe.encode(tok,s)
            if len(x)+len(y)>maximum:
                continue
            train.append((kind,i,(x,y)))
            lengths.append(len(x)+len(y))
        stats[kind]=raw.dist(lengths)
    rng.shuffle(train)
    # 122개 단문 검증과 이전에 훈련한 적 없는 긴 검증을 구분한다.
    return train,stats,[probe.encode(tok,r)for r in short['validation']],{
        k:[probe.encode(tok,r)for r in rows[k]] for k in ('validation','test')}


def init(out,mode,maximum):
    q.setup()
    tok=q.base.tokenizer_for_base()
    rows,stats,v,extra=corpus(tok,maximum)
    orig=d.OUT/'rapport01'
    first=json.loads((orig/'final.json').read_bytes())
    checkpoint=orig/f"step-{first['best_step']:05d}"
    baseline=json.loads((checkpoint/'done.json').read_bytes())
    assert d.sha(checkpoint/'adapter_model.safetensors')==baseline['weights']
    net=q.load_net(True)
    model=q.peft.PeftModel.from_pretrained(net,checkpoint,is_trainable=True,local_files_only=True)
    params=[p for p in model.parameters()if p.requires_grad]
    assert sum(p.numel()for p in params)==first['trainable']
    initial=[p.detach().clone()for p in params]
    opt=torch.optim.AdamW(params,lr=4e-5,weight_decay=.01)
    run=dict(seed=337,torch_seed=q.SEED,script=d.sha(d.ROOT/'research/_337_long_lora.py'),
             split=d.sha(d.OUT/'length03/real.json'),stress=d.sha(d.ROOT/'research/_335_context_probe.py'),
             max_tokens=maximum,initial=baseline['weights'],params=first['trainable'],stats=stats,
             order=[(k,j,len(x)+len(y),len(y)) for k,j,(x,y) in rows],learning_rate=.00004,
             stop='validation short loss > baseline +.08 or validation long loss > baseline +.12 after 256')
    state=dict(seen=0,updates=0,train_sec=0.,pid=os.getpid(),history=[],stop='')
    if mode=='resume':
        assert not (out/'final.json').exists() and json.loads((out/'plan.json').read_bytes())==json.loads(json.dumps(run))
        last=sorted(p.parent for p in out.glob('step-*/done.json'))[-1]
        state=json.loads((last/'done.json').read_bytes())
        assert state['weights']==d.sha(last/'adapter_model.safetensors') and state['opt']==d.sha(last/'optim.pt')
        q.peft.set_peft_model_state_dict(model,q.load_file(str(last/'adapter_model.safetensors')))
        saved=torch.load(last/'optim.pt',weights_only=True,map_location='cpu')
        opt.load_state_dict(saved['opt'])
        torch.set_rng_state(saved['cpu'])
        torch.cuda.set_rng_state(saved['gpu'])
        state['resume']=os.getpid()
    else:
        d.write(out/'plan.json',run)
        state['history'].append(dict(seen=0,short=baseline['scores'][-1]['loss'],long=q.score(model,tok,extra['validation'],1)))
    print('plan',stats,state['history'],flush=True)
    return model,tok,params,initial,opt,rows,v,extra,state

def run(tag,mode):
    out=d.OUT/tag
    if mode=='train':
        out.mkdir()
    assert mode in ('train','resume')
    probe_meta=json.loads((d.OUT/'context02/4096.json').read_bytes())
    assert probe_meta['status']=='ok' and probe_meta['steps']==4
    start=time.perf_counter()
    model,tok,params,initial,opt,rows,v,extra,state=init(out,mode,2560)
    def save():
        short=q.score(model,tok,v,6)
        extended=q.score(model,tok,extra['validation'],1)
        state['history'].append(dict(seen=state['seen'],short=short,long=extended))
        if state['seen']>=256 and (short>state['history'][0]['short']+.08 or extended>state['history'][0]['long']+.12):
            state['stop']='validation'
        folder=out/f"step-{state['seen']:05}"
        while folder.exists():
            folder=folder.with_name(folder.name+'-next')
        folder.mkdir()
        model.peft_config['default'].base_model_name_or_path='Qwen/Qwen3-1.7B'
        model.save_pretrained(folder,save_embedding_layers=False)
        torch.save(dict(opt=opt.state_dict(),cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),folder/'optim.pt')
        state.update(peak=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved(),
                     changed=sum(not torch.equal(p,i) for p,i in zip(params,initial)),
                     l2=sum(float((p.detach()-i).square().sum()) for p,i in zip(params,initial))**.5,
                     weights=d.sha(folder/'adapter_model.safetensors'),opt=d.sha(folder/'optim.pt'),folder=folder.name)
        d.write(folder/'done.json',state)
        print('saved',state['seen'],state['updates'],short,extended,state['peak'],flush=True)
    with (out/f'loss-{time.time_ns()}.jsonl').open('x')as log:
        while state['seen']<len(rows) and not state['stop']:
            model.train()
            assert model.get_base_model().model.gradient_checkpointing
            opt.zero_grad(set_to_none=True)
            group=rows[state['seen']:state['seen']+4]
            start_step=time.perf_counter()
            value=0
            total=sum(len(y)for _,_,(x,y)in group)
            for k,idx,pair in group:
                ce,n=q.loss(model,q.pack(tok,[pair]))
                loss=ce*(n/total)
                loss.backward()
                value+=float(loss.detach())
            norm=torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True)
            opt.step()
            torch.cuda.synchronize()
            state.update(seen=state['seen']+len(group),updates=state['updates']+1,
                         train_sec=state['train_sec']+time.perf_counter()-start_step)
            print(json.dumps(dict(seen=state['seen'],updates=state['updates'],loss=value,norm=float(norm),labels=total,
                                  train_sec=state['train_sec'],peak=torch.cuda.max_memory_allocated())),file=log,flush=True)
            if state['seen']%128==0 or state['seen']==len(rows):
                save()
    state.update(seconds=time.perf_counter()-start,stop=state['stop'] or 'end')
    d.write(out/'final.json',state)


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    run(*sys.argv[1:])
