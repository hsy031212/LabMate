"""Replay single-type transactions through the 5020 app and a temporary ledger."""

import argparse
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

from flask import Flask

from loan_system.loan import Loan, today
from return_demo import live
from return_demo.app import DEFAULT_WEIGHT_DB
from return_demo.function_calling import FunctionCallingDemo, configure_function_calling
from return_demo.references import from_json
from . import client
from .contract import SUCCESS_REASONS, wrap_calls
from .ledger import read_ledger


# The two active camera models share one breadboard class across all sizes.
ITEMS = {
    "usb_cable": ("USB 케이블", "usb_cable", None),
    "hdmi_cable": ("HDMI 케이블", "hdmi_cable", None),
    "arduino_uno": ("아두이노 Uno", "arduino_uno", None),
    "servo": ("서보모터", "servo", None),
    "ultrasonic": ("초음파 센서", "ultrasonic", None),
    "breadboard_large": ("큰 브레드보드", "breadboard", None),
    "breadboard_medium": ("중간 브레드보드", "breadboard", "medium"),
    "breadboard_small": ("작은 브레드보드", "breadboard", "small"),
    "jetson_box": ("Jetson 원박스", "jetson_box", None),
    "jetson_unit": ("Jetson 본체", "jetson_unit", None),
}


@dataclass(frozen=True)
class Scenario:
    name: str
    command: str
    action: str
    item: str
    quantity: int
    detections: tuple[str, ...]
    grams: float | None
    before: int = 0
    other_hold: int = 0
    failure: str | None = None
    scale_status: str = "stable"
    observed: bool = False

    @property
    def after(self):
        if self.failure:
            return self.before
        return self.before + (self.quantity if self.action == "borrow" else -self.quantity)


def scenarios(refs, items, captures, include_negatives):
    for key in items:
        label, item, size = ITEMS[key]
        ref = refs[item]["sizes"][size] if size else refs[item]
        unit_weight = Decimal(str(ref["unit_weight_g"]))
        for action, verb in (("borrow", "대여"), ("return", "반납")):
            for quantity in (1, 2):
                capture = captures.get(key) if quantity == 1 else None
                grams = capture["grams"] if capture else float(unit_weight * quantity)
                yield Scenario(f"{key}/{action}-{quantity}", f"{label} {quantity}개 {verb}할게요.", action,
                               item, quantity, (item,) * quantity, grams,
                               before=2 if action == "return" else 0,
                               other_hold=1 if action == "borrow" and quantity == 2 else 0,
                               observed=bool(capture))
    if include_negatives:
        usb, box, uno = "usb_cable", "jetson_box", "arduino_uno"
        usb_g = Decimal(str(refs[usb]["unit_weight_g"]))
        box_g = refs[box]["unit_weight_g"]
        usb_one = ("USB 케이블 1개 대여할게요.", "borrow", usb, 1)
        usb_two_back = ("USB 케이블 2개 반납할게요.", "return", usb, 2)
        yield Scenario("negative/wrong-mass", *usb_one, (usb,), box_g, failure="weight_mismatch")
        yield Scenario("negative/wrong-label", *usb_one, (box,), box_g, failure="quantity_mismatch")
        yield Scenario("negative/empty-tray", *usb_one, (), 0.0, failure="missing_items")
        yield Scenario("negative/missing-unit", "USB 케이블 2개 대여할게요.", "borrow", usb, 2, (usb,),
                       float(usb_g), failure="missing_items")
        yield Scenario("negative/extra-unit", *usb_one, (usb, usb), float(usb_g * 2), failure="extra_items")
        yield Scenario("negative/excess-return", *usb_two_back, (usb, usb), float(usb_g * 2),
                       before=1, other_hold=2, failure="loan_quantity_exceeded")
        yield Scenario("negative/other-borrower", "USB 케이블 1개 반납할게요.", "return", usb, 1,
                       (usb,), float(usb_g), other_hold=1, failure="no_active_loan")
        yield Scenario("negative/unstable-scale", *usb_one, (usb,), float(usb_g), failure="weight_unstable",
                       scale_status="unstable")
        yield Scenario("negative/no-scale", *usb_one, (usb,), None, failure="weight_unavailable",
                       scale_status="unavailable")
        yield Scenario("negative/no-reference", "버튼 1개 대여할게요.", "borrow", "button", 1,
                       ("button",), 6.0, failure="weight_reference_missing")
        yield Scenario("negative/incorrect-size", "큰 브레드보드 1개 대여할게요.", "borrow", "breadboard", 1,
                       ("breadboard",), refs["breadboard"]["sizes"]["medium"]["unit_weight_g"],
                       failure="weight_mismatch")
        yield Scenario("negative/multiweight", "아두이노 Uno 2개 대여할게요.", "borrow", uno, 2,
                       (uno, uno), box_g, failure="weight_mismatch")


def test_user(group):
    return {"group_number": group, "representative_name": "거래검증", "student_id": f"20260{group:04d}"}


