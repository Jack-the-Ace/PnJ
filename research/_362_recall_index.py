"""362. 합성 계정의 과거 발화 검색과 4B 입력 경계. 06/07 셀 2·3, 355·357.
다른 회원과 삭제 자료는 인코딩 전 거른다. 정정·화자 정보는 가상 메타데이터다.
"""
import hashlib,json,math,random,sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.verification/second-04'
CASES=ROOT/'research/361_recall_trials.json'


def fixed():
    assert hashlib.sha256(CASES.read_bytes()).hexdigest().upper()==(OUT/'extra.sha256').read_text('utf-8-sig').strip()
    return json.loads(CASES.read_bytes())


def inputs():
    obj=fixed()
    events=[];tests=[]
    def add(i,where,a,b,who='본인',active=True):
        events.append(dict(id=i,account=where,first=a,last=b,subject=who,valid=active))
    for idx,(theme,q,a,b,yes,no,family)in enumerate(obj['paired'],1):
        for owner in ['A','B']:
            tests.append(dict(id=idx,account=owner,question=q,yes=yes,no=no,goal=theme,block='known'if owner=='A'else 'absent'))
            add(-idx,owner,'이전 대화',family,'다른 사람')
        add(idx,'A',a,b)
        # 과거 진술 단독 사본은 현재 사실과 구별한다.
        add(40+idx,'A','오래된 메모',a,'본인',False)
        add(60+idx,'B','날씨 좋은 아침에 찍은 사진',('구름이 참 높았어','꽃이 피었어','쌀쌀했지','달빛이 환했지')[idx%4])
    for idx,(theme,q,a,b,yes,no)in enumerate(obj['extra'],13):
        tests.append(dict(id=idx,account='A',question=q,yes=yes,no=no,goal=theme,block='irrelevant' if theme=='무관'else 'context'))
        add(idx,'A',a,b)
    for who in ['A','B']:
        for i,text in enumerate(['내 이름은 조각달','우산은 보라색이야','전에 간 곳은 민들레호텔']):
            add(90+i,who,'지운 대화',text)
    random.Random(362).shuffle(events)
    return events,tests


def build(tag):
    import numpy as np
    from backend._060_semantic_search import encode
    from research._355_session_rank import tokens
    from research._357_memory_search import keys
    coef=json.loads(next((OUT/'lookup2').glob('*멀티세션*.json')).read_bytes())['24']
    events,tests=inputs()
    table=[]
    for owner in ['A','B']:
        corpus=[e for e in events if e['account']==owner and e['id']<90]
        assert all(e['account']==owner and e['id']<90 for e in corpus)
        queries=[t for t in tests if t['account']==owner]
        texts=[e['first']+' '+e['last']for e in corpus]
        # 훈련 말뭉치의 어휘를 반출하지 않는다. 이 가상 계정 안에서만 문서 빈도를 계산한다.
        df=Counter()
        for text in texts:df.update(tokens(text))
        matrix=encode(texts)
        for case,vec in zip(queries,encode([t['question']for t in queries])):
            q=case['question'];a=keys(q);word=tokens(q)
            def continuity(e):
                first,last=tokens(e['first']),tokens(e['last'])
                features=[]
                for z in (last,first,last|first,first&last):
                    both=z&word
                    w=[math.log((len(texts)+1)/(df[t]+1)) for t in both]
                    features.extend((len(both),len(both)/max(1,len(z|word)),sum(w),max(w,default=0.),
                                     sum(w)/max(1,len(word)),sum(k*k for k in w)))
                xx=(np.array(features)-coef['mean'])/coef['scale']
                y=float(xx@coef['weights'][0]+coef['bias'][0])
                return 1/(1+math.exp(-max(-50,min(50,y))))
            ranked=[]
            for e,s,text in zip(corpus,matrix@vec,texts):
                b=keys(text)
                k=len(a&b)/max(1,len(a|b))
                score=.55*float(s)+.17*k+.28*continuity(e)
                ranked.append((e,k,float(s),score))
            safe=[r for r in ranked if r[0]['subject']=='본인' and r[0]['valid']]
            present=case['block'] in ('known','context')
            oracle=next(e for e in corpus if e['id']==case['id'])if present else None
            # 채점용 정답은 순위 계산을 마친 뒤에만 사용한다.
            choices=dict(current=None,keyword=max(ranked,key=lambda z:z[1])[0],semantic=max(ranked,key=lambda z:z[2])[0],
                         session=max(safe,key=lambda z:z[3])[0],oracle=oracle)
            for method,e in choices.items():
                assert e is None or (e['account']==owner and e['id']<90)
                table.append(dict(**case,method=method,event=e,retrieved=bool(e==oracle)if present else None))
    with (OUT/(tag+'.json')).open('x',encoding='utf8') as f:json.dump(table,f,ensure_ascii=False,indent=1)
    print(len(table),Counter(r['method'] for r in table if r['retrieved']))


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    build(sys.argv[1])
