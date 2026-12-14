"""Collect 5020 state, redacted transaction evidence and Jetson telemetry without controlling the demo."""

import argparse
import csv
from datetime import datetime
import json
from math import ceil
from pathlib import Path
import re
from statistics import mean, median
import subprocess
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from zoneinfo import ZoneInfo


KST = ZoneInfo("Asia/Seoul")
STATE_FIELDS = ("sampled_at", "camera", "detector", "fps", "running", "voice_status", "connected", "tared",
                "stable", "grams", "raw", "detected", "error")
ATTEMPT_FIELDS = ("attempt_id", "observed_at", "started_at", "finished_at", "model", "source", "action",
                  "verdict", "reason", "saved", "loans_before", "loans_after", "grams", "weight_status",
                  "device_led", "device_lcd", "device_servo", "error", "app_ms", "work_thread_ms", "llm_ms",
                  "prompt_tokens", "completion_tokens", "audio_ms", "stt_decode_ms", "stt_after_recording_ms")
TELEMETRY = re.compile(r"^([\d-]+ [\d:]+) RAM (\d+)/(\d+)MB.*?SWAP (\d+)/\d+MB.*?VDD_IN (\d+)mW/(\d+)mW")


def now():
    return datetime.now(KST).isoformat(timespec="milliseconds")


def metrics(values):
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    return {"n": len(ordered), "min": ordered[0], "median": median(ordered),
            "mean": round(mean(ordered), 3), "max": ordered[-1], "p95": ordered[ceil(len(ordered) * .95) - 1]}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def telemetry(raw, output):
    parsed = []
    with raw.open(encoding="utf-8") as file:
        for line in file:
            if match := TELEMETRY.search(line):
                parsed.append((match[1], *map(int, match.groups()[1:])))
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("tegrastats_time_local", "ram_mb", "ram_total_mb", "swap_mb", "vdd_in_mw", "vdd_in_avg_mw"))
        writer.writerows(parsed)
    return {"ram_mb": metrics([row[1] for row in parsed]), "swap_mb": metrics([row[3] for row in parsed]),
            "vdd_in_mw": metrics([row[5] for row in parsed])}


def state_row(state, sampled):
    scale = state.get("scale", {})
    return {"sampled_at": sampled, **{key: state.get(key) for key in STATE_FIELDS[1:6]},
            **{key: scale.get(key) for key in STATE_FIELDS[6:11]},
            "detected": compact(state.get("detected", []))}


def attempt_row(record, timing, sampled):
    result = record.get("result", {})
    payload = result.get("model_input")
    payload = payload if isinstance(payload, dict) else {}
    sensor = (record.get("inspection") or {}).get("weight_sensor", {})
    calls = (result.get("model_output") or {}).get("tool_calls") or []
    verdict = calls[0]["function"] if calls else {}
    hardware = result.get("hardware") or {}
    llm = next((call for call in record.get("model_calls", []) if call.get("stage") == "decision"), {})
    usage = (llm.get("response") or {}).get("usage") or {}
    duration_s = result.get("duration_s")
    voice = timing if "마이크" in (result.get("input_source") or "") else {}
    return {"attempt_id": record["attempt_id"], "observed_at": sampled, "started_at": record.get("started_at"),
            "finished_at": record.get("finished_at"), "model": result.get("model", record.get("selected_model")),
            "source": result.get("input_source"), "action": result.get("action"), "verdict": verdict.get("name"),
            "reason": (verdict.get("arguments") or {}).get("reason"), "saved": result.get("ledger_saved"),
            "loans_before": compact(payload.get("loan_db")), "loans_after": compact(result.get("loan_db")),
            "grams": sensor.get("grams"), "weight_status": sensor.get("status"),
            "device_led": hardware.get("led"), "device_lcd": hardware.get("lcd"), "device_servo": hardware.get("servo"),
            "error": result.get("error") or hardware.get("lcd_error") or result.get("log_error"),
            "app_ms": record.get("duration_ms"), "work_thread_ms": round(duration_s * 1000) if duration_s is not None else None,
            "llm_ms": llm.get("duration_ms"), "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"), "audio_ms": voice.get("audio_ms"),
            "stt_decode_ms": voice.get("decode_ms"), "stt_after_recording_ms": voice.get("after_recording_ms")}


