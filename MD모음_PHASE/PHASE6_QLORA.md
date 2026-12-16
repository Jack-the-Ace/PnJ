# Qwen3-1.7B · Codex 검수 자료 1 epoch 실험

2026-12-09에 로컬 RTX 3060 Ti에서 원본 Qwen을 동결하고 4비트 베이스의 LoRA 어댑터를 실제로 학습했다. 226문장의 발화·이전 요청·원안에 대해 Codex가 판단을 기록했고, 학습 170건(87가족)·검증 44건(21가족)을 선정했다. 학습에는 Codex 정답 169건과 사람 정답 1건, 검증에는 Codex 정답 44건이 들어갔다. 공개된 029의 16건은 회귀 평가 전용이며, 미봉인 독립 평가 034의 8건은 학습·검증·추론·채점에서 제외했다.

## 검수와 학습 입력

| 실험용 최종 분류 | 건수 | 처리 |
|---|---:|---|
| 사람 검수 완료·채택 | 1 | 보관된 사람 승인 6건 중 Codex 의미 판단과 일치한 영어 첫 월급 문장 |
| AI 검수 완료·채택 | 213 | 각 행에 `review_subject=Codex`와 원본·판정 지문을 기록 |
| 추가 확인 필요 | 10 | 사람본과 충돌한 5건, 해석 또는 레이블 범위 판단이 필요한 5건 |
| 제외 | 2 | 단독 활동 선호를 현재 어휘로 표현하기 어려운 한·영 독서 문장 |

원안과 Codex가 완성한 주석을 비교하면 10건의 의미가 바뀌었다. 예를 들어 춤추고 싶다는 추론을 부정하는 영어 문장은 춤 회피를 삭제했고, 특정 야외 사진전을 가리키는 문장에서는 일반 야외 선호를 삭제했다. Codex 수정안과 사람 승인본의 불일치 5건은 별도 집계다. ‘홀가분해서 천천히 걷고 싶다’의 평온·산책 해석은 Codex와 원안이 일치하고 사람본에 도보 필수 등이 더해져 권고를 남긴 사례다. [226건 분포·10건별 확인 질문·제외 사유](../CODEX_REVIEW.md)

035의 가족·대화 ID·정규화 본문 분할 검사를 적용했다. 049는 원본과 검수 판정의 지문을 대조하고 최신 사람 결정을 읽기 전용 SQLite 스냅숏에서 확인한다. Codex 판정의 제안 정답은 021 검증과 030 출력 형식 왕복을 거친다. 모델이 이용하는 메시지에는 사람 별칭이나 검수 메모가 포함되지 않는다. 041 기본 CLI는 여전히 사람 승인 전용이며 실검수 DB의 격리 사본에서 학습 승인 6건·검증 승인 0건으로 차단되는 것을 확인했다. 로컬 검수실에서 Codex 제안을 복사하면 편집 초안이 되고, 사람이 직접 저장·승인하면 새 리비전이 생긴다. `/#final`에는 이 목록과 AI 제안을 보내지 않는다. [고정한 학습·검증 파일의 지문](../data/processed/phase6/codex-v1/manifest.json)

## 실제 학습과 재로딩

040 설정 그대로 NF4 이중 양자화, q/v projection, LoRA rank 8, alpha 16, dropout 0, 배치 1, 학습률 0.0001, 1 epoch, 최대 1,536토큰, 시드 42를 사용했다. 로컬 베이스 리비전은 `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`, PyTorch는 2.11.0+cu130이다. 사용자 발화·시연·패딩은 마스킹하고 마지막 assistant 정답과 EOS만 loss에 포함했다. 새 슬롯의 SFT 근거에는 발화 전체가 들어갈 수 있어 근거 문자열이 일치해도 의미는 틀릴 수 있다.

| 항목 | 측정값 |
|---|---:|
| optimizer 업데이트 / 학습 가능 파라미터 | 170회 / 1,605,632개 |
| 학습 loss · 정답 토큰 수 | 0.177673 · 19,793개 |
| 검증 loss · 정답 토큰 수 | 0.112194 · 4,698개 |
| 학습·검증·어댑터 저장 | 112.108초 |
| 모델 준비·재로딩 포함 전체 | 147.947초 |
| PyTorch 최대 allocated / reserved | 4,226,052,096 / 12,029,263,872바이트 |

