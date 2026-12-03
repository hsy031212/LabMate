# LabMate 한국어 음성 입력

Jetson에서 Enter로 녹음을 시작·종료하고 OpenAI Whisper로 한국어를 전사합니다. 결과는 터미널 표준 출력과 Python `str`로 받을 수 있습니다. 모델을 준비한 뒤에는 인터넷 연결 없이 이 모듈을 독립 실행할 수 있습니다.

## 1. 저장소와 Python 환경 준비

별도 worktree의 가상환경은 STT 개발과 검증에 사용합니다. 팀 통합 시에는 LabMate의 기존 `.venv` 하나에 LLM·RAG 클라이언트, YOLO, Whisper의 Python 의존성을 설치합니다. LLM 서버의 Docker 실행 방식은 [agent/README.md](../agent/README.md)를 따릅니다.

### 새 Jetson 또는 개발용 checkout

```bash
git clone --branch feature/speech-korean-stt https://github.com/hsy031212/LabMate.git
cd LabMate
```

이 절차는 Jetson Orin Nano, Jetson Linux R36.4.4, JetPack 6.2.1 계열, CUDA 12.6·cuDNN 9, Python 3.10을 기준으로 합니다. 다른 JetPack에서는 그 버전에 맞는 Jetson용 PyTorch 빌드를 확인하세요. 아래 Ubuntu 패키지는 새 장비에서 필요한 경우에 설치합니다. [JetPack 6.2.1 릴리스 노트](https://docs.nvidia.com/jetson/jetpack/release-notes/index.html)

```bash
sudo apt update
sudo apt install python3-venv alsa-utils curl
```

ALSA의 `arecord`는 마이크 입력에 사용합니다. 16 kHz 모노 PCM16 WAV는 Python 표준 라이브러리로 읽습니다. MP3, FLAC 또는 샘플 속도·채널이 다른 WAV를 사용하려면 `sudo apt install ffmpeg`로 변환 도구를 준비합니다.

새 가상환경에서는 JetPack 6·CUDA 12.6에 맞는 `torch`·`torchvision`을 먼저 설치한 다음 루트의 의존성을 설치합니다. CUDA가 확인된 동일 버전의 Jetson 전용 빌드가 이미 해당 환경에 있으면 전용 휠 설치 줄을 생략할 수 있습니다.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --no-deps --index-url https://pypi.jetson-ai-lab.io/jp6/cu126 torch==2.8.0 torchvision==0.23.0
python -m pip install -r requirements.txt
python -m pip check
python -c 'import torch, torchvision, numpy; print(torch.__version__, torchvision.__version__, numpy.__version__, torch.version.cuda, torch.cuda.is_available())'
```

위 환경 확인의 기대값은 각각 `2.8.0 0.23.0 1.26.4 12.6 True`입니다. 장치 접근이 제한된 터미널에서 `False`가 나오면 GPU 장치가 노출된 Jetson 터미널에서 다시 확인하거나 `--device cpu`로 실행합니다.

### 팀 통합 시 기존 LabMate `.venv` 사용

STT 변경이 통합된 LabMate 저장소 루트에서 기존 `.venv`를 활성화합니다. 설치 전에 위의 PyTorch·torchvision·NumPy·CUDA 버전과 `pip check` 결과를 확인합니다.

```bash
source .venv/bin/activate
python -c 'import torch, torchvision, numpy; print(torch.__version__, torchvision.__version__, numpy.__version__, torch.version.cuda, torch.cuda.is_available())'
python -m pip check
```

기존 Jetson 빌드가 위 버전과 일치하면 루트 `requirements.txt`를 설치합니다. 이 명령은 버전 조건을 충족하는 패키지를 재사용하며, 새 의존성에 필요한 경우에만 추가 설치나 버전 조정을 수행합니다. 예를 들어 `tiktoken`은 `requests>=2.26.0`이 필요합니다.

```bash
python -m pip install --upgrade-strategy only-if-needed -r requirements.txt
python -m pip check
python -c 'import cv2, flask, pypdf, rank_bm25, ultralytics, whisper; print("LabMate imports OK")'
```

통합 환경의 `models/whisper/`에는 2절의 가중치를 준비하고 3절의 파일 전사 명령으로 확인합니다. 루트 `requirements.txt` 전체의 설치와 임포트는 개발용 격리 환경에서 검증했습니다. 공용 `.venv`에서의 설치와 서비스 동시 실행은 팀 통합 시 검증합니다.

## 2. Whisper 가중치 준비

공식 다국어 `tiny.pt`와 `base.pt`를 프로젝트 루트의 `models/whisper/`에 둡니다. 아래 명령은 임시 파일에 다운로드하고 공식 SHA-256을 확인한 경우에만 최종 파일명으로 이동합니다. [OpenAI Whisper v20250625 가중치 목록](https://github.com/openai/whisper/blob/v20250625/whisper/__init__.py)

```bash
mkdir -p models/whisper
(
  set -euo pipefail
  while read -r model sha; do
    target="models/whisper/${model}.pt"
    base_url="https://openaipublic.azureedge.net/main/whisper/models"
    curl -fL --retry 2 "$base_url/$sha/$model.pt" -o "$target.part"
    printf '%s  %s\n' "$sha" "$target.part" | sha256sum -c -
    mv "$target.part" "$target"
  done <<'WEIGHTS'
tiny 65147644a518d12f04e32d6f3b26facc3f8dd46e5390956a9424a650c0ce22b9
base ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e
WEIGHTS
)
```

## 3. 마이크 장치와 실행 확인

```bash
arecord -l
arecord -L
python -m speech --mic default --max-seconds 10 --model tiny --device cpu
```

첫 Enter로 녹음을 시작하고, 질문을 말한 뒤 두 번째 Enter로 종료합니다. 최대 시간에 도달해도 녹음을 종료합니다. USB 마이크의 카드가 `2`, 장치가 `0`으로 표시되면 `--mic plughw:2,0`을 사용합니다. 모델은 `tiny` 또는 `base`, 장치는 `cpu` 또는 `cuda`를 선택합니다. 기본값은 `tiny`와 `cpu`입니다.

```bash
# 16 kHz 모노 PCM16 WAV를 한 개 또는 여러 개 전사
python -m speech --file ./tmp/question.wav --model base --device cuda

# 키보드 입력 경로 점검
printf '13주차 실습 준비물 알려줘.\n' | python -m speech --text
```

키보드 명령의 표준 출력은 `13주차 실습 준비물 알려줘.`입니다. 음성 모드에서는 인식한 문장이 표준 출력에 나오고, 진행 메시지·모델 로딩 시간·파일별 음성 길이·전사 시간·프로세스 최대 RSS가 표준 오류에 표시됩니다. 여러 파일을 전달하면 모델을 한 번만 로드합니다. 빈 입력, 디지털 무음, 장치 오류, 전사 오류는 메시지와 종료 코드로 확인할 수 있습니다.

## 4. 동일 녹음으로 tiny와 base 비교

실제 마이크가 잡힌 Jetson에서 아래 순서의 문장을 각각 한 번 녹음합니다. 파일은 `tmp/`에만 보관합니다.

1. 13주차 실습 준비물 알려줘.
2. 아두이노 하나 빌릴게.
3. 빌렸던 부품 반납할게.
4. 서보모터는 내일 반납할게.
5. 브레드보드 두 개 반납할게.
6. 다시 확인해 줘.

```bash
mkdir -p tmp/stt
for n in 01 02 03 04 05 06; do
  python -m speech --record "tmp/stt/$n.wav" --mic default --max-seconds 10 || break
done

# GPU 여유가 확인되면 같은 명령을 cuda로도 반복합니다.
device=cpu
for model in tiny base; do
  python -m speech --file tmp/stt/{01,02,03,04,05,06}.wav --model "$model" --device "$device" \
    > "tmp/stt/$model-$device.txt" 2> "tmp/stt/$model-$device.log" || break
done
```

각 실행을 별도 프로세스로 비교하고, 같은 WAV의 실제 출력과 기준 문장을 대조합니다. 1번은 `13주차`와 준비물 조회 의도, 2번은 대여·아두이노·1개, 3번은 기존 대여품 반납, 4번은 서보모터·내일 반납, 5번은 브레드보드·2개·반납, 6번은 재확인 의도를 기록합니다. 모델 로딩과 각 문장의 전사 시간을 구분하세요. 최대 RSS는 프로세스 시작 이후의 누적 최고치이며 Jetson의 전체 GPU 메모리와는 별개의 측정값입니다. 시스템 메모리와 GPU 부하도 함께 비교할 때는 별도 터미널에서 `tegrastats --interval 500`을 실행합니다.

## 5. Python 및 기존 질문 입력 경로

```python
from pathlib import Path

from speech.audio import Recorder, read_audio
from speech.stt import WhisperSTT

stt = WhisperSTT(model="tiny", device="cpu")  # 프로세스 수명 동안 재사용
question: str = stt.transcribe(read_audio(Path("tmp/stt/01.wav")))

recorder = Recorder(device="default", max_seconds=10)
# 같은 제어 흐름에서 버튼 시작 이벤트에 recorder.start()를 호출합니다.
# 종료 이벤트에 question = stt.transcribe(recorder.stop())을 호출합니다.
```

웹 마이크 버튼이 실행 중인 브라우저에서 오디오를 직접 녹음한다면, 브라우저 녹음 파일을 서버로 전달한 뒤 서버에서 포맷을 변환해 전사하는 흐름을 사용할 수 있습니다. Jetson에 연결된 마이크를 Arduino 물리 버튼으로 제어하는 경우에는 버튼 이벤트를 받아 `Recorder`의 시작·종료를 호출합니다. 두 경우 모두 전사는 질문 처리 전에 완료하고 같은 모델 인스턴스를 재사용합니다.

생성한 문자열을 기존 질문 입력칸에 붙여 넣거나, 실행 중인 LabMate 웹 UI의 `POST /question`에 `{"question": question}` 형태로 전달할 수 있습니다. 기존 UI의 기본 주소는 `http://127.0.0.1:5002`이며 접수 시 `202`를 반환합니다. [기존 질문 처리 코드](../check_materials.py)

## 검증 및 AI 활용 기록

2026-12-03 Jetson Orin Nano에서 Codex로 환경 점검, 구현과 검증을 진행했습니다. 별도 `.venv`에 기존 Jetson용 `torch` 2.8.0·`torchvision` 0.23.0을 재사용하고, 나머지를 루트 `requirements.txt`에서 설치했습니다. `pip check`와 주요 패키지 임포트, 가중치 SHA-256, 키보드 입력·빈 입력, WAV 읽기·저장, 잘못된 ALSA 장치의 오류 처리를 확인했습니다. Enter 시작·종료와 시간 제한은 모의 녹음 프로세스를 연결한 터미널에서 확인했습니다.

파일 전사 재현에는 다음 공개 예제를 사용할 수 있습니다. WAV와 개인 녹음은 로컬에 보관합니다. [Korean Streaming ASR 예제 저장소](https://github.com/SUNGBEOMCHOI/Korean-Streaming-ASR/tree/81fb3feda8601e0c3cf4e851f14c514aeee38e27)

```bash
mkdir -p tmp/stt
curl -fL 'https://raw.githubusercontent.com/SUNGBEOMCHOI/Korean-Streaming-ASR/81fb3feda8601e0c3cf4e851f14c514aeee38e27/audio_example/0001.wav' \
  -o tmp/stt/public-ko.wav
for model in tiny base; do
  OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python -m speech --file tmp/stt/public-ko.wav --model "$model" --device cpu
done
```

두 모델 모두 11.731초 WAV에서 `디저트 카페 리뷰가 엄청 좋아서 주문해보려 하는데요.`로 시작하는 전사를 출력했습니다. 뒷부분의 표기는 서로 달랐습니다. 네트워크가 제한된 환경에서 실행했고 아래 수치는 모델당 한 번의 관측입니다.

| 모델·장치 | 모델 로딩 | 전사 | 최대 RSS |
| --- | ---: | ---: | ---: |
| tiny · CPU | 0.743초 | 4.064초 | 662.9 MiB |
| base · CPU | 1.252초 | 7.355초 | 825.9 MiB |

USB 마이크는 `plughw:2,0`에서 감지됐습니다. 사용자가 직접 읽은 과제 6문장의 실측과 의미·부품명·수량·주차 정확도 평가는 남아 있습니다. 기존 LLM이 실행 중이고 가용 메모리가 줄어든 상태라 CUDA 전사는 보류했습니다. 현재 `tiny`는 빠른 실행 확인용 기본 모델입니다. 과제에 사용할 모델은 4절의 비교 결과를 기준으로 결정합니다. 새 Jetson에서 시스템 패키지 및 Jetson 전용 휠을 처음부터 설치하는 과정과 선택 기능인 `ffmpeg` 변환은 별도 검증이 필요합니다.
