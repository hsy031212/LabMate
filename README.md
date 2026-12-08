# LabMate

실행 기준 경로는 `$HOME/LabMate`이며 모델·수업자료는 각각 그 안의 `models/`, `documents/`를 사용합니다.

Python 의존성은 루트의 `requirements.txt` 한 파일에서 관리합니다. 새 패키지도 여기에 추가합니다.

수업 PDF 기반 Qwen RAG 실행·설치 순서는 [agent/README.md](agent/README.md)를 참고하세요.
Python 진입점은 `agent/rag.py`, 전용 LLM 서버 스크립트는 `start_server.sh`입니다.

한국어 마이크 입력·Whisper STT의 설치와 실행은 [안내서](speech/README.md), 실험 결과와 실패 사례는 [통합 개발 기록](docs/LabMate_Development_Report.md#정량-결과와-실패-사례)을 참고하세요. EESOB 클래스와 수업 준비물 대조 및 공통 부품 ID 초안은 [부품 분류 이력](docs/LabMate_Development_Report.md#이력-부품-카탈로그)에 있습니다.

실습 장비의 대여·반납 및 검수를 보조하는 Jetson 온디바이스 AI 시스템.

현재 전체 통합 앱과 팀이 학습한 모델은 준비 중입니다. STT는 독립 Whisper 모듈 구현과 개발 평가를 마쳤고, 발화자 A·C의 독립 F 24개에서 기본 S1과 고정 S2를 비교했습니다. 최신 현황과 과거 실험은 [통합 개발 기록](docs/LabMate_Development_Report.md)에 있습니다.

## 개발 기록 관리

- 개발 결정, 실험 결과, 측정값, 실패 사례, 검증과 AI 활용 이력은 별도 요약 파일 없이 [통합 개발 기록](docs/LabMate_Development_Report.md)의 해당 절에 추가합니다.
- 날짜·설정·표본·측정 결과와 커밋, 원본 경로를 남깁니다. 이전 결과는 이력으로 보존하고 현재 채택 설정은 문서 앞부분에서 갱신합니다.
- README는 과제 제출용 설치·실행 안내로 관리합니다. WAV, 실험 로그, CSV·TSV, 판정표, 코드, 테스트, 데이터셋과 Colab 노트북은 증빙 경로에서 보관합니다.

## 목적과 계획 중인 구조

Jetson Orin Nano의 LLM이 자연어 요청, 실습 준비물, 대여 기록, YOLO 물품 인식 결과와 로드셀 측정값을 종합해 판단하고 Function Calling으로 Arduino에 연결된 장치를 제어하는 구상입니다.

```text
사용자 자연어 요청 ────────────────────────────┐
마이크 → STT (도입 여부 미정) ─────────────────┤
카메라 → YOLO 전문가 모델 (Jetson) ────────────┤
로드셀 측정값 · 실습 준비물 · 대여 기록 ────────┤
                                             ▼
                                 LLM 오케스트레이터 (Jetson)
                                             │ Function Calling
                                             ▼
                                  호출 검증 → 통신 → Arduino
                                             │
                                  LCD · RGB LED · 부저 등
                                             │ 실행 결과
                                             └→ LLM 결과·이유 설명
```

위 그림은 논리적 계획입니다. 로드셀 연결 위치, 통신 방식, 함수 목록·인자, 핀 번호, 검수 임계값, UI 및 데이터베이스 구조는 미정입니다. 버튼을 통한 검수 시작·재스캔, PC 상세 출력, STT의 포함 범위도 회의에서 결정합니다. 과제에서는 LLM과 전문가 모델의 추론을 Jetson 내부에서 수행해야 합니다. [구조 문서](docs/architecture.md)를 참고하세요.

## 폴더별 역할

현재 작업 폴더 자체가 저장소 루트입니다. 원격 저장소 이름은 `LabMate`로 사용할 예정이며, clone하면 기본 폴더명은 `LabMate`가 됩니다.

```text
LabMate/
├── README.md
├── .gitignore
├── agent/       # LLM 판단·Function Calling·통합 흐름
├── vision/      # 카메라·물품 검출 전문가 모델 연동
├── speech/      # 선택 사항인 마이크·STT
├── firmware/    # Arduino 펌웨어
├── hardware/    # 부품·결선·보정·구매 내역
├── data/        # 데이터 설명 및 로컬 데이터 보관
├── training/    # 향후 Colab LLM 파인튜닝 노트북
├── evaluation/  # 향후 평가 절차 및 실제 측정 기록
├── models/      # 로컬 모델 파일 보관 (가중치 Git 제외)
├── scripts/     # 향후 준비·변환·실행 보조 스크립트
└── docs/        # 설계·회의·모델 출처·AI 활용·과제 매핑
```

각 폴더의 README는 영역 설명이며 팀원 배정을 의미하지 않습니다.

## GitHub 협업

원격 생성·연결 상태와 관리자용 절차는 [GitHub 초기 연결 안내](docs/github_setup.md)에 있습니다. 팀원은 private 저장소 초대를 수락한 뒤 다음과 같이 시작합니다. 아래 `OWNER`와 사용자 정보는 실제 값으로 바꾸세요.

```bash
git clone https://github.com/OWNER/LabMate.git
cd LabMate
git config user.name "본인 GitHub 표시 이름"
git config user.email "본인 GitHub에 등록된 이메일 또는 본인 noreply 이메일"
git switch main
git pull --ff-only origin main
git switch -c feature/vision-camera
```

- `main`은 검토된 통합 기준 브랜치로 사용합니다. 작업은 `feature/<영역>-<작업>`에서 하고 Pull Request(PR)로 병합합니다. 예: `feature/agent-context`, `feature/firmware-status`, `feature/docs-meeting`. 이 이름은 역할 배정이 아닙니다.
- 작업 전 Issue에 목적·예상 산출물·완료 조건을 적고, 회의 후 담당자를 정합니다. 같은 파일을 함께 수정할 때는 먼저 조율합니다.
- **각자 실제 수행한 변경을 본인의 계정·작성자 정보로 커밋합니다.** 대신 커밋하기, 다른 사람의 작업을 본인 기여로 기록하기, 커밋 수를 늘리기 위한 빈 커밋을 피합니다.
- `git add <수정한 파일>` 후 `git diff --cached`로 개인정보·인증 정보·대용량 파일과 변경 내용을 확인합니다. 의미 있는 단위로 커밋하고 자기 브랜치에 push합니다.
- PR에 변경 목적, 확인 방법과 결과, 남은 사항, 관련 Issue를 적습니다. 다른 팀원 1명 이상이 검토하는 것을 기본 규칙으로 제안합니다. 서버의 강제 보호 규칙은 아직 설정하지 않았습니다.
- 개인별 원본 커밋을 보존하기 위해 기본 병합 방식은 merge commit으로 합니다. 공동 작성은 실제 참여자와 작업 내용을 PR에 기록합니다. `main` force push나 공유 이력 재작성은 하지 않습니다.
- 교수자는 commit 이력을 기여도 확인의 참고 자료로 사용할 수 있습니다. 하드웨어·문서·검수 작업도 실제 산출물과 Issue/PR 근거를 남깁니다. 커밋 수만으로 기여도를 계산하지 않습니다.
- 역할 및 기여도(합계 100%)는 실제 작업을 바탕으로 팀이 합의하고 보고서·발표자료에 일치시킵니다. 현재 기여도는 배정하지 않습니다. 이번 초기 구성은 AI 도구 지원을 받은 작업으로 기록합니다.

작업 예시:

```bash
git add vision/README.md
git diff --cached
git commit -m "docs(vision): clarify camera preparation notes"
git push -u origin feature/vision-camera
```

위 파일은 작업 흐름 예시입니다. 변경이 없는 파일을 억지로 커밋하지 마세요.

## 모델·데이터 관리

- 후보별 출처·라이선스·실제 파일 제공 여부·준비 절차는 [모델 출처](docs/model_sources.md)에 기록했습니다. 후보는 아직 확정하지 않았습니다.
- 모델은 각 개발자가 원 출처에서 받아 `models/<후보명>/`에 보관합니다. 가중치와 데이터 원본은 Git에 넣지 않습니다. `.gitignore`는 `models/`, `data/` 내부를 README 외 기본 제외하며 가중치 확장자도 전역 제외합니다.
- 재현에 필요한 모델 URL, revision, 파일명, 라이선스, 다운로드 날짜, 직접 계산한 SHA-256과 런타임 버전을 문서로 관리합니다. 실제 파일 해시는 다운로드 후 기록하며 지금은 미측정입니다.
- 대용량 데이터는 접근 권한이 정리된 별도 저장소에 두고 다운로드 방법을 문서화합니다. Git에 필요한 작은 비식별 샘플은 팀 검토 후 해당 경로만 `.gitignore`에서 명시적으로 허용합니다. 원본 대여 기록·이름·학번·음성은 업로드하지 않습니다.
- 과제 제출에는 Colab 노트북 및 데이터셋 또는 샘플·다운로드 링크가 필요합니다. 대용량 제외 정책은 제출 자료를 누락해도 된다는 뜻이 아닙니다.

## 개발 일정과 미확정 사항

| 시점 | 예정 작업 | 상태 |
| --- | --- | --- |
| 2026-12-01~12-02 | 공동 개발용 폴더·문서·로컬 초기 커밋 준비 | 초기 구축 단계 |
| 2026-12-02 팀 회의 | 최소 시연 범위, 3인 담당, 모델 비교·통합 일정 합의 | 미확정 |
| 회의 이후 | 영역별 개발 → 통합 → Colab LLM 튜닝·GGUF 배포 → 평가 | 세부 날짜 미정 |
| 16주차 수업 | 발표 7분(시연 포함) + 질의응답 3분, 백업 영상 준비 | 정확한 날짜는 수업 공지 확인 |
| 최종 제출 | 보고서·발표자료·저장소 제출 | 마감·경로는 수업 공지 확인 |

부품 추가 구매 예산은 과제 안내상 팀당 2만 원 이내입니다. 모델·STT·버튼·PC 화면의 채택 여부, 센서 구성과 데이터 보관 방식, 함수/통신 계약, 평가 시나리오·임계값, 역할과 상세 일정은 [회의 안건](docs/meeting_decisions.md)에서 확정합니다.

## 설치·실행·검증의 현재 상태

STT의 환경·가중치·실행은 [STT 설치·실행 안내](speech/README.md)를 따릅니다. 검증된 Jetson 환경과 실험별 명령·결과, 최종 F 평가 절차는 [통합 개발 기록](docs/LabMate_Development_Report.md#실행과-독립-f-최종-성능평가)에 있습니다. 전체 통합 앱, 파인튜닝 및 센서·장치 검증 현황도 해당 문서의 영역별 절에서 관리합니다.

## 관련 문서

- [시스템 구조](docs/architecture.md)
- [회의 결정 기록](docs/meeting_decisions.md)
- [모델 출처와 준비](docs/model_sources.md)
- [AI 활용 및 검증 기록](docs/LabMate_Development_Report.md#이력-ai-활용)
- [요구사항·평가 기준 매핑](docs/requirements_mapping.md)
- [원격 저장소 연결·초대 방법](docs/github_setup.md)
