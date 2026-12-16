"""186·187·188·192의 작은 합성 자료 → 구획·필드·집계·보호 경계 검증.
[수업 기반] 01_Python/01_basic.py 56~92행의 딕셔너리·집합, 03/02 셀 21·23 결측·그룹 집계,
06/03 셀 4·6 표기 정규화와 빈도. 원문, 회원 DB, 네트워크와 외부 말뭉치를 사용하지 않는다.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

import pytest

from research import _186_corpus as corpus
from research import _187_sns as sns
from research import _188_terms as terms
from research import _192_storage_audit as storage


@pytest.fixture
def work():
    # [추가 개념] 각 테스트 입력을 프로젝트 안의 새 임시 폴더에만 둔다.
    # fixture가 넘긴 경로 아래 직접 만든 파일들만 테스트 종료 때 정리한다.
    folder = corpus.PROJECT / ".verification"
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder, prefix="test-corpora-") as sub:
        yield Path(sub)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8", newline="\n")
    return path


def test_root_priority_and_no_environment_overwrite(work, monkeypatch):
    # monkeypatch는 정규 프로젝트 설정 대신 가짜 경로를 연결하고 종료 시 자동으로 되돌린다.
    monkeypatch.setattr(corpus, "PROJECT", work)
    monkeypatch.delenv("PNJ_DATASETS_ROOT", raising=False)
    monkeypatch.delenv("PNJ_SYNTHETIC_TEST_FLAG", raising=False)
    assert corpus.external_root() == Path.home() / "Desktop/PnJ_DataSets"
    config = work / ".env"
    config.write_text("PNJ_DATASETS_ROOT=가상폴더\nPNJ_SYNTHETIC_TEST_FLAG=file\n", encoding="utf8")
    assert corpus.dataset(114) == Path("가상폴더") / corpus.FOLDERS[114]
    assert corpus.os.getenv("PNJ_SYNTHETIC_TEST_FLAG") is None
    monkeypatch.setenv("PNJ_DATASETS_ROOT", str(work))
    assert corpus.dataset("71614") == work / corpus.FOLDERS[71614]
    with pytest.raises(KeyError):
        corpus.dataset(99999)


def test_records_chunk_boundary_escaped_braces_and_bom(work):
    path = work / "배열.json"
    expected = [{"text":'한글 }, { ] " 줄바꿈\n', "nested":[{"값":2}]}, {"다음":True}]
    path.write_text(" \r\n" + json.dumps(expected, ensure_ascii=False) + "\t", encoding="utf-8-sig")
    for chunk in (1, 2, 7, 64):
        assert list(corpus.records(path, chunk)) == expected
    assert list(corpus.records(save(path, []))) == []
    for size in (0, -1, 16 * 1024**2 + 1):
        with pytest.raises(ValueError):
            list(corpus.records(path, size))


def test_records_object_limit_even_when_last_chunk_closes_object(work):
    # 첫 '[' 다음 객체의 마지막 '}'만 두 번째 묶음으로 넘어갈 때 정확히 한도면 읽고 한 글자 초과는 거절한다.
    limit = 16 * 1024**2
    path = work / "경계.json"
    for extra in (0,1):
        size = limit - len('{"k":""}') + extra
        path.write_bytes(b'[{"k":"' + b'a' * size + b'"}]')
        if extra == 0:
            assert [len(row['k']) for row in corpus.records(path, chunk=limit)] == [size]
        else:
            with pytest.raises(ValueError):
                list(corpus.records(path, chunk=limit))


def test_records_rejects_non_array_invalid_numbers_and_invalid_utf8(work):
    path = work / "비정상.json"
    for raw in (b"", b"{}", b"[null]", b"[true]", b"[{}{}]", b"[,{}]", b"[{},]",
                b"[{}", b"[] {}", b'[{"x":NaN}]', b'[{"x":Infinity}]', b'[{"x":"\xff"}]'):
        path.write_bytes(raw)
        with pytest.raises(ValueError):
            list(corpus.records(path, chunk=2))


def test_scanner_retains_partial_count_but_not_completion(work):
    path = work / "중단.json"
    path.write_text('[{"x":"비공개합성표식"}, {"y":', encoding="utf8")
    info = Counter()
    assert len(list(terms.scan(path, info))) == 1
    assert info["rows"] == 1 and not info["complete"] and info["error"] == "ValueError"
    assert "비공개합성표식" not in str(info)


def dialogue(number="D1", speakers=("A", "B"), first="나갈까?", second="응"):
    a, b = speakers
    info = dict(dialogueID=number, numberOfParticipants=2, numberOfUtterances=3,
                numberOfTurns=2, type="일상 대화", topic="여가 생활")
    participants = [dict(participantID=p, gender="합성", age="합성", residentialProvince="합성")
                    for p in speakers]
    # 한 사람이 두 문장을 이어 보내도 말차례는 하나다.
    body = [dict(utteranceID=str(j), turnID=turn, participantID=pid, date="2026-01-01",
                 time="09:00:00", utterance=text)
            for j, (turn, pid, text) in enumerate([("1",a,"내일"), ("1",a,first), ("2",b,second)])]
    return {"header":{"dialogueInfo":info, "participantsInfo":participants}, "body":body}


def sns_file(path, rows):
    return save(path, {"numberOfItems":len(rows), "data":rows})


def test_sns_file_counts_finish_bom_and_no_raw_text(work):
    path = sns_file(work / "1.Training/합성.json", [dialogue(first="합성표식 갈까?"), dialogue("D2")])
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    meta, tables, keys = sns.audit_file(path)
    assert meta["complete"] and meta["matches_header"] and meta["encoding"] == "UTF-8-SIG"
    assert meta["rows"] == 2 and meta["split"] == "Training"
    assert tables["totals"]["speaker_changes"] == 2
    assert tables["totals"]["unique_local_turn_ids"] == 4
    assert tables["totals"]["unique_local_utterance_ids"] == 6
    assert tables["cue_응"]["직전상대질문뒤단독"] == 2
    assert "합성표식" not in json.dumps([meta, tables], ensure_ascii=False)
    assert len(keys["dialogue_id"]) == 2 * 16


def test_sns_rejects_broken_tail_and_wrong_header_count(work):
    path = work / "2.Validation/검증.json"
    save(path, {"numberOfItems":4, "data":[dialogue()]})
    meta, _, _ = sns.audit_file(path)
    assert meta["complete"] and not meta["matches_header"] and meta["split"] == "Validation"
    encoded = path.read_bytes()
    for bad in (b"", encoded[:-1], encoded+b"X", encoded.replace(b'"D1"', b'"\xff"')):
        path.write_bytes(bad)
        meta, _, _ = sns.audit_file(path)
        assert not meta["complete"] and not meta["matches_header"] and meta.get("error")


def test_sns_structural_and_reference_errors(work):
    first, broken = dialogue(), dialogue("D2")
    first["body"][1].update(utteranceID="0", utterance="   ", participantID="X")
    first["body"][2]["turnID"] = "1"
    broken["header"]["dialogueInfo"]["numberOfParticipants"] = True
    _, tables, _ = sns.audit_file(sns_file(work / "2.Validation/test.json", [first,broken]))
    assert tables["fields"]["dialogueInfo.numberOfParticipants.type"] == 1
    assert tables["fields"]["body.utterance.empty"] == 1
    for key in ("duplicate_utterance_id_local", "unlisted_speaker", "turn_count_mismatch", "invalid_structure"):
        assert tables["totals"][key] == 1


def test_sns_cues_do_not_conflate_substrings_with_short_replies(work):
    rows = [dialogue("1", second="응원"), dialogue("2", second="ㅋㅋ 너무 피곤해"),
            dialogue("3", second="그거 말고"), dialogue("4", first="정말 힘들어", second="고생했어")]
    _, t, _ = sns.audit_file(sns_file(work / "2.Validation/test.json", rows))
    assert t["cue_응"]["포함"] == 1 and t["cue_응"]["단독"] == 0
    assert t["patterns"]["짧은긍정"] == 0
    assert t["cue_ㅋㅋ"]["같은발화부정단서"] == 1
    assert t["cue_그거말고"]["띄어쓴변형"] == 1
    assert t["response_부담단서"]["위로"] == 1


def test_sns_duplicate_identity_text_and_normalization_are_separate(work):
    train = [dialogue("1",first="A  차?"), dialogue("2",first="A  차?")]
    valid = [dialogue("3", speakers=("가","나"), first="a 차?")]
    buffers = {}
    for split, rows in (("Training",train), ("Validation",valid)):
        _, _, buffers[split] = sns.audit_file(sns_file(work / split / "대화.json", rows))
    dup = sns.duplicates(buffers)
    assert dup["dialogue_id"]["overlap_types"] == 0
    assert dup["dialogue_raw"]["Training"]["extra"] == 1
    assert dup["dialogue_raw"]["overlap_types"] == 0
    assert dup["dialogue_norm"]["overlap_types"] == 1
    assert dup["utterance_norm"]["overlap_types"] == 3


def test_session_compare_uses_correct_link_and_a_different_dialogue(work):
    for split in ("Training","Validation"):
        for j, word in enumerate(("봄나들이","연말모임","선택제외")):
            turn = [{"speaker":"A", "utterance":word}]
            pair = [{"sessionID":"first", "dialog":turn},
                    {"prevSessionID":"first" if j != 2 else "missing", "dialog":turn,
                     "prevAggregatedSummary":{"요약":[word]}}]
            save(work / split / "02.라벨링데이터/session2" / f"{j}.json", {"sessionInfo":pair})
    sample = sns.multisession(work, n=3)
    compare = sns.compare_sessions(work, n=3)
    for split in ("Training","Validation"):
        assert sample[split]["sample"]["subsequent"] == 3
        assert sample[split]["sample"]["linked"] == 2
        for field in ("previous_dialogue","prior_summary"):
            stat = compare[split][field]
            assert stat["n"] == stat["same_higher"] == 2
            assert stat["same_mean"] == 1 and stat["other_mean"] == 0


def test_terms_missing_blank_optional_lists_and_invalid_token_shape():
    stats = Counter()
    assert not terms.validate({"id":True, "term":" \t", "etc":4}, terms.LINK, "link", stats)
    assert stats == Counter({"type.link.id":1, "blank.link.term":1, "missing.link.sense_no":1,
                             "extra.link.etc":1})
    assert terms.validate({"bts":[]}, {"bts":list}, "entry", stats)
    assert not terms.validate({"tokens":[]}, {"tokens":list}, "usage", stats)
    assert terms.token_errors(None, "표시", {}, "레저", stats)
    assert stats["token_invalid_shape"] == 1


def term(tid=3, text="노을"):
    return dict(id=tid, term=text, sense_no=1, definition="가상 뜻풀이", pos="명사",
                bts=[], nts=[], rts=[], facet="경치", top_level_domain="레저", level2="합성", level3="가상")


def token():
    return dict(start=0, length=2, sub="노을", facet="경치", term_id=3, sense_no=1)


def test_terms_position_and_sense_checked_independently():
    stats = Counter()
    table = {3:term()}
    # 한국어의 위치는 UTF-8 바이트 대신 문자열 단위로 대조한다.
    assert not terms.token_errors(dict(token(), start=2), "첫 노을", table, "레저", stats)
    for changes in ({"start":-1}, {"start":1}, {"sense_no":2}, {"term_id":7}, {"facet":"음식"}):
        assert terms.token_errors(dict(token(), **changes), "노을길", table, "레저", stats)
    for key in ("span_outside","span_mismatch","wrong_sense_no","unlinked","wrong_facet"):
        assert stats[key] == 1


def test_terms_relation_and_duplicate_counts(work):
    files = {}
    first, second = term(), term(4,"가을")
    first["nts"] = [dict(id=4,term="가을",sense_no=1), dict(id=9,term="미확인",sense_no=1)]
    for split in terms.SPLITS:
        save(work / split / "02.라벨링데이터/용어.json", [first,second])
    tables, report = terms.read_dictionary(work, files)
    assert tables[0] == tables[1] and report["row"]["shared"] == 2
    for stats in files.values():
        assert stats["nts.unknown_id"] == stats["nts.no_reverse_link"] == 1
    shared = terms.overlap([Counter("aaabc"), Counter("abbd")])
    assert shared["shared"] == 2 and shared["Training"]["shared_rows"] == 4
    assert shared["Training"]["extra"] == 2 and shared["Validation"]["repeated_keys"] == 1


def test_terms_validation_priority_excludes_sentence_text_and_uri(work):
    def usage(i, sentence, source, uri):
        return dict(id=i, sentence=sentence, sense_no=1, tokens=[token()],
                    source=dict(uri=uri,text=source,written_at="2025-01-01"))
    shared_text = "노을 산책과 노을 놀이"
    train = [usage(1,"노을산책","노을산책","a"), usage(2,"노을 놀이",shared_text,"b"),
             usage(3,"노을안내","노을안내","c"), usage(4,"노을 체험","노을 체험","d"),
             usage(5,"노을체험","노을체험","e"), usage(6,"노을 탐색","노을 탐색"," ")]
    valid = [usage(9,"노을 산책",shared_text,"c")]
    for split, rows in zip(terms.SPLITS,(train,valid)):
        for domain in terms.DOMAINS:
            save(work / split / f"02.라벨링데이터/용례_{domain}.json",rows if domain=="레저" else [])
    report, counts, kept = terms.usage(work, [{3:term()}, {3:term()}], {})
    results = report["strict"]
    assert report["sentence"]["shared"] == 0 and report["normalized"]["shared"] == 1
    assert results["Training"]["excluded"] == Counter(dict(shared_sentence=1, shared_source_text=1,
                                                            shared_source_uri=1, duplicate_sentence=1,
                                                            missing_source=1))
    assert results["overlap_sentence"] == 0
    assert counts[0][3] == 6 and kept[0][3] == kept[1][3] == 1
    assert shared_text not in json.dumps(report, ensure_ascii=False)


def test_storage_hash_changes_with_file_path_or_contents(work):
    path = work / "공개.txt"
    payload = ("가상데이터" * 100000).encode("utf8")
    path.write_bytes(payload)
    first = storage.scan(work, measure=True)
    assert first["bytes"] == len(payload) and first["count"] == 1
    assert first["zlib6"] == len(zlib.compress(payload, level=6))
    assert first["files"][0]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert storage.scan(work, fingerprint=True)["tree_digest"] == first["tree_digest"]
    path.write_bytes(payload + b"X")
    assert storage.scan(work, fingerprint=True)["tree_digest"] != first["tree_digest"]
    other = work / "다른폴더"
    other.mkdir()
    (other / "다른이름.txt").write_bytes(payload)
    assert storage.scan(other, fingerprint=True)["tree_digest"] != first["tree_digest"]


def test_report_path_and_local_link_scope(work, monkeypatch):
    reports = work / "모음"
    monkeypatch.setattr(storage, "REPORTS", reports)
    monkeypatch.setattr(storage, "PROJECT", work)
    for invalid in ("../PHASE1.md","PHASE1/../../outside.md","PHASE1.json","readme.md"):
        with pytest.raises(ValueError):
            storage.report_path(invalid)
    target = storage.report_path("PHASE11_TEST-1.md")
    assert target.parent == reports
    target.write_text("[홈](../홈%20화면.md#섹션) [없음](없는경로.txt)", encoding="utf8")
    (work / "홈 화면.md").write_text("[보고](모음/PHASE11_TEST-1.md) [웹](https://example.org) [장](#절)",
                                   encoding="utf8")
    assert storage.check_links() == {"checked":3, "broken":[(target.name, "없는경로.txt")]}

