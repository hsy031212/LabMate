"""Web transactions using the fine-tuned Qwen with LabMate's live inputs."""

from functools import partial
from pathlib import Path
import re
import sqlite3
import sys
from threading import Thread
from time import monotonic
from types import SimpleNamespace
from uuid import uuid4

from flask import Response, jsonify, render_template, request

from agent import rag
from check_materials import detection_boxes, detection_objects, load_inference_model
from loan_system.loan import LoanConflict, LoanStore
from .fc.approval import rejected_approval
from .fc.client import decide_with_model, request_guidance, traced_chat
from .fc.commands import LOOKUP_QUERY, WEEK, route
from .fc.contract import EMPTY_KIT_BOX, loan_items_only, transaction_model_input
from .fc.device import LcdError, UnoError, UnoTools
from .fc.ledger import existing_receipt, read_ledger, record_success, transaction_history
from .fc.requests import rag_answer, weekly_items
from .fc.training_log import TrainingLog
from .identity import student_identity
from .live import FULL_FRAME, LiveSession, VoiceReturn, crop_region, prepare_run, require_region, reset_scan
from .references import from_json
from .weekly_catalog import KIT_PARTS, RETURN_ITEMS


PAGE_TITLE = "LabMate | 실습 물품 대여·반납"
DEFAULT_PORT = 5020
LEGACY_RAG_SERVER = "http://127.0.0.1:8081"
DEMO_USER = {"group_number": 1, "representative_name": "시연학생", "student_id": "2026000000"}
MODEL_LABELS = {
    "labmate-qwen3-loans": "LabMate 거래 검수 · Qwen3 0.6B Epoch 3",
    "labmate-qwen3-1.7b": "Qwen3 1.7B · 비교 모델",
    rag.MODEL: "Qwen3 · 실습 자료 조회",
}
ITEM_LABELS = {
    **RETURN_ITEMS, **KIT_PARTS,
    EMPTY_KIT_BOX: "빈 키트 상자", "jetson_dev_kit": "Jetson 개발 키트",
    "arduino_nano": "Arduino Nano", "led": "LED", "resistor": "저항", "jumper_wire": "점퍼선",
    "lcd": "LCD", "ldr": "조도 센서", "button": "버튼", "potentiometer": "가변 저항",
}


def request_model_ids(server):
    try:
        data = rag.request_json(server.rstrip("/") + "/v1/models", timeout=4)
        return list(dict.fromkeys(row["id"] for row in data["data"]
                                  if isinstance(row.get("id"), str) and row["id"]))
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError("거래 모델 목록을 불러오지 못했습니다.") from error


def request_identity(body):
    group, student_id, name = (body.get(key, "") for key in
                               ("group_number", "student_id", "representative_name"))
    if type(group) not in (int, str) or not isinstance(student_id, str) or not isinstance(name, str):
        raise ValueError("조 번호·학번·이름을 확인하세요.")
    identity = student_identity(group, student_id, name)
    return {"group_number": identity["group"], "representative_name": identity["borrower"],
            "student_id": identity["student_id"]}


class FunctionSession(LiveSession):
    region = FULL_FRAME
    preview_max_age = 3.0  # Match the maximum age for live inspection evidence.
    preview_width = 800
    preview_quality = 72

    def __init__(self, args):
        super().__init__(args, collect_raw=True)
        self.components = None
        self.component_ids = []
        reset_scan(self)

    def load_detector(self, device):
        primary = load_inference_model(self.args.model, device)
        auxiliary = self.args.components_model
        if auxiliary and Path(auxiliary).name != Path(self.args.model).name:
            self.components = load_inference_model(auxiliary, device)
            self.component_ids = [key for key, label in self.components.names.items()
                                  if label not in primary.names.values()]
        return primary

    def detect_frame(self, model, frame, device):
        with self.ready:
            region = self.region
        image, left, top = crop_region(frame, region)
        boxes, objects = super().detect_frame(model, image, device)
        if self.component_ids:
            extra = self.components.predict(image, device=device, conf=self.args.conf, classes=self.component_ids,
                                            agnostic_nms=True, verbose=False, save=False)[0]
            boxes.extend(detection_boxes(extra))
            objects.extend({**entry, "model": "return-components"} for entry in detection_objects(extra))
        if left or top:
            offset = (left, top, left, top)
            boxes = [(name, [value + delta for value, delta in zip(bounds, offset)], confidence)
                     for name, bounds, confidence in boxes]
            for entry in objects:
                for key, delta in zip(("x1", "y1", "x2", "y2"), offset):
                    entry["box"][key] += delta
        return boxes, objects


