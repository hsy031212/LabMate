"""Combined loan demonstration with individual camera and weight checks."""

from collections import Counter, defaultdict
from datetime import timedelta
import json
from threading import Thread
from time import monotonic
from uuid import uuid4

from flask import Response, jsonify, render_template, request

from agent import rag
from agent.return_decision import R2Return, TOOL_PREFIX, write_json
from loan_system.loan import LoanConflict, today
from .identity import name_key, spoken_identity, student_identity
from .inspection import ItemInspection
from .live import FULL_FRAME, LiveSession, VoiceReturn, case_items, prepare_run, require_region, reset_scan
from .planning import PLAN_PROMPT, plan_tools, report_request
from .references import MEASURED_SOURCE, from_csv
from .utterances import transaction_request
from .weekly_catalog import KIT, KIT_PARTS, RETURN_ITEMS, USB_CABLE, WEEK_LABEL, WEEK_RANGE, missing_parts


PAGE_TITLE = "LabMate · 11–14주차 통합 대여·반납"
SAMPLE_BORROWER = {"group": "1", "student_id": "2026000000", "borrower": "시연학생"}

PLAN_FAILURE_MESSAGES = {
    "missing_item": "카메라 검출 또는 개별 계량 기록이 부족합니다.",
    "weight_mismatch": "저울 실측값이 품목 기준 범위를 벗어났습니다.",
    "out_of_stock": "대여 가능한 수량이 부족합니다.",
    "no_rental_record": "요청 수량 또는 입력한 대여자에 맞는 장부 기록이 없습니다.",
    "unsupported_item": "요청한 품목을 지원하지 않습니다.",
}


