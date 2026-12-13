"""Camera preview, scale, and isolated loan records shared by the live demos."""

from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
from tempfile import mkdtemp
from threading import Lock, Thread
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

from agent.return_decision import TEST_ROOT
from agent.return_weight import CONFIG_NAME
from check_materials import Session
from loan_system.loan import Loan, LoanConflict, LoanStore, today
from .devices import Scale, Voice
from .references import write_atomic


FULL_FRAME = (0., 0., 1., 1.)


def require_region(value):
    if (not isinstance(value, list) or len(value) != 4
            or any(type(v) not in (float, int) or not 0 <= v <= 1 for v in value)):
        raise ValueError("영상에서 검수대를 둘러싸는 영역을 선택하세요.")
    left, top, right, bottom = value
    if right - left < .08 or bottom - top < .08:
        raise ValueError("검수대 전체가 들어오도록 영역을 넓혀 주세요.")
    return tuple(value)


def crop_region(frame, region):
    height, width = frame.shape[:2]
    left, top, right, bottom = (round(value * size) for value, size in zip(region, (width, height, width, height)))
    return frame[top:bottom, left:right], left, top


def case_items(case):
    if "items" in case:
        return case["items"]
    return {case["item"]: 1} if case["item"] else {}


def prepare_run(profile, cases, *, prefix="live", scenario="demo"):
    TEST_ROOT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y%m%d-%H%M%S-")
    directory = Path(mkdtemp(prefix=f"{prefix}-{stamp}", dir=TEST_ROOT)) / scenario
    directory.mkdir(mode=0o700)
    write_atomic(directory / CONFIG_NAME, profile)
    date = today()
    loans = []
    for order, case in enumerate(cases, 1):
        case.update(order=order)
        case.setdefault("group", str(9100 + order))
        case.setdefault("student_id", f"LABMATE-DEMO-{order}")
        if not case.get("preloaned", True):
            continue
        for name, quantity in case_items(case).items():
            loan_id = f"demo-{case['key']}-{name}" if "items" in case else f"demo-{case['key']}"
            loans.append(Loan(loan_id, int(case["group"]), case.get("borrower", "LabMate 시연"), case["student_id"],
                              "000-0000-0000", name, quantity, 0, date - timedelta(days=1),
                              date + timedelta(days=7), None))
    store = LoanStore(directory / "loans.sqlite3")
    with store._locked() as db:
        store._insert(db, loans)
    write_atomic(directory / "plan.json", cases)
    return directory


def reset_scan(session):
    with session.ready:
        session.r2_scan = session.overlay = session.scan_jpeg = None
        session.data["scan"] = dict(id=uuid4().hex, items=[], live=True, ready=False)
        session.ready.notify_all()


class LiveSession(Session):
    preview_max_age = .5

    def update_overlay(self, captured, boxes, confirmed):
        remaining = confirmed.copy() if confirmed is not None else Counter()
        overlay = []
        refreshed = set()
        for box in boxes:
            name = box[0]
            if remaining[name] > 0:
                overlay.append((captured, box))
                refreshed.add(name)
                remaining[name] -= 1
        for seen, box in self.overlay or ():
            name = box[0]
            if name not in refreshed and remaining[name] > 0 and captured - seen < self.preview_max_age:
                overlay.append((seen, box))
                remaining[name] -= 1
        self.overlay = overlay


class LiveReturn:
    def __init__(self, directory, profile, cases, r2, session, serial_port, *, store=None):
        self.directory, self.profile, self.cases = directory, profile, cases
        self.r2, self.session = r2, session
        self.store = r2.open_store() if store is None else store
        self.scale = Scale(serial_port, directory, session.stop)
        self.lock = Lock()
        self.case = None
        self.running = False
        self.result = None
        self.completed = {}

    def busy(self):
        return self.running

    def tare(self):
        with self.lock:
            if self.running:
                raise ValueError("반납 검수 중에는 영점을 다시 잡을 수 없습니다.")
            self.scale.tare()

    def outstanding(self, case):
        return sum(self.remaining_items(case).values())

    def remaining_items(self, case):
        context = self.r2.camera_context(self.store, case["group"], case["student_id"], case_items(case))
        return {name: row["user_rented"] for name, row in context.items()}

    def perform_return(self, case, payload):
        before = None
        result = {}
        try:
            before = self.outstanding(case)
            receipt = self.session.record_loan(self.store, payload, preview=payload.get("phase") == "inspection")
            result = dict(ok=True, message=receipt["message"])
        except (LoanConflict, ValueError, OSError, RuntimeError) as error:
            result = dict(ok=False, message=str(error))
        except Exception as error:
            result = dict(ok=False, message="반납 처리 중 오류가 발생했습니다.")
            print(f"반납 시연 오류 {error!r}", file=sys.stderr, flush=True)
        finally:
            result.update(before=before, input=payload["user_command"], operation=payload["operation"],
                          action=payload["action"], input_source=payload.get("input_source"),
                          phase=payload.get("phase", "transaction"))
            if "borrower_identity" in payload:
                result["borrower_identity"] = payload["borrower_identity"]
                result["identity_input_source"] = payload["identity_input_source"]
            try:
                result["after"] = self.outstanding(case)
                path = next((self.directory / "attempts").glob(f"{payload['operation']}-*"), None)
                if path is not None:
                    for key, filename in (("decision", "app_decision.json"), ("tool", "llm_call.json")):
                        data = path / filename
                        if data.is_file():
                            result[key] = json.loads(data.read_text(encoding="utf-8"))
                    request_log = path / "llm_request.json"
                    if request_log.is_file():
                        request = json.loads(request_log.read_text(encoding="utf-8"))
                        inputs = json.loads(request["messages"][1]["content"])
                        result["model_input"] = self.model_trace(inputs)
                        self.transaction_effects(path, result)
                write_atomic(self.directory / "latest_result.json", result)
            except (OSError, ValueError, RuntimeError) as error:
                print(f"시연 근거 기록 오류 {error!r}", file=sys.stderr, flush=True)
            finally:
                with self.lock:
                    self.complete_result(case, payload, result)

    def complete_result(self, case, payload, result):
        self.result, self.running = result, False
        self.completed[case["key"]] = result

    @staticmethod
    def model_trace(inputs):
        fields = ("user_command", "input_source", "return_camera_counts", "rent_camera_counts",
                  "weight", "weight_validation")
        return {name: inputs[name] for name in fields if name in inputs}

    def transaction_effects(self, path, result):
        pass

    def camera_state(self):
        with self.session.ready:
            status = self.session.data
            scan = status["scan"] or {}
            evidence = self.session.r2_scan
            now = monotonic()
            fresh = evidence and now - evidence["captured_monotonic"] <= 3
            preview = Counter(name for name, _, _ in self.session.preview_boxes(now))
            return dict(camera=status["camera_state"], camera_message=status["camera_message"],
                         fps=status["fps"], detector=status["detector_state"], model=status["model"],
                         detector_message=status["detector_message"], scan_ready=bool(fresh and scan.get("ready") and scan.get("live")),
                         detected=scan.get("items", []),
                         preview_detected=[dict(name=name, quantity=quantity) for name, quantity in sorted(preview.items())])


