"""Prepare execution facts for the tool-tuned model's plain-text response."""

import re

from .contract import SERVO_OPEN, json_text


REJECTION_REASONS = {
    "request_unresolved": "물품이나 수량을 확인할 수 없음",
    "identity_mismatch": "요청자와 장부의 대여자 정보가 일치하지 않음",
    "no_active_loan": "장부에 미반납 물품이 없음",
    "loan_quantity_exceeded": "요청 수량이 장부의 미반납 수량을 초과함",
    "missing_items": "카메라에서 물품이 부족하게 감지됨",
    "extra_items": "카메라에서 요청 외 물품이나 초과 수량이 감지됨",
    "quantity_mismatch": "카메라에서 확인한 물품이나 수량이 일치하지 않음",
    "weight_reference_missing": "등록된 기준 무게가 없음",
    "weight_unavailable": "저울에서 실측 무게를 수신하지 못함",
    "weight_unstable": "실측 무게가 불안정함",
    "weight_mismatch": "요청 물품의 기준 무게와 실측 무게 불일치",
    "model_error": "판정 모델 오류",
    "ledger_changed": "장부의 미반납 수량이 변경됨",
}
DEVICE_STATES = {
    "confirmed": "확인 완료",
    "acknowledged": "명령 처리 ACK 수신",
    "failed": "명령 처리 오류",
    "no_response": "응답 없음",
    "unconfirmed": "명령 처리 여부 미확인",
    "skipped": "실행 안 함",
}
LEDGER_STATES = {"committed": "장부 기록 완료", "rejected": "거부", "failed": "실패"}
DEVICE_NAMES = {"set_leds": "LED", "set_lcd": "LCD"}
DOOR_STATES = {"open": "열림", "closed": "닫힘", "unknown": "미확인"}

# Static examples show Qwen how to express the recorded door state in plain text.
EXAMPLES = {
    "committed": (
        ("LED 3개 빌려줘.", "대여 장부 기록 완료", "LED 3개", "없음", "열기", "명령 처리 ACK 수신", "open"),
        "LED 3개 대여가 완료됐습니다. 대여함 문이 열렸습니다.",
    ),
    "committed_unconfirmed": (
        ("HDMI 케이블 1개 반납할게.", "반납 장부 기록 완료", "HDMI 케이블 1개", "없음", "열기", "응답 없음", "unknown"),
        "HDMI 케이블 1개 반납이 완료됐습니다. 서보 응답이 없어 문이 열렸는지는 확인하지 못했습니다.",
    ),
    "rejected": (
        ("USB 케이블 하나 대여할게.", "대여 거부", "없음", "실측 무게 불일치", "닫기", "명령 처리 ACK 수신", "closed"),
        "실측 무게가 맞지 않아 대여가 거부됐습니다. 대여함 문은 닫혔습니다.",
    ),
    "rejected_unconfirmed": (
        ("저항 2개 빌려줘.", "대여 거부", "없음", "검출 수량 부족", "닫기", "응답 없음", "unknown"),
        "물품 수량이 부족해 대여가 거부됐습니다. 서보 응답이 없어 문이 닫혔는지는 확인하지 못했습니다.",
    ),
    "failed": (
        ("초음파 센서 2개 반납할게.", "반납 실패", "없음", "장부에 남은 반납 수량 부족", "열기", "실행 안 함", "unknown"),
        "장부에 남은 반납 수량이 부족해 반납을 완료하지 못했습니다. 문 열기 명령은 실행되지 않았습니다.",
    ),
    "door": (
        ("이제 대여함 문 닫아.", "거래 없음", "없음", "없음", "닫기", "명령 처리 ACK 수신", "closed"),
        "대여함 문을 닫았습니다.",
    ),
    "door_unconfirmed": (
        ("보관함 문을 닫아 주세요.", "거래 없음", "없음", "없음", "닫기", "응답 없음", "unknown"),
        "서보 응답이 없어 문이 닫혔는지는 확인하지 못했습니다.",
    ),
}


def observed_facts(command, ledger, items, reason, door, servo, door_state, issues=()):
    facts = [
        f"요청: {command}", f"장부 결과: {ledger}", f"실제 기록 물품: {items}", f"거부나 오류의 사유: {reason}",
        f"대여함 문 명령: {door}", f"Uno 서보 응답: {servo}", f"대여함 문 상태: {DOOR_STATES[door_state]}",
        *issues,
    ]
    return ("[확인된 실행 기록]\n" + "\n".join(facts)
            + "\n\n위 실행 기록으로 사용자에게 말할 안내만 짧은 한국어 문장으로 작성해.")