class WeeklyR2(R2Return):
    supported_actions = ("return", "borrow")

    def __init__(self, directory, server, stock):
        super().__init__(directory, server, require_weight=True)
        self.stock = stock
        self.plan_tools = plan_tools(self.tools, stock)
        self.weight_ranges = {name: [float(grams - tolerance), float(grams + tolerance)]
                              for name, (grams, tolerance) in self.weights.references.items() if name in stock}

    def request_tools(self, items, action="return"):
        return self.plan_tools

    def evaluate_return_weight(self, payload, scan, *, after, wait=False):
        measured = scan["inspection"]["measured"]
        individual = {name: self.weights.compare_item(name, measured[name]["weight"]["measured_g"])
                      for name in payload["items"] if name in measured}
        for weight in individual.values():
            if weight["status"] != "passed":
                return dict(weight, individual=individual)
        if missing := payload["items"].keys() - individual.keys():
            return dict(status="item_weight_missing", individual=individual, missing_items=sorted(missing))
        return dict(status="passed", individual=individual)

    def return_camera_counts(self, payload, scan, *, raw=False):
        inspection = scan["inspection"]
        counts = {name: 1 for name in payload["items"] if name in inspection["sightings"]}
        if KIT in counts and not KIT_PARTS.keys() <= inspection["parts"].keys():
            del counts[KIT]
        return counts

    def decision_input(self, attempt, store, payload, scan, confidence, weight):
        identity = payload.get("borrower_identity")
        loans = self.ledger_loans(store, payload["ledger"])
        people = self.roster(loans)
        on_loan = Counter()
        for row in people.values():
            on_loan.update(row["items"])
        if identity is None:
            open_loans = [{"items": row["items"]} for row in people.values()]
        else:
            records = {}
            for loan in loans:
                if loan.student_id == identity["student_id"]:
                    key = self.borrower_key(loan.group, loan.student_id, loan.borrower)
                    records[key] = dict(group=loan.group, student_id=loan.student_id, borrower=loan.borrower,
                                        items=people.get(key, {}).get("items", {}))
            open_loans = list(records.values())
        inspection = scan["inspection"]
        return PLAN_PROMPT, {
            "phase": payload["phase"],
            "user_command": payload["user_command"],
            "input_source": payload.get("input_source"),
            "item_names": {name: RETURN_ITEMS[name] for name in self.stock},
            "loads": inspection["loads"],
            "weight_ranges_g": self.weight_ranges,
            "kit_parts": list(KIT_PARTS),
            "kit_parts_seen": sorted(inspection["parts"]),
            "available_stock": {name: max(0, capacity - on_loan[name]) for name, capacity in self.stock.items()},
            "open_loans": open_loans,
            "borrower_identity": identity,
        }

    @staticmethod
    def in_ledger(loan, ledger):
        return ledger != "borrow" or not loan.loan_id.startswith(f"demo-{WEEK_RANGE}-")

    def ledger_loans(self, store, ledger):
        date = today()
        return [loan for loan in self.read_loans(store) if self.in_ledger(loan, ledger)
                and (loan.borrowed_on is None or loan.borrowed_on <= date)]

    @staticmethod
    def borrower_key(group, student_id, borrower):
        return int(group), student_id, name_key(borrower)

    def roster(self, loans):
        people = {}
        for loan in loans:
            if loan.remaining <= 0:
                continue
            key = self.borrower_key(loan.group, loan.student_id, loan.borrower)
            row = people.setdefault(key, dict(group=loan.group, student_id=loan.student_id, borrower=loan.borrower,
                                              items=Counter(), sample=loan.loan_id.startswith(f"demo-{WEEK_RANGE}-")))
            row["items"][loan.item] += loan.remaining
        return people

    def transaction_context(self, store, payload):
        loans = self.ledger_loans(store, payload["ledger"])
        people = self.roster(loans)
        requested = payload["items"]
        borrowed = Counter()
        for row in people.values():
            borrowed.update(row["items"])
        identity = payload.get("borrower_identity")
        record = None
        if identity is None:
            # A return can proceed to identity capture when a single borrower holds the requested set.
            rented = max((row["items"] for row in people.values()), default=Counter(),
                         key=lambda counts: sum(min(counts[name], quantity) for name, quantity in requested.items()))
        else:
            key = self.borrower_key(**identity)
            rented = people.get(key, {}).get("items", Counter())
            known = next((loan for loan in loans if (loan.group, loan.student_id) == key[:2]), None)
            if known is not None:
                record = dict(group=known.group, student_id=known.student_id, borrower=known.borrower,
                              matches=name_key(known.borrower) == key[2])
            elif payload["action"] == "return":
                record = {"matches": False}
        context = {name: dict(user_rented=rented[name], available=max(0, self.stock[name] - borrowed[name]))
                   for name in requested}
        if record is not None:
            context["borrower_record"] = record
        return context

    def require_stock(self, store, payload):
        borrowing = payload["action"] == "borrow"
        context = self.transaction_context(store, payload)
        if not context.get("borrower_record", {}).get("matches", True):
            raise LoanConflict("입력한 조·학번·이름이 장부의 대여자 정보와 일치하지 않습니다.")
        key = "available" if borrowing else "user_rented"
        missing = [RETURN_ITEMS[name] for name, quantity in payload["items"].items()
                   if quantity > context[name][key]]
        if missing:
            message = "이미 대여 중인 품목입니다. " if borrowing else "미반납 기록이 없는 품목입니다. "
            raise LoanConflict(message + ", ".join(missing))

    def review_proposal(self, attempt, payload, call):
        if attempt.approved:
            return
        if call and len(call) == 2 and call[0] == f'{TOOL_PREFIX[payload["action"]]}_failure':
            reason = call[1].get("reason")
            if isinstance(reason, str) and reason in PLAN_FAILURE_MESSAGES:
                raise LoanConflict(PLAN_FAILURE_MESSAGES[reason])
        raise LoanConflict("Qwen이 요청과 일치하는 검수 함수를 호출하지 못했습니다.")

    def return_loan_filter(self, payload):
        identity = self.borrower_key(**payload["borrower_identity"])
        return lambda loan: (self.in_ledger(loan, payload["ledger"])
                             and self.borrower_key(loan.group, loan.student_id, loan.borrower) == identity)


