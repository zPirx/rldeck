# src/agents/dqn/strategies/target_q_strategy.py

from abc import ABC, abstractmethod
import tensorflow as tf
from typing import Tuple, Union, Dict

class TargetQValueStrategy(ABC):
    """
    Abstract Base Class for defining how to calculate the target Q-value
    for the next state in DQN-based algorithms.
    """
    @abstractmethod
    def compute(self,
                main_model: tf.keras.Model,
                target_model: tf.keras.Model,
                next_states: Union[tf.Tensor, Dict[str, tf.Tensor]]
               ) -> tf.Tensor:
        pass


class StandardDQNTargetQ(TargetQValueStrategy):
    """
    Calculates the target Q-value using the standard DQN method.
    """
    def compute(self,
                main_model: tf.keras.Model,
                target_model: tf.keras.Model,
                next_states: Union[tf.Tensor, Dict[str, tf.Tensor]]
               ) -> tf.Tensor:
        q_next_target_output = target_model(next_states, training=True)
        q_next_target = q_next_target_output.get("q_values") if isinstance(q_next_target_output, dict) else q_next_target_output
        target_q_next = tf.reduce_max(q_next_target, axis=1)
        return target_q_next


class DoubleDQNTargetQ(TargetQValueStrategy):
    """
    Calculates the target Q-value using the Double DQN method.

    """
    def compute(self,
                main_model: tf.keras.Model,
                target_model: tf.keras.Model,
                next_states: Union[tf.Tensor, Dict[str, tf.Tensor]]
               ) -> tf.Tensor:

        # Get Q-values from the main network to select the best actions.
        q_next_main_output = main_model(next_states, training=True)
        q_next_main = q_next_main_output.get("q_values") if isinstance(q_next_main_output, dict) else q_next_main_output
        best_actions = tf.argmax(q_next_main, axis=1, output_type=tf.int32)

        # Get Q-values from the target network to evaluate those actions.
        q_next_target_output = target_model(next_states, training=True)
        q_next_target = q_next_target_output.get("q_values") if isinstance(q_next_target_output, dict) else q_next_target_output


        if isinstance(next_states, dict):
            # Pick any key to get a representative tensor for shape info.
            sample_tensor = next_states[list(next_states.keys())[0]]
            batch_size = tf.shape(sample_tensor)[0]
        else:
            batch_size = tf.shape(next_states)[0]

        batch_indices = tf.range(batch_size, dtype=tf.int32)
        indices = tf.stack([batch_indices, best_actions], axis=1)

        # Gather the Q-values from the target network corresponding to the best actions chosen by the main network.
        target_q_next = tf.gather_nd(q_next_target, indices)

        return target_q_next
