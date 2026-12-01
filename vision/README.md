# YOLO PT 모델 빠른 비교

`test_models.py`는 CircuitCoach와 EESOB를 동일 사진 또는 **한 번 읽은 동일 웹캠 프레임**으로 비교하는 독립 실행 도구입니다. LLM·센서 통합, 학습, ONNX/TensorRT 변환은 수행하지 않습니다. 최종 모델·클래스 매핑·검수 기준은 확정하지 않습니다.

## 현재 준비 상태

- 기존 저장소: `C:\Users\hsy03\OneDrive\문서\ChatGPT\LabMate_지능형IoT기말프젝`
- 다운로드 폴더: `C:\Users\hsy03\OneDrive\바탕 화면\LabMate_기말프젝`
- 두 경로는 다르며 다운로드 폴더에는 `.git`이 없었습니다. 새 저장소는 만들지 않았습니다. 두 원본을 남겨 두고 아래 위치로 복사했습니다.

```text
models/
├── circuitcoach/circuitcoach-yolo26n.pt
└── eesob/eesob.pt
```

| 로컬 파일 | 크기(bytes) | 원본·복사본에서 확인한 SHA-256 |
| --- | --- | --- |
| circuitcoach-yolo26n.pt | 5,518,149 | `4c0a8949130adbe5af94c4ac04ee479b7ba7969206cb089b24201bc113f981f7` |
| eesob.pt | 5,434,949 | `5aae87ef7e46c41119c7e9c847bdea21234e3924eb1cef14004b12a542cb5ed5` |

복사 무결성 비교 값이며 모델 제작자의 서명이나 원격 revision을 인증하는 값은 아닙니다. 출처·라이선스의 기존 조사 기록은 [model_sources.md](../docs/model_sources.md)에 있습니다. 그 문서의 미다운로드·미실행 표기는 초기 조사 당시 상태이며, 이후 로컬 준비 상태는 이 안내에 기록합니다. EESOB 코드와 가중치의 라이선스 조건은 계속 구분해 확인해야 합니다.

## 필요한 환경 확인 (설치·업데이트 없음)

이미 `ultralytics`, `torch`, `numpy`, `cv2`를 사용할 수 있는 Python 환경을 활성화합니다. 이 스크립트는 설치 명령을 실행하지 않으며 Ultralytics의 자동 설치·온라인 확인을 프로세스 내에서 비활성화합니다. 없는 모델 이름을 자동 다운로드하지 않고 기존 로컬 `.pt` 파일만 받습니다.

```bash
python -c "import sys,torch,ultralytics,cv2,numpy; print(sys.executable); print('torch',torch.__version__,'CUDA build',torch.version.cuda,'CUDA available',torch.cuda.is_available()); print('ultralytics',ultralytics.__version__,'opencv',cv2.__version__,'numpy',numpy.__version__)"
```

모듈이 없거나 YOLO26 구조를 지원하지 않으면 오류를 보존하고 환경 담당자와 확인합니다. `pip install -U`, torch/torchvision 교체, 시스템 Python 변경은 이 작업의 절차에 포함하지 않습니다. 특히 Jetson에서는 JetPack/CUDA에 맞는 기존 PyTorch 환경을 사용하고 Windows 패키지나 일반 PC용 torch를 그대로 설치하지 않습니다.

## Windows 개인 노트북

PowerShell에서 기존 저장소로 이동합니다.

```powershell
Set-Location -LiteralPath 'C:\Users\hsy03\OneDrive\문서\ChatGPT\LabMate_지능형IoT기말프젝'
python vision/test_models.py --load-only --device cpu
```

전체 클래스 ID·이름과 각 모델의 로딩 성공/실패가 출력됩니다. 모델 경로 기본값은 저장소 기준입니다. 직접 지정하는 모델·사진·출력 상대 경로는 명령을 실행한 폴더 기준입니다.

실제 실습 부품 사진을 `data/parts.jpg`에 직접 준비한 다음 실행합니다. 이 사진은 저장소에 포함되지 않으며 `data/` 내부는 Git 제외입니다.

```powershell
python vision/test_models.py --source "data/parts.jpg" --device cpu --conf 0.25 --imgsz 640 --warmup 1 --repeat 5
```

CUDA 사용 가능한 별도 환경에서만 다음을 사용합니다. 현재 확인한 노트북 환경은 CPU PyTorch이므로 아래 CUDA 명령은 그대로 성공하지 않습니다.

```powershell
python vision/test_models.py --source "data/parts.jpg" --device cuda:0 --repeat 5
```

USB 웹캠 비교는 다음과 같습니다. 기본은 프레임 30개, GUI에서 `q` 또는 터미널에서 Ctrl+C로 종료할 수 있습니다.

