#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
out="$(realpath "${1:?Supply a new evidence directory}")"
reference="$(realpath "${2:?Supply the existing EESOB benchmark run directory}")"
deployed="${3:-$root/models/eesob.engine}"
python="${LABMATE_EVAL_PYTHON:-$root/.venv/bin/python}"
trtexec="${LABMATE_TRTEXEC:-/usr/src/tensorrt/bin/trtexec}"
benchmark="$root/benchmarks/yolo_tensorrt/benchmark.py"

mkdir -p "$out"
cd "$out"
mkdir engines inputs validation
cp "$reference/model.json" .
cp "$reference/inputs/"{sources.json,timing.npy,check.npy} inputs/
cp "$reference/validation/dataset.json" validation/
ln -s "$reference/validation/images" validation/images
"$python" - "$deployed" <<'PY'
import json
from pathlib import Path
from struct import unpack
import sys

with Path(sys.argv[1]).open("rb") as engine:
    header_bytes = unpack("<I", engine.read(4))[0]
    if not 1 <= header_bytes <= 65536:
        raise ValueError("Expected an Ultralytics TensorRT engine header.")
    metadata = json.loads(engine.read(header_bytes))
    Path("deployed-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    Path("engines/yolo_fp16.engine").write_bytes(engine.read())
PY
sha256sum "$deployed" engines/yolo_fp16.engine >checksums.sha256
export CUDA_MODULE_LOADING=LAZY YOLO_AUTOINSTALL=false OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
# Keep the user-facing demo responsive if the shared Jetson hits memory pressure.
printf '750\n' > /proc/self/oom_score_adj
"$python" "$benchmark" --worker inspect FP16 >inspect.log 2>&1
"$python" "$benchmark" --worker evaluate FP16 0.40 0.25 0.70 >validation.log 2>&1
input="$("$python" -c 'import json; print(json.load(open("engines/yolo_fp16.io.json"))["inputs"]["timing"]["file"])')"
for repeat in 1 2 3; do
    tegrastats --interval 250 >"tegrastats-r$repeat.log" &
    stats_pid=$!
    trap 'kill "$stats_pid" 2>/dev/null || true' EXIT
    "$python" -c 'import pathlib, resource, subprocess, sys
out, command = sys.argv[1], sys.argv[2:]
result = subprocess.run(command, check=False)
pathlib.Path(out).write_text(str(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss) + "\n")
sys.exit(result.returncode)
' "rss-r$repeat-kib.txt" "$trtexec" \
        --loadEngine=engines/yolo_fp16.engine --loadInputs="images:$input" --device=0 --infStreams=1 \
        --noDataTransfers --warmUp=1000 --duration=11 --iterations=200 --percentile=95 \
        --exportTimes="timing-r$repeat.json" >"timing-r$repeat.log" 2>&1
    kill "$stats_pid"
    wait "$stats_pid" || true
    trap - EXIT
done
