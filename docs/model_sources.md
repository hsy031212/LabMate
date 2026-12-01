# 모델 후보 출처와 준비 방법

확인 기간: 2026-12-01~12-02 (KST). **후보 조사 기록이며 최종 모델 선정이 아닙니다.**

## 검증 범위

- 공개 모델 카드·README·파일 목록·공개 API 메타데이터에서 파일 제공 여부와 게시된 라이선스, 로컬 추론 예제를 확인했습니다.
- `파일 목록 확인`은 다운로드·파일 무결성·추론 성공을 뜻하지 않습니다. 가중치는 받지 않았고 파일 해시도 계산하지 않았습니다.
- 아래 `로컬 실행 경로 있음`은 공개 문서상 경로가 있다는 뜻입니다. **모든 후보의 Jetson Orin Nano 실기 실행·변환·메모리·지연·한국어 정확도는 미검증**입니다. 학습과 성능 실험도 하지 않았습니다.
- 저장소 코드, 가중치, 데이터셋의 라이선스를 구분합니다. 저장소의 라이선스 표시만으로 상위 모델·원본 이미지까지 동일 조건이라고 확정하지 않습니다.

## 후보별 확인 결과

| 후보 | 실제 파일 제공 여부 | 게시 라이선스·조건 | 로컬 실행 가능 여부와 현재 판단 |
| --- | --- | --- | --- |
| [CircuitCoach YOLO26n](https://huggingface.co/JatheelMHD/circuitcoach-yolo26n) | 공개 HF 목록에서 `circuitcoach-yolo26n.pt`, `.onnx`, `.tflite`, `_w8a32.tflite`, `data.yaml` 확인. gated=false | 모델 카드: 가중치 AGPL-3.0, 학습 데이터 ElectroCom61 CC BY 4.0 | Ultralytics Python 예제와 ONNX 경로 있음. Jetson용 런타임·NMS/후처리·클래스 대응 확인 필요 |
| [EESOB](https://github.com/yacin-hamdi/EESOB) | 저장소 트리에는 LICENSE·README·requirements·학습/스크래핑 노트북만 확인. 가중치·데이터셋 원본은 포함되지 않음. README에 외부 데이터셋 링크 있음 | 저장소 LICENSE 및 README는 MIT 표기. 스크래핑 원본 이미지와 실제 배포 데이터 버전의 조건은 별도 재확인 필요 | 데이터셋/학습 자료 후보이며 즉시 로드할 모델 자체가 아님. 연결된 데이터 다운로드·로컬 데이터 사용은 미검증 |
| [EESOB 학습 모델 / yolo-raspberrypi](https://github.com/yacin-hamdi/yolo-raspberrypi) | 공개 Git 트리에서 `eesob_yolo/models/eesob.onnx`(9,842,560 bytes), `eesob.pt`(5,434,949 bytes) 확인 | 저장소 코드 MIT 표기. 가중치에 대한 별도 명시와 Ultralytics 상위 모델·학습 데이터 조건은 추가 확인 필요. 가중치까지 MIT로 확정하지 않음 | README에 Raspberry Pi용 ROS 2·Ultralytics 실행 예제 있음. Pi 카메라/ROS 의존 코드를 Jetson에 그대로 적용하는 것은 미검증 |
| [Roboflow 전자부품 검출](https://universe.roboflow.com/personal-8hq68/electronic-component-detection-m6sop) | 모델 페이지·버전 `/3`와 hosted API 예제는 확인. 익명 공개 페이지에서 독립 가중치 파일 다운로드는 확인하지 못함 | 페이지에 CC BY 4.0 표시. 이를 가중치 다운로드·재배포 허가로 확대 해석하지 않음. 버전별 데이터·모델 배포 조건 확인 필요 | 클라우드 API 예제만으로 온디바이스 요구를 충족하지 못함. 해당 버전의 가중치 반출 권한·로컬 배포 지원 확인 전 보류 |
| [Qwen3 0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) | 공개 API에서 `model.safetensors`, config·tokenizer·LICENSE 확인. gated=false | Apache-2.0 표기 | Transformers 로컬 예제 있음. 과제용 GGUF 변환·llama.cpp의 버전/도구 템플릿·메모리·한국어 함수 호출은 실기 확인 필요 |
| [FunctionGemma 270M](https://huggingface.co/google/functiongemma-270m-it) | 공개 메타데이터 목록에 `model.safetensors`, tokenizer·`chat_template.jinja` 등 확인. gated=manual. 익명 가중치 다운로드 불가 | Gemma 이용약관. 본인 HF 로그인 후 약관 검토·동의와 접근 권한 필요. 이번에 동의하거나 접근 요청하지 않음 | Transformers 로컬 Function Calling 예제 있음. GGUF 변환·런타임·전용 출력 형식 지원과 한국어·결과 설명 능력 확인 필요 |
| [Whisper 계열 STT](https://github.com/openai/whisper) | 공식 코드의 모델 목록·체크포인트 URL과 `load_model` 다운로드 경로 확인. 실제 다운로드는 미수행 | 공식 README: 코드·모델 가중치 MIT | PyTorch·ffmpeg 기반 로컬 전사 경로 있음. 한국어는 multilingual 모델로 검토 (`.en`은 영어 전용). 모델 크기·마이크 입력·지연은 미검증, STT 도입 자체도 미정 |

## 확인한 revision과 1차 근거

아래 값은 공개 메타데이터 확인 당시의 식별자입니다. 바이너리 SHA-256이 아니며 최종 채택 버전도 아닙니다.

| 출처 | 확인한 revision | 확인 근거 |
| --- | --- | --- |
| CircuitCoach | `3835cc6bf5e008fe7be5cc9461504a9eb9c9f275` | [HF API 파일 목록](https://huggingface.co/api/models/JatheelMHD/circuitcoach-yolo26n), [모델 카드·라이선스](https://huggingface.co/JatheelMHD/circuitcoach-yolo26n/blob/3835cc6bf5e008fe7be5cc9461504a9eb9c9f275/README.md) |
| EESOB | `51ba6b645938828fe55de4d15e79317cd9dfe808` | [Git 트리 API](https://api.github.com/repos/yacin-hamdi/EESOB/git/trees/51ba6b645938828fe55de4d15e79317cd9dfe808?recursive=1), [README](https://github.com/yacin-hamdi/EESOB/blob/51ba6b645938828fe55de4d15e79317cd9dfe808/README.md), [LICENSE](https://github.com/yacin-hamdi/EESOB/blob/51ba6b645938828fe55de4d15e79317cd9dfe808/LICENSE) |
| yolo-raspberrypi | `7e14442337b56456f1452251fca3d3428cd6a933` | [Git 트리 API](https://api.github.com/repos/yacin-hamdi/yolo-raspberrypi/git/trees/7e14442337b56456f1452251fca3d3428cd6a933?recursive=1), [README](https://github.com/yacin-hamdi/yolo-raspberrypi/blob/7e14442337b56456f1452251fca3d3428cd6a933/README.md), [LICENSE](https://github.com/yacin-hamdi/yolo-raspberrypi/blob/7e14442337b56456f1452251fca3d3428cd6a933/LICENSE) |
| Qwen3 | `c1899de289a04d12100db370d81485cdf75e47ca` | [HF API](https://huggingface.co/api/models/Qwen/Qwen3-0.6B), [공식 모델 카드](https://huggingface.co/Qwen/Qwen3-0.6B), [LICENSE](https://huggingface.co/Qwen/Qwen3-0.6B/blob/c1899de289a04d12100db370d81485cdf75e47ca/LICENSE) |
| FunctionGemma | `39eccb091651513a5dfb56892d3714c1b5b8276c` | [HF API](https://huggingface.co/api/models/google/functiongemma-270m-it), [공식 모델 카드](https://huggingface.co/google/functiongemma-270m-it), [공식 개요](https://ai.google.dev/gemma/docs/functiongemma), [Gemma 약관](https://ai.google.dev/gemma/terms) |
| Roboflow | 페이지 모델 ID `electronic-component-detection-m6sop/3` | [해당 프로젝트](https://universe.roboflow.com/personal-8hq68/electronic-component-detection-m6sop). 다운로드 가능한 가중치 revision·해시는 미확인 |
| Whisper | 특정 코드 commit·크기 미선정 | [공식 README](https://github.com/openai/whisper#available-models-and-languages), [체크포인트 URL·다운로드 구현](https://github.com/openai/whisper/blob/main/whisper/__init__.py), [LICENSE](https://github.com/openai/whisper/blob/main/LICENSE) |

## 회의 이후 준비 순서

1. 실제 대여 장비와 후보 클래스가 맞는지, 필요한 한국어 요청·함수 호출·결과 설명을 지원할 수 있는지 비교합니다. 외부 모델 카드의 성능 수치를 LabMate 성능으로 사용하지 않습니다.
2. 선택 후보의 코드·가중치·데이터 라이선스와 재배포/출처 표기 조건을 확인합니다. 불명확한 EESOB 가중치 조건과 Roboflow 다운로드 권한은 먼저 해결합니다. 프로젝트 코드 라이선스는 팀이 별도로 정합니다.
3. Jetson의 현재 JetPack·CUDA·Python 환경을 먼저 기록하고 별도의 작업 환경을 준비합니다. 기존 실습 환경을 덮어쓰지 않습니다. 버전은 현장 확인 후 고정합니다.
4. 후보별 아래 경로로 필요한 파일만 받고 `models/<후보명>/`에 둡니다. 대용량 원본 데이터는 `data/` 또는 저장소 외부에 둡니다. 토큰·쿠키·개인 기록은 Git에 넣지 않습니다.
5. 파일의 SHA-256과 사용한 revision을 기록한 뒤 로컬 단독 추론, Jetson 단독 추론, 두 모델 공존·전체 루프를 순서대로 검증합니다. 인터넷 차단 검증은 모델 파일 준비 이후 수행합니다.
6. 모델·함수 인터페이스 합의 뒤 팀 커스텀 데이터로 Colab LLM 튜닝을 계획합니다. 이후 GGUF 변환, Jetson 배포와 동일 테스트셋 전후 평가 절차를 작성합니다. 이번 작업에서는 수행하지 않습니다.

## 후보별 파일 준비 방법 (향후 실행, 현재 미실행)

- **CircuitCoach**: 위 HF 저장소의 Files에서 revision을 고정하고 `.pt` 또는 `.onnx`와 클래스 정의 `data.yaml`을 필요한 만큼 받습니다. `models/circuitcoach/`에 보관합니다. 카드의 Ultralytics 예제를 참고하되 후처리·검수 기준은 팀이 검증 후 정합니다.
- **EESOB 데이터**: 원본 README의 `Access the Dataset` 링크를 통해 실제 배포 페이지에 들어갑니다. 다운로드 버전·이미지 이용 조건·라벨 형식을 확인한 뒤 필요한 경우 별도로 받습니다. 링크가 있다는 것만 확인했으며 배포 사이트 다운로드는 검증하지 않았습니다. 데이터 준비와 가중치 준비를 구별합니다.
- **EESOB 모델**: [고정 버전 모델 폴더](https://github.com/yacin-hamdi/yolo-raspberrypi/tree/7e14442337b56456f1452251fca3d3428cd6a933/eesob_yolo/models)의 `eesob.pt` 또는 `eesob.onnx`에서 GitHub의 Download raw file을 사용해 `models/eesob/`에 보관합니다. 사용 전에 가중치 라이선스를 재확인하고, ONNX 출력·전처리·클래스 순서를 파악합니다. ROS 2 전체 파이프라인 채택을 뜻하지 않습니다.
- **Roboflow**: 로그인 후 해당 모델 버전의 가중치 다운로드/로컬 배포 지원과 권한을 확인합니다. API 키를 사용하는 hosted 추론을 다운로드 가능한 독립 모델로 간주하지 않습니다. 파일을 확보하지 못하면 온디바이스 후보로 채택할 수 없습니다.
- **Qwen3**: `Qwen/Qwen3-0.6B`의 고정 revision에서 가중치·config·tokenizer·라이선스를 함께 받아 `models/qwen3-0.6b/`에 보관합니다. 향후 [llama.cpp](https://github.com/ggml-org/llama.cpp)의 변환기와 실행기 revision을 함께 고정해 GGUF 경로를 검증합니다. 원본 HF 목록에는 GGUF가 없으므로 원본 파일을 바로 GGUF로 취급하지 않습니다.
- **FunctionGemma**: 본인이 HF 로그인 후 Gemma 조건을 검토·동의하고 접근 권한을 확보한 다음 고정 revision의 가중치·config·tokenizer·전용 chat template를 받습니다. `models/functiongemma/`에 보관합니다. 일반 대화 모델로 가정하지 말고 도구 호출과 결과 보고 요구에 맞는지 확인합니다. GGUF 변환·도구 파싱은 별도 검증 과제입니다.
- **Whisper**: STT를 채택하면 공식 패키지/코드 버전과 multilingual 크기를 먼저 정합니다. 공식 `whisper.load_model(<선택한 모델>, download_root=<로컬 모델 경로>)`로 가중치를 준비하는 방식이 있으며 첫 호출 시 다운로드가 발생합니다. 이후 같은 로컬 경로에서 오프라인 로드·한국어 전사·마이크 입력을 검증합니다. PyTorch와 ffmpeg는 실제 Jetson 환경에 맞춰 별도로 준비합니다.

## 실제 준비 후 채울 기록

| 후보·파일 | 다운로드 날짜 | revision | 파일 SHA-256 | 라이선스 확인자 | Jetson 환경·런타임 | 단독/통합/오프라인 실행 결과 |
| --- | --- | --- | --- | --- | --- | --- |
| 미선정·미다운로드 | - | 위 값은 조사 기록 | 미측정 | 미정 | 미확인 | 미검증 |

SHA-256 계산 예시: PowerShell `Get-FileHash -Algorithm SHA256 -LiteralPath '모델파일의 실제 경로'`, Jetson `sha256sum <파일>`. 해시값은 직접 받은 파일로 계산해 채웁니다.
