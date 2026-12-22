"""329. 318의 합성 발화 + 별도 신규 합성 발화 → 320이 읽을 수 있는 계수. 원문과 회원 DB 미사용.
[수업 기반] 06/03 한국어 영화 리뷰 셀 6·13의 TF-IDF와 로지스틱 회귀, 278의 특징 지문.
훈련·개발·시험을 구분하고, 분류 성공과 실제 서비스 규칙을 함께 적용한 결과를 별도 센다.
"""
import collections
import json
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch
import numpy as np
import psutil
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from backend._278_topic_model import features, normalize
from backend import _320_daily as service
from research._318_daily_train import examples
from research import _326_rapport_data as data

# 직접 작성한 대화 행위 예문. 평가 자료를 훈련에 쓰지 않는다.
MORE = {
'r':'우리 맨 처음 뭐 때문에 말문을 텄지|내가 전에 뭐라고 했는지 돌이켜 봐|그때 뭐뭐 산댔는지 생각나요|기억나는 내 말이 있을까|내가 전에 언급했던 것이 생각나|조금 전 내가 한 얘기를 되짚어 봐|처음 대화 주제를 떠올려줘|그 일이 왜 생겼댔죠|먼저 했던 말이 뭐더라|무엇 때문에 고민이었댔어|저번에 한 약속 기억나죠|방금 걱정이 뭔지 기억해|내가 처음 무슨 말부터 했지|내가 남긴 말 다시 꺼내 봐|맨 앞에 나온 주제 알겠어|내가 했던 이야기 생각해 내 봐|조금 전 내용 복기해 줘|첫 이야기를 다시 말해 주세요|아까 무슨 단어를 썼더라',
'l':'훈수 금지|아무 말 없이 곁에 있어 줘|해법보다도 내 말을 들어주는 게 좋아|내 편을 좀 들어주겠니|말없이 위로할 수 있어|경청해줄 사람이 필요하네|울적한데 토닥여 주겠어요|위안 좀 받고 싶다|따뜻한 말이면 돼|방법 찾기는 나중에 할게|위로 한마디가 듣고 싶네|나 좀 다독여 줄 수 있냐|오늘은 조용히 들어봐|그냥 끄덕여 주시면 돼요|충고보다는 맞장구가 좋아|이건 푸념이니까 받아줘|속상해서 속풀이 좀 할게|잔소리는 하지 말았으면 해|해결은 됐어|조용히 공감해 주면 좋겠어요|조금만 들어만 줄래|뭘 하려 들지 말고 경청 부탁해',
'c':'앞에 건 동생의 경험이야|내가 아냐 누나 쪽이라고|친구 대신 내 얘기로 잘못 말했다|말이 꼬였네 그거 어머니 경험이야|제 얘기를 한 게 아니에요|주인은 내 조카였어|좀 전에 틀리게 말했는데 친구 말이야|당사자는 친구라고|아까 말의 주체는 사촌이었거든|잘못 전했네 실은 내 얘기야|누구냐면 형이 그랬어|내 말고 후배 쪽|내 동료였어 정정해 줘|주인공을 바꿔 말했네 어머니네|형이 아니고 나야|이야기한 사람은 사촌이거든|나 아니라고 했잖아|내 경우가 아니라 남 얘기야',
'x':'꺼냈던 얘기는 거둬들일게|마지막 말은 잊어 줘요|직전 부분 무시해줘|방금 말한 거 기억하지 마|내가 한 얘기 철회한다|지금 이야기는 삭제해 주세요|그런 말 안 한 걸로 칠래|주워 담을게요|아까 말은 잊었으면 해|방금 정보는 지워줄 수 있어|지금 한 소리는 무효로 해줘|앞에서 했던 말 없던 일로 할래|아까 했던 얘기를 취소한다|맨 끝의 이야기는 지우자|이 부분은 거둘게요|철회할래요|무시해 줘 마지막 발언|그 정보는 남기지 말아 줘',
't':'우리 화제 좀 돌리자|그만둡시다|이건 그만할게|이 주제는 접으려고|여기서 끝내려고|이쯤 하고 잡담하자|문제 풀이는 마칠게|더는 안 놀 거야|고르는 건 이제 안 할래|주제를 돌려서 대화하자|접자|끝 그만|관둘래|딱 여기까지 하자|놀이 중지|난 이제 안 할래|원래 주제로 돌아가자|다음 이야기로 갈까|게임 하지 말자|다 그만하고 이야기나 해|새 얘기로 바꾸자|퀴즈 그만 내줘',
'b':'둘 중에 고르게 해줘|둘 중 고르는 문제 만들자|둘 중에서 더 끌리는 거 고르자|양자택일로 질문 던져 줘|취향 게임은 어때|극단적인 선택지로 내 줘|둘 중 한 개만 택하는 거|두 선택지를 놓고 고민해 보고 싶어|이쪽 저쪽 고르기 시작|둘 중 하나 선택할 수 있게 해 봐|취향 놀이 하려는데|하면 할수록 어려운 밸런스 문제 내 줘|밸런스 질문 없나|고르기 게임 들어가자|심심풀이로 놀아볼까|두 개만 놓고 골라 볼래|밸런스 놀이를 해보고 싶어|고르기 문제 하자',
's':'채팅 약자 맞혀볼까|인터넷 표현 맞히는 놀이|줄임말 고수야 시험해 줘|초성 유행어가 궁금해|급식체 문제 내 줘|신조어 들려줄래|핫한 단어 뜻 맞혀보자|요새 유행하는 말로 퀴즈 좀|신세대 말 알아맞히는 거 하자|내가 유행어 퀴즈 풀게|새말 뜻 맞춰볼래|요새 표현을 맞히고 싶어|커뮤 용어 알아맞히기|줄인 단어 퀴즈 해 줘|요즘 쓰는 말 퀴즈 타임|온라인 은어 뜻 맞혀 볼게|새로 나온 단어 내 봐|요새 말 맞히기 하자',
'j':'말 갖고 장난쳐 보자|피식 나오는 이야기 해 줘|아재스러운 드립 어때|언어유희 좀 해줄래|드립 한 번 부탁|말장난 좀 하고 싶어|아빠처럼 농담해 줘|추운 농담 좀|아재스러운 얘기 해 봐|웃길 자신 있다면 개그 해줘|유머 문제 하나|재치 있는 농담으로 가자|깔깔 웃게 해 줘|개그 배틀 시작|썰렁한 유머를 듣고 싶어요|한마디로 웃겨봐|드립 듣고 싶어|넌센스도 할 수 있어',
'e':'마지막 목적지만 없애줘|시장 뒤에 분식집 추가|방문 계획에서 술집을 빼자|첫째 날에 해장국집 넣어 봐|이 숙박시설은 말고 역 쪽으로|공연 대신 연극을 넣어 줘|오후 경유지 수정해 줘|첫날 저녁을 취소해 줘|공원 방문을 철회할게|광장 다음에 카페 들러줘|코스 교체하자|여행 경로에서 세 번째만 지워줘|막날 오후 일정 재편성해 줘|선택한 숙소를 다른 곳으로 변경|여행 첫날 박물관 빼 주라|창가 식당을 일정에 추가해|일정에서 동물원을 없애자|첫 목적지를 다른 데로 옮겨',
'o':'다니던 학교를 그만두기로 했어|퇴사할까 계속 고민돼|그만두면 후회하겠지|친구랑 하던 게임이 재밌더라|농담 했다가 혼났어|아재개그가 생각났어|얼굴이 기억이 안 나|시험 문제 진짜 어렵다|농담은 별로였어|목소리가 자꾸 떠올라|내가 퀴즈에서 우승했어|신조어가 어렵더라|던진 말장난이 재미없었나 봐|균형 운동은 밸런스가 중요해|이번에 공원에서 놀았거든|약속이 취소돼서 속상하다|차라리 조언을 해 줘|이럴 때는 어떻게 하면 좋지|위로를 해주고 왔어|이제 조언해 주면 좋겠어|방법이 있으면 제안해 줘|어떻게 생각해|답답하네|오늘 드디어 끝냈어|어제 취소했던 예약이 아쉬워|궁금한 게 생겼어|작은 게임을 만들어 봤는데 잘 안돼|그런 말을 듣고 나니 속상했어|기억을 잘하는 방법이 있을까|게임이 종료됐더라|이제 해결할 방법을 찾고 싶어|무슨 운동을 하면 좋을까|무슨 말을 해야 할까|내가 만든 게임을 선보였어|친구가 농담해서 웃었지|나를 웃게 해준 이야기였어'
}


