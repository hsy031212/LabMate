# LabMate

Jetson Orin Nano에서 C270 카메라·마이크, HX711 저울과 로컬 Qwen으로 실습 물품을 확인하고 SQLite에 대여·반납을 기록합니다.

## 최종 발표 시연 · 5020

`feature/final-validation-2026-12-13`은 2026년 12월 13일 Jetson에서 검증한 발표용 소스 `83b386d`를 담고 있습니다.

```bash
git clone --branch feature/final-validation-2026-12-13 --single-branch https://github.com/hsy031212/LabMate.git LabMate-5020
cd LabMate-5020
```

Python 환경과 모델을 준비하고 C270과 Uno를 연결합니다. [5020 설치 및 모델 준비](return_demo/README.md#jetson에서-5020-준비)

```bash
bash scripts/run-transaction-models.sh
curl --retry 20 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8082/health
./run_return_demo.sh --function-calling --weight-db return_demo/weight-db.json
```

Jetson의 브라우저에서 <http://127.0.0.1:5020>을 엽니다. VS Code Remote SSH에서는 **포트** 탭에서 `5020`을 전달합니다. 화면에서 카메라와 Uno 상태를 확인하고, 상판을 비운 상태에서 저울 영점을 맞춥니다. [시연 순서와 화면 안내](return_demo/README.md#최종-발표-시연--labmate-실습-물품-대여반납)

12월 13일 실물 시험에서 정상 거래는 10/10건이 승인됐습니다. 비정상 거래는 수량 오류 5건과 무게 오류 5건이 승인되어 시험 장부에 저장됐습니다. 발표 시연에는 실행마다 생성되는 시연용 SQLite 장부를 사용합니다. [최종 검증 결과](docs/LabMate_Development_Report.md#1-제출-후보와-우선-확인-결과)

최종 검증 원본 압축본과 60초 백업 영상, T5 재시험 영상을 내려받을 수 있습니다. [파일 목록](evaluation/raw/final-2026-12-13/publication-manifest.json) · [GitHub Release](https://github.com/hsy031212/LabMate/releases/tag/labmate-validation-2026-12-13)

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
- 수업용 Qwen 학습 노트북, 데이터 분할, 변환 원본은 제출 전에 확보해야 합니다. [E2 학습 자료](training/README.md)

## GitHub 협업

[hsy031212/LabMate](https://github.com/hsy031212/LabMate)의 `main`은 팀의 통합 기준입니다. 각자 본인 계정으로 기능 브랜치에 변경을 올리고 `main` 대상 PR에서 검토합니다. 보고서·발표자료의 기여율은 팀이 실제 수행한 소스, 하드웨어, 평가와 문서 작업을 바탕으로 합의합니다.

가중치, 엔진, 촬영 원본, 실험 폴더, 운영 DB는 로컬 또는 팀이 정한 저장 공간에서 관리합니다. 저장소에는 소스, 재현 절차와 검증에 필요한 평가 자료를 올립니다.
