# 11-Z · 이전 연습지 파일의 판본 대조

2026년 12월 14일에 다운로드 폴더와 프로젝트 안의 `.verification`에서 이전 120번 연습지의 파일을 읽기 전용으로 확인했다. **11-Q~U에서 비교한 것은 동일한 다운로드 경로에서 서로 다른 시점에 확인한 두 파일 내용이다.** 당시 사용자가 처음 저장한 완료본과 별도 이름으로 저장한 수정본을 둘 다 찾아 대조했다는 뜻으로 범위를 넓힐 수 없다.

## 어떤 파일이 남아 있나

| 실제 확인한 경로 | 크기(바이트) | 파일 SHA-256 | 첫 문항 이야기 수 | 완료 수 |
|---|---:|---|---:|---:|
| `C:\Users\mbc\Downloads\pnj-human-v2-practice.json` | 6,547 | `8f53c156b0ec409a1fa3b18a21dfa963d5512950f5e7c158183b4106c3363eea` | 2 | 3/3 |
| `.verification/phase11-qu/private/complete.json` | 6,547 | `8f53c156b0ec409a1fa3b18a21dfa963d5512950f5e7c158183b4106c3363eea` | 2 | 3/3 |
| `.verification/phase11-qu/private/writing.json` | 6,550 | `44885fb25d0e8f1c40579941bc8b846eeb561c6ff031d31e75198d1da2797f06` | 2 | 2/3 |

- 현재 다운로드 파일과 보관한 `complete.json`은 바이트 단위로 같다. [이전 보고서](PHASE11_QU.md)에 따르면 `writing.json`은 첫 상태 차이를 토대로 당시 복원한 사본이다. 파일 지문이 `.verification/phase11-qu/before.json`에 기록된 당시 다운로드 파일의 지문과 일치한다. 이번 작업 전 `.verification/phase11-vz/before.json`의 세 파일 지문도 현재와 각각 일치했다.
- 다운로드 폴더에서 `pnj-human-v2-practice(1).json`과 `pnj-human-v2-practice (1).json`은 모두 찾지 못했다. 프로젝트 검증 폴더에서도 해당 이름의 보관본은 확인되지 않았다. 그 파일의 지문이나 선택값, 어느 파일과 같은지는 미확인이다. 사용자가 기억하는 다른 이야기 수나 선택값의 차이를 확인하거나 배제할 수 없다.

## 어떤 항목이 달랐나

두 보관본의 JSON을 항목과 배열 순서까지 비교했다. 달라진 경로는 `cases.walk.status` 한 곳으로, 작성 중 사본은 `writing`, 완료 사본은 `done`이다. 두 이야기 각각의 당사자·시점·조건 대상, 7개 항목의 작성 모드와 직접 표현·추론 선택 목록은 모두 일치했다. 직접 입력 내용, 두 공감 문항의 점수·반복·선호·완료 여부, 문항 위치에도 차이가 없었다. 답변과 평점 값은 기록하지 않았다.

세 파일은 모두 [120번 양식](../research/120_practice.html)의 `human-v2-practice` 판본 `2026-12-14.1`을 사용한다. 저장된 양식 지문 `8ec88adc0379a971c02a015aafa49f2cd7fbc99501bca49d3a17e2ef49e98d75`도 [129번 양식](../research/129_practice.html)의 이전 초안 읽기 전용 검사와 일치했다. 양식 지문은 문항 구성을 확인하는 값이므로 위 표의 파일별 바이트 지문과 구별한다.

120의 `fresh`·`validate`와 129의 `preview`·`readFile`에서 이전 초안 형식을 확인했다. 129는 `human-v2-practice-plus` 판본 `2026-12-14.2`로 별도 저장한다. [이전 연습지 안내](PHASE11_PRACTICE.md) · [개정 연습지 안내](PHASE11_PRACTICE3.md)

이번에는 판본 비교만 했다. 초안 변환·복원·병합·봉인·재평가와 학습은 수행하지 않았다. [human-v1 검수 결과](PHASE11_HUMAN.md) 및 H27 보류와도 별개다.
