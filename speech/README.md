# LabMate 한국어 음성 입력

Jetson에서 Enter로 녹음을 시작·종료하고 OpenAI Whisper로 한국어를 전사합니다. 결과는 터미널 표준 출력과 Python `str`로 받을 수 있습니다. 모델을 준비한 뒤에는 인터넷 연결 없이 이 모듈을 독립 실행할 수 있습니다.

실습 어휘와 실제 전사 오류는 [어휘 분석 보고서](../docs/LabMate_Development_Report.md#이력-어휘-분석), PDF 페이지 근거와 한·영 명칭은 [용어 사전](lab_vocabulary.tsv)에 정리했습니다. 새 개발용 음성과 독립 검증용 음성은 [녹음 계획](../docs/LabMate_Development_Report.md#이력-녹음-계획)을 따릅니다.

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
python -m speech --mic default --max-seconds 10 --model base --device cpu --confirm
```

첫 Enter를 누른 뒤 **“녹음 준비 완료. 지금 말씀하세요.”**가 표시되면 말합니다. 말을 마치고 두 번째 Enter를 누르면 최대 녹음 시간 안에서 최대 0.25초를 더 기다린 뒤 종료합니다. 최대 시간에 도달하면 자동 종료됩니다. USB 마이크의 카드가 `2`, 장치가 `0`으로 표시되면 `--mic plughw:2,0`을 사용합니다. 기본 모델과 장치는 `base`와 `cpu`입니다. `--confirm`을 지정하면 출력 전에 Enter로 확정하거나 문장을 직접 수정할 수 있습니다.

<a id="잠정-설정으로-마이크-사용자-테스트"></a>

### 고정 S2 설정으로 마이크 실행

Jetson의 STT worktree 루트에서 실행합니다. 이 명령은 최종 비교에 사용한 S2의 5개 품목 프롬프트와 Whisper 원문 출력을 사용합니다. 프로젝트에 WAV를 남기려면 녹음용 옵션 `--record`를 사용합니다. [독립 F 실측 결과](../docs/LabMate_Development_Report.md#독립-f-실측-결과)

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .venv/bin/python -m speech \
  --model base --device cpu --mic plughw:2,0 --max-seconds 10 \
  --initial-prompt --no-normalize --confirm
```

녹음 준비 완료 안내 후 평소 쓰는 문장형 명령을 말하고, 말이 끝난 뒤 Enter를 누릅니다. 전사문을 확인해 Enter로 확정하거나 수정한 내용을 입력합니다. 새 발화는 명령을 다시 실행합니다. USB 마이크 번호가 달라졌다면 `arecord -l`에 표시된 카드와 장치 번호를 사용합니다. 원본 WAV가 필요한 최종 평가는 [원본 녹음 및 F 평가 절차](../docs/LabMate_Development_Report.md#이력-녹음-계획-f-원본-wav-전사와-채점)를 따릅니다.

### 파일과 키보드 입력

```bash
# 16 kHz 모노 PCM16 WAV를 한 개 또는 여러 개 전사
python -m speech --file ./tmp/question.wav --model base --device cpu --confirm

# 키보드 입력 경로 점검
printf '13주차 실습 준비물 알려줘.\n' | python -m speech --text
```

키보드 명령의 표준 출력은 `13주차 실습 준비물 알려줘.`입니다. 음성 모드에서는 인식한 문장이 표준 출력에 나오고, 진행 메시지·모델 로딩 시간·파일별 음성 길이·전사 시간·프로세스 최대 RSS가 표준 오류에 표시됩니다. 여러 파일을 전달하면 모델을 한 번만 로드합니다. 빈 입력, 디지털 무음, 장치 오류, 전사 오류는 메시지와 종료 코드로 확인할 수 있습니다.

### 실습 용어와 표기 정규화 사용

```bash
python -m speech --mic plughw:2,0 --confirm
python -m speech --file tmp/stt/01.wav --json
```

- 기본으로 켜진 `--initial-prompt`는 Whisper에 아두이노 우노·아두이노·브레드보드·서보모터·조도센서와 실습·대여·반납·검수 관련 용어를 제공합니다. `--no-initial-prompt`로 비교용 원시 출력을 만듭니다. 프롬프트에는 용어만 넣습니다.
- 기본으로 켜진 `--normalize`는 등록된 부품 별칭과 명시적으로 인식된 주차·수량의 표기를 통일합니다. `써보모터는`은 `서보모터는`, `십일 주차`는 `11주차`, `두개만`은 `2개만`이 됩니다. 수량 단위와 조사, 명령을 보존합니다. `13주`, 단위 없이 말한 `하나`, 일반 문장의 `세대`처럼 판별 근거가 부족한 표현은 유지합니다. `--normalize-components`는 부품명만 정규화하며, `--no-normalize` 또는 `--no-normalize-components`는 정규화를 끕니다.
- `--json`은 파일별 `raw_text`(Whisper 원문), `normalized_text`(표기 정규화), `text`(최종 출력), `confirmed`(사용자 확인), `transcribe_seconds`와 `normalization_seconds`를 출력합니다. 정규화가 켜진 일반 출력에서는 원문과 정규화 결과를 표준 오류에 표시하고, 표준 출력에는 최종 문자열을 보냅니다.
- 용어 프롬프트도 Whisper의 전사 오류를 일으킬 수 있습니다. 주차·수량·명령 의도가 불분명한 경우 `--confirm`에서 원문과 보정문을 비교한 뒤 필요한 부분을 직접 수정합니다.

## 4. 동일 녹음으로 tiny와 base 비교

Jetson 옆에서 VS Code Remote SSH 터미널을 열고, `arecord -l`에 표시된 USB 장치를 `mic`에 넣습니다. 각 문장에서 첫 Enter를 누르고, 녹음 중 안내가 뜨면 문장을 읽은 뒤 두 번째 Enter를 누릅니다. 녹음은 `tmp/stt/01.wav`부터 `06.wav`에 저장됩니다. 명령을 다시 실행하면 이미 저장된 파일부터 건너뜁니다.

```bash
mkdir -p tmp/stt
mic=plughw:2,0
sentences=(
  '13주차 실습 준비물 알려줘.'
  '아두이노 하나 빌릴게.'
  '빌렸던 부품 반납할게.'
  '서보모터는 내일 반납할게.'
  '브레드보드 두 개 반납할게.'
  '다시 확인해 줘.'
)
for i in "${!sentences[@]}"; do
  printf -v n '%02d' "$((i+1))"
  [[ -e "tmp/stt/$n.wav" ]] && continue
  printf '\n[%s] %s\n' "$n" "${sentences[$i]}"
  .venv/bin/python -m speech --record "tmp/stt/$n.wav" --mic "$mic" --max-seconds 10 || break
done
```

여섯 파일이 모두 저장됐으면 같은 순서로 두 모델에 입력합니다. Jetson에서 GPU와 시스템 메모리 여유를 확인한 뒤 `device=cuda`로도 반복할 수 있습니다.

```bash
device=cpu
for model in tiny base; do
  OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 nice -n 10 .venv/bin/python -m speech \
    --file tmp/stt/{01,02,03,04,05,06}.wav --model "$model" --device "$device" \
    --no-initial-prompt --no-normalize-components \
    > "tmp/stt/$model-$device.txt" 2> "tmp/stt/$model-$device.log" || break
done
```

판정 기준과 측정 결과는 [STT 평가 기록](../docs/LabMate_Development_Report.md#이력-stt-평가)을 참고하세요.

### 네 가지 비교 재현

같은 개발용 파일 순서와 장치로 네 조건을 전사합니다. `raw_text`는 Whisper 원문이고 `normalized_text`는 CLI 정규화를 적용한 결과입니다. 기존 여섯 문장에 대한 당시 설정은 커밋 `b05a86b`에서 재현할 수 있습니다. 이번 27개 비교는 [STT 평가 기록](../docs/LabMate_Development_Report.md#이력-stt-평가-기존-12개와-개발-d-15개-개선-평가)을 따릅니다.

```bash
(
  set -e
  clips=tmp/stt
  device=cpu
  out="$clips/ablation-$device"
  mkdir -p "$out"
  export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
  files=("$clips"/{01,02,03,04,05,06}.wav)
  nice -n 10 .venv/bin/python -m speech --file "${files[@]}" --model tiny --device "$device" \
    --no-initial-prompt --no-normalize-components --json > "$out/tiny-baseline.jsonl"
  nice -n 10 .venv/bin/python -m speech --file "${files[@]}" --model base --device "$device" \
    --no-initial-prompt --no-normalize-components --json > "$out/base-baseline.jsonl"
  nice -n 10 .venv/bin/python -m speech --file "${files[@]}" --model base --device "$device" \
    --initial-prompt --no-normalize-components --json > "$out/base-prompt.jsonl"
  nice -n 10 .venv/bin/python -m speech --file "${files[@]}" --model base --device "$device" \
    --initial-prompt --normalize-components --json > "$out/base-prompt-normalized.jsonl"
)
```

## 5. Python 및 기존 질문 입력 경로

```python
from pathlib import Path

from speech.audio import Recorder, read_audio
from speech.stt import WhisperSTT
from speech.vocabulary import LABMATE_PROMPT, normalize_transcript

stt = WhisperSTT(model="base", device="cpu")  # 프로세스 수명 동안 재사용
raw_text = stt.transcribe(read_audio(Path("tmp/stt/01.wav")), initial_prompt=LABMATE_PROMPT)
question = normalize_transcript(raw_text)

recorder = Recorder(device="default", max_seconds=10)
# 같은 제어 흐름에서 버튼 시작 이벤트에 recorder.start()를 호출합니다.
# 종료 이벤트에 question = stt.transcribe(recorder.stop())을 호출합니다.
```

웹 마이크 버튼이 실행 중인 브라우저에서 오디오를 직접 녹음한다면, 브라우저 녹음 파일을 서버로 전달한 뒤 서버에서 포맷을 변환해 전사하는 흐름을 사용할 수 있습니다. Jetson에 연결된 마이크를 Arduino 물리 버튼으로 제어하는 경우에는 버튼 이벤트를 받아 `Recorder`의 시작·종료를 호출합니다. 두 경우 모두 전사는 질문 처리 전에 완료하고 같은 모델 인스턴스를 재사용합니다.

현재 시연은 `--confirm`으로 확인한 전사문을 기존 브라우저 질문 입력칸에 붙여 넣어 진행합니다. 입력칸에서 수정한 뒤 **질문하기**를 누르면 기존 폼이 `POST /question`에 `{"question": "..."}`을 보냅니다. Jetson 주소는 기본 `http://127.0.0.1:5002`이며, Remote SSH에서는 VS Code에서 5002 포트를 전달합니다. [연동 확인과 충돌 검토](../docs/LabMate_Development_Report.md#이력-stt-평가-rag-웹-ui-연동-검토)

최종 시스템의 마이크 입력은 확인·수정·취소를 필수 흐름으로 제공합니다. 사용자가 명시적으로 제출한 전사문을 LLM에 전달합니다. [통합 필수 조건](../docs/LabMate_Development_Report.md#최종-시스템-통합-필수-조건)

## 6. Windows에서 Git bundle로 브랜치 push

Jetson STT worktree에서 브랜치의 커밋 이력을 bundle로 내보낼 수 있습니다. 최신 커밋까지 검증한 뒤 Windows에 복사합니다. [Git bundle 문서](https://git-scm.com/docs/git-bundle)

```bash
mkdir -p artifacts
git bundle create artifacts/labmate-speech-korean-stt.bundle refs/heads/feature/speech-korean-stt
git bundle verify artifacts/labmate-speech-korean-stt.bundle
sha256sum artifacts/labmate-speech-korean-stt.bundle
```

Windows PowerShell에서 `$jetson`에 VS Code에서 쓰는 SSH 호스트 별칭을, `$worktree`에 Jetson worktree 루트 경로를 입력합니다. `$repo`에는 노트북의 LabMate clone 경로를 입력합니다. clone이 없으면 노트북에서 `git clone https://github.com/hsy031212/LabMate.git`을 먼저 실행합니다. GitHub 인증은 노트북에서 진행합니다. [Windows OpenSSH 문서](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-overview)

```powershell
$jetson = 'SSH-호스트-별칭'
$worktree = '/Jetson/의/LabMate-speech-korean-stt'
$repo = 'C:\경로\LabMate'
$bundle = Join-Path $env:USERPROFILE 'Downloads\labmate-speech-korean-stt.bundle'
$branch = 'refs/heads/feature/speech-korean-stt'
$imported = 'refs/remotes/jetson-bundle/feature/speech-korean-stt'

scp "${jetson}:${worktree}/artifacts/labmate-speech-korean-stt.bundle" $bundle
if ($LASTEXITCODE -ne 0) { throw 'Bundle 복사 실패' }
Get-FileHash $bundle -Algorithm SHA256
Set-Location $repo -ErrorAction Stop
git remote get-url origin
git bundle verify $bundle
if ($LASTEXITCODE -ne 0) { throw 'Bundle 검증 실패' }
git fetch $bundle "${branch}:${imported}"
if ($LASTEXITCODE -ne 0) { throw 'Bundle 가져오기 실패' }
git log -4 --format='%h %an <%ae> %s' $imported
```

복사한 파일의 SHA-256이 Jetson의 출력과 일치하고 `origin`이 팀 LabMate 리포지터리를 가리키면 `feature/speech-korean-stt`를 push합니다. 커밋 ID와 작성자 정보는 bundle에 보존됩니다. 노트북에 같은 로컬 브랜치가 없다면 `git branch feature/speech-korean-stt $imported`로 만들 수 있습니다.

```powershell
git push origin "${imported}:${branch}"
```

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

공개 파일과 과제 문장의 실측은 [STT 평가 기록](../docs/LabMate_Development_Report.md#이력-stt-평가)에 기록합니다. 새 Jetson에서 시스템 패키지 및 전용 휠을 처음부터 설치하는 과정과 선택 기능인 `ffmpeg` 변환은 별도 검증이 필요합니다.
