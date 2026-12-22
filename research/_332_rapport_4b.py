"""332. 07/05 LoRA 셀 10. 별도 venv4에서 공식 Qwen3.5 텍스트 가중치만 NF4 로드.
[변경 이유] Ollama GGUF와 1.7B 어댑터를 재사용하지 않는다. 8GB에서 마지막 두 완전 주의층만 학습한다.
"""
import json
import os
import sys
import time
import math

from research import _326_rapport_data as d
from research import _327_rapport_lora as q
from research import _328_qwen35_files as repo
import torch
import transformers as tr
import peft


def load():
    assert tr.__version__=='5.8.0'
    hashes=json.loads((d.OUT/'4b-hashes.json').read_bytes())
    assert set(hashes)==set(repo.FILES)
    for n,h in hashes.items():
        assert d.sha(repo.WEIGHTS/n)==h,n
    q.setup()
    tok=tr.AutoTokenizer.from_pretrained(repo.WEIGHTS,local_files_only=True,trust_remote_code=False)
    cfg=tr.Qwen3_5TextConfig.from_pretrained(repo.WEIGHTS,local_files_only=True)
    bnb=tr.BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
                              bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16,
                              llm_int8_skip_modules=['lm_head','in_proj_a','in_proj_b'])
    net,info=tr.Qwen3_5ForCausalLM.from_pretrained(
        repo.WEIGHTS,config=cfg,local_files_only=True,trust_remote_code=False,use_safetensors=True,
        dtype=torch.bfloat16,quantization_config=bnb,attn_implementation='sdpa',device_map={'':0},output_loading_info=True)
    print('load', {k:len(vals or []) for k,vals in info.items()},flush=True)
    for key in ('missing_keys','unexpected_keys','mismatched_keys','error_msgs'):
        if info.get(key):
            print(key,list(info[key])[:4],flush=True)
            raise ValueError('텍스트 모듈 불일치')
    net.requires_grad_(False)
    net.config.use_cache=False
    assert tok.eos_token=='<|im_end|>'
    net.generation_config.eos_token_id=[tok.eos_token_id,tok.pad_token_id]
    assert all(p.is_cuda for p in net.parameters())
    return net,tok


