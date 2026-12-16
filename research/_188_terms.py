"""71614와 보유한 KoCulture·175 → 용어와 실제 용례 대조 통계. 서비스·학습 파일은 쓰지 않는다.

[수업 기반] 03/02 데이터분석 및 시각화 14·21·23셀의 표·결측·그룹 집계와
06/03 한국어 영화 리뷰 감성 분류-kiwi 4·6셀의 정규화와 단어 빈도를 참고했다.
[변경 이유] 전체 대화와 원천 주소를 복사하지 않고 186에서 한 건씩 읽는다.
형태소를 다시 자르지 않고 배포된 위치와 표기를 원문에 그대로 대조한다.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from html import unescape
import json
import re
import unicodedata

from research._186_corpus import PROJECT, dataset, records


SPLITS = ("Training", "Validation")
DOMAINS = ("게임", "레저", "미디어")
TERM = dict(id=int, term=str, sense_no=int, definition=str, pos=str, bts=list, nts=list,
            rts=list, facet=str, top_level_domain=str, level2=str, level3=str)
LINK = dict(id=int, term=str, sense_no=int)
USE = dict(id=int, sentence=str, tokens=list, sense_no=int, source=dict)
TOKEN = dict(start=int, length=int, sub=str, facet=str, term_id=int, sense_no=int)
SOURCE = dict(uri=str, text=str, written_at=str)
WORDS = PROJECT / "backend/175_daily_words.json"
BASE = PROJECT / "data/external/phase11-plus"


def norm(text):
    """띄어쓰기와 영문 대소문자만 비교용으로 통일한다. 같은 뜻으로 확정하지 않는다."""
    return "".join(unicodedata.normalize("NFC", text).casefold().split())


def compact(text):
    """원천 대조 진단에만 HTML 표기와 구두점을 보정한다. 이 결과로 새 정답을 만들지 않는다."""
    return re.sub("[^a-z0-9가-힣ㄱ-ㅎㅏ-ㅣ]", "", norm(unescape(text)))


def fingerprint(value):
    # [추가 개념] 원문을 누적하는 대신 SHA-256으로 같은 문자열·객체를 찾는다.
    # 정렬한 키 순서만 통일한다. 의미가 같은 다른 표현을 찾아내는 검사는 아니다.
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(value.encode("utf8")).digest()


def validate(item, fields, label, stats):
    """필드 누락, 잘못된 자료형, 공백뿐인 값, 빈 목록을 따로 센다."""
    if not isinstance(item, dict):
        stats["type." + label] += 1
        return False
    ok = True
    for key, expected in fields.items():
        if key not in item:
            stats[f"missing.{label}.{key}"] += 1
            ok = False
        elif type(item[key]) is not expected:  # JSON의 true를 정수 1로 세지 않는다.
            stats[f"type.{label}.{key}"] += 1
            ok = False
        elif expected == str and not item[key].strip():
            stats[f"blank.{label}.{key}"] += 1
            ok = False
        elif expected == list and not item[key]:
            stats[f"empty.{label}.{key}"] += 1
            if key == "tokens":
                ok = False
    for key in item:
        if key not in fields:
            stats[f"extra.{label}.{key}"] += 1
    return ok


def scan(path, info):
    """한 파일의 오류가 다른 파일 검사를 중단하지 않게 한다. 끝까지 읽기 전에는 통과로 세지 않는다."""
    info["complete"] = False
    try:
        info["bytes"] = path.stat().st_size
        with path.open("rb") as stream:
            info["encoding_check"] = "utf-8-sig" if stream.read(3) == b"\xef\xbb\xbf" else "utf-8"
        for row in records(path):
            info["rows"] += 1
            yield row
        info["complete"] = True
    except (ValueError, OSError) as exc:
        info["error"] = type(exc).__name__


def overlap(counts):
    """중복 고유키 수와 첫 건 외의 초과 행, 구획 양쪽에 쓰인 키·행 수를 구분한다."""
    train, valid = counts
    shared = train.keys() & valid.keys()
    result = {"shared": len(shared)}
    for split, counter in zip(SPLITS, counts):
        result[split] = dict(distinct=len(counter), repeated_keys=sum(c > 1 for c in counter.values()),
                             extra=counter.total() - len(counter), shared_rows=sum(counter[k] for k in shared))
    return result


def read_dictionary(root, files):
    """양쪽 용어표를 모두 검사하되 공통 어휘목록은 한 번만 집계한다."""
    tables = []
    keys = {k: [Counter(), Counter()] for k in ("id", "term", "normalized", "term_sense", "except_id", "row")}
    for n, split in enumerate(SPLITS):
        path = root / split / "02.라벨링데이터/용어.json"
        stats = files[path.relative_to(root).as_posix()] = Counter()
        terms = {}
        for row in scan(path, stats):
            if not validate(row, TERM, "dictionary", stats):
                stats["invalid"] += 1
                continue
            term = row["term"]
            values = (row["id"], term, norm(term), (term, row["sense_no"]),
                      fingerprint({k: v for k, v in row.items() if k != "id"}), fingerprint(row))
            for pair, key in zip(keys.values(), values):
                pair[n][key] += 1
            terms.setdefault(row["id"], row)
        tables.append(terms)
        # 상위어 하나에 하위어가 수천 개이면 목록 전체를 매번 훑는 대신 ID 집합을 한 번 만든다.
        linked = {(tid, kind): {v["id"] for v in record[kind]
                                 if isinstance(v, dict) and type(v.get("id")) == int}
                  for tid, record in terms.items() for kind in ("bts", "nts") if record[kind]}
        for row in terms.values():
            for field in ("bts", "nts", "rts"):
                for link in row[field]:
                    stats[field] += 1
                    form = dict(LINK, type=str) if field == "rts" else LINK
                    if not validate(link, form, field, stats) and not isinstance(link, dict):
                        continue
                    if field == "rts" and isinstance(link.get("type"), str):
                        stats["relation." + link["type"]] += 1
                    target = terms.get(link["id"]) if type(link.get("id")) == int else None
                    if not target:
                        stats[f"{field}.unknown_id"] += 1
                    elif target["term"] != link.get("term") or target["sense_no"] != link.get("sense_no"):
                        stats[f"{field}.wrong_target"] += 1
                    elif field != "rts":
                        inverse = "bts" if field == "nts" else "nts"
                        if row["id"] not in linked.get((target["id"], inverse), set()):
                            stats[f"{field}.no_reverse_link"] += 1
    return tables, {k: overlap(pair) for k, pair in keys.items()}


def token_errors(item, sentence, terms, domain, stats):
    """용례의 위치·표기와 사전 ID·뜻번호·세부 속성을 별도로 대조한다."""
    if not validate(item, TOKEN, "token", stats):
        stats["token_invalid_shape"] += 1
        return True
    start, size = item["start"], item["length"]
    end = start + size
    errors = []
    if start < 0 or size <= 0 or end > len(sentence):
        errors.append("span_outside")
    elif sentence[start:end] != item["sub"]:
        errors.append("span_mismatch")
    term = terms.get(item["term_id"])
    if term is None:
        errors.append("unlinked")
    else:
        for attr, label in (("term", "sub"), ("sense_no", "sense_no"), ("facet", "facet")):
            if term[attr] != item[label]:
                errors.append("wrong_" + attr)
        if term["top_level_domain"] != domain:
            stats["token_different_domain"] += 1
    stats.update(errors)
    return bool(errors)


def usage(root, tables, files):
    """훈련과 검증의 ID·문장·출처를 구분해 세며 실제 원문 또는 URL은 내보내지 않는다."""
    keys = {k: [Counter(), Counter()] for k in ("id", "sentence", "normalized", "tagged_sentence",
                                               "source_text", "source_uri", "term_id")}
    years = [Counter(), Counter()]
    by_file = {}
    distinct = [set(), set()]
    strict = [set(), set()]
    strict_terms = [Counter(), Counter()]
    excluded = [Counter(), Counter()]
    kept_on_hold = Counter()
    issue_examples = []
    source_hold = []
    # 검증을 먼저 읽어 훈련 문장이 검증 문장과 겹칠 때 제외할 수량을 한 번에 계산한다.
    for n in (1, 0):
        split, terms = SPLITS[n], tables[n]
        for domain in DOMAINS:
            path = root / split / f"02.라벨링데이터/용례_{domain}.json"
            filename = path.relative_to(root).as_posix()
            stats = files[filename] = Counter()
            local_ids, local_lines = Counter(), Counter()
            for row in scan(path, stats):
                if not validate(row, USE, "usage", stats):
                    stats["bad_row"] += 1
                    excluded[n]["bad_row"] += 1
                    continue
                sentence, source, tokens = row["sentence"], row["source"], row["tokens"]
                raw_key = fingerprint(sentence)
                canonical = fingerprint(norm(sentence))
                local_ids[row["id"]] += 1
                local_lines[raw_key] += 1
                bad = False
                senses = set()
                complete = validate(source, SOURCE, "source", stats)
                if not complete:
                    stats["incomplete_source"] += 1
                sources = {}
                for field in ("uri", "text"):
                    value = source.get(field)
                    if isinstance(value, str) and value.strip():
                        sources[field] = fingerprint(value)
                        keys["source_" + field][n][sources[field]] += 1
                review_source = False
                if complete and sentence not in source["text"]:
                    stats["sentence_not_verbatim_in_source"] += 1
                    if norm(sentence) in norm(source["text"]):
                        stats["source_space_or_case"] += 1
                    elif compact(sentence) and compact(sentence) in compact(source["text"]):
                        stats["source_after_symbol_filter"] += 1
                    else:
                        stats["source_needs_review"] += 1
                        review_source = True
                        if len(source_hold) < 30:
                            source_hold.append([filename, stats["rows"], row["id"]])
                date = str(source.get("written_at", ""))
                if re.match(r"^(?:19|20)\d{2}", date):
                    years[n][date[:4]] += 1
                else:
                    years[n]["unknown"] += 1
                if len(tokens) > 1:
                    stats["multi_token"] += 1
                for item in tokens:
                    stats["tokens"] += 1
                    if isinstance(item, dict) and type(item.get("sense_no")) == int:
                        # 위치나 속성이 틀린 경우에도 뜻번호 일치 여부는 별도로 검사한다.
                        senses.add(item["sense_no"])
                    if token_errors(item, sentence, terms, domain, stats):
                        bad = True
                        stats["invalid_tokens"] += 1
                        # 고장난 참조 위치만 되찾을 수 있게 파일과 번호만 보존한다.
                        if len(issue_examples) < 20:
                            issue_examples.append([filename, stats["rows"], row["id"]])
                    else:
                        keys["term_id"][n][item["term_id"]] += 1
                # 한 용례 안에 다른 뜻 번호를 가진 여러 용어가 있을 수 있다.
                if row["sense_no"] not in senses:
                    stats["row_sense_not_in_tokens"] += 1
                if bad:
                    stats["bad_token_row"] += 1
                elif n == 0 and canonical in keys["normalized"][1]:
                    stats["exclude_shared_with_validation"] += 1
                elif canonical in distinct[n]:
                    stats["exclude_repeated_in_split"] += 1
                else:
                    stats["distinct_sentence_candidates"] += 1
                    distinct[n].add(canonical)
                # [PnJ 적용] 등록어 사전이 공통인 만큼 시험 독립성을 주장할 수 없다.
                # 보수적 후보 집계는 검증 쪽을 우선해 공통 문장 → 출처 본문 → 주소 순으로 제외한다.
                # 중복 문장의 서로 다른 태그를 합치지 않으며 결과는 재학습 파일이 아니다.
                if bad or row["sense_no"] not in senses:
                    excluded[n]["tag"] += 1
                elif not complete:
                    excluded[n]["missing_source"] += 1
                elif n == 0 and canonical in keys["normalized"][1]:
                    excluded[n]["shared_sentence"] += 1
                elif n == 0 and sources["text"] in keys["source_text"][1]:
                    excluded[n]["shared_source_text"] += 1
                elif n == 0 and sources["uri"] in keys["source_uri"][1]:
                    excluded[n]["shared_source_uri"] += 1
                elif canonical in strict[n]:
                    excluded[n]["duplicate_sentence"] += 1
                else:
                    strict[n].add(canonical)
                    if review_source:
                        kept_on_hold[n] += 1
                    else:
                        strict_terms[n].update(item["term_id"] for item in tokens)
                keys["id"][n][row["id"]] += 1
                keys["sentence"][n][raw_key] += 1
                keys["normalized"][n][canonical] += 1
                keys["tagged_sentence"][n][fingerprint([sentence, tokens, row["sense_no"]])] += 1
            by_file[filename] = {"distinct_id": len(local_ids), "distinct_sentence": len(local_lines)}
    details = {k: overlap(v) for k, v in keys.items()}
    details.update(years=dict(zip(SPLITS, years)), by_file=by_file, problem_rows=issue_examples,
                   source_hold=source_hold)
    details["strict"] = {s: dict(kept=len(strict[n]), hold=kept_on_hold[n],
                                 after_hold=len(strict[n]) - kept_on_hold[n],
                                 distinct_terms_after_hold=len(strict_terms[n]), excluded=excluded[n])
                         for n, s in enumerate(SPLITS)}
    details["strict"]["overlap_sentence"] = len(strict[0] & strict[1])
    return details, keys["term_id"], strict_terms


# [PnJ 적용] 다음은 공개 표기 확인용 검색어다. 사전 뜻풀이·사용자 예문으로 옮기지 않는다.
# 서로 다른 성격의 후보이므로 같은 단어가 있어도 희망, 동행인, 감정 등을 확정할 수 없다.
TOPICS = {
    "보유 여부와 시대 차이": "방전 페이커 호캉스 혼술 혼밥 혼코노 핫플 현타 멘붕 안습 원영적사고 킹받 킹받다 대상혁 기습숭배",
    "여행과 여가": "당일여행 미식여행 도보여행길 밤나들이 골목투어 단풍여행 오지여행",
    "혼자 하는 활동": "혼여 혼커 혼텔 혼놀 혼밥러 혼술러 혼영족 혼밥족 혼술족",
    "카페와 식사": "갤러리카페 브런치카페 로스터리카페 디저트카페 카페골목 맛집순례 맛집골목",
    "문화생활": "원데이클래스 심야영화 방탈출카페 라이브카페",
    "숙박과 휴식": "혼텔 몰캉스 홈캉스 맛캉스 온천여행 멍때리다 힐링하다",
    "감정과 심리": "심쿵 안습 취저 취향저격 체력소모 웃프다",
    "평가와 강도": "꿀잼 핵노잼 꿀노잼 개이득 핵소름 화이팅 노답",
    "표기와 의미 주의": "필카 코노 뚜벅이 찐팬 핫플레이스 현타왔다 킹받는다",
}
# [추가 개념] 위험 표현을 찾는 단서의 수다. 해당 설명에 언급되지 않은 비속어도 있을 수 있다.
CAUTION = re.compile("비속어|욕설|비하하|욕하는|낮잡아|조롱하|멸칭|속되게")
HINTS = "혼자 여행 커피 놀이 호텔 쇼핑 식사 영화 휴식 카페 노래방 현실 불쌍 카메라 재미 음식 놀라".split()


def koculture(queries):
    """제목 등재와 본문에서의 단순 등장을 구분한다. 출처별 제목과 개수 외의 문장은 출력하지 않는다."""
    # [추가 개념] Parquet은 필요한 열만 읽을 수 있는 표 형식이다. 수업의 전체 표 대신
    # 이미 설치된 pyarrow로 조사 열만 나누어 읽고 온라인 조회나 자료 전체 복사를 피한다.
    import pyarrow.parquet as pq
    outputs, indexes = {}, []
    for name, columns in [("KoCulture-Descriptions", ["title", "content"]),
                          ("KoCulture-Dialogues", ["title", "question", "answer"])]:
        path = BASE / name / "data/train-00000-of-00001.parquet"
        raw_titles, titles, mentions, substring = Counter(), Counter(), Counter(), Counter()
        pattern = re.compile("|".join(re.escape(k) for k in sorted(queries, key=lambda k: (-len(k), k))))
        for batch in pq.ParquetFile(path).iter_batches(batch_size=512, columns=columns):
            for item in batch.to_pylist():
                if item["title"]:
                    raw_titles[" ".join(item["title"].casefold().split())] += 1
                    titles[norm(item["title"])] += 1
                body = "\n".join(norm(item[col] or "") for col in columns[1:])
                mentions.update(set(pattern.findall(body)))
                for query in TOPICS["보유 여부와 시대 차이"].split():
                    if query in body:
                        substring[query] += 1
        indexes.append(titles)
        outputs[name] = dict(rows=titles.total(), collapsed_space=len(raw_titles),
                             no_space=len(titles), exact_title={k: titles[k] for k in sorted(queries)},
                             contains_in_title={k: sum(c for t, c in titles.items() if k in t)
                                                for k in sorted(queries)},
                             body_longest_row_mentions=mentions, probe_body_includes=substring)
    outputs["titles_shared_no_space"] = len(indexes[0].keys() & indexes[1].keys())
    return outputs, indexes


def audit_words(terms, counts, clean_counts):
    """175의 표제·변형과 뜻번호 단위의 외부 자료를 대조한다. 자동 동의어 치환이나 감정 확정은 하지 않는다."""
    dictionary = json.loads(WORDS.read_text(encoding="utf-8-sig"))
    entries = dictionary["entries"]
    heads = {norm(e["word"]) for e in entries}
    forms = {norm(v) for e in entries for v in [e["word"], *e["variants"]]}
    probes = {norm(t) for words in TOPICS.values() for t in words.split()}
    culture, titles = koculture(probes | forms)
    by_form = defaultdict(list)
    by_term = Counter(row["term"] for row in terms.values())
    for row in terms.values():
        by_form[norm(row["term"])].append(row)

    linked, groups, service = {}, Counter(), Counter()
    for entry in entries:
        head = entry["word"]
        variants = entry["variants"]
        marked = norm(head)
        label = ("exact" if head in by_term else "spelling" if marked in by_form
                 else "variant" if any(norm(v) in by_form for v in variants) else "none")
        groups[label] += 1
        if entry["service"]:
            service[label] += 1
        matches = [t for v in [head, *variants] for t in by_form.get(norm(v), [])]
        linked[head] = dict(match=label, enabled=entry["service"], ids=sorted({t["id"] for t in matches}),
                            primary_ids=[t["id"] for t in by_form.get(marked, [])],
                            hit_variants=[v for v in variants if norm(v) in by_form],
                            koculture_title=[d[marked] for d in titles])
    source = dict(sha256=sha256(WORDS.read_bytes()).hexdigest(), version=dictionary["version"],
                  entries=len(entries), service=service.total(), unique_heads=len(heads),
                  unique_forms=len(forms), groups=groups, enabled_groups=service, comparison=linked)
    shortlist = {}
    relation_types = {"original_word", "reduced_word", "synonym"}
    status = Counter()
    for word, senses in by_form.items():
        if any(t["top_level_domain"] == "게임" for t in senses):
            status["includes_game"] += 1
        if len(senses) > 1:
            status["ambiguous_after_normalization"] += 1
        if any(CAUTION.search(t["definition"]) for t in senses):
            status["review_for_tone"] += 1
        if word in forms:
            status["pnj_known_form"] += 1
        if word in titles[0] or word in titles[1]:
            status["culture_title"] += 1
    for word in sorted(probes):
        senses = by_form.get(word, [])
        item = dict(topics=[g for g, words in TOPICS.items() if word in words.split()],
                    pnj="head" if word in heads else "variant" if word in forms else "missing",
                    pnj_contains=[e["word"] for e in entries if word in norm(e["word"])],
                    culture_titles=[d[word] for d in titles], external_service=False, senses=[])
        for t in senses:
            tid = t["id"]
            kinds = Counter()
            for link in t["rts"]:
                target = terms.get(link.get("id"))
                if (target and target["term"] == link.get("term") and target["sense_no"] == link.get("sense_no")
                        and link.get("type") in relation_types and norm(target["term"]) in forms):
                    kinds[link["type"]] += 1
            # 공개 검색어의 뜻풀이에서 필요한 개념이 언급되는지만 세고 원문·용례는 기록하지 않는다.
            details = {k: t[k] for k in ("id","term","sense_no","pos","top_level_domain","level2","level3","facet")}
            details.update(hints=[x for x in HINTS if x in t["definition"]],
                           tone_warning=bool(CAUTION.search(t["definition"])),
                           bts=len(t["bts"]), nts=len(t["nts"]), rts=len(t["rts"]),
                           linked_pnj_form=kinds, occurrences=[c[tid] for c in counts],
                           source_separated_occurrences=[c[tid] for c in clean_counts])
            item["senses"].append(details)
        shortlist[word] = item
    return source, culture, shortlist, status


def run():
    """외부 원본을 읽고 집계·검토 후보만 별도의 로컬 연구 폴더에 쓴다."""
    root = dataset(71614)
    files = {}
    tables, dictionary = read_dictionary(root, files)
    use, counts, clean = usage(root, tables, files)
    terms = tables[0]
    del tables
    words, culture, shortlist, status = audit_words(terms, counts, clean)
    categories = {field: Counter(t[field] for t in terms.values())
                  for field in ("top_level_domain", "level2", "level3", "facet", "pos", "sense_no")}
    distribution = Counter((row["top_level_domain"], row["level2"]) for row in terms.values())
    domains = {dom: {sub: count for (group, sub), count in distribution.items() if group == dom}
               for dom in DOMAINS}
    review = {
        "id": 71614, "files": files, "all_parsed": all(s["complete"] for s in files.values()),
        "source_folder": {split: (root / split / "01.원천데이터").is_dir() for split in SPLITS},
        "has_test_folder": (root / "Test").is_dir(), "version": "로컬 파일만으로 판본 미확정",
        "dictionary": dictionary, "usage": use, "domains": categories, "domain_level2": domains,
        "pnj": words, "koculture": culture, "normalized_flags_not_exclusive": status,
        "probe_counts": {k: len(v["senses"]) for k, v in shortlist.items()},
        "family_substrings": {k: sum(1 for t in terms.values() if k in norm(t["term"]))
                              for k in ["킹받", "원영적사고", "대상혁", "기습숭배", "방전", "페이커"]},
        "method": [
            "용어.json 양쪽 모두 검사. 표기 분포·사전 연결과 후보 분석은 Training 용어표를 한 번 사용.",
            "표기는 원문과 NFC·공백 제거·영문 casefold 결과를 구분. 완전 일치, 정규 표제, 별도 변형 순서.",
            "용례 tokens 위치는 0부터 문자 단위. 원문 구간, ID, 표기, 뜻번호, facet을 따로 확인.",
            "출처의 부분문장 여부는 원형 → 공백·대소 통일 → HTML 표기 해제 후 한글·영숫자만 남김 순으로 대조.",
            "후보 수는 검증 우선. 오류와 출처 누락, 구획 공통 문장·출처 본문·주소, 내부 중복을 순서대로 제외.",
            "출처 본문·주소는 완전 동일만 차단. 유사 게시물·번역·문장 가족 누출은 별도 검토.",
            "KoCulture는 제목과 본문에서 공백을 제거해 대조. 본문은 긴 검색어 우선과 부분 일치를 별도로 집계.",
            "서비스 불가 표기는 자동 전재 금지라는 실험 정책이다. 법적 사용 불가 판정이 아니다.",
        ],
        "class_cells": ["03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb 14·21·23",
                        "06_NLP 자연어 처리/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb 4·6"],
    }
    from research._186_corpus import batch_output
    folder = batch_output("terms.json", "term-probes.json")
    for name, body in [("terms.json", review), ("term-probes.json", shortlist)]:
        with (folder/name).open("x",encoding="utf8") as handle:
            json.dump(body,handle,ensure_ascii=False,indent=2)
    print("71614", len(files), review["all_parsed"], words["groups"], use["strict"])


if __name__ == "__main__":
    run()
