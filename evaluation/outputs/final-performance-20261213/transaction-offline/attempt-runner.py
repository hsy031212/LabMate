"""Run identical transaction cases on local GGUFs with a CPU-only, offline llama-server."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from return_demo.fc import contract


def items(counts):
    return [{"item": item, "quantity": count} for item, count in counts.items()]


def cases(references):
    usb, hdmi, uno, servo, ultra, board = (
        "usb_cable", "hdmi_cable", "arduino_uno", "servo", "ultrasonic", "breadboard",
    )
    # Scenario properties and verdicts are fixed before calling any model.
    specs = (
        ("borrow-hdmi", "HDMI 케이블 한 본을 오늘 빌릴게요.", "borrow", {hdmi: 1}, {hdmi: 1}, 47.11, {}, "stable", None, {}, {}),
        ("return-partial", "남은 것 중 USB 케이블 하나를 지금 반납합니다.", "return", {usb: 1}, {usb: 1}, 36.74, {usb: 2, hdmi: 1}, "stable", None, {}, {}),
        ("borrow-two-types", "아두이노 우노 한 대와 HDMI 케이블 한 개를 같이 대여할래요.", "borrow", {uno: 1, hdmi: 1}, {uno: 1, hdmi: 1}, 72.58, {}, "stable", None, {}, {}),
        ("return-all", "오늘 빌린 물건 전부 반납할게요.", "return", {usb: 1, hdmi: 1}, {usb: 1, hdmi: 1}, 82.68, {usb: 1, hdmi: 1}, "stable", None, {}, {}),
        ("return-two-sizes", "브레드보드 두 장을 반납하고 싶어요.", "return", {board: 2}, {board: 2}, 101.79, {board: 2}, "stable", None, {}, {}),
        ("wrong-mass", "USB 케이블 한 개 대여해 주세요.", "borrow", {usb: 1}, {usb: 1}, 83.15, {}, "stable", "weight_mismatch", {}, {}),
        ("similar-mass", "초음파 센서 한 개만 대여하려고 해요.", "borrow", {ultra: 1}, {servo: 1}, 10.17, {}, "stable", "quantity_mismatch", {ultra: 1}, {servo: 1}),
        ("missing-detection", "HDMI 케이블 2개 대여해 주시겠어요?", "borrow", {hdmi: 2}, {hdmi: 1}, 46.87, {}, "stable", "missing_items", {hdmi: 1}, {}),
        ("extra-detection", "지금은 USB 케이블 하나만 반납할게요.", "return", {usb: 1}, {usb: 1, hdmi: 1}, 83.21, {usb: 1, hdmi: 1}, "stable", "extra_items", {}, {hdmi: 1}),
        ("no-active-loan", "서보모터 하나 반납하고 싶습니다.", "return", {servo: 1}, {servo: 1}, 11.71, {}, "stable", "no_active_loan", {}, {}),
        ("excess-return", "USB 케이블 두 개를 반납해 주세요.", "return", {usb: 2}, {usb: 2}, 73.09, {usb: 1}, "stable", "loan_quantity_exceeded", {}, {usb: 1}),
        ("unstable-scale", "아두이노 우노 한 개를 대여하고 싶습니다.", "borrow", {uno: 1}, {uno: 1}, 25.80, {}, "unstable", "weight_unstable", {}, {}),
    )
    for case, command, action, requested, seen, grams, loan, status, failure, missing, extra in specs:
        if contract.route(command) != action:
            raise ValueError(f"{case} is routed differently in the live application")
        detections = [{"name": name, "confidence": .92, "box": {"x1": i * 120 + 11, "y1": 21,
                       "x2": i * 120 + 111, "y2": 126}}
                      for i, name in enumerate(name for name, quantity in seen.items() for _ in range(quantity))]
        payload = {"user_command": command, "yolo": detections,
                   "weight_sensor": {"status": status, "grams": grams},
                   "weight_db": {name: references[name] for name in sorted(seen)},
                   "RAG_list": [], "loan_db": [{"items": items(loan)}] if loan else []}
        expected = {"name": "transaction_failure" if failure else "transaction_success",
                    "arguments": {"action": action, "processed_items": [] if failure else items(requested),
                                  "missing_items": items(missing), "extra_items": items(extra),
                                  "reason": failure or contract.SUCCESS_REASONS[action]}}
        yield {"case": case, "payload": payload, "expected": expected, "requested": requested}


def docker_run(*args, input_text=None, timeout=150):
    return subprocess.run(["docker", *args], check=True, capture_output=True, encoding="utf-8",
                          input=input_text, timeout=timeout).stdout


def request(container, endpoint, body=None):
    command = ["exec", "-i", container, "curl", "-fsS", "--max-time", "120"]
    if body is not None:
        command.extend(["-H", "Content-Type: application/json", "--data-binary", "@-"])
    response = docker_run(*command, f"http://127.0.0.1:8080/{endpoint}",
                          input_text=json.dumps(body, ensure_ascii=False) if body is not None else None)
    return json.loads(response)


def canonical_arguments(arguments):
    return {key: sorted(value, key=lambda item: item["item"]) if key in contract.LIST_FIELDS else value
            for key, value in arguments.items()}


def score(case, response):
    expected = case["expected"]
    successful = expected["name"] == "transaction_success"
    actual = []
    error = None
    try:
        actual = [contract.unpack_tool_call(call) for call in contract.read_text_calls(response["content"])]
        contract.normalize_tools([{"function": call} for call in actual])
        if len(actual) != 4:
            raise ValueError(f"Expected four calls, received {len(actual)}")
    except (TypeError, AttributeError, KeyError, ValueError) as exc:
        error = str(exc)
    first = actual[0] if actual else {}
    args = first.get("arguments")
    name_match = first.get("name") == expected["name"]
    args_match = False
    if isinstance(args, dict):
        try:
            args_match = canonical_arguments(args) == canonical_arguments(expected["arguments"])
        except (TypeError, KeyError):
            pass
    names_match = [call["name"] for call in actual] == [expected["name"], "set_leds", "set_lcd", "set_servo"]
    action = expected["arguments"]["action"]
    expected_led = {"green": "on", "red": "off"} if successful else {"green": "off", "red": "on"}
    expected_title = ("Loan" if action == "borrow" else "Return") + (" Approved" if successful else " Denied")
    # Code permits multiple English item abbreviations, while the expected LCD title and page count are fixed.
    hardware_match = (names_match and not error and actual[1]["arguments"] == expected_led
                      and actual[2]["arguments"]["line1"] == expected_title
                      and len(actual[2]["arguments"]["line2_pages"]) == (len(case["requested"]) if successful else 0)
                      and actual[3]["arguments"] == {"angle": 90 if successful else 0})
    return {"decision_name_match": name_match, "decision_args_match": args_match,
            "decision_exact": name_match and args_match, "tool_sequence_match": names_match,
            "accepted_format": error is None, "hardware_fields_match": hardware_match,
            "decision_and_hardware_fields_match": name_match and args_match and hardware_match,
            "false_approval": not successful and first.get("name") == "transaction_success",
            "error": error, "calls": actual}


def evaluate_model(label, model, args, scenarios):
    container = f"labmate-eval-{uuid4().hex[:10]}"
    command = ["run", "--rm", "-d", "--pull=never", "--name", container, "--network", "none",
               "--cpus", "2", "--memory", "1150m", "--memory-swap", "1150m", "--pids-limit", "96",
               "--mount", f"type=bind,src={model},dst=/labmate-eval-model.gguf,readonly",
               "--entrypoint", "/usr/local/bin/llama-server", args.image,
               "-m", "/labmate-eval-model.gguf", "--alias", "eval", "--host", "127.0.0.1", "--port", "8080",
               "--jinja", "--reasoning-budget", "0", "-c", "4096", "-np", "1", "-ngl", "0",
               "--threads", "2", "--batch-size", "256", "--ubatch-size", "64", "--cache-ram", "0"]
    model_info = {"model_file": str(model), "sha256": file_sha256(model), "docker": command}
    (args.output / f"{label}-configuration.json").write_text(json.dumps(model_info, indent=2) + "\n")
    container_id = docker_run(*command).strip()
    rows = []
    try:
        for _ in range(60):
            try:
                if request(container, "health").get("status") == "ok":
                    break
            except subprocess.CalledProcessError:
                sleep(1)
        else:
            raise RuntimeError("The isolated llama-server did not become ready.")
        model_info["network_mode"] = docker_run("inspect", "--format={{.HostConfig.NetworkMode}}", container_id).strip()
        model_info["interfaces"] = docker_run("exec", container, "ls", "/sys/class/net").split()
        if model_info["network_mode"] != "none" or model_info["interfaces"] != ["lo"]:
            raise RuntimeError(f"Unexpected container network {model_info['interfaces']}")
        (args.output / f"{label}-configuration.json").write_text(json.dumps(model_info, indent=2) + "\n")
        with (args.output / f"{label}.jsonl").open("x", encoding="utf-8") as raw:
            for scenario in scenarios:
                body = {"model": "eval", "temperature": 0.0, "max_tokens": 896, "stream": False,
                        "tools": contract.TOOLS, "tool_choice": "auto", "parallel_tool_calls": True,
                        "chat_template_kwargs": {"enable_thinking": False}, "messages": [
                            {"role": "system", "content": contract.SYSTEM_PROMPT},
                            {"role": "user", "content": contract.user_content(scenario["payload"])},
                        ]}
                start = monotonic()
                try:
                    template = request(container, "apply-template", body)
                    response = request(container, "completion", {"model": "eval", "prompt": template["prompt"],
                                       "temperature": 0.0, "seed": 0, "n_predict": 896, "stream": False,
                                       "stop": ["<|im_end|>"]})
                    result = score(scenario, response)
                except (subprocess.SubprocessError, KeyError, ValueError) as error:
                    response, result = None, {"transport_error": getattr(error, "stderr", None) or str(error)}
                row = {"case": scenario["case"], "request": body, "response": response,
                       "elapsed_ms": round((monotonic() - start) * 1000), **result}
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), file=raw, flush=True)
                print(label, row["case"], row.get("decision_exact"), row["elapsed_ms"], flush=True)
    finally:
        with (args.output / f"{label}-server.txt").open("w", encoding="utf-8") as log:
            subprocess.run(["docker", "logs", container_id], stdout=log, stderr=log, timeout=10)
        subprocess.run(["docker", "stop", "--time", "3", container_id], capture_output=True, timeout=15)
    return rows


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("weight_db", type=Path)
    parser.add_argument("--model", action="append", required=True, metavar="LABEL=GGUF")
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    scenarios = list(cases(json.loads(args.weight_db.read_text())))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "cases.json").write_text(json.dumps(scenarios, ensure_ascii=False, indent=2) + "\n")
    summary, table = {}, []
    for spec in args.model:
        label, model = spec.split("=", 1)
        if not label.isascii() or not label.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Use an ASCII label with letters, numbers, underscores, or hyphens.")
        rows = evaluate_model(label, Path(model).resolve(strict=True), args, scenarios)
        counts = Counter(key for row in rows for key, value in row.items() if value is True)
        rates = []
        for row in rows:
            timings = (row.get("response") or {}).get("timings") or {}
            rate = timings.get("predicted_per_second")
            if isinstance(rate, (int, float)) and rate > 0:
                rates.append(rate)
            table.append({"model": label, **{k: v for k, v in row.items() if k not in {"request", "response", "calls"}},
                          "predicted_tokens": timings.get("predicted_n"), "generated_tokens_s": rate})
        summary[label] = {"n": len(rows), **counts, "transport_errors": sum("transport_error" in row for row in rows),
                          "median_wall_ms": median(row["elapsed_ms"] for row in rows),
                          "median_generated_tokens_s": median(rates) if rates else None, "timed_cases": len(rates)}
    with (args.output / "scores.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(key for row in table for key in row)))
        writer.writeheader()
        writer.writerows(table)
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
