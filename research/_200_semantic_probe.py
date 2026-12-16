"""175의 자체 표현 → 060 SBERT 검색 → 174 개발 기준 고정 → 196 합성 발화의 D/E 차이.
[수업 기반] 06/07 BERT 문맥기반 검색 의도 분석.ipynb 셀 2 질의·문서, 셀 3 SBERT 소개,
06/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 셀 14 개발 기준과 평가 분리.
[변경 이유] 사전 학습이나 새 모델 설치 없이 060의 기존 CPU 인코더만 쓴다. 관광·회원 DB,
추천·의도 계약·벡터 파일을 읽거나 변경하지 않는다. 합성 평가 전용이며 앱에 연결하지 않는다.
"""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re
from time import perf_counter

import numpy as np

from backend import _060_semantic_search as sbert
from backend import _176_talk as talk
from research import _190_context_eval as evaluation
from research._186_corpus import OUT, PROJECT

DEV = PROJECT / "tests/174_plus_dialog_cases.json"
WORDS = PROJECT / "backend/175_daily_words.json"
GENERIC = "제가 뜻을 정확히 짚지 못했어요. 어떤 부분을 먼저 살펴보면 좋을까요?"
MARGIN = 0.06
THRESHOLDS = tuple(i / 100 for i in range(50, 101))
POLICY = {
    "calibration": "174 dev 첫 발화 37건, cue와 정확히 일치하면 적중. '-'와 다른 표지는 모두 불일치로 센다.",
    "rule": "D 응답과 무관하게 전체 개발 질의를 검색한다. 다른 표지와 0.06 이상 차이, "
            "0.50~1.00까지 0.01 간격에서 적중 1건 이상·오탐 0건인 최저 문턱. 없으면 E 보류.",
    "use": "이전 발화 없는 한국어에서 D가 단일 일반 재질문을 할 때만 검토. "
           "주체·시점·부정·조건·정정·모호성 단서가 있으면 D 유지. 표현별 확인 질문 한 개만 허용.",
    "test": "196 전체. D와 달라진 질문, 실제 탐색 건수와 지연, 정책 적용 전 전체 검색 상위 후보를 분리한다.",
    "diagnosis": "174에서 오탐 0과 적중을 함께 만족한 문턱이 없었다. 분석 전용으로 적중 수가 "
                 "가장 많은 문턱 중 가장 높은 것을 사용한다. 이 후보는 E 응답에 추가하지 않는다.",
    "grading": "문턱을 넘은 검색 후보와 E 변경 답은 원문에서 해당 당사자·현재 감정 또는 "
               "구체적 활동 희망을 뒷받침하는지 판독한다. 타인·과거·부정·반전·미언급은 오탐, "
               "복수 해석은 보류. 검색이 비어 있으면 오탐률은 산출하지 않는다. 사람 평가가 아니다.",
}
HOLD = re.compile(
    r"친구|동료|가족|엄마|아빠|부모|동생|언니|형|오빠|누나|이모|조카|할머|할아버|어머니|아버지|"
    r"남친|여친|부부|아내|남편|아이|배우자|동행|다른\s*사람|누군가|선생|선배|후배|동생|같이|우리|함께|"
    r"한다던|한대|라던|라더|래요|말했|전해|던데|보내|들었|남이|남의|걔|그분|이분|저분|님(?:이|은|께)|"
    r"어제|과거|예전|내일|다음|나중|한때|그때|아까|전에는|아침에|저녁에|시간|요일|오늘은.+지금|"
    r"았|었|였|했|지난|이라면|만약|경우|라면|아마|모르|글쎄|헷갈|애매|미정|귀찮|망설|고민|"
    r"거절|싫|안\s*|못|않|보류|없|아니|아냐|대신|피해|폐기|취소|포기|철회|말고|금지|거부|싫어|"
    r"그대로|기존|다시|바꿔|변경|빼고|추가|하지만|그런데|근데|지만|더라도|반면|인지|기대|농담|비꼬|"
    r"가격|요금|예산|필요한|만\s*(?:가능|추천)|결제|수령|접근|알러지|채식|비건|약속|제한|조건|보장|예약|"
    r"안전|가능|필수|무조건|꼭|해야|때만|마감|막차|시까지|시부터|계단|휠체어|이동|할인|저장|"
    r"[0-9A-Za-zㄱ-ㅎㅏ-ㅣ?!？…“”‘’'\"/;,:]|[.。]\s*[^.。]"
)
# [PnJ 적용] 후보가 맞아도 사전 뜻풀이를 사용자 상태로 확정하지 않는다. 질문으로 자연스럽게
# 확인할 표현이 없거나 안전이 걸린 활동이면 추가 질문도 하지 않는다. 새 상태 저장은 없다.
MOOD = {
    "피로":"기운이 많이 빠진 느낌", "기쁨":"기분이 좋은 쪽", "허탈":"허탈한 마음",
    "당황":"당황스러운 마음", "활기":"기운이 나는 쪽", "무료함":"좀 심심한 느낌",
    "처짐":"기운이 가라앉는 쪽", "분노":"화가 나는 쪽", "시원섭섭":"시원섭섭한 마음",
}
DISALLOWED = {"혼술","클럽","배달","넷플릭스"}
FIRST_PERSON = re.compile(r"내가|저는|제가|나는|^난\s|기분|마음|느낌|내\s*몸|기운")


