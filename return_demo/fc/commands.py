"""Shared command and item-name parsing for live inputs and Colab labels."""

import ast
from collections import Counter
from pathlib import Path
import re


BREADBOARD_SIZES = {
    "large": ("큰", "대형", "large"),
    "medium": ("중간", "중형", "medium"),
    "small": ("작은", "소형", "small"),
}
BREADBOARD_NAMES = ("브레드보드", "브레드 보드", "빵판", "breadboard")


def normalize_name(name):
    return re.sub(r"[\W_]+", " ", name.casefold()).strip()


def class_ids():
    path = Path(__file__).resolve().parents[2] / "data" / "classes.csv"
    text = path.read_text(encoding="utf-8-sig").removeprefix("Classes:")
    return ast.literal_eval(text.strip())


ITEM_ALIASES = {
    "arduino_uno": ("Arduino", "아두이노", "아두이노 보드", "아두이노 우노", "우노", "uno"),
    "arduino_nano": ("아두이노 나노", "나노 33 ble", "nano 33 ble", "나노"),
    "arduino_mega": ("아두이노 메가", "메가"),
    "arduino_mini": ("아두이노 미니", "미니"),
    "servo": ("서보모터", "서보", "서보 모터", "SG90"),
    "breadboard": (*BREADBOARD_NAMES, *(f"{size} {label}" for names in BREADBOARD_SIZES.values()
                                       for size in names for label in BREADBOARD_NAMES)),
    "ultrasonic": ("초음파 센서", "초음파센서", "초음파", "HC-SR04"),
    "lcd": ("LCD", "LCD 화면", "액정"),
    "ldr": ("조도 센서", "조도센서", "CdS"),
    "button": ("버튼", "푸시 버튼", "택트 스위치"),
    "switch": ("스위치",),
    "usb_cable": ("USB 케이블", "마이크로 USB 케이블", "케이블"),
    "hdmi_cable": ("HDMI 케이블", "HDMI"),
    "jetson_box": ("젯슨 원박스", "Jetson 원박스", "원박스"),
    "jetson_unit": ("젯슨 본체", "Jetson 본체", "젯슨", "Jetson", "본체"),
    "jetson_dev_kit": ("Jetson Orin Nano Dev Kit Super", "Jetson Orin Nano Dev Kit"),
    "loaded_kit_box": ("부품 키트", "키트", "키트 상자"),
    "led": ("LED", "엘이디"),
    "resistor": ("저항",),
    "jumper_wire": ("점퍼선", "점퍼 와이어"),
}
CLASS_LABELS = {normalize_name(label): label for label in (*class_ids().values(), *ITEM_ALIASES)}
ALIASES = {normalize_name(alias): item for item in CLASS_LABELS.values()
           for alias in (item, *ITEM_ALIASES.get(item, ()))}
