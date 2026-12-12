"""Interpret Korean loan requests from Whisper or the editable transcript."""

import re


ALIASES = {
    "jetson_box": ("원박스", "젯슨박스", "제슨박스", "제트슨박스", "젯슨상자", "원래상자", "오리지널박스"),
    "jetson_unit": ("본체", "젯슨보드", "오린나노", "orinnano"),
    "hdmi_cable": ("hdmi", "에이치디엠아이", "에이치디엠와이", "에이치디엠이"),
    "usb_cable": ("usb", "유에스비", "유에쓰비", "유에스b"),
    "loaded_kit_box": ("키트", "킷트", "키트상자", "부품상자"),
}
SPOKEN_WEEKS = {"십일": "11", "십이": "12", "십삼": "13", "십사": "14",
                "열한": "11", "열두": "12", "열세": "13", "열네": "14"}
WEEK_NUMBER = r"\d+|[이삼사오육칠팔구]?십[일이삼사오육칠팔구]?|열(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉)?|[일이삼사오육칠팔구]"
WEEK_RANGE = re.compile(rf"(?:(?P<start>{WEEK_NUMBER})\s*(?:주차\s*)?(?:[~～∼–—-]|부터|에서)\s*)?"
                        rf"(?P<end>{WEEK_NUMBER})\s*주차")


def compact(transcript):
    return re.sub(r"[\W_]+", "", transcript).casefold()


def require_single_quantities(text):
    counts = re.findall(rf"({WEEK_NUMBER}|한|두|세|네|다섯|여섯|일곱|여덟|아홉)(?:개|본|대(?!여))", text)
    if any(count not in ("1", "한", "일") for count in counts):
        raise ValueError("이 시연은 품목별 한 개씩 요청할 수 있습니다.")


def mentioned_items(text):
    items = {name for name, aliases in ALIASES.items() if any(alias in text for alias in aliases)}
    if "jetson_box" in items and "본체" not in text and "젯슨보드" not in text:
        items.discard("jetson_unit")
    return items


def voice_item(transcript):
    text = compact(transcript)
    if "반납" not in text or any(term in text for term in ("반납안", "안반납", "반납하지않", "반납하지마", "대여")):
        raise ValueError("반납할 물품과 함께 반납한다고 말씀해 주세요.")
    require_single_quantities(text)
    items = mentioned_items(text)
    if len(items) != 1:
        raise ValueError("반납 물품 하나의 이름을 말씀해 주세요.")
    return next(iter(items))


def transaction_request(transcript, available):
    transcript = transcript.replace("간납", "반납")
    text = compact(transcript)
    intent = re.sub(r"대여(?:했던|받은|중인|한)", "", text)
    returning = any(word in intent for word in ("반납", "돌려줄", "돌려주", "돌려줘", "돌려드"))
    borrowing = any(word in intent for word in ("대여", "빌려", "빌릴", "빌리고"))
    negated = re.search(r"(?:안|못)(?:반납|대여|빌)|(?:반납|대여)(?:안|못|하지않|하지마|하지말)|빌리지않|취소", intent)
    if returning == borrowing or negated:
        raise ValueError("물품 이름과 함께 대여 또는 반납 중 하나를 말씀해 주세요.")
    action = "return" if returning else "borrow"
    require_single_quantities(text)
    weeks = [part for match in WEEK_RANGE.finditer(transcript) for part in match.groups() if part]
    if any(SPOKEN_WEEKS.get(spoken, spoken) not in {"11", "12", "13", "14"} for spoken in weeks):
        raise ValueError("11~14주차 준비물의 대여 또는 반납을 요청하세요.")
    names = mentioned_items(text)
    if names:
        if names - available.keys():
            raise ValueError("시연 목록에서 기준 무게가 설정된 품목을 요청하세요.")
        return action, {name: quantity for name, quantity in available.items() if name in names}
    remaining = compact(WEEK_RANGE.sub("", transcript))
    week_only = weeks and re.fullmatch(r"(?:의|부터|까지)?(?:대여|반납)(?:합니다|할게요|할래요|해주세요|하겠습니다)?", remaining)
    if available and (week_only or any(word in text for word in ("준비물", "전부", "전체", "모두"))):
        return action, available.copy()
    raise ValueError("11~14주차 준비물이나 시연 품목의 이름을 말씀해 주세요.")
