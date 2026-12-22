"""318. [수업 기반] 06/03 한국어 영화 리뷰 감성 분류 셀 13. 직접 작성한 발화로 대화 행위 예측.
단어 복제 대신 정규화 문자 n그램의 IDF와 다항 로지스틱 회귀 계수를 278 형식으로 저장한다.
"""
import json,sys,hashlib,re,time
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from backend._278_topic_model import features
ROOT=Path(__file__).resolve().parents[1]
# 훈련 전용. 특정 검사 정답이나 외부 사용자 발화가 포함되지 않는다.
examples={
'r':'어제 말한 거 생각나니|전에 하던 내용 뭐였어|기억하는 이야기 있어요|내가 뭘 말했죠|아까 하던 말이 뭐였더라|혹시 기억하고 있니|내가 했던 소리 떠올라|내 고민 기억하지|뭐라고 했었지 내가|처음에 내가 뭐랬더라|지난번 이야기 떠올려 봐|누구 일이라 그랬어|그거 기억에 남아|그때 뭐 때문이랬지|내가 좋아한다던 건 뭘까|조금 전 하던 이야기를 다시 해줘|무슨 일 있었는지 기억해줘|remember my story|what did I say',
'l':'충고는 사양할게|그냥 내 편이 되어 줘|가만히 듣기만 해 줘|내 말만 들어줘요|듣고만 있어 주라|조언은 필요 없거든|위로가 필요해|팁 따위 말고 공감 좀|아무 해결책도 주지 말아 줘|처방은 됐어|다독여 줘|그냥 토닥토닥 해주라|조언 안 해줘도 돼|해결 방법은 됐고 들어 줘|말없이 들어줄 수 있니|공감만 좀 해줄 수 없어|no advice|listen to me',
'c':'나 말고 동생 말이야|친구 이야기라고|정정할게 그거 형이야|주인공은 내가 아냐|내 이야기가 아님|내 일이 아니라 언니 일이야|아니 그건 오빠가 한 거야|내 동기 얘기인데|잘못 말했네 친척이야|내 얘긴 아닌데|본인 말고 애인 얘기|내가 한 게 아니고 친구야|정정하자면 아빠 쪽|아냐 이모가 그랬어',
'x':'잊어 주겠어|그 말 없던 걸로 해줘|방금 거 취소|마지막 얘기는 빼줘|방금 건 무효야|잊어버려 줘|그 이야기 삭제해|이전 얘기 전부 잊어|기억에서 지워줄래|전에 거 취소할게|내 말 철회할게|forget it',
't':'끝낼래요|이제 그만|놀이 멈춰 줘|퀴즈 말고 잡담하자|다른 주제 꺼내 볼까|화제 좀 바꾸지|그만하자|다른 얘길 해 봐|이건 여기까지|종료하자|그만 놀자|게임은 끝|그만두자|주제 전환하자|잠시 중단할래|끝내 줘|stop now',
'b':'밸런스게임 한판|너랑 놀자|둘 중 고르는 거 해 줘|양자택일 게임 가자|취향 고르기 하고 싶다|이거 아니면 저거 할까|두 가지 선택지를 줘|게임 해 볼래요|밸겜 ㄱㄱ|밸런스 해볼까|심심한데 게임 좀|골라보기 놀이 하자|게임 켜 줘|뭐라도 놀자|둘 중 한쪽을 고를래|would you rather',
's':'신조어 퀴즈 출제해|요즘 쓰는 말 맞춰보기|유행어 문제 내봐|줄임말 퀴즈|신조어 맞춰보고파|인터넷 유행어 내 줘|요즘말 맞히기|신조어 시험해줘|신조어 맞히고 싶어|줄임말 맞혀 봐|유행어 뜻 알아맞히기|새말 문제 풀자|slang quiz',
'j':'아재개그 하나 해봐|썰렁한 농담 부탁할게|농담 듣고 싶어|재미있는 개그 어디 없어|말장난 문제 있니|피식 웃게 해 줘|웃긴 이야기 한 개|넌센스 퀴즈|아빠 개그 듣자|개그 부탁해|유머 한 마디 해봐|웃겨 줘요|농담을 던져봐|말장난 쳐 봐|dad jokes',
'e':'코스 바꿔줘|내 일정 수정 부탁해|호텔 변경하자|카페를 삭제해|펍도 넣을래|여행지 하나를 빼줘|모텔 대신 호텔로 바꿔|미술관 추가할게|첫날 공원을 빼|전망대 넣어 줘|숙소 교체할게|숙박을 변경하고 싶어|여행에 박물관도 추가|관광지 교체|edit my trip',
'o':'밥 먹었어|너는 뭐가 좋아|이사했어|면접에서 떨어졌네|요새 강아지가 좋아|네 생각은 어때|오랜만이다|피곤해서 누워 있어|꽃집에 갔어요|회사 일로 정신없다|운동했거든|스트레스 쌓여|나 좀 답답해|큰일을 해냈다|오디션을 보러 가|아는 동생이 수상했어|동생 학교 갔어|언니 보고 싶어|아빠 생신이야|친구랑 놀았어|눈 내린다|우와|하나 더|좋네|응|두 번째|네가 선택해|재미있다|글쎄|처음 거|취향이 달라|그런가|드디어 다 했다|알려 줘|그걸 바꾸고 싶다|기분이 안 좋다|노래 듣고 있다|안녕하세요|얘기 좀 나누자|웃음이 나|게임에서 졌어|나는 호텔이 좋아|그런 이야기 싫어|왜 그렇게 생각해|네가 추천해|게임 만들었어|너는 친구가 있어|궁금한 게 있어|그거 진짜야|기억력이 좋네|식사 중이야|텔레비전이 고장 났어|아이고|그러게|걱정돼요|맞아'
}
def train(run):
    from importlib.metadata import version
    import psutil
    t=time.perf_counter()
    pairs=[(s,k)for k,line in examples.items()for s in line.split('|')]
    assert len({s for s,k in pairs})==len(pairs)
    def analyzer(text):return list(features(text))
    vec=TfidfVectorizer(analyzer=analyzer,binary=True)
    X=vec.fit_transform([p[0]for p in pairs])
    clf=LogisticRegression(C=12,max_iter=200,random_state=318).fit(X,[p[1]for p in pairs])
    w=clf.coef_.T.tolist()
    model=dict(classes=list(clf.classes_),bias=clf.intercept_.tolist(),terms={x:[float(vec.idf_[i]),*w[i]]for x,i in vec.vocabulary_.items()})
    path=ROOT/'.verification/second-01'/run
    path.mkdir(exist_ok=False)
    (path/'acts.json').write_text(json.dumps(model),encoding='utf8')
    stats=dict(seed=318,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),rows=len(pairs),features=X.shape[1],seconds=time.perf_counter()-t,iterations=int(clf.n_iter_[0]),rss=psutil.Process().memory_info().rss,sklearn=version('scikit-learn'))
    (path/'stats.json').write_text(json.dumps(stats),encoding='utf8');print(stats)
if __name__=='__main__':train(sys.argv[1])
