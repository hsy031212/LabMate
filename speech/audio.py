"""Capture and read mono 16 kHz signed 16-bit little-endian PCM."""

from os import fstat
from pathlib import Path
import subprocess
from tempfile import TemporaryFile
from time import monotonic, sleep
import wave

from . import SpeechError


SAMPLE_RATE = 16_000
SAMPLE_BYTES = 2
CAPTURE_START_TIMEOUT = 3.0


class Recorder:
    """Call start() on button press and stop() on release to get PCM bytes."""

    def __init__(self, device: str = "default", max_seconds: int = 10):
        if max_seconds < 1:
            raise ValueError("최대 녹음 시간은 1초 이상이어야 합니다.")
        self.device = device
        self.max_seconds = max_seconds
        self._process = None

    def start(self) -> None:
        """Start arecord and return after the first PCM frame is available."""
        if self._process is not None:
            raise SpeechError("이전 녹음을 먼저 종료하세요.")
        # Write PCM to a file so capture can continue while waiting for a button event.
        self._output = TemporaryFile()
        try:
            self._process = subprocess.Popen(
                ["arecord", "-q", "-D", self.device, "-t", "raw", "-f", "S16_LE",
                 "-r", str(SAMPLE_RATE), "-c", "1", "-d", str(self.max_seconds)],
                stdin=subprocess.DEVNULL, stdout=self._output, stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except (OSError, ValueError) as exc:
            self._output.close()
            raise SpeechError(f"arecord를 시작할 수 없습니다. {exc}") from exc

        try:
            deadline = monotonic() + CAPTURE_START_TIMEOUT
            while self.recording:
                # fstat sees bytes written by arecord without moving the stream offset.
                if fstat(self._output.fileno()).st_size >= SAMPLE_BYTES:
                    return
                if monotonic() >= deadline:
                    raise SpeechError(f"마이크 입력 대기 시간이 초과됐습니다. ({self.device})")
                sleep(0.01)
            _, stderr = self._process.communicate()
            detail = stderr.decode(errors="replace").strip()
            raise SpeechError(f"녹음 준비 중 마이크가 종료됐습니다. ({self.device}) {detail}".rstrip())
        except BaseException:
            self._close_capture(self._process)
            raise

    @property
    def recording(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def stop(self) -> bytes:
        process = self._process
        if process is None:
            raise SpeechError("시작한 녹음이 없습니다.")
        try:
            interrupted = process.poll() is None
            if interrupted:
                process.terminate()
            try:
                _, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired as exc:
                raise SpeechError(f"녹음 장치가 종료 요청에 응답하지 않습니다. ({self.device})") from exc

            self._output.seek(0)
            pcm = self._output.read()
            # When ALSA reports an interrupted read on deliberate stop, keep the captured PCM.
            if process.returncode and (not interrupted or (stderr and not pcm)):
                detail = stderr.decode(errors="replace").strip()
                raise SpeechError(f"녹음 장치 오류 ({self.device}). {detail or process.returncode}")
            if len(pcm) < SAMPLE_BYTES:
                raise SpeechError("녹음된 오디오가 없습니다. 마이크를 확인하고 다시 녹음하세요.")
            return pcm
        finally:
            self._close_capture(process)

    def _close_capture(self, process: subprocess.Popen) -> None:
        try:
            if process.poll() is None:
                process.kill()
            process.wait()
        finally:
            process.stderr.close()
            self._output.close()
            self._process = None


def read_audio(path: Path) -> bytes:
    """Read the native WAV format or use optional ffmpeg for conversion."""
    if not path.is_file():
        raise SpeechError(f"음성 파일을 찾을 수 없습니다. {path}")
    try:
        with wave.open(str(path), "rb") as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) == (1, SAMPLE_BYTES, SAMPLE_RATE):
                frame_count = source.getnframes()
                pcm = source.readframes(frame_count)
                if len(pcm) != frame_count * SAMPLE_BYTES:
                    raise SpeechError(f"WAV 파일의 PCM 데이터가 잘렸습니다. {path}")
                return pcm
    except (EOFError, wave.Error):
        pass  # ffmpeg handles other audio formats and WAV codecs.
    except OSError as exc:
        raise SpeechError(f"음성 파일을 읽을 수 없습니다. {path} ({exc})") from exc

    try:
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
             "-i", str(path.resolve()), "-map", "0:a:0", "-f", "s16le", "-acodec", "pcm_s16le",
             "-ar", str(SAMPLE_RATE), "-ac", "1", "pipe:1"],
            capture_output=True, check=True,
        )
    except FileNotFoundError as exc:
        raise SpeechError(f"16 kHz 모노 PCM16 WAV가 아닌 파일은 ffmpeg가 필요합니다. {path}") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode(errors="replace").strip()
        raise SpeechError(f"음성 파일 디코딩에 실패했습니다. {path} ({detail})") from exc
    except OSError as exc:
        raise SpeechError(f"ffmpeg를 실행할 수 없습니다. {exc}") from exc
    return result.stdout


def write_wav(path: Path, pcm: bytes) -> None:
    """Save a local test recording without overwriting an existing file."""
    try:
        with path.open("xb") as target, wave.open(target, "wb") as output:
            output.setparams((1, SAMPLE_BYTES, SAMPLE_RATE, 0, "NONE", "not compressed"))
            output.writeframes(pcm)
    except OSError as exc:
        raise SpeechError(f"녹음을 저장할 수 없습니다. {path} ({exc})") from exc
