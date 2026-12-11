# GitHub 팀 작업

공개 저장소는 [hsy031212/LabMate](https://github.com/hsy031212/LabMate)입니다. 팀원은 자신의 계정으로 접근 권한을 확인하고 해당 기능 브랜치에서 작업합니다.

```bash
git clone https://github.com/hsy031212/LabMate.git
cd LabMate
git switch -c feature/<작업-이름>
```

변경할 파일을 명시적으로 스테이징하고 `git diff --cached`로 확인합니다. 푸시한 브랜치를 `main` 대상 PR로 열어 실제 변경, 검증 방법, 남은 하드웨어 항목을 기록합니다. 팀원별 작성자 정보를 유지하고 기여도는 보고서와 발표자료에 같은 값으로 기록합니다.

소스와 비식별 증빙은 제출 저장소에 둡니다. 실험 원본, 가중치, 운영 DB와 개인정보는 팀이 지정한 비공개 저장 공간에서 관리합니다. [실행과 검증](../README.md)
