"""114 전체와 71678 일부 → 발화·문맥·무결성 집계만 남긴다. python -m research._187_sns
[수업 기반] 01/01_basic.py 56~92행의 집합과 함수, 03/02 셀 14·21·23의 결측과 그룹 집계,
06/03 셀 4·6의 정규화와 토큰 빈도. 연구용 orjson과 numpy는 서비스에서 불러오지 않는다.
"""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata

import numpy as np
import orjson


# [추가 개념] 2 GB가 넘는 파일도 있어 전체 표를 한 번에 만들지 않는다. 입력 JSON의 data 배열
# 요소 경계에서만 자르고, 묶음마다 엄격한 UTF-8·JSON 파서를 적용한다. 머리·꼬리·건수까지 검사한다.
HEAD = re.compile(rb'\s*\{\s*"numberOfItems"\s*:\s*(\d+)\s*,\s*"data"\s*:\s*\[')
SEP = b'\n    },\n    {'
END = re.compile(rb'\]\s*\}\s*\Z')


def batches(path, meta):
    with path.open('rb') as f:
        buf = f.read(1024 * 1024)
        meta['zero_bytes'] = not buf
        meta['encoding'] = 'UTF-8-SIG' if buf.startswith(b'\xef\xbb\xbf') else 'UTF-8'
        buf = buf.removeprefix(b'\xef\xbb\xbf')
        match = HEAD.match(buf)
        if not match:
            raise ValueError('header')
        meta['declared'] = int(match[1])
        buf = buf[match.end():]
        while True:
            # 구조적 쉼표 앞에서만 분리한다. 원문 문자열에 이스케이프되지 않은 줄바꿈은 올 수 없다.
            cut = buf.rfind(SEP)
            if cut >= 0:
                cut += SEP.index(b',')
                yield orjson.loads(b'[' + buf[:cut] + b']')
                buf = buf[cut + 1:]
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            buf += chunk
            if len(buf) > 32 * 1024 * 1024:
                raise ValueError('unsupported_layout')
        ending = END.search(buf)
        if not ending or (not buf.strip() and meta['declared']):
            raise ValueError('tail')
        result = orjson.loads(b'[' + buf[:ending.start()] + b']')
        if not result and cut >= 0:
            raise ValueError('trailing_comma')
        yield result
        meta['complete'] = True


INFO = dict(dialogueID=str, numberOfParticipants=int, numberOfUtterances=int,
            numberOfTurns=int, type=str, topic=str)
PERSON = dict(participantID=str, gender=str, age=str, residentialProvince=str)
BODY = dict(utteranceID=str, turnID=str, participantID=str, date=str, time=str, utterance=str)
TOPICS = {'개인 및 관계', '미용과 건강', '상거래(쇼핑)', '시사/교육', '식음료',
          '여가 생활', '일과 직업', '주거와 생활', '행사'}
TYPES = {'일상 대화', '토론 대화'}
MARKS = re.compile(r'[.!?~…ㅋㅎㅜㅠ,]+$')
CUES = ('응', 'ㄱㄱ', 'ㅇㅇ', '아니', '그거말고', '아까말한거', '그대로', '그냥됐어',
        '다시생각해보니까', '그건취소', '귀찮아', '아무거나', '기빨려', '대박', 'ㅋㅋ', 'ㅠㅠ')
