"""320. 일상대화 한 턴. 수업 01/01_basic.py 69~83과 07/01 ollama_openllm.py 16~28.
탭의 제한된 상태만 입력받는다. 회원·여행·추천 도구나 DB에 접근할 수 없다.
"""
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
import http.client
import json
import math
import os
import re
import threading
from pydantic import BaseModel, ConfigDict, Field
from . import _319_pastimes as games
from ._267_companion import edit_draft
from ._278_topic_model import features, topic_hint, normalize

LINE=Annotated[str,Field(max_length=360)]
Game=Literal['','b','s','j']
class Boundary(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)

class State(Boundary):
    notes:list[LINE]=Field(default_factory=list,max_length=32)
    speakers:list[Annotated[str,Field(max_length=24)]]=Field(default_factory=list,max_length=32)
    listen:bool=False
    offered_edit:bool=False
    focus:int=Field(default=0,ge=0,le=32)
    chosen:int=Field(default=-1,ge=-1,le=100000)
    last:LINE=''
    game:Game=''
    paused:Game=''
    pos:list[Annotated[int,Field(ge=-1,le=100000)]]=Field(default_factory=lambda:[-1]*3,min_length=3,max_length=3)
    pick:int=Field(default=-1,ge=-1,le=1)
    mine:int=Field(default=-1,ge=-1,le=1)
    reverse:bool=False
    revealed:bool=False
    turn:int=Field(default=0,ge=0,le=1000000)

class Message(Boundary):
    text:str=Field(min_length=1,max_length=600)
    context:State=Field(default_factory=State)
    lang:Literal['ko','en']='ko'
    local:bool=True

WEIGHTS=Path(__file__).resolve().parents[1]/'data/models/daily/acts.json'
@lru_cache(maxsize=2)
def load(path,stamp):
    # 329의 계수 파일이 누락되거나 불완전하면 318로 돌아간다. 회원 발화는 캐시하지 않는다.
    data=json.loads(path.read_bytes())
    if (not isinstance(data,dict) or data['classes']!=list('bcejlorstx')
            or not isinstance(data['terms'],dict) or not data['terms']
            or not isinstance(data['bias'],list) or len(data['bias'])!=10
            or not all(isinstance(r,list) and len(r)==11 for r in data['terms'].values())):
        raise ValueError('행위 모델 형식 오류')
    return data

def _predict(text,path):
    try:
        data=load(path,path.stat().st_mtime_ns)
        terms=data['terms']
        rows=[terms[w] for w in sorted(set(features(text))) if w in terms]
        length=math.sqrt(sum(w[0]**2 for w in rows))
        if not length:return '',0
        z=[b+sum(r[i+1]*r[0]for r in rows)/length for i,b in enumerate(data['bias'])]
        top=max(z)
        return data['classes'][z.index(top)],1/sum(math.exp(v-top)for v in z)
    except (OSError,ValueError,TypeError,LookupError,ArithmeticError):return '',0

def predict(text):
    mode=os.getenv('PNJ_DAILY_ACTS','on')
    if mode=='off':
        return '',0
    if mode!='legacy':
        label,prob=_predict(text,WEIGHTS.with_name(WEIGHTS.stem+'-03'+WEIGHTS.suffix))
        if label:
            # 두 분류기가 같은 놀이로 판단한 경우에만 이전의 명확한 시작 요청을 보존한다.
            if label in 'bsj' and prob<.37:
                old,confidence=_predict(text,WEIGHTS)
                if label==old and confidence>=.37:
                    return old,confidence
            return label,prob
    return _predict(text,WEIGHTS)

# 권한을 부여하지 않는 대화 행위만 분류기로 보완한다. 삭제·정정·편집·중단에는 명시적 근거가 필요하다.
def _reported_request(x):
    # ‘바꿔 달라는 얘기를 들었어’처럼 전해 들은 발화에 편집 초안을 붙이지 않는다.
    return bool(re.search('달라(고|는)|해주라(고|는)|해달(라|래)|하라(고|는)',x)
                and re.search('들었|들었대|들어서|전해|보냈|말했|얘기했|전화받|부탁받|웃었|물었',x)
                and not re.search('(줘|주세요|할래|해볼래|하고싶어)$',x))


