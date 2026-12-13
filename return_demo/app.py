"""Put a browser around the existing LabMate R2 camera, weight and loan checks."""

import argparse
from collections import Counter
from http.client import HTTPConnection, HTTPException
import os
from pathlib import Path
import random
import signal
import sys
from threading import Thread
from uuid import uuid4

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.serving import WSGIRequestHandler, make_server

from agent.return_decision import R2Return
from agent.return_weight import CONFIG_NAME
from check_materials import run_camera, run_detector
from loan_system.loan import LoanConflict
from .live import LiveSession, VoiceReturn, prepare_run, reset_scan
from .references import from_csv, write_atomic
from .transcribe import NATIVE_CHECKPOINT, PYTORCH_CHECKPOINT
from .utterances import voice_item


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "return_demo" / "weight-references.csv"
DEFAULT_WEIGHT_DB = ROOT.parent / "function_calling_mat" / "need_files" / "data" / "weight_db.json"
SPEECH_WORKTREE = ROOT.parent / "LabMate-speech-korean-stt"
WHISPER_CHECKPOINTS = (NATIVE_CHECKPOINT, PYTORCH_CHECKPOINT)
PAGE_TITLE = "LabMate · 물품 반납 시연"
CASES = [
    dict(key="normal", title="정상 반납", item="jetson_box", instruction="빈 Jetson 원박스만 상판에 올립니다.",
         phrase="젯슨 원박스 한 개를 반납합니다."),
    dict(key="missing", title="물품 누락", item="hdmi_cable", instruction="상판을 비운 상태로 반납을 요청합니다.",
         phrase="HDMI 케이블 한 개를 반납합니다."),
    dict(key="weight", title="무게 불일치", item="jetson_box",
         instruction="원박스 안에 HDMI 케이블을 넣고 원박스만 상판에 올립니다.",
         phrase="젯슨 원박스 한 개를 반납합니다."),
]


def prepare(args):
    profile = from_csv(args.reference_csv)
    cases = [dict(case) for case in CASES]
    random.SystemRandom().shuffle(cases)
    directory = prepare_run(profile, cases)
    write_atomic(ROOT / "data" / CONFIG_NAME, profile)
    return directory, profile, cases


class DemoSession(LiveSession):
    def predict_frame(self, model, frame, device):
        from .detection import recover_components

        detection = super().predict_frame(model, frame, device)
        return recover_components(model, frame, detection, device=device, confidence=self.args.conf)

    @staticmethod
    def require_detected(items, available):
        if Counter(items) != Counter(available):
            raise LoanConflict("카메라에서 확인한 품목과 수량이 반납 요청과 일치하지 않습니다.")


class Demo(VoiceReturn):
    def __init__(self, args, directory, profile, cases, recorder_class):
        r2 = R2Return(directory, args.server, require_weight=True)
        session = DemoSession(args, r2_return=r2)
        super().__init__(args, directory, profile, cases, r2, session, recorder_class)
        self.select_case(cases[0]["key"])

    def select_case(self, key):
        match = next((case for case in self.cases if case["key"] == key), None)
        if match is None:
            raise ValueError("시연 순서를 확인하세요.")
        with self.lock:
            if self.busy():
                raise ValueError("현재 작업이 끝난 뒤 다음 시연을 선택하세요.")
            self.case = match
            self.transcript = self.input_source = ""
            self.requested = None
            self.result = self.completed.get(key)
            reset_scan(self.session)

    def parse_request(self, text):
        item = voice_item(text)
        if item != self.case["item"]:
            raise ValueError("선택한 시연의 요청 품목과 일치하도록 말하거나 문장을 수정하세요.")
        return item

    def request_return(self):
        with self.lock:
            if self.busy():
                raise ValueError("이미 처리 중인 작업이 있습니다.")
            if self.requested != self.case["item"]:
                raise ValueError("시연 품목과 일치하는 반납 요청을 먼저 입력하세요.")
            if not self.scale.state()["tared"]:
                raise ValueError("빈 상판에서 영점을 잡은 뒤 반납을 요청하세요.")
            with self.session.ready:
                scan = self.session.data["scan"]
                self.session.current_r2_scan(scan)
                scan_id = scan["id"]
            case = self.case
            payload = dict(action="return", group=case["group"], student_id=case["student_id"],
                           items={self.requested: 1}, operation=uuid4().hex, user_command=self.transcript,
                           scan_id=scan_id)
            self.result = None
            self.running = True
        Thread(target=self.perform_return, args=(case, payload), daemon=True).start()

    def state(self):
        with self.lock:
            case = self.case
            state = dict(case=case, running=self.running, result=self.result, **self.voice_state())
        state.update(self.camera_state())
        state["scale"] = self.scale.state()
        state["outstanding"] = self.outstanding(case)
        return state


