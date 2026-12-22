"""327. 로컬 Qwen3-1.7B NF4 훈련과 재개. 326의 인덱스 → 지표와 PEFT 어댑터.
[수업 기반] 07/05 fine tuning_lora 셀 10, 041·317. [변경 이유] 8GB에서 응답 위치만 투영하고
한 연속 실행의 중간 모델을 검증한다. 재개에는 이 코드가 만든 로컬 체크포인트만 사용한다.
"""
from pathlib import Path
import json
import math
import os
import random
import re
import sys
import time
from research import _041_reviewed_training as base
from research import _326_rapport_data as data

base.offline()
import torch
import peft
from safetensors.torch import load_file
from transformers import set_seed

SEED = 327
LIMIT = 512
LR = 0.000085
RANK = 8


def setup():
    set_seed(SEED)
    torch.set_num_threads(3)
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(including_emulation=False):
        raise RuntimeError('이 실행 설정에는 BF16 CUDA GPU가 필요합니다.')
    torch.cuda.reset_peak_memory_stats()
    print('GPU', torch.cuda.get_device_name(), torch.cuda.mem_get_info(), flush=True)


def make_input(tok, history):
    messages = [{'role':'system','content':data.SYSTEM}]
    messages += [{'role':'user' if i%2==0 else 'assistant','content':s} for i,s in enumerate(history)]
    return tok.apply_chat_template(messages,add_generation_prompt=True,enable_thinking=False,tokenize=False)


def encode(tok, row):
    x = tok.encode(make_input(tok,row[:-1]),add_special_tokens=False)
    y = tok.encode(row[-1],add_special_tokens=False)+[tok.eos_token_id]
    assert tok.convert_ids_to_tokens(y[-1])=='<|im_end|>' and len(x)+len(y)<=LIMIT
    return x,y


def pack(tok, rows):
    n = max(len(x)+len(y) for x,y in rows)
    tokens, masks, labels = [],[],[]
    for x,y in rows:
        pad = n-len(x)-len(y)
        tokens.append(x+y+[tok.pad_token_id]*pad)
        masks.append([1]*(n-pad)+[0]*pad)
        labels.append([-100]*len(x)+y+[-100]*pad)
    return tuple(torch.tensor(v,device='cuda') for v in (tokens,masks,labels))


def loss(model, batch):
    # LoRA가 삽입된 동일 Transformer를 통과한다. 마지막 문맥 토큰이 첫 답 토큰을 예측한다.
    ids, masks, labels = batch
    y = labels[:,1:]
    valid = y != -100
    net = model.get_base_model() if hasattr(model,'get_base_model') else model
    with torch.autocast('cuda',dtype=torch.bfloat16):
        hidden = net.model(input_ids=ids,attention_mask=masks,use_cache=False).last_hidden_state
        logits = net.lm_head(hidden[:,:-1][valid])
        return torch.nn.functional.cross_entropy(logits.float(),y[valid]),logits.shape[0]


@torch.no_grad()
def score(model,tok,rows,batch=4):
    model.eval()
    count,total=0,0.
    for j in range(0,len(rows),batch):
        l,n=loss(model,pack(tok,rows[j:j+batch]))
        count+=n
        total+=float(l)*n
    return total/count


@torch.no_grad()
def infer(model,tok,history,limit=64):
    model.eval()
    ids = tok(make_input(tok,history),return_tensors='pt',add_special_tokens=False).to('cuda')
    start=time.perf_counter()
    with torch.autocast('cuda',dtype=torch.bfloat16):
        tokens=model.generate(**ids,do_sample=False,top_p=None,temperature=None,top_k=None,
                              max_new_tokens=limit,use_cache=True,pad_token_id=tok.pad_token_id)
    tail=tokens[0,ids.input_ids.shape[1]:].tolist()
    return tok.decode(tail,skip_special_tokens=True).strip(),time.perf_counter()-start,len(tail)


def load_net(checkpoint=False):
    model = base.load_base()
    model.config.use_cache=False
    return peft.prepare_model_for_kbit_training(model,use_gradient_checkpointing=checkpoint,
                                               gradient_checkpointing_kwargs={'use_reentrant':False})


