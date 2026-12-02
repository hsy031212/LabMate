# LabMate 실시간 카메라

LabMate 폴더에서 실행한 뒤 브라우저에서 [실시간 화면](http://127.0.0.1:5000)을 엽니다.

```bash
cd "$HOME/LabMate"
source .venv/bin/activate
python vision/web_camera.py
```

기본 모델은 `eesob.pt`입니다. 카메라 하나에 모델 하나만 로드하고, 바운딩 박스에 클래스 이름과 신뢰도를 표시합니다. 서버는 `Ctrl+C`로 종료합니다.

모델을 바꾸려면 기존 카메라 프로그램을 Ctrl+C로 종료한 뒤, `~/LabMate/models` 안의 파일명을 지정하세요.

```bash
python vision/web_camera.py --model circuitcoach-yolo26n.pt
```

준비물 비교 프로그램도 기본 모델이 EESOB이며 같은 옵션을 지원합니다.

```bash
python check_materials.py "11주차 필요한 물품 알려줘"
python check_materials.py "11주차 필요한 물품 알려줘" --model circuitcoach-yolo26n.pt
```

두 카메라 프로그램은 동시에 실행하지 말고 하나만 사용하세요. 다른 YOLO 탐지 모델도 파일명으로 선택할 수 있지만, 준비물 이름과 클래스의 대응은 `check_materials.py`의 동의어 사전에 따라 달라집니다.

VS Code Remote SSH에서는 **Ports** 탭에서 Jetson의 5000번 포트를 포워딩합니다. 포트나 카메라 번호를 바꾸려면 `--port 5001` 또는 `--camera 1`을 추가합니다.

모델은 `models/circuitcoach-yolo26n.pt`와 `models/eesob.pt`에 둡니다. 패키지 버전은 [requirements.txt](../requirements.txt)에 있으며, Jetson에서는 해당 JetPack과 호환되는 PyTorch 및 torchvision 빌드를 사용합니다. 환경의 설치 패키지는 `python -m pip list --local`로 확인합니다.

준비물 목록·누락·초과 항목까지 브라우저에서 보려면 `python check_materials.py`를 실행하고
`http://127.0.0.1:5002`로 접속하세요. 그때는 이 카메라 서버를 별도로 실행하지 않습니다.
