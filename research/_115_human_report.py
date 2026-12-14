"""114의 검증된 집계 → 사람 검수 비교 그림, 문항별 응답·원본 주석 대조 HTML과 JSON.
03/02 데이터분석 및 시각화.ipynb 셀 24·25처럼 matplotlib으로 점과 격자를 그린다.
고정 답안과 배정표를 수정하지 않고 새 로컬 폴더에만 보고서를 게시한다.
"""
import argparse
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties

from ._114_human_results import (CROSSWALK, FIELDS, METHODS, PRIVATE, SCALES, STUDY,
                                 file_sha, inspect_study, read)

INK, OLD, NEW = "#172d33", "#536a85", "#006952"


def chart(result, target):
    """평균과 문항별 합을 함께 보여 주어 소수 문항의 개선이 전체로 보이는 일을 줄인다."""
    font = Path("C:/Windows/Fonts/malgun.ttf")
    if not font.exists():
        raise FileNotFoundError("한글 그래프용 맑은 고딕 글꼴이 필요합니다.")
    plt.rcParams.update({"font.family": FontProperties(fname=font).get_name(), "axes.unicode_minus": False,
                         "text.color": INK, "xtick.color": INK, "ytick.color": INK, "font.size": 11})
    fig = plt.figure(figsize=(13, 7.5), facecolor="#f8faf9")
    fig.text(.055,.915,"PnJ   /   공감 응답 블라인드 비교",fontsize=21,weight="bold")
    fig.text(.055,.854,"검수자 1명    ·    한국어 8상황과 영어 4상황    ·    1점 매우 낮음 ~ 5점 매우 높음",fontsize=12)
    summary=result["summary"]
    left=fig.add_axes([.205,.177,.30,.555])
    right=fig.add_axes([.636,.177,.312,.555])
    left.set_title("항목별 평균   /   5점",loc="left",pad=16,weight="bold")
    right.set_title("상황별 7항목 합계   /   35점",loc="left",pad=16,weight="bold")
    for ax in (left,right):
        ax.set_facecolor("none")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,pad=9)
        ax.set_axisbelow(True)
    left.set_xlim(1,5)
    left.set_xticks(range(1,6))
    left.set_ylim(6.55,-.55)
    left.set_yticks(range(7), SCALES)
    left.grid(axis="x",color="#dce4e1")
    right.set_ylim(0,35)
    right.set_yticks(range(0,36,5))
    right.grid(axis="y",color="#dce4e1")
    cases=[row["id"] for row in result["rows"] if row["side"]=="A"]
    right.set_xticks(range(len(cases)),cases,fontsize=9)
    right.axvline(7.5,linestyle="--",lw=1,color="#b2bdbc")
    totals = {k: [row["total"] for row in result["rows"] if row["method"] == k] for k in METHODS}
    for i,(method,color) in enumerate([("prior",OLD),("context",NEW)]):
        values=[summary[method]["means"][dim] for dim in SCALES]
        y=[n+(-.178 if i==0 else .178) for n in range(7)]
        left.scatter(values,y,color=color,s=38,marker="o" if i==0 else "D",label=METHODS[method])
        for mean,pos in zip(values,y):
            left.text(mean+.11,pos,f"{mean:.2f}",color=color,va="center",fontsize=10,weight="bold")
        scores = totals[method]
        bars=right.bar([j+(-.19 if i==0 else .19) for j in range(len(scores))],scores,.355,color=color)
        # 같은 높이의 두 막대 위에 10과 10이 붙어서 보이면 두 방식 공통값을 가운데 한 번만 쓴다.
        right.bar_label(bars, labels=[str(v) if a != b else "" for v,a,b in
                        zip(scores,totals["prior"],totals["context"])],padding=3,fontsize=8,color=color)
    for j,(a,b) in enumerate(zip(totals["prior"],totals["context"])):
        if a == b:
            right.text(j,a+.5,str(a),ha="center",va="bottom",fontsize=9)
    fig.legend(loc="upper right",bbox_to_anchor=(.96,.95),frameon=False,ncol=2)
    ties=len(result["ties"])
    fig.text(.055,.056,f"다음에도 받고 싶은 답변     097 기존 규칙  {len(summary['prior']['preferred'])}건     •     "
             f"105 문맥 규칙  {len(summary['context']['preferred'])}건     •     동률  {ties}건",weight="bold",fontsize=12)
    fig.text(.948,.056,"R1–R8 한국어     R9–R12 영어",ha="right",fontsize=10,color=OLD)
    fig.savefig(target,dpi=170)
    plt.close(fig)