def intent(text,learn=True):
    x=normalize(text)
    if _reported_request(x):return 'o'
    # [PnJ 적용] 대상을 지칭한 요청과 일상에서 겪은 일을 구별한다. 확률만으로 취소·정정·여행 초안은 만들지 않는다.
    if re.search('밸런스.*(운동|잡|균형)|그만[두둘둔뒀둬]|위로가됐|공감이(안|잘안)',x):
        return 'o'
    if (re.search('게임|놀이|농담|퀴즈|유행어|신조어|말장난|개그',x)
            and re.search('먹혔|우승|이겼|졌어|썼어|쓴다|들었어|틀렸어|했었어|만들었|내더라|별로야|좋아했',x)
            and not re.search('해줘|시작|해볼|하자|내줘|더해|그만',x)):
        return 'o'
    if re.search('여기까지(만|하|야|해|이|$)|^(잠깐|좀)?(멈출래|멈춰)(줘|요)?$|이쯤.*관두|화제.*넘어|(?:게임|놀이|농담|퀴즈|개그).*(?:마무리하|관두|안듣|그치자|닫을|종료|하지말|더이상안)',x):
        return 't'
    if (re.search('말|얘|소식|발언|문장|기억|이야기|말한|내용|고백|방금|아까|마지막',x)
            and re.search('거둘|거둬|기억에서빼|못들은걸로|남기지마|철회|취소(로|할|해)|잊어버려줘|지워줘',x)
            and not re.search('않|하지|말아|하지마|했어|했대|했지|했더|했는데|예약|티켓|결제|주문|예매|약속|여행|카페|식당|호텔|숙소|일정|코스|방문|계획|공연',x)):
        return 'x'
    if re.search('(해법|충고|조언|처방|해결책).*(사절|사양|말고|필요없|경청)|말만들어|경청해|고개만끄덕|다독여|속풀이.*받아|듣고만|들어줬으면|마음만나눠',x):
        return 'l'
    if re.search('게임|개그|퀴즈|신조어|농담|놀이',x) and re.search('하고싶지않|하지마|안할|그만하|하지말|안해|말자',x):
        return 't'
    if re.search('말장난|유머|말놀이|언어유희',x) and re.search('해주|하자|터뜨|해봐|들려|하나|내봐',x):
        return 'j'
    if re.search('새말|은어|줄인말|줄여부르',x) and re.search('시험|맞|문제|퀴즈|뜻',x):
        return 's'
    if re.search('(두개|둘|두가지|선택지|두상황).*(중|고르|택하|선택|낫|주면)|게임을(해|하)',x):
        return 'b'
    if re.search('(?:무슨|뭐|어떤|누가|어디).*그랬나|(?:처음|아까|직전|첫|전에|저번|방금|얘기했).*(?:떠올|다시(짚|들려|말|알려|불러)|생각나)',x):
        return 'r'
    if re.search('내(일|소식|얘기|이야기)(은|이|가)?(아냐|아니)|난아니고|주어.*잘못|주인공은.*(였|었)|바로잡을게|잘못말했|^수정할게|(?:가|이)아니(?:고|라).*(얘기|말|맞아)',x):
        return 'c'
    if (re.search('전시관|미술관|찻집|공연장|박물관|동선|산책|경유지|나들이|호텔|식당|숙박지|여행지|[첫둘셋]째날',x)
            and re.search('넣자|지워줘|빼줄|추가(부탁|해)|바꾸고싶|순서.*옮겨',x)
            and not re.search('다녀|했어|하자고|들었|친구가|주문',x)):
        return 'e'
    # 여행 동작과 부정은 잡담 분류기보다 우선한다. 취소도 이곳에서는 실행 권한이 없다.
    if re.search('일정|방문|숙박|숙소|호텔|코스|경유지|관광지|식당|카페|클럽|전시관|박물관|미술관|공원|맛집|체크인|동선|경로|예약',x) and re.search(
            '바꾸|바꿔|추가|빼줘|삭제|교체|변경|수정|제외|취소해|넣어줘|들러줘|빼고|옮겨|건드리|손대지',x):
        if not re.search('했어|했는데|다녀|친구가|해줬|하고나서|되었|한적|있더라',x):return 'e'
    if re.search('없던(일|걸|거)|잊어(줘|요)|^(그말|그거|그건|직전말|내말)?(은|는|을)?(지워줘|취소할게|취소)$',x):return 'x'
    # 과거를 묻는 의문형만 기억 탐색으로 돌린다. 현재의 걱정이나 게임 속 의문문은 구분한다.
    # ‘갔지’처럼 종성 ㅆ으로 끝나는 과거 동작을 묻는 표현은 현재 요청과 구분한다.
    if (re.search('언제|뭐|어디|몇|어떤|누가|누구|무슨|뭘',x)
            and any((ord(w)-ord('가'))%28==20 for w in re.findall('([가-힣])지(?:요)?$',x))):
        return 'r'
    if (re.search(r'뭘|어떻|어떡|무슨|뭐|어디|누구|어느|어땠|누가|언제',x)
            and re.search('더라|였지|었지|았지|했지|하기로|댔지|했는지|랬지|웠지|했었|다고했',x)):return 'r'
    if re.search(r'내가(퀴즈|문제|신조어)?(낼|내볼|내고)|myturn',x):return 'o'
    if re.search(r'기억하지(말|마)|잊어(줘|버려)|^(그건|그말)?취소$|forgetwhat',x):return 'x'
    if re.search(r'게임|개그|퀴즈|신조어|농담',x) and re.search(r'하지마|안할|안해|시작하지|안하고|하고싶지|말자|그만',x):return 't'
    if re.search(r'뭘(하려고|한다|하기로)|뭐(하기로|하려고)|무슨.*(하자|더라)|무엇.*(했지|더라)|무슨얘기나눴|whatwas|whatdiditell',x):return 'r'
    rules=[
        ('r',r'기억(나|해|하|하고)|뭐였|뭐랬|뭐라(고)?했|아까.*(어디|무슨|뭐|누구|뭘|했지|더하자)|누가.*(랬|더라)|무슨.*(였지|했었)|전에.*(더라|했지|어디)|누구였|뭐.*한다했어$|remindme|remember|whatdidisay'),
        ('x',r'(아까|방금|전에|얘기|이야기|내말|발언|기억).*(취소|지워|잊어|철회|없던)|^잊어|forget(it|that)'),
        ('c',r'정정|내가?아니(고|라)|내(얘기|이야기|일|거|게)(가|는|이|은)?아니|^아니.*(친구|동생|동료|선배|형|언니|부모님)(의)?(일|사정|얘기|이야기)|나(말고|아니)|notme|imeant'),
        ('l',r'(조언|해결책|충고|방법|묘수|팁).*(말|싫|됐|필요없|없어도|하지마|주지마)|맞장구만|들어(줘|줄|주)|듣기만|위로(해|가|좀)|공감(만|이|해)|justlisten|noadvice'),
        ('t',r'그만|개그는됐|게임끝|멈춰|중단|끝내|다른(주제|얘기|이야기)|화제.*(돌|전환|바꿔)|새로운얘기|^stop|quit|changetopic'),
        ('s',r'신조어|줄임말|유행어|요즘말|slang'),
        ('j',r'아재|개그|넌센스|말장난|농담|웃겨|joke|punplease'),
        ('b',r'밸런스|밸겜|양자택일|놀이(로|하나|해|한판|하자|할)|둘중(하나|고르)|게임(해|하|할|한|좀|시작)|^게임$|wouldyourather|balancegame'),
        ('e',r'(숙박|호텔|일정|카페|숙소|코스|식당|방문지|클럽|관광|여행).*(바꿔|바꾸|추가|빼|교체|변경|삭제|수정|넣어|제외)')]
    if re.search('게임.*(졌|이겼|만들|즐겼)|개그맨|농담이야|농담아니|장난이야|여행.*(안바|취소하지)',x):return 'o'
    for k,pat in rules:
        if re.search(pat,x):return k
    if edit_draft(text):return 'e'
    if learn:
        k,p=predict(text)
        if k and not re.search('싫|말자|않|그만|하지마|없어|안해|거부|사절',x):
            # 정정 표지가 없는 화자 추정과 일반 진술에서의 자동 게임 시작을 억제한다.
            if k=='c' and p>=.38 and re.search('아냐|아니|[라다]는뜻|주어|정정|잘못말|바로잡',x):
                return k
            if k=='t' and p>=.43 and re.search('게임|놀이|관두|이쯤|멈추|끝내|종료',x):
                return k
            if k=='r' and p>=.32 and re.search('아까|기억|처음|얘기했|말했|뭘|뭐|고민|저번|더라|그랬',x):
                return k
            if k=='l' and p>=.28 and re.search('경청|듣|조언|위로|들어|고개|공감|속풀이',x):
                return k
            if k in 'bsj' and p>=.26 and re.search('문제|하자|할까|맞혀|퀴즈|택하|들려|해줘|선택|놀이',x):
                return k
            if k in 'rblsj' and p>=(.64 if k=='r' else .37):
                return k
    return 'o'

# 고정된 루프백의 로컬 모델만 사용한다. 과부하 시 대기열을 쌓지 않고 경청 답변으로 돌아간다.
gate=threading.BoundedSemaphore(1)
def grounded_turn(reply, text, s, en):
    """새 사실이 섞이기 쉬운 뒷문장은 사용자가 준 장면과 다시 연결될 때만 남긴다."""
    if not reply or len(reply)>290:
        return ''
    if re.search(r'주소|가격은|원입니다|https?://|[0-9]{3,}|<|만나러|멋대로|메일로|예약했|수정했|저장했|삭제했|I booked|I changed',reply,re.I):
        return ''
    # 도구가 없는 대화가 실제 동작을 약속하거나 완료했다고 응답하지 못하게 한다.
    if re.search(r'(취소|삭제|수정|확정|교체|변경|예약|저장|접수|처리|완료|제외|추가)(해|하|했|됐|되|할|중|드|해드|해줄)|빼드|빼줄|빼겠|바꿔드|바꿔줄|\b(cancel(?:led|ed)?|saved|deleted|removed|replaced|updated|booked|will (?:change|save|book|delete|replace|update|add|remove))\b',re.sub(' +',' ',reply.lower())if en else normalize(reply)):
        return ''
    if en:
        # 새로운 전제나 약속을 질문에 넣지 않도록 감탄·공감 뒤의 추측을 덜어낸다.
        first=re.split(r'(?<=[.!?])\s+',reply.strip())[0]
        return first if not re.search(r'we can meet|let.s meet|I.ve been|I went|I have experienced',first,re.I) else ''
    sentences=re.split(r'(?<=[.!?])\s+|\n+',reply.strip())
    source=normalize(text)
    def anchored(line):
        return any(w[i:i+2] in source for w in re.findall('[가-힣]{2,}',line)
                   for i in range(len(w)-1) if w[i:i+2] not in {'했어','나요','정말','네요','해요','어요','같아','는데','아요','그런','오늘'})
    first=sentences[0]
    if re.search('몸이|다리가|마음이아프|걱정되시네요|가장|최고의|분명|틀림없|반드시|죄송하지만|아직 나오지|밖에서|제가 대신|잘못 찾|해야 할|셔야|상태예요',first):
        return ''
    if not re.search('조언|방법|어떻게|알려|너는|궁금|너라면|무슨|할까|뭐|어떤',text):
        if re.search('해야 해요|해야 합니다|보시는 건|해 보세요|해보세요|권해|해야겠|해 드릴',reply):return ''
        if not anchored(first) and len(source)>4 and len(first)>14:
            return ''
        if len(sentences)==1 or s.listen or '?' in first or len(first)>46:
            return first
        tail=sentences[1]
        if not anchored(tail) or len(tail)>42 or re.search('계획|일정|같이|특별|다음|찾으신|혹시|확실|여행',tail):
            return first
    return ' '.join(sentences[:2])



