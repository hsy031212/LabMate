"""Compare two local PT detectors on identical images/frames; never install packages."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--circuitcoach", type=Path,
                        default=ROOT / "models/circuitcoach/circuitcoach-yolo26n.pt")
    parser.add_argument("--eesob", type=Path, default=ROOT / "models/eesob/eesob.pt")
    parser.add_argument("--source", help="Local image path OR webcam index, e.g. 0")
    parser.add_argument("--load-only", action="store_true", help="Load and list classes only")
    parser.add_argument("--device", default="cpu", help="cpu, cuda, or cuda:N (no fallback)")
    parser.add_argument("--conf", type=float, default=0.25, help="Comparison filter, not a final inspection threshold")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--warmup", type=int, default=1, help="Unmeasured predictions per model on first frame")
    parser.add_argument("--repeat", type=int, default=1, help="Measurements of the same still image")
    parser.add_argument("--max-frames", type=int, default=30, help="Webcam frame limit; 0 means until Ctrl+C/q")
    parser.add_argument("--show", action="store_true", help="Show annotated windows; q quits (requires GUI)")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/vision_comparison")
    args = parser.parse_args(argv)
    if not args.load_only and args.source is None:
        parser.error("supply --source IMAGE/0 or --load-only")
    if not 0 <= args.conf <= 1:
        parser.error("--conf must be between 0 and 1")
    if args.imgsz <= 0 or args.repeat <= 0 or args.warmup < 0 or args.max_frames < 0:
        parser.error("imgsz/repeat must be positive; warmup/max-frames must be nonnegative")
    return args


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def select_device(requested, torch):
    if requested == "cpu":
        return "cpu"
    if requested == "cuda":
        requested = "cuda:0"
    if not requested.startswith("cuda:") or not requested[5:].isdigit():
        raise ValueError("--device must be cpu, cuda, or cuda:N")
    index = int(requested[5:])
    if not torch.cuda.is_available() or index >= torch.cuda.device_count():
        raise RuntimeError(f"Requested {requested} is unavailable; choose --device cpu explicitly")
    return f"cuda:{index}"


def synchronize(torch, device):
    if device != "cpu":
        torch.cuda.synchronize(device)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def detection_records(result):
    if result.boxes is None:
        raise ValueError("Detector returned no bounding-box output")
    boxes = result.boxes.cpu()
    records = []
    for class_id, confidence, xyxy in zip(boxes.cls.tolist(), boxes.conf.tolist(), boxes.xyxy.tolist()):
        class_id = int(class_id)
        records.append({"class_id": class_id, "name": result.names[class_id],
                        "confidence": float(confidence), "xyxy": xyxy})
    return records


def main(argv=None):
    args = arguments(argv)
    run = args.output.expanduser().resolve() / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run.mkdir(parents=True, exist_ok=False)
    # Process-local configuration: no package auto-install/update or online checks.
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ["YOLO_OFFLINE"] = "true"
    config_dir = run / "ultralytics_config"
    config_dir.mkdir()
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    try:
        import cv2
        import numpy as np
        import torch
        import ultralytics
        from ultralytics import YOLO
    except (ImportError, OSError) as exc:
        print(f"Dependency unavailable: {exc}. No packages were installed. See vision/README.md.", file=sys.stderr)
        return 1

    try:
        device = select_device(args.device, torch)
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    info = {"started_at": datetime.now().astimezone().isoformat(),
            "python": sys.version, "platform": platform.platform(),
            "torch": torch.__version__, "torch_cuda": torch.version.cuda,
            "ultralytics": ultralytics.__version__, "opencv": cv2.__version__,
            "numpy": np.__version__, "device": device,
            "gpu": torch.cuda.get_device_name(device) if device != "cpu" else None,
            "source": args.source, "conf": args.conf, "imgsz": args.imgsz,
            "warmup": args.warmup, "repeat": args.repeat, "max_frames": args.max_frames,
            "timing": "synchronized predict wall time; preprocess+inference+postprocess; excludes capture, plotting, disk IO, explicit warmup",
            "models": {}}
    print(f"Output: {run}\nDevice: {device} | torch {torch.__version__} | ultralytics {ultralytics.__version__}")
    models = {}
    failed = False
    for name, model_path in (("circuitcoach", args.circuitcoach), ("eesob", args.eesob)):
        entry = {"path": str(model_path.expanduser().resolve())}
        info["models"][name] = entry
        try:
            path = Path(entry["path"])
            if not path.is_file() or path.suffix.lower() != ".pt":
                raise FileNotFoundError(f"Local .pt file required: {path}")
            entry["sha256"] = sha256(path)
            synchronize(torch, device)
            start = perf_counter()
            model = YOLO(str(path), task="detect")
            model.to(device)
            if model.task != "detect":
                raise ValueError(f"Expected detection task, received {model.task}")
            synchronize(torch, device)
            entry["load_ms"] = (perf_counter() - start) * 1000
            names = model.names
            entry["classes"] = dict(names) if isinstance(names, dict) else dict(enumerate(names))
            entry["load_status"] = "ok"
            models[name] = model
            print(f"\n[{name}] LOAD OK: {entry['load_ms']:.2f} ms; {len(entry['classes'])} classes")
            for class_id, label in sorted(entry["classes"].items()):
                print(f"  {class_id}: {label}")
        except Exception as exc:
            failed = True
            entry.update(load_status="error", error=f"{type(exc).__name__}: {exc}")
            print(f"[{name}] LOAD FAILED: {entry['error']}", file=sys.stderr)
    if args.load_only or not models:
        info["status"] = "error" if failed or not models else "load_only_ok"
        write_json(run / "metadata.json", info)
        return int(failed or not models)
    write_json(run / "metadata.json", info)

    capture = None
    times = {name: [] for name in models}
    frames = 0
    interrupted = False
    try:
        is_camera = args.source.isdecimal()
        if is_camera:
            capture = cv2.VideoCapture(int(args.source))
            if not capture.isOpened():
                raise RuntimeError(f"Cannot open webcam index {args.source}")
        else:
            source = Path(args.source).expanduser().resolve()
            if not source.is_file():
                raise FileNotFoundError(f"Image not found: {source}")
            frame = cv2.imdecode(np.frombuffer(source.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError(f"Cannot decode image: {source}")
            info["image_sha256"] = sha256(source)

        with (run / "detections.jsonl").open("w", encoding="utf-8") as log:
            while models:
                if is_camera:
                    if args.max_frames and frames >= args.max_frames:
                        break
                    ok, frame = capture.read()
                    if not ok or frame is None:
                        raise RuntimeError("Webcam frame read failed")
                elif frames >= args.repeat:
                    break
                frames += 1
                # Read once: both models receive copies of precisely the same BGR frame.
                frame_hash = hashlib.sha256(frame.tobytes()).hexdigest()
                if frames == 1:
                    ok, encoded = cv2.imencode(".png", frame)
                    if not ok:
                        raise RuntimeError("Could not encode first input frame")
                    (run / "input_first_frame.png").write_bytes(encoded.tobytes())
                order = list(models)
                if frames % 2 == 0:
                    order.reverse()
                for name in order:
                    try:
                        model = models[name]
                        options = dict(device=device, conf=args.conf, imgsz=args.imgsz,
                                       half=False, verbose=False, save=False, rect=False)
                        if frames == 1:
                            for _ in range(args.warmup):
                                model.predict(source=frame.copy(), **options)
                        synchronize(torch, device)
                        # Copy is outside the measured interval.
                        model_frame = frame.copy()
                        start = perf_counter()
                        result = model.predict(source=model_frame, **options)[0]
                        synchronize(torch, device)
                        elapsed = (perf_counter() - start) * 1000
                        detections = detection_records(result)
                        counts = dict(Counter(item["name"] for item in detections))
                        annotated = result.plot(pil=False)
                        dest = run / name
                        dest.mkdir(exist_ok=True)
                        image_path = dest / f"frame_{frames:06d}.jpg"
                        ok, encoded = cv2.imencode(".jpg", annotated)
                        if not ok:
                            raise RuntimeError("Could not encode annotated image")
                        image_path.write_bytes(encoded.tobytes())
                        row = {"frame": frames, "model": name, "input_frame_sha256": frame_hash,
                               "input_shape": list(frame.shape), "predict_wall_ms": elapsed,
                               "ultralytics_speed_ms": result.speed, "counts": counts,
                               "detections": detections, "image": str(image_path.relative_to(run))}
                        log.write(json.dumps(row, ensure_ascii=False) + "\n")
                        log.flush()
                        times[name].append(elapsed)
                        print(f"\nFrame {frames} [{name}] {elapsed:.2f} ms | total={len(detections)} | {counts}")
                        for item in detections:
                            print(f"  {item['name']} (id={item['class_id']}): confidence={item['confidence']:.4f} xyxy={item['xyxy']}")
                        if args.show:
                            cv2.imshow(name, annotated)
                    except Exception as exc:
                        failed = True
                        error = f"{type(exc).__name__}: {exc}"
                        info["models"][name]["inference_error"] = error
                        print(f"[{name}] INFERENCE FAILED: {error}", file=sys.stderr)
                        log.write(json.dumps({"frame": frames, "model": name, "error": error}) + "\n")
                        log.flush()
                        del models[name]
                if args.show and cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        interrupted = True
        print("\nStopped by user; completed measurements retained.")
    except Exception as exc:
        failed = True
        info["source_error"] = f"{type(exc).__name__}: {exc}"
        print(info["source_error"], file=sys.stderr)
    finally:
        if capture is not None:
            capture.release()
        if args.show:
            try:
                cv2.destroyAllWindows()
            except cv2.error as exc:
                failed = True
                info["gui_cleanup_error"] = str(exc)
        info["frames_read"] = frames
        info["interrupted"] = interrupted
        info["summary"] = {
            name: {"measurements": len(values), "mean_ms": statistics.mean(values),
                   "median_ms": statistics.median(values), "min_ms": min(values), "max_ms": max(values)}
            for name, values in times.items() if values}
        info["status"] = "error" if failed else "interrupted" if interrupted else "ok"
        write_json(run / "metadata.json", info)
        print("\nTiming summary:", json.dumps(info["summary"], ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
