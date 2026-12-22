"""341. 013의 시험계정과 01/01_basic.py 69~83의 목록 대조. 로컬 분류·해제·기억 경계를 확인한다."""
import json
import pytest

from backend import _320_daily as api
from tests._013_test_api import client, enroll


def step(text,context=None):
    return api.respond(api.Message(text=text,context=context or {},local=False))


def test_short_and_long_switch(monkeypatch):
    monkeypatch.setenv('PNJ_DAILY_WINDOW','32')
    state=step('제본에 사용한 실은 자주색이야')['context']
    for i in range(25):
        state=step(f'화단에 핀 꽃이 {i+1}송이야',state)['context']
    result=step('제본에 사용한 실은 뭐였지?',state)
    assert '자주색' in result['message'] and len(state['notes'])==26
    monkeypatch.setenv('PNJ_DAILY_WINDOW','8')
    legacy=step('오늘은 일찍 잘래',state)
    assert len(legacy['context']['notes'])==8 and '자주색' not in str(legacy['context'])
    assert len(state['notes'])==26


@pytest.mark.parametrize('old,new,was,now', [
    ('고래','사슴','고래야','사슴이야'),
    ('하늘','바다','하늘이에요','바다예요'),
    ('청춘','기회','청춘이었어','기회였어')])
def test_korean_ending(old,new,was,now):
    orig=step(f'내가 그린 건 {was}')
    revised=step(f'{old} 말고 다른 말로 할게. {old} 아니고 {new} 쪽이야',orig['context'])
    assert now in revised['context']['notes'][0] and old not in str(revised['context'])


def test_correction_after_play_then_erase():
    state={}
    for text in ['목걸이는 노란색이야','노란색이 아니라 은색으로 정정할래','신조어 퀴즈 하자','힌트','그만하고 아까 목걸이 색 기억나?']:
        result=step(text,state)
        state=result['context']
    assert not state['game'] and '은색' in result['message'] and '노란색' not in str(state)
    erased=step('방금 한 말은 잊어줘',state)['context']
    assert erased['notes']==erased['speakers']==[] and '은색' not in str(erased)


def test_generation_budget_and_privacy(monkeypatch):
    assert api._background(['첫 장면','긴 문장'*170,'마지막 장면'],1536,'요즘','')=='마지막 장면'
    assert not api._background(['이야기'],1536,'귤'*400,'')
    monkeypatch.setenv('PNJ_DAILY_CONTEXT','4096')
    assert api._limit()==4096
    monkeypatch.setenv('PNJ_DAILY_CONTEXT','99999999')
    assert api._limit()==1536
    monkeypatch.setenv('PNJ_DAILY_MODEL','on')
    def forbidden(*args,**kwargs):
        pytest.fail('private data')
    monkeypatch.setattr(api.http.client,'HTTPConnection',forbidden)
    s=api.State(notes=['이것은 연락처야']+['산책'*170]*22,speakers=['']*23)
    assert api.generated('내 얘기를 들어줘',s,False)==('',False)


def test_missing_or_invalid_weights(monkeypatch,tmp_path):
    if not api.WEIGHTS.is_file():
        pytest.skip('기존 318 계수가 없는 별도 환경')
    saved=api.WEIGHTS
    monkeypatch.setenv('PNJ_DAILY_ACTS','legacy')
    prev=api.predict('양쪽에서 하나 고르는 놀이')
    assert prev[1]>0
    legacy=tmp_path/'acts.json'
    legacy.write_bytes(saved.read_bytes())
    monkeypatch.setattr(api,'WEIGHTS',legacy)
    monkeypatch.setenv('PNJ_DAILY_ACTS','on')
    assert api.predict('양쪽에서 하나 고르는 놀이')==prev
    (tmp_path/'acts-03.json').write_text(json.dumps({'classes':[]}))
    assert api.predict('양쪽에서 하나 고르는 놀이')==prev
    monkeypatch.setenv('PNJ_DAILY_ACTS','off')
    assert api.predict('양쪽에서 하나 고르는 놀이')==('',0)


def test_new_weights_are_used_without_writes(client,monkeypatch):
    enroll(client)
    state=lambda:[client.get('/api/'+k).json()for k in ('plans','me','me/avatar')]
    before=state()
    body=dict(text='고르기 문제 내줄래요',local=False)
    monkeypatch.setenv('PNJ_DAILY_ACTS','legacy')
    prev=client.post('/api/daily',json=body).json()
    monkeypatch.setenv('PNJ_DAILY_ACTS','on')
    answer=client.post('/api/daily',json=body).json()
    if api.WEIGHTS.with_name('acts-03.json').exists():
        assert not prev['context']['game'] and answer['context']['game']=='b' and len(answer['choices'])==2
    assert before==state()


def test_unknown_name_does_not_become_a_fact():
    start=step('하천 옆 식당에서 잔치국수를 먹었어')
    assert '확인' in step('식당의 상호가 뭐였더라?',start['context'])['message']



def test_hearsay_does_not_open_editor():
    quoted=step('숙소를 바꿔 달라고 했다는 말을 들었어')
    assert not quoted['draft'] and not quoted['context']['offered_edit']
    assert step('숙소를 바꿔줘')['draft']


def test_pick_and_ask_then_change():
    game=step('밸런스 게임 하자')
    reply=step('난 두 번째, 넌 어느 쪽이야?',game['context'])
    assert reply['context']['pick']==1 and reply['context']['mine']>=0
    changed=step('아까 거로 바꿀래',reply['context'])
    assert game['choices'][0]in changed['message']


def test_no_spoiler_is_a_game_constraint():
    result=step('신조어 문제 내줘. 답은 알려주지 말고')
    assert result['context']['game']=='s' and not result['context']['revealed']
    assert not step('게임은 하고 싶지 않아')['context']['game']


def test_single_syllable_noun():
    original=step('남은 천으로 곰을 만들었어')
    moved=step('점심에는 국수를 먹었어',original['context'])
    assert '천으로' in step('내가 곰을 뭘로 만들었더라?',moved['context'])['message']
