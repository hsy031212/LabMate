# Jetson 영상 검증

## 기존 측정

CircuitCoach YOLO26n의 같은 ONNX에 FP32·FP16·INT8 엔진을 만들었습니다. INT8은 500장으로 TensorRT PTQ를 적용했고, 별도 60장으로 사진별 품목 수량을 검증했습니다. GPU Compute Time은 batch 1, 640×640, 단일 스트림, 같은 고정 입력의 3회 측정 중앙값입니다.

| CircuitCoach | 지연 중앙값 | p95 대표값 | 엔진 | 장면 수량 완전 일치 |
| --- | ---: | ---: | ---: | ---: |
| FP32 | 12.92 ms | 15.64 ms | 12,860,220 B | 12/60 |
| FP16 | 7.44 ms | 11.56 ms | 8,627,276 B | 12/60 |
| INT8 PTQ | 6.01 ms | 10.58 ms | 4,670,172 B | 11/60 |

R2에 쓰는 EESOB FP16은 같은 60장에서 25/60, Uno 1개와 브레드보드 1개가 함께 놓인 5장에서 5/5를 맞혔습니다. LED는 25개 모두 검출하지 못했습니다. 이 점수로 현재 EESOB의 단독 동작과 보강 대상 클래스를 판단합니다. TensorRT 속도 표의 모델은 CircuitCoach이며, R2 전체 응답 시간은 [평가 결과](../../evaluation/README.md)에 있습니다.

## 촬영과 라벨

1. 비운 플라스틱 키트 박스는 시연에서도 같은 검수 트레이로 사용할 때 학습 배경으로 적합합니다. 단독 1개로 형태를 보여준 뒤 같은 부품 2~3개, 여러 종류 혼합, 빈 트레이, 헷갈리는 유사품을 찍습니다. 방향·위치·광택·그림자·촬영 거리와 실제 다른 개체를 가능한 범위에서 섞습니다.
2. 기존 캘리브레이션 500장은 실제 보이는 부품을 확인하고 박스 라벨을 추가하면 소형 부품 모델의 학습 후보로 쓸 수 있습니다. 기존 검증 60장은 이전 결과 비교에 쓰고, 모델 선택이 끝나면 다른 날이나 별도 배치 묶음에서 찍은 이미지로 최종 평가합니다.
3. 신규 반납 클래스는 아래 ID를 씁니다. 원박스와 본체는 실제 시연 구도에서 여러 면을 보이게 찍습니다. USB와 HDMI는 전체 길이가 프레임에 들어오고 두 단자 형상으로 구별되는 배치를 우선합니다. 포장이 실제 반납 상태라면 포장 유무에 따라 따로 수집합니다. 소형 부품 학습을 할 때는 라이브 검수에 사용할 트레이 영역과 같은 범위에서 라벨링합니다.

| ID | 이름 | 범위 |
| ---: | --- | --- |
| 0 | `jetson_unit` | 케이스 장착 Jetson 본체 |
| 1 | `jetson_box` | Jetson 원박스 |
| 2 | `usb_cable` | 지급 USB 케이블 1본 |
| 3 | `hdmi_cable` | 반납 대상 HDMI 영상 연결 케이블 1본. 변환 케이블을 지급한다면 그 구성으로 일관되게 기록 |

촬영 묶음은 같은 날 연속해 배치한 장면의 단위입니다. 조명·위치·물품을 다시 배치한 묶음을 학습 `train`, 설정 선택 `val`, INT8 보정 `calibration`, 최종 평가 `test`에 나눕니다. 첫 수집 규모는 클래스당 학습 30개 이상의 서로 다른 배치를 목표로 하고, 혼합과 유사품도 별도로 확보합니다. 이 수치는 첫 반복 학습의 시작점입니다.

```bash
DATASET="$PWD/training/runs/return-components/dataset"
.venv/bin/python training/return_components.py capture "$DATASET" \
  --split train --group session01_hdmi --items hdmi_cable --limit 12
```

루트에서 실행하고 VS Code의 포트 탭으로 5012를 전달합니다. 카메라 위치를 바꾼 뒤 구도를 확인하고 터미널에서 Enter를 누르면 한 장 저장됩니다. 새 촬영 묶음은 다른 `--group` 이름을 씁니다. 복수 장면은 `--items usb_cable hdmi_cable`처럼 입력합니다. 빈 장면도 저장할 수 있습니다.

