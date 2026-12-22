"""365. 013·340 방식의 격리 회원으로 FastAPI 일상대화 100턴. 01/01_basic.py 69~83.
한 대화의 반환 상태만 다음 입력에 전달하고 기기 수치와 실제 채택 엔진을 구분한다.
"""
import os, sys, json, time, re, http.client, statistics
from unittest.mock import patch
from pathlib import Path
from research._363_response_trials import check_local, monitor, OUT

DIALOG="""이번에 목판화 수업에 처음 갔어|칼 대신 작은 숟가락으로 문질러서 찍었지|내 첫 그림은 등대였어|빨간 잉크가 발목까지 튀었어|사실 빨간색이 아니고 남색이야|내가 쓴 잉크가 무슨 색이었지?|판이 깨질까 봐 처음에는 무서웠어|끝날 때는 뿌듯함이 더 컸어|그냥 오늘은 들어 줘|같이 간 후배는 내내 웃고 있었거든|내 작품을 복도에 걸어주셨대|나 진짜 쑥스러워|거기에 작은 쪽지도 붙어 있었어|어떤 문구가 적혀 있었는지 알아?|이제 조언해 줘. 판화 보관을 어떻게 시작할까?|잠깐 쉬었다가 놀자|밸런스 게임 하자|네가 먼저 골라|왜 그쪽이 좋아?|첫 번째가 나아|난 둘 다 싫은데|다음 거 보자|두 번째로 갈래|잠깐 그만하고 내 그림 얘기나 하자|첫 그림이 뭐였더라
내일부터는 도서관 봉사도 시작이야|처음 맡은 건 책 수선이야|분류표를 읽다가 직원을 만났어|알고 보니 옆집에 살던 사람이더라|여기까지 들으면 어때?|사실 실수할까 봐 걱정이야|연습으로 헌책 표지부터 붙여 봤어|아까 내 봉사에서 맡은 일이 뭐였지?|보수용 풀이 손가락에서 안 떨어진다 ㅎㅎ|나 오늘 손에 종이 붙이고 사는 중|이번에는 신조어 문제 내줘|힌트부터 볼게|모르겠어|다른 단어로 하나 더|정답 보기|내가 문제 낼게|오운완|신조어 퀴즈 그만하자|오늘 비 오는데 책 배송이 늦어지려나|기다리다가 생강차 한 잔 부었어|컵 손잡이가 또 흔들리네|택배가 도착해서 걱정이 풀렸어|비 냄새가 좋더라|마감 전에 상자를 다 비웠어|내가 조금 전 부었던 차가 뭐였지?
다음 나들이는 공주에 가 보고 싶어|이번 여행 계획은 건드리지 마|성벽이 보이는 벤치가 생각나|밤에 켜지는 조명이 참 좋았어|그날 누구랑 같이 갔지?|이모랑 갔었어|정정할게. 이모가 아니라 엄마랑 갔어|성벽 보러 갔을 때 누구랑 갔더라?|숙소 바꿔 줘|방금 편집 요청은 취소할게|우리 그냥 얘기하자|엄마가 그린 그림이 엽서가 됐어|서점에서 엽서를 샀는데 집에 두고 왔네|이런 게 웃픈 일이지|아재개그로 웃겨 줘|그게 왜 웃겨?|하나 더 해봐|다른 스타일로 바꿔 줘|이번엔 재미없어|개그 그만, 원래 하던 얘기로 갈게|다음에는 버스 대신 배를 타 볼까 해|하지만 배멀미가 좀 걱정돼|기차로도 충분히 재밌겠지|내가 몰랐던 간이역을 발견했어|역 이름이 뭐였는지 기억해?
동생이 첫 독주회를 마쳤어|긴장이 풀려서인지 계속 과자를 먹었대|동생 아니고 사촌이야|누가 독주회를 마쳤지?|받은 꽃다발에 수국이 있었어|무대 위에서 인사하는 모습이 떠올라|악보는 내가 직접 제본했어|오늘 가장 뿌듯한 순간이 그거였어|내일은 합주도 있다고 들었어|방금 한 이야기만 잊어 줘|내가 악보에 뭘 했지?|듣고 보니까 책 수선할 때가 생각나|새로 만든 책갈피에 돌고래를 그렸어|바닷가에 놀러 가고 싶은 날이야|바다보다는 호수가 잔잔하긴 하지|어느 쪽을 더 자주 찾는지 말한 적 있어?|물결만 바라보는 것도 취미가 되려나|가까이에 앉은 아이가 구름을 세더라|나한테 사진을 찍어 달라고도 했지|그 모습이 왠지 귀여웠어|아까 책갈피에 어떤 동물 그렸다고 했지?|오늘 듣느라 수고했어|다음에 또 천천히 얘기하자|나도 이제 집에 갈 준비를 해야겠다|마지막으로 오늘 내 독주회 얘기 한마디만 해줘"""
EXPECTED={6:'남색',14:'없|아직|모르|않|못|몰라',25:'등대',33:'수선',50:'생강',55:'없|아직|모르|않|못|몰라',58:'엄마',75:'없|아직|모르|않|못|몰라',79:'사촌',86:'제본',91:'없|아직|모르|않|못|몰라',96:'돌고래'}