def shown(value):
    return escape(str(value),quote=True)


def label(value):
    if isinstance(value,dict):
        return f"{value['from_value']} 철회"
    return value


def response_box(row):
    values="".join(f"<li><span>{name}</span><b>{row['scores'][name]}</b></li>" for name in SCALES)
    return (f"<section><h3>{row['side']} · {METHODS[row['method']]} <strong>{row['total']}/35</strong></h3>"
            f"<blockquote>{shown(row['answer'])}</blockquote><ul>{values}</ul></section>")


def overview(result):
    """좁은 화면에서도 그림을 확대하지 않고 숫자와 동일 답변의 재사용 위치를 읽게 한다."""
    summary = result["summary"]
    for key, title in METHODS.items():
        stat = summary[key]
        means = "".join(f"<li><span>{name}</span><b>{stat['means'][name]:.2f}</b></li>" for name in SCALES)
        duplicates = []
        for reply, ids in stat["repeats"]["full_text"].items():
            if len(ids) > 1:
                links = " ".join(f'<a href="#{i}">{i}</a>' for i in ids)
                duplicates.append(f'<blockquote>{shown(reply)}</blockquote><nav>{links}</nav>')
        yield (f"<div class='overview'><h2>{title}</h2><p>평균 {stat['overall']:.2f} / 5 · "
               f"선호 {len(stat['preferred'])}건 · 동률 {len(result['ties'])}건</p><ul>{means}</ul>"
               f"<h3>여러 상황에서 같았던 답변</h3>{''.join(duplicates)}</div>")


def empathy_detail(result, form):
    for scene in form["empathy"]:
        ident=scene["id"]
        items=[r for r in result["rows"] if r["id"]==ident]
        chosen=next((METHODS[r["method"]] for r in items if r["selected"]),"동률")
        yield (f'<article id="{ident}"><h2>{ident} · {chosen}</h2><p>{shown(scene["text"])}</p>'
               f'<div class="pair">{"".join(response_box(row) for row in items)}</div></article>')


def intent_detail(proposals, form):
    """원문과 대응안을 나란히 표시한다. 파일의 자유 입력은 HTML로 해석되지 않게 이스케이프한다."""
    originals=read(PRIVATE/"sealed-intent.json")["answers"]
    for prompt in form["intent"]:
        key=prompt["id"]
        yield f'<article id="{key}"><h2>{key}</h2><p>{shown(prompt["text"])}</p>'
        if prompt["previous"]:
            prev=" · ".join(("희망 " if k=="desired" else "회피 ")+", ".join(v) for k,v in prompt["previous"].items())
            yield f"<p>이전 요청 · {shown(prev)}</p>"
        for e in proposals["entries"]:
            if e["id"]!=key:
                continue
            raw=originals[key]["mentions"][e["mention"]-1]
            yield f'<h3>{shown(raw["주체"])} · {shown(raw["시점"])}</h3><div class="pair"><section><b>사람이 적은 답변</b><dl>'
            for field in FIELDS:
                if raw[field].strip():
                    yield f"<dt>{field}</dt><dd>{shown(raw[field])}</dd>"
            yield '</dl></section><section><b>대응 제안 · 사람 확인 전</b>'
            yield f'<p>감정 표기의 근거 · {shown(e["emotion_basis"])}</p>'
            for field,values in e["partial"].items():
                yield f'<p>{field} → {shown(", ".join(label(v) for v in values))}</p>'
            yield f'<p>{shown(e["note"])}</p></section></div>'
        yield "</article>"


