"""Record the live LabMate preview with Jetson timestamps for each frame."""

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.request import ProxyHandler, build_opener
from zoneinfo import ZoneInfo

import cv2
import numpy as np


KST = ZoneInfo("Asia/Seoul")


def now():
    return datetime.now(KST).isoformat(timespec="milliseconds")


def read_frame(opener, url):
    with opener.open(url, timeout=1) as response:
        data = response.read()
    if not data:
        raise ValueError("The preview has no frame yet.")
    frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Could not decode the preview JPEG.")
    return frame


def record(args):
    cv2.setNumThreads(1)
    opener = build_opener(ProxyHandler({}))
    url = args.url.rstrip("/") + "/preview.jpg"
    first = read_frame(opener, url)
    height, width = first.shape[:2]
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    output = args.output / "c270.mp4"
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), args.fps, (width, height))
    if not writer.isOpened():
        writer.release()
        raise RuntimeError("The OpenCV MP4 encoder could not be opened.")

    started_at, started = now(), monotonic()
    frames = errors = 0
    next_frame = started
    stop_file = args.output / "stop"
    print(f"Recording {output}. Finish with Ctrl+C or create {stop_file}.", flush=True)
    try:
        with (args.output / "frame-times.csv").open("w", encoding="utf-8", newline="") as file:
            rows = csv.writer(file)
            rows.writerow(("video_frame_zero_based", "captured_at_kst", "elapsed_ms", "error"))
            while monotonic() - started < args.duration and not stop_file.exists():
                try:
                    frame = read_frame(opener, url)
                    if frame.shape[:2] != (height, width):
                        raise ValueError("The preview resolution changed during capture.")
                    captured_at, elapsed = now(), round((monotonic() - started) * 1000)
                    writer.write(frame)
                    rows.writerow((frames, captured_at, elapsed, ""))
                    frames += 1
                except (OSError, ValueError, cv2.error) as error:
                    rows.writerow(("", now(), round((monotonic() - started) * 1000), str(error)))
                    errors += 1
                file.flush()
                next_frame += 1 / args.fps
                delay = next_frame - monotonic()
                if delay > 0:
                    sleep(delay)
                elif delay < -1 / args.fps:
                    next_frame = monotonic()
    except KeyboardInterrupt:
        pass
    finally:
        writer.release()

    summary = {"started_at": started_at, "finished_at": now(), "source": url, "video": output.name,
               "fps": args.fps, "size": [width, height], "frames": frames, "capture_errors": errors}
    (args.output / "capture-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary), flush=True)
    if not frames:
        raise RuntimeError("The capture did not contain any frames.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:5020")
    parser.add_argument("--duration", type=float, default=180, help="Maximum capture time in seconds.")
    parser.add_argument("--fps", type=int, default=12)
    args = parser.parse_args()
    if args.fps <= 0 or args.duration <= 0:
        parser.error("fps and duration must be positive")
    record(args)


if __name__ == "__main__":
    main()