def _window():
    # 회원 DB 대신 현재 탭이 보내는 유효한 사건 수다. 게임·제어 메시지는 별도로 처리한다.
    return 8 if os.getenv('PNJ_DAILY_WINDOW')=='8' else 32


def _limit():
    # 학습 표본의 길이와 독립적인 Ollama 입력+출력 한도. 로컬에서 검증한 범위만 허용한다.
    # 338의 고정 발화 포장 시험에서 32턴 초반의 단서까지 보존한 예산이다. 잘못된 설정은 구 한도로 복귀한다.
    value=os.getenv('PNJ_DAILY_CONTEXT','4096')
    return int(value) if value in ('1536','2048','4096') else 1536


def _background(notes,limit,text,previous):
    # 지시문과 출력 여유를 두고 한 발화 단위로 담는다. 글자 수는 토큰 수와 다르다.
    # UTF-8 바이트 상한은 문맥 예산이 적을 때 과거 발화만 보수적으로 덜어내기 위한 것이다.
    remaining=limit-490-len((text+previous).encode('utf8'))
    history=[]
    for row in reversed(notes):
        size=len(row.encode('utf8'))+1
        if remaining<size:
            break
        remaining-=size
        history.append(row)
    return '\n'.join(reversed(history))


def _topic_words(text):
    # 회상 질문의 의문사와 조사, 시제 어미를 빼고 사건·인물 단서를 남긴다.
    ignore={'아까','무슨','전에','기억','다시','내용','이야기','the','what','말한','얘기','무엇','어떤','어느',
            '누가','누구','내가','했지','했더라','기억나','기억해','말했지','그때','어디','지금','게임','그만','그만하고','뭐였지'}
    words=set()
    for w in re.findall(r'[\w]+',text.lower()):
        if w in ignore:
            continue
        # 한 글자 명사의 경우 조사까지 함께 맞아야 한다. 짧은 대명사는 단서가 아니다.
        if re.fullmatch(r'[^나너그내저뭐거것누뭘이때][을를]',w):
            words.add(w)
        w=re.sub(r'(에서|에게|한테|얘기|이야기|으로|랑|하고|라고|다가|했을|했다던|였던|이었지|였지|다고|었던|웠던|[은는이가의을를도에])$','',w)
        if len(w)>=3 and w.endswith(('하','해')):
            w=w[:-1]
        if len(w)>=2 and w not in ignore:
            words.add(w)
    return words


# 첫 실행에는 가중치를 읽는 데 일반 답변보다 오래 걸린다. 입력을 보관하지 않는 준비 작업은
# 한 번만 계속하고 사용자는 바로 경량 답변을 받는다. 다음 요청은 준비된 엔진만 이용한다.
_warming=threading.Lock()
def _load_local():
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=75)
    try:
        payload=dict(model='qwen3.5:4b',messages=[],stream=False,keep_alive='4m',options=dict(num_ctx=_limit()))
        conn.request('POST','/api/chat',json.dumps(payload),{'Content-Type':'application/json'})
        conn.getresponse().read(10000)
    except (OSError,http.client.HTTPException):
        pass
    finally:
        conn.close()
        _warming.release()


def _resident(conn):
    if _warming.locked():return False
    conn.request('GET','/api/ps')
    models=json.loads(conn.getresponse().read(65536))['models']
    if any(m.get('name')=='qwen3.5:4b' and m.get('digest','').startswith('d8b0f5e9760c') for m in models):
        return True
    if _warming.acquire(blocking=False):
        try:
            threading.Thread(target=_load_local,daemon=True).start()
        except RuntimeError:
            _warming.release()
    return False


def dialogue_payload(text,s,en):
    """규칙이 생성에 넘긴 발화만 받는다. 같은 탭의 허용된 배경을 문맥 한도 안에 넣는다."""
    pairs=list(zip(s.speakers[s.focus:],s.notes[s.focus:]))
    if pairs and pairs[-1][1]==text:
        pairs.pop()
    memory=[f'{who or "user"}: {msg}' for who,msg in pairs]
    conversation='\n'.join(memory)
    if re.search(r'@|https?://|\d{4}|주소|비밀|전화|연락처|계좌|비번|이메일|주민|실명|password|token|api.key',conversation+text+s.last,re.I):return None
    if re.search(r'(?i)연락|인증|[0-9][\s.\-0-9]{5,}|상세주소|[0-9]동|[0-9]호|주민등록|비밀번호|내이름|제이름|메일주소|전화번호|가입정보|개인정보',normalize(text+conversation+s.last)):return None
    conversation=_background(memory,_limit(),text,s.last[:130])
    prompt=('Use warm English.' if en else '친근한 한국어 해요체로만 대화해요.')+(
        ' Talk casually in 1 or 2 short sentences about the last specific detail. No role labels. '
        'Do not assume a feeling, invent a past experience or plans together, offer to meet, guess facts or edit a trip. '
        'No advice unless asked. Avoid generic questions and repeating the previous reply.')
    if not en:
        prompt=('여행 친구의 일상대화예요. 최신 발화에 나온 장면 한 가지를 짚어 자연스러운 존댓말 해요체로만 답하세요. '
                '평소 한 문장, 꼭 필요할 때만 두 문장. 사용자의 말을 그대로 되풀이하지 마세요. '
                '다른 사람의 소식은 사용자 본인의 경험과 구분하세요. 오직 방금 나온 말에 근거해 대답하세요. '
                '새로운 사실이나 계획을 덧붙이지 마세요. 낯선 말은 모른다고 말하세요. '
                '앞의 이야기와 연결되더라도 새로운 장면을 짐작하거나 매번 질문하지 마세요. 조언은 부탁받은 경우에만 한 가지 제안해요.')
    if s.listen:prompt+=' Only acknowledge, no advice or questions.'
    if not en and s.speakers and s.speakers[-1] in ('친구','동생','형','언니','오빠','누나','동료','선배','후배','사촌','부모님','아빠','엄마','다른 분'):
        prompt+=' 이 이야기의 당사자는 질문자가 아니라 '+s.speakers[-1]+'입니다.'
    messages=[dict(role='system',content=prompt)]
    if conversation:
        messages.append(dict(role='user',content=('Background: ' if en else '앞서 한 이야기 — ')+conversation))
        if s.last:messages.append(dict(role='assistant',content=s.last[:130]))
    messages.append(dict(role='user',content=text))
    return json.dumps(dict(model='qwen3.5:4b',messages=messages,think=False,stream=False,keep_alive='4m',options=dict(num_ctx=_limit(),num_predict=96,temperature=.35,seed=320))),conversation