CUE_RE = re.compile('|'.join(CUES))
QUESTION = re.compile(r'\?|갈까|할까|할래|먹을래|어때|괜찮아|어디로|뭐먹')
REFERENCE = re.compile('그거|그걸|그건|그대로|아까|지난번|저번|그때|전에말|말한거|그날')
REVISION = re.compile('말고|취소|대신|바꿔|정정|다시생각|없던걸로|아니고')
SHORT = re.compile(r'^(응+|웅+|네+|ㅇㅇ+|ㅇㅋ+|ㄱㄱ+|좋아|그래|아니+|안돼|싫어|ㄴㄴ+|됐어)$')
NEGATIVE = re.compile('싫|귀찮|힘들|짜증|우울|피곤|별로|무서|불안|속상|슬퍼|걱정|안갈|안가|안먹|안해')
EMOTION = re.compile('기뻐|신나|행복|설레|뿌듯|기분좋|기분이좋|우울|속상|슬퍼|피곤|힘들|지쳤|불안|걱정|외로|짜증|무서|화나')
POSITIVE = re.compile('기뻐|신나|행복|설레|뿌듯|기분좋|기분이좋')
THEMES = re.compile('여행|관광|약속|만나|식사|맛집|밥|먹자|먹을|쉬고|쉬자|휴식|쉬어|숙박|숙소|호텔|펜션|호캉스')
DOMAIN = {k: i for i, s in [('여행','여행 관광'),('약속','약속 만나'),('식사','식사 맛집 밥 먹자 먹을'),
                          ('휴식','쉬고 쉬자 휴식 쉬어'),('숙박','숙박 숙소 호텔 펜션 호캉스')] for k in s.split()}
REACTION = {
    '인정': re.compile('그렇구|그랬구|그러게|그럴만|그럴수|이해돼|맞아|공감|그치'),
    '위로': re.compile('힘내|괜찮아|잘될|고생|수고|토닥|위로|다잘|무리하지'),
    '축하': re.compile('축하|ㅊㅋ|잘됐|잘됬|다행|잘했|멋지'),
    '걱정': re.compile('괜찮니|괜찮아|괜찮은|어떡해|걱정|어쩌냐|아프지|조심'),
    '질문': re.compile(r'\?|어땠|왜그래|무슨일|뭐때문|어떻게|어땠어'),
    '희망존중': re.compile('하고싶은|원하는|좋을대로|맘대로|편한대로|네뜻|너하고싶|괜찮으면'),
    '제안': re.compile('같이|하자|가자|어때|해볼|해봐|갈래|할래|쉴래|쉬어|먹자|먹을래'),
}
TYPO = re.compile('됬|안되요|어떻해|몇일|뵈요|되서|왠만')
SLANG = re.compile('ㅇㅋ|ㄱㄱ|ㄴㄴ|ㅇㅇ|ㅊㅋ|ㅈㅅ|ㄹㅇ|ㅊㅊ|ㄳ|ㅇㅈ|ㅋㅋ|ㅎㅎ|ㅠㅠ|ㅜㅜ|ㄷㄷ')
ONLY_MARKS = re.compile(r'^[ㅋㅎㅠㅜ~!?.,…]+$')
TIME = re.compile(r'\d\d:\d\d:\d\d')
DATE = re.compile(r'\d{4}-\d\d-\d\d')


def fields(obj, spec, counts, label):
    """원본 값을 로그에 넣지 않고 문제의 열과 원인만 집계한다. 빈 값과 누락 키는 다르다."""
    ok = True
    for k, kind in spec.items():
        value = obj.get(k)
        if type(value) is not kind:
            error = 'missing' if k not in obj else 'null' if value is None else 'type'
            counts[f'{label}.{k}.{error}'] += 1
            ok = False
        elif not value or (kind is str and not value.strip()):
            counts[f'{label}.{k}.empty'] += 1
    return ok


