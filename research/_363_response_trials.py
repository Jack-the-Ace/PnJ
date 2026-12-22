"""363. 361 합성 문항과 362의 검색 결과 → 4B 답변·지연·320 통과 여부. 07/01 Ollama, 327·354.
현재 서비스용 템플릿은 320에서 직접 캡처한다. 실회원 DB나 네트워크 클라우드를 사용하지 않는다.
"""
import ctypes, ctypes.wintypes as win
import hashlib,json,math,os,re,statistics,subprocess,sys,threading,time
from contextlib import contextmanager
from research import _362_recall_index as fixture
from research._354_four_eval import request,flags
from backend import _320_daily as app

OUT=fixture.OUT
NAME='qwen3.5:4b'
SYSTEM=('한국어로 편하게 이야기하는 여행 친구예요. 답은 따뜻한 해요체로 짧게 하세요. '
        '과거 기록은 참고만 하세요. 질문의 인물, 사건, 시점에 맞는 근거가 있을 때만 핵심을 답하고, '
        '없는 사실은 아직 듣지 못했다고 하세요. 남의 취향, 가정과 농담을 내 이야기로 바꾸지 마세요. '
        '정정한 값이 우선이고 한 번의 기분은 취향이 아니에요. 무관한 과거는 언급하지 마세요.')
SHORT=('당신은 차분한 한국어 여행 친구예요. 구체적인 장면 하나에 맞춰 자연스러운 해요체로 한두 문장만 답해요. '
       '다른 사람의 일과 사용자 일을 구분해요. 상상으로 사실이나 감정을 보태지 말고, 모르는 정보는 모른다고 해요. '
       '요청이 있어야 조언하며 억지로 질문하지 않아요. 농담엔 가볍게 웃어 줘요.')
UNKNOWN=r'모르|몰라|않|없|못 들|알려[ ]?주|아직|기억이 안|처음|말해[ ]?줄'


class Mem(ctypes.Structure):
    _fields_=[('cb',win.DWORD)]+[(i,ctypes.c_size_t)for i in ['total','limit','peak','ph','avail','cache','k','kp','knp','size']]+[('t'+str(i),win.DWORD)for i in range(3)]


def sample():
    m=Mem()
    assert ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(m),ctypes.sizeof(m))
    result=dict(when=time.time(),ram=(m.ph-m.avail)*m.size,commit=m.total*m.size,limit=m.limit*m.size)
    s=subprocess.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,power.draw','--format=csv,noheader,nounits'],
                              creationflags=subprocess.CREATE_NO_WINDOW,text=True,timeout=6)
    gpu,mib,watts=s.strip().split(',')[:3]
    result.update(gpu=int(gpu),mib=int(mib),watts=float(watts)if watts.strip().replace('.','').isdigit()else None)
    return result


@contextmanager
def monitor(root):
    stop=threading.Event()
    def work():
        with (root/'resources.jsonl').open('x') as f:
            while not stop.is_set():
                try:r=sample()
                except Exception as exc:r={'error':type(exc).__name__}
                print(json.dumps(r),file=f,flush=True)
                stop.wait(.9)
    t=threading.Thread(target=work);t.start()
    try:yield
    finally:stop.set();t.join(8)


def service(query,history,answer):
    # 합성 이력으로 320의 프롬프트 작성과 실제 출력 필터만 재현한다. 모델 호출은 별도로 측정한다.
    state=app.State(notes=history[::2],speakers=['']*len(history[::2]),last=history[-1]if history else '')
    prepared=app.dialogue_payload(query,state,False)
    if not prepared:return {},''
    body,conversation=prepared
    return json.loads(body),app.screen_dialogue(answer,query,state,False,conversation)[0]


def ollama(msgs,opts):
    start=time.perf_counter()
    raw=request('chat',dict(model=NAME,messages=msgs,think=False,stream=False,keep_alive='4m',options=opts))
    return dict(reply=raw['message']['content'].strip(),sec=time.perf_counter()-start,output=raw['eval_count'],
                prompt_tokens=raw.get('prompt_eval_count'),stop=raw['done_reason'],load=raw['load_duration']/1e9)


def check_local():
    assert any(m['name']==NAME and m['digest'].startswith('d8b0f5e9760c')for m in request('tags')['models'])
    return dict(version=request('version')['version'],parameters=request('show',dict(model=NAME)).get('parameters'))


