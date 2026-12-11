# 검증 결과

## R2 실시간 C270과 가상 무게

2026-12-10 Jetson에서 Uno 1개와 브레드보드 1개를 같은 문장으로 요청했습니다. EESOB와 튜닝 GGUF를 사용했고 케이스마다 SQLite를 분리했습니다. 센서 실측과 액추에이터 동작은 시연 가이드의 후속 확인 항목입니다.

| 배치와 입력 | YOLO 수량 | Qwen 제안 | Python과 DB | 요청→HTTP |
| --- | --- | --- | --- | ---: |
| 정상 56.3 g | Uno 1, 브레드보드 1 | 성공 | 200, 이력 2건, UPDATE 2·INSERT 2 | 2.127 s |
| 무게 초과 70.0 g | Uno 1, 브레드보드 1 | 성공 | 409, DB 동일, 쓰기 0건 | 2.013 s |
| 브레드보드 누락 56.3 g | Uno 1 | 성공 | 409, DB 동일, 쓰기 0건 | 1.979 s |

실행 ID는 `20261210T163424+0900-r2-demo-vlA7o4`입니다. 요청→HTTP는 스캔이 준비된 다음 반납 요청을 보낸 시점부터 앱이 응답한 시점까지입니다. 측정과 재현 방법은 [시연 가이드](../docs/e2-handoff-and-hardware-integration.md)를 참고하세요.

## Jetson Qwen 평가

| Qwen3-0.6B Q8_0 | 정확한 함수 이름·인자 또는 무호출 | 기대 실패에 대한 오승인 |
| --- | ---: | ---: |
| 기본 | 54/192 (28.1%) | 1 |
| LabMate 튜닝 | 164/192 (85.4%) | 18 |

두 모델은 동일한 [192문항](labmate_jetson/runner/eval_set.jsonl)과 [도구 계약](labmate_jetson/runner/labmate_tool_schema.json)으로 평가했습니다. 전용 서버에서 확인할 GGUF를 로드하고 순서대로 실행합니다.

```bash
.venv/bin/python evaluation/labmate_jetson/runner/jetson_eval_labmate.py \
  --model-file qwen3-0.6b-labmate-Q8_0.gguf --full
```

| 모델 또는 평가 파일 | SHA-256 |
| --- | --- |
| `qwen3-0.6b-labmate-Q8_0.gguf` | `9c7196b9a98bd58733c3468657f6252d697228e6c6b4511f12cd481343004d4a` |
| `eesob.engine` | `5cf88953ea960406a64c70376132f920b2e9e54296f5c287b78ef07e5cc94d31` |
| `eval_set.jsonl` | `ffb9bd874764a43abc47064af8b3bb5828091ad05b8ae9c8613634997eac390c` |
| `labmate_tool_schema.json` | `5d738460cb6c3ac5c76839600600a6717fec50edad69ca2014cb326c4e6cc88a` |

## 영상 전문가 모델

[벤치마크와 새 구성품 학습 절차](../benchmarks/yolo_tensorrt/README.md)에 CircuitCoach 정밀도별 비교와 R2의 EESOB 수량 성능을 기록했습니다.