class WeeklySession(LiveSession):
    region = FULL_FRAME
    preview_width = 800
    preview_quality = 72

    def __init__(self, args, r2_return):
        super().__init__(args, r2_return=r2_return)
        self.inspection = ItemInspection(r2_return.weights, r2_return.directory)

    def predict_frame(self, model, frame, device):
        with self.ready:
            region = self.region
        return model.detect(frame, region, self.args.conf)

    def update_r2_scan(self, evidence):
        self.inspection.observe(evidence)
        evidence["inspection"] = self.inspection.snapshot()
        super().update_r2_scan(evidence)

    @staticmethod
    def require_detected(items, available):
        if missing := missing_parts(items, available):
            names = ", ".join(RETURN_ITEMS[name] for name in missing)
            raise LoanConflict(f"개별 검수가 필요한 품목이 있습니다. {names}")

    def record_loan(self, store, payload, *, preview=False):
        receipt = super().record_loan(store, payload, preview=preview)
        if not preview:
            reset_scan(self)
        return receipt


class WeeklyDemo(VoiceReturn):
    voice_scope = "대여·반납"

    def __init__(self, args, recorder_class):
        profile = from_csv(args.reference_csv)
        self.return_items = RETURN_ITEMS.copy()
        usb_reference = profile["reference_origin"].get(USB_CABLE, {})
        if usb_reference.get("source") != MEASURED_SOURCE:
            del self.return_items[USB_CABLE]
        if missing := self.return_items.keys() - profile["weight_db"].keys():
            raise ValueError("중량 기준표의 누락 품목을 확인하세요. " + ", ".join(RETURN_ITEMS[name] for name in sorted(missing)))
        stock = dict.fromkeys(self.return_items, 1)
        cases = [dict(key=WEEK_RANGE, title=WEEK_LABEL, items=stock, **SAMPLE_BORROWER),
                 dict(key="borrow", title=WEEK_LABEL, items=stock, preloaned=False)]
        directory = prepare_run(profile, cases, prefix="weekly", scenario="kit")
        r2 = WeeklyR2(directory, args.server, stock)
        session = WeeklySession(args, r2_return=r2)
        super().__init__(args, directory, profile, cases, r2, session, recorder_class)
        self.case = cases[0]
        self.request_action = None
        self.pending_identity = None
        self.identity_transcript = self.identity_message = ""
        reset_scan(self.session)

    def load_detector(self, device):
        from .kit_detection import KitDetector
        return KitDetector(self.session.args, device, self.return_items)

    def require_idle(self):
        if self.busy():
            raise ValueError("진행 중인 대여·반납 검수가 끝난 뒤 사용하세요.")

    def parse_request(self, text):
        return transaction_request(text, case_items(self.case))

    def accept_request(self, text):
        self.requested = None
        action, items = self.parse_request(text)
        with self.session.ready:
            if not self.session.loan_operations:
                self.case = self.cases[1 if action == "borrow" else 0]
            inspection = self.session.inspection
            fresh = self.pending_identity is not None or bool(self.result and self.result["ok"])
            if fresh or action != inspection.action or items != inspection.requested:
                inspection.set_request(action, items, tared=self.scale.state()["tared"], fresh=fresh)
                reset_scan(self.session)
                self.result = None
            self.pending_identity = None
            self.identity_transcript = self.identity_message = ""
            self.requested, self.request_action = items, action

    def tare(self):
        with self.lock, self.session.ready:
            self.require_idle()
            if self.pending_identity:
                raise ValueError("대여자 확인을 마치거나 새 요청을 입력하세요.")
            if not self.requested:
                raise ValueError("대여 또는 반납 요청을 먼저 입력하세요.")
            self.scale.tare()
            self.session.inspection.reset_scale()
            reset_scan(self.session)

    def set_region(self, region):
        region = require_region(region)
        with self.lock, self.session.ready:
            self.require_idle()
            if self.pending_identity:
                raise ValueError("대여자 확인을 마치거나 새 요청을 입력하세요.")
            self.session.region = region
            reset_scan(self.session)

    def state(self):
        with self.lock:
            state = dict(running=self.running, result=self.result, **self.voice_state(),
                         action=self.request_action if self.requested else None, ledger=self.case["key"])
            with self.session.ready:
                state.update(self.camera_state())
                state["region"] = self.session.region
                state["inspection"] = self.session.inspection.snapshot()
            state["scale"] = self.scale.state()
            borrowers = list(self.r2.roster(self.r2.ledger_loans(self.store, self.case["key"])).values())
            counts = Counter()
            for row in borrowers:
                counts.update(row["items"])
            state["remaining"] = {name: counts[name] for name in self.return_items}
            state["outstanding"] = sum(state["remaining"].values())
            state["available"] = {name: max(0, n - state["remaining"][name]) for name, n in case_items(self.case).items()}
            state["borrowers"] = borrowers
            state["identity"] = dict(operation=self.pending_identity["operation"], transcript=self.identity_transcript,
                                     message=self.identity_message) if self.pending_identity else None
        return state

    def remaining_items(self, case):
        counts = Counter()
        for loan in self.r2.ledger_loans(self.store, case["key"]):
            counts[loan.item] += loan.remaining
        return {name: counts[name] for name in self.return_items}

    def request_transaction(self, action):
        with self.lock:
            self.require_idle()
            case = self.case
            if not self.requested or action != self.request_action:
                raise ValueError("음성이나 문장으로 해당 대여·반납 요청을 먼저 입력하세요.")
            if self.pending_identity:
                raise ValueError("검수를 통과했습니다. 대여자 정보를 확인하세요.")
            if self.result and self.result["ok"]:
                raise ValueError("처리된 요청입니다. 새 요청을 입력하세요.")
            with self.session.ready:
                scan_id = self.session.data["scan"]["id"]
                request_id = self.session.inspection.request_id
            payload = dict(action=action, group=case["group"], student_id=case["student_id"],
                           items=self.requested.copy(), operation=uuid4().hex, scan_id=scan_id,
                           request_id=request_id, user_command=self.transcript, week=WEEK_RANGE, input_source=self.input_source,
                           phase="inspection", ledger=case["key"])
            if action == "borrow":
                payload.update(borrower="LabMate 시연", phone="000-0000-0000", due_on=(today() + timedelta(days=7)).isoformat())
            self.result = None
            self.running = True
        Thread(target=self.perform_return, args=(case, payload), daemon=True).start()

    def complete_result(self, case, payload, result):
        super().complete_result(case, payload, result)
        if result["phase"] == "inspection" and result["ok"]:
            self.pending_identity = payload
            self.identity_transcript = ""
            try:
                self.start_identity_recording()
            except ValueError as error:
                self.identity_message = f"{error} 조·학번·이름을 직접 입력할 수 있습니다."
        elif result["phase"] == "transaction":
            if result["ok"]:
                self.pending_identity = None
                self.identity_transcript = self.identity_message = ""
            else:
                self.identity_message = result["message"]

    @staticmethod
    def model_trace(inputs):
        return inputs

    def transaction_effects(self, path, result):
        if result["ok"]:
            preview = result["phase"] == "inspection"
            outcome, color = ("identity_pending", "yellow") if preview else ("saved", "green")
        else:
            outcome, color = "blocked", "red"
        hardware = self.scale.set_indicator(color)
        result["actuator"] = hardware
        facts = dict(action=result["action"], outcome=outcome, detail=result["message"],
                     arduino_ack=hardware["ack"] if hardware["confirmed"] else None,
                     lcd=hardware["lcd"])
        write_json(path / "act_result.json", facts | {"hardware": hardware})
        request = report_request(facts)
        write_json(path / "llm_report_request.json", request)
        try:
            response = rag.request_json(self.r2.server + "/v1/chat/completions", request, timeout=15)
            write_json(path / "llm_report_response.json", response)
            message = json.loads(response["choices"][0]["message"]["content"])
            summary = message["summary"].strip()
            if message["outcome"] != outcome or not summary or len(summary) > 300:
                raise ValueError("보고가 실행 기록과 일치하지 않습니다.")
            result["llm_report"] = summary
        except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            result["llm_report_error"] = str(error)

    def start_identity_recording(self):
        self.require_voice()
        self.identity_transcript = ""
        self.identity_message = "대여자 확인을 위해 마이크를 준비합니다."
        self.voice_status, self.voice_message = "starting", "대여자 확인 마이크 준비 중"
        Thread(target=self.capture_identity, daemon=True).start()

    def require_identity_plan(self, operation):
        self.require_idle()
        if not self.pending_identity or self.pending_identity["operation"] != operation:
            raise ValueError("대여자 정보를 받을 검수 결과를 새로 확인하세요.")

    def retry_identity(self, operation):
        with self.lock:
            self.require_identity_plan(operation)
            self.start_identity_recording()

    def capture_identity(self):
        try:
            heard = self.voice.listen(
                self.session.stop,
                lambda: self.set_voice_state("recording", "조, 학번, 이름을 말씀하세요."),
                lambda: self.set_voice_state("transcribing", "대여자 정보 전사 중"),
                purpose="identity",
            )
        except (OSError, ValueError, RuntimeError) as error:
            with self.lock:
                self.identity_message = str(error)
                self.voice_status, self.voice_message = "error", str(error)
            return
        with self.lock:
            self.identity_transcript = heard
            self.voice_status, self.voice_message = "ready", "C270 마이크 준비됨"
            try:
                identity = spoken_identity(heard)
            except ValueError as error:
                self.identity_message = str(error)
            else:
                self.finish_identity(identity, "C270 마이크")

    def submit_identity(self, body):
        with self.lock:
            self.require_identity_plan(body.get("operation"))
            identity = student_identity(body.get("group"), body.get("student_id"), body.get("borrower"))
            self.finish_identity(identity, "키보드")

    def finish_identity(self, identity, source):
        payload = dict(self.pending_identity, phase="transaction", operation=uuid4().hex,
                       inspection_operation=self.pending_identity["operation"],
                       borrower_identity=identity, identity_input_source=source,
                       group=str(identity["group"]), student_id=identity["student_id"], borrower=identity["borrower"])
        self.result = None
        self.running = True
        self.identity_message = "대여자 정보와 장부를 확인 중입니다."
        Thread(target=self.perform_return, args=(self.case, payload), daemon=True).start()


