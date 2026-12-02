# models

각 개발자가 별도로 준비하는 모델 파일의 로컬 보관 위치입니다. 이 README 외 내부 항목은 Git에서 제외됩니다.

추가 후보는 확정 후 다운로드합니다. `models/<후보명>/`에 원 출처의 파일을 준비하고, [모델 출처 문서](../docs/model_sources.md)에 revision·라이선스·파일명·직접 계산한 SHA-256·런타임을 기록합니다. 모델 업로드 대신 재현 가능한 다운로드 방법을 공유합니다.


## 기본 LLM: Qwen3-0.6B (공식 Q8_0 GGUF)

- 출처: https://huggingface.co/Qwen/Qwen3-0.6B-GGUF
- revision: `23749fefcc72300e3a2ad315e1317431b06b590a`
- 파일: `Qwen3-0.6B-Q8_0.gguf` (639,446,688 bytes)
- SHA-256 (다운로드 후 직접 검증): `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031`
- 라이선스: Apache-2.0 (공식 저장소 표기)
- 준비 날짜: 2026-12-02
- 실행: LabMate `start_server.sh`의 전용 Docker llama.cpp 서버. 서버 로딩은 이번에 실행하지 않음.
- 기존 Arduino 파인튜닝 GGUF와 링크는 LabMate 안에서 삭제함.
- 재다운로드 및 실행 방법: [RAG README](../agent/README.md).

# circuitcoach-yolo26n.pt

https://huggingface.co/JatheelMHD/circuitcoach-yolo26n/tree/main

YOLO26n summary: 261 layers, 2,563,046 parameters, 0 gradients, 6.2 GFLOPs

===== 모델 정보 =====
Base Model: yolo26n.pt
Task: detect
Classes: {0: '1-5-Volt-Battery', 1: '3-3-Volt-Battery', 2: '7-Segment-Display', 3: '9-Volt-Battery', 4: 'Arduino-Mega', 5: 'Arduino-Nano', 6: 'Arduino-Uno', 7: 'BJT-Transistor', 8: 'Bluetooth-Module', 9: 'Breadboard', 10: 'Bridge-Rectifier', 11: 'Buck-Converter', 12: 'Buzzer', 13: 'Capacitor-10mf', 14: 'Capacitor-470mf', 15: 'DC-Motor', 16: 'Diode', 17: 'ESP32', 18: 'ESP32-CAM', 19: 'FT-232-USB-Serial-Module', 20: 'Film-Capacitor', 21: 'Fuse', 22: 'Fuse-Base', 23: 'GSM-Module', 24: 'Gas-Sensor', 25: 'Heat-Sink', 26: 'High-Voltage-Ceramic-Capacitor', 27: 'Humidity-Sensor', 28: 'IC-Base-14-Pin', 29: 'IC-Base-28-Pin', 30: 'IC-Chip', 31: 'IGBT', 32: 'IR-Sensor', 33: 'Inductor', 34: 'Keypad', 35: 'LCD-Display', 36: 'LDR-Sensor', 37: 'LED-Light', 38: 'Low-Voltage-Ceramic-Capacitor', 39: 'MLC-Capacitor', 40: 'MOSFET', 41: 'Motion-Sensor', 42: 'Motor-Driver', 43: 'NTC-Thermistor', 44: 'OLED-Display', 45: 'Pin-Header', 46: 'Push-Switch', 47: 'RFID-Scanner', 48: 'Raindrops-Module', 49: 'Relay-Module', 50: 'Resistor', 51: 'Rocker-Switch', 52: 'Servo-Motor', 53: 'Soil-Moisture-Sensor', 54: 'Sonar-Sensor', 55: 'TCRT5000', 56: 'Tact-Switch', 57: 'Taper-Potentiometer', 58: 'Trimmer-Potentiometer', 59: 'Water-Sensor', 60: 'Zener-Diode'}
Model Scale: n

