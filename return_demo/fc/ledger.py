"""Read and record Qwen transactions in the LabMate SQLite ledger."""

from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from loan_system.loan import today
from .commands import expand_short_command
from .contract import EMPTY_KIT_BOX, SUCCESS_REASONS, borrower_key, item_list, json_text, normalize_call, resolve_request


OWNERSHIP = "SELECT group_number, borrower, student_id, item, quantity-returned FROM loans"


def ledger_snapshot(db, user):
    identity = borrower_key(user)
    if identity is None:
        raise ValueError("조 번호·대표자 이름·학번을 확인하세요.")
    where = """ WHERE quantity > returned AND (borrowed_on IS NULL OR borrowed_on <= ?)
                AND group_number = ? AND borrower = ? AND student_id = ?"""
    records = defaultdict(Counter)
    for group, name, student, item, remaining in db.execute(OWNERSHIP + where, (today().isoformat(), *identity)):
        records[group, name, student][item] += remaining
    return [{"group_number": group, "representative_name": name, "student_id": student,
             "items": item_list(items)} for (group, name, student), items in sorted(records.items())]


def read_ledger(path, user):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return ledger_snapshot(db, user)


def transaction_history(path, user):
    identity = borrower_key(user)
    if identity is None:
        raise ValueError("조 번호·대표자 이름·학번을 확인하세요.")
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        loans = db.execute("""SELECT * FROM loans
                              WHERE group_number = ? AND borrower = ? AND student_id = ?
                              ORDER BY rowid""", identity)
        loan_returns = db.execute("""SELECT * FROM loan_returns WHERE loan_id IN (
                                         SELECT loan_id FROM loans
                                         WHERE group_number = ? AND borrower = ? AND student_id = ?
                                     ) ORDER BY return_id""", identity)
        return {"loans": [dict(row) for row in loans], "loan_returns": [dict(row) for row in loan_returns]}



def operation_signature(payload):
    return json_text({"user": payload["user"], "user_command": payload["user_command"],
                      "RAG_list": payload["RAG_list"], "container": payload["weight_sensor"].get("container")})


def require_same_request(signature, payload):
    if signature == operation_signature(payload):
        return
    command = expand_short_command(payload["user_command"])
    if command != payload["user_command"] and signature == operation_signature({**payload, "user_command": command}):
        return
    if payload["weight_sensor"].get("container") is None:
        action, items = resolve_request(payload["user_command"], payload["RAG_list"])
        legacy = {"action": action, "user": payload["user"], "required_items": item_list(items)}
        if signature == json_text(legacy):
            return
    raise ValueError("같은 거래 ID가 다른 작업에 사용됐습니다.")


def read_receipt(encoded_result):
    call = json.loads(encoded_result)
    args = call["arguments"]
    if call["name"] == "transaction_success" and "failure_reason" in args and "reason" not in args:
        args.pop("failure_reason")
        args["reason"] = SUCCESS_REASONS[args["action"]]
    return normalize_call(call)


def record_success(path, tx_id, payload, verdict):
    """Return the persisted verdict and whether this call wrote the transaction."""
    verdict = normalize_call(verdict)
    if verdict["name"] != "transaction_success" or not tx_id.strip():
        raise ValueError("성공 판정과 비어 있지 않은 거래 ID가 필요합니다.")
    identity = borrower_key(payload["user"])
    if identity is None:
        raise ValueError("장부에 저장하려면 조 번호·대표자 이름·학번이 필요합니다.")
    group, name, student = identity
    day = today().isoformat()
    signature = operation_signature(payload)
    arguments = verdict["arguments"]
    action = arguments["action"]
    if any(row["item"] == EMPTY_KIT_BOX for row in arguments["processed_items"]):
        raise ValueError("빈 키트 상자는 포장재로만 사용합니다.")
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS labmate_fc_transactions (
                      tx_id TEXT PRIMARY KEY, operation TEXT NOT NULL, result TEXT NOT NULL)""")
        old = db.execute("SELECT operation, result FROM labmate_fc_transactions WHERE tx_id = ?",
                         (tx_id,)).fetchone()
        if old:
            require_same_request(old[0], payload)
            return read_receipt(old[1]), False
        for row in arguments["processed_items"]:
            item, count = row["item"], row["quantity"]
            if action == "borrow":
                db.execute("""INSERT INTO loans (loan_id, group_number, borrower, student_id, phone,
                           item, quantity, returned, borrowed_on) VALUES (?, ?, ?, ?, '', ?, ?, 0, ?)""",
                           (uuid4().hex, group, name, student, item, count, day))
            else:
                apply_return(db, group, name, student, item, count, day)
        db.execute("INSERT INTO labmate_fc_transactions VALUES (?, ?, ?)", (tx_id, signature, json_text(verdict)))
    return verdict, True


def apply_return(db, group, name, student, item, count, day):
    pending = db.execute("""SELECT loan_id, quantity-returned FROM loans
        WHERE group_number=? AND borrower=? AND student_id=? AND item=? AND quantity>returned
        AND (borrowed_on IS NULL OR borrowed_on<=?) ORDER BY borrowed_on, rowid""",
                         (group, name, student, item, day)).fetchall()
    for loan_id, remaining in pending:
        n = min(remaining, count)
        db.execute("UPDATE loans SET returned=returned+?, last_returned_on=? WHERE loan_id=?",
                   (n, day, loan_id))
        db.execute("INSERT INTO loan_returns (loan_id, quantity, returned_on) VALUES (?, ?, ?)",
                   (loan_id, n, day))
        count -= n
        if count == 0:
            return
    raise ValueError("장부의 미반납 수량이 Qwen이 승인한 반납 수량보다 적습니다.")


def existing_receipt(path, tx_id, payload):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='labmate_fc_transactions'").fetchone():
            return None
        old = db.execute("SELECT operation, result FROM labmate_fc_transactions WHERE tx_id=?",
                         (tx_id,)).fetchone()
    if not old:
        return None
    require_same_request(old[0], payload)
    return read_receipt(old[1])
