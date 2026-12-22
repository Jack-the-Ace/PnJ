"""331. 01의 공개 합성 대화 재생 및 격리 앱 실측. 013의 시험 회원과 320의 반환 경계를 쓴다.
실행 추적은 이 명령의 단일 합성 요청에만 적용한다. 모델의 미채택 원문을 로그에 저장하지 않는다.
"""
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

from research import _326_rapport_data as d


def tests():
    for key in ('holdout','reserve','unseen'):
        p=d.OUT.parent/'second-01'/f'accepted-{key}.jsonl'
        for line in p.read_text(encoding='utf8').splitlines():
            row=json.loads(line)
            row['group']=key
            yield row


def category(row, previous, result, predict):
    if predict:
        return 'generated'
    if result['draft'] or row['action']=='e':
        return 'trip_boundary'
    if row['action']=='r':
        return 'recall'
    if previous or result['context']['game'] or row['action'] in ('b','s','j'):
        return 'play'
    if row['action'] in ('t','l','x','c'):
        return 'dialog_control'
    return 'social_rule'


def historical(tag):
    from backend import _320_daily as service
    os.environ['PNJ_DAILY_ACTS']='legacy'
    state={}
    out=d.OUT/tag
    out.mkdir()
    counts=Counter()
    with (out/'paths.jsonl').open('x',encoding='utf8')as log:
        for row in tests():
            if row['j']==1:
                state={}
            def fake(*args):
                return (row['message'] if row['engine']=='qwen' else ''),row['retry']
            with patch.object(service,'generated',side_effect=fake) as call:
                reply=service.respond(service.Message(text=row['text'],lang='en' if row['text'].isascii() else 'ko',context=state))
            key=category(row,state.get('game'),reply,call.called)
            counts[key]+=1
            ok=list(reply['choices'])==row['choices'] and all(reply[k]==row[k] for k in ('engine','message','retry'))
            counts['exact_trace']+=ok
            if call.called:
                counts['accepted' if row['engine']=='qwen' else 'issue' if row['retry'] else 'not_used_no_reason_log']+=1
            state=reply['context']
            print(json.dumps([row['group'],row['i'],row['j'],key,row['engine'],ok]),file=log)
    d.write(out/'counts.json',counts)
    print(counts)


def live(tag,mode):
    # 격리 사본으로만 API를 호출한다. 경로를 명시하고 실서비스 .env 읽기를 차단한다.
    out=d.OUT/tag
    lab=d.OUT/'lab'
    assert not (lab/'.env').exists() and (lab/'backend/_320_daily.py').is_file()
    db=lab/'.test-data'/('trace-'+tag+'.sqlite3')
    assert not db.exists() and lab.resolve()==lab
    out.mkdir()
    sys.path.insert(0,str(lab))
    os.chdir(lab)
    os.environ.update(PNJ_DB_PATH=str(db),PNJ_WEATHER_ENABLED='0',PNJ_ORIGINS='http://localhost:5173',
                      PNJ_COOKIE_SECURE='false')
    from tests._013_test_api import TestClient,app,ORIGIN,enroll
    from backend import _320_daily as service
    assert Path(service.__file__).resolve().is_relative_to(lab)
    counts=Counter()
    real=service.generated
    trace={}

    def traced(*args):
        def watch(frame,event,value):
            if event=='return':
                if frame.f_code is service.grounded_turn.__code__:
                    trace['filtered']='retained' if value else 'grounding'
                if frame.f_code is service._resident.__code__:
                    trace['resident']=bool(value)
                if frame.f_code is real.__code__:
                    trace['line']=frame.f_lineno
        saved=sys.getprofile()
        sys.setprofile(watch)
        try:
            msg,issue=real(*args)
            trace['outcome']=('returned' if msg else ('io_or_busy' if issue else 'warmup_or_missing')
                              if 'filtered' not in trace else ('guard' if trace['filtered']=='retained' else 'grounding'))
            # 모델 호출 전 개인정보·제한 표현 점검에서 반환한 응답은 로딩 실패와 다르다.
            if not issue and not msg and 'resident' not in trace and 'filtered' not in trace:
                trace['outcome']='input_guard' if os.getenv('PNJ_DAILY_MODEL','on')!='off' else 'disabled'
            return msg,issue
        finally:
            sys.setprofile(saved)

    def fresh():
        from research._330_rapport_eval import inputs
        for case in inputs():
            for i,s in enumerate(case['turns'],1):
                yield dict(group='new',i=case['id'],j=i,text=s,final=i==len(case['turns']))

    with TestClient(app,headers={'Origin':ORIGIN}) as client,patch.object(service,'generated',side_effect=traced):
        enroll(client)
        before=[client.get('/api/'+k).json()for k in ('plans','me','me/avatar')]
        with (out/'paths.jsonl').open('x',encoding='utf8') as log:
            for row in (tests() if mode=='live' else fresh()):
                if row['j']==1:
                    state={}
                trace.clear()
                text=row['text']
                action=service.intent(text)
                t=time.perf_counter()
                resp=client.post('/api/daily',json=dict(text=text,context=state,lang='en' if text.isascii() else 'ko'))
                sec=time.perf_counter()-t
                assert resp.status_code==200
                result=resp.json()
                route=category(dict(action=action),state.get('game'),result,trace)
                state=result.pop('context')
                counts[route]+=1
                if trace:
                    outcome=trace['outcome']
                    if outcome=='returned':
                        outcome='accepted' if result['engine']=='qwen' else 'listening_guard'
                    counts[outcome]+=1
                obj=dict(group=row['group'],i=row['i'],j=row['j'],text=text,final=row.get('final'),seconds=sec,
                         trace=trace,route=route,action=action,game=state['game'],**result)
                print(json.dumps(obj,ensure_ascii=False),file=log,flush=True)
        assert before==[client.get('/api/'+k).json() for k in ('plans','me','me/avatar')]
    d.write(out/'counts.json',counts)
    print(counts)


if __name__=='__main__':
    mode,tag=sys.argv[1:]
    assert re.fullmatch('[a-z0-9-]+',tag)
    if mode=='historical':
        historical(tag)
    else:
        assert mode in ('live','fresh')
        live(tag,mode)

