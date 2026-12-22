"""326. 091 정제본 → 원문 대신 대화 지문과 턴 인덱스. [수업 기반] 06/03 영화 리뷰 셀 6·13, 041의 분할 보호.
[변경 이유] 무작위 행 분할로 같은 대화가 섞이지 않게 원천 분할과 발화·상황 n그램을 함께 대조한다.
"""
import collections
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.verification/second-03'
DATA = ROOT / 'data/processed/phase11/clean/aihub71305.jsonl'
EVAL = ROOT / 'research/325_rapport_eval.json'
OLD = ROOT / '.verification/second-01/empath01'
SYSTEM = ('여행 친구로서 마지막 말에 짧게 한국어 해요체로 답해요. 말한 사람과 당사자를 구별하고, '
          '실제 장면을 짚되 사실이나 감정을 지어내지 마세요. 요청할 때만 조언하고, 경청을 원하면 질문하지 마세요. '
          '일정은 여기서 수정하지 않아요.')
RISK = re.compile(
    '[가-힣]씨[가를는 ]|[가-힣]야,|[가-힣]{2}아,|전화|이름|이메일|메일|번호|주소|계좌|카드|비밀|신상|개인|비번|주민|연락처|등록|통장|아이디|[가-힣]{2,4} 씨|'
    '시청|아파트|고등|학교|동네|거주|사는 곳|역에|서울|부산|대구|대전|지하철|병원|의사|약물|치료|진단|의원|의료|'
    '질병|우울증|상담|정신과|암에|수술|임신|유산|질환|질염|장애|가정사|이혼|폭력|범죄|자살|자해|사망|사고로|죽|'
    '성희롱|성폭|성관계|폭행|학대|괴롭힘|정당|종교|선거|시발|씨발|병신|미친|새끼|개같|지랄|존나|빡치|꺼져|멍청|'
    '친구야|야[!?,]|[가-힣]{2,}(시|구|동|역|로|길)(에서 살|에 살|로 이사)|[가-힣]{2}(구|시|동|역)에서')
STYLE = re.compile('네가|너[도는랑를한의에]|넌 |니가|자네|당신|오빠|언니|누나|형님|선배|과장|대표님|부장|대리님|사장님|선생님|여보|자기야|우리 같이|저도|저는 |저라면|제 경우|보세요|해 보|해보|제 친구|내가|[가-힣]씨 |[가-힣]님|아저씨|아주머니|자네|해줘|만나자|만나요|'
                   '무조건|틀림없|당연히|분명히|반드시|하셔야|해보세|해 보세|하세요|하면 어때|어떨까|추천해|가 보세|좋겠어|괜찮아질|장담|했잖|진짜요[.!?]*$')
POLITE = re.compile(r'(?:요|죠|니다|습니다)[\s.~?!]*$')
VALID = re.compile(r'[가-힣 ,.?!~]{4,102}')
SEED = 326


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(path, obj):
    with path.open('x', encoding='utf8') as out:
        json.dump(obj, out, ensure_ascii=False, indent=1)


def normal(s):
    return re.sub('[^가-힣a-z0-9]', '', s.lower())


def polite(s):
    return POLITE.search(s) and not STYLE.search(s) and all(
        POLITE.search(u.strip()) for u in re.split('[.!?~]+', s) if len(normal(u)) > 3)


