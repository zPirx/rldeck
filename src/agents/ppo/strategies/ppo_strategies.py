# src/agents/ppo/strategies/ppo_strategies.py
import tensorflow as tf
import tensorflow_probability as tfp
import numpy as np
from typing import Dict, Any, Tuple

from src.core.base_algorithm import Strategy
from src.agents.ppo.ppo_config import PPOAgentConfig

@tf.function
def calculate_gae(rewards: tf.Tensor, values: tf.Tensor, dones: tf.Tensor, gamma: float, lambda_gae: float) -> Tuple[tf.Tensor, tf.Tensor]:
    """Calculates Generalized Advantage Estimation (GAE) and Monte Carlo Returns."""
    next_values = tf.concat([values[1:], values[-1:]], axis=0)
    deltas = rewards + gamma * next_values * (1.0 - dones) - values
    elems = (tf.reverse(deltas, [0]), tf.reverse(dones, [0]))

    advantages = tf.scan(
        lambda acc, x: x[0] + gamma * lambda_gae * (1.0 - x[1]) * acc,
        elems=elems,
        initializer=tf.zeros_like(deltas[0]),
        back_prop=False
    )
    advantages = tf.reverse(advantages, [0])
    returns = advantages + values
    return advantages, returns

class AdvantageCalculationStrategy(Strategy):
    """Strategy for calculating GAE and Monte Carlo Returns for PPO."""
    def __init__(self, config: PPOAgentConfig):
        self.gamma = config.gamma
        self.lambda_gae = config.lambda_gae

    def compute(self, values: tf.Tensor, rewards: tf.Tensor, dones: tf.Tensor) -> Tuple[tf.Tensor, tf.Tensor]:
        """Returns (advantages, returns)"""
        return calculate_gae(rewards, values, dones, self.gamma, self.lambda_gae)

class PPOLossStrategy(Strategy):
    """Strategy for calculating the combined PPO loss and applying gradients."""
    def __init__(self, config: PPOAgentConfig):
        self.config = config
        self.value_loss_fn = tf.keras.losses.MeanSquaredError()

    @tf.function
    def execute(self,
                policy_model: tf.keras.Model,
                value_model: tf.keras.Model,
                optimizer: tf.keras.optimizers.Optimizer,
                batch: Dict[str, tf.Tensor],
                advantages: tf.Tensor,
                returns: tf.Tensor,
                old_action_logits: tf.Tensor) -> Tuple[tf.Tensor, tf.Tensor, tf.Tensor, tf.Tensor, tf.Tensor]:

        s, a = batch["states"], batch["actions"]

        # Recreate the old policy distribution from the logits for KL calculation
        old_action_dist = tfp.distributions.Categorical(logits=old_action_logits)
        old_log_probs = old_action_dist.log_prob(a)

        with tf.GradientTape() as tape:
            # --- Policy Update ---
            action_logits = policy_model(s, training=True)
            action_logits = tf.cast(action_logits, tf.float32)
            action_dist = tfp.distributions.Categorical(logits=action_logits)
            log_probs = action_dist.log_prob(a)

            # Importance Sampling Ratio (pi_new / pi_old)
            ratio = tf.exp(log_probs - tf.stop_gradient(old_log_probs))

            # Clipped Surrogate Loss
            clipped_ratio = tf.clip_by_value(ratio, 1 - self.config.clip_epsilon, 1 + self.config.clip_epsilon)
            policy_loss = -tf.reduce_mean(tf.minimum(ratio * advantages, clipped_ratio * advantages))

            # --- Value Function Update (MSE) ---
            predicted_values = tf.squeeze(value_model(s, training=True))
            predicted_values = tf.cast(predicted_values, tf.float32)
            value_loss = self.value_loss_fn(returns, predicted_values)

            # --- Entropy Bonus (for exploration) ---
            entropy_loss = -tf.reduce_mean(action_dist.entropy())

            # --- KL Divergence Penalty (for stability) ---
            kl_div = tf.reduce_mean(tfp.distributions.kl_divergence(old_action_dist, action_dist))

            # --- Combined Loss ---
            total_loss = (policy_loss +
                          self.config.value_loss_coef * value_loss +
                          self.config.entropy_coef * entropy_loss +
                          self.config.kl_coefficient * kl_div)

            if policy_model.losses or value_model.losses:
                total_loss += tf.add_n(policy_model.losses + value_model.losses)

        # Apply Gradients
        trainable_vars = policy_model.trainable_variables + value_model.trainable_variables
        grads = tape.gradient(total_loss, trainable_vars)
        if self.config.max_grad_norm:
            grads, _ = tf.clip_by_global_norm(grads, self.config.max_grad_norm)
        optimizer.apply_gradients(zip(grads, trainable_vars))

        return total_loss, policy_loss, value_loss, entropy_loss, kl_div
