"""The tool contract and parsing used by the trained Qwen transaction model."""

from collections import Counter
import json
import math
import re
import unicodedata

from .commands import WEEK, direct_items, route


ACTIONS = ("borrow", "return")
EMPTY_KIT_BOX = "empty_kit_box"
INPUT_FIELDS = {"user_command", "yolo", "weight_sensor", "weight_db", "RAG_list", "loan_db", "user"}
LIST_FIELDS = ("processed_items", "missing_items", "extra_items")
SUCCESS_REASONS = {
    "borrow": "items_and_weight_match",
    "return": "items_weight_and_loan_match",
}
LABEL_REASONS = {
    "request_unresolved": "NO ITEM LIST",
    "identity_mismatch": "CHECK GROUP ID",
    "no_active_loan": "NO ACTIVE LOAN",
    "loan_quantity_exceeded": "OVER LOAN QTY",
    "missing_items": "MISSING ITEMS",
    "extra_items": "EXTRA ITEMS",
    "quantity_mismatch": "QTY MISMATCH",
    "weight_reference_missing": "NO WEIGHT REF",
    "weight_unavailable": "NO SCALE DATA",
    "weight_unstable": "SCALE UNSTABLE",
    "weight_mismatch": "WEIGHT MISMATCH",
}
REASONS = {
    **LABEL_REASONS,
    "model_error": "MODEL ERROR",
    "ledger_changed": "LEDGER CHANGED",
}
LCD_WIDTH = 16
LCD_MAX_PAGES = 24
LED_STATES = ("on", "off")
SERVO_CLOSED = 0
SERVO_OPEN = 90
LCD_SUCCESS = {"borrow": "BORROW OK", "return": "RETURN OK"}
LCD_ITEMS = {
    "arduino_uno": "Arduino Uno", "arduino_nano": "Arduino Nano", "breadboard": "Breadboard",
    "servo": "Servo", "ultrasonic": "Ultrasonic", "jetson_box": "Jetson Box", "jetson_unit": "Jetson Unit",
    "loaded_kit_box": "Parts Kit", "usb_cable": "USB Cable", "hdmi_cable": "HDMI Cable",
    "led": "LED", "resistor": "Resistor", "jumper_wire": "Jumper Wire", "ldr": "Light Sensor",
}

ITEM_ARRAY = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"item": {"type": "string"}, "quantity": {"type": "integer", "minimum": 1}},
        "required": ["item", "quantity"],
        "additionalProperties": False,
    },
}
BASE_PROPERTIES = {"action": {"type": "string", "enum": list(ACTIONS)},
                   **{field: ITEM_ARRAY for field in LIST_FIELDS}}
LED_STATE = {"type": "string", "enum": list(LED_STATES)}
LCD_LINE = {"type": "string", "minLength": 1, "maxLength": LCD_WIDTH, "pattern": "^[ -~]+$"}


def tool(name, description, properties):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(properties),
                           "additionalProperties": False},
        },
    }