def trial(mode,tag,count='128',batch='2'):
    assert tag.isalnum()
    out=d.OUT/tag
    bs,n=int(batch),int(count)
    assert mode in ('train','reload','resume')
    start=time.perf_counter()
    if mode=='train':
        out.mkdir()
    net,tok=load()
    elapsed=time.perf_counter()-start
    if mode=='reload':
        stats=json.loads((out/'final.json').read_bytes())
        n,bs=stats['n'],stats['bs']
    names=['train','validation'] if mode!='reload' else ['validation','test']
    data=d.fetch(d.OUT/'split03',names)
    # 짧은 범위부터 검증한다. 실제로 고른 행의 위치를 기록해 전체 학습과 구분한다.
    ids={};inputs={}
    for k,rows in data.items():
        ids[k]=[]
        inputs[k]=[]
        for i,r in enumerate(rows):
            x,y=q.encode(tok,r)
            if len(x)+len(y)<=256:
                ids[k].append(i)
                inputs[k].append((x,y))
            if len(ids[k])==(n if k=='train' else 24):
                break
    val=inputs['validation']
    if mode=='reload':
        assert stats['pid']!=os.getpid() and stats['ids']['validation']==ids['validation']
        chosen=out/stats['folder']
        assert d.sha(chosen/'adapter_model.safetensors')==stats['weights']
        net=q.base.attach_adapter(net,chosen)
        held=q.score(net,tok,val,bs)
        assert abs(held-stats['validation'])<.01
        test=q.score(net,tok,inputs['test'],bs)
        example=q.infer(net,tok,[json.loads(d.EVAL.read_bytes())['monitor'][0]],48)
        result=dict(loss=held,test=test,ids=ids,pid=os.getpid(),probe=example,init_sec=elapsed,
                    weights=stats['weights'],peak=torch.cuda.max_memory_allocated())
        d.write(out/'reload.json',result)
        print('reload',result['loss'],test,example,flush=True)
        return
    assert len(ids['train'])==n and n%bs==0
    net=peft.get_peft_model(net,peft.LoraConfig(r=8,lora_alpha=16,lora_dropout=.04,
             target_modules=['q_proj','v_proj'],layers_to_transform=[27,31],task_type='CAUSAL_LM'))
    params=[p for p in net.parameters() if p.requires_grad]
    assert len(params)==8
    initial=[p.detach().clone()for p in params]
    opt=torch.optim.AdamW(params,lr=.00008,weight_decay=.01)
    metadata=dict(n=n,bs=bs,seed=q.SEED,trainable=sum(p.numel()for p in params),load_seconds=elapsed,
                  revision=repo.REV,pid=os.getpid(),ids=ids,split=d.sha(d.OUT/'split03/split.json'),
                  lr=.00008,torch=torch.__version__,transformers=tr.__version__,seen=0,updates=0,seconds=0.,
                  val_history=[])
    if mode=='resume':
        assert not (out/'final.json').exists()
        last=sorted(p.parent for p in out.glob('step-*/done.json'))[-1]
        prev=json.loads((last/'done.json').read_bytes())
        assert all(prev[k]==metadata[k]for k in ('n','bs','ids','split','revision'))
        assert d.sha(last/'optimizer.pt')==prev['optimizer'] and d.sha(last/'adapter_model.safetensors')==prev['weights']
        peft.set_peft_model_state_dict(net,q.load_file(str(last/'adapter_model.safetensors')))
        st=torch.load(last/'optimizer.pt',weights_only=True,map_location='cpu')
        opt.load_state_dict(st['opt'])
        torch.set_rng_state(st['cpu'])
        torch.cuda.set_rng_state(st['gpu'])
        metadata=prev
        metadata['pid']=os.getpid()

    def save():
        step=metadata['seen']
        folder=out/f'step-{step:05}'
        while folder.exists():
            folder=folder.with_name(folder.name+'-next')
        folder.mkdir()
        net.peft_config['default'].base_model_name_or_path='Qwen/Qwen3.5-4B'
        net.save_pretrained(folder,save_embedding_layers=False)
        torch.save(dict(opt=opt.state_dict(),cpu=torch.get_rng_state(),gpu=torch.cuda.get_rng_state()),folder/'optimizer.pt')
        metadata.update(optimizer=d.sha(folder/'optimizer.pt'),folder=folder.name,weights=d.sha(folder/'adapter_model.safetensors'),
                        changed=sum(not torch.equal(p,i) for p,i in zip(params,initial)),
                        l2=math.sqrt(sum(float((p.detach()-i).square().sum()) for p,i in zip(params,initial))),
                        peak=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved())
        d.write(folder/'done.json',metadata)
        print('4B',step,metadata['updates'],metadata['seconds'],metadata['val_history'],metadata['peak'],flush=True)

    if mode=='train':
        metadata['validation']=q.score(net,tok,val,bs)
        metadata['val_history'].append([0,metadata['validation']])
        save()
    with (out/f'loss-{time.time_ns()}.jsonl').open('x') as log:
        for i in range(metadata['seen'],n,bs*2):
            net.train()
            opt.zero_grad(set_to_none=True)
            t=time.perf_counter()
            group=inputs['train'][i:i+2*bs]
            length=sum(len(y)for _,y in group)
            step_loss=0.
            for j in range(0,len(group),bs):
                l,m=q.loss(net,q.pack(tok,group[j:j+bs]))
                weighted=l*(m/length)
                weighted.backward()
                step_loss+=float(weighted.detach())
            torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True)
            opt.step()
            torch.cuda.synchronize()
            end=i+len(group)
            metadata.update(updates=metadata['updates']+1,seconds=metadata['seconds']+time.perf_counter()-t,seen=end)
            print(json.dumps(dict(seen=end,loss=step_loss,labels=length,seconds=metadata['seconds'])),file=log,flush=True)
            if end%64==0 or end==n:
                metadata['validation']=q.score(net,tok,val,bs)
                metadata['val_history'].append([end,metadata['validation']])
                save()
                if metadata['validation']>min(v for _,v in metadata['val_history'])+.035:
                    metadata['early_stop']=True
                    break
    metadata['total']=time.perf_counter()-start
    d.write(out/'final.json',metadata)


if __name__=='__main__':
    trial(*sys.argv[1:])

