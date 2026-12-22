"""372. 실제 014 FastAPI와 323 브라우저에서 1,024개 학습 4B를 일시 검증한다.
수업 07/05 셀 10 및 363. 두 Python 환경이 공유하는 합성 시험 폴더 외부로 전송하지 않는다.
"""
import json, os, sys, subprocess, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=['어제 수채화 도구를 정리했어','책꽂이 구석에서 낡은 스케치북을 찾았어','첫 장에는 작은 풍차가 있어',
         '오늘 작업실에서 꽃병에 붓꽃 두 송이를 꽂았어','퇴근하던 언니가 그걸 봤어','나도 다음 그림에는 꽃을 그려 보려고']


def install():
    # 014 전용 자식 서버와 포트의 합성 입력에만 허용한다.
    from backend import _320_daily as app
    testdb=Path(os.environ['PNJ_DB_PATH']).resolve()
    if (ROOT.name!='lab' or ROOT.parent.name!='second-04' or (ROOT/'.env').exists()
            or not testdb.is_relative_to(ROOT/'.verification/finish-08') or testdb.name!='browser-test.sqlite3'):
        raise RuntimeError('격리 014 경로 필요')
    tag=os.environ['PNJ_PROBE_TAG']
    assert tag.isalnum() and tag.startswith('bridge')
    inbox=ROOT.parent/tag
    assert inbox.resolve()==inbox and inbox.is_dir()
    def lab_generate(text,state,en):
        if text not in SAMPLES or en or any(msg not in SAMPLES for msg in state.notes):
            return '',False
        ready=app.dialogue_payload(text,state,en)
        if not ready:return '',False
        body,context=ready
        stem=str(SAMPLES.index(text))
        with (inbox/(stem+'.input')).open('x',encoding='utf8')as f:f.write(body)
        (inbox/(stem+'.ready')).touch(exist_ok=False)
        deadline=time.monotonic()+11
        while not (inbox/(stem+'.done')).is_file():
            if time.monotonic()>=deadline:return '',True
            time.sleep(.02)
        result=json.loads((inbox/(stem+'.output')).read_bytes())
        return app.screen_dialogue(result['reply'],text,state,en,context)
    app.generated=lab_generate


def run(tag):
    from research import _363_response_trials as trials
    assert ROOT==trials.OUT.parents[1] and tag.isalnum() and tag.startswith('bridge')
    inbox=trials.OUT/tag
    lab=trials.OUT/'lab'
    assert not (lab/'.env').exists() and (lab/'frontend/dist/index.html').is_file()
    assert (lab/'backend/_320_daily.py').read_bytes()==(ROOT/'backend/_320_daily.py').read_bytes()
    inbox.mkdir()
    env=dict(os.environ,PNJ_PROBE_TAG=tag,PNJ_DAILY_MODEL='off',PNJ_PROBE_TURNS=json.dumps(SAMPLES),
             PNJ_DB_PATH=str(lab/'.test-data'/'guard04.sqlite3'),PNJ_WEATHER_ENABLED='0')
    with trials.monitor(inbox):
        generate=trials.localhf()
        print('adapter ready',flush=True)
        cmd=['node','tests/014_flow.mjs','--finish07','--finish08','--built','--daily','--adapter04']
        with subprocess.Popen(cmd,cwd=lab/'frontend',env=env,creationflags=subprocess.CREATE_NO_WINDOW)as browser:
            seen=set()
            while browser.poll() is None:
                for p in inbox.glob('*.ready'):
                    if p.stem in seen:continue
                    seen.add(p.stem)
                    payload=json.loads(p.with_suffix('.input').read_bytes())
                    assert payload['messages'][-1]['content']==SAMPLES[int(p.stem)]
                    result=generate(payload['messages'],payload['options'])
                    with p.with_suffix('.output').open('x',encoding='utf8')as f:
                        json.dump(result,f,ensure_ascii=False)
                    p.with_suffix('.done').touch(exist_ok=False)
                    print('prompt',p.stem,result['sec'],result['output'],flush=True)
                time.sleep(.03)
        assert browser.returncode==0 and seen
        (inbox/'done.json').write_text(json.dumps(dict(calls=sorted(seen),step=1024)))


if __name__=='__main__':run(sys.argv[1])
