#!/usr/bin/env bash
# start.sh - launch rldeck for development.
#   uv env .venv -> backend (uvicorn :8000) -> wait-for-ready -> frontend (vite)
#   Backend + frontend run as a SPLIT VIEW via tmux inside one Konsole window.
#   Falls back to separate Konsole windows if tmux is absent (or pass --tabs).
#   Paths are relative to this script, so the folder can be moved.
#   Backend pane quiets TF noise and logs visible GPU devices before uvicorn.
#   Runs tools/gpu_tune.sh first when it exists, a local power/fan tune kept out of the repo.
#
# Flags:
#   --no-reload      disable uvicorn --reload. Default: reload ON.
#   --tabs           force separate Konsole windows instead of a tmux split.
#   --no-gpu-tune    skip tools/gpu_tune.sh.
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
GPU_TUNE=true
PL_OVERRIDE=""
RUN_FRONTEND=true
for arg in "$@"; do
  case "$arg" in
    --no-reload)     RELOAD="" ;;
    --tabs)          LAYOUT="tabs" ;;
    --no-gpu-tune)   GPU_TUNE=false ;;
    --pl-*)          PL_OVERRIDE="${arg#--pl-}" ;;
    --pl=*)          PL_OVERRIDE="${arg#--pl=}" ;;
    --skip-frontend) RUN_FRONTEND=false ;;
    *) echo "unknown flag: $arg"; exit 1 ;;
  esac
done
# Kill stale instances (the duplicate-process source)
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 0.5
# A local GPU tune: tools/gpu_tune.sh runs when it exists (tools/ is not in the repo); --no-gpu-tune skips it.
if $GPU_TUNE && [ -x "$ROOT/tools/gpu_tune.sh" ]; then
  "$ROOT/tools/gpu_tune.sh" ${PL_OVERRIDE:+--pl=$PL_OVERRIDE}
fi
# Commands each pane runs; $ROOT, $VENV and $RELOAD expand now in the launcher.
# cuda_env.sh puts the CUDA libraries from .venv on LD_LIBRARY_PATH for TensorFlow.
ACT="source \"$VENV/bin/activate\" && source \"$ROOT/cuda_env.sh\""
BACKEND_CMD="$ACT && export TF_CPP_MIN_LOG_LEVEL=2 && cd \"$ROOT\" && { echo '--- GPU Check ---'; python -c 'import tensorflow as tf; print(\"Devices found:\", tf.config.list_physical_devices(\"GPU\"))' || echo '(GPU check failed - continuing)'; echo '-----------------'; } && echo '[backend] uvicorn :$BACKEND_PORT reload=${RELOAD:-off}' && python -m uvicorn apps.rldeck.api.main:app --port $BACKEND_PORT $RELOAD"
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
    echo "launched in Konsole (tmux split '$SESSION'). detach: Ctrl-b d | kill: tmux kill-session -t $SESSION"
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