```powershell
python vision/test_models.py --source 0 --device cpu --max-frames 30 --show
```

카메라 번호가 다르면 `0`을 `1` 등으로 바꿉니다. 창 표시 없이도 실행·이미지 저장이 가능하며 `--show`를 생략하면 됩니다. 무제한 비교는 `--max-frames 0`이며 결과 이미지가 계속 쌓이므로 짧게 사용합니다.

## Jetson으로 코드·모델·사진 전송

Jetson은 아직 연결되지 않았으므로 아래 명령은 **실습 시 실행할 절차**입니다. `JETSON_USER`, `JETSON_IP`를 실제 계정·주소로 바꾸세요. 이미 저장소를 clone했다면 그 폴더에서 `git pull --ff-only origin main`만 실행합니다. 기존 작업 폴더를 덮어쓰거나 새 중복 저장소를 만들지 않습니다.

Jetson에 저장소가 아직 없을 때만:

```bash
cd ~
git clone https://github.com/hsy031212/LabMate.git
cd ~/LabMate
```

Private 저장소 접근은 각자 본인 GitHub 계정으로 인증합니다. 토큰을 명령어·README에 붙여 넣지 않습니다. 아래는 Jetson 저장소가 `~/LabMate`에 있다는 가정입니다. 다른 위치라면 경로를 맞춥니다.

Windows 저장소 루트에서 PowerShell로 모델·사진을 복사합니다. 이 전송은 Git 업로드와 별개입니다.

```powershell
ssh JETSON_USER@JETSON_IP "mkdir -p ~/LabMate/models/circuitcoach ~/LabMate/models/eesob ~/LabMate/data"
scp "models/circuitcoach/circuitcoach-yolo26n.pt" JETSON_USER@JETSON_IP:~/LabMate/models/circuitcoach/
scp "models/eesob/eesob.pt" JETSON_USER@JETSON_IP:~/LabMate/models/eesob/
scp "data/parts.jpg" JETSON_USER@JETSON_IP:~/LabMate/data/
```

Jetson에 같은 파일이 이미 있으면 먼저 해시를 비교하고, 다르면 보존할 파일인지 확인한 후 복사합니다. 팀원은 Git clone만으로 가중치를 받지 못하므로 원 출처 또는 위 전송 경로로 따로 준비해야 합니다.

Jetson에서 전송 무결성 확인:

```bash
cd ~/LabMate
sha256sum models/circuitcoach/circuitcoach-yolo26n.pt models/eesob/eesob.pt
```

위 표의 해시와 대조합니다. `data/parts.jpg`도 Windows `Get-FileHash -Algorithm SHA256 -LiteralPath 'data/parts.jpg'`와 Jetson `sha256sum data/parts.jpg`를 비교하면 같은 사진인지 확인할 수 있습니다.

## Jetson 실행

기존 실습용 Python 환경을 활성화하고 해당 실행기가 `python3`인지 `python`인지 확인해 사용합니다. 먼저 환경 확인 명령의 실행기를 그 환경에 맞춰 실행합니다.

```bash
cd ~/LabMate
python3 vision/test_models.py --load-only --device cpu
python3 vision/test_models.py --load-only --device cuda:0
python3 vision/test_models.py --source data/parts.jpg --device cuda:0 --conf 0.25 --imgsz 640 --warmup 1 --repeat 5
python3 vision/test_models.py --source data/parts.jpg --device cpu --conf 0.25 --imgsz 640 --warmup 1 --repeat 5
python3 vision/test_models.py --source 0 --device cuda:0 --max-frames 30
```

Jetson 데스크톱 화면에서 창을 띄우려면 마지막 명령에 `--show`를 추가합니다. SSH/headless 환경에서는 생략합니다. 카메라 입력은 OpenCV의 숫자 장치 인덱스를 지원하며 Jetson CSI 전용 GStreamer 파이프라인은 이 도구의 범위에 포함하지 않았습니다.

## 출력과 시간의 의미

기본 저장 위치는 Git에서 제외되는 `outputs/vision_comparison/<실행시각>/`입니다. `--output`으로 변경할 수 있으나 추적되는 폴더에 결과·사진을 넣지 마세요.

- `metadata.json`: 환경·CUDA 정보, 모델 SHA-256, 전체 클래스, 로딩 시간·오류, 옵션과 추론 시간 요약
- `detections.jsonl`: 프레임별 모델 이름, 종류별 수량, 개별 class ID·confidence·`xyxy`, 입력 프레임 해시와 추론 시간
- `input_first_frame.png`: 첫 입력 프레임 원본
- `circuitcoach/frame_000001.jpg`, `eesob/frame_000001.jpg` 등: 바운딩 박스·클래스·confidence 이미지