그래프는 실제 배치별 loss와 토큰 가중 평균을 표시한다. 검증은 170번째 업데이트 이후 한 번 측정했다. GPU의 물리 VRAM은 8 GiB이고 PyTorch가 보고한 peak allocated는 3.94 GiB다. allocator의 peak reserved는 11.20 GiB로 물리 용량을 초과해 전용 VRAM 실점유 피크로 해석할 수 없다. 전용 메모리와 공유 메모리의 개별 피크는 계측하지 않았다.

![170회 QLoRA 업데이트의 실제 학습·검증 손실](../data/models/phase6/codex-v1/loss.png)

어댑터를 저장한 후 새로 읽은 베이스에 다시 결합했다. 시험 발화에서 생성한 270자 응답은 PnJ 계약을 통과했다. CPU에서 저장된 A/B 가중치 전체가 유한한지 확인했다. 처음 0으로 초기화한 B 행렬 56개의 원소 688,128개가 저장 후 모두 비영값이었다. [실행 기록](../data/models/phase6/codex-v1/status.json) · [어댑터](../data/models/phase6/codex-v1/adapter/) · [가중치 검사](../data/models/phase6/codex-v1/weight-check.json) · [배치별 로그](../data/models/phase6/codex-v1/loss.jsonl)

## 공개 회귀 16건 · 규칙과 학습 전후 Qwen

세 모델 모두 029의 동일한 ID·발화·이전 요청·고정 정답을 사용했다. 두 Qwen의 생성 설정, 템플릿 지문과 평가 자료 지문이 일치했다. JSON 문법 통과와 추출된 의미의 일치를 따로 셌고, 형식·근거 오류도 의미 지표의 분모에 포함했다. [규칙·학습 전 실측](../data/processed/phase6/codex-baselines.json) · [학습 후 실측](../data/processed/phase6/codex-after-legacy029.json)

| 지표 | 규칙 | 학습 전 Qwen | 학습 후 Qwen |
|---|---:|---:|---:|
| JSON 문법 / 필드 / PnJ 계약 / 원문·이전 값 근거 | 생성 미지원 | 16 / 5 / 5 / 2 | 16 / 14 / 13 / 13 |
| 현재 감정 / 복합 감정 | 10/16 · 2/4 | 2/16 · 0/4 | 7/16 · 2/4 |
| 희망 / 회피 | 13/16 · 14/16 | 1/16 · 1/16 | 6/16 · 10/16 |
| 실제 회피가 있는 문장의 회피 완전 일치 | 3/4 | 0/4 | 0/4 |
| 주체 / 시점 완전 일치 | 미지원 | 1/16 · 1/16 | 4/16 · 5/16 |
| 부정 언급이 있는 문장의 부정 범위 | 미지원 | 0/5 | 1/5 |
| 정정 전체 / 실제 정정 요청에서만 | 15/16 · 2/3 | 1/16 · 0/3 | 11/16 · 1/3 |
| 필수 / 선호 / 여행 상황 전체 | 15 / 15 / 14 | 1 / 2 / 0 | 12 / 10 / 10 |
| 정답에 없는 상태 항목을 추가한 문장 / 사용 가능 출력 | 7/16 | 1/2 | 10/13 |
| 불확실한 문장의 판단 보류 | 2/2 | 0/2 | 0/2 |
| 요청 전체 일치(현재 상태와 정정) | 5/16 | 0/16 | 2/16 |
| 주체·시점·불확실성까지 포함한 전체 주석 일치 | 미지원 | 0/16 | 1/16 |
| 1건 중앙 응답시간(로딩 제외) | 0.40 ms | 6.18초 | 14.83초 |

