#!/usr/bin/env bash
# LabMate 전용 서버. 기존 fc_llm/8080은 건드리지 않는다.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
IMAGE=ghcr.io/nvidia-ai-iot/llama_cpp:r36.4-tegra-aarch64-cu126-22.04
NAME=labmate_llm
PORT="${LABMATE_LLM_PORT:-8081}"
MODEL="${LABMATE_MODEL:-Qwen3-0.6B-Q8_0.gguf}"
CONTEXT="${LABMATE_LLM_CONTEXT:-4096}"
case "${1:-start}" in
  pull) docker pull "$IMAGE"; exit ;;
  logs) docker logs -f "$NAME"; exit ;;
  stop) docker stop -t 30 "$NAME"; docker rm "$NAME"; exit ;;
  start) ;;
  *) echo '사용법: bash start_server.sh [pull|start|logs|stop]'; exit 1 ;;
esac
if [[ ! "$PORT" =~ ^[0-9]+$ ]] || (( PORT < 1024 || PORT > 65535 )); then
  echo 'LABMATE_LLM_PORT는 1024~65535로 지정하세요.' >&2; exit 1
fi
MODEL_PATH="$(realpath -e -- "$ROOT/models/$MODEL")" || {
  echo 'LabMate/models 안에 실제 GGUF를 준비하세요. agent/README.md 참고.' >&2; exit 1;
}
if [[ "$MODEL_PATH" != "$ROOT/models/"* || ! -f "$MODEL_PATH" || "$MODEL_PATH" != *.gguf ]]; then
  echo 'GGUF는 LabMate/models 내부에 있어야 합니다. 외부 링크는 사용하지 않습니다.' >&2; exit 1
fi
if docker container inspect "$NAME" >/dev/null 2>&1; then
  echo '전용 컨테이너가 이미 있습니다. logs 확인 또는 stop 후 다시 시작하세요.'; exit 1
fi
mkdir -p "$ROOT/.cache/llama"
docker run -d --name "$NAME" --runtime=nvidia \
  --label labmate.root="$ROOT" -p "127.0.0.1:$PORT:8080" \
  -v "$ROOT/models:/models:ro" -v "$ROOT/.cache/llama:/root/.cache" \
  "$IMAGE" llama-server -m "/models/${MODEL_PATH#"$ROOT/models/"}" \
  --alias labmate-qwen3 --jinja --reasoning-budget 0 -c "$CONTEXT" -np 1 -ngl 99 \
  --batch-size 512 --ubatch-size 128 --cache-ram 0 --sleep-idle-seconds 30 \
  --host 0.0.0.0 --port 8080

echo "LabMate 시작 중: http://127.0.0.1:$PORT / 로그: bash start_server.sh logs"
for (( attempt=0; attempt<120; attempt++ )); do
  if curl --max-time 2 -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    echo '준비 완료. python agent/rag.py 로 질문하세요.'; exit 0
  fi
  if [[ "$(docker inspect -f '{{.State.Running}}' "$NAME")" != true ]]; then
    docker logs --tail 30 "$NAME"; exit 1
  fi
  sleep 3
done
echo '준비 대기 시간 초과. bash start_server.sh logs 로 확인하세요.' >&2
exit 1
