from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

from evaluation.final_validation.measure import UnoProtocolReplay
from return_demo import function_calling, live
from return_demo.fc import evaluate
from return_demo.fc.ledger import read_ledger

source = Path(sys.argv[1])
target = Path(sys.argv[2])
reference = Path(function_calling.__file__).with_name("weight-db.json")

if source.suffix == ".zip":
    with ZipFile(source) as archive:
        member = next(n for n in archive.namelist() if n.endswith("/physical-offline-02/physical-transactions.jsonl"))
        data = archive.read(member)
else:
    member = source.name
    data = source.read_bytes()
cases = [json.loads(line) for line in data.splitlines() if line.strip()]

rows = []
for i, row in enumerate(cases, 1):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        args = SimpleNamespace(weight_db=reference, transaction_model="labmate-qwen3-loans",
                               transaction_server="http://unused.invalid", model="eesob.engine",
                               serial_port=None, mic=None, speech_root=root, loan_db=root / "loans.sqlite3")
        with patch.object(live, "TEST_ROOT", root):
            demo = function_calling.FunctionCallingDemo(args, object)
        user = evaluate.test_user(i)
        for item, count in row["remaining_before"].items():
            evaluate.seed(demo.store, user, item, count)
        payload = {**row["result"]["model_input"], "user": user,
                   "loan_db": read_ledger(demo.store.path, user)}
        output = row["result"]["model_output"]
        operation = uuid4().hex
        result = {"ledger_saved": False}
        serial = UnoProtocolReplay()

        def use_device(call):
            return call(serial, lambda: serial.replies.popleft() if serial.replies else "")

        with (
            patch.object(demo.scale, "state", return_value={"connected": True}),
            patch.object(demo.scale, "use_device", side_effect=use_device),
        ):
            try:
                demo.execute_tools(operation, payload, user, output, result)
            except (RuntimeError, ValueError, sqlite3.Error) as error:
                result["error"] = str(error)
        with sqlite3.connect(demo.store.path) as db:
            table = db.execute("SELECT 1 FROM sqlite_master WHERE name='labmate_fc_transactions'").fetchone()
            receipt = bool(table and db.execute("SELECT 1 FROM labmate_fc_transactions WHERE tx_id=?", (operation,)).fetchone())
        expected = row["expected"]["verdict"]["name"] == "transaction_success"
        model = output["tool_calls"][0]["function"]["name"] == "transaction_success"
        remaining = evaluate.remaining(demo.store, user)
        expected_remaining = Counter(row["remaining_before"])
        if expected:
            verdict = row["expected"]["verdict"]["arguments"]
            delta = Counter({entry["item"]: entry["quantity"] for entry in verdict["processed_items"]})
            if verdict["action"] == "borrow":
                expected_remaining.update(delta)
            else:
                expected_remaining.subtract(delta)
        expected_remaining = +expected_remaining
        rows.append(dict(
            test_id=row["test_id"], expected_save=expected, model_approval=model,
            ledger_saved=result["ledger_saved"], sqlite_receipt=receipt,
            ledger_correct=receipt == expected and remaining == expected_remaining,
            guard_reason=result.get("validation_rejection"),
            servo_command=next((entry for entry in serial.commands if entry.startswith("servo ")), None),
            error=result.get("error"),
        ))
groups = {}
for group in sorted({row["test_id"].split("-")[0] for row in rows}):
    items = [row for row in rows if row["test_id"].startswith(group + "-")]
    groups[group] = {
        "cases": len(items), "expected_saves": sum(row["expected_save"] for row in items),
        "saved": sum(row["sqlite_receipt"] for row in items),
        "ledger_correct": sum(row["ledger_correct"] for row in items),
        "blocked_by_guard": dict(Counter(row["guard_reason"] for row in items if row["guard_reason"])),
    }
note = {
    "mode": "recorded physical inputs and original Qwen replies, fresh SQLite and simulated Uno per case",
    "source_file": source.name, "source_member": member, "source_member_sha256": hashlib.sha256(data).hexdigest(),
    "cases": len(rows), "ledger_correct": sum(r["ledger_correct"] for r in rows),
    "false_saves": sum(r["sqlite_receipt"] and not r["expected_save"] for r in rows),
    "approved_valid": sum(r["sqlite_receipt"] and r["expected_save"] for r in rows),
    "groups": groups, "rows": rows,
}
target.write_text(json.dumps(note, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({k:v for k,v in note.items() if k!="rows"},ensure_ascii=False))
