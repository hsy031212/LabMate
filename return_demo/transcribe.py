"""Run the existing local Korean STT model for the browser worker."""

import base64
import json
import os
from pathlib import Path
import re
import sys
from time import perf_counter


QUALITY_CHECKPOINT = "models/whisper/ggml-base-q8_0.bin"
NATIVE_CHECKPOINTS = (QUALITY_CHECKPOINT, "models/whisper/ggml-base-q5_1.bin")
PYTORCH_CHECKPOINT = "models/whisper/base.pt"
WHISPER_CHECKPOINTS = (*NATIVE_CHECKPOINTS, PYTORCH_CHECKPOINT)
NATIVE_BACKEND = "whisper.cpp"
QUALITY_REQUEST_PROMPT = (
    "실습 준비물, 대여, 반납, 검수, 수량 확인, 재확인. "
    "아두이노 우노, 아두이노, 브레드보드, 서보모터, 조도센서, 초음파 센서."
)
REQUEST_PROMPT = (
    "실습 부품 대여, 반납, 준비물. USB 케이블, HDMI 케이블, 아두이노 우노, 브레드보드, "
    "서보모터, 초음파 센서, 젯슨 본체, 원박스, 키트."
)
IDENTITY_PROMPT = "LabMate 실습 대여자 확인. 조 번호, 학번 숫자, 이름."
REPEATED_PHRASE = re.compile(r"(?<!\S)(\S+(?: \S+){1,19})(?: \1){2}(?!\S)")


class NativeWhisper:
    device = "cpu"
    backend = NATIVE_BACKEND

    def __init__(self, checkpoint, *, quality=False):
        import numpy as np
        from pywhispercpp.model import Model

        self.np = np
        self.quality = quality
        self.model = Model(
            str(checkpoint), n_threads=min(4, os.cpu_count() or 1), language="ko",
            translate=False, no_timestamps=True, no_context=True,
            print_realtime=False, print_special=False, print_progress=False, print_timestamps=False,
            greedy={"best_of": 1}, temperature_inc=0.0,
            context_params={"use_gpu": False}, redirect_whispercpp_logs_to=False,
        )

    def transcribe(self, pcm, *, initial_prompt=None, short_command=True, timestamps=False):
        if not pcm or len(pcm) % 2:
            raise ValueError("전사할 16 kHz 모노 PCM16 오디오가 없거나 불완전합니다.")
        samples = self.np.frombuffer(pcm, dtype="<i2")
        if not samples.any():
            raise ValueError("입력 음성이 무음입니다.")
        audio = samples.astype(self.np.float32) / 32768.0
        # The encoder has one position per 320 samples at 16 kHz.
        context = max(500, (len(samples) + 319) // 320 + 64)
        segments = self.model.transcribe(
            audio, audio_ctx=context if short_command and not self.quality and context < 1500 else 0,
            initial_prompt=initial_prompt or "", no_timestamps=not (self.quality or timestamps),
        )
        text = " ".join(segment.text for segment in segments).strip()
        if not text:
            raise ValueError("인식된 텍스트가 없습니다.")
        return text


def has_repeated_phrase(text):
    words = " ".join(re.findall(r"[^\W_]+", text.casefold()))
    return REPEATED_PHRASE.search(words) is not None


def transcribe_checked(model, pcm, *, initial_prompt, short_command):
    native = getattr(model, "backend", None) == NATIVE_BACKEND
    options = {"short_command": short_command} if native else {}
    text = model.transcribe(pcm, initial_prompt=initial_prompt, **options)
    if not has_repeated_phrase(text):
        return text

    print("Whisper: repeated phrase, retrying transcription", file=sys.stderr, flush=True)
    if native:
        retry_prompt = None if model.quality else initial_prompt
        text = model.transcribe(pcm, initial_prompt=retry_prompt, short_command=False, timestamps=True)
    else:
        text = model.transcribe(pcm)
    if has_repeated_phrase(text):
        raise ValueError("전사에서 같은 문장이 반복됐습니다. 품목과 수량을 다시 말씀해 주세요.")
    return text


def prime_cuda_decoder(stt, torch):
    from whisper import DecodingOptions, decode
    from whisper.audio import N_FRAMES

    model = stt._model
    mel = torch.zeros((model.dims.n_mels, N_FRAMES), device="cuda")
    with torch.inference_mode():
        decode(model, mel, DecodingOptions(language="ko", sample_len=1))
    torch.cuda.synchronize()


def load_pytorch():
    import torch
    from speech import SpeechError
    from speech.stt import WhisperSTT

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        model = WhisperSTT("base", device)
    except SpeechError:
        if device != "cuda":
            raise
        torch.cuda.empty_cache()
        model = WhisperSTT("base", "cpu")

    if model.device == "cuda":
        try:
            prime_cuda_decoder(model, torch)
        except (RuntimeError, ValueError) as error:
            print(f"Whisper GPU 예열 오류: {error}", file=sys.stderr, flush=True)
    return model


def main():
    sys.path.insert(0, sys.argv[1])
    root = Path(sys.argv[1])
    checkpoint = next((root / name for name in NATIVE_CHECKPOINTS if (root / name).is_file()), None)
    quality = checkpoint == root / QUALITY_CHECKPOINT
    try:
        model = NativeWhisper(checkpoint, quality=quality) if checkpoint is not None else load_pytorch()
    except Exception as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), flush=True)
        return 1
    backend = getattr(model, "backend", "pytorch")
    print(json.dumps({"ready": True, "device": model.device, "backend": backend}), flush=True)
    prompts = {"request": QUALITY_REQUEST_PROMPT if quality else REQUEST_PROMPT, "identity": IDENTITY_PROMPT}
    for line in sys.stdin.buffer:
        try:
            packet = json.loads(line) if line.startswith(b"{") else {"purpose": "request", "audio": line}
            purpose = packet["purpose"]
            started = perf_counter()
            text = transcribe_checked(
                model, base64.b64decode(packet["audio"]), initial_prompt=prompts[purpose],
                short_command=purpose == "request",
            )
            if purpose == "request":
                text = text.replace("초음파센서", "초음파 센서")
            result = {"text": text, "decode_ms": round((perf_counter() - started) * 1000)}
        except Exception as error:
            result = {"error": str(error)}
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
