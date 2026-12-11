"""합성 발화 → 로컬 검수 양식·비공개 배정표, 사람이 내보낸 검수 결과 → 봉인.
035 검수실의 정규화·지문과 06/07 셀 2의 입력/정답 분리를 재사용한다. 회원 DB를 열지 않는다.
"""
import argparse
import json
from pathlib import Path
import secrets
import tempfile

from backend._015_intent import analyze
from backend._097_companion_reply import companion_reply as old_reply
from backend._105_context_reply import companion_reply as new_reply
from ._035_review_store import fingerprint, normalized, ROOT
from ._093_phase11_intent import development_sets
from ._104_scope_compare import read_json

PROMPTS=ROOT/"data/pnj/107_human_prompts.json"
TEMPLATE=Path(__file__).with_name("109_review.html")
FIELDS=["감정·상태","희망","회피","필수","일반 선호","추가·정정·철회","미확인"]
SCALES=["감정 이해","발화와 일치","자연스러운 공감","공손한 말투","반복이 적음","다음 대화로 연결","이해받는 느낌"]
SUBJECTS=["본인","동행인","제3자","불명확"]
TIMES=["과거","현재","미래","불명확"]

def prepare(dest):
    """의도에는 예측을 만들지 않는다. 동일 응답자 안에서 두 응답의 앞뒤 노출 횟수를 균형 있게 배정한다."""
    prompts=read_json(PROMPTS)
    _,groups=development_sets()
    previous={normalized(r["text"]) for rows in groups.values() for r in rows}
    previous.update(normalized(r["text"]) for f in read_json(ROOT/"data/pnj/103_contrast.json")["families"] for r in f["rows"])
    rows=prompts["intent"]+prompts["empathy"]
    texts={normalized(r["text"]) for r in rows}
    if len(texts)!=len(rows) or texts & previous or len({r["family"] for r in rows})!=len(rows):
        raise ValueError("문장 또는 가족이 겹쳐요.")
    if dest.exists():
        raise FileExistsError("기존 검수 배정을 보호해요. 새 폴더를 지정해 주세요.")
    study_id=secrets.token_hex(12)
    public=dict(study=study_id,intent=prompts["intent"],empathy=[],fields=FIELDS,scales=SCALES,
                subjects=SUBJECTS,times=TIMES)
    key={}
    orders=[i%2 for i in range(len(prompts["empathy"]))];secrets.SystemRandom().shuffle(orders)
    for scene,flip in zip(prompts["empathy"],orders):
        text=scene["text"]; state=analyze(text).state
        pair=[("prior",old_reply(text,state.emotions,state.desired)),("context",new_reply(text))]
        if flip:pair.reverse()
        public["empathy"].append({**scene,"answers":[v for _,v in pair]})
        key[scene["id"]]=[name for name,_ in pair]
    public["version"]=fingerprint(public)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged=Path(tmp)/"study";staged.mkdir()
        (staged/"private").mkdir()
        (staged/"private/assignment.json").write_text(json.dumps(dict(key=key,form=public),ensure_ascii=False,indent=2),"utf8")
        page=TEMPLATE.read_text("utf8").replace("__PUBLIC_FORM__",json.dumps(public,ensure_ascii=False).replace("<",r"\u003c"))
        (staged/"review.html").write_text(page,"utf8")
        staged.rename(dest)

def overlap_audit(dest):
    """발화만 비교한다. 검수 대기 발화를 의도 모델로 예측하거나 사람 정답을 생성하지 않는다."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    _,groups=development_sets()
    old=[r for rows in groups.values() for r in rows]
    contrast=[r for family in read_json(ROOT/"data/pnj/103_contrast.json")["families"] for r in family["rows"]]
    prompts=read_json(PROMPTS)
    output={}
    for name,reference,target in [("contrast_vs_prior",old,contrast),
                                  ("review_vs_prior_and_contrast",old+contrast,prompts["intent"]+prompts["empathy"])]:
        vector=TfidfVectorizer(analyzer="char",ngram_range=(3,5))
        bank=vector.fit_transform([normalized(r["text"]) for r in reference])
        sim=(vector.transform([normalized(r["text"]) for r in target])@bank.T).toarray()
        output[name]=[dict(id=r["id"],nearest=reference[int(vals.argmax())]["id"],cosine=float(vals.max()))
                      for r,vals in zip(target,sim)]
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(output,indent=2),"utf8")

def validate(draft, form, kind):
    """행·주체·시점·모든 평정·사람 확인을 재검증한다. 초안이나 다른 배정표를 봉인할 수 없다."""
    if draft.get("version")!=form["version"] or draft.get("study")!=form["study"]:
        raise ValueError("검수지 판본이 달라요.")
    answers=draft.get(kind,{})
    ids={r["id"] for r in form[kind]}
    if set(answers)!=ids:
        raise ValueError("빠지거나 다른 항목이 있어요.")
    for ident in sorted(ids):
        r=answers[ident]; ok=r.get("confirmed") is True
        if kind=="intent":
            entries=r.get("mentions")
            ok=ok and isinstance(entries,list) and bool(entries)
            if ok:
                for m in entries:
                    ok=ok and m.get("주체") in SUBJECTS and m.get("시점") in TIMES
                    ok=ok and all(isinstance(m.get(k),str) for k in FIELDS)
        else:
            ok=ok and r.get("choice") in ["A","B","동률"]
            marks=r.get("scores",{})
            ok=ok and all(type(v:=marks.get(a,{}).get(s)) is int and 1<=v<=5 for a in ("A","B") for s in SCALES)
        if not ok:raise ValueError(f"{ident}의 사람 판단이 아직 완료되지 않았어요.")
    return answers

def seal(dest, file, kind):
    source=read_json(dest/"private/assignment.json")["form"]
    digest={k:v for k,v in source.items() if k!="version"}
    if fingerprint(digest)!=source["version"]:raise ValueError("검수지가 변경됐어요.")
    answers=validate(read_json(file),source,kind)
    record=dict(study=source["study"],form_sha256=source["version"],kind=kind,
                status="human_declared",answers=answers,answer_sha256=fingerprint(answers))
    # 사람이 확정한 판본은 배타적 생성으로 보존한다. 정정은 새 배정판에서 따로 진행한다.
    with (dest/"private"/f"sealed-{kind}.json").open("x",encoding="utf8") as fp:
        json.dump(record,fp,ensure_ascii=False,indent=2)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cmds=cli.add_subparsers(dest="action",required=True)
    prep=cmds.add_parser("prepare");prep.add_argument("directory",type=Path)
    audit=cmds.add_parser("audit");audit.add_argument("file",type=Path)
    finish=cmds.add_parser("seal");finish.add_argument("directory",type=Path);finish.add_argument("kind",choices=["intent","empathy"]);finish.add_argument("draft",type=Path)
    args=cli.parse_args()
    if args.action=="audit":overlap_audit(args.file)
    elif args.action=="prepare":prepare(args.directory)
    else:seal(args.directory,args.draft,args.kind)
