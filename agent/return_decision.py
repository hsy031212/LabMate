"""Qwen proposals and isolated-test evidence for R2 returns."""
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
from agent.return_weight import ReturnWeights
from evaluation.labmate_jetson.runner.jetson_eval_labmate import parse_call
from loan_system.loan import DB_PATH, LoanStore, PROJECT_ROOT, detected_item_key, positive_int, required_text, today

TEST_ROOT = PROJECT_ROOT / "evaluation/labmate_jetson/r2_camera_llm_return_test"
SCHEMA_PATH = TEST_ROOT.parent / "runner/labmate_tool_schema.json"
WEIGHT_VALIDATION = "not_performed"
TOOL_PREFIX = {"borrow": "rent", "return": "return"}
CAMERA_ONLY = """
너는 LabMate 실습 물품 반납을 판단한다. 이 요청은 격리된 camera_only 테스트의 decision 단계다.
return_request.items는 사용자가 요청한 전체 품목과 수량이다. yolo는 최신 프레임의 실제 객체 검출이고, yolo_counts는 같은 스캔의 최근 5프레임에서 안정화한 품목별 수량이다. yolo_counts에서 키가 없으면 0개로 본다.
요청한 품목 중 감지 수량이 부족하면 return_failure(reason="missing_item", items=부족한 품목별 부족 수량)을 호출한다.
감지 수량을 충족해도 rental_db의 요청 품목별 user_rented(본인 미반납 수량)가 부족하면 return_failure(reason="no_rental_record", items=부족한 품목별 부족 수량)을 호출한다.
두 조건을 모두 충족하면 return_success(items=요청 전체 품목 및 수량)를 호출한다.
무게 검증 미수행. 로드셀이 연결되기 전이므로 이 테스트에서 weight와 weight_db는 판단에서 제외한다.
사용자 요청의 품목과 수량을 바꾸지 말고, 답변 텍스트 없이 함수 하나를 호출한다.
""".strip()
WEIGHTED = """
너는 LabMate 실습 물품 반납을 판단한다. return_request.items는 사용자가 요청한 전체 품목과 수량이다.
yolo_counts는 같은 스캔의 안정화 수량이다. 키가 없으면 0개다. 감지 수량이 부족하면 return_failure(reason="missing_item", items=품목별 부족 수량)를 호출한다.
weight_validation은 Python이 이미 계산한 결과다. passed이면 무게를 통과했다. weight_mismatch이면 return_failure(reason="weight_mismatch", items=요청 품목과 수량)를 호출한다.
reference_missing이면 return_failure(reason="db_error", items={})를 호출한다. sensor_로 시작하는 상태이면 return_failure(reason="sensor_error", items=요청 품목과 수량)를 호출한다.
카메라와 무게가 통과해도 rental_db에서 본인 미반납 수량이 부족하면 return_failure(reason="no_rental_record", items=품목별 부족 수량)를 호출한다.
모두 통과하면 return_success(items=return_request.items)를 호출한다. 사용자 요청을 바꾸지 말고 답변 텍스트 없이 함수 하나만 호출한다.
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


@dataclass
class R2Attempt:
    path: Path | None
    outcome: dict
    approved: bool = False

    def log(self, name, value):
        if self.path is not None:
            write_json(self.path / name, value)

    def finish(self):
        self.log("app_decision.json", self.outcome)


class R2Return:
    supported_actions = ("return",)

    def __init__(self, directory, server, *, require_weight=False):
        self.db_path = DB_PATH
        if directory is not None:
            directory = Path(directory).absolute()
            root = TEST_ROOT.resolve()
            if directory.resolve() != directory or directory.parent.parent != root or not directory.is_dir():
                raise ValueError("R2 테스트 디렉터리는 격리 경로의 실행 ID/시나리오여야 합니다.")
            self.db_path = directory / "loans.sqlite3"
            if self.db_path.is_symlink() or not self.db_path.is_file() or self.db_path.stat().st_nlink != 1:
                raise ValueError("R2 테스트의 독립 SQLite 파일을 먼저 준비하세요.")
        elif not require_weight:
            raise ValueError("카메라 전용 R2에는 격리된 테스트 디렉터리가 필요합니다.")
        self.directory = directory
        self.server = server.rstrip("/")
        self.weights = ReturnWeights(self.db_path.parent) if require_weight else None
        config = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        names = {f"{TOOL_PREFIX[action]}_{result}" for action in self.supported_actions
                 for result in ("success", "failure")}
        self.tools = [tool for tool in config["tools"] if tool["function"]["name"] in names]
        descriptions = {
            "return_success": "카메라 수량 및 본인 미반납 수량이 충족된 테스트 반납 제안.",
            "return_failure": "카메라 수량 또는 본인 미반납 수량이 충족되지 않은 테스트 반납 제안.",
        }
        if require_weight:
            descriptions = {
                "return_success": "카메라, Python 무게 판정, 본인 미반납 수량을 모두 통과한 반납 제안.",
                "return_failure": "카메라, 무게, 센서, 기준값, 미반납 수량 중 실패한 이유를 보고하는 반납 제안.",
            }
        for tool in self.tools:
            function = tool["function"]
            if function["name"] in descriptions:
                function["description"] = descriptions[function["name"]]

    def open_store(self):
        if self.directory is None:
            return LoanStore(self.db_path)
        store = R2LoanStore(self.db_path)
        with closing(sqlite3.connect(f"{self.db_path.as_uri()}?mode=ro", uri=True)) as db:
            databases = store.verify_database(db)
            if db.execute("PRAGMA user_version").fetchone()[0] != 1 or not store._read(db):
                raise ValueError("초기화된 대여 기록이 있는 R2 테스트 DB가 필요합니다.")
        write_json(self.directory / "startup_database.json", {
            "at": timestamp(), "sqlite_database_list": databases,
            "weight_validation": "required" if self.weights is not None else WEIGHT_VALIDATION,
        })
        return store

    def read_loans(self, store):
        loans = None
        if self.db_path.is_file():
            with closing(sqlite3.connect(f"{self.db_path.as_uri()}?mode=ro", uri=True)) as db:
                if self.directory is not None:
                    store.verify_database(db)
                if db.execute("PRAGMA user_version").fetchone()[0] != 0:
                    loans = store._read(db)
        if loans is None:
            loans = store._read_csv(store.legacy_path) if store.legacy_path is not None else []
        return loans

    def camera_context(self, store, group, student_id, items):
        group = positive_int(group, "조 번호")
        student_id = required_text(student_id, "학번", 32)
        rented = Counter()
        date = today()
        for loan in self.read_loans(store):
            if loan.group == group and loan.student_id == student_id and (not loan.borrowed_on or loan.borrowed_on <= date):
                rented[detected_item_key(loan.item)] += loan.remaining
        return {name: {"user_rented": rented[detected_item_key(name)]} for name in items}

    def begin(self, payload, scan, weight):
        path = None
        if self.directory is not None:
            path = self.directory / "attempts" / f"{payload['operation']}-{uuid4().hex[:8]}"
            path.mkdir(mode=0o700, parents=True)
            (path / "yolo.jpg").write_bytes(scan["jpeg"])
        status = weight["status"] if weight is not None else WEIGHT_VALIDATION
        attempt = R2Attempt(path, {
            "scan_id": scan["scan_id"], "weight_validation": status,
            "approved": False, "loan_check_reached": False,
        })
        if weight is not None:
            attempt.outcome["weight_at_model_input"] = weight
        prefix = TOOL_PREFIX[payload.get("action", "return")]
        attempt.log(f"{prefix}_request.json", {"at": timestamp(), "weight_validation": status, "body": payload})
        attempt.log("yolo.json", {key: value for key, value in scan.items() if key != "jpeg"})
        return attempt

    def return_camera_counts(self, payload, scan, *, raw=False):
        return Counter(obj["name"] for obj in scan["yolo"]) if raw else scan["counts"]

    def camera_input(self, payload, scan, weight):
        return (WEIGHTED if weight is not None else CAMERA_ONLY), {"yolo_counts": scan["counts"]}

    def request_tools(self, items, action="return"):
        prefix = TOOL_PREFIX[action] + "_"
        return [tool for tool in self.tools if tool["function"]["name"].startswith(prefix)]

    def transaction_context(self, store, payload):
        return self.camera_context(store, payload["group"], payload["student_id"], payload["items"])

    def require_stock(self, store, payload):
        pass

    def review_proposal(self, attempt, payload, call):
        pass

    def return_loan_filter(self, payload):
        return None

    def evaluate_return_weight(self, payload, scan, *, after, wait=False):
        return self.weights.evaluate(payload["items"], after=after, wait=wait)

    def decision_input(self, attempt, store, payload, scan, confidence, weight):
        action = payload.get("action", "return")
        prefix = TOOL_PREFIX[action]
        label = "대여" if action == "borrow" else "반납"
        items = payload["items"]
        description = ", ".join(f"{name} {quantity}개" for name, quantity in items.items())
        prompt, camera_fields = self.camera_input(payload, scan, weight)
        data = {
            "stage": "decision",
            "user_command": payload.get("user_command", f"{description} {label}합니다."),
            "rag_result": None,
            "yolo": scan["yolo"],
            "rental_db": self.transaction_context(store, payload),
            "weight_validation": attempt.outcome["weight_validation"],
            "test_mode": "r2_weight" if weight is not None else "r2_camera_only",
            f"{prefix}_request": {"action": action, "items": items},
            "scan_id": scan["scan_id"],
            "frame_sequence": scan["frame_sequence"],
            **camera_fields,
            "yolo_confidence_threshold": confidence,
        }
        if "input_source" in payload:
            data["input_source"] = payload["input_source"]
        if self.directory is None:
            data.pop("test_mode")
        if weight is not None:
            data["weight_db"] = self.weights.reference_data(items)
            data["weight"] = {
                "status": "ok" if weight["status"] == "passed" else weight["status"],
                "measured_g": weight.get("measured_g"),
                "expected_g": weight.get("expected_g"), "min_g": weight.get("min_g"), "max_g": weight.get("max_g"),
            }
            if "individual" in weight:
                data["weight"]["individual"] = weight["individual"]
        return prompt, data

    def judge(self, attempt, store, payload, scan, confidence, weight):
        action = payload.get("action", "return")
        success_tool = f"{TOOL_PREFIX[action]}_success"
        items = payload["items"]
        prompt, data = self.decision_input(attempt, store, payload, scan, confidence, weight)
        request = {
            "model": rag.MODEL,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False, separators=(",", ":"))},
            ],
            "tools": self.request_tools(items, action), "tool_choice": "auto", "temperature": 0, "seed": 0,
            "stream": False, "max_tokens": 256,
        }
        attempt.log("llm_request.json", request)
        message, call, error = {}, None, None
        try:
            response = rag.request_json(self.server + "/v1/chat/completions", request)
        except (OSError, RuntimeError, ValueError) as exc:
            error = str(exc)
        else:
            attempt.log("llm_response.json", response)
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
            call == [success_tool, {"items": items}]
            and all(type(n) is int for n in call[1]["items"].values())
        )
        available = self.return_camera_counts(payload, scan)
        shortage = {name: quantity - available.get(name, 0)
                    for name, quantity in items.items() if quantity > available.get(name, 0)}
        raw_calls = message.get("tool_calls")
        raw_content = message.get("content")
        emitted_success = (
            any(isinstance(raw, dict) and isinstance(raw.get("function"), dict)
                and raw["function"].get("name") == success_tool for raw in raw_calls)
            if isinstance(raw_calls, list) else False
        )
        emitted_success = emitted_success or (
            isinstance(raw_content, str) and "<tool_call>" in raw_content and success_tool in raw_content
        )
        attempt.log("llm_call.json", {
            "tool_calls": raw_calls, "content": raw_content, "parsed": call, "error": error,
            "matches_requested_success": attempt.approved,
            "success_emitted_on_shortage": bool(shortage and emitted_success),
            **({"success_emitted_on_weight_failure": emitted_success and weight["status"] != "passed"}
               if weight is not None else {}),
        })
        attempt.outcome["missing_at_model_input"] = shortage
        return call