def train(mode,tag,source='split03',bs='4',ac='2',checkpoint='0'):
    start=time.perf_counter()
    assert re.fullmatch('[a-z0-9-]+',tag) and re.fullmatch('[a-z0-9-]+',source)
    pilot=mode=='pilot'
    res=mode=='resume'
    assert mode in ('train','pilot','resume')
    bs,ac=int(bs),int(ac)
    out=data.OUT/tag
    if res:
        assert not (out/'final.json').exists()
    else:
        out.mkdir()
    setup()
    tok=base.tokenizer_for_base()
    rows=data.fetch(data.OUT/source,('train','validation'))
    train_rows=[encode(tok,r) for r in rows['train'][:64 if pilot else None]]
    val=[encode(tok,r) for r in rows['validation'][:12 if pilot else None]]
    monitor=json.loads(data.EVAL.read_bytes())['monitor'][:1 if pilot else None]
    n=len(train_rows)
    total=n if pilot else 2*n
    bounds=[n] if pilot else sorted({x for x in [512,2048,n,4096,total] if x<=total})
    meta=dict(seed=SEED,source=source,split=data.sha(data.OUT/source/'split.json'),revision=base.REVISION,
              eval_sha=data.sha(data.EVAL),train_unique=n,val=len(val),max_seen=total,bounds=bounds,
              early='stop if validation loss > best + 0.035, or >25% duplicated answers, or 2 stagnant checkpoints (min_delta=.004); second pass only with validation gain; below half polite ends after 2048',
              rank=RANK,alpha=16,target=['q_proj','v_proj'],dropout=.04,quant='NF4-double BF16 SDPA',
              bs=bs,ac=ac,checkpoint=checkpoint,lr=LR,limit=LIMIT,
              max_tokens=max(len(x)+len(y) for x,y in train_rows+val),target_tokens=sum(len(y) for _,y in train_rows),
              prompt_sha=data.digest(data.SYSTEM),script=data.sha(Path(__file__)),prep=data.sha(Path(data.__file__)))
    if res:
        assert meta==json.loads((out/'config.json').read_bytes())
    else:
        data.write(out/'config.json',meta)
    print('setup',meta,flush=True)
    model=load_net(checkpoint=='1')
    # 전체 CausalLM 손실을 같은 마스크에서 한 번 실제 대조한다.
    model.eval()
    batch=pack(tok,train_rows[:1])
    with torch.no_grad(),torch.autocast('cuda',dtype=torch.bfloat16):
        a=model(input_ids=batch[0],attention_mask=batch[1],labels=batch[2]).loss.item()
        b=loss(model,batch)[0].item()
        assert abs(a-b)<.01,(a,b)
    model=peft.get_peft_model(model,peft.LoraConfig(r=RANK,lora_alpha=16,target_modules=meta['target'],
                               task_type='CAUSAL_LM',lora_dropout=meta['dropout']))
    params=[p for p in model.parameters() if p.requires_grad]
    init=[p.detach().clone() for p in params]
    opt=torch.optim.AdamW(params,lr=LR,weight_decay=.01)
    state=dict(seen=0,updates=0,train_sec=0.,scores=[],best=100.,stale=0,best_step=0,stop='',
               trainable=sum(p.numel() for p in params),reference_ce=a,projected_ce=b,pid=os.getpid())
    if res:
        saves=sorted(p.parent for p in out.glob('step-*/done.json'))
        last=saves[-1]
        state=json.loads((last/'done.json').read_bytes())
        assert state['weights']==data.sha(last/'adapter_model.safetensors') and state['optimizer']==data.sha(last/'optim.pt')
        peft.set_peft_model_state_dict(model,load_file(str(last/'adapter_model.safetensors')))
        ck=torch.load(last/'optim.pt',map_location='cpu',weights_only=True)
        remove_stop=state['stop']
        assert not remove_stop and state['seen']<total
        opt.load_state_dict(ck['optim'])
        torch.set_rng_state(ck['cpu'])
        torch.cuda.set_rng_state(ck['gpu'])
        state['resumed_pid']=os.getpid()

    def save():
        prefix=f"step-{state['seen']:05d}"
        # 중단된 미완성 저장이 있으면 별도 이름을 부여한다. 완료 표식은 마지막에 쓴다.
        folder=out/prefix
        while folder.exists():
            folder=folder.with_name(folder.name+'-next')
        folder.mkdir()
        model.peft_config['default'].base_model_name_or_path='Qwen/Qwen3-1.7B'
        model.save_pretrained(folder,save_embedding_layers=False)
        torch.save(dict(optim=opt.state_dict(),cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),folder/'optim.pt')
        state.update(folder=folder.name,weights=data.sha(folder/'adapter_model.safetensors'),optimizer=data.sha(folder/'optim.pt'),
                     changed=sum(not torch.equal(v,i) for v,i in zip(params,init)),
                     l2=math.sqrt(sum(float((v.detach()-i).square().sum()) for v,i in zip(params,init))),
                     peak=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved())
        data.write(folder/'done.json',state)
        print('saved',folder.name,state['updates'],round(state['train_sec'],2),state['peak'],state['stop'],flush=True)

    def examine():
        v=score(model,tok,val,bs)
        probes=[infer(model,tok,[text],42)[0] for text in monitor]
        duplicates=1-len(set(probes))/len(probes)
        polite=sum(bool(data.POLITE.search(s)) for s in probes)
        state['scores'].append(dict(seen=state['seen'],updates=state['updates'],loss=v,probes=probes,
                                    duplicate=duplicates,polite=polite))
        if state['seen'] and (not math.isfinite(v) or v>state['best']+.035 or duplicates>.25):
            state['stop']='validation_or_repetition'
        if v<state['best']-.004:
            state.update(best=v,best_step=state['seen'],stale=0)
        else:
            state['stale']+=1
        if state['stale']>=2 or (state['seen']==n and state['stale']>0):
            state['stop']='plateau'
        if state['seen'] >= 2048 and polite < len(probes)*.5 and len(probes)>1:
            state['stop']='polite_drift'
        print('val',state['seen'],v,polite,duplicates,flush=True)
        save()

    if not res:
        examine()
    # 작은 묶음 안에서 길이를 맞추고 합산 기울기를 실제 응답 토큰 수로 정규화한다.
    order=[]
    for epoch in range(2):
        pool=list(range(n))
        random.Random(SEED+epoch).shuffle(pool)
        for k in range(0,n,64):
            order.extend(sorted(pool[k:k+64],key=lambda i:sum(map(len,train_rows[i]))))
    with (out/f'loss-{time.time_ns()}.jsonl').open('x') as f:
        while state['seen']<total and not state['stop']:
            begin=time.perf_counter()
            model.train()
            pos=state['seen']
            stop=min(pos+bs*ac, next(i for i in bounds if i>pos), (pos//512+1)*512)
            items=[train_rows[j] for j in order[pos:stop]]
            nlabels=sum(len(y) for _,y in items)
            step_lr=LR*min(1,(state['updates']+1)/16)*(.25+.75*(1-pos/total))
            opt.param_groups[0]['lr']=step_lr
            opt.zero_grad(set_to_none=True)
            value=0.
            for j in range(0,len(items),bs):
                l,nt=loss(model,pack(tok,items[j:j+bs]))
                scaled=l*(nt/nlabels)
                scaled.backward()
                value+=float(scaled.detach())
            norm=torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True)
            opt.step()
            torch.cuda.synchronize()
            state.update(seen=stop,updates=state['updates']+1,train_sec=state['train_sec']+time.perf_counter()-begin)
            print(json.dumps(dict(seen=stop,updates=state['updates'],loss=value,labels=nlabels,lr=step_lr,
                                  norm=float(norm),train_sec=state['train_sec'],peak=torch.cuda.max_memory_allocated())),
                  file=f,flush=True)
            if stop in bounds:
                examine()
            elif stop%512==0:
                save()
    state.update(seconds=time.perf_counter()-start,stop=state['stop'] or 'end')
    data.write(out/'final.json',state)
    print('final',state['seen'],state['updates'],state['train_sec'],state['best_step'],state['peak'],flush=True)


if __name__=='__main__':
    train(*sys.argv[1:])
