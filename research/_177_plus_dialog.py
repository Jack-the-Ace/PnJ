"""174 합성 발화 → A 종전 125, B 표현만, C 문맥 포함을 같은 자료에서 비교한다.
[수업 기반] 06/03 셀 14의 개발·평가 구분, 01/01_basic.py 56~105행의 집합·반복·함수.
[PnJ 적용] 회원·검수 자료·DB·모델을 열지 않는다. 발화별 의미는 출력 전문을 읽고 별도로 판독한다.
"""
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

from backend import _125_display_guard as guard
from backend import _176_talk as talk

BASE = Path(__file__).resolve().parents[1]
TARGET = BASE / ".verification/phase11-plus"
CASES = BASE / "tests/174_plus_dialog_cases.json"
LEXICON = BASE / "backend/175_daily_words.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(line):
    return re.sub(r"[\W_]+", "", line.lower())


def statements(value):
    """각 판본에서 발화만 읽고 설명·판독표·코드 목록은 비교 대상에서 뺀다."""
    if isinstance(value, list):
        for row in value:
            yield from statements(row)
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"text","utterance","current","example","prompt"} and isinstance(item, str):
                yield item
            elif isinstance(item, (dict, list)):
                yield from statements(item)


def overlap(rows):
    """[추가 개념] SequenceMatcher는 두 문자열의 연속 일치 구간으로 표기 유사도를 계산한다.
    의미·정답 점수가 아니다. 0.8 이상은 수동 재확인 대상으로만 남겨 회귀 예문 재사용을 점검한다.
    """
    known = set()
    sources = {}
    for folder, codes in {"tests":"018 168", "research":"022 023 124 127 146 157",
                          "data/pnj":"028 029 095 096 103", "backend":"175"}.items():
        for code in codes.split():
            for path in sorted((BASE / folder).glob(code + "_*.json")):
                if re.search("note|zz",path.name,re.I):
                    continue
                texts = set(filter(None,map(normalize,statements(read(path)))))
                known.update(texts)
                sources[path.name] = len(texts)
    dev = {normalize(row["text"]) for row in rows if row["split"]=="dev"}
    held = {normalize(row["text"]) for row in rows if row["split"]=="hold"}
    result = []
    for row in rows:
        target = normalize(row["text"])
        choices = known | (dev if row["split"]!="dev" else set())
        if row["split"]=="check":
            choices = choices | held
        for other in sorted(choices):
            if min(len(target),len(other)) * 3 < 2 * max(len(target),len(other)):
                continue
            ratio = SequenceMatcher(None, target, other).ratio()
            if ratio >= .8:
                result.append([row["family"], other, round(ratio,3)])
    return {"sources":sources, "unique":len(known), "check":result}


def measure(row, mode):
    """응답과 경과 시간(ms)을 얻는다. 초기 1회 뒤 5회 측정하며 첫 단계의 단서 생성 시간은 별도다."""
    text = row["text"]
    prior = row["prior"]
    if prior and mode != "C":
        # 이전 두 방식에는 이어 주는 공감 기능이 없다. 일반 안내 문구에 임의 점수를 매기지 않는다.
        return None
    if prior:
        cues = talk.mood_cues(prior[0])

    def reply():
        if prior:
            return talk.continue_reply(cues,text,prior[1:])
        return talk.compare_reply(text,mode)

    first = reply()
    times = []
    for _ in range(5):
        start = perf_counter()
        value = reply()
        times.append(round((perf_counter()-start)*1000,5))
        if value != first:
            raise ValueError("결과가 달라졌습니다. 동일 조건 비교를 중지합니다.")
    return {"reply":first, "ms":times,
            "found":talk.signals(text,mode=="C")[0] if mode!="A" else None}


