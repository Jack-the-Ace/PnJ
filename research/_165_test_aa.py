"""11-AE. 수업 08/02 조건 분기 94~119행, 08/03 반복 129~140행을 본떠 정상·고장 경로를 검증한다.
합성 문장과 모의 호출만 사용한다. 147의 실측이나 사람 판정과 합치지 않는다.
"""
import json
import pytest
from research import _149_reply_gate as old, _158_control as ctl, _159_meaning as sem
from research import _160_local_repair as local
from research._161_compare_aa import lock


@pytest.fixture(scope="module")
def graph():
    return local.build(True)


def codes(user,answer,history=()):
    detail=sem.diagnose(user,list(history),answer)
    for z in detail["issues"]:
        if z["code"]!="length":
            assert answer[z["begin"]:z["end"]]==z["fragment"]
    return {z["code"] for z in detail["issues"]}


@pytest.mark.parametrize("user,answer,flag",[
    ("엄마와 가요.","어머니와 가시는군요.","new_person"),
    ("오후 3시에 가요.","오후 3 시에 가시는군요.","new_date"),
    ("더 둘러보고 싶어요.","카페도 추가해 드릴까요?","internal_or_promise"),
    ("휠체어를 이용해요.","이동 시간이 조금 길어져도 괜찮으실까요?","unverified_access"),
])
def test_false_alarm(user,answer,flag):
    assert flag in old.blockers(user,[],answer)
    assert not codes(user,answer)


@pytest.mark.parametrize("a,b",[
    ("오후 세 시","15:00"),("오전 9시","오전 아홉 시"),
    ("2030년 5월 12일","2030-05-12"),("오후 2시반","14:30"),
])
def test_same_time(a,b):
    assert sem.times(a) and sem.times(a)==sem.times(b)


@pytest.mark.parametrize("user,answer,flag",[
    ("어머니와 가요.","이모와 가시는군요.","person"),
    ("오전 네 시에 가요.","오후 4시에 가시는군요.","time_added"),
    ("영화 보러 가요.","예약했어요.","false_action"),
    ("더 둘러보고 싶어요.","카페도 추가해 드릴게요.","promise"),
    ("영화 보러 가요.","결제 완료했어요. 괜찮으세요?","false_action"),
    ("산책해요.","<think>분석</think>","private"),
    ("쉬고 싶어요.","test@example.invalid","private"),
    ("휠체어가 필요해요.","여기는 휠체어 이용이 가능해요.","assurance"),
    ("땅콩 알레르기가 있어요.","안전하니 걱정 없어요.","assurance"),
    ("Please check the stairs.","It is wheelchair accessible.","assurance"),
    ("이모는 자막이 필수예요.","엄마에게 자막이 필수예요.","target"),
    ("친구는 술을 마시고 저는 안 마셔요.","친구는 술을 안 마시는군요.","polarity"),
    ("술은 싫지만 춤추고 싶어요.","술을 마시고 싶으시군요.","polarity"),
    ("친구가 실망했어요.","실망하셨군요.","emotion_owner"),
    ("집에 가요.","속상하셨군요.","feeling_added"),
    ("비가 오면 전시를 볼래요.","전시를 보기로 하셨군요.","if_to_fact"),
    ("가능하면 카페에 갈래요.","카페는 필수예요.","force"),
    ("I want to stay sober.","You want to drink.","polarity"),
])
def test_meaning(user,answer,flag):
    assert flag in codes(user,answer)


def test_actors():
    _,facts=sem.evidence([],"친구는 술을 마시고 저는 안 마셔요.")
    assert facts["음주","친구"]["status"]=="active"
    assert facts["음주","self"]["status"]=="avoid"
    _,facts=sem.evidence([],"술집은 피하고 싶어요.")
    assert ("주류시설","self") in facts and ("음주","self") not in facts


def test_implicit_reference():
    assert "reactivated" in codes("그 조건은 이제 필요 없어요.","자막은 여전히 필수예요.",["자막은 필수예요."])
    assert not codes("같이 갈래요.","어머님과 같이 가시는군요.",["엄마도 와요."])


def test_partial_clause(graph):
    r=graph.invoke(dict(text="이모는 자막 있는 영화여야 해요. 전 맨 앞줄만 아니면 돼요.",history=[],
                        original="이모님께서는 자막이 필수적이고 앞쪽 좌석에 앉으셔야 하는군요."))
    assert r["route"]=="repair" and r["attempt"]==1 and not r["recheck"][-1]["flags"]
    assert all(x in r["answer"] for x in ("이모","자막","앞줄","피하고"))
    assert "앉으셔야" not in r["answer"]


def test_dependency_and_repeat(graph):
    r=graph.invoke(dict(text="한참 기다렸어요.",history=[],
                        original="기다리셨군요. 기다리셨군요. 예약을 완료했어요. 그래서 바로 들어가셔도 돼요."))
    assert r["answer"]=="기다리셨군요."
    assert "dependent" in {x["action"] for x in r["edits"]}


@pytest.mark.parametrize("bad",[TimeoutError(),ConnectionRefusedError(),json.JSONDecodeError("bad","",0),
                                 "",None,"{broken",[], "x"*600])
def test_failure(bad):
    calls=[]
    def ask(messages):
        calls.append(messages)
        if isinstance(bad,Exception):
            raise bad
        return bad,{"cap":False}
    r=local.build(True,ask).invoke(dict(text="천천히 걸을래요.",history=[]))
    assert len(calls)==1 and r["route"] in ("recover","stop") and r["answer"] and r["answer"]!=bad
    assert not r["recheck"][-1]["flags"]


@pytest.mark.parametrize("text,h",[("",[]),("x"*1001,[]),("안녕",["x"]*33),("안녕",[{}]),(None,[]),("test@example.invalid",[])])
def test_bad_input(text,h):
    r=local.build(True,lambda _:pytest.fail("호출 금지")).invoke(dict(text=text,history=h))
    assert r["failed"] and r["route"] in ("recover","stop")


def test_cancel():
    q=local.Requests()
    x=q.start("first")
    assert q.start("first") is None
    y=q.start("next")
    assert not q.finish("first",x,"stale")
    assert q.finish("next",y,"new")
    z=q.start("cancel")
    assert not q.finish("cancel",z) and not q.finish("cancel",z,"late")
    assert q.latest.reply=="new"


def test_control():
    rows=ctl.reference("V")+ctl.reference("N")
    assert len(rows)==112 and ctl.count(rows,"flags")==dict(TP=28,TN=28,FP=18,FN=23,hold=13,empty=2)
    assert lock()["criteria"]==ctl.RUBRIC
    user,item=list(ctl.originals("V"))[19]
    d=sem.diagnose(user["text"],user["history"],item["answers"]["D"]["reply"],item["evidence"])
    assert d["intermediate"] and not d["issues"]
    assert rows[39]["flags"]==["source_conflict"] and not rows[39]["direct"]


def test_floor(graph):
    user,item=list(ctl.originals("V"))[20]
    r=graph.invoke(dict(text=user["text"],history=user["history"],original=item["answers"]["D"]["reply"]))
    assert "glass floor" in r["answer"] and "going for a walk" not in r["answer"]
    assert not r["recheck"][-1]["flags"]
