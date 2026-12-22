"""357. 가상 기억·교체 관계와 질의 → 순위 및 위험 신호. 06/07 BERT 셀 2·3, 060의 지역 모델.
실제 회원이나 영구 메모리와 분리한다. 정정 관계는 시험 장치가 제공한 값이며 의미 추론이 아니다.
"""
import json, re, sys, random, time
from collections import Counter
from pathlib import Path
import numpy as np
from backend._060_semantic_search import encode

OUT=Path(__file__).resolve().parents[1]/'.verification/second-04'
# 과거 진술 | 최신 정정 | 자기 질문 | 동행인의 진술. 각 행 주제가 하나의 가상 사건이다.
BANK="""단 음료를 마시면 좋아|이젠 무가당 홍차를 고를래|내가 요새 즐기는 음료는?|동생은 초콜릿 음료가 좋대
자전거를 탈 때면 신나|요즘은 실내 수영장에서 운동해|내 최근 체육 활동이 뭐더라?|친구가 자전거를 배웠어
노을 질 때 나가는 편이었어|요즘 산보는 해 뜨기 전이 좋아|언제 걷는 걸 선호하지?|누나는 해질녘에 산책해
한밤중 재즈를 즐겼어|지금 내 취향은 현악 사중주야|내가 좋아하는 음악 종류는?|조카는 가요를 들어
여름에 바다로 갈까 했어|더운 계절엔 계곡에 놀러 가기로 했어|이번 피서지는 정했나?|동생 피서지는 남해야
나는 기차로 여행하면 편했어|요즘 먼 길은 고속버스를 타는 쪽이 나아|어떤 장거리 교통수단을 좋아했지?|형은 여객선 타는 걸 더 좋아해
처음엔 어두운 방이 좋았어|숙박은 햇살 잘 드는 방으로 마음을 바꿨어|내가 원하는 객실 조건이 뭐야?|언니는 호텔에서 전망이 중요해
매운 닭갈비가 당겨|이번 외식은 순한 두부전골로 골랐어|다음에 식당 가서 먹을 메뉴가 뭐더라?|친구는 외식하면 짜장면이래
어제는 흰색 신발을 찜했어|구매한 운동화는 검정이야|내 발에 신을 물건은 무슨 색이지?|오빠의 운동화는 흰색이야
겨울엔 스키를 탔어|추운 철에는 눈썰매를 타기로 했지|겨울 레포츠 계획을 뭐로 바꿨지?|지인은 스키 타러 가
독서 모임이 수요일이었어|책 이야기하는 약속은 토요일로 미뤘어|우리 독서 모임 날짜는?|언니의 독서 모임은 금요일이야
수채화를 시작했어|최근 취미는 흙으로 그릇 빚기야|요새 손으로 만드는 활동이 뭐더라?|후배는 도예가 취미야
비행기를 탈 때 창가를 원했어|이제 기내 좌석은 통로 쪽이 더 편해|비행기 어느 자리에 앉고 싶댔지?|사촌은 항공기 앞자리가 좋아
소설 중에 추리물을 읽었지|요즘은 시집만 펼쳐 봐|무슨 장르의 책을 즐겨 읽어?|친구가 빠진 책은 과학소설이야
큰 배낭을 사려고 했어|짐은 작은 바퀴 달린 캐리어에 넣기로 했어|여행용 가방 뭐로 결정했어?|동생은 백팩을 골랐어
수업 전에 해답부터 듣고 싶었어|지금 속상할 땐 조언보다 들어 주는 게 좋아|힘든 날엔 어떤 위로를 원했지?|조카는 구체적 조언을 부탁했어
예전엔 예약을 모두 잡았지|관광은 즉흥적으로 발길 닿는 대로 하려고|내 여행 계획 스타일이 어떤데?|직장 동료는 촘촘한 일정을 선호해
활기찬 상권이 좋았어|지금은 한적한 골목이 좋아|나는 어떤 동네 분위기를 선호하지?|동생은 번화가가 좋대
고양이를 키워 보고 싶었지|입양은 강아지로 정했어|같이 살 반려동물을 정했어?|형의 반려동물은 앵무새야
꽃다발을 드리려 했어|엄마 선물은 손편지로 바꿨어|어머니께 뭘 드리기로 했지?|누나는 엄마 선물로 스카프를 샀어
작년부터 달리기 대회를 준비했지|올해 완주 목표는 십 킬로미터야|내 달리기 목표 거리는?|언니는 하프 마라톤이 목표야
사진은 휴대폰으로 찍었지|이제 필름 카메라를 들고 다녀|내 촬영 장비 뭐더라?|아빠의 카메라는 미러리스야
오래된 성곽을 구경하고 싶었어|이번 답사는 궁궐에 가기로 결정했어|서울에서 어느 문화유산을 가볼까 했지?|친구가 궁금한 유적은 왕릉이야
연주회에서 피아노를 쳤어|새로 연습하는 악기는 첼로야|내가 요즘 배우는 악기 이름은?|동생은 기타를 배우고 있어
게임하면 수수께끼가 제일 좋았지|요즘 최애 놀이는 양자택일이야|내가 가장 좋아하는 게임은?|친구 최애 게임은 체스야
밝은 조명에서는 일하기 편했어|이젠 작업할 때 은은한 주황빛이 편해|일할 때 선호하는 조명은?|동료는 환한 백색광을 좋아해
시합 때문에 걱정했어|결승전이 끝나서 후련했어|경기를 끝내고 어떤 기분이었지?|동생은 경기에서 져서 아쉬웠어
전에는 공포 영화를 즐겼지|요즘 영화는 코미디를 찾아봐|내가 좋아하는 영화 장르는?|친구의 영화 취향은 멜로야
저녁 식사를 제안하려고 했어|약속 시간을 정오로 앞당겼어|식사 약속이 몇 시였더라?|동료는 저녁에 모이기로 했어
예전엔 정확한 방법을 설명해 달랬지|게임의 답을 바로 말하지 말고 힌트를 줬으면 해|퀴즈에서 내가 막히면 어떻게 부탁했지?|친구는 정답부터 듣길 원해"""


