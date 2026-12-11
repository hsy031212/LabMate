# Whisper 용어와 평가 문장

| 파일 | 용도 |
| --- | --- |
| [lab_vocabulary.tsv](lab_vocabulary.tsv) | 한국어 실습 용어·영문명·표기 정규화 102개 |
| [vocab-dev.tsv](vocab-dev.tsv) · [vocab-dev-a.tsv](vocab-dev-a.tsv) | 용어 개발 평가 문장 15개·12개 |
| [holdout.tsv](holdout.tsv) · [final-references.tsv](final-references.tsv) | 독립 검증 문장 10개·12개. 파일명과 기준 문장, 의도, 품목, 수량 또는 주차 |

이 프로젝트의 STT 변경은 공개 Whisper tiny/base의 프롬프트와 전사 후 표기 보정입니다. 실습에서 녹음한 음성 WAV는 Jetson 로컬 보관본에 있습니다. 공유 권한이 있는 녹음을 사용해 각 TSV의 파일명에 WAV를 맞추면 기존 평가 코드를 실행할 수 있습니다. 최종 평가의 두 화자에 대해서는 같은 문장표를 화자별로 적용합니다. 기존 평가 문장을 학습에 활용할 경우 모델 비교에는 별도로 녹음한 문장을 사용합니다. [LabMate STT 실행과 평가](https://github.com/hsy031212/LabMate/tree/065c3c46a37ad525318d617f4f5d750487d435/speech) · [Whisper 공식 모델과 다운로드](https://github.com/openai/whisper)
