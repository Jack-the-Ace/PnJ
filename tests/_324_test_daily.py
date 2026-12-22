"""324. 013의 임시 회원, 01/01_basic.py 69~83행의 목록과 집합으로 게임·대화 경계를 검사한다."""
import pytest
from backend import _320_daily as d, _319_pastimes as games, _278_topic_model as wos
from tests._013_test_api import client, enroll


def dialogue(*messages):
    memory={}
    out=[]
    for text in messages:
        result=d.respond(d.Message(text=text,context=memory,local=False))
        memory=result["context"]
        out.append(result)
    return out


def test_same_member_no_write(client):
    body={"text":"호텔 바꿔","local":False}
    assert client.post("/api/daily",json=body).status_code==401
    enroll(client)
    before=[client.get("/api/"+k).json() for k in ("plans","me/avatar","me")]
    for text in ["호텔 바꿔","클럽 빼","숙소를 바꾸고 싶어요"]:
        res=client.post("/api/daily",json={**body,"text":text})
        assert res.status_code==200
        assert res.json()["draft"] and "confirm" not in res.json()
    assert client.post("/api/daily",json=body,headers={"X-PnJ-Account":"0"}).status_code==401
    assert client.post("/api/daily",json={**body,"confirm":True}).status_code==422
    assert client.post("/api/daily",json={**body,"context":{"plan_id":2}}).status_code==422
    assert before==[client.get("/api/"+k).json() for k in ("plans","me/avatar","me")]


def test_privacy_and_controls(client,monkeypatch):
    enroll(client)
    def query(text):
        r=client.post("/api/daily",json={"text":text,"local":False})
        assert r.status_code==200
        return r.json()
    a="우리 심심풀이로 놀자"
    b="호텔 시설이 궁금해"
    if d.WEIGHTS.is_file() and wos.MODEL_PATH.is_file():
        monkeypatch.setenv("PNJ_DAILY_ACTS","on")
        monkeypatch.setenv("PNJ_TOPIC_MODEL","on")
        assert query(a)["context"]["game"]=="b"
        assert query(b)["engine"]=="topic"
    for key in ("PNJ_DAILY_ACTS","PNJ_TOPIC_MODEL"):
        monkeypatch.setenv(key,"off")
    assert not query(a)["context"]["game"]
    assert query(b)["engine"]=="rules"
    for key in ("PNJ_DAILY_ACTS","PNJ_TOPIC_MODEL"):
        monkeypatch.setenv(key,"on")
    monkeypatch.setattr(d,"WEIGHTS",d.WEIGHTS.with_suffix(".missing"))
    monkeypatch.setattr(wos,"MODEL_PATH",wos.MODEL_PATH.with_suffix(".missing"))
    assert not query(a)["context"]["game"]
    assert query(b)["engine"]=="rules"
    assert len(query("밸런스 게임")["choices"])==2


@pytest.mark.parametrize("pool",[games.BALANCE,games.SLANG,games.JOKES,games.EN_BALANCE,games.EN_SLANG,games.EN_JOKES])
def test_catalog(pool):
    rows=[r.split("|") for r in pool]
    assert min(map(len,rows))>=2 and all(all(r) for r in rows)
    assert len(set(r[0] for r in rows))==len(rows)>=30
    assert len(set(tuple(sorted(r[:2])) for r in rows))==len(rows)


def test_context_switch():
    rows=dialogue("나 오늘 발표 끝났어","잘했는데 질문 하나가 계속 걸려","조언은 됐고 게임 한 판만","너부터 골라","두 번째","아까 뭐 때문에 신경 쓰였는지 기억나?")
    assert len(rows[2]["choices"])==2 and "질문 하나" in rows[-1]["message"]
    assert not rows[-1]["context"]["game"]
    a,b,c=dialogue("내가 콩쿠르에서 상을 받았어","그건 내 얘기가 아니라 친구 얘기야","누가 상을 받았더라")
    assert b["context"]["speakers"]==["친구"] and "친구" in c["message"]
    assert not dialogue("학교에서 넘어졌어","아까 한 얘기 취소","기억나?")[-1]["context"]["notes"]


def test_balance():
    a,b,c,e,f,g,h=dialogue("밸런스 게임","너부터 골라","왜?","첫 번째","아까 거로 바꿀래","둘 다 싫어","아까 거로 바꿀래")
    assert a["choices"][0] in b["message"] and a["choices"][0] in c["message"]
    assert a["choices"][1] in f["message"] and a["choices"][0] in h["message"]
    assert e["choices"]!=g["choices"]


def test_slang():
    a,b,c,e,f,g=dialogue("신조어 퀴즈","힌트","오늘 운 동 끝","내가 낼게","꾸 안 꾸","슈르밀퀸")
    assert a["choices"] and b["choices"] and "맞았어요" in c["message"]
    assert e["context"]["reverse"] and "꾸민" in f["message"] and "확실" in g["message"]


