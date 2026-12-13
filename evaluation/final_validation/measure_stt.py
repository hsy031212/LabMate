"""Measure the deployed 5020 Whisper worker with the existing independent PCM files."""

import argparse
import base64
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from time import monotonic
import wave

from return_demo.devices import Voice

from .measure import dump, now, stats


def pcm_file(path):
    with wave.open(str(path), "rb") as recording:
        if (recording.getnchannels(), recording.getsampwidth(), recording.getframerate()) != (1, 2, 16000):
            raise ValueError(f"Expected 16 kHz mono PCM16 in {path}")
        return recording.readframes(recording.getnframes())


def process_memory(pid):
    status = Path(f"/proc/{pid}/status").read_text()
    return {key: int(line.split()[1]) for key in ("VmRSS", "VmHWM")
            for line in status.splitlines() if line.startswith(key + ":")}


def measure(args):
    args.output.mkdir(parents=True)
    worker = Path(__file__).resolve().parents[2] / "return_demo" / "transcribe.py"
    references = args.wav_root / "references.tsv"
    with references.open(newline="") as f:
        reference_rows = list(csv.DictReader(f, delimiter="\t"))
    rows = []
    with (args.output / "worker.log").open("wb") as errors, (args.output / "samples.jsonl").open("w") as log:
        cold_start = monotonic()
        command = [str(args.speech_root / ".venv/bin/python"), "-B", "-u", str(worker), str(args.speech_root)]
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors) as process:
            status = Voice.receive(process, 75)
            cold_ms = round((monotonic() - cold_start) * 1000, 3)
            if not status.get("ready"):
                raise RuntimeError(status.get("error", "Whisper worker did not load"))
            dump(args.output / "worker-start.json", dict(loaded_at=now(), cold_ms=cold_ms, worker=status,
                                                         command=command, memory_KiB=process_memory(process.pid)))
            for speaker in ("a", "c"):
                for reference in reference_rows:
                    path = args.wav_root / speaker / reference["file"]
                    pcm = pcm_file(path)
                    packet = json.dumps(dict(purpose="request", audio=base64.b64encode(pcm).decode("ascii")))
                    started_at = now()
                    started = monotonic()
                    process.stdin.write(packet.encode("ascii") + b"\n")
                    process.stdin.flush()
                    result = Voice.receive(process, 60)
                    row = dict(speaker=speaker, wav=str(path), wav_sha256=sha256(path.read_bytes()).hexdigest(),
                               audio_ms=len(pcm) // 32, reference=reference, started_at=started_at,
                               finished_at=now(), worker_ms=round((monotonic() - started) * 1000, 3),
                               memory_KiB=process_memory(process.pid), **result)
                    rows.append(row)
                    log.write(json.dumps(row, ensure_ascii=False) + "\n")
                    log.flush()
                    print(speaker, path.name, row.get("decode_ms"), "ms", flush=True)
            process.stdin.close()
            if process.wait(timeout=5) != 0:
                raise RuntimeError("Whisper worker failed during shutdown")
    dump(args.output / "summary.json", dict(
        samples=len(rows), worker=status, cold_ms=cold_ms,
        errors=sum("error" in row for row in rows),
        decode_ms=stats(row["decode_ms"] for row in rows if "decode_ms" in row),
        worker_ms=stats(row["worker_ms"] for row in rows),
        max_worker_rss_MiB=round(max(row["memory_KiB"]["VmHWM"] for row in rows) / 1024, 3)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--speech-root", required=True, type=Path)
    parser.add_argument("--wav-root", required=True, type=Path)
    measure(parser.parse_args())
