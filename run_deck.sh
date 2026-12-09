#!/usr/bin/env bash
# run_deck.sh - start rldeck: backend (uvicorn :8000), then the frontend (vite :5173) once the backend answers.
#   First start builds .venv: uv sync when uv is installed, else a venv from requirements.txt by pip; then npm install.
#   Backend and frontend run as a tmux split in one Konsole window; separate Konsole windows without tmux or with --tabs.
#   Paths are relative to this script, so the folder can be moved. Windows: run_deck.bat (CPU).
#
# Flags:
#   --gpu            train on the NVIDIA GPU: the gpu extra on first start, cuda_env.sh, a GPU check
#                    and tools/gpu_tune.sh when it exists (a local power/fan tune kept out of the repo). Default: CPU.
#   --no-reload      disable uvicorn --reload. Default: reload on.
#   --tabs           separate Konsole windows instead of a tmux split.
#   --no-gpu-tune    with --gpu, skip tools/gpu_tune.sh.
#   --pl-NNN|--pl=NNN  power limit in watts, passed on to tools/gpu_tune.sh.
#   --skip-frontend  backend only.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
BACKEND_PORT=8000
HEALTH_URL="http://localhost:${BACKEND_PORT}/api/train/status"
SESSION="rldeck"
RELOAD="--reload"
LAYOUT="tmux"
GPU=false
GPU_TUNE=true
PL_OVERRIDE=""
RUN_FRONTEND=true
for arg in "$@"; do
  case "$arg" in
    --gpu)           GPU=true ;;
    --no-reload)     RELOAD="" ;;
    --tabs)          LAYOUT="tabs" ;;
    --no-gpu-tune)   GPU_TUNE=false ;;
    --pl-*)          PL_OVERRIDE="${arg#--pl-}" ;;
    --pl=*)          PL_OVERRIDE="${arg#--pl=}" ;;
    --skip-frontend) RUN_FRONTEND=false ;;
    *) echo "unknown flag: $arg"; exit 1 ;;
  esac
done
# First start: the Python env, with uv when it is installed, else with pip from requirements.txt.
if [ ! -x "$VENV/bin/python" ]; then
  EXTRA=""; $GPU && EXTRA="gpu"
  if command -v uv >/dev/null 2>&1; then
    echo "[setup] uv sync ${EXTRA:+--extra $EXTRA}"
    ( cd "$ROOT" && uv sync ${EXTRA:+--extra $EXTRA} ) || { echo "[setup] uv sync failed"; exit 1; }
  else
    PYBIN="$(command -v python3.12 || command -v python3)"
    echo "[setup] no uv - building .venv with $PYBIN and pip"
    "$PYBIN" -m venv "$VENV" \
      && "$VENV/bin/pip" install -r "$ROOT/requirements.txt" \
      && "$VENV/bin/pip" install -e "$ROOT${EXTRA:+[$EXTRA]}" \
      || { echo "[setup] pip install failed - delete .venv and start again once the cause is fixed"; exit 1; }
  fi
fi
if $RUN_FRONTEND && [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "[setup] npm install"
  ( cd "$ROOT/frontend" && npm install ) || { echo "[setup] npm install failed"; exit 1; }
fi
# Kill stale instances (the duplicate-process source)
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 0.5
if $GPU && $GPU_TUNE && [ -x "$ROOT/tools/gpu_tune.sh" ]; then
  "$ROOT/tools/gpu_tune.sh" ${PL_OVERRIDE:+--pl=$PL_OVERRIDE}
fi
# Commands each pane runs; $ROOT, $VENV and $RELOAD expand now in the launcher.
if $GPU; then
  # cuda_env.sh puts the CUDA libraries from .venv on LD_LIBRARY_PATH for TensorFlow.
  ACT="source \"$VENV/bin/activate\" && source \"$ROOT/cuda_env.sh\""
  CHECK="{ echo '--- GPU Check ---'; python -c 'import tensorflow as tf; print(\"Devices found:\", tf.config.list_physical_devices(\"GPU\"))' || echo '(GPU check failed - continuing)'; echo '-----------------'; } && "
else
  ACT="source \"$VENV/bin/activate\" && export CUDA_VISIBLE_DEVICES=-1"
  CHECK=""
fi
BACKEND_CMD="$ACT && export TF_CPP_MIN_LOG_LEVEL=2 && cd \"$ROOT\" && ${CHECK}echo '[backend] uvicorn :$BACKEND_PORT reload=${RELOAD:-off} gpu=$GPU' && python -m uvicorn apps.rldeck.api.main:app --port $BACKEND_PORT $RELOAD"
FRONTEND_CMD="cd \"$ROOT/frontend\" && echo '[frontend] waiting for backend health...' && until curl -s \"$HEALTH_URL\" >/dev/null 2>&1; do sleep 0.5; done && echo '[frontend] backend up - starting vite' && npm run dev"
if [ "$LAYOUT" = "tmux" ] && command -v tmux >/dev/null 2>&1; then
  tmux kill-session -t "$SESSION" 2>/dev/null
  tmux new-session -d -s "$SESSION" -n dev
  tmux send-keys -t "$SESSION:0.0" "$BACKEND_CMD" C-m
  if $RUN_FRONTEND; then
    tmux split-window -h -t "$SESSION:0.0"
    tmux send-keys -t "$SESSION:0.1" "$FRONTEND_CMD" C-m
    tmux select-layout -t "$SESSION" even-horizontal
  fi
  if command -v konsole >/dev/null 2>&1; then
    konsole -e tmux attach -t "$SESSION" >/dev/null 2>&1 &
    echo "launched in Konsole (tmux split '$SESSION'). detach: Ctrl-b d | stop: ./stop_deck.sh"
  else
    tmux attach -t "$SESSION"
  fi
else
  # Fallback: separate Konsole windows (no split). Install tmux for the split view.
  if command -v konsole >/dev/null 2>&1; then
    konsole --title "rldeck backend" -e bash -lc "$BACKEND_CMD; exec bash" &
    $RUN_FRONTEND && konsole --title "rldeck frontend" -e bash -lc "$FRONTEND_CMD; exec bash" &
    echo "launched backend + frontend in separate Konsole windows."
  else
    echo "no tmux and no konsole - running backend in this terminal; start the frontend yourself."
    bash -lc "$BACKEND_CMD"
  fi
fi
