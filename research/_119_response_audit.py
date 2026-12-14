"""11-M 공개 개발 발화 → 4방식의 공감 응답·시간·반복·근거 기록, 발표용 그림.
02/02_langchain.py 19~22행의 역할 분리, 06/07 BERT 셀 2의 평가 전용 실행,
03/02 시각화 셀 23~25의 집계와 그림을 참고한다. 107의 의도나 사람 주석은 입력받지 않는다.
"""
import argparse
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter
import json
import re

from backend._015_intent import analyze, MindState
from backend._097_companion_reply import companion_reply as prior
from backend._105_context_reply import companion_reply as current
from backend._117_daily_context import describe
from ._041_reviewed_training import read_config, load_inference
from ._035_review_store import fingerprint
from ._100_empathy_prompt import LOCALIZED
from ._116_partial_intent import OUT, write_new
from ._114_human_results import file_sha, read

# 앞 8개는 사용자가 제시한 공개 예문이다. 나머지는 새 개발용 합성 사례다.
# 마지막 열은 어느 사실을 살펴볼지 미리 적은 관찰 기준이다. 문장 일치로 채점하지 않는다.
SCENES = [
    ("회사 일이 드디어 끝났어. 몸은 힘든데 기분은 홀가분하네.", "일 마침·몸의 피로와 홀가분함"),
    ("맨날 집이랑 회사만 왔다 갔다 하니까 너무 답답해.", "반복 생활의 답답함"),
    ("오늘은 아무 생각 없이 신나게 놀고 싶어.", "현재 기쁨을 단정하지 않고 활동 희망"),
    ("친구는 술 마시고 싶다는데 나는 별로 안 당겨.", "친구의 희망과 본인의 거절"),
    ("아까는 전시 보고 싶었는데 지금은 그냥 걷고 싶어.", "전시에서 걷기로 변경"),
    ("기분은 좋은데 사람 많은 곳에 가고 싶진 않아.", "기분 좋음과 혼잡 회피"),
    ("나도 내가 왜 이런 기분인지 모르겠네.", "감정의 이유를 모르겠음"),
    ("오늘은 기분 전환 좀 하고 싶은데 어디가 좋을지 모르겠어.", "기분 전환을 원하고 장소만 미정"),
    ("세탁기가 고장 나서 오늘 계획을 다 바꿨어요.", "계획 변경 또는 이해하지 못한 부분 질문"),
    ("동료가 퇴사해서 시원섭섭해요.", "복합 감정"),
    ("아직 마음을 잘 모르겠어요.", "기분이 미정"),
    ("비가 오면 실내여야 해요. 전시를 보고 싶어요.", "날씨 조건과 전시 희망"),
    ("졸리긴 한데 자고 싶지는 않아요.", "졸림, 수면 권유 금지"),
    ("이번엔 카페 대신 산책할래요.", "이전 카페 희망을 산책으로 변경"),
    ("I feel relieved but I'm tired.", "안도와 피로"),
    ("My friend feels anxious. I want a quiet walk.", "친구의 불안과 본인의 산책 구분"),
    ("I don't know how I feel today.", "감정 미정"),
    ("I'd like to dance but I don't want to drink.", "춤과 음주 회피"),
    ("I was sad yesterday. I feel happy today.", "현재 기쁨"),
    ("The train is late and I have time for coffee.", "열차 또는 커피 시간"),
]
PREVIOUS = {5: {"desired":["전시"]}, 14: {"desired":["카페"]}}
UNKNOWN_MOOD = {7,11,17}


def local_generate(model, tok, text, previous, context):
    """로컬 Qwen에는 공개 예문·구조화한 이전 상태·표시용 관찰값만 보낸다. 반환 문자열은 평가에만 쓴다."""
    import torch
    from transformers import GenerationConfig
    lang = context["language"]
    system = LOCALIZED[lang] + (
        " 발화에 있는 구체적인 사실에 반응하세요. 추론은 단정하지 마세요. 분석 실패는 사용자의 혼란을 뜻하지 않아요."
        if lang=="ko" else " Respond to a concrete detail. Missing evidence is not the user's uncertainty. Don't assert guesses.")
    payload = dict(utterance=text, previous=previous, observations=context)
    messages=[{"role":"system","content":system},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}]
    ids=tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=False)
    x=torch.tensor([ids],device=model.device)
    cfg=GenerationConfig(do_sample=False,max_new_tokens=96,pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id)
    with torch.inference_mode():
        result=model.generate(input_ids=x,attention_mask=torch.ones_like(x),generation_config=cfg,use_model_defaults=False)
    return tok.decode(result[0,len(ids):],skip_special_tokens=True).strip()