학습 후 회피 양성에서 TP 0·FN 4였다. 사용 가능한 출력 13건 중 10건에 불필요한 상태 값이 총 18개, 9건에 과잉 언급이 총 14개 있었다. 학습 전후 사용 가능한 행의 분모가 2건과 13건이므로 이 수치만으로 환각의 증가율을 추정하지 않는다. 규칙의 과잉 항목은 16건에서 8개였다. 16건 회귀 비교에서 저장된 기존 감정 분류기의 한국어 AI Hub 271 BERT는 감정 5/8, 영어 GoEmotions BERT는 1/8이었다. 이들은 활동·회피·정정 출력을 지원하지 않는다. [기존 분류기 실측과 언어별 분모](PHASE6_RESULTS.md)

### 문장에서 확인한 변화

- `P4-quiet-carriage-en`의 “I feel peaceful and a bit sad”에서 학습 후 Qwen은 본인의 평온·슬픔 두 감정과 빈 여행 조건을 모두 맞혔다. 학습 전 Qwen은 필드 검사를 통과하지 못했고 규칙은 객차 안의 정적을 조용한 환경 선호로 읽었다.
- `P4-old-raincheck-ko`의 “내일 종로에 갈래”는 학습 후 요청 상태가 일치했다. 언급의 주체·시점까지는 일치하지 않아 전체 주석 점수는 실패했다.
- `P4-torn-list-ko`의 “카페는 계획에서 빼 줘. 쇼핑은 그대로 놔둬”에서 학습 후 Qwen은 카페와 쇼핑을 모두 회피 대상으로 추가했다. 특정 계획에서 철회하는 것과 그 활동을 피하는 것을 혼동한 사례다.
- `P4-whiteboard-ko`는 산책을 유지하고 식사를 추가하며 15,000원 이하로 맞춰 달라는 문장이다. 학습 전에는 희망 집합이 맞았으나 학습 후에는 틀렸고, ‘식사 필수’와 ‘1,000원 이하 선호’도 잘못 추가했다. `P4-snow-globe-en`에서는 슬픔·짜증은 맞혔지만 “I don't want to shop”에 해당하는 쇼핑 회피를 놓쳤다.

## Codex 검증 44건 · 규칙과 학습 전후 Qwen

학습 업데이트에 쓰지 않은 21개 가족(한국어 22건·영어 22건)의 Codex 정답이다. 검증 손실을 측정했던 같은 자료다. 세 방법의 입력 ID와 두 Qwen의 설정·프롬프트 지문이 같고, 고정한 검증 번들과 평가에 입력한 정답을 대조했다. 이후 사람이 결정을 바꾸면 `codex-validation`의 내용도 바뀔 수 있다. 이번 자료 지문은 `06823b663c5b3406e158d2e21c01184f93b1cdca42f2db53eda6b8f7e8be6e1b`이다. [44건의 행별·언어별 평가](../data/processed/phase6/codex-validation.json)

| 지표 | 규칙 | 학습 전 Qwen | 학습 후 Qwen |
|---|---:|---:|---:|
| JSON 문법 / 필드 / PnJ 계약 / 원문·이전 값 근거 (각 44건) | 생성 미지원 | 43 / 20 / 18 / 8 | 44 / 36 / 27 / 25 |
| 현재 감정 / 복합 감정 | 34/44 · 2/2 | 8/44 · 0/2 | 18/44 · 2/2 |
| 희망 활동 / 회피 전체 | 30/44 · 43/44 | 5/44 · 7/44 | 14/44 · 20/44 |
| 실제 회피가 있는 문장의 회피 완전 일치 | 1/2 | 0/2 | 0/2 |
| 주체 / 시점 완전 일치 | 미지원 | 1/44 · 1/44 | 15/44 · 16/44 |
| 부정 언급이 있는 문장의 부정 범위 | 미지원 | 0/10 | 0/10 |
| 실제 정정 요청의 정정 일치 | 6/10 | 0/10 | 3/10 |
| 필수 / 선호 / 여행 상황 전체 (각 44건) | 43 / 41 / 38 | 8 / 8 / 6 | 25 / 15 / 21 |
| 정답에 없는 상태 항목을 추가한 문장 / 사용 가능 출력 | 13/44 | 1/8 | 17/25 |
| 불확실한 문장의 판단 보류 | 6/6 | 0/6 | 1/6 |
| 요청 전체 일치 | 20/44 | 3/44 | 8/44 |
| 주체·시점·불확실성까지 포함한 전체 주석 일치 | 미지원 | 1/44 | 4/44 |
| 한 문장 중앙 응답시간(로딩 제외) | 0.28 ms | 4.69초 | 12.99초 |
| 추론 시 PyTorch 최대 allocated | GPU 미사용 | 1.397 GiB | 1.404 GiB |

