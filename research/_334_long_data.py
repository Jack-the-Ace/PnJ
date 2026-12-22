"""334. 091 원천과 326 자료의 턴 연결 검산. 06/03 셀 6, 07/05 셀 10의 로컬 입력 처리.
원문은 파일에 쓰지 않는다. 시험 세션과 사용자의 대화를 학습 경로로 받지 않는다.
"""
from collections import Counter
import json
import random
import re
import sys
import statistics
from research import _326_rapport_data as d


def raw(out):
    from research._091_phase11_data import korean_sessions
    def signature(row):
        return d.digest(json.dumps(row['turns'],ensure_ascii=False,sort_keys=True)),len(row['turns'])
    source={}
    summary=Counter()
    for split in ('train','validation'):
        for row in korean_sessions(split):
            key=(split,row['id'])
            source[key]=signature(row)
            summary['raw']+=1
            summary['raw_turns']+=len(row['turns'])
    with d.DATA.open(encoding='utf8') as r:
        for line in r:
            x=json.loads(line)
            key=(x['split'],x['id'])
            ok=source.get(key)==signature(x)
            summary['aligned' if ok else 'mismatch']+=1
            summary['retained_turns']+=len(x['turns'])
            summary['turns_'+str(len(x['turns']))]+=1
    print(summary,flush=True)
    d.write(out,summary)


def dist(lengths):
    l=sorted(lengths)
    return dict(n=len(l),min=l[0],median=statistics.median(l),p90=l[int(len(l)*.90)],p95=l[int(len(l)*.95)],max=l[-1],
                bins={f'{a+1}..{b}':sum(a<n<=b for n in l)for a,b in
                      [(0,256),(256,384),(384,512),(512,768),(768,1023),(1023,1535),(1535,2047),(2047,4096),(4096,8192)]})


def get_real(folder):
    splits=json.loads((folder/'real.json').read_bytes())
    ids={r['key']:r for rows in splits.values() for r in rows}
    found={}
    with d.DATA.open(encoding='utf8') as stream:
        for line in stream:
            key=d.digest(line)
            if key in ids:
                found[key]=[t['text'].strip() for t in json.loads(line)['turns'][:ids[key]['end']+1]]
    return {k:[found[r['key']] for r in rows] for k,rows in splits.items()}


def make(folder):
    from research import _327_rapport_lora as q
    tok=q.base.tokenizer_for_base()
    def length(row):
        x=tok.encode(q.make_input(tok,row[:-1]),add_special_tokens=False)
        y=tok.encode(row[-1],add_special_tokens=False)
        return len(x)+len(y)+1

    folder.mkdir()
    prior=json.loads((d.OUT/'split03/split.json').read_bytes())
    short=d.fetch(d.OUT/'split03',prior.keys())
    stats={k:dist([length(row)for row in items])for k,items in short.items()}
    stats['short_windows']=Counter(len(x) for x in short['train'])
    guard=d.Protected()
    for name in ['validation','test']:
        guard.add(d.normal(t)for row in short[name] for t in row)
    exam=json.loads((d.OUT/'long-eval.json').read_bytes())
    guard.add(d.normal(t)for row in exam for turn in row['turns']for t in turn)
    guard.add(d.normal(row['query'])for row in exam)
    guard.add(d.normal(s)for row in json.loads(d.EVAL.read_bytes())['cases'] for s in row['turns'])
    # 기존 검증·시험 대화는 제외한다. 선행 훈련 입력의 긴 문맥은 같은 훈련 구획에서만 허용한다.
    earlier=json.loads((d.OLD/'split.json').read_bytes())
    previous={r['key'] for group in prior.values() for r in group}|set(earlier['train']+earlier['valid'])
    avoid=d.Protected()
    avoid.add(d.normal(t) for row in short['train'] for t in row)
    stats['long_status']=counts=Counter()
    pools={'train':[],'validation':[]}
    lengths=[]
    with d.DATA.open(encoding='utf8') as stream:
        for line in stream:
            x=json.loads(line)
            key=d.digest(line)
            if key in previous and x['split']!='train':
                counts['prior']+=1
                continue
            ts=x['turns']
            s=next((i for i in range(len(ts)-1,8,-1) if ts[i]['role']=='listener'
                     and d.polite(ts[i]['text'].strip()) and '조언' not in ts[i]['strategies']),None)
            if s is None:
                counts['target']+=1
                continue
            if [t['role'] for t in ts[:s+1]]!=['speaker','listener']*((s+1)//2):
                counts['order']+=1
                continue
            xs=[t['text'].strip() for t in ts[:s+1]]
            if (not all(re.fullmatch("[가-힣 !.,?~'\"…]{3,300}",a) for a in xs)
                    or d.RISK.search(' '.join(xs))
                    or re.search('님[이가은는 ]|의료|중독|임신|정신건강|우울|학대|암환|폭행|정치|성생활|교회|월급|진료|고소|송금|부고|모욕|실명|종양|유서|[가-힣] 씨[,. ]|[가-힣]씨[!?,.]|아들 이름|욕설',' '.join(xs))):
                counts['risk']+=1
                continue
            if (not all(d.POLITE.search(a)for a in xs[1::2]) or len(set(map(d.normal,xs)))!=len(xs)
                    or len(d.normal(xs[-1]))<12 or re.search('하세요|보세요|셔야|하면 좋|해 보|하는 게|하는게|해야|하셔|좋겠|권해',xs[-1])):
                counts['tone']+=1
                continue
            forms={d.normal(t)for t in xs}|{d.normal(x['situation'])}
            if guard.hits(forms) or (x['split']=='validation' and avoid.hits(forms)):
                counts['overlap']+=1
                continue
            length_real=length(xs)
            lengths.append(length_real)
            if length_real<513:
                counts['short']+=1
                continue
            item=dict(key=key,cid=d.digest(x['id']),end=s,tokens=length_real)
            pools[x['split']].append((item,forms))
    rng=random.Random(334)
    parts={'train':[],'validation':[],'test':[]}
    rng.shuffle(pools['validation'])
    for name in ['test','validation','train']:
        kept=set()
        pool=pools['validation' if name=='test' else name]
        if name=='train':
            rng.shuffle(pool)
            pool.sort(key=lambda row:row[0]['tokens']<1024)
        limit=len(pool) if name=='train' else max(2,len(pools['validation'])//2)
        for item,text in pool:
            if guard.hits(text):
                continue
            parts[name].append(item)
            kept.update(text)
            if len(parts[name])>=limit:
                break
        guard.add(kept)
        counts[name+'_before']=len(pool)
        stats[name+'_long']=dist([r['tokens']for r in parts[name]])if parts[name] else None
    stats['length_candidate']=dist(lengths)
    stats['train_conversations_shared_only_with_prior_train']=sum(r['key'] in previous for r in parts['train'])
    stats['turns_train']=Counter(r['end']+1 for r in parts['train'])
    d.write(folder/'real.json',parts)
    d.write(folder/'length.json',stats)
    print(counts,stats['train_long'],stats['validation_long'],stats['test_long'])


if __name__=='__main__':
    cmd,tag=sys.argv[1:]
    assert tag.isalnum()
    if cmd=='raw':
        raw(d.OUT/(tag+'.json'))
    elif cmd=='real':
        make(d.OUT/tag)

