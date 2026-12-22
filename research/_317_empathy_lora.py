"""317. 091의 AI Hub 71305 정제본을 연구 전용으로 사용. 대화 원문은 결과에 저장하지 않는다.
수업 07/05 fine tuning_lora 셀 10과 041의 로컬 NF4. 최근 세 발화 후 경청자의 답변 부분만 학습한다.
"""
import hashlib,json,random,re,sys,time
from pathlib import Path
from research import _041_reviewed_training as base
base.offline()
import torch
from peft import LoraConfig,get_peft_model
from transformers import set_seed
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/processed/phase11/clean/aihub71305.jsonl'
PROMPT='상대의 말을 주의 깊게 듣고 짧고 자연스럽게 공감해 주세요. 먼저 충고하지 마세요.'
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def corpus():
    # 정제 분할을 유지하고, 전화·위치·개인 식별 단서와 불분명한 역할·명령·비경청 전략 제외
    result={'train':[],'validation':[]}
    ids=set()
    with DATA.open(encoding='utf8')as f:
        for line in f:
            d=json.loads(line)
            turns=d['turns'][:4]
            if [t['role']for t in turns]!=['speaker','listener']*2 or '조언'in turns[3]['strategies']:continue
            texts=[t['text'].strip()for t in turns]
            if not all(re.fullmatch(r'[가-힣 ,.?!~]{6,72}',s)for s in texts):continue
            if re.search(r'주소|전화|번호|학교|이름|병원|회사|계좌|씨[가를는 ]|동네|살고|직장|선생|대표|선배|과장|부장|대학|거주|시청|지하철|아파트|초등|고등|역에|님|자살|자해|죽|범죄|폭력|질병|내과|진단|서울|부산|우리집|사는 곳|개인|신상|[가-힣]{2}(구|시|동|역)에서',' '.join(texts)):continue
            keys={h(re.sub('[^가-힣]','',s)) for s in [*texts,d['situation']]}
            if keys & ids:continue
            ids.update(keys)
            result[d['split']].append((h(line),texts))
    for rows in result.values():random.Random(317).shuffle(rows)
    return result
def write(path,d):path.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf8')
def run(action,tag):
    start=time.perf_counter()
    out=ROOT/'.verification/second-01'/tag
    if action!='reload':out.mkdir(exist_ok=False)
    set_seed(317);torch.set_num_threads(3)
    ds=corpus();tok=base.tokenizer_for_base()
    def encode(row):
        key,ss=row
        hist=[{'role':'system','content':PROMPT}]+[dict(role=role,content=s)for role,s in zip(['user','assistant','user'],ss[:3])]
        prefix=tok.apply_chat_template(hist,add_generation_prompt=True,tokenize=False,enable_thinking=False)
        x=tok.encode(prefix,add_special_tokens=False);y=tok.encode(ss[-1]+'<|im_end|>',add_special_tokens=False)
        return key,torch.tensor([x+y]),torch.tensor([[-100]*len(x)+y])
    small=action=='pilot'
    valid=list(map(encode,ds['validation'][:4 if small else 64]))
    train=list(map(encode,ds['train'][:6 if small else 512]))
    stats=dict(seed=317,revision=str(base.SNAPSHOT.name),pid=__import__('os').getpid(),input_sha=base.fingerprints(DATA.parent,[DATA.name]),
        clean_rows=25893,eligible={k:len(t)for k,t in ds.items()},rejected=25893-sum(map(len,ds.values())),train=len(train),valid=len(valid),lr=0.0001,rank=8,alpha=16,batch=1,epochs=1,torch=torch.__version__)
    print(stats,flush=True)
    if action!='reload':write(out/'split.json',dict(train=[x[0]for x in train],valid=[x[0]for x in valid]))
    else:assert json.loads((out/'split.json').read_bytes())['valid']==[x[0]for x in valid]
    model=base.load_base()
    model.config.use_cache=False
    def loss(row):
        _,a,b=row
        return model(input_ids=a.cuda(),labels=b.cuda()).loss
    @torch.no_grad()
    def score():
        model.eval()
        return sum(float(loss(t))for t in valid)/len(valid)
    if action=='reload':
        from peft import prepare_model_for_kbit_training
        model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=False)
        model=base.attach_adapter(model,out/'adapter')
        stats['after']=score()
        stats['adapter']=base.fingerprints(out/'adapter',base.ADAPTER_FILES)
        assert abs(stats['after']-json.loads((out/'metrics.json').read_bytes())['after'])<.01
    else:
        from peft import prepare_model_for_kbit_training
        model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False})
        stats['before']=score()
        model=get_peft_model(model,LoraConfig(r=8,lora_alpha=16,target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM',lora_dropout=0))
        params=[p for p in model.parameters()if p.requires_grad]
        stats['params']=sum(p.numel()for p in params)
        init=[p.detach().clone()for p in params]
        opt=torch.optim.AdamW(params,lr=stats['lr'],weight_decay=0)
        model.train();t0=time.perf_counter()
        with (out/'loss.jsonl').open('x')as f:
            for step,row in enumerate(train,1):
                opt.zero_grad(set_to_none=True)
                l=loss(row);l.backward()
                torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True);opt.step()
                print(json.dumps([step,float(l.detach()),time.perf_counter()-t0]),file=f,flush=True)
                if step%128==0 and step<len(train):model.save_pretrained(out/f'step-{step}')
        stats.update(updates=step,seconds=time.perf_counter()-t0,changed=sum(not torch.equal(p,i)for p,i in zip(params,init)))
        stats['after']=score()
        model.save_pretrained(out/'adapter')
        stats['adapter']=base.fingerprints(out/'adapter',base.ADAPTER_FILES)
    stats.update(total=time.perf_counter()-start,peak=torch.cuda.max_memory_allocated())
    write(out/('reload.json'if action=='reload'else 'metrics.json'),stats)
    print(stats,flush=True)
if __name__=='__main__':run(*sys.argv[1:])