def summary(rows,mode):
    lines = [r[mode]["reply"] for r in rows]
    counts = Counter(lines)
    times = sorted(ms for row in rows for ms in row[mode]["ms"])
    expected = [r for r in rows if r["cue"] and r["cue"] != "-"]
    negatives = [r for r in rows if r["cue"] == "-"]
    # 가장 가까운 상위 순위의 시간을 쓴다. 재추천·LLM·네트워크와 무관한 순수 문자열 처리 시간이다.
    return {"n":len(lines), "most":counts.most_common(1),
            "repeated":len(lines)-len(counts), "blank":counts[""],
            "ms":[round(median(times),3),times[(95*len(times)-1)//100],times[-1]],
            "found":None if mode=="A" else [sum(r["cue"] in r[mode]["found"] for r in expected),len(expected)],
            "controls":None if mode=="A" else [sum(not r[mode]["found"] for r in negatives),len(negatives)]}


def final_check():
    """1차 자료가 회귀용이 된 뒤 추가 점검할 12가족. 답변을 읽기 전에 문장과 핵심을 함께 고정한다."""
    scenes = [
        ("night","야간 근무하고 왔더니 온몸이 천근만근이네요","피로, 활동을 단정하지 않기",[]),
        ("trace","동료가 번아웃이 왔다는데 난 의외로 잘 지내","동료 소진을 나에게 붙이지 않기",[]),
        ("win","드디어 문학상 수상했어요","수상 축하",[]),
        ("wish","한옥에서 북캉스 해 보고 싶네요","책을 보며 쉬기",[]),
        ("worry","막차를 놓칠까 봐 초조해요","초조함",[]),
        ("gentle","엄마랑 홍대에서 빵지순례 할래요","빵집 찾아다니기",[]),
        ("conditional","사람이 많으면 금세 진이 빠져요","사람이 많은 상황의 피로 경향",[]),
        ("other","이모는 술 마시자는데 저는 이제 안 마시려고요","본인 음주 거절",[]),
        ("snack","넷플릭스 말고 책 읽는 호캉스가 좋아","넷플릭스 희망 금지, 객실 독서",[]),
        ("together","함께 연극을 보러 가고 싶어요","공연 관람 희망",[]),
        ("stress","산책하고 싶어요","피곤함과 산책 연결",["집안일 하느라 너무 피곤해요"]),
        ("eng","I am worried about tomorrow's interview.","현재 걱정과 내일 일의 구분",[]),
    ]
    return [{"split":"check", "family":"check-"+family,"text":text,"meaning":meaning,"prior":prior,"cue":None}
            for family,text,meaning,prior in scenes]


def main():
    cases = read(CASES)
    rows = cases["rows"]
    rows.extend(final_check())
    if len(rows)!=len({r["family"] for r in rows}) or len(rows)!=len({normalize(r["text"]) for r in rows}):
        raise ValueError("같은 문장 또는 가족이 여러 번 등장합니다.")
    cases["overlap"] = overlap(rows)
    cases["inputs"] = {p.name: sha256(p.read_bytes()).hexdigest() for p in
                       (CASES,LEXICON,Path(guard.__file__),Path(talk.__file__),Path(__file__))}
    previous = TARGET / "dialog-before.json"
    if previous.exists():
        before = read(previous)
        if before["inputs"][CASES.name] != cases["inputs"][CASES.name]:
            raise ValueError("174의 사전 고정본을 확인해 주세요.")
        old = {r["family"]:r["reply"] for r in before["rows"]}
    for row in rows:
        for mode in "ABC":
            row[mode] = measure(row,mode)
        if row["split"]!="check" and previous.exists() and row["A"] and old[row["family"]] != row["A"]["reply"]:
            raise ValueError("기존 답변 재현 불일치 " + row["family"])
    cases["baseline_verified"] = previous.exists()
    cases["summary"] = {}
    for split in ("dev","hold","check"):
        for stage in ("first","later"):
            group = [r for r in rows if r["split"]==split and bool(r["prior"])==(stage=="later")]
            cases["summary"][split+"_"+stage] = {mode:summary(group,mode) for mode in ("ABC" if stage=="first" else "C")}
    TARGET.mkdir(parents=True, exist_ok=True)
    # 실행별 파일을 분리하므로 기존 기준선과 보고 당시 원문이 서로 덮이지 않는다.
    number = 1
    while (TARGET / f"dialog-run-{number}.json").exists():
        number += 1
    output = TARGET / f"dialog-run-{number}.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(cases,stream,ensure_ascii=False,indent=2)
    print(output.name)


if __name__ == "__main__":
    main()
