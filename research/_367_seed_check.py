"""367. 348에서 선택한 1,024번째 체크포인트의 초기화·드롭아웃 시드 재검사.
07/05 LoRA 셀 10. 데이터·순서·학습률 일정은 348과 대조하며 새 출력 폴더만 쓴다.
"""
import sys
from unittest.mock import patch
from research import _348_four_fit as fit, _359_pread as loader


def run(tag,mode='train',batch='4'):
    prepare=fit.data.prepare
    previous=fit.data.read(fit.data.OUT/'last01/plan.json')
    def same_prefix(tok):
        rows,dev,test,excluded=prepare(tok)
        assert [list(s[:3])for s in rows]==previous['order']
        return rows[:1024],dev,test,excluded
    # 354 평가는 별도 프로세스에서 end를 사용해 똑같이 1,024개를 비교한다.
    with patch.object(fit.data,'prepare',same_prefix),patch.object(fit.q,'SEED',367),loader.streaming():
        fit.run(tag,'last',mode,batch)


if __name__=='__main__':run(*sys.argv[1:])
