#!/usr/bin/env bash
# start_rldeck.sh - launch rldeck for development.
#   conda env rldeck_gpu -> backend (uvicorn :8000) -> wait-for-ready -> frontend (vite)
#   Backend + frontend run as a SPLIT VIEW via tmux inside one Konsole window.
#   Falls back to separate Konsole windows if tmux is absent (or pass --tabs).
#   Paths are relative to this script, so the folder can be moved.
#   Backend pane quiets TF noise and logs visible GPU devices before uvicorn.
#   GPU power/fan tune runs AUTOMATICALLY (auto-detects GPU + fans, clamps power).
#
# Flags:
#   --no-reload      disable uvicorn --reload. Default: reload ON.
#   --tabs           force separate Konsole windows instead of a tmux split.
#   --no-gpu-tune    skip the automatic GPU power/fan tune (default: tune ON).
#   --pl-NNN|--pl=NNN  override GPU power limit in watts; clamped to card min/max.
#   --skip-frontend  backend only.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="rldeck_gpu"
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
# Auto GPU power/fan tune (default ON; --no-gpu-tune to skip). Auto-detects the GPU,
# clamps the power limit to the card's max, applies fan control to each detected fan.
# nvidia-settings needs an X session ($DISPLAY); skipped cleanly if absent.
if $GPU_TUNE && command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L 2>/dev/null | grep -q '^GPU'; then
  echo "--- GPU tune (auto; sudo) ---"
  DESIRED_PL=350
  if [ -n "$PL_OVERRIDE" ]; then
    case "$PL_OVERRIDE" in
      ''|*[!0-9]*) echo "  !! ignoring non-numeric --pl value '$PL_OVERRIDE'" ;;
      *) DESIRED_PL="$PL_OVERRIDE"; echo "  power limit requested via flag: ${DESIRED_PL}W" ;;
    esac
  fi
  MAXPL="$(nvidia-smi -q -d POWER 2>/dev/null | grep -i 'Max Power Limit' | head -1 | grep -oE '[0-9]+' | head -1)"
  MINPL="$(nvidia-smi -q -d POWER 2>/dev/null | grep -i 'Min Power Limit' | head -1 | grep -oE '[0-9]+' | head -1)"
  PL="$DESIRED_PL"
  if [ -n "${MAXPL:-}" ] && [ "$PL" -gt "$MAXPL" ]; then PL="$MAXPL"; echo "  ${DESIRED_PL}W > card max ${MAXPL}W -> clamping to ${MAXPL}W"; fi
  if [ -n "${MINPL:-}" ] && [ "$PL" -lt "$MINPL" ]; then PL="$MINPL"; echo "  ${DESIRED_PL}W < card min ${MINPL}W -> clamping to ${MINPL}W"; fi
  if sudo -v; then
    if sudo nvidia-smi -pl "$PL"; then echo "  power limit -> ${PL}W"; else echo "  !! nvidia-smi -pl FAILED"; fi
    if [ -n "${DISPLAY:-}" ] && command -v nvidia-settings >/dev/null 2>&1; then
      mapfile -t FANS < <(nvidia-settings -q fans 2>/dev/null | grep -oE '\[fan:[0-9]+\]' | sort -u)
      if [ "${#FANS[@]}" -gt 0 ]; then
        FAN_ARGS=(-a "[gpu:0]/GPUFanControlState=1")
        for f in "${FANS[@]}"; do FAN_ARGS+=(-a "${f}/GPUTargetFanSpeed=33"); done
        if sudo nvidia-settings "${FAN_ARGS[@]}"; then echo "  fan control: ${#FANS[@]} fan(s) -> 33%"; else echo "  !! nvidia-settings FAILED (paste 'nvidia-settings -q fans' and I'll fix the target syntax)"; fi
      else
        echo "  !! no fans detected via 'nvidia-settings -q fans' - skipping fan control"
      fi
    else
      echo "  !! no \$DISPLAY or nvidia-settings on PATH - skipping fan control"
    fi
    nvidia-smi -q -d POWER 2>/dev/null | grep -i -m1 'Power Limit' || true
  else
    echo "  !! sudo unavailable - skipping GPU tune"
  fi
  echo "-----------------"
elif $GPU_TUNE; then
  echo ">> GPU tune ON but no NVIDIA GPU detected - skipping."
else
  echo ">> GPU tune skipped (--no-gpu-tune)."
fi
# Commands each pane runs. The conda hook is made explicit (\$ stays literal here,
# expands inside the pane shell); $ROOT/$RELOAD expand NOW in the launcher.
ACT="eval \"\$(conda shell.bash hook)\" && conda activate $ENV_NAME"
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
