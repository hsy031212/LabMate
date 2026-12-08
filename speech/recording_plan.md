# LabMate 실습실 음성 녹음 계획

실습실에서 말할 법한 짧은 요청으로 준비물 조회, 대여, 반납, 검수, 재검수를 확인합니다. 우선 STT 어휘는 아두이노, 브레드보드, 서보모터, 조도센서입니다. 세부 모델명·규격을 읽거나 식별하는 문항, 조건부 제어, 부분 반납은 이번 평가에서 제외합니다. 저항과 배선용 전선·점퍼선도 제외합니다.

STT는 사용자가 말한 품목과 요청을 전달합니다. Vision의 자동 검수 우선 후보는 기존 Arduino UNO, 브레드보드, 서보모터이며 실제 검출 성능을 보고 확정합니다. STT에서 “아두이노”를 알아들었다고 특정 보드나 Vision 클래스를 확정하지 않습니다. 조도센서를 말할 수 있다는 것 역시 자동 검수 지원을 뜻하지 않습니다. 보드 종류와 규격을 묻는 질문은 RAG가 해당 주차 PDF의 근거로 답합니다. [검수 후보와 수동 확인 범위](component_catalog_proposal.md)

## 녹음 분할

| 분할 | 수량 | 위치 | 사용 |
| --- | ---: | --- | --- |
| 기존 녹음 | 12개 완료 | `tmp/stt/01.wav`~`06.wav`, `tmp/stt/holdout/h01.wav`~`h06.wav` | 재녹음 없이 이전 실패 분석과 회귀 확인에 사용. 기존 점수는 당시 기준 그대로 보관 |
| 개발 D | 15개 | `tmp/stt/lab-dev/d01.wav`~`d15.wav` | 부품명 단독 4개, 자연어 요청 11개. 사전·프롬프트·표기 보정 비교 |
| 최종 독립 F | 12개 | `tmp/stt/lab-final/f01.wav`~`f12.wav` | 자연어 요청 12개. 최종 설정을 고정한 후 한 번 평가 |

기존 녹음의 기준 문장과 신규 기준 문장에 정확히 겹치는 발화가 없는지 확인했습니다. 앞서 시작한 상세 녹음 4개는 `tmp/stt/vocab-dev/`에 원래 기준표와 함께 보관합니다. 세부 규격 발화와 길이 0.5초인 단독 녹음 등은 아래 새 문항에 연결하지 않습니다. 새 경로를 사용하므로 번호가 같아도 이전 WAV를 건너뛰거나 덮어쓰지 않습니다.

## 개발용 D 기준 문장

[개발용 기준 TSV](vocab-dev.tsv)가 녹음 스크립트와 채점 도구의 입력입니다. 주차는 표에 적힌 대로 **십일주차, 십이주차, 십삼주차, 십사주차, 십오주차**라고 읽습니다.

| 파일 | 읽을 문장 | 핵심 채점 항목 |
| --- | --- | --- |
| `d01.wav` | 아두이노. | 아두이노 |
| `d02.wav` | 브레드보드. | 브레드보드 |
| `d03.wav` | 서보모터. | 서보모터 |
| `d04.wav` | 조도센서. | 조도센서 |
| `d05.wav` | 십일주차 준비물 뭐예요? | 11주차, 준비물 조회 |
| `d06.wav` | 십이주차에 뭐 챙겨요? | 12주차, 준비물 조회 |
| `d07.wav` | 십삼주차에 조도센서 필요해요? | 13주차, 조도센서, 준비물 조회 |
| `d08.wav` | 십사주차에 쓸 브레드보드 두 개 빌릴게요. | 14주차, 브레드보드 2개, 대여 |
| `d09.wav` | 십오주차 준비물 알려 주세요. | 15주차, 준비물 조회 |
| `d10.wav` | 아두이노 세 대 빌릴게요. | 아두이노 3대, 대여 |
| `d11.wav` | 서보모터 네 개 반납할게요. | 서보모터 4개, 반납 |
| `d12.wav` | 아두이노 한 대 반납할게요. | 아두이노 1대, 반납 |
| `d13.wav` | 브레드보드 다섯 개 맞는지 봐 줘요. | 브레드보드 5개, 검수 |
| `d14.wav` | 아두이노 준비됐는지 봐 주세요. | 아두이노, 검수 |
| `d15.wav` | 서보모터 다시 확인해 주세요. | 서보모터, 재검수 |