촬영 도구는 계획한 품목을 메모합니다. 실제 화면을 확인해 YOLO 형식의 `class x_center y_center width height` 박스 하나를 물품 하나에 표시합니다. `images/train/session01_hdmi/사진.jpg`에는 `labels/train/session01_hdmi/사진.txt`를 대응시킵니다. 빈 장면은 빈 TXT, 라벨링이 끝나지 않은 장면은 TXT 없이 보관합니다. `calibration`은 이미지로 보정하므로 라벨을 요구하지 않습니다. [Ultralytics 학습 가이드](https://docs.ultralytics.com/guides/finetuning-guide/) · [Google 데이터 분할 안내](https://developers.google.com/machine-learning/crash-course/overfitting/dividing-datasets)

## 학습과 양자화

다음 명령은 촬영 원본과 검토한 라벨을 준비한 후 실행합니다. 작은 YOLO26n을 별도 전문가로 학습합니다. 예제는 확보한 CircuitCoach YOLO26n 체크포인트로 시작합니다. GPU 여건에 맞춰 분리된 학습 환경에서 훈련하고, 엔진은 발표에 쓰는 Jetson에서 생성합니다.

```bash
.venv/bin/python training/return_components.py train "$DATASET" \
  --weights models/circuitcoach-yolo26n.pt --epochs 60 --batch 2 --device 0
```

`train`은 `train`·`val`의 라벨과 묶음을 검사한 뒤 학습합니다. 별도 촬영한 INT8 보정·최종 평가 세트가 준비되면 `prepare`로 네 세트의 묶음 분리, 이미지 해시와 정규화 좌표를 검사하고 `test_manifest.json`을 생성합니다. 출력 경로는 학습 콘솔에서 확인합니다.

```bash
.venv/bin/python training/return_components.py prepare "$DATASET"
WEIGHTS="$(dirname "$DATASET")/train/return-components/weights/best.pt"
TIMING_IMAGE=$(find "$DATASET/images/train" -type f -name '*.jpg' -print -quit)
TEST_IMAGE=$(find "$DATASET/images/test" -type f -name '*.jpg' -print -quit)
.venv/bin/python benchmarks/yolo_tensorrt/benchmark.py \
  --weights "$WEIGHTS" --image "$TIMING_IMAGE" --check-image "$TEST_IMAGE" \
  --calibration-dir "$DATASET/images/calibration" --validation-manifest "$DATASET/test_manifest.json" \
  --workspace-mib 128 --builder-level 0 --conf 0.40 --iou 0.70
```

한 ONNX에서 3종 엔진을 생성하고, PTQ는 카메라 구도를 대표하는 별도 보정 묶음으로 수행합니다. 결과는 벤치마크의 `runs/` 아래 `summary.csv`, `validation/summary.csv`, `validation/*.jsonl`, `logs/`에 저장합니다. 수량 점수와 오검출을 먼저 보고 실제 엔진을 고릅니다. 앱에 넣을 때는 검증한 클래스 메타데이터를 엔진과 함께 사용하고 기존 EESOB 출력과 분리해 품목별 수량을 합칩니다. [NVIDIA TensorRT 양자화](https://docs.nvidia.com/deeplearning/tensorrt/10.x.x/inference-library/work-quantized-types.html)

파일럿에서 학습 이미지를 보정에 재사용하려면 `prepare --calibration-from-train`과 `--calibration-dir "$DATASET/images/train"`을 사용합니다. 고정 타이밍 입력은 `val`, 수량 평가는 별도 `test`에서 가져옵니다.

기존 500장·60장 재현은 Jetson의 원본 이미지와 기존 기준 실행 폴더가 있을 때 `capture_int8_images.py --verify`, `benchmark.py --captured-int8`로 실행합니다. 수업 USB·HDMI 등의 실제 사용 여부는 [시연 가이드](../../docs/e2-handoff-and-hardware-integration.md)의 반납 목록과 맞춥니다.

## 네 구성품 파일럿

2026-12-11 Jetson에서 네 구성품의 사진 9장으로 20에폭을 학습했습니다. 학습 중 검증은 혼합 1장, INT8 PTQ는 학습 사진 9장, 별도 비교는 물품이 있는 두 배치와 빈 트레이 5장으로 했습니다. 비교에는 입력 640×640, confidence 0.40, 외부 NMS IoU 0.70을 적용했습니다.

| 정밀도 | GPU 중앙값 | GPU p95 대표값 | 엔진 크기 | 물품 장면 완전 일치 | 빈 트레이 오검출 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FP32 | 11.41 ms | 14.92 ms | 12,743,964 B | 0/2 | 0/5 |
| FP16 | 6.80 ms | 10.84 ms | 8,539,244 B | 0/2 | 0/5 |
| INT8 | 5.73 ms | 9.72 ms | 4,638,172 B | 0/2 | 0/5 |

세 엔진의 검출이 모두 0개였고, 원본 `best.pt`도 같은 confidence에서 물품을 검출하지 못했습니다. 다음 학습에는 두 케이블을 함께 놓은 장면, 상자와 본체의 다른 면, 실제 검수 거리, 빈 장면과 비슷한 물품을 여러 촬영 묶음으로 보강합니다. 운영 모델은 여러 묶음에서 물품 수량과 반납 차단 기준을 통과한 결과로 선택합니다.