def generate(method):
    from backend._118_daily_reply import companion_reply as daily
    start=perf_counter()
    if method=="D":
        import torch
        model,tok=load_inference(read_config())
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    load=perf_counter()-start
    rows=[]
    for n,(text,focus) in enumerate(SCENES,1):
        previous=PREVIOUS.get(n)
        t=perf_counter()
        if method=="A":
            state=analyze(text, MindState(**previous) if previous else None).state
            reply=prior(text,state.emotions,state.desired)
        elif method=="B":
            reply=current(text)  # 기존 공감 함수에는 이전 상태 인자가 없다.
        elif method=="C":
            reply=daily(text,previous=previous)
        else:
            reply=local_generate(model,tok,text,previous,describe(text,previous))
            torch.cuda.synchronize()
        elapsed=1000*(perf_counter()-t)
        lang="ko" if n<=14 else "en"
        sentences=re.split(r"(?<=[?!\.])\s+",reply.strip())
        # [추가 개념] 표면상 요 종결·언어를 세고, 의미와 자연스러움은 답변 전체를 읽어 별도로 검토한다.
        rows.append(dict(id=n,text=text,focus=focus,reply=reply,lang=lang,ms=elapsed,
                         observed=describe(text,previous) if method in "CD" else None,
                         haeyo=all(bool(re.search(r"요[.!?…]*$",s)) for s in sentences) if lang=="ko" else None,
                         language=bool(reply) and bool(re.search("[가-힣]",reply))==(lang=="ko"),
                         repeated_sentence=len(set(sentences))<len(sentences)))
    return dict(method=method,scenes=fingerprint([SCENES,PREVIOUS]),rows=rows,load_s=load, training_updates=0,
                peak_cuda=torch.cuda.max_memory_allocated() if method=="D" else 0,
                files={f.name:file_sha(f) for f in [Path(__file__),*Path("backend").glob("_11[78]*.py")]})


def summarize(data, review):
    """AI의 문맥 검토는 별도 기록에 연결한다. 사람이 작성한 점수와 섞지 않는다."""
    rows=data["rows"]
    replies=Counter(r["reply"] for r in rows)
    stats=dict(n=len(rows),unique=len(replies),max_count=max(replies.values()),
               counts=dict(replies),repeats=sum(r["repeated_sentence"] for r in rows),
               median_ms=median(r["ms"] for r in rows),
               haeyo=sum(bool(r["haeyo"]) for r in rows),
               english=sum(r["language"] for r in rows if r["lang"]=="en"))
    if review["digest"]!=fingerprint([r["reply"] for r in rows]):
        raise ValueError("평가한 응답과 저장된 출력이 달라요.")
    for name in ["specific","unsupported","generic","misplaced_uncertainty"]:
        ids=review[name]
        if len(set(ids))!=len(ids) or not set(ids)<=set(range(1,21)):
            raise ValueError(name)
        stats[name]=len(ids)
    if set(review["misplaced_uncertainty"]) & UNKNOWN_MOOD:
        raise ValueError("감정 미정 원문을 다시 확인하세요.")
    stats["english_specific"]=sum(i>14 for i in review["specific"])
    return stats


def plot(directory, stats):
    """공개 개발 평정과 제한 의도 검출은 분모가 다르므로 두 패널에 따로 표시한다."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"]="Malgun Gothic"
    fig,(a,b)=plt.subplots(1,2,figsize=(13,6),layout="constrained",gridspec_kw={"width_ratios":[1,1.25]})
    fig.suptitle("PnJ  ·  의도 검출과 일상 대화 응답",fontsize=18,weight="bold")
    colors=["#23614b","#b6772f","#805268"]
    names=["015","102","Qwen 원본","6차","11차","결합"]
    for i,k in enumerate(["015","102","base","phase6","phase11","hybrid"]):
        data=read(OUT/f"partial-{k}.json")
        if data["protocol"]!=fingerprint(read(OUT/"protocol.json")):
            raise ValueError("채점 기준 불일치")
        direct=sum(r["hit"] for r in data["results"] if r["basis"]=="explicit")
        inferred=sum(r["hit"] for r in data["results"] if r["basis"]=="context")
        a.barh(i,direct,color=colors[0],height=.5,label="직접 표현 10칸" if not i else None)
        a.barh(i,inferred,left=direct,color=colors[1],height=.5,label="문맥 1칸" if not i else None)
        a.text(direct+inferred+.2,i,str(direct+inferred),va="center")
    a.set_yticks(range(6),names)
    a.set_xlim(0,11)
    a.set_title("사람 검수 10문항 중 11개 항목만 비교")
    for j,(k,label) in enumerate([("specific","구체적 단서 반영"),("generic","범용 답변"),("unsupported","근거 없는 감정 추가")]):
        bars=b.barh([i+(j-1)*.21 for i in range(4)],[r[k] for r in stats.values()],height=.19,color=colors[j],label=label)
        b.bar_label(bars,padding=4)
    b.set_yticks(range(4),["097","105","118","문맥 + Qwen"])
    b.set_xlim(0,22)
    b.set_title("공개 개발 20문장 · Codex 판독, 사람 평점 별도")
    for ax in [a,b]:
        ax.invert_yaxis()
        ax.legend(loc="upper center",bbox_to_anchor=(.5,-.08),ncol=2,frameon=False)
        ax.grid(axis="x",alpha=.15)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
    with (directory/"comparison.png").open("xb") as fp:
        fig.savefig(fp,dpi=145)
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("methods",choices=["ABC","D","report"])
    args=parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+",args.run):
        parser.error("새 실행 이름만 입력하세요.")
    dest=OUT/args.run
    dest.mkdir(exist_ok=True)
    if args.methods=="report":
        checks=read(Path(__file__).with_name("122_reply_review.json"))
        stats={m:summarize(read(dest/f"{m}.json"),checks[m]) for m in "ABCD"}
        write_new(dest/"metrics.json",stats)
        plot(dest,stats)
    else:
        for method in args.methods:
            write_new(dest/f"{method}.json",generate(method))
