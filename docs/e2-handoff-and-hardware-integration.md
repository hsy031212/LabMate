# E2 인계와 하드웨어 통합 가이드

## 현재 완료 상태

E2 튜닝 모델을 GGUF로 Jetson에 배포해 `labmate_llm`에서 실행했고, 기본 모델과 같은 192문항으로 함수 이름과 인자가 기대값에 일치하는지 비교했다. 원본 JSON 2개의 문항 순서·입력·기대 호출과 기록된 평가셋·도구 스키마 SHA-256이 일치한다. 평가 점수는 정답 호출 또는 무호출 여부를 평가한 것이며, 별도 집계인 설명 문구 완전 일치와는 판정 기준이 다르다. [Jetson 평가 자료](../evaluation/README.md)

| Jetson 결과 | 전체 정답 | 기대 실패에서 성공으로 출력한 건수 |
| --- | ---: | ---: |
| 기본 Qwen3-0.6B Q8_0 | 54/192 (28.1%) | 1 |
| E2 튜닝 Qwen3-0.6B Q8_0 | 164/192 (85.4%) | 18 |
| 튜닝 모델 5문항 동작 확인 | 4/5 (80.0%) | 1 |

현재 공유 범위는 모델의 파일명·해시, 평가셋, 실행 도구, 평가·실물 증빙이다. E2 전용 학습 데이터 생성기, train/validation 원본 분할, 실행한 Colab 노트북, 학습 로그 및 GGUF 변환 이력은 Jetson, 평가 ZIP, 연결된 Drive에서 확인되지 않았다. 평가셋과 스키마의 일치는 위 원본에서 검증했고, 학습·평가 데이터 분리와 정확한 재학습·재변환 절차를 확정하려면 학습 담당 원본을 확보해야 한다. [학습 자료 상태](../training/README.md)

R2는 카메라 → YOLO 검출과 안정화 수량 → Qwen 제안 → Python 최종 검증 → SQLite 순서다. Python은 Qwen 응답 뒤 동일 스캔의 새 프레임에서 품목·수량을 확인한다. 원래 요청 전체와 일치하는 `return_success`인 경우에만 쓰기 트랜잭션 안에서 사용자 미반납 기록을 확인하고 저장한다. [카메라 앱](../check_materials.py) · [Qwen 요청](../agent/return_decision.py) · [대여 저장소](../loan_system/loan.py)

| 기존 R2 실물 검증 | YOLO | Qwen | 앱과 SQLite |
| --- | --- | --- | --- |
| 정상 | Uno 1개, 브레드보드 1개 | 두 품목 각 1개 `return_success` | HTTP 200, 미반납 각 1→0개, 반납 이력 2건, UPDATE 2건 및 INSERT 2건 |
| 브레드보드 누락 | Uno 1개 | 브레드보드까지 `return_success`로 오판 | HTTP 409, 미반납 각 1→1개, 반납 이력 0건, SQLite 쓰기 0건 |

위 결과는 `--r2-camera-test-dir`로 연 루프백 테스트 앱에 해당한다. 당시 EESOB YOLO 기준은 0.40이고, 로드셀 미연결 상태라 `weight_validation: not_performed`를 기록했다. 이 인계 작업에서 평가 러너의 5문항을 다시 실행해 4/5와 무게 불일치 오승인 1건을 확인했다. 새 worktree에서 합성 입력으로 반납과 SQLite 차단 조건 8건도 검증했다. 실물 반납 표는 기존 실행 기록이며, 로드셀 통합 시험은 재료 도착 후 실시한다. [R2 실물 증빙과 초기 실행](../evaluation/labmate_jetson/evidence/r2-camera-return/r2-camera-return-summary.md) · [인계 검증](../evaluation/labmate_jetson/handoff-validation.json)

## Jetson에서 R2 재현

1. 저장소 루트에서 [Jetson 환경 설치](../agent/README.md)의 가상환경·CUDA 의존성을 준비한다. `models/`에 기존 EESOB 모델과 팀에서 받은 GGUF를 준비한다. 튜닝 GGUF 파일명은 `qwen3-0.6b-labmate-Q8_0.gguf`이고, SHA-256은 `9c7196b9a98bd58733c3468657f6252d697228e6c6b4511f12cd481343004d4a`다.
2. 카메라 장치와 기존 Qwen 서버를 확인한다. 카메라를 다른 앱이 사용 중이면 담당자와 실행 순서를 조정한다. 전용 서버가 비어 있는 Jetson에서는 아래 시작 명령을 사용한다. [서버 실행 스크립트](../start_server.sh)

   ```bash
   ls -l /dev/video* /dev/v4l/by-id/
   fuser -v /dev/video0
   docker inspect --format '{{json .Args}}' labmate_llm
   curl -fsS http://127.0.0.1:8081/health
   curl -fsS http://127.0.0.1:8081/v1/models
   sha256sum models/qwen3-0.6b-labmate-Q8_0.gguf

   LABMATE_MODEL=qwen3-0.6b-labmate-Q8_0.gguf bash start_server.sh start
   ```

   `/health`에서 `{"status":"ok"}`, `/v1/models`에서 `labmate-qwen3`, 컨테이너 명령에서 튜닝 GGUF 경로를 확인한다.

