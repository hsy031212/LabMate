# LabMate 모델 학습 자료

| 작업 | 실행 위치 |
| --- | --- |
| Qwen3 대여·반납 함수 호출 추가 학습 | [Qwen3 Colab 열기](https://colab.research.google.com/github/hsy031212/LabMate/blob/training-colab-handoff/training/colab/LabMate_Qwen_Continue.ipynb) |
| YOLO 반납 구성품 데이터 병합과 추가 학습 | [YOLO Colab 열기](https://colab.research.google.com/github/hsy031212/LabMate/blob/training-colab-handoff/training/colab/LabMate_YOLO_Continue.ipynb) |
| 원본 ZIP, 촬영 자료, 체크포인트 다운로드 | [GitHub 릴리스](https://github.com/hsy031212/LabMate/releases/tag/training-data-2026-12-11) |
| Whisper 용어와 평가 문장 | [STT 자료](stt/README.md) |

Colab에서 **런타임 유형을 GPU**로 선택하고 원하는 노트북을 위에서부터 실행합니다. 새 데이터를 넣을 때는 노트북의 추가 데이터 경로 목록을 편집합니다. Drive에 데이터나 기존 어댑터가 있으면 노트북에서 Drive를 연결할 수 있습니다. 결과를 보관하려면 BACKUP_DIR에 Drive 경로를 지정합니다.

## Qwen3 대여·반납

| 자료 | 크기 및 역할 |
| --- | --- |
| [train.jsonl](qwen/data/train.jsonl) | 원본 학습 1,536건. 시스템·사용자·어시스턴트 메시지와 도구 호출 정답 |
| [validation.jsonl](qwen/data/validation.jsonl) | 원본 검증 192건. 설정 선택에 사용 |
| [eval_set.jsonl](../evaluation/labmate_jetson/runner/eval_set.jsonl) | 고정 평가 192건. 설정 확정 후 이전 결과와 비교 |
| [labmate_tools.py](qwen/labmate_tools.py) | 학습 ZIP의 원본 도구 코드. Jetson의 [도구 계약](../evaluation/labmate_jetson/runner/labmate_tool_schema.json)과 값 일치 |
| [원본 ZIP](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-qwen-original-training.zip) | 업로드된 학습 패키지 그대로. 학습·검증·평가 JSONL, 도구 코드, 초기 노트북 포함 |
| [Jetson 튜닝 GGUF](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-qwen-jetson-q8_0.zip) | Q8_0 추론·평가용 가중치와 Apache-2.0 라이선스. 기존 평가 모델 SHA-256과 일치 |

추가 학습은 기존 PEFT 어댑터, 병합된 Hugging Face 모델 또는 공개 Qwen3 베이스에서 시작할 수 있습니다. 초기 Colab에서 저장한 PEFT 어댑터와 병합 모델 파일은 확보된 ZIP에 없어서, 기본 실행은 원본 데이터로 공개 베이스에서 새 어댑터를 학습합니다. 사용 가능한 팀 어댑터가 있으면 Colab의 ADAPTER에 해당 폴더 경로를 넣습니다. [Qwen3 베이스와 라이선스](https://huggingface.co/Qwen/Qwen3-0.6B)

기존 작업은 [실행 확인된 Colab](colab/originals/LabMate_Colab_Ready.ipynb)과 [초기 Colab](colab/originals/Finetune_LabMate_Colab.ipynb)에 기록되어 있습니다. 두 노트북은 실행 출력과 위젯을 지운 사본입니다. 실행 확인본의 기록은 Tesla T4, 베이스 리비전 f4863e37bee8eb683cd9261b13d9a87957ac7d88, LoRA rank 16, alpha 32, 2 에폭, seed 0, 학습률 0.0002, 배치 1, gradient accumulation 16입니다. 당시 Hugging Face 평가의 함수·인자 및 무호출 점수는 66/192 → 164/192였습니다. Jetson Q8_0의 별도 점수는 54/192 → 164/192였습니다. 학습 노트북과 도구 코드를 확보했으며, 학습 JSONL을 최초 생성한 코드는 확인 가능한 파일에 없었습니다. [Jetson 고정 평가와 실행 명령](../evaluation/README.md)

### 여러 JSONL 합치기

학습 소스는 messages 형식, 검증 소스는 messages 또는 text/expect 형식으로 추가할 수 있습니다. 도구 이름·인자·시스템 프롬프트를 확인하고 JSON 키 순서와 공백을 정규화해 분할 간 입력 중복을 검사합니다. 원본 세 분할 간 같은 입력은 0건입니다. 학습 원본 안에서 입력 JSON의 품목 순서에 따라 자연어 정답의 품목 순서만 다른 예제 한 쌍은 유지했습니다. 같은 입력 문자열과 정답을 중복 추가하면 한 번만 사용합니다.

~~~bash
python training/qwen/prepare_data.py \
  --train training/qwen/data/train.jsonl --train /path/to/new_train.jsonl \
  --validation training/qwen/data/validation.jsonl \
  --output training/outputs/qwen-data

python -m pip install "transformers==4.57.6" "peft==0.18.1" "accelerate>=1.10,<2" sentencepiece protobuf
python training/qwen/train_lora.py \
  --data training/outputs/qwen-data --output training/outputs/qwen-next
~~~

추가 검증 파일은 --validation을 반복해 지정합니다. 기존 베이스와 어댑터에서 이어갈 때는 각각 --base와 --adapter를 지정합니다. 병합 HF 모델을 함께 저장하려면 --merge를 사용합니다. Colab에서 GGUF 변환을 켜면 llama.cpp b13018로 Q8_0 파일을 만듭니다. [llama.cpp 변환 버전](https://github.com/ggml-org/llama.cpp/tree/b13018)

## YOLO 반납 구성품

| 자료 | 내용 |
| --- | --- |
| [라벨 데이터 ZIP](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-yolo-return-data.zip) | pilot 학습 9장, reinforced 학습 78장, 두 버전 공통 검증 1장·테스트 7장, 미라벨 후보 25장, 기준 사진 3장과 검토 기록 |
| [체크포인트 ZIP](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-yolo-return-checkpoints.zip) | pilot, pilot-small-batch, reinforced의 best.pt·last.pt 6개, 학습 설정·에폭별 지표·Jetson 수량 비교 |
| [캘리브레이션·수량 검증 ZIP](https://github.com/hsy031212/LabMate/releases/download/training-data-2026-12-11/labmate-yolo-calibration-data.zip) | INT8 보정 500장, 별도 수량 검증 60장, 이전 촬영 8장, 촬영 묶음과 정답 수량 메타데이터 |

노트북 기본 설정은 라벨된 학습 사진 **87장**, 공통 검증 **1장**, 공통 테스트 **7장**을 준비하고 reinforced/best.pt에서 새 학습을 시작합니다. 이 검증·테스트는 소규모 파일럿입니다. 테스트 7장 중 물품 장면은 2장이고, 보강 체크포인트는 그중 1장에서 수량을 맞혔습니다. 큰 규모의 성능을 평가할 때는 따로 촬영한 세션을 추가합니다.

새 YOLO 라벨은 클래스 ID **0 jetson_unit, 1 jetson_box, 2 usb_cable, 3 hdmi_cable** 순서로 작성합니다. images/train/촬영묶음/사진.jpg와 같은 경로의 라벨을 labels/train/촬영묶음/사진.txt에 둡니다. 대상 네 품목이 없는 배경에는 검토한 빈 라벨을 사용합니다. 미라벨 후보와 INT8 사진은 물품 확인 및 바운딩 박스 라벨링을 마친 다음 학습에 연결할 수 있습니다. 기존 소형 부품 수량 검증 60장 중 빈 트레이 5장은 반납 테스트에도 사용됐습니다.

~~~bash
python -m pip install "ultralytics==8.4.198"
python training/merge_return_datasets.py \
  --source /path/to/unzipped-data/reinforced \
  --source /path/to/unzipped-data/pilot \
  --source /path/to/new-annotated-data \
  --output training/outputs/yolo/dataset

python training/return_components.py train training/outputs/yolo/dataset \
  --weights /path/to/unzipped-checkpoints/reinforced/best.pt --epochs 25 --batch 4 --device 0
~~~

새 라벨 자료가 생겼을 때 해당 --source를 추가합니다. 병합 스크립트는 같은 촬영 묶음이나 사진이 다른 분할에 들어가면 중단합니다. 체크포인트 ZIP에는 Ultralytics AGPL-3.0 원문과 상위 가중치 출처를 포함합니다. 기존 CircuitCoach와 EESOB의 클래스 ID는 이 프로젝트의 네 클래스와 다르므로, 원본 데이터의 클래스 매핑을 확인한 뒤 연결합니다. [CircuitCoach 가중치와 학습 자료](https://huggingface.co/JatheelMHD/circuitcoach-yolo26n) · [ElectroCom61 원본 데이터](https://data.mendeley.com/datasets/6scy6h8sjz/2) · [EESOB 데이터와 학습 노트북](https://github.com/yacin-hamdi/EESOB) · [기존 Jetson 보정·학습 절차](../benchmarks/yolo_tensorrt/README.md)

## 파일 확인

[릴리스 파일 목록의 SHA-256](release_assets.json)으로 다운로드 무결성을 확인할 수 있습니다. YOLO 노트북은 ZIP을 내려받아 해시를 확인한 뒤 엽니다. 기존 수업 Arduino 함수 호출 실습의 노트북과 데이터 생성기는 LabMate와 별도 프로젝트에서 유지합니다. [수업 FunctionCalling 자료](https://github.com/bgloh/ai_iot/tree/lab4-ble/FunctionCalling)
