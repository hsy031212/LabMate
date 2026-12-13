"""Single-owner Jetson inputs for the live return demonstration."""

import base64
from collections import deque
from concurrent.futures import Future
import json
from math import isfinite
from pathlib import Path
from select import select
from shutil import which
import subprocess
import sys
from threading import Event, Lock, Timer, current_thread
from time import monotonic

import serial

from agent.return_weight import BOOT_ID, SAMPLES_NAME, ReturnWeights
from .references import write_atomic
from .transcribe import NATIVE_BACKEND, WHISPER_CHECKPOINTS


LED_PINS = {
    "red": "LED_PINS R=1 Y=0 G=0",
    "yellow": "LED_PINS R=0 Y=1 G=0",
    "green": "LED_PINS R=0 Y=0 G=1",
}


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
        self.lcd_lines = ["", ""]
        self.indicator_job = None
        self.device_job = None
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

    def set_indicator(self, color):
        if color not in LED_PINS:
            raise ValueError("빨강, 노랑, 초록 중 한 가지 LED를 선택하세요.")
        result = dict(color=color, ack=None, pins=None, lcd=None, confirmed=False)
        with self.lock:
            if not self.connected or self.stop.is_set():
                return dict(result, error="Uno 시리얼 연결이 끊겼습니다.")
            if self.indicator_job is not None:
                return dict(result, error="이전 LED 명령을 처리 중입니다.")
            job = dict(done=Event(), sent=False, result=result)
            self.indicator_job = job
        job["done"].wait(2.5)
        with self.lock:
            if self.indicator_job is job:
                self.finish_indicator("Uno LED·LCD 상태 확인 시간이 초과됐습니다.")
            return result.copy()

    def finish_indicator(self, error=None):
        job, self.indicator_job = self.indicator_job, None
        if job is None:
            return
        result = job["result"]
        result["confirmed"] = bool(result["ack"] and result["pins"] == LED_PINS[result["color"]])
        if error:
            result["error"] = error
        job["done"].set()

    def accept_indicator(self, line):
        job = self.indicator_job
        if job is None or not job["sent"]:
            return
        result = job["result"]
        if line == f'OK LED {result["color"].upper()}':
            result["ack"] = line
        elif result["ack"] and line.startswith("LED_PINS "):
            result["pins"] = line
        elif result["pins"] and line.startswith(("LCD_LINE 2 ", "ERR LCD_")):
            result["lcd"] = line.rstrip()
            self.finish_indicator()

    def use_device(self, operation):
        """Run serial commands on the same connection that receives the weight samples."""
        with self.lock:
            if not self.connected or self.stop.is_set():
                raise RuntimeError("Uno 시리얼 연결을 확인하세요.")
            if self.device_job is not None or self.indicator_job is not None:
                raise RuntimeError("이전 Uno 명령을 처리 중입니다.")
            result = Future()
            self.device_job = operation, result
        return result.result()

    def finish_device_job(self, *, value=None, error=None):
        job, self.device_job = self.device_job, None
        if job is None:
            return
        if error is None:
            job[1].set_result(value)
        else:
            job[1].set_exception(error)

    def read_line(self, device, buffer):
        buffer.extend(device.readline())
        if buffer.endswith(b"\n"):
            line = buffer.decode("utf-8", errors="replace").strip()
            buffer.clear()
            self.accept(line)
            return line
        if len(buffer) > 256:
            raise ValueError("너무 긴 시리얼 프레임입니다.")
        return ""

    def run_device_job(self, device, buffer, operation):
        try:
            value = operation(device, lambda: self.read_line(device, buffer))
        except Exception as error:
            with self.lock:
                self.finish_device_job(error=error)
            if isinstance(error, (OSError, ValueError)):
                raise
        else:
            with self.lock:
                self.finish_device_job(value=value)

    def accept(self, line):
        with self.lock:
            self.accept_indicator(line)
            if line == "READY" or line == "ERR HX711_TIMEOUT":
                self.raw = self.read_at = None
                self.clear("빈 상판에서 영점을 설정하세요." if line == "READY" else "HX711 응답 시간 초과")
            elif line.startswith(("LCD_LINE 1", "LCD_LINE 2")):
                _, row, *words = line.split(maxsplit=2)
                if row in ("1", "2"):
                    self.lcd_lines[int(row) - 1] = words[0] if words else ""
                    if self.lcd.startswith("ERR LCD_"):
                        self.lcd = ""
            elif line.startswith(("LCD_ADDR ", "ERR LCD_", "I2C_LINES ")):
                self.lcd = line
                if line.startswith("ERR LCD_"):
                    self.lcd_lines = ["", ""]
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
                        lcd_lines=self.lcd_lines.copy() if self.connected else ["", ""],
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
                            self.lcd_lines = ["", ""]
                            self.message = "Uno 응답 대기 중"
                        buffer = bytearray()
                        while not self.stop.is_set():
                            with self.lock:
                                send = self.command
                                self.command = False
                                job = self.device_job
                                indicator = self.indicator_job
                                color = None
                                if indicator is not None and not indicator["sent"]:
                                    color = indicator["result"]["color"]
                                    indicator["sent"] = True
                            if send:
                                device.write(b"tare\n")
                            if color:
                                device.write(f"{color}\nstatus\n".encode("ascii"))
                            if job is not None:
                                self.run_device_job(device, buffer, job[0])
                            else:
                                self.read_line(device, buffer)
                except (OSError, ValueError) as error:
                    with self.lock:
                        self.connected = False
                        self.raw = self.read_at = None
                        self.finish_indicator("Uno 시리얼 응답이 중단됐습니다.")
                        self.finish_device_job(error=RuntimeError("Uno 시리얼 응답이 중단됐습니다."))
                        self.clear(f"Uno 연결 대기 중 · {error}")
                    self.stop.wait(1.5)
        finally:
            with self.lock:
                self.connected = False
                self.finish_indicator("시연이 종료됐습니다.")
                self.finish_device_job(error=RuntimeError("시연이 종료됐습니다."))
                self.clear("시연 종료")


