"""공개 장소 설명과 질의를 벡터로 표현해 코사인 유사도를 계산한다.

06_NLP/07 BERT 문맥기반 검색 의도 분석.ipynb 셀 2의 질의·문서 구분과 셀 3의 SBERT 개념을 따른다.
입력은 검증된 공개 장소 사전과 질의, 출력은 장소 ID별 코사인값과 계산 상태다.
"""
import argparse
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
MODEL_DIR = ROOT / "data/models/tourism" / REVISION
FILES = {
    "onnx/model_quint8_avx2.onnx": "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
    "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
}
CATALOG = ROOT / "data/processed/tourism/recommendations.json"
CACHE_DIR = ROOT / "data/cache/tourism/sbert"
DOC_VERSION = "place-ko-en-category-activity-description-single-v1"
DIMENSION = 384
COMPARISON_OUTPUT = ROOT / "data/processed/tourism/phase8-search-comparison.json"


def download_model():
    """명시적인 준비 명령에서만 공개 파일 두 개를 받는다. 요청 처리 중에는 외부 접속이 없다."""
    for name, expected in FILES.items():
        target = MODEL_DIR / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file():
            with target.open("rb") as existing:
                if hashlib.file_digest(existing, "sha256").hexdigest() == expected:
                    continue
        # [추가 개념] 고정 버전과 SHA-256으로 콘텐츠를 확인한 뒤에만 운영 경로에 배치한다.
        temp = None
        try:
            with urlopen(f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}", timeout=90) as source:
                with NamedTemporaryFile(dir=target.parent, delete=False) as buf:
                    temp = Path(buf.name)
                    digest = hashlib.sha256()
                    while chunk := source.read(1024 * 1024):
                        digest.update(chunk)
                        buf.write(chunk)
            if digest.hexdigest() != expected:
                raise ValueError(f"공식 체크섬이 다른 파일: {name}")
            os.replace(temp, target)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def encoder():
    """추론 세션은 프로세스별로 재사용한다. CPU에서도 문장 모델을 실행하도록 공식 ONNX를 읽는다."""
    import onnxruntime as ort
    from tokenizers import Tokenizer

    try:
        tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        tokenizer.enable_truncation(max_length=128)
        tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        settings = ort.SessionOptions()
        settings.intra_op_num_threads = 2
        session = ort.InferenceSession(str(MODEL_DIR / "onnx/model_quint8_avx2.onnx"), settings,
                                       providers=["CPUExecutionProvider"])
    except Exception as error:
        # 두 네이티브 라이브러리의 파일 오류 상속 구조가 다르므로 외부 호출 경계에서만 통일한다.
        raise ValueError("로컬 토크나이저나 양자화 모델을 열 수 없습니다.") from error
    return tokenizer, session


def encode(texts):
    """[PnJ 적용] 패딩을 제외한 토큰 평균을 길이 1로 맞춰, 장소와 요청의 내적이 코사인이 되게 한다."""
    import numpy as np

    tokenizer, session = encoder()
    vectors = []
    for text in texts:
        # [변경 이유] 이 ONNX는 배치의 값 범위로 동적 양자화한다. 한 문서씩 처리해 캐시 순서에
        # 따라 같은 장소의 벡터가 달라지지 않게 한다. 장소 수십 건의 비용은 사전 계산 시 한 번만 든다.
        item = tokenizer.encode(text)
        masks = np.asarray([item.attention_mask], dtype=np.int64)
        ids = np.asarray([item.ids], dtype=np.int64)
        inputs = {"input_ids": ids, "attention_mask": masks}
        if any(node.name == "token_type_ids" for node in session.get_inputs()):
            inputs["token_type_ids"] = np.zeros_like(ids)
        try:
            hidden = session.run(None, inputs)[0]
        except Exception as error:
            raise ValueError("로컬 인코더 추론에 실패했습니다.") from error
        mask = masks[:, :, None].astype("float32")
        mean = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
        vectors.append(mean / np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-12))
    result = np.concatenate(vectors)
    if result.shape != (len(texts), DIMENSION) or not np.isfinite(result).all():
        raise ValueError("문장 벡터의 크기 또는 값이 올바르지 않습니다.")
    return result


def document(place):
    """ID와 설명은 공개 자료에서만 취한다. 두 언어 이름과 활동을 긴 본문 앞에 둔다."""
    parts = [place.get("name_ko"), place.get("name_en"), place.get("category"),
             " ".join(place.get("activities") or []), place.get("description")]
    return ". ".join(value for value in parts if value)


def document_vectors(places):
    """공개 장소만 디스크에 캐시한다. 입력 문서나 모델이 달라지면 각 장소의 캐시도 바뀐다."""
    import numpy as np

    docs = [document(place) for place in places]
    paths = []
    vectors = []
    missing = []
    for i, doc in enumerate(docs):
        key = hashlib.sha256(f"{REVISION}\n{DOC_VERSION}\n{doc}".encode()).hexdigest()
        path = CACHE_DIR / (key + ".npy")
        paths.append(path)
        vec = None
        if path.is_file():
            try:
                candidate = np.load(path, allow_pickle=False)
                if (candidate.shape == (DIMENSION,) and candidate.dtype == np.float32
                        and np.isclose(np.linalg.norm(candidate), 1, atol=0.001)):
                    vec = candidate
            except (ValueError, OSError, EOFError):
                pass  # 중단된 캐시는 공개 장소 설명으로 다시 계산할 수 있다.
        if vec is None:
            missing.append(i)
        vectors.append(vec)
    if missing:
        fresh = encode([docs[i] for i in missing])
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for i, vec in zip(missing, fresh, strict=True):
            with NamedTemporaryFile(dir=CACHE_DIR, delete=False) as tmp:
                np.save(tmp, vec, allow_pickle=False)
            try:
                os.replace(tmp.name, paths[i])
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            vectors[i] = vec
    return np.stack(vectors), len(missing)


