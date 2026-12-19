#!/usr/bin/env bash
# Usage (job args): <base-model> <run-name> [extra train.py flags]
set -euo pipefail
BASE="$1"; NAME="$2"; shift 2
mkdir -p "/out/$NAME"
pip freeze > "/out/$NAME/requirements.lock"   # exact versions this run used
nvidia-smi --query-gpu=name,memory.total --format=csv > "/out/$NAME/gpu.txt" || true
python train.py --base "$BASE" --name "$NAME" --data /data --out /out "$@"