def samples(groups):
    return [(s,k) for k,line in groups.items() for s in line.split('|')]


def score(y,pred):
    labels=sorted(examples)
    return dict(n=len(y),labels=labels,accuracy=accuracy_score(y,pred),
                breakdown=classification_report(y,pred,labels=labels,output_dict=True,zero_division=0),
                confusion=confusion_matrix(y,pred,labels=labels).tolist())


def fit(rows):
    vec=TfidfVectorizer(analyzer=lambda s:list(features(s)),binary=True)
    x=vec.fit_transform([s for s,k in rows])
    model=LogisticRegression(C=12,max_iter=240,random_state=329).fit(x,[k for s,k in rows])
    return vec,model


def variants(rows, new_model):
    x,y=zip(*rows)
    results={}
    for key,path in [('old',service.WEIGHTS),('new',new_model)]:
        with patch.object(service,'WEIGHTS',path),patch.dict(os.environ,PNJ_DAILY_ACTS='legacy'):
            solo=[service.predict(s)[0] or 'o' for s in x]
            hybrid=[service.intent(s) for s in x]
        results[key]=score(y,solo)
        results[key+'Hybrid']=score(y,hybrid)
        results[key+'Outputs']=[(s,a,b,c) for s,a,b,c in zip(x,y,solo,hybrid)]
    results['rules']=score(y,[service.intent(s,learn=False) for s in x])
    return results


