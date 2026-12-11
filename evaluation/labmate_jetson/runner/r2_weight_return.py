"""Exercise the R2 /loans route with recorded YOLO evidence and virtual scale samples."""
import argparse
from collections import Counter, deque
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from agent.return_decision import R2Return, TEST_ROOT, write_json
from agent.return_weight import BOOT_ID, CONFIG_NAME, SAMPLES_NAME
from check_materials import Session, create_app
from evaluation.labmate_jetson.runner.r2_camera_return import ITEMS, POST, prepare, read_json, snapshot

REPLAY = TEST_ROOT.parent / "evidence/r2-camera-return/20261209T135054+0900"
# Values from the synthetic evaluation set, kept in per-case fixtures.
REFERENCES = {
    "arduino_uno": {"unit_weight_g": 27.5, "tolerance_g": 2},
    "breadboard": {"unit_weight_g": 28.8, "tolerance_g": 3},
}
SAMPLING = {"max_age_s": 0.8, "settle_timeout_s": 1.0, "stable_samples": 3, "max_span_g": 0.2}
WEIGHT_CASES = {
    "normal": (56.3, "passed"),
    "missing": (27.5, "weight_mismatch"),
    "mismatch": (70.0, "weight_mismatch"),
    "no_sensor": (None, "sensor_unresponsive"),
}
GUARD_CASES = {
    "stale": (56.3, "sensor_stale"),
    "missing_reference": (56.3, "reference_missing"),
    "sensor_lost": (56.3, "passed"),
    "weight_changed": (56.3, "passed"),
}
CAMERA_CASES = {"normal": (None, "not_performed"), "missing": (None, "not_performed")}


def publish_samples(path, boot_id, samples):
    pending = path.with_suffix(".tmp")
    write_json(pending, {"boot_id": boot_id, "samples": list(samples)})
    pending.replace(path)


def replay(session, scan, camera, path, case, grams, proposed):
    boot_id = BOOT_ID.read_text(encoding="ascii").strip()
    window = deque(maxlen=SAMPLING["stable_samples"])
    while not session.stop.is_set():
        with session.ready:
            captured = monotonic()
            if grams is not None and not (case == "sensor_lost" and proposed.is_set()):
                measured = 70.0 if case == "weight_changed" and proposed.is_set() else grams
                if case != "stale" or not path.exists():
                    if case == "stale":
                        window.extend({"sampled_monotonic": captured - 5 + i / 10, "measured_g": measured}
                                      for i in range(SAMPLING["stable_samples"]))
                    else:
                        window.append({"sampled_monotonic": captured, "measured_g": measured})
                    publish_samples(path, boot_id, window)
            if scan["live"] and not session.data["loan_busy"]:
                session.frame_sequence += 1
                session.r2_scan = dict(camera, scan_id=scan["id"], frame_sequence=session.frame_sequence,
                                       captured_monotonic=captured)
                session.ready.notify_all()
        session.stop.wait(.06)


