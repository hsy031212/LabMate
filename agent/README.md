# 수업자료 RAG

`rag.py` 하나로 **수업 PDF 검색 → LabMate 전용 llama.cpp의 Qwen 답변 → PDF 출처 표시**를 처리한다.
예: `13주차 수업에 필요한 물품(아두이노)이 뭐가 있는지 알려줘`.

준비물과 실시간 카메라 물품 비교는 루트 `check_materials.py`를 사용한다.
이 파일은 기존 검색 함수를 import하며 rag.py의 실행 방식은 그대로 유지한다.

```bash
cd ~/LabMate
source .venv/bin/activate
python check_materials.py
```

브라우저에서 **http://127.0.0.1:5002**를 연다. VS Code Remote SSH에서는 Ports에서
**5002**를 전달하고 표시된 로컬 주소를 연다. 기존 vision 웹 서버를 별도로 실행할 필요가 없다.
화면의 **질문** 입력창에서 반복 질문할 수 있다. 실행 명령에 질문을 붙이면 시작 후 자동으로 처리한다.

```bash
python check_materials.py '11주차 필요한 물품 알려줘'
```

LabMate Qwen 서버는 질문에 답할 때 필요하다. 웹캠 미리보기는 앱을 열면 시작되고, 모델 준비와 질문 처리 중에도 이어진다. Qwen 답변이 도착하면 YOLO 실시간 감지를 시작하고, 대여·반납 저장이 완료되거나 새 질문을 제출하면 감지를 멈춘다. 화면의 FPS는 서버에서 보내는 카메라 미리보기 기준이다.
준비물·물품·하드웨어 관련 질문의 답변에는 Qwen이 PDF에서 추출한 상세 제품명과 설명을 표시한다.
준비물 목록은 `--model`로 선택한 YOLO 모델의 클래스에 연결된 물품으로 구성한다. 예를 들어 Arduino Nano 33 BLE Rev2는 기본 모델을 선택한 목록에서 `arduino_nano`로 표시한다.
일반 질문은 답변만 표시하고 이전 준비물 목록과 비교를 지운다. 현재는 키워드로 질문 유형을 구분한다.
질문은 독립적이며 대화 이력은 유지하지 않는다. 질문·목록·화면 상태는 접속한 브라우저들이 공유한다.
Flask 화면에 카메라 영상, 답변, 상태가 표시된 준비물 카드, 별도 초과/목록 밖 물품, PDF 출처를 표시한다. 새 패키지는 필요 없다.
준비물 이름 옆에 `있음`, `미감지`, `부족 N개` 등의 상태를 표시한다.
카메라 박스의 종류별 색은 목록의 작은 네모에 표시한다.
있음 카드 배경은 연두색이고 미감지·부족 카드 배경은 빨간색이다. 초과는 필요 목록에서 분리해 표시한다.
같은 클래스에 해당하는 물품은 수량과 PDF 출처를 모아 등록된 클래스 이름으로 한 줄에 표시한다. 해당하는 클래스가 없으면 빈 목록과 안내를 표시한다.

- `--list-only`: 터미널에서 질문 답변과 선택한 모델 기준의 준비물 목록을 확인한다. 카메라 없이 모델의 클래스 목록을 읽는다.
- `--model circuitcoach-yolo26n.pt`: 모델 변경. 기본은 `eesob.pt`이며 `models/` 내부 파일명을 지정한다. GPU에서는 동일 이름의 TensorRT `.engine`을 사용한다. 엔진이 없거나 `.pt`가 갱신되면 Jetson에서 FP16 엔진을 만든다. 직접 만든 `.engine`을 지정할 수도 있다.
- `--device cpu`: YOLO를 CPU에서 실행하며 `.pt` 모델은 PyTorch를 사용한다. 기본값 `auto`는 CUDA 사용 가능 시 TensorRT로 실행한다. 엔진 생성에는 JetPack의 TensorRT와 Python ONNX가 필요하다. Qwen의 장치는 `start_server.sh`에서 관리한다.
- `--camera 1`: 카메라 번호 변경.
- `--port 5003`: Flask 포트 변경. 기본 5002.
- Ctrl+C: 웹 서버와 작업 스레드를 종료하고 카메라를 해제한다. GUI DISPLAY는 필요 없다.