**채택 결정은 웹앱 기본 규칙 유지다.** Qwen은 두 구획에서 형식과 요청 전체 일치가 개선됐지만, 규칙의 전체 일치와 응답속도에 미치지 못했다. 검증의 회피 양성 2건은 모두 클럽 회피이며 학습의 회피 정답에는 클럽이 없었다. 공개 회귀의 회피 양성 4건에서도 학습 후 완전 일치가 0건이었다. 실서비스와 규칙·모델 결합은 성능 검증을 거쳐 결정한다.

다음 실험에서는 “원하지 않는다”, “필수까지는 아니다”, “기존 일정에서 빼 달라”가 다른 정답을 갖는 문장 가족과 동행인·시간에 한정된 회피를 보강한다. 정정·회피·과잉 추가의 양성 사례를 따로 점검하고, 사람이 정답을 봉인한 독립 평가 자료를 서비스 채택 판단에 사용한다.

## 저장 모델 사용과 재현

프로젝트 루트의 PowerShell에서 실행한다. 검수·내보내기에는 앱 가상환경을, 모델 추론·학습에는 로컬 CUDA 라이브러리가 설치된 연구용 Python을 사용한다. 아래 첫 명령은 이미 학습된 모델의 베이스·어댑터 지문을 확인하고 실제 시험 입력 하나를 생성한다.

```powershell
python -X utf8 -m research._041_reviewed_training reload --run data/models/phase6/codex-v1
.\.venv\Scripts\python.exe -X utf8 -m research._049_ai_experiment audit
```

연구용 Python에서 한 문장의 실제 해석을 보려면 아래처럼 기존 함수에 `text`와 선택적인 이전 상태를 전달한다. 결과는 콘솔에 표시되며 회원 DB를 사용하지 않는다. 근거 검사를 통과하지 못한 예측은 `None`이다.

```python
from pathlib import Path
from research._041_reviewed_training import read_config, load_inference, generate_one
from research._042_reviewed_evaluation import inspect_generated

run = Path("data/models/phase6/codex-v1")
settings = read_config(run / "settings.json")
model, tokenizer = load_inference(settings, run)
row = {"text": "피곤하지만 오늘은 춤추고 싶어.", "previous": None}
raw = generate_one(model, tokenizer, row, settings)
prediction, checks = inspect_generated(raw, row)
print(checks)
print(prediction)
```