## 최종 독립 F 녹음

Jetson 로컬의 `tmp/stt/lab-final/references.tsv`에 기준 문장 12개와 채점 항목을 준비했습니다. `f01.wav`~`f05.wav`는 11~15주차 준비물 조회, `f06.wav`~`f07.wav`는 대여, `f08.wav`~`f09.wav`는 반납, `f10.wav`~`f12.wav`는 검수·재검수입니다. 수량 1~5도 포함합니다. F 기준표는 Git에서 제외하며 다른 checkout에서 쓰려면 별도로 옮깁니다.

D와 기존 12개로 설정을 고정한 뒤 F를 별도 세션에서 평가합니다. 가능하면 다른 발화자가 F를 녹음합니다. 같은 발화자라면 문장·세션만 분리했다고 기록합니다. F 문장이나 결과로 설정을 수정하면 그 설정에는 별도의 최종 녹음이 필요합니다.

## 순서대로 녹음

STT worktree의 Jetson 터미널에서 원하는 분할을 실행합니다. 문장이 표시되면 Enter를 누르고 **“녹음 준비 완료. 지금 말씀하세요.”**가 뜬 뒤 읽습니다. 말이 끝난 뒤 Enter를 누르면 최대 0.25초를 더 기다린 뒤 원본 WAV를 저장합니다. 녹음 제한은 10초입니다. 중단 후 같은 명령을 실행하면 이미 저장된 WAV는 건너뜁니다. 카드 번호가 바뀌었으면 `arecord -l`로 확인합니다.

```bash
bash speech/record_batch.sh dev plughw:2,0
# 설정 고정 후 별도 세션에서 실행
bash speech/record_batch.sh final plughw:2,0
```

기준 문장과 실제 발화가 다르거나 음성이 잘렸으면 전사 전에 청취로 확인합니다. 기준과 다른 실제 발화를 채점할 때는 실제로 말한 문장을 기준표에 반영합니다. WAV와 각 세션의 짧은 메모는 로컬에 보관합니다.

## 채점 기준

- **핵심 정보 보존율**은 문항에 있는 일반 부품명·의도·주차·수량에서 맞힌 항목 수를 전체 항목 수로 나눕니다. 단독 발화는 부품명만 채점합니다. 대여와 반납, 검수와 재검수를 구분하고 말하지 않은 주차나 수량을 덧붙인 사례는 오류로 기록합니다.
- **부품명 보존**은 사용자 표현의 품목 계열을 기준으로 합니다. “아두이노”는 계열로 인정하며 세부 모델명은 채점에 요구하지 않습니다. 음성에 근거 없이 더 구체적인 모델로 바꾼 보정은 별도로 오보정으로 기록합니다.
- **주차·수량**은 `십일주차`·`십일 주차`·`11주차`, `두 개`·`두개`·`2개`처럼 의미가 같으면 인정합니다. `11주`를 `11주차`로 추정하거나, 빠진 부품·수량을 채우거나, 다른 숫자·대상을 정답으로 바꾸지 않습니다. 향후 숫자 보정은 명시된 값의 표기에만 적용합니다.
- **CER**은 기존처럼 NFC 정규화 뒤 공백·문장부호를 제외한 편집 거리로 계산합니다. `두 개`와 `2개`는 의미상 일치해도 CER에 문자 차이가 남습니다. 원문·보정문 CER을 각각 기록하고, 의도·부품명 보존율 및 전사 시간도 함께 냅니다.