기존 `vision/web_camera.py`가 카메라를 쓰고 있다면 먼저 그 프로그램을 종료한다.
새 프로그램은 기존 서버를 자동 중단하지 않는다. YOLO는 한 번에 한 모델만 사용해
두 모델에서 나온 동일 물체를 두 개로 합산하지 않는다.
실시간 감지 중에는 최근 5프레임의 클래스별 수량 중앙값으로 비교 목록을 갱신한다. 대여·반납 창을 연 상태에서도 비교가 갱신되고, 제출한 수량은 저장 직전의 감지 결과로 확인한다. 기록은 대여 사이트와 같은 `data/loans.sqlite3`에 저장한다.

비교 결과의 의미:

- 필요 수량 명시: 화면 수량을 비교해 부족/초과 **후보**를 표시한다.
- 수량 미기재: 비교 기본값을 **1개**로 사용하고 화면에 `기본 수량`으로 표시한다.
- 수량 명시: 답변에 적힌 수량을 사용한다. 물품명 다음 줄의 `수량: 2개`도 읽는다.
- “10개 이상”: 최소 수량으로 처리하며 11개를 초과라고 판단하지 않는다.
- 선택 물품: 감지되지 않아도 필수 부족으로 표시하지 않는다.
- 목록 밖 감지: RAG 목록에 없는 종류다. 자료 검색이 불완전할 수 있어 불필요한 물건으로 확정하지 않는다.

저항의 Ω 값, 전압, 보드 세부 버전, 색상, USB 데이터 전송 기능은 일반 YOLO 클래스로
확인할 수 없다. 같은 종류의 여러 규격은 합산 수량만 비교하므로 세부 규격은 수동 확인한다.
화면에서 미감지는 실제로 물품이 없다는 증거가 아니다. 가림·시야·오탐의 영향을 받는다.
새 질문을 제출하면 이전 감지와 비교를 지운다. 카메라 오류가 나면 연결 상태를 표시하고, 확인에 실패한 질문은 대여·반납용 감지 결과를 만들지 않는다.
카메라와 모델은 하나의 처리 루프에서 공유하며 브라우저 접속마다 새로 열지 않는다. Flask reloader는 사용하지 않는다.
브라우저 화면 자체의 실제 확인은 사용자 조작이 필요하다. 이번 변경은 Flask 테스트 클라이언트·모의 Qwen·모의 카메라로 검증했고 실제 서버는 시작하지 않았다.

Python이 질문의 주차를 추출해 해당 PDF만 검색한다. 주차를 생략하면 전체 PDF를 검색한다.
파일별로 BM25 검색 후 관련성 확인과 중복 제거를 수행하고 Qwen은 선택된 발췌문을 읽어 답한다.
전체 PDF에서 상위 몇 개만 고르는 방식은 사용하지 않는다.
주차 선택과 검색은 Python 규칙이며 Function Calling은 사용하지 않는다.
물품 정답이나 특정 파일명은 코드에 하드코딩하지 않았다.
주차 없는 질문과 “모든 주차” 질문은 PDF별로 검색한다. 관련 근거가 없는 파일은 억지로 포함하지 않고 상태를 표시한다.

아래는 **나중에 사용자가 실행할 순서**다. 이번 변경에서는 서버를 실행하지 않는다.

## 1. LabMate 내부에 GGUF 준비

```bash
cd ~/LabMate
```

