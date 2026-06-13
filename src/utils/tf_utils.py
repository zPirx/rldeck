# src/utils/tf_utils.py

import tensorflow as tf
import os
import sys
import logging
from typing import Optional, Literal

# Get a logger for this module
logger = logging.getLogger(__name__)

def initialize_tensorflow(preferred_device: Literal["auto", "cpu", "gpu"] = "auto", use_mixed_precision: bool = False):
    """
    Configures TensorFlow to use a specific device, enables memory growth for
    GPUs, sets a mixed-precision policy, and globally suppresses noisy logs.
    This replaces the deprecated set_tf_device_config function (Step 1.1).
    """
    # 1. Global Log Suppression (moved from entry scripts)
    try:
        # Suppress TensorFlow C++ log messages by setting log levels
        os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # E: Error, F: Fatal
        os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0' # Disable onednn for better determinism/debugging
        os.environ["GRPC_VERBOSITY"] = "NONE"     # Suppress gRPC warnings/info

        # Suppress Python/absl logging
        tf.get_logger().setLevel('ERROR')
        if hasattr(tf.autograph, 'set_verbosity'):
            tf.autograph.set_verbosity(0)

        # 2. Device and Memory Configuration
        if preferred_device.lower() == "cpu":
            tf.config.set_visible_devices([], 'GPU')
            os.environ['CUDA_VISIBLE_DEVICES'] = "-1"
            logger.info("Configured TensorFlow to use CPU only.")

        elif preferred_device.lower() in ["gpu", "auto"]:
            physical_gpus = tf.config.list_physical_devices('GPU')
            if not physical_gpus:
                if preferred_device.lower() == "gpu":
                    logger.warning("GPU preferred, but TensorFlow found no physical GPUs. CPU will be used.")
            else:
                for gpu in physical_gpus:
                    # Essential for a responsive TUI/long-running process to prevent pre-allocating all memory
                    tf.config.experimental.set_memory_growth(gpu, True)
                logger.info(f"Enabled memory growth for found GPUs: {[gpu.name for gpu in physical_gpus]}")

                # 3. Mixed Precision Policy
                if use_mixed_precision:
                    policy = tf.keras.mixed_precision.Policy('mixed_float16')
                    tf.keras.mixed_precision.set_global_policy(policy)
                    logger.info("Enabled mixed precision (mixed_float16) for GPU training.")

    except (RuntimeError, ValueError) as e:
        # This can happen if TensorFlow devices are configured before this function is called.
        logger.warning(f"Could not set TensorFlow configuration (may already be initialized): {e}")
