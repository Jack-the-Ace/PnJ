"""11-T. 공개 합성 32가족 응답을 문항별로 섞고 응답·기준 지문을 고정한다. 사람 검수지가 아니다.
03/02 시각화 셀 23의 문항별 묶기와 PnJ 108의 응답 배정 분리를 참고한다.
"""
import random
from ._132_empathy_generate import OUT, NEW, read, write_new, fingerprint, file_sha, FROZEN

METHODS=("A","B","C","D","E","B0","D0")
KEYS=("coverage","unsupported","misplaced_uncertainty","generic","natural","opposite","repeat","polite","follow")
# [추가 개념] 방식 이름이나 지연을 보지 않고 판독하도록 순서만 바꾼다.
# 같은 답안이 여러 모델에서 나왔다면 한 번만 읽고 같은 판정을 준다. 질문·정답은 학습 경로로 보내지 않는다.


def prepare():
    if file_sha(NEW)!=FROZEN:
        raise ValueError("127 사전 기준 불일치")
    files={k:read(OUT/f"{k}.json") for k in METHODS}
    answers={}
    for method,record in files.items():
        if method!="A" and record["protocol"]!=file_sha(OUT/"protocol.json"):
            raise ValueError("응답 판본 불일치")
        answers[method]={x["id"]:x["reply"] for x in record["rows"]}
    assignment, views={},[]
    for item in read(NEW)["rows"]:
        key=item["id"]
        group=METHODS if item["history"] else METHODS[:5]
        replies=list(dict.fromkeys(answers[m][key] for m in group))
        random.SystemRandom().shuffle(replies)
        assignment[key]={m:replies.index(answers[m][key]) for m in group}
        views.append(dict(**item,replies=replies))
    # 재현에는 비공개 배정표와 입력 지문을 함께 쓴다. 다시 섞은 다른 판에 기존 점수를 붙이지 않는다.
    write_new(OUT/"views.json",dict(rubric=read(NEW)["criteria"],keys=KEYS,rows=views))
    write_new(OUT/"mapping.json",dict(assignment=assignment,sha=file_sha(OUT/"views.json"),
                                      inputs={k:fingerprint(v) for k,v in files.items()}))


if __name__=="__main__":
    prepare()