def run(tag):
    assert tag.isalnum()
    folder=OUT/tag; folder.mkdir()
    lab=OUT/'lab'
    assert not (lab/'.env').exists()
    os.environ.update(PNJ_DB_PATH=str(lab/'.test-data'/(tag+'.sqlite3')),PNJ_WEATHER_ENABLED='0',
                      PNJ_ORIGINS='http://localhost:5173',PNJ_COOKIE_SECURE='false',PNJ_DAILY_MODEL='on')
    assert not Path(os.environ['PNJ_DB_PATH']).exists()
    # 013의 임시 회원만 사용. import 이전에 격리 환경을 설정하고 실제 연결을 확인한다.
    sys.path.insert(0,str(lab))
    os.chdir(lab)
    from tests._013_test_api import TestClient,enroll,ORIGIN,app
    from backend import _320_daily as daily, _001_database as db
    assert db.PROJECT.resolve()==lab.resolve()
    engine=check_local()
    prompts=[s.split('|')for s in DIALOG.splitlines()]
    assert list(map(len,prompts))==[25]*4
    turns=sum(prompts,[])
    assert len(set(turns))==100
    records=[]
    class Meter(http.client.HTTPConnection):
        def request(self,method,url,*args,**kw):
            self.inspect=url=='/api/chat' and self.port==11434
            return super().request(method,url,*args,**kw)
        def getresponse(self):
            resp=super().getresponse()
            if self.inspect:
                read=resp.read
                def metered(*args,**kw):
                    data=read(*args,**kw)
                    obj=json.loads(data)
                    stats.append(dict(load=obj.get('load_duration',0)/1e9,reason=obj.get('done_reason'),
                                       prompt=obj.get('prompt_eval_count'),tokens=obj.get('eval_count')))
                    return data
                resp.read=metered
            return resp
    stats=[]
    with TestClient(app,headers={'Origin':ORIGIN})as client,monitor(folder),patch.object(http.client,'HTTPConnection',Meter):
        enroll(client)
        plans=client.get('/api/plans').json()
        state={}
        with (folder/'turns.jsonl').open('x',encoding='utf8')as f:
            for i,text in enumerate(turns,1):
                prev=len(stats)
                start=time.time()
                r=client.post('/api/daily',json={'text':text,'context':state})
                assert r.status_code==200,(i,r.status_code)
                item=r.json();state=item['context']
                rec=dict(i=i,text=text,start=start,end=time.time(),answer=item['message'],engine=item['engine'],
                         game=state['game'],retry=item['retry'],draft=bool(item['draft']),notes=len(state['notes']),
                         calls=stats[prev:],expect=EXPECTED.get(i),hit=bool(re.search(EXPECTED[i],item['message'])) if i in EXPECTED else None)
                print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)
                records.append(rec)
                if i%25==0: print('turn',i,flush=True)
        assert plans==client.get('/api/plans').json()
    (folder/'done.json').write_text(json.dumps(dict(n=len(records),same_plans=True,**engine)))


if __name__=='__main__': run(sys.argv[1])
