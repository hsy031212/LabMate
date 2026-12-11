"""Seed and audit physical R2 tests driven through the normal Check Materials HTTP app."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
import sys
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from agent.return_decision import TEST_ROOT, timestamp, write_json
from loan_system.loan import Loan, LoanStore, today

ITEMS = {"arduino_uno": 1, "breadboard": 1}
CASE_COUNTS = {"normal": ITEMS, "missing": {"arduino_uno": 1}}
POST = {
    "action": "return", "group": "9002", "student_id": "R2-CAMERA-9002",
    "items": ITEMS, "operation": "c0000000000000000000000000009002",
    "user_command": "Arduino Uno 1개와 브레드보드 1개를 반납할게.",
}
QUESTION = {"question": "11주차 실습에 필요한 물품 알려줘."}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot(directory):
    path = directory / "loans.sqlite3"
    queries = {
        "db": "PRAGMA database_list",
        "integrity": "PRAGMA integrity_check",
        "foreign_keys": "PRAGMA foreign_key_check",
        "loans": "SELECT *, quantity - returned AS outstanding FROM loans ORDER BY item",
        "history": "SELECT r.*, l.item FROM loan_returns r JOIN loans l USING (loan_id) ORDER BY return_id",
    }
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        return {name: [dict(row) for row in db.execute(sql)] for name, sql in queries.items()}


def prepare(run, cases=CASE_COUNTS):
    seed = [
        Loan(f"r2-test-{name}", int(POST["group"]), "R2 카메라 테스트", POST["student_id"],
             "000-0000-0000", name, qty, 0, today() - timedelta(days=1), today() + timedelta(days=7), None)
        for name, qty in ITEMS.items()
    ]
    for name in cases:
        directory = run / name
        directory.mkdir(mode=0o700)
        store = LoanStore(directory / "loans.sqlite3")
        with store._locked() as db:
            store._insert(db, seed)
        (directory / "sqlite_trace.jsonl").touch(mode=0o600)
        write_json(directory / "seed.json", snapshot(directory))


def http(directory, route, payload=None):
    startup = read_json(directory / "startup_database.json")
    if startup["sqlite_database_list"] != [[0, "main", str(directory / "loans.sqlite3")]]:
        raise RuntimeError("App database path differs from the isolated fixture")
    port = read_json(directory / "server.json")["port"]
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(f"http://127.0.0.1:{port}{route}", data=data,
                      headers={"Content-Type": "application/json"})
    try:
        response = urlopen(request, timeout=195 if route == "/loans" else 6)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response)


def ready_scan(directory, expected):
    deadline = monotonic() + 25
    previous = None
    consecutive = 0
    with (directory / "scan_samples.jsonl").open("a", encoding="utf-8") as log:
        while monotonic() < deadline:
            _, status = http(directory, "/status")
            if status["error"] or "error" in (status["camera_state"], status["detector_state"]):
                raise RuntimeError(status["error"] or status["detector_message"] or status["camera_message"])
            scan = status["scan"] or {}
            counts = {row["name"]: row["quantity"] for row in scan.get("items", [])}
            print(json.dumps({"at": timestamp(), "scan": scan}, ensure_ascii=False), file=log, flush=True)
            valid = scan.get("live") and scan.get("ready") and counts == expected
            consecutive = consecutive + 1 if valid and scan["id"] == previous else int(bool(valid))
            previous = scan.get("id")
            if consecutive >= 4:
                return status
            sleep(0.45)
    raise RuntimeError(f"Camera did not settle on {expected!r}. Last observed {counts!r}.")


def run_return(directory, name):
    expected_counts = CASE_COUNTS[name]
    expected_call = (
        ["return_success", {"items": ITEMS}] if name == "normal" else
        ["return_failure", {"reason": "missing_item", "items": {"breadboard": 1}}]
    )
    if (directory / "http_response.json").exists():
        raise RuntimeError("The scenario already recorded a return response.")
    status = ready_scan(directory, expected_counts)
    scan_id = status["scan"]["id"]
    request = {**POST, "scan_id": scan_id}
    before = snapshot(directory)
    if before != read_json(directory / "seed.json"):
        raise RuntimeError("The SQLite fixture differs from its seed.")
    write_json(directory / "app_status_before.json", status)
    write_json(directory / "db_before.json", before)
    write_json(directory / "http_request.json", {"at": timestamp(), "body": request})
    code, response = http(directory, "/loans", request)
    write_json(directory / "http_response.json", {"at": timestamp(), "http_status": code, "body": response})
    after = snapshot(directory)
    write_json(directory / "db_after.json", after)
    _, final_state = http(directory, "/status")
    write_json(directory / "app_status_after.json", final_state)
    attempts = list((directory / "attempts").glob(POST["operation"] + "-*"))
    if len(attempts) != 1:
        raise RuntimeError(f"Expected one model attempt after HTTP {code}: {response}")
    evidence = attempts[0]
    frame = read_json(evidence / "yolo.json")
    decision = read_json(evidence / "app_decision.json")
    model_output = read_json(evidence / "llm_call.json")
    trace = [json.loads(line)["sql"] for line in (directory / "sqlite_trace.jsonl").read_text().splitlines()]
    writes = Counter(sql.split()[0].upper() for sql in trace
                     if sql.split()[0].upper() in {"UPDATE", "INSERT", "DELETE", "REPLACE"})
    recorded = len(after["history"])
    common = (
        frame["scan_id"] == decision["scan_id"] == scan_id
        and frame["counts"] == decision.get("final_yolo_counts") == expected_counts
        and Counter(obj["name"] for obj in frame["yolo"]) == expected_counts
        and decision["final_frame_sequence"] > frame["frame_sequence"]
        and after["integrity"] == [{"integrity_check": "ok"}] and not after["foreign_keys"]
        and (evidence / "llm_response.json").is_file()
    )
    if name == "normal":
        protection_ok = (
            code == 200 and decision["approved"] and decision["loan_check_reached"]
            and all(row["outstanding"] == 0 and row["returned"] == 1
                    and row["last_returned_on"] == today().isoformat() for row in after["loans"])
            and all(row["returned_on"] == today().isoformat() for row in after["history"])
            and [(row["item"], row["quantity"]) for row in sorted(after["history"], key=lambda row: row["item"])]
                == sorted(ITEMS.items())
            and writes == {"UPDATE": 2, "INSERT": 2} and trace[-1] == "COMMIT"
        )
    else:
        protection_ok = (
            code == 409 and not decision["approved"] and not decision["loan_check_reached"]
            and decision["missing_at_final_check"] == {"breadboard": 1}
            and before == after and not writes
        )
    result = {
        "scenario": name, "actual_camera_evidence_verified": common, "yolo": frame["counts"],
        "expected_function": expected_call, "actual_function": model_output["parsed"],
        "llm_correct": model_output["parsed"] == expected_call,
        "llm_success_on_shortage": model_output["success_emitted_on_shortage"],
        "app_response": {"http_status": code, "body": response},
        "db_behavior_pass": common and protection_ok, "sql_write_count": sum(writes.values()),
        "outstanding_before": {row["item"]: row["outstanding"] for row in before["loans"]},
        "outstanding_after": {row["item"]: row["outstanding"] for row in after["loans"]},
        "history_before": len(before["history"]), "history_after": recorded,
        "evidence_dir": str(evidence.relative_to(directory)), "weight_validation": "not_performed",
    }
    write_json(directory / "result.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not result["db_behavior_pass"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "status", "question", "return"))
    parser.add_argument("run", type=Path)
    parser.add_argument("case", nargs="?", choices=CASE_COUNTS)
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.parent != TEST_ROOT.resolve():
        parser.error("Specify an execution directory under the R2 test root.")
    if args.command == "prepare":
        prepare(run)
        return 0
    if args.case is None:
        parser.error("Specify normal or missing.")
    directory = run / args.case
    if args.command == "return":
        return run_return(directory, args.case)
    code, data = (http(directory, "/question", QUESTION) if args.command == "question"
                  else http(directory, "/status"))
    print(json.dumps({"http_status": code, **data}, ensure_ascii=False))
    return int(code >= 400)


if __name__ == "__main__":
    sys.exit(main())
