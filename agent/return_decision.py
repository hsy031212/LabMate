"""Qwen return decisions and evidence for the isolated R2 camera test."""
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from zoneinfo import ZoneInfo

from agent import rag
from evaluation.labmate_jetson.runner.jetson_eval_labmate import parse_call
from loan_system.loan import LoanStore, PROJECT_ROOT, today

TEST_ROOT = PROJECT_ROOT / "evaluation/labmate_jetson/r2_camera_llm_return_test"
SCHEMA_PATH = TEST_ROOT.parent / "runner/labmate_tool_schema.json"
WEIGHT_VALIDATION = "not_performed"
CAMERA_ONLY = """
너는 LabMate 실습 물품 반납을 판단한다. 이 요청은 격리된 camera_only 테스트의 decision 단계다.
return_request.items는 사용자가 요청한 전체 품목과 수량이다. yolo는 최신 프레임의 실제 객체 검출이고, yolo_counts는 같은 스캔의 최근 5프레임에서 안정화한 품목별 수량이다. yolo_counts에서 키가 없으면 0개로 본다.
요청한 품목 중 감지 수량이 부족하면 return_failure(reason="missing_item", items=부족한 품목별 부족 수량)을 호출한다.
감지 수량을 충족해도 rental_db의 요청 품목별 user_rented(본인 미반납 수량)가 부족하면 return_failure(reason="no_rental_record", items=부족한 품목별 부족 수량)을 호출한다.
두 조건을 모두 충족하면 return_success(items=요청 전체 품목 및 수량)를 호출한다.
무게 검증 미수행. 로드셀이 연결되기 전이므로 이 테스트에서 weight와 weight_db는 판단에서 제외한다.
사용자 요청의 품목과 수량을 바꾸지 말고, 답변 텍스트 없이 함수 하나를 호출한다.
""".strip()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def timestamp():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="milliseconds")


class R2LoanStore(LoanStore):
    """Use the standard write transaction and record its actual SQL."""

    @contextmanager
    def _locked(self):
        with super()._locked() as db:
            self.verify_database(db)

            def trace(sql):
                with (self.path.parent / "sqlite_trace.jsonl").open("a", encoding="utf-8") as log:
                    print(json.dumps({"at": timestamp(), "sql": sql}, ensure_ascii=False), file=log)

            db.set_trace_callback(trace)
            yield db

    def verify_database(self, db):
        databases = db.execute("PRAGMA database_list").fetchall()
        opened = Path(databases[0][2])
        if opened != self.path or self.path.is_symlink() or self.path.stat().st_nlink != 1:
            raise ValueError("R2 SQLite 연결이 격리된 테스트 DB와 일치하지 않습니다.")
        return databases

    def camera_context(self, group, student_id, items):
        with closing(sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)) as db:
            self.verify_database(db)
            rented = Counter()
            for loan in self._read(db):
                if (loan.group == int(group) and loan.student_id == student_id
                        and (loan.borrowed_on is None or loan.borrowed_on <= today())):
                    rented[loan.item] += loan.remaining
        return {name: {"user_rented": rented[name]} for name in items}


@dataclass
class R2Attempt:
    path: Path
    outcome: dict
    approved: bool = False

    def finish(self):
        write_json(self.path / "app_decision.json", self.outcome)


