"""356. 013의 격리 계정, 01/01_basic.py 목록·함수. 320 규칙-분류기 충돌과 무단 쓰기 회귀."""
import pytest
from backend import _320_daily as app
from tests._013_test_api import client, enroll


def ask(text,context=None):
    return app.respond(app.Message(text=text,local=False,context=context or {}))


@pytest.mark.parametrize('text,expect',[
    ('기억나는 첫 장면 다시 짚어줄래','r'),('힌트 말고 지금은 경청해 줘','l'),
    ('내 소식 아냐, 동료가 겪은 일인데','c'),('방금 한 말을 철회하고 싶어','x'),
    ('놀이를 종료하자','t'),('두 가지 중 하나만 선택하는 놀이 하자','b'),
    ('은어 퀴즈 맞혀볼까','s'),('오늘은 유머 하나 들려주겠니','j'),
    ('공연장도 경유지에 넣자','e'),('사진 동아리를 그만둘까 고민 중이야','o')])
def test_act(text,expect):
    assert app.intent(text)==expect


@pytest.mark.parametrize('label',list('cxet'))
def test_prediction_cannot_write_or_forget(monkeypatch,label):
    state=ask('열차에서 바라본 건 논밭이야')['context']
    monkeypatch.setattr(app,'predict',lambda text:(label,.999))
    reply=ask('보랏빛 모자를 샀어',state)
    assert not reply['draft'] and reply['context']['notes'][0]==state['notes'][0]
    assert reply['context']['speakers'][0]==state['speakers'][0]


def test_compound_recall():
    state=ask('내가 만든 건 종이배야')['context']
    state=ask('신조어 퀴즈 하자',state)['context']
    assert '종이배' in ask('멈춰. 내가 뭘 만들었더라',state)['message']


def test_actor_correction():
    state=ask('어젯밤 결승선을 통과했어')['context']
    fixed=ask('내 일 아냐, 지인 일이었어',state)['context']
    assert fixed['speakers']==['지인']
    assert not ask('방금 소식을 기억에서 빼 줘',fixed)['context']['notes']


def test_reported_trip_isnt_a_command(client):
    enroll(client)
    def current():
        return [client.get('/api/'+p).json()for p in ('plans','me','me/avatar')]
    before=current()
    for s,draft in [('미술관 뒤에 찻집 넣자',True),('경유지 추가해 달라는 이야기를 들었어',False),
                    ('진행 중단하고 일정에 손대지 마',False),('공연장 추가 부탁',True)]:
        r=client.post('/api/daily',json={'text':s,'local':False})
        assert r.status_code==200 and bool(r.json()['draft'])==draft
    assert before==current()


def sequence(*lines):
    state={}
    for line in lines:
        answer=ask(line,state)
        state=answer['context']
    return answer


def test_continue_same_actor_but_not_previous_event():
    r=sequence('친구가 장갑을 샀어','친구가 새 자전거를 조립했어','체인이 잘 돌아간대',
               '친구 아니고 누나야','누가 자전거를 조립했지?')
    assert '누나' in r['message'] and '친구' not in r['message']
    assert r['context']['speakers']==['친구','누나','누나']
    assert '친구가 장갑' in r['context']['notes'][0]


def test_attribute_and_companion_particles():
    r=sequence('파란 모자를 샀어','파란색이 아니고 보라색이야','모자가 무슨 색이었지?')
    assert '보라색' in r['message'] and '파란' not in r['message']
    r=sequence('풍차가 잘 보이는 계곡이었어','아빠랑 갔었어','정정할게. 아빠가 아니라 사촌이랑 갔어',
               '풍차는 누구랑 갔더라?')
    assert '사촌이랑 갔었어' in r['message'] and '아빠' not in r['message']


def test_request_to_resume_is_not_an_event():
    r=sequence('첫 노래는 아리랑이었어','잠깐 그만하고 노래 얘기나 하자','첫 노래가 뭐였더라?')
    assert '아리랑' in r['message']
    r=sequence('동아리 모임을 시작했어','맡은 건 간식 준비야','여기까지 듣고 어때?',
               '모임에서 맡은 일이 뭐였지?')
    assert '간식 준비' in r['message'] and r['context']['focus']==0



def test_same_filter_and_privacy_before_and_after_generation():
    state=app.State(notes=['천천히 연습하는 중이야'],speakers=[''])
    assert app.dialogue_payload('전화번호는 아직 비밀이야',state,False) is None
    _,context=app.dialogue_payload('무대가 정말 예뻐',state,False)
    assert '연습하는' in context
    assert not app.screen_dialogue('호텔을 변경했어요.', '바꿀지 생각 중이야',state,False,context)[0]
    assert app.screen_dialogue('무대가 예쁘군요.', '무대가 정말 예뻐',state,False,context)[0]=='무대가 예쁘군요.'


@pytest.mark.parametrize('next_game,expected',[
    ('아재개그 하나 들려줘','j'),('이어서 밸런스 게임 하자','b'),('아까 퀴즈를 재개해 줘','s')])
def test_paused_game_resumes_only_when_requested(next_game,expected):
    # 문자열 내부의 '재개'와 이전 놀이를 잇는 동사를 구분한다.
    original=ask('신조어 퀴즈 해 줘')
    paused=ask('그만',original['context'])
    assert paused['context']['paused']=='s'
    result=ask(next_game,paused['context'])
    assert result['context']['game']==expected and not result['context']['paused']
    if expected=='s':assert result['message']==original['message']


def test_no_resume_for_unrelated_word():
    item=sequence('밸런스 게임 하자','그만','동네 재개발 이야기를 들었어')
    assert item['context']['game']=='' and item['context']['paused']=='b'
