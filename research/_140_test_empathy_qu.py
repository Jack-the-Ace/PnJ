"""11-Q~T. 합성 입력으로 선별·이력·입력 마스킹과 판독 경계를 검사한다.
06/06 문장 RNN 셀 3·4의 쌍 분리와 07/05 LoRA 셀 4의 messages를 참고했다.
"""
import pytest
from research import _128_empathy_pairs as pairs
from research import _131_evidence as frames
from research import _132_empathy_generate as generation
from research import _139_reply_results as results


def test_open_event_slices_cannot_shift_or_be_invented():
    source=["문 앞에서 망원경을 조립했어요.","  엄마를 위해 잠시 쉴 곳이 필요해요."]
    view=frames.build(source[-1],source[:-1])
    first,last=view["spans"]
    assert "망원경" in first["quote"]
    assert last["possible"]["applies_to"]=="엄마"
    assert not last["possible"].get("emotions")
    for fake in (dict(first,turn=1),dict(first,start=-1),dict(first,quote="대여"),dict(first,start=True)):
        assert not frames.verify(source,fake)


def test_keep_previous_wish_when_only_feeling_changes():
    views=[frames.build(b,[a]) for a,b in generation.EXAMPLES[:4]]
    assert views[0]["continuity"]["possible_retained"]==["전시","카페"]
    assert views[1]["continuity"]["possible_retained"]==["산책"]
    assert views[2]["continuity"]["possible_retained"]==["신나게 놀기"]
    assert views[2]["spans"][-1]["possible"]["state_change"]=="improved"
    assert views[3]["continuity"]["needs_check"][0]["possible_avoid"]=="음주"
    assert not views[3]["continuity"]["possible_retained"]
    assert not frames.build(generation.EXAMPLES[0][1])["continuity"]


def test_no_private_gold_or_focus_in_prompt():
    rows=generation.inputs()
    assert all(set(r)=={"id","text","history"} for r in rows)
    assert all(r["id"].startswith(("X","T","N","D")) for r in rows)
    assert len([r for r in rows if r["id"].startswith("N") and r["history"]])==8
    text="빈 병으로 조명을 만들었어요."
    assert generation.messages(text)[1]["content"]==text
    assert text in generation.messages(text,["이전 발화"],True)[1]["content"]


@pytest.mark.parametrize("i,strategy,reply,expected",[
    (1,["동조"],"상황이 어떤지 알아요.","prior_turns_required"),
    (0,["조언"],"상황이 어떤지 알아요.","strategy"),
    (0,["위로"],"오늘 공연이 취소됐다니 정말 아쉽겠다.","speech_level"),
    (0,["동조"],"오늘 공연이 취소됐군요. 오늘 공연이 취소됐군요.","repetition"),
])
def test_pair_filter(i,strategy,reply,expected):
    a={"text":"아주 오랜만에 보기로 했던 공연이 비 때문에 취소됐어요."}
    assert pairs.rejected(i,a,{"text":reply,"strategies":strategy})==expected


def test_no_generation_supervision_on_prompt():
    class Fake:
        eos_token_id=123
        def apply_chat_template(self,*args,**kwargs):
            return [3,4]
        def encode(self,*args,**kwargs):
            return [7,8,9]
    row=dict(id="x",messages=generation.messages("상황")+[{"role":"assistant","content":"답"}])
    encode=generation.ops.tokenized_example
    assert encode(Fake(),row,6)["labels"]==[-100,-100,7,8,9,123]
    with pytest.raises(ValueError):
        encode(Fake(),row,5)


@pytest.mark.parametrize("score",["10","2010000001","200001000","3"+"0"*8])
def test_invalid_readings(score):
    with pytest.raises(ValueError):
        results.parse(score)


def test_uncertainty_denominator_and_haeyo():
    grades=[dict(results.parse("200010011"),id=i,lang="ko",reply="들었어요.",cap=False,echo=False,leak=False)
            for i in ("N01","N06","N32")]
    summary=results.summarize(grades)
    assert summary["uncertainty_den"]==1 and summary["peak"]==summary["full"]==summary["yo"]==3
    assert summary["full_natural"]==summary["full_no_echo"]==3
    assert not results.style("맞아요. 해 봐.")


def test_echo_is_distinct_from_coverage():
    case={"history":["일이 끝났어요."],"text":"걷고 싶어요!"}
    assert results.copied(case,"일이 끝났어요. 걷고 싶어요.")
    assert results.copied(case,"걷고싶어요")
    assert not results.copied(case,"산책을 생각하고 계세요.")


def test_offline_comparison_omits_gold_and_previous_when_requested(monkeypatch):
    from research import _141_local_check as local
    calls=[]
    def fake(port,path,body):
        calls.append(body)
        return {"model":local.NAME,"done":True,"message":{"content":"표본"},"done_reason":"stop","eval_count":1}
    monkeypatch.setattr(local,"call",fake)
    item={"id":"test","history":["앞 문장"],"text":"현재 문장","focus":"숨긴 기준"}
    for flag in (True,False):
        local.run(0,item,flag)
    assert "앞 문장" in str(calls[0]) and "앞 문장" not in str(calls[1])
    assert "숨긴 기준" not in str(calls) and all(not x["think"] for x in calls)


def test_secondary_assignment_keeps_same_reply_and_hides_order(tmp_path,monkeypatch):
    from research import _143_second_look as extra
    frozen=tmp_path/"cases.json"
    extra.write_new(frozen,dict(criteria={},rows=[dict(id="one",history=["이전"]),dict(id="two",history=[])]))
    for tag in ("F","F0"):
        extra.write_new(tmp_path/(tag+".json"),dict(rows=[dict(id=i,reply="합성") for i in ("one","two")]))
    monkeypatch.setattr(extra,"NEW",frozen)
    monkeypatch.setattr(extra,"FROZEN",extra.file_sha(frozen))
    monkeypatch.setattr(extra,"OUT",tmp_path)
    extra.prepare()
    rows=extra.read(tmp_path/"secondary.json")["rows"]
    assert all(row["replies"]==["합성"] and "method" not in row for row in rows)
    assert extra.read(tmp_path/"secondary_order.json")["assignment"]=={"one":{"F":0,"F0":0},"two":{"F":0}}
