#!/bin/bash
PROJECT="/mount/point2/linux/code/rldeck"
PYTHON="/home/dave/.conda/envs/rldeck/bin/python"

# Kill any existing instances
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 0.5

# Write a temporary ksession script for Konsole
KSESSION=$(mktemp /tmp/rldeck_XXXXXX.sh)
chmod +x "$KSESSION"

cat > "$KSESSION" << INNER
#!/bin/bash
# Tab 1: Backend
cd $PROJECT
$PYTHON -m uvicorn apps.rldeck.api.main:app --reload --port 8000 &
BACKEND_PID=\$!

# Tab 2: Frontend (wait for backend)
konsole --new-tab --title "Frontend" -e bash -c "
  cd $PROJECT/frontend
  echo 'Waiting for backend...'
  until curl -s http://localhost:8000/api/train/status >/dev/null 2>&1; do sleep 0.5; done
  echo 'Backend ready — starting Vite'
  npm run dev
  exec bash
" 2>/dev/null &

# Keep backend in foreground so Ctrl+C stops it
wait \$BACKEND_PID
INNER

konsole --title "rldeck — Backend" -e bash -c "bash $KSESSION; exec bash"
