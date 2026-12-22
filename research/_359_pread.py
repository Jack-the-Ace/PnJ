"""359. Windows 1455 발생 시 safetensors 0.8의 위치 읽기로 348·354를 실행한다.
[수업 기반] 07/05 셀 10의 LoRA 직전 모델 준비. [추가 개념] 해당 프로세스의 안전 텐서 읽기 방식만 한시적으로 바꾼다.
"""
from functools import partial
from unittest.mock import patch
import sys


def streaming():
    from transformers import modeling_utils as util
    return patch.object(util,'safe_open',partial(util.safe_open,backend='pread'))


if __name__=='__main__':
    from research import _348_four_fit as fit
    with streaming():
        fit.run(*sys.argv[1:])