class Voice:
    """Keep an on-device Whisper worker ready between nearby recordings."""

    IDLE_SECONDS = 90

    def __init__(self, speech_root, device, recorder_class):
        self.root, self.device, self.recorder_class = speech_root, device, recorder_class
        self.process = None
        self.worker_ready = False
        self.worker_backend = None
        self.idle_timer = None
        self.worker_lock = Lock()
        self.recording_finished = Event()
        self.finished_at = None
        self.last_timing = None

    def check_ready(self):
        if which("arecord") is None:
            raise RuntimeError("C270 녹음 도구 arecord를 확인하세요.")
        if not (self.root / ".venv/bin/python").is_file() or not any((self.root / f).is_file() for f in WHISPER_CHECKPOINTS):
            raise RuntimeError("Whisper 실행 환경과 한국어 전사 모델 파일을 확인하세요.")

    def start(self):
        python = self.root / ".venv/bin/python"
        worker = Path(__file__).with_name("transcribe.py")
        with self.worker_lock:
            if self.idle_timer is not None:
                self.idle_timer.cancel()
                self.idle_timer = None
            if self.process is not None and self.process.poll() is None:
                return self.process
            self._close_worker()
            self.process = subprocess.Popen([str(python), "-B", "-u", str(worker), str(self.root)],
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            return self.process

    def prewarm(self):
        self.check_ready()
        process = self.start()
        try:
            self.wait_for_worker(process)
            self.keep_warm(process)
        except BaseException:
            self.close()
            raise

    def wait_for_worker(self, process):
        if not self.worker_ready:
            ready = self.receive(process, 75)
            if not ready.get("ready"):
                raise RuntimeError(ready.get("error", "Whisper 모델을 불러오지 못했습니다."))
            self.worker_backend = ready.get("backend")
            self.worker_ready = True

    def keep_warm(self, process):
        with self.worker_lock:
            if self.process is process and self.worker_backend != NATIVE_BACKEND:
                self.idle_timer = Timer(self.IDLE_SECONDS, self.expire_idle_worker)
                self.idle_timer.daemon = True
                self.idle_timer.start()

    def expire_idle_worker(self):
        with self.worker_lock:
            if self.idle_timer is current_thread():
                self._close_worker()

    @staticmethod
    def receive(process, seconds):
        ready, _, _ = select([process.stdout], [], [], seconds)
        if not ready:
            raise RuntimeError("Whisper 응답 시간이 초과됐습니다.")
        line = process.stdout.readline()
        if not line:
            raise RuntimeError("Whisper 프로세스가 종료됐습니다.")
        return json.loads(line)

    def listen(self, stop, on_recording, on_transcribing, *, purpose="request"):
        self.check_ready()
        duration = 10 if purpose == "identity" else 5
        recorder = self.recorder_class(self.device, max_seconds=duration + 1)
        self.finished_at = None
        self.last_timing = None
        self.recording_finished.clear()
        try:
            process = self.start()
            recorder.start()
            try:
                on_recording()
                deadline = monotonic() + duration
                while not stop.is_set():
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        break
                    if self.recording_finished.wait(min(remaining, .1)):
                        # Allow the last microphone buffer to arrive after the user clicks.
                        stop.wait(min(.25, max(0, deadline - monotonic())))
                        break
            finally:
                pcm = recorder.stop()
            if stop.is_set():
                raise RuntimeError("시연이 종료됐습니다.")
            capture_done = monotonic()
            on_transcribing()
            self.wait_for_worker(process)
            ready_at = monotonic()
            packet = json.dumps(dict(purpose=purpose, audio=base64.b64encode(pcm).decode("ascii")))
            process.stdin.write(packet.encode("ascii") + b"\n")
            process.stdin.flush()
            result = self.receive(process, 60)
            text = result.get("text")
            if not isinstance(text, str):
                raise RuntimeError(result.get("error", "Whisper 전사 결과를 확인할 수 없습니다."))
            self.last_timing = {
                "backend": self.worker_backend,
                "audio_ms": len(pcm) // 32,  # 16 kHz, mono PCM16.
                "worker_wait_ms": round((ready_at - capture_done) * 1000),
                "decode_ms": result.get("decode_ms"),
                "after_recording_ms": round((monotonic() - (self.finished_at or capture_done)) * 1000),
            }
            self.keep_warm(process)
            return text
        except BaseException:
            self.close()
            raise

    def finish_recording(self):
        if self.finished_at is None:
            self.finished_at = monotonic()
        self.recording_finished.set()

    def close(self):
        with self.worker_lock:
            self._close_worker()

    def _close_worker(self):
        if self.idle_timer is not None:
            self.idle_timer.cancel()
            self.idle_timer = None
        self.worker_ready = False
        self.worker_backend = None
        process, self.process = self.process, None
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            process.stdin.close()
            process.stdout.close()