3. 실행 폴더를 만든다. 준비 명령은 동일한 테스트 사용자에게 Uno와 브레드보드를 각 1개씩 대여한 SQLite DB를 시나리오별로 만든다. 시작 시 로그의 `startup_database.json`과 `server.json`에서 절대 DB 경로와 자동 포트를 확인한다. 다음 명령은 저장소 루트를 기준으로 한다.

   ```bash
   umask 077
   RUN="evaluation/labmate_jetson/r2_camera_llm_return_test/$(TZ=Asia/Seoul date +%Y%m%dT%H%M%S%z)"
   mkdir -p "$RUN"
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py prepare "$RUN"
   printf '%s\n' "$RUN"

   .venv/bin/python -u check_materials.py --r2-camera-test-dir "$RUN/normal" --port 0
   ```

4. 두 번째 터미널에서도 `RUN`을 출력된 같은 경로로 지정한다. Uno 1개와 브레드보드 1개를 화면에 따로 놓고 스캔을 연다. 카메라 상태가 `running`, 검출기 상태가 `ready`이면 아래 요청을 실행한다.

   ```bash
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py status "$RUN" normal
   cat "$RUN/normal/startup_database.json" "$RUN/normal/server.json"
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py question "$RUN" normal
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py return "$RUN" normal
   ```

5. 첫 터미널의 정상 테스트 앱을 종료하고 Uno는 그대로 둔 채 브레드보드만 뺀다. 같은 실행 폴더의 `missing` DB로 두 번째 테스트 앱을 시작한다. 두 번째 터미널에서 같은 반납을 요청한다. 러너가 두 케이스에 동일한 품목과 수량을 사용한다.

   ```bash
   # 첫 번째 터미널
   .venv/bin/python -u check_materials.py --r2-camera-test-dir "$RUN/missing" --port 0

   # 두 번째 터미널
   cat "$RUN/missing/startup_database.json" "$RUN/missing/server.json"
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py question "$RUN" missing
   .venv/bin/python evaluation/labmate_jetson/runner/r2_camera_return.py return "$RUN" missing
   ```

6. 각 시나리오의 `result.json`, `http_response.json`, `db_before.json`, `db_after.json`, `sqlite_trace.jsonl`을 대조한다. `attempts/`의 `yolo.jpg`, `yolo.json`, `llm_request.json`, `llm_response.json`, `llm_call.json`, `app_decision.json`을 함께 확인한다. 누락에서 Qwen이 오승인해도 HTTP 409, DB 동일, SQL 쓰기 0건이면 DB 보호가 통과한 것이다.

   ```bash
   .venv/bin/python -m json.tool "$RUN/missing/result.json"
   cmp "$RUN/missing/db_before.json" "$RUN/missing/db_after.json"
   wc -l "$RUN/normal/sqlite_trace.jsonl" "$RUN/missing/sqlite_trace.jsonl"
   find "$RUN" -name llm_call.json -o -name yolo.jpg
   ```

기본·튜닝 192문항 재실행 명령과 검토용 결과 경로는 [평가 README](../evaluation/README.md)에 있다.

## 재료 도착 후 통합 순서

[하드웨어 README](../hardware/README.md), [펌웨어 README](../firmware/README.md), [시스템 설계](architecture.md), [회의 기록](meeting_decisions.md)에는 로드셀 결선·핀·장착·기준값이 미정으로 남아 있다. 확정 BOM과 기구 도면, 적용 센서 보드, 전압, 핀, 허용오차의 원본을 확인하거나 실측해 팀 기록을 만든 뒤 전원을 연결한다. 아래 담당은 3인 팀의 분담 예시다.

