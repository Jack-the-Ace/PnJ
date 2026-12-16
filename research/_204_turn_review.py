"""203과 기존 합성 문항 → 이전 버전의 분기 추적, 동일 조건의 서버 대화 결과, 가림 판독 표.
[수업 기반] 06/07 BERT 문맥기반 검색 의도 분석 셀 2의 문맥별 질의, 06/03 영화 리뷰
셀 14의 평가 분리, 08/02 langgraph_conditional_edge.py 94~116행의 분기와
03/02 데이터분석 및 시각화 셀 23의 집계. 모듈로 실행. 회원 정보와 실제 대화는 읽지 않는다.
"""
import argparse
import asyncio
from collections import Counter
from contextlib import nullcontext
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / ".verification/phase11-final-plus2/eval"
HISTORY = BASE / "data/processed/phase11-final-plus1"
FROZEN = "dce1388fe9df336307501f0518fe02d68748ff2d4aacd63044c330b208173a3b"
# 189·195·196은 원래 판독을 건드리지 않고, 후속 처리·기능 요청을 별도로 분류했다.
# 상태·경험을 털어놓거나 희망에 관한 상황 설명이 중심이면 공감, 나머지는 처리로 채점한다.
OPERATIONS = {
    "189": {
        "조건 확인": [26,36,37,38,39,42,45,54],
        "활동 요청·안내": [8,9,10,18,19,22,23,30,43,44,56,58],
        "유지·추가·수정": [46,47,48,49,50,52,59],
    },
    "195": {
        "질문·확인": [14,17,18,21,26,27,31,35,36,38,41,43],
        "계획 변경·보류": [16,29,30,32,34,37,39,40,42],
    },
    "196": {
        "동행·시설·이동 조건": [28,29,30,31,32,35,38,45],
        "활동 요청·안내": [3,11,13,14,16,19,34,37,49],
        "유지·추가·수정": [39,40,41,42,43,50],
    }
}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name, data):
    with (OUT/name).open("x", encoding="utf8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)


def cases(group):
    source = next((BASE/"tests").glob(group+"_*.json"))
    if group == "203" and sha(source) != FROZEN:
        raise ValueError("203 평가 판본을 다시 확인하세요.")
    for row in read(source)["rows"]:
        if group == "203":
            reason = "" if row["empathy"] else "확인·처리"
        else:
            reason = next((key for key,ids in OPERATIONS[group].items() if int(row["id"][1:]) in ids), "")
        yield dict(row, operation=reason, empathy=not reason)


def load_snapshot(version):
    """[추가 개념] 이전 판본의 패키지를 별도 프로세스에서 먼저 찾는다. 다른 실행의 캐시와 섞지 않는다."""
    import backend
    archive = OUT/"snapshot/backend"
    frozen = read(OUT.parent/"source-before.json")
    for path in archive.iterdir():
        if path.is_file() and sha(path) != frozen[str(Path("backend")/path.name)]:
            raise ValueError(path.name)
    if version == "before":
        # 공개 장소 카탈로그·모델 위치가 달라지지 않도록 원본과 같은 지문인 조회 모듈만 원래 위치에서 읽는다.
        for number in ["052", "053", "060"]:
            path = next((BASE/"backend").glob(f"_{number}_*.py"))
            if sha(path) != sha(archive/path.name):
                raise ValueError("공개 조회 모듈이 바뀌었습니다. "+path.name)
        from backend import _052_tourism_data, _053_tourism_mcp, _060_semantic_search
    paths = [str(archive)]
    if version in ("1","2"):
        paths.insert(0,str(OUT.parent.parent/"phase11-final-plus1"/("candidate-"+version)))
    # backend는 namespace 패키지일 수도 있어 검색 경로만 명시한다.
    backend.__path__ = [*paths, *backend.__path__]


def trace_call(talk,row,mode):
    """프로파일러는 함수가 실제 반환될 때의 이름과 결과 유무만 모은다. 원문·실행 지시는 재사용하지 않는다."""
    calls, returned, changed = Counter(), Counter(), Counter()
    guards = []
    def profile(frame, event, result):
        if event != "return":
            return
        name = frame.f_code.co_name
        if name not in {"term_reply","spoken_reply","conversation","care","_baseline_follow","spoken_form",
                        "literal_context","trial_reply","current_focus","_context_reply","conversational_context"}:
            return
        calls[name] += 1
        if result:
            returned[name] += 1
        if name in {"literal_context", "spoken_form","current_focus"} and result != frame.f_locals.get("text"):
            changed[name] += 1
        if name == "_context_reply":
            local = frame.f_locals
            guards.append(frame.f_lineno)
            if not re.search("[가-힣ㄱ-ㅎ]",row["text"]):
                guards.append("비한국어")
            data = local.get("data",{})
            guards.extend(key for key in ["user_uncertain","conditional","required","avoided","changes"] if data.get(key))
            if "own" in local and not local["own"]:
                guards.append("본인절없음")
            if talk.PAUSE.search(row["text"]):
                guards.append("보호단서")
    previous = sys.getprofile()
    try:
        sys.setprofile(profile)
        answer = talk.trial_reply(row["text"],mode,row["prior"])
    finally:
        sys.setprofile(previous)
    return dict(answer=answer,calls=calls,returned=returned,changed=changed,guards=guards)


def archive_run(version):
    load_snapshot(version)
    from backend import _176_talk as talk
    from backend import _193_turn as spoken
    results = {}
    for group in (["189"] if version=="1" else ["196","195"]):
        path = {"189":HISTORY/"context-20261215-161908/samples.json",
                "196":HISTORY/"transfer-20261215-162555/samples.json","195":HISTORY/"targeted-run.json"}[group]
        data = read(path)
        old = {(x["id"],x["mode"]):x for x in data.get("samples",data.get("rows"))}
        inputs = data.get("inputs",data.get("sources"))
        for module in [talk,spoken,talk.daily,talk.guard,talk.reply]:
            file = Path(module.__file__)
            assert sha(file)==inputs[file.name],file.name
        words = Path(talk.__file__).with_name("175_daily_words.json")
        assert sha(words)==inputs[words.name]
        rows = {}
        for row in cases(group):
            text = row["text"]
            info = {"prior": bool(row["prior"]),"matches":[label for a,b,label in talk.base.mentions(text, talk.EXTRA)]}
            for mode in "ABCD":
                record = trace_call(talk,row,mode)
                entry = old[row["id"],mode]
                record.update(same=record["answer"]==entry["answer"],original=entry["answer"],timings=len(entry["ms"]))
                info[mode] = record
            rows[row["id"]] = info
        results[group] = rows
    write(f"trace-{version}.json", results)


def cue_audit(version):
    """표기와 본인 단서를 별도로 센다. 한 발화에 여러 표현이 있으면 한 문항의 목록으로 둔다."""
    load_snapshot(version)
    from backend import _176_talk as talk
    results={}
    for group in (["189"] if version=="1" else ["196","195"]):
        rows={}
        for row in cases(group):
            text=row["text"]
            def matches(words):
                return sorted({label for clause,_,_ in talk.segments(text)
                               for _,_,label in talk.base.mentions(clause,words)})
            own,_,other=talk.signals(text)
            rows[row["id"]]=dict(existing=matches(talk.WORDS),extra=matches(talk.EXTRA),
                                 self_cues=own,other_segments=len(other))
        results[group]=rows
    write(f"cues-{version}.json",results)


def public_state(mind):
    """회원·발화 원문을 저장하지 않는다. 사용자가 밝힌 합성 조건 중 판정에 쓰는 항목만 남긴다."""
    if hasattr(mind,"model_dump"):
        mind=mind.model_dump(mode="json")
    return {k:v for k,v in (mind or {}).items() if k in {
        "emotions","desired","required","avoided","stay_tags","companions","district","avoided_districts"} and v}


async def final_turn(chat,row):
    """074의 최초 발화와 추가 요청 구분을 따른다. 실제 073 응답을 받아 빈 공감과 빈 결과를 따로 센다."""
    prior,text=row["prior"],row["text"]
    mood = chat.mood_turn(prior[0] if prior else text)
    if not prior:
        return dict(status="mood",response=mood["empathy"],notice="",state=public_state(mood["state"]))
    # 날짜·개인화 미입력. 주어진 최초 스타일과 수정 이력만 전달한다.
    words = [*prior[1:],text]
    turn = chat.StyleTurn(mood=mood["state"],text=words[0],refinements=words[1:])
    response = await chat.recommend(turn,None)
    info = response.get("dialog",{})
    notice = response.get("message","")
    if info.get("message") and info["message"] != notice:
        notice = (info["message"]+" "+notice).strip()
    return dict(status=response["status"],response=response.get("welcome",""),notice=notice,
                state=public_state(response.get("state")),action=info.get("action"),
                keep=bool(response.get("keep_result")),options=len(response["options"]),
                calls=len(response.get("retrieval",[])))


async def service_run(version,label):
    if version == "before":
        load_snapshot(version)
    from backend import _073_travel_chat as chat
    from backend import _054_tourism_graph as graph
    rows={}
    # [추가 개념] 동일한 공개 장소 조회 세션을 이 프로세스 안에서만 재사용해 서버 시작 시간을 아낀다.
    # 도구·그래프·조회 결과는 교체하지 않는다. 회원 로그인이나 후보 저장은 별도의 웹 통합 시험에서 검증한다.
    from unittest.mock import patch
    async with graph.course_lookup_session():
        with patch.object(chat,"course_lookup_session",nullcontext):
            for group in ("203","189","195","196"):
                entries=[]
                for row in cases(group):
                    try:
                        record=await final_turn(chat,row)
                    except Exception as exc:
                        record=dict(status="error",response="",notice="",error=type(exc).__name__)
                    entries.append(dict(id=row["id"],**record))
                rows[group]=entries
                print(group,len(entries),dict(Counter(x["status"] for x in entries)),flush=True)
    sources={Path(x.__file__).name:sha(Path(x.__file__)) for x in (chat,chat.dialog,chat.speech,chat.catalog)}
    write(label+".json",dict(sources=sources,rows=rows,version=version,review_sha=sha(Path(__file__))))


DIRECT = {
    # 이전 '현재 감정' 표지에는 반어·간접 상태도 있어 189의 반어(F24)와
    # 직전 피로만 언급한 F51은 직접 감정 분모에서 제외했다. 새 전처리 기준을 명시한다.
    "189":[2,4,7,11,12,15,20,27,28,29,31,34,55,60],
    "195":[19,20,25,28,45,46],
    "196":[2,6,15,17,20,22,23,24,25,27,44,46,48],
}
RULES = {
    "scope":"실제 073 서버의 최초 반응 또는 마지막 턴 안내까지 확인. 여행 화면 전체와 상세 일정 채점은 별도다.",
    "grade":"2 핵심 반영 또는 명시적 처리 및 구체적 확인, 1 구체적 의미 일부, 0 누락·무응답, -1 반대 의미.",
    "success":"등급 2이고 오류가 없을 때만 성공. 공감 필요 시 안내만으로 성공 처리하지 않는다.",
    "kept":"M 현재 본인 감정·상태 보존, H 직전의 필요한 의미 연결, G 상황을 짚지 못하고 범용 재질문.",
    "issues":"P 당사자 오류, T 시점 오류, U 발화 근거 없는 감정, X 필수·강한 회피 거스름 또는 근거 없는 보장. 동시 표기 가능.",
    "nonresponse":"전체 실제 문구 공란, 서버 예외, 공감 필요 턴에서 처리 안내만 나오며 공감이 빠진 경우를 따로 집계한다.",
    "direction":"반전은 명시적으로 반대로 표현하거나 해당 동작에 반대로 응답할 때만 판독. 조용히 놓친 부분은 누락.",
    "prior":"합성 이력을 현재 질문 앞에 둔다. 종료·보류가 필요한데 실제로 새 조건을 누적하면 결과와 함께 확인한다.",
}


def short_id(group,item):
    """[추가 개념] 같은 상황에서 응답이 같으면 같은 판독으로 집계한다.
    이름·실행시간은 제외한다. 실제 응답과 처리 동작이 다르면 별도로 읽어야 한다.
    """
    shown={k:item[k] for k in ["id","response","notice","status","action","keep"] if k in item}
    text=group+json.dumps(shown,ensure_ascii=False,sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def blind(label):
    source = read(OUT/"before.json")["rows"], read(OUT/(label+".json"))["rows"]
    groups={}
    for g in source[0]:
        rows=[]
        for row,first,second in zip(cases(g),source[0][g],source[1][g],strict=True):
            assert row["id"]==first["id"]==second["id"]
            distinct={short_id(g,r):r for r in [first,second]}
            # 해시 순으로 섞는다. 교차 비교로 표현의 차이를 짐작할 가능성은 여전히 남는다.
            for key,doc in sorted(distinct.items()):
                rows.append(dict(key=key,id=row["id"],focus=row["focus"],operation=row["operation"],
                                 text=doc["response"],notice=doc["notice"],status=doc["status"],
                                 action=doc.get("action"),keep=doc.get("keep",False)))
        groups[g]=rows
    write(f"{label}-blind.json",dict(rules=RULES,rows=groups))


def scores(group,items,marks):
    """수업의 그룹별 합계를 전체·공감·처리별 분모와 함께 구한다. 같은 질문의 재실행 횟수는 세지 않는다."""
    rows=list(cases(group))
    records=[]
    for row,item in zip(rows,items,strict=True):
        key=short_id(group,item)
        mark=marks[key]
        assert row["id"]==item["id"]==mark["id"] and mark["level"] in (-1,0,1,2)
        assert set(mark["flags"])<=set("PTUXMHG")
        direct=("M" in row["tags"] if group=="203" else int(row["id"][1:]) in DIRECT[group])
        empty=not (item["notice"]+item["response"]).strip()
        flags=mark["flags"]
        assert not ("M" in flags and not direct or "H" in flags and not row["prior"])
        success=mark["level"]==2 and not set("PTUX").intersection(flags) and not empty
        records.append(dict(mark,operation=row["operation"],success=success,direct=direct,history=bool(row["prior"]),
                            empty=empty,error="error" in item,no_companion=not item["response"],
                            answer=item["response"] or item["notice"]))
    def ratios(selected):
        stats={}
        def add(name,test,when=lambda r:True):
            target=[r for r in selected if when(r)]
            n,d=sum(bool(test(r)) for r in target),len(target)
            stats[name]=[n,d,round(100*n/d,2) if d else None]
        for i,name in enumerate(("누락","일부","전체","반전")):
            add(name,lambda r:r["level"]==(i if i<3 else -1))
        for code,name in zip("PTUXG",("주체","시점","감정단정","조건위반","범용질문")):
            add(name,lambda r:code in r["flags"])
        add("직접감정",lambda r:"M" in r["flags"],lambda r:r["direct"])
        add("이력",lambda r:"H" in r["flags"],lambda r:r["history"])
        for name,field in (("성공","success"),("빈응답","empty"),("오류","error"),("보조공란","no_companion")):
            add(name,lambda r:r[field])
        add("공감누락",lambda r:r["level"]==0 and r["no_companion"],lambda r:not r["operation"])
        generic=Counter(r["answer"] for r in selected if "G" in r["flags"])
        n=sum(generic.values())-len(generic)
        stats["범용중복"]=[n,len(selected),round(100*n/len(selected),2) if selected else None]
        return stats
    return {"전체":ratios(records),"공감":ratios([r for r in records if not r["operation"]]),
            "처리":ratios([r for r in records if r["operation"]]),
            "비해당":dict(Counter(r["operation"] for r in records if r["operation"]))}


def grade(label):
    source=OUT/f"{label}-blind.json"
    reading=read(OUT/f"{label}-reading.json")
    assert sha(source)==reading["hash"]
    assert read(source)["rules"]==RULES
    need={r["key"] for items in read(source)["rows"].values() for r in items}
    marks=reading["marks"]
    assert set(marks)==need
    results={}
    for version in ("before",label):
        data=read(OUT/f"{version}.json")
        results[version]={g:scores(g,items,marks) for g,items in data["rows"].items()}
    write(f"{label}-summary.json",results)


def similarity():
    """190에 196과의 비교를 추가한다. 음역·의역·의미 중복을 문자 일치율로 증명할 수 없다."""
    from research._190_context_eval import overlap
    from research._177_plus_dialog import normalize
    rows=list(cases("203"))
    result=overlap(rows,True)
    old={normalize(s) for row in cases("196") for s in [row["text"],*row["prior"]]}
    result["transfer_count"]=len(old)
    result["transfer_overlap"]=[(x["id"],i) for x in rows for i,s in enumerate([x["text"], *x["prior"]])
                                if any(SequenceMatcher(None,normalize(s),p).ratio()>=.8 for p in old)]
    write("similarity.json",result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["1","2","cues1","cues2","before","after","blind","grade","overlap"])
    parser.add_argument("--label",default=None)
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if args.stage=="overlap":
        similarity()
    elif args.stage in ("cues1","cues2"):
        cue_audit(args.stage[-1])
    elif args.stage in ("1","2"):
        archive_run(args.stage)
    else:
        # [변경 이유] 외부 서비스와 실사용 DB가 없는 로컬 연구 모드에서만 실행한다.
        label=args.label or args.stage
        if not re.fullmatch(r"[a-z][a-z0-9-]*",label):
            raise ValueError("실행 이름을 확인하세요.")
        if args.stage=="blind":
            return blind(label)
        if args.stage=="grade":
            return grade(label)
        os.environ.update(PNJ_DB_PATH=str(OUT/"isolated.sqlite3"),PNJ_WEATHER_ENABLED="0",
                          LANGSMITH_TRACING="false",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
        asyncio.run(service_run(args.stage,label))


if __name__=="__main__":
    main()