새 실험을 실행하는 경우 새 번들·실행 경로를 사용한다. 검수 중 원안이나 선정한 정답이 바뀌면 같은 번들로 학습을 시작할 수 없다.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m research._049_ai_experiment export --bundle data/processed/phase6/codex-v2
python -X utf8 -m research._049_ai_experiment fit --config research/040_qlora.json --bundle data/processed/phase6/codex-v2 --run data/models/phase6/codex-v2
python -X utf8 -m research._051_loss_plot --run data/models/phase6/codex-v2 --output data/models/phase6/codex-v2/loss.png
```

같은 비교 명령에서 `--split legacy029`는 공개된 16건, `--split codex-validation`은 실험용 검증 정답이다. 042는 각 모델을 별도 프로세스에서 실행한다. before/after가 같은 설정·프롬프트·greedy 조건(최대 출력 512토큰)과 동일한 정답으로 평가된다.

```powershell
python -X utf8 -m research._042_reviewed_evaluation --split legacy029 --models rules qwen-before qwen-after --run data/models/phase6/codex-v1 --config data/models/phase6/codex-v1/settings.json --output data/processed/phase6/replay-comparison.json
```

## 기존 기능 회귀와 데이터 보존

pytest는 74개를 수집해 모두 통과했다. Starlette TestClient에서 AnyIO 별칭 폐기 예정 경고 1건이 있었다. Vite 빌드와 ESLint가 통과했다. Chromium 158 실브라우저에서 전용 DB로 가입·검사 초안 복구·한영 전환·36문항 완료·차트 12축과 서버 점수 일치·재로그인·재검사 이력·오늘의 마음 입력 및 삭제를 확인했다. 별도 검수실도 격리된 DB를 사용해 선택 검수 목록, 제안 복사, 명시적 사람 승인, 독립 평가 화면 분리를 확인했다. [회원 화면 점검 결과](../.verification/browser-fhT098/) · [검수 화면 점검 결과](../.verification/review-browser-BT6FIm/)

실회원 DB와 사람 검수 DB의 SHA-256은 작업 전후 각각 `2804a803f06ce904b085074506bb1f4352411d3906c36c906affc35a47a779ad`, `f877ebe198e4f235fabeb21a63015c76bc73aee7b3771c42953811f6bcecb004`로 같았다. 기존 사람 승인 6건, 설문 및 원본 자료, 기본 규칙 해석기, 개발 서버 스크립트와 Docker 설정을 보존했다.

## 파일과 복습 순서

1. 046–048에서 원안의 ID와 Codex 판정·이유를 하나 골라 대조한다. 046은 앞 86개 학습 문장과 사람본 대조, 047은 나머지 88개, 048은 검증과 후보를 담는다.
2. [049](../research/_049_ai_experiment.py)의 `resolve` → `eligible` → `experiment_bundle`을 읽는다. [050](../tests/_050_test_ai_experiment.py)은 충돌·제외·사람 결정 갱신·판본 변경의 예시다. 개발자용 036·037·038·045에서 같은 상태·권고와 브라우저 검사를 확인할 수 있다.
3. [041](../research/_041_reviewed_training.py)의 `tokenized_example`, `train_adapter`, `fit`을 따라간다. 수업 자료는 `07_오픈소스 LLM 파인튜닝/05 fine tuning_lora.ipynb` 셀 4·7·11·13(messages, 템플릿, LoRA, 학습 설정), `05 fine tuning_Assignment.ipynb` 셀 5·8·9(NF4, 어댑터, 정답 토큰 손실)다.
4. [042](../research/_042_reviewed_evaluation.py)에서 Assignment 셀 11의 기대값 대조가 문법·계약·의미 평가로 연결되는 과정을 본다. [051](../research/_051_loss_plot.py)은 `03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb` 셀 23·24의 집계 및 그래프를 실제 학습 로그에 적용한다. [번호별 파일 목록](../FILE_ORDER.md)

| 변경 범위 | 파일 및 역할 |
|---|---|
| 신규 046–048 | `046_codex_train_a.json`, `047_codex_train_b.json`, `048_codex_validation_candidates.json`에 226개 판정 기록 |
| 신규 049–051 | `_049_ai_experiment.py` 선정·실험 학습, `_050_test_ai_experiment.py` 회귀 검사, `_051_loss_plot.py` 실제 로그 시각화 |
| 기존 연구 코드 | `_041_reviewed_training.py` 공통 번들 검사·시간/메모리 측정, `_042_reviewed_evaluation.py`에 Codex 검증 분할 추가 |
| 개발자 검수실 | `_036_review_api.py`, `037_Review.jsx`, `038_Review.css`, `045_review.mjs`에 별도 AI 검수 조회·확인 목록·브라우저 검증 반영 |
| 문서 | `CODEX_REVIEW.md`, `PHASE6_QLORA.md` 신규. `AGENTS.md`, `FILE_ORDER.md`, `README.md`, `STUDY_GUIDE.md`, `INTENT_DATA.md`, `IMPLEMENTATION_STATUS.md`, `PHASE5_REVIEW.md`, `PHASE6_RESULTS.md`에 정책과 재현 경로 반영 |
