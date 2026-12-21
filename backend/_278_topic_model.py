"""수다의 여행 질문 → 도메인 한 개 또는 판단 보류. 편집·추천·저장 권한이 없다.
[수업 기반] 06_NLP 자연어 처리/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 셀 13~14.
[PnJ 적용] 277의 문자 TF-IDF·로지스틱 회귀를 서비스에서 학습 도구나 pickle 없이 계산한다.
"""
from functools import lru_cache
from hashlib import blake2s
import json
import math
import os
from pathlib import Path
import re

MODEL_PATH = Path(__file__).resolve().parents[1] / "data/models/companion_followup/topic.json"
TOPICS = ("관광", "숙소", "식당", "지하철", "택시")
# 한 번에 도메인 하나만 분류하도록 훈련했다. 여러 대상을 함께 묻는 경우에는
# 모델이 자신 있게 한 가지만 골라도 질문의 초점을 보장할 수 없다.
DOMAINS = {
    "관광": r"관광|명소|전시|박물관|공원|유적|궁궐|미술관|가볼|놀러|구경|볼거리|놀거리",
    "숙소": r"숙박|숙소|호텔|묵을|묵고|펜션|모텔|민박|객실|게스트하우스|체크인|조식|리조트",
    "식당": r"식당|맛집|음식점|한식|양식|중식|일식|식사|인도요리|먹을|먹고|점심|저녁|갈비|레스토랑",
    "지하철": r"지하철|환승|호선|전철|막차",
    "택시": r"택시|콜밴",
}


def normalize(text):
    return re.sub(r"[^가-힣a-z0-9]", "", text.casefold())[:400]


def features(text, previous=""):
    """정답 슬롯이나 시스템 응답을 읽지 않고 현재와 직전 요청의 단서를 분리한다."""
    for prefix, raw in (("c", text), ("p", previous)):
        source = normalize(raw)
        for size in (2, 3, 4):
            for i in range(len(source) - size + 1):
                # 가중치 파일에 원문 조각이나 사용자 문장을 저장하지 않는다.
                value = prefix + source[i:i + size]
                yield blake2s(value.encode(), digest_size=8).hexdigest()


@lru_cache(maxsize=1)
def _load(path, stamp):
    # 파일이 바뀌면 새로 읽는다. 원문이나 예측값은 캐시하지 않는다.
    data = json.loads(path.read_bytes())
    if (data["format"] != "pnj-topic-v1" or tuple(data["classes"]) != TOPICS
            or not 0.60 <= data["threshold"] <= 0.95 or not isinstance(data["terms"], dict)):
        return None
    return data


def predict(model, text, previous=""):
    selected = [model["terms"][key] for key in sorted(set(features(text, previous))) if key in model["terms"]]
    if not selected:
        return None, 0.0
    length = math.sqrt(sum(row[0] ** 2 for row in selected))
    logits = [bias + sum(row[i + 1] * row[0] for row in selected) / length
              for i, bias in enumerate(model["bias"])]
    best = max(logits)
    score = 1 / sum(math.exp(value - best) for value in logits)
    return TOPICS[logits.index(best)], score


def topic_hint(text: str, previous: str = "") -> str | None:
    """등록 파일이 없거나 다른 주제·정정·부정일 때는 기존 처리로 돌아간다."""
    if os.getenv("PNJ_TOPIC_MODEL", "").strip().lower() in {"off", "0", "false"}:
        return None
    current = normalize(text)
    if len(current) < 4 or re.search(
            r"말고|빼|말아|않|아닌|제외|싫|없애|취소|삭제|바꾸|바꿔|수정|추가|그만|구매|구입|배송|사는법|쇼핑|사고싶", current):
        return None
    subjects = {name for name, terms in DOMAINS.items() if re.search(terms, current)}
    if len(subjects) != 1:
        return None
    try:
        stat = MODEL_PATH.stat()
        if stat.st_size > 10_000_000:
            return None
        model = _load(MODEL_PATH, (stat.st_mtime_ns, stat.st_size))
        if model:
            topic, score = predict(model, text, previous)
            if score >= model["threshold"] and topic in subjects:
                return topic
    except (OSError, ValueError, ArithmeticError, LookupError, TypeError, RecursionError):
        # 모델은 선택 사항이다. 잘못된 파일 때문에 기존 수다가 멈추면 안 된다.
        return None
    return None
