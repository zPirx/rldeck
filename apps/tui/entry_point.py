import os
import sys
from pathlib import Path
import logging

# --- 1. CRITICAL: Set Env Vars BEFORE any imports touch TensorFlow ---
# This ensures TF picks up the log level immediately upon first import.
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'       # 3 = FATAL only (Silence INFO/WARNING)
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'      # Silence oneDNN custom ops msg
os.environ["GRPC_VERBOSITY"] = "NONE"          # Silence gRPC

# --- Path Setup ---
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from absl import logging as absl_logging
    absl_logging.set_verbosity(absl_logging.ERROR)
except ImportError:
    pass

from apps.tui.main import main

if __name__ == "__main__":
    main()
