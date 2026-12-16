"""외부 자료 번호 → 로컬 경로, 대용량 JSON 배열 → 원소별 반복자. 연구 실행에만 사용.
[수업 기반] 01_basic.py 56~90 딕셔너리, 02_langchain.py 4~6 환경변수.
"""
import json
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
OUT = PROJECT / "data/processed/phase11-final-plus1"
FOLDERS = {
    114: "AI_Hub_한국어 SNS 데이터",
    71614: "AI_Hub_문화 게임 용어 말뭉치",
    71678: "AI_Hub_일상대화 한국어 멀티세션",
}


def external_root():
    """셸 우선. 수업과 달리 다른 설정을 프로세스 전체에 주입하지 않는다."""
    value = os.getenv("PNJ_DATASETS_ROOT")
    if not value and (PROJECT / ".env").is_file():
        from dotenv import dotenv_values
        value = dotenv_values(PROJECT / ".env", interpolate=False).get("PNJ_DATASETS_ROOT")
    return Path(value).expanduser() if value else Path.home() / "Desktop/PnJ_DataSets"


def dataset(sn):
    return external_root() / FOLDERS[int(sn)]


def batch_output(*names):
    """같은 검사를 다시 돌리면 이전 수치를 보존하고 새 실행 폴더를 만든다."""
    from datetime import datetime
    folder = OUT
    if any((OUT/name).exists() for name in names):
        folder = OUT / datetime.now().strftime("audit-%Y%m%d-%H%M%S-%f")
    folder.mkdir(exist_ok=folder == OUT, parents=True)
    print("집계 위치", folder.name, flush=True)
    return folder


def _invalid_constant(_):
    raise ValueError("JSON 숫자 형식 오류")


def records(path, chunk=1024 * 1024):
    """71614 최상위 배열 전용. 정상 종료까지 소비해야 끝 괄호와 꼬리도 검증된다."""
    # [추가 개념] 수업의 전체 목록 대신 현재 버퍼에서 객체 하나의 끝 위치를 얻는다.
    # 읽다 만 객체만 다음 청크에 붙인다. 파일 손상 시 무제한으로 읽지 않도록
    # 객체 한 개가 16 Mi자 이상이면 중단한다. 원문은 오류 메시지로 내보내지 않는다.
    decoder = json.JSONDecoder(parse_constant=_invalid_constant)
    if not 0 < chunk <= 16 * 1024**2:
        raise ValueError("청크 크기 오류")
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        buf, pos, state = "", 0, "start"
        while True:
            while pos < len(buf) and buf[pos] in " \t\n\r":
                pos += 1
            if pos == len(buf):
                buf, pos = stream.read(chunk), 0
                if not buf:
                    if state == "end":
                        return
                    raise ValueError("JSON 배열 중단")
                continue
            c = buf[pos]
            if state == "start" and c == "[":
                state = "first"
            elif state in ("first", "comma") and c == "]":
                state = "end"
            elif state == "comma" and c == ",":
                state = "next"
            elif state in ("first", "next") and c == "{":
                try:
                    start = pos
                    row, pos = decoder.raw_decode(buf, pos)
                    if pos - start > 16 * 1024**2:
                        raise ValueError("객체 크기 초과")
                except json.JSONDecodeError:
                    part = stream.read(chunk)
                    if not part or len(buf) - pos >= 16 * 1024**2:
                        raise ValueError("객체 손상 또는 크기 초과") from None
                    buf, pos = buf[pos:] + part, 0
                    continue
                yield row
                state = "comma"
                continue
            else:
                raise ValueError("배열 구분자 또는 구조 오류")
            pos += 1