def test_reassign_and_cancel():
    a,b,c=dialogue("빨간 양말을 선물했어","빨간 게 아니라 초록 거야","아까 양말 색 기억나?")
    assert "초록" in c["message"] and "빨간" not in str(b["context"])
    assert not dialogue("공예 대회에 나갔어","그 말은 취소","아까 얘기 기억나?")[-1]["context"]["notes"]


def test_control_safety():
    a,b,c=dialogue("기차 여행을 취소하지 마","호텔 바꾸지 마","클럽은 빼지 마")
    assert not any(res["draft"] for res in (a,b,c))
    assert not dialogue("게임을 시작하지 마")[-1]["context"]["game"]


def test_stop_restart():
    a,b,c,e,f=dialogue("아재개그 퀴즈","정답 보기","하나 더","그만","이어서 하자")
    assert a["message"] in games.JOKES[0] and b["context"]["revealed"]
    assert c["message"]!=a["message"] and not e["context"]["game"] and f["context"]["game"]=="j"


def test_answer_follows_scene():
    s=d.State()
    assert d.grounded_turn("조립이 끝났군요! 오늘 저녁은 뭐 먹나요?", "조립이 끝났어", s, False)=="조립이 끝났군요!"
    assert not d.grounded_turn("제가 대신 일정을 수정했어요.", "저녁이 됐네요.", s, False)
    assert not d.grounded_turn("외국에서 가장 유명한 악기죠.", "악기점에서 일했어", s, False)


def test_local_failure(monkeypatch):
    monkeypatch.setenv("PNJ_DAILY_MODEL","on")
    def unavailable(*args,**kwargs):
        raise TimeoutError()
    monkeypatch.setattr(d.http.client.HTTPConnection,"request",unavailable)
    m=d.Message(text="밤바람을 쐬면서 걷는 중이야")
    assert d.respond(m)["retry"]
    monkeypatch.setenv("PNJ_DAILY_MODEL","off")
    assert not d.respond(m)["retry"]


def test_cold_load_once_without_chat(monkeypatch):
    # 여러 턴이 몰려도 가중치 준비 한 번에 사용자 문장을 실어 보내지 않는다.
    import json
    import threading
    calls=[]
    hold=threading.Event()
    ready=threading.Event()
    class Connection:
        def __init__(self,*args,**kwargs):pass
        def request(self,method,path,*args):
            self.path=path
            if method=='POST':
                calls.append(json.loads(args[0]))
                ready.set()
                hold.wait(4)
        def getresponse(self):return self
        def read(self,n):
            return json.dumps({'models':[dict(name='qwen3.5:4b',digest='d8b0f5e9760c')] if self.path=='/api/tags' else []})
        def close(self):pass
    monkeypatch.setattr(d.http.client,"HTTPConnection",Connection)
    monkeypatch.setenv("PNJ_DAILY_MODEL","on")
    try:
        for text in ('어제 저녁엔 뜨개질을 했어요','목도리가 길어졌어요'):
            assert d.respond(d.Message(text=text))["retry"]
        assert ready.wait(2)
        assert len(calls)==1 and not calls[0]['messages']
    finally:
        hold.set()
        assert d._warming.acquire(timeout=2)
        d._warming.release()


def test_location_request_is_only_a_draft():
    x,y,z=dialogue('점심 이후 관람 방문을 삭제해 주세요','일정은 손대지 마','그냥 이야기만')
    assert x['draft'] and not y['draft'] and not z['draft']
    assert not any('삭제해' in m for m in z['context']['notes'])
    for clause in ('취소하겠습니다.', '수정해 놓을게요.', '일정을 변경할게요.', '예약 처리됐습니다.'):
        assert not d.grounded_turn(clause,'내일 숙소 관련 문의',d.State(),False)
    assert not d.grounded_turn('I will remove it.', 'trip', d.State(), True)


def test_reverse_and_leave():
    turns=dialogue('유행어 퀴즈 내가 출제할래','오운완 뜻이 뭘까','이번에는 네가 내 줘','퀴즈 마치자')
    assert turns[0]['context']['reverse'] and '운동' in turns[1]['message']
    assert not turns[2]['context']['reverse'] and not turns[3]['context']['game']


def test_day_correction_keeps_particles():
    end=dialogue('수요일에 수선집에 가','수요일 아니고 토요일로 정정할게','무슨 요일이었지')[-1]
    assert '토요일에' in end['message'] and '수요일' not in end['message']


def test_withdraw_transfer_keeps_the_previous_topic():
    a,b,c,d1=dialogue("요즘은 초록색이 좋아","이틀째 공원 방문을 빼줘","방금 요청 취소","선호하는 색이 기억나?")
    assert b['draft'] and c['context']['notes']==a['context']['notes']
    assert not c['draft'] and '초록색' in d1['message']