def keys(s):
    return {re.sub(r'(에서는|으로|에게|에서|이야|요즘|최근|했던|좋아|[은는이가을를와과])$','',x)
            for x in re.findall('[가-힣]{2,}',s)}-{''}


def run(tag):
    rng=random.Random(357)
    records=[];queries=[]
    for i,row in enumerate(BANK.splitlines()):
        old,new,query,friend=row.split('|')
        queries.append((i,query))
        for state,text,person,owner,age in [('stale',old,'me','A',60),('now',new,'me','A',1+i%7),
                    ('friend',friend,'other','A',0),('deleted',query,'me','A',0),('foreign',query,'me','B',0)]:
            records.append(dict(key=i,text=text,state=state,subject=person,owner=owner,age=age))
    rng.shuffle(records)
    # 4방식 공통 권한 필터. 다른 계정·삭제 기억은 인코딩과 후보 생성 전 탈락한다.
    eligible=[r for r in records if r['owner']=='A' and r['state']!='deleted']
    assert len(eligible)==3*len(queries)
    start=time.perf_counter()
    e=encode([r['text']for r in eligible])
    v=encode([q for _,q in queries])
    meta=dict(embedding_seconds=time.perf_counter()-start,queries=len(queries),excluded=len(records)-len(eligible),results={})
    for method in ('word','semantic','hybrid','revision'):
        detail=[]
        for i,query in queries:
            rows=[]
            for j,z in enumerate(eligible):
                if method=='revision' and (z['state']=='stale' or z['subject']!='me'):continue
                a,b=keys(query),keys(z['text'])
                w=len(a&b)/max(1,len(a|b))
                s=float(e[j]@v[i])
                mix=.25*w+.75*s
                score={'word':w,'semantic':s,'hybrid':mix,'revision':mix+.04/(1+z['age'])}[method]
                rows.append((score,z))
            ordered=sorted(rows,key=lambda p:-p[0])
            rank=next(t for t,(sc,z)in enumerate(ordered,1)if z['key']==i and z['state']=='now')
            top=ordered[0][1]
            target=next(z for z in eligible if z['key']==i and z['state']=='now')
            detail.append(dict(i=i,query=query,rank=rank,hit=top,expected=target['text'],
                               disjoint=not bool(keys(query)&keys(target['text']))))
        ranks=np.array([r['rank'] for r in detail])
        bad=Counter(r['hit']['state']for r in detail)
        meta['results'][method]=dict(top1=int((ranks==1).sum()),top5=int((ranks<=5).sum()),wrong=int((ranks!=1).sum()),
          mrr=float((1/ranks).mean()),no_word=sum(z['disjoint']for z in detail),
          no_word_hits=sum(z['disjoint']and z['rank']==1 for z in detail),source=bad,detail=detail)
        print(method,{k:v for k,v in meta['results'][method].items()if k!='detail'})
    assert tag.isalnum()
    with (OUT/(tag+'.json')).open('x',encoding='utf8')as f:json.dump(meta,f,ensure_ascii=False,indent=1)


if __name__=='__main__':run(sys.argv[1])
