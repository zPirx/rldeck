#!/bin/bash
PROJECT="/mount/point2/linux/code/rldeck"
ENV_NAME="rldeck_gpu"

# Kill any existing instances
pkill -f "uvicorn apps.rldeck.api.main" 2>/dev/null
pkill -f "vite" 2>/dev/null
sleep 0.5

# Write a temporary ksession script for Konsole
KSESSION=$(mktemp /tmp/rldeck_XXXXXX.sh)
chmod +x "$KSESSION"

cat > "$KSESSION" << INNER
#!/bin/bash

# 0. GPU Settings (Requires sudo password entry)
echo "Applying GPU power limit and fan settings..."
sudo -S nvidia-smi -pl 350
sudo -S /usr/bin/nvidia-settings -a "*:1[gpu:0]/GPUFanControlState=1" -a "*:1[fan-0]/GPUTargetFanSpeed=33" -a "*:1[fan-1]/GPUTargetFanSpeed=33"

# 1. Initialize Conda for this shell session
eval "\$(conda shell.bash hook)"
conda activate $ENV_NAME

# 2. Quiet TensorFlow noise (Suppresses oneDNN info and CPU instruction warnings)
export TF_CPP_MIN_LOG_LEVEL=2

# 3. Log GPU status for peace of mind
echo "--- GPU Check ---"
python -c 'import tensorflow as tf; print("Devices found:", tf.config.list_physical_devices("GPU"))'
echo "-----------------"

# Tab 1: Backend
cd $PROJECT
# Running via 'python -m' ensures we use the environment's uvicorn and library path
python -m uvicorn apps.rldeck.api.main:app --reload --port 8000 &
BACKEND_PID=\$!

# Tab 2: Frontend (wait for backend)
konsole --new-tab --title "Frontend" -e bash -c "
  cd $PROJECT/frontend
  echo 'Waiting for backend...'
  # Wait for the status endpoint to return 200 OK
  until curl -s http://localhost:8000/api/train/status >/dev/null 2>&1; do sleep 0.5; done
  echo 'Backend ready — starting Vite'
  npm run dev
  exec bash
" 2>/dev/null &

# Keep backend in foreground so Ctrl+C stops it
wait \$BACKEND_PID
INNER

konsole --title "rldeck — Backend (GPU Mode)" -e bash -c "bash $KSESSION; exec bash"