def observe(tables, text, previous):
    """[PnJ 적용] 이전 발화 하나와 현재 발화의 표현 단서를 센다. 추출한 단서는 의도 정답이 아니다."""
    prev_speaker, prev_q, prev_rev, prev_theme, prev_emotion = previous
    counts = tables['patterns']
    compact = ''.join(text.split())
    if not compact:
        counts['빈발화'] += 1
        return False, False, (), ''
    short = MARKS.sub('', compact) if len(compact) < 26 else ''
    if SHORT.fullmatch(short):
        counts['짧은거절' if short.startswith(('아니','안돼','싫어','ㄴㄴ','됐어')) else '짧은긍정'] += 1
    question = bool(QUESTION.search(compact))
    revision = bool(REVISION.search(compact))
    if revision:
        counts['변경단서'] += 1
    if REFERENCE.search(compact):
        counts['재언급단서'] += 1
    if TYPO.search(compact):
        counts['비표준표기후보'] += 1
    if len(compact) >= 8 and compact == text:
        counts['공백없음8자이상'] += 1
    if SLANG.search(compact):
        counts['초성기호'] += 1
    themes = set(DOMAIN[m] for m in THEMES.findall(compact))
    if themes:
        tables['domain_utterances'].update(themes)
    emotion = ''
    if EMOTION.search(compact):
        emotion = '긍정단서' if POSITIVE.search(compact) else '부담단서'
        if emotion == '긍정단서' and NEGATIVE.search(compact):
            emotion = '혼합단서'
        tables['emotion_utterances'][emotion] += 1
    # 바로 앞의 다른 참여자 한 발화만 대응시킨다. 한 반응에 위로와 질문 등이 겹칠 수 있다.
    if prev_speaker == '상대' and prev_emotion:
        reactions = tables['response_' + prev_emotion]
        reactions['전체'] += 1
        if ONLY_MARKS.fullmatch(compact):
            reactions['기호만'] += 1
        found = [name for name, pattern in REACTION.items() if pattern.search(compact)]
        reactions.update(found)
        reactions['단서있음'] += bool(found)
        reactions['동일문자반복'] += bool(re.search(r'(.)\1{3,}', compact))
        reactions['8자미만'] += len(compact) < 8
    for cue in set(CUE_RE.findall(compact)):
        row = tables['cue_' + cue]
        row['포함'] += 1
        if compact == cue:
            row['단독'] += 1
        if cue not in text:
            row['띄어쓴변형'] += 1
        if short == cue:
            row['말끝기호제외단독'] += 1
        row[prev_speaker] += 1
        if prev_q and prev_speaker == '상대':
            row['직전상대질문'] += 1
            row['직전상대질문뒤단독'] += compact == cue
        if prev_rev:
            row['직전변경단서'] += 1
        for domain in prev_theme:
            row['직전' + domain] += 1
        if NEGATIVE.search(compact):
            row['같은발화부정단서'] += 1
        if question:
            row['같은발화질문단서'] += 1
        if revision:
            row['같은발화변경단서'] += 1
    return question, revision, themes, emotion


def digest(text):
    # [추가 개념] 128비트 비교 지문으로 메모리를 제한한다. 개인 발화나 개별 지문은 파일로 내보내지 않는다.
    return hashlib.sha256(text.encode('utf8')).digest()[:16]