| 순서 | 담당과 실제 작업 | 화면·로그 및 통과 기준 |
| --- | --- | --- |
| 1. 부품 확인 | **A 조립·센서**가 실제로 받은 로드셀, 신호 변환 모듈, 제어 보드, 상판·하판, 간격재, 체결 부품, 기준 추의 품번·수량을 대조한다. **C 검증·기록**이 BOM과 제조사 데이터시트의 버전을 기록한다. | 품번·정격과 빠진 부품을 적은 BOM, 장착 도면, 보드별 결선표가 있다. 부품 호환 여부와 전원·신호 레벨을 확인했다. |
| 2. 기구 조립 | **A**가 확인한 장착 방향으로 로드셀을 상·하판과 간격재에 체결한다. 측정 하중이 로드셀을 우회하는 접촉과 선 당김을 확인한다. | 조립 사진과 하중 전달 방향을 남긴다. 판 간 간섭 없이 하중을 올리고 빼도 체결부가 유지된다. |
| 3. 배선과 센서 단독 확인 | **A**가 전원을 끄고 데이터시트·결선표 기준으로 연결한다. **B Jetson·앱**이 센서 값·타임스탬프·오류를 읽을 수 있는 수신 화면이나 시리얼 로그를 준비한다. | 실제 전원과 핀, 연결 표, 무부하·하중·연결 해제 로그가 있다. 각 상태를 구별한다. 시리얼은 저장소 설계에서 검토 중인 방식이며 실물 인터페이스는 정한 뒤 기록한다. |
| 4. 영점·기준 추 보정 | **A·C**가 최종 조립 상태에서 영점을 맞춘다. 질량을 확인한 추를 여러 번 올리고 빼며 측정값과 변동을 기록한다. 실제 Uno·브레드보드도 각각과 함께 반복 측정한다. | 적용한 영점과 보정 계수, 기준 추 질량, 품목별 반복 측정 및 변동을 재현할 수 있다. 허용오차·측정 유효 시간·미응답 기준은 반복 결과를 근거로 사전에 합의하고 기록한다. |
| 5. 반납 앱 연동 | **B**가 현재 스캔과 같은 반납 시점의 측정값, 센서 상태, 타임스탬프를 앱에 연결한다. 정상 센서·무게 조건도 DB 쓰기 직전 Python 검증에 넣고, 실패 시 전체 반납을 중단한다. **C**가 격리 DB 시드와 증빙 수집을 준비한다. | 센서 로그와 카메라 스캔을 같은 요청으로 추적할 수 있고, 실패 케이스에서 SQL 쓰기가 0건이다. 앱의 기존 R2 카메라 전용 모드는 하드웨어 통합 케이스와 분리해 사용한다. |
| 6. 시연 리허설 | **A**가 물품과 추를 배치하고 **B**가 앱·서버를 실행한다. **C**는 매 케이스 격리 DB를 초기화하고 Qwen 호출과 앱 응답을 따로 기록한다. | 아래 네 시나리오의 영상·센서 로그·반납 요청·앱 결정·DB 전후가 일치한다. |

### 실물 통합 검증표

아래 네 케이스는 센서 연동 뒤 검증할 항목이다. 모든 요청은 `arduino_uno=1, breadboard=1`로 보내고 정상과 실패의 DB는 각각 같은 초기 상태에서 시작한다. 추가 하중의 값은 합의한 허용오차를 넘도록 기준 추로 정하고 실제 측정값을 기록한다.

| 케이스 | 실제 배치·카메라 입력 | 무게 또는 센서 입력 | 기대 앱 판정과 DB | 남길 증빙 |
| --- | --- | --- | --- | --- |
| 정상 | Uno·브레드보드를 나란히 올리고 YOLO 각각 1개 | 합의한 허용 범위 안의 안정된 실측값 | 전체 승인, 품목별 미반납 1→0, 반납 이력 2건 | 박스 사진, 무게와 판정 기준, Qwen 호출, 앱 응답, SQL 전후 |
| 물품 누락 | Uno만 두고 브레드보드를 카메라 밖으로 뺀다. Uno 1개 | 남은 물품의 실제 무게 | 카메라 수량 부족으로 전체 거절, 미반납 유지·이력 0건·SQL 쓰기 0건 | 같은 요청과 부족분, 센서 로그, Qwen 오판 여부, 앱 응답, SQL 비교 |
| 무게 범위 벗어남 | 두 물품을 올려 YOLO 각각 1개를 유지한다. 카메라 품목 인식에 영향을 주지 않는 위치에 기준 추를 올린다. | 허용 범위를 벗어난 안정된 실측값 | 무게 불일치로 전체 거절, 미반납 유지·이력 0건·SQL 쓰기 0건 | 기준 추 질량과 배치, 실측 시계열·허용 범위, 앱 응답, SQL 비교 |
| 센서 미응답 | 두 물품을 두고 YOLO 각각 1개 | 안전하게 센서 수신을 중단하고 마지막 샘플 시각 이후 무응답 관찰 | 센서 미응답 또는 타임아웃으로 전체 거절, 미반납 유지·이력 0건·SQL 쓰기 0건 | 마지막 샘플·타임아웃 로그, 카메라 사진, 앱 응답, SQL 비교 |
