"""The shared return checklist for weeks 11–14."""

WEEK_RANGE = "11-14"
WEEK_LABEL = "11–14주차"
KIT = "loaded_kit_box"
USB_CABLE = "usb_cable"
RETURN_ITEMS = {
    "jetson_box": "Jetson 원박스",
    "jetson_unit": "Jetson 본체",
    KIT: "부품 키트",
    "hdmi_cable": "HDMI 케이블",
    USB_CABLE: "USB 케이블",
}
KIT_PARTS = {
    "breadboard": "브레드보드",
    "ultrasonic": "초음파 센서",
    "arduino_uno": "Arduino Uno",
    "servo": "서보모터",
}


def missing_parts(required, counts):
    return {name: needed - counts.get(name, 0) for name, needed in required.items()
            if counts.get(name, 0) < needed}
