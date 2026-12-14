# Qwen3-0.6B Epoch 3 Colab 실행 증빙

[Colab 실행 노트북](epoch3_execution.ipynb)에서 학습·평가·변환 출력을 발췌했다. [실제 사용한 입력 ZIP](epoch3_inputs.zip) 대괄호 안 번호는 셀 실행 번호다.

```text
[2] Tesla T4 bf16 가능 False
[3] 학습 1843건 / 검증 209건
[4] 학습 전 전체 함수 호출 정확도 2/42 = 4.8%
[5] TrainOutput(global_step=232, training_loss=0.023822704683346994, metrics={'train_runtime': 7485.3412, 'train_samples_per_second': 0.492, 'train_steps_per_second': 0.031, 'total_flos': 2.33092349952e+16, 'train_loss': 0.023822704683346994, 'epoch': 2.0})
[6] 학습 후 전체 함수 호출 정확도 21/42 = 50.0%
[10] TrainOutput(global_step=116, training_loss=0.01019742707159884, metrics={'train_runtime': 3747.7801, 'train_samples_per_second': 0.492, 'train_steps_per_second': 0.031, 'total_flos': 1.16546174976e+16, 'train_loss': 0.01019742707159884, 'epoch': 1.0})
[11] 3 Epoch 학습 후 전체 함수 호출 정확도 24/42 = 57.1%
[13] GGUF 변환 완료: /content/labmate_fc/output/qwen3-0.6b-labmate-loans-epoch3-Q8_0.gguf
```

Tesla T4에서 FP16 LoRA로 2에폭(232 step)을 학습했다. 저장한 2에폭 어댑터를 다시 불러 1에폭(116 step)을 학습한 뒤 기본 가중치와 병합해 Q8_0 GGUF로 변환했다.

| 같은 Colab 검증 42문항 | 학습 전 | 2에폭 | 3에폭 |
| --- | ---: | ---: | ---: |
| 정규화한 전체 도구 호출 완전 일치 | 2/42 (4.8%) | 21/42 (50.0%) | 24/42 (57.1%) |
| 성공 시 서보 90° | 11/16 | 9/16 | 12/16 |
| 실패 시 서보 0° | 2/24 | 20/24 | 18/24 |

검증 209건에서 실기·모터 참고 사례와 판정 유형을 우선해 42건을 골랐다. Hugging Face 생성에서 샘플링을 끄고 최대 512토큰을 사용했다. 함수명·인자·호출 순서를 정규화한 전체 호출이 정답과 같을 때만 정답이다. 별도 Jetson 30문항은 모의 Uno로 고정 입력을 재생하고 거래 판정 함수명·인자를 채점했으며, Base 0/30에서 Epoch 3 16/30으로 늘었다. [Jetson 30문항 원본](../../evaluation/raw/final-2026-12-13/paired-complete/paired-analysis.json)

| 팀 원본 및 배포 파일 | SHA-256 |
| --- | --- |
| 06_거래모델_Colab_Epoch3_실행기록.ipynb | `a89d0427cc199610f4ee717c29613d5367719cce5363340cb3fbbbd17ce84c9c` |
| 07_거래모델_Epoch3_원본입력.zip | `9f2ea64c3a0339060fbb570f73390397ee5e687f48b3fc8df42c7ee506be8fb9` |
| 공개 재현용 colab_inputs.zip | `f549c654859385bd1ae5aa9a996191ae0f1e2d03622d86fb1283ca92b9a75947` |
| 배포·제출 GGUF (639,446,816바이트) | `4aa0faf84e54b4d331b21c45408f0f2f5043b5e44f9c2932ab9c0126f0701978` |

Colab 출력에는 변환 완료 파일명이 기록돼 있다. GGUF 해시는 팀 보관본, Jetson 배포 파일, 제출 모델 ZIP의 파일을 대조했다. 공개 [재현용 노트북](fine_tuning_colab.ipynb)의 기본 설정은 2에폭이다. 공개 ZIP과 실제 Colab 원본 입력은 학습 1,843건과 검증 209건으로 행 수가 같고 SHA-256은 서로 다르다.
