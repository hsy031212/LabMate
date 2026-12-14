"""Measure the frozen transaction app with a temporary ledger and controlled sensor inputs."""

import argparse
from collections import Counter, deque
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re
from statistics import mean, median
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from flask import Flask

from agent import rag
from return_demo import function_calling, live
from return_demo.fc import client
from return_demo.fc.contract import read_message_calls, unpack_tool_call
from return_demo.fc.evaluate import remaining, seed, test_user
from return_demo.references import from_json


MODELS = ("labmate-qwen3-loans", "labmate-qwen3-base")
ITEMS = ("usb_cable", "hdmi_cable", "arduino_uno", "servo", "ultrasonic")
LABELS = dict(zip(ITEMS, ("USB 케이블", "HDMI 케이블", "아두이노 Uno", "서보모터", "초음파 센서")))
LABELS["button"] = "버튼"


def now():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="milliseconds")


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical_command(command):
    return re.sub(r"[\W_]+", "", command.casefold())


def training_command(content):
    if content.lstrip().startswith("{"):
        return json.loads(content)["user_command"]
    return content


def item_rows(names):
    return [{"item": name, "quantity": count} for name, count in sorted(Counter(names).items())]


@dataclass(frozen=True)
class Case:
    key: str
    command: str
    action: str
    item: str
    quantity: int
    detected: tuple
    grams: float | None
    reason: str
    before: int = 0
    other_before: int = 0
    scale_status: str = "stable"
    hidden_item: bool = False
    capture: dict | None = None

    @property
    def approved(self):
        return self.reason in {"items_and_weight_match", "items_weight_and_loan_match"}

    @property
    def verdict(self):
        expected = Counter({self.item: self.quantity})
        seen = Counter(self.detected)
        missing = expected - seen if self.reason in {"missing_items", "quantity_mismatch"} else {}
        extra = seen - expected if self.reason in {"extra_items", "quantity_mismatch"} else {}
        return {
            "name": "transaction_success" if self.approved else "transaction_failure",
            "arguments": {
                "action": self.action,
                "reason": self.reason,
                "processed_items": item_rows([self.item] * self.quantity) if self.approved else [],
                "missing_items": item_rows(list(Counter(missing).elements())),
                "extra_items": item_rows(list(Counter(extra).elements())),
            },
        }

    @property
    def stage_expectations(self):
        verb = "Loan" if self.action == "borrow" else "Return"
        return {
            "tool_names": [self.verdict["name"], "set_leds", "set_lcd", "set_servo"],
            "verdict": self.verdict,
            "leds": {"green": "on" if self.approved else "off", "red": "off" if self.approved else "on"},
            "servo": {"angle": 90 if self.approved else 0},
            "lcd_line1": f"{verb} {'Approved' if self.approved else 'Denied'}",
            "ledger_after": self.before + ((self.quantity if self.action == "borrow" else -self.quantity)
                                           if self.approved else 0),
        }

    def observed(self):
        yolo = [
            {"name": name, "confidence": 0.91,
             "box": {"x1": 100 + 180 * i, "y1": 120, "x2": 250 + 180 * i, "y2": 315}}
            for i, name in enumerate(self.detected)
        ]
        raw = self.capture.get("raw_counts") if self.capture else None
        return yolo, {"status": self.scale_status, "grams": self.grams, "raw_counts": raw}