def configure_http(app, demo):
    app.config["MAX_CONTENT_LENGTH"] = 8192
    app.json.ensure_ascii = False

    @app.get("/")
    def index():
        return render_template("return-demo.html", cases=demo.cases, profile=demo.profile)

    @app.get("/stream")
    def stream():
        return Response(demo.session.stream(), mimetype="multipart/x-mixed-replace; boundary=frame",
                        headers={"Cache-Control": "no-store"})

    @app.get("/api/state")
    def state():
        return jsonify(demo.state())

    @app.post("/api/<action>")
    def control(action):
        body = request.get_json()
        if not isinstance(body, dict):
            return jsonify(error="JSON 요청이 필요합니다."), 400
        handlers = {
            "case": lambda: demo.select_case(body.get("key")),
            "tare": demo.tare,
            "listen": demo.listen,
            "utterance": lambda: demo.manual_request(body.get("text")),
            "return": demo.request_return,
        }
        if action not in handlers:
            return jsonify(error="지원하지 않는 시연 요청입니다."), 404
        try:
            handlers[action]()
        except (LoanConflict, ValueError) as error:
            return jsonify(error=str(error)), 409
        return jsonify(ok=True)


def demo_is_running(port, title=PAGE_TITLE):
    connection = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        return response.status == 200 and f"<title>{title}</title>".encode() in response.read(2048)
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