def inspect(item, tables, keys):
    counts = tables['totals']
    errs = tables['fields']
    counts['records'] += 1
    if not isinstance(item, dict) or not fields(item, {'header':dict, 'body':list}, errs, 'root'):
        counts['invalid_structure'] += 1
        return
    header, body = item['header'], item['body']
    if not fields(header, {'dialogueInfo':dict, 'participantsInfo':list}, errs, 'header'):
        counts['invalid_structure'] += 1
        return
    info, people = header['dialogueInfo'], header['participantsInfo']
    if not fields(info, INFO, errs, 'dialogueInfo'):
        counts['invalid_structure'] += 1
        return
    if info['dialogueID'].strip():
        keys['dialogue_id'].extend(digest(info['dialogueID']))
    tables['participants'][str(len(people))] += 1
    tables['utterances_per_dialogue'][str(len(body))] += 1
    tables['types'][info['type'] if info['type'] in TYPES else '기타'] += 1
    tables['topics'][info['topic'] if info['topic'] in TOPICS else '기타'] += 1
    participants = set()
    for p in people:
        if not isinstance(p,dict) or not fields(p, PERSON, errs, 'participantsInfo'):
            counts['invalid_participant'] += 1
            continue
        participants.add(p['participantID'])
    counts['participant_count_mismatch'] += len(people) != info['numberOfParticipants']
    counts['utterance_count_mismatch'] += len(body) != info['numberOfUtterances']
    counts['nonunique_participant_id'] += len(participants) != len(people)
    counts['utterances'] += len(body)
    prev_id = prev_turn = None
    prev = (False, False, (), '')
    seen = set()
    turns = set()
    speakers = {}
    utter_ids = set()
    sequence = []
    normalized = []
    for u in body:
        if not isinstance(u,dict) or not fields(u, BODY, errs, 'body'):
            counts['invalid_utterance'] += 1
            prev_id = prev_turn = None
            prev = (False, False, (), '')
            continue
        speaker, uid, turn, text = u['participantID'], u['utteranceID'], u['turnID'], u['utterance']
        if speaker not in participants:
            counts['unlisted_speaker'] += 1
        if uid in utter_ids:
            counts['duplicate_utterance_id_local'] += 1
        utter_ids.add(uid)
        if prev_turn != turn:
            if turn in turns:
                counts['non_contiguous_turn'] += 1
            turns.add(turn)
        if prev_id is not None:
            if speaker != prev_id:
                counts['speaker_changes'] += 1
            if (speaker != prev_id) != (turn != prev_turn):
                counts['turn_change_mismatch'] += 1
        if not TIME.fullmatch(u['time']) or not DATE.fullmatch(u['date']):
            counts['date_time_format'] += 1
        # 말차례 ID는 같은 참여자의 연속 발화에 재사용된다. 고유성은 대화 안에서 본다.
        role = '첫발화' if prev_id is None else '본인연속' if speaker == prev_id else '상대'
        prev = observe(tables, text, (role,*prev))
        prev_id, prev_turn = speaker, turn
        holder = speakers.setdefault(speaker,len(speakers))
        norm = ' '.join(unicodedata.normalize('NFC', text).casefold().split())
        sequence.append((holder,text))
        normalized.append((holder,norm))
        if norm:
            h = digest(text)
            keys['utterance_raw'].extend(h)
            h2 = h if norm == text else digest(norm)
            keys['utterance_norm'].extend(h2)
            if h2 in seen:
                counts['within_dialogue_repeat'] += 1
            seen.add(h2)
    counts['unique_local_turn_ids'] += len(turns)
    counts['unique_local_utterance_ids'] += len(utter_ids)
    counts['turn_count_mismatch'] += len(turns) != info['numberOfTurns']
    counts['sessions_with_unheard_participant'] += len(speakers) < len(participants)
    tables['turns_per_dialogue'][str(len(turns))] += 1
    if sequence and len(sequence) == len(body):
        # 화자를 첫 등장 순번으로 바꾼다. 발화자 순서·대화 내용이 모두 같을 때만 중복으로 센다.
        raw = hashlib.sha256(orjson.dumps(sequence)).digest()[:16]
        keys['dialogue_raw'].extend(raw)
        keys['dialogue_norm'].extend(raw if sequence == normalized else
                                     hashlib.sha256(orjson.dumps(normalized)).digest()[:16])


KEYS = ('dialogue_id','dialogue_raw','dialogue_norm','utterance_raw','utterance_norm')


def audit_file(path):
    meta = {'split':'Training' if '1.Training' in path.parts else 'Validation',
            'file':path.name, 'bytes':path.stat().st_size, 'complete':False}
    tables = defaultdict(Counter)
    keys = {k:bytearray() for k in KEYS}
    t = time.perf_counter()
    try:
        for batch in batches(path, meta):
            for item in batch:
                inspect(item, tables, keys)
    except (ValueError, OSError, TypeError, AttributeError, KeyError, IndexError) as e:
        meta['error'] = type(e).__name__
    meta['rows'] = tables['totals']['records']
    meta['matches_header'] = meta['complete'] and meta['rows'] == meta.get('declared')
    meta['seconds'] = round(time.perf_counter() - t,3)
    return meta, dict(tables), keys