===== 전체 학습 설정 =====
task: detect
mode: train
model: yolo26n.pt
data: /kaggle/working/ec61_clean/data.yaml
epochs: 100
time: None
patience: 0
batch: 32
imgsz: 640
save: True
save_period: -1
cache: False
device: 0
workers: 2
project: /kaggle/working/runs
name: yolo26n_ec61_v2
exist_ok: True
pretrained: True
cls_remap: True
optimizer: AdamW
verbose: True
seed: 0
deterministic: True
single_cls: False
rect: False
cos_lr: False
close_mosaic: 10
resume: False
amp: True
fraction: 1.0
profile: False
freeze: None
multi_scale: 0.0
compile: False
channels_last: None
overlap_mask: True
mask_ratio: 4
dropout: 0.0
val: True
split: val
save_json: False
conf: None
iou: None
max_det: 300
quantize: None
dnn: False
plots: True
nms: None
tile: False
source: None
vid_stride: 1
stream_buffer: False
visualize: False
augment: False
agnostic_nms: False
classes: None
retina_masks: False
embed: None
show: False
save_frames: False
save_txt: False
save_conf: False
save_crop: False
show_labels: True
show_conf: True
show_boxes: True
line_width: None
format: torchscript
optimize: False
dynamic: False
simplify: True
opset: None
workspace: None
lr0: 0.000154
lrf: 0.01
momentum: 0.937
weight_decay: 0.0005
warmup_epochs: 3.0
warmup_momentum: 0.8
warmup_bias_lr: 0.0
distill_model: None
dis: 6.0
box: 7.5
cls: 0.5
cls_pw: 0.0
dfl: 1.5
pose: 12.0
kobj: 1.0
rle: 1.0
angle: 1.0
dlog: 1.0
dgrad: 0.5
dlam: 1.0
nbs: 64
hsv_h: 0.015
hsv_s: 0.7
hsv_v: 0.4
degrees: 10
translate: 0.1
scale: 0.5
shear: 0.0
perspective: 0.0
flipud: 0.5
fliplr: 0.5
bgr: 0.0
mosaic: 1.0
mixup: 0.0
cutmix: 0.0
copy_paste: 0.0
copy_paste_mode: flip
auto_augment: randaugment
erasing: 0.4
cfg: None
tracker: tracktrack.yaml


# eesob

https://github.com/yacin-hamdi/yolo-raspberrypi/tree/7e14442337b56456f1452251fca3d3428cd6a933/eesob_yolo/models

YOLO26n summary: 260 layers, 2,522,520 parameters, 0 gradients, 6.0 GFLOPs

===== 모델 정보 =====
Base Model: yolo26n.pt
Task: detect
Classes: {0: '7_seg', 1: 'arduino_mega', 2: 'arduino_mini', 3: 'arduino_nano', 4: 'arduino_uno', 5: 'battery_9v', 6: 'bluetooth', 7: 'breadboard', 8: 'button', 9: 'buzzer', 10: 'capacitor', 11: 'dc_motor', 12: 'dht', 13: 'display', 14: 'esp32', 15: 'esp_wifi', 16: 'fan', 17: 'flame_sensor', 18: 'gaz', 19: 'h_bridge', 20: 'ir_receiver', 21: 'ir_sensor', 22: 'joystick', 23: 'keypad', 24: 'lcd', 25: 'lcd_oled', 26: 'ldr', 27: 'led_matrix', 28: 'lilypad', 29: 'lipo', 30: 'pile', 31: 'pir', 32: 'potentiometer', 33: 'power_module', 34: 'prototype_pcb', 35: 'relai', 36: 'rfid', 37: 'rtc', 38: 'servo', 39: 'soil_moisture', 40: 'solar_panel', 41: 'sound', 42: 'speaker', 43: 'stepper_driver', 44: 'stepper_motor', 45: 'support_pile', 46: 'switch', 47: 'ultrasonic'}
Model Scale: n

===== 전체 학습 설정 =====
task: detect
mode: train
model: yolo26n.pt
data: /kaggle/working/EESOB-5/data.yaml
epochs: 100
time: None
patience: 100
batch: 16
imgsz: 640
save: True
save_period: -1
cache: False
device: None
workers: 8
project: None
name: train
exist_ok: False
pretrained: True
optimizer: auto
verbose: True
seed: 0
deterministic: True
single_cls: False
rect: False
cos_lr: False
close_mosaic: 10
resume: False
amp: True
fraction: 1.0
profile: False
freeze: None
multi_scale: 0.0
compile: False
overlap_mask: True
mask_ratio: 4
dropout: 0.0
val: True
split: val
save_json: False
conf: None
iou: 0.7
max_det: 300
half: False
dnn: False
plots: True
end2end: None
source: None
vid_stride: 1
stream_buffer: False
visualize: False
augment: False
agnostic_nms: False
classes: None
retina_masks: False
embed: None
show: False
save_frames: False
save_txt: False
save_conf: False
save_crop: False
show_labels: True
show_conf: True
show_boxes: True
line_width: None
format: torchscript
keras: False
optimize: False
int8: False
dynamic: False
simplify: True
opset: None
workspace: None
nms: False
lr0: 0.01
lrf: 0.01
momentum: 0.937
weight_decay: 0.0005
warmup_epochs: 3.0
warmup_momentum: 0.8
warmup_bias_lr: 0.0
box: 7.5
cls: 0.5
dfl: 1.5
pose: 12.0
kobj: 1.0
rle: 1.0
angle: 1.0
nbs: 64
hsv_h: 0.015
hsv_s: 0.7
hsv_v: 0.4
degrees: 0.0
translate: 0.1
scale: 0.5
shear: 0.0
perspective: 0.0
flipud: 0.0
fliplr: 0.5
bgr: 0.0
mosaic: 1.0
mixup: 0.0
cutmix: 0.0
copy_paste: 0.0
copy_paste_mode: flip
auto_augment: randaugment
erasing: 0.4
cfg: None
tracker: botsort.yaml