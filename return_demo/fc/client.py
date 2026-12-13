"""Call the transaction Qwen and validate its tool-call format."""

import sys
from time import monotonic

from agent import rag
from .commands import return_exclusions, route
from .contract import (
    KIT_SYSTEM_PROMPT, SERVO_CLOSED, SYSTEM_PROMPT, TOOLS,
    item_counts, json_text, normalize_call, normalize_tools,
    read_message_calls, servo_call, tool, tool_output, unpack_tool_call, user_content, validate_transaction_input,
)
from .judge import DECISION_TOOL, DECISION_TOOL_NAME, JUDGMENT_PROMPT, judgment_input, read_decision, requested_counts


def request_model_calls(args, messages, tools=TOOLS, *, named_tool=None, thinking=False):
    tool_choice = "auto"
    if named_tool:
        tool_choice = "required" if len(tools) == 1 else {"type": "function", "function": {"name": named_tool}}
    body = {
        "model": args.transaction_model, "temperature": 0.0, "max_tokens": 512 if named_tool else 896, "stream": False,
        "tools": tools, "tool_choice": tool_choice,
        "parallel_tool_calls": named_tool is None, "chat_template_kwargs": {"enable_thinking": thinking},
        "messages": messages,
    }
    trace = getattr(args, "model_trace", None)
    event = {"request": body}
    started = monotonic()
    try:
        response = rag.request_json(args.transaction_server.rstrip("/") + "/v1/chat/completions", body, timeout=120)
        choice = response["choices"][0]
        message = choice["message"]
        event["response"] = {
            "model": response.get("model"),
            "finish_reason": choice.get("finish_reason"),
            "message": {key: message[key] for key in ("role", "content", "tool_calls") if key in message},
        }
        if response.get("usage"):
            event["response"]["usage"] = response["usage"]
        return read_message_calls(message)
    except (RuntimeError, ValueError, IndexError, KeyError, TypeError) as error:
        event["error"] = str(error)
        raise
    finally:
        if trace is not None:
            event["duration_ms"] = round((monotonic() - started) * 1000)
            trace.append(event)


def request_device_call(args, approved, command=None):
    name = approved["name"]
    properties = {key: {"enum": [value]} for key, value in approved["arguments"].items()}
    calls = request_model_calls(args, [
        {"role": "system", "content": "허용된 인자로 지정된 도구를 한 번 호출하세요."},
        {"role": "user", "content": command if command is not None else json_text(approved["arguments"])},
    ], [tool(name, "검증된 인자로 도구를 호출한다.", properties)], named_tool=name)
    if len(calls) != 1 or unpack_tool_call(calls[0]) != approved:
        raise ValueError(f"Qwen의 {name} 호출이 검증된 인자와 일치하지 않습니다.")
    return calls[0]


def request_direct_verdict(args, payload):
    action, content = judgment_input(payload)
    calls = request_model_calls(args, [
        {"role": "system", "content": JUDGMENT_PROMPT},
        {"role": "user", "content": content},
    ], [DECISION_TOOL], named_tool=DECISION_TOOL_NAME)
    if len(calls) != 1:
        raise ValueError("Qwen이 거래 판정 도구를 한 번 호출해야 합니다.")
    verdict = read_decision(unpack_tool_call(calls[0]), action)
    requested = requested_counts(payload, action)
    if (verdict["name"] == "transaction_success" and requested is not None
            and item_counts(verdict["arguments"]["processed_items"]) != requested):
        raise ValueError("Qwen이 사용자 요청과 다른 품목 또는 수량을 승인했습니다.")
    return verdict


def request_transaction_calls(args, payload):
    container = payload["weight_sensor"].get("container")
    if not payload["RAG_list"] and (not container or return_exclusions(payload["user_command"]) is not None):
        verdict = request_direct_verdict(args, payload)
        calls = tool_output(verdict)["tool_calls"][:1]
    else:
        calls = request_model_calls(args, [
            {"role": "system", "content": KIT_SYSTEM_PROMPT if container else SYSTEM_PROMPT},
            {"role": "user", "content": user_content(payload)},
        ])
        if not calls:
            raise ValueError("Qwen이 거래 판정 도구를 호출하지 않았습니다.")
        verdict = normalize_call(unpack_tool_call(calls[0]))
    for call in calls[1:]:
        function = call.get("function") if isinstance(call, dict) else None
        if isinstance(function, dict) and function.get("name") in ("transaction_success", "transaction_failure"):
            raise ValueError("한 거래에 판정 도구가 여러 번 호출됐습니다.")
    try:
        return normalize_tools(calls)
    except (ValueError, KeyError, TypeError, AttributeError):
        print("Qwen 판정에 맞춰 LED·LCD·서보 도구를 하나씩 호출합니다.", file=sys.stderr)
        device_calls = [request_device_call(args, entry["function"]) for entry in tool_output(verdict)["tool_calls"][1:]]
    return normalize_tools([calls[0], *device_calls])


def decide_with_model(args, payload):
    if isinstance(payload, str):
        if route(payload) != "close_door":
            raise ValueError("단독 장치 명령으로는 문 닫기를 요청하세요.")
    else:
        validate_transaction_input(payload)
    try:
        if isinstance(payload, str):
            call = request_device_call(args, servo_call(SERVO_CLOSED), command=payload)
            return normalize_tools([call])
        return request_transaction_calls(args, payload)
    except (RuntimeError, ValueError, IndexError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"Qwen 함수 호출을 처리할 수 없습니다. {error}") from error
