"""351. 349 합성 입력과 073의 실제 MCP 추천을 연결. 격리 사본에서만 실행.
[수업 기반] 01/01_basic.py 함수 구분. [추가 개념] 같은 MCP 프로세스로 순차 측정하고 개별 회원·기상은 제외.
"""
import asyncio, contextlib, json, os, sys, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.verification/second-04'
CASES=ROOT/'research/349_travel_holdout.json'


def compact(out):
    options=[]
    for o in out.get('options',[]):
        days=[]
        for day in o['days']:
            places=[{k:s['place'].get(k) for k in ('id','activities','district','name_ko','kind')} for s in day['stops']]
            days.append(places)
        options.append(dict(days=days,match=o.get('match_kind'),evidence=o.get('request_evidence')))
    return dict(state=out.get('state'),status=out.get('status'),reason=out.get('reason_code'),
                message=out.get('message'),days=[r.get('state') for r in out.get('day_decisions',[])],options=options)


def safe_hint(text,state):
    # 모델의 힌트가 사용자가 직접 말한 제약·판단을 바꿀 수 없도록 단일 긍정 요청에만 쓴다.
    import re
    return (not any(state.get(k) for k in ('desired','avoided','required','preferences','visit_requests','stay_tags'))
        and not re.search('안[가고할해]|기싫|싫|빼|말고|제외|만[ 가을]|무조건|꼭|계단|장애|없|말아|아니|금지|필수|피하|거부|대신|못|알레르|휠체어|확인|정정|[0-9]|예약|동반|호텔|숙박|취소|주의|위험|한정|보장|체크인|필요|안전|[시도구]에서|하루는|이튿|첫날|다음날|번째|한번에|다녀왔',text))



def install_lab():
    """014 전용 경로. 실제 073 호출은 그대로 두고 시험 계정의 단일 문장만 연구 조건대로 재실행한다."""
    import hashlib
    import numpy as np
    from backend import _073_travel_chat as app
    from backend._060_semantic_search import encode
    assert ROOT.name=='lab' and ROOT.parent.name=='second-04' and not (ROOT/'.env').exists()
    assert Path(os.environ['PNJ_DB_PATH']).resolve().is_relative_to(ROOT/'.verification')
    weights=ROOT.parent/'head01/coef.npz'
    assert hashlib.sha256(weights.read_bytes()).hexdigest()==json.loads((weights.parent/'gpu.json').read_bytes())['sha256']
    model=np.load(weights,allow_pickle=False)
    original=app.recommend
    async def experiment(turn,profile,**kw):
        if not turn.refinements and not turn.question and turn.start_date==turn.end_date:
            label,prob=predict(model,encode,turn.text)
            if label!='기타' and prob>=float(model['threshold']) and safe_hint(turn.text,app.analyze(turn.text).state.model_dump()):
                turn=turn.model_copy(update={'text':turn.text+'. '+label+' 활동도 희망해요'})
                print('LAB_351',label,round(prob,4),flush=True)
        return await original(turn,profile,**kw)
    app.recommend=experiment


def predict(model,encode,text):
    import numpy as np
    z=encode([text])[0] @ model['w'].T+model['b']
    p=np.exp(z-z.max());p/=p.sum()
    return str(model['classes'][p.argmax()]),float(p.max())


async def collect(tag,head=None):
    from backend import _073_travel_chat as app, _054_tourism_graph as graph
    if head:
        from backend._060_semantic_search import encode
        import numpy as np
        model=np.load(OUT/head/'coef.npz',allow_pickle=False)
    cases=json.loads(CASES.read_text('utf-8-sig'))
    with (OUT/(tag+'.jsonl')).open('x',encoding='utf8') as log:
        async with graph.course_lookup_session():
            # 연결 수명만 바꾸고 장소 조회와 일정 생성은 실제 코드로 처리한다.
            app.course_lookup_session=contextlib.nullcontext
            await app.recommend(app.StyleTurn(text='역사 명소를 방문하고 싶어',start_date='2027-02-17',end_date='2027-02-17'),None)
            for c in cases:
                text=c['text']
                turn=app.StyleTurn(text=text,start_date='2027-02-17',end_date='2027-02-18' if c.get('byDay') else '2027-02-17')
                start=time.perf_counter()
                label,prob,used='',0,False
                if head:
                    label,prob=predict(model,encode,text)
                    if (label!='기타' and prob>=float(model['threshold']) and turn.start_date==turn.end_date
                        and safe_hint(text,app.analyze(text).state.model_dump())):
                        # 합성 실험의 검색 확장. 기존 원문은 유지하고 우선순위가 낮은 희망 활동 하나만 덧붙인다.
                        turn.text=text+'. '+label+' 활동도 희망해요'
                        used=True
                out=await app.recommend(turn,None)
                elapsed=time.perf_counter()-start
                print(json.dumps(dict(id=c['id'],seconds=elapsed,hint=label,p=prob,used=used,**compact(out)),ensure_ascii=False,default=str),file=log,flush=True)
                if c['id']%10==0:print(c['id'],flush=True)


if __name__=='__main__':
    lab=OUT/'lab'
    assert Path(os.environ['PNJ_DB_PATH']).resolve().is_relative_to(lab/'.test-data') and not (lab/'.env').exists()
    sys.path.insert(0,str(lab))
    os.chdir(lab)
    asyncio.run(collect(*sys.argv[1:]))
