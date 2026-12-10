"""여행 발화의 정답·예측을 검증한다. 입력은 합성 발화와 JSON, 출력은 015 호환 상태와 근거 주석.
07/05 fine tuning_lora 셀 4의 질문/정답 분리. 추가 개념은 주체·시점·부정의 적용 범위다.
"""
import re
from typing import Literal

from pydantic import Field, model_validator

from backend._015_intent import Change, Contract, MindState, TravelContext
from backend._016_baseline import ACTIVITIES, CONDITIONS, EMOTIONS


class ExplicitState(MindState):
    # 서비스의 빈 값 기본 처리를 평가에서는 적용하지 않는다. 빠진 필드는 출력 오류다.
    emotions: list[str]
    desired: list[str]
    avoided: list[str]
    required: list[str]
    preferences: list[str]
    context: TravelContext

    @model_validator(mode="after")
    def complete_state(self):
        if self.context.model_fields_set != set(TravelContext.model_fields):
            raise ValueError("시간·장소·예산·교통 필드가 모두 필요합니다.")
        if any(len(v) != len(set(v)) or len(v) > 32 for v in
               (self.emotions, self.desired, self.avoided, self.required, self.preferences)):
            raise ValueError("중복 또는 초과 레이블")
        if set(self.desired) & set(self.avoided):
            raise ValueError("동일 활동의 희망과 회피가 충돌합니다.")
        return self


class ReportedIntensity(Contract):
    # 실험의 유일한 수치 척도는 사용자가 직접 밝힌 0~10점이다.
    value: int = Field(ge=0, le=10)
    evidence: str = Field(min_length=1, max_length=80)


class Mention(Contract):
    kind: Literal["emotion", "activity"]
    label: str
    subject: Literal["self", "companion", "third_party", "unknown"]
    time: Literal["past", "present", "future", "unknown"]
    negated: bool
    intensity: ReportedIntensity | None

    @model_validator(mode="after")
    def check_label(self):
        vocabulary = EMOTIONS if self.kind == "emotion" else ACTIVITIES
        if self.label not in vocabulary or (self.kind != "emotion" and self.intensity is not None):
            raise ValueError("언급 종류와 값이 맞지 않습니다.")
        return self


class Annotation(Contract):
    state: ExplicitState
    mentions: list[Mention]
    changes: list[Change]
    uncertainty: Literal["none", "ambiguous", "possible_irony"]

    @model_validator(mode="after")
    def check_edits(self):
        valid = set(ACTIVITIES) | set(CONDITIONS)
        for edit in self.changes:
            old, new = edit.from_value, edit.to_value
            if (old is not None) != (edit.operation != "add") or (new is not None) != (edit.operation != "withdraw"):
                raise ValueError("수정 연산의 출발·도착 값 오류")
            if any(v not in valid for v in (old, new) if v is not None) or old == new:
                raise ValueError("지원하지 않는 수정 대상")
        return self


def validate_prediction(raw, text):
    """명시한 자기보고 강도만 허용한다. 입력 원문의 인용과 숫자가 일치해야 한다."""
    result = Annotation.model_validate_json(raw)
    for item in result.mentions:
        strength = item.intensity
        if strength:
            number = rf"(?<![\d.,-]){strength.value}(?![\d.,])"
            scale = rf"(?:{number}\s*(?:/|out of)\s*10(?!\d)|10\s*점\s*만점(?:에|에서)?\s*{number}\s*점)"
            if (item.subject != "self" or strength.evidence not in text
                    or not re.search(scale, strength.evidence, re.IGNORECASE)):
                raise ValueError("직접 인용한 자기보고 수치가 필요합니다.")
    return result