def make_index():
    """각 활성 표제의 예문과 일상어 뜻을 별도 문서로 만들어 메모리에서만 비교한다."""
    for name, expected in sbert.FILES.items():
        with (sbert.MODEL_DIR / name).open("rb") as file:
            import hashlib
            if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                raise ValueError("기존 060 파일 지문 불일치")
    items, documents = [], []
    for section in ("entries","context_entries"):
        for word in talk.LEXICON[section]:
            if not word["service"]:
                continue
            label = word.get("emotion") or word["activity"]
            for field in ("example", "meaning"):
                documents.append(word[field])
                items.append((label, word["word"], field))
    return items, sbert.encode(documents)


def search(text, index):
    # [추가 개념] 060에서 길이를 1로 맞춘 벡터의 내적이 코사인 유사도다. 뜻이 같은 다른
    # 예문과 경쟁시키지 않도록 표지마다 최고값 한 개만 남긴다. 감정 강도와 확률이 아니다.
    items, vectors = index
    scores = np.clip(vectors @ sbert.encode([text])[0],-1,1)
    best = {}
    for (label,word,field),score in zip(items,scores,strict=True):
        if label not in best or score > best[label]["score"]:
            best[label] = dict(label=label, word=word, field=field, score=float(score))
    one, two = sorted(best.values(), key=lambda x:(-x["score"],x["label"]))[:2]
    return dict(**one, second=two["label"], gap=one["score"]-two["score"])


def passes(hit, threshold):
    return threshold is not None and hit['score'] >= threshold and hit['gap'] >= MARGIN


def fit_dev(index):
    """문턱은 기존 dev 37개로만 선택한다. 이 함수는 196 파일과 판독지에 접근하지 않는다."""
    rows = [r for r in evaluation.read(DEV)["rows"] if r["split"]=="dev" and not r["prior"]]
    if len(rows) != 37:
        raise ValueError("174 dev 첫 발화 수를 확인하세요.")
    results = [dict(family=r['family'],cue=r['cue'],**search(r['text'],index)) for r in rows]
    grid = []
    for threshold in THRESHOLDS:
        accepted = [r for r in results if passes(r,threshold)]
        tp = sum(r['label']==r['cue'] for r in accepted)
        grid.append(dict(threshold=threshold, correct=tp, wrong=len(accepted)-tp,
                         abstained=len(results)-len(accepted)))
    selected = next((r for r in grid if r['correct'] and not r['wrong']),None)
    diagnostic = max(grid,key=lambda r:(r['correct'],r['threshold']))
    return dict(n=len(rows), annotated=sum(r['cue']!='-' for r in rows), grid=grid,
                selected=selected, diagnostic=diagnostic, rows=results)


def reason_to_hold(text, prior, original):
    if prior:
        return "history"
    if not isinstance(text,str) or len(re.findall('[가-힣]',text)) < 4 or len(text)>80:
        return "language_or_short"
    if original != GENERIC:
        return "D_specific_or_other"
    if (HOLD.search(text) or talk.RELATION.search(text) or talk.UNSURE.search(text)
            or talk.PAUSE.search(text) or talk.DROP.search(text) or talk.DEVICE.search(text)
            or talk.GAME.search(text) or talk.daily.PAST.search(text) or talk.daily.QUOTE.search(text)):
        return "scope_or_ambiguity"
    data = talk.daily.describe(text)
    if data["language"] != 'ko' or not data["parse_failed"] or any(data[key] for key in (
        "user_uncertain","others","past_emotions","wanted_moods","conditional","required",
        "preferences","avoided","changes","past_wishes","unknown","inferred")):
        return "other_condition"
    return None


