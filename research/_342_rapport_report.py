"""342. 06/03 셀 13의 평가 지표와 327·332·337 학습 로그로 손실 그래프/데이터 사용표를 만든다.
[추가 개념] 별도 패키지 없이 SVG 꺾은선을 기록한다. 한계가 다른 손실을 직접 합산하지 않는다.
"""
from pathlib import Path
import csv
import math
import os
import statistics
import sys
from research import _326_rapport_data as d
import json


def read(rel):
    return json.loads((d.OUT/rel).read_bytes())


def rows(file):
    return [json.loads(s) for s in file.read_text(encoding='utf8').splitlines()]


def table(file, header, records):
    with file.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(records)


def summary(out):
    from backend import _320_daily as api
    from research import _329_rapport_acts as a
    assert d.sha(api.WEIGHTS.with_name('acts-03.json'))==read('acts01/train.json')['sha']
    result={}
    for name in ['reg100','reg60','frozen100']:
        lines=read('acts01/'+name+'.json')['newOutputs']
        xs,ys=zip(*[(r[0],r[1]) for r in lines])
        m={}
        for mode in ['legacy','on','off']:
            os.environ['PNJ_DAILY_ACTS']=mode
            solo=[api.predict(x)[0]or'o' for x in xs]
            hyb=[api.intent(x) for x in xs]
            m[mode]=dict(solo=a.score(ys,solo),hybrid=a.score(ys,hyb))
        result[name]=m
        print(name,[(mode,kind,round(z['accuracy'],3),round(z['breakdown']['macro avg']['f1-score'],4))
                    for mode,val in m.items()for kind,z in val.items()if mode!='off' or kind!='solo'])
    d.write(out/'서비스분류.json',result)
    chart(out)
    inventory(out)


def inventory(out):
    limits={'AI Hub 86':'감성 대화의 라벨은 정서 분류용. 경청자 발화의 현재 말투·화자 적합성 미확인',
            'AI Hub 271':'단일 발화·상황 감정. 실제 이전 발화 및 다음 응답의 정답이 없음',
            'KOTE':'댓글 다중 정서 분류용. 구어체 대화의 참여자 및 다음 답변 부재',
            'GoEmotions':'영어 감정 분류용. 한국어 생성 정답 없음',
            'AI Hub 114':'개인 SNS와 식별 단서 위험, 화자·생성용 동의 미확인',
            'AI Hub 71614':'공식 용어 의미와 용례는 게임 퀴즈와 구별, 배포·재훈련 범위 보류',
            'KLUE Wizard of Seoul':'여행 주제 판별. 기존 278 유지, 사실 조회·말투 학습에 사용 안 함'}
    entries=[]
    orig=d.OUT.parent/'second-01/자료이력.csv'
    sessions={k:read(p.relative_to(d.OUT))['counts'] for k,p in [
             ('AI Hub 71630',next((d.OUT/'sessions02').glob('*_한국어*'))),
             ('AI Hub 71678',next((d.OUT/'sessions02').glob('*_일상대화*')))]}
    for row in csv.reader(orig.open(encoding='utf-8-sig')):
        if row[0]!='외부 언어':
            continue
        k=row[1]
        info=[row[6],0,0,0,'과거 검토와 대조',limits.get(k,row[-1]),'second-01/자료이력.csv']
        if k=='AI Hub 71305':
            info=['25,893 대화, 4,153 단문 후보. 311 장문 필터 통과 중 294개가 512 초과',
                '단문 3,253×2, 장문 287, 단문 재노출 128. 4B는 단문의 128만 별도',
                '단문 122 / 장문 3 / 4B 24','단문 136 / 장문 3 / 4B 24',
                '경청·공감, 이전 발화 유지. 대화창 단위','전략·화자·어미·식별 위험·유사 문장·중복·질문 비중 조절. 역할별 제외 수는 근거 참조. 연구 전용',
                'source01.json / split03/counts.json / length03/length.json / q4trial01/final.json']
        elif k in sessions:
            s=sessions[k]
            info=[f"판독 {s['selected']:,} 중 훈련 {s['train_pairs']:,}묶음, 과거 {s['train_previous_utterances']:,}발화",
                s['train_pairs']*2,s['val_pairs']*2,s['test_pairs']*2,'3세션 연속성, 양·음 연결쌍 단위. 동일 분할의 15특징과 45특징',
                '화자 중복·단서 위험·세션 부족 제외. 사람 간 대화를 생성용으로 학습할 동의·역할 미확인. 연속성 수치만 로컬 연구',
                'sessions02/*.json / audit01/*.json']
        entries.append([k,row[2],row[5],*info])
    assert len(entries)==17
    entries.extend([
        ['PnJ 대화 행위','318·329','195+207','중복·시험 중첩 제외 0',402,0,'325 신규 100, 01 회귀 160','10개 대화 행위','합성. 320의 보조 판단','acts01 / 서비스분류.json'],
        ['PnJ 회상 대화','337','128','길이 초과 4 제외',124,0,'333 별도 32','경청·정정·취소·화제 복귀','합성. 원천 장문 287과 구별. 생성 모델 연구용','long01/plan.json'],
        ['PnJ 여행 조건 및 검수','기존 015·041·049·073 외','01 이력 기준','기존 전처리 보존',0,0,0,'구획 보호','기존 여행의도·검수지 평가 전용 분리. 일상대화에서 계획 변경 불가','second-01/자료이력.csv']])
    table(out/'자료사용.csv',['자료','경로·코드','원본 또는 01 이력 수량','정제·표본','03 훈련','검증','시험','과제·단위','제외·경계','근거'],entries)