def seed(store, user, item, quantity):
    if quantity:
        row = Loan(uuid4().hex, user["group_number"], user["representative_name"],
                   user["student_id"], "", item, quantity, 0, today(), None, None)
        with store._locked() as db:
            store._insert(db, [row])


def remaining(store, user):
    return Counter({row["item"]: row["quantity"] for loan in read_ledger(store.path, user) for row in loan["items"]})


def run_scenario(demo, browser, case, number):
    user, other = test_user(9100 + number), test_user(9600 + number)
    seed(demo.store, user, case.item, case.before)
    seed(demo.store, other, case.item, case.other_hold)
    yolo = [{"name": label, "confidence": .91,
             "box": {"x1": 100 + i * 180, "y1": 120, "x2": 250 + i * 180, "y2": 315}}
            for i, label in enumerate(case.detections)]
    scale = {"status": case.scale_status, "grams": case.grams, "raw_counts": None}
    start = monotonic()
    with patch.object(demo, "live_inputs", return_value=(yolo, scale)), \
         patch.object(client, "request_model_calls", wraps=client.request_model_calls) as model:
        response = browser.post("/api/execute", json={"user_command": case.command, **user})
        if response.status_code != 202:
            return {"name": case.name, "pass": False, "error": response.get_json(), "status": response.status_code}
        deadline = monotonic() + 180
        while demo.running:
            if monotonic() >= deadline:
                raise RuntimeError(f"Timed out during {case.name}.")
            sleep(.05)
        result = demo.result
        calls = model.call_count
        host_calculation = any(call.kwargs.get("named_tool") == "absolute_weight_difference"
                               for call in model.call_args_list)
    tools = (result.get("model_output") or {}).get("tool_calls") or []
    verdict = tools[0]["function"] if tools else {}
    arguments = verdict.get("arguments", {})
    expect_name = "transaction_failure" if case.failure else "transaction_success"
    expect_reason = case.failure or SUCCESS_REASONS[case.action]
    expect_items = [] if case.failure else [{"item": case.item, "quantity": case.quantity}]
    after = remaining(demo.store, user)
    other_after = remaining(demo.store, other)
    correct = (
        verdict.get("name") == expect_name and arguments.get("action") == case.action
        and arguments.get("reason") == expect_reason and arguments.get("processed_items") == expect_items
        and result["ledger_saved"] == (case.failure is None) and not result.get("error")
        and after == Counter({case.item: case.after}) and other_after == Counter({case.item: case.other_hold})
    )
    return {"name": case.name, "pass": correct, "expected": expect_reason,
            "verdict": verdict, "error": result.get("error"), "saved": result["ledger_saved"],
            "remaining": dict(after), "other_remaining": dict(other_after), "grams": case.grams,
            "captured_weight": case.observed, "model_calls": calls, "host_calculation": host_calculation,
            "seconds": round(monotonic() - start, 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weight-db", type=Path, default=DEFAULT_WEIGHT_DB)
    parser.add_argument("--transaction-server", default="http://127.0.0.1:8082")
    parser.add_argument("--transaction-model", default="labmate-qwen3-loans")
    parser.add_argument("--items", nargs="+", choices=ITEMS, default=list(ITEMS))
    parser.add_argument("--match", help="Run only case names containing this string.")
    parser.add_argument("--omit-negatives", action="store_true")
    parser.add_argument("--captures", type=Path, help="Optional observed single-item scale readings as JSON.")
    args = parser.parse_args()
    refs = from_json(args.weight_db)["weight_db"]
    captures = json.loads(args.captures.read_text()) if args.captures else {}
    args.model, args.mic, args.serial_port, args.speech_root = "eesob.engine", None, None, Path.cwd()
    args.server = "http://127.0.0.1:8081"
    cases = [case for case in scenarios(refs, args.items, captures, not args.omit_negatives)
             if not args.match or args.match in case.name]
    rows = []
    with TemporaryDirectory(prefix="labmate-tx-eval-") as temp:
        args.loan_db = Path(temp) / "loans.sqlite3"
        with patch.object(live, "TEST_ROOT", Path(temp)):
            demo = FunctionCallingDemo(args, object)
        app = Flask("return_demo.function_calling")
        configure_function_calling(app, demo)
        with app.test_client() as browser, \
             patch.object(demo.scale, "state", return_value={"connected": True}), \
             patch.object(demo.scale, "use_device", return_value={"simulated": True}), \
             patch.object(client, "request_device_call", side_effect=lambda _, tool: wrap_calls(tool)["tool_calls"][0]):
            for number, case in enumerate(cases):
                row = run_scenario(demo, browser, case, number)
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
    passed = sum(row["pass"] for row in rows)
    print(json.dumps({"passed": passed, "total": len(rows),
                      "host_calculation_cases": sum(row.get("host_calculation", False) for row in rows)}), flush=True)
    return 0 if rows and passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
