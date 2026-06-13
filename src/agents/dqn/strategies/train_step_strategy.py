from abc import ABC, abstractmethod
import tensorflow as tf
import numpy as np
from typing import Dict, Any, Tuple, Optional, List

from .target_q_strategy import TargetQValueStrategy
from src.agents.dqn.dqn_config import BaseDQNAgentConfig, RainbowConfig


class TrainStepStrategy(ABC):
    @abstractmethod
    def execute(self,
                model: tf.keras.Model,
                target_model: tf.keras.Model,
                optimizer: tf.keras.optimizers.Optimizer,
                batch: Dict[str, tf.Tensor],
                **kwargs
               ) -> Dict[str, np.ndarray]:
        pass


class StandardQTrainStepStrategy(TrainStepStrategy):
    def __init__(self,
                 agent_config: BaseDQNAgentConfig,
                 target_q_strategy: TargetQValueStrategy):
        self.config = agent_config
        self.gamma_n_step = tf.constant(agent_config.gamma ** agent_config.n_step, dtype=tf.float32)
        self.target_q_strategy = target_q_strategy
        self.huber_loss_fn = tf.keras.losses.Huber(reduction=tf.keras.losses.Reduction.NONE)
        self.reconstruction_loss_fn = tf.keras.losses.MeanSquaredError(reduction=tf.keras.losses.Reduction.NONE)

    @tf.function
    def execute(self,
                model: tf.keras.Model,
                target_model: tf.keras.Model,
                optimizer: tf.keras.optimizers.Optimizer,
                batch: Dict[str, tf.Tensor],
                main_trainable_vars: Optional[List[tf.Variable]] = None,
                attention_trainable_vars: Optional[List[tf.Variable]] = None,
                attention_optimizer: Optional[tf.keras.optimizers.Optimizer] = None,
                reconstruction_loss_weight: float = 0.0,
                is_hybrid_model: bool = False,
                **kwargs
               ) -> Dict[str, np.ndarray]:

        if is_hybrid_model:
            s = {"image_input": batch["states_image_input"], "vector_input": batch["states_vector_input"]}
            ns = {"image_input": batch["next_states_image_input"], "vector_input": batch["next_states_vector_input"]}
        else:
            s = batch["states"]
            ns = batch["next_states"]

        a, r, d, iw = batch["actions"], batch["rewards"], batch["dones"], batch["weights"]

        target_q_next = self.target_q_strategy.compute(model, target_model, ns)
        target_q_next = tf.cast(target_q_next, tf.float32)
        target_q = r + self.gamma_n_step * target_q_next * (1.0 - d)

        use_dual_optimizers = (attention_optimizer is not None and attention_trainable_vars and main_trainable_vars)
        all_trainable_vars = main_trainable_vars + attention_trainable_vars if use_dual_optimizers else model.trainable_variables

        with tf.GradientTape() as tape:
            model_outputs = model(s, training=True)
            q_pred_all = model_outputs.get("q_values") if isinstance(model_outputs, dict) else model_outputs
            q_pred_all = tf.cast(q_pred_all, tf.float32)

            batch_indices = tf.range(tf.shape(a)[0], dtype=tf.int32)
            action_indices = tf.stack([batch_indices, tf.cast(a, tf.int32)], axis=1)
            q_action_pred = tf.gather_nd(q_pred_all, action_indices)

            q_loss_per_sample = self.huber_loss_fn(target_q, q_action_pred)
            q_loss = tf.reduce_mean(iw * q_loss_per_sample)

            total_loss = q_loss
            reconstruction_loss = tf.constant(0.0)

            if reconstruction_loss_weight > 0 and isinstance(model_outputs, dict) and "next_state_prediction" in model_outputs:
                predicted_next_state = model_outputs["next_state_prediction"]
                recon_loss_per_sample = self.reconstruction_loss_fn(ns, predicted_next_state)
                reconstruction_loss = tf.reduce_mean(iw * recon_loss_per_sample)
                total_loss += reconstruction_loss_weight * reconstruction_loss

            if model.losses:
                total_loss += tf.add_n(model.losses)

        grads = tape.gradient(total_loss, all_trainable_vars)

        if use_dual_optimizers:
            main_grad_count = len(main_trainable_vars)
            main_grads, attention_grads = grads[:main_grad_count], grads[main_grad_count:]
            optimizer.apply_gradients(zip(main_grads, main_trainable_vars))
            attention_optimizer.apply_gradients(zip(attention_grads, attention_trainable_vars))
        else:
            optimizer.apply_gradients(zip(grads, all_trainable_vars))

        td_errors = tf.abs(target_q - q_action_pred)

        return {
            "loss": total_loss,
            "q_loss": q_loss,
            "reconstruction_loss": reconstruction_loss,
            "td_errors": td_errors
        }

