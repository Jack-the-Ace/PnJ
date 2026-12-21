"""11-O. 이전 스타일과 추가 발화 → 같은 기간의 공통 조건·날짜별 정정·숙박 희망.

08/02 langgraph_conditional_edge.py 21~48·94~115행의 일반 함수와 분기 사전,
06/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 셀 4·6의 전처리와 토큰 구분을 참고한다.
서비스 015의 어휘·역할을 재사용한다. 회원 DB·추천 점수·공감 문장은 읽지 않는다.
"""
import re

from . import _016_baseline as rules
from ._015_intent import analyze
from ._081_experience_intent import extract_experience


DAY_SPECIFIC = re.compile(r"첫(?:째)?\s*날|이튿\s*날|둘째\s*날|셋째\s*날|넷째\s*날|다섯째\s*날|여섯째\s*날|일곱째\s*날|마지막\s*날|[1-9]\s*일\s*차|\bday\s*[1-9]\b", re.I)
LAST_CLAUSE = re.compile(r"(?<=[,.!?\n])\s*마지막(?:엔|에는)\s+")
NIGHT = re.compile(r"클러빙|클럽|밤\s*늦|밤에|야간|심야|새벽|자정|nightclub|nightlife", re.I)
LATE = re.compile(r"밤\s*늦게|늦은\s*밤|심야|자정|새벽|late (?:at night|into the night)", re.I)
HOTEL = re.compile(r"호텔|숙박|숙소|하룻밤|\bhotel\b", re.I)
QUIET_AREA = re.compile(r"(?:한산|한적|외진|인적이?\s*드문).{0,14}(?:피하|피해|싫|말고|제외|회피)")
# ‘덜’은 혼잡을 좋아한다는 단서가 아니다. 073의 조용한 환경 선호와 시간대 미확인 안내로 연결한다.
FEWER = re.compile(r"사람(?:이|들이)?\s*(?:적은|적게|별로\s*없)|"
                   r"(?<![가-힣])덜\s*(?:붐비는|혼잡한|북적이는|붐빌|북적일|혼잡할)(?!\s*(?:수록\s*싫|것\s*같지\s*않))")
ENERGETIC = re.compile(r"(?:신나는|신날|활동적인|활기찬)\s*(?:곳|장소|분위기|경험|활동)|신나게\s*놀고")
ACTIVITY = {**rules.ACTIVITIES, "산책": rules.ACTIVITIES["산책"] + "|걸을래|걸어|걷는"}
NIGHT_ACTIVITIES = {"춤", "음주", "클럽", "자유 댄스", "야간 활동"}
CHANGE = re.compile(r"바꿔|바꾸|변경|정정|수정|대신|말고|교체")
REMOVE = re.compile(r"취소|철회|삭제|빼(?:고|줘|자|실)|빼\s*주|빼\s*$|없애")
SENTENCE = re.compile(r"[!?;。\n]+|(?<!\d)\.|\.(?!\d)|,(?!\d)")
NO_STAY = re.compile(r"(?:없이|제외|말고|필요\s*없|원하지\s*않|하지\s*않|안\s*(?:잡|묵|할)|안\s*해)")
PRESERVE = re.compile(r"그대로|유지")
RELEASE = re.compile(r"(필수|회피|금지)\s*(?:조건|요청)?(?:만|은|는|을|를)?\s*(?:철회|취소|해제)")


class Clarification(ValueError):
    """추가 질문만 사용자에게 보낸다. 원문을 포함할 수 있는 내부 검증 오류와 구분한다."""


class DayConflict(Clarification):
    """일차가 달력 밖인 경우에는 숙소 확인 안내로 바꾸지 않는다."""


def ensure_short(text):
    if len(text) > 1000:
        raise Clarification("전체 조건이 길어졌어요. 여행 스타일 수정에서 유지할 조건을 짧게 모아 주세요.")
    return text


