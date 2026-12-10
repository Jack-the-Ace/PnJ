"""고정된 개발 질문 네 개로 PnJ의 장소 검색과 문장 임베딩 후보를 비교한다.

06_NLP의 07 BERT 문맥기반 검색 의도 분석.ipynb 셀 2(질의·문서), 셀 3(SBERT 설치 언급).
입력은 052 공개 카탈로그와 로컬 모델이다. 출력은 후보명·코사인 유사도·서버 조건 확인 결과다.
"""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from backend import _053_tourism_mcp as catalog
from backend._054_tourism_graph import TourismRequest, analyze_request, classify_request
from ._041_reviewed_training import offline


QUESTIONS = (
    "조용한 곳에서 쉬고 싶어.",
    "직접 춤추고 새로운 사람들과 어울리고 싶어.",
    "색다른 전시를 구경하고 싶어.",
    "사람이 많은 곳은 피하고 싶어.",
)
BERT_ID = "bert-base-multilingual-cased"
BERT_REVISION = "3f076fdb1ab68d5b2880cb87a0886f315b8146f8"


def describe(place):
    """원천 설명과 PnJ 활동 태그를 함께 색인한다. 회원 발화나 시험 정답은 색인에 넣지 않는다."""
    return " ".join(filter(None, (place.name_ko, place.category, place.description, " ".join(place.activities))))


def encode(texts, sbert_dir=None):
    """[추가 개념] 검색 전용 SBERT가 없으면 보유한 동결 mBERT의 토큰 평균을 실제로 비교한다."""
    offline()  # 041과 같은 로컬 PyTorch 설정으로 TensorFlow 자동 로딩과 외부 조회를 막는다.
    if sbert_dir:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(str(sbert_dir.resolve()), local_files_only=True)
        return model.encode(texts, normalize_embeddings=True), "local SBERT: " + sbert_dir.name

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, BertTokenizer

    # 설치된 Transformers는 모델 이름으로 부가 메타데이터를 조회할 수 있어 실제 캐시 폴더를 넘긴다.
    folder = snapshot_download(BERT_ID, revision=BERT_REVISION, local_files_only=True)
    tokenizer = BertTokenizer.from_pretrained(folder, local_files_only=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModel.from_pretrained(folder, local_files_only=True).to(device).eval()
    batches = []
    with torch.inference_mode():
        for start in range(0, len(texts), 8):
            batch = tokenizer(texts[start:start + 8], padding=True, truncation=True, max_length=256,
                              return_tensors="pt").to(device)
            # 패딩 위치를 평균에서 빼고 길이를 1로 맞추면 내적이 코사인 유사도가 된다.
            mask = batch["attention_mask"].unsqueeze(-1)
            hidden = model(**batch).last_hidden_state
            mean = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp_min(1)
            batches.append(torch.nn.functional.normalize(mean, dim=1).cpu())
    return torch.cat(batches).numpy(), f"{BERT_ID}@{BERT_REVISION} / mean / {device}"


def compare(sbert_dir=None):
    """두 방법이 같은 장소를 본다. 임베딩 상위 후보와 서버 조건을 확인한 후보를 따로 남긴다."""
    import numpy as np

    snapshot = catalog.CATALOG.read_bytes()
    places = [p for p in catalog.read_places() if p.kind == "place"]
    if not places:
        raise ValueError("먼저 052로 공식 서울 장소 자료를 확보하세요.")
    docs = [describe(p) for p in places]
    # 공개 장소 벡터만 캐시한다. 모델·전처리·원문 문서가 달라지면 새 키가 생긴다.
    signature = json.dumps([BERT_REVISION, "bert-mean-pad-mask-256-v1", docs], ensure_ascii=False)
    key = hashlib.sha256(signature.encode()).hexdigest()
    cache = catalog.CATALOG.parents[2] / "cache/tourism" / (key + ".npy")
    hit = False
    start = perf_counter()
    if not sbert_dir and cache.is_file():
        try:
            doc_vectors = np.load(cache, allow_pickle=False)
            hit = doc_vectors.shape == (len(places), 768) and np.isfinite(doc_vectors).all()
        except (OSError, ValueError, EOFError):
            pass  # 재생성 가능한 캐시다. 공식 원본·정제 파일에는 손대지 않는다.
    if hit:
        queries, encoder = encode(QUESTIONS)
    else:
        vectors, encoder = encode([*QUESTIONS, *docs], sbert_dir)
        queries, doc_vectors = vectors[:len(QUESTIONS)], vectors[len(QUESTIONS):]
        if not sbert_dir:
            cache.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=cache.parent, delete=False) as tmp:
                np.save(tmp, doc_vectors, allow_pickle=False)
            Path(tmp.name).replace(cache)
    similarities = queries @ doc_vectors.T
    elapsed = perf_counter() - start
    rows = []
    for i, question in enumerate(QUESTIONS):
        state = {"request": TourismRequest(text=question, kind="place")}
        state.update(analyze_request(state))
        filters = classify_request(state)["filters"]
        # 앱 MCP 서버의 같은 키워드·활동·조건 판정 함수를 호출한다. MCP 통신 검증은 별도다.
        matched = [p for p in places if catalog.matches(p, filters, "place")]
        matched_ids = {p.id for p in matched}
        order = sorted(range(len(places)), key=lambda j: -float(similarities[i, j]))
        ranked = [{"id": places[j].id, "name": places[j].name_ko,
                   "cosine": round(float(similarities[i, j]), 5),
                   "passes_catalog_filters": places[j].id in matched_ids} for j in order]
        rows.append({"question": question, "filters": filters.model_dump(),
                     "keyword_top3": [{"id": p.id, "name": p.name_ko} for p in matched[:3]],
                     "embedding_raw_top3": ranked[:3],
                     "embedding_after_catalog_filters_top3": [r for r in ranked if r["passes_catalog_filters"]][:3]})
    if catalog.CATALOG.read_bytes() != snapshot:
        raise RuntimeError("비교 도중 카탈로그가 갱신되었습니다. 새 자료로 다시 실행하세요.")
    return {"catalog_sha256": hashlib.sha256(snapshot).hexdigest(), "place_count": len(places),
            "encoder": encoder, "document_cache_hit": bool(hit), "encode_and_load_seconds": round(elapsed, 3), "results": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-sbert", type=Path, help="준비된 SentenceTransformer 모델 디렉터리")
    parser.add_argument("--output", type=Path, help="네 고정 질문의 실험 결과 JSON을 저장할 경로")
    args = parser.parse_args()
    result = json.dumps(compare(args.local_sbert), ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
