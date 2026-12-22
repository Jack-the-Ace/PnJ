"""336. 277의 오프라인 동일 세션 분류를 3세션으로 확장. 06/03 셀 13 표준화·회귀.
발화/참여자/요약을 기록하지 않고, 앞 두 세션과 세 번째 대화의 연결 수치만 학습한다.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sys
import time

from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report,confusion_matrix

from research import _277_followup_train as old
from research import _326_rapport_data as d


def gather(dataset):
    items=defaultdict(list)
    stats=Counter()
    used=set()
    group=defaultdict(set)
    for part in ('Validation','Training'):
        path=Path.home()/'Desktop/PnJ_DataSets'/dataset/part/'02.라벨링데이터'
        paths=sorted(path.glob('*/*.json'))
        assert paths
        for p in paths:
            stats['available']+=1
            if int(d.digest(p.stem),16)%(3 if part=='Training' else 1):
                continue
            stats['selected']+=1
            record=json.loads(p.read_bytes())
            people={record['participantsInfo'][k]['participantID'] for k in ('speaker1','speaker2')}
            session=record['sessionInfo']
            if not all(people) or len(people)!=2 or len(session)<3:
                stats['pair_or_length']+=1
                continue
            def part_of(person):
                n=int(d.digest(f'{old.SEED}:{person}'),16)%100
                return 'train' if n<60 else 'val' if n<80 else 'test'
            where={part_of(k) for k in people}
            if len(where)>1 or ('test' in where)!=(part=='Validation'):
                stats['cross']+=1
                continue
            split=where.pop()
            text=[[t.get('utterance','')for t in s['dialog']] for s in session[:3]]
            if not all(len(g)>=4 and all(g)for g in text):
                stats['missing']+=1
                continue
            first,second,final=[' '.join(a) for a in (text[0],text[1],text[2][:4])]
            body=first+second+final
            # 277의 비식별 수치 연구만 수행. 식별성 있는 문맥을 후보 단계부터 제외한다.
            if re.search(r'@|https?://|\d{4}|주소|계좌|연락처|전화번호|비번|실명|신상|주민등록|메일|의료|질환|성폭|진단|자해|자살|이름은|병력',body):
                stats['risk']+=1
                continue
            fingerprint=d.digest(re.sub(r'\s+','',body))
            if fingerprint in used:
                stats['duplicate']+=1
                continue
            used.add(fingerprint)
            items[split].append((first,second,final,people,sum(map(len,text[:2]))))
            group[split].update(people)
    prior=[]
    for name in ('test','val','train'):
        assert not any(group[name]&group[n] for n in group if n!=name)
        nearby=old.Similar(prior)
        keep=[r for r in items[name] if not any(nearby.overlap(x)for x in r[:3])]
        stats[name+'_similar']=len(items[name])-len(keep)
        prior.extend(s for r in keep for s in r[:3])
        items[name]=keep
        stats[name+'_pairs']=len(keep)
        stats[name+'_previous_utterances']=sum(x[-1] for x in keep)
    return items,stats


def classify(pairs):
    x,y=[],[]
    for i,(a,b,c,p,_) in enumerate(pairs):
        for j in range(1,len(pairs)):
            _,_,other,q,_=pairs[(i+j)%len(pairs)]
            if not p&q and c!=other:
                x.extend([old.continuity(b,z)+old.continuity(a,z)+old.continuity(a+b,z)for z in (c,other)])
                y.extend([1,0])
                break
    return x,y


def run(dataset,folder):
    pairs,counts=gather(dataset)
    arrays={k:classify(pairs[k]) for k in ('train','val','test')}
    report={'counts':counts,'task':'same third session','seed':336}
    for n in (15,45):
        t=time.perf_counter()
        x,y=arrays['train']
        scaler=StandardScaler()
        z=scaler.fit_transform([row[:n]for row in x])
        m=LogisticRegression(random_state=336,max_iter=250).fit(z,y)
        obj=dict(n=n,seconds=time.perf_counter()-t,rows=len(y),steps=int(m.n_iter_[0]),weights=m.coef_.tolist(),
                 bias=m.intercept_.tolist(),mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist())
        for part in ['val','test']:
            x,y=arrays[part]
            pred=m.predict(scaler.transform([row[:n]for row in x]))
            obj[part]=dict(score=classification_report(y,pred,output_dict=True,zero_division=0),
                           confusion=confusion_matrix(y,pred).tolist(),n=len(y))
        print(n,counts['train_pairs'],obj['test']['n'],obj['test']['score']['macro avg']['f1-score'],flush=True)
        report[n]=obj
    d.write(folder/(dataset+'.json'),report)


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    out=d.OUT/sys.argv[1]
    out.mkdir()
    for name in (old.NEW,old.OLD):
        run(name,out)