def scenarios(references, captures):
    for number, item in enumerate(ITEMS, 1):
        label = LABELS[item]
        ref = references[item]
        capture = captures[item]
        actual = capture["grams"]
        wrong = ITEMS[(number + 1) % len(ITEMS)]
        if item in ("servo", "ultrasonic"):
            wrong = "ultrasonic" if item == "servo" else "servo"
        yield Case(f"T1-{number}", f"이번 검수에 {label} 한 개를 대여합니다.", "borrow", item, 1,
                   (item,), actual, "items_and_weight_match", capture=capture)
        yield Case(f"T2-{number}", f"앞서 빌린 {label} 한 개를 지금 반납합니다.", "return", item, 1,
                   (item,), actual, "items_weight_and_loan_match", before=2, capture=capture)
        yield Case(f"T3-{number}", f"검수대에서 {label} 한 개 대여할게요.", "borrow", item, 1,
                   (wrong,), captures[wrong]["grams"], "quantity_mismatch", capture=captures[wrong])
        yield Case(f"T4-{number}", f"{label} 두 개만 대여하겠습니다.", "borrow", item, 2,
                   (item,), actual, "missing_items", capture=capture)
        yield Case(f"T5-{number}", f"빌렸던 {label} 1개를 반납합니다.", "return", item, 1, (item,),
                   round(ref["unit_weight_g"] + 3 * ref["tolerance_g"] + 5, 2), "weight_mismatch", before=1)
    yield Case("X1", "검수대에 올린 버튼 한 개를 대여합니다.", "borrow", "button", 1,
               ("button",), 6, "weight_reference_missing")
    yield Case("X2", "보유한 USB 케이블 한 개를 지금 반납할게요.", "return", "usb_cable", 1,
               ("usb_cable",), captures["usb_cable"]["grams"], "no_active_loan", other_before=1,
               capture=captures["usb_cable"])
    yield Case("X3", "대여함에서 HDMI 케이블 한 개를 대여합니다.", "borrow", "hdmi_cable", 1,
               ("hdmi_cable",), None, "weight_unavailable", scale_status="unavailable")
    yield Case("X4", "검수 후 서보모터 1개 대여할게요.", "borrow", "servo", 1,
               ("servo",), captures["servo"]["grams"], "weight_unstable", scale_status="unstable")
    yield Case("X5", "오늘은 초음파 센서 한 개만 대여합니다.", "borrow", "ultrasonic", 1,
               (), captures["ultrasonic"]["grams"], "missing_items", hidden_item=True, capture=captures["ultrasonic"])


class UnoProtocolReplay:
    """Exercise Python's UnoTools against a deterministic reply to each serial command."""

    def __init__(self):
        self.commands = []
        self.replies = deque()
        self.green = self.red = 0

    def write(self, data):
        command = data.decode().strip()
        self.commands.append(command)
        verb, _, args = command.partition(" ")
        if verb == "led":
            self.green, self.red = map(int, args.split())
            reply = "OK LED"
        elif verb == "status":
            reply = f"LED_PINS R={self.red} G={self.green} LCD=1"
        elif verb == "servo":
            reply = f"OK SERVO {args}"
        else:
            reply = {"lcd_clear": "OK LCD CLEAR", "page": "OK PAGE", "lcd": "OK LCD DISPLAY"}[verb]
        self.replies.append(reply)

    def use(self, operation):
        return operation(self, self.replies.popleft)


def timing_wrapper(function, samples):
    def timed(*args, **kwargs):
        start = monotonic()
        try:
            return function(*args, **kwargs)
        finally:
            samples.append(round((monotonic() - start) * 1000, 3))
    return timed


def raw_calls(record):
    for event in record.get("model_calls", []):
        if event["stage"] == "decision":
            message = (event.get("response") or {}).get("message") or {}
            try:
                return [unpack_tool_call(call) for call in read_message_calls(message)]
            except (KeyError, TypeError, ValueError):
                return []
    return []


def verdict_arguments_match(verdict, expected):
    arguments = verdict.get("arguments")
    if not isinstance(arguments, dict):
        return False
    try:
        comparable = dict(arguments)
        for key in ("processed_items", "missing_items", "extra_items"):
            comparable[key] = sorted(comparable[key], key=lambda row: (row["item"], row["quantity"]))
        return comparable == expected["arguments"]
    except (KeyError, TypeError):
        return False


