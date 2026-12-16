"""현재 마음 요청·응답 계약. 입력은 텍스트와 선택한 이전 상태, 출력은 정규화한 현재 상태다.

수업 참고: 08 LangGraph AI Agent/02 langgraph_conditional_edge.py 21~48행의 역할별 상태 필드.
추가 개념은 버전이 있는 Pydantic 계약과 명시적 병합이다.
서버 DB·회원 프로필을 읽거나 쓰지 않는다.
"""

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from . import _016_baseline as baseline
from ._144_request_scope import personal_words
from ._193_turn import mood_scope


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


def unique_labels(values):
    """재사용 상태에서 한 값이 두 번 오면 철회 대상이 남을 수 있으므로 입력을 거절한다."""
    if len(values) != len(set(values)):
        raise ValueError("같은 항목은 한 번만 전달해 주세요.")
    return values


Labels = Annotated[list[Annotated[str, Field(max_length=40)]],
                   Field(max_length=32), AfterValidator(unique_labels)]


def valid_time(value):
    if value in {"당일 여행", "다일 여행"}:
        return True
    if value in baseline.CONTEXT["time"]:
        return True
    match = re.fullmatch(r"(?:(오전|오후) )?(\d{1,2})시(?: (\d{1,2})분)?", value)
    if not match:
        return False
    period, hour, minute = match.groups()
    return int(hour) <= (12 if period else 23) and int(minute or 0) < 60


def valid_budget(value):
    return bool(re.fullmatch(r"\d{1,9}원(?: (?:이하|미만|이상|초과|정도))?", value))


class TravelContext(Contract):
    time: Labels = Field(default_factory=list)
    place: Labels = Field(default_factory=list)
    budget: Labels = Field(default_factory=list)
    transport: Labels = Field(default_factory=list)

    @model_validator(mode="after")
    def known_context(self):
        """이전 결과를 클라이언트가 보내도 주소·연락처 등 자유 텍스트는 받지 않는다."""
        if (not all(valid_time(v) for v in self.time)
                or not all(valid_budget(v) for v in self.budget)
                or not set(self.place) <= baseline.CONTEXT["place"].keys()
                or not set(self.transport) <= baseline.CONTEXT["transport"].keys()):
            raise ValueError("지원하는 여행 상황 값만 재사용할 수 있어요.")
        return self


class MindState(Contract):
    emotions: Labels = Field(default_factory=list)
    desired: Labels = Field(default_factory=list)
    avoided: Labels = Field(default_factory=list)
    required: Labels = Field(default_factory=list)
    preferences: Labels = Field(default_factory=list)
    context: TravelContext = Field(default_factory=TravelContext)

    @model_validator(mode="after")
    def known_labels(self):
        terms = baseline.ACTIVITIES.keys() | baseline.CONDITIONS.keys()
        if not set(self.emotions) <= baseline.EMOTIONS.keys() or not set(self.desired) <= terms:
            raise ValueError("지원하는 감정과 활동만 재사용할 수 있어요.")
        for value in self.avoided + self.required + self.preferences:
            if (value not in terms and not valid_budget(value) and not valid_time(value)
                    and value not in baseline.CONTEXT["place"] and value not in baseline.CONTEXT["transport"]):
                raise ValueError("지원하는 조건 값만 재사용할 수 있어요.")
        return self


class MindRequest(Contract):
    text: str = Field(max_length=1000)
    previous: MindState | None = None


class Change(Contract):
    operation: Literal["add", "withdraw", "replace"]
    from_value: str | None
    to_value: str | None


class Measures(Contract):
    # 후속 모델이 값을 낼 때 측정 근거와 척도를 명시한다. 측정하지 않은 값은 null이다.
    emotion_scores: dict[str, float] | None = None
    confidence: float | None = None
    intensity: dict[str, float] | None = None
    similarity: float | None = None
    recommendation_score: float | None = None


class MindResult(Contract):
    schema_version: str = "pnj-mind-v1"
    method: str = "rules-v1"
    status: Literal["analyzed", "uncertain", "skipped", "reused"]
    state: MindState
    changes: list[Change]
    unknowns: list[str]
    metrics: Measures = Field(default_factory=Measures)


def missing_fields(state):
    fields = [("감정", state.emotions), ("원하는 활동", state.desired),
              ("시간", state.context.time), ("장소", state.context.place),
              ("예산", state.context.budget), ("이동수단", state.context.transport)]
    return [name for name, values in fields if not values]


def remove_value(collections, value):
    for values in collections:
        if value in values:
            values.remove(value)


def analyze(text: str, previous: MindState | None = None) -> MindResult:
    """이전 구조값은 사용자가 명시적으로 보낼 때만 복사해 사용한다. 원문을 반환하거나 보관하지 않는다."""
    # 원래 길이·타입을 먼저 검증하고, 016에는 본인의 활동과 공통 조건만 보낸다.
    if isinstance(previous, dict):
        previous = MindState.model_validate(previous)
    # 073과 같은 감정 범위를 사용한다. ‘걱정했는데 이제 …’에서 끝난 걱정이
    # 마음 분석 화면에서만 현재 불안으로 남지 않도록 본인 절을 구분한 뒤 적용한다.
    return interpret(text, previous, lambda words: baseline.extract(mood_scope(personal_words(words, previous))))


def interpret(text, previous, extract):
    """입력 검증과 이전 상태 병합은 한 번 구현한다. 연구용 절 분석기도 같은 조건으로 비교한다."""
    request = MindRequest(text=text, previous=previous)
    state = request.previous.model_copy(deep=True) if request.previous is not None else MindState()
    changes = []
    issues = []
    if not text.strip():
        status = "reused" if request.previous is not None else "skipped"
    else:
        facts, issues = extract(text)
        travel_lists = [state.desired, state.avoided, state.required, state.preferences]
        context_slots = type(state.context).model_fields
        context_lists = [getattr(state.context, key) for key in context_slots]
        current_context = set()
        additions = {pair[1] for op, pair in facts if op == "add"}
        for role, value in facts:
            # 발화 순서대로 적용해야 '클럽 갈래. 클럽 말고 카페'에 첫 희망이 남지 않는다.
            if role in {"add", "withdraw", "replace"}:
                old, new = value
                if old:
                    remove_value(travel_lists + context_lists, old)
                changes.append(Change(operation=role, from_value=old, to_value=new))
                continue
            if role == "negated_emotion":
                remove_value([state.emotions], value)
                continue
            if role in context_slots:
                values = getattr(state.context, role)
                # 예전 회차의 장소/예산을 그대로 더하면 두 일정이 섞인다. 이번 발화의 값들을 사용한다.
                if role not in current_context and value not in additions:
                    for old in list(values):
                        remove_value([state.required, state.preferences], old)
                    values.clear()
                current_context.add(role)
                remove_value([state.avoided], value)
            else:
                values = getattr(state, role)
            if role == "avoided":
                remove_value([state.desired, state.required, state.preferences] + context_lists, value)
            elif role in {"desired", "required", "preferences"}:
                remove_value([state.avoided], value)
            if value not in values and len(values) < 32:
                values.append(value)
            elif value not in values and "한 번에 전달할 수 있는 값의 수를 넘었어요" not in issues:
                issues.append("한 번에 전달할 수 있는 값의 수를 넘었어요")
        status = "uncertain" if issues or not (facts or changes) else "analyzed"
    return MindResult(status=status, state=state, changes=changes,
                      unknowns=missing_fields(state) + issues)
