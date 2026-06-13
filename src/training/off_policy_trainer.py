# src/training/off_policy_trainer.py
#
# Off-policy trainer — now uses the Rust-backed PER buffer for the hot-path.
#
# Migration note
# --------------
# The old code imported PrioritizedReplayBuffer from
#   src/training/replay_buffer.py (pure Python + numpy SumTree).
#
# We now use RustPERBuffer from rldeck_engine for single-agent, flat-obs
# environments.  The Python buffer is kept as a fallback for MARL / dict-obs
# experiments that use MARLReplayBuffer, which has no Rust equivalent yet.
#
# Drop-in compatibility is maintained: callers that don't care about the
# implementation can keep calling `self.replay_buffer` as before.

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from src.engine.environments.rust_bridge import (
    RUST_ENGINE_AVAILABLE,
    RustNStepBuffer,
    RustPERBuffer,
)

if TYPE_CHECKING:
    pass  # avoid circular imports at runtime

logger = logging.getLogger(__name__)


class OffPolicyTrainer:
    """
    Base trainer for off-policy algorithms (DQN / Rainbow).

    Buffer selection
    ----------------
    1. If the env uses a flat observation AND rldeck_engine is compiled
       → RustPERBuffer  (fastest)
    2. Otherwise → Python PrioritizedReplayBuffer  (fallback)

    N-step
    ------
    Uses RustNStepBuffer when available; Python NStepExperienceTransformer
    otherwise.
    """

    def __init__(self, config: dict, obs_dim: int):
        self.config  = config
        self.obs_dim = obs_dim

        buffer_size       = int(config.get("buffer_size", 200_000))
        alpha             = float(config.get("per_alpha", 0.6))
        beta_start        = float(config.get("per_beta_start", 0.4))
        beta_decay_steps  = int(config.get("per_beta_steps", buffer_size))
        n_step            = int(config.get("n_step", 3))
        gamma             = float(config.get("gamma", 0.99))

        # ── Replay buffer ──────────────────────────────────────────────
        if RUST_ENGINE_AVAILABLE:
            logger.info(
                "Using RustPERBuffer (capacity=%d, obs_dim=%d, α=%.2f, β₀=%.2f)",
                buffer_size, obs_dim, alpha, beta_start,
            )
            self.replay_buffer = RustPERBuffer(
                capacity         = buffer_size,
                obs_dim          = obs_dim,
                alpha            = alpha,
                beta_start       = beta_start,
                beta_decay_steps = beta_decay_steps,
            )
        else:
            logger.warning(
                "rldeck_engine not available — falling back to Python PER buffer. "
                "Build with `maturin develop --release` for full performance."
            )
            from src.training.replay_buffer import PrioritizedReplayBuffer
            self.replay_buffer = PrioritizedReplayBuffer(
                capacity   = buffer_size,
                alpha      = alpha,
                beta_start = beta_start,
                beta_steps = beta_decay_steps,
            )

        # ── N-step buffer ──────────────────────────────────────────────
        if RUST_ENGINE_AVAILABLE and n_step > 1:
            logger.info("Using RustNStepBuffer (n=%d, γ=%.4f)", n_step, gamma)
            self.n_step_buffer = RustNStepBuffer(n=n_step, gamma=gamma)
        elif n_step > 1:
            from src.training.n_step import NStepExperienceTransformer
            self.n_step_buffer = NStepExperienceTransformer(n=n_step, gamma=gamma)
        else:
            self.n_step_buffer = None

        self._n_step = n_step

    # ──────────────────────────────────────────────────────────────────
    # Buffer interface — delegates to whichever backend is active
    # ──────────────────────────────────────────────────────────────────

    def store(
        self,
        state:      np.ndarray,
        action:     int,
        reward:     float,
        next_state: np.ndarray,
        done:       bool,
    ) -> None:
        """Process one (s, a, r, s', done) tuple through N-step → PER."""
        if self.n_step_buffer is not None:
            experiences = self.n_step_buffer.process(
                state.tolist(), action, reward, next_state.tolist(), done
            )
            for exp in experiences:
                self._add_to_buffer(*exp)
            if done:
                self.n_step_buffer.reset()
        else:
            self._add_to_buffer(state, action, reward, next_state, done)

    def _add_to_buffer(
        self,
        state:      "list | np.ndarray",
        action:     int,
        reward:     float,
        next_state: "list | np.ndarray",
        done:       "bool | float",
    ) -> None:
        """Low-level add — passes numpy arrays directly to the Rust buffer.

        Previously called list(state) to convert numpy → Python list so PyO3
        could read it.  The Rust add() now accepts PyReadonlyArray1 directly,
        so we pass the numpy array as-is.  Path: numpy → Rust slice, zero copies.
        """
        if RUST_ENGINE_AVAILABLE:
            s  = np.asarray(state,      dtype=np.float32)
            ns = np.asarray(next_state, dtype=np.float32)
            self.replay_buffer.add(s, int(action), float(reward), ns, float(done))
        else:
            self.replay_buffer.add(
                np.asarray(state,      dtype=np.float32),
                int(action),
                float(reward),
                np.asarray(next_state, dtype=np.float32),
                bool(done),
            )

    def sample(self, batch_size: int):
        """
        Sample a batch.  Returns:
          (states, actions, rewards, next_states, dones, tree_indices, weights)
        Both Rust and Python buffers return the same tuple shape.
        """
        return self.replay_buffer.sample(batch_size)

    def update_priorities(self, tree_indices, td_errors) -> None:
        """Feed back TD errors after the training step."""
        if RUST_ENGINE_AVAILABLE:
            self.replay_buffer.update_priorities(
                list(tree_indices),
                list(td_errors),
            )
            self.replay_buffer.update_beta()
        else:
            self.replay_buffer.update_priorities(tree_indices, td_errors)

    def __len__(self) -> int:
        return len(self.replay_buffer)

    # ──────────────────────────────────────────────────────────────────
    # Checkpoint helpers
    # ──────────────────────────────────────────────────────────────────

    def get_buffer_state(self) -> dict:
        if RUST_ENGINE_AVAILABLE:
            return self.replay_buffer.get_state()
        return self.replay_buffer.get_state()  # Python buffer also has get_state()

    def restore_buffer_state(self, state: dict) -> None:
        if RUST_ENGINE_AVAILABLE:
            self.replay_buffer = RustPERBuffer.from_state(state)
        else:
            from src.training.replay_buffer import PrioritizedReplayBuffer
            self.replay_buffer = PrioritizedReplayBuffer.from_state(state)
