# 11-PLUS-C · 한국어 표현과 대화 자료 점검

2026년 12월 15일 · 프로젝트 안의 경로는 PnJ 기준이다.

**새로 받은 5종은 로컬 연구에만 사용했다.** 공개 파일의 구조와 중복은 실제로 확인했다. PnJ가 사용자에게 보여 주는 표현 사전이나 공감 답변에 외부 문장을 복사하지 않았다. 외부 자료를 학습하거나 임베딩으로 변환하지 않았다. 모델 가중치 갱신은 0회다.

가장 중요한 발견은 한국어 공감 자료 KoED의 1,360개 대화 가운데 **1,280개의 영어 상황문이 기존 EmpatheticDialogues와 일치**했다는 점이다. 같은 상황의 영어 대화로 학습하고 한국어판으로 평가하면 처음 보는 상황을 얼마나 이해했는지 판단하기 어렵다. 신조어 자료에서도 설명문과 대화의 제목 339종이 겹친다. 자료를 합치기 전에 같은 사건과 표현을 같은 묶음으로 관리해야 한다.

## 1. 보유 자료와 구획 확인

PnJ의 `data/external/`과 바탕화면 `PnJ_DataSets`의 폴더를 먼저 확인했다. 아래 표의 왼쪽 수는 원본 구성과 기존 전수 조사 기록을 대조한 수다. 오른쪽 수는 `data/processed/phase11/clean/*.jsonl`에서 현재 남은 행을 다시 센 수다. JSONL은 한 줄에 한 건씩 기록한 파일이다. 원본을 다시 정제해 덮어쓰지 않았다. 출처에 따라 세션·발화·댓글의 단위가 달라 합산하지 않는다.

