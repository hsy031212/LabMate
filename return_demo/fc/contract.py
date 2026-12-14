"""The tool contract and parsing used by the trained Qwen transaction model."""

from collections import Counter
import json
import math
import re

from .commands import WEEK, direct_items, route


ACTIONS = ("borrow", "return")
EMPTY_KIT_BOX = "empty_kit_box"
MODEL_INPUT_FIELDS = ("user_command", "yolo", "weight_sensor", "weight_db", "RAG_list", "loan_db")
INPUT_FIELDS = {*MODEL_INPUT_FIELDS, "user"}
UNO_NAME = re.compile(r"(?<!\w)(?:아두이노[ \t]+)?우노(?=[을를은는]?\b)")
LIST_FIELDS = ("processed_items", "missing_items", "extra_items")
SUCCESS_REASONS = {
    "borrow": "items_and_weight_match",
    "return": "items_weight_and_loan_match",
}
LABEL_REASONS = (
    "request_unresolved", "identity_mismatch", "no_active_loan", "loan_quantity_exceeded",
    "missing_items", "extra_items", "quantity_mismatch", "weight_reference_missing",
    "weight_unavailable", "weight_unstable", "weight_mismatch",
)
REASONS = (*LABEL_REASONS, "model_error", "ledger_changed")
LCD_WIDTH = 16
LCD_MAX_PAGES = 24
LED_STATES = ("on", "off")
SERVO_CLOSED = 0
SERVO_OPEN = 90
LCD_MODEL_RULES = (
    'Call set_lcd with the exact English line1 for your decision: borrow + transaction_success = "Loan Approved"; '
    'borrow + transaction_failure = "Loan Denied"; return + transaction_success = "Return Approved"; '
    'return + transaction_failure = "Return Denied". On success, write each English item label and its own quantity '
    'in line2_pages as ASCII item*quantity (e.g. ["Servo*2", "USB Cable*1"]), up to 16 characters per page. '
    'On failure, use an empty line2_pages array.'
)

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
DOOR_PROMPT = "LabMate 대여함의 문을 닫는다. set_servo를 angle=0으로 한 번 호출한다."
DOOR_TOOL = tool("set_servo", "대여함 문을 닫는다.", {"angle": {"type": "integer", "enum": [SERVO_CLOSED]}})
SYSTEM_PROMPT = (
    "LabMate 대여함이다. 판정 함수, set_leds, set_lcd, set_servo 순으로 호출한다. "
    "user_command에서 대여는 borrow, 반납은 return이다. 품목은 ID로 쓴다. "
    "주차 명령은 RAG_list를 쓰고 직접 명령은 품목과 수량을 문장에서 읽는다. "
    "음성 전사에서 발음이 비슷한 품목명과 붙거나 갈라진 띄어쓰기를 해석한다. "
    "쉼표 없이 이어진 품목도 각각 읽는다. 하나·둘·셋은 수량이고 수량 생략은 1개다. "
    "젯슨은 jetson_unit이며 원박스·상자까지 말하면 jetson_box다. "
    "품목을 알아낼 수 없으면 검출 물품을 요청 품목으로 추정하지 않는다. "
    "전부·모두·다 반납은 loan_db의 모든 items를 품목별로 합산한 수량을 요청으로 삼는다. "
    "미반납 장부는 해당 사용자 기록이다. 대여에서는 장부를 무시한다. "
    "yolo 박스의 name 하나를 1개로 센다. empty_kit_box 표시가 있으면 빈 상자를 품목 수에서 뺀다. "
    "요청보다 적게 검출된 수는 missing_items, 많이 검출된 수는 extra_items에 넣는다. "
    "실패 우선순위는 다음과 같다. "
    "요청 불명은 request_unresolved다. 이때 품목 목록은 모두 빈 배열이다. "
    "반납 장부가 비면 no_active_loan이다. 전부 반납에서 장부가 비면 품목 목록도 비운다. "
    "요청이 장부 수량을 초과하면 loan_quantity_exceeded다. extra_items는 검출 초과와 장부 초과 중 품목별 큰 값이다. "
    "검출 부족과 초과가 모두 있으면 quantity_mismatch, 부족만 있으면 missing_items, 초과만 있으면 extra_items다. "
    "기준값 누락은 weight_reference_missing, 불안정은 weight_unstable, 무게 미수신은 weight_unavailable이다. "
    "weight_db에서 단품 무게×수량과 허용오차×수량을 각각 더한다. 실측이 합계±허용오차를 벗어나면 weight_mismatch다. "
    "브레드보드는 large=기본, medium·small=sizes다. 크기 미지정 시 가능한 크기 조합을 모두 고려한다. "
    "empty_kit_box는 무게와 허용오차를 한 번 더한다. loaded_kit_box의 기준은 상자를 이미 포함한다. "
    "성공은 transaction_success, processed_items=요청, 나머지 목록=[]이다. "
    "성공 reason은 borrow=items_and_weight_match, return=items_weight_and_loan_match다. "
    "실패는 transaction_failure, processed_items=[]이다. "
    "성공은 초록 on/빨강 off/90도, 실패는 초록 off/빨강 on/0도다. "
    + LCD_MODEL_RULES
)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def user_content(payload):
    return payload if isinstance(payload, str) else json_text(payload)