class FunctionCallingDemo(VoiceReturn):
    voice_scope = "대여·반납"
    recording_prompt = "대여·반납할 물품과 수량을 말하거나 준비물을 질문하세요."

    def __init__(self, args, recorder_class):
        profile = from_json(args.weight_db)
        cases = [] if args.loan_db else [dict(key="sample", group=DEMO_USER["group_number"],
                    borrower=DEMO_USER["representative_name"], student_id=DEMO_USER["student_id"],
                    items={name: 1 for name, reference in profile["weight_db"].items()
                           if name != EMPTY_KIT_BOX and reference.get("source") != "synthetic"})]
        directory = prepare_run(profile, cases, prefix="function-calling", scenario="transactions")
        store = LoanStore(args.loan_db or directory / "loans.sqlite3")
        if args.loan_db:
            store.list_loans()
        self.sample_user = DEMO_USER if not args.loan_db or read_ledger(store.path, DEMO_USER) else None
        session = FunctionSession(args)
        super().__init__(args, directory, profile, cases, None, session, recorder_class, store=store)
        self.args = args
        self.references = profile["weight_db"]
        self.selected_model = args.transaction_model
        self.model_ids = [self.selected_model]
        self.training_log = TrainingLog(directory, self.selected_model)

    def load_detector(self, device):
        return self.session.load_detector(device)

    def listen(self, body):
        user = request_identity(body)
        kit_on_scale = body.get("kit_on_scale", False)
        if type(kit_on_scale) is not bool:
            raise ValueError("키트 상자 사용 여부를 확인하세요.")
        with self.lock:
            request_body = {**user, "model": self.selected_model, "kit_on_scale": kit_on_scale}
            self.start_recording(lambda heard: self._submit_locked({**request_body, "user_command": heard}, spoken=True))

    def state(self):
        with self.lock:
            return dict(running=self.running, result=self.result, scale=self.scale.state(),
                        region=self.session.region, selected_model=self.selected_model,
                        **self.voice_state(), **self.camera_state())

    def models(self):
        found = []
        error = None
        try:
            found = [name for name in request_model_ids(self.args.transaction_server)
                     if name != rag.MODEL or name == self.args.transaction_model]
            if not found:
                error = "거래 모델 서버에 표시할 모델이 없습니다."
        except ValueError as failure:
            error = str(failure)
        with self.lock:
            if found:
                self.model_ids = found
                if self.selected_model not in found:
                    self.selected_model = found[0]
            return dict(models=[dict(id=name, label=MODEL_LABELS.get(name, name)) for name in self.model_ids],
                        selected_model=self.selected_model, error=error)

    def rag_server(self):
        if self.args.server is not None:
            return self.args.server.rstrip("/")
        router = self.args.transaction_server.rstrip("/")
        try:
            if rag.MODEL in request_model_ids(router):
                return router
        except ValueError:
            pass
        return LEGACY_RAG_SERVER

    def select_model(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("거래 모델을 선택하세요.")
        with self.lock:
            refresh = name not in self.model_ids
        if refresh:
            self.models()
        with self.lock:
            if name not in self.model_ids:
                raise ValueError("거래 모델 서버에서 제공하는 모델을 선택하세요.")
            self.selected_model = name
            return name

    def set_region(self, value):
        region = require_region(value)
        with self.lock, self.session.ready:
            if self.busy():
                raise ValueError("진행 중인 요청이 끝난 뒤 검수 영역을 바꾸세요.")
            self.session.region = region
            reset_scan(self.session)
        return region

    def live_inputs(self):
        with self.session.ready:
            try:
                yolo = self.session.current_r2_scan(self.session.data["scan"])["yolo"]
            except LoanConflict:
                yolo = []
            scale = self.scale.state()
        grams = scale["grams"] if scale["tared"] else None
        status = "unavailable" if grams is None else "stable" if scale["stable"] else "unstable"
        return yolo, {"status": status, "grams": grams, "raw_counts": scale["raw"]}

    def check_lcd(self, operation):
        """Use the existing Uno port. Never submit a request or alter a receipt."""
        with self.lock:
            scale = self.scale.state()
            if self.busy() or scale.get("pending"):
                raise ValueError("녹음·거래·영점 설정이 끝난 뒤 LCD를 확인하세요.")
            if not scale["connected"]:
                raise ValueError("Uno 연결과 저울 수신 상태를 확인하세요.")
            result = self.result or {}
            if operation != result.get("operation"):
                raise ValueError("거래가 변경됐습니다. 최신 화면에서 다시 확인하세요.")
            # Only display the last validated text when that specific display failed.
            # Never accept arbitrary serial data from the browser.
            lcd = {"line1": "LabMate", "line2_pages": ["LCD Check"]}
            if result.get("hardware", {}).get("lcd_error"):
                calls = result["execution_results"]["devices"]
                lcd = next(call["arguments"] for call in calls if call["name"] == "set_lcd")
            try:
                ack = self.scale.use_device(lambda port, read: UnoTools(port, read).set_lcd(**lcd))
            except LcdError as error:
                raise ValueError(f"{error.response} · LCD 연결을 확인하세요. 거래를 다시 보내지 마세요.") from error
            except (UnoError, OSError) as error:
                raise ValueError("Uno 응답을 확인하지 못했습니다. 연결과 영점을 확인하세요.") from error
            return ack

    def submit(self, body):
        with self.lock:
            return self._submit_locked(body)

    def _submit_locked(self, body, *, spoken=False):
        model = body.get("model", self.selected_model)
        known = isinstance(model, str) and model in self.model_ids
        attempt = self.training_log.begin(body, model if known else self.selected_model, self.transcript)
        try:
            if not known:
                raise ValueError("거래 모델 서버에서 제공하는 모델을 선택하세요.")
            return self._start_request(body, attempt, spoken=spoken)
        except (ValueError, RuntimeError, OSError) as error:
            attempt.finish("rejected", {"error": str(error), "ledger_saved": False})
            raise

    def _start_request(self, body, attempt, *, spoken=False):
        if self.busy():
            raise ValueError("진행 중인 요청이 끝난 뒤 사용하세요.")
        command = body.get("user_command", self.transcript)
        if not isinstance(command, str) or not 1 <= len(command.strip()) <= 2000:
            raise ValueError("명령을 말하거나 입력하세요.")
        command = command.strip()
        action = route(command)
        if spoken and action == "rag" and not LOOKUP_QUERY.search(command):
            action = "transaction"
        operation = body.get("operation", uuid4().hex)
        if not isinstance(operation, str) or not re.fullmatch(r"[a-f0-9]{32}", operation):
            raise ValueError("거래 요청 ID를 확인하세요.")
        user = None
        live = None
        if action not in ("rag", "close_door"):
            kit_on_scale = body.get("kit_on_scale", False)
            if type(kit_on_scale) is not bool:
                raise ValueError("키트 상자 사용 여부를 확인하세요.")
            user = request_identity(body)
            yolo, sensor = self.live_inputs()
            if kit_on_scale:
                sensor = {**sensor, "container": EMPTY_KIT_BOX}
            live = yolo, sensor
        if not spoken:
            self.transcript, self.input_source = command, "키보드"
        self.requested = action
        self.result = None
        self.running = True
        try:
            Thread(target=self.perform, args=(operation, command, action, user, live, attempt), daemon=True).start()
        except RuntimeError:
            self.running = False
            raise
        return operation

    def payload(self, command, user, live, *, complete=None, sources_used=None):
        yolo, sensor = live
        rag_list = []
        if WEEK.search(command):
            rag_list = weekly_items(command, self.rag_server(), self.references.keys() - {EMPTY_KIT_BOX},
                                    complete=complete, sources_used=sources_used)
        loans = read_ledger(self.store.path, user)
        reference_items = {box["name"] for box in yolo} | {row["item"] for row in rag_list}
        if container := sensor.get("container"):
            reference_items.add(container)
        weight_db = {name: self.references[name] for name in sorted(reference_items) if name in self.references}
        return {"user_command": command, "yolo": yolo, "weight_sensor": sensor, "weight_db": weight_db,
                "RAG_list": rag_list, "loan_db": loans, "user": user}

    def execute_tools(self, operation, payload, user, output, result):
        functions = [entry["function"] for entry in output["tool_calls"]]
        if user is not None and functions[0]["name"] == "transaction_success":
            rejected = rejected_approval(payload, functions[0])
            if rejected is not None:
                functions = rejected
                result["validation_rejection"] = functions[0]["arguments"]["reason"]
        calls = [{**function, "status": "skipped", "return_value": None} for function in functions]
        transaction = calls.pop(0) if user is not None else None
        calls[-1]["door_state"] = "unknown"
        result["execution_results"] = {"transaction": transaction, "devices": calls}

        if transaction is not None:
            verdict = functions[0]
            result["action"] = verdict["arguments"]["action"]
            if verdict["name"] == "transaction_success":
                try:
                    if not self.scale.state()["connected"]:
                        raise RuntimeError("장부를 기록하기 전에 Uno 연결을 확인하세요.")
                    saved, written = record_success(self.store.path, operation, payload, verdict)
                except Exception as error:
                    transaction.update(status="failed", error=str(error))
                    raise
                transaction.update(status="committed" if written else "already_committed", return_value=saved)
                result["ledger_saved"] = True
                if not written:
                    result.update(action=saved["arguments"]["action"], recorded_verdict=saved, replayed=True)
            else:
                transaction.update(status="rejected", return_value={"reason": verdict["arguments"]["reason"]})
            result["loan_db"] = loan_items_only(read_ledger(self.store.path, user))
            if result.get("replayed"):
                return

        hardware = result["hardware"] = {}
        result["hardware"] = self.scale.use_device(lambda port, read: UnoTools(port, read).apply(calls, hardware))

    def perform(self, operation, command, action, user, live, attempt):
        started = monotonic()
        trace = []
        model_call_start = None
        model_args = SimpleNamespace(transaction_model=attempt.model, transaction_server=self.args.transaction_server,
                                     model_trace=trace)
        result = dict(operation=operation, action=action, user_command=command, ledger_saved=False,
                      input_source=self.input_source, training_log=attempt.relative_path)
        try:
            if action == "rag":
                result["model"] = rag.MODEL
                result["rag_sources"] = []
                result["answer"] = rag_answer(command, self.rag_server(),
                                              complete=partial(traced_chat, model_args, stage="rag_answer"),
                                              sources_used=result["rag_sources"])
                return

            if user is not None and WEEK.search(command):
                result["rag_sources"] = []
            payload = (self.payload(command, user, live, complete=partial(traced_chat, model_args, stage="weekly_items"),
                                    sources_used=result.get("rag_sources")) if user is not None else command)
            result["model_input"] = transaction_model_input(payload) if user is not None else payload
            if user is not None:
                prior = existing_receipt(self.store.path, operation, payload)
                if prior is not None:
                    receipt = {**prior, "status": "already_committed", "return_value": prior}
                    result.update(action=prior["arguments"]["action"], recorded_verdict=prior, ledger_saved=True,
                                  replayed=True, execution_results={"transaction": receipt, "devices": []})
                    result["loan_db"] = loan_items_only(read_ledger(self.store.path, user))
                    return

            result["model"] = attempt.model
            model_call_start = len(trace)
            output = decide_with_model(model_args, payload)
            model_call_start = None
            result["model_output"] = output
            self.execute_tools(operation, payload, user, output, result)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            result["error"] = str(error)
        except Exception as error:
            result["error"] = "대여·반납 처리 중 오류가 발생했습니다."
            print(f"함수 호출 시연 오류 {error!r}", file=sys.stderr, flush=True)
        finally:
            if model_call_start is not None and len(trace) > model_call_start:
                result["failed_model_call_index"] = len(trace) - 1
            if "model_output" in result and not result.get("replayed"):
                try:
                    result["answer"] = request_guidance(model_args, result, ITEM_LABELS)
                except Exception as error:
                    result["guidance_error"] = str(error)
                    if trace and trace[-1]["stage"] == "guidance":
                        trace[-1].setdefault("error", str(error))
            result["duration_s"] = round(monotonic() - started, 2)
            try:
                inspection = dict(yolo=live[0], weight_sensor=live[1]) if live is not None else None
                attempt.finish("finished", result, trace, inspection)
            except (OSError, ValueError, TypeError) as error:
                result["log_error"] = "실행 로그를 마무리하지 못했습니다."
                print(f"실행 로그 저장 오류 {error!r}", file=sys.stderr, flush=True)
            with self.lock:
                self.result, self.running = result, False


def configure_function_calling(app, demo):
    app.config["MAX_CONTENT_LENGTH"] = 16384
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    @app.get("/")
    def index():
        return render_template("function-calling.html", title=PAGE_TITLE, sample_user=demo.sample_user,
                               model_labels=MODEL_LABELS, item_labels=ITEM_LABELS)

    @app.get("/preview.jpg")
    def preview():
        with demo.session.ready:
            jpeg = demo.session.jpeg
        if jpeg is None:
            return Response(status=204, headers={"Cache-Control": "no-store"})
        return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/state")
    def state():
        response = jsonify(demo.state())
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/models")
    def models():
        response = jsonify(demo.models())
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/evidence/<attempt_id>")
    def evidence(attempt_id):
        if not re.fullmatch(r"[a-f0-9]{32}", attempt_id):
            return jsonify(error="실행 로그를 찾을 수 없습니다."), 404
        try:
            log = (demo.training_log.directory / f"{attempt_id}.json").read_text(encoding="utf-8")
        except OSError:
            return jsonify(error="실행 로그를 찾을 수 없습니다."), 404
        return Response(log, mimetype="application/json", headers={"Cache-Control": "no-store"})

    @app.post("/api/<action>")
    def control(action):
        if action not in {"listen", "finish-recording", "tare", "lcd-check", "region", "model", "execute", "history"}:
            return jsonify(error="지원하지 않는 요청입니다."), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="JSON 요청이 필요합니다."), 400
        try:
            if action == "listen":
                demo.listen(body)
            elif action == "finish-recording":
                demo.finish_recording()
            elif action == "tare":
                demo.tare()
            elif action == "lcd-check":
                return jsonify(ok=True, ack=demo.check_lcd(body.get("operation")))
            elif action == "region":
                return jsonify(ok=True, region=demo.set_region(body.get("region")))
            elif action == "model":
                return jsonify(ok=True, selected_model=demo.select_model(body.get("model")))
            elif action == "history":
                response = jsonify(transaction_history(demo.store.path, request_identity(body)))
                response.headers["Cache-Control"] = "no-store"
                return response
            else:
                operation = demo.submit(body)
                return jsonify(ok=True, operation=operation), 202
        except (ValueError, RuntimeError) as error:
            return jsonify(error=str(error)), 409
        except OSError as error:
            print(f"실행 로그 저장 오류 {error!r}", file=sys.stderr, flush=True)
            return jsonify(error="실행 로그를 저장할 수 없습니다."), 500
        return jsonify(ok=True)