| 공식 배포처와 현지 경로 | 원본 → 기존 정제본 | 활용 범위와 주의점 |
|---|---:|---|
| [AI Hub 감성대화 86](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=86) · `AI_Hub_감성대화/` | 58,268 → 50,236세션 | JSON 2개와 XLSX 2개는 대응 자료다. 6개 대분류와 60개 세부 코드는 감정 비교용이다. 폴더에는 `221115_add`가 있고 배포 페이지에는 v1.2가 표시된다. |
| [한국어 감정 정보가 포함된 연속적 대화 271](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=271) · `한국어 감정 정보가 포함된 연속적 대화 데이터셋/한국어_연속적_대화_데이터셋.xlsx` | 10,000대화의 55,627 → 50,698발화 | 7종 감정의 변화 연구에 쓴다. 순서로 복원한 화자 표시에 주의한다. KETI 연구용 조건과 상업 사용·제3자 제공·파생물 공개 전 승인 여부를 별도로 확인한다. |
| [AI Hub 공감형 대화 71305](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71305) · `AI_Hub_공감형 대화/` | 28,638 → 25,893대화 | JSON과 TSV 각각 28,638개. 화자의 경험과 청자의 동조·위로·조언을 구분할 수 있다. 공개 페이지 v1.3. 공감 전략이 비면 미주석으로 둔다. |
| [AI Hub 일상대화 한국어 멀티세션 71678](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71678) · `C:\Users\mbc\Desktop\PnJ_DataSets\AI_Hub_일상대화 한국어 멀티세션` | TXT·JSON 55,355쌍 | 학습 49,206쌍과 검증 6,149쌍으로 기존 집계 137,935세션이다. 대화 재언급과 관계 변화에 쓸 수 있다. 공개 페이지 v1.2, 별도 시험 폴더 미확인. 외부 원본 위치를 유지했다. |
| [KOTE](https://github.com/searle-j/KOTE) · `KOTE-main/` | 50,000 → 49,999댓글 | 학습·검증·시험 TSV, 44개 코드의 복수 주석. 구어체 감정 후보 분석용이다. 저장소와 로컬 MIT 고지 보존. 원댓글 공개 권한은 별도 문제다. |
| [GoEmotions](https://huggingface.co/datasets/google-research-datasets/go_emotions) · `goemotions/` | 54,263 → 53,894댓글 | 학습·개발·시험 TSV와 `emotions.txt`. 영어 댓글의 감정 27종과 중립을 비교한다. Apache-2.0 표기와 원댓글 이용 조건을 구분한다. |
| [EmpatheticDialogues](https://github.com/facebookresearch/EmpatheticDialogues/blob/main/LICENSE) · `empatheticdialogues/` | 24,850 → 23,743대화 | 학습·검증·시험 CSV. 영어 상황·화자·청자의 대화 순서를 활용한다. CC BY-NC 4.0으로 비영리 연구에 한정했다. |

배포처 최신 표시를 로컬 취득 판본으로 단정할 수 없다. 기존 7종의 파일명이나 형식만으로 배포 버전·커밋이 입증되지 않는 곳은 판본 미확정으로 유지한다. AI Hub는 [이용정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105)과 자료별 신청 당시 약관을 함께 적용한다. 개발 목적의 이용 가능성이 개별 원문을 서비스에 노출할 권리를 의미하지 않는다.

- 이전 `research/_091_phase11_data.py`는 71305의 구획 간 동일 상황 1,758종과 동일 발화 251종에 해당하는 학습 대화 2,745개를 제외했다. 86에서 구획 간 중복 발화가 포함된 세션 1,651개도 제외했다. [정제와 제외 기준](PHASE11_DATA.md) 및 [멀티세션 전수 확인](PHASE11_EXTRA.md)을 재사용했다. 이번에 새로 제외한 수로 더하지 않는다.
- PnJ 자체 자료는 `data/pnj/095_intent_train.json` 48건, `096_intent_eval.json` 61건, `103_contrast.json` 8가족과 `tests/168_final_cases.json` 40가족을 구분했다. 공개된 사례는 개발·회귀용이다. 과거에 이미 본 소재와 표현을 바꾼 예문을 독립 시험으로 세지 않는다.
- 034, human-v1, human-v2, H27 보류 답변은 이번 원천 자료 대조·정답 생성·학습에 사용하지 않았다. 감정 자료에 여행 의도가 기록되지 않았다는 이유로 희망 없음 정답을 만들지 않는다.

## 2. 실제로 받은 공개 연구 자료

공개 배포처에서 인증 없이 받은 파일은 `data/external/phase11-plus/` 아래에만 두었다. **데이터 7개, 배포처 README 5개, LICENSE 1개로 총 13개 10,939,614바이트**다. 원천 파일명과 라이선스 안내를 유지하고 저장소와 배포 이미지에서 제외했다. 공개 자료의 메타데이터 조회와 파일 다운로드가 있었고 유료 API나 신규 모델 다운로드는 없었다.

| 자료와 하위 파일 | 데이터 파일 크기 | 실제 읽은 단위와 필드 |
|---|---:|---|
| [KUNLP KoED](https://github.com/KUNLP/KoED) · `KoED/data/KoED.json` | 2,965,233 B | 대화 1,360개, 발화 7,820개. `conv_id, ko_situation, situation, emotion, dialogue` 아래 `utter_idx, user_id, ko_utter, utter` |
| [KoCulture-Descriptions](https://huggingface.co/datasets/huggingface-KREW/KoCulture-Descriptions) · `KoCulture-Descriptions/data/train-00000-of-00001.parquet` | 240,548 B | 503행. `title, content, date, category, source` |
| [KoCulture-Dialogues](https://huggingface.co/datasets/huggingface-KREW/KoCulture-Dialogues) · `KoCulture-Dialogues/data/train-00000-of-00001.parquet` | 1,275,039 B | 10,356행. `title, question, answer` |
| [KLUE WoS](https://huggingface.co/datasets/klue/klue/viewer/wos/train) · `klue/wos/train-00000-of-00001.parquet`, `validation-00000-of-00001.parquet` | 5,643,747 + 715,108 B | 8,000 + 1,000대화. `guid, domains, dialogue` 아래 화자, 본문, 상태 |
| [Korean Emotion Lexicon](https://huggingface.co/datasets/jonghwanhyeon/korean-emotion-lexicon) · `korean-emotion-lexicon/5-level.csv`, `7-level.csv` | 각 16,865 B | 각 434행. `lexicon, representative, prototypicality, familiarity, valence, arousal` |

Parquet은 표 데이터를 열별로 압축한 파일 형식이다. 표 파일은 pandas로, JSON은 대화와 발화를 구분해 읽었다. 집계 비교에 한해 문자 정규화 NFKC로 호환 문자를 통일하고 영문 대소문자와 연속 공백을 통일했다. ED의 `_comma_`는 쉼표로 복원했다. 파일 내용은 바꾸지 않았다.

### KoED와 영어 원본의 관계

[배포처 설명 4·7절](https://github.com/KUNLP/KoED#readme)은 평가 전용으로 명시한다. GPT-4o 초벌 번역과 연구자 두 명의 재구성·교차 검토를 거친 자료와 정·한에 관해 직접 작성한 대화 80개가 함께 있다. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)에 따른 출처·변경 표시와 비영리 조건을 지키고, 배포자의 평가 전용 지침에 따라 학습에서 제외한다.

- 대화 ID는 1,360종, 정규화한 한국어 상황은 1,357종이다. 한국어 발화의 빈 값은 2개, 영어 대응 발화의 빈 값은 필드가 없는 644개를 포함해 1,172개다. 영어 대응이 없는 부분을 임의 번역해 정답으로 채우지 않았다.
- 감정 필드는 1,280개가 두 항목의 목록이고 나머지 80개는 정과 한 각각 40개의 문자열이다. 문자열을 한 항목으로 보고 정렬한 결과 감정 34종과 조합 285종이었다. 배포 소개의 555조합과 기준이 일치하지 않아 합산이나 확대 해석을 보류한다.
- 각 KoED 행의 영어 `situation`이 ED 원본의 `prompt`에 존재하는지 대조했다. **학습에만 959, 시험에만 320, 두 곳에 1, 미일치 80**으로 1,360행이 된다. 대화 ID까지 함께 일치한 행은 1,277개다. 기존 091 정제본에서도 학습 921행, 시험 321행에 대응한다. ID와 상황을 동시에 요구하면 각각 918행과 320행으로 줄어든다.
- 비교 시 원본 ID와 상황 중 어느 하나라도 이어지면 같은 가족 후보로 잡고 번역·문화적 재구성 여부를 검토한다. 불일치 80개도 별도 의미 검토 없이 독립성을 보장할 수 없다.

### KoCulture 두 배포판

[설명 자료](https://huggingface.co/datasets/huggingface-KREW/KoCulture-Descriptions)와 [대화 자료](https://huggingface.co/datasets/huggingface-KREW/KoCulture-Dialogues)는 둘 다 학습 구획만 있다. 나무위키·트렌드어워드 등의 출처와 모델 생성·사람 검토가 포함된 구성을 고려한다. 실제 사용자와 PnJ 사이의 공감 정답 자료로 볼 수 없다.

- 설명은 정규화한 제목 496종, 전체 행 중복 0개다. 결측 표시만 확인하면 날짜 결측 0개지만 공백을 제거하면 날짜가 빈 행이 149개다. 유행 시점을 추정해 넣지 않는다.
- 대화는 배포 README의 메타데이터 3,456행과 실제 파일의 10,356행이 달랐다. 실제 파일에서 제목 354종, 질문 10,354종, 답변 10,355종이며 질문·답변 쌍 중복은 0개다. 두 자료의 공통 제목 339종은 제목별로 묶고, 별칭과 같은 밈의 변형도 추가 검토한 뒤 평가를 나눈다.
- 두 자료 모두 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)이다. 원저작자·배포처·라이선스·변경 내역을 표시하고 비영리 목적을 지켜야 하며 변경 자료를 배포할 때 동일 조건을 적용한다. 상용 제공이나 서비스 사전 전재는 보류한다. 출처별 원저작물 권리도 별도로 확인해야 한다.

### KLUE WoS와 한국어 감정 어휘

- [KLUE WoS](https://huggingface.co/datasets/klue/klue/viewer/wos/train)는 사용자가 원하는 조건을 여러 차례의 대화에서 유지·변경하는 연구에 적합하다. 학습 117,584턴, 검증 14,448턴이며 각 구획의 사용자와 시스템 발화 수가 같다. 숙소를 포함한 대화는 각각 4,396개와 667개로 여러 분야가 겹칠 수 있다. 조건은 분야·항목·값으로 읽는다. 실제 호텔의 시설 보장이나 감정 정답에는 쓰지 않는다.
- 학습·검증 간 대화 ID와 대화 전체의 정규화 본문 중복은 각각 0종이지만 **사용자 발화 614종**이 양쪽에 있었고 10자 이상도 471종이었다. 동일 요청의 일반화 시험에는 공통 발화와 그 맥락을 따로 표시해야 한다. [KLUE 배포 조건](https://github.com/KLUE-benchmark/KLUE/blob/main/License.md)과 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)은 출처와 변경을 밝히고 변경 자료 배포 시 동일 조건을 준수하는 범위에서 상업 이용을 허용한다. 실제 서비스 반영은 별도 판단한다.
- [Korean Emotion Lexicon](https://huggingface.co/datasets/jonghwanhyeon/korean-emotion-lexicon)의 두 척도는 동일한 434개 어휘를 담았다. 결측값 0개, 대표어 각 86개다. 총 868개 단어로 세지 않는다. 로컬 LICENSE의 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 및 [박인조·민경환의 연구](https://accesson.kr/ksppa/v.19/1/109/25622)를 구분해 출처를 남긴다. 익숙함이나 각성 정도는 어휘에 대한 평정이지 현재 사용자의 감정 강도가 아니다. 다음 단계의 유사 어휘 검토에 우선 활용할 수 있다.

### 배포판을 다시 대조하는 기준

아래 파일 지문은 각 폴더의 상대경로를 `/`로 표기하고 파일별 SHA-256을 구한 뒤, 상대경로 순서로 `경로 + 탭 + 파일 지문 + 줄바꿈`을 UTF-8로 이어 해시한 앞 16자리다. README와 LICENSE도 포함했다. 자료 자체의 배포판 번호와 구분한다.

| 폴더 | 상류 배포 이력 식별자 | 폴더 지문 앞 16자리 |
|---|---|---|
| KoED | Git 데이터 파일 객체 `cbf9df072303b283559dd11f5f68d60caf93e0b7` | `51e210290665e5f1` |
| KoCulture-Descriptions | `c8c6d5301ec32727220f1ccabb82400c71766ef4` | `b73964ae8b565024` |
| KoCulture-Dialogues | `06c53be44da313b22ac990078737920e4d6d7b1d` | `7a201138d5f1a250` |
| klue | `349481ec73fff722f88e0453ca05c77a447d967c` | `333bc57c246b2163` |
| korean-emotion-lexicon | `db7ce1e7b392cb3ac9a0204ad20dfc03c4a517d9` | `4872edbee9629850` |

## 3. 이용 신청이 필요한 자료

다음 세 배포처는 공개 소개와 신청용 파일 목록까지 확인했다. 로그인이나 이용 신청을 대행하지 않았고 압축파일을 받지 않았다. 표의 단위와 용량은 공개 목록 값이다. 내부 파일 수·결측·개인정보 보호 상태는 풀어서 검증해야 한다. 현재 구현을 실행하는 데 추가 다운로드는 필요 없다.

권장 보관 위치는 `C:\Users\mbc\Desktop\PnJ_DataSets\` 아래다. 아래 폴더명은 제안이며 이번에 만들지 않았다.

### 1순위 · 대화의 의미를 짐작하는 범위

[국립국어원 모두의 말뭉치 신청 목록](https://kli.korean.go.kr/corpus/main/requestMain.do)에서 **대화 맥락 추론 말뭉치 2025 v1.0** 236번을 먼저 검토한다. `NIKL_CI_2025_v.1.0.zip` 8,587,428바이트다. 다섯 유형의 맥락 추론과 대조 후보·평정은 확실한 근거와 과도한 추론의 구분에 유용하다. 내부 파일 형식과 사례 수는 미확인이다.

구어체 비교가 더 필요하면 같은 목록의 4번 **메신저 말뭉치** 중 `NIKL_MESSENGER_v2.0_JSON.zip` 22,034,637바이트를 검토한다. CSV는 `NIKL_MESSENGER_CSV.zip` 19,961,171바이트다. 같은 자료의 두 형식을 중복 집계하지 않는다. 권장 하위 폴더는 `NIKL_대화맥락추론_2025`와 `NIKL_메신저`다. [국립국어원 이용 안내](https://kli.korean.go.kr/corpus/boards/faqList.do)에 따라 본인이 연구 목적·기간·사업 범위를 명시해 신청하고 원본 공개 제한과 결과물 공개 전 승인·출처 표기 조건을 확인한다.

### 2순위 · 초성과 생략이 많은 한국어 대화

[AI Hub 114 한국어 SNS 데이터](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=114) 공개 목록은 v1.3, 2026년 7월 22일 비식별화 수정, 약 200만 대화다. JSON의 `header`에는 대화·참여자 정보가, `body`에는 발화·턴·참여자 ID, 일시와 발화가 있다. 대화 흐름에 따라 웃음 표현이 달라지는지 분석할 수 있다. 감정이나 여행 희망의 주석은 별도로 필요하다.

`024.한국어 SNS 데이터/01.데이터/`의 `1.Training`과 `2.Validation` 아래 `1.라벨링데이터_0509_add`에서 다음 두 파일을 검토한다. 합계 736,158,001바이트다. 권장 폴더는 `AI_Hub_114_한국어SNS`다.

- `(비식별화완료)[라벨]한국어SNS_train.zip` 654,355,265바이트
- `(비식별화완료)[라벨]한국어SNS_valid.zip` 81,802,736바이트

### 3순위 · 문화·게임 용어의 여러 뜻

[AI Hub 71614 문화, 게임 콘텐츠 분야 용어 말뭉치](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71614)는 v1.1, 2023년 12월 22일, 용어 90,433개와 용례 428,298개를 안내한다. JSON의 용어 ID, 어의 번호, 문장과 출처, 시작 위치·길이로 문장 속 용어의 의미를 구별하는 데 적합하다. 여행 대화의 일반적인 감정 이해에는 우선순위가 낮다.

`160.문화, 게임 콘텐츠 분야 용어 말뭉치/01-1.정식개방데이터/` 아래 두 파일의 합계는 340,920,934바이트다. 권장 폴더는 `AI_Hub_71614_문화게임용어`다.

- `Training/02.라벨링데이터/TL.zip` 298,494,787바이트
- `Validation/02.라벨링데이터/VL.zip` 42,426,147바이트

두 AI Hub 자료의 공개 목록에서 별도 원천·시험 압축은 확인하지 못했다. [AI Hub 이용정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do?currMenu=151&topMenu=105)과 자료별 안내에서 내국인 신청 자격, 허용된 AI 개발·학습 목적, NIA 출처 표기, 제3자 제공과 국외 반출 제한을 확인하고 승인 범위 안에서만 사용한다. 연구개발 목적의 상업·비상업 이용 가능성을 서비스 사전으로 원문을 이전할 허가로 해석하지 않는다.

## 4. 복습과 다음 단계

1. `00_Remind/03_데이터분석 및 시각화/02 데이터분석 및 시각화.ipynb`의 14·21·23번 셀에서 표 구성, 결측치 검사와 그룹별 집계를 확인한다. 이번 파일 대조에서는 결측 표시 외에 빈 문자열도 검사하고 대화 수와 발화 수를 나눴다.
2. `06_NLP 자연어 처리/03 한국어 영화 리뷰 감성 분류-kiwi.ipynb`의 4·6·14번 셀과 `07 BERT 문맥기반 검색 의도 분석.ipynb`의 2번 셀에서 정제·어휘 표현·문맥 분류의 차이를 확인한다. 셀 번호는 첫 셀을 1로 센다. 원본 수업 파일은 읽기만 했다.
3. [091의 구획 분리](../research/_091_phase11_data.py)와 위 KoED·WoS 대조 결과를 비교한다. 이번 점검은 임시로 읽어 집계한 분석이다. 전처리 코드나 제3자 문장을 서비스에 추가하지 않았다.
4. 향후 원자료를 활용한다면 번역본·재서술·동일 밈의 별칭을 묶어 한 구획에만 배정하고, 중복이 의심되는 문장은 보류한다. 이번 완료 범위는 위 명시한 단위의 일치 검사다. 모든 출처를 가로지르는 의미상 재서술이나 완전한 비식별성까지 검증했다고 보지 않는다.
