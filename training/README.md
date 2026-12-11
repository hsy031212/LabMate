# E2 학습 자료

LabMate의 Qwen3-0.6B 튜닝 모델은 Q8_0 GGUF로 Jetson에 배포되어 기본 모델과 같은 192문항으로 평가됐다. 모델 파일명, 해시, 함수 계약, 고정 평가셋과 모델별 결과는 [Jetson 평가](../evaluation/README.md)에서 확인한다.

Jetson의 LabMate 작업 트리, Git 이력, 평가 ZIP, 연결된 Drive에는 LabMate 전용 데이터 생성기, 학습·검증 분할 원본, 실행한 Colab 노트북, 학습 로그, 변환 명령 원본이 확인되지 않았다. Jetson에서 발견된 Colab 노트북과 생성 코드는 별도 수업 실습 저장소에 속하며, LabMate 고정 평가셋과 내용 및 문항 수가 다르다. 평가셋 파일과 SHA-256은 이 브랜치에서 공유한다. 원본 학습 분할이 확보되면 학습·평가 중복 여부를 별도로 확인한다.

학습 담당은 LabMate 전용 노트북과 학습 데이터의 출처·분할·시드를 공유하고, 학습·변환 환경, 베이스 모델 리비전, 튜닝 설정, GGUF 변환 방식과 산출물 SHA-256을 함께 남긴다. 대용량 가중치는 Jetson 또는 팀 저장소에서 제공한다. [팀원 인계 가이드](../docs/e2-handoff-and-hardware-integration.md)
