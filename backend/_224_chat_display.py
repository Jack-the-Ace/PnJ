"""[수업 기반] 08/02 langgraph_conditional_edge.py 94~116행의 조건 분기.
[PnJ 적용] 기존 분석과 실제 조회 진입 → 화면 전용 단서. 원문·사진·캐릭터는 전송하지 않는다.
"""
import asyncio
import re
from contextvars import ContextVar

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse

from . import _117_daily_context as daily
from . import _118_daily_reply as wording
from ._193_turn import mood_change
from ._209_voice import good_news


def reply_kind(text, emotions, cues, answer):
    """117의 직접 표현과 015·176 양쪽에 남은 단서만 쓴다. 단어 검색이나 감정 추가 판정은 하지 않는다."""
    info = daily.describe(text)
    # 호전은 정도의 변화다. 지금 행복하다고 단정하거나 밝게 되묻지 않는다.
    if not answer or daily.QUOTE.search(text) or daily.PAST.search(text) or mood_change(text):
        return "listen"
    if any(info[k] for k in ("others", "past_emotions", "inferred", "user_uncertain", "conditional")):
        return "listen"
    direct = set(info["emotions"])
    # 활동 미희망은 마음을 추정할 수 있는 감정명이 아니다. 현재 상황을 117이 확인하고
    # 118에서 일정을 채우지 않아도 된다는 실제 안내를 했을 때만 조용히 받아준다.
    if (info["events"] == ["활동 미희망"] and not direct and not emotions
            and wording.EVENTS["활동 미희망"][0] in answer):
        return "support"
    confirmed = direct.intersection(cues)
    # 같은 소식이더라도 걱정·실망과 섞였거나 감정을 말하지 않았으면 놀람을 추측하지 않는다.
    if emotions == ["기쁨"] and "기쁨" in confirmed:
        news = good_news(text, info)
        if news:
            return news
    if len(direct) == 1 and len(emotions) == 1:
        # 같은 현재 감정을 두 분석기와 실제 공감 답변이 모두 확인한 경우에만 표시한다.
        if direct <= {"설렘", "스트레스"} and re.search(
                r"(?:전혀|별로|아니|아냐|없[어는고]|(?:받|느끼|느껴|쌓이|되|돼|나|들)지\s*않|안\s*(?:받|느|쌓|되|돼|나|들)|않아|않네)", text):
            return "listen"
        if emotions == ["설렘"] and direct == {"설렘"} and wording.MOODS["설렘"][2] in answer:
            return "bright"
        if emotions == ["스트레스"] and direct == {"스트레스"} and wording.MOODS["스트레스"][2] in answer:
            return "support"
        if (emotions == ["피로"] and "피로" in confirmed or
                emotions == ["슬픔"] and confirmed.intersection({"우울함", "울적함"})):
            return "support"
        if emotions == ["슬픔"] and direct == {"슬픔"} and wording.MOODS["슬픔"][2] in answer:
            return "support"
        if emotions == ["기쁨"] and "기쁨" in confirmed and not info["events"]:
            return "ask"
    if info["role"] == "request" and info["wishes"] and not emotions:
        return "ask"
    return "listen"


# [추가 개념] ContextVar는 같은 요청에서 실행되는 그래프에만 신호를 전달한다.
# 회원·캐릭터·표정은 그래프 상태와 추천 입력에 넣지 않는다. 일반 API 호출은 None이다.
_lookup = ContextVar("pnj_lookup", default=None)


def lookup_started(state):
    """073에서 날짜별 장소 조회로 실제 분기했을 때만 호출한다. 유지·설명은 여기로 오지 않는다."""
    event = _lookup.get()
    if event is None or event.done():
        return
    turn = state["turn"]
    current = turn.question or (turn.refinements[-1] if turn.refinements else turn.text)
    info = daily.describe(current)
    # 여행자가 피곤해도 직접 활동적인 시간을 원한 경우에는 실제 검색에 들어가면 생각 표정을 쓴다.
    # 피로만 표현했을 때나 울적함·불안 등이 함께 있을 때는 기존 경청 원칙을 따른다.
    remaining = set(turn.mood.emotions + state.get("mind", {}).get("emotions", [])) - {"기쁨", "설렘"}
    active = turn.mood.purpose.pace == "active" and turn.mood.purpose.tired
    if active:
        remaining.discard("피로")
    if (remaining or info["role"] in {"situation", "uncertain"} or info["others"] or info["past_emotions"]
            or (info["role"] == "feeling" and not active)):
        return
    event.set_result(True)


async def with_lookup_notice(proposal):
    """같은 POST에서 조회 시작만 먼저 알린다. 결과/예외가 먼저 도착하면 기존 HTTP 처리를 유지한다."""
    event = asyncio.get_running_loop().create_future()
    token = _lookup.set(event)
    try:
        task = asyncio.create_task(proposal)
    finally:
        _lookup.reset(token)
    try:
        await asyncio.wait((event, task), return_when=asyncio.FIRST_COMPLETED)
    except asyncio.CancelledError:
        task.cancel()
        raise
    if task.done():
        return task.result()

    async def body():
        # [추가 개념] 앞 공백은 JSON에 영향을 주지 않는다. 브라우저는 헤더를 먼저 받고
        # 같은 응답의 원래 JSON을 기다린다. 헤더 이후의 세션 만료도 006이 같은 오류로 처리한다.
        try:
            yield b" "
            result = await task
            yield JSONResponse(jsonable_encoder(result)).body
        except HTTPException as error:
            yield JSONResponse({"stream_error": error.status_code, "detail": error.detail}).body
        except Exception:
            yield JSONResponse({"stream_error": 500, "detail": "추천을 마치지 못했어요. 다시 시도해 주세요."}).body
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(body(), media_type="application/json", headers={"X-PnJ-Stage": "lookup"})
