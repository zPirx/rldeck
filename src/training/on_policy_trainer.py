# src/training/on_policy_trainer.py

import time
import numpy as np
import collections
import json
import threading
import sys
import logging
from typing import Any, Dict, List, Optional, cast, Union, Tuple

from src.core.base_agent import BaseAgent
from src.core.base_agent_types import BaseOnPolicyAgent
from src.training.base_trainer import BaseTrainer
from src.training.trainer_configs import TrainerConfig
from src.training.metrics_manager import TrainingMetricsManager
from src.training.episode_runner import EpisodeRunner
from src.training.checkpoint_manager import CheckpointManager
from src.training.vec_env.vec_episode_runner import VectorizedEpisodeRunner
from src.training.vec_env.rust_vec_env_manager import RustVectorizedEnvManager
from src.training.output_manager import TrainingOutputManager
from src.utils.general_utils import send_ipc_message
from src.training.frame_broadcaster import FrameBroadcaster

logger = logging.getLogger(__name__)


class RustPERBufferAdapter:
    """
    Wraps RustPERBuffer so it accepts Experience objects (like
    PrioritizedReplayBuffer does) instead of 5 separate arguments.
    Automatically flattens/reshapes multi-dimensional observations.
    """
    def __init__(self, rust_buf, original_shape=None):
        self._buf = rust_buf
        self.original_shape = original_shape

    def add(self, exp):
        if isinstance(exp, tuple):
            state, action, reward, next_state, done = exp
        else:
            state, action, reward, next_state, done = (
                exp.state, exp.action, exp.reward, exp.next_state, exp.done
            )
        # Pass numpy arrays directly — Rust add() takes PyReadonlyArray1,
        # not Python lists. np.asarray() is a no-op if already an ndarray.
        s  = np.asarray(state, dtype=np.float32).flatten()
        ns = np.asarray(next_state, dtype=np.float32).flatten()
        self._buf.add(s, int(action), float(reward), ns, float(done))

    def sample(self, batch_size: int):
        states, actions, rewards, next_states, dones, indices, weights = self._buf.sample(batch_size)
        if self.original_shape is not None and len(self.original_shape) > 1:
            states = states.reshape((batch_size, *self.original_shape))
            next_states = next_states.reshape((batch_size, *self.original_shape))
        return states, actions, rewards, next_states, dones, indices, weights

    def update_priorities(self, indices, td_errors):
        self._buf.update_priorities(
            list(indices),[float(abs(e)) for e in td_errors]
        )
        self._buf.update_beta()

    def __len__(self):
        return len(self._buf)

    @property
    def capacity(self):
        return getattr(self._buf, "capacity", 0)


