# LabMate

Jetson Orin Nano에서 C270 카메라·마이크, HX711 저울과 로컬 Qwen으로 실습 물품을 확인하고 SQLite에 대여·반납을 기록합니다.

## 2026 기말 제출 · 3조

LabMate의 최종 보고서, 발표자료, 60초 검증 시연 영상입니다. 공개 보고서와 발표자료에는 팀원 이름과 합의된 역할·기여도를 기재했습니다.

- [최종 보고서 PDF](submission/LabMate-Final-Report.pdf) · [발표자료 PPTX](submission/LabMate-Presentation.pptx)
- [60초 백업 시연과 검증 증빙](https://github.com/hsy031212/LabMate/releases/tag/labmate-final-submission-2026-12-14)
- [팀 Colab 노트북](training/colab/fine_tuning_colab.ipynb) · [학습·검증 입력 ZIP](training/colab/colab_inputs.zip) · [증빙 파일 해시](submission/validation-evidence.sha256)
- [12월 14일 원본 지표](evaluation/raw/final-2026-12-14/review.MsDWlZ/) · [모델 출처 및 변환 안내](docs/final-demo.md#jetson에서-준비하고-실행하기)

아래 실행 절차에 필요한 Jetson용 모델은 팀 제출 폴더의 모델 ZIP과 모델 배포 경로를 사용합니다. 카메라·저울·Arduino를 사용하는 실행 환경은 Jetson Orin Nano입니다.

## 최종 발표 시연 · 5020

12월 13일 기준 실험은 동결 실행 소스 `83b386d`에서 수행했습니다. 이 버전의 5020은 Qwen이 승인하더라도 요청 품목과 카메라 검출 수량, 기준 무게와 HX711 실측을 대조한 뒤 SQLite를 갱신합니다.

```bash
git clone --branch submission/labmate-final-2026-12-14 --single-branch https://github.com/hsy031212/LabMate.git LabMate-5020
cd LabMate-5020
```

Python 환경과 모델을 준비하고 C270과 Uno를 연결합니다. [5020 설치 및 모델 준비](return_demo/README.md#jetson에서-5020-준비)

```bash
bash scripts/run-transaction-models.sh
curl --retry 20 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8082/health
./run_return_demo.sh --function-calling --weight-db return_demo/weight-db.json
```

Jetson의 브라우저에서 <http://127.0.0.1:5020>을 엽니다. VS Code Remote SSH에서는 **포트** 탭에서 `5020`을 전달합니다. 화면에서 카메라와 Uno 상태를 확인하고, 상판을 비운 상태에서 저울 영점을 맞춥니다. [시연 순서와 화면 안내](return_demo/README.md#최종-발표-시연--labmate-실습-물품-대여반납)

12월 13일 실물 시험에서 정상 10건과 수량·무게 오류 10건이 저장됐습니다. 같은 25건의 센서 입력과 Qwen 응답을 시험 장부와 모의 Uno로 재생하면 보완판은 정상 10건을 저장하고 오류 15건을 모두 차단합니다. 발표 시연에는 실행마다 생성되는 시연용 SQLite 장부를 사용합니다. [동결 소스 실험 기록](docs/LabMate_Development_Report.md#1-제출-후보와-우선-확인-결과) · [격리 실행과 확인 순서](return_demo/README.md#인터넷-경로를-제거한-5020-실행)

12월 13일 검증 원본의 파일 목록과 12월 14일 제출 자료를 확인할 수 있습니다. [이전 증빙 목록](evaluation/raw/final-2026-12-13/publication-manifest.json) · [최종 자료 Release](https://github.com/hsy031212/LabMate/releases/tag/labmate-final-submission-2026-12-14)

## 어디서 시작하나요?

| 필요한 일 | 열어볼 파일 |
| --- | --- |
| Jetson 설치와 모델 준비 | [설치 안내](agent/README.md) · [모델 출처](docs/model_sources.md) |
| C270·마이크·HX711 실시간 반납 | [실물 반납 시연](return_demo/README.md) |
| 11–14주차 최종 시연과 과제 증빙 | [최종 시연 가이드](docs/final-demo.md) |
| 반납 시연과 실제 장치 준비 상태 | [시연 가이드](docs/e2-handoff-and-hardware-integration.md) |
| 카메라·Qwen·무게 반납 코드 | [check_materials.py](check_materials.py) · [return_decision.py](agent/return_decision.py) · [return_weight.py](agent/return_weight.py) |
| 동결 버전의 실험 결과와 과제 대응 | [통합 개발 기록](docs/LabMate_Development_Report.md) · [측정 원본](evaluation/raw/final-2026-12-13/) · [재집계 파일](evaluation/outputs/final-performance-20261213/) |
| 네 가지 반납 구성품 촬영·학습·양자화 | [모델 학습과 벤치마크](benchmarks/yolo_tensorrt/README.md) |

## 준비물 조회·카메라 대시보드 · 5002

Python 환경은 [설치 안내](agent/README.md)에 따라 준비합니다. 이 저장소의 `models/`에 EESOB 엔진과 팀 튜닝 GGUF를, `documents/`에 수업 자료를 둡니다. 카메라 번호는 C270이 연결된 장치에 맞춥니다.

```bash
LABMATE_MODEL=qwen3-0.6b-labmate-Q8_0.gguf bash start_server.sh start
.venv/bin/python check_materials.py --camera 0 --model eesob.engine --port 5002
```

같은 GGUF로 만든 기존 `labmate_llm` 컨테이너가 정지 상태면 `docker start labmate_llm`으로 서버를 시작할 수 있습니다. `curl -fsS http://127.0.0.1:8081/health`로 준비 상태를 확인합니다.

VS Code Remote SSH의 **포트** 탭에서 5002를 전달하고 전달된 주소를 엽니다. Qwen과 무게를 함께 사용하는 R2는 [시연 가이드](docs/e2-handoff-and-hardware-integration.md)의 격리 실행으로 확인합니다. 독립 대여 관리 화면은 `.venv/bin/python loan_system/loan.py`로 실행합니다. [SQLite 사용법](data/README.md)

## 구현 상태

- C270 → EESOB → 로컬 Qwen → Python 승인 조건 → SQLite를 Uno·브레드보드로 시연했습니다. 가상 무게 정상, 무게 초과, 브레드보드 누락의 승인과 차단을 확인했습니다.
- 실물 반납 시연은 C270 카메라·마이크와 Uno의 HX711 실측값을 R2에서 함께 사용합니다. [실물 반납 시연](return_demo/README.md)
- 거래 모델의 학습 재현에는 팀 Colab 노트북과 학습·검증 ZIP을 사용합니다. 배포 Epoch 3의 실제 학습과 변환 기록은 통합 보고서에서 확인합니다. [Colab 노트북](training/colab/fine_tuning_colab.ipynb) · [Colab 입력 ZIP](training/colab/colab_inputs.zip) · [학습·검증 기록](docs/LabMate_Development_Report.md#현행-네-도구-계약과-epoch-3)

## 시스템 구성과 파일

검증 환경은 Jetson Orin Nano, JetPack 6.2.1 계열, L4T R36.4.4입니다. C270에서 카메라와 마이크 입력을 받고, EESOB·보강 TensorRT FP16 엔진에서 품목과 수량을 감지합니다. llama.cpp에서 실행한 Qwen이 `transaction_success` 또는 `transaction_failure` 뒤에 `set_leds`, `set_lcd`, `set_servo`를 생성합니다. Jetson은 SQLite 장부와 USB Serial 명령을 처리합니다. Uno 핀과 스케치 라이브러리는 [5020 하드웨어 준비](return_demo/README.md#jetson에서-5020-준비)에 있습니다.

| 경로 | 내용 |
| --- | --- |
| `return_demo/`, `agent/`, `scripts/` | 5020 앱, 모델 실행, 무게 확인과 거래 도구 |
| `hardware/labmate_loan/` | HX711·LED·LCD·서보용 Uno 펌웨어 |
| `training/colab/`, `benchmarks/yolo_tensorrt/` | Qwen 학습·입력과 Vision 변환·비교 코드 |
| `evaluation/`, `docs/`, `submission/` | 실험 코드·근거·통합 개발 기록·제출 자료 |

## Colab 학습과 검증

[Colab에서 열기](https://colab.research.google.com/github/hsy031212/LabMate/blob/submission/labmate-final-2026-12-14/training/colab/fine_tuning_colab.ipynb)에서 T4 GPU를 선택하고 [colab_inputs.zip](training/colab/colab_inputs.zip)을 업로드합니다. 학습 1,843건과 검증 209건의 JSONL은 `messages`에 사용자 명령과 센서·장부 입력, 정답 함수 호출을 담습니다. 노트북을 위에서부터 실행하면 튜닝 전후 지표, LoRA 어댑터와 Q8_0 GGUF가 `/content/labmate_fc/output/`에 생성됩니다. GGUF와 학습 결과를 내려받고, 발표 모델과 별도 이름으로 저장해 비교합니다. 실제 발표의 Epoch 3 파일명과 해시는 [모델 배치 안내](return_demo/README.md#jetson에서-5020-준비)에 있습니다.

팀 제출 폴더의 `04_실행과_학습/06_거래모델_Colab_Epoch3_실행기록.ipynb`와 `07_거래모델_Epoch3_원본입력.zip`에는 배포 후보에 사용한 실행 출력과 입력이 있습니다. 원본 입력과 저장소의 재현용 입력은 각각 학습 1,843건·검증 209건이며 파일 해시가 다릅니다. 원본 출력에서는 같은 42건의 전체 함수 호출이 2/42 → 21/42 → 24/42였습니다. Jetson의 30건 비교는 별도 평가입니다.

### 검증 시나리오와 명령

시연용 장부에서 우노 1개 대여 → 빈 상판 대여 → 우노 1개 반납을 실행합니다. 기대 결과는 승인 → 거절 → 승인, 미반납 0 → 1 → 1 → 0입니다. LED·LCD·서보와 UI의 LLM 입출력을 함께 확인합니다. [실물 시험·회귀 실행 절차](return_demo/README.md#장부와-장치-재현-시험) · [비전 변환·FP32/FP16/INT8 스크립트](benchmarks/yolo_tensorrt/README.md) · [평가 파일 SHA-256](submission/validation-evidence.sha256)

### 3조 담당 역할

세 명이 공동 개발했고, 각자의 주 담당과 기여도에 전원 동의했습니다.

| 팀원 | 주 담당 | 기여도 |
| --- | --- | --- |
| 김선혁 | 저울 상판·HX711 제작과 보정, 거래 데이터셋, 실물 테스트 | 34% |
| 정영준 | 5020 화면, Whisper·Qwen과 장치 연동, 통합 시연 | 33% |
| 홍서연 | 한국어 STT 개발·독립평가, RAG, 초기 카메라 대시보드 | 33% |

## GitHub 협업

[hsy031212/LabMate](https://github.com/hsy031212/LabMate)의 `main`은 팀의 통합 기준입니다. 각자 본인 계정으로 기능 브랜치에 변경을 올리고 `main` 대상 PR에서 검토합니다. 보고서·발표자료의 기여율은 팀이 실제 수행한 소스, 하드웨어, 평가와 문서 작업을 바탕으로 합의합니다.

가중치, 엔진, 촬영 원본, 실험 폴더, 운영 DB는 로컬 또는 팀이 정한 저장 공간에서 관리합니다. 저장소에는 소스, 재현 절차와 검증에 필요한 평가 자료를 올립니다.