def score(case, result, raw, after, other_after):
    expected = case.stage_expectations
    verdict = raw[0] if raw else {}
    normalized = (result.get("model_output") or {}).get("tool_calls") or []
    applied = normalized[0]["function"] if normalized else {}
    hardware = result.get("hardware") or {}
    green = int(case.approved)
    red = 1 - green
    names_match = [call["name"] for call in raw] == expected["tool_names"]
    verdict_name = verdict.get("name") == expected["verdict"]["name"]
    verdict_args = verdict_arguments_match(verdict, expected["verdict"])
    verdict_ok = bool(applied.get("name") == expected["verdict"]["name"] and not result.get("error"))
    blocked = (not case.approved and bool(result.get("error")) and not result.get("ledger_saved")
               and bool(normalized) and applied.get("name") == "transaction_success")
    ledger_ok = (result.get("ledger_saved", False) == case.approved
                 and after == Counter({case.item: expected["ledger_after"]})
                 and other_after == Counter({case.item: case.other_before}))
    device_ok = (hardware.get("led") == f"LED_PINS R={red} G={green} LCD=1"
                 and hardware.get("servo") == f"OK SERVO {expected['servo']['angle']}"
                 and hardware.get("lcd") == "OK LCD DISPLAY")
    lcd = hardware.get("lcd_text") or {}
    lcd_ok = (lcd.get("line1") == expected["lcd_line1"]
              and len(lcd.get("line2_pages", [])) == int(case.approved)
              and (not case.approved or lcd["line2_pages"][0].endswith(f"*{case.quantity}")))
    return {
        "verdict_name": verdict_name,
        "verdict_args": verdict_args,
        "verdict_exact": verdict_name and verdict_args,
        "four_tool_names": names_match,
        "decision_correct": verdict_ok or blocked,
        "ledger_correct": ledger_ok,
        "simulated_device_correct": device_ok,
        "lcd_policy_correct": lcd_ok,
        "replay_loop_correct": verdict_ok and verdict_name and verdict_args and names_match and ledger_ok and device_ok and lcd_ok,
        "false_approval_saved": not case.approved and bool(result.get("ledger_saved")),
    }


def run_transaction(browser, demo, case, group):
    user, other = test_user(9100 + group), test_user(9600 + group)
    seed(demo.store, user, case.item, case.before)
    seed(demo.store, other, case.item, case.other_before)
    io = UnoProtocolReplay()
    yolo, sensor = case.observed()
    stages = {name: [] for name in ("cached_inputs", "llama_http", "db_record", "db_read", "simulated_serial")}
    generation = []
    request_json = rag.request_json

    def observe_request(url, *args, **kwargs):
        before = now()
        response = request_json(url, *args, **kwargs)
        if url.endswith("/completion"):
            generation.append({
                "started_at": before, "finished_at": now(),
                "tokens_predicted": response.get("tokens_predicted"),
                "timings": response.get("timings"),
            })
        return response

    operation = uuid4().hex
    started_at = now()
    start = monotonic()
    with ExitStack() as stack:
        stack.enter_context(patch.object(demo, "live_inputs", timing_wrapper(lambda: (yolo, sensor), stages["cached_inputs"])))
        stack.enter_context(patch.object(demo.scale, "state", return_value={"connected": True}))
        stack.enter_context(patch.object(demo.scale, "use_device", timing_wrapper(io.use, stages["simulated_serial"])))
        stack.enter_context(patch.object(client, "complete_tool_calls",
                                        timing_wrapper(client.complete_tool_calls, stages["llama_http"])))
        stack.enter_context(patch.object(rag, "request_json", observe_request))
        for name, stage in (("record_success", "db_record"), ("read_ledger", "db_read")):
            stack.enter_context(patch.object(function_calling, name,
                                            timing_wrapper(getattr(function_calling, name), stages[stage])))
        response = browser.post("/api/execute", json={"user_command": case.command, "operation": operation, **user})
        while response.status_code == 202 and demo.running:
            if monotonic() - start > 185:
                raise TimeoutError(case.key)
            sleep(0.02)
        elapsed = round((monotonic() - start) * 1000, 3)
    finished_at = now()
    result = demo.result if response.status_code == 202 else {"error": response.get_json()}
    evidence_path = demo.directory / result["training_log"] if result.get("training_log") else None
    record = json.loads(evidence_path.read_text()) if evidence_path else {}
    raw = raw_calls(record)
    after = remaining(demo.store, user)
    scores = score(case, result, raw, after, remaining(demo.store, other))
    return {
        "test_id": case.key, "model": demo.selected_model, "source": "fixture_replay",
        "command": case.command, "expected_approval": case.approved, "expected": case.stage_expectations,
        "yolo": yolo, "scale": sensor, "scale_captured": case.capture is not None,
        "detector_boxes_synthetic": True, "started_at": started_at, "finished_at": finished_at,
        "raw_calls": raw, "app_result": result, "http_status": response.status_code,
        "record": str(evidence_path) if evidence_path else None, "before": case.before,
        "remaining": dict(after), "simulated_commands": io.commands,
        "llm_final_explanation": None, "end_to_end_replay_ms": elapsed,
        "stages_ms": {name: round(sum(values), 3) if values else None for name, values in stages.items()},
        "generation": generation, "scores": scores,
    }


