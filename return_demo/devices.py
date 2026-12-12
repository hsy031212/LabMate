"""Single-owner Jetson inputs for the live return demonstration."""

import base64
from collections import deque
import json
from math import isfinite
from pathlib import Path
from select import select
import subprocess
import sys
from threading import Lock
from time import monotonic

import serial

from agent.return_weight import BOOT_ID, SAMPLES_NAME, ReturnWeights
from .references import write_atomic


class Scale:
    def __init__(self, port, directory, stop):
        self.port, self.stop = port, stop
        self.path = directory / SAMPLES_NAME
        self.weights = ReturnWeights(directory)
        self.boot = BOOT_ID.read_text(encoding="ascii").strip()
        self.samples = deque(maxlen=12)
        self.lock = Lock()
        self.connected = False
        self.tared = False
        self.pending = False
        self.command = False
        self.raw = None
        self.read_at = None
        self.message = "Uno 연결 중"
        self.lcd = ""
        self.publish()

    def publish(self):
        write_atomic(self.path, {"boot_id": self.boot, "samples": list(self.samples)})

    def clear(self, message):
        self.tared = self.pending = self.command = False
        self.samples.clear()
        self.message = message
        self.publish()

    def tare(self):
        with self.lock:
            if (not self.connected or self.read_at is None
                    or monotonic() - self.read_at > self.weights.max_age):
                raise ValueError("Uno의 최신 무게 입력을 먼저 확인하세요.")
            if self.pending:
                raise ValueError("영점을 잡는 중입니다.")
            self.clear("빈 상판 영점 설정 중")
            self.pending = self.command = True

    def accept(self, line):
        with self.lock:
            if line == "READY" or line == "ERR HX711_TIMEOUT":
                self.raw = self.read_at = None
                self.clear("빈 상판에서 영점을 설정하세요." if line == "READY" else "HX711 응답 시간 초과")
            elif line.startswith(("LCD_ADDR ", "ERR LCD_", "I2C_LINES ")):
                self.lcd = line
            elif line == "OK TARE" and self.pending:
                self.tared, self.pending = True, False
                self.message = "영점 설정 완료"
            elif line.startswith("RAW "):
                self.raw = int(line.split()[1])
                self.read_at = monotonic()
                if not self.tared and not self.pending:
                    self.message = "빈 상판에서 영점을 설정하세요."
            elif line.startswith("WEIGHT_G "):
                fields = line.split()
                if len(fields) != 4 or fields[2] != "RAW":
                    raise ValueError("시리얼 무게 프레임 형식을 확인하세요.")
                grams, self.raw = float(fields[1]), int(fields[3])
                if not isfinite(grams):
                    raise ValueError("무게 값이 유한한 숫자가 아닙니다.")
                self.read_at = monotonic()
                if self.tared:
                    self.samples.append({"sampled_monotonic": self.read_at, "measured_g": grams})
                    self.publish()

    def state(self):
        with self.lock:
            latest = self.read_at is not None and monotonic() - self.read_at <= self.weights.max_age
            grams = self.samples[-1]["measured_g"] if latest and self.samples else None
            stable = self.weights.read_stable(0)["status"] == "stable" if grams is not None else False
            return dict(connected=self.connected and latest, tared=self.tared and latest, pending=self.pending,
                        grams=grams, stable=stable, raw=self.raw if latest else None, lcd=self.lcd,
                        message=self.message if latest or self.read_at is None else "최신 무게 입력이 끊겼습니다.")

    def serial_path(self):
        if self.port:
            return self.port
        ports = [path for path in Path("/dev/serial/by-id").glob("*")
                 if "arduino" in path.name.casefold() and path.exists()]
        if len(ports) != 1:
            raise ValueError("Arduino USB 장치 한 개를 연결하거나 --serial-port로 경로를 지정하세요.")
        return str(ports[0])

    def run(self):
        try:
            while not self.stop.is_set():
                try:
                    with serial.Serial(self.serial_path(), 115200, timeout=.2, write_timeout=1, exclusive=True) as device:
                        with self.lock:
                            self.connected = True
                            self.lcd = ""
                            self.message = "Uno 응답 대기 중"
                        buffer = bytearray()
                        while not self.stop.is_set():
                            with self.lock:
                                send = self.command
                                self.command = False
                            if send:
                                device.write(b"tare\n")
                            buffer.extend(device.readline())
                            if buffer.endswith(b"\n"):
                                self.accept(buffer.decode("ascii", errors="replace").strip())
                                buffer.clear()
                            elif len(buffer) > 256:
                                raise ValueError("너무 긴 시리얼 프레임입니다.")
                except (OSError, ValueError) as error:
                    with self.lock:
                        self.connected = False
                        self.raw = self.read_at = None
                        self.clear(f"Uno 연결 대기 중 · {error}")
                    self.stop.wait(1.5)
        finally:
            with self.lock:
                self.connected = False
                self.clear("시연 종료")


class Voice:
    """Use the existing Whisper environment without changing the YOLO environment."""

    def __init__(self, speech_root, device, recorder_class):
        self.root, self.device, self.recorder_class = speech_root, device, recorder_class
        self.process = None

    def start(self):
        python = self.root / ".venv/bin/python"
        worker = Path(__file__).with_name("transcribe.py")
        self.process = subprocess.Popen([str(python), "-B", "-u", str(worker), str(self.root)],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        result = self.receive(75)
        if not result.get("ready"):
            raise RuntimeError(result.get("error", "Whisper 모델을 불러오지 못했습니다."))

    def receive(self, seconds):
        ready, _, _ = select([self.process.stdout], [], [], seconds)
        if not ready:
            self.close()
            raise RuntimeError("Whisper 응답 시간이 초과됐습니다.")
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("Whisper 프로세스가 종료됐습니다.")
        return json.loads(line)

    def listen(self, stop, on_recording, on_transcribing):
        recorder = self.recorder_class(self.device, max_seconds=6)
        recorder.start()
        try:
            on_recording()
            stop.wait(5)
        finally:
            pcm = recorder.stop()
        if stop.is_set():
            raise RuntimeError("시연이 종료됐습니다.")
        on_transcribing()
        self.process.stdin.write(base64.b64encode(pcm) + b"\n")
        self.process.stdin.flush()
        result = self.receive(60)
        if "error" in result:
            raise RuntimeError(result["error"])
        return result["text"]

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()
