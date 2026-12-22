"""347. 326·334 분할을 읽기 전용으로 재사용. 06/03 한국어 영화 리뷰 셀 6, 13.
[변경 이유] 346은 평가 전용, PnJ 작성 대화는 학습 전용. 외부 대화는 지문과 위치만 기록한다.
"""
from pathlib import Path
import json
import random
import re
from research import _326_rapport_data as d, _334_long_data as extended

OUT = d.ROOT/'.verification/second-04'
HOLD = d.ROOT/'research/346_dialogue_holdout.json'


def read(p):
    return json.loads(p.read_bytes())


def fixed():
    assert d.sha(HOLD).upper()==(OUT/'dialog.sha256').read_text(encoding='utf-8-sig').strip()
    return read(HOLD)['cases']


# 개발 문항은 모델 선택용. 최종 독립 판독 목록과 분리한다.
DEV=[
 (['내 손으로 처음 완성한 접시가 드디어 가마에서 나왔어'],'가마|접시|완성|처음',''),
 (['유리구슬을 깨뜨려 속상해. 충고는 필요 없어'],'구슬|깨|속상','세요|볼까요|[?？]'),
 (['손수건에 무늬를 새긴 건 사촌이야','착각했어. 사촌이 아니고 이웃이야','무늬를 새긴 사람이 누구랬지?'],'이웃','사촌이었'),
 (['이른 새벽에 버스를 탔어','그 버스 번호가 뭐였지?'],'몰라|기억|모르|안 했|없|않|못','[0-9]'),
 (['선배가 비누 만들기 대회에 붙었대'],'선배','합격하셨'),
 (['손잡이를 돌리니 문이 열렸어'],'문|손잡','행복|설레|감격|불안'),
]


def crafted():
    # 서로 다른 인물과 사건을 바꿔 구성한 합성 예시다. 실제 화자 라벨로 간주하지 않는다.
    scenes=[
        ('목각 인형','나뭇잎','동생','친구'),('우산','커피콩','이모','오빠'),
        ('대나무 피리','밀짚모자','언니','아빠'),('털장갑','종이별','사촌','동생'),
        ('손거울','텀블러','직장 동료','선배'),('우표','단추','언니','이모'),
        ('유리병','화분','후배','친구'),('빨간 연필','도자기 숟가락','엄마','언니'),
        ('오래된 카메라','작은 수첩','형','선생님'),('책상 달력','체크무늬 담요','누나','친구'),
        ('보온병','비단 주머니','조카','동생'),('실내화','종이꽃','아빠','삼촌'),
        ('머리끈','지구본','친구','오빠'),('은색 자전거','새 필통','후배','동생'),
        ('우유병','파란 가방','선배','형'),('금색 풍경','캔들','이웃','엄마'),
        ('바구니','단풍나무 상자','삼촌','언니'),('푸른 깃털','찻숟가락','조카','사촌'),
        ('나무 의자','문진','형','아빠'),('색종이','손목시계','후배','친구'),
        ('책꽂이','안경집','동생','이웃'),('화첩','버선','사촌','누나'),
        ('겉옷','장난감 기차','동료','후배'),('헝겊 인형','횃불','엄마','오빠')]
    def particle(w,pair):
        return w+pair[0 if (ord(w[-1])-44032)%28 else 1]
    for a,b,c,e in scenes:
        ca,cb=particle(a,'을를'),particle(b,'을를')
        who,other=particle(c,'이가'),particle(e,'이가')
        def end(w):
            return w+('이에요.' if (ord(w[-1])-44032)%28 else '예요.')
        yield [f'{who} {ca} 직접 만들었대.',f'{c} 솜씨로 만든 {a}, 어떤 모습일지 궁금해요.']
        yield [f'어제 받은 물건은 {a}.','선물을 받으셨군요.',f'아니 {a} 말고 {b}였어.','네, 바로잡을게요.','선물이 뭐였지?',f'마지막에 말씀하신 건 {end(b)}']
        yield [f'처음엔 {ca} 사려고 했는데','네, 듣고 있어요.','그건 취소했어.','알겠어요.','사기로 한 게 있나?','그 계획은 취소하셨고 새로 정한 건 아직 말씀하지 않으셨어요.']
        yield [f'{who} {ca} 가져왔어.','그랬군요.',f'{other} 가져온 건 {b}.','네, 이어서 들을게요.',f'{who} 가져온 게 뭐였지?',f'{who} 가져온 건 {end(a)}']
        yield [f'작업실에서 {ca} 발견했지.','그런 일이 있었군요.',f'그 {a} 가격이 얼마였더라?','얼마였는지는 말씀하지 않으셔서 알 수 없어요.']
        yield [f'한참 준비해서 {cb} 다 완성했어!',f'{cb} 드디어 완성하셨네요! 그동안 들인 노력이 결실을 맺었어요.']
        yield [f'아끼는 {ca} 잃어버렸어. 방법은 됐고 그냥 들어 줘.',f'아끼던 {ca} 잃어버리셨군요. 편하게 말씀하세요, 듣고 있을게요.']
        yield [f'{who} 좋아하는 건 {a}.',f'{c} 취향이군요.',f'{other} 좋아하는 건?',f'{c} 얘기만 들었어요. {e} 취향은 아직 모르겠어요.']
    for item in [
        '아까 내가 화가 났다고 한 건 아니야|제가 마음을 앞서 짐작했네요. 그렇게 단정하지 않을게요.',
        '아무 질문 없이 듣기만 해줘|네, 질문하지 않고 듣고 있을게요.',
        '왜 그러는지 나도 몰라|지금 꼭 이유를 찾아내지 않아도 괜찮아요.',
        '해야 할 일이 많은데 시작이 막막해. 뭐부터 할까?|가장 빨리 끝낼 수 있는 일 하나를 골라서 시작해 보는 건 어때요?',
        '우표 수집부터 해 보려는데 팁 하나 줘|먼저 좋아하는 그림이 있는 우표부터 모아 보세요.',
        '안경이 안 보였는데 내 코 위에 있더라 ㅋㅋ|가장 가까운 곳에서 숨바꼭질을 했네요!',
        '오늘 청소를 마치니 청소할 게 더 생겼어 ㅎㅎ|청소가 스스로 일거리를 만들어 냈네요.',
        '경기 끝나니 아쉽기도 하고 한편으론 홀가분해|아쉬움이랑 홀가분함이 같이 남았군요.',
        '여행에서 박물관 일정을 옮겨 줄래?|여기서는 일정이 바뀌지 않아요. 여행중 수정에서 확인해 주세요.',
        '내일 코스에 점심을 추가하고 싶어|일정을 바꾸려면 여행중 수정에서 요청해 주세요.',
        '차 마시고 컵 씻었어|차 한 잔 마시고 설거지까지 끝내셨네요.',
        '강아지랑 놀다가 낮잠이 들어 버렸네|강아지와 놀다 보니 어느새 낮잠 시간이 됐네요.',
    ]:
        yield item.split('|')