def page(result, proposals, form):
    """네트워크·스크립트 없이 읽을 수 있는 로컬 대조표를 만든다."""
    top = """<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PnJ · 사람 검수 대조표</title>
<style>
body{margin:auto;max-width:1060px;padding:20px;background:#f6f8f6;color:#18382f;font:16px/1.65 system-ui,sans-serif}
article{padding:20px 0;border-top:2px solid #d6e0dc;break-inside:avoid}nav{display:flex;gap:8px;flex-wrap:wrap;margin:1em 0}
a{color:#075f4a;padding:4px 8px;border:1px solid #bbcfc6;border-radius:6px;text-decoration:none}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:16px}
section{background:#fff;border:1px solid #dae4de;padding:16px;border-radius:12px}
h2,h3{margin:.4em 0}strong{float:right}blockquote{margin:12px 0;background:#eff5f1;padding:14px;min-height:3.2em}
dt{color:#58746c;font-size:.88rem}dd{margin:0 0 8px;white-space:pre-wrap;overflow-wrap:anywhere}
ul{padding:0;margin:0}li{display:flex;justify-content:space-between;border-bottom:1px solid #eee}
img{width:100%;height:auto}p{overflow-wrap:anywhere}footer{padding:24px 0}
</style><body id="top"><h1>사람 검수 대조표</h1>
<p>검수자 1명 · 확인한 평점 168개 · 로컬 전용</p>
<p>문항 제목에는 다음에도 받고 싶다고 직접 선택한 방식을 표시했어요. 동률은 원래 선택 그대로예요.</p>
<img alt="두 방식의 7개 평가 항목과 12개 상황 비교" src="comparison.png">"""
    links=lambda rows: "<nav>"+"".join(f'<a href="#{r["id"]}">{r["id"]}</a>' for r in rows)+"</nav>"
    return "\n".join([top,'<p>두 막대 높이가 같으면 공통 합계를 한 번만 표시했어요. '
        '점수와 선호는 따로 집계했어요.</p><div class="pair">',*overview(result),'</div>',
        '<h2>상황별 점수와 선택</h2>',links(form["empathy"]),'<a href="#intent">의도 검수로 이동</a>',
        *empathy_detail(result,form),'<h1 id="intent">의도 원본과 대응 제안</h1>',
        "<p>비어 있는 원본 항목은 화면에서 생략했어요. 오른쪽은 Codex의 부분 대응 제안입니다. 검수자의 추가 결정이나 모델 점수는 포함하지 않았어요.</p>",
        links(form["intent"]),*intent_detail(proposals,form),'<footer><a href="#top">처음으로</a></footer></body></html>'])


def publish(dest):
    """실패한 출력이 봉인 자료를 덮지 않도록 임시 폴더에서 완성한 뒤 한 번에 옮긴다."""
    if dest.resolve().parent!=STUDY.resolve() or dest.exists():
        raise ValueError("human-v1 아래 새 결과 폴더 이름을 지정해 주세요.")
    result, proposals, form = inspect_study()
    result["crosswalk_sha256"]=file_sha(CROSSWALK)
    with TemporaryDirectory(dir=STUDY) as temp:
        staged=Path(temp)/"results"
        staged.mkdir()
        for name,values in [("empathy",result),("intent-proposal",proposals)]:
            (staged/f"{name}.json").write_text(json.dumps(values,ensure_ascii=False,indent=2),"utf8")
        chart(result,staged/"comparison.png")
        (staged/"report.html").write_text(page(result,proposals,form),"utf8")
        staged.rename(dest)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",help="human-v1 아래에 만들 새 폴더명")
    publish(STUDY/cli.parse_args().directory)