def semantic_scores(query, places):
    """요청 안에서만 질의 벡터를 만들어 ID별 원 코사인을 돌려준다. 조건 판정은 추천 단계에서 수행한다."""
    if not query or not query.strip():
        return {}, "empty_query"
    if not places:
        return {}, "empty_candidates"
    if not all((MODEL_DIR / name).is_file() for name in FILES):
        return {}, "unavailable"
    try:
        vectors, _ = document_vectors(places)
        similarities = (vectors @ encode([query])[0]).clip(-1, 1)
        return {place["id"]: float(score) for place, score in zip(places, similarities, strict=True)}, "ok"
    except (ImportError, OSError, ValueError, RuntimeError):
        return {}, "unavailable"


def compare():
    """연구 명령에서만 기존 056의 동결 BERT를 읽어, 같은 공개 장소·문서·질의로 세 순위를 비교한다."""
    from backend import _053_tourism_mcp as catalog
    from backend._054_tourism_graph import TourismRequest, analyze_request, classify_request
    from research import _056_tourism_search as baseline

    snapshot = CATALOG.read_bytes()
    places = [p for p in json.loads(snapshot)["places"] if p["kind"] == "place"]
    docs = [document(p) for p in places]
    questions = [*baseline.QUESTIONS, "I would like somewhere quiet to rest.",
                 "I want to try dancing and meet new people.", "I want to explore an unusual art exhibition.",
                 "I want to avoid crowded places."]
    if not places:
        raise ValueError("공개 장소 카탈로그가 비어 있습니다.")

    # 같은 질의·문서 배열로 계산한다. 공개 고정 예문만 보고서에 쓰고 실제 사용자 입력은 저장하지 않는다.
    start = perf_counter()
    bert, bert_id = baseline.encode([*questions, *docs])
    bert_scores = bert[:len(questions)] @ bert[len(questions):].T
    bert_seconds = perf_counter() - start
    start = perf_counter()
    vecs, missing = document_vectors(places)
    qvecs = encode(questions)
    sbert_scores = qvecs @ vecs.T
    sbert_seconds = perf_counter() - start
    rows = []
    for i, question in enumerate(questions):
        state = {"request": TourismRequest(text=question, kind="place")}
        state.update(analyze_request(state))
        filters = classify_request(state)["filters"]
        matched = [p for p in places if catalog.matches(catalog.Place.model_validate(p), filters, "place")]
        ids = {p["id"] for p in matched}
        row = {"question": question, "keyword_count": len(matched), "filters": filters.model_dump(),
               "keyword_top3": [p["name_ko"] for p in matched[:3]]}
        for name, values in (("mbert", bert_scores[i]), ("sbert", sbert_scores[i])):
            order = sorted(range(len(places)), key=lambda j: (-float(values[j]), places[j]["id"]))
            ranked = [{"id": places[j]["id"], "name": places[j]["name_ko"],
                       "cosine": round(float(values[j]), 5), "passes_keyword_filters": places[j]["id"] in ids}
                      for j in order]
            row[name + "_top3"] = ranked[:3]
            row[name + "_after_phase7_filters"] = [r for r in ranked if r["passes_keyword_filters"]][:3]
        rows.append(row)
    if CATALOG.read_bytes() != snapshot:
        raise ValueError("비교 도중 원천이 변경되었습니다. 다시 실행하세요.")
    return {"catalog_sha256": hashlib.sha256(snapshot).hexdigest(), "places": len(places),
            "sbert": MODEL + "@" + REVISION, "mbert": bert_id,
            "prepare_and_encode_seconds": {"sbert_cpu": round(sbert_seconds, 3), "mbert": round(bert_seconds, 3)},
            "sbert_place_vectors_rebuilt": missing,
            "translation_pair_cosine": [round(float(qvecs[j] @ qvecs[j+4]), 5) for j in range(4)],
            "results": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("download", "prepare", "compare"))
    args = parser.parse_args()
    if args.command == "download":
        download_model()
        print(f"모델 체크섬 확인: {MODEL}@{REVISION}")
    elif args.command == "compare":
        report = compare()
        COMPARISON_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=COMPARISON_OUTPUT.parent, mode="w", encoding="utf8", delete=False) as out:
            json.dump(report, out, ensure_ascii=False, indent=2, allow_nan=False)
            out.write("\n")
        Path(out.name).replace(COMPARISON_OUTPUT)
        print(f"{report['places']}곳, {len(report['results'])}문장 비교: {COMPARISON_OUTPUT}")
    else:
        places = json.loads(CATALOG.read_text(encoding="utf-8"))["places"]
        started = perf_counter()
        _, missing = document_vectors(places)
        print(f"{len(places)}건 중 {missing}건 생성, {perf_counter() - started:.3f}초")


if __name__ == "__main__":
    main()