모델은 체크아웃의 `models/`, 수업 PDF는 `documents/`를 사용한다.
기본 모델은 Hugging Face 공식 [Qwen/Qwen3-0.6B-GGUF](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)의
`Qwen3-0.6B-Q8_0.gguf`다. Arduino 파인튜닝 모델이 아닌 공식 범용 모델을 사용한다.
실제 파일은 `models/Qwen3-0.6B-Q8_0.gguf`에 둔다.

새 환경에서 같은 파일을 받는 명령:

```bash
curl -fL --retry 3 'https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/23749fefcc72300e3a2ad315e1317431b06b590a/Qwen3-0.6B-Q8_0.gguf?download=true' -o models/Qwen3-0.6B-Q8_0.gguf
printf '%s  %s\n' '9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031' 'models/Qwen3-0.6B-Q8_0.gguf' | sha256sum -c -
```

서버는 로컬 GGUF를 읽으며 다른 모델을 자동 다운로드하지 않는다.

## 2. Python 패키지 설치

이미 `.venv`가 있으면 생성 줄은 생략한다. 모든 Python 패키지는 LabMate의 환경에 설치한다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

PDF용 `pypdf`, 검색용 `rank-bm25`를 포함한 모든 Python 의존성은
저장소 루트의 `requirements.txt`에서 관리한다. 새 패키지도 이 파일에 추가한다.
Jetson용 torch/torchvision은 해당 JetPack에 맞는 CUDA 빌드를 먼저 준비하고,
일반 PyPI 빌드로 교체하지 않는다. 이미 설치된 동일 버전 패키지는 재사용한다.
GGUF 추론은 Docker 서버가 담당하므로 llama-cpp-python이나 OpenAI SDK가 필요 없다.

## 3. 전용 llama.cpp 이미지 준비

기존 start_server.sh를 참고한 JetPack 6 / CUDA 12.6용 이미지다.
다른 프로젝트의 llama.cpp 바이너리나 가상환경은 사용하지 않는다.
Jetson에 Docker와 NVIDIA runtime이 준비되어 있어야 한다.

```bash
docker info --format '{{json .Runtimes}}'
bash start_server.sh pull
```

출력에 `nvidia` runtime이 없다면 JetPack에 맞는 NVIDIA Container Toolkit을 먼저 준비해야 한다.
Docker 이미지 자체는 Docker 엔진이 관리한다. 프로젝트 모델과 llama.cpp 캐시는 각각
LabMate의 `models/`, `.cache/llama/`에 두며 외부 모델·캐시는 마운트하지 않는다.
기존 환경이나 실행 중 서버는 수정하지 않는다.

## 4. LabMate 전용 서버 시작

```bash
bash start_server.sh start
```

- 컨테이너: `labmate_llm`, 모델 별칭: `labmate-qwen3`.
- 주소: `http://127.0.0.1:8081`. 기존 `fc_llm`/8080은 사용하거나 종료하지 않는다.
- 기본 컨텍스트는 4096이며 `LABMATE_LLM_CONTEXT`로 바꿀 수 있습니다. Jetson의 메모리 사용량을 줄이기 위해 batch 512, micro-batch 128, 프롬프트 RAM 캐시 비활성화를 사용합니다. Qwen3 thinking은 비활성화하고 GPU offload는 `-ngl 99`로 요청합니다.
- 기존 전용 컨테이너가 있으면 자동 삭제하지 않는다. 로그 확인 또는 stop 후 다시 시작한다.
- 기존 LLM도 실행 중이면 GPU 메모리를 경쟁할 수 있다. 기존 서버를 자동 중단하지 않는다.

```bash
bash start_server.sh logs
```

로그에서 모델 로드와 GPU offload를 확인한다. 이미지의 llama.cpp가 옵션을 지원하지 않으면
로그에 오류가 표시된다. 이번에는 실행하지 않았으므로 실제 이미지 호환성·GPU 동작은 미검증이다.

## 5. Python으로 질문

