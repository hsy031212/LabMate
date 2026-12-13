"""Replay the 24 independent F recordings through the current web STT worker."""

import argparse
import base64
import csv
import hashlib
import json
import resource
import subprocess
import sys
import wave
from pathlib import Path
from statistics import median
from time import perf_counter


ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("speech_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    speech_root = args.speech_root.resolve()
    sys.path.insert(0, str(speech_root))
    from speech.evaluate import characters, edit_distance, read_tsv

    recordings = speech_root / "tmp/stt/lab-final"
    references = read_tsv(recordings / "references.tsv")
    checkpoint = speech_root / "models/whisper/ggml-base-q8_0.bin"
    worker_path = ROOT / "return_demo/transcribe.py"
    if not checkpoint.is_file() or len(references) != 12:
        raise ValueError("The deployed Q8_0 checkpoint and 12 original F references are required.")
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    start = perf_counter()
    command = [str(speech_root / ".venv/bin/python"), "-B", "-u", str(worker_path), str(speech_root)]
    with (args.output / "worker.log").open("w", encoding="utf-8") as log, \
         (args.output / "cases.jsonl").open("w", encoding="utf-8") as raw, \
         subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                          text=True, encoding="utf-8") as worker:
        try:
            ready = json.loads(worker.stdout.readline())
            load_ms = round((perf_counter() - start) * 1000)
            if not ready.get("ready") or ready.get("backend") != "whisper.cpp":
                raise RuntimeError(f"Unexpected worker backend {ready}")
            for speaker in ("a", "c"):
                for reference in references:
                    path = recordings / speaker / reference["file"]
                    with wave.open(str(path)) as wav:
                        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
                            raise ValueError(f"Unexpected WAV format in {path}")
                        pcm = wav.readframes(wav.getnframes())
                    request = {"purpose": "request", "audio": base64.b64encode(pcm).decode()}
                    worker.stdin.write(json.dumps(request) + "\n")
                    worker.stdin.flush()
                    response = json.loads(worker.stdout.readline())
                    expected = characters(reference["reference"])
                    actual = characters(response.get("text", ""))
                    row = {**reference, "speaker": speaker, "wav_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                           "audio_ms": round(len(pcm) / 32), "reference_chars": len(expected),
                           "edits": edit_distance(expected, actual), **response}
                    rows.append(row)
                    print(json.dumps(row, ensure_ascii=False), file=raw, flush=True)
        finally:
            worker.stdin.close()
    if worker.returncode:
        raise RuntimeError(f"STT worker exited with code {worker.returncode}.")
    summary = {"worker": ready, "load_ms": load_ms,
               "peak_worker_rss_mib": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 1),
               "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
               "worker_sha256": hashlib.sha256(worker_path.read_bytes()).hexdigest(), "groups": {}}
    for name in ("a", "c", "all"):
        group = [row for row in rows if name == "all" or row["speaker"] == name]
        edits = sum(row["edits"] for row in group)
        chars = sum(row["reference_chars"] for row in group)
        times = [row["decode_ms"] for row in group if "decode_ms" in row]
        summary["groups"][name] = {"clips": len(group), "errors": len(group) - len(times),
                                   "edits": edits, "reference_chars": chars, "cer_percent": 100 * edits / chars,
                                   "audio_seconds": sum(row["audio_ms"] for row in group) / 1000,
                                   "median_decode_ms": median(times) if times else None,
                                   "max_decode_ms": max(times) if times else None}
    with (args.output / "cases.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        writer.writerows(rows)
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