KOREAN_COUNTS = dict(zip("한 두 세 네 다섯 여섯 일곱 여덟 아홉 열".split(), range(1, 11)))
COUNT_VALUE = r"[+-]?\d+|" + "|".join(KOREAN_COUNTS)
COUNT_UNIT = r"개|대(?!여)|본|세트"
COUNT = re.compile(rf"({COUNT_VALUE})\s*({COUNT_UNIT})\s*[을를]?\s*$")
COMMA_BEFORE_COUNT = re.compile(rf"[,，]\s*(?=(?:{COUNT_VALUE})\s*(?:{COUNT_UNIT}))")
ITEM_SEPARATOR = re.compile(r"\s*(?:,|그리고|하고|및)\s*|(?:와|과)\s+|\s+\+\s+")
WEEK = re.compile(r"(?:(\d+)\s*(?:주차\s*)?[~～–-]\s*)?(\d+)\s*주\s*차")
BORROW = re.compile(
    r"대여(?:할|합니다|해|하고|하려|하겠)|빌(?:릴|려|립니다|리고|림)"
    r"|[\s,，]+(?P<short>대여)[.!。！…]*\s*$"
)
RETURN = re.compile(
    r"반납(?:할|합니다|해|하고|하려|하겠)|돌려(?:줄|줘|주|드)"
    r"|[\s,，]+(?P<short>반납)[.!。！…]*\s*$"
)
ALL_ITEMS = r"(?:(?:남은|미반납|대여한|빌린)\s*(?:물품|품목|물건)(?:을|를)?\s*)?(?:전부|모두|다|전체)(?:를)?"
RETURN_ALL_EXCEPT = re.compile(rf"(.+?)\s*(?:제외하고|빼고)\s*(?:{ALL_ITEMS}|나머지)")
NEGATED = re.compile(r"취소|하지\s*(?:마|말|않)|(?:안|못)\s*(?:대여|반납|빌)|빌리지\s*않")
PREFIX = re.compile(r"^(?:저희\s*조에서\s*쓰던|저희\s*조에서|이번\s*실습에\s*쓸|저는|우리\s*조는|이번에)\s*")
DOOR_CLOSE = re.compile(
    r"(?:지금|이제|바로)?(?:대여함|보관함)?문을?(?:좀|바로)?"
    r"닫아(?:줘요?|주세요|줄래요?|줄수있어|주시겠어요|주실래요|주실수있나요)?"
)


def breadboard_size(phrase):
    normalized = normalize_name(phrase)
    matches = [size for size, aliases in BREADBOARD_SIZES.items()
               if any(f"{alias} {label}" in normalized for alias in aliases for label in BREADBOARD_NAMES)]
    return matches[0] if len(matches) == 1 else None


def route(command):
    if not command.strip():
        raise ValueError("사용자 명령을 입력하세요.")
    if DOOR_CLOSE.fullmatch(re.sub(r"\s+", "", command).rstrip("?!.,…")):
        return "close_door"
    borrow, returning = BORROW.search(command), RETURN.search(command)
    if NEGATED.search(command) or (borrow and returning):
        raise ValueError("대여·반납을 한 번에 한 가지씩 요청하세요.")
    match, action = (returning, "return") if returning else (borrow, "borrow")
    if match and (not match.group("short") or WEEK.search(command) or direct_items(command, action)
                  or (returning and return_exclusions(command) is not None)):
        return action
    return "rag"


def expand_short_command(command):
    match = RETURN.search(command) or BORROW.search(command)
    if match and (verb := match.group("short")):
        return f"{command[:match.start()]} {verb}할게"
    return command


def request_phrase(command, match):
    phrase = PREFIX.sub("", command[:match.start()].strip()).strip().rstrip(" ,，")
    return re.sub(r"\s+(?:(?:지금|오늘|좀)\s*)+$", "", phrase)


def item_name(phrase):
    return ALIASES.get(normalize_name(phrase)) or ALIASES.get(normalize_name(phrase.rstrip("을를은는 ")))


def return_exclusions(command):
    """Read excluded item types for a request to return everything else."""
    match = RETURN.search(command)
    if match is None:
        return None
    phrase = request_phrase(command, match)
    exclusion = RETURN_ALL_EXCEPT.fullmatch(phrase)
    if exclusion is None:
        return None
    excluded = [item_name(part.strip().removesuffix("만")) for part in ITEM_SEPARATOR.split(exclusion[1])]
    return frozenset(excluded) if all(excluded) else None


def direct_items(command, action):
    match = (RETURN if action == "return" else BORROW).search(command)
    if match is None:
        return Counter()
    phrase = COMMA_BEFORE_COUNT.sub(" ", request_phrase(command, match))
    items = Counter()
    for part in ITEM_SEPARATOR.split(phrase):
        amount = COUNT.search(part)
        count = 1
        if amount:
            value = amount[1]
            count = KOREAN_COUNTS[value] if value in KOREAN_COUNTS else int(value)
            part = part[:amount.start()]
        item = item_name(part.strip())
        if item is None or not 1 <= count <= 99:
            return Counter()
        items[item] += count
    return items