def windows(turns, stats):
    for n,t in enumerate(turns):
        if t['role'] != 'listener':
            continue
        stats['listener'] += 1
        s = t['text'].strip()
        if not n or turns[n-1]['role'] != 'speaker':
            stats['speaker'] += 1
        elif '조언' in t['strategies']  or re.search(r'해야|해 봐|해봐|게 어때|노력해|하면 좋|하지 마|지 마세요|보시|좋을 것 같',s):
            stats['strategy'] += 1
        elif not polite(s) or not 9 <= len(normal(s)) <= 64 or s.count('?') > 1:
            stats['style'] += 1
        else:
            # 첫 답에는 한 발화, 그 뒤에는 과거 답변이 실제 인접한 3~5턴만 사용한다.
            size = 2
            for w in (4,6):
                if n+1 < w:
                    break
                prev = turns[n+1-w:n+3-w]
                if [u['role'] for u in prev] != ['speaker','listener'] or not POLITE.search(prev[1]['text'].strip()):
                    break
                if not all(VALID.fullmatch(u['text'].strip()) and not RISK.search(u['text']) for u in prev):
                    break
                size = w
            # 맥락이 끊긴 짧은 맞장구는 한 턴으로 쓰지 않는다. 독립된 장면을 말한 긴 첫인칭 문장만 허용한다.
            if size==2 and n>1:
                x=turns[n-1]['text'].strip()
                if len(normal(x))<14 or not re.search(r'^(저|제가|요즘|이번|오늘|어제|내가|나는|제가|저희|아까|내일|지난|며칠|처음|얼마|이제|최근|주말|우리|작년|한참|새로|예전|가끔|사실|지금|매일|아침|평소|오랜|내 |난 |어릴|친구|동생|엄마|아빠|어제|부모|올해)',x):
                    stats['dependent_context'] += 1
                    continue
            if n+1 < size or [t['role'] for t in turns[n+1-size:n+1]] != ['speaker','listener']*(size//2):
                stats['order'] += 1
                continue
            texts = [t['text'].strip() for t in turns[n+1-size:n+1]]
            if not all(VALID.fullmatch(x) and not RISK.search(x) and not re.search(r'(.)\1\1\1',x) for x in texts):
                stats['risk_or_format'] += 1
            elif len(set(map(normal,texts))) != size or len(normal(texts[-2]))<6 or any(
                    re.search('네가|너[도는를]|[가-힣]님|언니|형님|여보|오빠|[가-힣]씨 ',x) for x in texts[1:-1:2]):
                stats['context'] += 1
            else:
                stats['candidate'] += 1
                yield (n+1-size,n),texts


class Protected:
    """교차 구획에서 정규화 일치 또는 문자 3그램 Dice 0.68 이상인 문장·상황을 차단한다."""
    def __init__(self):
        self.table = collections.defaultdict(list)
        self.lengths = {}

    @staticmethod
    def grams(s):
        return {s[i:i+3] for i in range(len(s)-2)} if len(s)>2 else {s}

    def add(self, strings):
        for s in strings:
            if s and s not in self.lengths:
                grams = self.grams(s)
                self.lengths[s] = len(grams)
                for g in grams:
                    self.table[g].append(s)

    def hits(self, strings):
        for s in strings:
            if s in self.lengths:
                return True
            if len(s) < 7:
                continue
            grams = self.grams(s)
            c = collections.Counter(k for g in grams for k in self.table.get(g, ()))
            if any(2*n >= .68*(len(grams)+self.lengths[k]) for k,n in c.items()):
                return True
        return False


def prepare(tag):
    assert re.fullmatch('[a-z0-9-]+',tag)
    out = OUT/tag
    out.mkdir()
    eval_data = json.loads(EVAL.read_bytes())
    check = sha(EVAL)
    assert check.upper() == (OUT/'고정.sha256').read_text(encoding='utf-8-sig').strip()
    old = json.loads((OLD/'split.json').read_bytes())
    orig = json.loads((OLD/'metrics.json').read_bytes())
    assert sha(DATA) == orig['input_sha'][DATA.name]
    old_train = set(old['train'])
    hold = Protected()
    hold.add(normal(s) for d in eval_data['cases'] for s in d['turns'])
    hold.add(normal(s) for s in eval_data['monitor'])
    pool = collections.defaultdict(list)
    counts = collections.Counter()
    seen = set()
    old_stats = collections.Counter()
    legacy = Protected()
    with DATA.open(encoding='utf8') as f:
        for line in f:
            d = json.loads(line)
            key = digest(line)
            if key in old_train:
                y = d['turns'][3]['text']
                old_stats['total'] += 1
                old_stats['polite_end'] += bool(POLITE.search(y))
                old_stats['question'] += '?' in y
                old_stats['familiar_pronoun'] += bool(re.search('너[는가도랑한를]|네가|넌 |니가',y))
                legacy.add(normal(t['text']) for t in d['turns'][:4])
                legacy.add([normal(d['situation'])])
            part = d['split']
            counts['conversations_'+part] += 1
            assert part in ('train','validation')
            cid = digest(d['id'].split('.')[0])
            if cid in seen:
                counts['duplicate_id'] += 1
                continue
            seen.add(cid)
            options = list(windows(d['turns'],counts))
            if options:
                pool[part].append((key,cid,normal(d['situation']),options))
    rng = random.Random(SEED)
    rng.shuffle(pool['validation'])
    rng.shuffle(pool['train'])
    used, previous = set(), set()
    splits = {}
    for name, limit in [('test',192),('validation',192),('train',8192)]:
        rows, strings = [],set()
        for key,cid,scene,options in pool['train' if name=='train' else 'validation']:
            if name=='test' and int(cid[:6],16)%2 or key in used or not scene:
                continue
            forms = {scene} | {normal(t) for _,x in options for t in x}
            if hold.hits(forms) or (name!='train' and (legacy.hits(forms) or key in old['valid'])):
                counts[name+'_overlap'] += 1
                continue
            used.add(key)
            strings.update(forms)
            for (a,b),x in options:
                if normal(x[-1]) in previous:
                    counts['duplicate_answer'] += 1
                    continue
                previous.add(normal(x[-1]))
                rows.append(dict(key=key,cid=cid,start=a,end=b,question='?' in x[-1]))
        rng.shuffle(rows)
        # 질문형 편향을 줄이고 목표 상한 이내에서만 채택한다.
        selected = []
        qmax = min(limit//4, sum(not r["question"] for r in rows)//3)
        questions = 0
        for row in rows:
            if row['question'] and questions >= qmax:
                continue
            questions += row['question']
            selected.append(row)
            if len(selected)==limit:
                break
        splits[name] = selected
        counts[name+'_eligible'] = len(rows)
        counts[name+'_actual'] = len(selected)
        counts[name+'_conversations'] = len(set(t['cid'] for t in selected))
        counts[name+'_questions'] = questions
        counts[name+'_multi'] = sum(t['end']-t['start']>1 for t in selected)
        if name != 'train':
            hold.add(strings)
    write(out/'split.json',splits)
    report = dict(clean_sha=sha(DATA),frozen=check,seed=SEED,counts=counts,old=old_stats,split=sha(out/'split.json'))
    write(out/'counts.json',report)
    print(report,flush=True)


def fetch(out, names):
    stats = json.loads((out/'counts.json').read_bytes())
    assert sha(DATA)==stats['clean_sha'] and sha(out/'split.json')==stats['split']
    splits = json.loads((out/'split.json').read_bytes())
    need = {r['key'] for name in names for r in splits[name]}
    kept = {}
    with DATA.open(encoding='utf8') as f:
        for line in f:
            k = digest(line)
            if k in need:
                kept[k]=json.loads(line)['turns']
    return {name:[[t['text'].strip() for t in kept[r['key']][r['start']:r['end']+1]]
                  for r in splits[name]] for name in names}


if __name__=='__main__':
    prepare(sys.argv[1])

