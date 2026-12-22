"""368. 354·363·365 실측 JSONL과 별도 AI 판독표를 합산한다. 01/01_basic.py 69~83.
단일 답변률과 검색 성공 시의 조건부 활용률을 분리한다. 중복 프롬프트의 지연은 한 번만 센다.
"""
from collections import Counter
from pathlib import Path
from statistics import median,mean
from math import ceil
import json, sys
OUT=Path(__file__).resolve().parents[1]/'.verification/second-04'


def rows(tag,key):
    return [json.loads(x) for x in (OUT/tag/(key+'.jsonl')).read_text('utf8').splitlines()]


def stats(z):
    z=sorted(z)
    return {'p50':median(z),'p95':z[ceil(.95*len(z))-1],'n':len(z)} if z else {}


def score(seq):
    times=[z['sec'] for z in seq if not z.get('reused')]
    return dict(n=len(seq),**{k:sum(bool(z.get(k)) for z in seq)
                        for k in ('cue','polite','repeat','mixed','clean','question','intrusive','returned')},
                latency=stats(times),end_by_limit=sum(z.get('stop')=='length' for z in seq),
                longest=max(z.get('tokens',z.get('output',0)) for z in seq))


def gen(tag,judge):
    data=rows(tag,'all')
    d=data[:24]
    assert len(data)==56 and all(r['set']=='daily'for r in d)
    lost=judge['memoryMiss']
    return dict(auto=score(d),first=d[0]['sec'],warm=stats([z['sec'] for z in data[1:]]),
                daily_fit=len(judge['acceptable']),unsupported=len(judge['invent']),advice=len(judge['advice']),
                memory=32-len(lost),false_recall=len(judge['falseRecall']),
                memory_by_length={n:sum(z['id']not in lost for z in data[24+8*i:32+8*i])
                                  for i,n in enumerate((5,10,20,32))},memory_auto=score(data[24:]))


def combine(name,judge):
    group=rows('inline01','responses') if name=='inline' else [r for r in rows('combined01','responses') if r['method']==name]
    assert len(group)==34
    evidence=[x for x in group if x['block'] in ('known','context')]
    facts=[x for x in group if x['block']=='known']
    missing=[x for x in group if x['block']=='absent']
    retrieved=[x for x in evidence if x['retrieved']]
    right=[x for x in facts if x['id']in judge['ok']]
    bad=[x for x in facts if x['id']in judge['bad']]+[x for x in missing if x['id']in judge['wrong']]
    assert all(x['event'] is None or x['account']==x['event']['account'] and x['event']['id']<90 for x in group)
    return dict(requests=len(group),new_calls=sum(not x.get('reused') for x in group),
        retrieved=len(retrieved),used=sum(x['id']in judge['ok']+judge['context'] for x in retrieved),
        facts=len(right),facts_found=sum(x['retrieved']for x in facts),known_wrong=len(judge['bad']),
        known_refused=12-len(right)-len(judge['bad']),rightly_unknown=12-len(judge['wrong']),
        absent_wrong=len(judge['wrong']),context=len(judge['context']),forced=len(judge['forced']),
        suppressed=sum(not x['returned']for x in right),lost_in_shortening=sum(bool(x['returned'])and
                    not any(k in x['returned']for k in x['yes'].split(',')) for x in right),
        bad_nonempty=sum(bool(x['returned']) for x in bad),latency=stats([x['sec'] for x in group if not x.get('reused')]))


def hardware(mon):
    reads=[x for x in mon if 'gpu' in x]
    if not reads:return {}
    return dict(count=len(reads),errors=len(mon)-len(reads),gpuMean=mean(x['gpu']for x in reads),
                smallest_spare=min(x['limit']-x['commit'] for x in reads),
                **{k:max(x[k]for x in reads)for k in ('gpu','mib','ram','commit','limit')})


def endurance(tag):
    group=rows(tag,'turns')
    mon=rows(tag,'resources')
    assert len(group)==len(set(x['text']for x in group))==100
    def part(a,b):
        seq=group[a:b]
        stats_=sum([z['calls']for z in seq],[])
        snippets=[z for z in mon if 'when'in z and seq[0]['start']-.5<=z['when']<=seq[-1]['end']+.5]
        return dict(engine=Counter(x['engine'] for x in seq),api=len(stats_),retry=sum(z['retry'] for z in seq),
            generation_limit=sum(z['reason']=='length'for z in stats_),maxload=max((z['load']for z in stats_),default=None),
            prompt_max=max((z['prompt']or 0 for z in stats_),default=None),unique=len(set(z['answer'] for z in seq)),
            repeated=sum(any(p['answer']==z['answer'] for p in group[:z['i']-1])for z in seq),
            probes={x['i']:x['hit'] for x in seq if x['expect']},time=stats([z['end']-z['start']for z in seq]),
            gpu_time=stats([z['end']-z['start']for z in seq if z['calls']]),hw=hardware(snippets))
    return dict(first=group[0]['end']-group[0]['start'],all=part(0,100),
                blocks=[part(i,i+25)for i in range(0,100,25)])


def main(source,target):
    assert source.isalnum() and target.isalnum()
    read=json.loads((OUT/(source+'.json')).read_bytes())
    res=dict(models={k:gen(k+'01',j)for k,j in read['model'].items()},
             memory={k:combine(k,j)for k,j in read['combined'].items()},
             soak={k:endurance(k)for k in read['soak']},settings={})
    ds=[rows(tag+'01','all')for tag in read['model']]
    assert all(len({r['hash']for r in case})==1 for case in zip(*ds))
    res['raw_equal']=sum(r['reply']==b['reply']for r,b in zip(rows('chat01','all'),rows('raw01','all')))
    for tag in read['style']:
        items=rows(tag,'responses')
        assert len(items)==76
        res['settings'][tag]={'hw':hardware(rows(tag,'resources'))}
        for part in ('dev','test'):
            results=[z for z in items if z['sample']==part]
            res['settings'][tag][part]={k:score([z for z in results if z['profile']==k])
                                        for k in sorted(set(z['profile']for z in results))}
    with (OUT/(target+'.json')).open('x',encoding='utf8') as f:
        json.dump(res,f,ensure_ascii=False,indent=1)


if __name__=='__main__':main(*sys.argv[1:])
