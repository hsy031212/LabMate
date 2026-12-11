"""Validate and combine LabMate function-calling examples without mixing evaluation splits."""

import argparse
import json
from pathlib import Path
import unicodedata


HERE = Path(__file__).resolve().parent
EVAL = HERE.parents[1] / "evaluation/labmate_jetson/runner"
CONTRACT = json.loads((EVAL / "labmate_tool_schema.json").read_text(encoding="utf-8"))
SYSTEM_PROMPT, TOOLS = CONTRACT["system_prompt"], CONTRACT["tools"]
FUNCTIONS = {tool["function"]["name"]: tool["function"]["parameters"] for tool in TOOLS}


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    row = json.loads(line)
                except ValueError as exc:
                    raise ValueError(f"{path}:{line_number}: 잘못된 JSON") from exc
                yield line_number, row


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def normalize(text):
    if isinstance(text, str):
        return " ".join(unicodedata.normalize("NFC", text).split())
    if isinstance(text, list):
        return [normalize(value) for value in text]
    if isinstance(text, dict):
        return {key: normalize(value) for key, value in text.items()}
    return text


def prompt_key(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("입력은 비어 있지 않은 문자열이어야 합니다.")
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise ValueError("user.content 또는 text에 stage가 있는 LabMate JSON 객체를 사용하세요.") from exc
    if not isinstance(payload, dict) or payload.get("stage") not in (
        "routing", "decision", "materials_report", "report"
    ):
        raise ValueError("지원하지 않는 LabMate stage입니다.")
    return json.dumps(normalize(payload), ensure_ascii=False, sort_keys=True, allow_nan=False)


def tool_call(name, args):
    if name not in FUNCTIONS or not isinstance(args, dict):
        raise ValueError(f"도구 계약에 없는 호출입니다: {name}")
    schema = FUNCTIONS[name]
    if set(args) != set(schema.get("required", [])):
        raise ValueError(f"{name}에 필요한 인자를 확인하세요: {schema.get('required', [])}")
    for key, value in args.items():
        properties = schema["properties"][key]
        if "enum" in properties and (
            value not in properties["enum"] or (properties["type"] == "integer" and type(value) is not int)
        ):
            raise ValueError(f"{name}.{key}에 허용되지 않는 값입니다: {value}")
        if key == "items" and (
            not isinstance(value, dict)
            or any(not item.strip() or type(count) is not int or count < 1 for item, count in value.items())
        ):
            raise ValueError(f"{name}.items는 품목명과 양의 정수 수량을 사용하세요.")
    return {"type": "function", "function": {"name": name, "arguments": args}}


def example(payload, *, answer="", calls=(), **metadata):
    if not isinstance(payload, str):
        payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": payload},
            {"role": "assistant", "content": answer, **({"tool_calls": list(calls)} if calls else {})},
        ],
        **metadata,
    }


def to_chat(row):
    if "messages" in row:
        messages = row["messages"]
        if [message["role"] for message in messages] != ["system", "user", "assistant"]:
            raise ValueError("messages 순서는 system / user / assistant여야 합니다.")
        if messages[0]["content"] != SYSTEM_PROMPT:
            raise ValueError("시스템 프롬프트가 고정 도구 계약과 다릅니다.")
        text = messages[1]["content"]
        assistant = messages[2]
        answer = assistant.get("content") or ""
        calls = []
        for call in assistant.get("tool_calls") or []:
            function = call["function"]
            args = function["arguments"]
            calls.append(tool_call(function["name"], json.loads(args) if isinstance(args, str) else args))
    else:
        text = row["text"]
        answer = row.get("expected_text") or ""
        calls = [tool_call(call["name"], call["arguments"]) for call in row["expect"]]
    if len(calls) > 1 or not isinstance(answer, str) or not (answer.strip() or calls):
        raise ValueError("assistant 정답으로 응답 문장 또는 도구 호출 하나가 필요합니다.")
    key = prompt_key(text)
    stage = json.loads(key)["stage"]
    allowed = {
        "routing": {"search_materials", "inspect_items"},
        "decision": set(FUNCTIONS) - {"search_materials", "inspect_items"},
        "materials_report": set(),
        "report": set(),
    }[stage]
    if calls and calls[0]["function"]["name"] not in allowed:
        raise ValueError(f"{stage}에서 사용할 수 없는 도구 호출입니다.")
    metadata = {key: row[key] for key in ("category", "source") if key in row}
    return key, example(text, answer=answer, calls=calls, **metadata)


def prepare(train_files, validation_files, output):
    test = EVAL / "eval_set.jsonl"
    seen = {prompt_key(row["text"]): ("test", test, line, None) for line, row in read_jsonl(test)}
    exact_targets = {}
    duplicates = text_variants = 0
    prepared = {}
    for split, files in (("train", train_files), ("validation", validation_files)):
        rows = []
        for path in files:
            for number, row in read_jsonl(path):
                try:
                    key, chat = to_chat(row)
                    raw_text = chat["messages"][1]["content"]
                    target = chat["messages"][-1]
                    if key in seen:
                        previous_split, previous_file, previous_line, previous_target = seen[key]
                        same_call = previous_target is not None and (
                            target.get("tool_calls") == previous_target.get("tool_calls")
                        )
                        if split != previous_split or not same_call:
                            raise ValueError(f"입력 중복 또는 정답 충돌 ({previous_split}, {previous_file}:{previous_line})")
                        if raw_text in exact_targets:
                            if target != exact_targets[raw_text]:
                                raise ValueError(f"동일한 입력 문자열의 정답이 다릅니다 ({previous_file}:{previous_line})")
                            duplicates += 1
                            continue
                        if target.get("tool_calls") and target != previous_target:
                            raise ValueError(f"동일 도구 호출의 정답이 다릅니다 ({previous_file}:{previous_line})")
                        text_variants += int(not target.get("tool_calls") and target != previous_target)
                    else:
                        seen[key] = (split, path, number, target)
                    exact_targets[raw_text] = target
                    rows.append(chat)
                except (AttributeError, KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{path}:{number}: {exc}") from exc
        if not rows:
            raise ValueError(f"{split}에 사용할 예제가 없습니다.")
        prepared[split] = rows
    output.mkdir(parents=True, exist_ok=True)
    for split, rows in prepared.items():
        write_jsonl(output / f"{split}.jsonl", rows)
    print(" · ".join(f"{split} {len(rows)}건" for split, rows in prepared.items()))
    print(f"완전 중복 {duplicates}건 제외 · 같은 JSON의 자연어 정답 표기 변형 {text_variants}건 유지")
    return prepared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", action="append", required=True, type=Path)
    parser.add_argument("--validation", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        prepare(args.train, args.validation, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"오류: {exc}\n")


if __name__ == "__main__":
    main()
