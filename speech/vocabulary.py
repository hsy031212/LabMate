"""LabMate inspection vocabulary and conservative component spelling fixes."""

import re


# Labels come from the LabMate camera comparison and documented detector classes.
# Only known variants and distinct, observed part-name errors belong here.
PART_ALIASES = {
    "아두이노 우노": ("Arduino Uno",),
    "아두이노 나노": ("Arduino Nano",),
    "아두이노 메가": ("Arduino Mega",),
    "아두이노": ("Arduino", "아두 이노", "아주 이노"),
    "브레드보드": ("breadboard", "브레드 보드", "빵판"),
    "서보모터": ("servo motor", "서보 모터", "써보모터", "써보 모터", "서보모토"),
    "직류모터": ("DC motor", "DC 모터", "직류 모터"),
    "초음파센서": ("ultrasonic sensor", "초음파 센서"),
    "조도센서": ("조도 센서", "LDR"),
    "온습도센서": ("온습도 센서",),
    "버저": ("buzzer", "부저"),
    "저항": ("resistor",),
    "가변저항": ("potentiometer", "가변 저항"),
    "릴레이": ("relay",),
    "LED": ("엘이디",),
}

LABMATE_PROMPT = (
    "실습 준비물, 대여, 반납, 검수, 수량 확인, 재확인. "
    + ", ".join(PART_ALIASES)
    + "."
)

_CANONICAL_BY_ALIAS = {
    alias.casefold(): component
    for component, aliases in PART_ALIASES.items()
    for alias in aliases
}
_ALIAS_PATTERNS = [
    r"[ \t]+".join(re.escape(word) for word in alias.split())
    for alias in sorted(_CANONICAL_BY_ALIAS, key=len, reverse=True)
]
_PART_PATTERN = re.compile(
    rf"(?<!\w)(?ai:{'|'.join(_ALIAS_PATTERNS)})"
    r"(?=(?:은|는|이|가|을|를|와|과|하고|이랑|랑|으로|로|에서|에|도|만|의|부터|까지)?(?!\w))",
)


def normalize_components(text: str) -> str:
    """Replace registered part aliases, preserving surrounding words and particles."""
    return _PART_PATTERN.sub(
        lambda match: _CANONICAL_BY_ALIAS[" ".join(match[0].casefold().split())], text
    )