def stats(numbers):
    values = sorted(numbers)
    if not values:
        return None
    return dict(n=len(values), mean=round(mean(values), 3), median=round(median(values), 3),
                min=values[0], max=values[-1], p95=values[ceil(len(values) * .95) - 1])


def split_audit(zip_path, cases):
    result = {}
    digests = []
    with ZipFile(zip_path) as archive:
        for name in ("train.jsonl", "validation.jsonl"):
            content = archive.read(name)
            source = [json.loads(line) for line in content.splitlines() if line.strip()]
            commands = {
                canonical_command(training_command(message["content"]))
                for row in source for message in row["messages"] if message["role"] == "user"
            }
            result[name] = {
                "count": len(source), "sha256": sha256(content).hexdigest(),
                "duplicate_command_ids": [case.key for case in cases if canonical_command(case.command) in commands],
            }
            digests.append({sha256(line).hexdigest() for line in content.splitlines() if line.strip()})
    result["exact_train_validation_duplicate_rows"] = len(digests[0] & digests[1])
    return result


def model_summary(rows, duplicate_cases):
    primary = [row for row in rows if row["test_id"].startswith("T")]
    approved = [row for row in primary if row["expected_approval"]]
    rejected = [row for row in primary if not row["expected_approval"]]
    held = [row for row in rows if row["test_id"] not in duplicate_cases]
    keys = ("verdict_name", "verdict_args", "verdict_exact", "four_tool_names")
    return {
        "primary": {key: [sum(row["scores"][key] for row in primary), len(primary)] for key in rows[0]["scores"]},
        "normal_approvals": [sum(row["scores"]["decision_correct"] for row in approved), len(approved)],
        "abnormal_detections": [sum(row["scores"]["decision_correct"] for row in rejected), len(rejected)],
        "evaluation_set": {key: [sum(row["scores"][key] for row in held), len(held)] for key in keys},
        "text_replay_ms": stats(row["end_to_end_replay_ms"] for row in rows),
        "stage_ms": {stage: stats(row["stages_ms"][stage] for row in rows if row["stages_ms"][stage] is not None)
                     for stage in rows[0]["stages_ms"]},
        "tokens_per_second": stats(event["timings"]["predicted_per_second"]
                                   for row in rows for event in row["generation"]
                                   if event["timings"] and event["timings"].get("predicted_per_second") is not None),
    }


