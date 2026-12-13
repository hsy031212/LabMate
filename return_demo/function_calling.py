"""Web transactions using the fine-tuned Qwen with LabMate's live inputs."""

from pathlib import Path
import re
import sqlite3
import sys
from threading import Thread
from types import SimpleNamespace
from uuid import uuid4

from flask import Response, jsonify, render_template, request

from agent import rag
from check_materials import detection_boxes, detection_objects, load_inference_model
from loan_system.loan import LoanConflict, LoanStore
from .fc.client import decide_with_model
from .fc.commands import WEEK, expand_short_command, route
from .fc.contract import EMPTY_KIT_BOX, tool_output
from .fc.device import UnoTools
from .fc.ledger import existing_receipt, read_ledger, record_success
from .fc.requests import rag_answer, weekly_items
from .fc.training_log import TrainingLog
from .identity import student_identity
from .live import FULL_FRAME, LiveSession, VoiceReturn, crop_region, prepare_run, require_region, reset_scan
from .references import from_json


PAGE_TITLE = "LabMate · Qwen 대여·반납"
DEFAULT_PORT = 5020
LEGACY_RAG_SERVER = "http://127.0.0.1:8081"
DEMO_USER = {"group_number": 1, "representative_name": "시연학생", "student_id": "2026000000"}
MODEL_LABELS = {"labmate-qwen3-loans": "Qwen3 0.6B · 거래 튜닝", "labmate-qwen3-1.7b": "Qwen3 1.7B"}