def configure_weekly(app, demo):
    app.config["MAX_CONTENT_LENGTH"] = 8192
    app.json.ensure_ascii = False

    @app.get("/")
    def index():
        return render_template("weekly-demo.html", kit_parts=KIT_PARTS, return_items=demo.return_items,
                               usb_reference_pending=USB_CABLE not in demo.return_items, kit_item=KIT,
                               title=PAGE_TITLE, week_label=WEEK_LABEL)

    @app.get("/stream")
    def stream():
        return Response(demo.session.stream(), mimetype="multipart/x-mixed-replace; boundary=frame",
                        headers={"Cache-Control": "no-store"})

    @app.get("/preview.jpg")
    def preview():
        previous = request.args.get("after", type=int)
        session = demo.session
        with session.ready:
            jpeg, sequence, captured = session.jpeg, session.sequence, session.jpeg_time
        headers = {"Cache-Control": "no-store"}
        age = monotonic() - captured
        if session.stop.is_set() or jpeg is None or sequence == previous or age > 1:
            return Response(status=204, headers=headers)
        headers.update({"X-Frame-Sequence": str(sequence), "X-Frame-Age-Ms": str(round(age * 1000))})
        return Response(jpeg, mimetype="image/jpeg", headers=headers)

    @app.get("/api/state")
    def state():
        response = jsonify(demo.state())
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/api/<action>")
    def control(action):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="JSON 요청이 필요합니다."), 400
        handlers = {
            "region": lambda: demo.set_region(body.get("region")),
            "listen": demo.listen,
            "utterance": lambda: demo.manual_request(body.get("text")),
            "tare": demo.tare,
            "borrow": lambda: demo.request_transaction("borrow"),
            "return": lambda: demo.request_transaction("return"),
            "identity-listen": lambda: demo.retry_identity(body.get("operation")),
            "identity": lambda: demo.submit_identity(body),
        }
        if action not in handlers:
            return jsonify(error="지원하지 않는 시연 요청입니다."), 404
        try:
            handlers[action]()
        except (LoanConflict, ValueError) as error:
            return jsonify(error=str(error)), 409
        return jsonify(ok=True)