TOOLS = [
    tool("transaction_success", "대여 또는 반납을 승인하고 reason에 통과한 검사 근거를 넣는다.",
         {**BASE_PROPERTIES, "reason": {"type": "string", "enum": list(SUCCESS_REASONS.values())}}),
    tool("transaction_failure", "대여 또는 반납을 거절하고 reason에 실패 이유를 넣는다.",
         {**BASE_PROPERTIES, "reason": {"type": "string", "enum": list(LABEL_REASONS)}}),
    tool("set_leds", "Arduino의 초록 D7과 빨강 D6을 각각 on 또는 off로 설정한다.",
         {"green": LED_STATE, "red": LED_STATE}),
    tool("set_lcd", "16×2 I2C LCD의 첫 줄과 순환할 둘째 줄을 설정한다.",
         {"line1": LCD_LINE, "line2_pages": {"type": "array", "items": LCD_LINE, "maxItems": LCD_MAX_PAGES}}),
    tool("set_servo", "대여함 문 서보모터를 움직인다. 0도는 닫힘, 90도는 열림이다.",
         {"angle": {"type": "integer", "enum": [SERVO_CLOSED, SERVO_OPEN]}}),
]
SYSTEM_PROMPT = (
    "너는 LabMate 대여함 제어기다. '문 닫아줘' 같은 단독 문 닫기 요청에는 set_servo를 angle=0으로 한 번 호출한다. "
    "대여·반납 JSON에는 판정 함수 하나, set_leds, set_lcd, set_servo 순서로 도구 네 개를 호출한다. "
    "user_command에서 대여는 borrow, 반납은 return으로 판정하여 출력 action에 넣는다. "
    "품목은 ID로 쓰고 안내 문장은 쓰지 않는다. "
    "주차 대여·반납에서는 RAG_list가 요청 품목과 수량이다. "
    "직접 명령의 RAG_list는 빈 배열이고 user_command에서 품목과 수량을 읽는다. "
    "아두이노는 arduino_uno, 서보모터는 servo, 브레드보드는 breadboard, 초음파 센서는 ultrasonic이다. "
    "수량 생략 시 1개이고, '두 개'는 2개다. "
    "yolo의 박스 하나를 같은 name 품목 한 개로 센다. 가린 물품을 무게만으로 검출했다고 판단하지 않는다. "
    "weight_db는 단품 기준 무게 표다. 대여의 실제 검출과 초과 품목은 yolo의 name과 박스 수에서 읽는다. "
    "weight_sensor.container가 empty_kit_box이면 저울에 부품과 함께 빈 키트 상자 하나가 있다. "
    "이때 빈 상자는 포장재이며, 카메라 검출 및 거래 품목 집계에서 제외한다. "
    "요청 대비 부족분은 missing_items, 초과분은 extra_items에 수량과 함께 담는다. "
    "시연 대여는 전체 재고나 기존 대여 건수에 관계없이 품목·수량과 무게로 검수한다. "
    "loan_db는 반납에 사용하며, user의 조 번호·대표자 이름·학번이 일치하는 품목별 미반납 수량을 담는다. "
    "아래 순서에서 처음 해당하는 실패 이유를 고른다. "
    "요청 물품을 정할 수 없으면 missing_items와 extra_items를 비우고 request_unresolved, "
    "사용자 정보가 올바르지 않으면 identity_mismatch, "
    "action이 return인 경우에만 장부를 확인한다. 반납 기록이 없으면 no_active_loan, "
    "요청 반납량이 보유량보다 많으면 loan_quantity_exceeded다. "
    "이 마지막 경우 extra_items에는 카메라 초과량과 장부 대비 요청 초과량 중 품목별 큰 값을 넣는다. "
    "다음은 카메라 기준 부족과 초과가 동시에 있으면 quantity_mismatch, 부족만 있으면 missing_items, "
    "초과만 있으면 extra_items다. 품목의 무게 기준 누락은 weight_reference_missing, "
    "센서 상태가 unstable이면 weight_unstable, 그 외 안정 무게를 얻지 못하면 weight_unavailable이다. "
    "각 요청 품목 수량만큼 weight_db의 unit_weight_g를 더하고 허용오차 tolerance_g도 같은 방식으로 직접 더한다. "
    "대형 브레드보드는 breadboard의 기본 기준을 쓰고, 중형과 소형은 sizes의 medium과 small 기준을 쓴다. "
    "크기를 지정하지 않은 경우 요청 수량으로 가능한 크기 조합을 고려한다. "
    "empty_kit_box가 표시되면 해당 상자의 기준 무게와 허용오차를 합계에 각각 한 번 더한다. "
    "요청 품목이 loaded_kit_box이면 기준에 상자가 이미 포함되어 있으므로 추가하지 않는다. "
    "직접 계산한 기준 합계와 실측값 weight_sensor.grams를 비교해 허용오차 합을 벗어나면 weight_mismatch다. "
    "모든 조건을 통과하면 transaction_success를 호출하고 processed_items는 요청한 품목과 수량, "
    "missing_items와 extra_items는 빈 배열로 둔다. "
    "대여 성공 이유는 품목과 무게가 일치한 items_and_weight_match, "
    "반납 성공 이유는 품목·무게·미반납 장부가 일치한 items_weight_and_loan_match다. "
    "실패 시 transaction_failure를 호출하고 processed_items는 빈 배열로 둔다. "
    "두 판정 함수 모두 reason에 해당 판정 이유를 넣는다. "
    "set_leds는 성공 시 green=on red=off, 실패 시 green=off red=on이다. "
    "set_servo는 거래 성공 시 angle=90, 실패 시 angle=0이다. "
    "set_lcd의 line1은 대여 성공 BORROW OK, 반납 성공 RETURN OK다. "
    "실패 line1은 다음 reason에 대응하는 문구다. "
    + "; ".join(f"{key}={title}" for key, title in LABEL_REASONS.items()) + ". "
    "line2_pages는 성공 시 처리 품목의 LCD 이름 x수량이다. 실패 시 부족 품목 앞에 -, 초과 품목 앞에 +를 붙인다. "
    "부족 페이지가 초과 페이지보다 먼저이고 각 목록은 품목 ID 순이다. 해당 품목이 없으면 빈 배열이다. "
    "LCD 이름은 " + "; ".join(f"{key}={label}" for key, label in LCD_ITEMS.items()) + ". "
    "그 외 영문 ID는 밑줄을 공백으로 바꾸고 단어 첫 글자를 대문자로 쓴다. "
    "한 줄은 ASCII 16자 이내이며 품목명이 길면 접두사와 수량을 남겨 두고 품목명 끝을 자른다."
)

