"""339. 06/03 셀 6, 326의 분할을 보존하고 원문 대신 겹침 수와 학습 단위의 지문만 검산한다.
긴 평가의 공통 지시문은 내용 비교에서 제외한다. 336 언어 자료는 세션 연결 분류 전용이다.
"""
import json
import random
import sys
from research import _326_rapport_data as d, _334_long_data as raw


def read(path):
    return json.loads(path.read_bytes())


def audit(path):
    from research import _337_long_lora as ext, _338_rapport_compare as ev
    splits=read(d.OUT/'split03/split.json')
    short=d.fetch(d.OUT/'split03',splits)
    long=raw.get_real(d.OUT/'length03')
    ids=read(d.OUT/'length03/real.json')
    prior=read(d.OLD/'split.json')
    old=set(prior['train'])
    old_text=[]
    with d.DATA.open(encoding='utf8') as f:
        for line in f:
            if d.digest(line) in old:
                old_text.append([t['text'] for t in json.loads(line)['turns'][:4]])
    assert len(old_text)==len(old)==512
    frozen=ev.fixed()
    assert all(item['n']==len(item['turns'])+1 for item in frozen)
    ref={'memory':[ev.context(x)for x in frozen], 'general':[x['turns'] for x in ev.ev.inputs()]}
    rng=random.Random(337)
    own=[ext.callbacks(i,rng)for i in range(128)]
    plan=read(d.OUT/'long01/plan.json')['order']
    runs=dict(old=old_text,short=short['train'],extended=long['train'],authored=[own[i] for k,i,*_ in plan if k=='authored'],
              hf4plus=[short['train'][i]for i in read(d.OUT/'q4trial01/final.json')['ids']['train']])
    result={'one_turn':'사용자 한 번과 답변 한 번. 마지막 요청 직전까지 고정한 대화 쌍을 제공하고 마지막 응답만 새로 추론.',
            'lengths':{str(n):sum(x['n']==n for x in frozen) for n in [5,10,20,32]},
            'sha':[d.sha(d.EVAL),d.sha(d.OUT/'long-eval.json')],'overlap':{}}
    for task,questions in ref.items():
        guard=d.Protected()
        guard.add(d.normal(s)for row in questions for s in row)
        for run,rows in runs.items():
            strings={d.normal(s)for row in rows for s in row}
            exact=len(strings & guard.lengths.keys())
            similar=sum(guard.hits([s]) for s in strings-guard.lengths.keys())
            result['overlap'][task+'_'+run]=dict(rows=len(rows),unique=len(strings),exact=exact,similar=similar)
    sets={name:{r['cid'] for r in splits[name]+ids[name]}for name in splits}
    result['cid']={a+'_'+b:len(sets[a]&sets[b])for a in sets for b in sets if a<b}
    result['old_in_new_eval']=len(old & {r['key']for n in ['validation','test']for r in splits[n]+ids[n]})
    initial=read(d.OUT/'length02/real.json')
    result['expanded']=len({i['key']for i in ids['train']}-{i['key']for i in initial['train']})
    d.write(path,result)
    print(result,flush=True)


def measure(dataset,out):
    from research import _336_multisession as three
    from research._041_reviewed_training import tokenizer_for_base
    tok=tokenizer_for_base()
    pairs,counts=three.gather(dataset)
    source=read(d.OUT/'sessions02'/(dataset+'.json'))
    assert dict(counts)==source['counts']
    stats={}
    for name,rows in pairs.items():
        # 토크나이저로 길이만 계산. 개인 간 대화를 생성 모델에 넘기지 않는다.
        counts=[len(tok.encode(a+' '+b+' '+c,add_special_tokens=False)) for a,b,c,*_ in rows]
        stats[name]=dict(plain_token_dist=raw.dist(counts),keys=[d.digest('|'.join(x[:3]))for x in rows])
    d.write(out/(dataset+'.json'),stats)
    print(dataset,stats['train']['plain_token_dist'],flush=True)


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    folder=d.OUT/sys.argv[1]
    folder.mkdir()
    audit(folder/'overlap.json')
    from research import _336_multisession as three
    for name in [three.old.NEW,three.old.OLD]:
        measure(name,folder)