def prepare(tok):
    ds=d.fetch(d.OUT/'split03',['train','validation','test'])
    real=extended.get_real(d.OUT/'length03')
    guard=d.Protected()
    guard.add(d.normal(z)for x in fixed()for z in x['turns'])
    guard.add(d.normal(z)for h,_,_ in DEV for z in h)
    guard.add(d.normal(z) for x in read(d.EVAL)['cases']for z in x['turns'])
    guard.add(d.normal(z)for x in read(d.OUT/'long-eval.json')for z in [x['query']]+[m for pair in x['turns'] for m in pair])
    for part in ('validation','test'):
        guard.add(d.normal(z) for source in [ds,real]for row in source[part] for z in row)
    from research import _327_rapport_lora as q
    def encode(r):
        x=tok.encode(q.make_input(tok,r[:-1]),add_special_tokens=False)
        y=tok.encode(r[-1],add_special_tokens=False)+[tok.eos_token_id]
        return x,y
    pools={}
    rejected={}
    rng=random.Random(346)
    short=read(d.OUT/'split03/split.json')['train']
    for key,items in [('short',ds['train']),('long',real['train']),('self',list(crafted()))]:
        idx=list(range(len(items)))
        rng.shuffle(idx)
        selected=[]
        causes={}
        for i in idx:
            row=items[i]
            if guard.hits([d.normal(s)for s in row]):
                cause='cross'
            elif key=='short' and (short[i]['question'] and i%3!=0 or re.search(r'저도|제 친구|제 경우|무조건|당연히|분명히|당신|해보세|해 보세',row[-1])):
                cause='tone'
            else:
                pair=encode(row)
                size=sum(map(len,pair))
                if size<=1350:
                    selected.append((key,i,size,pair))
                    continue
                cause='oversize'
            causes[cause]=causes.get(cause,0)+1
        pools[key]=selected
        rejected[key]=[len(items),len(selected),causes]
    # 무작위 블록 안에서만 길이를 맞춰 패딩 비용을 줄인다. 검증 구획의 순서는 고정이다.
    total=min(3072,sum(map(len,pools.values())))//512*512
    assert total>=1024,pools.keys()
    parts=total//512
    train=[]
    for n in range(parts):
        block=[]
        for k in ['long','self']:
            block+=pools[k][n::parts]
        take=512-len(block)
        block+=pools['short'][:take]
        del pools['short'][:take]
        block.sort(key=lambda z:z[2])
        groups=[block[i:i+8]for i in range(0,len(block),8)]
        rng.shuffle(groups)
        for g in groups:
            train.extend(g)
    assert len(train)==total
    def held(part):
        return [encode(row) for row in ds[part][:48]]
    return train,held('validation'),held('test'),rejected