def question(text, label):
    if label in DISALLOWED:
        return None
    if label in MOOD and FIRST_PERSON.search(text) and not talk.REQUEST.search(text):
        return f"혹시 지금은 {MOOD[label]}에 가까우세요?"
    phrase = talk.GOAL.get(label) or talk.EXTRA_GOAL.get(label)
    if phrase and talk.ASK.search(text):
        return f"혹시 {phrase}고 싶으신 걸까요?"
    return None


def probe(text, prior, original, index, threshold):
    reason = reason_to_hold(text,prior,original)
    if reason or threshold is None:
        return original, reason or "no_threshold", None
    try:
        hit = search(text,index)
    except (RuntimeError, ValueError, OSError):
        return original,"unavailable",None
    if not passes(hit, threshold):
        return original, "below_threshold", hit
    answer = question(text,hit["label"])
    return answer or original, "ask" if answer else "no_supported_question", hit


def summary(ms):
    return dict(n=len(ms), median=float(np.median(ms)), p95=float(np.percentile(ms,95)), maximum=max(ms))


def evaluate(index, threshold, diagnostic_threshold):
    # [변경 이유] 문턱·보류·질문 형식을 고정한 다음에만 196을 연다. 광범위 검색 진단은 E의
    # 추가 비용과 분리한다. 기존 D 답을 계산한 뒤 같은 입력·답을 E에 건네서 변경분만 구한다.
    rows = evaluation.cases(transfer=True)
    if len(rows) != 50:
        raise ValueError("196 문항 수를 확인하세요.")
    output, routes = [], Counter()
    timing = {name:[] for name in ("D","E_increment","E_total","offline_full_search")}
    for row in rows:
        text, prior = row['text'], tuple(row['prior'])
        start = perf_counter()
        d = talk.trial_reply(text,"D",prior)
        pivot = perf_counter()
        e, route, operational = probe(text,prior,d,index,threshold)
        end = perf_counter()
        routes[route] += 1
        independent = perf_counter()
        all_hit = search(text,index)
        timing['offline_full_search'].append(1000*(perf_counter()-independent))
        timing['D'].append(1000*(pivot-start))
        timing['E_increment'].append(1000*(end-pivot))
        timing['E_total'].append(1000*(end-start))
        out = dict(id=row['id'], route=route, changed=d!=e, diagnostic=all_hit,
                   diagnostic_pass=passes(all_hit,diagnostic_threshold), operational=operational)
        if d!=e:
            out.update(D=d,E=e)
        output.append(out)
    return dict(n=len(output), routes=routes, changed=sum(item['changed'] for item in output),
                searched=sum(item['operational'] is not None for item in output),
                diagnostic_pass=sum(item['diagnostic_pass'] for item in output),
                timing_ms={k:summary(v) for k,v in timing.items()}, rows=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", help="174 실행 단계에서 출력한 정책 지문")
    args = parser.parse_args()
    phase = perf_counter()
    index = make_index()
    index_ms = (perf_counter() - phase)*1000
    dev = fit_dev(index)
    threshold = dev['selected']['threshold'] if dev['selected'] else None
    diagnostic_threshold = dev['diagnostic']['threshold']
    paths = [Path(__file__), DEV, WORDS, Path(sbert.__file__), Path(talk.__file__), Path(evaluation.__file__)]
    policies = dict(criteria=POLICY, fixed_196=evaluation.SECOND_FIXED, threshold=threshold, margin=MARGIN,
                    diagnostic_threshold=diagnostic_threshold,
                    sources={p.name:evaluation.digest(p) for p in paths})
    stamp = sha256(json.dumps(policies,ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest()
    print("174 dev",dev['selected'],"진단 전용",dev['diagnostic'],"정책 지문",stamp)
    if not args.confirm:
        return
    if args.confirm != stamp:
        raise ValueError("출력 확인 전에 고정한 정책과 다릅니다.")
    transfer = evaluate(index,threshold,diagnostic_threshold)
    output = dict(policy=policies, policy_sha256=stamp, model=sbert.MODEL, revision=sbert.REVISION,
                  files=sbert.FILES,versions={name:version(name) for name in ("onnxruntime","tokenizers","numpy")},
                  provider="CPUExecutionProvider", documents=len(index[0]),index_ms=index_ms,
                  dev=dev, transfer=transfer, weight_updates=0, vector_cache_writes=0)
    OUT.mkdir(exist_ok=True, parents=True)
    evaluation.write(OUT/"semantic.json",output)
    print({k:v for k,v in transfer.items() if k!="rows"})


if __name__ == "__main__":
    main()
