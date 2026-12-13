#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
port="${1:-8082}"
trained="$root/../function_calling_mat/need_files/models/qwen3-0.6b-labmate-loans-Q8_0.gguf"
comparison="$root/models/Qwen3-1.7B-Q4_K_M.gguf"
rag_model="$root/models/${LABMATE_MODEL:-qwen3-0.6b-labmate-Q8_0.gguf}"
image="ghcr.io/nvidia-ai-iot/llama_cpp:r36.4-tegra-aarch64-cu126-22.04"

if [[ ! "$port" =~ ^[1-9][0-9]{3,4}$ ]] || (( port < 1024 || port > 65535 )); then
  echo '포트는 1024~65535 사이로 지정하세요.' >&2
  exit 1
fi
for model in "$trained" "$comparison"; do
  if [[ ! -s "$model" ]]; then
    echo "모델 파일을 확인하세요. $model" >&2
    exit 1
  fi
done

if [[ ! -s "$rag_model" && -z "${LABMATE_MODEL:-}" ]]; then
  rag_model="$root/models/Qwen3-0.6B-Q8_0.gguf"
fi
rag_mount=()
rag_catalog=()
if [[ -f "$rag_model" && -s "$rag_model" ]]; then
  rag_mount=(-v "$rag_model:/rag-models/labmate-qwen3.gguf:ro")
  rag_catalog=(--models-dir /rag-models)
fi

docker run -d --rm --name "labmate_transaction_router_$port" --runtime=nvidia \
  -p "127.0.0.1:$port:8080" \
  -v "$trained:/models/labmate-loans.gguf:ro" \
  -v "$comparison:/models/qwen3-1.7b.gguf:ro" \
  -v "$root/return_demo/fc/transaction-models.ini:/models/presets.ini:ro" \
  "${rag_mount[@]}" \
  "$image" llama-server --models-preset /models/presets.ini --models-max 1 \
  "${rag_catalog[@]}" \
  --jinja --parallel 1 --batch-size 256 --ubatch-size 64 --cache-ram 0 --sleep-idle-seconds 30 \
  --host 0.0.0.0 --port 8080
