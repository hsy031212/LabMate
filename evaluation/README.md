# 평가

## Jetson Qwen 평가

| 모델과 실행 | 정답 | 원본 파일명 | 검토 파일 |
| --- | ---: | --- | --- |
| Qwen3-0.6B Q8_0 기본, 전체 | 54/192 (28.1%) | `01_Jetson_기본모델_192문항.json` | [기본 모델 192문항](labmate_jetson/results/qwen-base-192-jetson.json) |
| LabMate Qwen3-0.6B Q8_0 튜닝, 전체 | 164/192 (85.4%) | `02_Jetson_튜닝모델_192문항.json` | [튜닝 모델 192문항](labmate_jetson/results/qwen-finetuned-192-jetson.json) |
| LabMate 튜닝, 동작 확인 | 4/5 (80.0%) | `03_Jetson_튜닝모델_5문항_동작확인.json` | [튜닝 모델 5문항](labmate_jetson/results/qwen-finetuned-5-jetson-smoke.json) |

다른 이름으로 제공한 위 결과의 JSON 바이트와 SHA-256은 원본과 동일하다. 두 전체 실행은 같은 192문항과 도구 계약을 사용했다. `eval_set.jsonl` SHA-256은 `ffb9bd874764a43abc47064af8b3bb5828091ad05b8ae9c8613634997eac390c`이고, 도구 스키마는 `5d738460cb6c3ac5c76839600600a6717fec50edad69ca2014cb326c4e6cc88a`다. 각 모델 SHA-256과 실행 옵션은 결과 JSON에 보존했다. IDE에 기록된 전체 실행 ID는 기본 모델 `20261209T041030870178Z`, 튜닝 모델 `20261209T040509727850Z`다. 원본 5문항 JSON은 실행 타임스탬프 필드가 없어 정리 전 파일명과 SHA-256으로 식별한다.

세 원본은 정답 여부와 별도로 기대 실패에 대한 모델 오승인을 기록한다. 전체 문항의 오승인 건수는 기본 1건, 튜닝 18건이다. 5문항 동작 확인은 고정 평가셋의 1·10·25·6·7번만 실행한 결과다.

### 동일 평가 재실행

Jetson의 `models/`에 해당 GGUF를 준비한다. 전용 평가 시간에 실행 중인 앱 사용 여부를 확인하고, 아래처럼 현재 컨테이너의 모델과 health를 확인한다. 기본 모델과 튜닝 모델을 바꿀 때는 사용을 마친 전용 컨테이너를 종료한 뒤 다음 모델을 시작한다. 실행 러너는 활성 모델 파일명과 결과의 SHA-256을 확인한다.

```bash
docker inspect --format '{{json .Args}}' labmate_llm
curl -fsS http://127.0.0.1:8081/health

# 기본 모델을 띄운 전용 서버에서 전체 평가
.venv/bin/python evaluation/labmate_jetson/runner/jetson_eval_labmate.py \
  --model-file Qwen3-0.6B-Q8_0.gguf --full

# 튜닝 모델을 띄운 전용 서버에서 5문항과 전체 평가
.venv/bin/python evaluation/labmate_jetson/runner/jetson_eval_labmate.py \
  --model-file qwen3-0.6b-labmate-Q8_0.gguf
.venv/bin/python evaluation/labmate_jetson/runner/jetson_eval_labmate.py \
  --model-file qwen3-0.6b-labmate-Q8_0.gguf --full
```

전용 서버가 비어 있을 때는 `LABMATE_MODEL=<모델파일> bash start_server.sh start`로 시작한다. 새 결과는 `evaluation/labmate_jetson/`에 실행 ID와 함께 기록된다. [실행 러너](labmate_jetson/runner/jetson_eval_labmate.py) · [192문항](labmate_jetson/runner/eval_set.jsonl) · [도구 계약](labmate_jetson/runner/labmate_tool_schema.json)

## R2 실물

[실물 요약과 증빙](labmate_jetson/evidence/r2-camera-return/r2-camera-return-summary.md)에 초기 실물 실행 두 건, 최종 정상·누락 시험의 검출·함수 호출·HTTP·DB 증빙과 교차 검증을 모았다. 실물 앱 재현 명령은 [E2 인계 가이드](../docs/e2-handoff-and-hardware-integration.md)에 있다. 개별 파일의 원래 위치·역할·커밋 여부·해시는 [E2 파일 인벤토리](labmate_jetson/e2-source-inventory.json)에서 확인한다.