def day_parts(text, length):
    """변경의 범위는 여행 전체(0) 또는 특정 일차다. 날짜 표시 사이의 원래 문구를 보존한다."""
    labels = {"첫날": 1, "첫째날": 1, "이튿날": 2, "둘째날": 2, "셋째날": 3, "넷째날": 4, "다섯째날": 5, "여섯째날": 6, "일곱째날": 7, "마지막날": length}
    markers = []
    for marker in DAY_SPECIFIC.finditer(text):
        key = re.sub(r"\s+", "", marker[0]).lower()
        index = labels[key] if key in labels else int(re.search(r"\d+", key)[0])
        markers.append((index, marker))
    # '마지막엔'은 하루 안의 순서일 수도 있다. 첫날부터 끝 전날까지 차례대로
    # 열거한 뒤 구두점으로 나눈 마지막 절에서만 생략된 '날'을 복원한다.
    if length >= 3 and [day for day, _ in markers] == list(range(1, length)):
        start = markers[-1][1].end()
        last = LAST_CLAUSE.search(text, start)
        if last and text[start:last.start()].strip(" ,.") and text[last.end():].strip():
            markers.append((length, last))
    parts = {0: text[:markers[0][1].start()].strip(" ,.") if markers else text}
    for i, (index, marker) in enumerate(markers):
        end = markers[i+1][1].start() if i+1 < len(markers) else len(text)
        phrase = re.sub(r"^(?:에는요|에는|엔|은|는|을|를|에)?[\s,:]*", "", text[marker.end():end]).strip(" ,.")
        if index > length:
            raise DayConflict(f"{index}일차는 선택한 {length}일 밖이에요. 기간을 늘릴까요, 그날 활동을 {length}일 안으로 옮길까요?")
        if not phrase:
            continue
        # 일차를 나열할 때의 짧은 활동구만 복원한다. 부정·조건이 붙은 절은 그대로 해석한다.
        if re.fullmatch(r"전시\s*관람", phrase):
            phrase = "전시 보고 싶어요"
        elif phrase.endswith("하고") and phrase[:-2].strip() in rules.ACTIVITIES and not rules.AVOID.search(text[end:]):
            phrase += " 싶어요"
        elif re.fullmatch(r"걸을래(?:요)?", phrase):
            phrase = "산책할래요"
        elif phrase.endswith("고") and rules.WANT.search(text[end:]) and not rules.WANT.search(phrase):
            phrase += " 싶어요"
        # 일차는 순번이 아니라 같은 날의 추가 설명을 모으는 열쇠다.
        parts[index] = join([parts.get(index, ""), phrase])
    return parts


def join(parts):
    return ". ".join(v.strip(" ,.") for v in parts if v.strip(" ,."))


def active(text):
    """필수·회피를 날짜별 희망으로 옮기지 않는다."""
    state = analyze(text).state
    return set(state.desired + extract_experience(text).primary) - set(state.avoided + state.required)


def distribute(parts, latest, length):
    """이전에 날짜를 정하지 않았던 활동을 이중으로 반복하지 않도록 새로 알려 준 날짜부터 연결한다."""
    if not any(latest) or not parts.get(0):
        return
    targeted = {day: active(words) for day, words in latest.items() if day}
    general = []
    for phrase in SENTENCE.split(parts[0]):
        wishes = active(phrase)
        if not wishes or rules.AVOID.search(phrase) or rules.NEED.search(phrase) or rules.MONEY.search(phrase):
            general.append(phrase)
            continue
        matches = [day for day, now in targeted.items() if wishes & now or
                   (wishes & NIGHT_ACTIVITIES and now & NIGHT_ACTIVITIES)]
        # "둘째 날에만 외출"처럼 외출일을 하나 지정하면 날짜 없던 활동을 그날로 옮긴다.
        only = [day for day in targeted if re.search(r"^만\s*(?:외출|나갈|나가)", latest[day])]
        if len(only) == 1 and not matches:
            matches = only
        free = [day for day in range(1, length+1) if day not in targeted and day not in parts]
        if not matches and not free:
            raise Clarification("앞서 원하신 활동은 어느 날에 넣을까요? 날짜와 함께 유지할 활동을 알려 주세요.")
        day = (matches or free)[0]
        parts[day] = ensure_short(join([parts.get(day, ""), phrase]))
    parts[0] = join(general)


def remove_activity(text, dropped):
    """이전 활동의 이름만 걷어 내어, 같은 문장에 있던 지역·금액·다른 조건이 남게 한다."""
    if not dropped:
        return text
    kept = []
    for phrase in SENTENCE.split(text):
        terms = rules.mentions(phrase, ACTIVITY)
        for start, end, tag in reversed(terms):
            if tag in dropped:
                tail = re.sub(r"^(?:에서|에는|은|는|이|가|만|도|을|를|에|와|과)?", "", phrase[end:])
                phrase = phrase[:start] + " " + tail
        # 대상이 사라진 '보고 싶어요'는 새 미확인 희망으로 해석하지 않는다.
        if terms and not re.fullmatch(r"(?:\s|그리고|꼭|반드시|보러|해|하|가|보|추|마시|고|싶|어|요|추가|주세요|할래|원해|만|넣어)+", phrase):
            kept.append(phrase)
        elif not terms:
            kept.append(phrase)
    return join(kept)


