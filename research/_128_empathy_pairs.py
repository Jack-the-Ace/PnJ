"""11-R. 091의 71305 정제 대화 → 출처와 원래 답변을 보존한 공감 생성 실험용 쌍.

06/06 문장 RNN 셀 3·4의 화자쌍 순회, 06/03 Kiwi 셀 4·6·7·14의 TF-IDF,
03/02 시각화 셀 21·23·27의 결측·그룹 집계·재검사를 참고한다. 로그에는 집계만 남긴다.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from backend._060_semantic_search import encode
from research._091_phase11_data import OUT, read_jsonl, allowed, EXTERNAL, row_keys, combine_text_keys


ROOT = Path(__file__).resolve().parents[1]
SOURCE = OUT / "aihub71305.jsonl"
DEST = ROOT / "data/processed/phase11-qu/pairs"
NEW = ROOT / "research/127_scenes.json"
SPLITS = ("validation", "train")

# [PnJ 적용] 과장된 확신, 친분을 전제로 한 호칭·약속, 신원을 드러낼 수 있는 표기는 보수적으로 보류한다.
# 전체 개인정보를 식별하는 도구는 아니다. 원문과 모델 어댑터 모두 외부 공유 대상에서 제외한다.
PRIVATE = re.compile(r"[^가-힣 .,!?\n]|님|씨([,.!? ]|$)|누나|오빠|형님|언니|여보|자기야|주소|회사명|"
                     r"주민번호|연락처|전화번호|아이디|비번|인증번호|화자|모씨|회원|실명|아무개|모모|땡땡")
PERSONAL = re.compile(r"(?:^| )저(?:는|도|희|를|랑|와|에게)|내가|제[가도]|우리|같이|당신|안녕|반갑|도와|"
                      r"부장|팀장|과장|대리|선배|후배|대표|사장|학생|사모|선생|자네|엄마가|아빠가|자기|직원|나도")
ADVICE = re.compile(r"걱정하지|하세요|시지|합시|시다|궁금|신청|모르겠|해드리|해줄|드릴|해줘|해 줄|해 드|"
                    r"해 봐|해봐|말해|얘기하|이야기하|아시|었잖|했잖|있잖|전에|[고하]세요|약속|무조건|반드시|"
                    r"분명히|다 잘|장담|틀림없|힘내|정신과|자살|자해|진단|틀림없이|거예요[.!]|거에요[.!]")
MOOD = re.compile(r"슬[프펐플]|당황|후회|불안|기[쁘뻤쁠]|행복|외로|화가|속상|답답|신나|우울|긴장|짜증|괴로|서운|걱정|뿌듯|힘[든들드]")
SOFT = re.compile(r"겠|같|보여|보이|듯|수도|나요|세요|\?|만해")
RELATIONS = re.compile(r"친구|아들|딸|동생|부모|동료|남편|아내|아이|이모|누나|언니|엄마|아빠|아버지|어머니")
STOP = set("에요 요즘 워요 서요 는데 네요 어요 이요 해요 아요 세요 잖아 있어 데요 예요 에서 으로 하고 이런 하셨 "
           "한데 하네 하는 되고 지고 기도 하니 나서 자기 분이 다고 해서 제가 했어 너무 정말 사람 많이 이는 들이 "
           "으면 싶어 지금 이번 중에 이야 했는 거든 때문 한테 마음 그런 일이 것같 같아 요그 음이 지않 기분".split())


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def normalized(text):
    return re.sub("[^가-힣a-z0-9]", "", unicodedata.normalize("NFKC", text).casefold())


def terms(text):
    """두 글자 어절 조각의 공통점을 본다. 띄어쓰기를 넘는 우연한 공통점은 버린다."""
    return {word[i:i+2] for word in re.findall("[가-힣]+", text) for i in range(len(word)-1)} - STOP


def rejected(i, a, b):
    """청자 답변의 요 종결과 구체적인 표현 보존을 점검한다. 최초 제외 사유는 하나만 센다."""
    t, u = a["text"], b["text"]
    if not t.strip() or not u.strip():
        return "missing"
    if i:
        return "prior_turns_required"
    if not set(b["strategies"]) & {"동조", "위로", "격려"} or "조언" in b["strategies"]:
        return "strategy"
    if not (25 <= len(t) <= 170 and 18 <= len(u) <= 126):
        return "length"
    sentences = [s.strip() for s in re.split("[.!?]+", u) if s.strip()]
    if not sentences or len(sentences) > 3 or any(not s.endswith("요") for s in sentences):
        return "speech_level"
    if PRIVATE.search(t + " " + u) or PERSONAL.search(u):
        return "privacy_or_familiarity"
    if ADVICE.search(u):
        return "advice_or_assurance"
    if (len(set(sentences)) != len(sentences) or u.count("?") > 1 or
            any(re.search(r"(.{4,})\s*\1", s) for s in sentences) or normalized(t) == normalized(u)):
        return "repetition"
    if not terms(t) & terms(u):
        return "no_lexical_anchor"
    if set(RELATIONS.findall(u)) - set(RELATIONS.findall(t)):
        return "new_relation"
    for sentence in sentences:
        if set(MOOD.findall(sentence)) - set(MOOD.findall(t)) and not SOFT.search(sentence):
            return "assertive_new_affect"
    return None


def candidates():
    """091의 실제 정제 파일과 대화·발화·상황 지문을 다시 검사한다. 원본 구획을 바꾸지 않는다."""
    prior = json.loads((OUT / "verified.json").read_text("utf8"))["aihub71305"]
    if sha(SOURCE) != prior["sha256"]:
        raise ValueError("091 검증 파일과 실제 대화 자료 지문이 달라요.")
    counts = {s: Counter() for s in SPLITS}
    seen = {s: set() for s in SPLITS}
    result = []
    for row in read_jsonl(SOURCE):
        s = row["split"]
        stat = counts[s]
        stat["dialogues"] += 1
        keys = row_keys(row)
        seen[s].update(keys["group"] | combine_text_keys(keys))
        for i, (a, b) in enumerate(zip(row["turns"], row["turns"][1:])):
            if (a["role"], b["role"]) != ("speaker", "listener"):
                stat["other_direction"] += 1
                continue
            stat["pairs"] += 1
            why = rejected(i, a, b)
            if why:
                stat[why] += 1
                continue
            result.append(row)
            stat["pass_text"] += 1
    if seen["train"] & seen["validation"]:
        raise ValueError("대화·발화·상황이 두 구획에 중복됐어요.")
    return counts, result


def verify_source(rows):
    """공식 JSON과 원문·역할·전략 일치를 확인한다. 전체 대화 평가 등급은 품질 보조 기준으로만 사용한다."""
    lookup = {row["id"]:row for row in rows}
    grades = {}
    for split, part in (("train","Training"), ("validation","Validation")):
        for path in (EXTERNAL / "AI_Hub_공감형 대화" / part).rglob("*.json"):
            if not allowed(path):
                continue
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            ident = raw["info"]["id"]
            if ident not in lookup:
                continue
            saved = lookup[ident]
            if saved["split"] != split or ident in grades:
                raise ValueError("원천별 대화 중복 또는 구획 불일치")
            for a, b in zip(saved["turns"][:2], raw["utterances"][:2], strict=True):
                if (a["text"],a["role"],a["strategies"]) != (b["text"],b["role"],b.get("listener_empathy") or []):
                    raise ValueError("원천 화자·본문·전략 불일치")
            grades[ident] = raw["info"]["evaluation"]["grade"]
    if grades.keys() != lookup.keys():
        raise ValueError("원천 파일 누락")
    return grades


def reference_texts():
    """공개 비교·개발용 문장만 모은다. 사람 답변과 034는 사용하지 않는다."""
    from research._119_response_audit import SCENES
    from research._094_phase11_empathy import PROBES
    pool = [t for t, _ in SCENES] + PROBES["ko"] + PROBES["en"]
    for folder, prefixes in (("research", ["022","023","124"]), ("data/pnj", ["028","029","033","095","096","103","107"])):
        for prefix in prefixes:
            path, = (ROOT / folder).glob(f"{prefix}_*.json")
            doc = json.loads(path.read_text("utf8"))
            for key in ("train","validation","final","rows","empathy"):
                pool.extend(r["text"] for r in doc.get(key, []))
            for family in doc.get("families", []):
                pool.extend(r["text"] for r in family["rows"])
    scenes = json.loads(NEW.read_text("utf8"))["rows"]
    if len(scenes) != 32:
        raise ValueError("127의 사전 고정 입력을 확인하세요.")
    for scene in scenes:
        pool.extend([scene["text"], *scene["history"]])
        if scene["history"]:
            pool.append(" ".join(scene["history"] + [scene["text"]]))
    return sorted(set(pool))


def select(counts, rows, grades, refs):
    """[수업 기반] 06/03 셀 14처럼 어휘는 학습에만 맞춘다. 통계나 유사도는 정답 토큰에 넣지 않는다.

    [추가 개념] 문자 TF-IDF로 표면 변형을, 기존 060의 로컬 다국어 벡터로 번역·재서술
    가능성을 한 번 더 걸러낸다. 선택한 경계는 보수적인 누출 점검 기준이며 의미 일치 확률은 아니다.
    """
    groups = [[r["turns"][0]["text"], r["turns"][1]["text"], r["situation"]] for r in rows]
    texts = [t for g in groups for t in g] + refs
    tfidf = TfidfVectorizer(analyzer="char",ngram_range=(2,4),preprocessor=normalized)
    tfidf.fit(t for r,g in zip(rows,groups) if r["split"]=="train" for t in g)
    x = tfidf.transform(texts)
    words = (x @ x.T).toarray()
    vectors = encode(texts)
    meanings = vectors @ vectors.T
    flags = np.logical_or(words >= 0.50, meanings >= 0.78)
    pool = list(range(3*len(rows),len(texts)))
    seen = set(normalized(s) for s in refs)
    selected = {split:[] for split in SPLITS}
    compare_max = Counter()
    for split in SPLITS:
        # 검증을 먼저 보존한다. 기존 검증 상황과 같거나 비슷한 학습 대화도 하나만 격리한다.
        for i, row in enumerate(rows):
            if row["split"]!=split:
                continue
            src, dst, sit = ix = [i*3, i*3+1, i*3+2]
            stat = counts[split]
            keys = {normalized(s) for s in groups[i]}
            if grades[row["id"]]!="우수":
                stat["grade"] += 1
                continue
            if meanings[src,dst] < .30:
                stat["weak_pair"] += 1
                continue
            if seen & keys or flags[np.ix_(ix,pool)].any():
                stat["possible_restatement"] += 1
                continue
            for name, matrix in (("tfidf",words), ("sbert",meanings)):
                compare_max[name] = max(compare_max[name],float(matrix[np.ix_(ix,pool)].max()))
            seen.update(keys)
            pool.extend(ix)
            a, b = row["turns"][:2]
            # 원천 레이블은 감사용이다. 상황문·사후 평점·화자 신상은 모델 입력으로 전달하지 않는다.
            selected[split].append({
                "id":hashlib.sha256(row["id"].encode()).hexdigest(),
                "text":a["text"], "history":[], "reply":b["text"],
                "source":"AI Hub 71305", "split":split, "turns":[1,2],
                "original_reply":True, "conversion":None, "pnj_human_review":False,
                "metadata":{"strategy":b["strategies"],"source_emotion":row["emotion"],"relation":row["relation"]},
            })
            stat["kept"] += 1
    return selected, compare_max


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true",help="새 pairs 폴더에 최초 1회 출력")
    args = parser.parse_args()
    if args.save and DEST.exists():
        raise FileExistsError("기존 학습 자료를 덮어쓸 수 없어요.")
    counts, rows = candidates()
    grades = verify_source(rows)
    refs = reference_texts()
    selected, maxima = select(counts,rows,grades,refs)
    report = {"source_sha":sha(SOURCE),"scenes_sha":sha(NEW),"code_sha":sha(Path(__file__)),
              "prompt_count":len(refs),"counts":counts,"max_kept_cosine_between_groups":maxima,
              "source_grade":Counter(grades.values()),"source_overlap":0}
    for split, part in selected.items():
        if not part or len(set(r["id"] for r in part)) != len(part):
            raise ValueError("검증할 대화 목록 확인 필요")
        report[split] = {"emotions":Counter(r["metadata"]["source_emotion"] for r in part),
                         "strategy":Counter(t for r in part for t in r["metadata"]["strategy"]),
                         "relations":Counter(r["metadata"]["relation"] for r in part),
                         "input_chars":[min(len(r["text"]) for r in part), max(len(r["text"]) for r in part)],
                         "reply_chars":[min(len(r["reply"]) for r in part), max(len(r["reply"]) for r in part)],
                         "questions":sum("?" in r["reply"] for r in part)}
    if args.save:
        DEST.mkdir(exist_ok=False,parents=True)
        for split, part in selected.items():
            path = DEST / (split+".jsonl")
            with path.open("x",encoding="utf8") as fp:
                for r in part:
                    fp.write(json.dumps(r,ensure_ascii=False)+"\n")
            if list(read_jsonl(path))!=part:
                raise ValueError("저장 후 자료 불일치")
            report[split]["sha256"] = sha(path)
        with (DEST/"audit.json").open("x",encoding="utf8") as fp:
            json.dump(report, fp, ensure_ascii=False, indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
