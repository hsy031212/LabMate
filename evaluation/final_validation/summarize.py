"""Recalculate the report tables from the original Jetson and controlled-replay logs."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import json
from pathlib import Path
import re
from statistics import mean, median
from zoneinfo import ZoneInfo

from benchmarks.yolo_tensorrt.benchmark import parse_timing

from .measure import dump, stats


SEOUL = ZoneInfo("Asia/Seoul")
SAMPLE_TIME = "%m-%d-%Y %H:%M:%S"


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def gpu_samples(path):
    readings = []
    for line in path.read_text().splitlines():
        try:
            at = datetime.strptime(line[:19], SAMPLE_TIME).replace(tzinfo=SEOUL)
            ram = int(re.search(r"\bRAM (\d+)/", line)[1])
            power = int(re.search(r"\bVDD_IN (\d+)mW", line)[1])
            gr3d = int(re.search(r"\bGR3D_FREQ (\d+)%", line)[1])
            cores = [int(value) for value in re.findall(r"(\d+)%@", re.search(r"CPU \[([^]]+)\]", line)[1])]
        except (ValueError, TypeError):
            continue
        readings.append(dict(at=at, ram_MB=ram, vdd_in_W=power / 1000,
                             gpu_percent=gr3d, cpu_online_mean_percent=mean(cores) if cores else None))
    return readings


def resource_summary(samples):
    if not samples:
        return None
    return {key: stats(row[key] for row in samples if row[key] is not None)
            for key in samples[0] if key != "at"}


def window(samples, start, stop):
    # tegrastats prints whole-second wall time. Keep only seconds wholly inside the interval.
    return [row for row in samples if start.timestamp() <= row["at"].timestamp() < stop.timestamp() - 1]


def detection_summary(path):
    rows = jsonl(path)
    found, size = Counter(), Counter()
    misses = []
    for row in rows:
        actual = Counter(row["expected_counts"])
        predicted = Counter(row["detected_counts"])
        found.update(tp=len(actual.keys() & predicted.keys()),
                     expected=len(actual), predicted=len(predicted))
        size.update(tp=sum((actual & predicted).values()), expected=sum(actual.values()), predicted=sum(predicted.values()))
        if actual != predicted:
            misses.append(dict(shot=row["shot_id"], missing=dict(actual - predicted), extra=dict(predicted - actual)))
    return {"scenes": len(rows), "scenes_exact": len(rows) - len(misses),
            "presence": dict(found), "count_matching": dict(size), "differences": misses}


def previous_vision(run):
    with (run / "summary.csv").open(newline="") as f:
        data = list(csv.DictReader(f))
    results = {}
    for mode in ("FP32", "FP16", "INT8"):
        trials = [row for row in data if row["precision"] == mode and row["status"] == "measured"]
        resources = [sample for p in sorted((run / "logs").glob(f"{mode.lower()}_r*.gpu.tegrastats.log"))
                     for sample in gpu_samples(p)]
        results[mode] = {
            "engine_bytes": int(trials[0]["engine_bytes"]),
            "mean_gpu_ms": round(mean(float(row["mean_ms"]) for row in trials), 4),
            "median_gpu_ms": median(float(row["median_ms"]) for row in trials),
            "p95_gpu_ms": median(float(row["p95_ms"]) for row in trials),
            "repeats": len(trials), "system_resources": resource_summary(resources),
            "detection": detection_summary(run / "validation" / (mode.lower() + ".jsonl")),
        }
    return results


def deployed_vision(run):
    times = [parse_timing(log, log.with_suffix(".json")) for log in sorted(run.glob("timing-r*.log"))]
    return {
        "engine_bytes": (run / "engines/yolo_fp16.engine").stat().st_size,
        "trial_gpu_times": times,
        "mean_gpu_ms": round(mean(row["mean_ms"] for row in times), 4),
        "median_gpu_ms": median(row["median_ms"] for row in times),
        "p95_gpu_ms": median(row["p95_ms"] for row in times),
        "max_trtexec_rss_MiB": max(int(p.read_text()) for p in run.glob("rss-*-kib.txt")) / 1024,
        "system_resources": resource_summary([row for p in run.glob("tegrastats-r*.log") for row in gpu_samples(p)]),
        "detection": detection_summary(run / "validation/fp16.jsonl"),
    }


def weights(path, captures):
    with path.open(newline="") as f:
        references = {row["item_id"]: row for row in csv.DictReader(f)}
    results = {}
    for item, row in references.items():
        reference = float(row["median_g"])
        samples = [float(value) for value in row["grams_samples"].split("|")]
        results[item] = {"reference_g": reference, "n": len(samples), "min": min(samples), "max": max(samples),
                         "abs_from_median_g": stats(round(abs(value - reference), 6) for value in samples)}
        if item in captures:
            captured = captures[item]["sample_g"]
            results[item]["subsequent_samples"] = {"n": len(captured), "median_g": median(captured),
                "abs_from_reference_g": stats(round(abs(value - reference), 6) for value in captured)}
    return results


def physical(run):
    receipts = json.loads((run / "receipt-audit.json").read_text())
    files = [json.loads((run / row["source"]).read_text()) for row in receipts]
    latencies = defaultdict(list)
    llm_times = []
    for doc in files:
        result = doc.get("result") or {}
        if result.get("model_output"):
            latencies[result.get("input_source", "missing")].append(doc["duration_ms"])
        llm_times.extend(call["duration_ms"] for call in doc.get("model_calls", []) if call["stage"] == "decision")
    return {
        "attempts": len(files), "receipts": sum(row["receipt"] or 0 for row in receipts),
        "acknowledged_servo_0": sum(doc.get("result", {}).get("hardware", {}).get("servo") == "OK SERVO 0"
                                    for doc in files),
        "acknowledged_servo_90": sum(doc.get("result", {}).get("hardware", {}).get("servo") == "OK SERVO 90"
                                     for doc in files),
        "attempt_times_ms_by_source_with_model_output": {source: stats(values) for source, values in latencies.items()},
        "model_times_ms": stats(llm_times),
    }


def offline_summary(run, model, stt):
    phases = jsonl(run / "phases.jsonl")
    samples = gpu_samples(run / "tegrastats.log")
    epoch = {(row["phase"], row.get("model")): datetime.fromisoformat(row["at"]) for row in phases}
    model_key = ("model_loaded_idle", model)
    rows = jsonl(run / model / "transactions.jsonl")
    decisions = [row for row in rows if row["generation"]]
    core = dict(
        shared_host_wait=resource_summary(window(samples, epoch[("idle_start", None)], epoch[("model_start", model)])),
        local_model_loaded_no_test_request=resource_summary(window(samples, epoch[model_key],
                                                                  datetime.fromisoformat(rows[0]["started_at"]))),
        replay_measured=resource_summary(window(samples, datetime.fromisoformat(rows[0]["started_at"]),
                                                datetime.fromisoformat(rows[-1]["finished_at"]))),
        test_rows=len(rows), received_completion=len(decisions),
    )
    audio = jsonl(stt / "samples.jsonl")
    core["stt_worker"] = resource_summary(window(gpu_samples(stt.parent / "stt-tegrastats.log"),
                                                 datetime.fromisoformat(audio[0]["started_at"]),
                                                 datetime.fromisoformat(audio[-1]["finished_at"])))
    return core


def summarize_isolated_hardware(run, reference_json):
    records = sorted((row for path in run.glob("*.jsonl")
                      if path.stem in {"normal", "wrong-item", "wrong-mass"} for row in jsonl(path)),
                     key=lambda row: row["started_at"])
    weights = json.loads(reference_json.read_text())
    samples = gpu_samples(run / "tegrastats.log")
    tests = defaultdict(list)
    rules = []
    active_samples = []
    for row in records:
        case = row["test_id"].split("-")[0]
        tests[case].append(row)
        sensor = row["inspection"]["weight_sensor"]
        observed = Counter(box["name"] for box in row["inspection"]["yolo"])
        count = 2 if case == "T4" else 1
        target = weights["arduino_uno"]["unit_weight_g"] * count
        margin = weights["arduino_uno"]["tolerance_g"] * count
        yolo_ok = observed == {"arduino_uno": count}
        weight_ok = sensor["status"] == "stable" and abs(sensor["grams"] - target) <= margin
        rules.append(dict(test_id=row["test_id"], observed_yolo=dict(observed), measured_g=sensor["grams"],
                          target_g=target, tolerance_g=margin, yolo=yolo_ok, weight=weight_ok,
                          joint=yolo_ok and weight_ok, expected=case in {"T1", "T2"}))
        active_samples.extend(window(samples, datetime.fromisoformat(row["started_at"]),
                                     datetime.fromisoformat(row["finished_at"])))

    warm = [row for i, row in enumerate(records) if i and
            (datetime.fromisoformat(row["started_at"]) - datetime.fromisoformat(records[i-1]["finished_at"])).total_seconds() < 30]
    rss_path = run / "process-memory.jsonl"
    rss = jsonl(rss_path) if rss_path.exists() else []
    return {
        "case_results": {
            case: {
                "count": len(rows),
                "grades": {key: sum(row["scores"][key] for row in rows) for key in rows[0]["scores"]},
                "HTTP_ms": stats(row["end_to_end_http_ms"] for row in rows),
                "observed_g": stats(row["inspection"]["weight_sensor"]["grams"] for row in rows
                                   if row["inspection"]["weight_sensor"]["grams"] is not None),
            } for case, rows in sorted(tests.items())
        },
        "HTTP_ms": stats(row["end_to_end_http_ms"] for row in records),
        "HTTP_warm_ms": stats(row["end_to_end_http_ms"] for row in warm),
        "LLM_HTTP_ms": stats(event["duration_ms"] for row in records for event in row["model_calls"]
                            if event["stage"] == "decision"),
        "tegrastats_during_requests": resource_summary(active_samples),
        "RSS_sampled_MiB": {name: stats(round(row[name] / 1024, 3) for row in rss if row[name] is not None)
                            for name in ("app_KiB", "stt_KiB", "llama_worker_KiB")},
        "fusion": {"rows": rules, "correct": {name: [sum(row[name] == row["expected"] for row in rules), len(rules)]
                                             for name in ("yolo", "weight", "joint")}},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--older-eesob", required=True, type=Path)
    parser.add_argument("--older-components", required=True, type=Path)
    parser.add_argument("--deployed-eesob", required=True, type=Path)
    parser.add_argument("--physical-run", type=Path)
    args = parser.parse_args()
    root = args.evidence
    result = dict(
        vision_eesob_reference=previous_vision(args.older_eesob),
        vision_components=previous_vision(args.older_components),
        vision_eesob_deployed=deployed_vision(args.deployed_eesob),
        weights=weights(root / "weight-reference-samples.csv", json.loads((root / "scale-captures-20261213.json").read_text())),
        historical_physical=physical(root / "live"),
        resources=offline_summary(root / "offline-02", "labmate-qwen3-loans", root / "stt"),
    )
    if args.physical_run:
        result["isolated_hardware"] = summarize_isolated_hardware(args.physical_run, root / "weight-db.json")
    dump(root / "consolidated.json", result)
