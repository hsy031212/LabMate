# 공통 부품 식별자 제안

이 문서는 회의 전 분류안입니다. `data/classes.csv`나 다른 팀원 파일을 복사하거나 수정하지 않았습니다. 실제 자동 검수 대상과 표시 이름은 회의에서 합의한 뒤 프로젝트 공통 카탈로그로 옮깁니다.

## 수업자료와 EESOB 클래스 대조

비교 근거는 11~15주차 PDF와 `models/README.md`의 EESOB `eesob.pt` 클래스 목록입니다. 수업자료에서 확인한 부품은 11주차 Arduino Uno 호환 보드, LED, 330Ω·10kΩ 저항, 택트 스위치, 브레드보드, 점퍼선, CdS 조도센서, SG90 서보모터입니다. 13~14주차 제어 실습은 LED·서보·조도센서를 사용합니다. 15주차에는 Arduino Nano 33 BLE 또는 Rev2, 데이터 USB 케이블, 자석 또는 스피커, 보드 내장 IMU가 나옵니다.

자료 위치: `documents/11주차_Serial통신_Lab1.pdf` PDF pp.5, 39–41, `documents/13주차_FunctionCalling_I.pdf` pp.42–45, `documents/14주차_FunctionCalling_II_Fine_Tuning.pdf` p.25, `documents/15주차_BLE통신_Lab4.pdf` pp.6, 17. EESOB 라벨 48개는 `models/README.md`에 기록된 클래스 목록을 기준으로 대조했습니다. 아래 표의 후보 판정은 이 문서 내용과 클래스 이름만을 비교한 것이며 이미지별 추론 성능 측정은 아닙니다.

| 수업 부품 | EESOB 클래스 | 회의 전 제안 |
| --- | --- | --- |
| Arduino Uno R3 호환 보드 | `arduino_uno` | 자동 검수 후보. 보드 세부 개정·CH340 여부는 육안 모델만으로 판단하지 않음 |
| Arduino Nano 33 BLE 또는 Rev2 | `arduino_nano` | 수동 확인. EESOB 클래스는 일반 Nano이며 BLE 보드와 Rev1·Rev2를 구별하지 못함 |
| 브레드보드 | `breadboard` | 자동 검수 후보. 개수와 점퍼 연결 상태는 별도 확인 |
| 택트 스위치 | `button`, `switch` | 자동 검수 후보. 둘 중 어떤 라벨이 적용되는지 실제 영상으로 점검 |
| CdS 조도센서 | `ldr` | 자동 검수 후보. CdS 종류와 동작 여부는 시각 검출로 확인 불가 |
| SG90 서보모터 | `servo` | 자동 검수 후보. SG90 규격과 동작 여부는 별도 확인 |
| 일반 LED | 없음. `led_matrix`는 별도 제품 | 수동 확인 |
| 330Ω·10kΩ 저항 | 없음 | 수동 확인. 저항 종류·색상 띠·값은 검출 모델이 지원하지 않음 |
| 점퍼선 | 없음 | 수동 확인. 연결 연속성도 영상 검출로 판단하지 않음 |
| USB 데이터 케이블 | 없음 | 수동 확인. 충전 전용 여부는 시각 검출로 판단하지 않음 |
| 자석 | 없음 | 수동 확인 |
| 스피커 대체품 | `speaker` | 자동 검수 후보. 자석 대신 허용되는 제품인지 사용자가 확인 |
| Nano 33 BLE 내장 9축 IMU | 별도 IMU 클래스 없음 | 부품 표면 검수 대상이 아님. BLE 센서 데이터·펌웨어 응답으로 검증 |
| Jetson Orin Nano | 없음 | 실습 장비에 포함되더라도 EESOB 카메라 검수에서는 미지원 |

자동 검수 후보는 EESOB에 비슷한 클래스가 있다는 뜻입니다. 실제 EESOB 가중치로 조명·가림·거리·수량별 인식 정확도를 이 표만으로 보장하지 않습니다. `arduino_nano`로 Nano 33 BLE를 자동 확정하거나 `led_matrix`를 단일 LED로 취급하지 않습니다.

### 세 범주 요약

- **자동 검수 후보:** Arduino Uno 호환 보드, 브레드보드, 택트 스위치, CdS 조도센서, 서보모터, 스피커. 클래스가 있다는 뜻일 뿐 실제 검출률·개수 판정은 별도 확인해야 합니다.
- **수동 확인 대상:** Nano 33 BLE/Rev2의 정확한 보드 종류, 저항값, LED, 점퍼선과 연결 상태, USB 케이블의 데이터 기능, 자석·스피커 중 과제에서 허용한 준비물, 부품 수량·규격·작동 여부. 이 중 LED·저항·점퍼선·USB 케이블·자석은 EESOB에 직접 대응 클래스가 없어 EESOB 자동 검수로 판정하지 않습니다.
- **EESOB 시각 검출 미지원:** Jetson Orin Nano, 보드 내장 IMU, 저항, 단일 LED, 점퍼선, USB 데이터 케이블, 자석. 일부는 사람이 준비 여부를 확인할 수 있지만 EESOB 자동 검출 지원과는 구분합니다. IMU는 외관 대신 BLE 센서 데이터나 펌웨어 응답으로 확인합니다.

