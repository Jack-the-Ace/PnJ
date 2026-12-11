"""합성 입력으로 하이브리드 경계·블라인드 검수 봉인을 검증한다. 035의 지문·결정 분리 방식을 참고했다."""
import json

import pytest

from backend._102_context_rules import contextual
from research._104_scope_compare import combine
from research._108_human_study import FIELDS, SCALES, fingerprint, validate, seal

def fake_model(text):
    pred=contextual("피곤하지만 클럽에 가고 싶어요.")[1]
    pred["state"]["required"]=["클럽"]
    return pred

@pytest.mark.parametrize("text",["친구가 진이 빠졌대요.","예전엔 진이 빠졌어요.","I wish I were happy.","제 휴대폰 배터리가 다 됐어요.","진이 빠지지는 않았어요. 잠깐 쉬고 싶어요.","진이 빠질까 봐 걱정돼요."])
def test_model_cannot_assign_other_or_uncorroborated_facts(text):
    base=contextual(text)[1]
    output,log=combine(text,base,fake_model(text))
    assert output==base and "required" in log

def test_hybrid_only_adds_corroborated_self_mood():
    text="짐을 정리하니 진이 빠져요. 카페에 가고 싶어요."
    original=contextual(text)[1]
    result,_=combine(text,original,fake_model(text))
    assert result["state"]["emotions"]==["피로"]
    assert result["state"]["required"]==[] and original["state"]["emotions"]==[]

def fixture():
    form={"study":"fixture","intent":[{"id":"x"}],"empathy":[{"id":"y"}]}
    form["version"]=fingerprint(form)
    draft=dict(study="fixture",version=form["version"],intent={"x":{"confirmed":True,"mentions":[
        {"주체":"본인","시점":"현재",**dict.fromkeys(FIELDS,"")}]}},
        empathy={"y":{"confirmed":True,"choice":"동률","scores":{k:dict.fromkeys(SCALES,3) for k in ("A","B")}}})
    return form,draft

@pytest.mark.parametrize("field,bad",[("주체",""),("시점","언젠가")])
def test_missing_attribution_blocks_seal(field,bad):
    form,draft=fixture();draft["intent"]["x"]["mentions"][0][field]=bad
    with pytest.raises(ValueError):validate(draft,form,"intent")

def test_draft_is_not_consent_or_a_rating():
    form,draft=fixture();draft["empathy"]["y"]["scores"]["B"][SCALES[0]]=True
    with pytest.raises(ValueError):validate(draft,form,"empathy")
    draft["intent"]["x"]["confirmed"]=False
    with pytest.raises(ValueError):validate(draft,form,"intent")

def test_seal_is_immutable_and_partitioned(tmp_path):
    form,draft=fixture();private=tmp_path/"private";private.mkdir()
    (private/"assignment.json").write_text(json.dumps({"form":form}),"utf8")
    saved=tmp_path/"draft.json";saved.write_text(json.dumps(draft),"utf8")
    seal(tmp_path,saved,"intent")
    assert not (private/"sealed-empathy.json").exists()
    with pytest.raises(FileExistsError):seal(tmp_path,saved,"intent")