def run(tag):
    assert tag.isalnum()
    root=data.OUT/tag
    root.mkdir()
    old=data.OUT.parent/'second-01'
    challenge=json.loads(data.EVAL.read_bytes())
    assert data.sha(data.EVAL).upper()==(data.OUT/'고정.sha256').read_text(encoding='utf-8-sig').strip()
    frozen=[(s,k) for k,ss in challenge['acts'].items() for s in ss]
    guard=data.Protected()
    guard.add([normalize(s) for s,k in frozen]+[normalize(s) for d in challenge['cases'] for s in d['turns']])
    records=samples(examples)+samples(MORE)
    group={}
    removed=collections.Counter()
    for j,(s,k) in enumerate(records):
        text=normalize(s)
        if text in group or guard.hits([text]):
            removed['prior' if j<len(samples(examples)) else 'extra']+=1
            continue
        group[text]=(s,k)
    train=list(group.values())
    t=time.perf_counter()
    vec,m=fit(train)
    weights=m.coef_.T.tolist()
    d=dict(classes=list(m.classes_),bias=m.intercept_.tolist(),
           terms={s:[float(vec.idf_[i]),*weights[i]] for s,i in vec.vocabulary_.items()})
    result=root/'acts.json'
    data.write(result,d)
    stats=dict(seed=329,initial=len(samples(examples)),new=len(samples(MORE)),rejected=removed,
               train=len(train),labels=collections.Counter(k for s,k in train),features=len(weights),
               learnable=int(m.coef_.size+m.intercept_.size),updates=int(m.n_iter_[0]),
               norm=float(np.linalg.norm(m.coef_)),seconds=time.perf_counter()-t,rss=psutil.Process().memory_info().rss,
               split=[(data.digest(s),k) for s,k in train],sha=data.sha(result),previous=data.sha(service.WEIGHTS),
               source=[data.sha(Path(__file__)),data.sha(data.ROOT/'research/_318_daily_train.py')])
    # 01의 두 세트는 비교용 회귀다. 325의 미공개 시험은 마지막에 한 번만 판독한다.
    x=(old/'holdout.txt').read_text(encoding='utf-8-sig').splitlines()
    y=(old/'actlabels.txt').read_text(encoding='utf-8-sig').splitlines()
    known=[(s,k)for a,b in zip(x,y,strict=True) for s,k in zip(a.split('|'),b,strict=True)]
    extra=[(s[2:],s[0]) for s in (old/'transfer60.txt').read_text(encoding='utf-8-sig').splitlines()]
    stats['exact_overlap_legacy_test']=sum(normalize(s) in {normalize(t) for t,k in samples(examples)} for s,k in frozen)
    data.write(root/'train.json',stats)
    print('train',len(train),removed,stats['features'],stats['updates'])
    for label,rows in [('reg100',known),('reg60',extra),('frozen100',frozen)]:
        vals=variants(rows,result)
        data.write(root/(label+'.json'),vals)
        print(label,[(k,round(a['accuracy'],3),round(a['breakdown']['macro avg']['f1-score'],4))
                     for k,a in vals.items() if isinstance(a,dict)])


if __name__=='__main__':
    run(sys.argv[1])
