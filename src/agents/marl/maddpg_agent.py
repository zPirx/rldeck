# src/agents/marl/maddpg_agent.py
import numpy as np
import tensorflow as tf
import random
import os
import json
import sys
from typing import Any, Dict, List, Optional, Tuple

from src.core.base_marl_agent_types import BaseMARLActorCriticAgent
from src.core.errors import ModelError
from src.models.model_factory import ModelFactory
from src.core.component_registry import AGENT_REGISTRY
from .marl_agent_config import MARLAgentConfig

class MADDPGAgent(BaseMARLActorCriticAgent):
    def __init__(self,
                 agent_config: MARLAgentConfig,
                 local_state_shape: Tuple[int, ...],
                 global_state_shape: Tuple[int, ...],
                 action_size: int,
                 num_agents_in_team: int,
                 model_factory: ModelFactory,
                 full_run_config_dict: Dict[str, Any]
                ):
        super().__init__(agent_config, num_agents_in_team, model_factory)
        self.local_state_shape = local_state_shape
        self.global_state_shape = global_state_shape
        self.action_size = action_size
        self.full_run_config_dict = full_run_config_dict
        self.gumbel_temperature = tf.Variable(self.config.gumbel_temp_start, trainable=False, dtype=tf.float32)
        self.trainable_agents_mask = tuple([True] * self.num_agents)
        self._build_agent_networks()

    def _build_agent_networks(self):
        all_architectures = self.full_run_config_dict.get("networks", {})
        actor_arch_key = self.config.actor_network
        critic_arch_key = self.config.critic_network

        if not actor_arch_key or not critic_arch_key:
            raise ModelError("Actor and Critic network must be set in MARL agent config.")

        actor_arch_params = all_architectures.get(actor_arch_key)
        critic_arch_params = all_architectures.get(critic_arch_key)

        if not actor_arch_params: raise ModelError(f"Architecture definition for key '{actor_arch_key}' not found.")
        if not critic_arch_params: raise ModelError(f"Architecture definition for key '{critic_arch_key}' not found.")

        actor_builder_id = actor_arch_params.get("builder")
        critic_builder_id = critic_arch_params.get("builder")

        if not actor_builder_id or not critic_builder_id:
            raise ModelError("Architecture definitions for actor/critic are missing 'builder'.")

        self.actors.clear(); self.target_actors.clear(); self.actor_optimizers.clear()
        self.critics.clear(); self.target_critics.clear(); self.critic_optimizers.clear()

        for i in range(self.num_agents):
            actor = self.model_factory.create_model(actor_builder_id, self.local_state_shape, {"action_size": self.action_size}, actor_arch_params)[0]
            self.actors.append(actor)
            self.target_actors.append(tf.keras.models.clone_model(actor))
            self.actor_optimizers.append(tf.keras.optimizers.Adam(learning_rate=self.config.actor_learning_rate))

            critic_input_shapes = [self.global_state_shape, (self.num_agents * self.action_size,)]
            critic = self.model_factory.create_model(critic_builder_id, critic_input_shapes, {"output_units": 1}, critic_arch_params)[0]
            self.critics.append(critic)
            self.target_critics.append(tf.keras.models.clone_model(critic))
            self.critic_optimizers.append(tf.keras.optimizers.Adam(learning_rate=self.config.critic_learning_rate))

        self.update_target_networks(tau=1.0)

    def set_trainable_agents_mask(self, trainable_mask: List[bool]):
        if len(trainable_mask) != self.num_agents: raise ValueError(f"Trainable mask length must match number of agents.")
        self.trainable_agents_mask = tuple(trainable_mask)

    def choose_action(self, agent_idx: int, local_observation: np.ndarray, explore: bool = True) -> int:
        state_tensor = tf.convert_to_tensor(local_observation[None, ...], dtype=tf.float32)
        actor_logits = self.actors[agent_idx](state_tensor, training=False)

        actor_arch_key = self.config.actor_network
        actor_arch_def = self.full_run_config_dict.get("networks", {}).get(actor_arch_key, {})
        actor_builder_id = actor_arch_def.get("builder")
        actor_props = {}
        if actor_builder_id: actor_props = self.model_factory.get_architecture_properties(actor_builder_id) or {}
        is_actor_noisy = "noisy" in actor_props.get("features", [])

        if is_actor_noisy or not explore:
            action_indices = tf.argmax(actor_logits, axis=1)
        else:
            action_probs = self._gumbel_softmax(actor_logits, self.gumbel_temperature)
            action_indices = tf.random.categorical(tf.math.log(action_probs + 1e-9), 1)[:, 0]

        return action_indices[0].numpy()

    @tf.function
    def _gumbel_softmax(self, logits: tf.Tensor, temperature: tf.Tensor) -> tf.Tensor:
        gumbel_noise = -tf.math.log(-tf.math.log(tf.random.uniform(tf.shape(logits), minval=1e-20, maxval=1.0)))
        y = tf.nn.softmax((logits + gumbel_noise) / tf.maximum(temperature, 1e-7))
        return y

    def learn(self, batch: Dict[str, np.ndarray]) -> Dict[str, float]:
        batch_local_obs = [tf.convert_to_tensor(batch[f"obs{i}"], dtype=tf.float32) for i in range(self.num_agents)]
        batch_actions_idx = [tf.convert_to_tensor(batch[f"act{i}"], dtype=tf.int32) for i in range(self.num_agents)]
        batch_rewards = [tf.convert_to_tensor(batch[f"rew{i}"], dtype=tf.float32) for i in range(self.num_agents)]
        batch_next_local_obs = [tf.convert_to_tensor(batch[f"next_obs{i}"], dtype=tf.float32) for i in range(self.num_agents)]
        current_global = tf.convert_to_tensor(batch["global_states"], dtype=tf.float32)
        next_global = tf.convert_to_tensor(batch["next_global_states"], dtype=tf.float32)
        dones = tf.convert_to_tensor(batch["done"], dtype=tf.float32)

        critic_losses, actor_losses = self._tf_maddpg_train_step(
            batch_local_obs, batch_actions_idx, batch_rewards, batch_next_local_obs,
            current_global, next_global, dones, self.trainable_agents_mask
        )

        self.update_target_networks(tau=self.config.tau)

        losses_dict = {}
        for i in range(self.num_agents):
            if self.trainable_agents_mask[i]:
                if critic_losses[i] is not None: losses_dict[f"critic_loss_agent{i}"] = critic_losses[i].numpy()
                if actor_losses[i] is not None: losses_dict[f"actor_loss_agent{i}"] = actor_losses[i].numpy()
        return losses_dict

    @tf.function
    def _tf_maddpg_train_step(self, obs, acts, rews, next_obs, gs, next_gs, dones, trainable_mask):
        target_next_actions_oh = [tf.one_hot(tf.argmax(self.target_actors[k](next_obs[k], training=False), axis=1), self.action_size) for k in range(self.num_agents)]
        concat_target_next_actions = tf.concat(target_next_actions_oh, axis=1)

        y_targets = []
        for i in range(self.num_agents):
            q_next = self.target_critics[i]([next_gs, concat_target_next_actions], training=False)
            q_next = tf.cast(q_next, tf.float32)
            y_targets.append(rews[i] + self.config.gamma * tf.squeeze(q_next, axis=1) * (1.0 - dones))

        actions_taken_oh = [tf.one_hot(acts[k], self.action_size) for k in range(self.num_agents)]
        concat_actions_taken = tf.concat(actions_taken_oh, axis=1)
        critic_losses, actor_losses = ([None] * self.num_agents for _ in range(2))

        for i in range(self.num_agents):
            if not trainable_mask[i]: continue
            with tf.GradientTape() as tape:
                q_pred = self.critics[i]([gs, concat_actions_taken], training=True)
                q_pred = tf.cast(q_pred, tf.float32)
                c_loss = tf.keras.losses.Huber()(y_targets[i], tf.squeeze(q_pred, axis=1))
                if self.critics[i].losses: c_loss += tf.add_n(self.critics[i].losses)

            c_grads = tape.gradient(c_loss, self.critics[i].trainable_variables)
            if self.config.critic_gradient_clip_norm: c_grads, _ = tf.clip_by_global_norm(c_grads, self.config.critic_gradient_clip_norm)
            self.critic_optimizers[i].apply_gradients(zip(c_grads, self.critics[i].trainable_variables))
            critic_losses[i] = c_loss

        for i in range(self.num_agents):
            if not trainable_mask[i]: continue
            with tf.GradientTape() as tape:
                policy_actions_oh = [
                    self._gumbel_softmax(self.actors[j](obs[j], training=(i==j)), self.gumbel_temperature) if i==j
                    else tf.stop_gradient(tf.nn.softmax(self.actors[j](obs[j])))
                    for j in range(self.num_agents)
                ]
                concat_policy_actions = tf.concat(policy_actions_oh, axis=1)

                q_val_actor = self.critics[i]([gs, concat_policy_actions], training=False)
                q_val_actor = tf.cast(q_val_actor, tf.float32)
                a_loss = -tf.reduce_mean(q_val_actor)
                if self.actors[i].losses: a_loss += tf.add_n(self.actors[i].losses)

            a_grads = tape.gradient(a_loss, self.actors[i].trainable_variables)
            if self.config.actor_gradient_clip_norm: a_grads, _ = tf.clip_by_global_norm(a_grads, self.config.actor_gradient_clip_norm)
            self.actor_optimizers[i].apply_gradients(zip(a_grads, self.actors[i].trainable_variables))
            actor_losses[i] = a_loss

        return critic_losses, actor_losses

    def decay_gumbel_temperature(self, train_updates: int):
        start, end, steps = self.config.gumbel_temp_start, self.config.gumbel_temp_end, self.config.gumbel_temp_decay_steps
        if steps <= 0: return
        fraction = min(1.0, float(train_updates) / float(steps))
        new_temp = start + fraction * (end - start);
        self.gumbel_temperature.assign(new_temp)

    def get_hyperparameters(self) -> Dict[str, Any]:
        return self.config.model_dump(mode='json')

AGENT_REGISTRY.register("maddpg_agent_v1", MADDPGAgent)
