"""Recompute LabMate metrics from the original Jetson rows and the 5020 transaction log."""

import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import mean, median, stdev
import sys
from zipfile import ZipFile

from collect_live import ATTEMPT_FIELDS, KST, attempt_row, metrics, telemetry, write_json


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def csv_write(path, fields, records):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def engine_plan(data):
    size = int.from_bytes(data[:4], "little")
    if size < len(data):
        try:
            metadata = json.loads(data[4:4 + size])
        except (ValueError, UnicodeDecodeError):
            return data
        if isinstance(metadata, dict) and "names" in metadata and "imgsz" in metadata:
            return data[4 + size:]
    return data


def legacy_qwen(root, out):
    test = root / "runner/eval_set.jsonl"
    schema = root / "runner/labmate_tool_schema.json"
    planned = rows(test)
    table, summary = [], {}
    for path in sorted(root.glob("0[12]_Jetson_*.json")):
        original = load(path)
        if (original["dataset_sha256"], original["tool_schema_sha256"]) != (
                digest(test.read_bytes()), digest(schema.read_bytes())):
            raise ValueError(f"Original test or tool digest changed for {path}")
        if len(original["rows"]) != len(planned):
            raise ValueError(f"Incomplete test in {path}")
        group = []
        for case, row in zip(planned, original["rows"]):
            if row["text"] != case["text"] or row["expect"] != case["expect"]:
                raise ValueError(f"Reference mismatch for {path} row {row['index']}")
            ref = next(iter(case["expect"]), None)
            actual = row["parsed"]
            name = actual[0] if actual else None
            ref_name = ref["name"] if ref else None
            args_ok = (actual[1] == ref["arguments"]) if ref and actual else (False if ref else None)
            exact = name == ref_name and (not ref or args_ok)
            assert exact == row["correct"]
            timing = row.get("timings") or {}
            group.append({"model": path.stem, "index": row["index"], "category": row["category"],
                          "expected_name": ref_name, "model_name": name, "name_ok": name == ref_name,
                          "args_ok": args_ok, "exact": exact,
                          "false_approval": bool(ref_name and ref_name.endswith("_failure") and name and name.endswith("_success")),
                          "latency_ms": row["latency_ms"], "generation_tps": timing.get("predicted_per_second")})
        called = [row for row in group if row["expected_name"]]
        rates = [row["generation_tps"] for row in group if row["generation_tps"] is not None]
        latency = [row["latency_ms"] for row in group]
        summary[path.stem] = {"source": str(path), "model_sha256": original["model_sha256"],
                              "n": len(group), "exact": sum(row["exact"] for row in group),
                              "tool_n": len(called), "tool_name": sum(row["name_ok"] for row in called),
                              "tool_arguments": sum(row["args_ok"] for row in called),
                              "tool_exact": sum(row["exact"] for row in called),
                              "no_call_exact": sum(row["exact"] for row in group if not row["expected_name"]),
                              "false_approval": sum(row["false_approval"] for row in group),
                              "failure_n": sum(str(row["expected_name"]).endswith("_failure") for row in group),
                              "text_exact_original": original["text_exact_match"],
                              "latency_ms": metrics(latency),
                              "generation_tps": metrics(rates)}
        table.extend(group)
    csv_write(out / "legacy-qwen-rows.csv", list(table[0]), table)
    return summary