SINGLE_ITEM_BORROW_PROMPT = (
    "You directly decide a LabMate loan. Interpret the user command. Count each camera name as one actual item. "
    "Compare the item count to the request, then compare the actual scale reading in grams to the reference mass plus or minus its tolerance. "
    "Numeric reasoning example: for a 20 g reference and 2 g tolerance, a scale reading of 200 g is far too heavy (weight_mismatch) "
    "and 21 g is within tolerance. Only approve if the requested items are visible in exactly the requested quantities and their weight also matches. "
    "For a weight mismatch, set all three item lists empty; only report extra_items from excess actual camera detections. "
    "Return action=borrow, reason=items_and_weight_match for success or the failure reason for rejection. "
)


KIT_SYSTEM_PROMPT = (
    "LabMate에서 사용자 명령과 카메라 검출, HX711 실측을 검수한다. 대여는 borrow이고 반납은 return이다. "
    "user_command의 품목과 수량이 yolo의 이름별 박스 수와 일치하는지 확인한다. "
    "대여 초과 품목은 yolo에서 찾고 weight_db는 무게 기준으로 사용한다. "
    "키트가 표시되면 weight_db[weight_sensor.container]의 상자 무게부터 시작해 각 품목의 unit_weight_g를 수량만큼 더한다. "
    "대형 breadboard는 기본 기준을 쓰고 중형과 소형은 sizes의 medium과 small 기준을 쓴다. "
    "실측 weight_sensor.grams와의 차이가 상자 및 품목 tolerance_g의 합 이내면 무게가 적합하다. "
    "대여는 loan_db가 비어 있어도 가능하고, 반납은 해당 사용자의 품목별 미반납 수량 이내에서 받는다. "
    "보이는 품목과 무게가 일치하면 transaction_success를 호출한다. processed_items에는 승인 품목의 ID와 수량을 넣는다. "
    "상자는 포장재다. 상자 검출을 요구하거나 대여 품목에 포함하지 않는다. 완제품 loaded_kit_box에는 상자 무게가 이미 포함된다. "
    "대여 성공 reason은 items_and_weight_match, 반납 성공은 items_weight_and_loan_match다. "
    "불일치는 transaction_failure와 그 이유를 반환한다. 다른 장치 호출은 가능하면 이어서 반환한다."
)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def user_content(payload):
    return payload if isinstance(payload, str) else json_text(payload)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def item_counts(items):
    if not isinstance(items, list):
        raise ValueError("물품 목록은 배열이어야 합니다.")
    counts = Counter()
    for row in items:
        if (not isinstance(row, dict) or set(row) != {"item", "quantity"}
                or not isinstance(row["item"], str) or not row["item"].strip()
                or type(row["quantity"]) is not int or row["quantity"] < 1):
            raise ValueError("물품 항목에 item과 양의 정수 quantity를 입력하세요.")
        counts[row["item"]] += row["quantity"]
    return counts


