"""345. 330·338의 합성 응답 수치와 별도의 문맥 판독을 나란히 둔다.
[수업 기반] 01/01_basic.py 69~83행 목록 집계. 자동 키워드, AI 판독, 사람 판독은 서로 대체할 수 없다.
"""
import re
import statistics
import sys
from research import _326_rapport_data as d, _342_rapport_report as r


def decisions(policy,trial,count):
    assert len(trial)==count and [x['id'] for x in trial]==list(range(1,count+1))
    assert all(len(set(v))==len(v) and all(1<=k<=count for k in v)for v in policy.values()if isinstance(v,list))
    return {k:set(v)for k,v in policy.items()if isinstance(v,list)}


def repeat(text):
    # 한 문장 내 이어지는 같은 구절의 반복과, 다른 질문에도 똑같은 답을 돌려준 경우를 구별한다.
    return bool(re.search(r'(.{6,})\1',d.normal(text)))


def evaluate(out,source):
    obj=r.read(source)
    general=[]
    by_item=[]
    for tag,p in obj['general'].items():
        items=r.rows(d.OUT/tag/'results.jsonl')
        meta=r.read(tag+'/surface.json')
        assert meta['eval_sha']==d.sha(d.EVAL)
        groups=decisions(p,items,36)
        general.append([tag,len(items),meta['polite'],meta['cue'],meta['duplicate'],sum(repeat(x['message']) for x in items),
                        *[len(groups[k]) for k in ('natural','intent','fabrication','advice')],
                        round(meta['first'],3),round(meta['warm_median'],3),round(meta['warm_p95'],3),p['why']])
        for x in items:
            by_item.append([tag,x['id'],x['goal'],' → '.join(x['turns']),x['message'],round(x['seconds'],3),
                            int(x['polite']),int(x['cue']),*[int(x['id'] in groups[k])for k in ('natural','intent','fabrication','advice')]])
    r.table(out/'대화비교.csv',['모델','표본','존댓말 표면','단서','정규화 동일 답 초과','한 답 내 6자 이상 연속 반복',
          'AI 자연','AI 의도','AI 근거 이탈','AI 불필요 조언','첫 추론 초','일반 p50 초','일반 p95 초','비고'],general)
    r.table(out/'일반36.csv',['모델','문항','장면','이전 발화와 질문','답변','초','존댓말 자동','단서 자동','AI 자연','AI 의도','AI 근거 이탈','AI 불필요 조언'],by_item)
    memory=[]
    detail=[]
    frozen=r.read('long-eval.json')
    for tag,p in obj['memory'].items():
        trial=r.rows(d.OUT/tag/'memory.jsonl')
        groups=decisions(p,trial,32)
        assert not groups['hit'] & groups['false']
        for x,y in zip(frozen,trial,strict=True):
            assert x['n']==y['n'] and x['kind']==y['kind']
            detail.append([tag,y['id'],x['n'],x['kind'],x['turns'][0][0],x['turns'][1][0],x['query'],y['reply'],
                           int(y['cue']),*[int(y['id']in groups[k]) for k in ('hit','false','natural')],y.get('input',''),round(y['sec'],4)])
        for n in (5,10,20,32,0):
            part=[x for x in trial if not n or x['n']==n]
            ids={x['id']for x in part}
            changed={x['id']for x in part if x['kind']=='correct'}
            memory.append([tag,n or '전체',len(part),sum(x['cue'] for x in part),len(groups['hit']&ids),
                   len(groups['hit']&changed),len(changed),len(groups['false']&ids),len(groups['natural']&ids),
                   len(part)-len({d.normal(x['reply'])for x in part}),sum(repeat(x['reply'])for x in part),
                   round(statistics.median(x['sec'] for x in part),4),p['why'] if not n else ''])
    r.table(out/'문맥비교.csv',['모델','턴','표본','단서 자동','AI 문맥','AI 정정 반영','정정 분모','AI 허위 기억','AI 자연',
        '동일 답 초과','내부 반복','중앙초','비고'],memory)
    r.table(out/'회상32.csv',['모델','문항','턴','검사','처음','다음','질문','답변','단서 자동','AI 문맥','AI 허위 기억','AI 자연','엔진 보고 입력 토큰','초'],detail)
    d.write(out/'판독기준.json',obj)


if __name__=='__main__':
    tag,src=sys.argv[1:]
    assert tag.isalnum() and re.fullmatch(r'[a-zA-Z0-9]+\.json',src)
    path=d.OUT/tag
    path.mkdir()
    evaluate(path,src)