def yolo_metrics(workspace, out):
    specs = (("CircuitCoach", "LabMate", "20261210_153637_KST_27385"),
             ("EESOB", "LabMate-submission", "20261211_122102_KST_14283"),
             ("Four-class pilot", "LabMate-submission", "20261211_114411_KST_11591"),
             ("Four-class reinforced", "LabMate-submission", "20261211_141940_KST_22864"))
    timing, aggregate = [], []
    for label, repo, run in specs:
        root = workspace / repo / "benchmarks/yolo_tensorrt/runs" / run
        with (root / "summary.csv").open(newline="", encoding="utf-8") as file:
            perf = list(csv.DictReader(file))
        for precision in ("FP32", "FP16", "INT8"):
            measured = [row for row in perf if row["precision"] == precision and row["status"] == "measured"]
            if not measured:
                continue
            for row in measured:
                timing.append({"model": label, "run": run, **{field: row[field] for field in (
                    "precision", "repeat", "iterations", "measurement_seconds", "mean_ms", "median_ms", "p95_ms", "engine_bytes")}})
            detections = rows(root / f"validation/{precision.lower()}.jsonl")
            counts = [row["detected_counts"] == row["expected_counts"] for row in detections]
            occupied = [ok for ok, row in zip(counts, detections) if row["expected_counts"]]
            deployed = (workspace / "LabMate-final-demo/models" /
                        {"EESOB": "eesob.engine", "Four-class reinforced": "return-components-fp16.engine"}.get(label, ""))
            engine = root / f"engines/yolo_{precision.lower()}.engine"
            original_engine = engine.read_bytes()
            aggregate.append({"model": label, "run": run, "precision": precision, "n_scenes": len(counts),
                              "exact": sum(counts), "occupied_scenes": len(occupied), "occupied_exact": sum(occupied),
                              "engine_sha256": digest(original_engine), "engine_bytes": int(measured[0]["engine_bytes"]),
                              "same_plan_as_deployed_engine": deployed.is_file()
                              and engine_plan(original_engine) == engine_plan(deployed.read_bytes()),
                              "median_of_run_medians_ms": median(float(row["median_ms"]) for row in measured),
                              "median_of_run_p95_ms": median(float(row["p95_ms"]) for row in measured),
                              "runs": len(measured), "source_dir": str(root)})
    csv_write(out / "yolo-timing-runs.csv", list(timing[0]), timing)
    csv_write(out / "yolo-comparison.csv", list(aggregate[0]), aggregate)
    return aggregate


def calibration(path):
    evidence = load(path)
    result = {}
    for key, samples in evidence.items():
        if "samples" not in key or not isinstance(samples, list):
            continue
        grams = [sample["grams"] for sample in samples]
        target = evidence["nominal_reference_water_g"] if key.startswith("full_bottle") else 0
        result[key] = {**metrics(grams), "nominal_g": target, "bias_g": round(mean(grams) - target, 4),
                       "mae_g": round(mean(abs(g - target) for g in grams), 4), "stdev_g": round(stdev(grams), 4)}
    return result


def replay_log(directory, db, out):
    events = [load(path) for path in directory.glob("*.json") if path.name != "run.json"]
    events.sort(key=lambda event: event["started_at"])
    attempts, adjudicated = [], []
    for event in events:
        if event.get("status") != "finished":
            continue
        row = attempt_row(event, {}, event["finished_at"])
        attempts.append(row)
        payload = event["result"].get("model_input")
        if not isinstance(payload, dict) or payload.get("user_command") != "브레드보드 두 개 반납할게요.":
            continue
        grams = payload["weight_sensor"]["grams"]
        ref = payload["weight_db"]["breadboard"]
        sizes = [ref, *ref["sizes"].values()]
        ranges = [(a["unit_weight_g"] + b["unit_weight_g"] - a["tolerance_g"] - b["tolerance_g"],
                   a["unit_weight_g"] + b["unit_weight_g"] + a["tolerance_g"] + b["tolerance_g"])
                  for i, a in enumerate(sizes) for b in sizes[i:]]
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            receipt = conn.execute("SELECT result FROM labmate_fc_transactions WHERE tx_id = ?",
                                   (event["result"]["operation"],)).fetchone()
        adjudicated.append({"attempt_id": row["attempt_id"], "grams": grams, "allowed_ranges_g": ranges,
                            "weight_in_range": any(lo <= grams <= hi for lo, hi in ranges),
                            "approved": row["verdict"] == "transaction_success", "saved": row["saved"],
                            "sqlite_receipt": json.loads(receipt[0]) if receipt else None,
                            "led": row["device_led"], "lcd": row["device_lcd"], "servo": row["device_servo"],
                            "source": str(directory / (row["attempt_id"] + ".json"))})
    csv_write(out / "active-transactions.csv", ATTEMPT_FIELDS, attempts)
    return {"source": str(directory), "count": len(attempts), "by_source": Counter(row["source"] for row in attempts),
            "by_verdict": Counter(row["verdict"] or "no_verdict" for row in attempts),
            "with_device_ack": sum(bool(row["device_lcd"] and row["device_led"] and row["device_servo"]) for row in attempts),
            "sqlite_saves": sum(row["saved"] is True for row in attempts),
            "errors": sum(bool(row["error"]) for row in attempts),
            "app_ms": metrics([row["app_ms"] for row in attempts]),
            "llm_ms": metrics([row["llm_ms"] for row in attempts if row["llm_ms"] is not None]),
            "breadboard_pair": adjudicated}


