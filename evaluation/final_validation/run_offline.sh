#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
out="$(realpath "${1:?Supply a new evidence directory}")"
shift
mkdir -p "$out"
chmod 700 "$out"
python="${LABMATE_EVAL_PYTHON:-$root/.venv/bin/python}"
models="${LABMATE_EVAL_MODELS:-$root/../LabMate-final-demo/models}"
base="${LABMATE_EVAL_BASE:-$root/../LabMate/models/Qwen3-0.6B-Q8_0.gguf}"
image="${LABMATE_EVAL_IMAGE:-ghcr.io/nvidia-ai-iot/llama_cpp:r36.4-tegra-aarch64-cu126-22.04}"
trained="$models/transactions/LabMate-Transaction-Qwen3-0.6B-epoch3-Q8_0.gguf"
comparison="$models/Qwen3-1.7B-Q4_K_M.gguf"
rag_model="$models/${LABMATE_MODEL:-qwen3-0.6b-labmate-Q8_0.gguf}"
if [[ -z "${LABMATE_MODEL:-}" && ( ! -f "$rag_model" || ! -s "$rag_model" ) ]]; then
    rag_model="$base"
fi
container="labmate_final_validation_$$"
relay="$root/evaluation/final_validation/offline_socket.py"
live="${LABMATE_EVAL_LIVE:-0}"
cd "$root"

if [[ -e "$out/llama.sock" || -e "$out/tegrastats.log" ]]; then
    echo 'Choose an unused evidence directory.' >&2
    exit 1
fi
for model in "$trained" "$comparison" "$base" "$rag_model"; do
    if [[ ! -f "$model" || ! -s "$model" ]]; then
        echo "모델 파일을 확인하세요. $model" >&2
        exit 1
    fi
done
cp return_demo/fc/transaction-models.ini "$out/presets.ini"
cat >>"$out/presets.ini" <<'EOF'


[labmate-qwen3-base]
model = /models/qwen3-base.gguf
EOF
# Match the production router and add only the pre-tuning model.
docker run --pull never -d --rm --name "$container" --network none --runtime=nvidia --oom-score-adj 950 \
    -v "$trained:/models/labmate-loans.gguf:ro" \
    -v "$comparison:/models/qwen3-1.7b.gguf:ro" \
    -v "$rag_model:/rag-models/labmate-qwen3.gguf:ro" \
    -v "$base:/models/qwen3-base.gguf:ro" -v "$out:/evidence" \
    -v "$relay:/offline_socket.py:ro" --entrypoint /bin/sh "$image" -c '
    python3 /offline_socket.py unix /evidence/llama.sock 8080 &
    exec llama-server --models-preset /evidence/presets.ini --models-max 1 --models-dir /rag-models \
        --jinja --parallel 1 --batch-size 256 --ubatch-size 64 --cache-ram 0 --sleep-idle-seconds 30 \
        --host 127.0.0.1 --port 8080
' >"$out/container-id.txt"

tegrastats --interval 250 >"$out/tegrastats.log" &
stats_pid=$!
display_pid=
if [[ "$live" == 1 ]]; then
    "$python" "$relay" tcp "$out/ui.sock" 5020 >"$out/display-relay.log" 2>&1 &
    display_pid=$!
fi
cleanup() {
    if [[ -n "$display_pid" ]]; then
        kill "$display_pid" 2>/dev/null || true
    fi
    kill "$stats_pid" 2>/dev/null || true
    wait "$stats_pid" 2>/dev/null || true
    docker logs "$container" >"$out/llama.log" 2>&1 || true
    docker stop -t 5 "$container" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker inspect --format '{{.HostConfig.NetworkMode}} {{.Image}} {{.State.Pid}}' "$container" >"$out/container-network.txt"
docker exec "$container" python3 -c 'import socket; print(socket.if_nameindex()); print(open("/proc/net/route").read())' >>"$out/container-network.txt"
unshare --user --map-root-user --net bash -c '
    set -euo pipefail
    out=$1
    python=$2
    relay=$3
    live=$4
    shift 4
    ip link set lo up
    {
        readlink /proc/self/ns/net
        ip -brief address
        ip route
        "$python" -c "import socket; print(socket.if_nameindex()); print(open(\"/proc/net/route\").read())"
    } >"$out/app-network.txt"
    export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
    "$python" "$relay" tcp "$out/llama.sock" 8082 >"$out/relay.log" 2>&1 &
    relay_pid=$!
    trap "kill $relay_pid 2>/dev/null || true" EXIT
    for attempt in {1..60}; do
        if curl -fsS --max-time 1 http://127.0.0.1:8082/health >"$out/llama-health.json" 2>/dev/null; then
            if [[ "$live" == 1 ]]; then
                "$python" "$relay" unix "$out/ui.sock" 5020 >"$out/app-relay.log" 2>&1 &
                app_relay_pid=$!
                trap "kill $relay_pid $app_relay_pid 2>/dev/null || true" EXIT
                "$python" -B -u -m return_demo.app --function-calling --port 5020 "$@"
            else
                "$python" -B -u -m evaluation.final_validation.measure "$out" "$@"
            fi
            exit
        fi
        sleep 1
    done
    echo "The isolated llama-server did not become ready." >&2
    exit 1
' bash "$out" "$python" "$relay" "$live" "$@" | tee "$out/console.log"