def item_list(counts):
    return [{"item": item, "quantity": n} for item, n in sorted(counts.items()) if n > 0]


def resolve_request(command, rag_list):
    action = route(command) if isinstance(command, str) else None
    if action not in ACTIONS:
        raise ValueError("user_command에 대여 또는 반납 명령을 입력하세요.")
    rag_items = item_counts(rag_list)
    if WEEK.search(command):
        return action, rag_items
    if rag_items:
        raise ValueError("직접 물품 명령의 RAG_list에는 빈 배열을 입력하세요.")
    return action, direct_items(command, action)


def borrower_key(person):
    if not isinstance(person, dict):
        return None
    group, name, student_id = (person.get(k) for k in ("group_number", "representative_name", "student_id"))
    if (type(group) is not int or group < 1 or not isinstance(name, str) or not name.strip()
            or not isinstance(student_id, str) or not student_id.strip()):
        return None
    return group, name.strip(), student_id.strip()


def validate_detections(yolo):
    if not isinstance(yolo, list):
        raise ValueError("YOLO 검출 목록은 배열이어야 합니다.")
    for detection in yolo:
        if not isinstance(detection, dict):
            raise ValueError("YOLO 항목은 객체여야 합니다.")
        name, confidence = detection.get("name"), detection.get("confidence")
        if not isinstance(name, str) or not name.strip() or not finite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("YOLO name과 0~1 confidence를 확인하세요.")


def validate_transaction_input(payload):
    """Validate the input shape and the user's loan records."""
    if not isinstance(payload, dict) or set(payload) != INPUT_FIELDS:
        raise ValueError("대여·반납 입력 JSON의 필드를 확인하세요.")
    command = payload["user_command"]
    if not isinstance(command, str) or not command.strip():
        raise ValueError("user_command에 명령을 입력하세요.")
    if not isinstance(payload["weight_db"], dict) or not isinstance(payload["weight_sensor"], dict):
        raise ValueError("기준 무게와 저울 측정값은 객체여야 합니다.")
    if payload["weight_sensor"].get("container") not in (None, EMPTY_KIT_BOX):
        raise ValueError("키트 상자 표시를 확인하세요.")
    item_counts(payload["RAG_list"])
    validate_detections(payload["yolo"])
    identity = borrower_key(payload["user"])
    if not isinstance(payload["loan_db"], list):
        raise ValueError("loan_db는 배열이어야 합니다.")
    for row in payload["loan_db"]:
        if identity is None or borrower_key(row) != identity:
            raise ValueError("loan_db에는 요청 사용자와 일치하는 기록만 입력하세요.")
        item_counts(row["items"])


def normalize_call(call):
    name = call.get("name")
    args = call.get("arguments")
    if isinstance(args, str):
        args = json.loads(args)
    if (name not in {"transaction_success", "transaction_failure"} or not isinstance(args, dict)
            or set(args) != set(BASE_PROPERTIES) | {"reason"} or args["action"] not in ACTIONS):
        raise ValueError("지원하는 대여·반납 함수와 인자를 확인하세요.")
    reason = args["reason"]
    if name == "transaction_success":
        if (reason != SUCCESS_REASONS[args["action"]] or not args["processed_items"]
                or args["missing_items"] or args["extra_items"]):
            raise ValueError("성공 함수의 인자가 일치하지 않습니다.")
    elif not isinstance(reason, str) or reason not in REASONS or args["processed_items"]:
        raise ValueError("실패 함수의 인자가 일치하지 않습니다.")
    normalized = dict(args)
    for field in LIST_FIELDS:
        counts = item_counts(args[field])
        if len(counts) != len(args[field]):
            raise ValueError("같은 품목이 함수 인자에 중복됐습니다.")
        normalized[field] = item_list(counts)
    return {"name": name, "arguments": normalized}


