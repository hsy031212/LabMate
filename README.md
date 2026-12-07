# LabMate

LabMate는 실습 장비의 대여·반납 및 검수를 보조하는 Jetson 온디바이스 AI 시스템입니다. 프로젝트 구성은 「지능형 IoT 통신시스템 2026 기말 프로젝트 안내」를 기준으로 합니다.

## 설치와 실행

실행할 체크아웃의 루트에서 작업합니다. 수업 PDF는 `documents/`, 모델은 `models/`, 대여 기록은 `data/`를 사용합니다. Python 3.10과 루트의 `requirements.txt`를 사용하며 Jetson용 PyTorch, TensorRT, Qwen 모델 준비는 [에이전트 실행 안내](agent/README.md)를 따릅니다.

| 기능 | 명령 | 접속 |
| --- | --- | --- |
| Qwen 서버 | `bash start_server.sh start` | `127.0.0.1:8081` |
| 수업 PDF 질의 | `.venv/bin/python agent/rag.py` | 터미널 |
| 카메라 준비물 비교 및 대여·반납 | `.venv/bin/python check_materials.py` | `http://127.0.0.1:5002` |
| 수동 대여·반납 및 내역 조회 | `.venv/bin/python loan_system/loan.py` | `http://127.0.0.1:5003` |

PDF 질의와 준비물 비교를 실행하기 전에 Qwen 서버를 시작합니다. 두 웹 앱은 같은 `data/loans.sqlite3`를 사용합니다. 수동 대여·반납 사이트는 카메라와 Qwen 서버 없이 실행할 수 있습니다. [대여·반납 사용법](data/README.md)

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

위 그림은 논리적 계획입니다. Arduino 통신과 센서·출력 장치 제어는 설계 단계입니다. 로드셀 연결 위치, 통신 방식, 함수 목록·인자, 핀 번호, 검수 임계값은 미정입니다. 버튼을 통한 검수 시작·재스캔, PC 상세 출력, STT의 포함 범위도 회의에서 결정합니다. 과제에서는 LLM과 전문가 모델의 추론을 Jetson 내부에서 수행해야 합니다. [구조 문서](docs/architecture.md)를 참고하세요.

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
├── loan_system/ # 대여·반납 Flask 앱, 템플릿 및 정적 파일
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
- 실행에 사용할 `Qwen3-0.6B-Q8_0.gguf`, `eesob.pt`는 각 개발자가 원 출처에서 준비해 `models/`에 둡니다. 가중치와 대여 기록은 Git에서 제외합니다. `data/classes.csv`는 EESOB 클래스 이름만 담은 물품 목록입니다.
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

## 관련 문서

- [시스템 구조](docs/architecture.md)
- [회의 결정 기록](docs/meeting_decisions.md)
- [모델 출처와 준비](docs/model_sources.md)
- [AI 활용 및 검증 기록](docs/ai_usage.md)
- [요구사항·평가 기준 매핑](docs/requirements_mapping.md)
- [원격 저장소 연결·초대 방법](docs/github_setup.md)
