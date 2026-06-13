# src/training/marl_replay_buffer.py
#
# Fix applied:
# - Changed sampling from WITH replacement (np.random.randint) to WITHOUT
#   replacement (np.random.choice(..., replace=False)).
#   Sampling with replacement allows the same experience to appear multiple
#   times in a mini-batch, increasing gradient variance during training.

import numpy as np
import random
from typing import Any, Dict, Optional, List, Tuple


class MARLReplayBuffer:
    """
    A NumPy-backed replay buffer optimized for Multi-Agent RL (MARL).
    Stores experiences as a dictionary of arrays, dynamically sized based on
    the first experience added. Sampling is done without replacement.
    """

    def __init__(self, buffer_size: int):
        self.capacity = buffer_size
        self.ptr = 0
        self.size = 0
        self._data_arrays: Dict[str, np.ndarray] = {}
        self._initialized = False

    def _initialize_arrays(self, exp: Dict[str, Any]):
        """Initializes NumPy arrays based on the structure of the first experience."""
        if self._initialized:
            return

        for key, value in exp.items():
            if isinstance(value, np.ndarray):
                dtype = value.dtype
                shape = value.shape
            elif isinstance(value, (int, float, bool, np.number, np.bool_)):
                dtype = np.float32 if isinstance(value, (float, np.floating)) else np.int32
                shape = tuple()
            else:
                continue

            full_shape = (self.capacity,) + shape
            self._data_arrays[key] = np.zeros(full_shape, dtype=dtype)

        self._initialized = True

    def add(self, exp: Dict[str, Any]):
        """Adds a MARL experience dictionary into the buffer's arrays."""
        if not self._initialized:
            self._initialize_arrays(exp)

        data_idx = self.ptr
        for key, value in exp.items():
            if key in self._data_arrays:
                self._data_arrays[key][data_idx] = value

        self.ptr = (self.ptr + 1) % self.capacity
        self.size = min(self.size + 1, self.capacity)

    def sample(self, batch_size: int) -> Optional[Dict[str, np.ndarray]]:
        """
        Sample a batch WITHOUT replacement.

        Sampling without replacement ensures each experience appears at most
        once per mini-batch, reducing gradient variance during multi-agent
        training. Falls back to with-replacement only if batch_size > size
        (shouldn't happen in practice given min_buffer_for_training guards).
        """
        if self.size == 0:
            return None

        actual_batch_size = min(batch_size, self.size)

        # Sample without replacement when possible (the normal case).
        # replace=True fallback is a safety net only — training code should
        # ensure the buffer is warm before sampling.
        replace = actual_batch_size > self.size
        indices = np.random.choice(self.size, size=actual_batch_size, replace=replace)

        batch_data: Dict[str, np.ndarray] = {}
        for key, array in self._data_arrays.items():
            batch_data[key] = array[indices]

        return batch_data

    def get_state(self) -> Dict[str, Any]:
        """Returns the state needed for checkpointing."""
        state = {
            "type": "marl_numpy_dict",
            "capacity": self.capacity,
            "ptr": self.ptr,
            "size": self.size,
            "data_keys": list(self._data_arrays.keys()),
        }
        for key, array in self._data_arrays.items():
            state[key] = array[: self.size]
        return state

    def load_state(self, state_dict: Dict[str, Any]):
        """Loads the state from a checkpoint dictionary."""
        self.capacity = state_dict.get("capacity", self.capacity)
        self.ptr = state_dict.get("ptr", 0)
        self.size = state_dict.get("size", 0)
        self._data_arrays.clear()

        data_keys = state_dict.get("data_keys", [])
        for key in data_keys:
            if key in state_dict:
                loaded_array_partial = state_dict[key]
                full_shape = (self.capacity,) + loaded_array_partial.shape[1:]
                dtype = loaded_array_partial.dtype

                full_array = np.zeros(full_shape, dtype=dtype)
                full_array[: self.size] = loaded_array_partial

                self._data_arrays[key] = full_array

        self._initialized = True

    def __len__(self) -> int:
        return self.size