def training_split(archive):
    def input_keys(path):
        data = [json.loads(line) for line in path.decode().splitlines() if line.strip()]
        keys = set()
        for row in data:
            text = row.get("text")
            if text is None:
                text = next(msg["content"] for msg in row["messages"] if msg["role"] == "user")
            payload = json.loads(text) if text.lstrip().startswith("{") else text.strip()
            keys.add(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return keys, len(data)

    saved = {}
    key_sets = {}
    with ZipFile(archive) as source:
        for name in ("train.jsonl", "validation.jsonl"):
            content = source.read(name)
            keys, count = input_keys(content)
            saved[name] = {"rows": count, "unique_inputs": len(keys), "sha256": digest(content)}
            key_sets[name] = keys
    return {"source": str(archive), **saved,
            "train_validation_input_overlap": len(key_sets["train.jsonl"] & key_sets["validation.jsonl"])}


def offline_replay(directory, out):
    base = rows(directory / "labmate-qwen3-base/transactions.jsonl")
    epoch3 = rows(directory / "labmate-qwen3-loans/transactions.jsonl")
    if [row["test_id"] for row in base] != [row["test_id"] for row in epoch3]:
        raise ValueError("Isolated runs do not share the same test cases")
    replay_metrics = {}
    paired = {row["test_id"] for row in base if row["generation"]} & {
        row["test_id"] for row in epoch3 if row["generation"]}
    fields = ("verdict_name", "verdict_args", "verdict_exact", "four_tool_names", "replay_loop_correct")
    chart = []
    for name, group in (("base", base), ("epoch3", epoch3)):
        shared = [row for row in group if row["test_id"] in paired]
        latency = [row["end_to_end_replay_ms"] for row in shared]
        replay_metrics[name] = {"attempts": len(group), "generated": sum(bool(row["generation"]) for row in group),
                                "paired_generated": len(shared), "paired_metrics": {
                                    field: sum(row["scores"][field] for row in shared) for field in fields},
                                "paired_replay_ms": metrics(latency),
                                "errors": Counter(row["app_result"].get("error") or "none" for row in group)}
        for row in group:
            generation = next(iter(row["generation"]), {})
            chart.append({"case": row["test_id"], "model": name, "generated": bool(generation),
                          "error": row["app_result"].get("error"), "replay_ms": row["end_to_end_replay_ms"],
                          "stage_llama_ms": row["stages_ms"]["llama_http"],
                          "tokens_s": (generation.get("timings") or {}).get("predicted_per_second"), **row["scores"]})
    csv_write(out / "offline-transaction-rows.csv", list(chart[0]), chart)
    telemetry(directory / "tegrastats.log", out / "offline-tegrastats.csv")
    phases = rows(directory / "phases.jsonl")
    windows = {}
    with (out / "offline-tegrastats.csv").open() as file:
        stats = list(csv.DictReader(file))
    for model in ("labmate-qwen3-loans", "labmate-qwen3-base"):
        start = next(datetime.fromisoformat(event["at"]) for event in phases
                     if event["phase"] == "model_loaded_idle" and event.get("model") == model)
        end = next(datetime.fromisoformat(event["at"]) for event in phases
                   if event["phase"] == "model_done" and event.get("model") == model)
        # tegrastats timestamps have second resolution. Discard boundary seconds.
        samples = [row for row in stats if start < datetime.strptime(row["tegrastats_time_local"], "%m-%d-%Y %H:%M:%S")
                   .replace(tzinfo=KST) < end.replace(microsecond=0)]
        windows[model] = {key: metrics([int(row[key]) for row in samples]) for key in ("ram_mb", "swap_mb", "vdd_in_mw")}
    replay_metrics["telemetry"] = windows
    return replay_metrics


def physical_run(directory, out):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from return_demo.fc.commands import direct_items

    cases = [row for phase in ("normal", "wrong-item", "wrong-mass")
             if (path := directory / f"{phase}.jsonl").is_file() for row in rows(path)]
    if not cases:
        raise ValueError("No completed physical trials")
    references = load(directory.parent / "weight-db.json")
    ledger_uri = (directory / "test-loans.sqlite3").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(ledger_uri, uri=True)) as conn:
        receipt_ids = {record[0] for record in conn.execute("SELECT tx_id FROM labmate_fc_transactions")}
    table = []
    for row in cases:
        inspected = row["inspection"] or {}
        sensor = inspected.get("weight_sensor") or {}
        device = row["result"].get("hardware") or {}
        expected = row["expected"]["verdict"]
        requested = direct_items(row["command"], expected["arguments"]["action"])
        if not requested or any(item not in references or references[item].get("sizes") for item in requested):
            raise ValueError(f"Missing fixed unit-weight reference for {row['test_id']}")
        seen = Counter(box["name"] for box in inspected.get("yolo", []))
        target = sum(references[item]["unit_weight_g"] * n for item, n in requested.items())
        tolerance = sum(references[item]["tolerance_g"] * n for item, n in requested.items())
        image_ok = seen == requested
        grams = sensor.get("grams")
        mass_ok = sensor.get("status") == "stable" and grams is not None and abs(grams - target) <= tolerance
        table.append({"case": row["test_id"], "phase": row["phase"], "started_at": row["started_at"],
                      "finished_at": row["finished_at"], "app_http_ms": row["end_to_end_http_ms"],
                      "command": row["command"], "model": row["model"],
                      "grams": grams, "detected": json.dumps(seen), "target_grams": target, "tolerance_grams": tolerance,
                      "expected_approval": expected["name"] == "transaction_success", "yolo_approval": image_ok,
                      "weight_approval": mass_ok, "fusion_approval": image_ok and mass_ok,
                      "loan_before": json.dumps(row["remaining_before"]),
                      "loan_after": json.dumps(row["remaining_after"]),
                      "db_saved": row["result"].get("ledger_saved"),
                      "sqlite_receipt": row["result"]["operation"] in receipt_ids, "lcd": device.get("lcd"),
                      "led": device.get("led"), "servo": device.get("servo"), **row["scores"]})
    csv_write(out / "physical-offline-trials.csv", list(table[0]), table)
    by_test = {}
    for name in sorted({row["test_id"].split("-", 1)[0] for row in cases}):
        group = [row for row in cases if row["test_id"].startswith(name + "-")]
        by_test[name] = {"n": len(group), **Counter(key for row in group for key, value in row["scores"].items() if value)}
    rule_scores = {key: sum(row[key] == row["expected_approval"] for row in table)
                   for key in ("yolo_approval", "weight_approval", "fusion_approval")}
    telemetry(directory / "tegrastats.log", out / "physical-offline-tegrastats.csv")
    intervals = []
    for phase in {row["phase"] for row in cases}:
        group = [row for row in cases if row["phase"] == phase]
        intervals.append((min(datetime.fromisoformat(row["started_at"]) for row in group),
                          max(datetime.fromisoformat(row["finished_at"]) for row in group).replace(microsecond=0)))
    with (out / "physical-offline-tegrastats.csv").open() as file:
        window = []
        for row in csv.DictReader(file):
            stamp = datetime.strptime(row["tegrastats_time_local"], "%m-%d-%Y %H:%M:%S").replace(tzinfo=KST)
            if any(start < stamp < end for start, end in intervals):
                window.append(row)
    summary = {"cases": len(cases), "source": str(directory), "by_test": by_test, "rule_scores": rule_scores,
               "sqlite_receipts": sum(row["sqlite_receipt"] for row in table),
               "app_http_ms": metrics([row["end_to_end_http_ms"] for row in cases]),
               "telemetry": {key: metrics([int(row[key]) for row in window]) for key in ("ram_mb", "swap_mb", "vdd_in_mw")}}
    if (voice_path := directory / "voice-live.json").is_file():
        voice = load(voice_path)
        summary["voice_case"] = {key: voice[key] for key in ("voice_timing", "transcription_to_result_ms",
                                                            "transcription_start_to_result_ms")}
        summary["voice_case"]["sqlite_receipt"] = voice["result"]["operation"] in receipt_ids
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--training-logs", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--isolated-replay", type=Path)
    parser.add_argument("--physical-run", type=Path)
    args = parser.parse_args()
    root, out = args.workspace.resolve(), args.output.resolve()
    sensor = next((root / "LabMate/data").glob("weight-capture-*/calibration.json"))
    out.mkdir(parents=True, exist_ok=True)
    summary = {
        "legacy_qwen": legacy_qwen(root / "LabMate/evaluation/labmate_jetson", out),
        "yolo": yolo_metrics(root, out), "scale_calibration": calibration(sensor),
        "deployed_run": replay_log(args.training_logs, args.ledger, out),
        "transaction_split": training_split(root / "function_calling_mat/need_files/colab_inputs.zip"),
    }
    snapshot = out / "active-idle-tegrastats.txt"
    if snapshot.is_file():
        summary["idle_system"] = telemetry(snapshot, out / "active-idle-tegrastats.csv")
    if args.isolated_replay:
        summary["paired_offline"] = offline_replay(args.isolated_replay, out)
    if args.physical_run:
        summary["physical_offline"] = physical_run(args.physical_run, out)
    write_json(out / "reanalysis.json", summary)


if __name__ == "__main__":
    main()
