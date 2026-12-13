"""Parse and compare the student information used by the demo ledger."""

import re
from unicodedata import normalize

from loan_system.loan import positive_int, required_text


DIGITS = "공영일이삼사오육칠팔구"
SPOKEN_DIGITS = str.maketrans(DIGITS, "00123456789")
GROUPS = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4,
          "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10}
GROUP_TEXT = r"[0-9공영일이삼사오육칠팔구십한두세네하나둘셋넷다섯여곱덟홉열]+"
GROUP_FIELD = re.compile(rf"^(?:저는\s*)?(?:({GROUP_TEXT})\s*조|조(?:\s*번호)?\s*[:=]?\s*({GROUP_TEXT}))")
NAME_FIELD = re.compile(r"(?:제\s*)?(?:이름|성함)(?:은|이)?\s*[:=]?\s*")
UNLABELED_NAME = re.compile(rf"^([0-9{DIGITS}]+(?:[ ,\-]+[0-9{DIGITS}]+)*)(?:입니다|이고)?[, ]+(.+)$")
ENDING = re.compile(r"\s*(?:입니다|이예요|이에요|예요|이고)\s*$")


def number_text(value):
    return re.sub(r"[\s,\-]+", "", normalize("NFKC", value)).translate(SPOKEN_DIGITS)


def student_identity(group, student_id, name):
    group = str(group) if type(group) is int else required_text(group, "조 번호", 12)
    student_id = required_text(student_id, "학번", 64)
    name = required_text(name, "이름", 50)
    group = normalize("NFKC", group).removesuffix("조").strip()
    group_number = GROUPS.get(group, number_text(group))
    if isinstance(group_number, str) and re.fullmatch(r"[1-9]?십[1-9]?", group_number):
        tens, ones = group_number.split("십")
        group_number = int(tens or "1") * 10 + int(ones or "0")
    student_id = number_text(student_id)
    if not re.fullmatch(r"[0-9]{1,32}", student_id):
        raise ValueError("학번을 숫자로 입력하거나 한 자리씩 읽어 주세요.")
    name = " ".join(normalize("NFKC", name).split())
    if not re.fullmatch(r"[^\W\d_]+(?:[ ·'\-][^\W\d_]+)*", name):
        raise ValueError("대여자 이름을 확인하세요.")
    return dict(group=positive_int(group_number, "조 번호"), student_id=student_id, borrower=name)


def spoken_identity(transcript):
    text = normalize("NFKC", transcript).strip(" ,.!?。")
    group = GROUP_FIELD.match(text)
    if not group:
        raise ValueError("‘3조, 학번 …, 이름 …’ 순서로 말씀해 주세요.")
    rest = re.sub(r"^[ ,]*(?:이고|입니다)?[ ,]*(?:학번(?:은|이)?\s*[:=]?)?\s*", "", text[group.end():])
    marker = NAME_FIELD.search(rest)
    if marker:
        student_id = rest[:marker.start()].strip(" ,.")
        name = rest[marker.end():]
    else:
        parts = UNLABELED_NAME.fullmatch(rest)
        if not parts:
            raise ValueError("학번 뒤에 ‘이름’이라고 말한 다음 성함을 말씀해 주세요.")
        student_id, name = parts.groups()
    student_id = ENDING.sub("", student_id.strip(" ,."))
    name = ENDING.sub("", name.strip(" ,."))
    return student_identity(group[1] or group[2], student_id, name)


def name_key(name):
    return "".join(normalize("NFKC", name).casefold().split())
