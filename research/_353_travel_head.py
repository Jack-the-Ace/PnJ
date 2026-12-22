"""353. 060의 고정 MiniLM + 합성 활동 의도 → 선형 분류기. 06/03 셀 6·13 분할과 다중 분류, 348 가중치 비교.
[변경 이유] 추천기의 기존 출력을 정답으로 학습하지 않는다. 수동 구성한 활동 표현 계열 단위로 분리한다.
"""
import hashlib, json, statistics, sys, time
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parents[1]/'.verification/second-04'
# 마지막 세 계열은 개발 구획으로만 사용한다.
PHRASES={
 '카페':'커피 전문점|커피숍|원두를 파는 카페|크림라떼|커피를 마시기|카페 탐방|아메리카노 주문|바리스타가 있는 곳|찻집 방문|디카페인 한 잔|카푸치노 마시기|핸드드립 한잔|갓 볶은 커피 마시기|라테 마시기|카페를 찾아다니기',
 '식사':'끼니 해결|한정식 먹기|배를 채우기|면요리 맛집|저녁 만찬|점심을 먹기|한식 식당|식사를 하기|외식하러 가기|밥 한 그릇|저녁을 먹는 곳|든든한 요리 먹기|한 끼 식사를 하기|양식당|배고플 때 밥집',
 '산책':'걷기 좋은 길|산책 코스|동네를 거닐기|도보 여행|걷는 운동|보행자 길|슬슬 걸어 다니기|가볍게 걸을 곳|바람 쐬며 걷기|만 보 걷기|산책로 따라가기|도심 산책하기|걷기 운동|도보로 이동하며 구경|느긋하게 걷기',
 '전시':'그림 전시실|현대미술관|조각 감상|화랑 구경|미술 전람회|회화 작품전|개인전|갤러리 관람|설치미술 전시|작품전 관람|화가의 작품을 보기|예술 전시회|전시 보기|그림을 감상하기|미술품 구경',
 '쇼핑':'물건 구매|쇼핑센터|옷을 사기|백화점 쇼핑|가방 구매|신발 매장|의류 매장|가게를 구경하며 소비|옷 고르기|패션 아이템 사기|기념품을 장만하기|상점 쇼핑|옷 구입|선물 사기|쇼핑몰',
 '독서':'책에 집중하기|소설책 읽기|도서관 독서|에세이를 읽기|책을 보는 공간|북 라운지 독서|도서 열람|독서 시간|책을 끝까지 읽기|독서하기|책 읽기|문학 작품 정독|도서관에서 책 보기|시를 읽기|조용히 책 읽을 곳',
 '시장':'전통시장을 돌기|시장 방문|시장 골목|시장에서 장보기|재래시장 구경|장터 가기|시장의 좌판|오일장 탐방|시장 상인들 보기|서울 전통시장|장터 구경하기|골목시장 방문|시장 탐방|동네 전통시장|재래시장의 상점',
 '공연 관람':'연극 관람|뮤지컬 무대|공연을 보기|라이브 공연|콘서트 관람|클래식 연주회|연주 듣기|공연장에서 배우 보기|공연 감상|무대 관람|극장에서 연극 보기|소극장 공연|라이브 음악회|연극 보기|공연장',
 '자연':'울창한 숲|꽃과 나무|자연을 접하기|녹음이 짙은 수목원|푸른 잔디|공원에서 자연 즐기기|숲속 여행|초록 식물 보기|숲 나들이|자연 경관|나무 그늘 즐기기|생태 공원|강변의 녹지|식물원 구경|나무와 풀',
 '야경':'도심 야경|서울 밤경치|도시 불빛 보기|야간 조명 감상|야경 명소|건물들의 밤 풍경|도시의 야경을 보기|종로 야간 경관|불 켜진 빌딩 감상|밤에 야경 보기|서울 야경 명소|야경 사진 찍기|야경 감상|밤의 도시 조망|반짝이는 도시 야경',
 '기타':'한옥|역사 유적|수영|숙소 도착|비행기 타기|박물관 구경|자전거 타기|휴식하기|춤추기|도예 체험|향수 만들기|드라이브|친구 만나기|지하철|운동장'}