class VoiceReturn(LiveReturn):
    voice_scope = "반납"
    recording_prompt = None

    def __init__(self, args, directory, profile, cases, r2, session, recorder_class, *, store=None):
        super().__init__(directory, profile, cases, r2, session, args.serial_port, store=store)
        self.voice = Voice(args.speech_root, args.mic, recorder_class)
        self.voice_status = "loading"
        self.voice_message = "한국어 전사 모델 준비 중"
        self.transcript = self.input_source = ""
        self.requested = None

    def busy(self):
        return self.running or self.voice_status in ("starting", "recording", "transcribing")

    def voice_state(self):
        return dict(voice_status=self.voice_status, voice_message=self.voice_message, transcript=self.transcript,
                    input_source=self.input_source, requested=self.requested, voice_timing=self.voice.last_timing)

    def accept_request(self, text):
        self.requested = None
        self.requested = self.parse_request(text)

    def set_voice_state(self, state, message):
        with self.lock:
            self.voice_status, self.voice_message = state, message

    def require_voice(self):
        if self.voice_status == "loading":
            raise ValueError(self.voice_message)

    def check_voice(self):
        if self.session.stop.is_set():
            return
        try:
            self.voice.prewarm()
        except (OSError, ValueError, RuntimeError) as error:
            self.set_voice_state("error", str(error))
        else:
            if self.session.stop.is_set():
                self.voice.close()
            else:
                self.set_voice_state("ready", "C270 마이크 준비됨")

    def listen(self):
        with self.lock:
            self.start_recording()

    def start_recording(self, on_transcript=None):
        if self.busy():
            raise ValueError("현재 작업이 끝난 뒤 녹음하세요.")
        self.require_voice()
        self.voice_status, self.voice_message = "starting", "마이크 준비 중"
        self.transcript = self.input_source = ""
        self.requested = None
        try:
            Thread(target=self.capture_speech, args=(on_transcript,), daemon=True).start()
        except RuntimeError:
            self.voice_status, self.voice_message = "error", "녹음을 시작하지 못했습니다."
            raise

    def finish_recording(self):
        with self.lock:
            if self.voice_status == "recording":
                self.voice.finish_recording()

    def capture_speech(self, on_transcript=None):
        def recording():
            self.set_voice_state("recording", self.recording_prompt or f"{self.voice_scope}할 물품과 수량을 말씀하세요.")

        try:
            heard = self.voice.listen(self.session.stop, recording, lambda: self.set_voice_state(
                "transcribing", "녹음한 요청을 글로 변환 중"
            ))
        except (OSError, ValueError, RuntimeError) as error:
            self.set_voice_state("error", str(error))
            return
        with self.lock:
            self.transcript, self.input_source = heard, "C270 마이크"
            self.voice_status = "ready"
            try:
                if on_transcript is not None:
                    on_transcript(heard)
                    self.voice_message = "녹음한 요청을 판정하고 있습니다."
                    return
                self.accept_request(heard)
                timing = self.voice.last_timing or {}
                delay = timing.get("after_recording_ms")
                elapsed = f" · 전사 완료 {delay / 1000:.1f}초" if delay is not None else ""
                self.voice_message = f"녹음한 문장을 확인하고 요청을 실행하세요.{elapsed}"
            except (OSError, RuntimeError, ValueError) as error:
                self.voice_message = str(error)
                if on_transcript is not None:
                    self.voice_status = "error"

    def manual_request(self, text):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise ValueError("반납 요청 문장을 입력하세요.")
        with self.lock:
            if self.busy():
                raise ValueError("현재 작업이 끝난 뒤 문장을 입력하세요.")
            self.transcript = text.strip()
            self.input_source = "키보드"
            self.accept_request(self.transcript)
            self.voice_message = f"입력한 {self.voice_scope} 요청 확인"
