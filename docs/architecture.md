# 5020 시스템 구조

C270의 영상은 TensorRT FP16 EESOB YOLO와 구성품 YOLO가 처리합니다. 마이크의 한국어 음성은 Whisper.cpp Base Q8_0으로 전사합니다. Arduino Uno는 HX711의 실측값을 Jetson으로 보내고 LED·LCD·서보 명령에 응답합니다.

```mermaid
flowchart LR
    IN["명령 · YOLO 수량 · 무게 · PDF 준비물 · 미반납 수량"] --> L1["1차 Qwen3 판정"]
    L1 --> FC["Function Calling"]
    FC --> PY["Python · 수량·무게 검사"]
    PY --> DB["SQLite 장부"]
    PY --> UNO["Arduino Uno"]
    DB --> R["실행 결과"]
    UNO --> R
    R --> L2["2차 Qwen3 사용자 안내"]
```

거래 모델은 같은 Jetson의 Qwen3-0.6B LoRA Epoch 3 Q8_0입니다. 첫 응답으로 판정과 장치 인자를 받고, 수량·무게 검사를 통과한 거래만 저장합니다. 장부 처리, Uno 응답과 오류를 2차 호출에 전달합니다. 안내가 실패하면 앱에서 확정 거래 결과와 안내 오류를 확인할 수 있습니다. [거래 처리 코드](../return_demo/function_calling.py#L278) · [LLM 클라이언트](../return_demo/fc/client.py) · [웹 STT](../return_demo/transcribe.py)

[5020 준비와 시연](../return_demo/README.md) · [거래 및 장치 검증](../README.md#7-검증-방법)