class DemoRequestHandler(WSGIRequestHandler):
    def log_request(self, code="-", size="-"):
        if code in (200, 204) and self.path.partition("?")[0] == "/preview.jpg":
            return
        super().log_request(code, size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--weekly", action="store_true", help="11~14주차 준비물 통합 대여·반납 시연")
    mode.add_argument("--function-calling", action="store_true", help="Qwen 함수 호출을 사용하는 실시간 대여·반납 시연")
    parser.add_argument("--reference-csv", type=Path, default=DEFAULT_CSV, help="기본 반납·주차 시연의 중량 기준 CSV")
    parser.add_argument("--weight-db", type=Path, default=DEFAULT_WEIGHT_DB, help="함수 호출 시연의 중량 기준 JSON")
    speech_root = ROOT
    if not any((ROOT / checkpoint).is_file() for checkpoint in WHISPER_CHECKPOINTS) and any(
            (SPEECH_WORKTREE / checkpoint).is_file() for checkpoint in WHISPER_CHECKPOINTS):
        speech_root = SPEECH_WORKTREE
    parser.add_argument("--speech-root", type=Path, default=speech_root, help="Whisper 소스와 모델을 준비한 경로")
    parser.add_argument("--mic", default="plughw:CARD=WEBCAM,DEV=0")
    parser.add_argument("--serial-port", help="Uno 시리얼 경로. 생략하면 Arduino USB 장치 한 개를 찾습니다.")
    parser.add_argument("--server", default="http://127.0.0.1:8081", help="기존 RAG Qwen 서버")
    parser.add_argument("--transaction-server", default="http://127.0.0.1:8082", help="대여·반납 함수 호출 모델 서버")
    parser.add_argument("--transaction-model", default="labmate-qwen3-loans", help="대여·반납 Qwen 모델 이름")
    parser.add_argument("--loan-db", type=Path, help="함수 호출 모드에서 사용할 SQLite 대여 장부")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--port", type=int, help="반납 5018, 주차 시연 5019, 함수 호출 5020")
    parser.add_argument("--model", help="카메라 모델")
    parser.add_argument("--components-model", default="return-components-fp16.engine", help="주차별 Jetson 구성품 모델")
    parser.add_argument("--device", choices=("cuda:0", "cpu"), default="cuda:0")
    parser.add_argument("--conf", type=float, default=.4)
    args = parser.parse_args()
    title = PAGE_TITLE
    default_port = 5018
    if args.function_calling:
        from .function_calling import DEFAULT_PORT, PAGE_TITLE as title, FunctionCallingDemo, configure_function_calling

        default_port = DEFAULT_PORT
    elif args.weekly:
        from .weekly import PAGE_TITLE as title, WeeklyDemo, configure_weekly

        default_port = 5019
    args.port = args.port if args.port is not None else default_port
    args.camera_720p = args.weekly or args.function_calling
    args.model = args.model or ("eesob.engine" if args.camera_720p else "return-components-fp16.engine")
    if not 0 < args.conf <= 1 or args.camera < 0 or not 1 <= args.port <= 65535:
        parser.error("카메라, 포트, YOLO 신뢰도 값을 확인하세요.")
    if args.loan_db and not args.function_calling:
        parser.error("--loan-db는 --function-calling에서 사용합니다.")

    if demo_is_running(args.port, title):
        print(f"LabMate 반납 시연이 이미 실행 중입니다. http://127.0.0.1:{args.port}/", flush=True)
        return

    args.speech_root = args.speech_root.resolve()
    if not (args.speech_root / "speech/audio.py").is_file() or not (args.speech_root / ".venv/bin/python").is_file():
        parser.error("Whisper 소스와 Python 환경을 준비한 폴더를 지정하세요. docs/final-demo.md를 참고하세요.")
    sys.path.append(str(args.speech_root))
    from speech.audio import Recorder

    app = Flask(__name__)
    with make_server("127.0.0.1", args.port, app, threaded=True, request_handler=DemoRequestHandler) as server:
        if args.function_calling:
            demo = FunctionCallingDemo(args, Recorder)
            configure_function_calling(app, demo)
        elif args.weekly:
            demo = WeeklyDemo(args, Recorder)
            configure_weekly(app, demo)
        else:
            directory, profile, cases = prepare(args)
            demo = Demo(args, directory, profile, cases, Recorder)
            configure_http(app, demo)
        session = demo.session
        directory = demo.directory
        loader = demo.load_detector if args.camera_720p else None
        workers = [Thread(target=run_camera, args=(args, session), daemon=True),
                   Thread(target=run_detector, args=(args, session), kwargs={"loader": loader}, daemon=True),
                   Thread(target=demo.scale.run, daemon=True),
                   Thread(target=demo.check_voice, daemon=True)]
        server.timeout = .5
        write_atomic(directory / "server.json", {"port": server.server_port, "pid": os.getpid()})
        signal.signal(signal.SIGINT, lambda *_: session.stop.set())
        signal.signal(signal.SIGTERM, lambda *_: session.stop.set())
        for worker in workers:
            worker.start()
        print(f"LabMate live return demo http://127.0.0.1:{server.server_port}", flush=True)
        print(f"Run {directory}", flush=True)
        try:
            while not session.stop.is_set():
                server.handle_request()
        finally:
            session.stop.set()
            with session.ready:
                session.ready.notify_all()
            demo.voice.close()
            for worker in workers:
                worker.join(timeout=3)


if __name__ == "__main__":
    main()