def duplicates(buffers):
    """[추가 개념] 원본 대신 메모리 안의 고정 길이 지문을 정렬해 구획 내 중복과 구획 간 교집합을 센다."""
    report = {}
    for field in KEYS:
        results = report[field] = {}
        parts = {}
        for split, data in buffers.items():
            hashed = np.frombuffer(data.pop(field),dtype='V16')
            hashed.sort()
            if not len(hashed):
                parts[split] = hashed
                results[split] = {'N':0,'unique':0,'extra':0,'duplicate_types':0}
                continue
            before = hashed[1:] != hashed[:-1]
            unique = np.r_[True, before]
            subset = parts[split] = hashed[unique]
            results[split] = {'N':len(hashed), 'unique':len(subset), 'extra':len(hashed)-len(subset),
                              'duplicate_types':int((unique[:-1] & ~before).sum())}
        # 두 구획이 모두 정렬되었으므로 검증 쪽 지문이 학습 목록에서 시작·끝나는 위치를 찾는다.
        values = parts['Validation']
        train = parts['Training']
        if len(train):
            idx = np.searchsorted(train,values)
            idx = np.minimum(idx,len(train)-1)
            results['overlap_types'] = int((train[idx] == values).sum())
        else:
            results['overlap_types'] = 0
        print('중복 대조',field,results['overlap_types'],flush=True)
    return report


def allowed(p):
    return all(x not in p.name.lower() for x in ('note','zz'))