def chart(out):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="1050" viewBox="0 0 1100 1050">',
         '<rect width="1100" height="1050" fill="#fafbf7"/>',
         '<g font-family="Malgun Gothic, sans-serif" font-size="15" fill="#193b38">',
         '<text x="52" y="49" font-size="25" font-weight="700">PnJ   ·   답변 토큰당 교차 엔트로피</text>',
         '<text x="52" y="82">가로축은 실제 누적 학습 건수입니다. 각 그래프의 수직축 범위와 평가 표본이 다릅니다.</text>']
    trace=[]
    for index,(folder,title) in enumerate([('rapport01','1.7B 단문 · 122건 검증'),('long01','1.7B 연속 학습 · 단문 122건과 장문 3건 검증'),('q4trial01','4B 짧은 시험 · 24건 검증')]):
        meta=read(folder+'/final.json')
        log=sorted([r for p in (d.OUT/folder).glob('loss-*.jsonl') for r in rows(p)],key=lambda x:x['seen'])
        assert len(log)==meta['updates'] and log[-1]['seen']==meta['seen']
        size=[20,10,4][index]
        obs=[(r['seen'],statistics.mean(t['loss'] for t in log[max(j-size+1,0):j+1])) for j,r in enumerate(log)]
        if index==0:
            val=[(r['seen'],r['loss'])for r in meta['scores']]
        elif index==1:
            val=[(r['seen'],r['short'])for r in meta['history']]
        else:
            val=meta['val_history']
        ext=[(r['seen'],r['long'])for r in meta['history']]if index==1 else []
        pairs=[*obs,*val,*ext]
        ymin=math.floor(min(y for x,y in pairs)*10)/10-.04
        ymax=math.ceil(max(y for x,y in pairs)*10)/10+.04
        x=lambda n:round(116+883*n/obs[-1][0],2)
        top=160+index*302
        y=lambda loss:round(top+(ymax-loss)*177/(ymax-ymin),2)
        svg.append(f'<text x="52" y="{top-31}" font-size="18" font-weight="700">{title}</text>')
        for j in range(5):
            a=ymin+(ymax-ymin)*j/4
            svg.append(f'<path d="M116 {y(a)}h883" stroke="#d3ded9"/><text x="58" y="{y(a)+5}">{a:.2f}</text>')
        for series,color,label,pos in [(obs,'#6085ac',f'훈련 이동평균 {size}회',622),(val,'#007455','검증',813),(ext,'#be5221','긴 검증',897)]:
            if not series:
                continue
            pts=' '.join(f'{x(n)},{y(a)}'for n,a in series)
            svg.append(f'<g fill="{color}"><text x="{pos}" y="{top-31}">{label}</text><polyline points="{pts}" stroke="{color}" stroke-width="2.5" fill="none"/>')
            if series!=obs:
                for n,a in series:
                    svg.append(f'<circle cx="{x(n)}" cy="{y(a)}" r="4"/><text x="{x(n)}" y="{top+(224 if series==ext else 203)}" text-anchor="middle">{n}</text>')
                    trace.append((folder,label,n,round(a,6)))
            svg.append('</g>')
    svg.append('<text x="52" y="1025">낮을수록 정답 문구에 가깝습니다. 자연스러움과 기억 성능은 별도로 평가합니다.</text></g></svg>')
    with (out/'loss.svg').open('x',encoding='utf8')as f:
        f.write('\n'.join(svg))
    table(out/'검증손실.csv',['실행','구분','누적','손실'],trace)


if __name__=='__main__':
    assert sys.argv[1].isalnum()
    dest=d.OUT/sys.argv[1]
    dest.mkdir()
    summary(dest)

