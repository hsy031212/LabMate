#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export YOLO_AUTOINSTALL=false
exec .venv/bin/python -B -u -m return_demo.app "$@"