[기존 평가 도구](evaluate.py)의 6~12개 범위에 맞춰 D는 기준 TSV와 JSONL을 앞 7개와 뒤 8개로 나눠 채점하고, F는 12개를 한 번에 채점합니다. 집계는 항목별 성공 수·분모와 CER 편집 거리·기준 문자 수를 각각 합산합니다. 파일별 전사 시간에서 전체 중앙값을 계산합니다. 기존 12개 결과와 새 D·F 점수는 분리해 기록합니다. [기존 평가 결과](evaluation.md)

## F 원본 WAV 전사와 채점

Jetson 터미널에서 F 녹음을 별도 세션으로 시작합니다. 스크립트가 기준 문장을 하나씩 표시하고 `tmp/stt/lab-final/f01.wav`부터 `f12.wav`까지 16 kHz 모노 PCM16 원본을 저장합니다. 발화자, 테스트 시각, 마이크와 거리를 메모합니다. 전사 전에 WAV를 청취해 문장 앞뒤가 잘렸는지 확인하고, 재녹음이 필요하면 이전 파일을 별도 경로에 보관합니다. 두 조건에 입력할 12개 원본은 같은 세트로 고정합니다.

```bash
cd /home/hansungai/LabMate-speech-korean-stt
bash speech/record_batch.sh final plughw:2,0
```

기본 조건은 프롬프트 없는 Whisper `base`, 최종 조건은 5개 품목 프롬프트를 넣은 Whisper `base`입니다. 두 조건에서 CPU FP32, 한국어 전사, 시드 0, WAV의 순서와 원문 출력 방식을 같게 둡니다. 빈 전사도 평가 행으로 기록합니다. 아래 명령은 원본 WAV와 기준표의 해시를 기록하고, 실행 뒤 같은 파일인지 확인합니다.

```bash
(
  set -euo pipefail
  clips=tmp/stt/lab-final
  refs="$clips/references.tsv"
  files=("$clips"/f{01..12}.wav)
  out=$(mktemp -d "$clips/final-eval.XXXXXX")
  sha256sum models/whisper/base.pt "$refs" "${files[@]}" > "$out/inputs.sha256"
  git rev-parse HEAD > "$out/revision.txt"
  export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2

  nice -n 10 .venv/bin/python -m speech.benchmark --no-initial-prompt --no-normalize "${files[@]}" \
    > "$out/base.jsonl" 2> "$out/base.log"
  nice -n 10 .venv/bin/python -m speech.benchmark --no-normalize "${files[@]}" \
    > "$out/final.jsonl" 2> "$out/final.log"
  sha256sum -c "$out/inputs.sha256"

  for setting in base final; do
    .venv/bin/python -m speech.evaluate "$out/$setting.jsonl" --count 12 --references "$refs" \
      --review-out "$out/$setting-review.tsv" > "$out/$setting-automatic.json"
  done
  printf '평가 폴더 %s\n' "$out"
)
```

두 `*-review.tsv`에서 `intent_ok`, `parts_ok`, `details_ok`만 채웁니다. 기준표의 항목 순서대로 보존은 `1`, 실패는 `0`을 쓰고, 멀티 항목은 `1|0`처럼 입력합니다. 기준이 비어 있으면 판정도 비워 둡니다. 출력에만 나타난 부품·주차·수량과 의도 반전은 파일별 평가 메모에 남깁니다. 아래 `out`을 위에서 출력된 평가 폴더로 바꾼 뒤 집계합니다.

```bash
(
  set -euo pipefail
  out=tmp/stt/lab-final/final-eval.XXXXXX
  refs=tmp/stt/lab-final/references.tsv
  sha256sum -c "$out/inputs.sha256"
  for setting in base final; do
    .venv/bin/python -m speech.evaluate "$out/$setting.jsonl" --count 12 --references "$refs" \
      --ratings "$out/$setting-review.tsv" > "$out/$setting-summary.json"
  done
)
```

두 요약에서 핵심 정보·부품명·의도 보존율, 원문 CER, 전사 시간 합계·중앙값, 최대 RSS를 비교합니다. 주차·수량의 성공은 `details`의 기준 항목과 `details_ok`의 대응하는 판정으로 집계합니다. 결과는 F와 두 조건을 표시해 새 평가로 기록합니다.
