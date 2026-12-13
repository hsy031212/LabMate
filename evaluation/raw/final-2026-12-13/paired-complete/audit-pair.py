"""Verify every replay pair against the interrupted run and recalculate its metrics."""

import csv
import json
from collections import Counter
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from sys import path

path[:0] = [str(Path.cwd()), str(Path.cwd() / 'evaluation/final_performance')]

from evaluation.final_performance.reanalyze import offline_replay
from evaluation.final_validation.measure import stats
from evaluation.final_validation.summarize import gpu_samples, jsonl, resource_summary, window

out = Path(__file__).resolve().parent
plan = (out / "test-plan.json").read_bytes()
assert plan == (out.parent / "paired-rerun" / "test-plan.json").read_bytes()
assert plan == (out.parent / "offline-02" / "test-plan.json").read_bytes()
cases = json.loads(plan)
ids = [case["id"] for case in cases]
assert len(ids) == len(set(ids)) == 30
assert not any(case["exact_command_overlap"] for case in cases)

analysis = {
    "test_plan_sha256": sha256(plan).hexdigest(),
    "matched_case_ids": ids,
    "models": {},
}
telemetry = gpu_samples(out / "tegrastats.log")
process_samples = jsonl(out / "process-memory.jsonl")
rows_by_model = {}
for model in ("labmate-qwen3-base", "labmate-qwen3-loans"):
    rows = jsonl(out / model / "transactions.jsonl")
    assert [row["test_id"] for row in rows] == ids
    for row, case in zip(rows, cases):
        assert row["model"] == model and row["http_status"] == 202
        assert (row["expected"], row["command"], row["yolo"], row["scale"]) == (
            case["expected"], case["command"], case["yolo"], case["scale"]
        )
        assert len(row["generation"]) == 1
        assert row["generation"][0]["tokens_predicted"] > 0
        assert row["generation"][0]["timings"]["predicted_per_second"] > 0
    rows_by_model[model] = rows
    readings = [
        worker for sample in process_samples for worker in sample["workers"]
        if worker["model"] == model and "VmHWM_KiB" in worker and "VmRSS_KiB" in worker
    ]
    analysis["models"][model] = {
        "generated": len(rows),
        "scores": {key: sum(row["scores"][key] for row in rows) for key in rows[0]["scores"]},
        "llm_wall_ms": stats(row["stages_ms"]["llama_http"] for row in rows),
        "replay_wall_ms": stats(row["end_to_end_replay_ms"] for row in rows),
        "generation_tok_s": stats(row["generation"][0]["timings"]["predicted_per_second"] for row in rows),
        "generated_tokens": stats(row["generation"][0]["tokens_predicted"] for row in rows),
        "model_worker_rss_MiB": {
            "sample_count": len(readings),
            "sampled_RSS": stats(round(worker["VmRSS_KiB"] / 1024, 3) for worker in readings),
            "observed_kernel_peak_RSS": round(max(worker["VmHWM_KiB"] for worker in readings) / 1024, 3),
        },
        "tegrastats_active_window": resource_summary(window(
            telemetry, datetime.fromisoformat(rows[0]["started_at"]), datetime.fromisoformat(rows[-1]["finished_at"])
        )),
        "app_errors": dict(Counter(row["app_result"].get("error") for row in rows)),
    }

base, tuned = rows_by_model.values()
with (out / "same-input-pairs.csv").open("w", newline="") as result:
    table = csv.writer(result)
    table.writerow(["case_id", "base_function", "epoch3_function", "base_exact", "epoch3_exact",
                    "base_error", "epoch3_error", "base_reply_ms", "epoch3_reply_ms"])
    for a, b in zip(base, tuned):
        table.writerow([
            a["test_id"],
            a["raw_calls"][0].get("name") if a["raw_calls"] else None,
            b["raw_calls"][0].get("name") if b["raw_calls"] else None,
            a["scores"]["verdict_exact"], b["scores"]["verdict_exact"],
            a["app_result"].get("error"), b["app_result"].get("error"),
            a["stages_ms"]["llama_http"], b["stages_ms"]["llama_http"],
        ])
derived = out / "reanalysis"
derived.mkdir(exist_ok=True)
analysis["reanalysis"] = offline_replay(out, derived)
(out / "paired-analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n")