class DistributionalQTrainStepStrategy(TrainStepStrategy):
    def __init__(self, agent_config: RainbowConfig):
        self.config = agent_config
        self.gamma_n_step = tf.constant(agent_config.gamma ** agent_config.n_step, dtype=tf.float32)
        self.num_atoms = agent_config.num_atoms
        self.v_min = tf.constant(agent_config.v_min, dtype=tf.float32)
        self.v_max = tf.constant(agent_config.v_max, dtype=tf.float32)
        self.z_atoms = tf.linspace(self.v_min, self.v_max, self.num_atoms)
        self.delta_z = tf.constant((agent_config.v_max - agent_config.v_min) / (self.num_atoms - 1), dtype=tf.float32)

    @tf.function
    def execute(self,
                model: tf.keras.Model,
                target_model: tf.keras.Model,
                optimizer: tf.keras.optimizers.Optimizer,
                batch: Dict[str, tf.Tensor],
                is_hybrid_model: bool = False,
                **kwargs
               ) -> Dict[str, np.ndarray]:

        if is_hybrid_model:
            s = {"image_input": batch["states_image_input"], "vector_input": batch["states_vector_input"]}
            ns = {"image_input": batch["next_states_image_input"], "vector_input": batch["next_states_vector_input"]}
        else:
            s = batch["states"]
            ns = batch["next_states"]

        a, r, d, iw = batch["actions"], batch["rewards"], batch["dones"], batch["weights"]
        a = tf.cast(a, tf.int32)

        batch_size = tf.shape(s["image_input" if is_hybrid_model else "states"])[0] if isinstance(s, dict) else tf.shape(s)[0]
        batch_indices = tf.range(batch_size, dtype=tf.int32)

        q_next_main_raw = model(ns, training=True)
        q_next_main_dist = q_next_main_raw.get("q_values") if isinstance(q_next_main_raw, dict) else q_next_main_raw
        q_next_main_dist = tf.cast(q_next_main_dist, tf.float32)
        q_next_main_values = tf.reduce_sum(q_next_main_dist * self.z_atoms, axis=2)
        best_actions = tf.argmax(q_next_main_values, axis=1, output_type=tf.int32)
        q_next_target_raw = target_model(ns, training=True)
        q_next_target_dist = q_next_target_raw.get("q_values") if isinstance(q_next_target_raw, dict) else q_next_target_raw
        q_next_target_dist = tf.cast(q_next_target_dist, tf.float32)
        optimal_next_dist = tf.gather_nd(q_next_target_dist, tf.stack([batch_indices, best_actions], axis=1))

        Tz = tf.clip_by_value(r[:, None] + self.gamma_n_step * self.z_atoms[None, :] * (1.0 - d[:, None]), self.v_min, self.v_max)
        b = (Tz - self.v_min) / self.delta_z
        l, u = tf.floor(b), tf.math.ceil(b)

        # CRITICAL FIX: Prevent l == u from zeroing out updates if b is an exact integer
        u = tf.where(l == u, l + 1.0, u)

        l_int, u_int = tf.cast(l, tf.int32), tf.cast(u, tf.int32)
        l_int, u_int = tf.clip_by_value(l_int, 0, self.num_atoms - 1), tf.clip_by_value(u_int, 0, self.num_atoms - 1)
        target_proj_dist = tf.zeros_like(optimal_next_dist)
        tiled_indices = tf.tile(batch_indices[:, None], [1, self.num_atoms])

        lower_update = optimal_next_dist * (u - b)
        upper_update = optimal_next_dist * (b - l)

        target_proj_dist = tf.tensor_scatter_nd_add(target_proj_dist, tf.stack([tiled_indices, l_int], axis=-1), lower_update)
        target_proj_dist = tf.tensor_scatter_nd_add(target_proj_dist, tf.stack([tiled_indices, u_int], axis=-1), upper_update)

        all_trainable_vars = model.trainable_variables
        with tf.GradientTape() as tape:
            pred_dist_raw = model(s, training=True)
            pred_dist_all = pred_dist_raw.get("q_values") if isinstance(pred_dist_raw, dict) else pred_dist_raw
            pred_dist_all = tf.cast(pred_dist_all, tf.float32)
            pred_dist_action = tf.gather_nd(pred_dist_all, tf.stack([batch_indices, a], axis=1))
            loss_per_sample = -tf.reduce_sum(tf.stop_gradient(target_proj_dist) * tf.math.log(pred_dist_action + 1e-7), axis=1)
            loss = tf.reduce_mean(iw * loss_per_sample)
            if model.losses:
                loss += tf.add_n(model.losses)

        grads = tape.gradient(loss, all_trainable_vars)
        optimizer.apply_gradients(zip(grads, all_trainable_vars))
        return {"loss": loss, "td_errors": loss_per_sample}