class R2Return:
    def __init__(self, directory, server):
        directory = Path(directory).absolute()
        root = TEST_ROOT.resolve()
        if directory.resolve() != directory or directory.parent.parent != root or not directory.is_dir():
            raise ValueError("R2 테스트 디렉터리는 격리 경로의 실행 ID/시나리오여야 합니다.")
        self.db_path = directory / "loans.sqlite3"
        if self.db_path.is_symlink() or not self.db_path.is_file() or self.db_path.stat().st_nlink != 1:
            raise ValueError("R2 테스트의 독립 SQLite 파일을 먼저 준비하세요.")
        self.directory = directory
        self.server = server.rstrip("/")
        config = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.tools = [tool for tool in config["tools"]
                      if tool["function"]["name"] in {"return_success", "return_failure"}]
        descriptions = {
            "return_success": "카메라 수량 및 본인 미반납 수량이 충족된 테스트 반납 제안.",
            "return_failure": "카메라 수량 또는 본인 미반납 수량이 충족되지 않은 테스트 반납 제안.",
        }
        for tool in self.tools:
            function = tool["function"]
            function["description"] = descriptions[function["name"]]

    def open_store(self):
        store = R2LoanStore(self.db_path)
        with closing(sqlite3.connect(f"{self.db_path.as_uri()}?mode=ro", uri=True)) as db:
            databases = store.verify_database(db)
            if db.execute("PRAGMA user_version").fetchone()[0] != 1 or not store._read(db):
                raise ValueError("초기화된 대여 기록이 있는 R2 테스트 DB가 필요합니다.")
        write_json(self.directory / "startup_database.json", {
            "at": timestamp(), "sqlite_database_list": databases, "weight_validation": WEIGHT_VALIDATION,
        })
        return store

    def begin(self, payload, scan):
        path = self.directory / "attempts" / f"{payload['operation']}-{uuid4().hex[:8]}"
        path.mkdir(mode=0o700, parents=True)
        write_json(path / "return_request.json", {
            "at": timestamp(), "weight_validation": WEIGHT_VALIDATION, "body": payload,
        })
        write_json(path / "yolo.json", {key: value for key, value in scan.items() if key != "jpeg"})
        (path / "yolo.jpg").write_bytes(scan["jpeg"])
        return R2Attempt(path, {
            "scan_id": scan["scan_id"], "weight_validation": WEIGHT_VALIDATION,
            "approved": False, "loan_check_reached": False,
        })

    def judge(self, attempt, store, payload, scan, confidence):
        items = payload["items"]
        description = ", ".join(f"{name} {quantity}개" for name, quantity in items.items())
        data = {
            "stage": "decision",
            "user_command": payload.get("user_command", f"{description}를 반납합니다."),
            "rag_result": None,
            "yolo": scan["yolo"],
            "rental_db": store.camera_context(payload["group"], payload["student_id"], items),
            "weight_validation": WEIGHT_VALIDATION,
            "test_mode": "r2_camera_only",
            "return_request": {"action": "return", "items": items},
            "scan_id": scan["scan_id"],
            "frame_sequence": scan["frame_sequence"],
            "yolo_counts": scan["counts"],
            "yolo_confidence_threshold": confidence,
        }
        request = {
            "model": rag.MODEL,
            "messages": [
                {"role": "system", "content": CAMERA_ONLY},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
            ],
            "tools": self.tools, "tool_choice": "auto", "temperature": 0, "seed": 0,
            "stream": False, "max_tokens": 256,
        }
        write_json(attempt.path / "llm_request.json", request)
        message, call, error = {}, None, None
        try:
            response = rag.request_json(self.server + "/v1/chat/completions", request)
        except (RuntimeError, ValueError) as exc:
            error = str(exc)
        else:
            write_json(attempt.path / "llm_response.json", response)
            try:
                message = response["choices"][0]["message"]
                if not isinstance(message, dict):
                    raise TypeError("message가 객체가 아닙니다.")
                call = parse_call(message)
            except (KeyError, IndexError, AttributeError, TypeError, ValueError) as exc:
                error = str(exc)
        if not isinstance(message, dict):
            message = {}
        attempt.approved = (
            call == ["return_success", {"items": items}]
            and all(type(n) is int for n in call[1]["items"].values())
        )
        shortage = {name: quantity - scan["counts"].get(name, 0)
                    for name, quantity in items.items() if quantity > scan["counts"].get(name, 0)}
        raw_calls = message.get("tool_calls")
        raw_content = message.get("content")
        emitted_success = (
            any(isinstance(raw, dict) and isinstance(raw.get("function"), dict)
                and raw["function"].get("name") == "return_success" for raw in raw_calls)
            if isinstance(raw_calls, list) else False
        )
        emitted_success = emitted_success or (
            isinstance(raw_content, str) and "<tool_call>" in raw_content and "return_success" in raw_content
        )
        write_json(attempt.path / "llm_call.json", {
            "tool_calls": raw_calls, "content": raw_content, "parsed": call, "error": error,
            "matches_requested_success": attempt.approved,
            "success_emitted_on_shortage": bool(shortage and emitted_success),
        })
        attempt.outcome["missing_at_model_input"] = shortage
