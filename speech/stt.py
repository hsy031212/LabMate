"""Run multilingual Whisper on local audio with a reusable model instance."""

from pathlib import Path
from time import perf_counter

from . import SpeechError
from .audio import SAMPLE_BYTES


MODELS = ("tiny", "base")
DEVICES = ("cpu", "cuda")
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "whisper"


class WhisperSTT:
    """Load one checkpoint and return Korean text from each PCM recording."""

    def __init__(self, model: str = "base", device: str = "cpu"):
        if model not in MODELS or device not in DEVICES:
            raise ValueError("model은 tiny/base, device는 cpu/cuda 중 하나여야 합니다.")
        checkpoint = MODEL_DIR / f"{model}.pt"
        if not checkpoint.is_file():
            raise SpeechError(f"모델 파일이 없습니다. {checkpoint} (speech/README.md 참고)")

        try:
            import torch
            import whisper
        except (ImportError, OSError) as exc:
            raise SpeechError(f"Whisper 실행 환경을 불러올 수 없습니다. {exc}") from exc
        if device == "cuda" and not torch.cuda.is_available():
            raise SpeechError("CUDA를 사용할 수 없습니다. Jetson 장치 접근을 확인하거나 --device cpu를 사용하세요.")

        self.device = device
        self._torch = torch
        started = perf_counter()
        try:
            # A local path prevents Whisper from retrying a download during inference.
            self._model = whisper.load_model(str(checkpoint), device="cpu").to(device)
            if device == "cuda":
                torch.cuda.synchronize()
        except Exception as exc:
            raise SpeechError(f"{model} 모델 로딩에 실패했습니다. {exc}") from exc
        self.load_seconds = perf_counter() - started

    def transcribe(self, pcm: bytes, *, initial_prompt: str | None = None) -> str:
        """Transcribe mono 16 kHz PCM16LE bytes, optionally with vocabulary context."""
        import numpy as np

        if not pcm or len(pcm) % SAMPLE_BYTES:
            raise SpeechError("전사할 16 kHz 모노 PCM16 오디오가 없거나 불완전합니다.")
        samples = np.frombuffer(pcm, dtype="<i2")
        if not samples.any():
            raise SpeechError("입력 음성이 무음입니다.")
        audio = samples.astype(np.float32) / 32768.0
        try:
            with self._torch.inference_mode():
                result = self._model.transcribe(
                    audio, language="ko", task="transcribe", fp16=self.device == "cuda",
                    verbose=None, condition_on_previous_text=False, initial_prompt=initial_prompt,
                )
            if self.device == "cuda":
                self._torch.cuda.synchronize()
            text = result["text"].strip()
        except Exception as exc:
            raise SpeechError(f"Whisper 전사에 실패했습니다. {exc}") from exc
        if not text:
            raise SpeechError("인식된 텍스트가 없습니다.")
        return text