def current_id(state):
    path = (state.get("result") or {}).get("training_log") or ""
    attempt = Path(path).stem
    return attempt if re.fullmatch(r"[a-f0-9]{32}", attempt) else None


def collect(args):
    opener = build_opener(ProxyHandler({}))

    def get(endpoint):
        with opener.open(f"{args.url.rstrip('/')}/api/{endpoint}", timeout=3) as response:
            return json.load(response)

    initial = get("state")
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    evidence = args.output / "attempts"
    evidence.mkdir()
    write_json(args.output / "session.json", {"started_at": now(), "url": args.url,
                                               "selected_model": initial.get("selected_model"),
                                               "label": args.label, "interval_s": args.interval,
                                               "expected_reference_g": args.expected_g})
    seen = {current_id(initial)}
    completed, stable_weights, read_errors = [], [], 0
    deadline = monotonic() + args.duration if args.duration else float("inf")
    raw = args.output / "tegrastats.txt"
    print(f"Collecting read-only evidence in {args.output}. Finish with Ctrl+C.", flush=True)
    with raw.open("w") as log, (args.output / "state.csv").open("w", newline="", encoding="utf-8") as states, \
         (args.output / "attempts.csv").open("w", newline="", encoding="utf-8") as attempts:
        monitor = subprocess.Popen(["tegrastats", "--interval", "200"], stdout=log, stderr=log)
        state_csv = csv.DictWriter(states, fieldnames=STATE_FIELDS)
        attempt_csv = csv.DictWriter(attempts, fieldnames=ATTEMPT_FIELDS)
        state_csv.writeheader()
        attempt_csv.writeheader()
        try:
            while monotonic() < deadline:
                sampled = now()
                try:
                    state = get("state")
                    row = state_row(state, sampled)
                    state_csv.writerow(row)
                    if row["connected"] and row["tared"] and row["stable"] and isinstance(row["grams"], (int, float)):
                        stable_weights.append(row["grams"])
                    attempt = current_id(state)
                    if attempt is not None and attempt not in seen:
                        record = get(f"evidence/{attempt}")
                        write_json(evidence / f"{attempt}.json", record)
                        values = attempt_row(record, state.get("voice_timing") or {}, sampled)
                        attempt_csv.writerow(values)
                        attempts.flush()
                        seen.add(attempt)
                        completed.append(values)
                        print(values["attempt_id"], values["verdict"], values["saved"], flush=True)
                except (OSError, URLError, ValueError) as error:
                    read_errors += 1
                    state_csv.writerow({"sampled_at": sampled, "error": str(error)})
                states.flush()
                sleep(args.interval)
        except KeyboardInterrupt:
            pass
        finally:
            monitor.terminate()
            monitor.wait(timeout=5)
    summary = {"finished_at": now(), "completed_attempts": len(completed), "read_errors": read_errors,
               "app_ms": metrics([row["app_ms"] for row in completed if row["app_ms"] is not None]),
               "stable_scale_samples_g": metrics(stable_weights), **telemetry(raw, args.output / "tegrastats.csv")}
    if args.expected_g is not None:
        summary["reference_g"] = args.expected_g
        summary["median_error_g"] = round(median(stable_weights) - args.expected_g, 3) if stable_weights else None
    write_json(args.output / "summary.json", summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:5020")
    parser.add_argument("--label", default="integrated")
    parser.add_argument("--duration", type=float, default=0, help="Seconds, or 0 to collect until Ctrl+C.")
    parser.add_argument("--interval", type=float, default=.25)
    parser.add_argument("--expected-g", type=float, help="Known reference mass of a single stable placement.")
    args = parser.parse_args()
    if args.interval <= 0 or args.duration < 0:
        parser.error("interval must be positive and duration must be nonnegative")
    collect(args)


if __name__ == "__main__":
    main()
