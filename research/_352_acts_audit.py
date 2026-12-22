"""352. 03차 고정 정답과 04차 합성 독립 입력 → 320 반환 줄·규칙별 교차표. 329의 sklearn 분류 지표를 쓴다."""
import csv, json, os, sys, types
from pathlib import Path
from collections import Counter
from backend import _320_daily as live
from research import _329_rapport_acts as cls

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.verification/second-04'
OLD=OUT.parent/'second-03/acts01'
HOLD=ROOT/'research/350_acts_holdout.json'


def trace(api,text):
    # 의도 함수의 실제 반환 줄만 기록한다. 입력은 시험용 합성 문장으로만 한정한다.
    loc=[]
    def step(f,event,arg):
        if f.f_code is api.intent.__code__:
            if event=='return':
                loc.extend([f.f_lineno, f.f_locals.get('pat','') if f.f_locals.get('k')==arg and
                            f.f_locals.get('pat') and api.re.search(f.f_locals['pat'],f.f_locals['x']) else ''])
            return step
    prev=sys.gettrace()
    try:
        sys.settrace(step)
        answer=api.intent(text)
    finally:
        sys.settrace(prev)
    return answer,loc[0],loc[1] or api.lines[loc[0]-1].strip()


def run(tag):
    assert tag.isalnum()
    root=OUT/tag
    root.mkdir()
    os.environ['PNJ_DAILY_ACTS']='on'
    old=types.ModuleType('backend.old320')
    old.__package__='backend';old.__file__=live.__file__
    source=(OUT/'320_before.txt').read_text('utf-8-sig')
    exec(compile(source,'320_before.txt','exec'),old.__dict__)
    old.lines=source.splitlines()
    live.lines=Path(live.__file__).read_text('utf-8-sig').splitlines()
    sets={name:json.loads((OLD/(name+'.json')).read_bytes())['newOutputs'] for name in ('frozen100','reg60','reg100')}
    if tag!='dev':
        hold=json.loads(HOLD.read_bytes())
        seen={live.normalize(s) for rows in sets.values() for s,*_ in rows}
        train={live.normalize(s) for s,k in cls.samples(cls.MORE)+cls.samples(cls.examples)}
        sets['new']=[r for r in hold if live.normalize(r[0]) not in seen|train]
        print('신규 중복 제외',len(hold)-len(sets['new']))
        # 수정 뒤 만든 별도 문항도 03 훈련·시험 및 04 첫 문항과 유사한 표현을 빼고 판독한다.
        from research import _326_rapport_data as prior
        blind=json.loads((ROOT/'research/360_acts_blind.json').read_bytes())
        guard=prior.Protected()
        guard.add(list(seen|train)+[live.normalize(s)for s,k in hold])
        sets['blind']=[r for r in blind if not guard.hits([live.normalize(r[0])])]
        print('후속 70개 중 유사 제외',len(blind)-len(sets['blind']))
    for name,rows in sets.items():
        table=[]
        for text,gold,*expected in rows:
            pred,p=old._predict(text,OLD/'acts.json')
            pred=pred or 'o'
            before,bline,bpat=trace(old,text)
            after,aline,apat=trace(live,text)
            base=old.intent(text,learn=False)
            why=('보호 후보 미채택' if pred in 'ecxt' else '확률·부정 차단') if before=='o' and base=='o' and pred!='o' else '명시 규칙' if base!='o' else '모델 또는 기본값'
            table.append(dict(문장=text,정답=gold,단독=pred,확률=round(p,5),규칙만=base,기존=before,기존줄=bline,기존근거=bpat,
                              보호대상=pred in 'ecxt' or before in 'ecxt',유형=why,
                              교차=('둘다정답' if before==gold else '규칙오류') if pred==gold else ('규칙교정' if before==gold else '둘다오류'),
                              과거실험결합=expected[-1]if expected else '',개선=after,개선줄=aline,개선근거=apat))
        with (root/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,list(table[0]));w.writeheader();w.writerows(table)
        scores={k:cls.score([r['정답']for r in table],[r[k]for r in table])for k in ('단독','규칙만','기존','개선')}
        (root/(name+'.json')).write_text(json.dumps(scores,ensure_ascii=False,indent=1),'utf8')
        print(name,len(table),Counter(r['교차']for r in table),[(k,round(s['accuracy'],4),round(s['breakdown']['macro avg']['f1-score'],4)) for k,s in scores.items()])
        if name=='frozen100':
            print('03 실제 결합과 실험 차이',sum(r['기존']!=r['과거실험결합'] for r in table))


if __name__=='__main__':
    run(sys.argv[1])
