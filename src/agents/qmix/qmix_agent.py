# src/agents/qmix/qmix_agent.py
import numpy as np
import tensorflow as tf
import random
from typing import Any, Dict, List, Optional, Tuple

from src.core.base_marl_agent_types import BaseMARLValueBasedAgent
from src.core.errors import ModelError, AgentError
from src.models.model_factory import ModelFactory
from src.core.component_registry import AGENT_REGISTRY
from .qmix_config import QMIXConfig

class QMIXAgent(BaseMARLValueBasedAgent):
    def __init__(self,
                 agent_config: QMIXConfig,
                 local_state_shape: Tuple[int, ...],
                 global_state_shape: Tuple[int, ...],
                 action_size: int,
                 num_agents_in_team: int,
                 model_factory: ModelFactory,
                 full_run_config_dict: Dict[str, Any]
                ):
        super().__init__(agent_config, num_agents_in_team, model_factory)
        self.config: QMIXConfig = agent_config
        self.local_state_shape = local_state_shape
        self.global_state_shape = global_state_shape
        self.action_size = action_size
        self.full_run_config_dict = full_run_config_dict
        self.epsilon = self.config.epsilon_start
        self.total_timesteps = 0

        self.agent_networks: List[tf.keras.Model] = []
        self.target_agent_networks: List[tf.keras.Model] = []
        self.mixer_network: Optional[tf.keras.Model] = None
        self.target_mixer_network: Optional[tf.keras.Model] = None

        self._build_agent_networks()

        params = (
            [var for net in self.agent_networks for var in net.trainable_variables] +
            self.mixer_network.trainable_variables
        )
        self.optimizer = tf.keras.optimizers.Adam(learning_rate=self.config.learning_rate)
        self.trainable_params = params

    def _build_agent_networks(self):
        all_architectures = self.full_run_config_dict.get("networks", {})
        agent_arch_key = self.config.agent_network
        mixer_arch_key = self.config.mixer_network

        agent_arch_params = all_architectures.get(agent_arch_key, {})
        mixer_arch_params = all_architectures.get(mixer_arch_key, {})

        agent_builder_id = agent_arch_params.get("builder", "feedforward")
        mixer_builder_id = mixer_arch_params.get("builder", "qmix")

        for _ in range(self.num_agents):
            agent_net = self.model_factory.create_model(
                agent_builder_id,
                self.local_state_shape,
                {"num_actions": self.action_size, "head_type_hint": "standard_q_values"},
                agent_arch_params
            )[0]
            self.agent_networks.append(agent_net)
            target_agent_net = tf.keras.models.clone_model(agent_net)
            self.target_agent_networks.append(target_agent_net)

        mixer_input_shapes = [self.global_state_shape, (self.num_agents,)]
        mixer_output_spec = {"output_units": 1}
        mixer_arch_params["mixer_embedding_dim"] = self.config.mixer_embedding_dim

        self.mixer_network = self.model_factory.create_model(
            mixer_builder_id, mixer_input_shapes, mixer_output_spec, mixer_arch_params
        )[0]
        self.target_mixer_network = tf.keras.models.clone_model(self.mixer_network)

        self.update_target_networks(tau=1.0)

    def choose_action(self, agent_idx: int, local_observation: np.ndarray, explore: bool = True) -> int:
        if explore and random.random() < self.epsilon:
            return random.randrange(self.action_size)

        state_tensor = tf.convert_to_tensor(local_observation[None, ...], dtype=tf.float32)
        q_values = self.agent_networks[agent_idx](state_tensor, training=False)
        return tf.argmax(q_values[0]).numpy().item()

    def learn(self, batch: Dict[str, np.ndarray]) -> Dict[str, Any]:
        """Performs a single learning update for the entire QMIX team."""
        tf_batch = {k: tf.convert_to_tensor(v, dtype=tf.float32) for k, v in batch.items()}
        loss = self._tf_qmix_train_step(tf_batch)
        self.update_target_networks()
        return {"loss": loss.numpy()}

    @tf.function
    def _tf_qmix_train_step(self, batch: Dict[str, tf.Tensor]) -> tf.Tensor:
        """The core TensorFlow graph for a QMIX training step."""
        global_states = batch["global_states"]
        next_global_states = batch["next_global_states"]
        dones = batch["done"]
        team_rewards = tf.reduce_sum([batch[f"rew{i}"] for i in range(self.num_agents)], axis=0)

        target_q_individual = []
        for i in range(self.num_agents):
            next_obs_i = batch[f"next_obs{i}"]
            target_q_all_actions = self.target_agent_networks[i](next_obs_i, training=False)
            target_q_all_actions = tf.cast(target_q_all_actions, tf.float32)
            max_target_q = tf.reduce_max(target_q_all_actions, axis=1)
            target_q_individual.append(max_target_q)

        target_q_individual_stacked = tf.stack(target_q_individual, axis=1)
        q_total_target = self.target_mixer_network([next_global_states, target_q_individual_stacked], training=False)
        q_total_target = tf.cast(q_total_target, tf.float32)
        y_i = team_rewards + self.config.gamma * (1.0 - dones) * tf.squeeze(q_total_target)

        with tf.GradientTape() as tape:
            pred_q_individual = []
            for i in range(self.num_agents):
                obs_i = batch[f"obs{i}"]
                actions_i = tf.cast(batch[f"act{i}"], dtype=tf.int32)
                pred_q_all_actions = self.agent_networks[i](obs_i, training=True)
                pred_q_all_actions = tf.cast(pred_q_all_actions, tf.float32)

                batch_indices = tf.range(tf.shape(actions_i)[0])
                action_indices = tf.stack([batch_indices, actions_i], axis=1)
                chosen_action_q = tf.gather_nd(pred_q_all_actions, action_indices)
                pred_q_individual.append(chosen_action_q)

            pred_q_individual_stacked = tf.stack(pred_q_individual, axis=1)
            q_total_pred = self.mixer_network([global_states, pred_q_individual_stacked], training=True)
            q_total_pred = tf.cast(q_total_pred, tf.float32)

            loss = tf.keras.losses.Huber()(y_i, tf.squeeze(q_total_pred))

        grads = tape.gradient(loss, self.trainable_params)
        if self.config.gradient_clip_norm:
            grads, _ = tf.clip_by_global_norm(grads, self.config.gradient_clip_norm)
        self.optimizer.apply_gradients(zip(grads, self.trainable_params))

        return loss

    def update_target_networks(self, tau: Optional[float] = None):
        eff_tau = tau if tau is not None else self.config.tau
        for i in range(self.num_agents):
            new_weights = [eff_tau * m_w + (1.0 - eff_tau) * t_w for m_w, t_w in zip(self.agent_networks[i].get_weights(), self.target_agent_networks[i].get_weights())]
            self.target_agent_networks[i].set_weights(new_weights)
        if self.mixer_network and self.target_mixer_network:
            new_mixer_weights = [eff_tau * m_w + (1.0 - eff_tau) * t_w for m_w, t_w in zip(self.mixer_network.get_weights(), self.target_mixer_network.get_weights())]
            self.target_mixer_network.set_weights(new_mixer_weights)

    def decay_epsilon(self):
        self.total_timesteps += 1
        if self.config.epsilon_decay_steps > 0:
            fraction = min(1.0, self.total_timesteps / self.config.epsilon_decay_steps)
            self.epsilon = self.config.epsilon_start + fraction * (self.config.epsilon_end - self.config.epsilon_start)

    def get_hyperparameters(self) -> Dict[str, Any]:
        return self.config.model_dump(mode='json')

AGENT_REGISTRY.register("qmix_agent_v1", QMIXAgent)
