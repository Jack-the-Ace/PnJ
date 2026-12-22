"""371. 합성 연속 대화에서 출력 상한에 도달한 사례를 다시 만들어 3가지 길이를 대조한다.
수업 07/01 Ollama, 363의 실제 320 메시지 캡처를 사용하며 원래 세션이나 DB를 읽지 않는다.
"""
import json, sys
from research import _363_response_trials as trial, _368_report_metrics as metrics


def run(tag):
    assert tag.isalnum()
    rows=metrics.rows('soak01','turns')
    assert len(rows)==100
    original=rows[33]
    assert original['calls'][0]['reason']=='length'
    # 이때 직전 주제 전환(30번) 뒤의 진술 두 개만 320의 배경에 남았다. 33번은 조회여서 notes에 없다.
    past=sum([[r['text'],r['answer']] for r in rows[30:32]],[])
    past[-1]=rows[32]['answer']
    payload,_=trial.service(original['text'],past,'')
    path=trial.OUT/tag
    path.mkdir()
    with (path/'responses.jsonl').open('x',encoding='utf8')as f:
        for n in (96,160,256):
            opts={**payload['options'],'num_predict':n}
            result=trial.ollama(payload['messages'],opts)
            _,passed=trial.service(original['text'],past,result['reply'])
            print(json.dumps(dict(**result,opts=opts,inputs=payload['messages'],returned=passed,
                    old_length_equal=result['prompt_tokens']==original['calls'][0]['prompt']),ensure_ascii=False),file=f,flush=True)


if __name__=='__main__':run(sys.argv[1])
