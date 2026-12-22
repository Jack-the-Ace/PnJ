"""358. 합성 여행 349·351 → 조건별 미시 지표와 독립 근거. 06/03 셀 13 분류 평가.
예약·운영·구체 메뉴·재고는 활동 태그만으로 확인할 수 없다. 지정한 활동군 충족 대리지표만 집계한다.
"""
from collections import Counter
import csv,json,sys
from pathlib import Path
import numpy as np
from research._351_travel_collect import CASES,OUT

LABELS=set('전시 산책 식사 쇼핑 독서 자연 카페 시장 야경'.split())|{'공연 관람'}


def observed(row):
    def attrs(state,key):
        return set(state.get(key,[]))&LABELS
    mind=row['state'] or {}
    states=[mind]+[z for z in row['days'] if z]
    info=set()
    for s in states:
        info|=attrs(s,'desired')|attrs(s,'preferences')|attrs(s,'required')
        info|={'-'+k for k in attrs(s,'avoided')}
    return info


def assess(c,o):
    days=o['days']
    places=[p for a in days for p in a]
    def tags(seq):
        return set(a for p in seq for a in (p.get('activities') or []))
    union=tags(places)
    meets=[k in (tags(days[i]) if i<len(days) else set()) if c.get('byDay') else k in union
           for i,k in enumerate(c['want'])]
    if c.get('district'):
        meets.append(bool(places) and all(p['district']==c['district'] for p in places))
    unknown=len(meets)-sum(meets)
    excluded=c.get('exclude') in union
    if c.get('exclude') and not excluded and (not places or any(not p['activities'] for p in places)):
        unknown+=1
    return dict(ok=bool(places) and not unknown and not excluded,unknown=unknown,excluded=excluded,
                total=len(meets)+int(bool(c.get('exclude'))),missing=c.get('required') and c['required'] not in union,
                route=' / '.join(' → '.join(p['name_ko'] for p in a)for a in days))


def report(tag):
    cases=json.loads(CASES.read_bytes())
    rows=[json.loads(l)for l in (OUT/(tag+'.jsonl')).read_text('utf8').splitlines()]
    assert len(cases)==len(rows)==120
    counts=Counter();table=[];latency=[];edge=[]
    for c,r in zip(cases,rows):
        assert c['id']==r['id']
        if c.get('boundary'):
            edge.append(dict(case=c,response=r));continue
        latency.append(r['seconds'])
        true=set(c['want'])
        if c.get('exclude'):true.add('-'+c['exclude'])
        pred=observed(r)
        counts.update(dict(tp=len(true&pred),fp=len(pred-true),fn=len(true-pred)))
        options=r['options']
        plans=[assess(c,o) for o in options]
        codes=[tuple(tuple(p['id']for p in day) for day in o['days']) for o in options]
        valid=len(codes)==3 and len(set(codes))==3 and all(any(z)for z in codes)
        counts['three']+=valid
        counts['one']+=int(bool(plans) and plans[0]['ok'])
        counts['any']+=any(p['ok']for p in plans)
        counts['n']+=1
        counts['hint']+=r['used']
        for p in plans:
            counts['options']+=1
            counts['unknown']+=p['unknown']
            counts['checks']+=p['total']
            counts['hard']+=int(bool(c.get('required')))
            counts['hard_missing']+=int(bool(p['missing']))
            counts['avoid']+=int(bool(c.get('exclude')))
            counts['avoid_bad']+=p['excluded']
        table.append(dict(id=c['id'],문장=c['text'],기대=sorted(true),추출=sorted(pred),확장=r['hint'] if r['used']else '',
                상태=r['status'],세안=valid,일순위=bool(plans)and plans[0]['ok'],하나이상=any(p['ok']for p in plans),
                조건미확인수=sum(x['unknown']for x in plans),거리나비용평가=False,초=round(r['seconds'],4),
                **{f'안{j+1}':x['route'] for j,x in enumerate(plans)}))
    stats=dict(counts,precision=counts['tp']/max(1,counts['tp']+counts['fp']),
               recall=counts['tp']/max(1,counts['tp']+counts['fn']),
               f1=2*counts['tp']/(2*counts['tp']+counts['fp']+counts['fn']),
               median=float(np.median(latency)),p95=float(np.percentile(latency,95)),
               boundary=[(e['case']['id'],e['response']['status'],len(e['response']['options']),e['response']['used'])for e in edge])
    with (OUT/(tag+'-score.json')).open('x',encoding='utf8')as f:json.dump(stats,f,indent=1)
    with (OUT/(tag+'-detail.csv')).open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,list(table[0]));w.writeheader();w.writerows(table)
    print(tag,stats)


if __name__=='__main__':
    for arg in sys.argv[1:]:report(arg)