별도 터미널에서:

```bash
cd ~/LabMate
source .venv/bin/activate
python agent/rag.py '13주차 수업에 필요한 물품(아두이노)이 뭐가 있는지 알려줘'
```

질문을 반복 입력하려면:

```bash
python agent/rag.py
```

종료는 `q` 또는 Ctrl+C. 각 질문은 독립적이며 대화 이력은 저장하지 않는다.
답변의 `[1]`은 아래 검색 근거의 PDF 파일명·실제 PDF 페이지 번호에 대응한다.
질문에 주차가 있으면 해당 주차 자료만, 없으면 전체 PDF에서 검색한다.

LLM 서버에 접속하지 않고 검색 결과만 확인하려면:

```bash
python agent/rag.py '13주차 준비물' --sources-only
```

PDF를 추가·수정하면 다음 실행에서 다시 읽는다. 스캔 PDF는 별도 OCR이 필요하다.
`--sources-only`는 서버에 연결하지 않고 Python 검색 결과만 확인한다.
`--top-k 3`은 **파일별 최대 근거 수**다 (1~6, 기본 3). 실제로는 더 적게 선택될 수 있다.
파일 내부 최고 관련성 점수의 60% 미만 결과와 유사도 80% 이상인 같은 파일의 반복 내용은 제외한다.
점수는 BM25의 파일 내부 상대 점수에 제목·페이지 구조 규칙을 더한 휴리스틱이며 확률이나 정확도 보장이 아니다.
준비물·구성품 질문에는 준비물 표와 배선 설명을 우선하고 팀 작업 규칙, 핀 이름 중심 도면, 관련성이 약한 예제 페이지를 거른다.
정답 부품 목록이나 페이지 번호는 하드코딩하지 않았다. 표현이 다르면 관련 내용을 놓칠 수 있다.
파일별 첫 근거를 먼저 배정하고 나서 추가 근거를 넣는다. 본문 총 5,000자, 페이지당 최대 1,600자로 제한한다.
긴 페이지는 일부 발췌라고 표시하고, 길이 한도로 제외된 근거가 있으면 파일별 검색 상태에 표시한다.
이 글자 한도는 입력량을 줄이기 위한 보수적 제한이며 정확한 토큰 수를 측정하는 것은 아니다.
파일별로 `근거 포함`·`관련 근거 없음`·`길이 한도` 상태를 표시한다.
`관련 근거 없음`은 검색 규칙으로 찾지 못했다는 뜻이며 그 PDF에 정보가 전혀 없다는 판정은 아니다.
모든 파일에서 검색 결과가 없으면 안내하고 모델은 호출하지 않는다.
키워드 검색이라 표현이 다른 동의어 질문은 관련 페이지를 놓칠 수 있다.
근거 없는 물품·수량을 만들지 않도록 프롬프트로 지시하지만, 모델 답변의 정확성은 실행 후 검토해야 한다.
0.6B 소형 모델이므로 검색 근거와 실제 답변의 일치 여부를 확인한다.

포트·모델을 변경하는 예:

```bash
LABMATE_LLM_PORT=8082 LABMATE_MODEL=Qwen3-0.6B-Q8_0.gguf bash start_server.sh start
python agent/rag.py --server http://127.0.0.1:8082 '13주차 준비물'
```

클라이언트는 `/v1/models`에 `labmate-qwen3`가 있는지 확인해 다른 모델 서버로 잘못 요청하는 것을 막는다.

## 6. 전용 서버 종료

```bash
bash start_server.sh stop
```

LabMate 전용 컨테이너만 종료·삭제하고 모델은 보존한다.
서버 설정과 기본 모델은 유지하며 클라이언트에서는 도구 호출을 보내지 않는다.
이번 변경에서는 서버를 시작하거나 중단하지 않는다.

서버 API 참고: https://github.com/ggml-org/llama.cpp/tree/master/tools/server
