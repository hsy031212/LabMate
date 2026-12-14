# LabMate 5019 통합 시연 기록

이 문서는 Jetson에서 실행하는 **12월 12일의 11–14주차 통합 대여·반납 시연(5019)**을 다룹니다. 주차별 탭 없이 품목별로 검수하고, 한 번 확인된 품목은 상판에서 내려도 이번 요청에 한 개로 기록합니다. [제출판 5020 실행](../README.md#6-실행-방법)

## 실행 파일과 입력 흐름

```mermaid
flowchart LR
    M["C270 마이크"] --> W["Whisper 한국어 전사"] --> R["대여·반납 의도와 요청 품목"]
    C["C270 영상"] --> Y["EESOB 및 반납 구성품 YOLO"] --> I["품목별 검출·무게 증거"]
    H["HX711과 Uno"] --> S["USB 시리얼 실측값"] --> I
    R --> Q["Jetson Qwen 도구 제안"]
    I --> Q
    Q --> V["품목 검수 가능 판정"] --> B["마이크로 조·학번·이름 확인"]
    B --> L["대여자 기록과 Qwen 재판정"] --> G["Python 검출·무게·장부 재검증"]
    I --> G
    G -->|승인| D["시연 SQLite 저장"]
    G -->|실패| F["저장 차단"]
    D --> U["5019 판정과 근거 표시"]
    F --> U
```

| 위치 | 현재 시연에서 하는 일 |
| --- | --- |
| [`run_return_demo.sh`](../run_return_demo.sh), [`return_demo/app.py`](../return_demo/app.py) | `--weekly`로 통합 모드와 5019를 실행합니다. |
| [`return_demo/weekly.py`](../return_demo/weekly.py), [`weekly-demo.html`](../return_demo/templates/weekly-demo.html) | 품목 검수, 대여·반납 요청, 대여자 명단, 실시간 영상과 판정 근거를 표시합니다. |
| [`speech/audio.py`](../speech/audio.py), [`speech/stt.py`](../speech/stt.py), [`return_demo/transcribe.py`](../return_demo/transcribe.py), [`utterances.py`](../return_demo/utterances.py), [`identity.py`](../return_demo/identity.py) | Jetson의 C270 녹음을 받아 거래 요청과 대여자 확인을 각각 전사합니다. |
| [`kit_detection.py`](../return_demo/kit_detection.py), [`inspection.py`](../return_demo/inspection.py), [`devices.py`](../return_demo/devices.py) | YOLO 2개, HX711, 빈 상판 영점, 개별 무게 비교와 중복 방지를 담당합니다. |
| [`agent/return_decision.py`](../agent/return_decision.py), [`check_materials.py`](../check_materials.py), [`loan_system/loan.py`](../loan_system/loan.py) | Qwen의 `rent_*`·`return_*` 제안과 Python 재검증을 연결해 시연 장부에 저장합니다. |
| [`weight-references.csv`](../return_demo/weight-references.csv), [`Uno 스케치`](../hardware/hx711_lcd_led_test/hx711_lcd_led_test.ino), [`HX711 헤더`](../hardware/hx711_sensor_test/LabMateHx711.h) | 실측 기준을 제공하며 Uno는 `tare`, `RAW`, `WEIGHT_G … RAW …`를 처리합니다. |

Qwen에 전달되는 음성 정보는 **요청 전사 텍스트**와 **인식한 조·학번·이름**입니다. 카메라 정보는 **YOLO 검출과 확인 수량**, 저울 정보는 **품목별 실측 g, 허용 범위, 통과 상태**입니다. 대여자 확인 단계에서는 해당 시연 장부에서 조회한 대여자 정보도 함께 전달합니다. 화면에는 Qwen 함수 제안, Python 확정 결과와 대여 중인 명단이 표시됩니다.

## 실제 모델과 학습 자료

아래 경로는 이 브랜치 루트를 기준으로 합니다. 현재 Jetson의 YOLO 엔진과 Qwen 복사본은 `~/LabMate-submission/models/`에도 있고, 실물 검증 때 Whisper 체크포인트는 `~/LabMate-speech-korean-stt/models/whisper/base.pt`에 있었습니다. 가중치는 아래 원본과 기존 릴리스에서 준비합니다.

| 현재 파일 | 역할과 원본 위치 |
| --- | --- |
| `models/qwen3-0.6b-labmate-Q8_0.gguf` | 팀이 대여·반납 함수 호출로 튜닝한 Qwen3-0.6B입니다. `labmate-qwen-jetson-q8_0.zip`에 들어 있습니다. [팀 학습 자료 릴리스](https://github.com/hsy031212/LabMate/releases/tag/training-data-2026-12-11) |
| `models/eesob.engine` | EESOB YOLO26n의 TensorRT FP16 엔진입니다. 브레드보드·초음파 센서·Uno·서보모터를 사용합니다. 원본 `eesob.pt`를 지정한 Jetson에서 변환합니다. [고정 버전 가중치](https://github.com/yacin-hamdi/yolo-raspberrypi/blob/7e14442337b56456f1452251fca3d3428cd6a933/eesob_yolo/models/eesob.pt) |
| `models/return-components-fp16.engine` | 팀 보강 학습의 TensorRT FP16 엔진입니다. Jetson 원박스·본체·USB·HDMI를 검출합니다. `labmate-yolo-return-checkpoints.zip`의 `reinforced/best.pt`가 변환 대상입니다. [팀 릴리스](https://github.com/hsy031212/LabMate/releases/tag/training-data-2026-12-11) |
| `models/whisper/base.pt` | 공식 다국어 Whisper base이며 Jetson CPU에서 한국어를 전사합니다. `return_demo/transcribe.py`가 품목 어휘를 제공하고, `utterances.py`가 명령을 해석합니다. [Whisper 체크포인트 목록](https://github.com/openai/whisper/blob/v20250625/whisper/__init__.py) |

Qwen 학습은 `training-colab-handoff`의 `training/qwen/data/train.jsonl` 1,536건, `validation.jsonl` 192건, `training/colab/`, `training/qwen/labmate_tools.py`에 기록돼 있습니다. 고정 평가 192건은 이 브랜치에도 있고, Jetson의 기본 모델과 튜닝 모델은 각각 **54/192**, **164/192**를 맞혔습니다. YOLO 촬영·라벨, 보강 체크포인트와 비교 기록은 같은 릴리스의 `labmate-yolo-return-data.zip`, `labmate-yolo-return-checkpoints.zip`, `labmate-yolo-calibration-data.zip`에 있습니다. [Colab 및 원본 자료 안내](https://github.com/hsy031212/LabMate/blob/2dec65c/training/README.md) · [고정 평가](../evaluation/README.md) · [YOLO 학습·변환](../benchmarks/yolo_tensorrt/README.md)

검증 Jetson에서 계산한 SHA-256입니다. 다른 Jetson에서 다시 생성한 TensorRT 엔진은 그 장비에서 클래스 검출을 확인하고 해시를 별도로 기록합니다.

```text
9c7196b9a98bd58733c3468657f6252d697228e6c6b4511f12cd481343004d4a  models/qwen3-0.6b-labmate-Q8_0.gguf
5cf88953ea960406a64c70376132f920b2e9e54296f5c287b78ef07e5cc94d31  models/eesob.engine
4390e95e8826fd092be3f2339aa61fa1ac221b9a3f59646728590c865d456e33  models/return-components-fp16.engine
ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e  models/whisper/base.pt
cf1f962c9c35798cfe97114b9ea84ea43e531eebe90d50c76994978002d81457  reinforced/best.pt
```

## Jetson에서 준비하고 실행하기

검증 환경은 Jetson Orin Nano, Jetson Linux R36.4.4, Python 3.10, TensorRT 10.3, Ultralytics 8.4.198입니다. NVIDIA Docker runtime과 JetPack에 맞는 PyTorch가 필요합니다. 마이크는 ALSA의 `arecord`를 사용합니다.

```bash
git clone --branch feature/final-validation-2026-12-13 --single-branch https://github.com/hsy031212/LabMate.git LabMate-final-demo
cd LabMate-final-demo
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --no-deps --index-url https://pypi.jetson-ai-lab.io/jp6/cu126 torch==2.8.0 torchvision==0.23.0
python -m pip install -r requirements.txt
python -c 'import torch, cv2, serial, whisper; print(torch.cuda.is_available())'
```

Qwen ZIP에서 GGUF를 `models/`에 풉니다. Whisper는 공식 `base.pt`를 `models/whisper/`에 둡니다. 기존 Jetson의 검증 엔진을 쓸 경우 `models/`에 같은 이름으로 두고 위 해시를 검사합니다. 엔진을 새로 만들 경우 `eesob.pt`와 보강 ZIP의 `reinforced/best.pt`를 각각 `models/eesob.pt`, `models/return-components-fp16.pt`에 둔 뒤 아래를 실행합니다. [Jetson 설치 안내](../agent/README.md) · [원본 파일과 라이선스 안내](../docs/model_sources.md)

<details>
<summary>새 장비에서 가중치 받기</summary>

```bash
(
  set -euo pipefail
  model_downloads=$(mktemp -d)
  release_url=https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11
  mkdir -p models/whisper
  curl -fL --retry 2 "$release_url/labmate-qwen-jetson-q8_0.zip" -o "$model_downloads/qwen.zip"
  unzip -j "$model_downloads/qwen.zip" '*qwen3-0.6b-labmate-Q8_0.gguf' -d models
  curl -fL --retry 2 "$release_url/labmate-yolo-return-checkpoints.zip" -o "$model_downloads/vision.zip"
  unzip -p "$model_downloads/vision.zip" reinforced/best.pt > models/return-components-fp16.pt
  curl -fL --retry 2 \
    https://raw.githubusercontent.com/yacin-hamdi/yolo-raspberrypi/7e14442337b56456f1452251fca3d3428cd6a933/eesob_yolo/models/eesob.pt \
    -o models/eesob.pt
  whisper_sha=ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e
  curl -fL --retry 2 "https://openaipublic.azureedge.net/main/whisper/models/$whisper_sha/base.pt" \
    -o models/whisper/base.pt
  printf '%s  %s\n' "$whisper_sha" models/whisper/base.pt | sha256sum -c -
  printf '%s  %s\n' '9c7196b9a98bd58733c3468657f6252d697228e6c6b4511f12cd481343004d4a' \
    models/qwen3-0.6b-labmate-Q8_0.gguf | sha256sum -c -
)
```

</details>

```bash
.venv/bin/python - <<'PY'
from check_materials import load_inference_model

load_inference_model('eesob.pt', 'cuda:0')
load_inference_model('return-components-fp16.pt', 'cuda:0')
PY
```

Uno는 USB 데이터 케이블로 연결합니다. 기존 검수대의 HX711은 DOUT D4, SCK D5를 사용하며, 1602 I²C LCD용 신호는 SDA A4, SCL A5입니다. 새 Uno에 올릴 스케치는 `HX711 Arduino Library@0.7.5`와 `hd44780@1.3.2`를 사용합니다. 다음 명령으로 스케치를 빌드할 수 있습니다.

```bash
arduino-cli lib install 'HX711 Arduino Library@0.7.5' 'hd44780@1.3.2'
arduino-cli compile --fqbn arduino:avr:uno \
  --library hardware/hx711_sensor_test hardware/hx711_lcd_led_test
arecord -l
ls /dev/serial/by-id/
```

기존 `labmate_llm`이 이번 GGUF로 구성돼 있으면 `docker start labmate_llm`으로 켭니다. 처음 만드는 경우 아래처럼 시작합니다. RAM 프롬프트 캐시를 끈 서버 구성을 사용합니다. 그 뒤 5019를 엽니다.

```bash
LABMATE_MODEL=qwen3-0.6b-labmate-Q8_0.gguf bash start_server.sh start
curl -fsS http://127.0.0.1:8081/health
./run_return_demo.sh --weekly
```

Jetson의 `http://127.0.0.1:5019/`를 사용합니다. Remote SSH에서는 **포트** 탭으로 5019를 전달합니다. 기본 카메라는 `0`, 마이크는 `plughw:CARD=WEBCAM,DEV=0`입니다. Uno가 여러 대이거나 자동 선택이 안 되면 `--serial-port /dev/ttyACM0`처럼 실제 경로를 지정합니다. 기존 음성 환경을 재사용하려면 `--speech-root ~/LabMate-speech-korean-stt`를 지정합니다. 카메라와 Uno를 공유하는 5002·5018·5019 중 실물 시연에 쓰는 하나의 프로세스를 실행합니다.

## 직접 시연 확인하기

1. **마이크 녹음** 안내가 뜨면 “반납, USB 케이블” 또는 “11~14주차 준비물을 반납합니다”라고 말합니다. 전사 결과를 확인하고 필요한 경우 입력칸에서 고쳐 적용합니다.
2. 빈 상판에서 **영점 잡기**를 누릅니다. 요청 품목을 하나씩 올려 초록색 **확인됨**이 뜨면 내려놓습니다. 같은 물품을 다시 올려도 누적 목록에는 한 개가 남습니다. 물품을 모두 올려놓을 필요 없이 각 단계에서 카메라와 무게를 확인합니다.
3. **검수하고 반납** 또는 **검수하고 대여**를 누릅니다. 가능 판정이 나오면 대여자 확인 녹음이 자동으로 시작됩니다. “3조, 학번 2026123456, 이름 홍길동”처럼 말합니다. 전사가 불완전하면 다시 녹음하거나 세 항목을 직접 적용합니다.
4. 새 회차에서 대여 요청으로 시작하면 빈 시연 장부를 사용합니다. 대여 등록 완료 후 명단에 올라간 품목을 같은 조·학번·이름으로 반납해 `0 → 1 → 0`을 확인합니다. 일부 품목만 반납하면 남은 품목은 명단에 표시됩니다. 첫 거래가 저장되면 해당 장부를 계속 사용합니다.
5. 기존 대여가 있는 반납 시연부터 시작하려면 **1조 · 2026000000 · 시연학생**으로 확인합니다. 실패 동작은 다른 이름이나 학번으로 반납을 시도하거나 요청 품목을 누락해 확인합니다. 장부와 일치해야 **반납 완료**가 표시되고 최종 수량이 갱신됩니다.

| 시연 품목 | 기준 무게 |
| --- | ---: |
| Jetson 원박스 | 368.88 g |
| Jetson 본체 | 302.40 g |
| 부품 키트 상자 | 383.12 g |
| HDMI 케이블 | 46.53 g |
| 대체 USB 케이블 | 36.38 g |

키트는 상자와 브레드보드·초음파 센서·Uno·서보모터 전체로 계량합니다. 네 구성품은 종류마다 한 번 보이면 확인합니다. 본체 기준은 케이블 연결 상태에서 측정했습니다. 시연 물품의 구성을 바꾸면 다시 영점을 잡고 `--reference-csv`로 새 표를 적용합니다. [실측 기준표와 샘플](../return_demo/weight-references.csv)

다음 회차는 실행 터미널에서 `Ctrl+C`로 종료한 뒤 `./run_return_demo.sh --weekly`를 다시 실행합니다. 실행 터미널이 없으면 `ss -lntp 'sport = :5019'`로 PID를 찾고, `ps -p PID -o args=`에서 `return_demo.app --weekly`인지 확인한 뒤 `kill -TERM PID`로 종료합니다.

### 검증 기록 위치

- 2026-12-12 15:26 KST 실물 시연에서 마이크의 USB 반납 요청, YOLO USB 1개, HX711 **36.39 g**, `return_success`, SQLite 1개 저장을 확인했습니다. 그 뒤 상판 무게가 0 g 근처로 돌아와도 확인 카드가 유지됐습니다. 이 기록은 대여자 음성 입력을 추가하기 전 검증입니다.
- 다섯 품목 통합 반납, 새 장부의 USB 대여→반납, 중복 대여 차단과 HDMI 무게 불일치 차단은 **모의 입력과 실제 Qwen**으로 확인했습니다. 실물 USB 입력을 재생하면서 카메라 수량을 지우거나 무게를 바꿨을 때 Qwen이 성공을 제안한 사례가 있어, Python이 저장 조건을 재검사합니다.
- Jetson의 `evaluation/labmate_jetson/r2_camera_llm_return_test/weekly-*/kit/` 아래에 기록이 생깁니다. `item-checks.jsonl`은 품목별 프레임과 실측값을, `attempts/`의 `llm_request.json`, `llm_call.json`, `app_decision.json`은 Qwen 입력·제안·최종 결과를 기록합니다. 실물 USB 검증 실행 ID는 `weekly-20261212-152445-173rmf61`입니다. 시연마다 별도의 `loans.sqlite3`를 사용합니다.

## 과제 기준과 앞으로 진행할 일

아래 상태는 저장소의 [과제 기준 매핑](requirements_mapping.md)과 이 시연에서 확인한 증빙을 기준으로 정리했습니다.

| 기준 | 현재 적용과 남은 일 |
| --- | --- |
| R1 온디바이스 LLM·함수 호출 | Jetson의 튜닝 Qwen과 실제 `return_success`, 모의 `rent_success` 호출을 확인했습니다. 발표용 네트워크 차단 시연을 녹화합니다. |
| R2 전문가 모델 연동 | EESOB와 반납 구성품 YOLO 결과가 Qwen 요청에 들어가고 앱 재검증에도 사용됩니다. |
| R3 실물 센서 | C270 카메라·마이크와 Uno/HX711의 실제 입력을 USB 반납 한 건에서 함께 확인했습니다. |
| R4 실제 액추에이터 | **통합 시연 미완료.** Uno 스케치에 LED 명령과 LCD 표시가 있습니다. Jetson에서 현재 판정 결과를 LED의 초록·빨강에 연결하고 실물 점등을 기록합니다. LCD는 `ERR LCD_NOT_FOUND` 상태여서 I²C 연결을 확인한 뒤 표시를 검증합니다. |
| R5 팀 데이터 LLM 튜닝 | 학습·검증 자료, Colab 노트북, GGUF, Jetson 전후 평가가 있습니다. 원본 데이터 생성 과정과 어댑터 보관 상태를 정리하고 제출 자료의 링크를 확인합니다. |
| R6 강좌 기술 적용 설명 | 11주차 Serial은 Uno와 HX711, 13주차 Function Calling은 Qwen 도구 호출·Python 검증, 14주차 Fine-tuning은 팀 데이터와 GGUF 평가에 적용했습니다. YOLO 온디바이스 최적화에는 TensorRT FP16을 사용합니다. |

| 평가 | 진행 상태 |
| --- | --- |
| E1 구현 | 실물 입력부터 DB 저장까지 확인했습니다. LED 연동 후 센서→판정→실물 출력의 전체 지연, 메모리, 실제 시연 모델의 정밀도 비교를 남깁니다. |
| E2 튜닝 | 동일 192문항의 전후 비교와 데이터·Colab 자료를 확보했습니다. 평가셋, 실행 설정, 오승인과 Python 차단 사례를 함께 제출합니다. |
| E3 라이브 시연 | 개별 USB 실물 검수와 통합 모의 검수를 확인했습니다. 품목 전체, 무게 불일치, 대여→반납을 실제 장비에서 연속 리허설합니다. |
| E4 강좌 활용 | Serial, Function Calling, Fine-tuning, TensorRT의 적용 지점을 가이드에 표시했습니다. 발표 자료에도 구현과 효과를 연결합니다. |
| E5 보고서 · E7 발표 | 최종 보고서, 시연 영상, 팀 역할과 기여도, 발표 및 질의응답 리허설을 팀에서 마무리합니다. |
| E6 GitHub | 이 브랜치에 소스·설치·시연·검증 방법을 정리했습니다. 제출 환경에서 릴리스 링크와 실행 절차를 다시 확인합니다. |
| B1 AI 활용 · B2 센서와 액션 | AI 활용 근거는 보고서·발표에 정리합니다. 카메라·마이크·저울 결합은 확인했고, 실물 출력 증빙은 LED·LCD 연동 후 확보합니다. |

## 5019 시연에서 사용하지 않은 모델과 파일

| 모델·파일 | 별도 용도 |
| --- | --- |
| `Qwen3-0.6B-Q8_0.gguf` 공식 기본 가중치 | 튜닝 전 기준 평가와 일반 RAG 실험 |
| `qwen3-0.6b-arduino-Q8_0.gguf`, `functiongemma-arduino-Q8_0.gguf`, `q06_*`, `fg*` GGUF | 별도 Arduino 함수 호출 수업 실습 |
| `circuitcoach-yolo26n.pt`, `circuitcoach-yolo26n.engine`과 FP32·INT8 비교 엔진 | 범용 소형 부품 탐지 벤치마크와 네 구성품 모델의 학습 시작점 |
| 체크포인트 ZIP의 `pilot/`, `pilot-small-batch/`, `reinforced/last.pt` | 보강 모델 선정 전 비교와 추가 학습 보관본 |
| `models/whisper/tiny.pt`, STT 평가용 WAV·어휘 및 비교 파일 | 음성 인식 비교 실험 |
| `eesob.pt`, `reinforced/best.pt`, ONNX, 라벨 ZIP과 Colab 노트북 | 엔진을 만들거나 학습을 재현할 때 사용합니다. 시연 추론은 위 FP16 엔진을 로드합니다. |
| `return-demo.html`, `return_demo/detection.py` | 5018 원박스·무게 불일치·누락 비교 시연 |
| `vision/web_camera.py` 단독 화면, `check_materials.py`의 5002 RAG 화면, `loan_system`의 별도 대여 화면 | 다른 진입점입니다. 5019는 `check_materials.py`의 카메라·검수 코드와 `loan_system/loan.py`의 저장 코드를 함께 사용합니다. |
| 15주차 BLE 자료, 12주차 MQTT 실습 코드, 키트 내 LED·저항·조도센서·택트스위치·점퍼선 | 수업 자료 또는 검수 범위 밖 구성품입니다. 12주차 준비물 요청은 통합 품목으로 검수합니다. |

가중치, `.venv`, 시연 SQLite, 실물 캡처·음성 원본, 생성 로그는 로컬 또는 위 릴리스에 보관합니다.
