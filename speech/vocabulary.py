"""LabMate vocabulary and conservative transcript spelling normalization."""

import re


# Labels come from the LabMate camera comparison and documented detector classes.
# Only known variants and distinct, observed part-name errors belong here.
PART_ALIASES = {
    "아두이노 우노": ("Arduino Uno",),
    "아두이노 나노": ("Arduino Nano",),
    "아두이노 메가": ("Arduino Mega",),
    "아두이노": ("Arduino", "아두 이노", "아주 이노", "아주이노"),
    "브레드보드": ("breadboard", "브레드 보드", "빵판"),
    "서보모터": ("servo motor", "서보 모터", "써보모터", "써보 모터", "서보모토", "서보 모토"),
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
    "아두이노 우노, 아두이노, 브레드보드, 서보모터, 조도센서."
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
_PARTICLES = r"(?:은|는|이|가|을|를|와|과|하고|이랑|랑|으로|로|에서|에|도|만|의|부터|까지)"
_PART_PATTERN = re.compile(
    rf"(?<!\w)(?ai:{'|'.join(_ALIAS_PATTERNS)})"
    rf"(?={_PARTICLES}?(?!\w))"
)


def normalize_components(text: str) -> str:
    """Replace registered part aliases, preserving surrounding words and particles."""
    return _PART_PATTERN.sub(
        lambda match: _CANONICAL_BY_ALIAS[" ".join(match[0].casefold().split())], text
    )


def _number_spellings(tens, ones):
    return {
        ten + one: 10 * decade + digit
        for decade, ten in enumerate(tens)
        for digit, one in enumerate(ones)
        if ten or one
    }


_NATIVE_NUMBERS = _number_spellings(
    ("", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"),
    ("", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"),
)
_NATIVE_NUMBERS["스무"] = 20
_WEEK_NUMBERS = _number_spellings(
    ("", "십", "이십", "삼십", "사십", "오십", "육십", "칠십", "팔십", "구십"),
    ("", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"),
) | _NATIVE_NUMBERS
_NUMBER_SUFFIX = rf"(?:{_PARTICLES}(?:은|는|도|만)?|이나|나|마다|쯤|밖에|요|예요|이에요|인가요)?"


def _number_pattern(spellings, units):
    return re.compile(
        rf"(?<![\w./,+~\-–−])(?P<number>[0-9]+|{'|'.join(spellings)})"
        rf"[ \t]*(?P<unit>{units})(?={_NUMBER_SUFFIX}(?!\w))"
    )


_WEEK_PATTERN = _number_pattern(_WEEK_NUMBERS, "주차")
_COUNT_PATTERN = _number_pattern(_NATIVE_NUMBERS, "개|대")
_PRECEDING_NUMBER = re.compile(r"(\w+)(?:[ \t]+|[ \t]*[~–−+\-/][ \t]*)$")
_COMPONENT_BEFORE_COUNT = re.compile(
    rf"(?<!\w)(?:{'|'.join(map(re.escape, PART_ALIASES))}){_PARTICLES}?[ \t]+$"
)
_TRANSFER_AFTER_COUNT = re.compile(r"(?:를|만)?[ \t]+(?:빌리|빌릴|빌려|대여|반납)")


def _normalize_number(match: re.Match, numbers: dict[str, int]) -> str:
    before = match.string[:match.start()]
    previous = _PRECEDING_NUMBER.search(before)
    if previous and (previous[1].isdecimal() or previous[1] in _WEEK_NUMBERS):
        return match[0]  # Avoid rewriting the end of a compound number or range.

    number, unit = match.group("number", "unit")
    if unit != "주차":
        # "네 개" can mean "your dog". Joined forms such as "세대" are also nouns.
        if (number, unit) == ("네", "개") and not _COMPONENT_BEFORE_COUNT.search(before):
            return match[0]
        if match[0] in {"한대", "세대", "열대"} and not (
            _COMPONENT_BEFORE_COUNT.search(before)
            and _TRANSFER_AFTER_COUNT.match(match.string, match.end())
        ):
            return match[0]
    return f"{numbers.get(number, number)}{unit}"


def normalize_transcript(text: str) -> str:
    """Normalize part aliases and explicit week or count notation in STT output."""
    text = normalize_components(text)
    text = _WEEK_PATTERN.sub(lambda match: _normalize_number(match, _WEEK_NUMBERS), text)
    return _COUNT_PATTERN.sub(lambda match: _normalize_number(match, _NATIVE_NUMBERS), text)