def screen_dialogue(reply,text,s,en,conversation):
    """로컬 모델과 격리 검증 어댑터의 답변에 같은 근거·말투·권한 경계를 적용한다."""
    reply=grounded_turn(reply,text,s,en)
    if not reply or len(reply)>290 or reply==s.last or re.search(r'http|<|우리(가|는)? (함께|같이)|약속|만나러|도와드릴게|예약했|수정했|저장했|저도 (어제|예전에)|전화번호|user:|assistant:|일정을|[一-鿿]',reply,re.I):return '',False
    if not en:
        if re.search(r'같이 .{0,16}(갈|볼|먹|가|만|하)|함께.{0,12}(까요|해요|약속)|만나|인공지능|AI 모델|비극|불행|끔찍|아주 슬|너무 깊게|다행이네요|^아니요|[가-힣](구나|했어|할까|가자|아니야|어때|했니|있나|니|거야|네|할게|해라|였지|맞아)[?!.]',reply):return '',False
        # 언급하지 않은 시간·상태·외부 사실을 모델이 붙인 경우 짧은 공감으로 대체한다.
        facts=('오전','오후','공휴일','오늘밤','방금전','다음달','바쁘','분명히','틀림없이','날씨','맑','기온','다쳤','아팠','아침','저녁','새벽','동생','가족','직장','병원','부모','이름','연락','진단','계획대로','남편','아내','아들','딸','추워','덥','다음 주','어제','내일','주말','연인','주소')
        if any(w in reply and w not in text+conversation for w in facts):return '',False
        if re.search('조언|어떻게|도움|방법|추천|알려|어떡',text) is None and re.search('시는 게|하세요|해보|해 보|하면 좋|보세요|좋겠|해 드릴|해드릴|도와드|어떨까요|주세요',reply):return '',False
        if re.search('님도|님이|친구님|언니님|누나님|동생님|사용자|보고 싶었|찾아볼게|확인해 보겠|제가 잘못|\\d{3}',reply):return '',False
        # 해요체와 길이를 벗어나거나 문장이 잘렸을 때에는 그대로 내보내지 않는다.
        if any(not re.search(r'(요|죠|네요|군요|나요|까요|게요|예요|에요|해요|니다|데요|래요|세요|어요|아요|해봐요)[…~ ]*$',stmt.strip()) for stmt in re.split(r'[!?。.\n]+',reply) if len(stmt.strip())>5):return '',False
        if re.search('기분|긴장|안타깝|외롭|슬프|그립|우울|쓸쓸|신나|행복',reply) and not re.search('기분|긴장|안타깝|외롭|슬프|그립|우울|쓸쓸|신나|행복',text):return '',False
    if re.search('제가 직접|저도 (?:그런|한번|같은)|보러 (갈|가)|약속|직접 만나|기억나죠|너는|너도|네가|했잖|했으니|한 적 있어|I once|I met',reply,re.I):return '',False
    if not en and (not re.search('[가-힣]',reply) or re.search(r'([해했]어|해라|하자|볼까|군요요|할게|같아|거야)[.!? ]*$',reply)):return '',False
    return reply,False


def generated(text,s,en):
    if os.getenv('PNJ_DAILY_MODEL','on')=='off':return '',False
    prepared=dialogue_payload(text,s,en)
    if not prepared:return '',False
    body,conversation=prepared
    if _warming.locked() or not gate.acquire(blocking=False):return '',True
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=4)
    try:
        # Ollama의 클라우드 모델 태그나 임의 호스트를 허용하지 않는다.
        conn.request('GET','/api/tags')
        resp=conn.getresponse()
        if not any(x.get('name')=='qwen3.5:4b' and x.get('digest','').startswith('d8b0f5e9760c') for x in json.loads(resp.read(65536))['models']):return '',True
        if not _resident(conn):return '',True
        conn.request('POST','/api/chat',body,{'Content-Type':'application/json'})
        resp=conn.getresponse();reply=json.loads(resp.read(10000))['message']['content'].strip()
        return screen_dialogue(reply,text,s,en,conversation)
    except (OSError,ValueError,LookupError,TypeError,http.client.HTTPException):return '',True
    finally:
        conn.close();gate.release()

