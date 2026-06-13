# src/training/parallelism/rust_parallelism_manager.py
#
# Phase 2 rewrite: uses RustVecEnv (Rayon-parallel, single FFI crossing per
# batch) when available, falls back to the ThreadPoolExecutor path for
# environments that don't have a Rust backend.
#
# Key change:
#   OLD: ThreadPoolExecutor calls step() on N Rust envs → N FFI crossings/step
#   NEW: RustVecEnv.step(actions) → 1 FFI crossing/step, rayon fans out inside

from __future__ import annotations

import logging
from typing import Dict, List, Tuple, Any

import numpy as np

logger = logging.getLogger(__name__)

# Try to import the new Rayon-backed VecEnv
try:
    from rldeck_engine import RustVecEnv          # type: ignore[import]
    _RUST_VEC_ENV_AVAILABLE = True
except ImportError:
    _RUST_VEC_ENV_AVAILABLE = False
    RustVecEnv = None  # type: ignore[assignment,misc]


class RustVectorizedEnvManager:
    """
    Vectorized env manager.

    Uses RustVecEnv (Rayon) when rldeck_engine is compiled with parallelism
    support; otherwise falls back to the ThreadPoolExecutor path that was
    here before Phase 2.

    The public API is unchanged so all callers (VectorizedEpisodeRunner,
    off_policy_trainer, etc.) work without modification.
    """

    def __init__(
        self,
        n_envs:         int,
        env_config:     Dict,
        ruleset_config: Dict,
        feature_config: List[Dict],
        obs_shape:      Tuple[int, ...],
        seed_offset:    int = 42,
    ):
        self.n_envs       = n_envs
        self.obs_shape    = obs_shape
        self.num_agents   = env_config.get("num_agents", 1)
        self._seed_offset = seed_offset

        is_flat_1d = isinstance(obs_shape, tuple) and len(obs_shape) == 1
        if _RUST_VEC_ENV_AVAILABLE and self.num_agents == 1 and is_flat_1d:
            self._use_rust = True
            logger.info(
                "RustVectorizedEnvManager: using RustVecEnv (Rayon) "
                "with %d envs — single FFI crossing per step.", n_envs
            )
            self._vec = RustVecEnv(
                n_envs         = n_envs,
                env_config     = env_config,
                ruleset_config = ruleset_config,
                feature_config = feature_config,
                seed_offset    = seed_offset,
            )
            # Pre-allocate output arrays
            self.obs_batch  = np.zeros((n_envs, *obs_shape), dtype=np.float32)
            self.rew_batch  = np.zeros(n_envs,               dtype=np.float32)
            self.done_batch = np.zeros(n_envs,               dtype=np.bool_)
            self.info_batch: List[Dict] = [{} for _ in range(n_envs)]

            # Per-episode accumulators — track scores/steps since last done
            self._ep_scores = np.zeros(n_envs, dtype=np.float32)
            self._ep_steps  = np.zeros(n_envs, dtype=np.int32)
            self._ep_counts = np.zeros(n_envs, dtype=np.int64)
            self._current_actions = [[] for _ in range(n_envs)]

            # Track the curriculum length each episode actually started with
            start_len = ruleset_config.get("curriculum_start_length", 3)
            self._ep_start_lengths = np.full(n_envs, start_len, dtype=np.int32)

            # Warm up: reset all envs and capture initial obs
            obs = self._vec.reset_all()
            self.obs_batch[:] = obs

        else:
            self._use_rust = False
            if not _RUST_VEC_ENV_AVAILABLE:
                logger.warning(
                    "RustVecEnv not available — falling back to multiprocessing VecEnv."
                )
            else:
                logger.info(
                    "RustVectorizedEnvManager fallback triggered (Multi-agent or CNN) — "
                    "using Python Multiprocessing VectorizedEnvManager."
                )
            from src.training.vec_env.vec_env_manager import VectorizedEnvManager
            self._fallback_vec = VectorizedEnvManager(
                n_envs, env_config, ruleset_config, feature_config, obs_shape, seed_offset
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_obs(self) -> np.ndarray:
        if self._use_rust: return self.obs_batch
        return self._fallback_vec.get_obs()

    def step(self, actions: np.ndarray, curr_length: int = 3) -> List[Dict]:
        if self._use_rust:
            return self._step_rust(actions, curr_length)
        return self._fallback_vec.step(actions, curr_length)

    def get_rewards(self) -> np.ndarray:
        if self._use_rust: return self.rew_batch.copy()
        return self._fallback_vec.get_rewards()

    def get_dones(self) -> np.ndarray:
        if self._use_rust: return self.done_batch.copy()
        return self._fallback_vec.get_dones()

    def reset_all(self) -> None:
        if self._use_rust:
            obs = self._vec.reset_all()
            self.obs_batch[:] = obs
            self.rew_batch[:]  = 0.0
            self.done_batch[:] = False
            self.info_batch    = [{} for _ in range(self.n_envs)]
        else:
            self._fallback_vec.reset_all()

    def close(self) -> None:
        if not self._use_rust:
            self._fallback_vec.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Rust (Rayon) path
    # ------------------------------------------------------------------

    def _step_rust(self, actions: np.ndarray, curr_length: int) -> List[Dict]:
        self._vec.set_curriculum_length(curr_length)

        acts = np.asarray(actions, dtype=np.int32)
        obs, rewards, dones, scores, reason_codes = self._vec.step(acts)

        self.obs_batch[:]  = obs
        self.rew_batch[:]  = rewards
        self.done_batch[:] = dones.astype(bool)

        _rmap = {0: "running", 1: "wall_collision", 2: "self_collision", 3: "timeout"}
        for i in range(self.n_envs):
            done = bool(dones[i])
            rew  = float(rewards[i])

            # Track actions for deterministic replay
            self._current_actions[i].append(int(acts[i]))

            # Accumulate episode score and steps
            self._ep_scores[i] += rew
            self._ep_steps[i]  += 1

            if done:
                # Force native Python int to prevent PyO3 extraction corruption
                seed = int(self._seed_offset) + (i * 10000) + int(self._ep_counts[i])
                self.info_batch[i] = {
                    "done":       True,
                    "score":      int(scores[i]),
                    "ep_return":  float(self._ep_scores[i]),
                    "steps":      int(self._ep_steps[i]),
                    "term_reason": _rmap.get(int(reason_codes[i]), "unknown"),
                    "curriculum_start_length_worker": int(self._ep_start_lengths[i]),
                    "seed":       seed,
                    "actions":    list(self._current_actions[i]),
                }
                # Reset per-episode accumulators
                self._ep_scores[i] = 0.0
                self._ep_steps[i]  = 0
                self._ep_counts[i] += 1
                self._current_actions[i].clear()
                # The NEXT episode will start with the CURRENT curr_length
                self._ep_start_lengths[i] = curr_length
            else:
                self.info_batch[i] = {
                    "done":       False,
                    "score":      int(scores[i]),
                    "term_reason": "unknown",
                    "curriculum_start_length_worker": int(self._ep_start_lengths[i]),
                }

        return self.info_batch

    # ------------------------------------------------------------------
    # ThreadPoolExecutor fallback (unchanged from pre-Phase-2)
    # ------------------------------------------------------------------

    def _init_threadpool_fallback(
        self, n_envs, env_config, ruleset_config,
        feature_config, obs_shape, seed_offset,
    ) -> None:
        from concurrent.futures import ThreadPoolExecutor
        from src.engine.environments.rust_bridge import RustSnakeEnvWrapper  # type: ignore

        self._episode_counts = [0] * n_envs
        self._current_actions: List[List] = [[] for _ in range(n_envs)]
        self._current_states:  List[List] = [[] for _ in range(n_envs)]

        start_len = ruleset_config.get("curriculum_start_length", 3)
        self._ep_start_lengths = np.full(n_envs, start_len, dtype=np.int32)
        self._executor = ThreadPoolExecutor(max_workers=n_envs)

        self.obs_batch  = np.zeros((n_envs, *obs_shape), dtype=np.float32)
        self.rew_batch  = np.zeros(n_envs,               dtype=np.float32)
        self.done_batch = np.zeros(n_envs,               dtype=np.bool_)
        self.info_batch = [{} for _ in range(n_envs)]

        self._envs = [
            RustSnakeEnvWrapper(env_config, ruleset_config, feature_config)
            for _ in range(n_envs)
        ]
        self._env_config     = env_config
        self._seed_offset    = seed_offset

        for i in range(n_envs):
            obs, _ = self._envs[i].reset(seed=seed_offset + i * 10_000)
            self.obs_batch[i] = obs[0]
            self._current_states[i] = []

    def _step_threadpool(
        self, actions: np.ndarray, curr_length: int
    ) -> List[Dict]:
        def _step_one(i: int) -> None:
            action = int(actions[i])
            self._current_actions[i].append(action)
            self._envs[i].ruleset.set_curriculum_start_length(curr_length)

            obs_list, rew_list, term, trunc, info = self._envs[i].step([action])
            done = term.get("__all__", False) or trunc.get("__all__", False)

            self.rew_batch[i]  = float(rew_list[0])
            self.done_batch[i] = bool(done)

            step_data: Dict[str, Any] = {
                "done":      done,
                "score":     info.get(0, {}).get("score", 0),
                "term_reason": info.get("__all__", {}).get(
                    "termination_reason", "unknown"
                ),
                "curriculum_start_length_worker": int(self._ep_start_lengths[i]),
            }

            if done:
                self._episode_counts[i] += 1
                seed = int(self._seed_offset) + (i * 10_000) + int(self._episode_counts[i])
                step_data["seed"]    = seed
                step_data["actions"] = list(self._current_actions[i])

                new_obs, _ = self._envs[i].reset(seed=seed)
                self.obs_batch[i] = new_obs[0]
                self._current_actions[i].clear()
                self._ep_start_lengths[i] = curr_length
            else:
                self.obs_batch[i] = obs_list[0]

            self.info_batch[i] = step_data

        list(self._executor.map(_step_one, range(self.n_envs)))
        return self.info_batch

    def _reset_threadpool(self) -> None:
        for i in range(self.n_envs):
            self._episode_counts[i] = 0
            self._current_actions[i].clear()
            obs, _ = self._envs[i].reset(
                seed=self._seed_offset + i * 10_000
            )
            self.obs_batch[i]  = obs[0]
            self.rew_batch[i]  = 0.0
            self.done_batch[i] = False
