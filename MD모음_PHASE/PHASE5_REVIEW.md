# 여행 발화 검수와 Qwen 학습

이 문서의 041 명령은 사람 승인 전용 경로다. 6차부터 Codex의 자동 검수 결과를 사용하는 별도 049 실험 경로와 선택적 검수 목록을 제공한다. [실험 절차](PHASE6_QLORA.md) · [확인할 문장](../CODEX_REVIEW.md)

2026-12-08 기준, 먼저 검수할 자료는 학습 174문장과 검증 46문장이다. 사람이 승인한 학습·검증 정답은 각각 0건이다. 회원 앱은 016의 규칙 해석기를 사용한다. 원천 감정 자료의 전처리 산식·클래스별 성능과 추가 후보 선정 근거는 [데이터 재점검](PHASE5_AUDIT.md)에 있다.

## 검수실 열기

이 PC의 프로젝트 루트에서 실행한다. 웹앱을 별도로 켤 필요가 없다. 기존 프런트 의존성과 프로젝트 Python 가상환경을 사용한다.

```powershell
.\.venv\Scripts\python.exe -m research._036_review_api
```

[일반 검수실](http://127.0.0.1:8765/)에서 **학습** 또는 **검증**을 연다. 포트가 이미 사용 중이면 `--port 8766`으로 실행해 변경한 포트로 연다. 종료하려면 이 터미널에서 `Ctrl+C`를 누른다. 검수실은 루프백에서만 수신하며, HTTP Host와 변경 요청의 Origin을 검사한다. 검수자 별칭은 이 PC에서 누가 결정했는지 남기는 표시다. 회원 로그인과 별개다.

1. **사용자 원문 → 이전 요청 상태 → AI 생성 원안** 순서로 읽는다. 이전 대화 원문이 제공된 행은 이전 대화도 표시한다. 회원이 오늘의 마음에 적은 내용은 이 검수함의 출처가 아니다.
2. **요청 상태**에서 본인의 현재 감정·희망·회피·필수·선호와 시간·장소·예산·이동수단을 확인한다. 언급되지 않은 항목은 빈칸으로 둔다. “동생은 춤을 추고 싶고 나는 쉬고 싶다”에서는 본인의 현재 희망에 휴식만 들어간다.
3. **주체·시점** 탭에는 본인·동행인·제3자의 언급을 각각 기록한다. 시점과 부정 적용 대상을 고른다. 수치 강도는 본인이 직접 밝힌 10점 척도와 발화에 실제로 있는 근거 인용이 있을 때만 입력한다.
4. **정정·불확실성**에서 추가·철회·대체 순서를 확인한다. 앞 요청을 취소했다고 그 활동 자체를 싫어한다고 단정하지 않는다. 반어 가능성이나 뜻이 모호한 부분은 표시하고 필요한 근거를 메모한다.
5. **임시 저장**은 편집을 이어갈 때, **판단 보류**는 재검토가 필요할 때, **제외**는 해당 예문을 사용하기 어려울 때 선택한다. **승인**은 별칭과 정답을 확인하면 적용된다. 수정 후 이동하기 전에 저장한다. 이전·다음 또는 번호 이동을 이용한다. 재접속하면 마지막 자료함과 문장이 열린다. 두 탭에서 동시에 수정하면 오래된 탭의 저장은 거절된다. 최신 문장을 다시 열고 비교한다.
6. 진행률의 완료 분자는 승인과 제외 건수다. 제외는 학습 입력에 들어가지 않는다. 학습·검증 진행률의 분모는 220이며, 별도 자료함마다 상태별 수도 확인할 수 있다.

| 자료함 | 문장 | 용도 |
|---|---:|---|
| 학습 / 검증 | 174 / 46 | 각각 승인된 정답만 train / validation으로 내보낸다. |
| 추가 후보 | 6 | 6개 상황 가족이다. 사람이 승인하면 train으로 합류한다. |
| 공개 회귀 | 16 | 4차에서 정답을 확인한 029다. 승인한 행으로 개발 회귀를 측정할 수 있다. |
| 독립 평가 | 8 | 새 입력 8개 가족이다. 사람이 원문과 이전 상태만으로 정답을 작성한다. |

**독립 평가 담당자**는 처음부터 [독립 평가 전용 창](http://127.0.0.1:8765/#final)을 연다. 원문·이전 상태와 본인이 저장한 수정본을 볼 수 있다. 모델 출력이나 제안 정답을 열기 전에 8건을 승인 또는 제외한 뒤 **평가 정답 봉인**을 누른다. 승인이 1건 이상이어야 한다. 봉인하면 해당 판본은 읽기 전용이 된다. 학습·프롬프트 선택에는 validation을 사용하고, 선택을 마친 뒤 봉인한 final을 평가한다. 결과를 보고 다시 튜닝할 경우 그 판본은 후속 회귀 자료가 된다. 8건은 비교 경로를 시작할 규모다. 배포 판단에는 새 상황을 담은 사람 작성·검수 발화가 더 필요하다.

## 저장 위치와 승인 경계

원안은 `data/pnj/`의 028·029·033이고, 034에는 입력만 있다. 검수 결정은 별도 `data/review/phase5/reviews.sqlite3`에 누적된다. 중단 후 다른 곳으로 옮길 때는 검수 서버를 종료한 뒤 원본 JSON과 이 검수 DB를 함께 보관한다. 최신 리비전의 승인자·원본 지문·정답을 한 SQLite 스냅숏에서 읽고, 내보낼 때와 학습 직전에 다시 대조한다. 원본이 바뀌면 낡은 승인을 사용할 수 없다. 승인 정답은 021의 값 검증을 거치고, 030 학습 출력으로 변환한 뒤 같은 정답으로 복원되는지도 검사한다.

034와 공개된 개발·회귀 자료의 ID, 정규화한 본문, 가족, 제공된 대화 ID가 다른 구획과 겹치면 작업을 중단한다. 028에서 대화 ID가 따로 제공되지 않은 경우 상황 가족이 분할 단위다. 새 의역·번역·같은 대화의 후속 발화는 사람이 같은 가족·대화로 식별해야 한다. 4차의 174행 messages 파일은 당시 형식 실험 기록으로 보관한다. 5차 제어 경로는 041의 새 내보내기를 사용한다.

## 승인 후 실제 학습하기

검수 화면·내보내기는 프로젝트 가상환경으로 실행한다. `check`, `fit`, `reload`, 모델 평가는 로컬 가중치와 CUDA 라이브러리가 설치된 연구용 `python` 명령을 사용한다. 이 PC는 Qwen3-1.7B 리비전 `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`, RTX 3060 Ti 8 GiB, PyTorch 2.11.0+cu130, Transformers 4.57.6, PEFT 0.22.0, bitsandbytes 0.50.2 조합으로 확인했다. 041은 모델·토크나이저를 로컬 캐시에서 연다.

```powershell
# 선택 사항. 가중치 갱신 없이 마스킹과 임시 어댑터 재로딩만 확인한다.
python -X utf8 -m research._041_reviewed_training check

# 대표성 있는 학습·검증 자료를 각각 승인한 뒤 실행한다.
.\.venv\Scripts\python.exe -X utf8 -m research._041_reviewed_training export --bundle data/processed/phase5/reviewed-v1
python -X utf8 -m research._041_reviewed_training fit --config research/040_qlora.json --bundle data/processed/phase5/reviewed-v1 --run data/models/phase5/qwen-v1
python -X utf8 -m research._041_reviewed_training reload --run data/models/phase5/qwen-v1
```

- 내보내기 최소 조건은 **학습(승인 후보 포함)과 검증 각 1건 이상**이다. 이는 실행을 위한 최소치다. 언어·복합 감정·회피·정정의 포함 여부를 확인하고 서로 다른 가족으로 검증한다. 양쪽의 JSONL과 manifest가 함께 생성된다. 이미 사용한 출력 경로는 보호한다. 정답을 다시 고쳤으면 `reviewed-v2` 등 새 경로로 내보낸다.
- [040 설정](../research/040_qlora.json)의 기본값은 1 epoch, 배치 1, 학습률 0.0001, 최대 1,536토큰, rank 8, alpha 16, dropout 0, q/v projection, gradient checkpointing, NF4 이중 양자화다. 시드는 42다. 정답이 길이 상한을 넘으면 해당 ID를 표시하고 중단한다. 토큰을 잘라 정답 일부만 학습하지 않는다.
- 시스템 지시·형식 시연·사용자 요청과 오른쪽 패딩의 label은 `-100`이다. 마지막 assistant가 낸 정답과 EOS가 loss에 들어간다. 모델 정답의 새 슬롯 인용은 현재 문장 전체를 쓸 수 있다. 이는 문장 단위의 약한 근거라서, 주체·부정의 의미는 사람이 주석을 읽어 검수해야 한다.
- 실행 폴더의 `settings.json`, `bundle-manifest.json`, `loss.jsonl`, `status.json`, `adapter/`에 설정·분할·학습/검증 손실·상태·어댑터를 남긴다. 원본 모델 파일과 어댑터 파일의 지문을 확인한다. 완료 단계에서 별도 베이스에 어댑터를 다시 읽고 생성·계약 검사 결과를 기록한다. `ready`는 재로딩·생성 성공 상태다. 실제 계약 여부는 `reload.contract_valid`, 의미는 042의 평가로 확인한다.
- GPU 메모리 부족은 `out_of_memory`, Ctrl+C는 `interrupted`로 남긴다. 먼저 배치 크기와 사용 중인 GPU 메모리를 확인한다. 입력 길이를 줄일 경우에도 정답이 들어가야 한다. 설정을 조정한 뒤 **새 실행 폴더**에서 시작한다. 중단한 실행은 학습 후 비교기에 전달할 수 없다.

## 같은 입력에서 모델 비교하기

승인된 validation으로 아래 명령을 사용한다. 독립 평가는 모델과 설정을 정한 뒤 `--split final`과 다른 출력 파일명으로 한 번 수행한다. `--split regression`은 029의 사람 승인본, `--split legacy029`는 재현용 4차 원안이다.

```powershell
python -X utf8 -m research._042_reviewed_evaluation --split validation --models rules qwen-before qwen-after aihub271-bert goemotions-bert --run data/models/phase5/qwen-v1 --config data/models/phase5/qwen-v1/settings.json --output data/processed/phase5/compare-validation-v1.json
```

042는 평가 원문·이전 상태와 정답 판본에 지문을 붙이고 모델별로 별도 프로세스를 연다. 두 Qwen은 같은 베이스, NF4, 비사고 모드 템플릿·시연, greedy 생성과 동일한 512토큰 기본 상한을 사용한다. 한쪽에만 JSON 오류 교정이나 재시도를 적용하지 않는다. 4차 Ollama의 스키마 제한 생성과 이번 Transformers의 자유 생성은 조건이 다르다.

| 보고 항목 | 해석 |
|---|---|
| 문법·필드·계약·근거 | JSON 파싱, 전송 필드, 021 값 검증, 원문 인용/이전 값 검사를 차례로 집계한다. |
| 감정·복합 감정·희망·회피 | 해당 집합이 정확히 같은지 센다. 계약 거부도 해당 지표의 실패로 분모에 남긴다. 언어별 분모도 따로 기록한다. |
| 회피 양성 | 정답에 회피가 1개 이상인 행만 골라 정확히 일치한 행과 레이블 TP·FP·FN, precision·recall·F1을 계산한다. |
| 주체·시점·부정 | 언급 종류와 레이블을 주체·시점·부정에 묶어 대조한다. 부정이 명시된 행의 분모도 제공한다. |
| 정정·전체 일치 | 정정 연산의 순서를 보존한다. 요청 전체 일치는 현재 상태와 정정의 일치다. Qwen의 전체 주석 일치는 여기에 언급·강도·불확실성까지 포함한다. |
| 과잉 추출·보류 | 사용 가능한 출력 중 정답에 없는 상태 항목의 수와 발생 행을 센다. Qwen은 잘못 추가한 언급·정정도 센다. 정답상 불확실한 행의 보류 성공을 분리한다. |
| 시간·메모리 | 요청별 시간과 중앙값, 별도 로딩 시간, Windows 프로세스 전체 최대 작업 집합, CUDA 할당 피크를 기록한다. GPU 피크에는 이미 올라간 가중치가 포함된다. 사용할 수 없는 계측은 null이다. |

감정 분류기는 해당 학습 언어의 감정만 비교한다. 원천 감정을 PnJ로 대응할 수 없는 출력은 기권으로 집계한다. 희망·회피·주체·정정·JSON 생성 같은 미지원 항목은 분모가 없다. 분류 확률을 자기보고 강도에 기록하지 않는다.

## 이번에 실제로 확인한 범위

- 현재 원본 242개 주석(028·029·033)이 학습 형식으로 왕복했다. 사람 검수 결정은 모든 자료함에서 0건이다. 양쪽 승인 0건의 실제 내보내기와 학습 시도는 사용 안내와 함께 차단됐다.
- 028 전체 220건의 실제 입력 길이는 508–743토큰이었다. EOS 151645까지 최종 정답만 지도되는지 확인했다. 학습하지 않은 임시 rank 1 어댑터를 저장하고 새 베이스에 재결합했다. 짧은 탐욕적 출력은 재로딩 전후 일치했다. 별도 생성한 212자 출력은 PnJ 계약에 실패했다. 이 경로 점검의 총 소요는 16.8초, CUDA 최대 할당은 1,890 MiB, optimizer 갱신은 0회였다. 모델 기본 샘플링 옵션이 되살아나던 문제는 생성 옵션을 명시적으로 고정한 후 재확인했다.
- 공개 회귀 029의 규칙은 희망 13/16, 회피 14/16, **회피 양성 3/4**, 정정이 있는 행 2/3, 요청 전체 5/16이었다. 한국어 8건에서 271 TF-IDF·BERT 모두 감정 완전 일치 5/8, 복합 감정 0/2였다. 영어 GoEmotions TF-IDF는 3/8이었다. [모델별 시간·메모리와 행별 결과](../.verification/phase5/comparison.json)
- 격리 DB에서 검수 이력·동시 충돌·승인 철회·지문 변경·변조·원본 보존·봉인, 마스킹과 평가 분모를 검사했다. 메모리 부족·중단·기타 오류는 예외 주입으로 상태 기록 경로를 점검했다.
- 실제 Chromium에서 검수 원안/수정본, 네 가지 결정, 페이지 이동과 재접속, 봉인 후 읽기 전용, 독립 전용 창, 데스크톱·모바일 레이아웃을 확인했다. 값 입력 후 접근성 레이블이 달라지던 문제를 고쳐 다시 실행했다. 기존 앱도 가입·36문항·한영 전환·12축·재검사·오늘의 마음·재로그인을 별도 SQLite로 통과했다. [검수 화면 캡처](../.verification/review-browser-2GQF8c/) · [회원 앱 회귀 캡처](../.verification/browser-rbxGz3/)

### 검증 결과와 재실행

이번 검증에서 pytest 71건, ESLint, Vite 앱 빌드, 두 브라우저 흐름이 통과했다. pytest에서 Starlette TestClient 의존성의 폐기 예정 별칭 경고가 1건 있었다. 실사용 DB·028·029·실행기 3개·기존 해석기 2개·Docker 설정 2개의 SHA-256이 작업 전후 일치했다. Docker 이미지는 새로 빌드하지 않았다. 042의 학습 전 Qwen 경로도 공개 회귀 문장 1건에서 실제 실행했다. 약 6.00초 만에 나온 응답은 JSON으로 파싱됐지만 필수 출력 필드를 충족하지 못했다. 이 1건은 독립 평가 결과가 아니다. [실제 예측 검사 기록](../.verification/phase5/pretrained-path.json)

프로젝트 루트에서 회귀 검사를 다시 실행할 수 있다.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
node frontend/tests/045_review.mjs
```

## 복습 순서

1. [033 예문](../data/pnj/033_candidates.json) 한 건에서 본인 상태·타인의 언급·이전 요청을 나눠 본다.
2. [035 저장소](../research/_035_review_store.py)의 `approved_gold` → `save` → `approved_snapshot`을 읽는다. 01_Python/01_basic.py 56–95행에서 본 딕셔너리와 집합이 여기서는 원본·중복·결정 관리에 쓰인다.
3. [037 편집 화면](../frontend/review/037_Review.jsx)의 `StateEditor`와 `App`에서 한 번의 편집을 따라가고 [036 API](../research/_036_review_api.py)에서 해당 요청을 찾는다. React·동일 Origin·SQLite 이력 관리는 수업 외 구현이다.
4. [041 학습](../research/_041_reviewed_training.py)의 `current_bundle` → `tokenized_example` → `train_adapter` → `load_inference`를 본다. 수업의 `07_오픈소스 LLM 파인튜닝/05 fine tuning_lora.ipynb` 셀 4·7·11·13, 같은 폴더 `05 fine tuning_Assignment.ipynb` 셀 2·5·8·9에서 메시지·양자화·어댑터·학습 설정을 연결했다.
5. [042 비교](../research/_042_reviewed_evaluation.py)의 `inspect_generated` → `score` → `summarize`를 따라간다. 위 Assignment 셀 11의 입력·기대 결과 대조를 확장했다. [044 테스트](../tests/_044_test_reviewed_models.py)에서 공란 4개와 실제 회피 1개를 둔 반례를 확인한다.

## 변경 파일

| 범위 | 파일과 역할 |
|---|---|
| 033–034 | `033_candidates.json`은 추가 학습 후보를, `034_final_intake.json`은 정답 없는 독립 평가 원문을 보관한다. |
| 035–039 | `_035_review_store.py`, `_036_review_api.py`가 검수 저장·조회와 로컬 접속을 제공한다. `037_Review.jsx`, `038_Review.css`, `039_build.mjs`가 편집 화면과 전용 정적 빌드를 만든다. |
| 040–042 | `040_qlora.json`은 수정 가능한 설정, `_041_reviewed_training.py`는 승인 내보내기·학습·재로딩, `_042_reviewed_evaluation.py`는 분할별 모델 비교다. |
| 043–045 | `_043_test_review.py`, `_044_test_reviewed_models.py`, `045_review.mjs`는 저장·학습·비교·실제 브라우저 회귀 검사다. |
| 기존 연구 코드 | `_024_compare.py`와 `_031_qwen_probe.py`의 과거 미검수 export 명령은 041로 안내한다. 과거 실험의 비교·형식 검사와 자료는 보존했다. |
| 문서 | `PHASE5_REVIEW.md`·`PHASE5_AUDIT.md`를 추가했다. `AGENTS.md`·`FILE_ORDER.md`·`README.md`·`STUDY_GUIDE.md`·`IMPLEMENTATION_STATUS.md`에 운영 방법을, `INTENT_DATA.md`·`MODEL_COMPARISON.md`·`PHASE4_RESULTS.md`에 현행 검수 경로를 반영했다. |
