# GitHub 원격 저장소 연결 및 팀원 초대

## 이번 작업의 확인 상태

- 기존 로컬 `.git`은 있었으나 파일·commit·remote는 없었습니다. 이 폴더를 그대로 저장소 루트로 사용합니다.
- 연결된 GitHub 도구에서 접근 가능한 저장소 목록에 LabMate는 없었습니다. `hsy031212/LabMate` 조회는 404였으므로 해당 계정의 private 저장소가 실제로 없는지까지 단정할 수 없습니다. 이름 검색도 권한/범위 오류가 있어 생성 전 소유자 계정에서 다시 확인해야 합니다.
- GitHub 연결 도구에는 저장소 생성 기능이 없고 GitHub CLI(`gh`)도 설치되어 있지 않습니다. 인앱 브라우저는 로그인 필요 상태였고 기존 Windows Chrome 제어는 현재 URL 확인 실패로 중단됐습니다.
- 따라서 원격 저장소 생성·remote 등록·push는 수행하지 않았습니다. 아래는 사용자가 실제 소유자 계정에서 이어서 할 절차입니다. 원격 주소는 아직 확정되지 않았습니다.

## 저장소 소유자가 최초 1회 수행

1. GitHub에 본인 계정으로 로그인하고 소유할 계정/조직의 저장소 목록에서 `LabMate`가 이미 있는지 확인합니다. 기존 저장소가 있으면 삭제하거나 덮어쓰지 말고 내용·권한·이력을 먼저 확인합니다.
2. 없다면 [새 저장소 생성](https://github.com/new)에서 이름을 `LabMate`, 공개 범위를 **Private**으로 설정합니다. 이미 로컬 초기 파일이 있으므로 GitHub의 README·.gitignore·License 자동 생성은 선택하지 않고 빈 저장소로 생성합니다.
3. 생성된 주소와 private 표시를 확인합니다. 아래 `OWNER`를 실제 소유자로 바꾸고 **현재 로컬 저장소 루트에서** 실행합니다. GitHub 계정 인증은 본인이 진행하며 비밀번호·토큰을 문서에 넣지 않습니다.

```bash
git status
git branch --show-current
git remote -v
git remote add origin https://github.com/OWNER/LabMate.git
git push -u origin main
```

이 로컬 초기 구성의 브랜치는 `main`입니다. `origin`이 이미 있으면 위 `remote add`를 반복하거나 임의로 URL을 덮어쓰지 말고 `git remote -v`로 확인합니다. 원격에 commit이 이미 있다면 강제 push하지 말고 fetch 후 이력과 파일을 비교·통합합니다.

## 팀원 2명 초대

저장소의 **Settings → Collaborators**(조직 저장소는 Collaborators and teams 등)에서 Add people로 각자의 GitHub 계정을 초대합니다. 팀원은 초대를 수락한 후 clone합니다. 과제 제출 시 교수자 계정도 필요한 권한으로 초대합니다. 이번 작업에서 초대는 보내지 않았습니다.

## 팀원별 시작

```bash
git clone https://github.com/OWNER/LabMate.git
cd LabMate
git config user.name "본인 GitHub 표시 이름"
git config user.email "본인 GitHub 등록 이메일 또는 본인 noreply 이메일"
git switch -c feature/영역-작업
```

브랜치의 `영역-작업`은 합의한 작업에 맞는 이름으로 바꿉니다. 커밋 전 `git var GIT_AUTHOR_IDENT`로 본인 정보인지 확인하세요. 전역 설정 변경 대신 해당 저장소의 로컬 설정을 사용합니다. 본인의 GitHub 로그인 계정과 commit 작성자 이메일 연결은 별도로 확인해야 합니다.

## 기여도와 PR 운영

최상위 [README 협업 규칙](../README.md#github-협업)을 따릅니다. 각자 실제 작업을 자기 계정으로 커밋하고, PR에서 다른 팀원이 검토한 뒤 원본 커밋을 보존하는 merge commit으로 main에 합칩니다. GitHub 요금제·권한에서 지원한다면 소유자가 main 보호 규칙을 검토할 수 있으나 이번 초기 구성에는 설정하지 않았습니다.

최초 commit의 작성자 정보는 연결 도구가 반환한 계정 `hsy031212`와 그 계정 ID를 사용하는 GitHub noreply 형식으로 commit 한 번에만 지정합니다. 기존 전역 Git 신원 설정은 변경하지 않습니다. 초기 문서는 AI 지원 작업이며 세 팀원의 개별 개발 기여로 배분하지 않습니다.
