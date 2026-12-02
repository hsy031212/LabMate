from pathlib import Path

from ultralytics import YOLO

# 모델 불러오기
# circuitcoach-yolo26n.pt / eesob.pt
MODEL = "circuitcoach-yolo26n.pt"
model_path = Path.home() / "LabMate" / "models" / MODEL
if not model_path.is_file():
    raise FileNotFoundError(f"모델 파일을 찾을 수 없습니다: {model_path}")
model = YOLO(str(model_path))

# 모델 구조 및 파라미터 정보
model.info()

# 학습 설정 확인
train_args = model.ckpt.get("train_args", {})

print("\n===== 모델 정보 =====")
print("Base Model:", train_args.get("model", "Unknown"))
print("Task:", model.task)
print("Classes:", model.names)
print("Model Scale:", model.model.yaml.get("scale", "Unknown"))

print("\n===== 전체 학습 설정 =====")
for key, value in train_args.items():
    print(f"{key}: {value}")