def guidance_input(result, labels):
    execution = result["execution_results"]
    transaction, devices = execution["transaction"], execution["devices"]
    servo = devices[-1]
    acknowledged = servo["status"] == "acknowledged"
    ledger, items, reason = "거래 없음", "없음", "없음"
    example = "door" if acknowledged else "door_unconfirmed"
    if transaction:
        status = transaction["status"]
        action = "대여" if transaction["arguments"]["action"] == "borrow" else "반납"
        ledger = f"{action} {LEDGER_STATES[status]}"
        example = status
        if status == "committed":
            rows = transaction["return_value"]["arguments"]["processed_items"]
            items = ", ".join(f"{labels.get(row['item'], row['item'])} {row['quantity']}개" for row in rows)
            if not acknowledged:
                example = "committed_unconfirmed"
        elif status == "rejected":
            code = transaction["return_value"]["reason"]
            reason = REJECTION_REASONS.get(code, code)
            if not acknowledged:
                example = "rejected_unconfirmed"
        else:
            reason = transaction.get("error") or "장부 기록 실패"

    issues = [f"{DEVICE_NAMES[call['name']]} 오류: {call['error']}"
              for call in devices[:-1] if call.get("error")]
    if servo.get("error"):
        issues.append(f"서보 오류: {servo['error']}")
    elif servo["status"] == "skipped" and result.get("error") and reason == "없음":
        issues.append(f"장치 실행 오류: {result['error']}")
    facts = observed_facts(result["user_command"], ledger, items, reason,
                           "열기" if servo["arguments"]["angle"] == SERVO_OPEN else "닫기",
                           DEVICE_STATES[servo["status"]], servo["door_state"], issues)
    raw = {
        "user_command": result["user_command"],
        "tool_calls": result["model_output"]["tool_calls"],
        "execution_results": execution,
    }
    example_facts, example_answer = EXAMPLES[example]
    return observed_facts(*example_facts), example_answer, f"{json_text(raw)}\n\n{facts}"


TRADE_COMPLETED = re.compile(
    r"(?:대여|반납|거래)(?:\s*처리)?[이가은는을를]?\s*"
    r"(?:완료(?:됐|되었|했)|성공했|기록(?:됐|되었|했)|(?:됐|되었|했)습니다)"
)
TRADE_FAILED = re.compile(
    r"(?:대여|반납|거래)(?:\s*처리)?[이가은는을를]?\s*(?:거부|실패|완료하지\s*못|완료되지\s*않)"
)
SERVO_CONFIRMED = re.compile(
    r"(?:서보|문\s*(?:열기|닫기))\s*명령[은이을는]?\s*"
    r"(?:처리|전달|실행|확인)(?:됐|되었|했)"
)
DOOR_SUBJECT = r"문[이은을는]?\s*(?:(?:실제로|정상적으로)\s+)?"
DOOR_MOVEMENTS = {
    "open": re.compile(DOOR_SUBJECT + r"(?:(?:열렸|열었|열어\s*드렸)(?:습니다|어요)"
                       r"|열려\s*있(?:습니다|어요)|열림\s*(?:상태)?입니다)"),
    "closed": re.compile(DOOR_SUBJECT + r"(?:(?:닫혔|닫았|닫아\s*드렸)(?:습니다|어요)"
                         r"|닫혀\s*있(?:습니다|어요)|닫힘\s*(?:상태)?입니다)"),
}
DOOR_DID_NOT_MOVE = re.compile(DOOR_SUBJECT + r"(?:열리지|닫히지)\s*않았(?:습니다|어요)")
DOOR_UNCONFIRMED = re.compile(r"문[^.!?\n]*(?:확인하지\s*못|확인할\s*수\s*없|확인되지\s*않|알\s*수\s*없|모르|미확인)")


def verify_guidance(text, execution):
    transaction = execution["transaction"]
    servo = execution["devices"][-1]
    if transaction:
        contradiction = TRADE_FAILED if transaction["status"] == "committed" else TRADE_COMPLETED
        if contradiction.search(text):
            raise ValueError("Qwen 안내가 실제 장부 처리 결과와 일치하지 않습니다.")
    if servo["status"] != "acknowledged" and SERVO_CONFIRMED.search(text):
        raise ValueError("Qwen 안내가 실제 서보 명령 응답과 일치하지 않습니다.")
    door_state = servo["door_state"]
    reported_states = {state for state, movement in DOOR_MOVEMENTS.items() if movement.search(text)}
    unconfirmed = DOOR_UNCONFIRMED.search(text)
    if door_state == "unknown":
        if reported_states or DOOR_DID_NOT_MOVE.search(text) or (servo["status"] != "skipped" and not unconfirmed):
            raise ValueError("Qwen 안내에서 문 상태의 미확인을 설명하지 않았습니다.")
    elif reported_states != {door_state} or unconfirmed or DOOR_DID_NOT_MOVE.search(text):
        raise ValueError("Qwen 안내가 확인된 문 상태와 일치하지 않습니다.")