def groups():
    rows=[]
    for key,words in PHRASES.items():
        for i,s in enumerate(words.split('|')):
            formats=['{}','{} 위주로 계획해 줘','여행 가면 {} 하고 싶어요','{} 할 만한 장소 알려 줘','주말에 {} 어때?']if i<12 else ['{} 하고 싶어','서울에서 {} 좋겠다']
            rows.extend([('train' if i<12 else 'val',t.format(s),key) for t in formats])
    assert len(rows)==len({q for _,q,_ in rows})
    return rows


def prepare(out):
    from backend._060_semantic_search import encode
    rows=groups()
    hold=json.loads((OUT.parents[1]/'research/349_travel_holdout.json').read_bytes())
    assert not {s.replace(' ','')for _,s,_ in rows}&{c['text'].replace(' ','')for c in hold}
    x=encode([s for _,s,_ in rows])
    out.mkdir()
    np.save(out/'X.npy',x)
    (out/'examples.json').write_text(json.dumps(rows,ensure_ascii=False),'utf8')


def fit(out):
    import torch
    from sklearn.metrics import classification_report, confusion_matrix
    rows=json.loads((out/'examples.json').read_bytes())
    x=torch.from_numpy(np.load(out/'X.npy')).float().cuda()
    labels=sorted({k for _,_,k in rows})
    y=torch.tensor([labels.index(k)for _,_,k in rows],device='cuda')
    tr=torch.tensor([part=='train' for part,_,_ in rows],device='cuda')
    torch.manual_seed(353)
    model=torch.nn.Linear(x.size(1),len(labels)).cuda()
    init=[p.detach().clone() for p in model.parameters()]
    opt=torch.optim.AdamW(model.parameters(),lr=.035)
    loss=torch.nn.functional.cross_entropy
    def report():
        z=model(x[~tr]); pred=z.argmax(1).cpu().tolist(); gold=y[~tr].cpu().tolist()
        return dict(loss=loss(z,y[~tr]).item(),report=classification_report(gold,pred,target_names=labels,zero_division=0,output_dict=True),
                    matrix=confusion_matrix(gold,pred).tolist())
    info=dict(seed=353,train=int(tr.sum()),development=int((~tr).sum()),parameters=sum(p.numel() for p in model.parameters()),
              device=torch.cuda.get_device_name(),encoder='060 ONNX fixed',initial=report(),learning=.035,steps=0,curve=[],labels=labels)
    torch.cuda.synchronize(); start=time.perf_counter()
    for epoch in range(26):
        order=tr.nonzero().flatten()[torch.randperm(info['train'],device='cuda')]
        for ids in order.split(60):
            opt.zero_grad()
            err=loss(model(x[ids]),y[ids]); err.backward(); opt.step()
            info['steps']+=1
        info['curve'].append([epoch+1,loss(model(x[tr]),y[tr]).item(),loss(model(x[~tr]),y[~tr]).item()])
    torch.cuda.synchronize()
    info.update(seconds=time.perf_counter()-start,final=report(),peak=torch.cuda.max_memory_allocated(),
                reserved=torch.cuda.max_memory_reserved(),delta=[float((a-b.detach()).norm())for a,b in zip(init,model.parameters())])
    # 349를 보지 않고 정한 임계값. 기타 또는 불확실한 분류는 원래 추천 흐름을 유지한다.
    with (out/'coef.npz').open('xb') as f:
        np.savez(f,w=model.weight.detach().cpu().numpy(),b=model.bias.detach().cpu().numpy(),threshold=.68,classes=labels)
    info['sha256']=hashlib.sha256((out/'coef.npz').read_bytes()).hexdigest()
    (out/'gpu.json').write_text(json.dumps(info,ensure_ascii=False,indent=1),'utf8')
    print(info['steps'],info['seconds'],info['final']['report']['accuracy'])


if __name__=='__main__':
    action,tag=sys.argv[1:]
    assert tag.isalnum()
    {'prepare':prepare,'fit':fit}[action](OUT/tag)