def revise(old, latest, mood, districts, global_scope):
    """추가·정정·철회 대상만 재작성한다. '이번 일정에서 빼기'를 앞으로의 회피로 저장하지 않는다."""
    # 만은 '추가할 한 가지'의 한정이다. 기존 코스를 한 장소로 바꾸라는 뜻으로 넘기지 않는다.
    replacing = bool(CHANGE.search(latest) and not rules.ADD.search(latest))
    latest = re.sub(r"만\s*(?=추가|넣어)", " ", latest)
    before = analyze(old, mood).state
    # 이미 있는 활동을 다시 쓰면 073이 두 개의 독립 희망으로 보고 다른 날짜에 배치할 수 있다.
    latest = re.sub(r"(전시|산책|식사|카페|독서|휴식|쇼핑|등산|클럽|춤)(?:은|는|를|을)?\s*"
                    r"(?:그대로\s*(?:두고|두되)?|유지(?:하고|하되)?)",
                    lambda m: "" if m[1] in before.desired else m[1] + " 원해요. ", latest)
    latest = re.sub(r"(전시|산책|식사|카페|독서|휴식|쇼핑|등산|클럽|춤)(?:으)?로\s*"
                    r"(?:바꿔|바꾸|변경|교체)(?:해)?(?:\s*주세요)?", r"\1 원해요", latest)
    latest = re.sub(r"(?<!오래 )걷고\s*(?=싶)|걸어보고\s*(?=싶)", "산책하고 ", latest)
    removed = set()
    # '카페로 바꿔 주세요'는 교체할 이전 희망이 하나인 경우에만 자동으로 교체한다.
    if replacing and not rules.SWITCH.search(latest) and active(latest):
        prior = set(before.desired) | active(old)
        if len(prior) == 1:
            removed = prior - active(latest)
        elif len(prior) > 1 and not prior.intersection(active(latest)):
            raise Clarification("이전에 말씀하신 활동 중 어느 것을 바꿀까요? ‘산책 대신 카페’처럼 알려 주세요.")
    chunks = []
    for phrase in SENTENCE.split(latest):
        # [PnJ 적용] 특정한 '조건 철회'와 '활동 취소'를 구분한다. 해제는 한 조건을
        # 확실히 지목했을 때만 허용하며 다른 활동·예산이 함께 있으면 통째로 지우지 않는다.
        if release := RELEASE.search(phrase):
            labels = [v for _, _, v in rules.mentions(phrase, {**ACTIVITY, **rules.CONDITIONS})]
            role = "required" if release[1] == "필수" else "avoided"
            if len(labels) != 1 or labels[0] not in getattr(before, role) or not global_scope:
                raise Clarification("어느 조건을 풀까요? ‘실내 필수 조건을 철회해요’처럼 한 가지씩 알려 주세요.")
            label = labels[0]
            if any(v.label == label and v.role == role for v in mood.companions):
                raise Clarification("동행인에게 필요한 조건과 겹쳐요. 누구의 조건을 바꾸려는지 확인해 주세요.")
            keep = []
            for part in SENTENCE.split(old):
                targets = rules.targets(part)
                if not any(x[3] == label for x in targets):
                    keep.append(part)
                elif len(targets) > 1 or any(d in part for d in districts):
                    raise Clarification("한 문장에 여러 조건이 있어요. 여행 스타일에서 유지할 조건을 확인해 주세요.")
            old = join(keep)
            for source in (mood, mood.experience):
                if label in getattr(source, role):
                    getattr(source, role).remove(label)
            continue
        items = rules.mentions(phrase, ACTIVITY)
        switch = rules.SWITCH.search(phrase)
        if switch:
            left = [label for a,b,label in items if b <= switch.start()]
            if left and left[-1] in set(before.desired) | active(old) and any(a >= switch.end() for a,_,_ in items):
                removed.add(left[-1])
                phrase = phrase[switch.end():].strip()
                if not rules.WANT.search(phrase):
                    phrase += " 원해요"
        elif items and (cancel := REMOVE.search(phrase)):
            targets = [label for a,b,label in items if b <= cancel.start()]
            if targets:
                target = targets[-1]
                if target in before.avoided or target in mood.experience.avoided:
                    raise Clarification("피하고 싶다고 하신 조건은 유지하고 있어요. 그 조건을 바꾸려면 여행 스타일에서 수정해 주세요.")
                removed.add(target)
                phrase = phrase[cancel.end():].strip()
                if not rules.targets(phrase):
                    continue
        chunks.append(phrase)
    latest = join(chunks)
    if removed:
        if removed.intersection(before.required + mood.experience.required):
            raise Clarification("앞서 꼭 지켜야 한다고 하신 조건과 겹쳐요. 여행 스타일에서 필수 조건을 먼저 수정해 주세요.")
        old = remove_activity(old, removed)
        if global_scope:
            # 한 번의 대화 요청 안에서만 복제된 기분 상태를 조정한다.
            for role in ("desired", "required", "preferences"):
                setattr(mood, role, [v for v in getattr(mood, role) if v not in removed])
            for role in ("primary", "preferred", "required"):
                setattr(mood.experience, role, [v for v in getattr(mood.experience, role) if v not in removed])
    if any(HOTEL.search(s) and rules.MONEY.search(s) for s in SENTENCE.split(latest)):
        raise Clarification("숙박비는 따로 확인해야 해요. 숙박비를 뺀 여행 예산과 숙소 희망을 나눠 알려 주세요.")
    if any(HOTEL.search(s) and any(d in s for d in districts) for s in SENTENCE.split(latest)):
        raise Clarification("숙소의 지역과 방문할 지역은 다를 수 있어요. 숙박 장소와 여행할 지역을 따로 알려 주세요.")
    if rules.MONEY.search(latest) or re.search(r"예산.{0,7}(?:미정|제한\s*없|상관없|취소)", latest):
        old = rules.MONEY.sub("", old)
        if global_scope:
            mood.required = [v for v in mood.required if v not in mood.context.budget]
            mood.context.budget = []
    if any(d in latest and not re.search(re.escape(d) + r".{0,6}(피하|싫|제외)", latest) for d in districts):
        for district in districts:
            if district in old and not re.search(re.escape(district) + r".{0,6}(피하|싫|제외)", old):
                old = re.sub(re.escape(district) + r"(?:에서|으로|에|로)?", "", old)
    guard_conditions(before, mood, latest)
    return ensure_short(join([old, latest]))


