# src/agents/ppo/ppo_agent.py
import tensorflow as tf
import tensorflow_probability as tfp
import numpy as np
import logging
from typing import Any, Dict, Tuple, Optional, List

from src.core.base_agent_types import BaseOnPolicyAgent
from src.core.component_registry import AGENT_REGISTRY
from src.models.model_factory import ModelFactory
from src.agents.ppo.ppo_config import PPOAgentConfig
from src.core.errors import ModelError, AgentError
from src.engine.rulesets.snake.constants import Point
from src.agents.ppo.strategies.ppo_strategies import AdvantageCalculationStrategy, PPOLossStrategy


class PPOAgent(BaseOnPolicyAgent):
    def __init__(self,
                 agent_config: PPOAgentConfig,
                 state_shape: Tuple[int, ...],
                 action_size: int,
                 model_factory: ModelFactory,
                 full_run_config_dict: Dict[str, Any],
                 advantage_strategy: AdvantageCalculationStrategy,
                 loss_strategy: PPOLossStrategy,
                 environment_ref: Any
                 ):
        super().__init__(agent_config, model_factory)
        self.config: PPOAgentConfig = agent_config
        self.state_shape = state_shape
        self.action_size = action_size
        self.full_run_config_dict = full_run_config_dict

        self.advantage_strategy = advantage_strategy
        self.loss_strategy = loss_strategy
        self.environment = environment_ref

        self.optimizer = tf.keras.optimizers.Adam(learning_rate=self.config.learning_rate)

        self._build_agent_models()

        ruleset_params = self.full_run_config_dict.get("game_setup", {}).get("ruleset_params", {})
        self.potential_based_shaping = ruleset_params.get("potential_based_shaping", False)

    def _build_agent_models(self):
        model_arch_key = self.config.network
        if not model_arch_key:
            raise ModelError("PPOAgentConfig.network must be set.")

        all_architectures = self.full_run_config_dict.get("networks", {})
        model_arch_params = all_architectures.get(model_arch_key)

        if not model_arch_params:
            raise ModelError(f"Architecture definition for key '{model_arch_key}' not found.")

        builder_id = model_arch_params.get("builder")
        if not builder_id:
             raise ModelError(f"Definition for '{model_arch_key}' is missing 'builder'.")

        policy_output_spec = {"num_actions": self.action_size, "head_type_hint": "standard_q_values"}
        self.policy_model = self.model_factory.create_model(builder_id, self.state_shape, policy_output_spec, model_arch_params)[0]

        value_output_spec = {"num_actions": 1, "head_type_hint": "standard_q_values"}
        self.value_model = self.model_factory.create_model(builder_id, self.state_shape, value_output_spec, model_arch_params)[0]

    @tf.function
    def _choose_action_compiled(self, state_tensor: tf.Tensor) -> tf.Tensor:
        action_logits = self.policy_model(state_tensor, training=False)
        action_distribution = tfp.distributions.Categorical(logits=action_logits)
        return action_distribution.sample()

    def choose_action(self, state_features: np.ndarray, explore: bool = True) -> int:
        state_tensor = tf.convert_to_tensor(state_features[None, ...], dtype=tf.float32)
        action = self._choose_action_compiled(state_tensor)
        return int(action.numpy()[0])

    def learn(self, batch: Dict[str, np.ndarray]) -> Dict[str, Any]:
        # PPO learns from trajectories, so this is unused for on-policy
        return {}

    def learn_from_trajectory(self, trajectory: List[Tuple]) -> Dict[str, Any]:
        if not trajectory:
            return {}

        states, actions, rewards, dones = zip(*trajectory)

        states_t = tf.convert_to_tensor(np.array(states), dtype=tf.float32)
        actions_t = tf.convert_to_tensor(np.array(actions), dtype=np.int32)
        rewards_t = tf.convert_to_tensor(np.array(rewards), dtype=np.float32)
        dones_t = tf.convert_to_tensor(np.array(dones), dtype=np.float32)

        # 1. Compute baseline values and advantages for the whole trajectory
        values = tf.squeeze(self.value_model(states_t, training=False))
        values = tf.cast(values, tf.float32)

        # Ensure values is 1D even if trajectory length is 1
        if len(values.shape) == 0:
            values = tf.expand_dims(values, axis=0)

        advantages, returns = self.advantage_strategy.compute(values, rewards_t, dones_t)
        advantages = (advantages - tf.reduce_mean(advantages)) / (tf.math.reduce_std(advantages) + 1e-8)

        # 2. Get old action logits BEFORE starting epochs
        # This keeps the "old" policy fixed during the PPO updates
        old_action_logits = self.policy_model(states_t, training=False)
        old_action_logits = tf.cast(old_action_logits, tf.float32)

        epochs = self.config.ppo_epochs
        mini_batch_size = self.config.mini_batch_size
        trajectory_length = len(trajectory)

        total_loss_sum = 0.0
        policy_loss_sum = 0.0
        value_loss_sum = 0.0
        entropy_loss_sum = 0.0
        kl_div_sum = 0.0
        num_updates = 0

        # 3. PPO Multiple Epochs over the data
        for epoch in range(epochs):
            # Shuffle indices for mini-batching
            indices = np.arange(trajectory_length)
            np.random.shuffle(indices)

            for start_idx in range(0, trajectory_length, mini_batch_size):
                end_idx = start_idx + mini_batch_size
                mb_indices = indices[start_idx:end_idx]

                # Slice mini-batch data
                mb_states = tf.gather(states_t, mb_indices)
                mb_actions = tf.gather(actions_t, mb_indices)
                mb_advantages = tf.gather(advantages, mb_indices)
                mb_returns = tf.gather(returns, mb_indices)
                mb_old_logits = tf.gather(old_action_logits, mb_indices)

                batch_for_loss = {"states": mb_states, "actions": mb_actions}

                # Execute update on mini-batch
                loss_results = self.loss_strategy.execute(
                    self.policy_model, self.value_model, self.optimizer,
                    batch_for_loss, mb_advantages, mb_returns, mb_old_logits
                )

                total_loss, policy_loss, value_loss, entropy_loss, kl_div = loss_results

                total_loss_sum += total_loss.numpy()
                policy_loss_sum += policy_loss.numpy()
                value_loss_sum += value_loss.numpy()
                entropy_loss_sum += entropy_loss.numpy()
                kl_div_sum += kl_div.numpy()
                num_updates += 1

        if num_updates == 0:
            return {}

        # 4. Return averaged metrics across all epochs/mini-batches
        return {
            "loss": total_loss_sum / num_updates,
            "policy_loss": policy_loss_sum / num_updates,
            "value_loss": value_loss_sum / num_updates,
            "entropy_loss": entropy_loss_sum / num_updates,
            "kl_divergence": kl_div_sum / num_updates
        }

    def remember_experience(self, state: np.ndarray, action: int, reward: float, next_state: np.ndarray, done: bool, raw_obs: Dict[str, Any], next_raw_obs: Dict[str, Any]) -> Optional[Tuple]:
        final_reward = reward
        if self.potential_based_shaping:
            potential_before = self.environment.get_potential(0, raw_obs)
            potential_after = self.environment.get_potential(0, next_raw_obs)

            gamma_for_pbrs = self.config.gamma
            pbrs_reward = (gamma_for_pbrs * potential_after) - potential_before
            final_reward += pbrs_reward

        return (state, action, final_reward, float(done))

    def reset_per_episode(self):
        pass

    def save_state(self, path_prefix: str) -> List[str]:
        files_saved =[]
        try:
            policy_path = f"{path_prefix}_policy.weights.h5"
            self.policy_model.save_weights(policy_path)
            files_saved.append(policy_path)

            value_path = f"{path_prefix}_value.weights.h5"
            self.value_model.save_weights(value_path)
            files_saved.append(value_path)
        except Exception as e:
            logging.error(f"Error saving PPO state: {e}", exc_info=True)
        return files_saved

    def load_state(self, path_prefix: str, agent_config_override: Optional[PPOAgentConfig] = None):
        if agent_config_override:
            self.config = agent_config_override
        try:
            self.policy_model.load_weights(f"{path_prefix}_policy.weights.h5")
            self.value_model.load_weights(f"{path_prefix}_value.weights.h5")
        except Exception as e:
            raise AgentError(f"Failed to load PPO model weights from prefix {path_prefix}: {e}") from e

    def get_hyperparameters(self) -> Dict[str, Any]:
        return self.config.model_dump(mode='json')

AGENT_REGISTRY.register("ppo_agent_v1", PPOAgent)
