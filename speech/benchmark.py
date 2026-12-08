"""Measure an STT WAV batch, keeping empty Whisper outputs in the results."""

import argparse
import json
from pathlib import Path
import resource
from time import perf_counter

from speech import SpeechError, vocabulary
from speech.audio import SAMPLE_BYTES, SAMPLE_RATE, read_audio
from speech.stt import WhisperSTT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    prompt = parser.add_mutually_exclusive_group()
    prompt.add_argument("--prompt", default=vocabulary.LABMATE_PROMPT)
    prompt.add_argument("--no-initial-prompt", dest="prompt", action="store_const", const=None)
    parser.add_argument("--no-normalize", action="store_true")
    args = parser.parse_args()
    import torch

    # Running this script via PYTHONPATH against the baseline uses its own normalizer.
    normalize = getattr(vocabulary, "normalize_transcript", vocabulary.normalize_components)
    model = WhisperSTT(model="base", device="cpu")
    for path in args.files:
        pcm = read_audio(path)
        error = None
        torch.manual_seed(0)  # Use the same sampling seed for each clip's decoder fallback.
        started = perf_counter()
        try:
            raw = model.transcribe(pcm, initial_prompt=args.prompt)
        except SpeechError as exc:
            # This also matches the baseline's empty-transcript error.
            if str(exc) != "인식된 텍스트가 없습니다.":
                raise
            raw = ""
            error = str(exc)
        elapsed = perf_counter() - started
        started = perf_counter()
        normalized = raw if args.no_normalize else normalize(raw)
        print(json.dumps({
            "file": str(path), "raw_text": raw, "normalized_text": normalized,
            "text": normalized, "confirmed": False, "error": error,
            "audio_seconds": len(pcm) / (SAMPLE_RATE * SAMPLE_BYTES),
            "load_seconds": round(model.load_seconds, 6),
            "transcribe_seconds": round(elapsed, 6),
            "normalization_seconds": 0.0 if args.no_normalize else round(perf_counter() - started, 6),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