class BaseOnPolicyTrainer(BaseTrainer):
    def __init__(
        self,
        run_config_dict: Dict[str, Any],
        environment: Any,
        agents: List[BaseAgent],
        feature_extractors: Any,
        checkpoint_manager: CheckpointManager,
        output_manager: TrainingOutputManager,
        metrics_broadcaster: Any,
        ipc_port: Optional[int] = None,
        frame_queue: Optional[Any] = None,
    ):
        super().__init__(config=run_config_dict)

        self.trainer_config     = TrainerConfig(**run_config_dict.get("training", {}))
        self.environment        = environment
        self.agents             = agents
        self.feature_extractors = feature_extractors
        self.is_marl            = environment.num_agents > 1
        self.num_agents         = environment.num_agents
        self.checkpoint_manager = checkpoint_manager
        self.output_manager     = output_manager
        self.metrics_broadcaster = metrics_broadcaster

        # Broadcast static run config once so frontend can populate Live Tuning
        try:
            config_msg = {"type": "config", **run_config_dict}
            agent_hp = run_config_dict.get("agent", {}).get("hyperparameters", {})
            if isinstance(agent_hp, dict):
                config_msg.update(agent_hp)
            training = run_config_dict.get("training", {})
            config_msg["num_episodes"]          = training.get("num_episodes")
            config_msg["train_frequency_steps"] = training.get("train_frequency_steps")
            config_msg["batch_size"]            = training.get("batch_size")
            rs = run_config_dict.get("game_setup", {}).get("ruleset_settings", {})
            config_msg.update({
                "reward_food":            rs.get("reward_food"),
                "reward_death":           rs.get("reward_death"),
                "reward_step":            rs.get("reward_step"),
                "reward_closer":          rs.get("reward_closer"),
                "reward_further":         rs.get("reward_further"),
                "max_steps_food_factor":  rs.get("max_steps_food_factor"),
            })
            self.metrics_broadcaster.send(config_msg)
        except Exception:
            pass

        self._frame_broadcaster = None  # Video capture removed

        self._setup_ipc_listener(ipc_port)

        self.current_episode_num  = 0
        self._train_update_count  = 0
        self.total_env_steps      = 0
        self.total_train_updates  = 0
        self.best_score_episode_summary: Optional[Dict[str, Any]] = None
        self.max_steps_episode_summary:  Optional[Dict[str, Any]] = None

        self._is_off_policy = (
            self.agents and not isinstance(self.agents[0], BaseOnPolicyAgent)
        )
        self.current_buffer_size = 0
        self.min_buffer_size = 0

        self._setup_buffer_and_agents()

    def _setup_buffer_and_agents(self) -> None:
        if self._is_off_policy:
            self.replay_buffer = self._build_replay_buffer()
        else:
            self.replay_buffer = None

        # Thread the raw multiprocessing queue + raw metrics path into
        # TrainingMetricsManager so _emit_log and _append_raw_metrics work.
        _raw_queue = getattr(self.metrics_broadcaster, "_queue", None)
        _raw_metrics_path = getattr(self.output_manager, "raw_metrics_path", None)
        self.metrics_manager = TrainingMetricsManager(
            self.trainer_config, self.is_marl, self.num_agents,
            metrics_queue=_raw_queue,
            raw_metrics_path=_raw_metrics_path,
        )

        self.episode_runner = EpisodeRunner(
            self.environment, self.agents, self.feature_extractors,
            self.replay_buffer, self.trainer_config,
            run_config_full=self.config,
        )

        # Vec-env runner — only instantiated when parallelism.enabled and single-agent
        self.parallelism_manager = None
        self.vec_episode_runner = None
        vec_cfg = self.trainer_config.parallelism
        if getattr(vec_cfg, "enabled", False) and self.num_agents == 1:
            try:
                env_cfg     = self.config.get("game_setup", {})
                rs_cfg      = env_cfg.get("ruleset_settings", {})
                feat_cfg    = self.config.get("agent", {}).get("perception",[])
                grid_size   = env_cfg.get("grid_size", "10x10")
                gw, gh      = (int(x) for x in str(grid_size).replace('"','').split("x"))
                n_envs      = getattr(vec_cfg, "num_envs", 8)
                seed_offset = int(
                    self.config.get("metadata", {}).get("random_seed", 42)
                )
                agent       = self.agents[0]
                obs_shape   = tuple(agent.state_shape) if hasattr(agent, "state_shape") else (38,)

                rust_env_cfg = {
                    "grid_w":      gw,
                    "grid_h":      gh,
                    "num_agents":  1,
                }

                # Probe the true obs_dim from RustVecEnv before committing.
                try:
                    is_flat_1d = isinstance(obs_shape, tuple) and len(obs_shape) == 1
                    if not is_flat_1d:
                        raise ValueError("Observation is a multi-dimensional image/tensor. RustVecEnv requires flat 1D vectors.")

                    from rldeck_engine import RustVecEnv as _RustVecEnvProbe  # type: ignore
                    _probe = _RustVecEnvProbe(
                        n_envs         = 1,
                        env_config     = rust_env_cfg,
                        ruleset_config = rs_cfg,
                        feature_config = feat_cfg,
                        seed_offset    = 0,
                    )
                    rust_obs_dim = _probe.obs_dim()
                    del _probe

                    if rust_obs_dim == 0:
                        raise ValueError("RustVecEnv returned obs_dim=0. Feature extractor is likely unsupported by Rust.")

                    obs_shape = (rust_obs_dim,)
                    if rust_obs_dim != (agent.state_shape[0] if hasattr(agent, "state_shape") else rust_obs_dim):
                        logger.warning(
                            "RustVecEnv obs_dim=%d differs from agent "
                            "state_shape=%s — using Rust obs_dim. "
                            "Check that YAML perception flags match the "
                            "Rust feature extractor defaults.",
                            rust_obs_dim,
                            getattr(agent, "state_shape", "unknown"),
                        )
                    else:
                        logger.info("RustVecEnv obs_dim=%d matches agent.", rust_obs_dim)
                except Exception as probe_err:
                    logger.warning(
                        "RustVecEnv obs_dim probe failed (%s) — "
                        "using agent state_shape %s.",
                        probe_err, obs_shape,
                    )

                is_flat_1d = isinstance(obs_shape, tuple) and len(obs_shape) == 1
                if is_flat_1d:
                    # Rebuild buffer with correct obs_dim
                    rust_obs_dim = obs_shape[0]
                    agent_obs_dim = int(np.prod(agent.state_shape)) if hasattr(agent, "state_shape") else rust_obs_dim

                    if rust_obs_dim != agent_obs_dim:
                        logger.warning(
                            "Rebuilding replay buffer with rust obs_dim=%d "
                            "(was %d from agent). Patching agent.state_shape.",
                            rust_obs_dim, agent_obs_dim,
                        )
                        from src.engine.environments.rust_bridge import RUST_ENGINE_AVAILABLE, RustPERBuffer
                        from src.core.replay_buffer import PrioritizedReplayBuffer
                        cfg        = getattr(agent, "_cfg", {})
                        buffer_size = self.trainer_config.replay_buffer.size
                        alpha       = float(cfg.get("per_alpha", 0.6))
                        beta_start  = float(cfg.get("per_beta_start", 0.4))
                        beta_decay  = int(cfg.get("per_beta_steps", 500_000))

                        if RUST_ENGINE_AVAILABLE:
                            rust_buf = RustPERBuffer(
                                capacity         = buffer_size,
                                obs_dim          = rust_obs_dim,
                                alpha            = alpha,
                                beta_start       = beta_start,
                                beta_decay_steps = beta_decay,
                            )
                            self.replay_buffer = RustPERBufferAdapter(rust_buf)
                        else:
                            self.replay_buffer = PrioritizedReplayBuffer(
                                buffer_size=buffer_size, state_shape=(rust_obs_dim,),
                                alpha=alpha, beta_start=beta_start, beta_decay_steps=beta_decay,
                            )

                        if hasattr(agent, "state_shape"):
                            agent.state_shape = (rust_obs_dim,)
                            agent._build_models()
                        logger.info(
                            "Buffer rebuilt: obs_dim=%d capacity=%d",
                            rust_obs_dim, buffer_size,
                        )
                else:
                    logger.info("Observation shape %s is multi-dimensional. Keeping Python PrioritizedReplayBuffer.", obs_shape)

                self.parallelism_manager = RustVectorizedEnvManager(
                    n_envs         = n_envs,
                    env_config     = rust_env_cfg,
                    ruleset_config = rs_cfg,
                    feature_config = feat_cfg,
                    obs_shape      = obs_shape,
                    seed_offset    = seed_offset,
                )

                self.vec_episode_runner = VectorizedEpisodeRunner(
                    parallelism_manager = self.parallelism_manager,
                    agents          = self.agents,
                    replay_buffer   = self.replay_buffer,
                    trainer_config  = self.trainer_config,
                    run_config_full = self.config,
                )
                logger.info(
                    "Vec-env enabled: RustVecEnv with %d envs "
                    "(steps_per_collect=%d)",
                    n_envs,
                    getattr(vec_cfg, "steps_per_collect", 256),
                )
            except Exception as e:
                logger.warning(
                    "Vec-env setup failed (%s) — falling back to single-env.", e
                )
                self.parallelism_manager    = None
                self.vec_episode_runner = None

        # DIAGNOSTIC CHECK
        if self.feature_extractors and hasattr(self.feature_extractors[0], "get_feature_shape"):
            py_shape = self.feature_extractors[0].get_feature_shape()
            if isinstance(py_shape, tuple) and len(py_shape) == 1:
                python_obs_dim = py_shape[0]
                rust_obs_dim = getattr(self.parallelism_manager, "obs_shape", [None])[0] if self.parallelism_manager else python_obs_dim
                if rust_obs_dim is not None and rust_obs_dim != python_obs_dim:
                    logger.error(
                        "CRITICAL: Rust obs_dim=%d != Python obs_dim=%d. "
                        "Features will be misaligned. Training will produce garbage. "
                        "Check that YAML perception flags match between Rust and Python extractors.",
                        rust_obs_dim, python_obs_dim,
                    )

    def _build_replay_buffer(self):
        from src.engine.environments.rust_bridge import RUST_ENGINE_AVAILABLE, RustPERBuffer
        from src.core.replay_buffer import PrioritizedReplayBuffer

        agent       = self.agents[0]
        state_shape = getattr(agent, "state_shape", (100,))
        obs_dim     = int(np.prod(state_shape))

        cfg         = getattr(agent, "_cfg", {})
        buffer_size = self.trainer_config.replay_buffer.size
        alpha       = float(cfg.get("per_alpha", 0.6))
        beta_start  = float(cfg.get("per_beta_start", 0.4))
        beta_decay  = int(cfg.get("per_beta_steps", 500_000))

        if RUST_ENGINE_AVAILABLE and obs_dim > 0:
            logger.info("RustPERBuffer (Flattener): capacity=%d obs_dim=%d shape=%s", buffer_size, obs_dim, state_shape)
            rust_buf = RustPERBuffer(
                capacity=buffer_size, obs_dim=obs_dim,
                alpha=alpha, beta_start=beta_start,
                beta_decay_steps=beta_decay,
            )
            return RustPERBufferAdapter(rust_buf, original_shape=state_shape)

        logger.info("PrioritizedReplayBuffer: capacity=%d, shape=%s", buffer_size, state_shape)
        return PrioritizedReplayBuffer(
            buffer_size=buffer_size, state_shape=state_shape,
            alpha=alpha, beta_start=beta_start, beta_decay_steps=beta_decay,
        )


    def _off_policy_learn_step(self) -> Optional[Dict[str, Any]]:
        agent = self.agents[0]
        cfg   = getattr(agent, "_cfg", {})
        batch_size      = self.trainer_config.batch_size
        min_buf         = self.trainer_config.min_buffer_for_training
        target_upd_freq = int(cfg.get("target_update_freq_steps", 300))

        if len(self.replay_buffer) < min_buf:
            return None

        sample = self.replay_buffer.sample(batch_size)
        if sample is None:
            return None

        if isinstance(sample, dict):
            batch      = sample
            is_per_dict = True
        else:
            import tensorflow as tf
            states, actions, rewards, next_states, dones, indices, weights = sample
            batch = {
                "states":      tf.cast(states,      tf.float32),
                "actions":     tf.cast(actions,     tf.int32),
                "rewards":     tf.cast(rewards,     tf.float32),
                "next_states": tf.cast(next_states, tf.float32),
                "dones":       tf.cast(dones,       tf.float32),
                "weights":     tf.cast(weights,     tf.float32),
            }
            is_per_dict = False

        loss_info = agent.learn(batch)

        td_errors = loss_info.get("td_errors")
        if td_errors is not None:
            idxs = batch.get("indices") if is_per_dict else indices
            if idxs is not None:
                td_arr = np.asarray(td_errors).flatten()
                if td_arr.size > 0:
                    self.replay_buffer.update_priorities(idxs, td_arr)
                    if hasattr(self.replay_buffer, 'update_beta'):
                        self.replay_buffer.update_beta()

        self._train_update_count += 1
        if self._train_update_count % target_upd_freq == 0:
            tau = float(cfg.get("target_network_update_tau", 1.0))
            agent.update_target_networks(tau)

        self.total_train_updates += 1
        return loss_info


    def _vec_train(self, resume_checkpoint_data=None):
        import time as _time

        start_time      = _time.time()
        self.start_time = start_time

        vec_cfg        = self.trainer_config.parallelism
        steps_per_coll = getattr(vec_cfg, "steps_per_collect", 256)
        train_freq     = self.trainer_config.train_frequency_steps
        num_episodes   = self.trainer_config.num_episodes
        min_buf        = self.trainer_config.min_buffer_for_training

        last_perf_time   = _time.monotonic()
        last_ep_time     = _time.monotonic()
        steps_since_perf = 0
        final_term_code  = "unknown"

        curriculum_length = 3
        if hasattr(self, "curriculum_manager") and self.curriculum_manager:
            curriculum_length = self.curriculum_manager.current_start_length

        logger.info(
            "Starting vec_train() with %d envs, steps_per_collect=%d",
            self.parallelism_manager.n_envs, steps_per_coll,
        )

        try:
            while not self.ipc_stop_event.is_set():
                num_episodes = self.trainer_config.num_episodes
                if self.REQUEST_STOP_GRACEFUL_IPC:
                    final_term_code = "stop_graceful_ipc"; break
                if num_episodes > 0 and self.current_episode_num >= num_episodes:
                    final_term_code = "completed_target_episodes"; break

                if hasattr(self, "curriculum_manager") and self.curriculum_manager:
                    curriculum_length = self.curriculum_manager.current_start_length

                # 1. Collect steps from all envs in parallel
                n_exp, completed = self.vec_episode_runner.collect_steps(
                    steps_per_coll, curr_length=curriculum_length
                )
                self.total_env_steps += n_exp
                steps_since_perf     += n_exp

                # 2. Train
                buf_size = len(self.replay_buffer) if self.replay_buffer else 0
                _cycle_loss_sum   = 0.0
                _cycle_loss_count = 0
                if buf_size >= min_buf:
                    steps_to_train = max(1, n_exp // max(1, train_freq))
                    for _ in range(steps_to_train):
                        loss_info = self._off_policy_learn_step()
                        if loss_info:
                            self.total_train_updates += 1
                            raw_loss = loss_info.get("loss", loss_info.get("total_loss", 0.0))
                            if raw_loss is not None:
                                try:
                                    _cycle_loss_sum   += float(raw_loss)
                                    _cycle_loss_count += 1
                                except (TypeError, ValueError):
                                    pass
                _cycle_avg_loss = (
                    _cycle_loss_sum / _cycle_loss_count
                    if _cycle_loss_count > 0 else None
                )

                # 3. Process completed episodes
                now = _time.monotonic()
                for ep_info in completed:
                    if num_episodes > 0 and self.current_episode_num >= num_episodes:
                        break

                    is_warmup = self._is_off_policy and self.replay_buffer and len(self.replay_buffer) < min_buf
                    if not is_warmup:
                        self.current_episode_num += 1

                    score  = float(ep_info.get("score", 0.0))
                    steps  = int(ep_info.get("steps", 0))
                    reason = ep_info.get("term_reason", ep_info.get("termination_reason", "unknown"))
                    epsilon = getattr(getattr(self.agents[0], "action_strategy", None), "epsilon", 0.0)
                    ep_duration = max(0.001, now - last_ep_time)
                    last_ep_time = now

                    _decay_fn = getattr(getattr(self.agents[0], "action_strategy", None), "_decay_epsilon", None)
                    if _decay_fn is not None:
                        _decay_fn()

                    episode_summary = {
                        "episode_num_trainer": self.current_episode_num,
                        "score":               score,
                        "steps":               steps,
                        "termination_reason":  reason,
                        "epsilon_at_ep_start": epsilon,
                        "avg_loss":            _cycle_avg_loss,
                    }

                    if "seed" in ep_info:
                        episode_summary["seed"] = ep_info["seed"]
                    if "actions" in ep_info:
                        episode_summary["actions"] = ep_info["actions"]
                    if "curriculum_start_length_worker" in ep_info:
                        episode_summary["curriculum_start_length_worker"] = ep_info["curriculum_start_length_worker"]
                    if "states" in ep_info:
                        episode_summary["states"] = ep_info["states"]

                    episode_summary["buffer_size"] = len(self.replay_buffer) if self.replay_buffer else 0
                    self.current_buffer_size = episode_summary["buffer_size"]
                    
                    self.metrics_manager.process_episode_summary(
                        episode_summary.copy(), duration=ep_duration
                    )

                    # Video for new high score.
                    #
                    # WHY SEED-BASED REPLAY IS BROKEN FOR THE VEC-ENV PATH:
                    # RustVecEnv auto-resets internally; the Python seed formula
                    # in _step_rust is never actually passed to the Rust engine,
                    # so the reconstructed episode uses a different RNG state and
                    # produces a different game regardless of the perception type.
                    #
                    # FIX: run a fresh greedy episode on self.environment (Python
                    # GridWorldEnv) right now using the current best-policy weights.
                    # This produces an honest video of the agent at its current
                    # skill level, which is more meaningful than a broken replay.
                    if self.metrics_manager.new_high_score_achieved_this_ep:
                        try:
                            
                            frames =[]
                            renderer = self.episode_runner.renderer
                            if "states" in episode_summary and episode_summary["states"]:
                                # Exact replay from Python/CNN workers
                                for rs in episode_summary["states"]:
                                    f = renderer.render_frame(mode="rgb_array", game_state_override=rs)
                                    if f is not None:
                                        frames.append(f)
                            else:
                                # EXACT REPLAY USING SAVED ACTIONS AND SEED
                                curr_len = int(episode_summary.get("curriculum_start_length_worker", 3))
                                exact_seed = episode_summary.get("seed", 42)
                                exact_actions = episode_summary.get("actions",[])

                                from src.engine.environments.rust_bridge import RUST_ENGINE_AVAILABLE, RustSnakeSingleEnv

                                if RUST_ENGINE_AVAILABLE:
                                    env_cfg = self.config.get("game_setup", {})
                                    rs_cfg = env_cfg.get("ruleset_settings", {})
                                    feat_cfg = self.config.get("agent", {}).get("perception",[])

                                    # Temporary Rust env to replay the exact state transitions
                                    rust_env = RustSnakeSingleEnv(env_cfg, rs_cfg, feat_cfg)
                                    rust_env.set_curriculum_start_length(curr_len)
                                    rust_env.reset_and_extract(exact_seed)

                                    rs = rust_env.get_render_state()
                                    f = renderer.render_frame(mode="rgb_array", game_state_override=rs)
                                    if f is not None: frames.append(f)

                                    for action in exact_actions:
                                        rust_env.step_and_extract(action)
                                        rs = rust_env.get_render_state()
                                        f = renderer.render_frame(mode="rgb_array", game_state_override=rs)
                                        if f is not None: frames.append(f)
                                else:
                                    # Python fallback exact replay
                                    env = self.environment
                                    if hasattr(env, "ruleset") and hasattr(env.ruleset, "set_curriculum_start_length"):
                                        env.ruleset.set_curriculum_start_length(curr_len)
                                    env.reset(seed=exact_seed)

                                    rs = env.ruleset.get_render_state() if hasattr(env.ruleset, "get_render_state") else env.get_render_state()
                                    f = renderer.render_frame(mode="rgb_array", game_state_override=rs)
                                    if f is not None: frames.append(f)

                                    for action in exact_actions:
                                        env.step([action])
                                        rs = env.ruleset.get_render_state() if hasattr(env.ruleset, "get_render_state") else env.get_render_state()
                                        f = renderer.render_frame(mode="rgb_array", game_state_override=rs)
                                        if f is not None: frames.append(f)

                            # FFmpeg will silently fail if given < 10 frames. Pad short videos.
                            while len(frames) > 0 and len(frames) < 10:
                                frames.append(frames[-1])

                            if frames:
                                episode_summary["frames"] = frames
                                if self.output_manager.save_final:
                                    self.best_score_episode_summary = episode_summary.copy()
                                self.output_manager.save_live_highscore_video(episode_summary)
                                logger.info(
                                    "High-score video saved (%d frames, score=%.0f, ep=%d)",
                                    len(frames), float(episode_summary.get("score", 0)),
                                    self.current_episode_num,
                                )
                            else:
                                logger.warning("High-score video: no frames captured.")
                        except Exception as e:
                            logger.warning(f"High-score video capture failed: {e}", exc_info=True)

                    if episode_summary.get("steps", 0) > self.metrics_manager.session_max_steps:
                        if self.output_manager.save_final:
                            self.max_steps_episode_summary = episode_summary.copy()

                    ep_summary_for_ui = {k: v for k, v in episode_summary.items() if k != "frames"}
                    full_metrics_payload = self.metrics_manager.build_metric_payload(
                        ep_summary_for_ui, num_episodes
                    )
                    self.metrics_broadcaster.send({**ep_summary_for_ui, **full_metrics_payload})
                    self._log_to_console(full_metrics_payload)

                    if (self.trainer_config.summary_log_interval_episodes > 0 and
                        self.current_episode_num > 0 and
                        self.current_episode_num % self.trainer_config.summary_log_interval_episodes == 0):
                        summary_line = self.metrics_manager.get_interval_summary(self.trainer_config.summary_log_interval_episodes)
                        if getattr(self.metrics_broadcaster, "_queue", None) is None:
                            logger.info(summary_line)

                    if hasattr(self, "curriculum_manager") and self.curriculum_manager:
                        self.curriculum_manager.record_episode(score)

                    if (self.checkpoint_manager.config.save_interim_checkpoints
                            and self.current_episode_num > 0
                            and self.current_episode_num % self.checkpoint_manager.config.checkpoint_interval_episodes == 0):
                        self._save_trainer_checkpoint(self.current_episode_num, is_final=False)

                    if (self.output_manager.save_interim
                            and self.trainer_config.summary_log_interval_episodes > 0
                            and self.current_episode_num > 0
                            and self.current_episode_num % self.trainer_config.summary_log_interval_episodes == 0):
                        try:
                            trainer_data = {
                                "current_episode_num":    self.current_episode_num,
                                "timestamp_start_abs":    start_time,
                                "total_env_steps":        self.total_env_steps,
                                "total_train_updates":    self.total_train_updates,
                                "timestamp_end_abs":      _time.time(),
                                "final_termination_code": "interim_auto_save",
                            }
                            components = {
                                "agents": self.agents,
                                "env":    self.environment,
                                "fe":     self.feature_extractors,
                            }
                            self.output_manager.generate_and_save_summary(
                                is_interim=True,
                                metrics_manager=self.metrics_manager,
                                trainer_data=trainer_data,
                                components=components,
                            )
                        except Exception:
                            pass

                now2 = _time.monotonic()
                if now2 - last_perf_time >= 5.0 and (now2 - last_perf_time) > 0:
                    sps = steps_since_perf / (now2 - last_perf_time)
                    buf_size_now = len(self.replay_buffer) if self.replay_buffer else 0
                    try:
                        perf_payload = {
                            "type":          "perf_metric",
                            "steps_per_sec": round(sps, 2),
                            "buffer_size":   buf_size_now,
                            "min_buffer":    min_buf,
                        }
                        if hasattr(self.metrics_broadcaster, "send"):
                            self.metrics_broadcaster.send(perf_payload)
                    except Exception:
                        pass
                    last_perf_time   = now2
                    steps_since_perf = 0

        except KeyboardInterrupt:
            final_term_code = "keyboard_interrupt"
        except Exception as _exc:
            import traceback as _tb
            final_term_code = "runtime_error"
            _tb_str = _tb.format_exc()
            logger.critical("Unhandled exception in vec_train().\n%s", _tb_str)
            try:
                from src.training.events import TrainingEvent
                for line in _tb_str.splitlines():
                    if line.strip():
                        ev = TrainingEvent.log("error", "CRASH: " + line.strip())
                        if hasattr(self.metrics_broadcaster, "_queue"):
                            self.metrics_broadcaster._queue.put_nowait(ev.to_wire())
            except Exception:
                pass
        finally:
            self._cleanup_ipc()
            end_time = _time.time()
            duration = end_time - start_time
            trainer_data = {
                "current_episode_num":    self.current_episode_num,
                "timestamp_start_abs":    start_time,
                "total_env_steps":        self.total_env_steps,
                "total_train_updates":    self.total_train_updates,
                "timestamp_end_abs":      end_time,
                "final_termination_code": final_term_code,
            }
            components = {
                "agents": self.agents,
                "env":    self.environment,
                "fe":     self.feature_extractors,
            }
            try:
                self.output_manager.generate_and_save_summary(
                    is_interim=False,
                    metrics_manager=self.metrics_manager,
                    trainer_data=trainer_data,
                    components=components,
                )
            except Exception as e:
                logger.error("Final summary save failed: %s", e)

            logger.info(
                "vec_train finished | episodes=%d steps=%d updates=%d duration=%.1fs",
                self.current_episode_num, self.total_env_steps,
                self.total_train_updates, duration,
            )

    def train(self, resume_checkpoint_data: Optional[Dict[str, Any]] = None):
        if self.vec_episode_runner is not None:
            return self._vec_train(resume_checkpoint_data)

        start_time = time.time()
        self.start_time = start_time
        last_perf_metric_time  = time.monotonic()
        steps_since_last_perf  = 0
        steps_since_last_train = 0
        train_freq             = self.trainer_config.train_frequency_steps

        if resume_checkpoint_data:
            mode = self.config.get("metadata", {}).get("continuation_mode", "resume")
            self._apply_resumed_state_and_load_agents(resume_checkpoint_data, mode=mode)

        final_term_code = "unknown"
        try:
            while not self.ipc_stop_event.is_set():
                num_episodes = self.trainer_config.num_episodes
                if self.REQUEST_STOP_GRACEFUL_IPC:
                    final_term_code = "stop_graceful_ipc"; break
                if (self.trainer_config.num_episodes > 0
                        and self.current_episode_num >= self.trainer_config.num_episodes):
                    final_term_code = "completed_target_episodes"; break

                is_warmup = self._is_off_policy and self.replay_buffer and len(self.replay_buffer) < self.trainer_config.min_buffer_for_training
                if not is_warmup:
                    self.current_episode_num += 1
                ep_start_time = time.monotonic()
                ep_losses: List[Dict[str, Any]] =[]
                on_policy_trajectory: Optional[List[Tuple]] = None if self._is_off_policy else[]

                episode_generator = self.episode_runner.run_episode(
                    self.current_episode_num, True, self.ipc_stop_event
                )
                final_infos = {}
                try:
                    while True:
                        step_data = next(episode_generator)
                        self.total_env_steps   += 1
                        steps_since_last_perf  += 1
                        steps_since_last_train += 1

                        self.episode_runner._store_experience(
                            current_features_list=step_data["features"],
                            actions_list=step_data["actions"],
                            rewards_list=step_data["rewards"],
                            next_features_list=step_data["next_features"],
                            terminated=step_data["term_dict"],
                            truncated=step_data["trunc_dict"],
                            current_raw_obs_list=step_data["raw_obs"],
                            next_raw_obs_list=step_data["next_raw_obs"],
                            on_policy_trajectory=on_policy_trajectory,
                        )

                        if self._is_off_policy and steps_since_last_train >= train_freq:
                            loss_info = self._off_policy_learn_step()
                            if loss_info:
                                ep_losses.append(loss_info)
                            steps_since_last_train = 0

                        now = time.monotonic()
                        if now - last_perf_metric_time > 2.0:
                            elapsed = now - last_perf_metric_time
                            sps = steps_since_last_perf / elapsed if elapsed > 0 else 0
                            print(
                                json.dumps({"type": "perf_metric", "steps_per_sec": sps, "buffer_size": len(self.replay_buffer) if self.replay_buffer else 0, "min_buffer": self.trainer_config.min_buffer_for_training}),
                                file=sys.stderr, flush=True,
                            )
                            last_perf_metric_time = now
                            steps_since_last_perf = 0

                except StopIteration as e:
                    final_infos = e.value

                ep_duration = time.monotonic() - ep_start_time

                if not self._is_off_policy:
                    on_policy_losses = self._perform_learning_update_on_agents(
                        trajectory=on_policy_trajectory
                    )
                    if on_policy_losses:
                        ep_losses.append(on_policy_losses)

                ep_summary = self.episode_runner._create_episode_summary(
                    self.current_episode_num, final_infos
                )

                if self._is_off_policy and self.agents:
                    ep_summary["epsilon_at_ep_start"] = getattr(
                        self.agents[0], "epsilon", None
                    )

                self._process_episode_end_logging_and_metrics(
                    ep_summary, ep_losses, ep_duration
                )

                if (self.checkpoint_manager.config.save_interim_checkpoints
                        and self.current_episode_num > 0
                        and self.current_episode_num % self.checkpoint_manager.config.checkpoint_interval_episodes == 0):
                    self._save_trainer_checkpoint(self.current_episode_num, is_final=False)

                if self.output_manager.save_interim and self.trainer_config.summary_log_interval_episodes > 0:
                    if self.current_episode_num > 0 and self.current_episode_num % self.trainer_config.summary_log_interval_episodes == 0:
                        trainer_data = {
                            "current_episode_num":  self.current_episode_num,
                            "timestamp_start_abs":  self.start_time,
                            "total_env_steps":      self.total_env_steps,
                            "total_train_updates":  self.total_train_updates,
                            "timestamp_end_abs":    time.time(),
                            "final_termination_code": "interim_auto_save",
                        }
                        self.output_manager.generate_and_save_summary(
                            is_interim=True,
                            metrics_manager=self.metrics_manager,
                            trainer_data=trainer_data,
                            components={"agents": self.agents, "env": self.environment, "fe": self.feature_extractors},
                        )

                if (self.finish_on_next_high_score
                        and self.metrics_manager.new_high_score_achieved_this_ep):
                    final_term_code = "completed_high_score_target"; break

        except KeyboardInterrupt:
            final_term_code = "keyboard_interrupt"
        except Exception as _exc:
            import traceback as _tb
            final_term_code = "runtime_error"
            _tb_str = _tb.format_exc()
            logger.critical("Unhandled exception during training.\n%s", _tb_str)
            try:
                from src.training.events import TrainingEvent
                for line in _tb_str.splitlines():
                    if line.strip():
                        ev = TrainingEvent.log("error", "CRASH: " + line.strip())
                        self.metrics_broadcaster._queue.put_nowait(ev.to_wire())
            except Exception:
                pass
        finally:
            end_time     = time.time()
            total_dur    = end_time - start_time
            if total_dur > 0 and self.total_env_steps > 0:
                print(
                    json.dumps({
                        "type": "final_perf_metric",
                        "avg_steps_per_sec": self.total_env_steps / total_dur,
                        "total_duration": total_dur,
                        "total_steps": self.total_env_steps,
                    }),
                    file=sys.stderr, flush=True,
                )
            self._cleanup_trainer(start_time, end_time, final_term_code)


    def _perform_learning_update_on_agents(
        self, trajectory: Optional[List[Tuple]] = None
    ) -> Optional[Dict[str, float]]:
        if self._is_off_policy or not trajectory:
            return None
        if isinstance(self.agents[0], BaseOnPolicyAgent):
            return cast(BaseOnPolicyAgent, self.agents[0]).learn_from_trajectory(trajectory)
        return None


    def _log_to_console(self, payload: Dict[str, Any]):
        if getattr(self.metrics_broadcaster, "_queue", None) is None:
            line = payload.get("formatted_log_line")
            if line:
                logger.info(line)

    def _process_episode_end_logging_and_metrics(
        self, ep_summary: Dict, losses: List, duration: float
    ):
        if "frames" in ep_summary and ep_summary["frames"]:
            while len(ep_summary["frames"]) < 10:
                ep_summary["frames"].append(ep_summary["frames"][-1])

        self.output_manager.save_interval_video_if_due(ep_summary)
        if losses:
            self.total_train_updates += len(losses)
            loss_vals =[d.get("loss", np.nan) for d in losses]
            ep_summary["avg_loss"] = float(np.nanmean(loss_vals)) if loss_vals else 0.0

        ep_summary["buffer_size"] = len(self.replay_buffer) if self.replay_buffer else 0
        self.current_buffer_size = ep_summary["buffer_size"]
        self.min_buffer_size = self.trainer_config.min_buffer_for_training

        self.metrics_manager.process_episode_summary(ep_summary.copy(), duration=duration)
        ep_summary_for_ui = {k: v for k, v in ep_summary.items() if k != "frames"}
        full_metrics_payload = self.metrics_manager.build_metric_payload(
            ep_summary_for_ui, self.trainer_config.num_episodes
        )
        self.metrics_broadcaster.send({**ep_summary_for_ui, **full_metrics_payload})
        self._log_to_console(full_metrics_payload)

        if (self.trainer_config.summary_log_interval_episodes > 0 and
            self.current_episode_num > 0 and
            self.current_episode_num % self.trainer_config.summary_log_interval_episodes == 0):
            summary_line = self.metrics_manager.get_interval_summary(self.trainer_config.summary_log_interval_episodes)
            if getattr(self.metrics_broadcaster, "_queue", None) is None:
                logger.info(summary_line)

        if self.metrics_manager.new_high_score_achieved_this_ep:
            if self.output_manager.save_final:
                self.best_score_episode_summary = ep_summary.copy()
            self.output_manager.save_live_highscore_video(ep_summary)

        if ep_summary.get("steps", 0) > self.metrics_manager.session_max_steps:
            if self.output_manager.save_final:
                self.max_steps_episode_summary = ep_summary.copy()

        if hasattr(self, "curriculum_manager") and self.curriculum_manager:
            self.curriculum_manager.record_episode(ep_summary.get("score", 0.0))

    def _save_trainer_checkpoint(self, episode_num: int, is_final: bool = False):
        try:
            trainer_data = {
                "current_episode_num":    self.current_episode_num,
                "timestamp_start_abs":    getattr(self, "start_time", 0.0),
                "total_env_steps":        self.total_env_steps,
                "total_train_updates":    self.total_train_updates,
            }
            self.checkpoint_manager.save_checkpoint(
                episode_num=episode_num,
                agents=self.agents,
                replay_buffer_instance=self.replay_buffer,
                trainer_runtime_state=trainer_data,
                is_final=is_final
            )
        except Exception as e:
            logger.error("Failed to save trainer checkpoint: %s", e, exc_info=True)

    def _cleanup_trainer(self, start_time: float, end_time: float, final_term_code: str):
        self._cleanup_ipc()
        duration = end_time - start_time
        trainer_data = {
            "current_episode_num":    self.current_episode_num,
            "timestamp_start_abs":    start_time,
            "total_env_steps":        self.total_env_steps,
            "total_train_updates":    self.total_train_updates,
            "timestamp_end_abs":      end_time,
            "final_termination_code": final_term_code,
        }
        components = {
            "agents": self.agents,
            "env":    self.environment,
            "fe":     self.feature_extractors,
        }
        try:
            self.output_manager.generate_and_save_summary(
                is_interim=False,
                metrics_manager=self.metrics_manager,
                trainer_data=trainer_data,
                components=components,
            )
        except Exception as e:
            logger.error("Final summary save failed: %s", e)

        logger.info(
            "train finished | episodes=%d steps=%d updates=%d duration=%.1fs",
            self.current_episode_num, self.total_env_steps,
            self.total_train_updates, duration,
        )