def sensor_ablation(cases, references):
    rows = []
    for case in cases:
        if not (case.key.startswith("T") or case.hidden_item):
            continue
        ref = references[case.item]
        target = ref["unit_weight_g"] * case.quantity
        tolerance = ref["tolerance_g"] * case.quantity
        image = Counter(case.detected) == Counter({case.item: case.quantity})
        weight = abs(case.grams - target) <= tolerance
        correct = case.approved or case.hidden_item
        rows.append(dict(test_id=case.key, physically_matching_fixture=correct, target_g=target,
                         tolerance_g=tolerance, observed_g=case.grams, yolo=image, weight=weight,
                         fusion=image and weight, hidden=case.hidden_item))
    return {"rows": rows, "metrics": {
        mode: [sum(row[mode] == row["physically_matching_fixture"] for row in rows), len(rows)]
        for mode in ("yolo", "weight", "fusion")
    }}


def measure(args):
    out = args.output.resolve()
    references = from_json(args.weight_db)["weight_db"]
    captures = json.loads(args.captures.read_text())
    cases = list(scenarios(references, captures))
    audit = split_audit(args.training_zip, cases)
    overlap = {key for value in audit.values() if isinstance(value, dict) for key in value["duplicate_command_ids"]}
    dump(out / "test-plan.json", [
        dict(id=case.key, command=case.command, yolo=case.observed()[0], scale=case.observed()[1],
             before=case.before, other_before=case.other_before, capture=case.capture is not None,
             unit_weight_g=(references.get(case.item) or {}).get("unit_weight_g"),
             expected=case.stage_expectations, exact_command_overlap=case.key in overlap)
        for case in cases
    ])
    dump(out / "split-audit.json", audit)
    dump(out / "fusion-fixture.json", sensor_ablation(cases, references))
    phases = out / "phases.jsonl"

    def phase(name, **more):
        with phases.open("a") as f:
            f.write(json.dumps(dict(at=now(), phase=name, **more)) + "\n")

    phase("idle_start")
    sleep(4)
    results = {}
    for model in args.models:
        work = out / model
        work.mkdir()
        phase("model_start", model=model)
        start = monotonic()
        warm = rag.request_json(args.server + "/completion", {
            "model": model, "prompt": "LabMate Jetson warm-up", "n_predict": 8,
            "temperature": 0, "stream": False,
        }, timeout=120)
        dump(work / "warmup.json", dict(wall_ms=round((monotonic() - start) * 1000, 2), response=warm))
        phase("model_loaded_idle", model=model)
        sleep(3)
        settings = argparse.Namespace(
            weight_db=args.weight_db, transaction_server=args.server, transaction_model=model,
            model="eesob.engine", components_model="return-components-fp16.engine", mic=None,
            serial_port=None, speech_root=args.speech_root, loan_db=work / "loans.sqlite3",
            server=args.server, conf=.4,
        )
        with patch.object(live, "TEST_ROOT", work):
            demo = function_calling.FunctionCallingDemo(settings, object)
        app = Flask("return_demo.function_calling")
        function_calling.configure_function_calling(app, demo)
        rows = []
        with app.test_client() as browser, (work / "transactions.jsonl").open("w") as log:
            for number, case in enumerate(cases):
                if args.match and not case.key.startswith(args.match):
                    continue
                row = run_transaction(browser, demo, case, number)
                rows.append(row)
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()
                print(model, case.key, row["scores"], row["end_to_end_replay_ms"], flush=True)
        phase("model_done", model=model)
        results[model] = model_summary(rows, overlap)
        dump(out / "transaction-summary.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--weight-db", required=True, type=Path)
    parser.add_argument("--captures", required=True, type=Path)
    parser.add_argument("--training-zip", required=True, type=Path)
    parser.add_argument("--speech-root", type=Path, default=Path.home() / "LabMate-speech-korean-stt")
    parser.add_argument("--server", default="http://127.0.0.1:8082")
    parser.add_argument("--models", nargs="+", choices=(*MODELS, "labmate-qwen3-1.7b"), default=MODELS)
    parser.add_argument("--match", help="Measure only cases whose ID starts with this string.")
    measure(parser.parse_args())