두 모델은 프레임을 한 번 읽은 뒤 각각 복사본으로 순차 실행합니다. 프레임 해시로 같은 입력인지 확인할 수 있습니다. 실행 순서는 프레임마다 교대로 바꿉니다. 클래스 ID·이름은 **각 모델 원본 체계 그대로** 출력하며 서로 같은 ID가 같은 물품을 뜻하지 않습니다. 자동 클래스 통합이나 최종 장비 매핑은 하지 않습니다.

`predict_wall_ms`는 `model.predict()` 전후를 측정하며 CUDA는 전후 synchronize합니다. 전처리·모델 추론·후처리를 포함하고, 카메라 읽기·입력 복사·그림·디스크 저장은 제외합니다. 첫 프레임에서 모델별 `--warmup` 횟수의 예비 추론은 측정에서 제외합니다. `--warmup 0`이면 첫 측정에 초기화 비용이 들어갈 수 있습니다. `ultralytics_speed_ms`는 라이브러리 자체 단계별 시간으로 wall time과 범위가 다릅니다.

사진의 `--repeat 5`는 같은 사진 반복 측정 5회이며 독립적인 정확도 표본 5개가 아닙니다. 웹캠 결과 역시 저장·콘솔 출력 때문에 카메라 FPS를 나타내지 않습니다. 두 모델은 같은 프로세스에 같이 올라가므로 단독 배포 성능이나 LLM 공존 성능을 입증하지 않습니다. 비교할 때 장비·전력 모드·클럭·입력·conf·imgsz·워밍업·반복 수를 함께 기록합니다. 기본 FP32 비교이며 FP16·양자화·변환을 수행하지 않습니다.

`--conf 0.25`는 빠른 비교용 기본 필터이며 확정 검수 임계값이 아닙니다. confidence는 보정된 정답 확률이 아니며 두 모델의 점수를 직접 정확도처럼 비교하지 않습니다. 실제 부품의 정답 종류·수량을 사람이 기록하고 누락·오검출·혼동과 함께 평가하세요.

## 오류 처리와 점검

- 종료 코드 `0`: 요청 검사 완료. `1`: 의존성·장치·모델·입력·추론/저장 오류. 잘못된 인자는 `2`.
- 한 모델이 실패해도 가능한 다른 모델은 검사하며, 실패를 출력/기록하고 전체 종료 코드는 `1`을 반환합니다.
- CUDA 불가 시 CPU로 조용히 바꾸지 않고 실패합니다. CPU 비교는 명시적으로 다시 실행하세요.
- 웹캠 열기/읽기 실패 시 장치 번호·연결·다른 앱 점유를 확인합니다. `--show` 오류는 GUI 환경을 확인하고 창 없는 비교부터 실행합니다.
- 빈 검출 결과는 로딩 실패가 아닙니다. conf·촬영 조건·지원 클래스와 실제 부품을 확인합니다.
- 라이브러리와 모델 구조가 맞지 않으면 버전·오류를 기록하고, 자동으로 패키지를 교체하지 마세요.

## 실제 확인한 범위

Windows Python 3.11 환경의 기존 Ultralytics `8.4.131`, PyTorch `2.13.0+cpu`, OpenCV `4.13.0`, NumPy `2.4.6`에서 두 PT 모델의 로딩과 전체 클래스 출력에 성공했습니다. 실제 클래스 수는 CircuitCoach 61개, EESOB 48개였습니다. 패키지를 설치하거나 업데이트하지 않았습니다.

실제 PT 파일과 인공 빈 이미지로 반복 추론·동일 입력 해시·결과 이미지 저장을 확인했습니다. 가상 카메라 입력으로 동일 프레임 전달·프레임 제한·장치 해제를 확인하고, 인공 검출 결과로 종류별 수량·confidence·좌표 추출을 점검했습니다. 모델 파일 누락 시 다른 모델 검사를 계속하는 것과 CUDA 불가 시 명시적 실패도 확인했습니다. 이 점검은 코드 동작 확인이며 실제 부품의 인식 성능 평가는 아닙니다.

실제 부품 사진, 실물 웹캠, CUDA 및 Jetson에서의 사용 가능성·정확도·지연은 아직 검증하지 않았습니다. 이를 로컬 로딩 성공이나 테스트용 인공 입력의 동작 확인으로 대체하지 않습니다.

API 참고: [Ultralytics predict](https://docs.ultralytics.com/modes/predict/), [Model API](https://docs.ultralytics.com/reference/engine/model/). 실제 호환 여부는 설치 환경과 가중치로 확인해야 합니다.
