"""Combined loan demonstration with individual camera and weight checks."""

from copy import deepcopy
from datetime import timedelta
import json
from math import isfinite
from threading import Thread
from time import monotonic
from uuid import uuid4

from flask import Response, jsonify, render_template, request

from agent.return_decision import R2Return, TOOL_PREFIX
from loan_system.loan import LoanConflict, today
from .inspection import ItemInspection
from .live import LiveSession, VoiceReturn, case_items, prepare_run, reset_scan
from .references import MEASURED_SOURCE, from_csv
from .utterances import transaction_request
from .weekly_catalog import KIT, KIT_PARTS, RETURN_ITEMS, USB_CABLE, WEEK_LABEL, WEEK_RANGE, missing_parts


PAGE_TITLE = "LabMate · 11–14주차 통합 대여·반납"
FULL_FRAME = (0., 0., 1., 1.)
TRANSACTION_PROMPT = """
LabMate의 {label} 요청을 판단한다. user_command는 요청 문장이며 {prefix}_request.items는 요청한 품목과 수량이다.
{prefix}_camera_counts는 품목을 올렸을 때 YOLO로 확인한 수량이다. 최종 프레임은 비어 있어도 된다.
weight.individual은 품목별 저울 실측값과 기준 비교다.
weight_validation이 passed가 아니면 {prefix}_failure를 호출한다. 불일치는 reason=weight_mismatch, 무게 기록 누락은 reason=missing_item이다.
카메라 수량 부족은 {prefix}_failure(reason=missing_item), rental_db의 {stock_key} 부족은 {prefix}_failure(reason={stock_reason})다.
세 조건을 모두 통과했을 때만 {prefix}_success(items={items})를 호출한다.
요청 품목과 수량을 유지하고 함수 하나만 호출한다.
""".strip()


def require_region(value):
    if (not isinstance(value, list) or len(value) != 4
            or any(type(v) not in (float, int) or not 0 <= v <= 1 or not isfinite(v) for v in value)):
        raise ValueError("영상에서 검수대를 둘러싸는 영역을 선택하세요.")
    left, top, right, bottom = value
    if right - left < .08 or bottom - top < .08:
        raise ValueError("검수대 전체가 들어오도록 영역을 넓혀 주세요.")
    return tuple(value)


class WeeklyR2(R2Return):
    supported_actions = ("return", "borrow")

    def __init__(self, directory, server, stock):
        super().__init__(directory, server, require_weight=True)
        self.stock = stock

    def request_tools(self, items, action="return"):
        tools = deepcopy(super().request_tools(items, action))
        for tool in tools:
            function = tool["function"]
            schema = {"type": "object", "additionalProperties": False,
                      "properties": {name: {"type": "integer", "enum": [quantity]} for name, quantity in items.items()}}
            if function["name"].endswith("_success"):
                schema["required"] = list(items)
            function["parameters"]["properties"]["items"] = schema
        return tools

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

    def camera_input(self, payload, scan, weight):
        action = payload["action"]
        prefix = TOOL_PREFIX[action]
        borrowing = action == "borrow"
        prompt = TRANSACTION_PROMPT.format(
            label="대여" if borrowing else "반납", prefix=prefix,
            stock_key="available" if borrowing else "user_rented",
            stock_reason="out_of_stock" if borrowing else "no_rental_record",
            items=json.dumps(payload["items"], ensure_ascii=False),
        )
        fields = {"yolo_counts": scan["counts"], f"{prefix}_camera_counts": self.return_camera_counts(payload, scan)}
        if KIT in payload["items"]:
            fields["kit_inspection"] = {"missing": sorted(KIT_PARTS.keys() - scan["inspection"]["parts"].keys())}
        return prompt, fields

    def transaction_context(self, store, payload):
        context = super().transaction_context(store, payload)
        if payload["action"] == "borrow":
            for name, row in context.items():
                row["available"] = max(0, self.stock.get(name, 0) - row["user_rented"])
        return context

    def require_stock(self, store, payload):
        borrowing = payload["action"] == "borrow"
        context = self.transaction_context(store, payload)
        key = "available" if borrowing else "user_rented"
        missing = [RETURN_ITEMS[name] for name, quantity in payload["items"].items()
                   if quantity > context[name][key]]
        if missing:
            message = "이미 대여 중인 품목입니다. " if borrowing else "미반납 기록이 없는 품목입니다. "
            raise LoanConflict(message + ", ".join(missing))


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

    def record_loan(self, store, payload):
        receipt = super().record_loan(store, payload)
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
        cases = [dict(key=WEEK_RANGE, title=WEEK_LABEL, items=stock),
                 dict(key="borrow", title=WEEK_LABEL, items=stock, preloaned=False)]
        directory = prepare_run(profile, cases, prefix="weekly", scenario="kit")
        r2 = WeeklyR2(directory, args.server, stock)
        session = WeeklySession(args, r2_return=r2)
        super().__init__(args, directory, profile, cases, r2, session, recorder_class)
        self.case = cases[0]
        self.request_action = None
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
            fresh = bool(self.result and self.result["ok"])
            if fresh or action != inspection.action or items != inspection.requested:
                inspection.set_request(action, items, tared=self.scale.state()["tared"], fresh=fresh)
                reset_scan(self.session)
                self.result = None
            self.requested, self.request_action = items, action

    def tare(self):
        with self.lock, self.session.ready:
            self.require_idle()
            if not self.requested:
                raise ValueError("대여 또는 반납 요청을 먼저 입력하세요.")
            self.scale.tare()
            self.session.inspection.reset_scale()
            reset_scan(self.session)

    def set_region(self, region):
        region = require_region(region)
        with self.lock, self.session.ready:
            self.require_idle()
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
            state["remaining"] = self.remaining_items(self.case)
            state["outstanding"] = sum(state["remaining"].values())
            state["available"] = {name: max(0, n - state["remaining"][name]) for name, n in case_items(self.case).items()}
        return state

    def request_transaction(self, action):
        with self.lock:
            self.require_idle()
            case = self.case
            if not self.requested or action != self.request_action:
                raise ValueError("음성이나 문장으로 해당 대여·반납 요청을 먼저 입력하세요.")
            if self.result and self.result["ok"]:
                raise ValueError("처리된 요청입니다. 새 요청을 입력하세요.")
            with self.session.ready:
                scan_id = self.session.data["scan"]["id"]
                request_id = self.session.inspection.request_id
            payload = dict(action=action, group=case["group"], student_id=case["student_id"],
                           items=self.requested.copy(), operation=uuid4().hex, scan_id=scan_id,
                           request_id=request_id, user_command=self.transcript, week=WEEK_RANGE, input_source=self.input_source)
            if action == "borrow":
                payload.update(borrower="LabMate 시연", phone="000-0000-0000", due_on=(today() + timedelta(days=7)).isoformat())
            self.result = None
            self.running = True
        Thread(target=self.perform_return, args=(case, payload), daemon=True).start()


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
        return jsonify(demo.state())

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
        }
        if action not in handlers:
            return jsonify(error="지원하지 않는 시연 요청입니다."), 404
        try:
            handlers[action]()
        except (LoanConflict, ValueError) as error:
            return jsonify(error=str(error)), 409
        return jsonify(ok=True)
