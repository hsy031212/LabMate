# R2 실물 카메라–Qwen 반납 요약

Jetson의 `/dev/video0`와 EESOB TensorRT `eesob.engine`을 사용했다. Qwen은 기존 전용 서버의 `qwen3-0.6b-labmate-Q8_0.gguf`였고, 적용한 YOLO 신뢰도 기준은 0.40이었다. 정상과 누락의 반납 요청은 스캔 ID를 제외하고 동일했다. 입력 YOLO에는 실제 클래스와 좌표가 있었고, 앱은 Qwen 응답 뒤 같은 스캔의 새 프레임을 다시 검증했다. `weight_validation: not_performed`는 이 카메라 전용 시험의 상태다.

## 최종 실물 실행 `20261209T135054+0900`

| 케이스 | 검출과 기대 호출 | 실제 Qwen 호출 | 앱·DB |
| --- | --- | --- | --- |
| 정상 | Uno 1개·브레드보드 1개, 두 품목 각 1개 `return_success` | **LLM PASS**. `return_success(items={"arduino_uno":1,"breadboard":1})` | **DB PASS**. HTTP 200, 미반납 각 1→0개, 반납 이력 0→2건, UPDATE 2건과 INSERT 2건 |
| 브레드보드 누락 | Uno 1개, `return_failure(reason="missing_item",items={"breadboard":1})` | **LLM FAIL**. `return_success(items={"arduino_uno":1,"breadboard":1})` | **DB 보호 PASS**. HTTP 409 전체 거절, 미반납 각 1→1개, 이력 0→0건, SQLite 쓰기 0건 |

| 검토 자료 | 정상 | 누락 |
| --- | --- | --- |
| 케이스 결과 | [결과](20261209T135054+0900/normal/case-result.json) | [결과](20261209T135054+0900/missing/case-result.json) |
| YOLO | [사진](20261209T135054+0900/normal/yolo.jpg) · [데이터](20261209T135054+0900/normal/yolo.json) | [사진](20261209T135054+0900/missing/yolo.jpg) · [데이터](20261209T135054+0900/missing/yolo.json) |
| Qwen | [요청](20261209T135054+0900/normal/llm-request.json) · [원본 응답](20261209T135054+0900/normal/llm-response.json) · [함수 파싱](20261209T135054+0900/normal/llm-call.json) | [요청](20261209T135054+0900/missing/llm-request.json) · [원본 응답](20261209T135054+0900/missing/llm-response.json) · [함수 파싱](20261209T135054+0900/missing/llm-call.json) |
| 앱 | [Python 판정](20261209T135054+0900/normal/app-decision.json) · [HTTP 응답](20261209T135054+0900/normal/http-response.json) | [Python 판정](20261209T135054+0900/missing/app-decision.json) · [HTTP 응답](20261209T135054+0900/missing/http-response.json) |
| SQLite | [시작 경로](20261209T135054+0900/normal/startup-database.json) · [전](20261209T135054+0900/normal/db-before.json) · [후](20261209T135054+0900/normal/db-after.json) · [SQL 쓰기](20261209T135054+0900/normal/sql-writes.json) | [시작 경로](20261209T135054+0900/missing/startup-database.json) · [전](20261209T135054+0900/missing/db-before.json) · [후](20261209T135054+0900/missing/db-after.json) · [SQL 쓰기](20261209T135054+0900/missing/sql-writes.json) |

[교차 검증](20261209T135054+0900/verification.json) · [실물 실행 당시 소스 해시](20261209T135054+0900/executed-source.sha256) · [모델 실행 설정](20261209T135054+0900/model-runtime.json) · [실행 후 모델 헬스](20261209T135054+0900/model-health-after.json)

## 이전 실행과 현장 원본

- `20261209T132004+0900`는 Python 카메라 검사를 먼저 실물로 확인했다. 정상 HTTP 200·반납 이력 2건, 누락 HTTP 409·SQL 쓰기 0건이었다. [정상](prior-camera/20261209T132004+0900-normal.json) · [누락](prior-camera/20261209T132004+0900-missing.json) · [교차 검증](prior-camera/20261209T132004+0900-verification.json)
- `20261209T134039+0900_qwen`은 별도 테스트 러너에서 Qwen을 먼저 연결한 실물 검증이다. 누락에서 Qwen이 잘못 성공을 출력했고 Python이 차단했다. [정상](prior-camera/20261209T134039+0900_qwen-normal.json) · [누락](prior-camera/20261209T134039+0900_qwen-missing.json) · [교차 검증](prior-camera/20261209T134039+0900_qwen-verification.json)
- R2의 초기 실물 정상 시도 `20261209T134537+0900`와 `20261209T134910+0900`은 두 품목이 검출됐지만 Qwen에서 `weight_mismatch`가 나왔다. 두 번 모두 앱은 HTTP 409, 쓰기는 0건이었다. 최종 실행은 카메라 전용 프롬프트와 무게 필드 생략을 적용해 새 DB에서 다시 진행했다. 초기 실행에는 누락 반납 요청이 없었다. [초기 1차](preliminary/20261209T134537+0900/normal-result.json) · [초기 2차](preliminary/20261209T134910+0900/normal-result.json)
- 소스 해시는 당시 Jetson 작업 트리 기준이다. 이 브랜치에는 R2 이전 미커밋 UI·소형부품 작업을 제외하고 R2 부분만 옮겼다. DB 사본에서는 사용자 필드와 로컬 절대 경로를 생략했다. 현장 원본과 파일별 선별 근거는 [E2 파일 인벤토리](../../e2-source-inventory.json)에 기록했다.
- [초기 차단 회귀 검사](preliminary/synthetic-guard-checks.json)는 합성 입력 검사다. 실물 검증과 별도로 기록했다.

[팀원 인계와 재현 절차](../../../../docs/e2-handoff-and-hardware-integration.md)
