# R2 반납 시연과 하드웨어

## 준비 상태

| 검수 대상 | 확인된 것 | 다음 검증 |
| --- | --- | --- |
| Uno·브레드보드 | EESOB가 각각 1개를 실시간 인식. 가상 무게 정상과 부족·과중 차단 재현 | 각각과 함께 올렸을 때의 실측 기준 |
| 서보·초음파 센서 | EESOB에 `servo`, `ultrasonic` 클래스가 있음. 저장 사진의 서보 5개 모두 맞힘 | 실제 개별 반납과 실측 기준 |
| Jetson 본체·원박스·USB·HDMI | 신규 학습 클래스와 재현 절차 준비 | 실물 사진·라벨, 학습, Jetson 검증 |
| 플라스틱 키트 상자 | 소형 부품의 촬영용 검수면 | 상자와 내용물의 검수 단계, 상자 자체를 반납 단위로 관리할지 결정 |
| HX711·LED·부저 | Python의 최신·안정 무게 비교와 DB 차단 검증 | 로드셀 장착·보정·수신기, 실물 액추에이터 연결 |

## 올려놓는 순서

1. 카메라는 검수면을 위에서 보게 고정합니다. 로드셀의 하중판이 주변에 닿지 않는 상태에서 영점을 맞추고 초기 안정값을 잡습니다.
2. 원박스를 빈 상태로 확인하고 단독으로 올립니다. 카메라의 품목과 안정된 무게 증가량을 같은 시점에 기록합니다.
3. **플라스틱 키트는 뚜껑을 열고 부품을 펼친 상태로 검수합니다.** 이후 원박스 위에 두는 경우 검수한 장면과 키트 전체의 추가 하중을 연결합니다. 닫혀 있는 상자의 안쪽 품목 수량은 확인 필요 상태로 처리합니다.
4. 케이스 장착 본체와 반환 대상 케이블을 차례로 올립니다. 단계마다 가려지기 전에 카메라 결과와 무게 변화량 `이번 안정값 - 이전 안정값`을 남깁니다. 누락이나 배치 변화가 있으면 해당 단계부터 다시 스캔합니다.
5. 단계 증거를 한 요청에 묶어 Qwen에 전달합니다. Python이 각 단계의 품목과 수량이 요청과 정확히 일치하는지, 실측 범위와 대여 기록을 충족하는지 확인한 뒤 승인합니다. 실물 LED 또는 부저는 앱의 최종 결과에 연결합니다. 마지막 총무게는 포장 후 전체의 이상 여부를 확인하는 데 씁니다.

적재 단계별 확인은 구현 계획입니다. 현재 앱은 **한 번의 현재 스캔과 요청 전체의 총무게**를 비교합니다. 카메라로 가려진 내용물을 확인하거나 품목별 무게 증가량을 기억하는 동작은 위 단계 설계에 포함됩니다.

실측 기준은 최종 장착 상태에서 기준 추로 보정한 뒤 품목마다 위치를 바꿔 반복 재측정해 정합니다. 원박스는 빈 상자, 본체는 사용 케이스를 포함한 상태, 케이블은 실제 반납 조건처럼 서로 겹치지 않는 단위로 정의합니다. 기준범위가 겹치면 카메라와 무게를 함께 사용합니다. 시연용 본체는 별도 장비를 쓰면 추론 중인 Jetson의 전원과 연결을 유지하기 쉽습니다.

## 지금 재현하는 반납 경로

튜닝 GGUF와 EESOB 엔진은 [평가 결과](../evaluation/README.md)의 해시를 확인합니다. 저장소 루트에서 다음 실행은 녹화된 실물 검출 결과와 **가상 무게**를 담은 격리 DB를 사용합니다. Qwen이 항상 승인을 제안해도 Python이 실패 케이스를 막는지 확인합니다.

```bash
umask 077
PYTHON=.venv/bin/python
TEST_ROOT=evaluation/labmate_jetson/r2_camera_llm_return_test
mkdir -p "$TEST_ROOT"
RUN=$(mktemp -d "$TEST_ROOT/guard-check.XXXXXX")
"$PYTHON" evaluation/labmate_jetson/runner/r2_weight_return.py "$RUN" --force-success
```

실제 Qwen을 쓰는 재생 시험은 먼저 서버를 시작하고 `--force-success` 없이 새 디렉터리에서 실행합니다. C270으로 카메라 전용 시험을 할 때는 러너의 `prepare`로 DB를 만들고, `check_materials.py --camera 0 --model eesob.engine --port 5012 --r2-camera-test-dir "$RUN/normal"`을 실행합니다. 별도 터미널에서 같은 러너의 `question "$RUN" normal`로 스캔을 연 다음 `return "$RUN" normal`로 검증합니다.

```bash
RUN=$(mktemp -d "$TEST_ROOT/camera-check.XXXXXX")
"$PYTHON" evaluation/labmate_jetson/runner/r2_camera_return.py prepare "$RUN"
```

실측 모드 `check_materials.py --r2-weight`는 해당 체크아웃의 `data/return_weights.json`과 `data/return_weight_samples.json`을 읽습니다. 기준표는 `weight_db`에 `unit_weight_g`·`tolerance_g`를, `sampling`에 `max_age_s`·`settle_timeout_s`·`stable_samples`·`max_span_g`를 요구합니다. 센서 수신기는 Jetson의 `boot_id`와 각 샘플의 `sampled_monotonic`, `measured_g`를 오래된 순서대로 `samples`에 담아 파일을 원자적으로 교체합니다. 실측 기준과 새 샘플이 없으면 반납을 차단합니다. [Python 판정 코드](../agent/return_weight.py)

## 과제 증빙

- R2는 별도 카메라 전문가 모델의 결과를 Jetson의 Qwen 함수 호출 입력에 써야 합니다. R3는 C270으로 입증할 수 있습니다. R4는 실물 LED·부저·서보 등의 자동 동작을 시연해야 합니다.
- E1 우수 구간은 센서 → 전문가 모델 → LLM → 실물 액추에이터 자동 루프와 ONNX·TensorRT 최적화 증빙을 봅니다. 정밀도별 추론 지연과 함께, 실측 검수의 시작부터 LED·부저 응답까지 걸린 시간과 Jetson 메모리를 기록합니다. 모델 추가는 인식 범위와 신뢰도에 따라 결정합니다.
- 리허설에서는 정상, 물품 누락, 카메라는 정상인 무게 불일치, 비슷한 무게의 다른 물품, 센서 미응답을 같은 대여 DB 초기 조건에서 확인합니다. 각 단계 시각, Qwen 제안, Python 승인 여부, DB 이력, 실제 출력 응답을 하나의 실행 ID에 남깁니다. `tegrastats --interval 200`으로 메모리·온도를 함께 기록합니다.