def multisession(root, n=120):
    """71678은 구획과 세션 묶음 크기별로 앞·뒤에 치우치지 않게 일정 간격의 표본만 읽는다."""
    summary = {}
    for split in ('Training','Validation'):
        tables = defaultdict(Counter)
        for folder in sorted((root/split/'02.라벨링데이터').iterdir()):
            if not folder.is_dir() or not allowed(folder):
                continue
            files = sorted(p for p in folder.glob('*.json') if allowed(p))
            for j in range(min(n,len(files))):
                file = files[j*len(files)//min(n,len(files))]
                sessions = orjson.loads(file.read_bytes())['sessionInfo']
                tables['session_groups'][str(len(sessions))] += 1
                for i,session in enumerate(sessions):
                    turns = session['dialog']
                    stat = tables['sample']
                    stat['sessions'] += 1
                    stat['utterances'] += len(turns)
                    if i:
                        stat['subsequent'] += 1
                        stat['linked'] += session['prevSessionID'] == sessions[i-1]['sessionID']
                        stat['prior_summary'] += any(session['prevAggregatedSummary'].values())
                        stat['recall_phrase'] += any(re.search('지난번|저번|그때|아까|말씀하|전에말',t['utterance'].replace(' ','')) for t in turns)
                    prev_id = None
                    prev = (False,False,(), '')
                    for t in turns:
                        relation = '첫발화' if prev_id is None else '본인연속' if prev_id == t['speaker'] else '상대'
                        prev = observe(tables,t['utterance'],(relation,*prev))
                        prev_id = t['speaker']
        summary[split] = dict(tables)
    return summary


def write_new(out, report):
    with out.open('x',encoding='utf8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def compare_sessions(root, n=120):
    """71678의 후속 세션 도입부와 직전 대화·누적 요약을 비교한다. 문자열과 개인별 점수는 저장하지 않는다."""
    def pairs(texts):
        # [추가 개념] 06/03 셀 6의 단어 빈도 대신 연속 두 글자의 집합을 쓴다.
        # 문장마다 따로 추출해 발화 경계를 건너는 조합을 만들지 않고, 표본별 길이 차이는
        # 교집합 크기를 합집합 크기로 나누어 줄인다. 의미를 이해했다는 정답 지표는 아니다.
        chars = set()
        for text in texts:
            s = ''.join(c for c in text.casefold() if c.isalpha())
            chars.update(zip(s,s[1:]))
        return chars

    def overlap(a,b):
        return len(a & b) / max(len(a | b),1)

    output = {'method':'동일 구획·세션 수·회차의 다음 표본을 대조군으로 순환 배정, '
                        '후속 세션 첫 네 발화와 직전 대화 전체 또는 이전 누적 요약의 문자 2개 단위 자카드 유사도. '
                        '어휘적 연결 단서만 평가하고 사용자 감정이나 모델 품질은 평가하지 않음.'}
    for split in ('Training','Validation'):
        stats = defaultdict(Counter)
        for folder in sorted((root/split/'02.라벨링데이터').iterdir()):
            if not folder.is_dir() or not allowed(folder):
                continue
            files = sorted(p for p in folder.glob('*.json') if allowed(p))
            groups = defaultdict(list)
            for j in range(min(n,len(files))):
                file = files[j*len(files)//min(n,len(files))]
                sessions = orjson.loads(file.read_bytes())['sessionInfo']
                for i in range(1,len(sessions)):
                    here, prior = sessions[i], sessions[i-1]
                    if here['prevSessionID'] != prior['sessionID']:
                        continue
                    start = pairs(t['utterance'] for t in here['dialog'][:4])
                    before = pairs(t['utterance'] for t in prior['dialog'])
                    summary = pairs(x for row in here['prevAggregatedSummary'].values() for x in row)
                    groups[(len(sessions),i)].append((start,before,summary))
            for records in groups.values():
                if len(records) < 2:
                    continue
                for j, row in enumerate(records):
                    for pos,key in ((1,'previous_dialogue'),(2,'prior_summary')):
                        other = records[(j+1) % len(records)][pos]
                        stat = stats[key]
                        if not (other and row[pos] and row[0]):
                            stat['empty'] += 1
                            continue
                        actual = overlap(row[0],row[pos])
                        control = overlap(row[0],other)
                        stat['n'] += 1
                        stat['same_higher' if actual>control else 'tie' if actual==control else 'other_higher'] += 1
                        stat['same'] += actual
                        stat['other'] += control
        for stat in stats.values():
            for k in ('same','other'):
                stat[k+'_mean'] = round(stat.pop(k,0) / max(1,stat['n']),6)
        output[split] = dict(stats)
    return output


def main():
    from research._186_corpus import batch_output, dataset
    import sys
    if sys.argv[1:] == ['--compare-sessions']:
        OUT = batch_output("sns_context.json")
        write_new(OUT/'sns_context.json',compare_sessions(dataset(71678)))
        return
    OUT = batch_output("sns_counts.json", "sns.json")
    root = dataset(114)
    files = sorted((p for p in root.rglob('*.json') if allowed(p)), key=lambda p:-p.stat().st_size)
    if not files or any(not {'1.Training','2.Validation'}.intersection(p.parts) for p in files):
        raise ValueError('114 파일과 구획을 확인해 주세요.')
    start = time.perf_counter()
    report = {'dataset':114, 'files':[], 'units': '114 전체 data 배열, 단서별 발화당 1회, 대화 중복은 화자 순번과 발화열 기준',
              'normalization':'NFC + casefold + 공백 묶음 통일. 초성 보존을 위해 NFKC를 적용하지 않는다.',
              'limits':'표현과 반응은 어휘 단서이다. 오타, 감정 정답, 공감 품질, 재언급의 정확성을 뜻하지 않는다. 원문 별도 파일 및 시험 구획은 미확인.',
              'classes':['01_Python/01_basic.py 56~92행','03/02 데이터분석 및 시각화.ipynb 14·21·23셀',
                         '06/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 4·6셀']}
    splits = {'Training':defaultdict(Counter), 'Validation':defaultdict(Counter)}
    buffers = {s:{k:bytearray() for k in KEYS} for s in splits}
    # [추가 개념] 파일마다 독립 집계를 만들어 합친다. 동시에 열 파일을 제한하고 로그에는 집계만 남긴다.
    with ProcessPoolExecutor(max_workers=5) as pool:
        for meta,tables,keys in pool.map(audit_file, files):
            split = meta['split']
            report['files'].append(dict(meta,counts=tables['totals'],fields=tables.get('fields',{})))
            for k,table in tables.items():
                splits[split][k].update(table)
            for k in KEYS:
                buffers[split][k].extend(keys[k])
            print(meta['file'],split,meta['rows'],meta['matches_header'],meta['seconds'],flush=True)
    report['splits'] = splits
    report['complete'] = all(m['matches_header'] for m in report['files'])
    report['read_seconds'] = round(time.perf_counter()-start,3)
    write_new(OUT/'sns_counts.json',report)
    report['duplicates'] = duplicates(buffers)
    report['sample_71678'] = multisession(dataset(71678))
    report['total_seconds'] = round(time.perf_counter()-start,3)
    write_new(OUT/'sns.json',report)


if __name__ == '__main__':
    main()
