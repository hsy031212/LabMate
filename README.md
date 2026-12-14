# LabMate

Jetson Orin Nano에서 영상·음성·무게를 함께 확인해 실습 물품의 대여·반납을 기록합니다.

[제출 브랜치 전체 ZIP](https://github.com/hsy031212/LabMate/archive/refs/heads/submission/labmate-final-2026-12-14.zip) · [평가 기준별 증빙](docs/requirements_mapping.md) · [오프라인 발표자료](submission/LabMate-Offline.pptx) · [Jetson 실물 시연 영상 (60초 MP4)](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Jetson-Demo-60s.mp4)

[기술보고서 PDF](submission/LabMate-Final-Report.pdf) · [발표자료 PPTX](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Presentation.pptx) · [발표자료 PDF](submission/LabMate_Final.pdf) · [제출 Release](https://github.com/hsy031212/LabMate/releases/tag/labmate-final-submission-2026-12-14)

보고서는 19쪽, 발표자료는 16장입니다. PPTX 16장에서 영상 화면을 클릭하면 내장된 60초 시연 영상이 재생됩니다. [별도 재생용 MP4](submission/LabMate-Jetson-Demo-60s.mp4)

## 1. 시스템 구성

검증 환경은 **Jetson Orin Nano 8 GB · JetPack 6.2.1 · Jetson Linux R36.4.4 · TensorRT 10.3 · Python 3.10**입니다.

- **거래 모델**은 Jetson의 `llama-server`에서 실행하는 Qwen3-0.6B LoRA Epoch 3 Q8_0입니다. 요청, 영상 검출값, 실측·기준 무게, PDF 준비물, 미반납 수량을 입력으로 받습니다. Python은 1차 함수 호출을 검증하고 SQLite와 Arduino Uno를 처리합니다. 2차 호출은 장부·장치 처리 결과를 받아 한국어 안내를 생성합니다.
- **전문가 모델**은 TensorRT FP16의 EESOB YOLO와 팀의 4종 구성품 YOLO입니다. 카메라 영상에서 품목·수량을 검출하며, 4종 모델은 Jetson 본체·원박스·USB 케이블·HDMI 케이블을 담당합니다. Whisper.cpp Base Q8_0은 C270 마이크의 한국어 음성을 명령 텍스트로 전사합니다.

| LLM 도구 | 역할 |
| --- | --- |
| `transaction_success` | 대여·반납 승인과 처리 품목·수량 반환 |
| `transaction_failure` | 대여·반납 거절과 누락·초과 품목 또는 실패 사유 반환 |
| `set_leds` | 초록·빨강 LED의 점등 상태 지정 |
| `set_lcd` | 1602 LCD의 판정 문구와 품목·수량 표시 |
| `set_servo` | 대여함 닫기(0°) 또는 열기(90°) |

| 장치 | 연결 위치와 핀 |
| --- | --- |
| Logitech C270 카메라·마이크 | Jetson USB · 기본 카메라 번호 `0`, ALSA 마이크 `plughw:CARD=WEBCAM,DEV=0` |
| Arduino Uno | Jetson USB 데이터 연결 · 시리얼 115200 baud |
| 로드셀·HX711 | Uno D4(DOUT), D5(SCK), 공통 GND |
| 빨강·초록 LED | Uno D6(빨강), D7(초록) |
| 1602 I²C LCD | Uno A4(SDA), A5(SCL) |
| 서보모터 | Uno D9(제어 신호) |

[LLM 도구 정의](return_demo/fc/contract.py) · [Uno 펌웨어](hardware/labmate_loan/labmate_loan.ino)

추가 구매는 로드셀 6,600원, HX711 1,700원, 아두이노 RGB LED 모듈 700원, 상판 목재 2,000원으로 합계 **11,000원**입니다. [구매 내역 표](submission/LabMate-Final-Report.pdf)

## 2. 디렉터리 구조

```text
LabMate/
├── return_demo/               5020 앱, 거래 도구, 무게 기준표
├── run_return_demo.sh         5020 앱 실행
├── scripts/                   llama-server 실행
├── check_materials.py         YOLO 로드와 TensorRT 변환
├── hardware/labmate_loan/     Uno 펌웨어
├── models/                    가중치·엔진 배치
├── training/colab/            학습 노트북과 학습·검증 입력
├── benchmarks/yolo_tensorrt/  ONNX 변환·엔진 빌드·지연시간 측정
├── evaluation/                검증 스크립트와 측정 결과
└── requirements.txt           Python 의존성
```

## 3. 전문가 모델 준비

| 모델 | 저장소 루트 기준 배치 경로 | 다운로드 |
| --- | --- | --- |
| EESOB YOLO | `models/eesob.pt` | [EESOB 가중치](https://raw.githubusercontent.com/yacin-hamdi/yolo-raspberrypi/7e14442337b56456f1452251fca3d3428cd6a933/eesob_yolo/models/eesob.pt) |
| 4종 구성품 YOLO | `models/return-components-fp16.pt` | [구성품 가중치 ZIP](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-yolo-return-checkpoints.zip)의 `reinforced/best.pt` |
| Whisper.cpp Base Q8_0 | `models/whisper/ggml-base-q8_0.bin` | [Whisper 모델 파일](https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base-q8_0.bin) |

5절의 Python 환경을 준비한 뒤 Jetson 저장소 루트에서 실행합니다. 변환 코드는 각 `.pt`를 640×640·batch 1·opset 18의 ONNX로 내보냅니다. 이어서 `trtexec --fp16`으로 `models/eesob.engine`과 `models/return-components-fp16.engine`을 빌드하고 클래스 정보를 추가합니다. [변환 코드](check_materials.py#L120-L139)

```bash
.venv/bin/python - <<'PY'
from check_materials import load_inference_model

load_inference_model("eesob.pt", "cuda:0")
load_inference_model("return-components-fp16.pt", "cuda:0")
PY
```

## 4. LLM Fine-tuning (Colab)

| 용도 | Colab 노트북 | 입력 |
| --- | --- | --- |
| 발표 모델의 2+1에폭 실행 | [실행 노트북](training/colab/epoch3_execution.ipynb) · [Colab에서 열기](https://colab.research.google.com/github/hsy031212/LabMate/blob/7dbf033d1c31939c92de2aa17f2a6e0488fe10fb/training/colab/epoch3_execution.ipynb) | [실행 원본 ZIP](training/colab/epoch3_inputs.zip) |
| 2에폭 재현 | [재현용 노트북](training/colab/fine_tuning_colab.ipynb) | [재현용 ZIP](training/colab/colab_inputs.zip) |

각 ZIP은 학습 1,843건과 검증 209건입니다. 빌리기·반납하기, 품목 누락·수량 초과·무게 오류 등 요청과 센서·장부 조건을 정답 `tool_calls`와 짝지었습니다. 공개 재현 입력에서 2,052건을 재생성해 원래 라벨과 모두 일치했고, 전체 입력의 학습·검증 간 중복은 0건입니다. [라벨 검증 원본](evaluation/raw/final-2026-12-14/review.MsDWlZ/training-audit/dataset-audit.json)

실행 원본은 T4 FP16에서 2에폭(232 step)을 학습한 뒤 해당 어댑터를 불러 1에폭(116 step)을 더 학습했습니다. 출력을 확인할 셀과 팀 보관본·Jetson 배포본·제출 ZIP의 GGUF 해시는 증빙에 있습니다. [Colab 실행 증빙](training/colab/epoch3-run-evidence.md)

1. Colab에서 T4 GPU를 선택합니다. 실행 원본 ZIP을 받은 뒤 `colab_inputs.zip`으로 이름을 바꾸어 첫 코드 셀에서 업로드합니다.
2. 위에서부터 실행해 데이터 검사, 학습 전 평가, 2+1에폭 LoRA 학습과 평가, Q8_0 변환을 진행합니다.
3. Colab 파일 패널의 `/content/labmate_fc/output/qwen3-0.6b-labmate-loans-epoch3-Q8_0.gguf`를 다운로드합니다.
4. 5절의 Jetson 디렉터리를 준비하고 SSH 사용자와 주소를 지정해 파일을 전송합니다.

   ```bash
   jetson_target=jetson@JETSON_HOST
   scp ~/Downloads/qwen3-0.6b-labmate-loans-epoch3-Q8_0.gguf \
     "$jetson_target:LabMate-5020/models/transactions/LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf"
   ```

## 5. Jetson 환경 설치

JetPack의 TensorRT, Docker의 NVIDIA 런타임과 마이크 입력용 ALSA를 사용합니다. Jetson에서 다음 명령을 실행합니다.

```bash
git clone --branch submission/labmate-final-2026-12-14 --single-branch https://github.com/hsy031212/LabMate.git ~/LabMate-5020
cd ~/LabMate-5020
sudo apt install git curl unzip python3.10-venv python3-libnvinfer libnvinfer-bin alsa-utils
python3.10 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-deps --index-url https://pypi.jetson-ai-lab.io/jp6/cu126 torch==2.8.0 torchvision==0.23.0
.venv/bin/python -m pip install -r requirements.txt pywhispercpp==1.5.1
mkdir -p models/transactions models/whisper
```

| GGUF | 저장소 루트 기준 배치 경로 | 다운로드 |
| --- | --- | --- |
| 발표용 거래 모델 | `models/transactions/LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf` | [Epoch 3 GGUF ZIP](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Transaction-Model-Q8_0.zip) |
| 비교용 거래 모델 | `models/Qwen3-1.7B-Q4_K_M.gguf` | [Qwen3-1.7B Q4_K_M](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/resolve/daeb8e2d528a760970442092f6bf1e55c3b659eb/Qwen3-1.7B-Q4_K_M.gguf) |
| 준비물 조회용 기본 모델 | `models/Qwen3-0.6B-Q8_0.gguf` | [Qwen3-0.6B Q8_0](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/Qwen3-0.6B-Q8_0.gguf) |

3절의 전문가 모델을 준비하고 두 거래용 GGUF를 표의 위치에 둡니다. Colab에서 직접 만든 GGUF로 실행할 때도 표의 거래 모델 경로와 파일명을 사용합니다. 준비물 조회에는 표의 기본 모델 또는 팀의 `models/qwen3-0.6b-labmate-Q8_0.gguf`를 사용합니다.

실행 스크립트는 NVIDIA 컨테이너에서 `llama-server`를 구동하고 `127.0.0.1:8082`로 연결합니다. 주요 옵션은 `--models-preset /models/presets.ini --models-max 1 --jinja --parallel 1 --batch-size 256 --ubatch-size 64 --cache-ram 0 --sleep-idle-seconds 30`이며, 발표 거래 모델의 프리셋은 컨텍스트 4,096, `n-gpu-layers = 99`, `reasoning-budget = 0`입니다. [서버 스크립트](scripts/run-transaction-models.sh) · [모델 프리셋](return_demo/fc/transaction-models.ini)

Arduino IDE에서 `HX711 Arduino Library@0.7.5`, `hd44780@1.3.2`, `Servo@1.3.0`을 설치해 [발표용 스케치](hardware/labmate_loan/labmate_loan.ino)를 Uno에 올리고 C270과 Uno를 USB로 연결합니다.

인터넷을 분리해 시연할 때는 먼저 Docker 이미지와 모델을 내려받습니다.

```bash
docker pull ghcr.io/nvidia-ai-iot/llama_cpp:r36.4-tegra-aarch64-cu126-22.04
echo '4aa0faf84e54b4d331b21c45408f0f2f5043b5e44f9c2932ab9c0126f0701978  models/transactions/LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf' | sha256sum -c
```

## 6. 실행 방법

Jetson의 저장소 루트에서 `llama-server`를 먼저 시작합니다. 상태 확인에 성공하면 5020 앱을 실행하고 앱이 YOLO 엔진과 Whisper를 로드합니다.

```bash
bash scripts/run-transaction-models.sh &&
  curl --retry 20 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8082/health &&
  ./run_return_demo.sh --function-calling --weight-db return_demo/weight-db.json
```

브라우저에서 <http://127.0.0.1:5020>을 엽니다. 원격 접속 시 5020 포트를 전달합니다. 화면에서 카메라와 Uno를 확인하고, 빈 상판에서 영점을 맞춘 뒤 검수 영역을 지정합니다. 장치가 다르면 `--camera`, `--mic`, `--serial-port`를 지정합니다. [5020 화면 사용법](return_demo/README.md#최종-발표-시연--labmate-실습-물품-대여반납)

시연 전 **LCD 점검**을 누르고 실제 두 줄에 `LabMate`와 `LCD Check`가 표시되는지 확인합니다. 거래 중 LCD 오류가 나면 앱은 표시 명령만 한 번 더 전송합니다. 그래도 실패하면 **대여·반납 내역**에서 거래를 확인하고 **LCD 다시 표시**를 누릅니다. 거래를 다시 요청하면 중복 기록될 수 있습니다. [LCD 점검 및 장부 확인](return_demo/README.md#장부와-장치-재현-시험)

오프라인 검증은 앱과 컨테이너의 네트워크를 루프백으로 제한합니다. 릴리스의 모델 ZIP에는 Epoch 3 거래 모델이 들어 있습니다. 기본·비교 모델과 3절의 전문가 모델은 따로 준비합니다. [오프라인 실행·연결 확인](return_demo/README.md#인터넷-경로를-제거한-5020-실행)

보고서에 적힌 버전은 당시의 기록입니다. 12월 14일 최초 릴리스는 [cc41e9c](https://github.com/hsy031212/LabMate/commit/cc41e9ca274a6f138e44edec4264588bf075dd6a), 공개 코드 대조 기준은 [24c396d](https://github.com/hsy031212/LabMate/commit/24c396d14d2a7c4b6b31a3d2dd7527ff8eaf54ca), Jetson 실행 기준은 [3203246](https://github.com/hsy031212/LabMate/commit/3203246e7652ac819ac6cef4d67e1ef05fed7f02)입니다. [기술보고서](submission/LabMate-Final-Report.pdf)와 [최종 발표자료](submission/LabMate_Final.pdf)는 제출 브랜치에서 볼 수 있습니다. 이후 추가한 LCD 재시도·점검 기능은 모의 Uno에서 검증했습니다.

## 7. 검증 방법

같은 대여자 정보로 아래 순서대로 진행합니다. Uno 1개의 기준 무게는 26.20 ± 3.00 g입니다. 거래 판정 뒤의 도구 호출은 `set_leds` → `set_lcd` → `set_servo` 순서입니다. [무게 기준표](return_demo/weight-db.json)

| 센서 조건·명령 | 전문가 모델 결과 | 최종 판정 | 기대 장치·장부 동작 |
| --- | --- | --- | --- |
| Uno 1개, 정상 무게 · “아두이노 우노 한 개 대여할게요” | YOLO Uno 1개 | `transaction_success` | 초록 LED, 대여 승인 LCD, 서보 90° · 미반납 0→1 |
| 빈 상판 · 같은 대여 요청 | YOLO Uno 0개 | `transaction_failure` | 빨강 LED, 거절 LCD, 서보 0° · 미반납 1 유지 |
| Uno 1개 · “아두이노 우노 두 개 대여할게요” | YOLO Uno 1개로 수량 부족 | `transaction_failure` | 빨강 LED, 거절 LCD, 서보 0° · 미반납 1 유지 |
| Uno 1개, 허용 범위보다 무거운 상태 · “아두이노 우노 한 개 반납할게요” | YOLO Uno 1개, HX711 과중 | `transaction_failure` | 빨강 LED, 거절 LCD, 서보 0° · 미반납 1 유지 |
| Uno 1개, 정상 무게 · 같은 반납 요청 | YOLO Uno 1개 | `transaction_success` | 초록 LED, 반납 승인 LCD, 서보 90° · 미반납 1→0 |

Qwen이 승인한 거래도 앱에서 검출 수량과 실측 무게를 확인한 뒤 저장합니다. **LLM 입출력 내역**의 제안과 **판정 결과**의 최종 함수·장치 응답을 대조합니다. [장부·장치 시험 절차](return_demo/README.md#장부와-장치-재현-시험)

### 2차 안내 회귀 시험과 장부 재생

```bash
.venv/bin/python -B -m unittest evaluation.final_validation.test_guidance evaluation.final_validation.test_lcd
.venv/bin/python -B -m evaluation.final_validation.replay_physical \
  evaluation/raw/final-2026-12-13/physical-offline-02/physical-transactions.jsonl \
  /tmp/labmate-replay-25.json
```

2차 안내 15건과 LCD·거래 처리 8건을 시험합니다. 실물 기록 재생은 기존 Qwen 응답을 임시 SQLite와 모의 Uno에 적용합니다. 현재 코드에서 `ledger_correct=25`, `false_saves=0`을 확인했습니다. [재현 코드](evaluation/final_validation/replay_physical.py) · [LCD 오류 시험](evaluation/final_validation/test_lcd.py)

### LLM 학습 효과와 배포 판정

| 시험 | 평가 조건과 채점 기준 | 결과 |
| --- | --- | --- |
| Jetson 배포 검증 30문항 | Q8_0 기본 모델과 Epoch 3을 실제 Jetson에서 순차 실행. 카메라 검출값·무게·장부 조건 고정, 시험용 SQLite·모의 Uno, 2차 안내 도입 전. 1차 판정 함수명·인자 일치 채점 | 기본 **0/30 (0%)** → Epoch 3 **16/30 (53.33%)**. 당시 비정상 15건 중 10건 오저장 |
| Colab 학습 검증 42문항 | 검증 분할 209건에서 같은 42건을 선정. T4 FP16에서 전체 함수명·인자·호출 순서 일치 채점 | 학습 전 **2/42 (4.8%)** → 2에폭 **21/42 (50.0%)** → 3에폭 **24/42 (57.1%)** |

학습 효과는 Colab 42문항, 배포 모델의 1차 판정은 Jetson 30문항으로 평가합니다. 실제 장치·2차 안내는 아래 실물 시험에서 확인했습니다. [Jetson 30문항 원본](evaluation/raw/final-2026-12-13/paired-complete/paired-analysis.json) · [Colab 실행 증빙](training/colab/epoch3-run-evidence.md)

### STT와 실물 시험

| 시험 | 확인 결과 |
| --- | --- |
| 한국어 STT 독립 CLI 24건 | 같은 WAV에서 CER **22.76% → 15.17%** |
| 5020 웹 STT 재평가 24건 | CER **17.24%**, 전사 중앙값 **3.540초**, 품목 단서 18/18 |
| 12월 13일 실물 텍스트 25건 · 2차 안내 도입 전 | 정상 승인 10/10, 전체 판정 15/25, 오저장 10건. Uno 응답 반영 HTTP p50 4.292초 / p95 8.830초. 평균 VDD_IN **15.33 W**(요청 381표본), **15.28 W**(대기 포함 468표본) |
| 12월 14일 오전 실물 음성 3건 · 2차 안내 도입 전 | 전사 시작 관측부터 Uno 응답을 반영한 앱 결과까지 **7.997 / 9.473 / 7.156초**. 미반납 0→1→1→0, RAM 피크 5,061 MB, 평균 VDD_IN 12.89 W |
| 12월 14일 유사 질량 실물 | 초음파 센서 허용 범위 5.43~11.43 g에 든 10.39 g 서보모터. 무게 단독 승인, 카메라·융합 및 실제 Qwen 거절, 장부 저장 0건. 반환 사유는 `weight_mismatch`, 실제 원인은 품목 불일치 |
| 12월 14일 보완판 실물 12건 · 2차 안내 도입 후 | 장부·서보 기대 일치 11/12, 오저장 0건, LED·서보 응답 각각 12/12, LCD 7/12. 녹음·전사 제외, Uno 응답과 2차 안내까지 5.72~8.68초, 중앙값 6.955초. 대기 포함 RAM 피크 5,718 MB, 평균 VDD_IN 8.43 W |

12건 중 1건에서는 우노 한 개(26.35 g)를 올렸지만 모델이 정상 대여를 거절했습니다. 이후 요청의 ‘우노’를 ‘아두이노 우노’로 풀어 모델에 전달하고, 화면에도 정식 명칭으로 대여·반납 예시를 넣었습니다. Jetson에서 같은 입력을 임시 장부와 모의 Uno로 다시 시험했을 때 정상 대여는 승인됐습니다. 한 개를 올리고 두 개를 요청했을 때는 모델의 승인을 앱이 수량 부족으로 차단했습니다. [두 요청의 비교 기록](evaluation/raw/final-2026-12-14/post-guidance/uno-name-check.json)

LCD 오류 5건은 쓰기 실패 1건과 버스 신호가 LOW로 유지된 4건입니다. 새 재시도 기능의 실물 성공률은 아직 측정하지 않았습니다.

[웹 STT 원본](evaluation/outputs/final-performance-20261213/stt-web-f/summary.json) · [실물 텍스트 25건](evaluation/raw/final-2026-12-13/physical-offline-02/physical-summary.json) · [음성 시연 3건](evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/voice-audit.json) · [유사 질량 실험](evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/servo-similar-mass-audit.json) · [보완판 12건](evaluation/raw/final-2026-12-14/post-guidance/physical-12.json) · [보완판 자원·LCD](evaluation/raw/final-2026-12-14/post-guidance/lcd-and-resources.json) · [보고서 §9·§12](submission/LabMate-Final-Report.pdf)

**FP32·FP16·INT8 지연시간.** Jetson의 저장소 루트에서 EESOB 가중치와 보정 이미지 500장, 독립 검증 이미지 60장을 사용합니다. 스크립트는 동일 ONNX에서 정밀도별 엔진을 만들고, INT8은 TensorRT PTQ 보정을 적용합니다. [벤치마크 스크립트](benchmarks/yolo_tensorrt/benchmark.py)

```bash
bench_inputs=$(mktemp -d)
curl -fL --retry 2 https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-yolo-calibration-data.zip \
  -o "$bench_inputs/calibration.zip"
unzip -q "$bench_inputs/calibration.zip" -d "$bench_inputs"

.venv/bin/python benchmarks/yolo_tensorrt/benchmark.py \
  --weights models/eesob.pt \
  --image "$bench_inputs/validation/images/V04_B01_P01/V04_B01_P01.jpg" \
  --check-image "$bench_inputs/validation/images/V04_B01_P02/V04_B01_P02.jpg" \
  --calibration-dir "$bench_inputs/calibration/images" \
  --validation-manifest "$bench_inputs/validation_manifest.json" \
  --workspace-mib 128 --builder-level 0 --conf 0.40 --iou 0.70
```

결과는 `benchmarks/yolo_tensorrt/runs/<실행 ID>/summary.csv`에 저장됩니다. 640×640·batch 1·고정 입력에서 GPU Compute Time을 3회 측정했습니다. 아래 값은 회차별 중앙값과 p95의 3회 중앙값입니다. [정밀도별 집계 CSV](evaluation/outputs/final-performance-20261213/yolo-comparison.csv)

| EESOB 정밀도 | GPU 지연 중앙값 | GPU 지연 p95 | 수량 완전 일치 |
| --- | ---: | ---: | ---: |
| FP32 | 11.260 ms | 14.846 ms | 25/60 |
| FP16 | 6.859 ms | 10.920 ms | 25/60 |
| INT8 PTQ | 6.036 ms | 10.040 ms | 24/60 |

모델 선정은 같은 60장의 TensorRT FP32에서 CircuitCoach 12/60, EESOB 25/60을 확인했습니다. 배포 EESOB FP16 엔진은 별도 측정에서 25/60, GPU 중앙값 9.645 ms였습니다. [모델별 원본 CSV](evaluation/outputs/final-performance-20261213/yolo-comparison.csv)

## 8. 팀원 및 역할

| 3조 팀원 | 주 담당 | 기여도 |
| --- | --- | ---: |
| 김선혁 | 검수 상판·HX711 제작 및 보정, 거래 데이터셋 구축, 실물·회귀 시험 | 34% |
| 정영준 | 5020 웹 앱, Whisper·Qwen·Uno 연동, 함수 호출·장치 응답 검증 | 33% |
| 홍서연 | 한국어 STT 설계·독립 평가, RAG, 초기 카메라 대시보드 | 33% |

팀원 전원이 역할과 기여도에 동의했습니다. [평가 기준별 증빙](docs/requirements_mapping.md) · [AI 도구 활용 기록](docs/ai_usage.md)
