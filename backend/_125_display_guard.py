"""11-M 표시 전 점검. 08/02 조건부 엣지 94~103행의 분기로 공감 문구만 선택한다."""
# [PnJ 적용] 연구용 117·118은 당시 결과 재현을 위해 보존한다. 단정이 위험한 표현만
# 사용자에게 확인하고 나머지는 기존 문맥 응답을 쓴다. 추천 조건·DB를 읽거나 수정하지 않는다.
import re

from ._016_baseline import mentions, normalize
from ._117_daily_context import ACTIVITY, describe
from ._118_daily_reply import EVENTS, GOALS, MOODS, respond


OBSTACLE = re.compile(r"공사\s*(?:중|때문|판|하|로|라)|통제|통행\s*금지|출입\s*금지|폐쇄|막혀|막혔|휴관|휴무")
POSITIVE = re.compile(r"좋|최고|딱이|완벽|훌륭|끝내주|멋진|멋지|환상적|한산")
OFFER = re.compile(r"\b(?:happy|glad|pleased)\s+to\s+(?:help|assist|support|lend a hand|pitch in|volunteer)\b")
DECLINE = re.compile(r"\b(?:not|don't|won't|can't|cannot|rather not|no)\b.{0,42}\b(?:plan|planning|organize|organise|run|lead|charge|responsible)\b")
NEGATED_BURDEN = re.compile(r"부담(?:스럽|되|이\s*되)(?:지|진|지는)\s*않|부담(?:감)?(?:이|은)?\s*없")
CROWD_REQUEST = re.compile(r"(?:사람(?:이|들이)?\s*많은|붐비는|북적이는)\s*(?:곳|데|장소|거리)(?:이|을|가|를|에|으로)?\s*(?:가고\s*싶|원해|선호해|좋아요|좋겠)")


def local_replacement(clean, data):
    """'X 대신 Y' 한 쌍의 순서가 확인되면 이번 선택을 말한다. 평소에도 X를 싫어한다고 넓히지 않는다."""
    if (len(data["avoided"]) == len(data["wishes"]) == 1 and "대신" in clean
            and not (data["others"] or data["changes"] or data["required"])):
        first, _, second = clean.partition("대신")
        old, new = data["avoided"][0], data["wishes"][0]
        if (old != new and [v for _, _, v in mentions(first, ACTIVITY)] == [old]
                and [v for _, _, v in mentions(second, ACTIVITY)] == [new]
                and not re.search(r"싫|피하|못|금지|제외|않", first)):
            return {**data, "avoided": [], "changes": [
                {"operation":"replace", "from_value":old, "to_value":new}]}
    return data


def supported(data):
    """118의 문구 표에 없거나 질문이 요구하는 대상이 없을 때는 빈 목록의 첫 값을 꺼내지 않는다."""
    if (any(m not in MOODS for m in data["emotions"] + data["wanted_moods"])
            or any(w not in GOALS for w in data["wishes"])
            or any(event not in EVENTS for event in data["events"])):
        return False
    if "다른 희망" in data["events"] and not (data["others"] and data["others"][-1]["wishes"]):
        return False
    if not data["wishes"] and any(k in data["events"] for k in ("혼자 관람", "상대 반응")):
        return False
    return True


def companion_reply(text):
    """말뜻을 하나로 단정하기 어려운 경우 질문 한 번으로 남긴다. 확인 전에는 새 사실로 만들지 않는다."""
    clean = normalize(text)
    data = describe(text)
    if data["language"] == "ko":
        if OBSTACLE.search(clean) and POSITIVE.search(clean):
            # 장애와 긍정 평가가 공존해도 실제 반어인지, 다른 장소의 장점인지는 확정할 수 없다.
            reason = "공사" if "공사" in clean else "이용에 불편한 점"
            return f"{reason} 이야기를 해 주셨네요. 그곳을 그대로 고려할까요, 다른 곳도 찾아볼까요?"
        # '비용이 부담스럽지 않으면'은 현재 감정의 근거가 아니다. 조건으로 되묻고 숫자를 가정하지 않는다.
        if "부담감" in data["emotions"] and NEGATED_BURDEN.search(clean):
            if re.search(r"비용|예산|요금|가격|경비", clean):
                return "비용은 어느 정도까지 편하게 생각하세요? 아직 정하지 않으셔도 괜찮아요."
            return "어떤 조건이면 편하게 즐기실 수 있을까요?"
        # 지나온 장소의 묘사만으로 붐비는 곳을 좋아한다고 단정하지 않는다.
        if "혼잡" in data["preferences"] and not CROWD_REQUEST.search(clean):
            if not (data["emotions"] or data["wishes"] or data["avoided"] or data["required"]):
                return "사람이 많은 곳은 이번에 피하는 편이 좋을까요?"
            data["preferences"].remove("혼잡")
        data = local_replacement(clean, data)
        question = "제가 뜻을 정확히 짚지 못했어요. 어떤 부분을 먼저 살펴보면 좋을까요?"
    else:
        if OFFER.search(clean):
            if DECLINE.search(clean):
                return "Would you like to help with preparations while leaving the planning to someone else?"
            return "What kind of help did you have in mind?"
        question = "I'm not sure I understood. What would you like me to focus on?"
    return respond(data) if supported(data) else question
