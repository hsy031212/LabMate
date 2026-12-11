"""Serve live LabMate detections from the Jetson camera."""

import argparse
import os
from pathlib import Path
from threading import Condition, Event, Thread

import cv2
import torch
from flask import Flask, Response, jsonify, render_template
from werkzeug.serving import make_server

os.environ.setdefault("YOLO_AUTOINSTALL", "false")
os.environ.setdefault("YOLO_OFFLINE", "true")

MODELS = Path(__file__).resolve().parents[1] / "models"
DEFAULT_MODEL = "eesob.pt"


def model_path(filename):
    path = (MODELS / filename).resolve()
    if not path.is_relative_to(MODELS.resolve()) or not path.is_file():
        raise ValueError(f"LabMate/models 내부 모델 파일을 지정하세요: {filename}")
    return path

app = Flask(__name__)
ready = Condition()
stop = Event()
latest = None
frame_number = 0
status = "카메라 연결 및 모델 로딩 중…"
failed = False


def capture(camera_index, model_name=DEFAULT_MODEL):
    from ultralytics import YOLO

    global latest, frame_number, status, failed
    camera = cv2.VideoCapture(camera_index, cv2.CAP_V4L2)
    try:
        if not camera.isOpened():
            raise RuntimeError(f"/dev/video{camera_index}를 열 수 없습니다.")
        device = "cuda:0" if torch.cuda.is_available() else "cpu"
        model = YOLO(str(model_path(model_name)))
        while not stop.is_set():
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("카메라 프레임을 읽을 수 없습니다.")

            result = model.predict(frame, device=device, conf=0.25, verbose=False)[0]
            ok, jpeg = cv2.imencode(".jpg", result.plot(boxes=True, labels=True, conf=True))
            if not ok:
                raise RuntimeError("카메라 결과를 JPEG로 변환할 수 없습니다.")
            with ready:
                latest = jpeg.tobytes()
                frame_number += 1
                status = (f"실시간 · {device} · {frame_number:,} 프레임 · "
                          f"{model_name} · {len(result.boxes)}건")
                ready.notify_all()
    except Exception as exc:
        app.logger.exception("Camera inference stopped")
        with ready:
            status = str(exc)
            failed = True
            ready.notify_all()
    finally:
        camera.release()


@app.get("/")
def index():
    return render_template("camera.html", model_name=app.config.get("VISION_MODEL", DEFAULT_MODEL))


@app.get("/status")
def camera_status():
    with ready:
        return jsonify(message=status, error=failed)


@app.get("/stream")
def stream():
    def frames():
        last_number = 0
        while True:
            with ready:
                ready.wait_for(lambda: frame_number != last_number or failed or stop.is_set())
                if failed or stop.is_set():
                    return
                frame = latest
                last_number = frame_number
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"

    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", default=DEFAULT_MODEL, help="LabMate/models 내부 모델 파일명 (기본: eesob.pt)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    app.config["VISION_MODEL"] = args.model

    with make_server(args.host, args.port, app, threaded=True) as server:
        worker = Thread(target=capture, args=(args.camera, args.model), daemon=True)
        worker.start()
        print(f"LabMate: http://{args.host}:{args.port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        finally:
            with ready:
                stop.set()
                ready.notify_all()
            worker.join(timeout=3)
