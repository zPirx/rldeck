#!/bin/bash
# =============================================================================
# start_dev_center.sh
#
# Usage:
#   source start_dev_center.sh          # conda stays active after Dev Center exits
#   bash start_dev_center.sh            # works but conda activation dies on exit
#   source start_dev_center.sh --skip-gpu
# =============================================================================

PROJECT="/mount/point2/linux/code/rldeck"
ENV_NAME="rldeck_gpu"
SKIP_GPU=false

for arg in "$@"; do
    [[ "$arg" == "--skip-gpu" ]] && SKIP_GPU=true
done

green()  { echo -e "\033[32m[OK]\033[0m  $*"; }
yellow() { echo -e "\033[33m[--]\033[0m  $*"; }
red()    { echo -e "\033[31m[!!]\033[0m  $*"; }

# ── 1. Conda ──────────────────────────────────────────────────────────────────
if [[ "$CONDA_DEFAULT_ENV" == "$ENV_NAME" ]]; then
    green "conda env '$ENV_NAME' already active"
else
    yellow "activating conda env '$ENV_NAME'..."
    eval "$(conda shell.bash hook)"
    conda activate "$ENV_NAME"
    if [[ "$CONDA_DEFAULT_ENV" != "$ENV_NAME" ]]; then
        red "failed to activate conda env '$ENV_NAME' — aborting"
        # return works when sourced, exit works when run as subprocess
        return 1 2>/dev/null || exit 1
    fi
    green "conda env '$ENV_NAME' activated"
fi

# ── 2. GPU power & fan limits ─────────────────────────────────────────────────
# --query-gpu=enforced.power.limit returns the actual enforced cap in Watts
# (e.g. "350.00"), NOT the current draw — so this is reliable after reboot.
if $SKIP_GPU; then
    yellow "GPU settings skipped (--skip-gpu)"
else
    CURRENT_LIMIT=$(nvidia-smi \
        --query-gpu=enforced.power.limit \
        --format=csv,noheader,nounits 2>/dev/null \
        | head -1 \
        | awk '{print int($1)}')

    if [[ "$CURRENT_LIMIT" == "350" ]]; then
        green "GPU enforced power limit already at 350W — skipping"
    else
        yellow "GPU enforced limit is ${CURRENT_LIMIT}W — applying settings..."
        sudo nvidia-smi -pl 350
        sudo /usr/bin/nvidia-settings \
            -a "*:1[gpu:0]/GPUFanControlState=1" \
            -a "*:1[fan-0]/GPUTargetFanSpeed=33" \
            -a "*:1[fan-1]/GPUTargetFanSpeed=33"
        green "GPU settings applied"
    fi
fi

# ── 3. Docker ─────────────────────────────────────────────────────────────────
if docker info >/dev/null 2>&1; then
    green "Docker daemon already running"
else
    yellow "starting Docker daemon..."
    sudo systemctl start docker
    for i in $(seq 1 10); do
        sleep 1
        if docker info >/dev/null 2>&1; then
            green "Docker daemon started"
            break
        fi
        if [[ $i -eq 10 ]]; then
            red "Docker daemon did not start after 10s — continuing anyway"
        fi
    done
fi

# ── 4. Launch Dev Center ──────────────────────────────────────────────────────
green "launching Dev Center..."
cd "$PROJECT"
export TF_CPP_MIN_LOG_LEVEL=2
python -m dev_center.main
