# 기말 프로젝트 평가 기준별 증빙

| 필수 기준 | LabMate 증빙 |
| --- | --- |
| R1 온디바이스 LLM과 Function Calling | Jetson의 루프백 격리 5020·llama.cpp에서 Epoch 3 Q8_0 거래 판정, 함수 실행과 2차 안내. [구조](architecture.md) · [오프라인 실행](../return_demo/README.md#인터넷-경로를-제거한-5020-실행) |
| R2 전문가 모델 | TensorRT FP16 YOLO의 품목·수량을 Qwen과 저장 전 검수에 전달. [모델 준비](../README.md#3-전문가-모델-준비) |
| R3 실제 센서 | C270 영상·음성과 HX711 무게를 같은 거래에서 사용. [연결](../README.md#1-시스템-구성) |
| R4 실제 액추에이터 | 보완판 실물 12건에서 LED·서보 응답 각각 12/12, LCD 7/12. [실물 결과](../README.md#stt와-실물-시험) |
| R5 팀 데이터 Colab 파인튜닝 | 1,843/209건, T4 FP16 2+1에폭, Q8_0 변환, 배포·제출 GGUF 지문 일치. [실행 원본](../training/colab/epoch3-run-evidence.md) |
| R6 강좌 적용 | USB Serial, Function Calling, LoRA, ONNX·TensorRT PTQ, 자원 측정의 적용과 결과. [보고서 §10](../submission/LabMate-Final-Report.pdf) · [발표자료 12장](../submission/LabMate_Final.pdf#page=12) |

| 평가·가점 | 확인한 근거 |
| --- | --- |
| E1 구현 / 25 | FP32·FP16·INT8 같은 입력 비교, 실제 거래 지연·RAM·전력. 25건 재생에서 장부 일치 25/25·오저장 0건. [검증 절차](../README.md#7-검증-방법) |
| E2 학습 / 25 | Colab 같은 42건의 전체 호출 2 → 21 → 24건. Jetson 고정 입력 30건의 1차 판정 0 → 16건. 분할 간 전체 입력 중복 0건. [학습과 데이터](../README.md#4-llm-fine-tuning-colab) |
| E3 라이브 / 10 | 네트워크 격리에서 음성 대여·빈 상판 거절·반납과 Uno 응답. [오프라인 발표자료 16장 시연 영상](../submission/LabMate-Offline.pptx) · [별도 60초 MP4](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Jetson-Demo-60s.mp4) |
| E4 강좌 활용 / 10 | 기술별 구현 위치·선택 이유·실측 효과를 보고서 §10과 [발표자료 12장](../submission/LabMate_Final.pdf#page=12)에 표시. [기술보고서](../submission/LabMate-Final-Report.pdf) |
| E5 보고서 / 10 | 장비·예산·모델·학습·검증·실패·한계·참고문헌·팀원 기여도. [19쪽 PDF](../submission/LabMate-Final-Report.pdf) |
| E6 GitHub·README / 10 | 환경·핀·모델 링크·설치·오프라인 실행·검증. Jetson의 2차 안내 회귀 15/15와 장부 재생 25/25. [README](../README.md) |
| E7 발표·Q&A / 10 | 16장, 라이브 포함 발표자 노트 6분 40초 배정 및 질의응답 메모. [발표자료 PPTX](https://github.com/hsy031212/LabMate/releases/download/labmate-final-submission-2026-12-14/LabMate-Presentation.pptx) · [발표자료 PDF](../submission/LabMate_Final.pdf) |
| B1 AI 활용 / +10 | 보고서 §11, [발표자료 13장](../submission/LabMate_Final.pdf#page=13)에 단계별 활용·실제 프롬프트·사람이 검증한 결과. [AI 활용 기록](ai_usage.md) |
| B2 센서·액션 결합 / +5 | 실물 서보 10.39 g은 초음파 센서 무게 범위에 들어갔고, 영상 결합으로 거절했습니다. 판정에 따라 LED·LCD·서보를 작동합니다. [비교 원본](../evaluation/raw/final-2026-12-14/review.MsDWlZ/voice-field/servo-similar-mass-audit.json) |

추가 구매 합계는 11,000원입니다. 팀 기여도 합의는 김선혁 34%, 정영준 33%, 홍서연 33%입니다. [팀 역할](../README.md#8-팀원-및-역할)

수업의 실제 발표·질의응답, 제3자의 독립 설치·시연, 팀 전원의 제출물 검토 및 LMS 접수는 별도 확인 항목입니다.
