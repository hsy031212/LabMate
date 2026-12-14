# LabMate 검수대 시연

제출판은 5020에서 음성·카메라·저울을 입력으로 받아 대여와 반납을 처리합니다. 브라우저에서 1차 Qwen 판정, 실행 결과, 2차 안내와 미반납 수량을 확인합니다.

## 최종 발표 시연 · LabMate 실습 물품 대여·반납

저장소 루트에서 모델 서버와 앱을 차례로 실행합니다. [Jetson 준비](#jetson에서-5020-준비)

```bash
bash scripts/run-transaction-models.sh
curl --retry 20 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8082/health
./run_return_demo.sh --function-calling --weight-db return_demo/weight-db.json
```

<http://127.0.0.1:5020>을 엽니다. VS Code Remote SSH에서는 **포트** 탭으로 `5020`을 전달합니다. 카메라·마이크·Uno를 사용하는 다른 시연을 종료하고 이 화면을 실행합니다.

거래 모델 ID는 `labmate-qwen3-loans`입니다. `8082`는 거래 모델 두 개와 준비물 조회 모델을 등록합니다. 거래 서버에 조회 모델이 없으면 `8081`을 사용합니다. `--server`로 별도 조회 서버를 지정할 수 있습니다.

**시연 설정**에서 다음 요청에 사용할 대여·반납 판정 모델을 선택합니다. `8082`는 한 번에 모델 하나를 로드하고, 30초 동안 요청이 없으면 해당 모델의 메모리를 반환합니다. 모델을 전환하거나 대기 후 첫 요청을 보내면 로딩 시간이 추가됩니다.

1. 상판을 비우고 **빈 저울 영점 맞추기**를 누릅니다. 화면에 안정된 무게가 표시되면 물품을 올립니다. **검수 영역 지정**을 눌러 영상에서 저울 상판을 드래그하세요. 상자 무게도 잴 때는 부품이 카메라에 보이도록 놓고 **키트 상자도 함께 계량**을 선택합니다.
2. 조 번호·학번·이름을 입력한 뒤 **음성 녹음**을 누릅니다. 품목·수량과 요청을 말하고 **녹음 끝내기**를 누르면 전사와 판정이 이어집니다. 키보드 요청은 입력 칸에서 Enter로 보냅니다. **대여·반납 내역**은 해당 계정의 장부 기록을 대여와 반납으로 나누어 조·학번·이름·날짜·품목·수량을 한 건씩 보여 줍니다.
3. **판정 결과**에는 Qwen의 거래 판단과 검수·장부·장치 적용 상태가 표시됩니다. 실습 자료를 조회하거나 주차별 준비물로 거래하면 **PDF 검색 근거**에서 파일명, 페이지, 추출한 텍스트의 줄 번호와 발췌문을 확인할 수 있습니다. **LLM 입출력 내역**은 보낸 메시지와 받은 응답을 두 칸으로 보여 줍니다.

Uno LCD는 시작할 때 `LabMate`를 표시합니다. 거래 시 모델에 `Loan Approved`, `Loan Denied`, `Return Approved`, `Return Denied`와 `Servo*2` 같은 표기를 안내합니다. LCD에 실제 표시되는 값은 Qwen의 `set_lcd`에 담긴 문구와 품목·수량입니다. Uno는 한 줄에 최대 16자의 ASCII를 받습니다.

거래 모델에 학습 예제의 `user_command`, `yolo`, `weight_sensor`, `weight_db`, `RAG_list`, `loan_db` 여섯 필드를 보냅니다. 모델에 보내는 요청의 ‘우노’를 ‘아두이노 우노’로 맞추고, 브라우저와 증빙 로그에는 사용자가 말하거나 입력한 문장도 남깁니다. llama.cpp의 모델 채팅 템플릿으로 프롬프트를 만든 뒤 Qwen의 판정·LED·LCD·서보 호출을 받습니다. 함수 구성이 잘못된 응답은 **판정 결과**에서 원문을 확인할 수 있습니다.

브라우저에서 입력한 대여자 정보는 Jetson이 장부를 검색하거나 기록할 때 사용합니다. Qwen에는 그 사람의 미반납 품목과 수량만 `loan_db`로 보냅니다. 직접 물품 명령의 `RAG_list`는 `[]`이며, 주차를 지정한 거래에는 실습 자료의 준비물 중 무게 DB에 등록된 품목을 보냅니다. Jetson은 Qwen이 승인한 거래의 카메라 검출 품목·수량과 안정된 실측 무게를 기준표에 대조합니다. 검사를 통과하면 SQLite를 갱신하고 장치 응답을 확인합니다. 2차 호출은 SQLite·Uno 응답과 오류를 받아 사용자 안내를 작성합니다. 브라우저와 로그에서 두 호출, 최종 거래와 장치 결과를 확인할 수 있습니다.

`11주차 물품 빌릴게`는 RAG 준비물 목록을 거래 모델에 함께 보냅니다. `11주차 필요한 물품 알려줘`는 기존 RAG의 답변을 표시합니다. `문 닫아줘`는 서보 0도 함수를 호출합니다. 승인된 거래는 이 실행에 생성한 시연 SQLite에 기록합니다. 기존 장부를 사용하려면 `--loan-db /경로/loans.sqlite3`를 지정합니다.

위 명령은 12월 13일 검증에서 사용한 품목별 기준 무게와 허용 오차를 읽습니다. 검수대나 물품 구성이 바뀌면 해당 장비의 기준 JSON을 `--weight-db`에 지정합니다. [검증용 중량 기준표](weight-db.json)

### Jetson에서 5020 준비

검증 환경은 Jetson Orin Nano의 JetPack 6.2.1 계열, Python 3.10, NVIDIA Docker runtime입니다. C270과 Uno는 USB로 연결합니다. C270 카메라의 기본 번호는 `0`이고 마이크 기본값은 `plughw:CARD=WEBCAM,DEV=0`입니다. 다른 장치를 쓸 때는 `--camera`, `--mic`, `--serial-port`를 지정합니다.

```bash
python3.10 -m venv .venv
.venv/bin/python -m pip install --no-deps --index-url https://pypi.jetson-ai-lab.io/jp6/cu126 torch==2.8.0 torchvision==0.23.0
.venv/bin/python -m pip install -r requirements.txt pywhispercpp==1.5.1
```

| 저장소 루트 기준 경로 | 파일 준비 |
| --- | --- |
| `models/transactions/LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf` | [배포 Epoch 3 GGUF ZIP](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Transaction-Model-Q8_0.zip)을 풀고 GGUF를 이 경로에 복사합니다. SHA-256은 `4aa0faf84e54b4d331b21c45408f0f2f5043b5e44f9c2932ab9c0126f0701978`입니다. |
| `models/Qwen3-1.7B-Q4_K_M.gguf` | `8082`의 비교 모델입니다. 팀이 검증한 GGUF를 같은 파일명으로 둡니다. |
| `models/qwen3-0.6b-labmate-Q8_0.gguf` | 준비물 조회용 GGUF입니다. `models/Qwen3-0.6B-Q8_0.gguf` 또는 `LABMATE_MODEL`로 파일명을 지정할 수 있습니다. |
| `models/eesob.engine`, `models/return-components-fp16.engine` | 카메라용 TensorRT FP16 엔진입니다. [가중치 받기 및 Jetson에서 변환](../docs/final-demo.md#jetson에서-준비하고-실행하기) |
| `models/whisper/ggml-base-q8_0.bin` | 검증에 사용한 한국어 전사 모델입니다. SHA-256은 `c577b9a86e7e048a0b7eada054f4dd79a56bbfa911fbdacf900ac5b567cbb7d9`입니다. [Whisper.cpp 모델 파일](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base-q8_0.bin) |

Uno에 발표용 스케치를 올립니다. HX711은 DOUT D4·SCK D5, LED는 D7(초록)·D6(빨강), LCD는 SDA A4·SCL A5, 서보는 D9에 연결합니다. 검증 때 사용한 스케치 라이브러리는 `HX711 Arduino Library@0.7.5`, `hd44780@1.3.2`, `Servo@1.3.0`입니다. [Uno 스케치](../hardware/labmate_loan/labmate_loan.ino)

### 인터넷 경로를 제거한 5020 실행

평가에 사용한 Jetson에는 `ghcr.io/nvidia-ai-iot/llama_cpp:r36.4-tegra-aarch64-cu126-22.04` Docker 이미지와 모델을 미리 준비했습니다. 아래 실행에는 Linux 사용자 네임스페이스와 NVIDIA 컨테이너 런타임이 필요합니다. 릴리스의 모델 ZIP에서 Epoch 3 GGUF를 꺼내 위 표의 경로에 둡니다. [기본·비교 모델](../README.md#5-jetson-환경-설치)과 [Whisper 및 YOLO 엔진](../README.md#3-전문가-모델-준비)은 따로 준비합니다. 준비물 조회 전용 GGUF가 없으면 기본 Qwen3-0.6B를 사용합니다. 카메라·Uno·마이크 번호는 장치에 맞춰 지정합니다.

```bash
evidence_dir=$(mktemp -d /tmp/labmate-offline.XXXXXX)
LABMATE_EVAL_LIVE=1 LABMATE_EVAL_MODELS="$PWD/models" \
  LABMATE_EVAL_BASE="$PWD/models/Qwen3-0.6B-Q8_0.gguf" \
  bash evaluation/final_validation/run_offline.sh "$evidence_dir" \
  --camera 0 --serial-port /dev/ttyACM0 --mic plughw:CARD=WEBCAM,DEV=0 \
  --weight-db return_demo/weight-db.json
```

브라우저에서 <http://127.0.0.1:5020>을 열고, 별도 터미널에서 `curl -fsS http://127.0.0.1:5020/api/state`로 `camera`, `detector`, `voice_status`, `scale.connected`를 확인합니다. 명령을 실행한 폴더의 `app-network.txt`와 `container-network.txt`에서는 양쪽 모두 `lo`만 있고 컨테이너가 `none` 모드로 시작했는지 확인합니다. `tegrastats.log`에는 거래 중 RAM·전력 표본이 남습니다. 앱 종료는 실행 터미널에서 Ctrl+C를 누릅니다.

### 장부와 장치 재현 시험

| 상판과 요청 | 기대 결과 | Uno와 장부 |
| --- | --- | --- |
| Uno 1개, ‘아두이노 우노 한 개 대여할게요’ | 승인 | 초록, `Loan Approved`, 90° · 미반납 0→1 |
| 빈 상판, 같은 대여 요청 | 거절 | 빨강, 거절 문구, 0° · 미반납 1 유지 |
| Uno 1개, ‘아두이노 우노 두 개 대여할게요’ | 수량 부족으로 차단 | 빨강, 거절 문구, 0° · 미반납 1 유지 |
| Uno 1개와 추가 무게, Uno 1개 반납 | 허용 질량 밖에서 차단 | 빨강, 거절 문구, 0° · 미반납 1 유지 |
| Uno 1개, ‘아두이노 우노 한 개 반납할게요’ | 승인 | 초록, `Return Approved`, 90° · 미반납 1→0 |

**시연 전** 빈 상판에서 영점을 잡고 **LCD 점검**을 누릅니다. 응답이 `OK LCD DISPLAY`인지, 실제 두 줄에 `LabMate`와 `LCD Check`가 나타나는지 확인합니다. 우노 대여·반납 예시 버튼은 정식 품목명을 입력합니다.

**거래 중** 판정 결과의 장부와 Uno 응답을 실제 LCD·LED·문에 대조합니다. Uno가 LCD 쓰기·연결 오류를 명시하면 0.15초 뒤 LCD 명령만 한 번 다시 보냅니다. 응답이 없거나 Uno가 재시작하면 자동 재시도를 중단합니다. 첫 시도 오류는 실행 로그의 `hardware.lcd_failures`에 남습니다.

**표시가 계속 실패하면** 장부의 기록 여부부터 확인합니다. `ERR LCD_BUS_LOW`가 계속되면 전원을 끄고 SDA/A4, SCL/A5, VCC와 GND 연결을 확인합니다. Uno를 다시 연결한 뒤 빈 상판에서 영점을 다시 잡습니다. **LCD 다시 표시**는 현재 거래에서 놓친 두 줄만 다시 보냅니다. 장부·LED·서보와 거래 당시 기록은 그대로 유지합니다. 결과가 바뀌었으면 최근 장부를 확인하고 새 거래가 필요할 때만 요청합니다.

카메라·모델·Uno 없이 거래 및 안내 회귀 시험을 실행할 수 있습니다. 이 경우 새 가상환경에 Flask 3.1.3과 pyserial 3.5로 충분합니다.

```bash
.venv/bin/python -B -m unittest -v evaluation.final_validation.test_guidance evaluation.final_validation.test_lcd
```

### 학습 검토 로그

시연을 시작하면 실행 폴더의 `training/run.json`을 생성합니다. **실행** 요청마다 같은 폴더에 별도 JSON이 생깁니다. 선택 모델, 카메라 검출과 저울 입력, Qwen 채팅 요청·응답, 장부 저장 결과와 실패 이유를 확인할 수 있습니다. 대표자·학번·조 번호는 학습용 값으로 바꿉니다.

학습에 사용할 후보는 `model_calls[].request.messages`와 `model_calls[].response.message`에서 확인합니다. `review_status`는 사람 검토 상태이고, `result.ledger_saved`는 실제 장부에 기록했는지를 나타냅니다.

### 단일 품목 대여·반납 테스트

함수 호출 앱의 실행 경로와 Qwen을 사용해 품목별 1개·2개 대여와 반납을 재현합니다. 테스트는 임시 장부에 별도 대여자를 만들고 Qwen 응답, 저장 결과, 미반납 수량을 확인합니다. 보유 수량 초과, 다른 사람의 대여 기록, 무게 불일치, 감지 누락·초과도 검증합니다.

```bash
mkdir -p evaluation/outputs
set -o pipefail
.venv/bin/python -B -u -m return_demo.fc.evaluate --weight-db return_demo/weight-db.json \
  | tee evaluation/outputs/transaction-test.jsonl
```

`--items usb_cable breadboard_medium --omit-negatives`를 붙이면 두 품목의 정상 대여·반납만 실행합니다. `--captures`에 품목 키별 `grams` 기록이 있는 JSON을 지정하면 1개 시나리오에 실측값을 사용합니다. 카메라 박스와 Arduino는 테스트에서 재현합니다. 실물 확인 시에는 상판 중앙에 한 종류만 놓고 검출 수량과 안정 무게를 확인합니다. 복수 실물이 없는 품목의 2개 거래는 재현 결과로 기록합니다.

## 12월 12일 통합 대여·반납 시연 (5019)

[5019 장치와 모델 준비](../docs/final-demo.md)

```bash
docker start labmate_llm  # Qwen 서버가 멈춘 경우
./run_return_demo.sh --weekly
```

Jetson에서 <http://127.0.0.1:5019>를 엽니다. VS Code Remote SSH에서는 **포트** 탭으로 `5019`를 전달합니다. 원박스 시연과 통합 시연은 C270과 저울을 공유하므로 실행할 모드 하나를 엽니다.

1. **마이크 녹음**을 눌러 “11~14주차 준비물을 반납합니다”, “HDMI 케이블 한 개를 반납합니다”, 또는 “USB 케이블 한 개를 대여합니다”라고 말합니다. 전사 문장을 직접 입력하거나 고쳐서 적용할 수도 있습니다.
2. 빈 상판에서 영점을 잡고 Jetson 원박스, 본체, 부품 키트, HDMI 케이블, USB 케이블을 한 번에 하나씩 올립니다. 주변 장비가 보이면 **검수 영역 선택**으로 저울 상판을 지정합니다.
3. 카메라와 개별 무게 확인을 마친 품목에는 **확인됨**이 표시됩니다. 확인된 품목을 내린 뒤 다음 품목을 올립니다. 같은 품목을 다시 올려도 누적 수량은 1개입니다.
4. 키트 상자에는 브레드보드, 초음파 센서, Uno, 서보모터만 담습니다. 각 종류가 한 개라도 보이면 키트 구성품에 확인 상태로 기록하며, 무게는 상자와 내용물을 함께 측정합니다.
5. **검수하고 대여** 또는 **검수하고 반납**을 누릅니다. 가능 판정이 뜨면 마이크가 다시 켜집니다. 조·학번·이름을 말하거나 직접 입력해 확인합니다. 대여 등록 시 명단에 추가되고 반납 완료 시 남은 품목이 없는 대여자는 명단에서 사라집니다. **판정 근거와 함수 호출**에서 Qwen 제안과 SQLite 저장 결과를 확인합니다.

첫 거래 저장 전에는 요청 종류에 따라 기존 대여가 있는 장부 또는 빈 대여 장부를 사용합니다. 기존 대여분을 바로 반납할 때의 예시 정보는 **1조 · 2026000000 · 시연학생**입니다. 첫 거래가 저장되면 해당 장부의 대여와 반납을 이어서 진행합니다. 품목별 시연 재고는 한 개입니다.

원박스 368.88 g, 본체 302.40 g, 키트 383.12 g, HDMI 46.53 g, 대체 USB 케이블 36.38 g을 기준으로 검사합니다. 본체는 케이블 연결 상태에서 잰 기록이므로 시연 물품의 구성이 다르면 새 기준표를 `--reference-csv`로 지정합니다. [중량 기록표](weight-references.csv)

시연 기록은 `evaluation/labmate_jetson/r2_camera_llm_return_test/weekly-*/kit/`에 저장됩니다. `item-checks.jsonl`에는 품목별 프레임과 실측 무게가, `attempts/`의 `llm_request.json`, `llm_call.json`, `app_decision.json`에는 각각 Qwen 입력, 함수 제안, 앱의 확정 결과가 남습니다.

## Jetson에서 실행

```bash
docker start labmate_llm  # 기존 Qwen 서버가 정지했을 때 실행
curl -fsS http://127.0.0.1:8081/health
./run_return_demo.sh
```

Jetson에서는 <http://127.0.0.1:5018>을 엽니다. VS Code Remote SSH에서 연결한 경우 **포트** 탭에서 Jetson의 `5018`을 전달합니다. SSH 터미널만 사용한다면 로컬 컴퓨터에서 `ssh -N -L 5018:127.0.0.1:5018 hansungai@JETSON_HOST`로 전달한 뒤 같은 주소를 엽니다.

기본값은 C270 카메라 `0`, ALSA 마이크 `plughw:CARD=WEBCAM,DEV=0`이며, `/dev/serial/by-id/`에서 이름에 Arduino가 들어 있는 장치 한 개를 찾습니다. 장치를 바꾼 경우 `--camera`, `--mic`, `--serial-port`, `--model`로 지정합니다. 기존 음성 작업 폴더는 `--speech-root`로 재사용할 수 있습니다. 반납 구성품 TensorRT 엔진은 해당 Jetson에서 [벤치마크 안내](../benchmarks/yolo_tensorrt/README.md)에 따라 준비합니다.

음성 작업 폴더의 `.venv`에 `pywhispercpp==1.5.1`을 설치하면 Whisper.cpp CPU 전사를 사용할 수 있습니다. `models/whisper/ggml-base-q8_0.bin`이 있으면 전체 음성 문맥과 한국어 실습 용어를 사용합니다. `ggml-base-q5_1.bin`을 쓰는 경우 짧은 명령은 녹음 길이에 맞춰 처리합니다. 화면에 녹음 종료부터 전사 완료까지 걸린 시간이 표시됩니다. PyTorch 방식에는 `models/whisper/base.pt`를 사용합니다. [Whisper.cpp 모델 파일](https://huggingface.co/ggerganov/whisper.cpp/tree/main)

## 다음 랜덤 시연 시작

1. 시연을 띄운 터미널에서 `Ctrl+C`를 누릅니다. 그 터미널을 사용할 수 없으면 Jetson에서 `ss -lntp 'sport = :5018'`를 실행합니다. 출력의 `pid=` 뒤 번호를 사용해 `ps -p PID -o args=`로 `return_demo.app` 프로세스인지 확인한 뒤 `kill -TERM PID`로 종료합니다.
2. 같은 `ss` 명령의 출력에서 `5018` 리스너가 사라지면 아래 명령으로 새 회차를 시작합니다. 앞 회차가 실행 중이면 스크립트는 그 회차의 주소를 표시합니다.

   ```bash
   ./run_return_demo.sh
   ```

3. <http://127.0.0.1:5018>을 새로고침하고 새 시연 순서를 확인합니다. 빈 상판에서 영점을 다시 잡습니다.

## 실물 조작

1. Uno를 USB에 연결하고 검은 상판을 비웁니다. 브라우저에서 **빈 상판 영점 잡기**를 눌러 무게가 0 g 근처인지 확인합니다. Uno를 재시작하거나 다시 연결하면 영점을 다시 잡습니다.
2. 화면 상단의 순서대로 시연을 선택하고 안내에 따라 상판에 물품을 놓습니다. **마이크 녹음**을 누른 뒤 녹음 중에 표시된 문장을 말합니다. 전사가 잘못됐을 경우 문장을 고치고 **문장 적용**을 누를 수 있으며, 화면에는 이때 입력원이 키보드로 표시됩니다.
3. **검수하고 반납**을 눌러 결과를 기다립니다. 승인 시 미반납 수량이 1개에서 0개로 바뀌고, 실패 시 1개로 유지됩니다.

원박스 위에 HDMI 케이블을 놓아 감지를 확인할 때는 케이블과 단자가 보이도록 배치합니다. 전체 영상에서 감지가 어려우면 검수대 중앙을 회색조와 좌우 반전으로 다시 검사합니다. 영상과 감지 목록은 잠깐 검출이 끊겨도 마지막으로 확인한 표시를 최대 0.5초간 유지합니다. 반납 판정은 최신 검출과 실측 무게를 사용합니다. 무게 불일치 시연에서는 HDMI 케이블을 상자 안에 넣어 총무게로 차단되는지 확인합니다.

| 시연 | 상판에 놓을 물품 | 예상 |
| --- | --- | --- |
| 정상 반납 | 빈 Jetson 원박스 | 원박스 1개 검출, 기준 무게 통과, 시연 반납 저장 |
| 무게 불일치 | HDMI 케이블을 넣은 Jetson 원박스 | 원박스 검출, 기준 무게 초과, 반납 차단 |
| 물품 누락 | 빈 상판에서 HDMI 케이블 반납 요청 | HDMI 미검출, 반납 차단 |

## 중량 기록과 판정 근거

[중량 기록표](weight-references.csv)를 읽어 최종 R2가 사용하는 `data/return_weights.json`과 시연 SQLite 옆의 무게 기준을 만듭니다. 실측 품목의 시연 허용오차는 3 g, 중앙값의 2%, 실측 범위와 중앙값의 최대 차이 중 큰 값입니다. 본체의 기록은 케이블이 연결된 상태에서 측정했습니다.

실행 경로는 터미널에 표시되며 `evaluation/labmate_jetson/r2_camera_llm_return_test/live-*/demo/` 아래에 있습니다. `plan.json`에 시연 순서, `attempts/`에 판정에 사용한 감지·실측·Qwen 결과, `loans.sqlite3`에 시연용 대여와 반납 기록이 저장됩니다.
