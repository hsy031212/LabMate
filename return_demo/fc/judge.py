"""Send raw inspection evidence to Qwen and decode its transaction decision."""

from .commands import breadboard_size, direct_items, return_exclusions, route
from .contract import (
    ITEM_ARRAY, LABEL_REASONS, LIST_FIELDS, SUCCESS_REASONS, item_counts, item_list, json_text, normalize_call, tool,
)


DECISION_TOOL = tool("record_transaction_decision", "Approve or reject the inspection from the given evidence.", {
    "decision": {"type": "string", "enum": ["approve", "reject"]},
    "reason": {"type": "string", "enum": ["matched", *LABEL_REASONS]},
    **{field: ITEM_ARRAY for field in LIST_FIELDS},
})
DECISION_TOOL_NAME = DECISION_TOOL["function"]["name"]

JUDGMENT_PROMPT = (
    "Make one LabMate loan decision and call record_transaction_decision. "
    "For returns, check the requested count for each item against this borrower's outstanding count. "
    "If none is outstanding, reject with no_active_loan. If it is positive but less than requested, reject with loan_quantity_exceeded. "
    "For loans (borrow), ignore outstanding and stock counts. "
    "Compare the requested items and counts to the actual detector output. Each camera class entry is one visible unit. "
    "Report missing_items, extra_items, or quantity_mismatch as appropriate. "
    "Check that the scale is stable and that each item has a unit weight reference. "
    "Use weight_unstable for an unstable reading, weight_unavailable for a missing reading, and weight_reference_missing for a missing reference. "
    "Calculate the expected total yourself by multiplying each reference unit weight by the requested count and adding them. "
    "Add tolerances in the same way. The scale measurement must be within the resulting range. "
    "For breadboards, large uses the normal reference, and medium and small use the matching size entry. "
    "For a size the user did not specify, use a size combination consistent with the visible quantity and mass. "
    "If an empty kit box is on the scale, include its weight and tolerance once. The box is packaging. "
    "The loaded_kit_box weight already includes its box. "
    "Example: 2 units at 8 g each with 1 g tolerance each have an expected total of 16 g and a total tolerance of 2 g. "
    "16.3 g is in range and 40 g is out of range. Report weight_mismatch for out-of-range weight. "
    "Approve with reason matched and the requested items when every check fits. "
    "A rejection has empty processed_items. Use the listed reason codes."
)


def requested_counts(payload, action):
    command = payload["user_command"]
    if payload["RAG_list"]:
        return item_counts(payload["RAG_list"])
    excluded = return_exclusions(command) if action == "return" else None
    if excluded is None:
        return direct_items(command, action) or None
    return item_counts([item for loan in payload["loan_db"] for item in loan["items"]
                        if item["item"] not in excluded])


def judgment_input(payload):
    command = payload["user_command"]
    action = route(command)
    requested = requested_counts(payload, action)
    loans = [item for loan in payload["loan_db"] for item in loan["items"]]
    data = {
        "action": action,
        "user_command": command,
        "requested_items": item_list(requested) if requested is not None else [],
        "camera_ids": [box["name"] for box in payload["yolo"]],
        "scale": payload["weight_sensor"],
        "reference_unit_weights": payload["weight_db"],
        "outstanding_loan_items": loans,
    }
    if size := breadboard_size(command):
        data["requested_breadboard_size"] = size
    return action, json_text(data)


def read_decision(call, action):
    if call["name"] != DECISION_TOOL_NAME or not isinstance(call["arguments"], dict):
        raise ValueError("Qwen이 거래 판정 형식과 일치하는 결과를 반환하지 않았습니다.")
    args = call["arguments"]
    if set(args) != {"decision", "reason", *LIST_FIELDS}:
        raise ValueError("Qwen 거래 판정의 필드를 확인하세요.")
    fields = {field: args[field] for field in LIST_FIELDS}
    if args["decision"] == "approve" and args["reason"] == "matched":
        name, reason = "transaction_success", SUCCESS_REASONS[action]
    elif args["decision"] == "reject" and args["reason"] in LABEL_REASONS:
        name, reason = "transaction_failure", args["reason"]
    else:
        raise ValueError("Qwen 거래 판정과 판정 이유가 일치하지 않습니다.")
    return normalize_call({"name": name, "arguments": {"action": action, **fields, "reason": reason}})