## EESOB에 있는 48개 클래스

클래스 이름은 가중치의 `models/README.md` 기록을 기준으로 그대로 적었습니다. 이는 모델이 예측할 수 있는 라벨 목록이며 팀에서 자동 검수하기로 결정한 목록이 아닙니다.

```text
7_seg, arduino_mega, arduino_mini, arduino_nano, arduino_uno,
battery_9v, bluetooth, breadboard, button, buzzer, capacitor, dc_motor,
dht, display, esp32, esp_wifi, fan, flame_sensor, gaz, h_bridge,
ir_receiver, ir_sensor, joystick, keypad, lcd, lcd_oled, ldr, led_matrix,
lilypad, lipo, pile, pir, potentiometer, power_module, prototype_pcb,
relai, rfid, rtc, servo, soil_moisture, solar_panel, sound, speaker,
stepper_driver, stepper_motor, support_pile, switch, ultrasonic
```

## 공통 데이터 구조 제안

프로젝트에서 이름과 모델 클래스의 차이를 흡수하는 `component_id`를 하나 정하고, STT 별칭·YOLO 클래스·LLM 도구·로드셀 기록 모두 이 ID를 참조합니다. 사람이 보는 이름과 학습된 클래스 라벨은 ID를 대체하지 않습니다.

| 필드 | 용도 | 예시 |
| --- | --- | --- |
| `component_id` | 언어·모델 독립의 안정된 키 | `servo_motor` |
| `display_name_ko` | UI·문서의 합의 이름 | `서보모터` |
| `aliases` | STT·LLM 사용자 표현 | `서보`, `써보모터` |
| `eesob_classes` | YOLO 모델의 정확한 문자열 라벨 | `servo` |
| `inspection_status` | 회의에서 정하는 범위 | `candidate`, `manual`, `unsupported`, `pending` |
| `properties` | 형식·저항값·보드 개정 등 식별 속성 | `{"variant": "SG90"}` |
| `weight_profile` | 로드셀 보정용 품목·개수별 기준 무게 참조 | null 또는 별도 프로필 ID |
| `source` | PDF·가중치·팀 결정 근거 | `11주차 PDF`, `EESOB` |

### 제안 ID 예시

| `component_id` | 표시 이름 | EESOB 매핑 |
| --- | --- | --- |
| `arduino_uno` | Arduino Uno 보드 | `arduino_uno` |
| `arduino_nano_33_ble` | Arduino Nano 33 BLE | `arduino_nano` 후보, 수동으로 보드 식별 |
| `breadboard` | 브레드보드 | `breadboard` |
| `tact_switch` | 택트 스위치 | `button` 또는 `switch` 후보 |
| `cds_photoresistor` | CdS 조도센서 | `ldr` |
| `servo_motor` | 서보모터 | `servo` |
| `led` | LED | 없음 |
| `resistor` | 저항 | 없음. `resistance_ohm`은 별도 속성 |
| `jumper_wire` | 점퍼선 | 없음 |
| `usb_data_cable` | USB 데이터 케이블 | 없음 |
| `magnet` | 자석 | 없음 |
| `speaker` | 스피커 | `speaker` |
| `imu_9dof` | 9축 IMU | 독립 카메라 클래스 없음. 센서 원자료를 별도 검증 |

예를 들어 LLM 대여 요청은 `component_id`, `quantity`, `intent`로 구성하고 `intent`에는 `borrow`나 `return`을 둡니다. 주차와 기간은 `week`, `due_date` 같은 별도 필드로 보존합니다. STT 정규화는 합의한 부품 별칭만 `component_id`에 연결하며 숫자·수량·행위·부정 표현은 수정하지 않습니다. YOLO의 클래스 인덱스는 가중치마다 달라질 수 있으므로 실제 체크포인트 이름을 확인한 뒤 문자열 라벨에서 `component_id`로 연결합니다. 로드셀은 측정값과 보정 프로필 ID를 함께 기록하며 품목 ID와 혼합하지 않습니다.

최종 대상·별칭·YOLO 지원 여부·수동 확인 절차·무게 프로필은 팀 회의에서 확정합니다. 확정 전 카탈로그를 제품 코드나 운영 로직으로 적용하지 않습니다.