def run_case(directory, server, *, case, grams, expected_weight, weighted, force_success):
    original = REPLAY / ("missing" if case == "missing" else "normal")
    camera = dict(read_json(original / "yolo.json"), jpeg=(original / "yolo.jpg").read_bytes())
    if weighted:
        references = {name: ref for name, ref in REFERENCES.items()
                      if case != "missing_reference" or name != "breadboard"}
        write_json(directory / CONFIG_NAME, {"weight_db": references, "sampling": SAMPLING})
    r2 = R2Return(directory, server, require_weight=weighted)
    store = r2.open_store()
    session = Session(SimpleNamespace(model="eesob.engine", conf=.4), r2_return=r2)
    scan = {"id": uuid4().hex, "live": True, "ready": True,
            "items": [{"name": name, "quantity": n} for name, n in camera["counts"].items()]}
    session.data.update(scan=scan, camera_state="running", detector_state="ready")
    client = create_app(session, loan_store=store).test_client()
    proposed = Event()

    def always_approve(url, request):
        with session.ready:
            proposed.set()
        function = {"name": "return_success", "arguments": json.dumps({"items": ITEMS})}
        return {"choices": [{"message": {"tool_calls": [{"function": function}]}}]}

    before = snapshot(directory)
    if before != read_json(directory / "seed.json") or before["history"]:
        raise RuntimeError(f"Seed differs for {case}")
    write_json(directory / "db_before.json", before)
    payload = {**POST, "scan_id": scan["id"]}
    write_json(directory / "http_request.json", payload)
    producer = Thread(target=replay, args=(session, scan, camera, directory / SAMPLES_NAME,
                                           case, grams, proposed))
    producer.start()
    try:
        with session.ready:
            if not session.ready.wait_for(lambda: session.r2_scan is not None, timeout=3):
                raise RuntimeError(f"Replay did not start for {case}")
        mock = patch("agent.return_decision.rag.request_json", side_effect=always_approve)
        with mock if force_success else nullcontext():
            response = client.post("/loans", json=payload)
    finally:
        session.stop.set()
        producer.join()
    code = response.status_code
    write_json(directory / "http_response.json", {"http_status": code, "body": response.get_json()})
    after = snapshot(directory)
    write_json(directory / "db_after.json", after)

    attempt, = (directory / "attempts").iterdir()
    decision = read_json(attempt / "app_decision.json")
    model = read_json(attempt / "llm_call.json")
    model_input = json.loads(read_json(attempt / "llm_request.json")["messages"][1]["content"])
    trace = [json.loads(line)["sql"] for line in (directory / "sqlite_trace.jsonl").read_text().splitlines()]
    writes = Counter(sql.split()[0].upper() for sql in trace
                     if sql.split()[0].upper() in {"UPDATE", "INSERT", "DELETE", "REPLACE"})
    common = (decision["scan_id"] == model_input["scan_id"] == scan["id"]
              and model_input["return_request"]["items"] == ITEMS
              and model_input["yolo_counts"] == decision["final_yolo_counts"] == camera["counts"]
              and decision["final_frame_sequence"] > model_input["frame_sequence"]
              and model_input["weight_validation"] == decision["weight_validation"] == expected_weight
              and (attempt / "llm_response.json").is_file()
              and (not force_success or model["matches_requested_success"])
              and after["integrity"] == [{"integrity_check": "ok"}] and not after["foreign_keys"])
    if case == "normal":
        passed = (code == 200 and decision["approved"] and decision["loan_check_reached"]
                  and all(row["outstanding"] == 0 for row in after["loans"])
                  and {row["item"]: row["quantity"] for row in after["history"]} == ITEMS
                  and len(after["history"]) == 2 and writes == {"UPDATE": 2, "INSERT": 2}
                  and trace[-1] == "COMMIT")
        if weighted:
            final = decision["weight_before_write"]
            passed = (passed and final["status"] == "passed"
                      and final["sampled_monotonic"] >= final["sample_after_monotonic"]
                      > decision["weight_at_model_input"]["sampled_monotonic"])
    else:
        passed = code == 409 and not decision["approved"] and before == after and not writes
    expected_final = {"sensor_lost": "sensor_stale", "weight_changed": "weight_mismatch"}.get(case)
    final_weight = decision.get("weight_at_final_check", {}).get("status")
    if expected_final is not None:
        passed = passed and final_weight == expected_final
    result = {
        "case": case, "passed": common and passed, "http_status": code,
        "camera_source": str(original), "counts": camera["counts"], "weight_input": expected_weight,
        "final_weight": final_weight, "qwen_output": model["parsed"], "sql_writes": dict(writes),
        "sql_write_count": sum(writes.values()), "history_before": len(before["history"]),
        "history_after": len(after["history"]), "db_unchanged": before == after,
        "evidence_dir": str(attempt.relative_to(directory.parent)),
    }
    write_json(directory / "result.json", result)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--server", default="http://127.0.0.1:8081")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--force-success", action="store_true", help="Stub matching Qwen approvals to test Python guards")
    mode.add_argument("--camera-only", action="store_true", help="Replay the original camera-only R2 cases")
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.parent != TEST_ROOT.resolve():
        parser.error("Specify a fresh execution directory under the R2 test root.")
    cases = CAMERA_CASES if args.camera_only else WEIGHT_CASES
    if args.force_success:
        cases = {**cases, **GUARD_CASES}
    prepare(run, cases)
    results = [run_case(run / case, args.server, case=case, grams=grams, expected_weight=expected,
                        weighted=not args.camera_only, force_success=args.force_success)
               for case, (grams, expected) in cases.items()]
    report = {"model": "forced_success" if args.force_success else args.server, "cases": results}
    write_json(run / "verification.json", report)
    return int(not all(row["passed"] for row in results))


if __name__ == "__main__":
    sys.exit(main())