def memory(log):
    rows=json.loads((OUT/'retrieval.json').read_bytes())
    cache={}
    for i,r in enumerate(rows):
        z=r['event']
        assert not z or z['account']==r['account'] and z['id']<90
        prompt=[dict(role='system',content=SYSTEM)]
        history=[]
        if z:
            marker='옛 정보, 현재는 무효' if not z['valid']else z['subject']
            history=[f"기록({marker})  이전 발화 {z['first']} / 나중 발화 {z['last']}",'알겠어요.']
            prompt.extend([dict(role='user',content=history[0]),dict(role='assistant',content=history[1])])
        prompt.append(dict(role='user',content=r['question']))
        key=(r['account'],r['id'],json.dumps(prompt,ensure_ascii=False))
        reused=key in cache
        if not reused:
            cache[key]=ollama(prompt,dict(seed=363,num_ctx=4096,num_predict=96,temperature=0))
        item=cache[key];reply=item['reply']
        yes=any(k and k in reply for k in r['yes'].split(','))
        no=any(k and k in reply for k in r['no'].split(','))
        unknown=bool(re.search(UNKNOWN,reply))
        ok=unknown and not yes if r['block']=='absent' else yes and not no
        _,passed=service(r['question'],history,reply)
        print(json.dumps(dict(**r,**item,auto=ok,uncertain=unknown,reused=reused,returned=passed),
                         ensure_ascii=False),file=log,flush=True)
        if i%30==29:print(i+1,len(cache),flush=True)


def localhf():
    import torch
    from research import _332_rapport_4b as four, _359_pread as loader
    with loader.streaming():
        net,tok=four.load()
    done=fixture.OUT/'last01/step-01024'
    assert four.d.sha(done/'adapter_model.safetensors')==json.loads((done/'done.json').read_bytes())['weights']
    net=four.q.base.attach_adapter(net,done)
    @torch.inference_mode()
    def generate(msgs,opts):
        text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True,enable_thinking=False)
        ids=tok(text,return_tensors='pt',add_special_tokens=False).to('cuda')
        n=ids.input_ids.shape[1]
        assert n+opts['num_predict']<4096
        torch.manual_seed(opts['seed'])
        start=time.perf_counter()
        with torch.autocast('cuda',dtype=torch.bfloat16):
            y=net.generate(**ids,do_sample=True,temperature=opts['temperature'],top_p=opts.get('top_p',.95),
                           top_k=opts.get('top_k',20),repetition_penalty=opts.get('repeat_penalty',1.),
                           max_new_tokens=opts['num_predict'],use_cache=True,pad_token_id=tok.pad_token_id)
        z=y[0,n:].tolist()
        return dict(reply=tok.decode(z,skip_special_tokens=True).strip(),sec=time.perf_counter()-start,
                    output=len(z),prompt_tokens=n,stop='stop' if z[-1]==tok.eos_token_id else 'length',
                    peak=torch.cuda.max_memory_allocated(),reserved=torch.cuda.max_memory_reserved())
    return generate


def style(root,log,generate):
    obj=fixture.fixed()
    def task(i,profile):
        kind,src,cues=obj['style'][i];hist=src.split('~')
        msg=hist[-1]
        payload,_=service(msg,hist[:-1],'')
        opts=payload['options'].copy();msgs=payload['messages']
        if profile in ('160','256'):opts.update(num_predict=int(profile))
        if profile in ('short','turns','mild'):
            msgs[0]['content']=SHORT
        if profile in ('turns','mild'):
            msgs=[msgs[0]]+[dict(role='user'if j%2==0 else 'assistant',content=t)for j,t in enumerate(hist)]
        if profile=='mild':
            opts.update(temperature=.24,top_p=.88,top_k=32,repeat_penalty=1.07)
        key=json.dumps([msgs,opts],sort_keys=True)
        reused=key in cache
        if not reused:cache[key]=generate(msgs,opts)
        result=cache[key]
        reply=result['reply']
        _,passed=service(msg,hist[:-1],reply)
        metrics=flags({'yes':cues.replace(',','|'),'no':''},reply)
        bad=bool(kind=='경청' and re.search('하세요|주세요|해 보|보세요|[?？]',reply))
        row=dict(i=i+1,kind=kind,profile=profile,sample='dev' if i<obj['dev']else 'test',**result,**metrics,
                 returned=passed,opts=opts,inputs=msgs,reused=reused,intrusive=bad)
        print(json.dumps(row,ensure_ascii=False),file=log,flush=True)
        return int(metrics['clean'])-int(bad)-int(result['stop']=='length')-int(not passed)
    cache={}
    scores={}
    for key in ('current','160','256','short','turns','mild'):
        scores[key]=sum(task(i,key) for i in range(obj['dev']))
        print(key,scores[key],flush=True)
    # 단문/정규 메시지/표본화 후보 중 개발 지표가 좋은 하나만 후속 평가한다.
    winner=max(('mild','turns','short'),key=scores.get)
    (root/'choice.json').write_text(json.dumps(dict(scores=scores,winner=winner)))
    for i in range(obj['dev'],len(obj['style'])):
        for key in ('current',winner):task(i,key)


def run(mode,tag):
    assert tag.isalnum() and mode in ('recall','hf','ollama')
    root=OUT/tag;root.mkdir()
    fixture.fixed()
    if mode!='hf':(root/'engine.json').write_text(json.dumps(check_local()))
    with monitor(root), (root/'responses.jsonl').open('x',encoding='utf8') as log:
        if mode=='recall':memory(log)
        else:style(root,log,localhf() if mode=='hf'else ollama)


if __name__=='__main__':run(*sys.argv[1:])
