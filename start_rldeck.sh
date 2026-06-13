#!/usr/bin/env bash
# start_rldeck.sh - launch rldeck for development.
#   conda env rldeck_gpu -> backend (uvicorn :8000) -> wait-for-ready -> frontend (vite)
#   Backend + frontend run as a SPLIT VIEW via tmux inside one Konsole window.
#   Falls back to separate Konsole windows if tmux is absent (or pass --tabs).
#   Paths are relative to this script, so the folder can be moved.
#
# Flags:
#   --no-reload      disable uvicorn --reload (stops the server restarting when a
#                    file in the codebase is edited). Default: reload ON.
#   --tabs           force separate Konsole windows instead of a tmux split.
#   --gpu-tune       apply nvidia-smi power/fan limits first (needs sudo; default off).
#   --skip-frontend  backend only.

set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="rldeck_gpu"
BACKEND_PORT=8000
HEALTH_URL="http://localhost:${BACKEND_PORT}/api/train/status"
SESSION="rldeck"

RELOAD="--reload"
LAYOUT="tmux"
GPU_TUNE=false
RUN_FRONTEND=true
for arg in "$@"; do
  case "$arg" in
    --no-reload)     RELOAD="" ;;
    --tabs)          LAYOUT="tabs" ;;
    --gpu-tune)      GPU_TUNE=true ;;
    --skip-frontend) RUN_FRONTEND=false ;;
    *) echo "unknown flag: $arg"; exit 1 ;;
  esac
done

# Kill stale instances (the duplicate-process source)
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 0.5

# Optional GPU power/fan limits (needs sudo; X-server specific)
if $GPU_TUNE; then
  echo "Applying GPU power/fan limits (sudo)..."
  sudo nvidia-smi -pl 350
  sudo /usr/bin/nvidia-settings -a "*:1[gpu:0]/GPUFanControlState=1" \
       -a "*:1[fan-0]/GPUTargetFanSpeed=33" -a "*:1[fan-1]/GPUTargetFanSpeed=33"
fi

# Commands each pane runs. The conda hook is made explicit (\$ stays literal here,
# expands inside the pane shell); $ROOT/$RELOAD expand NOW in the launcher.
ACT="eval \"\$(conda shell.bash hook)\" && conda activate $ENV_NAME"
BACKEND_CMD="$ACT && export TF_CPP_MIN_LOG_LEVEL=2 && cd \"$ROOT\" && echo '[backend] uvicorn :$BACKEND_PORT reload=${RELOAD:-off}' && python -m uvicorn apps.rldeck.api.main:app --port $BACKEND_PORT $RELOAD"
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
