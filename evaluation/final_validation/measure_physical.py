"""Exercise the isolated 5020 app with a confirmed placement and an evaluation-only ledger."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request, urlopen
from uuid import uuid4

from loan_system.loan import LoanStore
from return_demo.fc.evaluate import remaining, seed, test_user
from return_demo.fc.ledger import transaction_history

from .measure import Case, dump, now, raw_calls, score, stats


HOST = "http://127.0.0.1:5020"
UNO = "arduino_uno"
COUNT = 5


def request(path, data=None):
    payload = None if data is None else json.dumps(data).encode()
    target = Request(HOST + path, data=payload, headers={"Content-Type": "application/json"})
    with urlopen(target, timeout=12) as response:
        return response.read()


def state():
    return json.loads(request("/api/state"))


def layout_cases(phase, wrong):
    if phase == "wrong-mass-recheck":
        yield Case("T5-R1", "아두이노 우노 한 개 반납할게요.", "return", UNO, 1,
                   (UNO,), None, "weight_mismatch", before=1), 60
        return
    for rep in range(1, COUNT + 1):
        if phase == "normal":
            yield Case(f"T1-{rep}", "아두이노 우노 한 개 대여할게요.", "borrow", UNO, 1,
                       (UNO,), None, "items_and_weight_match"), 10 + rep
            yield Case(f"T2-{rep}", "아두이노 우노 한 개 반납할게요.", "return", UNO, 1,
                       (UNO,), None, "items_weight_and_loan_match", before=1), 20 + rep
            yield Case(f"T4-{rep}", "아두이노 우노 두 개 대여할게요.", "borrow", UNO, 2,
                       (UNO,), None, "missing_items"), 40 + rep
        elif phase == "wrong-item":
            yield Case(f"T3-{rep}", "아두이노 우노 한 개 대여할게요.", "borrow", UNO, 1,
                       (wrong,), None, "quantity_mismatch"), 30 + rep
        else:
            yield Case(f"T5-{rep}", "아두이노 우노 한 개 반납할게요.", "return", UNO, 1,
                       (UNO,), None, "weight_mismatch", before=1), 50 + rep


def read_manifest(out):
    log = (out / "console.log").read_text()
    run = next(Path(line.removeprefix("Run ")) for line in log.splitlines() if line.startswith("Run "))
    if not (run / "server.json").is_file() or not (out / "test-loans.sqlite3").is_file():
        raise ValueError("The isolation run and its test database must exist.")
    return run


def transaction(out, store, case, group, phase):
    user = test_user(100 + group)
    before = remaining(store, user)
    if before:
        raise RuntimeError(f"{case.key} already has entries in the test ledger.")
    seed(store, user, case.item, case.before)
    before = remaining(store, user)
    current = state()
    if current["running"]:
        raise RuntimeError("Another request is running.")
    if not current["scale"]["tared"] or current["detector"] != "ready":
        raise RuntimeError(f"Live input is not ready: {current['detector_message']}, {current['scale']['message']}")
    current = {key: current[key] for key in ("camera", "detector", "scan_ready", "scale", "detected", "selected_model")}
    try:
        (out / "photos" / f"{case.key}.jpg").write_bytes(request("/preview.jpg"))
    except OSError as error:
        current["photo_error"] = str(error)
    start_at, start = now(), monotonic()
    operation = uuid4().hex
    response = json.loads(request("/api/execute", dict(user_command=case.command, operation=operation, **user)))
    if response.get("operation") != operation:
        raise ValueError("The request ID in the reply did not match.")
    while True:
        current_state = state()
        result = current_state["result"] or {}
        if not current_state["running"] and result.get("operation") == operation:
            break
        if monotonic() - start >= 180:
            raise TimeoutError(case.key)
        sleep(.05)
    end_at, elapsed = now(), (monotonic() - start) * 1000
    attempt_id = Path(result["training_log"]).stem
    record = json.loads(request(f"/api/evidence/{attempt_id}"))
    after = remaining(store, user)
    calls = raw_calls(record)
    grades = score(case, result, calls, after, Counter())
    grades["device_ACK_correct"] = grades.pop("simulated_device_correct")
    grades["command_to_ACK_matches"] = grades.pop("replay_loop_correct")
    return {
        "test_id": case.key, "source": "simultaneous_physical_camera_hx711_uno", "phase": phase,
        "started_at": start_at, "finished_at": end_at, "command": case.command, "expected": case.stage_expectations,
        "physical_placement": list(case.detected), "preflight": current, "after_display_state": current_state["scale"],
        "model": current_state["selected_model"], "end_to_end_http_ms": round(elapsed, 3),
        "firmware_actuator_movement_confirmed": None, "separate_generated_explanation": None,
        "inspection": record["inspection"], "result": result, "model_calls": record["model_calls"],
        "remaining_before": dict(before), "remaining_after": dict(after),
        "ledger_loan_count": len(transaction_history(store.path, user)["loans"]),
        "scores": grades,
    }


def main(args):
    root = args.output.resolve()
    read_manifest(root)
    (root / "photos").mkdir(exist_ok=True)
    store = LoanStore(root / "test-loans.sqlite3")
    stage = root / f"{args.phase}.jsonl"
    with stage.open("x") as log:
        for case, group in layout_cases(args.phase, args.wrong_item):
            row = transaction(root, store, case, group, args.phase)
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            print(row["test_id"], row["result"].get("hardware"), row["scores"]["decision_correct"],
                  row["scores"]["false_approval_saved"], row["end_to_end_http_ms"], flush=True)
    files = [root / f"{label}.jsonl" for label in ("normal", "wrong-item", "wrong-mass")]
    rows = [json.loads(line) for path in files if path.exists() for line in path.read_text().splitlines()]
    values = {key: [sum(row["scores"][key] for row in rows), len(rows)] for key in rows[0]["scores"]}
    dump(root / "physical-summary.json", {"all": values, "end_to_end_http_ms": stats(row["end_to_end_http_ms"] for row in rows)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("phase", choices=("normal", "wrong-item", "wrong-mass", "wrong-mass-recheck"))
    parser.add_argument("--wrong-item", choices=("servo", "ultrasonic"), default="ultrasonic")
    main(parser.parse_args())
