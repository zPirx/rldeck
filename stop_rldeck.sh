#!/usr/bin/env bash
# stop_rldeck.sh - stop (and optionally restart) the rldeck dev servers.
#   Default: stop backend (uvicorn :8000) + frontend (vite :5173) + the tmux
#   split session, mirroring start_rldeck.sh's own kill logic. Path-relative
#   (the folder can be moved). Run: bash stop_rldeck.sh [flags]
#
# Flags:
#   --restart        stop, then exec ./start_rldeck.sh (other flags pass through).
#   --with-trainer   ALSO kill a running trainer holding the IPC port (61115).
#                    DESTRUCTIVE to an active run - opt-in (servers != trainer).
#   (any other flag is forwarded to start_rldeck.sh when --restart is set.)
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SESSION="rldeck"
BACKEND_PORT=8000
VITE_PORT=5173
TRAINER_IPC_PORT=61115

RESTART=false
WITH_TRAINER=false
PASS=()
for arg in "$@"; do
  case "$arg" in
    --restart)      RESTART=true ;;
    --with-trainer) WITH_TRAINER=true ;;
    *)              PASS+=("$arg") ;;   # forwarded to start on --restart
  esac
done

echo "[stop] stopping rldeck dev servers..."

# tmux split session (ends both panes if running under tmux)
if command -v tmux >/dev/null 2>&1; then
  if tmux kill-session -t "$SESSION" 2>/dev/null; then
    echo "  - tmux session '$SESSION' killed"
  else
    echo "  - no tmux session '$SESSION'"
  fi
fi

# backend (uvicorn reloader + worker share this cmdline) + frontend (vite)
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null && echo "  - backend (uvicorn) killed" || echo "  - no backend process"
pkill -f "vite" 2>/dev/null && echo "  - frontend (vite) killed" || echo "  - no frontend process"

# belt-and-suspenders: free the ports by whoever still holds them (orphaned
# reload workers pkill -f can miss). fuser is silent when nothing is bound.
if command -v fuser >/dev/null 2>&1; then
  fuser -k "${BACKEND_PORT}/tcp" 2>/dev/null && echo "  - freed :${BACKEND_PORT}" || true
  fuser -k "${VITE_PORT}/tcp"    2>/dev/null && echo "  - freed :${VITE_PORT}"    || true
fi

if $WITH_TRAINER; then
  echo "[stop] --with-trainer: sweeping the trainer (IPC :$TRAINER_IPC_PORT)..."
  if command -v fuser >/dev/null 2>&1; then
    fuser -k "${TRAINER_IPC_PORT}/tcp" 2>/dev/null \
      && echo "  - trainer on :$TRAINER_IPC_PORT killed" \
      || echo "  - no trainer on :$TRAINER_IPC_PORT"
  else
    echo "  - fuser unavailable; cannot port-kill the trainer"
  fi
fi

sleep 0.5
echo "[stop] done."

if $RESTART; then
  echo "[stop] --restart -> launching start_rldeck.sh ${PASS[*]:-}"
  if [ "${#PASS[@]}" -gt 0 ]; then
    exec bash "$ROOT/start_rldeck.sh" "${PASS[@]}"
  else
    exec bash "$ROOT/start_rldeck.sh"
  fi
fi
