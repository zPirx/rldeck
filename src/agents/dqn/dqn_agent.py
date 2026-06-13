# src/agents/dqn/dqn_agent.py
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import numpy as np

from src.core.base_agent import BaseAgent
from src.engine.environments.rust_bridge import RUST_ENGINE_AVAILABLE, RustNStepBuffer

logger = logging.getLogger(__name__)


def build_n_step_buffer(n: int, gamma: float, state_shape: Any = None):
    if n <= 1:
        return None
    if RUST_ENGINE_AVAILABLE:
        return RustNStepBuffer(n=n, gamma=gamma)
    try:
        from src.core.n_step_transformer import NStepExperienceTransformer
        return NStepExperienceTransformer(n_step=n, gamma=gamma, state_shape=state_shape)
    except Exception:
        return None


class DQNAgent(BaseAgent):
    """
    DQN / Rainbow agent.

    Constructed by agent_factory with:
        agent_config         — Pydantic config (DDQNPerConfig / RainbowConfig)
        model_factory        — ModelFactory
        state_shape          — tuple e.g. (44,)
        action_size          — int
        full_run_config_dict — full run config dict
        model_output_spec    — dict from algorithm.get_model_output_spec()
        action_strategy      — EpsilonGreedyStrategy / NoisyNetsStrategy
        train_strategy       — StandardQTrainStepStrategy
    """

    def __init__(
        self,
        agent_config,
        model_factory,
        state_shape: tuple = (1,),
        action_size: int = 3,
        full_run_config_dict: Optional[Dict[str, Any]] = None,
        model_output_spec: Optional[Dict[str, Any]] = None,
        action_strategy=None,
        train_strategy=None,
        # backward-compat kwargs absorbed silently
        config: Optional[Dict] = None,
        obs_dim: int = 0,
        **kwargs,
    ):
        super().__init__(agent_config=agent_config, model_factory=model_factory)

        # Flat config dict for convenience
        if hasattr(agent_config, "model_dump"):
            self._cfg = agent_config.model_dump()
        else:
            self._cfg = dict(agent_config) if agent_config else {}

        self.state_shape       = state_shape
        self.action_size       = action_size
        self.full_run_config   = full_run_config_dict or {}
        self.model_output_spec = model_output_spec or {}
        self.action_strategy   = action_strategy
        self.train_strategy    = train_strategy

        # N-step
        n_step = int(self._cfg.get("n_step", 1))
        gamma  = float(self._cfg.get("gamma", 0.99))
        self.n_step_buffer = build_n_step_buffer(n_step, gamma, self.state_shape)
        self._n_step = n_step

        # Models + extra vars returned by create_model
        self.online_model    = None
        self.target_model    = None
        self.optimizer       = None
        self.special_layers  = []
        self.main_vars       = []
        self.attention_vars  = []
        self.attention_optimizer = None

        self._build_models()

    # ── Model construction ─────────────────────────────────────────────

    def _build_models(self):
        if self.model_factory is None:
            return
        try:
            import tensorflow as tf

            lr         = float(self._cfg.get("learning_rate", 2.5e-4))
            adam_eps   = float(self._cfg.get("adam_epsilon", 1.5e-4))
            arch_id  = self._cfg.get("network") or \
                       self.full_run_config.get("agent", {}).get("network", "")
            # Build correct output_spec for the model builder
            # Format: {"q_values": {"num_actions": N, "head_type_hint": "..."}}
            hint = self.model_output_spec.get("head_type_hint", "standard_q_values")
            output_spec = {
                "q_values": {
                    "num_actions": self.action_size,
                    "head_type_hint": hint,
                }
            }
            # C51/Rainbow needs num_atoms
            if hint == "c51_distributional":
                output_spec["q_values"]["num_atoms"] = int(self._cfg.get("num_atoms", 51))

            # Presets use "foo_arch" but registry keys are "foo" — strip suffix if needed
            def _resolve(aid):
                # First: check if aid is itself a registered builder (e.g. "feedforward")
                if self.model_factory.get_architecture_properties(aid) is not None:
                    return aid
                # Second: strip common YAML block suffixes and recheck
                stripped = aid.removesuffix("_arch")
                if self.model_factory.get_architecture_properties(stripped) is not None:
                    logger.info("Resolved arch '%s' → '%s'", aid, stripped)
                    return stripped
                # Third: look inside the networks block for builder
                # This handles YAML block names like "rainbow_v12_arch" that contain
                # builder: "feedforward" inside them
                arch_block = self.full_run_config.get("networks", {}).get(aid, {})
                inner_id = arch_block.get("builder")
                if inner_id and self.model_factory.get_architecture_properties(inner_id) is not None:
                    logger.info("Resolved arch '%s' via builder → '%s'", aid, inner_id)
                    return inner_id
                # Fourth: try stripping suffix then looking inside block
                stripped_block = self.full_run_config.get("networks", {}).get(stripped, {})
                inner_stripped = stripped_block.get("builder")
                if inner_stripped and self.model_factory.get_architecture_properties(inner_stripped) is not None:
                    logger.info("Resolved arch '%s' (stripped) via builder → '%s'", aid, inner_stripped)
                    return inner_stripped
                logger.warning("Arch '%s' not found in registry or networks — using feedforward", aid)
                return "feedforward"

            original_arch_id = arch_id
            arch_id = _resolve(arch_id)
            # Look up arch_cfg using original key first, then resolved key
            model_archs = self.full_run_config.get("networks", {})
            arch_cfg = (
                model_archs.get(original_arch_id)
                or model_archs.get(arch_id)
                or {}
            )

            # --- CRITICAL FIX: Restore NoisyNets configuration ---
            # Inject the noisy_layers hyperparameter back into the network
            # architecture config before passing it to the ModelFactory.
            # Without this, the model is fully deterministic and exploration collapses.
            import copy
            arch_cfg = copy.deepcopy(arch_cfg)
            noisy_layers = int(self._cfg.get("noisy_layers", 0))
            if noisy_layers > 0:
                if "dense_layers" in arch_cfg and arch_cfg["dense_layers"]:
                    arch_cfg["dense_layers"]["noisy_layers"] = noisy_layers
                if "dueling_head" in arch_cfg and arch_cfg["dueling_head"]:
                    if "value_stream" in arch_cfg["dueling_head"]:
                        arch_cfg["dueling_head"]["value_stream"]["noisy_layers"] = noisy_layers
                    if "advantage_stream" in arch_cfg["dueling_head"]:
                        arch_cfg["dueling_head"]["advantage_stream"]["noisy_layers"] = noisy_layers
                if "c51_head" in arch_cfg and arch_cfg["c51_head"]:
                    arch_cfg["c51_head"]["noisy_layers"] = noisy_layers
                if "q_head_config" in arch_cfg and arch_cfg["q_head_config"]:
                    arch_cfg["q_head_config"]["noisy_layers"] = noisy_layers

            if arch_cfg:
                logger.info("Using arch_cfg from key '%s' (%d layer configs)",
                    original_arch_id if original_arch_id in model_archs else arch_id,
                    len(arch_cfg.get("dense_layers", {}).get("layers", [])))

            self.online_model, self.special_layers, self.main_vars, self.attention_vars = \
                self.model_factory.create_model(
                    builder=arch_id,
                    state_shape=self.state_shape,
                    output_spec=output_spec,
                    architecture_config=arch_cfg,
                )

            self.target_model, _, _, _ = self.model_factory.create_model(
                builder=arch_id,
                state_shape=self.state_shape,
                output_spec=output_spec,
                architecture_config=arch_cfg,
            )
            self.target_model.set_weights(self.online_model.get_weights())

            self.optimizer = tf.keras.optimizers.Adam(
                learning_rate=lr, epsilon=adam_eps
            )

            # Dual optimizer for attention layers if present
            if self.attention_vars:
                self.attention_optimizer = tf.keras.optimizers.Adam(
                    learning_rate=lr * 0.1, epsilon=adam_eps
                )

            logger.info(
                "DQNAgent models built: arch=%s state=%s actions=%d params=%d",
                arch_id, self.state_shape, self.action_size,
                self.online_model.count_params(),
            )
        except Exception as e:
            logger.warning("DQNAgent._build_models failed: %s", e)

    # ── BaseAgent abstract methods ────────────────────────────────────

    def choose_action(self, state_features: np.ndarray, explore: bool = True) -> int:
        if self.action_strategy is not None and self.online_model is not None:
            return self.action_strategy.choose(
                self.online_model, state_features, self.action_size, explore=explore
            )
        return np.random.randint(self.action_size)

    def learn(self, batch: Dict[str, Any]) -> Dict[str, Any]:
        if self.train_strategy is None or self.online_model is None:
            return {"loss": 0.0}

        result = self.train_strategy.execute(
            model=self.online_model,
            target_model=self.target_model,
            optimizer=self.optimizer,
            batch=batch,
            main_trainable_vars=self.main_vars or None,
            attention_trainable_vars=self.attention_vars or None,
            attention_optimizer=self.attention_optimizer,
        )
        return {
            k: float(np.mean(v)) if hasattr(v, "__len__") else float(v)
            for k, v in result.items()
        }

    def save_state(self, path_prefix_or_dir: str) -> List[str]:
        saved = []
        if self.online_model is not None:
            os.makedirs(path_prefix_or_dir, exist_ok=True)
            p = os.path.join(path_prefix_or_dir, "online_model.weights.h5")
            self.online_model.save_weights(p)
            saved.append(p)
        if self.action_strategy is not None:
            import json
            sp = os.path.join(path_prefix_or_dir, "action_strategy.json")
            with open(sp, "w") as f:
                json.dump(self.action_strategy.get_state(), f)
            saved.append(sp)
        return saved

    def load_state(self, path_prefix_or_dir: str, agent_config_override=None):
        if self.online_model is not None:
            p = os.path.join(path_prefix_or_dir, "online_model.weights.h5")
            if os.path.exists(p):
                self.online_model.load_weights(p)
                self.target_model.set_weights(self.online_model.get_weights())
        if self.action_strategy is not None:
            import json
            sp = os.path.join(path_prefix_or_dir, "action_strategy.json")
            if os.path.exists(sp):
                with open(sp) as f:
                    self.action_strategy.set_state(json.load(f))

    def get_hyperparameters(self) -> Dict[str, Any]:
        return self._cfg

    # ── Target network update ─────────────────────────────────────────

    def update_target_networks(self, tau: Optional[float] = None):
        if self.online_model is None or self.target_model is None:
            return
        t = tau if tau is not None else float(
            self._cfg.get("target_network_update_tau", 1.0)
        )
        if t >= 1.0:
            self.target_model.set_weights(self.online_model.get_weights())
        else:
            self.target_model.set_weights([
                t * ow + (1 - t) * tw
                for ow, tw in zip(
                    self.online_model.get_weights(),
                    self.target_model.get_weights(),
                )
            ])

    def reset_per_episode(self):
        if self.action_strategy is not None:
            self.action_strategy.reset()

    @property
    def epsilon(self) -> float:
        if self.action_strategy is not None and hasattr(self.action_strategy, "epsilon"):
            return self.action_strategy.epsilon
        return 0.0