def request_model_ids(server):
    try:
        data = rag.request_json(server.rstrip("/") + "/v1/models", timeout=4)
        return list(dict.fromkeys(row["id"] for row in data["data"]
                                  if isinstance(row.get("id"), str) and row["id"]))
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError("거래 모델 목록을 불러오지 못했습니다.") from error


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
    voice_scope = "대여·반납 또는 조회"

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
        session = FunctionSession(args)
        super().__init__(args, directory, profile, cases, None, session, recorder_class, store=store)
        self.args = args
        self.references = profile["weight_db"]
        self.selected_model = args.transaction_model
        self.model_ids = [self.selected_model]
        self.training_log = TrainingLog(directory, self.selected_model)

    def load_detector(self, device):
        return self.session.load_detector(device)

    def parse_request(self, text):
        return route(text)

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

    def submit(self, body):
        with self.lock:
            model = body.get("model", self.selected_model)
            known = isinstance(model, str) and model in self.model_ids
            attempt = self.training_log.begin(body, model if known else self.selected_model, self.transcript)
            try:
                if not known:
                    raise ValueError("거래 모델 서버에서 제공하는 모델을 선택하세요.")
                return self._start_request(body, attempt)
            except (ValueError, RuntimeError, OSError) as error:
                attempt.finish("rejected", {"error": str(error), "ledger_saved": False})
                raise

    def _start_request(self, body, attempt):
        if self.busy():
            raise ValueError("진행 중인 요청이 끝난 뒤 사용하세요.")
        command = body.get("user_command", self.transcript)
        if not isinstance(command, str) or not 1 <= len(command.strip()) <= 2000:
            raise ValueError("명령을 말하거나 입력하세요.")
        command = command.strip()
        action = route(command)
        operation = body.get("operation", uuid4().hex)
        if not isinstance(operation, str) or not re.fullmatch(r"[a-f0-9]{32}", operation):
            raise ValueError("거래 요청 ID를 확인하세요.")
        user = None
        live = None
        if action in ("borrow", "return"):
            kit_on_scale = body.get("kit_on_scale", False)
            if type(kit_on_scale) is not bool:
                raise ValueError("키트 상자 사용 여부를 확인하세요.")
            group, student_id, name = (body.get(key, "") for key in
                                       ("group_number", "student_id", "representative_name"))
            if type(group) not in (int, str) or not isinstance(student_id, str) or not isinstance(name, str):
                raise ValueError("조 번호·대표자 성명·학번을 확인하세요.")
            identity = student_identity(group, student_id, name)
            user = {"group_number": identity["group"], "representative_name": identity["borrower"],
                    "student_id": identity["student_id"]}
            yolo, sensor = self.live_inputs()
            if kit_on_scale:
                sensor = {**sensor, "container": EMPTY_KIT_BOX}
            live = yolo, sensor
        if command != self.transcript:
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

    def payload(self, command, user, live):
        yolo, sensor = live
        rag_list = weekly_items(command, self.rag_server()) if WEEK.search(command) else []
        loans = read_ledger(self.store.path, user) if route(command) == "return" else []
        reference_items = [box["name"] for box in yolo]
        if container := sensor.get("container"):
            reference_items.append(container)
        return {"user_command": expand_short_command(command), "yolo": yolo, "weight_sensor": sensor,
                "weight_db": {name: self.references[name] for name in reference_items if name in self.references},
                "RAG_list": rag_list, "loan_db": loans, "user": user}

    def perform(self, operation, command, action, user, live, attempt):
        trace = []
        model_args = SimpleNamespace(transaction_model=attempt.model, transaction_server=self.args.transaction_server,
                                     model_trace=trace)
        result = dict(operation=operation, action=action, user_command=command, ledger_saved=False,
                      training_log=attempt.relative_path)
        try:
            if action == "rag":
                result["model"] = rag.MODEL
                result["answer"] = rag_answer(command, self.rag_server())
                return

            payload = self.payload(command, user, live) if user is not None else command
            result["model_input"] = payload
            if user is not None:
                prior = existing_receipt(self.store.path, operation, payload)
                if prior is not None:
                    result.update(model_output=tool_output(prior), ledger_saved=True, replayed=True,
                                  loan_db=read_ledger(self.store.path, user))
                    return

            result["model"] = attempt.model
            output = decide_with_model(model_args, payload)
            result["model_output"] = output
            if user is not None:
                verdict = output["tool_calls"][0]["function"]
                if verdict["arguments"]["action"] != action:
                    raise ValueError("Qwen의 대여·반납 유형이 요청과 다릅니다.")
                if verdict["name"] == "transaction_success":
                    if not self.scale.state()["connected"]:
                        raise RuntimeError("장부를 기록하기 전에 Uno 연결을 확인하세요.")
                    saved = record_success(self.store.path, operation, payload, verdict)
                    result["ledger_saved"] = True
                    if saved != verdict:
                        result.update(model_output=tool_output(saved), replayed=True,
                                      loan_db=read_ledger(self.store.path, user))
                        return
                result["loan_db"] = read_ledger(self.store.path, user)
            result["hardware"] = self.scale.use_device(lambda port, read: UnoTools(port, read).apply(output))
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            result["error"] = str(error)
        except Exception as error:
            result["error"] = "대여·반납 처리 중 오류가 발생했습니다."
            print(f"함수 호출 시연 오류 {error!r}", file=sys.stderr, flush=True)
        finally:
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

    @app.get("/")
    def index():
        return render_template("function-calling.html", sample_user=DEMO_USER if not demo.args.loan_db else None)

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

    @app.post("/api/<action>")
    def control(action):
        if action not in {"listen", "finish-recording", "tare", "region", "model", "execute"}:
            return jsonify(error="지원하지 않는 요청입니다."), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="JSON 요청이 필요합니다."), 400
        try:
            if action == "listen":
                demo.listen()
            elif action == "finish-recording":
                demo.finish_recording()
            elif action == "tare":
                demo.tare()
            elif action == "region":
                return jsonify(ok=True, region=demo.set_region(body.get("region")))
            elif action == "model":
                return jsonify(ok=True, selected_model=demo.select_model(body.get("model")))
            else:
                operation = demo.submit(body)
                return jsonify(ok=True, operation=operation), 202
        except (ValueError, RuntimeError) as error:
            return jsonify(error=str(error)), 409
        except OSError as error:
            print(f"실행 로그 저장 오류 {error!r}", file=sys.stderr, flush=True)
            return jsonify(error="실행 로그를 저장할 수 없습니다."), 500
        return jsonify(ok=True)
