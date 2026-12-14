# Qwen3 학습 자료

제출판의 거래 모델은 Qwen3-0.6B를 T4 FP16에서 LoRA 2+1에폭으로 학습한 뒤 Q8_0 GGUF로 변환했습니다. 학습 1,843건과 검증 209건입니다. 같은 Colab 42건에서 전체 함수명·인자·순서 일치는 2/42 → 21/42 → 24/42였습니다.

| 용도 | 실행 노트북 | 입력 |
| --- | --- | --- |
| 제출 모델의 2+1에폭 | [Colab 실행 원본](colab/epoch3_execution.ipynb) | [실행 원본 ZIP](colab/epoch3_inputs.zip) |
| 기본 2에폭 재현 | [재현 노트북](colab/fine_tuning_colab.ipynb) | [재현 입력 ZIP](colab/colab_inputs.zip) |

[설치·재현 절차](../README.md#4-llm-fine-tuning-colab) · [학습 출력 및 배포 GGUF 지문](colab/epoch3-run-evidence.md)

초기 준비물 조회 모델을 평가한 192문항은 별도 실험입니다. [초기 192문항과 제출판 비교](../evaluation/README.md)
