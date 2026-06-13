# src/utils/general_utils.py

import random
import numpy as np
import os
import sys
import logging
import json
from typing import Any, Tuple, Dict
import datetime
import collections

try:
    import tensorflow as tf
    TENSORFLOW_AVAILABLE = True
except ImportError:
    tf = None
    TENSORFLOW_AVAILABLE = False

def setup_logging():
    """Configures the root logger to send output to stderr."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - [%(module)s.%(funcName)s:%(lineno)d] - %(message)s',
        stream=sys.stderr  # Direct all logs to stderr, keeping stdout clean for IPC.
    )

def send_ipc_message(message: Dict[str, Any]):
    """
    Serializes a dictionary to JSON, wraps it in delimiters, and prints to stdout.
    This is the dedicated channel for communicating with the TUI.
    """
    try:
        json_str = json.dumps(message, default=robust_json_encoder)
        print(f"IPC_MESSAGE_START::{json_str}::IPC_MESSAGE_END", flush=True, file=sys.stdout)
    except TypeError as e:
        # This might happen if a non-serializable object is in the message.
        # We log it to stderr so it can be debugged.
        logging.error(f"IPC serialization failed: {e}", exc_info=True)


def ensure_reproducibility(seed: int):
    """Sets the random seed for all relevant libraries to ensure reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    if TENSORFLOW_AVAILABLE and tf is not None:
        tf.random.set_seed(seed)
        os.environ['TF_DETERMINISTIC_OPS'] = '1'

def check_and_correct_shape(
    array: np.ndarray,
    expected_shape: Tuple[int, ...],
    context: str = ""
) -> np.ndarray:
    if not isinstance(array, np.ndarray):
        raise TypeError(f"Input for shape check must be a numpy array. Got {type(array)} in context: {context}.")
    if array.shape == expected_shape:
        return array
    squeezed_array = np.squeeze(array)
    if squeezed_array.shape == expected_shape:
        return squeezed_array
    if np.prod(array.shape) == np.prod(expected_shape):
        try:
            return array.reshape(expected_shape)
        except ValueError:
            pass
    raise ValueError(f"Unrecoverable shape mismatch in {context}. Got {array.shape}, expected {expected_shape}.")

def robust_json_encoder(obj: Any) -> Any:
    """A robust JSON encoder that handles common non-serializable types."""
    if isinstance(obj, np.integer): return int(obj)
    if isinstance(obj, np.floating): return float(obj)
    if isinstance(obj, np.ndarray): return obj.tolist()
    if isinstance(obj, (datetime.datetime, datetime.date)): return obj.isoformat()
    if isinstance(obj, collections.deque): return list(obj)
    if isinstance(obj, collections.Counter): return dict(obj)
    if hasattr(obj, 'model_dump') and callable(obj.model_dump): return obj.model_dump(mode='json')
    try:
        return str(obj)
    except Exception:
        raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")