def display_lines(call):
    args = call["arguments"]
    title = LCD_SUCCESS[args["action"]] if call["name"] == "transaction_success" else REASONS[args["reason"]]
    pages = []
    for prefix, field in (("", "processed_items"), ("-", "missing_items"), ("+", "extra_items")):
        for row in args[field]:
            item, n = row["item"], row["quantity"]
            raw = LCD_ITEMS.get(item, item.replace("_", " ").title())
            raw = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii").strip()
            label = "".join(ch for ch in raw if " " <= ch <= "~").strip() or f"Item {len(pages) + 1}"
            suffix = f" x{n}"
            room = LCD_WIDTH - len(prefix) - len(suffix)
            pages.append(prefix + (label[:room] + suffix if room > 0 else "QTY IN JSON"))
    if len(pages) > LCD_MAX_PAGES:
        last = LCD_MAX_PAGES - 1
        pages = pages[:last] + [f"+{len(pages) - last} SEE JSON"]
    return title, pages


def servo_call(angle):
    return {"name": "set_servo", "arguments": {"angle": angle}}


def wrap_calls(*functions):
    return {"tool_calls": [{"type": "function", "function": fn} for fn in functions]}


def tool_output(verdict):
    success = verdict["name"] == "transaction_success"
    title, pages = display_lines(verdict)
    return wrap_calls(
        verdict,
        {"name": "set_leds", "arguments": {"green": "on" if success else "off", "red": "off" if success else "on"}},
        {"name": "set_lcd", "arguments": {"line1": title, "line2_pages": pages}},
        servo_call(SERVO_OPEN if success else SERVO_CLOSED),
    )


def unpack_tool_call(call):
    if not isinstance(call, dict) or call.get("type", "function") != "function":
        raise ValueError("도구 호출 형식을 확인하세요.")
    function = call["function"]
    args = function.get("arguments")
    if isinstance(args, str):
        args = json.loads(args)
    return {"name": function.get("name"), "arguments": args}


def normalize_tools(calls):
    if (not isinstance(calls, list) or len(calls) not in (1, 4)
            or any(not isinstance(call, dict) or call.get("type", "function") != "function" for call in calls)):
        raise ValueError("거래는 판정·LED·LCD·서보 호출, 단독 문 닫기는 서보 호출이 필요합니다.")
    first_device = 0 if len(calls) == 1 else 1
    if first_device == 0:
        expected = wrap_calls(servo_call(SERVO_CLOSED))
    else:
        expected = tool_output(normalize_call(calls[0]["function"]))
    for incoming, canonical in zip(calls[first_device:], expected["tool_calls"][first_device:]):
        function = unpack_tool_call(incoming)
        args = function["arguments"]
        if function["name"] == "set_servo" and (not isinstance(args, dict) or type(args.get("angle")) is not int):
            raise ValueError("서보모터 angle은 정수여야 합니다.")
        if function != canonical["function"]:
            raise ValueError("장치 제어 호출이 요청 또는 판정과 일치하지 않습니다.")
    return expected


def read_text_calls(text):
    """Read Qwen3 tool calls from decoded assistant tokens."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    for end_token in ("<|im_end|>", "<|endoftext|>"):
        if cleaned.endswith(end_token):
            cleaned = cleaned.removesuffix(end_token).strip()
    pattern = re.compile(r"\s*<tool_call>\s*(.*?)\s*</tool_call>", re.S)
    calls, index = [], 0
    while match := pattern.match(cleaned, index):
        calls.append({"type": "function", "function": json.loads(match[1])})
        index = match.end()
    if cleaned[index:].strip():
        raise ValueError("Qwen 응답에서 도구 호출 형식을 확인하세요.")
    return calls


def read_message_calls(message):
    return message.get("tool_calls") or read_text_calls(message.get("content") or "")


def parse_message(message):
    return normalize_tools(read_message_calls(message))
