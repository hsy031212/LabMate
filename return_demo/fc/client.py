"""Request Qwen tool calls and user-facing text in separate model calls."""

from time import monotonic

from agent import rag
from .commands import route
from .contract import (
    DOOR_PROMPT, DOOR_TOOL, SYSTEM_PROMPT, TOOLS, normalize_tools, read_message_calls,
    transaction_model_input, user_content, validate_transaction_input,
)
from .guidance import guidance_input, verify_guidance


GUIDANCE_PROMPT = (
    "너는 LabMate의 사용자 안내 도우미다. 원래 요청과 실제 실행 결과를 보고 짧고 자연스러운 한국어로 안내하라. "
    "대여·반납의 처리 결과와 장치 동작 결과를 구분하라. 성공이 확인된 동작만 완료됐다고 말하라. "
    "거부나 오류의 사유가 결과에 있으면 그 사유를 설명하라. 응답이 없거나 확인할 수 없는 동작은 확인되지 않았다고 안내하라."
)


def complete_tool_calls(server, body, *, timeout):
    # The standard chat endpoint ends this model's reply after the first tool.
    # Generate from the model's own chat template to retain the full learned sequence.
    prompt = rag.request_json(server + "/apply-template", body, timeout=timeout)["prompt"]
    response = rag.request_json(server + "/completion", {
        "model": body["model"], "prompt": prompt, "temperature": body["temperature"],
        "n_predict": body["max_tokens"], "stream": False, "stop": ["<|im_end|>"],
    }, timeout=timeout)
    return {
        "model": body["model"],
        "choices": [{"message": {"role": "assistant", "content": response["content"]},
                     "finish_reason": "length" if response.get("stop_type") == "limit" else "stop"}],
        "usage": {"prompt_tokens": response.get("tokens_evaluated"),
                  "completion_tokens": response.get("tokens_predicted")},
    }


def request_model_calls(args, messages, tools=TOOLS, *, stage="decision"):
    body = {
        "model": args.transaction_model, "temperature": 0.0, "max_tokens": 896, "stream": False,
        "tools": tools, "tool_choice": "auto", "parallel_tool_calls": True,
        "chat_template_kwargs": {"enable_thinking": False}, "messages": messages,
    }
    response = traced_chat(args, args.transaction_server.rstrip("/"), body, stage=stage,
                           timeout=120, complete=complete_tool_calls)
    return read_message_calls(response["choices"][0]["message"])


def traced_chat(args, url, body, *, stage, timeout=180, complete=None):
    trace = getattr(args, "model_trace", None)
    event = {"stage": stage, "request": body}
    started = monotonic()
    try:
        response = (complete or rag.request_json)(url, body, timeout=timeout)
        choice = response["choices"][0]
        message = choice["message"]
        event["response"] = {
            "model": response.get("model"),
            "finish_reason": choice.get("finish_reason"),
            "message": {key: message[key] for key in ("role", "content", "tool_calls") if key in message},
        }
        if response.get("usage"):
            event["response"]["usage"] = response["usage"]
        return response
    except (RuntimeError, ValueError, IndexError, KeyError, TypeError) as error:
        event["error"] = str(error)
        raise
    finally:
        if trace is not None:
            event["duration_ms"] = round((monotonic() - started) * 1000)
            trace.append(event)


def decide_with_model(args, payload):
    closing = isinstance(payload, str)
    if closing:
        if route(payload) != "close_door":
            raise ValueError("단독 장치 명령으로는 문 닫기를 요청하세요.")
        prompt, content, tools, stage = DOOR_PROMPT, payload, [DOOR_TOOL], "close_door"
    else:
        validate_transaction_input(payload)
        prompt, content, tools, stage = SYSTEM_PROMPT, transaction_model_input(payload), TOOLS, "decision"
    try:
        calls = request_model_calls(args, [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_content(content)},
        ], tools, stage=stage)
        if len(calls) != (1 if closing else 4):
            expected = "서보" if closing else "판정·LED·LCD·서보"
            raise ValueError(f"Qwen이 함수 {len(calls)}개를 반환했습니다. 필요한 호출은 {expected}입니다.")
        return normalize_tools(calls)
    except (RuntimeError, ValueError, IndexError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"Qwen 함수 호출을 처리할 수 없습니다. {error}") from error


def request_guidance(args, result, item_labels):
    example, example_answer, content = guidance_input(result, item_labels)
    body = {
        "model": args.transaction_model, "temperature": 0.0, "max_tokens": 256, "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [
            {"role": "system", "content": GUIDANCE_PROMPT},
            {"role": "user", "content": example},
            {"role": "assistant", "content": example_answer},
            {"role": "user", "content": content},
        ],
    }
    response = traced_chat(args, args.transaction_server.rstrip("/") + "/v1/chat/completions",
                           body, stage="guidance", timeout=25)
    choice = response["choices"][0]
    message = choice["message"]
    answer = message.get("content")
    if (message.get("tool_calls") or not isinstance(answer, str) or not answer.strip()
            or answer.lstrip().startswith(("{", "[", "<", "```")) or choice.get("finish_reason") == "length"):
        raise ValueError("Qwen 안내 응답을 확인할 수 없습니다.")
    verify_guidance(answer, result["execution_results"])
    return answer.strip()