def guard_conditions(before, mood, latest):
    """015는 새 희망을 항상 우선한다. 재추천에서는 이전 필수·회피 변경을 먼저 확인한다."""
    current = analyze(ensure_short(latest)).state
    avoided = set(before.avoided + mood.experience.avoided)
    required = set(before.required + mood.experience.required)
    if (avoided.intersection(active(latest)) or avoided.intersection(current.required + current.preferences)
            or required.intersection(current.avoided)):
        raise Clarification("앞서 말씀하신 필수·회피 조건과 겹쳐요. 여행 스타일에서 해당 조건을 먼저 수정해 주세요.")


def replay(turn, period, districts):
    """서버에 대화를 저장하지 않고 브라우저가 보낸 발화를 시간 순으로 다시 해석한다."""
    dates, original, notes = period(turn)
    if not dates:
        raise Clarification(notes[-1])
    parts = day_parts(original, len(dates))
    mood = turn.mood.model_copy(deep=True)
    for text in turn.refinements:
        # 이전 문장 날짜를 계속 합치면 '날짜 미정'이 과거의 명시 날짜에 밀린다.
        # 073의 달력 계산을 매 턴에 적용한 결과만 넘겨 기간을 고친 뒤 셋째 날도 지정할 수 있다.
        mood.requested_days = len(dates)
        dates, text, info = period(turn.model_copy(update={"text": text, "mood": mood,
                                                          "start_date": dates[0], "end_date": dates[-1]}))
        if not dates:
            raise Clarification(info[-1])
        notes = info if info or not dates[0] else notes
        # 달력 변경만 남은 '로 바꿔 주세요'를 모든 날짜에 방문할 별도 활동으로 전달하지 않는다.
        text = re.sub(r"^(?:날짜[를는]?\s*)?(?:으?로\s*)?(?:바꿔|변경)(?:해)?(?:\s*주세요)?[.!\s]*", "", text)
        if any(day > len(dates) and words for day, words in parts.items()):
            raise Clarification("바뀐 기간을 벗어나는 일정이 있어요. 여행 스타일에서 유지할 날짜별 활동을 알려 주세요.")
        latest = day_parts(text, len(dates))
        # 일차를 생략한 수정 대상을 함부로 모든 날짜에 적용하지 않는다.
        common = latest[0]
        if not any(latest) and rules.mentions(common, ACTIVITY) and any(parts):
            if REMOVE.search(common) or CHANGE.search(common) or rules.ADD.search(common):
                labels = {tag for _, _, tag in rules.mentions(common, ACTIVITY)}
                matched = [k for k, v in parts.items() if active(v) & labels]
                if len(matched) != 1:
                    raise Clarification("어느 날 일정을 바꿀까요? ‘둘째 날 산책 대신 카페’처럼 알려 주세요.")
                latest = {matched[0]: common}
        # 공통 회피·필수와 일차별 정정의 충돌은 015에서 최신 희망으로 덮기 전에 확인한다.
        common_state = analyze(parts[0], mood).state
        for day, phrase in latest.items():
            if day:
                guard_conditions(common_state, mood, phrase)
            elif phrase:
                for key, words in parts.items():
                    if key:
                        guard_conditions(analyze(words, mood).state, mood, phrase)
        if any(latest) and DAY_SPECIFIC.search(text):
            distribute(parts, latest, len(dates))
        for day, phrase in latest.items():
            if day and phrase and (active(phrase) or CHANGE.search(phrase)) and re.fullmatch(
                    r"(?:자유\s*(?:일정|시간)|비워\s*(?:줘|주세요|두고 싶어))[으로요 .!]*", parts.get(day,"")):
                parts[day] = ""
            if phrase:
                parts[day] = revise(parts.get(day, ""), phrase, mood, districts, day == 0)
    mood.requested_days = len(dates)
    words = join([parts[0], *(f"{k}일차 {parts[k]}" for k in sorted(parts) if k and parts[k])])
    return turn.model_copy(update={"text": ensure_short(words), "mood": mood,
                                   "start_date": dates[0], "end_date": dates[-1]}), notes