def loan_items_only(loans):
    return [{"items": loan["items"]} for loan in loans]


def transaction_model_input(payload):
    """Project a server transaction to the notebook's six model input fields."""
    return {
        **{field: payload[field] for field in MODEL_INPUT_FIELDS},
        "user_command": UNO_NAME.sub("아두이노 우노", payload["user_command"]),
        "yolo": [{key: box[key] for key in ("name", "class", "confidence", "box") if key in box}
                 for box in payload["yolo"]],
        "weight_sensor": {key: payload["weight_sensor"][key] for key in ("status", "grams", "container")
                          if key in payload["weight_sensor"]},
        "loan_db": loan_items_only(payload["loan_db"]),
    }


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
    for field in LIST_FIELDS:
        counts = item_counts(args[field])
        if len(counts) != len(args[field]):
            raise ValueError("같은 품목이 함수 인자에 중복됐습니다.")
    return {"name": name, "arguments": args}


def unpack_tool_call(call):
    if not isinstance(call, dict) or call.get("type", "function") != "function":
        raise ValueError("도구 호출 형식을 확인하세요.")
    function = call["function"]
    args = function.get("arguments")
    if isinstance(args, str):
        args = json.loads(args)
    return {"name": function.get("name"), "arguments": args}



def valid_lcd_line(line):
    return (isinstance(line, str) and line == line.lstrip() and 1 <= len(line) <= LCD_WIDTH
            and re.fullmatch(LCD_LINE["pattern"], line) is not None)


def validate_device_call(call, expected_name, verdict=None):
    if call["name"] != expected_name or not isinstance(call["arguments"], dict):
        raise ValueError(f"Qwen의 {expected_name} 함수 이름 또는 인자를 확인하세요.")
    args = call["arguments"]
    approved = verdict is not None and verdict["name"] == "transaction_success"
    if expected_name == "set_leds":
        valid = set(args) == {"green", "red"} and all(value in LED_STATES for value in args.values())
    elif expected_name == "set_servo":
        valid = (set(args) == {"angle"} and type(args["angle"]) is int
                 and args["angle"] == (SERVO_OPEN if approved else SERVO_CLOSED))
    elif expected_name == "set_lcd":
        pages = args.get("line2_pages")
        valid = (set(args) == {"line1", "line2_pages"} and valid_lcd_line(args["line1"])
                 and isinstance(pages, list) and len(pages) <= LCD_MAX_PAGES and all(map(valid_lcd_line, pages)))
    else:
        raise ValueError("지원하지 않는 장치 호출입니다.")
    if not valid:
        raise ValueError(f"Qwen의 {expected_name} 인자가 거래 판정 또는 장치 형식과 일치하지 않습니다.")
    return call


def normalize_tools(calls):
    if not isinstance(calls, list) or len(calls) not in (1, 4):
        raise ValueError("거래는 판정·LED·LCD·서보 호출, 단독 문 닫기는 서보 호출이 필요합니다.")
    functions = [unpack_tool_call(call) for call in calls]
    if len(functions) == 1:
        validate_device_call(functions[0], "set_servo")
    else:
        functions[0] = verdict = normalize_call(functions[0])
        for call, name in zip(functions[1:], ("set_leds", "set_lcd", "set_servo")):
            validate_device_call(call, name, verdict)
    return {"tool_calls": [{"type": "function", "function": function} for function in functions]}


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