def respond(data:Message):
    text=data.text.strip()
    en=data.lang=='en'
    s=data.context.model_copy(deep=True)
    s.turn+=1
    if len(s.notes)!=len(s.speakers):s.notes=[];s.speakers=[]
    window=_window()
    if len(s.notes)>window:
        s.focus=max(0,s.focus-len(s.notes)+window)
        s.notes=s.notes[-window:]
        s.speakers=s.speakers[-window:]
    s.focus=min(s.focus,len(s.notes))
    def tr(a,b):return b if en else a
    x=normalize(text)
    has=lambda pattern:re.search(pattern,x)
    result=intent(text)
    last_offer=s.offered_edit
    s.offered_edit=False
    def say(msg,choices=(),face='listening',draft='',engine='rules',retry=False):
        s.last=msg[:350]
        return dict(message=msg,choices=choices,expression=face,draft=draft,context=s.model_dump(),engine=engine,retry=retry)
    def note(msg,who=''):
        if len(s.notes)>=window:s.focus=max(0,s.focus-1)
        s.notes=(s.notes+[msg[:350]])[-window:]
        s.speakers=(s.speakers+[who])[-window:]
    def pause():
        if s.game:s.paused=s.game
        s.game='';s.reverse=False
    def recall():
        if not s.notes:return say(tr('아직 이어서 꺼낼 이야기가 없어요. 모르는 부분은 짐작하지 않을게요.','I have no details to go on yet.'))
        # 화제어가 겹치는 사건을 먼저 찾고, 질문의 초점에 따라 감정·계획·화자를 좁힌다.
        topics=_topic_words(text)
        # 한국어 활용형이 달라도 어간이 겹치는 정서 단서만 보조 점수에 쓴다.
        emotion=['기쁘|기뻐|기뻤','즐거|즐겁','슬프|슬펐','속상|서운','뿌듯','짜증','아쉬|아쉽','화가[나났]','신났|신나']
        affect=[w for w in emotion if has(w)]
        def score(i):
            msg=s.notes[i]
            # 짧은 구체어와 용언의 어간도 본다. ‘무슨/언제’ 자체에는 가점을 주지 않는다.
            match=sum(9 for w in topics if w in msg.lower())
            # 사건을 다시 꺼내자는 말 자체와 사건의 내용을 구별한다.
            if re.search(r'(얘기|이야기)(나|를)?\s*(하자|해볼까|할까|로 돌아)',msg):match-=8
            if match>0 and has('첫|처음') and re.search('첫|처음',msg):match+=4
            # 직후 문장이 역할을 구체화했다면, 주제만 등장한 첫 문장보다 우선한다.
            if has('맡은|담당') and re.search('맡은|담당',msg) and i>0 and i!=s.focus and any(w in s.notes[i-1] for w in topics):
                match+=13
            if has('누구랑|누구와|누구하고') and re.search(r'[가-힣]+(?:랑|와|하고)\s*(?:같이|함께|갔|다녀|만났)',msg):
                if not topics or any(w in prev for prev in s.notes[max(0,i-3,s.focus if i>=s.focus else 0):i+1] for w in topics):
                    match+=14
            # ㄹ 탈락으로 달라지는 과거 표현도 같은 사건 단서로 본다. 근거 없는 기억 허용선은 유지한다.
            if any(has(pattern) and re.search(pattern,normalize(msg))
                   for pattern in ('만들|만든','기르|길렀|기른','그리던|그린|그렸')):
                match+=6
            if has('두가지|두종류|둘다|두개|두명') and re.search(
                    r'[가-힣](?:이랑|랑|하고|와|과) [가-힣]|[가-힣], [가-힣]',msg):
                match+=4
            if any(re.search(w,normalize(msg)) for w in affect):
                match+=10
            for w in re.findall(r'[가-힣]{2,}',text):
                stem=re.sub(r'(?:이라고|라고|다고|다던|했던|했지|하던|이었지|였지|었지|았지|는지|던|았|었|이|을|를|은|는)$','',w)
                if stem and len(stem)<len(w) and stem not in ('그','내','이','하','나','말','얘기','뭐','거','어떤','무엇') and stem in msg:
                    match+=4 if len(stem)>1 else 2
            if has('누가|누구|어디|뭐|무슨|어떤|얼마|언제|뭘|어땠|기억'):
                if re.search('아쉬|신경|속상|고민|잘못|걱정|문제|이상해|기대|무서|걸려',msg):match+=1
                if re.search('말해|말고|들어줘|해결책|맞장구|아무것도|요청|그대로|건드리|손대지',msg):match-=4
                if has('요일|며칠|시간|언제') and re.search(r'요일|내일|어제|모레|다음 주|\d+시',msg):match+=5
                if has('어떤|무슨') and re.search('싶|기대|좋아',msg):match+=2
                if has('무슨|어떤|뭐') and re.search('실수|잘못',msg) and i+1<len(s.notes) and not re.search('실수|잘못',s.notes[i+1]):
                    match-=2
                if i and has('실수|잘못') and re.search('실수|잘못',s.notes[i-1]):match+=9
            if has('누구|누가|whose|who') and s.speakers[i]:
                match+=10
                if i==0 or s.speakers[i-1]!=s.speakers[i]:match+=3
            if has('무슨|어떤|주제|얘기|이야기|돌아') and i==s.focus:match+=2
            if has('신경|걱정|고민|아쉬') and re.search('실수|이상해서|망쳤|아쉬',msg):match+=2
            if has('마음|속상|신경|아쉬|걱정|걸렸|불편|문제|고민|worri|bother') and re.search('속상|마음|걸|신경|아쉽|아쉬|걱정|불편|실수|긴장|불안|답답|worr|bother',msg):match+=12
            if has('다음|하려|기로|약속|계획|plan') and re.search('다음|려고|예정|할래|하기로|계획|plan',msg):match+=6
            return match,i
        i=max(range(len(s.notes)),key=score)
        # 장소를 다녀온 사실만으로 그 장소의 고유 명칭이나 세부 수치를 알 수 없다.
        if has('이름|상호|명칭|정확한주소|몇번지|howmuch|whatname') and not re.search(
                r'이름|명칭|상호|라고\s*하|이라는|정확한 주소|번지|named|called|price',s.notes[i],re.I):
            return say(tr('그 세부 정보까지는 확인할 수 없어요. 짐작해서 답하지 않을게요.',
                          'I don’t have that detail, so I won’t guess.'))
        if (has('무슨요일|몇요일|며칠|몇시|몇분|몇살|얼마였|몇년') and not re.search(
                r'요일|시[에쯤 ]|시$|분[에쯤 ]|\d|살|세였|원[에이]|년[에이]',s.notes[i])):
            return say(tr('그 이야기에서 정확한 값까지는 확인할 수 없어요.', 'You didn’t mention an exact value.'))
        if score(i)[0]<3 and has('누구|어디|몇시|이름|답이뭐|내용이뭐|뭐였|어디서|더라|었지|였지') and not has('방금|직전'):
            return say(tr('그 부분은 확실하지 않아요. 어느 이야기인지 단서를 조금 더 주실래요?', 'I’m unsure about that detail. Can you give me a clue?'))
        who=s.speakers[i]
        phrase=s.notes[i][:108].rstrip(' .!?~')
        # 주제를 바꾼 뒤 구체어 대신 상위 개념을 물으면 한 문장으로 단정하지 않는다.
        # 같은 화자가 직전에 남긴 단서와 이어진 설명만 인용한다. 취소된 문장은 notes에 없다.
        if not who and has('무슨|어떤') and i < s.focus and len(s.notes)>1:
            near=i+1 if i+1<s.focus else i-1
            if near>=0 and not s.speakers[near] and len(s.notes[i])+len(s.notes[near])<145:
                quotes='” / “'.join(s.notes[min(i,near):max(i,near)+1])
                return say(tr(f'아까 “{quotes}”라고 하셨어요. 이 대목을 말씀하신 걸까요?',f'You said “{quotes}”. Is that the part you meant?'))
        if who:
            return say(tr(f'{who} 얘기였어요. “{phrase}”라고 하셨죠.',f'You mentioned your {who} — “{phrase}”.'),face='empathyA')
        if has('돌아|더하|얘기하|이어서|계속|backto'):
            s.focus=i
            return say(tr(f'“{phrase}”라고 하셨죠. 그 이야기부터 이어 가요.',f'You said “{phrase}”. Let’s pick it up there.'))
        return say(tr(f'“{phrase}”라고 하셨어요. 그 부분 기억하고 있어요.',f'You said “{phrase}”.'),face='empathyA')
    if result=='x':
        pause()
        # 초안은 이야기 목록에 넣지 않는다. 제안만 취소했을 때 바로 전 일상을 지우면 안 된다.
        if last_offer and not has('전부|모두|다잊|다지워|everything') and has('요청|편집|수정|제안|그거|그건|방금|^취소|forgetit'):
            return say(tr('그 요청은 넘기지 않을게요. 여기서 바뀐 일정은 없어요.', 'I won’t pass that on. Your trip hasn’t changed.'))
        if has('전부|모두|다잊|다지워|everything'):s=State()
        elif s.notes:
            s.notes.pop()
            s.speakers.pop()
            s.focus=min(s.focus,len(s.notes))
        return say(tr('그 이야기는 이제 꺼내지 않을게요.','I’ll leave that out from now on.'))
    if result=='r' or has('그만.*(어디|누구|뭐|기억|무슨)'):
        pause();return recall()
    # ‘내 얘기가 아니야’와 인물·사물의 값 자체를 고쳐 말하는 경우를 분리한다.
    fix=re.search(r'([가-힣A-Za-z]+)\s*(?:게|거|것)(?:이|은|가)?\s*아니(?:고|라)\s*([가-힣A-Za-z]+)',text) or re.search(r'([\w]+?)(?:이|가|은|는)?\s*아니(?:고|라)\s+([가-힣A-Za-z]+)',text)
    if fix and s.notes and fix[1] not in ('내','나','내가','얘기','이야기','게','일','거'):
        old=fix[1]
        new=re.sub(r'(이었어|였어|이야|야|이요|예요|가|는|이|은)$','',fix[2]) or fix[2]
        if has('정정|바꿔말'):new=re.sub(r'(?<=[가-힣])(?:으로|로)$','',new) or new
        # 같은 색의 명사형과 관형형을 최근 발화 안에서 대조한다. 임의 부분 문자열로 확장하지 않는다.
        forms={'빨간색':'빨간','파란색':'파란','노란색':'노란','하얀색':'하얀','검은색':'검은'}
        if old in forms and new.endswith('색') and s.notes and old not in s.notes[-1]:
            if re.search(r'(?<!\w)'+forms[old]+r'\s',s.notes[-1]):old=forms[old]
        if new.endswith(('이랑','랑','하고')) and re.search(r'같이|갔|만났|함께|다녀',text):
            new=re.sub(r'(?:이랑|랑|하고)$','',new) or new
        changed=False
        for idx in range(len(s.notes)-1,s.focus-1,-1):
            if old in s.notes[idx] or s.speakers[idx]==old:
                def adjust(m):
                    # 교체된 낱말의 받침에 맞게 조사만 바꾼다.
                    word=m.group(2)
                    if not word or not ('가'<=new[-1]<='힣'):return new+word
                    endings=(('이랑','랑'),('이야','야'),('이에요','예요'),('이었','였'),('을','를'),('이','가'),('은','는'))
                    pair=next((p for p in endings if word in p),None)
                    return new+(pair[0 if (ord(new[-1])-44032)%28 else 1] if pair else word)
                # 이어지는 간접화법은 명시한 화자까지 함께 고친다. 앞선 별개 사건이나 다른 화자는 건드리지 않는다.
                if s.speakers[idx]==old and len(new)<=24:
                    first=idx
                    while (first>s.focus and old not in s.notes[first] and s.speakers[first-1]==old
                           and re.search('대$|대요$|다더라|다고해|그친구|그사람',normalize(s.notes[first]))):
                        first-=1
                    for j in range(first,idx+1):s.speakers[j]=new
                    idx=first
                s.notes[idx]=re.sub('('+re.escape(old)+')(이랑|랑|이야|이에요|예요|이었|였|[야을를이가은는]?)',adjust,s.notes[idx],count=1)[:350]
                changed=True
                break
        if changed:
            pause()
            return say(tr(f'아, {new} 쪽이었군요. 그렇게 고쳐서 기억할게요.',f'Thanks, I’ll remember {new} instead.'))
    if result=='c':
        pause()
        person=re.search('친구|동생|형|언니|오빠|누나|동료|직장상사|선배|후배|사촌|팀원|부모님|아빠|엄마|조카|이모|삼촌|지인|팀장|짝꿍|룸메|가족|friend|brother|sister|colleague',x)
        # 인물 이외의 값이 불명확한 정정이면 이전 사람에게 새 사건을 덮어씌우지 않는다.
        if not person and not has('내가아니|내일이아|내얘기|내이야기|나말고|notme|아니라다른분'):
            return say(tr('어느 부분을 어떻게 고치면 될까요?', 'What should I correct?'),face='asking')
        who=person[0] if person else tr('다른 분','someone else')
        if s.notes:
            s.speakers[-1]=who
            s.notes[-1]=re.sub(r'^(?:친구|동생|형|언니|누나|룸메|내|나|저|오빠|사촌|동료)(?:이|가|는|의)\s*','',s.notes[-1])or text
        else:note(text,who)
        return say(tr(f'아, {who} 얘기였군요. 그분의 일로 기억할게요.',f'Thanks for clarifying. That happened to {who}.'),face='empathyA')
    if (result=='l' and not has('게임|개그|퀴즈|농담')) or has('듣기만|그냥들어|말고들어'):
        pause();s.listen=True
        return say(tr('네, 제가 먼저 방법을 이야기하지 않을게요. 편하게 말해 주세요.' if '방법' not in s.last else '듣고 있어요. 생각나는 대로 더 이야기해도 좋아요.',"I'll listen without offering fixes."),face='empathyA')
    if has('조언.*(됐|말고|필요없)'):s.listen=True
    if result=='l' and has('게임|놀이|퀴즈|개그|농담'):result='s' if has('신조어') else 'j' if has('개그|농담') else 'b'
    if has('조언해|어떻게하면|방법알려|giveadvice'):s.listen=False
    if has('그냥(얘기|이야기|대화)만|아무것도하지마|그냥수다|^justtalk'):
        pause();return say(tr('네, 여기서 이야기만 나눠요.','Sure, let’s just chat.'))
    if not _reported_request(x) and (result=='e' or edit_draft(text) or has('^(change|remove|delete|add|replace).*(hotel|trip|club|stop|lunch|museum|dinner)')):
        pause()
        if not has('안바|말아|말고|건드리지|않|지마|취소(할게|하지)|싫|하지|dont|never|notchange|바꾸지|손대지|그대로'):
            s.offered_edit=True
            return say(tr('여기서는 일정이 바뀌지 않아요. 이 문장을 여행중 수정에 옮겨 볼까요?', 'Your trip is unchanged. Copy this into Edit trip?'),draft=edit_draft(text)or text,face='asking')
        return say(tr('여행 일정은 그대로예요. 여기서는 그냥 이야기만 나눠요.','Your trip stays as it is. We can just chat.'))
    stop=has('여기까지(?!듣|들|읽|보|오|왔)|이쯤에서|그만(?![두둘둔뒀둬])|멈춰|중단|끝내|게임끝|quit|^stop|그치고|퀴즈끝|놀이는됐|개그는됐') or (s.game and has('게임은됐|놀이는됐|마칠|마치자|마무리하|끝낼|끝이야'))
    if result=='t' or stop:
        pause()
        if has('아까|이어서얘기|하던얘기|돌아가|backto|누구|뭐가|무슨|뭘|어떻')and s.notes:return recall()
        s.focus=len(s.notes)
        s.listen=False
        tail=re.split(r'그만하고|중단하고|끝내고|그치고|그만두고|stop and |,|[.!]',text.strip(' .!?'),flags=re.I)[-1].strip()
        if tail and tail!=text.strip(' .!?') and len(tail)>3 and not re.search('다른|주제|그만',tail):
            return respond(Message(text=tail,context=s,lang=data.lang,local=data.local))
        return say(tr('좋아요. 다른 이야기로 넘어가요.','Sure, we can switch topics.'))
    modes='bsj'
    pools=[games.EN_BALANCE,games.EN_SLANG,games.EN_JOKES]if en else [games.BALANCE,games.SLANG,games.JOKES]
    def current(k,offset=0):
        i=modes.index(k)
        return pools[i][(s.pos[i]+offset)%len(pools[i])].split('|')
    def ask(k,prefix='',advance=True):
        s.game=k;s.paused='';s.reverse=False;s.revealed=False
        i=modes.index(k)
        if advance or s.pos[i]<0:s.pos[i]=(s.pos[i]+1)%len(pools[i])
        row=current(k)
        if k=='b':
            s.mine=-1
            return say(prefix+tr('어느 쪽이 더 끌려요?','Which would you choose?'),row,'bright')
        if k=='s':return say(prefix+tr(f'‘{row[0]}’의 뜻을 맞혀 볼래요?',f'What does {row[0]} mean?'),tr(['힌트','정답 보기','내가 낼게'],['Hint','Reveal','My turn']),'asking')
        quiz=has('맞|퀴즈|문제|quiz|guess')
        s.revealed=not quiz
        return say(prefix+row[0]+('' if quiz else ' '+row[1]),tr(['정답 보기']if quiz else['하나 더','왜?'],['Reveal']if quiz else['Another','Why?']),'bright')
    # [PnJ 적용] 새로 지목한 놀이가 우선이다. '재개'는 요청형일 때만 인식해 다른 단어 속 음절과 구분한다.
    previous=s.game or s.paused
    switching=result in modes and result!=previous and has('아재|개그|농담|말장난|넌센스|신조어|유행어|줄임말|밸런스|양자택일|joke|slang|balancegame')
    if s.paused and not switching and has('계속하|이어서|다시하|재개(?:$|해|하|할|시켜|부탁|좀)|resume'):
        return ask(s.paused,advance=False)
    if previous and not switching and has('다시시작|처음부터|restart'):
        s.pick=-1;s.chosen=-1
        return ask(s.game or s.paused)
    if has('내가(퀴즈|문제|신조어)?(낼|내볼|내고|출제)|myturn'):
        s.game='s';s.reverse=True
        return say(tr('좋아요, 제가 맞혀 볼게요. 어떤 말인가요?','Your turn! Give me a slang term.'),face='asking')
    if s.reverse and has('다음문제|^next$|(니가|네가|너가|너는)(문제)?(내|낼|출제)'):return ask('s')
    if (s.reverse or has('무슨뜻|뜻이뭐|뭐게|뭔지알아|뜻알|meaningof|whatdoes')) and result not in ('b','j'):
        for raw in sorted(pools[1],key=len,reverse=True):
            word,ans,_,example=raw.split('|')
            if normalize(word)in x:
                return say(tr(f'‘{word}’의 뜻은 “{ans.split("/")[0]}”입니다. 예를 들어 “{example}”처럼 써요.',f'{word} means {ans.split("/")[0]}. “{example}”'))
        return say(tr('제가 아는 표현인지 확실하지 않아요. 어떤 문장에서 썼나요?','I’m not sure. How was it used?'),tr(['다음 문제','그만'],['Next','Stop']),'asking')
    if result in ('s','j') and has('(정답|답)(은|을)?(바로)?(말하지|알려주지|말고|보여주지)') and has('문제|퀴즈|내줘|내줄|내봐'):
        return ask(result)
    if result in ('b','s','j')and not (s.game and has('왜|이유|정답|답이|어째서|다음|하나더|스타일|먼저|그쪽|이해가')) and not has('싫|말고|안할|하지마|원하지|하고싶지|거절|사양|노잼|재미없|안웃|정답|몰라|다른스타일'):
        return ask(result)
    if s.game:
        k=s.game;row=current(k)
        if has('다음|하나(만)?더|한(개|번|문제)더|또해|문제.*새로|새(로운)?문제|다시내|다른문제|둘다.*(아니|싫|별로)|취향이아니|둘다싫|둘다별|둘다아니|어느쪽도|다별로|neither|another|^next|건너뛰'):
            return ask(k,tr('그럼 이번엔요? ','How about this one? ')if k=='b' else '')
        if has('재미없|안웃|노잼|다른스타일|다른식|notfunny|differentstyle'):
            if k=='j':
                text2=current(k,1)
                s.pos[2]=(s.pos[2]+1)%len(pools[2]);s.revealed=False
                return say(tr('이번엔 맞혀 보실래요? ','Try guessing this one. ')+text2[0],tr(['정답 보기','그만'],['Reveal','Stop']))
            return say(tr('다른 놀이로 바꿀까요?','Try a different game?'),tr(['아재개그','신조어','그만'],['Dad joke','Slang','Stop']))
        if k=='b':
            if has('너가|네가|너부터|너는|너라면|너먼저|네선택|너의|먼저골|넌(뭘|뭐|어느|어떤)|youfirst|yourpick|whataboutyou'):
                # 한 문장에 본인 선택과 상대에게 하는 질문이 함께 올 수 있다.
                if has('^난|^저는|^나는'):
                    if has('첫번째|첫째|전자|^난첫|왼쪽'):s.pick=0
                    elif has('두번째|둘째|후자|오른쪽'):s.pick=1
                    if s.pick>=0:s.chosen=s.pos[0]
                s.mine=s.pos[0]%2
                return say(tr(f'저는 {row[s.mine]} 쪽이요! 취향이 통할까요?',f'I pick {row[s.mine]}. How about you?'),row,'bright')
            if has('왜|이유|어째서|why'):
                if s.mine<0 and s.pick>=0:
                    return say(tr('지난 선택이 마음에 든 이유는 직접 듣고 싶어요.','I’d rather hear your reason than assume.'),row)
                s.mine=max(0,s.mine)
                return say(tr(f'{row[s.mine]} 쪽이 상상했을 때 더 설레거든요.',f'{row[s.mine]} sounds more exciting to imagine.'),row)
            if has('바꿀|바꿔|번복|뒤집|다시고|changemypick|switch') and s.pick>=0:
                s.pick=1-s.pick
                name=pools[0][s.chosen%len(pools[0])].split('|')[s.pick]
                return say(tr(f'앞선 선택을 “{name}” 쪽으로 바꿨어요.',f'Previous pick changed to {name}.'),row)
            pick=next((i for i,t in enumerate(row)if normalize(t)in x),None)
            if pick is None:
                if has('^1|첫|앞에|전자|first|왼쪽'):pick=0
                elif has('^2|두번|둘째|후자|뒤에|second|오른쪽'):pick=1
                else:
                    matches=[i for i,t in enumerate(row) if any(normalize(word)[:2]in x for word in t.split()if len(word)>=2)]
                    if len(matches)==1:pick=matches[0]
            if pick is not None:
                s.pick=pick;s.chosen=s.pos[0]
                return ask(k,tr(f'“{row[pick]}”'+(' 저랑 통했네요! 'if s.mine==pick else ' 쪽이군요! '),f'{row[pick]} it is! '))
        else:
            if has('힌트|단서|hint') and k=='s':return say(row[2],tr(['정답 보기'],['Reveal']))
            if k=='j' and has('왜|해설|why|이해|설명|어째서'):return say(row[2],tr(['하나 더'],['Another']))
            answers=row[1].split('/')
            solved=any(normalize(a)==x or (len(normalize(a))>=3 and normalize(a)in x)for a in answers)
            if solved or has('몰라|모르|생각이안나|정답|포기|알려|reveal|giveup|dontknow|답은'):
                s.revealed=True
                tail=row[-1]
                return say(tr(('맞았어요! 'if solved else '정답은 ')+'“'+answers[0]+'”입니다. '+tail,('Yes! ' if solved else 'Answer: ')+answers[0]+'. '+tail),tr(['다음 문제','그만'],['Next','Stop']),'bright')
            if not s.revealed and len(x)<26:return say(tr('조금 달라요. 다시 맞혀 볼래요?','Not quite. Try again?'),tr(['정답 보기','다음 문제'],['Reveal','Next']))
        pause()
    if has('싫|별로|하지마|안할|않아|하고싶지|안하고') and has('게임|개그|퀴즈'):
        return say(tr('그건 빼고 편하게 얘기해요.','Let’s skip it and just talk.'))
    if has('안녕|반가워|^hey$|^hello|^hi$'):return say(tr('반가워요! 오늘 하루는 어땠어요?','Hi! How’s your day going?'),face='bright')
    if has('고마워|감사해|thanks'):return say(tr('저도 이야기해 줘서 고마워요.','Thanks for sharing it with me.'))
    if has('웃어|미소|smile'):return say(tr('활짝 웃어 볼게요!','Here’s a smile!'),face='bright')
    if has('취소|건드리지|바꾸지|안바꿀|하지마|그대로둬|dontchange|donotchange') and has('일정|호텔|바꾸|숙소|건드리지|그대로|여행|클럽|안바|trip|hotel|change'):
        return say(tr('일정은 그대로예요. 여기선 편하게 얘기만 나눠요.','Your plans are untouched. We can just talk here.'))
    # 정정된 화자와 거절을 유지한다. 놀이 내용은 기억 슬롯을 차지하지 않는다.
    person=re.search(r'(친구|누나|동료|룸메|사촌|언니|동생|오빠|부모님|아빠|엄마)(?:가|이|는|한테)',x)
    who=person[1]if person else s.speakers[-1]if s.speakers and has('대$|대요$|다더라|다고해|그친구|그사람')else ''
    previous=s.notes[-1]if len(s.notes)>s.focus else ''
    label=text.strip(' .!?~')[:46]
    if re.search(r'자해|자살|죽고싶',x):
        return say(tr('지금 안전한 곳에 계세요? 당장 위험하다면 주변 사람과 현지 긴급 구조에 바로 도움을 요청해 주세요.','Are you safe right now? If you’re in immediate danger, contact someone nearby and local emergency services.'),face='empathyA')
    question='?' in text or has('어떻게|무엇|알아|가르쳐|누구|뭘해|궁금|너는|너라면')
    if not en and question and has('너는|너라면|넌|너도') and has('긴장|떨릴|불안|걱정'):
        return say('저라면 잠깐 말을 멈추고, 첫마디 하나만 떠올려 볼 것 같아요. 전부 잘해야 한다고 생각하면 더 어렵잖아요.')
    if not question and not has('^[응네어]$|^그랬구나$|^왜$|전처럼|그대로야|sameasbefore|방법알려|조언해'):note(text,who)
    if who and has('대$|대요$|다더라') and has('좋|신난|기쁘|기뻐|괜찮|즐겁|행복'):
        return say(tr(f'{who} 얘기였죠. 그렇게 들으니 저도 반갑네요!',f'Glad to hear that about your {who}!'),face='bright')
    if has('그대로야|바로전|sameasbefore')and previous:return recall()
    ended=has('끝났|끝냈|마쳤|해냈|완주|합격|수상|땄|성공|finished|passed')
    worry=has('속상|아쉽|아쉬|답답|힘들|신경쓰|걱정|마음에남|걸려|괴로|긴장|불안|외로|피곤|지쳐|지쳤|upset|worried|broke')
    if has('무섭|두려|겁이나|겁나|무서워|scared|afraid') and not question:
        return say(tr(f'“{label}”라고 말해 줘서 고마워요. 애써 괜찮은 척하지 않아도 돼요.', 'Thanks for telling me. You don’t have to pretend it’s fine.'),face='empathyA')
    if not question and not en and re.search('대$|다더라$|(?<!그)래$',x) and not who and not has('할래|볼래|갈래|살래'):
        return say('“'+label+'”라고 하셨죠. 누구 이야기인지 조금만 더 들려주세요.',face='asking')
    if ended and not worry and not question:
        scene=re.split(r'(?:(?:을|를|이|가)\s*)?\s*(?:끝났|끝냈|마쳤|해냈|완주)',label)[0]
        scene=re.sub(r'^(?:나|저|내가|제가|드디어|오늘|어제)\s+','',scene).strip()
        if not who and 1<len(scene)<30 and scene!=label:
            return say(tr(f'{scene} 마무리하셨군요! 끝나고 나니 어떤 기분이에요?',f'How did it feel to finish {scene}?'),face='bright')
        return say(tr((who+' 소식이네요! 'if who else '')+f'“{label}” 그 순간이 어땠는지 궁금해요.',f'“{label}” — what was that moment like?'),face='bright')
    if worry and not question:
        part=re.split(r'지만|는데|다만|그래도|[,;]',label)[-1].strip()
        focus=re.split(r'(?:이|가|은|는)?\s*(?:계속|자꾸|아직)?\s*(?:신경|마음에|속상|아쉬|아쉽|걱정|걸려|불안|답답)',part)[0].strip()
        focus=re.sub(r'([.!?])\s*(좀|조금|살짝)?$',r'\1',focus).strip(' .!?')
        if len(focus)>1 and focus!=part and not who:
            return say(tr(f'“{focus}” 그 부분이 마음에 남았군요. 조금 더 이야기해도 좋아요.',f'I hear you about “{label}”.'),face='empathyA')
        return say(tr((f'{who} 얘기였죠. 'if who else '')+f'“{label}”라는 말이 마음에 남아요. '+('더 듣고 있을게요.' if s.listen else '편하게 털어놔도 돼요.'),f'“{label}” sounds tough. I’m listening.'),face='empathyA')
    if has('어떤|무슨|궁금|뭐야|알려|질문')and not en:
        subject=topic_hint(text,previous)
        if subject:
            return say(f'{subject}에 관해 궁금하시군요. 여기서는 실제 장소나 운영 정보를 조회하지 않아요. 어떤 점이 궁금한지 조금 더 들려주세요.',engine='topic')
    if has('같이|다같이|함께|와줬|보러와') and has('좋았|기뻤|행복|즐거웠|신났') and not question:
        return say(tr('함께해 준 사람이 있어서 더 좋았나 봐요. 그 순간을 오래 기억하고 싶겠어요.', 'It sounds like sharing that moment meant a lot.'),face='bright')
    if data.local:
        reply,issue=generated(text,s,en)
        if reply and not(s.listen and ('?' in reply or re.search(r'하세요|해보|해 보|추천|좋겠|should',reply))):
            return say(reply,face='empathyA' if s.listen else 'bright' if has('신나|좋아|좋았|기뻐|행복|happy') else 'listening',engine='qwen')
    else:issue=False
    if s.listen and not question:
        return say(tr([f'“{label}” 그랬군요. 천천히 얘기해도 돼요.',f'“{label}”라고 하셨죠. 계속 듣고 있어요.', '네, 그 말도 잘 들었어요.'][s.turn%3],f'I hear you about “{label}”.'),face='empathyA',retry=issue)
    if not question and previous and has('라더라|였대|인가봐|같아|나봐|갔나|일지도|추측'):
        return say(tr(f'“{label}” 그럴 수도 있겠네요. 아직은 단정하지 않을게요.', f'“{label}” sounds possible. We don’t know for sure.'),retry=issue)
    if not question and has('기뻐|행복|신나|좋아|좋았|신난|좋다|happy|excited'):
        return say(tr(f'“{label}” 그 말에 저까지 미소가 나요!',f'“{label}” makes me smile too!'),face='bright',retry=issue)
    if question:
        return say(tr('제가 확실히 아는 부분이 아니에요. 추측해서 말하지 않을게요.',"I'm not sure about that, and I don’t want to guess."),retry=issue)
    if len(x)<3 and previous:return say(tr(f'아까 “{previous[:32]}”라고 하셨죠. 그 얘기 더 들어보고 싶어요.',f'I’m still listening about “{previous[:32]}”.'),retry=issue)
    if not question and has('다툼|다퉜|싸웠|속상|잃어버|놓쳤|쏟았|넘어졌|깨졌|망했|패배했|허탈해'):
        return say(tr(f'“{label}” 그 순간엔 정말 난감했을 것 같아요.',f'“{label}” sounds like a rough moment.'),face='empathyA',retry=issue)
    fallback=[f'“{label}”라니, 어떤 장면이 가장 기억에 남아요?',f'“{label}”라고 하셨군요. 그때 이야기를 조금 더 듣고 싶어요.',f'“{label}” 얘기, 편하게 이어 가셔도 돼요.']
    return say(tr(fallback[s.turn%3],f'Tell me more about “{label}”.'),retry=issue)

