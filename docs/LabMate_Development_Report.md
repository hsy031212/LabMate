# LabMate 통합 개발 기록

2026-12-14 KST 기준의 제출 검증 기록입니다. 보고서와 PPT의 공통 실험 수치는 §9에 있습니다. 12/13과 12/14 원본 중 검증용 파일을 제출 브랜치에 포함하고, 60초 백업과 공개 증빙 ZIP은 Release에서 제공합니다. 전체 원본과 Jetson 모델은 로컬 제출 폴더에 보관합니다. [최종 제출 브랜치와 5020 실행](https://github.com/hsy031212/LabMate/tree/submission/labmate-final-2026-12-14) · [제출 자료 Release](https://github.com/hsy031212/LabMate/releases/tag/labmate-final-submission-2026-12-14)

- [제출 후보와 우선 확인 결과](#1-제출-후보와-우선-확인-결과)
- [시스템 구성](#2-프로젝트-개요와-최종-시스템-구성) · [설계 변경과 A·B·C·D](#3-개발-과정과-기술-선정)
- [Vision](#4-vision-정량-결과) · [Qwen·Colab](#5-qwen과-colab-파인튜닝) · [STT](#6-음성-개발-수치와-현행-웹-전사)
- [실측·통합 재생·융합](#7-센서하드웨어와-물리재생-평가) · [강좌 활용·AI 검증](#8-강좌-이론기술-매핑과-ai-검증)
- [보고서·PPT 수치](#9-보고서발표자료에-넣을-대표-수치) · [R·E·B 대응표](#10-기말-평가항목-대응표)
- [팀원 실물 시험](#11-팀원-실물-시험-가이드) · [재현·출처·정리 후보](#12-재현-출처와-통합-후-문서-목록)
- [독립 F 원자료와 재현 절차](#실행과-독립-f-최종-성능평가) · [개발 이력 부록](#개발-이력-부록)

## 1. 제출 후보와 우선 확인 결과

본시험은 **2026-12-13 KST**, 후속 시험은 **12-14 KST**에 진행했습니다. 실물 데모는 Jetson의 `LabMate-final-demo` 작업본에서 확인했고, 정량 검증 기준 코드는 `feature/final-validation-2026-12-13`의 **`83b386d139110387feb1ee7d35ff1df19082dd22`**로 고정했습니다. 실제 5020 작업본은 `feature/final-demo`의 `9f5eed286cf99148724c1abf142d1673e7afbc2b`에 후속 소스 변경을 적용한 버전입니다. 두 작업본의 추적 코드와 추가 JS·CSS를 대조했습니다. 12/14 시험 당시 공개 검증 브랜치의 최신 커밋은 `0f0ed90`입니다. [작업본 파일 지문](../evaluation/outputs/final-performance-20261213/deploy-source.txt) · [고정 검증 스냅샷](../evaluation/raw/final-2026-12-13/environment.txt) · [12/14 실행 입력 해시](../evaluation/raw/final-2026-12-14/review.MsDWlZ/inputs.sha256)

**제출 전 최우선은 잘못된 승인입니다.** 외부 경로를 차단한 Jetson의 실물 시험에서 정상 10건은 모두 승인됐고, 비정상 15건에서는 수량 오류 5건과 무게 오류 5건이 승인되어 시험용 SQLite에 저장됐습니다. 같은 조건에서 C270 음성 대여 1건도 저장을 확인했습니다. 함께 진행한 모의 입력 25건에서도 비정상 10/15건의 오승인·오저장을 확인했습니다. 이전 실물 로그의 브레드보드 2개는 가능한 합산 허용 상한이 **145.94 g**이었는데 **152.77 g**에서 승인·저장, **138.26 g**에서 거절됐습니다. [실물 25건 장부 대조](../evaluation/raw/final-2026-12-13/physical-offline-02/physical-receipts.csv) · [음성 실물 시험](../evaluation/raw/final-2026-12-13/physical-offline-02/voice-live.json) · [격리 재생 시험](../evaluation/raw/final-2026-12-13/offline-02/transaction-summary.json) · [이전 무게 범위 재계산](../evaluation/outputs/final-performance-20261213/reanalysis.json)

**이미 측정한 항목은 그대로 인용합니다.** 12/08 독립 STT, 192문항 초기 LLM 비교, FP32·FP16·INT8 비교, 보정 로그는 원본을 재집계했습니다. 12/13의 현행 Whisper·Epoch 3·EESOB FP16은 각각 별도의 수치로 인용합니다. 기말 안내 PDF의 pp. 5–11 및 13–14를 확인했습니다. 별도 제목의 최종 실험 계획 파일은 작업공간·Drive 검색에서 찾지 못해, 사용자 요청에 열거된 실험 항목과 안내문을 기준으로 아래 표를 작성했습니다. [기말 안내 원문](../../LabMate/지능형IoT통신시스템_2026_기말프로젝트_안내.pdf)

**네트워크 격리 실물 거래 25건과 추가 음성 1건을 완료했습니다.** 텍스트 시험의 정상 대여·반납은 **10/10**이었습니다. 다른 품목은 **5/5 거절**했고, 수량 부족 **5/5**와 과중 반납 **5/5**는 모두 오승인되어 시험 장부에 저장됐습니다. 요청→Uno 응답을 반영한 앱 결과까지의 HTTP 구간은 **p50 4.292 s / p95 8.830 s**였습니다. 실제 C270 음성으로 한 정상 대여도 전사, 카메라·HX711 검수, SQLite 영수증, Uno ACK까지 연결됐습니다. [실물 거래 시험](../evaluation/raw/final-2026-12-13/physical-offline-02/physical-summary.json) · [음성 시도 원본](../evaluation/raw/final-2026-12-13/physical-offline-02/voice-live.json)

**현행 LLM의 동일 30문항 전후 비교를 완료했습니다.** Base와 Epoch 3의 생성 60건을 문항별로 대조했습니다. 판정 함수명과 인자 완전 일치는 **0/30→16/30 (+53.33%p)**였고 Epoch 3은 비정상 기본군 **10/15건**을 오승인·저장했습니다. 비교 후 5020 앱·브라우저와 카메라·Uno의 복구를 확인했습니다. [채점 집계](../evaluation/raw/final-2026-12-13/paired-complete/paired-analysis.json) · [서비스 상태 검증](../evaluation/raw/final-2026-12-13/paired-complete/presentation-verified.json)

### 증빙 위치

| 구분 | 경로와 기준 커밋 |
| --- | --- |
| 현재 데모 | `LabMate-final-demo`의 `feature/final-demo` `9f5eed2`와 실기 소스 변경. 검증 스냅샷 `LabMate-final-validation` `83b386d` |
| 소스·로그 이력 | `LabMate-demo-archive`의 `fdab29f` 및 로그 보존 커밋 `d6fe0bf`, 초기 R2 인계 `abb8caa`, R2 제출 후보 `194310f`, 중간 대여 실행 `0482c31` |
| 독립 STT | `LabMate-speech-korean-stt` `065c3c4`. F 측정 `dfbeee5`, 점수 기록 `72ad967` |
| 학습 원본 | `LabMate-training-handoff` `2dec65c`, 검증용 원본·릴리스 목록. 최신 거래 학습 `function_calling_mat/need_files`의 Colab·JSONL·ZIP |
| 12/13 검증 실행 | [`evaluation/raw/final-2026-12-13/`](../evaluation/raw/final-2026-12-13/) 아래 `paired-complete`에 LLM 전후 비교, `offline-02`에 초기 재생, `physical-offline-02`에 실물 거래. 같은 폴더에 `stt`, `vision`, `live`, `model-and-inputs.sha256` |
| 이번 재집계 | [`evaluation/outputs/final-performance-20261213/`](../evaluation/outputs/final-performance-20261213/) 아래 `reanalysis.json`, `*-rows.csv`, `yolo-*.csv`, `stt-web-f`, `collector-smoke`, 테스트·컴파일 로그 |
| 12/14 후속 검증 | `0f0ed90`과 활성 5020의 동결 소스·가중치. [촬영 3건](../evaluation/raw/field/shoot-1214.dwDf4J/) · [후속 실험 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/) · [실행 입력 해시](../evaluation/raw/final-2026-12-14/review.MsDWlZ/inputs.sha256) |

## 2. 프로젝트 개요와 최종 시스템 구성

LabMate는 실습 준비물을 조회하고 사용자의 대여·반납 요청을 카메라 검출, 저울 수치, 대여 장부와 대조하는 온디바이스 검수함입니다. Jetson의 5020 Flask 화면은 카메라 영상, 검출·무게, Qwen의 도구 입력과 출력, 장부, Uno 응답을 한 화면에 표시합니다. 물품명과 수량을 직접 말하거나 입력할 수 있고, 실습 주차 요청은 로컬 PDF 발췌를 통해 품목 목록을 얻습니다. [5020 실행 안내](../return_demo/README.md) · [Flask 경로](../return_demo/function_calling.py)

```mermaid
flowchart LR
    Mic[마이크 또는 키보드] --> Web[Jetson 5020 · 로컬 Whisper]
    Camera[C270] --> YOLO[EESOB FP16 · 네 품목 FP16]
    HX[HX711 · 로드셀] --> UNO[Arduino Uno]
    UNO -->|USB Serial 115200 baud| Web
    YOLO --> Web
    PDF[수업 PDF] --> RAG[로컬 준비물 조회]
    RAG --> Web
    DB[(SQLite 대여 장부)] --> Web
    Web --> Qwen[llama-server · Qwen3 Epoch 3]
    Qwen --> Calls[판정 · LED · LCD · 서보]
    Calls --> App[거래 형식 검증 · 영수증 · 장부 갱신]
    App --> DB
    App --> UNO
    UNO --> Devices[빨강·초록 LED · 16×2 LCD · 서보]
```

| 구성 | 현재 검증 환경 또는 고정값 | 일치 판단 |
| --- | --- | --- |
| Jetson | Orin Nano 8 GB 계열, Linux R36.4.4 / JetPack 6.2.1 계열, MAXN_SUPER 모드 2, aarch64, Python 3.10.12, TensorRT 10.3, Torch 2.8.0, Ultralytics 8.4.198 | Jetson 장치 트리·패키지·`nvpmodel -q`로 확인 |
| 검출 | `eesob.engine` FP16 `5cf88953…`, `return-components-fp16.engine` `4390e95e…`, 640×640, confidence 0.40, `cuda:0`. 두 번째 엔진은 첫 모델이 갖지 않는 클래스만 선택 | 배포 EESOB 60장 재실측. 네 품목 엔진의 Ultralytics 헤더를 제외한 TensorRT 엔진 바이트 해시 `6dc4be4e…`는 보강 FP16 비교 엔진과 동일 |
| 거래 Qwen | `labmate-qwen3-loans` = `LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf`, `4aa0faf8…`, llama.cpp Docker Jetson 이미지, GPU layers 99, context 4096, router `127.0.0.1:8082`, 동시에 모델 1개 | 실행 중 모델 alias와 읽기 전용 마운트 경로 확인. 192문항 초기 평가 모델은 해시 `9c7196b9…`의 별도 GGUF |
| 준비물 Qwen | alias `labmate-qwen3`, router 우선, `--server`로 재지정 또는 8081 경로. 현재 `models/qwen3-0.6b-labmate-Q8_0.gguf`의 해시 `c860b641…`는 초기 192문항 튜닝 파일과 다름 | PDF 정보 질문 5개에서 기대 용어를 검색 5/5, 사실이 맞는 답변 2/5. 11주차 거래용 준비물 추출에서 지정 부품 4/4 유지 |
| 비교 Qwen | `Qwen3-1.7B-Q4_K_M.gguf` `d2387ca2…`, context 2,048, reasoning budget 144 | 현행 계약의 동일 30문항 재생에서 문맥 초과 28건, 생성 2건, 네 도구 계약 통과 0건. [동일 입력 검증](../evaluation/raw/final-2026-12-14/review.MsDWlZ/compare-1.7b/matched-audit.json) |
| 음성 | C270 ALSA 16 kHz 모노 PCM16, `pywhispercpp 1.5.1`, CPU `ggml-base-q8_0.bin` `c577b9a8…`, 한국어·실습 프롬프트·반복 구절시 재전사 | 현행 웹 재생 24건과 일치. 12/08 S2는 `base.pt` CPU FP32. Q5_1·PyTorch는 파일 조건에 따른 대체 경로 |
| 저울/장부 | `weight_db.json` `e4e750f5…`, 최신 샘플 4초, 안정화 최대 6초, 샘플 4개 범위 ≤1.5 g. SQLite 거래 ID와 동일 영수증 재사용 | 현재 실행 명령에서 지정한 장부 경로까지 확인. 제품 계정과 섞이지 않게 재현용 DB를 사용 |

전체 SHA-256, 모델·설정·Colab 파일 경로는 아래 원본에 있습니다. [검증용 해시](../evaluation/raw/final-2026-12-13/model-and-inputs.sha256) · [실행 컨테이너 마운트](../evaluation/outputs/final-performance-20261213/container-mounts.txt) · [router 설정](../return_demo/fc/transaction-models.ini)

### Function Calling 계약과 장치 경계

거래 입력은 `user_command`, `yolo`(라벨·신뢰도·좌표), `weight_sensor`(상태·g·선택적 상자), `weight_db`(단품 g와 허용 g), `RAG_list`, `loan_db`입니다. 앱은 사용자 식별을 확인한 다음 해당 사용자의 장부 품목·수량만 모델에 전달합니다. llama-server의 `/apply-template`과 `/completion`에서 온도 0으로 한 번 생성한 결과를 파싱합니다. 도구 순서는 `transaction_success` 또는 `transaction_failure` → `set_leds` → `set_lcd` → `set_servo`입니다. 별도 `문 닫아줘`는 `set_servo(angle=0)` 한 건을 요청합니다. [계약](../return_demo/fc/contract.py) · [LLM 호출](../return_demo/fc/client.py) · [훈련 기록 비식별화](../return_demo/fc/training_log.py)

키보드 거래는 `POST /api/execute`에서 HTTP 202와 작업 ID를 반환하고, 웹 화면은 `GET /api/state`로 결과를 읽습니다. 거래에 쓰는 검출과 g는 요청 시점에 가져옵니다. 5020 카메라 입력은 1,280×720을 요청하고, 영상에서 선택한 ROI로 검수한 좌표를 원 좌표계로 돌립니다. 최신 검출을 확인할 수 없는 경우 모델에는 빈 검출 목록이 전달됩니다. 시연 녹화가 읽는 브라우저 프리뷰는 가로 800 px로 줄인 영상입니다. [카메라 처리](../check_materials.py#L616) · [5020 요청과 ROI](../return_demo/function_calling.py) · [이전 시스템 명세 pp. 2–6](../../Documents/LabMate-System-Pipeline-KO.pdf)

```json
{"name":"transaction_success","arguments":{"action":"return","processed_items":[{"item":"usb_cable","quantity":1}],"missing_items":[],"extra_items":[],"reason":"items_weight_and_loan_match"}}
```

성공에서는 초록 on·빨강 off, `Loan Approved` 또는 `Return Approved`, 품목별 둘째 줄, 서보 90°를 기대합니다. 실패에서는 빨강 on·초록 off, `Loan Denied` 또는 `Return Denied`, 빈 둘째 줄 목록, 서보 0°를 기대합니다. `normalize_tools`는 호출 구조와 인자의 형식·서보 각도를 검사합니다. `record_success`는 영수증의 멱등성 및 사용자 미반납 수량을 검사하지만, 모델이 승인한 품목·검출·무게의 의미적 일치를 다시 계산하는 경로는 없습니다. 화면에서 성공·DB 저장·LCD 오류를 각각 볼 수 있으며 DB 기록 후 장치에 명령하므로 장치 응답이 실패한 경우 장부와 물리 상태를 함께 확인해야 합니다. [SQLite의 트랜잭션 경계](../return_demo/fc/ledger.py) · [Uno 명령·ACK](../return_demo/fc/device.py) · [거래 순서](../return_demo/function_calling.py)

## 3. 개발 과정과 기술 선정

| 시점·커밋 | 설계 변경, 선택 근거와 원본 |
| --- | --- |
| 12/02 `a1fcf16`, `5dffaa0`, `4f9a504` | 공동 저장소·모델 후보·클래스 대응을 정리하고 로컬 PT 비교 및 수업 PDF RAG/카메라 화면을 연결. 회의 문서의 미정·예정 항목은 당시 안건. [회의 기록](meeting_decisions.md) · [초기 후보와 라이선스 기록](model_sources.md) |
| 12/03–08 `ca7380a`~`065c3c4` | tiny보다 한국어 핵심정보를 더 보존한 Whisper base 선택, PTT 첫 PCM 확인, 넓은 목록에서 5품목 프롬프트로 좁힘, 오보정 때문에 원문 선택. 독립 F 24건과 회귀 원본을 보존. [STT 기록](#실행과-독립-f-최종-성능평가) |
| 12/08–10 `05814ac`, `abb8caa`, `e06d6ce` | C270의 실제 검출을 로컬 Qwen에 전달하고 SQLite 결과를 확인. 초기 Qwen 오승인 사례에 대해 Python의 수량·가상 무게 검사로 차단을 검증. EESOB를 Uno·브레드보드 주 전문가로 선정. 카메라 ROI는 배경 오검출을 줄이는 보조 조작. [R2 인계](e2-handoff-and-hardware-integration.md) |
| 12/11 `ccc708b`, `194310f`, `2dec65c` | 원박스·본체·USB·HDMI 검출 부족을 네 품목 전문가 모델로 보강. PTQ/FP16 비교와 학습·검증 분할, Qwen Colab 원본과 Jetson GGUF 인계를 확보. 단계별 적재·숨겨진 내용물 검수는 설계 제안으로 기록. [학습 인계](../../LabMate-training-handoff/training/README.md) |
| 12/12 `0482c31` | 5019의 주차 통합 시연과 앞단 거래 화면을 검증. `need_files`에서는 실행 장부·LED·LCD·서보 기록을 도구 결과로 보내는 설명 기능을 구현했고 임시 DB·가상 시리얼로 테스트함. [12/12 구현·실행 기록](../../LabMate-qwen-execution-result/docs/qwen-execution-result.md) |
| 12/13 `aa3a7d9`, `9f5eed2`, `d6fe0bf`, `83b386d` | 5020에서 실시간 센서·로컬 Qwen·SQLite·Uno를 한 경로로 연결. CPU Whisper.cpp를 상주시키고 조회·거래 모델을 router에서 교대, 전사·도구·실행 로그를 남김. 최근 모델에 부분·전부 반납, 무게 혼동 및 네 도구 생성을 보강했으며 12/13 오승인은 여전히 재현됨. [5020 실패 기록](../../function_calling_mat/need_files/LabMate_5020_Notion.md) · [이전 5020 원본](../../LabMate-demo-archive/evaluation/archive/2026-12-13/README.md) |

### 실험 항목의 A·B·C·D 분류

A는 원본을 확인해 바로 인용할 수 있는 측정, B는 보존된 입력·로그의 추가 분석, C는 Jetson·현재 작업환경에서 실행하는 실험, D는 실물 조작·발화·현장 관찰이 필요한 실험입니다. 같은 주제에 여러 행이 있는 경우 각 행의 분모와 측정 범위를 적용합니다.

| 분류 | 실험과 처리 | 제출용 적용 |
| --- | --- | --- |
| A | STT tiny/base·프롬프트 개발, 독립 F S1/S2 24개 | CLI 개발 및 독립 비교. 현재 웹 수치 별도 |
| A | CircuitCoach/EESOB/네 클래스 TensorRT 정밀도 비교, EESOB 원래 배포 엔진 비교 | 기존 원본 재사용. 엔진·정밀도·테스트셋을 함께 표기 |
| A | 초기 Qwen3 튜닝 전후 192건, Colab/데이터, 5건 스모크 | 초기 계약과 해시 `9c7196b9…` 명시 |
| A | 초기 센서 보정, 현행 단품 기준표 및 하나씩 배치한 HX711 캡처 | 연속 샘플의 반복 안정성. 독립 질량 검증은 D |
| A | 기존 카메라·LLM·SQLite 및 가상 무게 R2, 실제 재료·Uno 응답 로그 | 버전과 실측·가상 조건 명시 |
| B | 192건 도구명·인자·무호출, 오승인·토큰 속도와 YOLO 3회 원자료 | 재집계 CSV·JSON 생성 완료 |
| B | 활성 17건의 입력→모델→장부→Uno, 브레드보드 두 건·SQLite 영수증 | 원본의 첫 세션 고정, 17건 기술 통계와 실패 사례 완료 |
| B | 기존 HX711·YOLO를 같은 입력으로 쓰는 규칙 판정 비교, 오프라인 LLM 전후 비교 | 재현 입력의 민감도 분석 26건과 동일 입력의 LLM 전후 비교 30문항 |
| C | 실제 웹 Whisper.cpp에 F 동일 WAV 24개 재생 | 새 CER·속도·RSS 확보. 마이크 녹음과 기능 성공률은 D |
| C | 배포 EESOB 엔진 FP16 60장·GPU 3회 및 동결 소스의 Base·Epoch 3 격리 각 30건 | 두 LLM의 생성 응답과 자원 로그 확보 |
| C | 네트워크 격리 실물 센서·Uno 입력 상태에서 텍스트 거래 25회 | 정상 대여·반납, 수량 부족·오품목·과중에 대한 DB·ACK·시간·자원 근거 확보 |
| C/D | 팀원이 발화한 1건을 같은 격리 실물 검증 환경에서 수집 | 정상 음성 대여의 전사·카메라·HX711·장부·Uno ACK 확인. 음성 정상·비정상 반복과 움직임 영상은 D |
| C/D | 12/14 Uno 리셋 후 빈 상판과 Uno 1개를 배치하고 격리 환경에서 촬영 | 텍스트 3건의 프레임·무게·장부·Uno, 정상 반납의 현장 장치 관찰 확보. [12/14 촬영 결과](#1214-uno-리셋-후-격리-촬영) |
| B | 최신 거래 학습·검증 2,052건의 라벨 재생성, 참조 질량 검수, 입력·문장 중복 대조 | 프롬프트·스키마·라벨 재생성 일치 2,052/2,052. 전체 입력 겹침 0, 정규화 명령 겹침 1 |
| C | Qwen3 1.7B 시연 설정에서 기존 30문항 추가 재생, SQLite 재시도·원자성 검증 | 1.7B 문맥 초과 28/30, 네 도구 계약 통과 0/30. 별도 장부 회귀 5/5 |
| C | 현행 RAG의 강의 사실 5문항, 근거 없는 주차 1문항 및 11주차 구조화 추출 | 사실 정답 2/5, 사실과 번호가 모두 정확한 답 1/5, 자료 없는 질의 1/1 거절, 지정 부품 4/4 |
| C/D | 격리 앱에서 C270 음성·실물·장부·Uno와 유사 질량을 촬영 | 음성 대여·빈 상판 거절·반납 3건 및 유사 질량 서보 실물 1건 확보. 실제 동작 종료 프레임과 독립 기준 추 시험은 D |
| C | 현행 Uno 스케치 컴파일, 기존 STT·12/12 앱 회귀, 읽기 전용 상태/자원 수집 | 테스트 로그 확보. 일부 이전 브랜치 회귀 실패 |
| D | 여러 품목·위치·다른 사용자·중복, 물리 LED·LCD·서보의 반복 영상, 마이크 포함 전체 루프 반복 | P0 통합 실험. 영상+시나리오 기대값으로 직접 판정 |
| D | 인증 또는 독립 기준 질량의 위치·하중별 오차, 같은 실물의 센서 융합 비교 | P0/P1. 하중 위치와 물품 수량을 팀원이 고정 |
| D | 음성 종료/입력부터 실제 동작까지 시간, 전체 루프 RAM·전력, 인터넷 차단 실물 실행 | FPS 영상과 자동 수집. isolated fixture 결과와 구분 |
| D | 7분 리허설·라이브 반복, 1분 백업 영상, 사람의 F 청취 검수 | P0/P1. 발표 파일·증빙의 동일 기준 유지 |

## 4. Vision 정량 결과

표의 GPU 값은 `trtexec`의 **회차별 중앙값·p95를 각각 세 회의 중앙값**으로 요약했습니다. batch 1, 640×640, 고정 입력, 단일 스트림, 회차 약 11초, 수량 평가 conf 0.40 / NMS IoU 0.70입니다. 정답 수량은 사진 전체의 클래스별 카운트가 모두 같을 때 일치입니다. TensorRT FP16/INT8 모드는 적용 가능한 층을 사용하고 INT8 PTQ에는 fallback 층이 있습니다. GPU compute 시간과 앱의 전처리·후처리·영상 주기를 각각 기록합니다. [회차별 수치](../evaluation/outputs/final-performance-20261213/yolo-timing-runs.csv) · [원본 위치와 집계](../evaluation/outputs/final-performance-20261213/yolo-comparison.csv) · [NVIDIA TensorRT 벤치마크 용어](https://docs.nvidia.com/deeplearning/tensorrt/latest/performance/benchmarking.html)

| 모델·정밀도 | 수량 일치 | GPU 중앙값 (ms) | GPU p95 (ms) | 엔진 (MB, 10⁶ B) |
| --- | ---: | ---: | ---: | ---: |
| CircuitCoach FP32 | 12/60 | 12.922 | 15.642 | 12.860 |
| CircuitCoach FP16 | 12/60 | 7.443 | 11.564 | 8.627 |
| CircuitCoach INT8 | 11/60 | 6.010 | 10.580 | 4.670 |
| EESOB 비교 빌드 FP32 | 25/60 | 11.260 | 14.846 | 12.737 |
| EESOB 비교 빌드 FP16 | 25/60 | 6.859 | 10.920 | 8.562 |
| EESOB 비교 빌드 INT8 | 24/60 | 6.036 | 10.040 | 4.590 |
| **EESOB 현행 배포 FP16 (12/13)** | **25/60 (41.67%)** | **9.645** | **20.049** | **8.546** |
| 보강 네 품목 FP32 | 6/7 (물품 1/2) | 14.742 | 14.965 | 12.758 |
| **보강 네 품목 FP16** | **6/7 (물품 1/2)** | **6.817** | **10.868** | **8.597**¹ |
| 보강 네 품목 INT8 | 6/7 (물품 1/2) | 5.789 | 9.778 | 4.638 |

¹ 배포 파일 8,597,727 B는 헤더·클래스 메타데이터를 포함합니다. 비교용 TensorRT payload는 8,596,996 B입니다. 현행 EESOB의 12/13 각 회차 GPU 중앙값은 13.797/7.518/9.645 ms, p95는 22.151/17.475/20.049 ms였습니다. 해당 시점 Jetson에서 다른 데모·프로세스가 실행되어 시간의 산포를 함께 제시합니다. EESOB 비교 빌드의 FP16은 FP32와 같은 수량 결과를 **1.64배** 빠른 GPU 중앙값으로 얻었고, INT8에서는 일치가 1/60 감소했습니다. [현행 EESOB 검출별 결과](../evaluation/raw/final-2026-12-13/vision/deployed-eesob-02/validation/fp16.jsonl) · [12/13 GPU 회차 로그](../evaluation/raw/final-2026-12-13/vision/deployed-eesob-02/)

클래스가 한 번 이상 나왔는지에 대한 이미지별 마이크로 F1은 EESOB 비교 FP32/FP16/INT8 **64.41/64.41/63.25%**, 배포 EESOB FP16 **64.41%**입니다. 배포 FP16은 정답 클래스·장면 쌍 80개 중 38개를 맞췄고 그 38개가 전체 예측입니다. 보강 네 품목은 **93.33/93.33/85.71%**입니다. 박스 IoU 기반 mAP의 측정값은 없습니다. 12/13 3회 배포 엔진 실행 중 Jetson RAM 평균/피크는 **6,211/6,250 MB**, `trtexec` 최대 RSS는 **151.11 MiB**였습니다. [F1·자원 집계](../evaluation/raw/final-2026-12-13/consolidated.json)

배포 해시가 같은 12/10 비교에서 EESOB는 Uno·브레드보드 쌍 **5/5**, 장면 합계 **25/60**, 물품 있는 사진 **20/55**를 맞혔습니다. CircuitCoach FP16은 쌍 0/5, 전체 12/60으로 EESOB가 전체 +21.67%p였습니다. EESOB는 Uno 14/15, 브레드보드 19/20, 서보 5/5, LED 0/25를 맞혔습니다. CircuitCoach를 전체 화면 또는 두 타일로 추가해도 전체 25/60이었고 타일의 추가 지연 중앙값은 71.42 ms(전·후처리 포함)였습니다. 두 번째 엔진은 소부품 보완 시험에서 네 반환 품목 전문 검출 쪽으로 변경했습니다. [12/10 배포 바이너리 비교와 장면별 결과](../../LabMate/benchmarks/yolo_tensorrt/runs/20261210_164432_KST_expert-check-hcnrTZ/comparison.json)

| 학습·수집 | 확인한 구성과 비교 |
| --- | --- |
| 소부품 PTQ/검증 | 500 보정 이미지와 별도 60 수량 검증 이미지. C270 1280×720 장면, 640×640 모델 입력, 보정/수량 검증 파일 해시·검수표 보존 |
| 네 품목 pilot | 9장 train, 혼합 val 1장, test 7장(물품 2, 빈 5), 20 epoch, INT8 보정에 train 9장. PT 기준 test **5/7**, 물품 **0/2**. 정밀도 런 단일 혼합 검증은 0/1씩 |
| 네 품목 보강 | 재촬영 98장(중복·기존 세트 해시 겹침 0), 검토해 train 78장·보류 20장, train에 네 클래스 박스 26/27/22/23개. CircuitCoach 초기값, imgsz 640, batch 1, seed 42, AMP off, 24 epoch, 546.943초. 별도 test 7장 중 PT **6/7**, 물품 **1/2**, 빈 배치 **5/5** |
| 보강의 한계 | 테스트 7장에서 총 +1장(+14.29%p), 재질·품목 수가 다양해질 때의 정확도는 D. FP16도 HDMI 1 누락·원박스 1 과검출. INT8 추가 Jetson 본체 1 누락을 관측하여 FP16 채택 |

다른 날의 실제 물품 장면을 추가한 뒤 카메라 자체와 앱의 두 엔진 병합을 각각 보고합니다. 관련 원본에 `best.pt` 해시 `cf1f962c…`, 라벨 검토표, 학습 설정, 학습 곡선, 두 Colab이 있습니다. [네 품목 보강 원본](../../LabMate-submission/benchmarks/yolo_tensorrt/runs/20261211_140408_KST_return-guided-review.y3ie0sxt/) · [YOLO Colab](../../LabMate-training-handoff/training/colab/LabMate_YOLO_Continue.ipynb) · [모델 소스](model_sources.md)

## 5. Qwen과 Colab 파인튜닝

### 초기 프로젝트 계약의 학습과 Jetson 평가

원본은 train **1,536**, validation **192**, 고정 test **192**입니다. `messages`와 정답 함수 또는 무호출 응답을 사용했습니다. 사용자 입력을 JSON 정규화해 세 분할 모두 서로 **0건** 중복이었고 train 내부는 **1,535** 고유 입력이었습니다. 원본 Colab에 Qwen3-0.6B 리비전 `f4863e37bee8eb683cd9261b13d9a87957ac7d88`, Tesla T4, LoRA r16·alpha 32, seed 0, 2 epoch, lr `2e-4`, batch 1, accumulation 16이 기록되어 있고 Hugging Face 평가 **66/192→164/192**가 인계에 남아 있습니다. Jetson 비교는 동일 `eval_set.jsonl`과 도구 스키마의 SHA-256 일치, Q8_0, `temperature=0`, `max_tokens=512`, context 8192에서 원본 결과를 확인했습니다. [초기 Colab 원본과 계속 학습](../../LabMate-training-handoff/training/README.md) · [Jetson 비교 파일 폴더](../../LabMate/evaluation/labmate_jetson/)

| 192문항 Jetson 원자료 재집계 | Base `9465e63a…` | 초기 튜닝 `9c7196b9…` |
| --- | ---: | ---: |
| 전체 함수·인자 또는 무호출 | 54/192 (28.13%) | 164/192 (85.42%), **+57.29%p** |
| 도구가 기대된 문항의 함수명 | 51/144 (35.42%) | 119/144 (82.64%) |
| 함수명과 인자 완전 일치 | 46/144 (31.94%) | 116/144 (80.56%), **+48.61%p** |
| 무호출 식별 / 그중 정답 텍스트 | 8/48 / 0/48 | 48/48 / 41/48 |
| 실패 거래에 성공 호출 | 1/32 | 18/32 |
| HTTP 지연 중앙값 / p95 | 772.75 / 1,327.89 ms | 894.20 / 4,646.47 ms |
| 서버 토큰 생성 중앙값 | 52.99 tok/s | 51.37 tok/s |

초기 튜닝의 전체 점수는 라우팅·무호출을 포함합니다. 기대 실패 32건에서 오승인이 늘어 전체 점수와 함께 제시합니다. 초기 튜닝 5건 스모크는 4/5(오승인 1)로 기능 확인에 사용합니다. 공개 후보 FunctionGemma 270M은 수업 후보·실험 로그 참고용입니다. 동일 최신 계약 아래에서 Qwen을 대체할 정량 근거는 현재 자료에서 확인하지 못했습니다. [재집계 행](../evaluation/outputs/final-performance-20261213/legacy-qwen-rows.csv) · [Qwen3 공식 모델 카드](https://huggingface.co/Qwen/Qwen3-0.6B)

수업 Function Calling 자료의 FunctionGemma·Qwen3 0.6B/1.7B 비교와 12/01 홈 폴더의 `stats_fg-ft_s*.log`, `stats_q06-ft_s*.log`는 테그라 로그입니다. 동일 LabMate 스키마·입력과 성능 산출의 연결 기록이 확인된 192문항 및 30문항만 모델 KPI로 사용합니다. 최신 거래 스키마의 노트북은 실제 입력·출력 예시로 보존했습니다. [수업 모델 비교](../../function_calling_mat/LLM_Function_Calling_Lab3.md) · [팀 모델 입출력 노트북](<../../LabMate-final-demo/LLM 입출력 형태.ipynb>)

### 현행 네 도구 계약과 Epoch 3

최신 거래용 `colab_inputs.zip`과 `colab_data`는 실제 **train 1,843 / validation 209**입니다. JSON 키 순서·공백을 정리한 전체 입력 기준 split 간 중복 **0**이고 동일 split 안에서도 고유 입력이 각각 1,843/209입니다. 정답은 판정·LED·LCD·서보 순서이며, 직접 품목, 주차 목록, 부분·전부 반납, 무게/수량 실패, 문 닫기를 포함합니다. 팀 Colab의 기본값은 같은 Qwen3-0.6B 리비전, LoRA r16/alpha 32/dropout 0.05, 기본 **2 epoch**, seed 0, lr `2e-4`, batch 1/accumulation 16, 프롬프트·패딩 loss 마스킹, 병합 뒤 Q8_0입니다. 제출 작업본과 실제 5020에서 사용한 Epoch 3 GGUF는 각각 639,446,816바이트이고 SHA-256 `4aa0faf8…`이 동일합니다. 팀이 보존한 Epoch 3 실행 기록의 학습·변환 출력과 배포 파일 지문은 아래에 링크했습니다. [최신 Colab](../../function_calling_mat/need_files/fine_tuning_colab.ipynb) · [실제 JSONL 폴더](../../function_calling_mat/need_files/colab_data/) · [거래 라벨 생성기](../../function_calling_mat/need_files/build_dataset.py) · [분할 확인](../evaluation/raw/final-2026-12-13/paired-complete/split-audit.json) · [제출 작업본의 GGUF](../../LabMate-submission/qwen3-0.6b-labmate-loans-epoch3-Q8_0.gguf) · [배포 파일 지문](../evaluation/raw/final-2026-12-13/model-and-inputs.sha256)

12/14에 팀의 거래용 Colab 노트북과 입력 ZIP을 해시 대조해 제출 작업본 `training/colab/`에 담았습니다. 기준 커밋 `0f0ed90`에서 분기한 최종 제출 브랜치에 노트북과 입력 ZIP을 포함했습니다. Colab에서 T4 런타임을 선택하고 ZIP을 올리면 기본 2 epoch 학습·평가와 Q8_0 변환을 재현하는 구성입니다. 노트북의 코드 셀 8개에는 실행 횟수와 출력이 저장돼 있지 않았습니다. 이 공개 노트북과 ZIP은 재현용 자료입니다. [Colab 노트북](../training/colab/fine_tuning_colab.ipynb) · [학습·검증 ZIP](../training/colab/colab_inputs.zip) · [파일 지문](../evaluation/raw/final-2026-12-14/review.MsDWlZ/training-audit/submission-bundle.sha256)

별도 보관한 배포 Epoch 3 실행 노트북의 T4 FP16 학습 출력에는 2에폭(232 step), 어댑터 재로드 후 추가 1에폭(116 step) 및 Q8_0 변환 완료가 기록되어 있습니다. 실제 입력 ZIP은 학습 1,843건·검증 209건으로 공개 재현용 ZIP과 건수는 같고 해시는 다릅니다. 같은 Colab 42문항에서 정규화한 전체 함수·인자·호출 순서 일치는 **2/42 (4.8%) → 21/42 (50.0%) → 24/42 (57.1%)**였습니다. 실패 거래의 서보 0° 일치는 2에폭 20/24에서 3에폭 18/24였습니다. 팀 보관본과 Jetson 실행·제출 GGUF의 해시는 일치했습니다. Jetson 30문항은 아래의 모의 Uno 재생으로, 거래 판정 함수와 인자만 같은지 채점했습니다. [실행 셀 출력과 원본 지문](../training/colab/epoch3-run-evidence.md)

ZIP의 라벨 생성 코드로 **2,052/2,052**건의 프롬프트·함수 스키마·라벨을 재생성해 원본과 일치했고, 현행 앱의 도구 정규화도 **2,052/2,052**건을 통과했습니다. 거래 1,924건의 실측·모의 기준 질량 표 검사는 전부 통과했습니다. 문 닫기는 학습 96건·검증 32건, 주차 목록이 포함된 거래는 학습 209건·검증 12건입니다. 정규화한 전체 입력의 학습·검증 겹침은 **0건**입니다. 문장만 정규화하면 “USB 케이블 1개 반납할게”가 학습 4건과 검증 1건에 공통으로 등장하며 센서·장부 입력은 달랐습니다. 자동 검사는 라벨 생성 일관성과 입력 중복을 확인했고, 팀의 물품·발화 의도 검수 기록은 후속 증빙입니다. [생성기 재채점과 분할 대조](../evaluation/raw/final-2026-12-14/review.MsDWlZ/training-audit/dataset-audit.json)

12/13 22:08–22:11 KST에 Jetson GPU에서 Base와 Epoch 3을 순서대로 실행해 같은 30문항의 전후 비교를 완료했습니다. 5020 발표 앱과 브라우저를 잠시 멈추고, 모델을 한 번에 하나씩 올리는 같은 llama.cpp, Q8_0, 문맥 길이 4,096, `temperature=0`, 최대 생성 896토큰 설정을 사용했습니다. 앱과 추론 컨테이너의 네트워크에는 루프백만 있었습니다. 시험 계획의 SHA-256과 요청 순서, 예상 판정, 카메라 박스, 무게 입력이 초기·중단 실행과 일치했고 양쪽의 생성 응답을 30건 모두 확인했습니다. 별도 시험용 SQLite와 모의 Uno를 사용했습니다. 최신 학습·검증 ZIP을 기준으로 정규화한 명령의 정확 중복은 0/30이며 기능 유형과 생성 템플릿 수준의 독립성은 미확인입니다. [시험 계획](../evaluation/raw/final-2026-12-13/paired-complete/test-plan.json) · [문항별 전후 비교](../evaluation/raw/final-2026-12-13/paired-complete/same-input-pairs.csv) · [격리 설정](../evaluation/raw/final-2026-12-13/paired-complete/container-network.txt)

| 격리 거래 시험 | Base | Epoch 3 |
| --- | ---: | ---: |
| 생성 응답 | 30/30 | 30/30 |
| 판정 함수명 일치 | 4/30 (13.33%) | 19/30 (63.33%) |
| 판정 인자 완전 일치 | 0/30 | 16/30 (53.33%) |
| 판정 함수명과 인자 완전 일치 | 0/30 | **16/30 (53.33%)** |
| 네 도구 함수명과 호출 순서 일치 | 0/30 | 19/30 |
| 기본 정상 요청 승인 | 0/10 | 10/10 |
| 기본 비정상 요청 거절 판정 | 0/15 | 1/15 |
| 기본 비정상 요청 오승인·SQLite 저장 | 0/15 | **10/15** |
| 판정·장부·모의 표시 모두 일치 | 0/25 | 10/25 |
| LLM 템플릿+생성 p50 / p95 | 1.258 / 2.265 s | 2.914 / 3.655 s |
| 전체 거래 재생 p50 / p95 | 1.282 / 2.298 s | 2.938 / 3.683 s |
| 생성 속도 중앙값 | 50.63 tok/s | 50.48 tok/s |
| 요청당 생성 토큰 평균 | 53.23 | 138.60 |
| llama.cpp 작업자 최대 RSS | 812.48 MiB | 807.57 MiB |
| 거래 구간 Jetson RAM 피크 | 5,889 MB | 6,433 MB |
| 거래 구간 Jetson VDD_IN 평균 / 피크 | 16.05 / 18.38 W (149표본) | 16.68 / 19.96 W (360표본) |

Base는 19건에서 함수 1개, 8건에서 함수 3개를 반환했고 3건에는 JSON 구문 오류가 있었습니다. 30건 모두 앱의 네 도구 계약을 통과하지 못해 거래가 저장되지 않았습니다. Epoch 3은 판정 함수와 인자가 모두 일치한 비율이 53.33%p 높았으나, 수량 부족·무게 불일치 10건을 오승인·저장했고 LCD 인자 오류 6건과 장부 검증 오류 1건이 남았습니다. 이 결과는 카메라·저울 입력을 재생한 모의 거래이며 실제 카메라·Uno를 사용한 별도 25건은 §7에 보존합니다. [결과 집계와 실패 분류](../evaluation/raw/final-2026-12-13/paired-complete/paired-analysis.json) · [Base 원본](../evaluation/raw/final-2026-12-13/paired-complete/labmate-qwen3-base/transactions.jsonl) · [Epoch 3 원본](../evaluation/raw/final-2026-12-13/paired-complete/labmate-qwen3-loans/transactions.jsonl)

두 모델의 초당 생성 토큰 중앙값은 비슷했습니다. Epoch 3은 요청당 생성 토큰 수가 많아 템플릿과 생성을 합친 지연이 길었습니다. 두 모델 모두 GPU에 29/29층을 올렸고, GPU 예약 크기는 모델 604.15, KV 448.00, 계산 버퍼 38.34 MiB를 합한 **1,090.49 MiB**였습니다. 작업자 RSS 피크는 프로세스의 `VmHWM`이고 보드 RAM·VDD_IN은 첫 요청 시작부터 마지막 요청 완료 사이의 250 ms 주기 tegrastats 값입니다. 이 수치는 시연 앱과 브라우저를 멈춘 모의 거래의 보드 부하입니다. [llama.cpp 로그](../evaluation/raw/final-2026-12-13/paired-complete/llama.log) · [프로세스 메모리](../evaluation/raw/final-2026-12-13/paired-complete/process-memory.jsonl) · [시스템 자원 CSV](../evaluation/raw/final-2026-12-13/paired-complete/reanalysis/offline-tegrastats.csv) · [함수·지연 그래프 원본 CSV](../evaluation/raw/final-2026-12-13/paired-complete/reanalysis/offline-transaction-rows.csv)

초기 `offline-02`에서는 Jetson 메모리 부족과 연결 종료로 양쪽 생성이 겹친 문항이 11개였고 함수명·인자 일치는 0/11→6/11이었습니다. 실물 시험 뒤의 `paired-rerun`은 Base 예열 뒤 중단돼 본시험 0건이었습니다. 재개 직후의 보조 CPU 실행은 Unix 소켓 경로 오류로 생성 0건에서 종료했습니다. 새 GPU 비교 완료 후 발표 앱과 브라우저를 이전 실행 인자와 장부 경로로 복구했고, 5020의 카메라와 Uno 연결을 확인했습니다. [초기 재생 원본](../evaluation/raw/final-2026-12-13/offline-02/) · [OOM 이벤트](../evaluation/raw/final-2026-12-13/offline-02/oom-events.log) · [중단 세션](../evaluation/raw/final-2026-12-13/paired-rerun/) · [CPU 오류 로그](../evaluation/raw/final-2026-12-13/cpu-paired-retest.hZDkYO/relay.log) · [발표 서비스 복구 검증](../evaluation/raw/final-2026-12-13/paired-complete/presentation-verified.json)

### Qwen3 1.7B 시연 설정의 추가 비교

12/14에 배포 화면의 Qwen3 1.7B Q4_K_M을 **기존과 같은 30문항**으로 실행했습니다. 평가 계획 파일 해시와 카메라·저울·장부를 포함한 앱 입력 **30/30**이 Base·Epoch 3 원본과 일치했습니다. 시연 앱이 열린 상태에서 같은 격리 model router를 사용했고, 재생은 전용 SQLite와 모의 Uno로 분리했습니다. 1.7B의 현행 문맥 한도 **2,048 토큰**에서 **28/30건**이 HTTP 400으로 생성 전에 종료됐습니다. 해당 프롬프트 길이는 **2,049–2,076 토큰**이었고 정상군 10건이 모두 포함됩니다. 생성된 `X1`·`X5`도 각각 도구 형식과 함수 개수 오류로 끝났습니다. 판정 함수·인자 일치는 **Base 0/30, Epoch 3 16/30, 1.7B 0/30**, 1.7B의 영수증은 **0건**입니다. 생성 가능한 2건의 속도 중앙값 **27.10 tok/s**는 해당 두 응답의 측정값입니다. 본 비교의 결론은 현행 1.7B 설정에서 거래 계약을 처리하지 못했다는 것입니다. 두 정밀도와 문맥 설정을 통제한 모델 성능 비교에는 별도 시험이 필요합니다. [문항별 CSV](../evaluation/raw/final-2026-12-14/review.MsDWlZ/compare-1.7b/same-input-comparison.csv) · [동일 입력·장부 감사](../evaluation/raw/final-2026-12-14/review.MsDWlZ/compare-1.7b/matched-audit.json) · [원본 요청과 로그](../evaluation/raw/final-2026-12-14/review.MsDWlZ/compare-1.7b/)

### 현행 PDF 검색과 준비물 조회

12/14 격리 router의 `labmate-qwen3` Q8_0으로 실제 5020과 같은 `rag_answer`와 `weekly_items` 함수 경로를 실행했습니다. PDF 5종에서 검증할 사실을 한 주차에 하나씩 정했습니다. 검색 발췌문에 기대 근거가 들어간 경우 **5/5**, 사실이 맞는 답변 **2/5**, 사실과 인용 번호가 모두 맞는 답변 **1/5**입니다. 12주차 포트 문항은 1883·8883을 둘 다 `1`로, 13주차 필수 키는 `required` 대신 `angle`로, 14주차 Q8_0은 `LoRA`로 답했습니다. 15주차는 역할을 맞혔지만 발췌문이 하나인 상태에서 `[2]`를 인용했습니다. 30주차는 발췌문도 모델 호출도 없이 자료가 없다는 응답을 반환했습니다. 11주차 거래용 추출은 PDF p. 5의 확인 품목 우노·USB·브레드보드·서보 **4/4**를 각 1개로 반환했습니다. 표본은 이 여섯 질문과 추출 한 건입니다. [질문·채점 CSV](../evaluation/raw/final-2026-12-14/review.MsDWlZ/rag/graded-questions.csv) · [발췌와 실제 답변](../evaluation/raw/final-2026-12-14/review.MsDWlZ/rag/answers.jsonl) · [11주차 추출](../evaluation/raw/final-2026-12-14/review.MsDWlZ/rag/weekly-materials.json)

사실 질문 5건에서 전체 중앙값은 **21.167 s**, 모델 HTTP 중앙값은 **1.744 s**, PDF 읽기·검색 등 앞단 시간 중앙값은 **19.531 s**입니다. PDF 페이지를 매 요청 읽는 경로에서 시간이 많이 들었습니다. 향후 PDF 인덱스 재사용과 답변의 인용 번호·숫자 대조를 별도 평가할 수 있습니다. [시간 집계](../evaluation/raw/final-2026-12-14/review.MsDWlZ/rag/summary.json)

## 6. 음성 개발 수치와 현행 웹 전사

| 측정 | 원본 범위 | 수치 |
| --- | --- | --- |
| 초기 tiny → base | 같은 6개 녹음, Jetson CPU | 핵심 7/14→9/14, CER 29.3→19.0%, 중앙값 1.928→4.021 s |
| 추가 개발 S1→S2→S3 | A 12개, 동일 base CPU FP32 | 핵심 22/33→31/33→31/33, CER 16.59→11.37→12.80%, S2 유지 |
| **독립 F S1→S2** | 2명 × 12개, 총 103.875 s, 기준 290자 | 핵심 **37/62→51/62** (+22.58%p), 문장 **6/24→14/24** (+33.33%p), CER **22.76→15.17%**, 중앙 3.181→3.378 s |
| **5020 웹 Q8_0 재생** | **동일 F 24개**, 12/13 worker, 6품목 프롬프트, 재전사 코드 포함 | 실패 0/24, **50/290 CER 17.24%**, A 23/145, C 27/145, **중앙 3.540 s**, 최대 7.563 s, 로딩 0.661 s, 워커 최대 RSS 235.6 MiB |
| 독립 확인 실행 | 같은 WAV 파일과 12/13 고정 워커, 별도 시간대 | 24개 전사 지연 중앙값 3.125 s, p95 3.393 s, 워커 RSS 234.4 MiB. 부하 차이로 지연 수치 변동 |

고정 워커를 동일 기준표와 대조한 채점은 핵심 **51/62**, 문장 **14/24**, 품목 **18/18**, 주차·수량 각 **8/10**, 의도 **17/24**였습니다. C270 실사용 상태에 남은 한 음성 요청은 녹음 **5.250 s**, 디코딩 **3.405 s**, 녹음 종료→전사 **3.410 s**였습니다. 원본 청취는 아직 팀 확인 항목입니다. [채점표와 자동 기록](../evaluation/raw/final-2026-12-13/stt/deployment-score.json)

현재 웹의 CER은 CLI S2보다 2.07%p 높게 관측됐고 최대 RSS는 약 573.7 MiB 작았습니다. 프롬프트·런타임·부하가 함께 변했으므로 이 차이를 양자화 단독 효과로 사용하지 않습니다. f08의 `네 대` 수량과 f11의 `다시 세어`가 여전히 깨지고, C f02에는 `while.`이 끼었습니다. 사람의 음원 청취는 REFERENCE/STT 오류를 구별할 후속 확인입니다. 기존 STT 인계의 전사 확인 후 사용자 제출 요구와 달리 현행 5020 녹음 종료는 거래를 자동 진행합니다. 오인식으로 장부를 바꾸는 실패가 가능한 경로이므로 같은 명령을 입력과 음성으로 함께 검증합니다. [현행 전사 JSONL·시트](../evaluation/outputs/final-performance-20261213/stt-web-f/) · [고정 워커 교차 실행](../evaluation/raw/final-2026-12-13/stt/summary.json) · [기존 독립 F 원자료](../../LabMate-speech-korean-stt/tmp/stt/lab-final/profiles.bwD4RI/)

## 7. 센서·하드웨어와 물리·재생 평가

### 결선, 보정과 등록 실측값

| 연결 | 확인한 설정·코드 |
| --- | --- |
| Jetson↔Uno | USB 데이터 연결, 115200 baud, 한 포트 세션에서 `WEIGHT_G … RAW …`, `tare`, `led`, `lcd`, `page`, `servo`, `status`. 조사 시 `/dev/ttyACM0`의 이름 있는 Arduino 장치 사용 |
| 로드셀↔HX711↔Uno | DOUT D4, SCK D5, 전원·공통 GND. 기본 계수 `−940 counts/g`, `tare`와 `cal <g>` 명령. 리셋 뒤 보정 상태는 다시 확인 |
| 장치 출력 | 빨강 D6, 초록 D7, 서보 D9, 1602 I²C LCD SDA A4/SCL A5. 실제 status는 `LCD_ADDR 0x27` 사례. 명령 ACK와 LED 점등·서보 도달을 따로 확인 |
| 카메라·마이크 | Logitech C270, `/dev/video0` 또는 `/dev/v4l/by-id/`, ALSA `plughw:CARD=WEBCAM,DEV=0`. UI 검수 사각형은 가림·배경을 줄이도록 상판에 맞춤 |

12/11의 명목 500 g 물 보정에서 보정 전 9표본 평균 **499.293 g**(편향 −0.707 g), 보정 후 7표본 평균 **500.003 g**(편향 +0.003 g, MAE 0.029 g), 빈 상판 7표본 평균 **−0.129 g**였습니다. 보정 직후 같은 질량을 재사용한 값입니다. 병·물량의 참질량과 별도 위치/하중을 확인한 시험은 D입니다. 이 세션의 약 −939.03 counts/g는 RAW와 반올림된 g로 역산한 값이며 당시 보드 식별자는 현재 시리얼과 다릅니다. 구매 품목·수량·가격은 영수증과 팀 합계로 확인해야 합니다. [보정 원본·시리얼](../../LabMate/data/weight-capture-20261211.MPl3KpsU/) · [Uno 펌웨어](../hardware/labmate_loan/)

| 등록 단품 | 기준 g · 허용 g | 연속 8표본 범위 g | 평균 / 최대 절대 편차 g |
| --- | ---: | ---: | ---: |
| USB | 36.38 ±3.00 | 36.34–36.50 | 0.036 / 0.12 |
| HDMI | 46.53 ±3.00 | 46.51–46.55 | 0.014 / 0.02 |
| Arduino Uno | 26.20 ±3.00 | 26.13–26.26 | 0.041 / 0.07 |
| 서보 | 11.05 ±3.00 | 11.01–11.07 | 0.019 / 0.04 |
| 초음파 | 8.43 ±3.00 | 8.28–8.48 | 0.044 / 0.15 |
| 큰 브레드보드 | 69.97 ±3.00 | 69.58–70.00 | 0.069 / 0.39 |
| 중간 브레드보드 | 31.97 ±3.00 | 31.90–32.00 | 0.022 / 0.07 |
| 작은 브레드보드 | 13.61 ±3.00 | 13.54–13.66 | 0.035 / 0.07 |
| Jetson 원박스 | 368.88 ±7.38 | 368.83–368.92 | 0.022 / 0.05 |
| Jetson 본체 | 302.40 ±6.05 | 302.23–302.47 | 0.058 / 0.17 |
| 빈 키트 상자 | 171.35 ±3.43 | 171.26–171.51 | 0.045 / 0.16 |
| 구성품 포함 상자 | 383.12 ±7.66 | 383.09–383.17 | 0.026 / 0.05 |

허용치는 거래 판정 범위입니다. 12/11의 USB 60–80 g은 참고값이었고 현행 USB 36.38 g은 시연에 쓰인 대체 케이블 실측입니다. 초기 구성품 포함 상자 424.32 g은 당시 포장 조건·보정계수를 적용한 과거 측정입니다. 본체 302.40 g은 케이블 연결 상태이므로 재현 시 배선 장력과 장비 조건을 적습니다. [등록값 원자료 CSV](../evaluation/raw/final-2026-12-13/weight-reference-samples.csv) · [현행 기준 JSON](../evaluation/raw/final-2026-12-13/weight-db.json) · [같은 날 단품 캡처 5종](../evaluation/raw/final-2026-12-13/scale-captures-20261213.json)

12/13의 후속 단품 각각 4샘플을 비교한 평균 절대편차는 USB 0.273 g, HDMI 0.407 g, Uno 0.497 g, 초음파 0.105 g, 서보 0.068 g이며 Uno의 최대 편차 0.64 g입니다. Uno·초음파 각각 1개의 34.63 g 기준 합에 대한 실물 반납 34.82 g은 장부와 90° ACK까지 확인했습니다. `tare`는 10개 RAW 평균을 쓰고 스케치 폴링은 500 ms입니다. 장착 보드 바이너리 자체의 해시는 미확인 상태입니다. [실물 복합 정상 사례](../evaluation/raw/final-2026-12-13/live/823bb959adc7400586ebdf56f5926294.json) · [HX711 스케치](../hardware/labmate_loan/LabMateHx711.h)

### 실제 운용 과정과 단계별 시간

| 측정 | 범위 | 수치와 해석 |
| --- | --- | --- |
| 12/09 초기 C270+Qwen+SQLite | 정상·누락 2건. 정상 SQL UPDATE 2·INSERT 2, 누락 쓰기 0. 누락에서 Qwen 오류가 있어도 당시 DB 차단 통과 | 초기 Python 게이트가 담당한 부분. 현재 5020 판정 정책과 실행 경로가 다름 |
| 12/10 초기 C270+가상 무게 | 정상 56.3 g, 과중 70.0 g, 물품 누락 56.3 g | HTTP 2.127/2.013/1.979 s, 정상 저장·두 실패 차단, Qwen은 세 건 모두 승인 제안 |
| 12/11 R2 제출 리플레이 | 저장 C270 검출·가상 무게·별도 SQLite | 실제 로컬 Qwen **4/4**, 성공 가정을 강제한 Python 차단 검증 **8/8**. 당시 게이트 경로 |
| 실제 5020 21:19 세션 17건 | 10 음성/7 키보드, Qwen 호출과 실제 Uno 연결. 완료 수 17, 판정 승인 7·거절 8·유효 판정 없음 2 | 저장 7건, 세 장치 ACK 기록 15/17, 코드 오류 2/17. 실행 의도별 정답 표가 없는 운용 표본이므로 15/17은 프로토콜 응답 빈도 |
| 실제 5020 앱 처리 구간 | 17건 `TrainingAttempt.begin → finish` / 같은 기록의 decision 요청 | 앱 **p50 6.956 s / p95 13.615 s**, LLM **p50 6.824 s / p95 13.385 s**. 앱 구간은 대체로 녹음 이후이며 음성 종료부터 물리 동작까지 별도 계측 |
| 초기 `offline-02` Epoch 3 격리 재생 | 30건, 텍스트/캐시된 센서/모의 Uno. 전체 p50 / p95 | **3.862 / 4.803 s**. LLM HTTP 3.824 s, DB 값 조회 2.485 ms (30), 장부 갱신 4.841 ms (21), 모의 Serial 0.235 ms (23), 각 중앙값 |
| 데모 프로세스 유휴 15초 | 실제 5020 대기, 500 ms, 29표본 | Jetson RAM 중앙 5,468 / 피크 5,477 MB, VDD_IN 평균 **6.68 W**, 피크 6.864 W |
| 초기 `offline-02` Epoch 3 자원 | 로드 완료~모델 종료 사이의 경계 초 제외, 250 ms, 460표본. Jetson 다른 서비스도 실행 중 | RAM 중앙 **6,987 MB**, 피크 **7,455 MB**, swap 피크 **3,810 MB**. VDD_IN 평균 **16.73 W**, 피크 **20.86 W** |
| **네트워크 격리 실물 25거래** | Uno·초음파·추를 실제 배치, 카메라·HX711·Qwen·시험 DB·실제 Uno. 요청 송신→Uno ACK를 반영한 결과 폴링 | **p50 4.292 s / p95 8.830 s**, 평균 4.861 s. 개별 요청 구간 381표본의 RAM 평균/피크 **6,301/6,366 MB**, VDD_IN 평균/피크 **15.33/17.68 W** |
| **네트워크 격리 실물 음성 1건** | C270 실제 발화, Uno 1개·25.28 g, 로컬 STT/Qwen·시험 DB·실제 Uno. 전사 중 상태 관측→ACK를 반영한 결과 관측 | **11.517 s**. 녹음 5.250 s, 디코딩 2.981 s, 녹음 종료→전사 응답 3.291 s, 전사 완료 관측→앱 결과 관측 8.502 s. SQLite 영수증 1건, 초록·LCD 승인·서보 90° ACK |

기본 25건을 품목별로 풀면 정상대여·정상반납 각각 5/5, 오품목 판정 일치 1/5·DB 무변경 5/5, 수량 부족 0/5·오저장 5, 과중 0/5·오저장 5입니다. 총 SQLite 기대 변화는 15/25, 모의 장치 응답은 11/25였고, 자유문 결과 생성은 현재 5020 측정 범위에 없습니다. 예외 5건 중 미등록 기준·무게 미수신은 LCD 형식 오류, 다른 사용자 장부는 Qwen 승인 후 SQLite 차단, 불안정은 거절, 가림은 부족 거절이나 품목 ID 불일치입니다. 첫 짧은 예열 요청은 **6.719 s**였습니다. [25건·예외 원본](../evaluation/raw/final-2026-12-13/offline-02/labmate-qwen3-loans/transactions.jsonl)

보조 집계에서 에너지 근사는 거래 활성 448표본 구간의 **17.03 W × 약 112 s ≈ 1,907 J**입니다. 그 창의 CPU 평균 44.0%, GPU 평균 91.7%, RAM 피크 7,455 MB입니다. 위 표의 460표본은 로드 후 대기 초도 포함합니다. 별도 프로세스의 CPU STT 전사 293표본 창은 VDD_IN 평균 10.64 W/피크 11.29 W, RAM 피크 6,306 MB였습니다. [표본 창이 기록된 원본](../evaluation/raw/final-2026-12-13/consolidated.json)

실험 장비 입력 레일 VDD_IN은 Jetson 시스템 지표입니다. 배터리·전원 전체와 외부 전원 장치의 소비전력은 별도 측정 범위입니다. 실제 요청 데이터만으로는 STT·카메라 추론·Arduino 물리 이동의 개별 시간 경계를 동시에 복원할 수 없습니다. [초기 카메라 검증](../../LabMate/evaluation/labmate_jetson/r2_camera_llm_return_test/20261209T135054+0900/verification.json) · [초기 R2 실험 원본](../../LabMate-e2-handoff/evaluation/labmate_jetson/r2_camera_llm_return_test/20261210T163424+0900-r2-demo-vlA7o4/) · [R2 4건](../../LabMate-submission/evaluation/labmate_jetson/r2_camera_llm_return_test/20261211-submission-qwen.0m3CeE/verification.json) · [R2 차단 8건](../../LabMate-submission/evaluation/labmate_jetson/r2_camera_llm_return_test/20261211-submission-guard.ODl1xc/verification.json) · [실물 17건 CSV](../evaluation/outputs/final-performance-20261213/active-transactions.csv) · [전력 재분석 CSV](../evaluation/outputs/final-performance-20261213/offline-tegrastats.csv) · [tegrastats 단위](https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html)

### 센서 융합 효과와 한계

동일 fixture 26건에서 접근 조건을 고정하고 `YOLO만 = 수량 일치`, `무게만 = 질량 허용`, `결합 = 두 조건 모두 충족`을 오프라인으로 비교했습니다. 25건 기본 시나리오와 물리적으로 존재하나 카메라에서 가린 1건을 사용했습니다. **YOLO 20/26(76.92%), 무게 24/26(92.31%), 결합 25/26(96.15%)**로, 결합은 각각 **+19.23%p / +3.85%p**입니다. 정상 10건과 가림 1건의 보존, 15건 다른 품목·수량·질량 조건의 구분을 함께 봅니다. 무게가 비슷한 서보와 초음파는 카메라가 구별하고, 검출이 일치하는 과중 fixture에서는 저울이 구별했습니다. 가림은 결합 규칙도 거절했습니다. 일부 질량과 박스는 구성한 값입니다. 이 점수는 규칙 비교이며 배포 Qwen의 비정상 저장 **10/15**와 구분해 발표합니다. [경우별 판정·기준 질량](../evaluation/raw/final-2026-12-13/offline-02/fusion-fixture.json)

실물 브레드보드 2건에서 검출 수량 단독은 두 건 모두 통과하고, 등록 허용 범위에 따른 규칙 결합은 **2/2**, 실제 Qwen 판정은 무게 기준상 **0/2**였습니다. 같은 현장의 비교점 두 건으로 해석합니다. 첫 로그 138.26 g에서 DB 영수증 없음, 두 번째 152.77 g에서 실기 SQLite 영수증과 서로 다른 LED/LCD/서보 0°·90° ACK를 확인했습니다. [138.26 g 원본](../evaluation/raw/final-2026-12-13/live/37f889630a4c4878b6dd6b625784f685.json) · [152.77 g 원본](../evaluation/raw/final-2026-12-13/live/e2e4152a58c2485abfae1f580b202a0c.json)

12/11의 실물 세 건은 원박스 단독 **369.24 g**, 원박스+HDMI **416.66 g**, HDMI를 요청한 빈 상판 **0.12 g**입니다. 그 세 건의 YOLO·무게·결합 규칙은 각각 **3/3**이었고 두 센서 결합이 더 좋은 구분을 만드는 실물 사례는 별도 수집이 필요합니다. [12/11 물리 입력 세 행](../evaluation/raw/final-2026-12-13/live/legacy-fusion-cases.json)

**12/13 격리 실물 25건의 같은 입력**을 독립 재채점한 결과 YOLO만 **20/25**, 무게만 **25/25**, 규칙 결합 **25/25**였습니다. UNO를 요청한 오품목 입력은 초음파 7.82–7.91 g으로 UNO 허용 범위와 겹치지 않아 이 실물 배치에서는 저울만으로도 거절할 수 있었습니다. 결합의 실물 효과는 검출이 같은 과중 5건에 나타났습니다. 유사 질량·가림에서의 효과는 앞 26건의 통제 입력 수치로 제시하고 물리 반복을 추가합니다. 실제 Qwen의 승인/거절 일치는 같은 실물 25건에서 **15/25**, 판정 사유·인자까지 정확한 것은 **10/25**였습니다. [실물 센서별 동일 행 CSV](../evaluation/outputs/final-performance-20261213/physical-offline-trials.csv)

**12/14에는 유사 질량 오품목을 실물로 1회 확인했습니다.** 초음파 센서 한 개 대여를 요청하고 서보모터 한 개를 올렸습니다. HX711 **10.39 g**은 요청 품목의 허용 범위 **5.43–11.43 g** 안에 들었고 카메라는 `servo` 1개를 검출했습니다. 같은 입력의 질량 단독 규칙은 승인, 카메라 단독과 두 조건의 결합 규칙은 거절입니다. 실제 Qwen도 거절했고 장부 추가는 0건, Uno 응답은 빨강·`Weight Mismatch`·0°였습니다. 물품 불일치와 실제 모델이 반환한 사유 코드의 차이를 결과에 남겼습니다. [촬영 프레임](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/photos/B2-SIMILAR-1.jpg) · [동일 입력 세 방법과 장부 대조](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/servo-similar-mass-audit.json) · [전체 요청 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/servo-similar-mass-result.json)

### 외부 경로를 격리한 실물 25건

동결 코드 `83b386d`의 5020 앱과 llama.cpp를 별도 네트워크 공간에서 실행했습니다. 양쪽 모두 `lo`만 있었고 외부 IP 경로가 없었습니다. Jetson의 브라우저 접속은 로컬 Unix 소켓을 거쳐 5020으로 전달했습니다. C270 카메라, HX711·Uno USB 연결, 판정·SQLite·LED·LCD·서보 경로를 같은 실험에 사용했습니다. 기존 발표 장부와 분리한 시험용 SQLite에서 요청마다 사용자를 나누었고 반납은 1개를 사전 대여 상태로 만들었습니다. 팀원이 상판을 비운 뒤 재영점의 안정값 0.02 g을 확인했습니다. [네트워크 기록](../evaluation/raw/final-2026-12-13/physical-offline-02/app-network.txt) · [모델 컨테이너](../evaluation/raw/final-2026-12-13/physical-offline-02/container-network.txt) · [영점 실측](../evaluation/raw/final-2026-12-13/physical-offline-02/tare-after.json)

| 시험 | 현장 배치와 실측 범위 | 승인·거절 일치 | 기대 SQLite 처리 일치 | 오승인 저장 |
| --- | --- | ---: | ---: | ---: |
| T1 정상 대여 5회 | Uno 1개, 25.72–25.92 g | 5/5 | 5/5 | 0 |
| T2 정상 반납 5회 | Uno 1개, 25.71–25.83 g | 5/5 | 5/5 | 0 |
| T3 품목 불일치 5회 | Uno 요청에 초음파 1개, 7.82–7.91 g | 5/5 | 5/5 | 0 |
| T4 수량 불일치 5회 | Uno 2개 요청에 1개, 25.67–25.86 g | 0/5 | 0/5 | 5 |
| T5 무게 불일치 5회 | Uno 1개와 YOLO에 잡히지 않은 추가 물품, 31.13–31.22 g | 0/5 | 0/5 | 5 |

최종 승인·거절 정확도 **15/25 (60%)**, 정상 승인율 **10/10**, 비정상 검출률 **5/15 (33.33%)**, 판정 함수명·인자 모두 일치 **10/25 (40%)**, 장부 일치 **15/25 (60%)**, 기대 LED·LCD 명령 응답·서보 ACK 일치 **15/25 (60%)**입니다. T3의 장부는 그대로였고 5건 모두 기대했던 품목 오류 대신 `weight_mismatch`를 반환했습니다. 네 함수·장부·장치 ACK·LCD 기대 문구를 함께 맞춘 것은 **10/25 (40%)**입니다. 팀원은 T4에서 초록 LED·`Loan Approved / Arduino*2`·문 열림, T3에서 빨강 LED·`Weight Mismatch`·문 닫힘을 확인했습니다. T5에서 Uno 허용 상한은 29.20 g이며, 실측 31.13–31.22 g의 5건 모두 SQLite 반납 영수증과 초록·`Return Approved`·90° ACK가 남았습니다. 이때 현장 관찰에는 빨강·무게 불일치·문 닫힘이 남아 있습니다. 같은 시험 ID의 물리 영상으로 대조하기 전까지 이 5건의 장치 위치는 확정하지 않습니다. [25건 통합 원본](../evaluation/raw/final-2026-12-13/physical-offline-02/physical-transactions.jsonl) · [SQLite 독립 대조](../evaluation/raw/final-2026-12-13/physical-offline-02/physical-receipts.csv) · [팀원 관찰](../evaluation/raw/final-2026-12-13/physical-offline-02/operator-observations.json)

텍스트 요청부터 ACK가 포함된 HTTP 결과까지 **평균 4.861초, 중앙값 4.292초, 최소 3.401초, 최대 9.926초, P95 8.830초**였습니다. 앞 거래와 30초 미만 간격으로 실행한 22건은 평균 4.276초, 중앙값 4.230초, P95 5.008초였습니다. 25건의 Qwen 템플릿·생성 왕복은 평균 4.647초, 중앙값 4.100초입니다. 카메라·저울은 배치마다 먼저 안정화했으며 브라우저 표시와 기구 이동 완료는 별도 타임스탬프가 없습니다. 판정 사유는 Qwen의 사유 코드를 UI에서 표시합니다. 액션 결과를 받아 별도 설명을 생성하는 LLM 호출은 현행 소스에 없습니다. [HTTP와 단계별 원본](../evaluation/raw/final-2026-12-13/physical-offline-02/physical-transactions.jsonl) · [시간 집계](../evaluation/raw/final-2026-12-13/consolidated.json)

같은 격리 상태에서 팀원이 C270으로 “아두이노 우노 한 개 대여할게요”라고 말한 시험도 완료했습니다. 5.250초 녹음에서 디코딩 2.981초, 녹음 종료→전사 **3.291초**, 전사 확인→HTTP 결과 **8.502초**였습니다. 서버 상태 폴링으로 관측한 전사 시작→결과는 **11.517초**였습니다. Uno **25.28 g**을 인식하고 대여 영수증을 만들었으며, Uno가 초록 LED·`Loan Approved / Arduino*1`·90°를 응답했습니다. 음성 1건은 텍스트 25건 집계 밖에 보존했습니다. [음성 원본 전사·호출·응답](../evaluation/raw/final-2026-12-13/physical-offline-02/voice-live.json)

T5 다섯 건의 Uno 로그에는 초록 LED·`Return Approved`·90°가 남았고, 시도의 물리 상태에 대한 팀원 구술은 빨강 LED·`Weight Mismatch`·문 닫힘이었습니다. 서로 다른 관찰을 함께 보존했으며 해당 다섯 건의 물리 움직임은 개별 영상으로 확인하지 못했습니다. 추가 물품을 바꾼 **61.49 g** 시험도 카메라에서 Uno 1개만 검출됐고, 반납이 승인돼 별도 SQLite 영수증과 초록 LED·`Return Approved`·90° ACK가 남았습니다. 하중을 바꾼 추가 시험은 25건 집계 밖입니다. [팀원 관찰 원본](../evaluation/raw/final-2026-12-13/physical-offline-02/operator-observations.json) · [61.49 g 추가 시험](../evaluation/raw/final-2026-12-13/physical-offline-02/wrong-mass-recheck.jsonl) · [추가 배치 프레임](../evaluation/raw/final-2026-12-13/physical-offline-02/photos/T5-R1.jpg)

실물 거래의 개별 요청 구간 381표본에서 CPU 평균은 **30.7%**, GPU 평균은 **93.7%**였습니다. 거래 사이 대기를 포함해 세 블록을 연결한 468표본의 RAM 평균/피크는 **6,306/6,366 MB**, VDD_IN 평균/피크는 **15.28/17.75 W**였습니다. 같은 실험에서 0.5초 단위 `ps`로 조회한 앱·STT·llama.cpp 작업자의 RSS는 별도에 있습니다. [블록별 자원 CSV](../evaluation/outputs/final-performance-20261213/physical-offline-tegrastats.csv) · [실물 tegrastats 원본](../evaluation/raw/final-2026-12-13/physical-offline-02/tegrastats.log) · [프로세스 RSS 샘플](../evaluation/raw/final-2026-12-13/physical-offline-02/process-memory.jsonl)

### 발표용 5020에서 T5 재검증

12/13 22:46 KST에 C270과 HX711을 사용해 무게 불일치 반납을 한 번 재시험했습니다. 영점 확인값은 **0.03 g**, Uno 단독 4표본의 중앙값은 **26.21 g**이었습니다. 추가 물품을 얹은 반납 요청에서 카메라가 Uno 1개를 검출했고, 모델에 전달된 안정 무게 **63.34 g**은 허용 상한 **29.20 g**을 넘었습니다. 모델은 `transaction_success`를 반환했고, 시연용 SQLite에 시험 사용자의 반납 영수증 1건이 저장돼 미반납 수량이 1→0으로 바뀌었습니다. 같은 요청의 Uno 응답은 초록 LED, `Return Approved / Arduino*1`, 서보 90°였습니다. [Uno 단독 측정](../evaluation/raw/field/uno-t5.5RSomJ/uno-only.json) · [추가 무게 배치 프레임](../evaluation/raw/field/uno-t5.5RSomJ/photos/T5-LIVE-1.jpg) · [반납 실행과 Uno 응답](../evaluation/raw/field/uno-t5.5RSomJ/t5-live-result.json) · [SQLite 영수증 대조](../evaluation/raw/field/uno-t5.5RSomJ/t5-live-ledger.json)

22:50 KST에는 C270 녹화 중 서보 닫힘 응답 0°를 확인한 뒤 같은 반납 시험을 한 번 실행했습니다. 카메라는 Uno 1개를 검출했고 판정에 **63.14 g**이 전달됐습니다. 예상 판정은 무게 불일치로 인한 반납 거절이었고, 실제로는 `transaction_success`와 시연용 장부의 반납 영수증 1건이 다시 기록됐습니다. Uno 응답은 초록 LED, `Return Approved / Arduino*1`, 서보 90°였습니다. 55초 영상의 00:42는 반납 요청, 00:48은 결과가 확인된 시점입니다. 영상에는 상판 배치와 검출이 담겼으며 LED·LCD·서보 상태는 Uno 응답으로 확인했습니다. [C270 촬영 MP4](../evaluation/raw/field/uno-t5.5RSomJ/filmed-recheck.J3ox8w/c270-t5.mp4) · [시간 대조표](../evaluation/raw/field/uno-t5.5RSomJ/filmed-recheck.J3ox8w/video-event-index.json) · [거래와 Uno 응답](../evaluation/raw/field/uno-t5.5RSomJ/filmed-recheck.J3ox8w/t5-result.json) · [SQLite 영수증](../evaluation/raw/field/uno-t5.5RSomJ/filmed-recheck.J3ox8w/t5-ledger.json)

### 12/14 Uno 리셋 후 격리 촬영

Jetson에서 `0f0ed90`의 5020을 시험 전용 SQLite로 실행했습니다. 앱과 모델 컨테이너에는 루프백만 있었고 시연 화면은 로컬 소켓으로 전달했습니다. 팀원이 Uno를 리셋한 뒤 빈 상판 영점을 다시 확인했습니다. 초기 `ERR LCD_I2C_TIMEOUT` 뒤 첫 시험에서 LCD가 `0x27`로 다시 연결됐으며 세 거래 모두 표시 응답을 받았습니다. [앱 네트워크](../evaluation/raw/field/shoot-1214.dwDf4J/app-network.txt) · [모델 네트워크](../evaluation/raw/field/shoot-1214.dwDf4J/container-network.txt) · [사용 모델·중량 기준 해시](../evaluation/raw/field/shoot-1214.dwDf4J/use-models.sha256) · [리셋 직후 상태](../evaluation/raw/field/shoot-1214.dwDf4J/after-board-reset.json)

| 조건 | 검출 · 안정 무게 | 판정 · 미반납 수량 | Uno 응답 | 요청→ACK 결과 | 영상 요청→결과 |
| --- | --- | --- | --- | ---: | --- |
| 빈 상판에서 Uno 대여 | 0개 · 0.00 g | `missing_items` 거절 · 0→0 | 빨강 · `Missing Item` · 0° | 7.629 s | 03:40→03:48 |
| Uno 1개 정상 대여 | Uno 1개 · 26.32 g | 승인 · 0→1 | 초록 · `Loan Approved` · 90° | 6.932 s | 05:37→05:44 |
| 같은 사용자 정상 반납 | Uno 1개 · 26.25 g | 승인 · 1→0 | 초록 · `Return Approved` · 90° | 3.908 s | 05:46→05:50 |

시험 장부에서 승인 영수증 두 건, 대여 행 한 건과 반납 행 한 건을 대조했습니다. C270은 6분간 4,320프레임을 기록했고, 프레임과 상태 수집 모두 읽기 오류 0건이었습니다. 거래 시간에 완전히 포함된 tegrastats 78표본의 RAM 피크는 **5,310 MB**, VDD_IN 평균/피크는 **14.34/17.18 W**였습니다. 현장 사용자는 마지막 반납에서 **초록 LED, `Return Approved / Arduino*1`, 문 열림**을 확인했습니다. C270 영상에는 상판과 검출이 담겼고, 세 요청의 지연은 Uno 응답을 반영한 앱 결과까지의 시간입니다. 이번 3건은 텍스트 요청입니다. [C270 촬영](../evaluation/raw/field/shoot-1214.dwDf4J/video/c270.mp4) · [현장 관찰](../evaluation/raw/field/shoot-1214.dwDf4J/operator-observation.json) · [영상 시간·장부·자원 대조](../evaluation/raw/field/shoot-1214.dwDf4J/video-event-index.json) · [거래별 자동 CSV](../evaluation/raw/field/shoot-1214.dwDf4J/integrated/attempts.csv) · [시험 장부](../evaluation/raw/field/shoot-1214.dwDf4J/test-loans.sqlite3)

### 12/14 격리 음성 대여·거절·반납

이날 5020 격리 앱에서 C270 마이크, YOLO, HX711, Epoch 3, 시험 SQLite와 실제 Uno를 이어서 검증했습니다. 같은 시험 사용자가 우노를 음성으로 대여한 뒤 상판을 비우고 같은 대여를 요청했으며, 마지막에 우노를 올려 음성으로 반납했습니다. 세 요청에서 **장부 0→1→1→0**, 승인 영수증 2건, 빈 상판 영수증 0건을 확인했습니다. [전사·영상 시각·SQLite 감사](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/voice-audit.json) · [거래별 CSV](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/live/attempts.csv) · [C270 실험 영상](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/video/c270.mp4)

| 음성 조건 | 카메라·HX711 | 판정과 Uno 응답 | 녹음 종료→전사 | 전사 시작 관측→ACK 포함 앱 결과 관측 | 영상 결과 |
| --- | --- | --- | ---: | ---: | --- |
| 정상 대여 | Uno 1개, 26.36 g | 승인, 초록·`Loan Approved`·90° | 3.190 s | 7.997 s | 04:03.5 |
| 빈 상판 대여 | 0개, −0.04 g | `missing_items`, 빨강·`Missing Item`·0° | 2.912 s | 9.473 s | 05:13.0 |
| 정상 반납 | Uno 1개, 26.38 g | 승인, 초록·`Return Approved`·90° | 2.986 s | 7.156 s | 05:44.8 |

각 녹음은 5.250초였습니다. 대여 두 건에서 “한 개”가 “함께”로 전사됐고, 모델 결과는 1개 대여와 빈 상판 거절이었습니다. 별도 준비 단계에서 `문 닫아줘`가 `문 다 다져.`로 전사돼 거래 거절로 처리됐고, 이후 정상 문 닫기 음성에서는 `set_servo(0)` 응답을 받았습니다. 앞선 키보드 대여와 문 닫기 시도는 별도 행입니다. 현장 팀원은 핵심 3건의 LED·LCD·문이 의도대로 동작했다고 확인했습니다. 지연은 약 200 ms 주기로 관측한 서버 상태이며 물리 동작 시점은 휴대폰 원본으로 함께 대조해야 합니다. 각 구간에 포함된 tegrastats 107표본에서 RAM 피크 **5,061 MB**, VDD_IN 평균/피크 **12.89/17.00 W**였습니다. [현장 관찰](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/operator-observations.json) · [실행 로그와 센서 시계열](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/live/) · [앱 네트워크 격리](../evaluation/raw/field/shoot-1214.dwDf4J/app-network.txt) · [모델 네트워크 격리](../evaluation/raw/field/shoot-1214.dwDf4J/container-network.txt)

### 코드 검증과 남은 실패 사례

- 12/14 음성 거래 3건과 유사 질량 1건을 **60초 백업 영상**으로 편집했습니다. C270 영상에 해당 요청의 장부·Uno 기록을 표시했습니다. 원본은 6,238프레임이며 C270 촬영 오류 0건입니다. 실제 LED·LCD·서보의 물리 동작 시점은 휴대폰 원본으로 대조하는 항목입니다. [12/14 백업 MP4](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Demo-60s.mp4) · [C270 원본 프레임 시각](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/video/frame-times.csv) · [편집 실행 코드](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/make-voice-backup.py)
- 음성 촬영에서 수집기가 처리 중 결과가 비어 있을 때 실행 로그를 요청해 HTTP 404가 **183건** 추가됐습니다. 같은 시각의 정상 상태 행과 **7건**의 완료 로그를 확인하고 시각 계산에는 정상 상태 행을 사용했습니다. 측정 수집기는 완료 ID가 있을 때만 증빙을 읽도록 고쳤으며, 이전 결과→처리 중→새 결과 순서의 회귀 시험에서 새 로그 1건을 수집하고 404가 0건임을 확인했습니다. [촬영 수집 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/live/summary.json) · [회귀 결과](../evaluation/raw/final-2026-12-14/review.MsDWlZ/collector-audit/result.json)
- 12/14에 현행 SQLite 경로의 별도 장부 회귀 **5/5**를 확인했습니다. 동일 대여 ID의 동시 호출 4회는 대여·영수증을 한 번 기록했고, 같은 ID로 대여자를 바꾼 요청은 거절됐습니다. 수량 초과 반납은 중간 쓰기까지 롤백됐으며 타인 반납은 실제 대여량을 유지했습니다. 동일 정상 반납을 두 번 호출했을 때 반납 행은 한 건이었습니다. [실행 코드와 SQLite 결과](../evaluation/raw/final-2026-12-14/review.MsDWlZ/ledger-audit/)
- 기존 STT 오디오·어휘 회귀 **15/15** 통과. 동결 소스의 Uno 빌드 성공, flash **15,568/32,256 B**, 정적 RAM **1,126/2,048 B**. 실행 중인 보드에 업로드는 하지 않았습니다. 5020 수집기 스모크는 `/api/state` 12표본, tegrastats 15표본, 읽기 오류 0건이며 새 거래를 보내지 않았습니다. [STT 테스트 로그](../evaluation/outputs/final-performance-20261213/stt-tests.txt) · [Uno 컴파일 로그](../evaluation/outputs/final-performance-20261213/arduino-compile.txt) · [수집기 스모크](../evaluation/outputs/final-performance-20261213/collector-smoke/)
- 12/12 `need_files` 시제품 회귀를 현재 공유 계약 파일과 함께 재실행한 결과 **12개 테스트에서 실패 어설션 8, 오류 1**을 기록했습니다(한 테스트의 borrow/return 하위 실패 각 1개 포함). 이전 레거시 계약의 결과이므로 5020 통과율에 포함하지 않습니다. 이전 스냅샷으로 재현할 때 실행 경로와 Python 계약 파일 지문을 함께 고정합니다. [시제품 회귀 원출력](../evaluation/outputs/final-performance-20261213/legacy-need-files-tests.txt)
- 비정상 수량·무게의 승인과 LCD 문구 불일치는 제출에 직접 영향을 줍니다. 예를 들어 격리 30건 중 LCD 형식 오류 6건, 대여수량 초과로 저장 중단 1건이었습니다. 이전 52건 비교의 **30/52**나 1.7B의 두 사례는 계약·가중치가 바뀌기 전의 개발 근거입니다. 팀이 정책 변경을 승인할 때까지 현재 설정으로 오류율과 위험 범위를 기록합니다. [기존 52건](../evaluation/outputs/transaction-baseline.jsonl) · [원인별 기록](../../function_calling_mat/need_files/LabMate_5020_Notion.md)
- 실제 17건 중 음성 `정무, 반납할게요`처럼 전사와 물품 해석이 변형된 사례, `while.` 접두, 정상 범위의 오거절, DB 저장 뒤 장치 ACK까지 간 오승인이 있습니다. 설계상 가능한 개선은 전사 확인/취소, 무게·수량과 대여 장부의 독립 대조, 승인-출력 장애 처리, 정확한 고의 오류 및 유사 질량 사례의 추가 검수입니다. [팀 원본 로그](../evaluation/raw/final-2026-12-13/live/)
- 12/11 화면 녹화 두 건은 167.58초·154.20초의 구버전입니다. 원박스+HDMI 과배치 거절, 원박스 단독 저장, 빈 상판에서 HDMI 요청 거절을 프레임으로 대조했습니다. 기존 실물 화면과 12/13의 DB·Uno·격리 증거를 묶은 **60초 백업 영상**도 확인했습니다(1280×720, 20 fps, 1,200프레임). 현행 5020의 실제 서보·LED 동작과 차단 상태를 동시에 보여주는 현장 영상은 팀이 촬영합니다. [기존 화면 녹화](../../LabMate/Video/) · [프레임 확인표](../evaluation/raw/final-2026-12-13/live/video-selected.jpg) · [60초 백업](../evaluation/raw/final-2026-12-13/LabMate_Backup_Demo.mp4)

## 8. 강좌 이론·기술 매핑과 AI 검증

| 강좌 주제 | 실제 적용과 보고서 근거 |
| --- | --- |
| 11주 Serial | Jetson↔Uno 115200, HX711 수신, 최신·안정 샘플, `OK`와 `ERR`/타임아웃, LED 핀·LCD I²C·서보 응답 구분. [강의 PDF](../documents/11주차_Serial통신_Lab1.pdf) |
| 13주 Function Calling I | 도구 스키마·인자·액추에이터 호출과 Jetson llama-server, 같은 입력의 함수명/인자/무호출 분모. [강의 PDF](../documents/13주차_FunctionCalling_I.pdf) |
| 14주 Function Calling II | 커스텀 데이터 분할·LoRA·GGUF·Jetson 비교, 초기 192와 별도의 거래 계약. [강의 PDF](../documents/14주차_FunctionCalling_II_Fine_Tuning.pdf) |
| ONNX/TensorRT·PTQ | 고정 입력 export, calibration 500, FP32/FP16/INT8의 GPU 지연과 수량 정확도 비교, 동시 모델 메모리 제약. [벤치마크 재현](../benchmarks/yolo_tensorrt/README.md) |
| AIoT 지표 | 개발 시 모델 크기·지연·정확도의 Pareto 비교, GPU compute/HTTP/물리 루프와 Jetson RAM·VDD_IN 분리. 현재 단계별 중앙값에서 LLM 호출의 비중 확인. Roofline의 FLOP/byte 계측은 후속 범위 |
| 12주 MQTT·15주 BLE | 주차별 RAG 준비물·용어 자료로 사용. 실제 제어 연결은 USB Serial. [12주 PDF](../documents/12주차_MQTT통신_Lab2.pdf) · [15주 PDF](../documents/15주차_BLE통신_Lab4.pdf) |

| 단계 | AI 활용 예 | 확인 및 수정 |
| --- | --- | --- |
| 초기 조사·저장소 구성 | Codex에게 수업 요건, 공개 라이선스와 로컬 모델 후보, 공통 폴더와 제외 패턴 정리를 요청 | PDF pp. 5–11, 실제 파일·라이선스, `git check-ignore`로 확인. 원본 가중치의 배포 권리는 별도로 확인 |
| STT 용어·테스트 설계 | 실습 문서와 카탈로그에서 품목과 예상 발화 추출, 지연·정규화 실험 정리 | 팀원이 음성 녹음, Codex가 입력 해시·PCM·실기 전사·판정표를 대조. 음원 전수 청취 서명은 팀 후속 검수 |
| 팀 학습·디버깅 | 도구 입출력 초안, 실패 사례 요약과 품목 라벨 검토에 AI 사용 기록 | 라벨 78장 선별·검토 기록과 학습 ZIP을 확인. LLM 생성 데이터의 팀 검수 인원·수정 건수·원래 프롬프트 확인은 대기 |
| 최종 검증 | 사용자 요청 예시 “기존 측정 자료를 확인하고 현재 환경에서 자동 진행 가능한 실험은 직접 실행” | Codex가 F 24개 전사·CER과 기존 원본을 재계산하고 1.7B 문맥 오류 28건을 원본 요청에서 확인했습니다. 팀원이 실물과 발화를 맡았고 Codex가 영상 시각·Uno·SQLite를 대조했습니다. |

AI 내역은 최종 PDF의 전용 절과 PPT의 전용 슬라이드에 같은 검증 사례를 넣습니다. 참고문헌 확인 날짜는 2026-12-13입니다. [초기 AI 활용 기록](ai_usage.md) · [STT 상세 AI 기록](#이력-ai-활용)

## 9. 보고서·발표자료에 넣을 대표 수치

아래 행을 공통 수치 대장으로 사용합니다. 실험 목적·환경·분모·방법·오류는 위 각 절을 인용하고 그래프에는 비교군 이름과 동일 분모를 적습니다. 현장 실측 결과가 들어오면 표와 해당 발표 그래프를 함께 갱신합니다.

| 권장 슬라이드 | 제목과 수치 | 근거 범위 |
| --- | --- | --- |
| 음성 선택 | **독립 F 핵심 59.68→82.26%, 문장 25.00→58.33%, CER 22.76→15.17%** | 개발 CLI S1/S2, 2명·24개. 현행 웹 24개는 **CER 17.24%, 전사 p50 3.54 s** |
| 전문가 모델 | **CircuitCoach 12/60→EESOB 25/60**, Uno·브레드보드 쌍 EESOB **5/5**, FP16/INT8 비교 빌드 **6.859/6.036 ms**, **25/60 vs 24/60** | 60장 전체 수량, FP32·FP16·INT8 그래프는 §4의 비교 빌드 값. 실제 배포 FP16 재측정 **9.645 ms**, 25/60 |
| 네 품목 보강 | **물품 장면 0/2→1/2**, 전체 **5/7→6/7** | 빈 장면 5 포함한 소규모 비교. 최종 보강 FP16 엔진의 선택과 HDMI 누락 한계 |
| LLM 튜닝 | 초기 192문항 **54/192→164/192 (+57.29%p)**. 현행 계약의 같은 30문항에서 함수·인자 **0/30→16/30 (+53.33%p)** | 각각의 검증 계약과 모델 해시는 §5. 초기 기대 실패 오승인 **1/32→18/32**, 현행 기본 비정상군 오승인·저장 **10/15** |
| 현행 LLM 지연·자원 | 생성 속도 **50.63→50.48 tok/s**, 재생 p50 **1.282→2.938 s**, Epoch 3 장치 RAM 피크 **6,433 MB**·VDD_IN 평균 **16.68 W** | 동일 30문항. 시연 앱·브라우저를 내린 Jetson의 모의 거래 |
| 거래 모델 선택 | **Epoch 3 함수·인자 16/30**, **1.7B 문맥 초과 28/30**, 계약 통과 **0/30** | 동일 30개 입력. 1.7B는 시연 preset의 2,048토큰 한도. 생성 속도 27.10 tok/s는 생성된 2건의 중앙값 |
| 인터넷 차단 실물 거래 | **정상 10/10**, **비정상 오승인·저장 10/15**, HTTP p50/p95 **4.292/8.830 s**, 평균 **15.33 W** | 텍스트 25건, 실물 C270·HX711·Uno. 음성 1건에서 전사 시작→ACK 결과 관측 **11.517 s**. 기구 이동이 끝나는 시점의 지연은 미계측 |
| 리셋 후 5020 촬영 | **빈 상판 거절 1/1**, **우노 정상 대여·반납 2/2**, 장부 **0→1→0** | 12/14 격리 텍스트 3건. 요청→ACK **7.629 / 6.932 / 3.908 s**, C270 6분, LCD 표시 응답 3/3 |
| 격리 음성 시연 | **대여·빈 상판 거절·반납 3/3**, 장부 **0→1→1→0** | 12/14 한 블록. 전사 시작 관측→ACK 포함 결과 **7.997 / 9.473 / 7.156 s**, RAM 피크 **5,061 MB**, VDD_IN 평균 **12.89 W** |
| 센서 비교 | **20/26 → 24/26 → 25/26** (YOLO / 무게 / 결합) | 같은 fixture의 결정적 규칙 분석, 실기 Qwen과 구분. 152.77 g 오승인→장부→장치 ACK 사례를 보여줌 |
| 유사 질량 실물 | **서보 10.39 g**, 초음파 허용 **5.43–11.43 g** | 1건에서 질량 단독 승인, 카메라 단독·결합 거절. 실제 모델도 거절, 저장 0건 |
| PDF 조회 | 근거 검색 **5/5**, 사실 정답 **2/5**, 사실과 인용 번호 일치 **1/5** | 주차별 질문 5건. 답변 전체 p50 **21.167 s**, 11주차 거래용 지정 부품 **4/4** |
| 기존 실제 운용 로그 | 앱 p50/p95 **6.956/13.615 s** | 실제 5020의 17건. 앱 내부 단계 로그의 처리 시간이며, 입력에서 물리 동작 종료까지의 시간은 현장 영상에서 계측 |

발표 문장 예시. “EESOB는 Uno·브레드보드 쌍 5/5를 맞혀 주 전문가 모델로 채택했습니다. FP16 비교 빌드는 FP32와 같은 수량 결과를 유지하면서 GPU 중앙값을 줄였습니다.” “온디바이스 거래 모델은 세 개의 장치 도구를 생성하지만, 실물 로그에서 무게가 범위를 벗어난 반납이 저장됐습니다. 단일 센서 비교와 실제 승인 정확도를 각각 측정했습니다.” 라이브에서는 실물 배치→검출·무게→네 호출→전후 장부→실물 장치→정상 반납 순서를 보여 줍니다. 7분 구성은 구조 1분, 실험 2분, 라이브 3분, 역할·AI·한계 1분이고 질의응답은 3분입니다.

## 10. 기말 평가항목 대응표

상태는 2026-12-14까지의 확보 근거입니다. P0은 필수 또는 감점 관련, P1은 고득점 추가 근거입니다.

| 평가항목 | 요구사항 | 현재 확보한 근거 | 추가로 필요한 작업 | 충족 상태 |
| --- | --- | --- | --- | --- |
| R1 | Jetson 온디바이스 LLM이 FC로 판단·제어 | 앱·컨테이너 루프백 확인. 12/13 실물 텍스트 25건·음성 1건, 12/14 음성 거래 3건의 감지·함수·DB·Uno 결과 | 같은 모드에서 수업 라이브 시연 | 완료 |
| R2 | Jetson 전문가 모델 출력이 LLM 판단 입력 | 실기 YOLO 박스가 `model_input.yolo`에 포함된 17건과 배포 모델의 60장 원본 | 발표 화면에서 한 거래의 검출→실제 호출 입력을 제시. **P1** 물품 장면을 보강 | 완료 |
| R3 | 실제 물리 센서 ≥1 | C270 영상·마이크, HX711 g/RAW, USB 연결 확인 | 결선도와 시연 영상에 표시 | 완료 |
| R4 | 실제 액추에이터 ≥1 | 실제 Uno 응답·펌웨어 컴파일. 현장 사용자가 초록/빨강 LED·LCD와 서보 열림/닫힘을 직접 확인 | 정상·거절 양쪽의 실제 움직임을 발표용 한 영상에 추가 | 완료 |
| R5 | 팀 데이터로 Colab LLM FT·GGUF Jetson 배포 | 초기 192문항·현행 30문항 전후 비교, Colab 2+1에폭 실제 출력과 배포 GGUF 지문 확인. 공개 재현 ZIP과 실제 실행 원본은 별도로 식별 | [학습·변환 증빙](../training/colab/epoch3-run-evidence.md) | 충족 |
| R6 | 적용한 수업 이론·기술 표시 | Serial·FC I/II·PTQ·AIoT 적용 위치와 수치 매핑 | 보고서 PDF에 동일 표 포함 | 완료 |
| E1 (25) | 자동 통합·최적화·정밀도·E2E·메모리 | 감지–판정–DB–ACK, TensorRT 수치, 텍스트·음성 HTTP 지연, Jetson RAM·VDD_IN 및 SQLite 회귀 5/5 | **P0** 수량·과중 오승인·오저장 10/15. **P1** 입력부터 실제 장치 동작 종료까지 영상 계측과 음성 자원 반복 | 부분 충족 |
| E2 (25) | 학습 데이터 품질·분할·전후 비교 | 초기 192문항, Colab 동일 42문항과 Jetson 동일 30문항 비교, 공개 데이터 2,052건 라벨 재생성과 전체 입력 겹침 0 | 물품·발화 의도에 대한 팀 검수 기록 | 부분 충족 |
| E3 (10) | 안정 라이브와 온디바이스 입증 | 60초 백업, 격리 실물 거래와 12/14 음성 대여·거절·반납 3건, 장부·Uno 응답과 현장 관찰 | **P0** 전체 리허설 반복, 입력과 실물 액추에이터가 같은 화면에 담기는 영상, 수업 라이브. 과중·수량 오류와 OOM 이력 포함 | 부분 충족 |
| E4 (10) | 수업 기술 ≥3개를 정확히 적용하고 근거 설명 | Serial, Function Calling, LoRA, TensorRT와 수치·효과 | 보고서에 동일 매핑 수록. 시연과 질의에서 적용 근거 제시 | 완료 |
| E5 (10) | 보고서 필수 항목·실패와 한계 데이터 | 최종 보고서 PDF에 구조·결선, 성능·한계, 구매 내역, 팀원 합의와 출처 수록 | 제출 경로에서 로컬 PDF 제출 | 완료 |
| E6 (10) | 제출 GitHub·README 재현성 | 공개 제출 브랜치의 실행 소스·README·Colab 노트북·입력 ZIP·결과 해시와 Release | 팀 외 Jetson에서 설치·실행 검증 | 부분 충족 |
| E7 (10) | 7분 이내 전달·3분 Q&A | 최종 PPT 9장과 7분 발표자 노트, 60초 백업 영상 | 실제 리허설·발표·질의응답 확인 | 확인 필요 |
| B1 (+10) | 양쪽 제출물에 AI 프롬프트·검증·수정 | 보고서와 PPT의 별도 절에 실제 프롬프트와 장부·로그 대조, 수집기 수정 사례 수록 | 평가 시 원본과 회귀 결과 제시 | 완료 |
| B2 (+5) | 이종 센서 결합 효과와 여러 실물 액션 | 통제 입력 26건 및 실물 25건의 세 방식. 서보 10.39 g 유사 질량에서 질량 단독 승인, 카메라·결합 거절. LED·LCD·서보 응답과 현장 관찰 | **P1** 유사 질량·가림 반복과 물리 움직임 영상. 실제 Qwen의 사유 불일치와 과중·누락 오승인 분석 | 부분 충족 |

우선 제출 체크. R1 위반 시 E1·E3 0점, R2/R4 미충족 시 E1 최대 12점, R5 미충족 시 E2 0점, GitHub·README 미제출은 E6 0점과 추가 −5점입니다. 보고서에는 추가 구매 **2만 원 이내**, 품목·수량·가격·합계를 넣고, 팀 역할·기여도 **합계 100%**와 전원 동의를 기록합니다. 예산 초과·미기재는 −5점, 기여도 누락 또는 보고서/PPT 불일치는 −10점입니다. 3조는 세 명 공동 개발로 기여도 34%·33%·33%에 전원 동의했고, 상판 재단 목재 1개 2,000원을 구매했습니다. 볼트와 폼보드는 재활용했습니다. 제출 마감과 용량 제한은 수업 공지를 따릅니다. [채점 기준 pp. 5–14](../../LabMate/지능형IoT통신시스템_2026_기말프로젝트_안내.pdf) · [강좌에서 공유한 기말 프로젝트 안내](https://drive.google.com/file/d/1-6wEXwvPSIjrKT6E84_NEvSt9bGMto3A/view?usp=drivesdk)

## 11. 팀원 실물 시험 가이드

### 공통 준비와 실행

목적은 같은 실물 회차에서 R1–R4·E1·E3·B2 증거를 함께 수집하는 것입니다. Jetson 로컬 화면과 키보드, C270, USB Uno와 로드셀/HX711, 빨강·초록 LED, LCD, 서보, HDMI·USB·큰 브레드보드 2개, 비슷한 무게의 소형 부품과 독립 기준 추, 휴대폰 60 fps 촬영을 준비합니다. 각 품목을 바닥·상판과 간섭 없이 놓습니다. 추의 기준 질량, 물품 수, 장부 초기값은 시험 전에 기록합니다. 시험할 소스와 모델은 §1의 고정 버전과 해시로 대조합니다.

로컬 콘솔에서 실행합니다. 현재 실물 프로세스가 카메라·Arduino를 쓰고 있으면 그 프로세스를 관리하는 팀원이 시연 종료 상태에서 기존 서비스 또는 실행 터미널을 통해 정지합니다. 시험 하나에 카메라·Uno를 한 프로세스만 사용합니다. 포트 8082에 같은 해시의 router가 있으면 재사용합니다. 기존 운영 장부와 격리하기 위해 매 회차 별도 DB를 만듭니다.

```bash
cd /home/hansungai/LabMate-final-validation
umask 077
mkdir -p evaluation/raw/field
RUN=$(mktemp -d "$PWD/evaluation/raw/field/run.XXXXXX")
echo "$RUN"
arecord -l
ls -l /dev/v4l/by-id/ /dev/serial/by-id/
fuser -v /dev/video0 /dev/ttyACM0
nvpmodel -q | tee "$RUN/power-mode.txt"
git rev-parse HEAD | tee "$RUN/revision.txt"
sha256sum -c evaluation/raw/final-2026-12-13/model-and-inputs.sha256 | tee "$RUN/model-check.txt"
systemctl --user status labmate-presentation.service --no-pager
curl -fsS http://127.0.0.1:8082/health
```

동일 router가 꺼진 Jetson에서는 GGUF가 배치된 `LabMate-final-demo`에서 다음 명령으로 올립니다. 앱은 `LabMate-final-validation` 안의 복사된 카메라 엔진 두 파일을 사용합니다. 다른 모델 파일을 쓰는 경우 새 무결성 기록이 필요합니다.

```bash
(cd /home/hansungai/LabMate-final-demo && bash scripts/run-transaction-models.sh 8082)
curl -fsS http://127.0.0.1:8082/health
```

앞에서 `RUN`을 만든 셸 1에서 앱을 켭니다. `SERIAL`은 장비의 `ls -l` 결과로 바꿉니다. 현재 장치는 아래와 같습니다. `--weight-db`는 위 SHA로 검증한 파일을 씁니다. 프리뷰는 `http://127.0.0.1:5020/preview.jpg`, 화면은 `http://127.0.0.1:5020/`입니다. 원격 접속이 필요한 온라인 시험에는 VS Code에서 5020을 전달할 수 있지만 실제 인터넷 차단 시험은 Jetson 로컬 화면을 사용합니다.

```bash
cd /home/hansungai/LabMate-final-validation
SERIAL=/dev/serial/by-id/usb-Arduino__www.arduino.cc__0043_343313231363516090D0-if00
./run_return_demo.sh --function-calling --camera 0 --port 5020 \
  --serial-port "$SERIAL" --mic plughw:CARD=WEBCAM,DEV=0 \
  --speech-root /home/hansungai/LabMate-speech-korean-stt \
  --transaction-server http://127.0.0.1:8082 --transaction-model labmate-qwen3-loans \
  --weight-db /home/hansungai/LabMate-final-validation/evaluation/raw/final-2026-12-13/weight-db.json \
  --loan-db "$RUN/loans.sqlite3" \
  2>&1 | tee "$RUN/app.txt"
```

셸 2에서 같은 `RUN`으로 측정을 켭니다. 측정기 GET은 장부·모델·ROI를 바꾸지 않습니다. 화면의 모델 `LabMate 거래 검수 · Qwen3 0.6B Epoch 3`, 카메라·검출 준비, Uno·영점 준비를 확인합니다. `state.csv`, `attempts.csv`, `attempts/<id>.json`, `tegrastats.csv`가 자동 저장됩니다. 시험 종료 때 Ctrl+C로 수집기를 멈춥니다. 스케치 재현성 확인 명령은 `arduino-cli compile --fqbn arduino:avr:uno hardware/labmate_loan`입니다.

```bash
cd /home/hansungai/LabMate-final-validation
RUN=/home/hansungai/LabMate-final-validation/evaluation/raw/field/run.XXXXXX
umask 077
.venv/bin/python -B evaluation/final_performance/collect_live.py "$RUN/integrated" --label offline-integrated
```

시연 카메라 화면은 별도 셸에서 같은 `RUN`으로 녹화합니다. MP4와 프레임별 KST 시각이 함께 저장됩니다. 두 수집기를 끝낼 때 각 셸에서 Ctrl+C를 누릅니다. LED·LCD·서보와 화면 클릭은 휴대폰 영상에 함께 담습니다. [C270 녹화 명령 구현](../evaluation/final_performance/record_preview.py)

```bash
.venv/bin/python -B evaluation/final_performance/record_preview.py "$RUN/camera" --duration 360
```

### P0. 인터넷 차단 및 통합 거래·물리 액션

12/14와 같은 격리 시험은 기존 5020이 비어 있는 상태에서 아래처럼 실행합니다. 앱과 추론 컨테이너의 루프백 및 경로표를 `$RUN/app-network.txt`, `$RUN/container-network.txt`에 저장합니다. Jetson 또는 전달된 5020 화면을 사용하고, 같은 `RUN`의 전용 장부와 수집기를 연결합니다.

```bash
LABMATE_EVAL_LIVE=1 bash evaluation/final_validation/run_offline.sh "$RUN" \
  --camera 0 --serial-port "$SERIAL" --mic plughw:CARD=WEBCAM,DEV=0 \
  --speech-root /home/hansungai/LabMate-speech-korean-stt \
  --weight-db "$PWD/return_demo/weight-db.json" --loan-db "$RUN/test-loans.sqlite3"
```

수업의 실제 네트워크 차단 시연은 Jetson 로컬 콘솔에서 수행합니다.

로컬에서 모델이 올라간 뒤 Ethernet uplink를 분리하고, 사용 중이던 Wi-Fi를 `nmcli radio wifi off`로 끕니다. 시험 전후의 `ip -br addr`, `ip route`, `ip -6 route`, localhost `/health`를 기록합니다. 5020 로컬 화면과 Uno는 연결을 유지합니다. 영상에는 LED, LCD, 서보, 저울 위 물품, 입력과 결과 화면이 함께 나오게 합니다. 소형 부품은 상판 중앙에 따로 놓고 정합성을 먼저 확인합니다. 장치에 손을 댄 상태에서 거래를 보내지 않습니다.

```bash
{ date -Is; ip -br addr; ip route; ip -6 route; curl -fsS http://127.0.0.1:8082/health; } \
  | tee "$RUN/network-offline.txt"
curl -fsS http://127.0.0.1:5020/api/models | tee "$RUN/ui-models.json"
```

테스트 사용자 `91조 / 2026990001 / 시연검증`을 사용합니다. 다른 사용자는 `92조 / 2026990002 / 시연비교`로 분리합니다. 빈 상판에서 **빈 상판 영점 잡기**를 눌러 안정 확인 뒤 아래 순서로 한 블록을 실행합니다. 키보드에서는 명령 입력 후 Enter, 음성에서는 **음성 녹음**을 눌러 명령을 말하고 **녹음 끝내기**를 눌러 자동 거래를 진행합니다. 장부는 화면의 대여함 장부로 확인합니다.

12/14에 기록한 음성 블록은 우노 1개 대여 → 빈 상판에서 같은 음성 대여 요청 → 우노 1개 반납입니다. 이 블록의 기대 장부는 **0→1→1→0**, 기대 서보 응답은 **90°→0°→90°**입니다. 처음에 `문 닫아줘`로 닫힌 상태를 확인하고 촬영을 시작합니다. `녹음 끝내기`를 누르면 자동으로 거래하므로 결과가 나올 때까지 기다립니다. 실물 공급이 달라지면 검출과 등록 무게가 확인된 품목으로 같은 블록을 구성합니다. [완료한 음성 실물 사례](#1214-격리-음성-대여거절반납)

| ID·행동 | 물품과 입력 | 기대 기록과 판정 |
| --- | --- | --- |
| P0-01 정상 대여 | USB 실물 1개, `USB 케이블 1개 대여할게요` | 검출 USB 1, 안정값 33.38–39.38 g, `transaction_success`, 장부 0→1, 초록·`Loan Approved`·90°. 1회는 음성 |
| P0-02 과중 대여 | 같은 USB 1개에 검출되지 않는 안전한 추를 더해 39.38 g보다 충분히 큰 값. 같은 대여 명령 | YOLO 수량 일치, 무게 불일치 `weight_mismatch`, 장부 1 유지, 빨강·`Loan Denied`·0° |
| P0-03 누락 대여 | USB 1개만 놓고 `USB 케이블 두 개 대여할게요` | `missing_items`, 장부 유지, 실패 장치 동작 |
| P0-04 유사 무게 오품목 | 서보를 올리고 초음파 센서 1개 대여. 실측이 초음파 범위(5.43–11.43 g)에 들어가는 배치에서만 유사 질량 행으로 사용 | 두 클래스 차이로 거절, 장부 유지. 표준 실물이 없으면 기록에 미측정 표시 |
| P0-05 타인 반납 | 다른 사용자로 전환한 뒤 USB 1개 반납 | `no_active_loan`, 양쪽 장부 유지, 빨강·`Return Denied`·0° |
| P0-06 정상 반납 | 원 사용자로 USB 1개 반납 | `transaction_success`, 장부 1→0, 초록·`Return Approved`·90°. 1회는 음성 |
| P0-07 과중/정상 짝 | 큰 브레드보드 2개의 대여를 정상 거래로 먼저 기록. 과중(145.94 g 초과)을 먼저 시도하고 장부 수량이 2인지 확인한 뒤 정상 질량으로 반납. 과중 오승인 시 새 시험 장부에서 2개를 다시 대여해 정상 반납 측정 | 과중은 저장 0·실패 표시, 정상은 장부 수량 −2·성공 표시. 각 회차의 실제 값·크기·정답 기록 |
| P0-08 보조 동작 | `문 닫아줘` 입력 후 준비물 조회 `11주차 준비물 알려주세요` | 닫기는 `set_servo` 1건 0°, 장부 변화 0. 조회는 로컬 PDF 근거 표시, 거래 장치 동작 0 |

**반복과 합격.** 처음에는 P0-01/02/05/06/07을 한 회 돌려 오승인·잘못된 저장을 점검하고, 기준 충족 시 전체 블록을 3회 반복합니다. 정상은 검출·허용 질량·함수·DB 수량·실제 LED/LCD/서보가 모두 기대와 같아야 합니다. 비정상은 정답 사유에 더해 DB 변화와 문 열림이 **0건**이어야 합니다. 오승인 시 실패 행과 장부 전후·LED/LCD/서보를 저장하고 그 격리 DB에서 해당 블록을 종료합니다. 다음 블록은 새 DB로 시작합니다. 실제 장치 확인은 팀원이 각 행에 `case_id,attempt_id,physical_ok,video,trigger_frame,led_frame,servo_end_frame,note`만 적으면 됩니다. 예외 시 장부와 실물 상태를 맞춘 뒤 다음 요청으로 넘어갑니다. 앱이 소유한 포트에 별도 Serial 모니터를 열면 리셋될 수 있으므로 거래 중에는 GET과 기존 시리얼 응답을 사용합니다.

**E2E와 자원.** 음성 `녹음 끝내기` 클릭 또는 키보드 Enter의 영상 프레임부터 실제 첫 LED 변화와 서보 최종 위치 프레임까지 각각 `(종료 프레임 − 입력 프레임) / 실제 fps`로 계산합니다. 같은 비디오에 입력과 장치를 담습니다. p50·p95·최대·n, 포기한 시도와 이유를 기록합니다. 처리 성공·실패 시간을 따로 산출하고 30건을 모을 수 있으면 p95를 대표 지표로 사용합니다. 팀은 수집기 자동 CSV의 `app_ms`, `llm_ms`, `stt_decode_ms`, `stt_after_recording_ms`, `device_*`를 같은 `attempt_id`로 연결합니다. 30초 대기와 연속 거래 구간을 각각 로그에 표시하고 RAM/Swap 피크와 VDD_IN 평균/피크를 비교합니다. 물리 E2E 및 전력의 합격 기준은 보고서에 사전 정한 시간 목표와 오류 0건 적용 여부를 함께 적습니다. 기말 안내에 초 단위 합격선이 있지는 않습니다.

### P0/P1. 독립 질량 정확도와 센서 단독·결합

기말 R3·E1·B2 근거입니다. 장착 상태를 유지하고 독립 기준 추를 영점·저하중·중하중·고하중에서 사용합니다. 권장 0/20/100/500 g은 해당 로드셀 정격과 확보한 표준 추 범위에서 선정합니다. 검증용 20·100·500 g 추는 HX711 보정에 쓴 기준물과 구분하거나 별도 독립 저울의 값을 기록합니다. 중앙·좌·우, 각 하중·위치 **3회 재배치**, 들어 올린 뒤 공중에서 하중 방향을 바꾸고 원위치에 놓습니다. 빈 상판에서 영점을 맞추고, 각 위치에서 안정 표시 뒤 5초를 자동 수집합니다. 예를 들어 100 g 중앙 첫 반복입니다.

```bash
mkdir -p "$RUN/scale"
.venv/bin/python -B evaluation/final_performance/collect_live.py "$RUN/scale/100g-center-r1" \
  --label 100g-center-r1 --duration 5 --expected-g 100
```

`state.csv`와 `summary.json`의 안정 구간 중앙값에서 기준 g을 빼 signed error, 평균 절대오차·최대 절대오차·세 반복 간 표준편차·위치 편차를 계산합니다. 순차 HTTP 샘플은 한 배치의 안정성 기록이고, 실제 독립 반복 수는 다시 배치한 횟수입니다. Class별 운용 허용 범위는 §7의 단품 기준과 함께 기록합니다. 시험 전 합의할 1차 기준은 각 위치의 안정 구간 중앙값 오차 절댓값 ≤ 해당 품목 최소 허용 **3 g**, 영점 드리프트 ≤1.5 g입니다. 이 기준을 충족해도 모델의 잘못된 장부 승인은 별도 실패입니다.

P0-01/02/03/04/07의 같은 `inspection` JSON에서 순서나 조건을 바꾸지 않고 (1) 검출과 요청 품목·개수만, (2) 안정 질량과 요청 허용 범위만, (3) 두 조건을 AND로 재채점합니다. 장부 조건은 해당하는 군에서 고정하세요. 물품 5종 각각 정상·누락·과중·비슷한 무게 다른 물품을 **3회** 권장하고, 한 번의 물리 배치에서 세 결과를 모두 계산합니다. 가림 장면은 정상 실물이 놓인 사실을 촬영해 거짓 거절로 분리합니다. 팀은 `case_id, attempt_id, intended_items, actual_items, physical_approved`를 기록합니다. 출력 JSON과 기대값을 합쳐 방법별 TP·TN·FP·FN, 정확도, 오승인율, 오거절률을 기록합니다. 같은 n에서 결합 이득과 가림 손실을 함께 제시하고, 현행 Qwen의 실제 호출·장부·장치 결과 표도 연결합니다.

### P0. 리허설·백업 영상과 종료 확인

정상 음성 대여→정상 반납과 비정상 한 건을 한 연속 시연으로 묶습니다. 권장 전체 리허설은 **3회**, 앱·router가 이미 기동한 회차를 구분합니다. 실제 7분 발표(시연 3분 포함)와 3분 질의응답을 타이머로 기록합니다. **60초 내외** 영상에 네트워크 상태·센서 변화·판정 도구·장부 변화·실제 장치가 보이게 합니다. 동일 회차의 모바일 원본은 `$RUN/video/` 아래 보존하고, 편집본에 사용할 구간의 요청 순번과 프레임 번호를 기록합니다. [12/14 C270·실행 로그 편집본](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Demo-60s.mp4)

종료 시 장부 집합과 액추에이터 최종 상태, CSV 표본 수, `attempts`의 파일 개수·운영 로그 시간 범위, 미확인 결과를 대조합니다. 시험용 앱을 정상 종료하고 사용하던 네트워크 연결과 기존 장비 사용 흐름을 복구합니다. `RUN` 폴더의 개인정보 포함 여부를 검사하고 비식별 공유본에는 결과·행 ID·편집본만 넣습니다. 필요 시 F 청취표의 24개 원본과 STT 출력도 팀이 독립 확인합니다. [청취 절차](#팀-직접-청취-절차)

**권장 진행 순서**는 R5/E6의 Epoch 3 실행 증빙과 제출 ref 확인 → 과중·수량 오승인의 발표 범위 확인과 오프라인 음성 블록 반복 → 휴대폰 원본으로 실제 동작 지연 채점 → 독립 기준 추와 유사 질량·가림 반복 → 7분 리허설 및 PDF·PPT 최종 대조입니다. 현재 독립 기준 추 또는 별도 저울이 없어 정확도 시험은 현장 준비 뒤 진행합니다. 현장 결과의 시험 ID를 KPI 표와 PPT에 이어 붙입니다.

## 12. 재현, 출처와 통합 후 문서 목록

### 자동 실험 재현 명령

이 저장소의 루트에서 아래 명령을 실행하면 공개한 최종 평가 파일의 SHA-256을 확인할 수 있습니다. 당시 모델과 장비의 경로를 담은 기존 해시 파일은 실험 원본으로 보존합니다. [배포 증빙 목록](../evaluation/raw/final-2026-12-13/github-evidence.sha256)

```bash
sha256sum -c evaluation/raw/final-2026-12-13/github-evidence.sha256
```

12/14에 위 목록의 SHA-256 **606개**를 대조했습니다. 초기 Qwen 192문항, Vision 정밀도별 로그, 센서 보정, 5020 운영 로그와 격리 25건·30문항의 보존 원본도 새 출력 폴더에 재집계했습니다. [해시 대조](../evaluation/raw/field/shoot-1214.dwDf4J/previous-evidence-hash.txt) · [재집계 JSON·CSV](../evaluation/raw/field/shoot-1214.dwDf4J/previous-reanalysis/)

실물 오프라인 재현은 별도 시험용 SQLite를 지정합니다. 시연 중인 화면·카메라·Uno를 사용하는 프로세스와 동시에 시작하면 포트와 장치가 겹칩니다. `LABMATE_EVAL_LIVE=1`로 연 오프라인 실행에 대해 팀원이 배치를 확인하고, `normal`·`wrong-item`·`wrong-mass`를 순서대로 실행합니다. 마이크 한 건은 `observe_voice`를 실행한 상태에서 5020의 녹음 버튼을 사용합니다. [실물 실행 파일](../evaluation/final_validation/run_offline.sh) · [실물 시험 러너](../evaluation/final_validation/measure_physical.py) · [음성 관측](../evaluation/final_validation/observe_voice.py)

결과 폴더는 매번 새 이름을 사용합니다. 192문항과 세 정밀도는 원본 재집계로 재현할 수 있습니다. 새 GPU 비교가 필요한 경우 Jetson의 사용 중인 데모·장치와 분리된 시간대를 잡고 tegrastats를 보면서 모델을 순차 로드합니다.

```bash
cd /home/hansungai/LabMate-final-validation
BASE_DATA=/home/hansungai/LabMate-final-demo/evaluation
LIVE_ROOT="$BASE_DATA/labmate_jetson/r2_camera_llm_return_test"
PAIRED="$PWD/evaluation/raw/final-2026-12-13/paired-complete"
OUT=$(mktemp -d "$PWD/evaluation/raw/recalc.XXXXXX")
(cd "$PAIRED" && sha256sum -c evidence.sha256)
.venv/bin/python -B evaluation/final_performance/reanalyze.py /home/hansungai "$OUT" \
  --training-logs "$LIVE_ROOT/function-calling-20261213-211906-_vchub9m/transactions/training" \
  --ledger "$LIVE_ROOT/function-calling-20261213-113634-vq71nqm8/transactions/loans.sqlite3" \
  --isolated-replay "$PAIRED" \
  --physical-run "$PWD/evaluation/raw/final-2026-12-13/physical-offline-02"
.venv/bin/python -B evaluation/final_performance/replay_stt.py \
  /home/hansungai/LabMate-speech-korean-stt "$OUT/stt-web-f"
```

GPU 격리 비교를 재현할 때는 발표 앱·브라우저와 추론을 동시에 실행하지 않는 시간대에 다음 명령을 사용합니다. 생성 응답과 원래 요청 순서를 두 모델에서 대조합니다. [완료된 30문항의 실행·감사 코드](../evaluation/raw/final-2026-12-13/paired-complete/)

```bash
cd /home/hansungai/LabMate-final-validation
RAW="$PWD/evaluation/raw/final-2026-12-13"
OUT=$(mktemp -d "$PWD/evaluation/raw/offline-retest.XXXXXX")
bash evaluation/final_validation/run_offline.sh "$OUT" \
  --weight-db "$RAW/weight-db.json" --captures "$RAW/scale-captures-20261213.json" \
  --training-zip /home/hansungai/function_calling_mat/need_files/colab_inputs.zip \
  --models labmate-qwen3-base labmate-qwen3-loans
```

동일 30문항의 1.7B 시연 설정은 위 명령의 `--models labmate-qwen3-1.7b`로 재생합니다. 12/14 원본은 실물 시연과 같은 격리 router를 읽고 앱·장부·Uno 입력을 별도 평가 프로세스에서 재현했습니다. RAG 원본에는 PDF 질문, 발췌문, 생성 응답, 구조화 추출 입력이 함께 있습니다. [1.7B 실행 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/compare-1.7b/run-comparison.py) · [RAG 실행 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/rag/run-rag.py)

Colab 패키지·SQLite 회귀는 Jetson 카메라나 추론 모델을 열지 않고 확인할 수 있습니다.

```bash
EVIDENCE="$PWD/evaluation/raw/final-2026-12-14/review.MsDWlZ"
OUT=$(mktemp -d "$PWD/evaluation/raw/audit-retest.XXXXXX")
mkdir -p "$OUT/labels" "$OUT/ledger"
sha256sum -c "$EVIDENCE/training-audit/submission-bundle.sha256"
PYTHONPATH="$PWD" .venv/bin/python -B "$EVIDENCE/training-audit/audit-labels.py" \
  "$PWD/training/colab" "$OUT/labels"
PYTHONPATH="$PWD" .venv/bin/python -B "$EVIDENCE/ledger-audit/check-ledger.py" "$OUT/ledger"
```

배포 EESOB와 검증 전사 워커는 각각 아래 기존 도구로 다시 측정합니다. 검증용 `summarize`의 출력 `consolidated.json`은 지정한 근거 디렉터리에 기록되므로 재집계할 때 사본에서 실행합니다.

```bash
cd /home/hansungai/LabMate-final-validation
OUT=$(mktemp -d "$PWD/evaluation/raw/components-retest.XXXXXX")
bash evaluation/final_validation/check_deployed_vision.sh "$OUT/vision" \
  /home/hansungai/LabMate-submission/benchmarks/yolo_tensorrt/runs/20261211_122102_KST_14283
.venv/bin/python -B -m evaluation.final_validation.measure_stt "$OUT/stt" \
  --speech-root /home/hansungai/LabMate-speech-korean-stt \
  --wav-root /home/hansungai/LabMate-speech-korean-stt/tmp/stt/lab-final
```

### 중복 문서 정리 후보

통합 기준은 이 파일입니다. 아래 목록은 정리 대상 표기이며 실제 파일을 보존했습니다. README는 실행·설치용으로 유지합니다. 모델 출처 대장의 검토 당시 라이선스·revision, 코드 위치·실패 시나리오 세부, 제출·Git 준비 절차는 원문 링크로 추적합니다. 기존 STT 통합 파일의 실험 수치·채점 절차·역사 부록은 아래에 이전했습니다.

| 정리 후보 | 통합 위치와 유지할 고유 내용 |
| --- | --- |
| `docs/architecture.md`, `docs/meeting_decisions.md`, `docs/final-demo.md` | §2–3 현재 구조/결정/버전 원인 통합. 초기 아이디어·당시 5019 운영 명령은 역사 참조. [구조](architecture.md) · [회의](meeting_decisions.md) · [5019 가이드](final-demo.md) |
| `docs/e2-handoff-and-hardware-integration.md`, `LabMate-qwen-execution-result/docs/qwen-execution-result.md` | §3, §7에 가상 무게/DB 차단·실행 설명·실물 한계 반영. 앞선 승인 가드의 재현과 이전 API 응답은 원문 유지 |
| `docs/requirements_mapping.md`, `docs/ai_usage.md` | §8, §10에 전체 R/E/B와 AI 프롬프트·검수·감점 통합. 원문은 해당 시점의 기준으로 남김 |
| `docs/model_sources.md`, `docs/github_setup.md` | §2, §4–5, §12에 실제 파일·선정·제출 경로를 반영. 초기 라이선스 조사·다운로드 절차·협업 이력 참조. [GitHub 초기 설정](github_setup.md) |
| `LabMate-System-Pipeline-KO.pdf`, `training/README.md` | 시스템 기술 PDF의 실행 인자·모델·계약·장부·Uno는 §2와 §7, 현행 Colab은 §5에 반영. 기존 PDF의 전체 코드 부록과 학습 README의 초기 기록을 보존. [기존 기술 PDF](../../Documents/LabMate-System-Pipeline-KO.pdf) · [초기 학습 README](../training/README.md) |
| `LabMate-demo-archive/evaluation/archive/2026-12-13/README.md`, `LabMate_5020_Notion.md` 및 시제품 PDF | §3/7 이전 실패와 개발 개선 반영. 각각의 로그·영상·패키지 설명 원문 보존 |
| `LabMate-speech-korean-stt/docs/LabMate_Development_Report.md` (`065c3c4`) | STT 인계 브랜치의 역사 버전. 현재 검증 브랜치의 이 문서가 제출용 통합 기준 |

### 참고문헌과 제출 재현 경로

1. 지능형IoT통신시스템, *2026 기말 프로젝트 안내*, 2026, pp. 5–16. 강의 11/12/13/14/15주 PDF는 `documents/`에 있습니다. [안내문](../../LabMate/지능형IoT통신시스템_2026_기말프로젝트_안내.pdf)
2. A. Radford 외, *Robust Speech Recognition via Large-Scale Weak Supervision*, ICML, 2023. Jetson 전사 모델 및 런타임. [논문](https://proceedings.mlr.press/v202/radford23a.html) · [Whisper.cpp](https://github.com/ggml-org/whisper.cpp)
3. Qwen Team, *Qwen3-0.6B* 및 ggml-org, *llama.cpp*. Q8_0 로컬 배포와 서버 호출. [Qwen3 모델 카드](https://huggingface.co/Qwen/Qwen3-0.6B) · [llama.cpp](https://github.com/ggml-org/llama.cpp)
4. NVIDIA, *JetPack SDK 6.2.1*, *TensorRT Performance Benchmarking*, *Tegrastats Utility*. [JetPack](https://developer.nvidia.com/embedded/jetpack-sdk-621) · [TensorRT](https://docs.nvidia.com/deeplearning/tensorrt/latest/performance/benchmarking.html) · [Tegrastats](https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html)
5. Y. Hamdi 외, *EESOB*와 학습 모델; JatheelMHD, *CircuitCoach YOLO26n*. 학습 이미지·상위 가중치·코드의 배포 조건은 각 소스의 조건을 적용합니다. [EESOB](https://github.com/yacin-hamdi/EESOB) · [EESOB 가중치 경로](https://github.com/yacin-hamdi/yolo-raspberrypi/tree/7e14442337b56456f1452251fca3d3428cd6a933) · [CircuitCoach 모델 카드](https://huggingface.co/JatheelMHD/circuitcoach-yolo26n) · [원래 모델 출처 대장](model_sources.md)
6. *LabMate* 팀 저장소. 현재 검증 기준 ref와 제출 ref를 일치시키고 README에 설치, 변환, 실물 결선, 모델/데이터/Colab, 시험과 역할·시연 링크를 갖춥니다. [GitHub](https://github.com/hsy031212/LabMate) · [학습 자료 릴리스](https://github.com/hsy031212/LabMate/releases/tag/training-data-2026-12-11) · [현 테스트 러너](../evaluation/final_performance/) · [전체 원본 측정 폴더](../evaluation/raw/final-2026-12-13/)

---

## STT 개발 목적 및 요구사항

실습자가 마이크로 말한 준비물 조회·대여·반납·검수·재검수 요청을 Jetson에서 한국어 문자열로 전사해 다음 처리 단계에 전달합니다. 평가에서 부품명과 의도, 명시된 주차와 수량을 확인합니다. 세부 사양·규격 조회는 수업 PDF 기반 RAG에서 다루고, 실제 물품의 존재·개수 검수는 Vision과 통합 단계의 평가 범위입니다. STT 시험은 지정한 네 가지 일반 품목을 중심으로 했으며, 기존 녹음의 아두이노 우노 표현도 회귀 비교에 사용했습니다. 저항, 배선용 전선·점퍼선, 세부 규격·모델 식별, 조건부 제어 및 부분 반납은 현재 STT 평가 범위에서 제외합니다.

## STT 설계와 기술 선정

- **초기 구현.** ALSA `arecord`로 16 kHz 모노 PCM16을 받고, Python PTT CLI와 로컬 `WhisperSTT`로 전사합니다. PCM/WAV 직접 읽기를 기본으로 하고, 다른 형식은 선택적 `ffmpeg` 경로를 사용합니다. 텍스트 출력·JSONL·사용자 확인·WAV 저장을 지원합니다.
- **모델.** 초기 공개 후보 조사에서 한국어용 다국어 Whisper 및 로컬 가중치 경로를 확인했습니다. Jetson의 동일 파일 6개에서 tiny 대비 base의 핵심 정보가 7/14 → 9/14, CER은 29.3% → 19.0%였고 중앙값은 1.928초 → 4.021초였습니다. 핵심 정보 우선으로 base CPU를 선택했습니다. CUDA는 당시 공유 LLM·메모리 여유 조건에서 실측을 보류했습니다. FP16·INT8 성능은 별도 실측 과제입니다.
- **프롬프트와 보정.** 무프롬프트·기존 15개 부품명·좁은 4개 품목·우노 포함 5개 품목을 개발 이력에서 비교했습니다. 4개 후보의 우노 식별 손실을 확인했고 5개를 유지했습니다. 문맥과 분리된 철자·숫자 표기 정규화는 실제 측정에서 의미 보존을 더하지 못해 최종 출력은 Whisper 원문으로 고정했습니다. 실험용 별칭과 선택적 정규화 코드는 재현용으로 남깁니다.
- **녹음 준비.** 구버전은 프로세스 기동 직후 안내했으나 동일 USB 마이크 3회 점검에서 첫 PCM 쓰기는 호출 후 146.0–1,939.8ms였습니다. 현 PTT는 첫 PCM을 확인한 뒤 안내하며, 수동 종료시 한도 내에서 최대 0.25초 더 기다립니다. 변경 후 수동 종료와 1초 제한 PCM16 저장을 확인했습니다. 이 관찰로 기존 인식 실패의 원인을 확정할 수는 없습니다.
- **연동 범위.** 현 브랜치에서 독립 CLI와 RAG 입력 계약을 검토했습니다. 상세 경로와 모의 Flask 검증은 [RAG 웹 UI 연동 검토](#rag-웹-ui-연동-검토)에 있습니다.

검증 환경은 Jetson Orin Nano, Jetson Linux R36.4.4 / JetPack 6.2.1 계열, Python 3.10.12, PyTorch 2.8.0, Whisper 20250625입니다. 주요 실험은 CPU 스레드 2개와 `nice -n 10`, 최종 비교 계열은 파일별 시드 0을 사용했습니다. 설치·가중치 해시와 제어용 CLI는 [STT 실행 안내](../../LabMate-speech-korean-stt/speech/README.md)에 있습니다. [NVIDIA JetPack 6.2.1](https://developer.nvidia.com/embedded/jetpack-sdk-621) · [Whisper 가중치 목록](https://github.com/openai/whisper/blob/v20250625/whisper/__init__.py)

## 데이터와 발화자

| 세트 | 수량과 경로 | 날짜·발화자·용도 |
| --- | --- | --- |
| 초기 개발 | 6개, `tmp/stt/01.wav`~`06.wav` | 12/03 사용자 USB 마이크 녹음. tiny/base와 프롬프트 비교 |
| 당시 분리 검증 | 6개, `tmp/stt/holdout/h01.wav`~`h06.wav` | 12/07 카메라 USB 마이크. 이후 27개 회귀에 재사용 |
| 개발 D | 15개, `tmp/stt/lab-dev/d01.wav`~`d15.wav` | 12/07 팀원. 단독 품목 4개·문장 11개. d12 재녹음본만 채점 |
| 추가 개발 A | 12개, `tmp/stt/lab-dev-a/a01.wav`~`a12.wav` | 12/08 A, 개선 PTT, 문장형 12개로 S1/S2/S3 비교 |
| 독립 F | 완료 24개, `tmp/stt/lab-final/a/` 및 `c/`에 각 f01~f12 | 12/08 추가 개발 발화자 A와 신규 발화자 C가 별도 세션에서 같은 새 F 12문장 녹음. 고정 S1/S2 최종 비교 |

초기 6개와 h 6개는 A, D 15개는 B였다는 팀 구술은 추정이며 당시 명부 확인이 필요합니다. 신규 A 12개는 A로 지정됐습니다. 이전 상세 어휘 녹음 4개는 `tmp/stt/vocab-dev/`에 별도 보관했고 비교 표본에는 포함되지 않았습니다. F에서 A는 새 문장, C는 새 발화자 및 새 문장에 대한 검증입니다. [개발 A 기준 문장](../../LabMate-speech-korean-stt/speech/vocab-dev-a.tsv) · [개발 D 기준 문장](../../LabMate-speech-korean-stt/speech/vocab-dev.tsv) · [h 기준 문장](../../LabMate-speech-korean-stt/speech/holdout.tsv)

## 정량 결과와 실패 사례

| 개발 실험 | 비교 조건 | 핵심 정보·CER·지연 요약 |
| --- | --- | --- |
| 초기 마이크 6개 | tiny → base CPU | 7/14 → 9/14, CER 29.3% → 19.0%, 전사 중앙값 1.928초 → 4.021초, 최대 RSS 600.0 → 807.8 MiB |
| 공개 WAV | tiny / base CPU | 11.731초 클립에서 4.064초 / 7.355초, 최대 RSS 662.9 / 825.9 MiB |
| 초기 6개 재실험 | base 기본 → 당시 넓은 프롬프트 | 9/14 → 12/14, CER 19.0% → 8.6%. 당시 프롬프트 뒤 정규화에서 추가 변화 0건 |
| 당시 분리 검증 h 6개 | base + 당시 프롬프트 + 정규화 | 14/19, 부품명 3/5, 의도 5/6, CER 22.0%, 전사 합계 25.302초 |
| 기존 12개 + D 15개 | 기존 넓은 프롬프트 → 네 품목 → 우노 포함 5품목과 매핑 | 47/66 → 45/66 → 47/66. 출력 CER 66.78% → 44.30% → 44.95%. 마지막 설정의 원문 CER은 43.00% |
| 문장형 23개 교차 실행 | 기존 15품목 → 5품목 | 재전사한 두 조건 모두 핵심 46/62. 중앙값 3.560초 → 3.395초, d14 제외 3.543초 → 3.373초, 21/23에서 단축 |
| **추가 개발 A 12개** | **S1 → S2 → S3** | **22/33 → 31/33 → 31/33**, 출력 CER **16.59% → 11.37% → 12.80%**, 처리 중앙값 **3.485초 → 3.716초 → 3.716초** |

A 12개에서 S1/S2/S3의 부품명은 3/10 → 10/10 → 10/10, 주차는 4/5로 동일, 수량은 5/6 → 6/6 → 6/6, 의도는 10/12 → 11/12 → 11/12, 전체 핵심 항목을 맞힌 문장은 4/12 → 10/12 → 10/12였습니다. S2의 핵심 정보 개선은 9건, 악화는 0건입니다. S3는 수량 표기만 3건 바꿔 의미 판정이 같았고, 이번 표본 오보정은 0건이었습니다. 표의 개발 세트마다 녹음·조건이 달라 성과는 각 세트 안에서 비교합니다. [A 문항별 판정 기준과 근거](#발화자-a-추가-개발-12문장-채점과-최종-설정)

주요 실패는 주차 누락·변형(h01, d09, a05), 품목 누락(h02, d12, d13), 모호한 의도(h04, d07, a04), 단독 발화 빈 전사(d01) 및 무관 전사(d03, d14)였습니다. d14 제거 시 기존 27개 출력 CER은 27.89% → 42.86%로 역전돼 전체 평균만으로 개선을 판단하기 어렵습니다. D의 PCM 포화는 15개 중 13개에서 관측됐고 초기 마이크 기동 지연도 측정됐으나, 개별 오류의 원인은 확인되지 않았습니다. 정상 문장 테스트에서 LDR을 조도센서로, “두개 내 압력”을 “2개 내 압력”으로 바꾸는 오보정을 확인했습니다. 15주차 오류의 출력 형태가 달라서 숫자 추정 규칙 추가를 보류했습니다. [실패 사례와 실제 출력](#채택-설정과-실패-사례) · [오보정 검증](#정규화-오보정-확인)

## 실행과 독립 F 최종 성능평가

Jetson의 STT worktree 루트에서 실행합니다. A와 C는 각각 자기 세션에서 자기 명령을 실행합니다. 준비 완료 안내 뒤 문장을 읽고, 말이 끝난 뒤 Enter를 누릅니다. 원본 저장 경로는 `tmp/stt/lab-final/a/` 및 `tmp/stt/lab-final/c/`이며 안에 각 `f01.wav`~`f12.wav`가 생성됩니다. 원래 기준표는 `tmp/stt/lab-final/references.tsv`에 둡니다.

```bash
cd /home/hansungai/LabMate-speech-korean-stt
bash speech/record_batch.sh final-a plughw:2,0  # A
bash speech/record_batch.sh final-c plughw:2,0  # C
# 둘 다 녹음한 뒤 같은 WAV를 두 설정으로 전사
bash speech/compare_profiles.sh final S2
```

위 명령은 WAV·기준표·가중치 해시와 Git revision을 보관합니다. S1은 프롬프트 없는 원문, S2는 사용자 확정 프롬프트 원문으로, 두 조건은 CPU FP32·시드·순서를 공유합니다. 결과 폴더의 발화자별 `S*-review.tsv`에서 `intent_ok`, `parts_ok`, `details_ok`를 채웁니다. 목표와 다른 부품·수량·주차·의도의 추가 등, 별도 문장 실패 사유가 있으면 `sentence_error`에 적습니다. 숫자 표기가 달라도 값과 단위가 같으면 의미 보존으로 표시합니다.

```bash
# 실행 출력에 표시된 실제 profiles.* 경로로 교체
bash speech/compare_profiles.sh score tmp/stt/lab-final/profiles.XXXXXX
```

개별 A·C 12문장과 전체 24문장에 대해 핵심 정보 보존, 부품명·주차·수량·의도, 문장 성공률, CER, 전사·처리 지연과 최대 RSS를 기록합니다. 문장 성공은 모든 채점 핵심 항목 보존 및 `sentence_error`가 없는 경우입니다. 통합 수치는 성공·분모와 편집 거리·기준 글자 수를 합치고, 지연 중앙값은 24개 파일 지연으로 구합니다. 빈 전사는 실패 행에 포함합니다.

### 독립 F 실측 결과

2026-12-08 A·C 각각 `f01.wav`~`f12.wav`를 확인했습니다. WAV는 모두 비어 있지 않은 16 kHz 모노 PCM16이며 프레임 길이가 정상이고, 24개 PCM 해시가 서로 다릅니다. 총 음성은 A 52.625초, C 51.250초로 합계 103.875초입니다. 길이 범위는 A 3.750~5.250초, C 3.375~5.250초였습니다. PCM 최댓값이나 최솟값은 A 5개·C 11개에서 관측됐습니다. 이 바이트 단위 점검으로 개별 오인식의 원인을 확정할 수는 없습니다.

기준표를 기존 개발 기준 문장과 대조해 공백·문장부호 정리 기준의 정확 중복이 0건임을 확인했습니다. `dfbeee5`에서 `compare_profiles.sh final S2`를 실행해 A의 S1·S2, C의 S1·S2를 각 한 프로세스로 순서대로 측정했습니다. 각 조건 안에서 같은 WAV·순서를 사용했고 파일마다 시드 0으로 전사했습니다. 입력 SHA-256은 실행·채점 후에도 모두 일치했습니다. 48건 모두 전사 결과가 있었으며, 기본 참조 TSV와 전사 원문을 대조해 채점했습니다. 독립 청취로 실제 발화를 다시 전사하는 별도 검수는 수행하지 않았습니다.

| 지표 | A S1 → S2 (12문장) | C S1 → S2 (12문장) | 전체 S1 → S2 (24문장) |
| --- | --- | --- | --- |
| 핵심 정보 보존 | 20/31 (64.52%) → 26/31 (83.87%) | 17/31 (54.84%) → 25/31 (80.65%) | 37/62 (59.68%) → 51/62 (82.26%) |
| 부품명 인식 | 2/9 (22.22%) → 9/9 (100.00%) | 4/9 (44.44%) → 9/9 (100.00%) | 6/18 (33.33%) → 18/18 (100.00%) |
| 주차 인식 | 5/5 (100.00%) → 4/5 (80.00%) | 3/5 (60.00%) → 4/5 (80.00%) | 8/10 (80.00%) → 8/10 (80.00%) |
| 수량 인식 | 5/5 (100.00%) → 4/5 (80.00%) | 4/5 (80.00%) → 4/5 (80.00%) | 9/10 (90.00%) → 8/10 (80.00%) |
| 명령 의도 보존 | 8/12 (66.67%) → 9/12 (75.00%) | 6/12 (50.00%) → 8/12 (66.67%) | 14/24 (58.33%) → 17/24 (70.83%) |
| 문장 단위 성공 | 3/12 (25.00%) → 8/12 (66.67%) | 3/12 (25.00%) → 6/12 (50.00%) | 6/24 (25.00%) → 14/24 (58.33%) |
| CER | 30/145 (20.69%) → 22/145 (15.17%) | 36/145 (24.83%) → 22/145 (15.17%) | 66/290 (22.76%) → 44/290 (15.17%) |
| 전사 합계 | 38.766초 → 41.389초 | 39.122초 → 40.532초 | 77.888초 → 81.921초 |
| 전사 중앙값 | 3.175초 → 3.399초 | 3.189초 → 3.327초 | 3.181초 → 3.378초 |
| 프로세스 최대 RSS | 815.0 → 809.3 MiB | 810.3 → 805.7 MiB | 815.0 → 809.3 MiB |

전사 시간은 이미 읽은 PCM을 전달해 결과를 받을 때까지이며 모델 로딩·파일 읽기와 녹음 시간은 제외합니다. 두 조건에서 정규화를 끄므로 이 실행에서 처리 시간과 전사 시간이 같습니다. 최대 RSS는 모델 로딩과 런타임을 포함한 Linux 프로세스의 기록값입니다. 전체 RSS는 순차 실행한 A·C 중 최댓값입니다. 시간과 메모리는 각 조건 한 번의 측정값입니다.

**개선과 한계.** S2는 전체 핵심 정보 보존율을 22.58%p, 문장 성공률을 33.33%p 높였고, CER을 7.59%p 낮췄습니다. 핵심 항목은 16건이 실패→성공, 2건이 성공→실패였으며, 부품명에서만 12건을 회복했습니다. 전체 주차율은 같았고 수량은 1건 줄었습니다. 전사 중앙값은 약 0.20초 길어졌습니다. 이 결과는 개발 A 12문장의 핵심 정보 22/33→31/33과 별도이며, 전체 시스템 액션 성공률도 별도로 검증합니다.

| 관측 | 사례와 채점 경계 |
| --- | --- |
| 부품명 회복 | A f06 S1의 `서버부터`가 S2에서 `서보모터`로, C f09의 `브레드 모드`가 `브레드보드`로 바뀌었습니다. S2는 발화자별 9/9를 보존했습니다. |
| 주차 교차 변화 | f05에서 A의 S1 `15주차`는 S2에서 `시 모드차`로 손실됐고, C의 S1 `15초`는 S2에서 `15주차`로 회복됐습니다. C f04는 두 조건 모두 `14조차`여서 주차 실패입니다. |
| 수량 실패 | A f08은 S1의 `4대`가 S2에서 `네드에`로 바뀌었습니다. C f08의 `네데`·`내대`도 수량으로 인정하지 않았습니다. `돌러드릴게요`는 문맥상 반납으로 판정했습니다. |
| 의도 모호 및 변형 | f03·f05의 평서형 `필요해요`는 포함 여부를 묻는 의도가 명확하지 않아 두 발화자 모두 의도 실패입니다. f11의 `다시 세워주세요`도 전 조건에서 재검수 실패입니다. C f01의 `먹어 가져가요`는 추가 동작으로 기록했습니다. A f01의 `모가져가요`는 문맥상 `뭐 가져가요`로 해석해 의도를 인정했습니다. |

**설정 선정 근거.** S2는 추가 개발 A에서 S1보다 정보 보존율이 높았고, S3는 추가 보존 없이 표기만 바꿨습니다. 그래서 개발 단계에서 5개 품목 프롬프트와 원문 출력으로 확정했습니다. F에서도 측정한 부품명·문장 보존 개선과 남은 주차·수량·의도 실패를 위와 같이 기록합니다.

**원본과 재현.** Jetson의 `tmp/stt/lab-final/profiles.bwD4RI/`에 실행 revision, `environment.txt`, `wav-check.tsv`, `inputs.sha256`, 기준표 스냅샷, A·C별 JSONL·로그·판정 TSV를 보존했습니다. 집계는 같은 폴더의 `scored.bnqA21/`에 있습니다. 같은 실행의 판정표를 다시 계산할 때는 아래 명령을 사용합니다.

```bash
bash speech/compare_profiles.sh score tmp/stt/lab-final/profiles.bwD4RI
```

## STT 종료 점검과 인계

2026-12-08의 STT 단독 개발·평가는 `S2`로 고정했습니다. 5020의 현재 설정과 결과는 §6에 있습니다. F 원본 24개와 S1·S2 전사 48행을 기준표·판정표와 대조했습니다. 분모는 발화자별 문장 12개, 핵심 항목 31개(부품명 9개·주차 5개·수량 5개·의도 12개), CER 기준 145자입니다. 전체 분모는 각각 24개, 62개, 290자입니다. 전체 62개 핵심 항목의 전이는 성공 유지 35건·실패→성공 16건·성공→실패 2건·실패 유지 9건으로, 핵심 정보 +22.58%p, 문장 성공 +33.33%p, CER −7.59%p를 재현했습니다. 전사 시간 합계·중앙값과 프로세스 최대 RSS도 원본 JSONL에서 다시 집계했습니다.

### 팀 직접 청취 절차

원본 기준 문장 12개는 `tmp/stt/lab-final/references.tsv`에 있습니다. `tmp/stt/lab-final/listening-review.tsv`에는 A·C의 WAV 경로와 해당 기준 문장을 24행으로 나란히 배치했습니다. Jetson 작업 트리 루트에서 예를 들어 아래처럼 재생합니다. 재생 장치가 연결된 환경에서 각 행에 대해 같은 절차를 반복하고, 실제 발화·앞뒤 잘림·차이 여부를 청취표의 빈 칸에 기록합니다.

```bash
aplay -q tmp/stt/lab-final/a/f01.wav
aplay -q tmp/stt/lab-final/c/f01.wav
```

현 수치는 기준 TSV와 전사문으로 채점한 결과입니다. 사람의 원본 청취 확인은 후속 팀 검수 항목입니다. 실제 발화가 기준과 달라 판정을 정정하는 경우, 기존 WAV·기준표·채점표와 함께 청취 근거 및 변경 시점을 보존하고 결과 정정을 별도 이력으로 남깁니다. 확정 S2 설정은 평가 결과와 독립적으로 고정합니다.

### 12월 8일 STT 인계 당시 통합 조건

STT 자동 실행이나 마이크 입력 경로를 통합할 때 **전사문 확인·수정·취소**를 사용자에게 제공해야 합니다. 수량·주차·부품명·의도가 잘못 전사되는 사례가 독립 F에 남아 있으므로 이 단계는 필수입니다. 전사가 완료되면 편집 가능한 원문을 표시하고, 사용자가 명시적으로 제출한 현재 문자열만 LLM 또는 요청 처리 단계에 전달합니다. 취소, 빈 입력, 전사 실패 시 다음 단계는 중단합니다. 통합 검증에서 수정값 전달, 확인 전 자동 제출 차단, 취소 시 대여·반납·장치 호출 미실행을 각각 확인합니다. CLI의 `--confirm`은 이 절차를 단독 STT에서 재현하는 경로입니다.

### Git bundle과 증빙 복구

Jetson의 인계 폴더는 `/home/hansungai/LabMate-STT-Handoff-20261208.XZXoTc/`입니다. `labmate-speech-korean-stt.bundle`에는 STT 기능 브랜치의 전체 커밋 이력이 들어 있습니다. `labmate-stt-evidence.tar.gz`는 `tmp/stt/`의 별도 로컬 백업으로, 평가에 사용한 WAV 63개와 별도 상세·재녹음 전 WAV 5개, 기준표·청취표·전사 로그·채점표·해시를 포함합니다. Whisper 체크포인트는 가중치 설치 절차와 기록된 해시로 준비합니다. `SHA256SUMS`는 전송 확인에, `WAV-63.sha256`은 복구한 평가 WAV 확인에 사용합니다. 음성·실험 증빙 압축 파일은 접근 권한이 제한된 저장 위치에 별도로 복사합니다.

GitHub 팀 저장소를 바라보는 기존 clone에서, 복사한 번들 경로를 지정한 뒤 다음 순서로 확인·업로드합니다. push의 대상 ref는 STT 기능 브랜치 하나입니다.

```bash
git remote get-url origin
git bundle verify /path/to/labmate-speech-korean-stt.bundle
git fetch /path/to/labmate-speech-korean-stt.bundle \
  refs/heads/feature/speech-korean-stt:refs/remotes/jetson-bundle/feature/speech-korean-stt
git log -1 --oneline refs/remotes/jetson-bundle/feature/speech-korean-stt
git push origin refs/remotes/jetson-bundle/feature/speech-korean-stt:refs/heads/feature/speech-korean-stt
```

복사본은 `sha256sum -c SHA256SUMS`로 확인합니다. 증빙은 비어 있는 복구 폴더에 `tar -xzf labmate-stt-evidence.tar.gz -C 복구폴더`로 풀면 `tmp/stt/` 구조가 복원됩니다. 입력 해시를 재검증하려면 동일 체크포인트를 별도로 준비하고 복구된 파일을 프로젝트 루트의 원래 상대 경로에 둡니다. Windows의 전송 단계는 [Git bundle 안내](../../LabMate-speech-korean-stt/speech/README.md#6-windows에서-git-bundle로-브랜치-push)에 있습니다.

## AI 활용과 검증

아래는 대화 프롬프트의 요약입니다. 정확한 대화 전문을 대신하는 인용문이 아닙니다. 날짜와 입력·검증 범위를 결과와 구분해 기록합니다.

| 요청 단계 | 프롬프트와 AI 작업 | 직접 실행·검증·수정 |
| --- | --- | --- |
| 초기 설계 및 어휘 | 과제 요구를 바탕으로 로컬 개발 구조를 만들고, 팀 역할·핀·임계값은 미정으로 두며 수업 어휘를 대조 | 문서·모델 출처·Git 제외 동작 확인. PDF 5개 254페이지의 준비물과 EESOB 범위를 대조해 과도한 자동 검수 가정을 수정 |
| STT 개선과 재검토 | 기존 12개와 D 15개로 프롬프트·보정을 비교하고 정상 정보의 오보정을 점검 | WAV/가중치 해시, Jetson CPU 전사, 문항별 판정, 정상화 회귀 테스트. 우노가 빠진 프롬프트를 보완하고 d14 제외 민감도 및 교차 실행 확인 |
| PTT 및 추가 개발 | 마이크 준비 안내 간격을 측정하고 동일 녹음으로 S1/S2/S3 검증 | ALSA·PTY로 첫 PCM/종료/시간 제한 확인. 팀이 A의 원본 12개를 녹음하고 Codex가 해시 대조·채점·지표 계산. A 결과로 S2 고정 |
| 기록 정리 | 자료를 단일 보고서에 누적하고 원본 근거·히스토리를 보존 | 이전 본문과 표를 부록으로 옮겨 원문 대조, 내부 경로·앵커와 파일 보존을 검사. 최종 F 채점기에 문장 단위 집계를 추가해 기존 채점과 모의 통합을 검증 |
| 독립 F 최종 검증 | A·C의 24개 동일 WAV로 고정 S1/S2를 비교하고 모든 지표·실패 사례·근거를 단일 문서에 기록 | 팀이 F를 녹음. Codex가 WAV 형식·프레임·해시를 검증하고 48건을 전사·판정, 발화자별 및 통합 수치를 산출. 통합 전사 시간·최대 RSS 집계를 추가해 원본 JSONL과 대조 |
| STT 종료와 인계 | S2를 유지하고 F의 사람 청취 검수, 평가 수치 검증, 사용자 확인 의무와 별도 백업을 준비 | 24개 WAV·기준표를 청취표로 묶고 48건 판정과 지표를 독립 재계산. STT 기능 브랜치 bundle과 로컬 증빙 아카이브를 각각 복구·검증 |
| 시스템 최종 평가 | Codex에 R1~R6, E1~E7, B1~B2에 맞춰 동결 버전과 기존 실측을 대조하고, 성능·실패·실물 증빙을 단일 문서에 반영하도록 요청 | Codex가 Jetson에서 해시·시리얼 응답·SQLite 영수증을 대조하고 격리 실행과 채점을 수행했습니다. 초기 검증 코드가 학습 자료의 문자열 입력을 JSON으로 가정해 중단된 뒤 파싱을 수정했습니다. 배포 EESOB의 GPU 타이밍 측정은 `/usr/bin/time`이 없는 것을 확인한 뒤 Python의 자식 프로세스 RSS 기록으로 다시 실행했습니다. 팀이 남긴 WAV·실물 기록을 사용했고, 현장 물품 확인과 팀 발표 검수는 남아 있습니다. |

팀의 음성 녹음, Codex가 한 명령 실행·텍스트 판정, 추후 팀 독립 청취·검토를 구분합니다. 저장된 원본과 채점 기록이 있는 평가만 정량 실적으로 사용합니다. [AI 작업 상세 이력](#이력-ai-활용)

## 커밋·원본 증빙·출처

| 근거 | 커밋과 경로 |
| --- | --- |
| 구현, 최초 평가, 보정 | `ca7380a`, `aa6b3ae`, `174c6a8`, `7771d09`; `speech/audio.py`, `speech/stt.py`, `speech/vocabulary.py`, `tmp/stt/ablation-cpu/` |
| h 검증, 어휘 자원과 분할 | `3f8f6e2`, `cb1e3e7`, `af35e7b`, `b05a86b`; `tmp/stt/holdout/`, `speech/holdout.tsv`, `speech/lab_vocabulary.tsv` |
| 27개 비교·교차 실행 | `8e53402`, `685d84c`; `tmp/stt/lab-improvement.zOu4vR/`, `tmp/stt/paired-review.k4bmQ0/`, [판정 TSV](../../LabMate-speech-korean-stt/speech/improvement-ratings.tsv), [해시 명세](../../LabMate-speech-korean-stt/speech/improvement-inputs.sha256) |
| PTT 준비, A 추가 개발·F, S2 확정 | `97e6b10`, `1d67e07`, `c82ce32`, `37078c8`; `tmp/stt/lab-dev-a/profiles.3bZhu9/`, `a/S*-review.tsv`, `scored.HDOTUq/a/S*.json` |
| 독립 F 24개 | 실행 `dfbeee5`; `tmp/stt/lab-final/{a,c}/`, `tmp/stt/lab-final/profiles.bwD4RI/` 아래 `inputs.sha256`, `wav-check.tsv`, `environment.txt`, `{a,c}/S*-review.tsv`, `scored.bnqA21/` |
| 재현·회귀 | [녹음 스크립트](../../LabMate-speech-korean-stt/speech/record_batch.sh), [프로필 비교](../../LabMate-speech-korean-stt/speech/compare_profiles.sh), [채점기](../../LabMate-speech-korean-stt/speech/evaluate.py), [오디오 테스트](../../LabMate-speech-korean-stt/speech/test_audio.py), [어휘 테스트](../../LabMate-speech-korean-stt/speech/test_vocabulary.py) |
| 이전 문서 원본 | 통합 직전 커밋 `37078c8`의 다섯 문서. 원래 파일은 `git show 37078c8:파일경로`로 확인할 수 있으며 본문과 표는 아래 부록에 보존 |

참고문헌·기술 출처

- Radford 외, *Robust Speech Recognition via Large-Scale Weak Supervision*, ICML 2023. [논문](https://proceedings.mlr.press/v202/radford23a.html) · [Whisper 공식 코드](https://github.com/openai/whisper) · [고정 버전 가중치 구현](https://github.com/openai/whisper/blob/v20250625/whisper/__init__.py)
- Jetson 시스템·예제. [NVIDIA JetPack 6.2.1](https://developer.nvidia.com/embedded/jetpack-sdk-621) · [공개 한국어 WAV 사용 출처](https://github.com/SUNGBEOMCHOI/Korean-Streaming-ASR/tree/81fb3feda8601e0c3cf4e851f14c514aeee38e27)
- 「지능형 IoT 통신시스템 2026 기말 프로젝트 안내」(2026-11-18), 평가·제출 근거 pp. 5–16. [과제 기준 원문 요약](requirements_mapping.md)
- 강의 11~15주차 PDF·페이지, EESOB 분류와 데이터 출처는 [문헌 대조 이력](#이력-어휘-분석)과 [모델 출처 대장](model_sources.md)에 보존합니다.

## 개발 이력 부록

아래는 통합 전 기록입니다. 당시 조건과 계획, 실측 표, 실패 사례를 문서별로 보존했습니다. 현재 설정과 실행 순서는 위 절을 기준으로 적용합니다.

<a id="이력-stt-평가"></a>

### STT 평가 원문

원본 경로는 `speech/evaluation.md`이며, 통합 직전 버전은 `37078c8`입니다.

<!-- BEGIN HISTORICAL SOURCE speech/evaluation.md -->
<a id="이력-stt-평가-labmate-한국어-stt-평가-기록"></a>

### LabMate 한국어 STT 평가 기록

<a id="이력-stt-평가-6문장-마이크-평가"></a>

#### 6문장 마이크 평가

`01.wav`부터 `06.wav`까지 같은 파일을 `tiny`와 `base`에 입력합니다. 마이크·파일별 길이·실행 장치와 각 모델의 로딩 및 전사 시간을 기록합니다. [녹음 및 실행 명령](../../LabMate-speech-korean-stt/speech/README.md#4-동일-녹음으로-tiny와-base-비교)

| 파일 | 기준 문장 | 확인할 항목 |
| --- | --- | --- |
| `01.wav` | 13주차 실습 준비물 알려줘. | 13주차, 실습 준비물 조회 |
| `02.wav` | 아두이노 하나 빌릴게. | 아두이노, 1개, 대여 |
| `03.wav` | 빌렸던 부품 반납할게. | 기존에 빌린 부품, 반납 |
| `04.wav` | 서보모터는 내일 반납할게. | 서보모터, 내일, 반납 |
| `05.wav` | 브레드보드 두 개 반납할게. | 브레드보드, 2개, 반납 |
| `06.wav` | 다시 확인해 줘. | 재확인 |

각 전사문을 그대로 기록하고 항목별 성공 여부를 확인합니다. `하나`와 `1개`, `두 개`와 `2개`, `브레드 보드`와 `브레드보드`처럼 의미가 동일한 표기는 성공으로 판정합니다. 전사문만으로 주차·부품·의도를 확정하기 어려운 경우 해당 항목을 실패로 판정합니다. 모델 선정에는 항목 보존율을 우선 적용하고, 보존율이 같으면 동일 실행 장치의 전사 시간과 메모리 사용량을 비교합니다.

<a id="이력-stt-평가-실제-마이크-측정-결과"></a>

#### 실제 마이크 측정 결과

2026-12-03 Jetson Orin Nano에서 사용자가 USB 마이크 `plughw:2,0`으로 여섯 문장을 각각 한 번 녹음했습니다. WAV 6개는 모두 16 kHz 모노 PCM16이며 총 19.750초입니다. 동일 파일을 각 모델에 한 번씩 입력했습니다. Python 3.10, PyTorch 2.8.0, OpenAI Whisper 20250625를 사용했고 두 모델을 별도 프로세스로 순차 실행했습니다. CPU 스레드는 `OMP_NUM_THREADS=2`, `OPENBLAS_NUM_THREADS=2`, 프로세스 우선순위는 `nice -n 10`으로 설정했습니다.

| 파일 | 길이 | tiny 전사 | tiny 전사 시간 | base 전사 | base 전사 시간 |
| --- | ---: | --- | ---: | --- | ---: |
| `01.wav` | 4.375초 | 13주차 실습 준비는 알려줘 | 2.496초 | 13주 자세의 습준빔을 알려줘 | 5.197초 |
| `02.wav` | 2.625초 | 아주 이 노란아 빌릴게. | 1.953초 | 아주 이노 하나 빌릴게 | 3.853초 |
| `03.wav` | 3.250초 | 빌란부터 2분 반갑게 | 1.903초 | 필리었던 부품 반납할게 | 4.053초 |
| `04.wav` | 3.500초 | 써보면 내일 반납할게 | 1.876초 | 써보모터는 내일 반납할게 | 3.989초 |
| `05.wav` | 3.125초 | 브레드 보드 두 개 반나팔게. | 2.090초 | 브레드보드 2개 반납할게 | 4.097초 |
| `06.wav` | 2.875초 | 다시 확인해 줘 | 1.574초 | 다시 확인해줘 | 3.457초 |

| 파일 | tiny에서 보존한 항목 | base에서 보존한 항목 |
| --- | --- | --- |
| `01.wav` | 13주차 (1/2) | 없음 (0/2) |
| `02.wav` | 대여 (1/3) | 1개, 대여 (2/3) |
| `03.wav` | 없음 (0/2) | 반납 (1/2) |
| `04.wav` | 내일, 반납 (2/3) | 내일, 반납 (2/3) |
| `05.wav` | 브레드보드, 2개 (2/3) | 브레드보드, 2개, 반납 (3/3) |
| `06.wav` | 재확인 (1/1) | 재확인 (1/1) |

| 지표 | tiny · CPU | base · CPU |
| --- | ---: | ---: |
| 핵심 항목 보존 | 7/14 (50.0%) | 9/14 (64.3%) |
| 모든 항목을 보존한 문장 | 1/6 | 2/6 |
| 주차 보존 | 1/1 | 0/1 |
| 부품명 보존 | 1/3 | 1/3 |
| 수량 보존 | 1/2 | 2/2 |
| 명령 의도 보존 | 3/6 | 5/6 |
| 문자 오류율 (CER) | 17/58 (29.3%) | 11/58 (19.0%) |
| 모델 로딩 | 1.114초 | 2.310초 |
| 전사 합계 | 11.892초 | 24.646초 |
| 문장당 전사 중앙값 | 1.928초 | 4.021초 |
| 프로세스 최대 RSS | 600.0 MiB | 807.8 MiB |

문자 오류율은 한글을 NFC로 정규화하고 공백·문장부호를 제외한 문자 편집 거리의 합을 기준 문장 총 문자 수 58로 나눴습니다. 숫자와 수사의 표기 차이는 CER에 포함하고 항목별 판정에서는 의미가 같으면 성공으로 처리했습니다. 로딩은 가중치 로딩과 장치 이동을 포함하며 전사 시간에서는 파일 읽기와 디코딩을 제외했습니다. 최대 RSS는 모델 로딩을 포함한 Linux 프로세스의 누적 최고치입니다.

<a id="이력-stt-평가-최종-모델-선정"></a>

#### 최종 모델 선정

이번 평가에서 **`base` · CPU**를 LabMate 통합용 모델로 선정했습니다. `base`는 `tiny`보다 수량과 명령 의도 보존율이 높았고, 브레드보드 반납 문장의 부품·수량·의도를 모두 보존했습니다. 전사 시간 합계는 `tiny`의 약 2.1배였고 최대 RSS는 207.8 MiB 높았습니다. `base`의 13주차, 아두이노, 서보모터 인식 오류가 확인됐으므로 질문을 제출하기 전에 전사문 확인이 필요합니다. 이 비교는 문장당 한 번의 녹음을 사용했습니다.

CUDA는 이번 평가에서 실행을 보류했습니다. 기존 `labmate_llm`이 실행 중이었고, 점검 당시 `tegrastats` 세 표본에서 GPU 부하는 28~97%, `free -h`의 가용 메모리는 911 MiB였습니다. GPU와 메모리에 여유가 생기면 같은 WAV와 같은 판정 기준으로 CUDA 결과를 비교할 수 있습니다.

<a id="이력-stt-평가-공개-파일로-확인한-동작"></a>

#### 공개 파일로 확인한 동작

2026-12-03 네트워크가 제한된 환경에서 두 CPU 모델에 공개 한국어 WAV 11.731초를 각각 한 번 입력해 전사 문자열을 반환하는 것을 확인했습니다. [공개 WAV 출처](https://github.com/SUNGBEOMCHOI/Korean-Streaming-ASR/tree/81fb3feda8601e0c3cf4e851f14c514aeee38e27)

| 모델·장치 | 모델 로딩 | 전사 | 최대 RSS |
| --- | ---: | ---: | ---: |
| tiny · CPU | 0.743초 | 4.064초 | 662.9 MiB |
| base · CPU | 1.252초 | 7.355초 | 825.9 MiB |

6문장 평가는 사용자가 직접 발화하고 녹음했습니다. Codex는 환경과 WAV를 확인하고 전사 실행, 항목 판정, 지표 계산 및 보고서 정리를 진행했습니다.

<a id="이력-stt-평가-기존-녹음-6개-프롬프트정규화-개발-평가"></a>

#### 기존 녹음 6개 프롬프트·정규화 개발 평가

2026-12-03에 기존 `tmp/stt/01.wav`~`06.wav`를 CPU에서 다시 실행해 네 조건을 비교했습니다. 새 녹음은 추가하지 않았습니다. 이 평가는 코드 개발을 위한 반복 표본 6개이며, 새로운 발화자·문장에 대한 일반화 평가가 아닙니다. Python 3.10, PyTorch 2.8.0, OpenAI Whisper 20250625, `OMP_NUM_THREADS=2`, `OPENBLAS_NUM_THREADS=2`, `nice -n 10`을 사용했습니다. 각 모델은 별도 프로세스에서 한 번씩 실행했습니다.

`initial_prompt`에는 일반 실습·대여·반납 어휘와 검수 후보 부품명만 넣었습니다. 여섯 기준 문장, 주차·수량 정답은 넣지 않았습니다. 항목 판정은 보수적으로 했습니다. `13주`는 `13주차`로 인정하지 않았고, 부품명이나 기존 대여품을 특정할 수 없는 경우 실패로 처리했습니다. CER은 NFC 정규화 후 공백과 문장부호를 제외한 문자 편집 거리를 기준 문장 58자 수로 나눴습니다. 코어 14개 항목은 6문장 기준표의 주차, 준비물 조회, 부품명, 수량, 일정, 대여·반납·재확인 정보입니다. 의도 보존율은 문장별로 6개 의도를 따로 판정했고, 부품명 보존율은 명시적으로 말한 Arduino·서보모터·브레드보드 3개를 기준으로 했습니다.

| 파일 | 정답 | tiny 기본 | base 기본 | base + prompt | base + prompt + 정규화 |
| --- | --- | --- | --- | --- | --- |
| `01.wav` | 13주차 실습 준비물 알려줘. | 13주차 실습 준비는 알려줘 | 13주 자세의 습준빔을 알려줘 | 13주 자실습 준비물 알려줘. | 13주 자실습 준비물 알려줘. |
| `02.wav` | 아두이노 하나 빌릴게. | 아주 이 노란아 빌릴게. | 아주 이노 하나 빌릴게 | 아두이노 하나 빌릴게. | 아두이노 하나 빌릴게. |
| `03.wav` | 빌렸던 부품 반납할게. | 빌란부터 2분 반갑게 | 필리었던 부품 반납할게 | 필리었던 부품 반납할게. | 필리었던 부품 반납할게. |
| `04.wav` | 서보모터는 내일 반납할게. | 써보면 내일 반납할게 | 써보모터는 내일 반납할게 | 서보모터는 내일 반납할게. | 서보모터는 내일 반납할게. |
| `05.wav` | 브레드보드 두 개 반납할게. | 브레드 보드 두 개 반나팔게. | 브레드보드 2개 반납할게 | 브레드보드 2개 반납할게. | 브레드보드 2개 반납할게. |
| `06.wav` | 다시 확인해 줘. | 다시 확인해 줘 | 다시 확인해줘 | 다시 확인해줘. | 다시 확인해줘. |

| 조건 | 코어 정보 보존 | 명령 의도 보존 | 지정 부품명 보존 | CER | 모델 로딩 | 전사 합계 | 문장당 중앙값 | 최대 RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tiny 기본 · CPU | 7/14 (50.0%) | 3/6 (50.0%) | 1/3 (33.3%) | 17/58 (29.3%) | 0.750초 | 9.886초 | 1.592초 | 667.0 MiB |
| base 기본 · CPU | 9/14 (64.3%) | 5/6 (83.3%) | 1/3 (33.3%) | 11/58 (19.0%) | 1.269초 | 19.665초 | 3.279초 | 814.6 MiB |
| base + initial_prompt · CPU | 12/14 (85.7%) | 6/6 (100%) | 3/3 (100%) | 5/58 (8.6%) | 1.150초 | 21.360초 | 3.548초 | 826.1 MiB |
| base + prompt + 정규화 · CPU | 12/14 (85.7%) | 6/6 (100%) | 3/3 (100%) | 5/58 (8.6%) | 1.150초 | 21.360초 | 3.548초 | 826.1 MiB |

마지막 조건의 정규화는 여섯 문장 합계 0.0002초 미만이었고, prompt가 이미 두 부품명을 올바르게 전사해 출력 변화가 없었습니다. 별도 진단으로 prompt 없는 `base` 원문에도 같은 정규화를 적용했습니다. `아주 이노`→`아두이노`, `써보모터`→`서보모터` 두 항목이 교정되어 지정 부품명은 1/3에서 3/3, 코어 정보는 9/14에서 11/14, CER은 11/58에서 9/58 (15.5%)로 바뀌었습니다. 명령 의도 보존은 5/6으로 그대로였습니다. 이 추가 변환은 비교 네 조건과 구분한 후처리 진단입니다.

<a id="이력-stt-평가-결과-해석과-사용-기준"></a>

##### 결과 해석과 사용 기준

- 이번 6개에서는 일반 용어 프롬프트를 붙인 `base`가 가장 높은 보존율을 보였습니다. 다만 `13주차`를 `13주`로 줄여 주차 항목을 놓쳤고, `빌렸던 부품`도 알아보기 어렵게 전사했습니다. 프롬프트가 불확실한 핵심 정보를 복원해 준다고 가정하지 않습니다.
- 부품명 정규화는 등록된 별칭만 바꾸며 주차·수량·날짜·행위는 다루지 않습니다. prompt 없는 base의 두 부품명 오류에는 효과가 있었지만, prompt 적용 후에는 관측된 추가 개선이 없었습니다.
- 최종 문장은 원문 전사와 보정 결과를 따로 제공하고, 통합 시 주차·수량·대여·반납 정보가 모호하면 사용자가 확인·수정하도록 해야 합니다. 이 개발 평가는 자동으로 LLM에 전송하기 위한 정확도 보증이 아닙니다.
- CUDA는 실행하지 않았습니다. 확인 시점에 GPU 사용률은 0%였지만 Jetson RAM은 7.62 GB 중 약 6.39 GB 사용, `free`의 가용 메모리는 1.3 GiB뿐이었습니다. 팀 작업 프로세스에 메모리 압박을 줄 가능성이 있어 CUDA 모델을 올리지 않았습니다.

개발 평가의 JSONL 원시 측정 파일은 로컬 `tmp/stt/ablation-cpu/`에 있습니다. 이후 녹음은 아래 새 음성 검증에 기록했습니다. [재현 명령](../../LabMate-speech-korean-stt/speech/README.md#네-가지-비교-재현)

<a id="이력-stt-평가-새-음성-검증"></a>

#### 새 음성 검증

검증 설정은 Whisper 다국어 `base`, 한국어, 기존 `initial_prompt`와 부품명 정규화입니다. [검증 문장과 채점 항목](../../LabMate-speech-korean-stt/speech/holdout.tsv)의 처음 6개를 기본으로 녹음하고, 가능하면 10개까지 진행합니다. 준비물 조회·대여·반납·재확인과 주차·수량·제외 표현을 포함합니다. 가능하면 개발 녹음과 다른 발화자나 시연 거리에서도 녹음하고 측정 조건을 적습니다. 기준 문장이나 발음 오류를 보고 이번 검증용 프롬프트와 별칭을 수정하면 별도 개발 평가로 기록합니다.

<a id="이력-stt-평가-카메라-내장-마이크로-녹음"></a>

##### 카메라 내장 마이크로 녹음

Jetson의 VS Code Remote SSH 터미널에서 프로젝트 루트로 이동합니다. 2026-12-07 호스트 `arecord -l`에서 카메라 USB 오디오는 카드 2, 장치 0으로 확인했습니다. 재연결 뒤 번호가 바뀌면 `mic`을 조정합니다. 화면에 문장이 나오면 Enter로 녹음을 시작하고, 문장을 읽은 뒤 Enter로 종료합니다.

```bash
arecord -l
mkdir -p tmp/stt/holdout
mic=plughw:2,0
count=6  # 최대 10
while IFS=$'\t' read -r file sentence rest; do
  [[ -e "tmp/stt/holdout/$file" ]] && continue
  printf '\n[%s] %s\n' "$file" "$sentence"
  .venv/bin/python -m speech --record "tmp/stt/holdout/$file" \
    --mic "$mic" --max-seconds 10 </dev/tty || break
done < <(sed -n "2,$((count + 1))p" speech/holdout.tsv)
```

녹음은 파일당 한 발화로 저장합니다. 음성이 잘렸거나 마이크에 문제가 있으면 전사하기 전에 해당 파일의 녹음을 다시 준비합니다. 기존 개발 녹음은 `tmp/stt/01.wav`~`06.wav`, 새 녹음은 `tmp/stt/holdout/h01.wav` 이후입니다. 녹음과 전사 원본은 로컬에 보관합니다.

<a id="이력-stt-평가-전사와-채점"></a>

##### 전사와 채점

모델은 한 번 로드합니다. 다른 팀 작업이 사용하는 메모리와 GPU 부하를 확인한 후 CPU에서 시작합니다. CUDA는 공유 메모리와 GPU에 여유가 있을 때 같은 파일과 옵션으로 별도 실행합니다. 측정할 개수에 맞춰 `count`를 지정하고 실행마다 새로운 `out` 경로를 사용합니다.

```bash
(
  set -e
  count=6
  clips=tmp/stt/holdout
  out="$clips/run-01"
  device=cpu
  files=()
  for ((i=1; i<=count; i++)); do
    printf -v file '%s/h%02d.wav' "$clips" "$i"
    [[ -s "$file" ]] || { printf '녹음 누락: %s\n' "$file" >&2; exit 1; }
    files+=("$file")
  done
  mkdir "$out"
  OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 nice -n 10 .venv/bin/python -m speech \
    --file "${files[@]}" --model base --device "$device" --initial-prompt \
    --normalize-components --json > "$out/base-prompt-$device.jsonl"
  .venv/bin/python -m speech.evaluate "$out/base-prompt-$device.jsonl" --count "$count" \
    --review-out "$out/review-$device.tsv" > "$out/automatic-$device.json"
)
```

검증에서는 `--confirm`을 생략해 모델의 원문과 정규화 결과를 그대로 남깁니다. 생성한 TSV에서 `normalized_text`를 보고 `intent_ok`, `parts_ok`, `details_ok`만 채웁니다. 항목당 보존은 `1`, 누락·모호함·오류는 `0`입니다. 항목이 두 개면 기준 순서로 `1|0`처럼 기록하고, 기준 항목이 빈 열은 비워 둡니다. 일반 “아두이노”는 “아두이노 우노” 보존으로 세지 않습니다. “2개”와 “두 개”처럼 의미가 같은 표기는 인정합니다. 부품별 수량·부정·제외 관계가 바뀌면 해당 세부 항목을 실패로 판정하고, 요청의 의미까지 바뀌면 의도도 실패로 판정합니다.

```bash
out=tmp/stt/holdout/run-01
.venv/bin/python -m speech.evaluate "$out/base-prompt-cpu.jsonl" --count 6 \
  --ratings "$out/review-cpu.tsv" > "$out/summary-cpu.json"
```

- 핵심 정보 보존율은 의도·부품·세부 항목의 성공 합을 전체 기준 항목 수로 나눕니다. 명령 의도와 부품명은 각각의 분모도 따로 냅니다.
- CER은 NFC 정규화 뒤 공백과 문장부호를 제외한 편집 거리 합을 기준 문자 수로 나눕니다. 원문과 보정문 모두 계산하며 숫자 표기 차이는 문자 오류에 포함됩니다.
- 전사 시간은 파일별·합계·중앙값을 기록합니다. 모델 로딩 시간, 총 음성 길이, 최대 RSS는 별도 값입니다.

<a id="이력-stt-평가-측정-기록"></a>

##### 측정 기록

2026-12-07 Jetson Orin Nano에서 카메라 내장 마이크로 새로 녹음한 `h01.wav`~`h06.wav`를 평가했습니다. 파일은 16 kHz 모노 PCM16이며 총 24.125초입니다. STT 전용 환경의 Python 3.10.12, Whisper 20250625, PyTorch 2.8.0, 공식 `base.pt`를 사용했습니다. CPU에서 모델을 한 번 로드해 6개 녹음을 순서대로 한 번씩 전사했습니다. 두 스레드와 `nice -n 10`을 사용했습니다. 모델 로딩은 1.242초, 프로세스 최대 RSS는 800.0 MiB였습니다.

채점 도구는 저장된 개발 평가 JSONL로 검증했습니다. 기존 결과인 코어 12/14, 의도 6/6, 부품명 3/3, CER 5/58, 전사 합계 21.360초를 재현했습니다. 아래 새 음성 검증 표에는 이 값을 합산하지 않습니다.

| 설정 | 녹음 수 | 핵심 정보 | 명령 의도 | 부품명 | CER 원문 / 보정 | 전사 합계 / 중앙값 |
| --- | ---: | --- | --- | --- | --- | --- |
| base + prompt + 정규화 · CPU | 6 | 14/19 (73.7%) | 5/6 (83.3%) | 3/5 (60.0%) | 22/100 (22.0%) / 22/100 (22.0%) | 25.302초 / 3.856초 |
| base + prompt + 정규화 · CUDA | 보류 | — | — | — | — | — |

| 파일 | 음성 길이 | 원문 전사 | 코어 보존 | 문자 오류 / 기준 문자 | 전사 시간 |
| --- | ---: | --- | ---: | ---: | ---: |
| `h01.wav` | 6.750초 | 제스 배 무슨 준비물이 필요한지 알려줘. | 1/2 | 7/20 | 4.415초 |
| `h02.wav` | 2.250초 | 두 대를 빌리고 싶어요. | 2/3 | 6/15 | 3.316초 |
| `h03.wav` | 4.000초 | 브레드보드 한개만 오늘 돌려줄게요. | 4/4 | 0/15 | 3.745초 |
| `h04.wav` | 1.625초 | 잘 수 있나요? | 0/3 | 9/13 | 6.190초 |
| `h05.wav` | 4.250초 | 아까 검사한 물건을 한 번 더 확인해주세요. | 2/2 | 0/17 | 3.668초 |
| `h06.wav` | 5.250초 | 서보모터 말고 아두이노 우노 한대를 반납할게요. | 5/5 | 0/20 | 3.968초 |

- `h01`은 준비물 조회를 보존했지만 11주차를 놓쳤습니다. `h02`는 대여 의도와 2대를 보존했지만 아두이노 우노가 누락됐습니다. `h04`는 서보모터·3개·대여 문의를 모두 놓쳤습니다. 전사 결과만으로 녹음 상태와 모델 오류의 영향을 분리할 수 없어 저장된 6개 파일을 모두 채점에 포함했습니다.
- `h03`은 오늘 브레드보드 한 개만 반납한다는 내용을 보존했습니다. `h05`는 직전 검사의 재확인을, `h06`은 서보모터를 제외하고 우노 한 대를 반납한다는 내용을 보존했습니다. 부품명 정규화 전후 문자열은 6개 모두 같았습니다.
- 이번 새 녹음의 CER은 22.0%, 기존 개발용 6개는 8.6%였습니다. 문장과 녹음 조건이 다른 소표본이므로 각 결과를 별도로 보고합니다. 시연에서 준비물 조회의 주차나 대여·반납의 부품·수량·제외 범위가 빠져 있으면 사용자가 직접 고치거나 다시 말한 뒤 제출합니다.
- CPU 전사 직전 GPU 사용률은 세 관측 모두 0%였지만 가용 RAM은 약 1.3 GiB였습니다. 공유 자원에 여유가 충분하다고 확인되지 않아 CUDA 추론을 보류했습니다.

이번 실행의 `base-prompt-cpu.jsonl`, `review-cpu.tsv`, `summary-cpu.json`은 녹음과 함께 로컬 `tmp/stt/holdout/`에 있습니다.

<a id="이력-stt-평가-rag-웹-ui-연동-검토"></a>

#### RAG 웹 UI 연동 검토

현재 팀 작업 폴더의 `check_materials.py`에서 `#question` 입력칸을 확인했습니다. 입력 폼은 질문을 JSON 객체의 `question` 필드에 넣어 `POST /question`으로 전송합니다. 서버는 양끝 공백을 제거한 뒤 1~2000자의 문자열을 `session.submit`에 넘깁니다. 모의 세션을 사용한 Flask 테스트 클라이언트에서 페이지 `200`, 질문 접수 `202`, 잘못된 입력 `400`, 처리 중 `409`를 확인했습니다. 이 테스트는 Qwen과 카메라, 대여 DB 없이 폼과 라우트 계약을 확인한 것입니다.

1. 시연에서는 STT worktree의 CLI로 전사한 뒤 `--confirm`에서 문장을 확인하거나 수정합니다.
2. 최종 문자열을 RAG의 기존 **질문** 칸에 붙여 넣습니다. 사용자는 입력칸에서도 수정할 수 있습니다.
3. 사용자가 **질문하기**를 눌렀을 때만 기존 폼이 같은 JSON을 제출합니다. 기존 답변 표시는 `GET /status`를 사용합니다.

추후 입력을 자동으로 채울 때는 전사 결과를 받는 브라우저 핸들러에서 기존 `#question.value`를 채우고 포커스를 주는 방식이 최소 변경입니다. 전사 완료 시점에는 폼을 제출하지 않습니다. 사용자가 작성 중인 질문이 있으면 적용 여부를 먼저 확인합니다. `POST /question`과 RAG 처리 경로는 그대로 재사용할 수 있습니다.

팀 worktree에는 `check_materials.py`와 `agent/rag.py`의 미커밋 변경이 있습니다. STT 기존 커밋과 팀 작업본에 공통으로 바뀐 루트 README는 임시 파일로 3방향 비교했을 때 충돌했습니다. 웹 UI 연동 코드는 팀원 작업이 커밋된 이후 그 버전에서 검토합니다. 팀 공용 `.venv`에는 Whisper가 없으므로 현재 시연은 STT 전용 `.venv`와 기존 RAG 웹 실행을 각각 사용합니다.

<a id="이력-stt-평가-vision-검수-평가-인계"></a>

#### Vision 검수 평가 인계

우선 후보는 Arduino UNO(`arduino_uno`), 브레드보드(`breadboard`), 서보모터(`servo`)입니다. EESOB의 클래스 목록을 기준으로 뽑은 후보이며, 실제 시연 조건에서 검출과 수량이 맞는지 확인한 후 지원 범위를 확정합니다. [부품 카탈로그 제안](#이력-부품-카탈로그)

Vision 단계에서는 EESOB 원본 모델을 기준으로 세 부품의 실제 이미지와 정답 수량을 먼저 확보합니다. 단품, 여러 개, 다른 물건과 함께 둔 경우, 대상이 없는 경우를 포함합니다. 같은 입력과 판정 기준으로 클래스별 오검출·미검출, 수량 일치율, 추론 시간과 메모리를 비교한 뒤 최적화 여부를 결정합니다. 센서 연결은 배송 후 별도 작업입니다.

<a id="이력-stt-평가-기존-12개와-개발-d-15개-개선-평가"></a>

#### 기존 12개와 개발 D 15개 개선 평가

2026-12-08 Jetson Orin Nano에서 팀원이 녹음한 D 15개와 기존 12개를 재전사했습니다. D에는 `d12.wav`의 12월 7일 13시 07분 재녹음본을 사용했습니다. 개선과 회귀 평가의 입력은 이 27개 WAV로 고정했습니다. 최종 독립 F는 설정을 고정한 뒤 별도 세션에서 녹음·평가합니다.

Jetson Linux R36.4.4, Python 3.10.12, PyTorch 2.8.0, Whisper 20250625, 공식 다국어 `base.pt`를 사용했습니다. CPU FP32, `language=ko`, `task=transcribe`, `condition_on_previous_text=False`, CPU 스레드 2개, `nice -n 10`에서 조건별 프로세스에 모델을 한 번 로드했습니다. 온도 폴백의 난수는 평가에서 파일마다 시드 0으로 고정했습니다. 전사 시간은 파일 읽기와 모델 로딩, 표기 정규화를 제외한 시간입니다. 최대 RSS는 모델 로딩을 포함한 프로세스 전체의 최고치입니다.

<a id="이력-stt-평가-전후-실측"></a>

##### 전후 실측

| 지표 | 기존 프롬프트 + 기존 부품명 보정 | 네 품목 프롬프트 + 기존 부품명 보정 | 채택 프롬프트 + 새 표기 정규화 |
| --- | ---: | ---: | ---: |
| 핵심 정보 보존율 | 47/66 (71.21%) | 45/66 (68.18%) | 47/66 (71.21%) |
| 부품명 인식률 | 12/20 (60.00%) | 11/20 (55.00%) | 12/20 (60.00%) |
| 명령 의도 보존율 | 19/23 (82.61%) | 19/23 (82.61%) | 19/23 (82.61%) |
| 주차 보존율 | 2/7 (28.57%) | 2/7 (28.57%) | 2/7 (28.57%) |
| 수량 보존율 | 10/11 (90.91%) | 9/11 (81.82%) | 10/11 (90.91%) |
| 원문 CER | 205/307 (66.78%) | 136/307 (44.30%) | 132/307 (43.00%) |
| 정규화 후 CER | 205/307 (66.78%) | 136/307 (44.30%) | 138/307 (44.95%) |
| 전사 합계 / 중앙값 | 372.974초 / 4.115초 | 313.207초 / 3.446초 | 188.196초 / 3.444초 |
| 모델 로딩 / 최대 RSS | 1.235초 / 829.6 MiB | 1.710초 / 855.9 MiB | 1.210초 / 826.1 MiB |

| 분할 | 핵심 정보 전 → 후 | 부품명 전 → 후 | 의도 전 → 후 | 정규화 후 CER 전 → 후 | 전사 합계 / 중앙값 전 → 후 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 기존 12개 | 26/33 → 26/33 | 6/8 → 6/8 | 11/12 → 11/12 | 27/158 (17.09%) → 30/158 (18.99%) | 63.467초 / 4.182초 → 41.237초 / 3.459초 |
| 개발 D 15개 | 21/33 → 21/33 | 6/12 → 6/12 | 8/11 → 8/11 | 178/149 (119.46%) → 108/149 (72.48%) | 309.507초 / 3.875초 → 146.959초 / 3.350초 |

D는 기존 설정에서 주차 2/5, 수량 5/5였고 채택 설정에서도 같았습니다. D 기존 CER에는 `d14`의 많은 삽입 오류가 포함돼 100%를 넘었습니다. 전체 개선 폭은 이 한 파일에 크게 좌우됩니다. 민감도를 확인하기 위해 `d14`만 빼면 정규화 후 CER이 기존 82/294 (27.89%), 채택 126/294 (42.86%)로, 채택 쪽의 오류가 많았습니다. 특히 `d03`에서 무관 전사가 길어졌습니다. 공식 집계는 27개를 모두 포함합니다.

`d01`은 1.750초 녹음에서 빈 전사를 반환했고, 해당 파일 전사는 기존 163.678초에서 채택 36.340초로 측정됐습니다. 전사 합계는 이처럼 긴 실패에 민감하고, 각 조건 한 번의 실측에는 실행 중 공유 장치 부하도 반영됩니다. 정규화 후처리는 27개 합계 약 0.003초였습니다.

<a id="이력-stt-평가-채택-설정과-실패-사례"></a>

##### 채택 설정과 실패 사례

기존 15개 부품명 프롬프트와 D 우선 품목 4개 프롬프트를 비교했습니다. 네 품목으로 줄인 프롬프트에서는 `h06`의 “아두이노 우노”가 “아두이노, 운호”로 바뀌어 대상 모델과 그 모델에 붙은 수량 판정을 잃었습니다. 기존 프롬프트의 시드 0 실행에서는 `d14`에 152자의 무관한 문구와 숫자가 섞여 나왔습니다. 네 품목에 기존 평가의 `아두이노 우노`를 더한 후보를 두 파일에서 먼저 확인했습니다. `h06`의 모델명을 보존했고, `d14`는 여전히 실패했지만 전사가 10자로 줄었습니다. 세 조건의 프롬프트에는 용어만 사용했습니다.

**최종 채택**은 Whisper 다국어 `base` · CPU FP32, [5개 품목 용어 프롬프트](../../LabMate-speech-korean-stt/speech/vocabulary.py), 부품명·주차·수량 표기 정규화입니다. 의미 판정은 기존 설정과 문항별로 같았고, 전체 27개 원문 CER과 전사 합계는 세 조건 중 가장 낮았습니다.

- **부품명**. `h02`와 `d12`는 아두이노 계열 품목이, `d13`은 브레드보드가 통째로 빠졌습니다. D 단독 발화의 `d01`~`d03`에서도 부품명을 복구할 문자열을 얻지 못했습니다. 이전 개발에서 확인한 `아주 이노`의 붙여쓰기 `아주이노`와 기존 별칭 `서보모토`의 띄어쓰기 `서보 모토`를 추가했습니다. 명사 경계와 조사 조건을 유지했고 `써보면`, `운호`, 누락 부품은 보정 대상으로 삼지 않았습니다.
- **주차**. `d05`와 `d07`의 11·13주차를 보존했습니다. `d06`의 12주차, `d08`의 14주차, `d09`의 `C5 주차`는 실패입니다. 명시적인 `주차` 앞에서만 숫자 표기를 맞추므로 `13주`와 `C5 주차`가 그대로 남습니다.
- **수량**. `2개`, `두 개`, `두개`를 같은 값으로 다룹니다. `d10`의 `아두이노 세대 빌릴게요`는 부품과 대여 표현이 바로 붙어 있어 `아두이노 3대 빌릴게요`로 표기를 정리했습니다. 보정을 위해 쓰는 수량 단위는 `개`와 `대`입니다. `세대` 같은 겹치는 단어는 이처럼 부품명과 대여·반납 문맥이 붙은 경우로 제한했습니다.
- **의도**. `d06`의 준비물 조회는 채택 설정에서 “네, 못 챙겨요.”로 전사됐고, `d14`의 검수와 `h04`의 대여 문의도 손실됐습니다. `d07`의 “필요해요.”는 조회로 확정하기 어려워 실패 처리했습니다. 정규화는 원문에 인식된 의도 단어를 보존합니다.

채택 설정의 정규화는 27개 전사문 중 6개에서 수량 표기만 바꿨습니다. 6개 모두 값·단위·대상·제외 표현을 보존했고, 기준 문장의 한글 수사를 숫자로 쓰면서 문자 오류가 6개 늘었습니다. 새 부품 별칭과 주차 표기 규칙이 실제 전사를 추가로 바꾼 사례는 0개였습니다. 단위 테스트 10개로 새 별칭과 `십일 주차` 표기를 확인했으며 `세대 확인`, `네 개가 짖어요`, `13주` 같은 정상·모호 표현이 유지되는 것도 확인했습니다.

PCM 진폭을 검사했을 때 D 15개 중 13개에 PCM16 최댓값 또는 최솟값에 닿은 샘플이 있었습니다. 예를 들어 `d12`는 34,000개 중 244개, `d02`는 22,000개 중 29개입니다. `d01`과 `d03`에서도 부품명 인식이 실패했으므로 진폭 수치만으로 원인을 확정하기 어렵습니다. 별도 팀원 청취 검토와 F 세션 평가가 남아 있습니다.

<a id="이력-stt-평가-채점과-재현"></a>

##### 채점과 재현

기존 두 세트는 저장된 기준과 판정 항목을 재사용했습니다. D는 [기준 TSV](../../LabMate-speech-korean-stt/speech/vocab-dev.tsv)를 사용하고 앞 7개와 뒤 8개를 각각 채점했습니다. 핵심 정보 보존율은 기준 항목별 성공 수의 합을 사용하며 의도, 부품명, 주차, 수량도 각각 집계합니다. 수량의 단위, 적용 부품과 제한 표현이 기준에 있으면 함께 판정합니다. `필요해요.`처럼 질문인지 단정하기 어려운 표현은 조회 의도에서 실패로 판정했습니다. 발화에 없는 값의 추가는 파일별 오인식으로 기록합니다.

CER은 NFC 정규화 뒤 공백과 문장부호를 뺀 문자 편집 거리의 합계입니다. 기준 문장의 숫자 표기를 유지해 표기 차이를 CER에 포함합니다. 첫 기존 CLI 일괄 실행은 `d01`의 빈 전사에서 종료됐습니다. 비교 배치에서는 빈 전사를 행으로 저장하고 후속 파일을 처리했습니다. 빈 출력은 해당 기준 문장의 문자 전부를 삭제 오류로 채점하며 전사 시간에도 포함합니다. 집계에서는 편집 거리·기준 문자 수·성공·분모를 각각 합산하고 전체 파일의 전사 시간에서 중앙값을 구합니다. 문항별 원문, 정규화문, 의미 판정은 [판정 TSV](../../LabMate-speech-korean-stt/speech/improvement-ratings.tsv)에서 확인할 수 있습니다.

[환경과 가중치 준비](../../LabMate-speech-korean-stt/speech/README.md#1-저장소와-python-환경-준비)를 마치고, Jetson의 STT worktree 루트에서 다음을 실행합니다. WAV 원본과 측정 JSONL은 로컬에 보관합니다.

```bash
(
  set -euo pipefail
  out=$(mktemp -d tmp/stt/lab-improvement.XXXXXX)
  legacy="$out/b05a86b"
  mkdir "$legacy"
  git archive b05a86b speech | tar -x -C "$legacy"
  ln -s "$PWD/models" "$legacy/models"
  files=(tmp/stt/{01,02,03,04,05,06}.wav tmp/stt/holdout/h{01,02,03,04,05,06}.wav
         tmp/stt/lab-dev/d{01,02,03,04,05,06,07,08,09,10,11,12,13,14,15}.wav)
  sha256sum -c speech/improvement-inputs.sha256
  export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
  PYTHONPATH="$legacy" nice -n 10 .venv/bin/python speech/benchmark.py "${files[@]}" \
    > "$out/baseline.jsonl" 2> "$out/baseline.log"
  focused='실습 준비물, 대여, 반납, 검수, 수량 확인, 재확인. 아두이노, 브레드보드, 서보모터, 조도센서.'
  PYTHONPATH="$legacy" nice -n 10 .venv/bin/python speech/benchmark.py "${files[@]}" --prompt "$focused" \
    > "$out/focused.jsonl" 2> "$out/focused.log"
  nice -n 10 .venv/bin/python -m speech.benchmark "${files[@]}" \
    > "$out/selected.jsonl" 2> "$out/selected.log"
  for setting in baseline focused selected; do
    .venv/bin/python -m speech.score_lab_improvement "$out/$setting.jsonl" "$setting" \
      > "$out/$setting-summary.json"
  done
  .venv/bin/python -m unittest speech.test_vocabulary -v
  printf '%s\n' "$out"
)
```

채점 도구는 기준 판정표에 있는 전사문과 실행 출력을 직접 대조합니다. Python·PyTorch·Whisper나 WAV가 달라져 전사가 달라지면 판정 TSV를 복사하고 해당 전사와 항목 판정을 다시 검토한 뒤 `--ratings`로 지정합니다. 지연과 RSS는 Jetson의 동시 부하에 따라 달라질 수 있습니다.

이번 Jetson의 로컬 로그와 요약 JSON은 `tmp/stt/lab-improvement.zOu4vR/`에 있습니다.

<a id="이력-stt-평가-기말-프로젝트-증빙"></a>

##### 기말 프로젝트 증빙

| 평가항목 | 제출 자료에 인용할 근거 |
| --- | --- |
| E1 | Jetson에서 실제 WAV로 측정한 STT CPU FP32 의도·부품·수량 보존율, 전사 지연과 최대 RSS. 시스템 전체 루프와 다른 정밀도는 별도 통합 측정 범위 |
| E5 | 전후 비교, 부품 누락·주차 오인식·빈 출력 사례, 안전한 별칭 선정 및 F 독립 검증 계획 |
| E6 | 기존 코드 커밋, 환경과 가중치, 고정 WAV 목록, 전사·채점 명령, 문항 판정표, 회귀 테스트 |
| B1 | 팀원 녹음, Codex 구현·실측·전사문 검토, 팀 독립 검토 상태. 보고서와 발표에서 인용할 상세 내역은 [AI 활용 기록](#이력-ai-활용-stt-성능-개선) 참고 |

<a id="이력-stt-평가-문장형-명령-재검토와-잠정-설정"></a>

#### 문장형 명령 재검토와 잠정 설정

앞 절의 ‘채택’은 `8e53402`에서 비교한 5개 품목 프롬프트와 새 정규화의 조합을 가리킵니다. 같은 27개를 사용해 기존 설정 `b05a86b`와 이 조합의 문항별 판정을 다시 확인했습니다. 잠정 선정은 아래에서 문장형 명령의 의미 보존과 같은 조건에서 잰 처리 시간을 기준으로 합니다.

<a id="이력-stt-평가-문항별-의미-판정-변화"></a>

##### 문항별 의미 판정 변화

| 채점 항목 | 성공 유지 | 성공 → 실패 | 실패 → 성공 | 실패 유지 |
| --- | ---: | ---: | ---: | ---: |
| 부품명 | 12 | 0 | 0 | 8 |
| 명령 의도 | 19 | 0 | 0 | 4 |
| 주차·수량 등 세부 정보 | 16 | 0 | 0 | 7 |
| 합계 | 47 | 0 | 0 | 19 |

모든 항목이 맞은 12개 문항은 양쪽에서 동일했습니다. `02`, `04`, `05`, `06`, `h03`, `h05`, `h06`, `d04`, `d05`, `d10`, `d11`, `d15`입니다. 나머지 15개 문항은 양쪽 모두 실패 항목이 남았습니다. `d14`는 출력 길이가 줄어든 경우이며 부품명과 검수 의도 판정은 둘 다 실패였습니다. [문항별 원문과 판정표](../../LabMate-speech-korean-stt/speech/improvement-ratings.tsv)

<a id="이력-stt-평가-발화-형태와-d14의-영향"></a>

##### 발화 형태와 d14의 영향

| 분할 | 핵심 정보 전 → 후 | 부품명 전 → 후 | 원문 CER 전 → 후 | 정규화 후 CER 전 → 후 |
| --- | ---: | ---: | ---: | ---: |
| 전체 27개 | 47/66 → 47/66 | 12/20 → 12/20 | 66.78% → 43.00% | 66.78% → 44.95% |
| 전체에서 `d14` 제외 26개 | 47/64 → 47/64 | 12/19 → 12/19 | 27.89% → 40.82% | 27.89% → 42.86% |
| 단독 부품명 `d01`–`d04` 4개 | 1/4 → 1/4 | 1/4 → 1/4 | 123.53% → 364.71% | 123.53% → 364.71% |
| 문장형 명령 23개 | 46/62 → 46/62 | 11/16 → 11/16 | 63.45% → 24.14% | 63.45% → 26.21% |
| 문장형에서 `d14` 제외 22개 | 46/60 → 46/60 | 11/15 → 11/15 | 22.02% → 20.94% | 22.02% → 23.10% |

단독 부품명은 두 설정에서 조도센서 `d04`만 맞았습니다. `d01`은 빈 전사였고, `d02`와 `d03`은 목표 부품명을 보존하지 못했습니다. 최신 설정에서는 특히 `d03`의 무관 전사 삽입이 길었습니다. 문장형 명령 23개에서 모든 항목이 맞은 것은 각각 11개, 의도 보존은 각각 19/23입니다. `d14`를 제외한 문장형 원문 CER 차이는 277자 중 오류 3개 감소에 해당하고, 숫자 표기 변환 뒤에는 문자 오류가 3개 늘었습니다. 전체 CER은 이 민감도 분석과 함께 참고 지표로 남깁니다.

<a id="이력-stt-평가-정규화-오보정-확인"></a>

##### 정규화 오보정 확인

최신 전사 27개에서 정규화가 바꾼 것은 `h02`, `h03`, `h06`, `d08`, `d10`, `d12`의 수량 표기 6건입니다. 각 수량의 값·단위와 원문에 인식된 부품·명령·제외 정보는 보존됐습니다. 새 부품명 별칭이나 주차 규칙이 실측 전사를 바꾼 사례는 0건입니다. 아래는 정규화 함수를 직접 실행한 별도 정상 문장입니다.

| 원문 | 기존 정규화 | 최신 정규화 | 확인 |
| --- | --- | --- | --- |
| 사진을 LDR로 저장해 주세요. | 사진을 조도센서로 저장해 주세요. | 사진을 조도센서로 저장해 주세요. | 사진 표현의 LDR을 부품으로 바꾸는 기존 별칭 오보정 |
| 교재에서 두개 내 압력이라는 표현을 찾아 주세요. | 원문 유지 | 교재에서 2개 내 압력이라는 표현을 찾아 주세요. | ‘두개 내’의 명사를 수량으로 바꾼 새 오보정 |
| 아두이노 세대 확인해 주세요. | 원문 유지 | 원문 유지 | 장치 세대 표현 보존 |
| 네 개가 짖어요. | 원문 유지 | 원문 유지 | 수량과 겹치는 표현 보존 |
| 13주에 서보모터 다섯 개를 대여할게요. | 원문 유지 | 13주에 서보모터 5개를 대여할게요. | ‘13주’와 수량값·단위·대여 의도 보존 |

<a id="이력-stt-평가-같은-추론-조건의-문장형-처리-시간"></a>

##### 같은 추론 조건의 문장형 처리 시간

2026-12-08 Jetson에서 동일한 `base.pt`를 CPU FP32로 한 번 로드했습니다. `01.wav`로 예열한 뒤 문장형 파일 23개에서 기존 프롬프트와 최신 프롬프트를 연속 실행했습니다. 앞 조건을 파일마다 교대로 바꿨으며 기존이 먼저인 쌍은 12개, 최신이 먼저인 쌍은 11개였습니다. 각 추론 직전에 시드 0을 다시 설정했습니다. 언어·디코더·스레드·우선순위·PCM은 동일했습니다. 파일 읽기, 예열, 모델 로딩과 정규화는 아래 전사 시간에서 제외했습니다. 총 46개 전사에서 원문과 각 조건의 정규화문이 앞 절 판정표와 모두 일치했습니다.

| 문장형 분할 | 전사 합계 전 → 후 | 전사 중앙값 전 → 후 | 최신이 빠른 문장 수 |
| --- | ---: | ---: | ---: |
| 전체 23개 | 116.870초 → 92.989초 | 3.560초 → 3.395초 | 21/23 |
| `d14` 제외 22개 | 95.135초 → 74.114초 | 3.543초 → 3.373초 | 20/22 |
| 두 설정 모두 모든 채점 항목을 맞힌 11개 | 38.789초 → 37.663초 | 3.527초 → 3.422초 | 9/11 |
| `d14`·`d06`·`h04` 제외 20개 | 70.427초 → 68.085초 | 3.517초 → 3.396초 | 18/20 |

합계 감소 23.881초 중 18.678초는 여전히 실패한 `d06`과 `h04`에서 나왔습니다. 전자는 18.593초 → 3.063초, 후자는 6.115초 → 2.967초입니다. 성과는 이번 개발 녹음에서 관측한 문장형 처리 시간 단축으로 기록합니다. 성공한 11개에서 중앙값 차이는 약 0.104초였습니다. 별도 프로세스에서 실행한 앞 절의 단독 발화 4개는 중앙값이 33.558초 → 27.698초였고, 단독 발화는 이번 교차 측정에서 제외했습니다.

교차 측정의 실행 코드, 전사 JSONL, 집계는 Jetson 로컬의 `tmp/stt/paired-review.k4bmQ0/`에 보관했습니다.

<details>
<summary>교차 측정 재현 명령</summary>

```bash
(
  set -euo pipefail
  sha256sum -c speech/improvement-inputs.sha256
  out=$(mktemp -d tmp/stt/paired-review.XXXXXX)
  git show b05a86b:speech/vocabulary.py > "$out/legacy-vocabulary.py"
  files=(tmp/stt/{01,02,03,04,05,06}.wav tmp/stt/holdout/h{01,02,03,04,05,06}.wav
         tmp/stt/lab-dev/d{05,06,07,08,09,10,11,12,13,14,15}.wav)
  OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 nice -n 10 \
    .venv/bin/python - "$out/legacy-vocabulary.py" "${files[@]}" \
    > "$out/paired.jsonl" 2> "$out/paired.log" <<'PY'
import json
from pathlib import Path
import runpy
import sys
from time import perf_counter

import torch

from speech import SpeechError
from speech.audio import read_audio
from speech.stt import WhisperSTT
from speech.vocabulary import LABMATE_PROMPT, normalize_transcript

legacy = runpy.run_path(sys.argv[1])
conditions = (
    ("baseline", legacy["LABMATE_PROMPT"], legacy["normalize_components"]),
    ("latest", LABMATE_PROMPT, normalize_transcript),
)
model = WhisperSTT(model="base", device="cpu")
torch.manual_seed(0)
model.transcribe(read_audio(Path(sys.argv[2])), initial_prompt=None)
for index, path in enumerate(map(Path, sys.argv[2:])):
    pcm = read_audio(path)
    order = conditions if index % 2 == 0 else conditions[::-1]
    for position, (setting, prompt, normalize) in enumerate(order, 1):
        torch.manual_seed(0)
        started = perf_counter()
        try:
            raw = model.transcribe(pcm, initial_prompt=prompt)
        except SpeechError as exc:
            if str(exc) != "인식된 텍스트가 없습니다.":
                raise
            raw = ""
        decoded = perf_counter()
        normalized = normalize(raw)
        finished = perf_counter()
        print(json.dumps({
            "file": path.name, "setting": setting, "position": position,
            "raw_text": raw, "normalized_text": normalized,
            "transcribe_seconds": decoded - started,
            "normalize_seconds": finished - decoded,
        }, ensure_ascii=False), flush=True)
PY
  printf '%s\n' "$out"
)
```

</details>

<a id="이력-stt-평가-사용자-테스트-전-잠정-확정"></a>

##### 사용자 테스트 전 잠정 확정

**Whisper 다국어 `base` · CPU FP32, 5개 품목 `initial_prompt`, Whisper 원문 표시**를 사용자 테스트용으로 잠정 확정합니다. 문장형 핵심 정보 보존율은 두 프롬프트에서 46/62였고, 5개 품목 프롬프트에서 처리 시간이 짧았습니다. 실제 녹음의 수량 표기 6건은 원문의 값과 단위로 판정이 가능했고, 별도 정상 문장에서 자동 정규화의 오보정을 확인했습니다. 따라서 사용자 테스트는 `--no-normalize --confirm`으로 원문을 보고 필요할 때 직접 수정하는 방식입니다. [마이크 사용자 테스트 명령](../../LabMate-speech-korean-stt/speech/README.md#잠정-설정으로-마이크-사용자-테스트)

사용자 테스트 후 설정을 확정하면 독립 F 12개로 비교합니다. 기본 Whisper `base`는 프롬프트 없이 원문을, 확정 후보는 5개 품목 프롬프트로 원문을 출력하도록 두고 동일 WAV·시드·장치·디코더·스레드·채점 기준을 적용합니다. 이번 재검토는 기존 12개와 D를 근거로 했으며, F 결과는 별도 독립 검증으로 기록합니다.

<a id="이력-stt-평가-ptt-시작과-종료-타이밍-점검"></a>

#### PTT 시작과 종료 타이밍 점검

기존 코드는 `arecord` 프로세스를 띄우면 곧바로 녹음 중 안내를 표시했습니다. 동일 USB 마이크 `plughw:2,0`에서 3회 점검했을 때 프로세스 시작 함수는 1.6~1.8ms에 반환했고, 그 시점의 PCM은 세 번 모두 0바이트였습니다. 첫 PCM 쓰기가 관측된 시점은 호출 후 146.0ms, 147.7ms, 1,939.8ms였습니다. 이 점검은 화면 안내와 입력 가능 시점 사이의 차이를 확인한 것입니다. 기존 개발 녹음의 인식 실패 원인은 확인되지 않았습니다.

이제 완전한 PCM 프레임이 임시 파일에 기록된 뒤 발화 시작 안내를 표시합니다. 사용자가 말을 마치고 Enter를 누르면 마이크 종료 전 최대 녹음 시간 안에서 0.25초를 기다려 끝부분을 담습니다. 최대 녹음 시간에 도달하면 자동 종료되므로 제한을 넘긴 발화는 잘릴 수 있습니다.

변경 뒤 같은 USB 마이크에서 3회 확인한 결과, 첫 PCM이 준비된 뒤 시작 함수가 153.3~1,931.9ms에 반환했고 세 번 모두 4,000바이트가 이미 들어와 있었습니다. 임시 WAV로 실제 PTT 경로도 확인했습니다. 시작 안내 직후 종료 Enter를 누른 시험은 0.500초, 최대 시간을 1초로 둔 자동 종료 시험은 1.000초의 정상 PCM16 WAV를 저장했습니다. 이 점검은 장치 타이밍과 파일 저장 경로를 확인했습니다.

<a id="이력-stt-평가-추가-개발-검증-및-독립-f-평가-구성"></a>

#### 추가 개발 검증 및 독립 F 평가 구성

개선된 PTT로 A의 문장형 명령 12개를 별도 녹음해 같은 WAV로 S1(기본 `base`), S2(`base`와 5개 품목 프롬프트), S3(S2 원문에 현재 표기 정규화·보정 매핑 적용)를 비교합니다. CPU FP32, 한국어 전사, 시드와 입력 순서를 고정합니다. 주변 소음과 마이크 초기화 지연은 기존 결과에 영향을 주었을 수 있으나, 개별 실패의 원인은 확인되지 않았습니다.

추가 개발 비교와 필요한 최소 수정이 끝난 뒤 설정을 고정합니다. A와 신규 발화자 C가 같은 독립 F 기준 문장 12개씩을 별도 세션에서 녹음합니다. A는 새 문장에 대한 평가, C는 새 발화자의 새 문장에 대한 평가입니다. 같은 발화자의 동일 WAV로 기본 `base`와 확정 설정을 비교하고, 발화자별 12개와 전체 24개의 결과를 기록합니다. [추가 개발 검증](#이력-녹음-계획-발화자-a-추가-개발-검증) · [독립 F 녹음 및 평가](#이력-녹음-계획-f-원본-wav-전사와-채점)

<a id="이력-stt-평가-발화자-a-추가-개발-12문장-채점과-최종-설정"></a>

#### 발화자 A 추가 개발 12문장 채점과 최종 설정

2026-12-08에 개선된 PTT로 저장한 `a01.wav`~`a12.wav`를 [기준표](../../LabMate-speech-korean-stt/speech/vocab-dev-a.tsv)와 대조해 채점했습니다. WAV 12개, 기준표와 모델 가중치의 해시를 검증했습니다. S1과 S2는 Whisper 다국어 `base` · CPU FP32, 한국어, 파일별 시드 0의 동일 조건입니다. S3는 S2와 동일한 원문에 현재 매핑과 정규화를 적용한 결과입니다. 각 모델 조건은 한 번씩 측정했습니다.

| 지표 | S1 기본 base | S2 5개 품목 프롬프트 | S3 S2 + 정규화 |
| --- | ---: | ---: | ---: |
| 핵심 정보 보존 | 22/33 (66.67%) | 31/33 (93.94%) | 31/33 (93.94%) |
| 부품명 | 3/10 | 10/10 | 10/10 |
| 주차 | 4/5 | 4/5 | 4/5 |
| 수량 | 5/6 | 6/6 | 6/6 |
| 의도 | 10/12 | 11/12 | 11/12 |
| 모든 항목이 맞은 문장 | 4/12 | 10/12 | 10/12 |
| 출력 CER | 35/211 (16.59%) | 24/211 (11.37%) | 27/211 (12.80%) |
| 처리 시간 합계 / 중앙값 | 42.009초 / 3.485초 | 44.573초 / 3.716초 | 44.574초 / 3.716초 |

수량이 특정 부품에 묶여 있는 `a07`에서 S1은 “아주 인호 한 대”로 전사했습니다. 한 대라는 수량 자체는 남았으나 아두이노와의 연결이 빠져 해당 수량 항목을 실패로 채점했습니다. `a04`의 “구한되요”는 조도센서 포함 여부를 묻는 의도가 불명확해 세 조건에서 의도 실패로 채점했습니다. `a05`의 “시 모듈자/차”는 세 조건 모두 15주차 실패입니다. `a01`은 “부품”이 “부분”으로 바뀌었고, 챙겨 갈 목록을 보여 달라는 요청은 보존된 것으로 채점했습니다.

S2는 S1에서 빠졌던 핵심 항목 9개를 회복했습니다. 그중 7개는 부품명입니다. S1의 반복 오인식 “서브 모터”는 `a08`, `a11` 두 곳에서 S2가 올바르게 전사했습니다. S3는 `a06`, `a07`, `a10`에서 수량 표기만 바꿨고 의미 오보정 관찰은 0건이었습니다. 기준 문장에 한글로 표기된 숫자가 숫자 문자로 바뀌면서 CER 오류가 3개 늘었습니다.

기존 6문장 개발 편에서는 당시 용어 프롬프트를 추가하자 핵심 정보가 9/14에서 12/14로 올랐습니다. 기존 27개 비교에서 현재 5개 품목 프롬프트의 핵심 정보는 정규화 전후 47/66으로 같았고, CER은 원문 43.00%, 정규화 후 44.95%였습니다. 당시 정상 문장 점검에서 별칭과 숫자 표기의 오보정도 확인했습니다. 기존 27개 표의 ‘기존 설정’은 15개 품목 프롬프트를 쓴 조건이므로 기본 `base`와의 비교 근거는 기존 6개 비교와 이번 A 12문장 비교에 두었습니다.

**독립 F 최종 설정은 S2로 고정합니다.** Whisper 다국어 `base` · CPU FP32, 한국어, 현재 5개 품목 프롬프트, Whisper 원문 출력(`--no-normalize`)입니다. 부품명 보존을 우선해 S1보다 중앙값이 약 0.232초 긴 S2를 선정했습니다. 기존 `d09`와 이번 `a05`에서 15주차를 놓쳤지만 잘못 나온 표현이 달라, 특정 주차를 추정하는 규칙을 추가할 근거가 부족합니다. 추가 보정은 보류합니다.

파일별 판정과 채점 결과는 Jetson 로컬 `tmp/stt/lab-dev-a/profiles.3bZhu9/` 아래 `a/S*-review.tsv`와 `scored.HDOTUq/a/S*.json`에 있습니다. 독립 F는 A와 C의 새 문장 각 12개에 대해 S1과 S2를 비교합니다. [독립 F 녹음 및 평가 절차](#이력-녹음-계획-f-원본-wav-전사와-채점)

<!-- END HISTORICAL SOURCE speech/evaluation.md -->

<a id="이력-어휘-분석"></a>

### 실습 어휘와 명령 분석 원문

원본 경로는 `speech/vocabulary_analysis.md`이며, 통합 직전 버전은 `37078c8`입니다.

<!-- BEGIN HISTORICAL SOURCE speech/vocabulary_analysis.md -->
<a id="이력-어휘-분석-labmate-stt-실습-어휘와-명령-범위"></a>

### LabMate STT 실습 어휘와 명령 범위

<a id="이력-어휘-분석-적용-범위"></a>

#### 적용 범위

우선 음성으로 지원할 범위는 **실습 준비물 조회, 대여, 반납, 검수, 재검수**입니다. 녹음과 STT 채점은 아두이노, 브레드보드, 서보모터, 조도센서 같은 일반 명칭을 기준으로 합니다. Vision 우선 후보는 Arduino UNO, 브레드보드, 서보모터입니다. 실제 영상에서 검출과 개수 판정 성능을 확인한 뒤 확정합니다. 세부 모델과 실습 규격은 PDF 근거를 찾는 RAG의 영역으로 둡니다. [간소화한 녹음 계획](#이력-녹음-계획)

USB 데이터 기능이나 Nano 33 BLE의 보드 버전처럼 외관만으로 판정하기 어려운 항목은 수동 확인 대상으로 둡니다. UART·MQTT·BLE·함수 호출처럼 수업 설명에 쓰이는 용어는 STT·RAG 검색 어휘로 관리합니다. 저항과 배선용 전선·점퍼선은 사용자의 범위 결정에 따라 지원 어휘, 검수 계획, 신규 녹음에서 제외했습니다. USB 데이터 케이블은 별도 장비로 유지합니다. 수업 PDF 원문과 기존 STT 실험 설정은 보존합니다.

<a id="이력-어휘-분석-출처와-추출-방법"></a>

#### 출처와 추출 방법

Jetson의 `LabMate/documents`에 있는 PDF 5개 **254페이지 전체**를 페이지 단위로 텍스트 추출했습니다. 페이지별 제목과 내용을 훑은 뒤 준비물표, 배선도 표기, 동작 예시, 용어표와 평가 사례를 원문에서 대조했습니다. 수업과 직접 관련 있는 명칭을 남기고 설치 명령 전체, 예시 주소, 파일명과 식별값처럼 음성 어휘로 쓰일 가능성이 낮은 문자열은 대부분 제외했습니다. 아래의 페이지는 PDF 첫 장을 p.1로 세는 번호입니다.

| 출처 ID | 원본 | 페이지 | 주요 근거 |
| --- | --- | ---: | --- |
| W11 | [11주차 Serial 통신 Lab.1](../documents/11주차_Serial통신_Lab1.pdf) | 68 | p.5 준비물, pp.6–16 배선·UART, pp.39–57 조도·서보·필터 |
| W12 | [12주차 MQTT 통신 Lab.2](../documents/12주차_MQTT통신_Lab2.pdf) | 42 | pp.4–5 기존 회로 재사용, pp.6–15 MQTT 용어, pp.20–33 브리지·실행 |
| W13 | [13주차 Function Calling I](../documents/13주차_FunctionCalling_I.pdf) | 58 | pp.8–13 용어·안전장치, pp.42–48 부품·명령·평가, p.57 사람 확인 |
| W14 | [14주차 Function Calling II · Fine Tuning](../documents/14주차_FunctionCalling_II_Fine_Tuning.pdf) | 34 | pp.7–9 학습·평가 설계, pp.24–27 제어 결과, p.33 범위 밖 요청 |
| W15 | [15주차 BLE 통신 Lab.4](../documents/15주차_BLE통신_Lab4.pdf) | 52 | p.6 준비물, pp.10–18 BLE·IMU, pp.31–50 실습·응용 |

BLE PDF의 표지와 실습 흐름(p.1, p.3)은 ‘14주차-2’, 파일명과 본문(p.9 등)은 ‘15주차’로 표시합니다. 카탈로그 출처 ID는 저장소 파일명 기준 W15입니다. 사용자가 14주차를 물었다고 BLE 자료만 선택하거나, 15주차로 자동 보정하지 않습니다.

[용어 사전 TSV](../../LabMate-speech-korean-stt/speech/lab_vocabulary.tsv)에는 **102개 항목**의 한국어 권장명, 영문명 또는 약어, PDF와 페이지, 우선순위, 기존 카탈로그와의 관계를 담았습니다. 분류별로 Vision 후보 6개, 수동 확인 13개, STT·RAG 83개입니다. 이 숫자는 사전 항목 수입니다. 계열과 규격이 별도 행인 경우가 있어 실제 재고나 지원 부품 수로 해석하지 않습니다. ‘한국어 권장명’은 LabMate의 표준 표기를 제안한 것입니다.

- **P0**는 세 우선 품목과 음성 명령 핵심 표현입니다. **P1**은 실습에서 부를 가능성이 있는 장비·기술어와 일부 범위 밖 예시입니다. **P2**는 세부 규격·약어·도구 이름처럼 주로 자료 검색에 필요한 항목입니다.
- `source`의 `W11:p5`는 W11 PDF 5페이지입니다. 예상 요청 표현의 직접 출처가 과제 PDF에 없으면 `LabMate:`로 표시했습니다. `eesob_related`는 관련 라벨입니다. 후보 행이 아닌 곳의 라벨은 미확정이거나 구분해야 할 유사 라벨입니다.

<a id="이력-어휘-분석-기존-카탈로그와-비교"></a>

#### 기존 카탈로그와 비교

[기존 부품 제안](#이력-부품-카탈로그)은 물품 ID와 검수 범위가 중심입니다. 현재 TSV에는 기존 항목 12개, 계열·세부 규격을 구체화한 항목 4개, 기존 표에 없던 장비·부품 관련 용어 16개가 있습니다. 통신·제어·평가 용어와 명령 70개는 부품 카탈로그의 적용 범위 밖입니다.

| 구분 | 확인한 항목과 판정 기준 | 출처 |
| --- | --- | --- |
| 우선 자동 검수 후보 | **Arduino UNO → `arduino_uno`**, **브레드보드 → `breadboard`**, **서보모터 → `servo`**. 보드 개정·배선·SG90 동작 여부는 별도 확인 | W11 p.5, pp.39–43, p.54; W13 pp.42–45 |
| 후순위 자동 검수 후보 | 택트 스위치 `button`/`switch`, CdS 조도센서 `ldr`, 스피커 `speaker`. 스피커는 자석의 대체 후보로만 제시된 품목 | W11 pp.5–7, pp.39–41; W15 p.6 |
| 이번 범위 제외 | 저항과 배선용 전선·점퍼선. 수업자료에 등장하지만 지원 어휘와 검수 대상에 등록하지 않음 | W11 pp.5–8, p.40; W13 p.45 |
| 수동 확인 · 누락 보완 | Micro-USB 데이터형, Bluetooth USB 동글, 보조 배터리, 이어폰 케이스. Jetson·자석·단일 LED도 수동 범위. `bluetooth`, `lipo`, `led_matrix` 라벨로 이 품목들을 확정할 수 없음 | W11 pp.5–9; W15 pp.6–7, p.21 |
| 수동 확인 · 보드 | Arduino Nano 33 BLE와 Rev2, CH340 등 UNO 호환 보드 차이. `arduino_nano`는 개정과 BLE를 판정할 만큼 구체적인 라벨이 아님 | W11 pp.5, 12; W15 pp.6, 16–17 |
| STT·RAG · 내장 소자 | 내장·RGB LED, IMU와 LSM9DS1/BMI270/BMM150, 가속도·자이로·지자기 센서. 독립 대여품으로 카운트하지 않음 | W15 pp.6, 16–17, 23 |
| STT·RAG · 기술 및 범위 밖 | MQTT 토픽·QoS, GATT·UUID, 함수 호출·ACK, 파인튜닝. 부저와 온도센서는 Lab.3 제어 범위 밖 예시. `buzzer` 검출 라벨은 수업의 제어 지원과 별개 | W12 pp.6–15; W13 pp.8–13, 42, 46; W14 pp.25–27; W15 pp.10–15 |

EESOB 관련 라벨은 [저장소에 기록된 48개 클래스](../models/README.md)와 문자열을 대조했습니다. 영상에서의 오검출·미검출·수량 성능은 이번 분석에서 측정하지 않았습니다. 카메라나 로드셀처럼 프로젝트에 필요한 용어는 별도의 LabMate 출처로 추가할 수 있습니다.

<a id="이력-어휘-분석-예상-사용자-명령"></a>

#### 예상 사용자 명령

다음 문장은 11·15주차의 준비물표, 13·14주차의 자연어·사람 확인 사례, 현재 LabMate의 질문·검수·대여 흐름을 참고해 새로 작성한 예시입니다. 다섯 가지 음성 명령이 모두 현재 웹에서 연결됐다는 뜻은 아닙니다. [팀 통합 흐름의 근거](../agent/README.md)

수업의 직접 사례는 W11 p.9 배선 점검, W12 pp.26–27 토픽 구독·발행, W13 p.46의 “LED 켜줘”·“서보를 45도로”, W15 pp.31–33의 BLE 탐색·연결·읽기/쓰기입니다. 이런 표현은 실습 질문의 대상이 될 수 있지만, 입출고·검수와 별도 의도로 분류합니다. 대여 장부와 재검수 맥락은 팀 worktree의 `agent/README.md`와 `check_materials.py`도 읽어서 참고했습니다.

| 기능 | 예상 표현 | 보존할 의미와 확인 |
| --- | --- | --- |
| 준비물 조회 | “이번 실습에 뭐 챙겨?” / “12주차 준비물 목록 보여 줘.” | 주차를 말했으면 그대로 전달. ‘이번’만으로 특정 주차를 확정하지 않음 |
| 대여 | “우노 한 대 빌릴래요.” / “브레드보드 빌릴 수 있어요?” | 품목·수량·시점. 가능 여부 문의는 기록 실행과 구분 |
| 반납 | “아까 빌린 서보 돌려드릴게요.” / “우노는 빼고 브레드보드만 반납할래요.” | 참조 대상과 제외 범위. ‘서보를 돌려’는 각도 제어일 수도 있어 문맥 확인 |
| 수량 확인 | “지금 브레드보드가 몇 장 보여?” / “서보 몇 개를 아직 안 돌려줬어?” | 감지 수량과 미반납 수량을 구분. 자료에 필요한 개수를 물으면 PDF로 조회 |
| 재검수 | “방금 올린 서보만 다시 봐 줘.” / “다시 세어 줘.” | 직전 검수와 대상의 존재, ‘만’의 적용 범위. 직전 결과가 없으면 대상 확인 |
| 보류 또는 일반 질문 | “나노 하나.” / “부저를 울려 줘.” / “MQTT 구독이 뭐야?” | 단독 부품명은 의도 미정. 수업 질문과 검수 요청을 구분하고 범위 밖 기능은 알림 |

초안의 목적으로 쓰는 필드는 `intent`, `component_id`, `quantity`, `unit`, `week`, `due_date`, `excluded_components`, `count_source`입니다. 단위 예는 개·대·장, 수량 출처 예는 PDF 필요 수량·카메라 감지 수량·대여 장부의 미반납 수량입니다. “열 개 이상”의 최소 조건과 “두 개만”의 제한을 남깁니다. 값이 빠졌으면 미정으로 두고 사용자가 확인합니다. 시연에서는 기존 질문창의 전사문을 사람이 고친 후 제출합니다. [기존 인터페이스 검토](#이력-stt-평가-rag-웹-ui-연동-검토)

<a id="이력-어휘-분석-실제-녹음-12개-오류-분석"></a>

#### 실제 녹음 12개 오류 분석

2026-12-03의 개발 녹음 6개와 2026-12-07의 새 검증 녹음 6개를 확인했습니다. WAV 12개의 형식과 길이를 저장된 JSONL과 대조했습니다. 합계 43.875초입니다. 이전 전사를 재사용해 기준 문장, 원문, 보정문을 대조했습니다. 새 모델 실행이나 청취를 통한 녹음 품질 판정은 하지 않았습니다. 개발 6개의 tiny·base·base+prompt 출력은 **같은 여섯 파일에 대한 조건 비교**입니다.

| 파일 | 기준의 핵심 | 실제 관측과 분류 |
| --- | --- | --- |
| 개발 01 | 13주차 준비물 조회 | base+prompt의 “13주 자실습”은 준비물 의도를 남겼지만 주차를 잃음. tiny에서는 주차를 보존하고 ‘준비물’이 흐려짐 |
| 개발 02 | 아두이노 1개 대여 | base의 “아주 이노”는 제한된 별칭으로 복구. base+prompt는 아두이노·하나·대여 보존 |
| 개발 03 | 앞서 빌린 부품 반납 | tiny의 “빌란부터 2분 반갑게”에서 원문에 없는 숫자 표현과 반납 의도 손실. base+prompt의 “필리었던 부품”은 이전 대여 참조가 불명확하지만 반납 의도 보존 |
| 개발 04 | 서보모터 내일 반납 | base “써보모터”는 별칭 보정 가능. tiny의 “써보면”은 정상적인 일반 표현일 수 있음. base+prompt는 모두 보존 |
| 개발 05 | 브레드보드 2개 반납 | tiny의 “반나팔게”는 반납 의도 실패로 집계. base+prompt는 부품·수량·의도를 보존. ‘두 개’ → ‘2개’는 의미상 동일 |
| 개발 06 | 재확인 | “확인해 줘”와 “확인해줘”의 띄어쓰기 차이. 재확인 보존 |
| 검증 h01 | 11주차 준비물 조회 | “제스 배 무슨 준비물이…”에서 주차 누락·대체. 조회 의도는 남음 |
| 검증 h02 | 아두이노 우노 2대 대여 | “두 대를 빌리고 싶어요.”로 품목 전체 누락. 2대와 대여 보존 |
| 검증 h03 | 브레드보드 1개만 오늘 반납 | ‘한개만’ 띄어쓰기만 달라짐. 제한·시점·의도 보존 |
| 검증 h04 | 서보모터 3개 대여 가능 문의 | “잘 수 있나요?”로 부품·수량·의도 모두 손실. 1.625초로 가장 짧았으나 원인은 확인되지 않음 |
| 검증 h05 | 직전 검사 재확인 | 문장 띄어쓰기만 달라짐. 직전 검사 대상 지시와 재확인 보존 |
| 검증 h06 | 서보모터 제외, 우노 1대 반납 | ‘서보 모터’ → ‘서보모터’, ‘한 대’ → ‘한대’ 결과. 두 부품과 제외 범위·수량·반납 보존 |

같은 base+prompt+정규화 설정에서 개발용은 핵심 정보 **12/14**, 의도 **6/6**, 부품명 **3/3**, CER **8.6%**였습니다. 새 검증은 각각 **14/19**, **5/6**, **3/5**, **22.0%**였습니다. 전사 시간은 각각 합계 **21.360초**, **25.302초**였습니다. 문장과 녹음 조건이 다른 소표본이므로 데이터별로 보고합니다. 검증 6개는 원문과 보정문이 같았습니다. [수치 및 기준 문장](#이력-stt-평가)

이번 관측에서는 **발음·표기 대체**, **주차 누락이나 변형**, **품목 전체 누락**, **의도 또는 참조 문맥 손실**을 구분할 필요가 있습니다. 별칭은 첫 유형의 일부에 효과가 있습니다. “두 대를 빌리고 싶어요”에는 기종을 복원할 단서가 없고, “잘 수 있나요”에서는 의도나 수량을 추정할 수 없습니다. 이 사례는 재확인 대상으로 남깁니다. 이번에 오인식 분석에 사용한 h01~h06은 평가 결과를 보존하되 새 개선안의 독립 최종 평가에는 재사용하지 않습니다. [새 녹음 분할과 발화 목록](#이력-녹음-계획)

<a id="이력-어휘-분석-용어-사전과-부품명-보정-제안"></a>

#### 용어 사전과 부품명 보정 제안

| 층 | 핵심 필드 또는 동작 | 적용 경계 |
| --- | --- | --- |
| 자료 사전 | `term_id`, 권장 한국어·영문, 출처와 페이지, `kind`, `scope`, `priority` | 기술 용어와 부품을 같은 목록으로 탐색하되 같은 재고로 세지 않음 |
| 공통 부품 사전 | `component_id`, 계열·모델·규격, `display_name_ko`, 라벨·검수 상태, 출처 | 확정된 부품에서만 STT, Vision, RAG, 무게 기록이 ID를 공유. YOLO의 포괄 라벨은 모델명·규격을 확정하지 않음 |
| 프롬프트 | 확정한 P0 부품·명령과 대화 화면에 필요한 P1 일부를 짧게 묶음 | 전체 사전, 평가 문장, 평가 정답, 특정 주차·수량은 삽입하지 않음. 기존 base 설정과 같은 D 녹음으로 효과 비교 |
| 보정 별칭 | `alias`, `term_id`, 유형(표기/관측 오류), 출처, 승인 상태 | 승인된 정확 일치·단어 경계 중심. 제품 전체 이름을 우선 확인. 애매하면 제안만 하거나 사용자에게 질문 |
| 결과와 승인 | `raw_text`, `normalized_text`, 바뀐 구간과 사유, 최종 사용자 입력 | 숫자·단위·주차·대여와 반납·부정·제외 범위는 부품 별칭 보정의 대상에서 제외. 사용자 확인 후 질문 제출 |

- 안전한 표기 예는 “브레드 보드” → “브레드보드”입니다. 관측 오류 “써보모터”와 “아주 이노”는 기존 개발 표본에서 확인된 후보입니다. “아주 이노”에서 모델명이 없으면 ‘아두이노’까지만 제안합니다.
- “써보면”, “나노”, “모터”처럼 맥락에 따라 의미가 달라지는 단어는 강제 치환하지 않습니다. 유사도 기준으로 문장 전체를 재작성하거나 누락한 값을 채우지 않습니다. “말고”, “만”, “이상”은 실제 동작의 범위를 바꾸므로 보정 전후에 그대로 표시합니다.
- 온습도센서·초음파센서·직류모터 등은 현 STT 어휘에 일부 있지만 이번 실습 준비물 우선순위는 PDF 근거와 확정된 검수 범위로 정합니다. 기존 프롬프트·별칭을 이 분석에서 제거하거나 확대하지 않았습니다.

<a id="이력-어휘-분석-재현-및-과제-증빙"></a>

#### 재현 및 과제 증빙

저장소 루트에서 PDF별 페이지 수와 추출 내용을 다시 확인할 수 있습니다. Jetson에서는 설치돼 있던 Poppler 도구를 사용했습니다.

```bash
vocab_review=$(mktemp -d /tmp/labmate-vocab.XXXXXX)
for pdf in documents/*.pdf; do
  pdfinfo "$pdf" | sed -n '/^Pages:/p'
  pdftotext -layout "$pdf" "$vocab_review/$(basename "${pdf%.pdf}").txt"
done
sha256sum documents/*.pdf
printf '%s\n' "$vocab_review"
```

페이지 근거는 [학습 어휘 사전](../../LabMate-speech-korean-stt/speech/lab_vocabulary.tsv), 기존 전사 실험 및 판정은 [평가 기록](#이력-stt-평가), 추가 데이터 분할과 재현 계획은 [녹음 계획](#이력-녹음-계획)에 있습니다. 기존 평가 결과를 수정하지 않았습니다. 기존 음성 원본은 로컬에 보관합니다.

| 평가 항목 | 보고서에 옮길 내용 | 남은 확인 |
| --- | --- | --- |
| E5 최종 보고서 | 전체 자료 조사 범위, PDF별 출처, 검수 지원 분류 근거, 12개 전사의 이용 범위·오류·수치, 보정의 한계, 다음 비교 설계 | 팀이 최종 사용 품목 확정, Vision 성능과 독립 STT 결과 추가 |
| E6 GitHub·README 재현성 | 버전 관리된 어휘 TSV와 출처, 추출 명령, 녹음·평가 명령, 모델 설정, 개발과 최종 검증 분할 | 저장소 게시 및 과제 검토자 접근 확인, 필요 시 비식별 평가 집계 제공 |
| B1 AI 도구 활용 | 아래 활용 기록을 보고서 절과 발표 슬라이드에 반영. 제안·검증·수정·팀 검토 상태를 함께 표시 | 팀이 PDF 인용과 표준명, 추가 발화 및 실제 녹음 조건을 최종 검토 |

<a id="이력-어휘-분석-ai-활용-기록"></a>

##### AI 활용 기록

기록 날짜는 2026-12-07입니다.

- **도구와 요청**은 Codex를 이용해 “11~15주차 PDF 전체에서 실제 실습 용어와 명령 범위를 정의하고 기존 12개 녹음의 오류를 분석해 추가 개발·독립 검증 계획을 설계”하는 작업입니다.
- **생성한 내용**은 어휘 분류 초안·표준명/영문 표기·가능한 명령 예시·녹음 카드·부품 보정 구조입니다. 예시는 과제용으로 새로 작성했으며 실제 사용자의 발화 기록으로 제시하지 않습니다.
- **실제로 확인한 내용**은 다섯 PDF의 254페이지 추출과 페이지 근거, 두 worktree의 PDF 파일 일치, EESOB 48개 라벨과 관련 라벨 문자열, WAV 12개와 JSONL 길이, 기존 점수와 전사 결과입니다.
- **검토 후 반영한 수정**은 BLE 자료의 주차 이중 표기 명시, 330Ω과 220Ω의 수업별 근거 분리, EESOB 포괄 라벨과 실물 판정의 분리, h01~h06을 후속 개발의 회귀 확인으로만 활용하는 결정입니다.
- **사용자 범위 결정**에 따라 저항과 배선용 전선·점퍼선을 사전·검수·녹음 대상에서 제외했습니다. 해당 부품의 수업자료 출처는 분석 기록에 보존했습니다.
- **확인 범위**는 로컬 자료와 저장된 실험 결과입니다. 팀 검토, 새 녹음, 추가 추론·학습, 실제 YOLO 성능과 센서 동작은 이 문서에서 실측하지 않았습니다. 팀이 승인한 명칭·범위와 수정 근거는 다음 문서 변경에 기록합니다.

<!-- END HISTORICAL SOURCE speech/vocabulary_analysis.md -->

<a id="이력-부품-카탈로그"></a>

### 공통 부품 식별자 제안 원문

원본 경로는 `speech/component_catalog_proposal.md`이며, 통합 직전 버전은 `37078c8`입니다.

<!-- BEGIN HISTORICAL SOURCE speech/component_catalog_proposal.md -->
<a id="이력-부품-카탈로그-공통-부품-식별자-제안"></a>

### 공통 부품 식별자 제안

이 문서는 회의 전 분류안입니다. `data/classes.csv`나 다른 팀원 파일을 복사하거나 수정하지 않았습니다. 실제 자동 검수 대상과 표시 이름은 회의에서 합의한 뒤 프로젝트 공통 카탈로그로 옮깁니다.

<a id="이력-부품-카탈로그-수업자료와-eesob-클래스-대조"></a>

#### 수업자료와 EESOB 클래스 대조

비교 근거는 11~15주차 PDF와 `models/README.md`의 EESOB `eesob.pt` 클래스 목록입니다. 수업자료에서 확인한 부품은 11주차 Arduino Uno 호환 보드, LED, 330Ω·10kΩ 저항, 택트 스위치, 브레드보드, 점퍼선, CdS 조도센서, SG90 서보모터입니다. 13~14주차 제어 실습은 LED·서보·조도센서를 사용합니다. 15주차에는 Arduino Nano 33 BLE 또는 Rev2, 데이터 USB 케이블, 자석 또는 스피커, 보드 내장 IMU가 나옵니다.

자료 위치: `documents/11주차_Serial통신_Lab1.pdf` PDF pp.5, 39–41, `documents/13주차_FunctionCalling_I.pdf` pp.42–45, `documents/14주차_FunctionCalling_II_Fine_Tuning.pdf` p.25, `documents/15주차_BLE통신_Lab4.pdf` pp.6, 17. EESOB 라벨 48개는 `models/README.md`에 기록된 클래스 목록을 기준으로 대조했습니다. 아래 표의 후보 판정은 이 문서 내용과 클래스 이름만을 비교한 것이며 이미지별 추론 성능 측정은 아닙니다.

| 수업 부품 | EESOB 클래스 | 회의 전 제안 |
| --- | --- | --- |
| Arduino Uno R3 호환 보드 | `arduino_uno` | 자동 검수 후보. 보드 세부 개정·CH340 여부는 육안 모델만으로 판단하지 않음 |
| Arduino Nano 33 BLE 또는 Rev2 | `arduino_nano` | 수동 확인. EESOB 클래스는 일반 Nano이며 BLE 보드와 Rev1·Rev2를 구별하지 못함 |
| 브레드보드 | `breadboard` | 자동 검수 후보. 개수와 점퍼 연결 상태는 별도 확인 |
| 택트 스위치 | `button`, `switch` | 자동 검수 후보. 둘 중 어떤 라벨이 적용되는지 실제 영상으로 점검 |
| CdS 조도센서 | `ldr` | 자동 검수 후보. CdS 종류와 동작 여부는 시각 검출로 확인 불가 |
| SG90 서보모터 | `servo` | 자동 검수 후보. SG90 규격과 동작 여부는 별도 확인 |
| 일반 LED | 없음. `led_matrix`는 별도 제품 | 수동 확인 |
| 저항 | 없음 | 이번 지원 범위 제외 |
| 배선용 전선·점퍼선 | 없음 | 이번 지원 범위 제외 |
| USB 데이터 케이블 | 없음 | 수동 확인. 충전 전용 여부는 시각 검출로 판단하지 않음 |
| 자석 | 없음 | 수동 확인 |
| 스피커 대체품 | `speaker` | 자동 검수 후보. 자석 대신 허용되는 제품인지 사용자가 확인 |
| Nano 33 BLE 내장 9축 IMU | 별도 IMU 클래스 없음 | 부품 표면 검수 대상이 아님. BLE 센서 데이터·펌웨어 응답으로 검증 |
| Jetson Orin Nano | 없음 | 실습 장비에 포함되더라도 EESOB 카메라 검수에서는 미지원 |

자동 검수 후보는 EESOB에 비슷한 클래스가 있다는 뜻입니다. 실제 EESOB 가중치로 조명·가림·거리·수량별 인식 정확도를 이 표만으로 보장하지 않습니다. `arduino_nano`로 Nano 33 BLE를 자동 확정하거나 `led_matrix`를 단일 LED로 취급하지 않습니다.

<a id="이력-부품-카탈로그-세-범주-요약"></a>

##### 세 범주 요약

- **자동 검수 후보:** Arduino Uno 호환 보드, 브레드보드, 택트 스위치, CdS 조도센서, 서보모터, 스피커. 클래스가 있다는 뜻일 뿐 실제 검출률·개수 판정은 별도 확인해야 합니다.
- **수동 확인 대상:** Nano 33 BLE/Rev2의 정확한 보드 종류, LED, USB 케이블의 데이터 기능, 자석·스피커 중 과제에서 허용한 준비물, 부품 수량·규격·작동 여부.
- **EESOB 시각 검출 미지원:** Jetson Orin Nano, 보드 내장 IMU, 단일 LED, USB 데이터 케이블, 자석. IMU는 외관 대신 BLE 센서 데이터나 펌웨어 응답으로 확인합니다.

저항과 배선용 전선·점퍼선은 수업자료 조사 기록에만 남기고 자동·수동 검수 목록과 신규 녹음에서 제외합니다. USB 데이터 케이블은 별도 품목으로 다룹니다.

<a id="이력-부품-카탈로그-eesob에-있는-48개-클래스"></a>

#### EESOB에 있는 48개 클래스

클래스 이름은 가중치의 `models/README.md` 기록을 기준으로 그대로 적었습니다. 이는 모델이 예측할 수 있는 라벨 목록이며 팀에서 자동 검수하기로 결정한 목록이 아닙니다.

```text
7_seg, arduino_mega, arduino_mini, arduino_nano, arduino_uno,
battery_9v, bluetooth, breadboard, button, buzzer, capacitor, dc_motor,
dht, display, esp32, esp_wifi, fan, flame_sensor, gaz, h_bridge,
ir_receiver, ir_sensor, joystick, keypad, lcd, lcd_oled, ldr, led_matrix,
lilypad, lipo, pile, pir, potentiometer, power_module, prototype_pcb,
relai, rfid, rtc, servo, soil_moisture, solar_panel, sound, speaker,
stepper_driver, stepper_motor, support_pile, switch, ultrasonic
```

<a id="이력-부품-카탈로그-공통-데이터-구조-제안"></a>

#### 공통 데이터 구조 제안

프로젝트에서 이름과 모델 클래스의 차이를 흡수하는 `component_id`를 하나 정하고, STT 별칭·YOLO 클래스·LLM 도구·로드셀 기록 모두 이 ID를 참조합니다. 사람이 보는 이름과 학습된 클래스 라벨은 ID를 대체하지 않습니다.

| 필드 | 용도 | 예시 |
| --- | --- | --- |
| `component_id` | 언어·모델 독립의 안정된 키 | `servo_motor` |
| `display_name_ko` | UI·문서의 합의 이름 | `서보모터` |
| `aliases` | STT·LLM 사용자 표현 | `서보`, `써보모터` |
| `eesob_classes` | YOLO 모델의 정확한 문자열 라벨 | `servo` |
| `inspection_status` | 회의에서 정하는 범위 | `candidate`, `manual`, `unsupported`, `pending` |
| `properties` | 부품 형식·보드 개정 등 식별 속성 | `{"variant": "SG90"}` |
| `weight_profile` | 로드셀 보정용 품목·개수별 기준 무게 참조 | null 또는 별도 프로필 ID |
| `source` | PDF·가중치·팀 결정 근거 | `11주차 PDF`, `EESOB` |

<a id="이력-부품-카탈로그-제안-id-예시"></a>

##### 제안 ID 예시

| `component_id` | 표시 이름 | EESOB 매핑 |
| --- | --- | --- |
| `arduino_uno` | Arduino Uno 보드 | `arduino_uno` |
| `arduino_nano_33_ble` | Arduino Nano 33 BLE | `arduino_nano` 후보, 수동으로 보드 식별 |
| `breadboard` | 브레드보드 | `breadboard` |
| `tact_switch` | 택트 스위치 | `button` 또는 `switch` 후보 |
| `cds_photoresistor` | CdS 조도센서 | `ldr` |
| `servo_motor` | 서보모터 | `servo` |
| `led` | LED | 없음 |
| `usb_data_cable` | USB 데이터 케이블 | 없음 |
| `magnet` | 자석 | 없음 |
| `speaker` | 스피커 | `speaker` |
| `imu_9dof` | 9축 IMU | 독립 카메라 클래스 없음. 센서 원자료를 별도 검증 |

예를 들어 LLM 대여 요청은 `component_id`, `quantity`, `intent`로 구성하고 `intent`에는 `borrow`나 `return`을 둡니다. 주차와 기간은 `week`, `due_date` 같은 별도 필드로 보존합니다. STT 정규화는 합의한 부품 별칭만 `component_id`에 연결하며 숫자·수량·행위·부정 표현은 수정하지 않습니다. YOLO의 클래스 인덱스는 가중치마다 달라질 수 있으므로 실제 체크포인트 이름을 확인한 뒤 문자열 라벨에서 `component_id`로 연결합니다. 로드셀은 측정값과 보정 프로필 ID를 함께 기록하며 품목 ID와 혼합하지 않습니다.

최종 대상·별칭·YOLO 지원 여부·수동 확인 절차·무게 프로필은 팀 회의에서 확정합니다. 확정 전 카탈로그를 제품 코드나 운영 로직으로 적용하지 않습니다.

<!-- END HISTORICAL SOURCE speech/component_catalog_proposal.md -->

<a id="이력-녹음-계획"></a>

### 녹음 계획과 재현 절차 원문

원본 경로는 `speech/recording_plan.md`이며, 통합 직전 버전은 `37078c8`입니다.

<!-- BEGIN HISTORICAL SOURCE speech/recording_plan.md -->
<a id="이력-녹음-계획-labmate-실습실-음성-녹음-계획"></a>

### LabMate 실습실 음성 녹음 계획

실습실에서 말할 법한 짧은 요청으로 준비물 조회, 대여, 반납, 검수, 재검수를 확인합니다. 우선 STT 어휘는 아두이노, 브레드보드, 서보모터, 조도센서입니다. 세부 모델명·규격을 읽거나 식별하는 문항, 조건부 제어, 부분 반납은 이번 평가에서 제외합니다. 저항과 배선용 전선·점퍼선도 제외합니다.

STT는 사용자가 말한 품목과 요청을 전달합니다. Vision의 자동 검수 우선 후보는 기존 Arduino UNO, 브레드보드, 서보모터이며 실제 검출 성능을 보고 확정합니다. STT에서 “아두이노”를 알아들었다고 특정 보드나 Vision 클래스를 확정하지 않습니다. 조도센서를 말할 수 있다는 것 역시 자동 검수 지원을 뜻하지 않습니다. 보드 종류와 규격을 묻는 질문은 RAG가 해당 주차 PDF의 근거로 답합니다. [검수 후보와 수동 확인 범위](#이력-부품-카탈로그)

<a id="이력-녹음-계획-녹음-분할"></a>

#### 녹음 분할

| 분할 | 수량 | 위치 | 사용 |
| --- | ---: | --- | --- |
| 기존 녹음 | 12개 완료 | `tmp/stt/01.wav`~`06.wav`, `tmp/stt/holdout/h01.wav`~`h06.wav` | 재녹음 없이 이전 실패 분석과 회귀 확인에 사용. 기존 점수는 당시 기준 그대로 보관 |
| 개발 D | 15개 | `tmp/stt/lab-dev/d01.wav`~`d15.wav` | 부품명 단독 4개, 자연어 요청 11개. 사전·프롬프트·표기 보정 비교 |
| 추가 개발 A | 12개 | `tmp/stt/lab-dev-a/a01.wav`~`a12.wav` | 개선된 PTT로 녹음한 문장형 명령. S1·S2·S3 비교 |
| 최종 독립 F | 24개 | `tmp/stt/lab-final/a/`, `tmp/stt/lab-final/c/`에 각각 12개 | A와 신규 C가 같은 F 문장 12개씩 녹음. 설정 고정 후 평가 |

기존 녹음의 기준 문장과 신규 기준 문장에 정확히 겹치는 발화가 없는지 확인했습니다. 앞서 시작한 상세 녹음 4개는 `tmp/stt/vocab-dev/`에 원래 기준표와 함께 보관합니다. 세부 규격 발화와 길이 0.5초인 단독 녹음 등은 아래 새 문항에 연결하지 않습니다. 새 경로를 사용하므로 번호가 같아도 이전 WAV를 건너뛰거나 덮어쓰지 않습니다.

<a id="이력-녹음-계획-개발용-d-기준-문장"></a>

#### 개발용 D 기준 문장

[개발용 기준 TSV](../../LabMate-speech-korean-stt/speech/vocab-dev.tsv)가 녹음 스크립트와 채점 도구의 입력입니다. 주차는 표에 적힌 대로 **십일주차, 십이주차, 십삼주차, 십사주차, 십오주차**라고 읽습니다.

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

<a id="이력-녹음-계획-최종-독립-f-녹음"></a>

#### 최종 독립 F 녹음

Jetson 로컬의 `tmp/stt/lab-final/references.tsv`에 기준 문장 12개와 채점 항목을 준비했습니다. `f01.wav`~`f05.wav`는 11~15주차 준비물 조회, `f06.wav`~`f07.wav`는 대여, `f08.wav`~`f09.wav`는 반납, `f10.wav`~`f12.wav`는 검수·재검수입니다. 수량 1~5도 포함합니다. F 기준표는 Git에서 제외하며 다른 checkout에서 쓰려면 별도로 옮깁니다.

기존 12개, D 15개, A의 추가 개발 12개로 설정을 고정한 뒤 A와 C의 F를 별도 세션에서 평가합니다. F 문장이나 결과로 설정을 수정하면 그 설정에는 별도의 최종 녹음이 필요합니다.

<a id="이력-녹음-계획-순서대로-녹음"></a>

#### 순서대로 녹음

STT worktree의 Jetson 터미널에서 원하는 분할을 실행합니다. 문장이 표시되면 Enter를 누르고 **“녹음 준비 완료. 지금 말씀하세요.”**가 뜬 뒤 읽습니다. 말이 끝난 뒤 Enter를 누르면 최대 0.25초를 더 기다린 뒤 원본 WAV를 저장합니다. 녹음 제한은 10초입니다. 중단 후 같은 명령을 실행하면 이미 저장된 WAV는 건너뜁니다. 카드 번호가 바뀌었으면 `arecord -l`로 확인합니다.

```bash
bash speech/record_batch.sh dev plughw:2,0
# 설정 고정 후 별도 세션에서 실행
bash speech/record_batch.sh final-a plughw:2,0
bash speech/record_batch.sh final-c plughw:2,0
```

기준 문장과 실제 발화가 다르거나 음성이 잘렸으면 전사 전에 청취로 확인합니다. 기준과 다른 실제 발화를 채점할 때는 실제로 말한 문장을 기준표에 반영합니다. WAV와 각 세션의 짧은 메모는 로컬에 보관합니다.

<a id="이력-녹음-계획-채점-기준"></a>

#### 채점 기준

- **핵심 정보 보존율**은 문항에 있는 일반 부품명·의도·주차·수량에서 맞힌 항목 수를 전체 항목 수로 나눕니다. 단독 발화는 부품명만 채점합니다. 대여와 반납, 검수와 재검수를 구분하고 말하지 않은 주차나 수량을 덧붙인 사례는 오류로 기록합니다.
- **부품명 보존**은 사용자 표현의 품목 계열을 기준으로 합니다. “아두이노”는 계열로 인정하며 세부 모델명은 채점에 요구하지 않습니다. 음성에 근거 없이 더 구체적인 모델로 바꾼 보정은 별도로 오보정으로 기록합니다.
- **주차·수량**은 `십일주차`·`십일 주차`·`11주차`, `두 개`·`두개`·`2개`처럼 의미가 같으면 인정합니다. `11주`를 `11주차`로 추정하거나, 빠진 부품·수량을 채우거나, 다른 숫자·대상을 정답으로 바꾸지 않습니다. 향후 숫자 보정은 명시된 값의 표기에만 적용합니다.
- **CER**은 기존처럼 NFC 정규화 뒤 공백·문장부호를 제외한 편집 거리로 계산합니다. `두 개`와 `2개`는 의미상 일치해도 CER에 문자 차이가 남습니다. 원문·보정문 CER을 각각 기록하고, 의도·부품명 보존율 및 전사 시간도 함께 냅니다.

[기존 평가 도구](../../LabMate-speech-korean-stt/speech/evaluate.py)의 6~12개 범위에 맞춰 D는 기준 TSV와 JSONL을 앞 7개와 뒤 8개로 나눠 채점합니다. A의 추가 개발 및 F의 각 발화자 세트는 12개씩 채점합니다. 집계는 항목별 성공 수·분모와 CER 편집 거리·기준 문자 수를 각각 합산합니다. 파일별 전사 시간에서 전체 중앙값을 계산합니다. 기존 결과와 신규 개발·독립 평가 점수는 분리해 기록합니다. [기존 평가 결과](#이력-stt-평가)

<a id="이력-녹음-계획-f-원본-wav-전사와-채점"></a>

#### F 원본 WAV 전사와 채점

독립 F 기준 문장 12개는 기존 Jetson 로컬 `tmp/stt/lab-final/references.tsv`를 사용합니다. A와 신규 발화자 C가 같은 문장을 발화자별 다른 경로에 한 번씩 녹음합니다. A는 개발에 참여한 발화자의 새 문장, C는 신규 발화자의 새 문장을 평가합니다. 기준을 전사 전에 청취로 확인하고, 마이크·거리·주변 소음·재녹음 여부를 메모합니다.

```bash
cd /home/hansungai/LabMate-speech-korean-stt
bash speech/record_batch.sh final-a plughw:2,0  # A 세션
bash speech/record_batch.sh final-c plughw:2,0  # C 세션
```

저장 경로는 `tmp/stt/lab-final/a/f01.wav`~`f12.wav`와 `tmp/stt/lab-final/c/f01.wav`~`f12.wav`입니다. 기존의 루트 경로 `tmp/stt/lab-final/fNN.wav`는 이전 실행에서 사용한 경로입니다. 새 평가에는 A·C 하위 폴더의 24개만 입력합니다.

A·C의 24개 녹음을 저장한 뒤 아래 명령을 한 번 실행합니다. 각 발화자의 동일 WAV로 기본 `base`(S1)와 최종 설정인 5개 품목 프롬프트·원문 출력(S2)을 비교합니다. 두 조건 모두 한국어 CPU FP32로 전사합니다. [최종 설정 선정 근거](#이력-stt-평가-발화자-a-추가-개발-12문장-채점과-최종-설정)

```bash
bash speech/compare_profiles.sh final S2
```

출력된 `profiles.XXXXXX` 경로에서 `a/`와 `c/`의 판정표를 각각 채운 뒤, 같은 `score` 명령으로 집계합니다. 결과에 발화자별 12개와 `combined-S*.json` 전체 24개가 포함됩니다. 통합 지표는 각 발화자의 성공 수와 분모, CER 편집 거리와 기준 글자 수를 합쳐 계산하고, 처리 지연 중앙값은 24개의 파일별 지연에서 구합니다.

<a id="이력-녹음-계획-발화자-a-추가-개발-검증"></a>

#### 발화자 A 추가 개발 검증

[문장형 명령 12개 및 기준](../../LabMate-speech-korean-stt/speech/vocab-dev-a.tsv)은 `a01.wav`~`a12.wav`에 대응합니다. 준비물 조회 5개, 대여 2개, 반납 2개, 검수·재검수 3개입니다. 개선된 PTT에서 준비 완료 안내를 기다린 뒤 녹음하며, 시작과 끝을 전사 전에 청취로 확인합니다. 소음·잘림으로 다시 녹음하면 첫 녹음은 별도 경로에 보관하고 재녹음 사유를 남깁니다. 소음과 장치 초기화 지연이 기존 실패를 설명하는지는 별도의 검증이 필요합니다.

```bash
cd /home/hansungai/LabMate-speech-korean-stt
bash speech/record_batch.sh dev-a plughw:2,0
bash speech/compare_profiles.sh dev-a
```

| 설정 | Whisper 입력과 최종 출력 |
| --- | --- |
| S1 | `base`, 프롬프트 없이 원문 출력 |
| S2 | `base`, 현재 5개 품목 프롬프트와 원문 출력 |
| S3 | S2와 동일 전사에 현재 부품명 매핑 및 주차·수량 표기 정규화 적용 |

모든 비교는 한국어 CPU FP32, 파일별 시드 0, 동일 순서와 WAV를 사용합니다. S3는 S2 원문을 재사용해 정규화 효과를 분리하고 매핑 시간을 따로 잽니다. 전사 시간과 후처리까지의 합계를 함께 기록합니다. 생성된 폴더에는 원본 WAV·기준표·가중치 해시, 비교 JSONL, 판정 TSV가 들어갑니다.

개발과 F 모두 `*-review.tsv`에서 `intent_ok`, `parts_ok`, `details_ok`를 채웁니다. 기준 항목의 순서대로 보존은 `1`, 실패는 `0`으로 기록하고 여러 항목은 `1|0`처럼 입력합니다. 기준이 빈 열은 비워 둡니다. S3에서 올바른 정보가 망가진 경우 `correction_error`에 원문, 바뀐 부분과 근거를 적습니다. 원문 단계의 새로운 정보 삽입이나 누락은 파일별 평가 메모에 남깁니다.

```bash
bash speech/compare_profiles.sh score tmp/stt/lab-dev-a/profiles.XXXXXX
```

예시 경로를 앞 단계에서 출력된 평가 경로로 바꿉니다. 핵심 정보·부품명·주차·수량·의도 보존, CER, 전사·처리 지연과 오보정 사례를 비교합니다. 새 녹음에서 반복되고 근거가 확인된 오류에 한해 최소 수정을 적용하고, 같은 개발 WAV에서 영향과 오보정을 다시 확인한 뒤 설정을 잠급니다.

<!-- END HISTORICAL SOURCE speech/recording_plan.md -->

<a id="이력-ai-활용"></a>

### AI 활용 및 검증 원문

원본 경로는 `docs/ai_usage.md`이며, 통합 직전 버전은 `37078c8`입니다.

<!-- BEGIN HISTORICAL SOURCE docs/ai_usage.md -->
<a id="이력-ai-활용-ai-도구-활용-및-검증-기록"></a>

### AI 도구 활용 및 검증 기록

<a id="이력-ai-활용-기록-원칙"></a>

#### 기록 원칙

AI가 제안한 내용과 팀이 실제 실행·검증한 내용을 구분합니다. 결과·성능·학습·하드웨어 동작을 확인 없이 완료로 쓰지 않습니다. 과제 안내에 따라 보고서의 별도 절과 발표자료의 별도 슬라이드에 활용 방식·검증·수정을 함께 옮깁니다. 최종 제출물에 대한 검증 책임은 팀에 있습니다.

<a id="이력-ai-활용-이번-초기-구축"></a>

#### 이번 초기 구축

| 항목 | 기록 |
| --- | --- |
| 기간 | 2026-12-01~12-02 |
| 도구 | Codex / ChatGPT |
| 목적 | 공동 개발용 최소 구조·문서·Git 제외 규칙 준비 및 모델 출처 조사 |
| 프롬프트 요약 | 안내 자료와 요청을 바탕으로 LabMate 기반만 구성하고 역할·핀·함수·임계값을 확정하거나 학습하지 않기 |
| 사용 자료 | 기말 프로젝트 안내 PDF, 사용자 프로젝트 설명, 후보 모델의 공식 모델 카드·저장소·공개 파일 목록 |
| 제외 자료 | 사용자 후속 지시에 따라 팀 회의 제안서 제외 |
| 문서 검증 | 안내 PDF의 R1~R6·평가 배점·기여도 규칙 확인, 후보별 출처와 파일 목록 대조 |
| 파일 구성 검증 | 모델·데이터·가상환경·인증 정보의 예시 경로에 git check-ignore 적용, 폴더 README가 제외되지 않는 것 확인 |
| 검증 한계 | 공개 메타데이터 확인이며 가중치 다운로드·해시 계산·추론·Jetson 실행·성능 실험은 하지 않음 |
| 팀 검토 | 아직 수행하지 않음. 팀원 검토 후 수정 사항과 근거 추가 필요 |

이 초기 구성은 AI 도구 지원을 받은 저장소 준비 작업입니다. 개별 팀원 3인의 구현 기여나 실험 성과를 뜻하지 않습니다.

<a id="이력-ai-활용-stt-실습-어휘-분석"></a>

#### STT 실습 어휘 분석

2026-12-07 Codex로 11~15주차 PDF의 페이지 근거와 기존 12개 전사 결과를 대조하고, 우선 어휘와 추가 녹음 분할을 제안했습니다. 요청 요약, 자동 확인 내용, 자료 대조 후의 수정과 팀 검토 상태는 [STT 어휘 분석의 AI 활용 기록](#이력-어휘-분석-ai-활용-기록)에 있습니다.

<a id="이력-ai-활용-stt-성능-개선"></a>

#### STT 성능 개선

| 항목 | 2026-12-08 기록 |
| --- | --- |
| 팀 입력 | 팀원이 개발용 D 15개를 녹음했고 기존 12개 녹음과 이전 판정을 제공함 |
| Codex에 준 요청 | 기존 12개와 D 15개로 Whisper base를 다시 전사·채점하고, 반복 부품명 오류와 동일한 주차·수량 표기만 보정. 정상 표현의 회귀를 확인하고 최종 설정과 실측 근거를 기록 |
| AI가 수행한 작업 | Jetson에서 조건별 Whisper 추론 실행, 기준과 출력의 문항별 대조, 보정 규칙과 테스트 작성, 실패 및 재현 절차 기록 |
| 실측·검증 | WAV PCM과 포화 샘플 확인, 가중치 SHA-256 확인, 기준 TSV와 실제 JSONL 대조, 의미 보존율·CER·전사 시간·최대 RSS 계산, 정상 문장 회귀 테스트 |
| 실제 수정 | 첫 배치에서 확인한 빈 응답을 실패로 보존. 네 품목 프롬프트가 놓친 우노를 용어에 더한 후보를 추가 실측. 명시한 숫자만 표기 변환하고 정상 단어와 모호한 표현을 보존하도록 보정 범위 제한 |
| 팀 검토 상태 | D 녹음은 팀원이 완료. 실험 결과의 별도 팀원 청취·판정은 추후 검토 항목 |

측정값과 판정 변경은 [STT 개선 평가](#이력-stt-평가-기존-12개와-개발-d-15개-개선-평가)의 근거와 함께 보고서·발표자료에 옮깁니다.

<a id="이력-ai-활용-향후-기록-양식"></a>

#### 향후 기록 양식

| 날짜 | 단계·파일 | 도구 | 프롬프트·제안 내용 | 사람이 실제 검증한 방법·결과 | 수정 내용 | 검토자 | 근거 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 미작성 | - | - | - | 미검증 | - | 미정 | - |

AI 생성 학습 데이터는 팀이 직접 검수·수정하고 그 과정을 기록합니다. 프롬프트·로그를 공유할 때 개인정보나 인증 정보는 제거합니다.

<!-- END HISTORICAL SOURCE docs/ai_usage.md -->