def accommodation(text):
    """새 숙박 희망만 분리한다. 이미 잡은 숙소 위치와 숙소 반경 필수 검사는 073에 남긴다."""
    kind, kept = None, []
    for phrase in SENTENCE.split(text):
        hit = HOTEL.search(phrase)
        if not hit or re.search(r"(?:있어|있고|있는데|잡았|예약했|묵고\s*있|(?:호텔|숙소)\s*(?:근처|주변|도보))", phrase):
            kept.append(phrase)
            continue
        if REMOVE.search(phrase) or NO_STAY.search(phrase[hit.end():]):
            kind = None
        elif re.search(r"추천|근처|주변|묵|숙박|머물|잡고|하룻밤|\d+\s*박|자고|잡아", phrase):
            kind = "호텔" if "호텔" in phrase else kind or "숙소"
        else:
            kept.append(phrase)
            continue
        # 숙소와 같은 절에 있던 활동·금액·제약을 함께 버리지 않는다.
        before = re.sub(r"(?:그곳|그|해당\s*장소)?\s*(?:근처|주변|인근)(?:에서|에|의)?\s*$", "", phrase[:hit.start()])
        tail = phrase[hit.end():]
        # ‘춤추고 호텔에 묵고 싶어’의 마지막 희망 어미는 앞 동작에도 걸린다.
        if re.search(r"(?:고|며)\s*$",before) and rules.WANT.search(tail) and not rules.WANT.search(before):
            before += " 싶어요"
        kept.append(before)
        if rules.targets(tail) or rules.NEED.search(tail) or rules.AVOID.search(tail) or DAY_SPECIFIC.search(tail):
            kept.append(tail)
    return (kind, join(kept)) if HOTEL.search(text) else (None, text)


def link_stay(course, kind, after_night, notes):
    """실제 방문 ID 대신 숙박 희망만 저장한다. 공통 일정에서 원래 장소와 날짜를 그대로 사용한다."""
    if not kind:
        return course
    days = list(course["days"])
    choices = [(i, s) for i, d in enumerate(days) for s in d["stops"] if s["role"] == "anchor"]
    if after_night:
        choices = [(i,s) for i,s in choices if set(s["place"].get("activities", [])) & {"야간 활동", "클럽", "자유 댄스"}]
    checks = [*course["checks"], *notes]
    if choices:
        index, anchor = choices[0]
        days[index] = {**days[index], "lodging_request": {
            "kind": kind, "near_place_id": anchor["place"]["id"], "status":"unverified"}}
        if index + 1 == len(days):
            checks.append("마지막 날 방문 뒤 숙박하면 선택 기간을 넘길 수 있어요. 숙박일을 확인해 주세요.")
    return {**course, "days":days, "checks":list(dict.fromkeys(checks))}
