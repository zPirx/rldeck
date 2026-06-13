#!/bin/bash
# setup_gpu.sh - Synchronized GPU environment setup for rldeck
set -e

ENV_NAME="rldeck_gpu"
REQ_FILE="requirements-gpu.txt"

# 1. Validation
if [ ! -f "$REQ_FILE" ]; then
    echo "❌ Error: $REQ_FILE not found in the current directory."
    exit 1
fi

# 2. UV Detection
INSTALLER="pip"
if command -v uv &> /dev/null; then
    echo "🚀 UV detected! Using UV for 10x faster installation."
    INSTALLER="uv pip"
else
    echo "ℹ️  UV not found. Falling back to standard pip."
fi

# 3. Initialize Conda for this script
eval "$(conda shell.bash hook)"

# 4. Cleanup existing env if needed
if conda info --envs | grep -q "$ENV_NAME"; then
    echo "🗑️  Existing environment '$ENV_NAME' found."

    if [ "$CONDA_DEFAULT_ENV" == "$ENV_NAME" ]; then
        echo "⚠️  Deactivating '$ENV_NAME' before removal..."
        conda deactivate || true
    fi

    echo "Removing old environment..."
    conda remove -n $ENV_NAME --all -y
fi

# 5. Create Environment
echo "📦 Creating conda environment: $ENV_NAME with Python 3.11..."
conda create -n $ENV_NAME python=3.11 -y
conda activate $ENV_NAME

# 6. Install Dependencies (Atomic Solve)
echo "📥 Installing full stack from $REQ_FILE..."
# We install everything in one command so UV/Pip can solve all version conflicts at once
$INSTALLER install -r $REQ_FILE

# 7. Create Conda Activation Hooks (The "dlopen" Fix)
echo "🔗 Creating NVIDIA library path hooks..."
mkdir -p $CONDA_PREFIX/etc/conda/activate.d
mkdir -p $CONDA_PREFIX/etc/conda/deactivate.d

# This script finds the hidden Nvidia .so files inside your python site-packages
cat << 'EOF' > $CONDA_PREFIX/etc/conda/activate.d/link_cuda.sh
export OLD_LD_LIBRARY_PATH=$LD_LIBRARY_PATH
NVIDIA_LIBS=$(python -c "import os, site; d=os.path.join(site.getsitepackages()[0], 'nvidia'); print(':'.join([os.path.join(d, x, 'lib') for x in os.listdir(d) if os.path.isdir(os.path.join(d, x, 'lib'))]) if os.path.exists(d) else '')")
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:$NVIDIA_LIBS
EOF

cat << 'EOF' > $CONDA_PREFIX/etc/conda/deactivate.d/unlink_cuda.sh
export LD_LIBRARY_PATH=$OLD_LD_LIBRARY_PATH
unset OLD_LD_LIBRARY_PATH
EOF

# 8. Build the Engine
echo "🦀 Compiling Rust Engine for the new environment..."
cd rldeck_engine
maturin develop --release
cd ..

echo "--------------------------------------------------------"
echo "✨ Setup Complete!"
echo "To apply changes, run: conda deactivate && conda activate $ENV_NAME"
echo ""
# Instant verification check
conda run -n $ENV_NAME python -c "import tensorflow as tf; import tensorflow_probability as tfp; print('\n✅ GPU:', tf.config.list_physical_devices('GPU')); print('✅ TFP Version:', tfp.__version__)"
echo "--------------------------------------------------------"
