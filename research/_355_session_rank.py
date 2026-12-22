"""355. 336의 비식별 3세션 자료 → 실제 과거 대화 8개 중 연결된 기록 검색. 06/03 셀 6·13 회귀.
정답은 동일 대화의 소속이다. 다른 후보는 분할 안에서 참여자가 겹치지 않는 것만 쓴다.
외부 원문·식별자·어휘 사전은 저장하지 않는다. 다음 응답 생성에는 쓰지 않는다.
"""
from collections import Counter
import json, math, os, random, re, sys, time
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report,confusion_matrix
from research import _336_multisession as prior

OUT=prior.d.OUT.parent/'second-04'


def tokens(s):
    parts=re.findall('[가-힣]+',s)
    return {word[:i] for word in parts for i in range(2,min(5,len(word))+1)}


def features(item):
    a,b,c,people,n=item
    return [tokens(z)for z in (a,b,c)]


def arrays(rows,df,count,training):
    v=[features(z)for z in rows]
    rng=random.Random(355)
    result=[]; widths=[]
    for i,(_,_,_,p,_) in enumerate(rows):
        group=[i]
        for j in rng.sample(range(len(rows)),min(80,len(rows))):
            if not p & rows[j][3] and rows[i][2]!=rows[j][2]:
                group.append(j)
                if len(group)==(4 if training else 8):break
        # 작은 시험 분할에서는 8개를 채우려고 훈련 대화나 같은 참여자를 가져오지 않는다.
        if len(group)<2:
            continue
        widths.append(len(group))
        def vector(j):
            words=v[i][2]
            first,last=v[j][:2]
            features=[]
            for z in (last,first,last|first,first&last):
                both=words&z
                weights=[math.log((count+1)/(df[w]+1)) for w in both]
                features.extend((len(both),len(both)/max(1,len(z|words)),sum(weights),max(weights,default=0.),
                                 sum(weights)/max(1,len(words)),sum(k*k for k in weights)))
            return features
        rng.shuffle(group)
        result.append([(vector(j),int(j==i))for j in group])
    return (*[np.array(p)for p in zip(*(pair for row in result for pair in row))],widths)


def run(dataset,folder):
    # 외부 원본은 위치만 지정하고 336의 분할과 위험 필터를 재사용한다.
    path=prior.Path(os.environ.get('PNJ_DATASETS_ROOT',prior.Path.home()/'Desktop/00_Remind_바탕화면/PnJ_DataSets')).resolve()/dataset
    expected=json.loads((prior.d.OUT/'sessions02'/(dataset+'.json')).read_bytes())['counts']
    rows,stats=prior.gather(path)
    assert all(stats[k]==expected[k] for k in ('available','train_pairs','val_pairs','test_pairs'))
    df=Counter()
    for row in rows['train']:
        df.update(set.union(*features(row)[:2]))
    arrays_by={k:arrays(v,df,len(rows['train']),k=='train') for k,v in rows.items()}
    results={'counts':stats,'seed':355,'candidates':[4,8,8]}
    results['widths']={k:dict(Counter(t[2]))for k,t in arrays_by.items()}
    for size in [2,24]:
        start=time.perf_counter()
        x,y,_=arrays_by['train']
        ss=StandardScaler()
        z=ss.fit_transform(x[:,:size])
        m=LogisticRegression(max_iter=350,random_state=355).fit(z,y)
        r=dict(rows=len(y),weights=m.coef_.tolist(),bias=m.intercept_.tolist(),mean=ss.mean_.tolist(),
               scale=ss.scale_.tolist(),iterations=int(m.n_iter_[0]),sec=time.perf_counter()-start)
        for k in ('val','test'):
            a,b,widths=arrays_by[k];u=ss.transform(a[:,:size])
            pred=m.predict(u)
            scores=m.decision_function(u)
            ranks=[]
            start_idx=0
            for count in widths:
                span=slice(start_idx,start_idx+count)
                ranks.append(1+b[span][np.argsort(-scores[span],kind='stable')].argmax())
                start_idx+=count
            ranks=np.array(ranks)
            r[k]=dict(n=len(ranks),top1=int((ranks==1).sum()),top5=int((ranks<=5).sum()),mrr=float((1/ranks).mean()),
                      report=classification_report(b,pred,output_dict=True,zero_division=0),matrix=confusion_matrix(b,pred).tolist())
            if k=='test': print(dataset,size,len(ranks),r[k]['top1'],r[k]['top5'],r[k]['mrr'],flush=True)
        results[size]=r
    prior.d.write(folder/(dataset+'.json'),results)


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    path=OUT/sys.argv[1]
    path.mkdir()
    for name in ((prior.old.OLD,) if sys.argv[2:]==['small'] else (prior.old.NEW,prior.old.OLD)):
        run(name,path)
